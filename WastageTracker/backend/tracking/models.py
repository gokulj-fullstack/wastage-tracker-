from uuid import uuid4
from django.db import models
from django.core.validators import MinValueValidator
from django.utils import timezone
from accounts.models import Shop, User


class CloudStorageConnection(models.Model):
    shop = models.ForeignKey(Shop, on_delete=models.PROTECT, related_name="cloud_connections")
    cloud_name = models.CharField(max_length=100)
    api_key_encrypted = models.TextField()
    api_secret_encrypted = models.TextField()
    active = models.BooleanField(default=True)
    verified_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [models.Index(fields=["shop", "active"])]


class ProductCategory(models.Model):
    shop = models.ForeignKey(Shop, on_delete=models.PROTECT)
    name = models.CharField(max_length=100)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["shop", "name"], name="unique_shop_retail_category")]


class Item(models.Model):
    class Category(models.TextChoices):
        VEGETABLE = "vegetable", "Vegetables"
        FRUIT = "fruit", "Fruits"
        LEAFY = "leafy", "Leafy"
        GRAIN = "grain", "Grains & Pulses"
        DAIRY = "dairy", "Dairy & Eggs"
        BAKERY = "bakery", "Bakery & Snacks"
        DRY_FRUIT = "dry_fruit", "Dry Fruits & Nuts"
        SPICE = "spice", "Spices & Masala"
        MEAT_FISH = "meat_fish", "Meat & Fish"
        FLOWER = "flower", "Flowers & Pooja"
        GROCERY = "grocery", "Groceries"
        BEVERAGE = "beverage", "Beverages"
        OTHER = "other", "Other products"
    class Unit(models.TextChoices):
        KG = "kg", "kg"
        GRAM = "gram", "gram"
        LITRE = "litre", "litre"
        ML = "ml", "ml"
        PIECE = "piece", "piece"
        BUNCH = "bunch", "bunch"
        PACKET = "packet", "packet"
        DOZEN = "dozen", "dozen"
        HALF_DOZEN = "half_dozen", "half_dozen"
        BOX = "box", "box"
        CARTON = "carton", "carton"
        BAG = "bag", "bag"
        SACK = "sack", "sack"
        BOTTLE = "bottle", "bottle"
        TRAY = "tray", "tray"
        BUNDLE = "bundle", "bundle"
        CUSTOM = "custom", "custom"
    WHOLE_UNITS = {
        Unit.PIECE, Unit.BUNCH, Unit.PACKET, Unit.DOZEN, Unit.HALF_DOZEN,
        Unit.BOX, Unit.CARTON, Unit.BAG, Unit.SACK, Unit.BOTTLE, Unit.TRAY, Unit.BUNDLE,
    }
    shop = models.ForeignKey(Shop, on_delete=models.PROTECT, related_name="items")
    name_en = models.CharField(max_length=100)
    name_ta = models.CharField(max_length=100, blank=True)
    category = models.CharField(max_length=32, choices=Category.choices)
    subcategory = models.CharField(max_length=100, blank=True, default="")
    unit = models.CharField(max_length=16, choices=Unit.choices, default=Unit.KG)
    custom_unit_name = models.CharField(max_length=32, blank=True, default="")
    base_unit = models.CharField(max_length=16, blank=True, default="")
    conversion_factor = models.DecimalField(max_digits=12, decimal_places=4, default=1, validators=[MinValueValidator(0)])
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    retail_category = models.ForeignKey(ProductCategory, null=True, blank=True, on_delete=models.PROTECT)
    code = models.CharField(max_length=64, blank=True, default="")
    barcode = models.CharField(max_length=64, blank=True, default="")
    regular_price = models.DecimalField(max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    selling_price = models.DecimalField(max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    min_stock_threshold = models.DecimalField(max_digits=12, decimal_places=3, default=0, validators=[MinValueValidator(0)])
    preferred_supplier_id = models.IntegerField(null=True, blank=True)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    hsn_code = models.CharField(max_length=24, blank=True, default="")
    storage_requirement = models.CharField(max_length=64, blank=True, default="")
    industry_tag = models.CharField(max_length=40, blank=True, default="")
    icon_key = models.CharField(max_length=20, blank=True, default="")
    photo = models.CharField(max_length=512, blank=True)
    photo_connection = models.ForeignKey(CloudStorageConnection, on_delete=models.PROTECT, null=True, blank=True, related_name="product_photos")
    is_active = models.BooleanField(default=True)
    class Meta:
        ordering = ["name_en", "id"]
        constraints = [models.UniqueConstraint(fields=["shop", "name_en"], name="unique_shop_item_name"),
            models.UniqueConstraint(fields=["shop", "code"], condition=~models.Q(code=""), name="unique_shop_product_code"),
            models.UniqueConstraint(fields=["shop", "barcode"], condition=~models.Q(barcode=""), name="unique_shop_barcode")]
        indexes = [
            models.Index(fields=["shop", "category", "is_active"]),
            models.Index(fields=["shop", "is_active", "name_en"], name="tracking_item_shop_act_nm_idx"),
        ]


class WastageType(models.Model):
    name = models.CharField(max_length=80, unique=True)
    is_active = models.BooleanField(default=True)
    class Meta:
        ordering = ["id"]


class Wastage(models.Model):
    class Source(models.TextChoices):
        CONFIRMED = "ocr_confirmed", "OCR confirmed"
        CORRECTED = "ocr_corrected", "OCR corrected"
        MANUAL = "manual", "Manual"
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    shop = models.ForeignKey(Shop, on_delete=models.PROTECT, related_name="wastage")
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    wastage_type = models.ForeignKey(WastageType, on_delete=models.PROTECT)
    weight_kg = models.DecimalField(max_digits=9, decimal_places=3)
    weight_ocr_kg = models.DecimalField(max_digits=9, decimal_places=3, null=True, blank=True)
    weight_source = models.CharField(max_length=16, choices=Source.choices)
    cost_per_unit = models.DecimalField(max_digits=10, decimal_places=2)
    total_cost = models.DecimalField(max_digits=14, decimal_places=2)
    photo_key = models.CharField(max_length=512, blank=True)
    photo_connection = models.ForeignKey(CloudStorageConnection, on_delete=models.PROTECT, null=True, blank=True, related_name="proof_photos")
    entered_by = models.ForeignKey(User, on_delete=models.PROTECT)
    business_day = models.ForeignKey("retail.BusinessDay",null=True,blank=True,on_delete=models.PROTECT)
    created_at = models.DateTimeField(default=timezone.now)
    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["shop", "-created_at"]), models.Index(fields=["shop", "item", "-created_at"]),
                   models.Index(fields=["shop", "entered_by", "-created_at"])]
        constraints = [
            models.CheckConstraint(condition=models.Q(weight_kg__gt=0), name="positive_wastage_quantity"),
            models.CheckConstraint(condition=models.Q(total_cost__gte=0), name="nonnegative_wastage_cost"),
        ]


class Subscription(models.Model):
    shop = models.ForeignKey(Shop, on_delete=models.PROTECT, related_name="subscriptions")
    razorpay_subscription_id = models.CharField(max_length=100, unique=True)
    plan_code = models.CharField(max_length=12, blank=True, default="")
    status = models.CharField(max_length=32, default="created")
    current_period_end = models.DateTimeField(null=True, blank=True)
    class Meta:
        indexes = [models.Index(fields=["shop", "status"])]
