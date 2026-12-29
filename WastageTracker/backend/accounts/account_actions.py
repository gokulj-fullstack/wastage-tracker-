"""Authenticated profile lifecycle and one-time password recovery."""
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes
from rest_framework import serializers
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken, BlacklistedToken
from .models import User, Shop
from tracking.models import Subscription
from retail.models import Device

class RecoveryThrottle(AnonRateThrottle):scope="recovery_ip"
class ActionThrottle(UserRateThrottle):scope="account_action"
class PublicRecovery(APIView):
    authentication_classes=[]
    permission_classes=[AllowAny]
    throttle_classes=[RecoveryThrottle]

class ForgotPassword(PublicRecovery):
    def post(self,request):
        class Input(serializers.Serializer):email=serializers.EmailField(max_length=254)
        form=Input(data=request.data);form.is_valid(raise_exception=True)
        user=User.objects.filter(email=form.validated_data["email"].strip().lower(),is_active=True,deletion_requested_at__isnull=True,shop__closed_at__isnull=True).first()
        has_mail = bool(settings.EMAIL_HOST) or (settings.DEBUG and settings.EMAIL_BACKEND.endswith(".console.EmailBackend"))
        if user and has_mail and settings.DEFAULT_FROM_EMAIL and (settings.PUBLIC_WEB_URL.startswith("https://") or (settings.DEBUG and settings.PUBLIC_WEB_URL.startswith("http://"))):
            uid=urlsafe_base64_encode(force_bytes(user.pk))
            token=default_token_generator.make_token(user)
            link=settings.PUBLIC_WEB_URL+"/subscribe/#reset="+uid+"."+token
            try:send_mail("Reset your Wastage Tracker password","Open this link to choose a new password: "+link,settings.DEFAULT_FROM_EMAIL,[user.email],fail_silently=False)
            except Exception:pass
        return Response({"detail":"If an eligible account exists, a reset link will be sent when email is available."})

def password_valid(password,user):
    try:validate_password(password,user)
    except DjangoValidationError as exc:raise ValidationError({"password":exc.messages}) from exc

def revoke_all(user):
    for token in OutstandingToken.objects.filter(user=user):BlacklistedToken.objects.get_or_create(token=token)

class ResetPassword(PublicRecovery):
    def post(self,request):
        class Input(serializers.Serializer):
            uid=serializers.CharField(max_length=64)
            token=serializers.CharField(max_length=256)
            password=serializers.CharField(write_only=True,min_length=10,max_length=128,trim_whitespace=False)
        form=Input(data=request.data);form.is_valid(raise_exception=True);d=form.validated_data
        try:
            with transaction.atomic():
                user=User.objects.select_for_update().get(pk=int(urlsafe_base64_decode(d["uid"]).decode()),is_active=True,shop__closed_at__isnull=True,deletion_requested_at__isnull=True)
                if not default_token_generator.check_token(user,d["token"]):raise ValueError()
                password_valid(d["password"],user);user.set_password(d["password"]);user.save(update_fields=["password"]);revoke_all(user)
        except (ValueError,TypeError,OverflowError,User.DoesNotExist) as exc:raise ValidationError("This reset link is invalid or expired.") from exc
        return Response({"detail":"Password changed. Sign in again."})

class ChangePassword(APIView):
    throttle_classes=[ActionThrottle]
    def post(self,request):
        class Input(serializers.Serializer):
            current_password=serializers.CharField(write_only=True,max_length=256,trim_whitespace=False)
            password=serializers.CharField(write_only=True,min_length=10,max_length=128,trim_whitespace=False)
        form=Input(data=request.data);form.is_valid(raise_exception=True);d=form.validated_data
        with transaction.atomic():
            user=User.objects.select_for_update().get(pk=request.user.pk)
            if not user.check_password(d["current_password"]):raise ValidationError("Current password is incorrect.")
            if user.check_password(d["password"]):raise ValidationError("Choose a different password.")
            password_valid(d["password"],user);user.set_password(d["password"]);user.save(update_fields=["password"]);revoke_all(user)
        return Response({"detail":"Password changed. Sign in again."})

class CloseAccount(APIView):
    throttle_classes=[ActionThrottle]
    def post(self,request):
        class Input(serializers.Serializer):
            password=serializers.CharField(write_only=True,max_length=256,trim_whitespace=False)
            confirmation=serializers.ChoiceField(choices=["CLOSE SHOP","CLOSE ACCOUNT"])
        form=Input(data=request.data);form.is_valid(raise_exception=True);d=form.validated_data
        with transaction.atomic():
            shop=Shop.objects.select_for_update().get(pk=request.user.shop_id)
            user=User.objects.select_for_update().get(pk=request.user.pk)
            if not user.is_active or not user.check_password(d["password"]):raise ValidationError("Current password is incorrect.")
            now=timezone.now()
            if user.role=="owner":
                if d["confirmation"]!="CLOSE SHOP":raise ValidationError("Confirm closure of the entire shop.")
                if Subscription.objects.filter(shop=shop).exclude(status__in=["cancelled","completed","expired"]).exists() or shop.plan_status=="active":
                    raise ValidationError("Cancel recurring membership and refresh its confirmed status before closing the shop.")
                shop.closed_at=now;shop.plan_status="closed";shop.save(update_fields=["closed_at","plan_status"])
                Device.objects.filter(shop=shop).update(token_hash="",auto_sync=False,sales_enabled=False)
                for member in User.objects.select_for_update().filter(shop=shop):
                    member.is_active=False;member.signup_verification_pending=False;member.deletion_requested_at=now;member.set_unusable_password()
                    member.save(update_fields=["is_active","signup_verification_pending","deletion_requested_at","password"]);revoke_all(member)
            else:
                if d["confirmation"]!="CLOSE ACCOUNT":raise ValidationError("Confirm account closure.")
                user.is_active=False;user.signup_verification_pending=False;user.deletion_requested_at=now;user.set_unusable_password()
                user.save(update_fields=["is_active","signup_verification_pending","deletion_requested_at","password"]);revoke_all(user)
        return Response({"detail":"Access deactivated; deletion request recorded. Historical records are retained for operator review."})
