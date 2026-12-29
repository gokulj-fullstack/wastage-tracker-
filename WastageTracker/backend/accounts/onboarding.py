"""Self-service owner registration. No tenant ids, roles or membership status accepted."""
from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core import signing
from django.utils import timezone
from .legal import legal_config
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from rest_framework import serializers
from rest_framework.exceptions import APIException, ValidationError, PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView
from .models import Shop, ShopIndustry, ShopPersonalization, User
from .industries import VALID_INDUSTRY_CODES, merged_personalization
from tracking.industry_catalogues import import_industry_catalogues

SALT = "wastage-owner-email-verification-v1"

class SignupThrottle(AnonRateThrottle):
    scope = "signup_ip"

class SignupInput(serializers.Serializer):
    shop_name = serializers.CharField(max_length=150)
    name = serializers.CharField(max_length=150)
    email = serializers.EmailField(max_length=254)
    phone = serializers.RegexField(r"^\+?[0-9 ()-]{7,32}$", required=False, allow_blank=True)
    address = serializers.CharField(max_length=300, required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, min_length=10, max_length=128, trim_whitespace=False)
    seed_catalogue = serializers.BooleanField(default=True)
    shop_types = serializers.ListField(
        child=serializers.CharField(max_length=40),
        required=False,
        allow_empty=False,
        max_length=11,
    )
    import_items = serializers.ListField(
        child=serializers.CharField(max_length=100),
        required=False,
        max_length=500,
    )
    accept_legal = serializers.BooleanField()
    legal_version = serializers.CharField(max_length=64)

    def validate_shop_types(self, value):
        cleaned = list(dict.fromkeys(v.strip() for v in value if v and v.strip()))
        if len(cleaned) != 1:
            raise serializers.ValidationError("Choose one shop type for this account. Register a separate login for another shop type.")
        invalid = [c for c in cleaned if c not in VALID_INDUSTRY_CODES]
        if invalid:
            raise serializers.ValidationError(f"Unsupported shop type: {', '.join(invalid)}")
        return cleaned

class MailUnavailable(APIException):
    status_code = 503
    default_detail = "Email verification is unavailable. Please contact support or try again later."

def deliver(user):
    if not settings.PUBLIC_WEB_URL.startswith("https://") and not (settings.DEBUG and settings.PUBLIC_WEB_URL.startswith("http://")):
        raise MailUnavailable()
    if not settings.EMAIL_HOST or not settings.DEFAULT_FROM_EMAIL:
        raise MailUnavailable()
    token=signing.dumps({"uid":user.pk,"email":user.email},salt=SALT)
    url=settings.PUBLIC_WEB_URL+"/subscribe/#verify="+token
    try:
        sent=send_mail("Verify your Wastage Tracker account", "Confirm your email by opening "+url+" and selecting Verify email. This link expires in 24 hours.",settings.DEFAULT_FROM_EMAIL,[user.email],fail_silently=False)
        if sent!=1: raise MailUnavailable()
    except Exception as exc:
        raise MailUnavailable() from exc

class PublicSignup(APIView):
    permission_classes=[AllowAny]
    authentication_classes=[]
    throttle_classes=[SignupThrottle]

class SignupView(PublicSignup):
    def post(self, request):
        if not settings.PUBLIC_SIGNUP_ENABLED: raise PermissionDenied("New shop registration is not available.")
        serializer=SignupInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        d=serializer.validated_data
        legal=legal_config()
        if not legal["configured"]: raise PermissionDenied("Registration policies are not configured.")
        if not d["accept_legal"] or d["legal_version"] != legal["version"]: raise ValidationError("Review and accept the current terms and privacy policy.")
        email=d["email"].strip().lower()
        verification=settings.SIGNUP_REQUIRE_EMAIL
        try:
            with transaction.atomic():
                if User.objects.filter(email=email).exists():
                    raise ValidationError({"email":"An account already exists. Sign in or resend verification."})
                shop=Shop.objects.create(name=d["shop_name"],phone=d.get("phone",""),address=d.get("address",""))
                types=d.get("shop_types") or ["vegetable_fruit"]
                ShopIndustry.objects.bulk_create([
                    ShopIndustry(shop=shop, code=code, is_primary=(idx == 0))
                    for idx, code in enumerate(types)
                ])
                cfg=merged_personalization(types)
                ShopPersonalization.objects.create(
                    shop=shop,
                    dashboard_widgets=cfg["dashboard_widgets"],
                    enabled_automations=cfg["automations"],
                    expiry_alert_days=cfg["expiry_alert_days"],
                    label_preference=cfg["label_preference"],
                )
                candidate=User(email=email,name=d["name"],shop=shop,role="owner")
                validate_password(d["password"],candidate)
                user=User.objects.create_user(email,d["password"],shop=shop,name=d["name"],role="owner",is_active=not verification,signup_verification_pending=verification,legal_version=legal["version"],legal_accepted_at=timezone.now())
                if d.get("import_items") is not None:
                    if d["import_items"]:
                        import_industry_catalogues(shop, types, selected_names=d["import_items"])
                elif d["seed_catalogue"]:
                    import_industry_catalogues(shop, types)
                if verification: deliver(user)
        except DjangoValidationError as exc:
            raise ValidationError({"password":exc.messages}) from exc
        except IntegrityError as exc:
            raise ValidationError({"email":"An account already exists. Sign in or resend verification."}) from exc
        return Response({"verification_required":verification},status=201)

class VerifyEmailView(PublicSignup):
    def post(self, request):
        token=request.data.get("token")
        if not isinstance(token,str) or len(token)>2048: raise ValidationError("Invalid verification link.")
        try:
            data=signing.loads(token,salt=SALT,max_age=86400)
            if not isinstance(data,dict): raise ValueError()
            with transaction.atomic():
                user=User.objects.select_for_update().get(pk=data["uid"],email=data["email"],role="owner")
                if not user.signup_verification_pending:
                    if user.is_active: return Response({"verified":True})
                    raise ValueError()
                user.signup_verification_pending=False
                user.is_active=True
                user.save(update_fields=["signup_verification_pending","is_active"])
        except (signing.BadSignature, KeyError, ValueError, User.DoesNotExist) as exc:
            raise ValidationError("Verification link is invalid or expired. Request another link.") from exc
        return Response({"verified":True})

class ResendEmailView(PublicSignup):
    def post(self, request):
        class EmailInput(serializers.Serializer):
            email=serializers.EmailField(max_length=254)
        serializer=EmailInput(data=request.data);serializer.is_valid(raise_exception=True)
        email=serializer.validated_data["email"].strip().lower()
        user=User.objects.filter(email=email,signup_verification_pending=True,role="owner",deletion_requested_at__isnull=True).first()
        if user:
            try: deliver(user)
            except MailUnavailable: pass
        return Response({"detail":"If the account is awaiting verification, a new link will be sent when email is available."})
