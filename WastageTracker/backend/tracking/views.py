from datetime import date, timedelta, datetime, time
from decimal import Decimal
from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone
from common.dates import local_day_bounds
from rest_framework import generics, mixins, viewsets, status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError, NotFound
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from common.tenancy import ShopScopedQuerysetMixin, for_shop, OwnerOnly
from .models import Item, Wastage, WastageType, Subscription
from .serializers import ItemSerializer, TypeSerializer, WastageSerializer, WastageCreateSerializer, SubscriptionSerializer
from .photos import local_photo, delete_photo
from .audit import audit

class EntryPages(PageNumberPagination):
    page_size = 30
    max_page_size = 100
    page_size_query_param = "page_size"

def visible_wastage(user):
    qs = for_shop(Wastage.objects.select_related("item", "wastage_type", "entered_by"), user)
    if user.role == "staff":
        qs = qs.filter(entered_by=user, created_at__gte=timezone.now() - timedelta(days=7))
    return qs

def filtered(qs, params):
    try:
        start = date.fromisoformat(params["date_from"]) if params.get("date_from") else None
        end = date.fromisoformat(params["date_to"]) if params.get("date_to") else None
        if start and end and (end < start or (end - start).days > 366):
            raise ValueError()
        if start:
            start_dt, _ = local_day_bounds(start)
            qs = qs.filter(created_at__gte=start_dt)
        if end:
            _, end_dt = local_day_bounds(end)
            qs = qs.filter(created_at__lt=end_dt)
        if params.get("item"): qs = qs.filter(item_id=int(params["item"]))
        if params.get("type"): qs = qs.filter(wastage_type_id=int(params["type"]))
        if params.get("photo") == "1": qs = qs.exclude(photo_key="")
    except (ValueError, TypeError):
        raise ValidationError("Invalid date range or filter.")
    return qs

class ItemViewSet(ShopScopedQuerysetMixin, viewsets.ModelViewSet):
    queryset = Item.objects.all()
    serializer_class = ItemSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_permissions(self):
        return [IsAuthenticated()] if self.action in ("list", "retrieve", "lookup") else [OwnerOnly()]

    def get_queryset(self):
        user = self.request.user
        from retail.price_schedule import apply_due_scheduled_prices
        apply_due_scheduled_prices(user.shop_id)
        qs = super().get_queryset().prefetch_related("price_tiers")
        if user.role == "staff" or self.request.query_params.get("inactive") != "1":
            qs = qs.filter(is_active=True)
        q = (self.request.query_params.get("q") or "").strip()
        if q:
            qs = qs.filter(
                Q(name_en__icontains=q) | Q(name_ta__icontains=q) | Q(code__icontains=q) | Q(barcode__icontains=q)
            )
        if self.action == "list":
            condition = Q(wastage__shop_id=user.shop_id, wastage__created_at__gte=timezone.now() - timedelta(days=7))
            if user.role == "staff": condition &= Q(wastage__entered_by=user)
            qs = qs.annotate(frequency=Count("wastage", filter=condition))
        return qs

    @action(detail=False, methods=["get"])
    def lookup(self, request):
        q = (request.query_params.get("q") or "").strip()
        if not q:
            raise ValidationError("Enter or scan a barcode or product code.")
        qs = for_shop(Item.objects.all(), request.user).filter(is_active=True).prefetch_related("price_tiers")
        item = (
            qs.filter(barcode__iexact=q).first()
            or qs.filter(code__iexact=q).first()
            or qs.filter(name_en__iexact=q).first()
        )
        if not item:
            raise NotFound("No active product matches this barcode or code.")
        from retail.models import Balance
        bal = Balance.objects.filter(shop_id=request.user.shop_id, item_id=item.pk).first()
        return Response({
            **self.get_serializer(item).data,
            "stock_quantity": str(bal.quantity if bal else Decimal("0.000")),
        })

    def destroy(self, request, *args, **kwargs):
        item = self.get_object()
        item.is_active = False
        item.save(update_fields=["is_active"])
        audit(request.user, "delete", "item", item.pk)
        return Response(status=status.HTTP_204_NO_CONTENT)

class TypesView(generics.ListAPIView):
    queryset = WastageType.objects.filter(is_active=True)
    serializer_class = TypeSerializer

