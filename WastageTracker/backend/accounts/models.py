from decimal import Decimal
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models


class Shop(models.Model):
    name = models.CharField(max_length=150)
    created_at = models.DateTimeField(auto_now_add=True)
    plan_status = models.CharField(max_length=32, default="pending")
    require_photo = models.BooleanField(default=False)
    phone = models.CharField(max_length=32, blank=True)
    address = models.CharField(max_length=300, blank=True)
    gst_number = models.CharField(max_length=24, blank=True, default="")
    receipt_footer = models.CharField(max_length=200, blank=True, default="")
    closed_at = models.DateTimeField(null=True, blank=True)

    def industry_codes(self):
        codes = list(self.industries.order_by("-is_primary", "id").values_list("code", flat=True))
        return codes or ["vegetable_fruit"]

    def __str__(self):
        return self.name


class ShopIndustry(models.Model):
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name="industries")
    code = models.CharField(max_length=40)
    is_primary = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["shop", "code"], name="unique_shop_industry_code")]
        indexes = [models.Index(fields=["shop", "is_primary"], name="accounts_sh_shop_id_19c4af_idx")]


class ShopPersonalization(models.Model):
    shop = models.OneToOneField(Shop, on_delete=models.CASCADE, related_name="personalization")
    dashboard_widgets = models.JSONField(default=list)
    enabled_automations = models.JSONField(default=list)
    expiry_alert_days = models.PositiveIntegerField(default=3)
    label_preference = models.CharField(max_length=24, default="price_a4")
    loyalty_enabled = models.BooleanField(default=False)
    loyalty_earn_per_100 = models.PositiveIntegerField(default=1)
    monthly_waste_pct_limit = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("5.00"))
    default_receipt_width = models.CharField(max_length=4, default="80")
    updated_at = models.DateTimeField(auto_now=True)


class UserManager(BaseUserManager):
    def create_user(self, email, password, *, shop, name, role="staff", **extra_fields):
        if not email or not password or not shop:
            raise ValueError("Email, password and shop are required.")
        user = self.model(
            email=self.normalize_email(email).strip().lower(),
            shop=shop, name=name, role=role, **extra_fields
        )
        user.set_password(password)
        user.full_clean()
        user.save(using=self._db)
        return user


class User(AbstractBaseUser):
    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        STAFF = "staff", "Staff"

    shop = models.ForeignKey(Shop, on_delete=models.PROTECT, related_name="users")
    name = models.CharField(max_length=150)
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STAFF)
    is_active = models.BooleanField(default=True)
    signup_verification_pending = models.BooleanField(default=False)
    legal_version = models.CharField(max_length=64, blank=True)
    legal_accepted_at = models.DateTimeField(null=True, blank=True)
    deletion_requested_at = models.DateTimeField(null=True, blank=True)

    objects = UserManager()
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name", "shop"]

    def __str__(self):
        return self.email
