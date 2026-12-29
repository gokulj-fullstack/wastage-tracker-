from django.conf import settings
from django.db import transaction
from django.utils import timezone
from accounts.models import Shop
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .cloud_storage import encrypt, verify
from .models import CloudStorageConnection, Item, Wastage
from .audit import audit


class CredentialsSerializer(serializers.Serializer):
    cloud_name = serializers.RegexField(r"^[A-Za-z0-9_-]{1,100}$", max_length=100)
    api_key = serializers.CharField(max_length=100, trim_whitespace=True)
    api_secret = serializers.CharField(max_length=200, trim_whitespace=False, write_only=True)


class CloudStorageView(APIView):
    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if request.user.role != "owner":
            raise PermissionDenied()

    def get(self, request):
        connection = CloudStorageConnection.objects.filter(shop_id=request.user.shop_id, active=True).first()
        return Response({"connected": bool(connection), "cloud_name": connection.cloud_name if connection else None,
                         "verified_at": connection.verified_at if connection else None,
                         "provider": "cloudinary" if connection else "managed",
                         "product_photo_count": Item.objects.filter(shop_id=request.user.shop_id).exclude(photo="").count(),
                         "proof_photo_count": Wastage.objects.filter(shop_id=request.user.shop_id).exclude(photo_key="").count()})

    def patch(self, request):
        if not request.is_secure() and not settings.DEBUG:
            raise ValidationError({"connection": "HTTPS is required to submit Cloudinary credentials."})
        serializer = CredentialsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        verify(values["cloud_name"], values["api_key"], values["api_secret"])
        encrypted_key = encrypt(values["api_key"])
        encrypted_secret = encrypt(values["api_secret"])
        with transaction.atomic():
            Shop.objects.select_for_update().get(pk=request.user.shop_id)
            existing = CloudStorageConnection.objects.select_for_update().filter(
                shop_id=request.user.shop_id, cloud_name=values["cloud_name"]).order_by("-id").first()
            CloudStorageConnection.objects.filter(shop_id=request.user.shop_id, active=True).exclude(pk=existing.pk if existing else None).update(active=False)
            if existing:
                existing.api_key_encrypted = encrypted_key
                existing.api_secret_encrypted = encrypted_secret
                existing.active = True
                existing.verified_at = timezone.now()
                existing.save(update_fields=["api_key_encrypted", "api_secret_encrypted", "active", "verified_at"])
            else:
                existing = CloudStorageConnection.objects.create(shop_id=request.user.shop_id, cloud_name=values["cloud_name"],
                    api_key_encrypted=encrypted_key, api_secret_encrypted=encrypted_secret)
        audit(request.user, "update", "cloud_storage", existing.pk)
        return self.get(request)

    def delete(self, request):
        with transaction.atomic():
            Shop.objects.select_for_update().get(pk=request.user.shop_id)
            CloudStorageConnection.objects.filter(shop_id=request.user.shop_id, active=True).update(active=False)
        audit(request.user, "disconnect", "cloud_storage", request.user.shop_id)
        return self.get(request)