class WastageViewSet(ShopScopedQuerysetMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                     mixins.CreateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    queryset = Wastage.objects.select_related("item", "wastage_type", "entered_by")
    serializer_class = WastageSerializer
    pagination_class = EntryPages

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == "staff":
            qs = qs.filter(entered_by=user, created_at__gte=timezone.now() - timedelta(days=7))
        return filtered(qs, self.request.query_params) if self.action == "list" else qs

    def get_permissions(self):
        return [OwnerOnly()] if self.action == "destroy" else [IsAuthenticated()]

    def create(self, request, *args, **kwargs):
        # Idempotency: same client UUID and account returns the original record.
        raw_id = request.data.get("id")
        from uuid import UUID
        try: entry_id = UUID(str(raw_id))
        except (ValueError, TypeError): raise ValidationError({"id": "A valid client entry ID is required."})
        previous = for_shop(Wastage.objects.all(), request.user).filter(pk=entry_id, entered_by=request.user).first()
        if previous:
            return Response(WastageSerializer(previous, context={"request": request}).data)
        if settings.ENFORCE_SUBSCRIPTION and request.user.shop.plan_status != "active":
            raise PermissionDenied("Shop subscription is not active.")
        serializer = WastageCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        try:
            entry = serializer.save()
        except IntegrityError:
            previous = for_shop(Wastage.objects.all(), request.user).filter(pk=entry_id, entered_by=request.user).first()
            if previous:
                return Response(WastageSerializer(previous, context={"request": request}).data)
            raise ValidationError("Entry ID is not available.")
        return Response(WastageSerializer(entry, context={"request": request}).data, status=201)

    def update(self, request, *args, **kwargs):
        self.get_object()
        raise PermissionDenied("Wastage records are add-only.")

    def partial_update(self, request, *args, **kwargs):
        return self.update(request, *args, **kwargs)

    def perform_destroy(self, instance):
        key = instance.photo_key
        connection = instance.photo_connection
        pk = instance.pk
        with transaction.atomic():
            from retail.day_service import lock_shop
            lock_shop(self.request.user.shop_id)
            if instance.business_day_id and instance.business_day.status=="closed": raise ValidationError("Reopen the originating business day before correcting wastage.")
            from retail.services import reverse_wastage
            reverse_wastage(self.request.user,instance)
            instance.delete()
            audit(self.request.user, "delete", "wastage", pk)
            if key and not connection: transaction.on_commit(lambda: delete_photo(key))

class PhotoView(APIView):
    def get(self, request, kind, pk):
        if kind == "invoices":
            from retail.models import Document
            if request.user.role != "owner": raise NotFound()
            from uuid import UUID
            try: invoice_id=UUID(pk)
            except ValueError: raise NotFound()
            doc=Document.objects.filter(shop_id=request.user.shop_id,pk=invoice_id).first()
            if not doc: raise NotFound()
            return local_photo(doc.photo_key)
        if kind == "items":
            try: item_id = int(pk)
            except ValueError: raise NotFound()
            obj = for_shop(Item.objects.all(), request.user).filter(pk=item_id).first()
            if not obj or (not obj.is_active and request.user.role != "owner"): raise NotFound()
            return local_photo(obj.photo)
        if kind == "wastage":
            from uuid import UUID
            try: entry_id = UUID(pk)
            except ValueError: raise NotFound()
            obj = visible_wastage(request.user).filter(pk=entry_id).first()
            if not obj: raise NotFound()
            return local_photo(obj.photo_key)
        raise NotFound()

class ShopView(APIView):
    def _payload(self, shop):
        from accounts.industries import merged_personalization
        codes = shop.industry_codes()
        defaults = merged_personalization(codes)
        p = getattr(shop, "personalization", None)
        pers = defaults if not p else {
            **defaults,
            "dashboard_widgets": p.dashboard_widgets or defaults["dashboard_widgets"],
            "automations": p.enabled_automations or defaults["automations"],
            "expiry_alert_days": p.expiry_alert_days,
            "label_preference": p.label_preference,
            "loyalty_enabled": p.loyalty_enabled,
            "loyalty_earn_per_100": p.loyalty_earn_per_100,
            "monthly_waste_pct_limit": str(p.monthly_waste_pct_limit),
            "default_receipt_width": p.default_receipt_width,
        }
        return {
            "id": shop.pk, "name": shop.name, "require_photo": shop.require_photo,
            "plan_status": shop.plan_status, "phone": shop.phone, "address": shop.address,
            "gst_number": shop.gst_number, "receipt_footer": shop.receipt_footer,
            "shop_types": codes, "personalization": pers,
        }

    def get(self, request):
        return Response(self._payload(request.user.shop))

    def patch(self, request):
        if request.user.role != "owner": raise PermissionDenied()
        from rest_framework import serializers
        from accounts.models import ShopPersonalization
        from accounts.industries import ALL_DASHBOARD_WIDGETS, merged_personalization
        class SettingsSerializer(serializers.Serializer):
            require_photo = serializers.BooleanField(required=False)
            name = serializers.CharField(max_length=150, required=False)
            phone = serializers.RegexField(r"^\+?[0-9 ()-]{7,32}$", required=False, allow_blank=True)
            address = serializers.CharField(max_length=300, required=False, allow_blank=True)
            gst_number = serializers.CharField(max_length=24, required=False, allow_blank=True)
            receipt_footer = serializers.CharField(max_length=200, required=False, allow_blank=True)
            shop_types = serializers.ListField(child=serializers.CharField(max_length=40), required=False, allow_empty=False, max_length=11)
            dashboard_widgets = serializers.ListField(child=serializers.ChoiceField(choices=ALL_DASHBOARD_WIDGETS), required=False, max_length=20)
            enabled_automations = serializers.ListField(child=serializers.CharField(max_length=64), required=False, max_length=30)
            expiry_alert_days = serializers.IntegerField(min_value=1, max_value=90, required=False)
            label_preference = serializers.ChoiceField(choices=["price_a4", "barcode"], required=False)
            loyalty_enabled = serializers.BooleanField(required=False)
            loyalty_earn_per_100 = serializers.IntegerField(min_value=0, max_value=100, required=False)
            monthly_waste_pct_limit = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=Decimal("0"), max_value=Decimal("100"), required=False)
            default_receipt_width = serializers.ChoiceField(choices=["58", "80"], required=False)
        serializer = SettingsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        shop = request.user.shop
        if "shop_types" in d:
            cleaned = list(dict.fromkeys(c.strip() for c in d["shop_types"] if c and c.strip()))
            if cleaned != shop.industry_codes():
                raise PermissionDenied("Shop type cannot be changed after registration. Register a separate login for another shop type.")
        with transaction.atomic():
            shop_fields = [k for k in ("require_photo", "name", "phone", "address", "gst_number", "receipt_footer") if k in d]
            for k in shop_fields: setattr(shop, k, d[k])
            if shop_fields: shop.save(update_fields=shop_fields)
            pers_keys = ("dashboard_widgets", "enabled_automations", "expiry_alert_days", "label_preference", "loyalty_enabled", "loyalty_earn_per_100", "monthly_waste_pct_limit", "default_receipt_width")
            if any(k in d for k in pers_keys):
                defaults = merged_personalization(shop.industry_codes())
                pers, _ = ShopPersonalization.objects.get_or_create(shop=shop, defaults={
                    "dashboard_widgets": defaults["dashboard_widgets"],
                    "enabled_automations": defaults["automations"],
                    "expiry_alert_days": defaults["expiry_alert_days"],
                    "label_preference": defaults["label_preference"],
                })
                if "dashboard_widgets" in d: pers.dashboard_widgets = d["dashboard_widgets"]
                if "enabled_automations" in d: pers.enabled_automations = d["enabled_automations"]
                if "expiry_alert_days" in d: pers.expiry_alert_days = d["expiry_alert_days"]
                if "label_preference" in d: pers.label_preference = d["label_preference"]
                if "loyalty_enabled" in d: pers.loyalty_enabled = d["loyalty_enabled"]
                if "loyalty_earn_per_100" in d: pers.loyalty_earn_per_100 = d["loyalty_earn_per_100"]
                if "monthly_waste_pct_limit" in d: pers.monthly_waste_pct_limit = d["monthly_waste_pct_limit"]
                if "default_receipt_width" in d: pers.default_receipt_width = d["default_receipt_width"]
                pers.save()
        audit(request.user, "update", "shop", shop.pk)
        return Response(self._payload(shop))


