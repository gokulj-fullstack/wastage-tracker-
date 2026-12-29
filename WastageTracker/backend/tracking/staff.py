from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers, viewsets, status
from rest_framework.response import Response
from common.tenancy import ShopScopedQuerysetMixin, OwnerOnly
from accounts.models import User
from .audit import audit

MAX_STAFF_PER_SHOP = 2


class StaffSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, trim_whitespace=False, max_length=256)
    class Meta:
        model = User
        fields = ("id", "name", "email", "is_active", "role", "password")
        read_only_fields = ("id", "role")
    def validate(self, attrs):
        if self.instance and self.instance.deletion_requested_at:raise serializers.ValidationError("This account is closed.")
        if not self.instance:
            actor = self.context["request"].user
            if User.objects.filter(shop_id=actor.shop_id, role="staff").count() >= MAX_STAFF_PER_SHOP:
                raise serializers.ValidationError("Each main shop login can create at most 2 staff accounts.")
            if not attrs.get("password"):
                raise serializers.ValidationError({"password": "Password is required."})
        if "email" in attrs: attrs["email"] = attrs["email"].strip().lower()
        password = attrs.get("password")
        if password:
            candidate = User(name=attrs.get("name", getattr(self.instance, "name", "")), email=attrs.get("email", getattr(self.instance, "email", "")))
            try: validate_password(password, candidate)
            except DjangoValidationError as exc: raise serializers.ValidationError({"password": exc.messages})
        return attrs
    def create(self, validated_data):
        actor = self.context["request"].user
        from retail.day_service import lock_shop
        with transaction.atomic():
            lock_shop(actor.shop_id)
            if User.objects.filter(shop_id=actor.shop_id, role="staff").count() >= MAX_STAFF_PER_SHOP:
                raise serializers.ValidationError("Each main shop login can create at most 2 staff accounts.")
            user = User.objects.create_user(shop=actor.shop, role="staff", **validated_data)
            audit(actor, "create", "staff", user.pk)
            return user
    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        instance = super().update(instance, validated_data)
        if password:
            instance.set_password(password)
            instance.save(update_fields=["password"])
        audit(self.context["request"].user, "update", "staff", instance.pk)
        return instance

class StaffViewSet(ShopScopedQuerysetMixin, viewsets.ModelViewSet):
    queryset = User.objects.filter(role="staff")
    serializer_class = StaffSerializer
    permission_classes = [OwnerOnly]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    def destroy(self, request, *args, **kwargs):
        user = self.get_object()
        user.is_active = False
        user.save(update_fields=["is_active"])
        audit(request.user, "delete", "staff", user.pk)
        return Response(status=status.HTTP_204_NO_CONTENT)
