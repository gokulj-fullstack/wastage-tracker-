from rest_framework import serializers
from .models import User
from .industries import merged_personalization


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=256)

    def validate_email(self, value):
        return value.strip().lower()


class UserSerializer(serializers.ModelSerializer):
    shop_id = serializers.IntegerField(read_only=True)
    shop_name = serializers.CharField(source="shop.name", read_only=True)
    require_photo = serializers.BooleanField(source="shop.require_photo", read_only=True)
    plan_status = serializers.CharField(source="shop.plan_status", read_only=True)
    shop_types = serializers.SerializerMethodField()
    personalization = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id", "name", "email", "role", "shop_id", "shop_name",
            "require_photo", "plan_status", "shop_types", "personalization",
        )
        read_only_fields = fields

    def get_shop_types(self, obj):
        return obj.shop.industry_codes()

    def get_personalization(self, obj):
        defaults = merged_personalization(obj.shop.industry_codes())
        p = getattr(obj.shop, "personalization", None)
        if not p:
            return defaults
        return {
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