class IndustriesView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        from accounts.industries import INDUSTRIES, VALID_INDUSTRY_CODES
        from .industry_catalogues import catalogue_for_industries
        raw = request.query_params.get("codes", "")
        codes = [c.strip() for c in raw.split(",") if c.strip() in VALID_INDUSTRY_CODES]
        return Response({
            "industries": INDUSTRIES,
            "template_items": catalogue_for_industries(codes) if codes else [],
        })


class ShopImportCatalogueView(APIView):
    permission_classes = [OwnerOnly]

    def post(self, request):
        from rest_framework import serializers
        from accounts.industries import VALID_INDUSTRY_CODES
        from .industry_catalogues import import_industry_catalogues
        class Input(serializers.Serializer):
            shop_types = serializers.ListField(child=serializers.CharField(max_length=40), allow_empty=False, max_length=11)
            selected_names = serializers.ListField(child=serializers.CharField(max_length=100), required=False, max_length=500)
        s = Input(data=request.data); s.is_valid(raise_exception=True)
        codes = [c for c in s.validated_data["shop_types"] if c in VALID_INDUSTRY_CODES]
        if not codes: raise ValidationError("Select at least one valid shop type.")
        registered = set(request.user.shop.industry_codes())
        if any(c not in registered for c in codes):
            raise PermissionDenied("Starter catalogue import is locked to your registered shop type.")
        added = import_industry_catalogues(request.user.shop, codes, selected_names=s.validated_data.get("selected_names"))
        audit(request.user, "import", "catalogue", request.user.shop_id)
        return Response({"imported": added})


