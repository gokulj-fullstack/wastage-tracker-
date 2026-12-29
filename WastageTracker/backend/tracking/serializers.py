from decimal import Decimal, ROUND_HALF_UP
from datetime import timedelta
from uuid import uuid4
from django.db import transaction, IntegrityError
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ValidationError, NotFound
from common.tenancy import for_shop
from .models import ProductCategory, Item, Wastage, WastageType, Subscription
from .photos import photo_url, save_photo, delete_photo
from .audit import audit


class ItemSerializer(serializers.ModelSerializer):
    photo_url = serializers.SerializerMethodField()
    price_tiers = serializers.SerializerMethodField()
    image = serializers.ImageField(write_only=True, required=False)
    frequency = serializers.IntegerField(read_only=True, default=0)
    icon_key = serializers.ChoiceField(
        choices=[
            "", "fruit", "citrus", "banana", "berry", "melon", "root", "tomato",
            "pepper", "gourd", "leaf", "herb", "flower", "corn", "coconut",
            "rice", "oil", "milk", "egg", "bread", "meat", "fish", "nut",
            "spice", "drink", "soap", "pack",
        ],
        required=False,
    )

    class Meta:
        model = Item
        fields = (
            "id", "name_en", "name_ta", "category", "subcategory", "unit", "custom_unit_name",
            "base_unit", "conversion_factor", "cost_price", "regular_price", "selling_price",
            "min_stock_threshold", "preferred_supplier_id", "tax_rate", "hsn_code",
            "storage_requirement", "industry_tag", "code", "barcode", "retail_category",
            "icon_key", "photo_url", "price_tiers", "image", "is_active", "frequency",
        )
        read_only_fields = ("id", "photo_url", "price_tiers", "frequency")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            self.fields["retail_category"].queryset = ProductCategory.objects.filter(shop_id=request.user.shop_id)
        else:
            self.fields["retail_category"].queryset = ProductCategory.objects.none()

    def get_photo_url(self, obj):
        return photo_url(obj.photo, self.context["request"], "items", obj.pk, obj.photo_connection)

    def get_price_tiers(self, obj):
        return [
            {"id": t.pk, "min_quantity": str(t.min_quantity), "unit_price": str(t.unit_price), "label": t.label}
            for t in obj.price_tiers.all()
        ]

    def validate(self, attrs):
        user = self.context["request"].user
        if attrs.get("retail_category") and attrs["retail_category"].shop_id != user.shop_id:
            raise ValidationError({"retail_category": "Category not found."})
        for field in ("code", "barcode"):
            value = attrs.get(field)
            if value:
                matches = Item.objects.filter(shop_id=user.shop_id, **{field:value})
                if self.instance: matches = matches.exclude(pk=self.instance.pk)
                if matches.exists(): raise ValidationError({field: "Already used."})
        name = attrs.get("name_en", getattr(self.instance, "name_en", "")).strip()
        if not name:
            raise ValidationError({"name_en": "Item name is required."})
        existing = for_shop(Item.objects.all(), user).filter(name_en__iexact=name)
        if self.instance:
            existing = existing.exclude(pk=self.instance.pk)
            if "unit" in attrs and attrs["unit"] != self.instance.unit and (for_shop(Wastage.objects.all(), user).filter(item=self.instance).exists() or hasattr(self.instance, "stock_balance")):
                raise ValidationError({"unit": "Cannot change the unit after wastage has been recorded."})
        if existing.exists():
            raise ValidationError({"name_en": "An item with this name already exists."})
        attrs["name_en"] = name
        return attrs

    def _assert_unique_item(self, shop_id, name, code, barcode, exclude_pk=None):
        base = Item.objects.filter(shop_id=shop_id)
        if exclude_pk is not None:
            base = base.exclude(pk=exclude_pk)
        if base.filter(name_en__iexact=name).exists():
            raise ValidationError({"name_en": "An item with this name already exists."})
        if code and base.filter(code=code).exists():
            raise ValidationError({"code": "Already used."})
        if barcode and base.filter(barcode=barcode).exists():
            raise ValidationError({"barcode": "Already used."})

    def create(self, validated_data):
        user = self.context["request"].user
        image = validated_data.pop("image", None)
        key, connection = save_photo(image, user.shop_id, "items", uuid4().hex) if image else ("", None)
        try:
            with transaction.atomic():
                from retail.day_service import lock_shop
                lock_shop(user.shop_id)
                self._assert_unique_item(
                    user.shop_id,
                    validated_data.get("name_en", ""),
                    validated_data.get("code", ""),
                    validated_data.get("barcode", ""),
                )
                obj = Item.objects.create(shop_id=user.shop_id, photo=key, photo_connection=connection, **validated_data)
                from retail.models import PriceHistory
                PriceHistory.objects.create(shop_id=user.shop_id,item=obj,purchase_price=obj.cost_price,selling_price=obj.selling_price,actor=user)
        except IntegrityError:
            if key and not connection: delete_photo(key)
            raise ValidationError("Product name, code or barcode already used.")
        except Exception:
            if key and not connection: delete_photo(key)
            raise
        audit(user, "create", "item", obj.pk)
        return obj

    def update(self, instance, validated_data):
        user = self.context["request"].user
        image = validated_data.pop("image", None)
        previous = instance.photo
        previous_connection = instance.photo_connection
        key, connection = save_photo(image, user.shop_id, "items", uuid4().hex) if image else ("", None)
        if key:
            validated_data["photo"] = key
            validated_data["photo_connection"] = connection
        try:
            with transaction.atomic():
                from retail.day_service import lock_shop
                lock_shop(user.shop_id)
                instance = Item.objects.select_for_update().get(pk=instance.pk,shop_id=user.shop_id)
                self._assert_unique_item(
                    user.shop_id,
                    validated_data.get("name_en", instance.name_en),
                    validated_data.get("code", instance.code),
                    validated_data.get("barcode", instance.barcode),
                    exclude_pk=instance.pk,
                )
                if "unit" in validated_data and validated_data["unit"] != instance.unit and (Wastage.objects.filter(item=instance).exists() or hasattr(instance,"stock_balance")):
                    raise ValidationError({"unit":"Cannot change units after stock or wastage history."})
                previous=instance.photo
                previous_connection=instance.photo_connection
                old = (instance.cost_price, instance.selling_price)
                obj = super().update(instance, validated_data)
                if old != (obj.cost_price,obj.selling_price):
                    from retail.models import PriceHistory
                    PriceHistory.objects.create(shop_id=user.shop_id,item=obj,purchase_price=obj.cost_price,selling_price=obj.selling_price,actor=user)
        except IntegrityError:
            if key and not connection: delete_photo(key)
            raise ValidationError("Product name, code or barcode already used.")
        except Exception:
            if key and not connection: delete_photo(key)
            raise
        if key and previous and not previous_connection: transaction.on_commit(lambda: delete_photo(previous))
        audit(user, "update", "item", obj.pk)
        return obj


class TypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = WastageType
        fields = ("id", "name")


class WastageSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source="item.name_en", read_only=True)
    item_name_ta = serializers.CharField(source="item.name_ta", read_only=True)
    item_category = serializers.CharField(source="item.category", read_only=True)
    item_icon_key = serializers.CharField(source="item.icon_key", read_only=True)
    item_photo_url = serializers.SerializerMethodField()
    unit = serializers.CharField(source="item.unit", read_only=True)
    type_name = serializers.CharField(source="wastage_type.name", read_only=True)
    staff_name = serializers.CharField(source="entered_by.name", read_only=True)
    photo_url = serializers.SerializerMethodField()
    corrected = serializers.SerializerMethodField()
    class Meta:
        model = Wastage
        fields = ("id", "item_id", "item_name", "item_name_ta", "item_category", "item_icon_key", "item_photo_url", "unit", "wastage_type_id", "type_name", "weight_kg",
                  "weight_ocr_kg", "weight_source", "cost_per_unit", "total_cost", "photo_url", "staff_name", "created_at", "corrected")
        read_only_fields = fields

    def get_item_photo_url(self, obj):
        return photo_url(obj.item.photo, self.context["request"], "items", obj.item_id, obj.item.photo_connection)
    def get_photo_url(self, obj):
        return photo_url(obj.photo_key, self.context["request"], "wastage", obj.pk, obj.photo_connection)
    def get_corrected(self, obj):
        return obj.weight_ocr_kg is not None and obj.weight_ocr_kg != obj.weight_kg


class WastageCreateSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    item_id = serializers.IntegerField(min_value=1)
    wastage_type_id = serializers.IntegerField(min_value=1)
    weight_kg = serializers.DecimalField(max_digits=9, decimal_places=3, min_value=Decimal("0.001"))
    cost_per_unit = serializers.DecimalField(max_digits=9, decimal_places=2, min_value=Decimal("0.01"), required=False, allow_null=True)
    weight_ocr_kg = serializers.DecimalField(max_digits=9, decimal_places=3, required=False, allow_null=True)
    weight_source = serializers.ChoiceField(choices=Wastage.Source.choices)
    photo = serializers.ImageField(required=False, write_only=True)
    created_at = serializers.DateTimeField(required=False)

    def validate(self, attrs):
        user = self.context["request"].user
        item = for_shop(Item.objects.all(), user).filter(pk=attrs["item_id"], is_active=True).first()
        if not item:
            raise NotFound("Item not found.")
        effective_cost = attrs.get("cost_per_unit")
        if effective_cost is None:
            effective_cost = item.cost_price
        if effective_cost <= 0:
            raise ValidationError({"cost_per_unit": "Enter a positive price per unit."})
        if not WastageType.objects.filter(pk=attrs["wastage_type_id"], is_active=True).exists():
            raise ValidationError({"wastage_type_id": "Select a predefined wastage type."})
        quantity, raw, source = attrs["weight_kg"], attrs.get("weight_ocr_kg"), attrs["weight_source"]
        if item.unit in Item.WHOLE_UNITS:
            if quantity != quantity.to_integral_value() or quantity > 1000:
                raise ValidationError({"weight_kg": f"Enter 1–1000 whole {item.unit}s."})
            if source != Wastage.Source.MANUAL:
                raise ValidationError({"weight_source": f"Confirm {item.unit} quantities manually."})
        elif item.unit in (Item.Unit.GRAM, Item.Unit.ML):
            if quantity > 50000:
                raise ValidationError({"weight_kg": f"Quantity must be 50000 {item.unit} or less."})
        elif quantity > 50:
            raise ValidationError({"weight_kg": f"Quantity must be 50 {item.unit} or less."})
        if source == Wastage.Source.MANUAL:
            if raw is not None:
                raise ValidationError({"weight_ocr_kg": "Manual records cannot contain an OCR reading."})
        else:
            if raw is None or not Decimal("0") < raw <= Decimal("50") or (raw != quantity and source == Wastage.Source.CONFIRMED) or (raw == quantity and source == Wastage.Source.CORRECTED):
                raise ValidationError({"weight_source": "Confirm or correct a valid OCR reading."})
        if (user.shop.require_photo or source != Wastage.Source.MANUAL) and not attrs.get("photo"):
            raise ValidationError({"photo": "A live photo is required."})
        capture_time = attrs.get("created_at", timezone.now())
        if not timezone.now() - timedelta(days=30) <= capture_time <= timezone.now() + timedelta(minutes=5):
            raise ValidationError({"created_at": "Entry time is outside the accepted offline window."})
        attrs["created_at"] = capture_time
        attrs["item"] = item
        return attrs

    def create(self, validated_data):
        user = self.context["request"].user
        upload = validated_data.pop("photo", None)
        item = validated_data.pop("item")
        validated_data.pop("item_id")
        entered_cost = validated_data.pop("cost_per_unit", None)
        key, connection = save_photo(upload, user.shop_id, "wastage", str(validated_data["id"])) if upload else ("", None)
        try:
            with transaction.atomic():
                from retail.day_service import lock_shop, ensure_day
                from retail.models import BusinessDay, Balance
                lock_shop(user.shop_id)
                locked_item = for_shop(Item.objects.select_for_update(), user).get(pk=item.pk, is_active=True)
                cost = entered_cost if entered_cost is not None else locked_item.cost_price
                if cost <= 0:
                    raise ValidationError({"cost_per_unit": "Enter a positive price per unit."})
                business_day = ensure_day(user.shop_id) if Balance.objects.filter(item=locked_item).exists() or BusinessDay.objects.filter(shop_id=user.shop_id).exists() else None
                obj = Wastage.objects.create(shop_id=user.shop_id, item=locked_item, entered_by=user,business_day=business_day,
                    photo_key=key, photo_connection=connection, cost_per_unit=cost,
                    total_cost=(validated_data["weight_kg"] * cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
                    **validated_data)
                from retail.services import wastage_move
                wastage_move(user,locked_item,obj)
                audit(user, "create", "wastage", obj.pk)
            return obj
        except Exception:
            if key and not connection: delete_photo(key)
            raise


class SubscriptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subscription
        fields = ("status", "current_period_end", "plan_code")