class BulkItemsView(APIView):
    permission_classes = [OwnerOnly]

    def post(self, request):
        from rest_framework import serializers
        class Input(serializers.Serializer):
            items = ItemSerializer(many=True, allow_empty=False, max_length=200)
        items_data = request.data.get("items")
        if not isinstance(items_data, list) or not items_data or len(items_data) > 200:
            raise ValidationError("Provide 1 to 200 products.")
        created = []
        with transaction.atomic():
            for row in items_data:
                ser = ItemSerializer(data=row, context={"request": request})
                ser.is_valid(raise_exception=True)
                created.append(ser.save())
        return Response({"created": len(created), "items": ItemSerializer(created, many=True, context={"request": request}).data}, status=201)

def reject_foreign_shop(request):
    requested = request.query_params.get("shop_id")
    if requested is not None and requested != str(request.user.shop_id):
        raise NotFound("Shop not found.")

def summary(qs):
    result = qs.aggregate(total=Sum("total_cost"), entries=Count("id"),
                          manual=Count("id", filter=Q(weight_source=Wastage.Source.MANUAL)),
                          photos=Count("id", filter=~Q(photo_key="")))
    return {"total": str(result["total"] or Decimal("0.00")), "entries": result["entries"],
            "manual": result["manual"], "photos": result["photos"]}

class DashboardView(APIView):
    permission_classes = [OwnerOnly]
    def get(self, request):
        reject_foreign_shop(request)
        qs = for_shop(Wastage.objects.all(), request.user)
        today = timezone.localdate()
        week = today - timedelta(days=today.weekday())
        today_start, today_end = local_day_bounds(today)
        week_start, week_end = local_day_bounds(week, today)
        month_start, month_end = local_day_bounds(today.replace(day=1), today)
        return Response({"today": summary(qs.filter(created_at__gte=today_start, created_at__lt=today_end)),
                         "week": summary(qs.filter(created_at__gte=week_start, created_at__lt=week_end)),
                         "month": summary(qs.filter(created_at__gte=month_start, created_at__lt=month_end)),
                         "recent": WastageSerializer(qs.select_related("item", "wastage_type", "entered_by")[:5], many=True,
                                                      context={"request": request}).data})
class ReportsView(APIView):
    permission_classes = [OwnerOnly]
    def get(self, request):
        reject_foreign_shop(request)
        params = request.query_params.copy()
        if not params.get("date_from"): params["date_from"] = timezone.localdate().replace(day=1).isoformat()
        if not params.get("date_to"): params["date_to"] = timezone.localdate().isoformat()
        qs = filtered(for_shop(Wastage.objects.all(), request.user), params)
        totals = summary(qs)
        total = Decimal(totals["total"])
        def rows(values, label):
            return [{"label": str(r[label]), "total": str(r["total"] or 0), "entries": r["entries"],
                     "share": round(float((r["total"] or 0) / total * 100), 2) if total else 0} for r in values]
        day_map = {}
        for created_at, cost in qs.values_list("created_at", "total_cost"):
            d_key = timezone.localtime(created_at).date()
            bucket = day_map.setdefault(d_key, [Decimal("0"), 0])
            bucket[0] += cost or Decimal("0")
            bucket[1] += 1
        by_day_rows = [
            {"label": str(d_key), "total": str(vals[0]), "entries": vals[1],
             "share": round(float(vals[0] / total * 100), 2) if total else 0}
            for d_key, vals in sorted(day_map.items())
        ]
        by_item = qs.values("item__name_en").annotate(total=Sum("total_cost"), entries=Count("id")).order_by("-total", "item__name_en")
        by_type = qs.values("wastage_type__name").annotate(total=Sum("total_cost"), entries=Count("id")).order_by("-total", "wastage_type__name")
        return Response({"date_from": params["date_from"], "date_to": params["date_to"], **totals,
                         "manual_share": round(totals["manual"] / totals["entries"] * 100, 2) if totals["entries"] else 0,
                         "by_day": by_day_rows, "by_item": rows(by_item, "item__name_en"), "by_type": rows(by_type, "wastage_type__name")})
class SubscriptionView(APIView):
    permission_classes = [OwnerOnly]
    def get(self, request):
        sub = for_shop(Subscription.objects.all(), request.user).order_by("-id").first()
        return Response({"plan_status": request.user.shop.plan_status,
                         "subscription": SubscriptionSerializer(sub).data if sub else None})
