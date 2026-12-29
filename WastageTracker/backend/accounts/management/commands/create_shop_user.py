"""Provision an account locally/operationally; no public registration route."""
from getpass import getpass
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from accounts.industries import VALID_INDUSTRY_CODES, merged_personalization
from accounts.models import Shop, ShopIndustry, ShopPersonalization, User


class Command(BaseCommand):
    help = "Create an owner with a new shop or a staff/owner in an existing shop."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--name", required=True)
        parser.add_argument("--role", required=True, choices=["owner", "staff"])
        parser.add_argument(
            "--shop-type",
            default="vegetable_fruit",
            choices=sorted(VALID_INDUSTRY_CODES),
            help="Shop industry type when creating a new shop.",
        )
        parser.add_argument("--password", help="Optional password (prompts securely if omitted).")
        group = parser.add_mutually_exclusive_group(required=True)
        group.add_argument("--shop-name")
        group.add_argument("--shop-id", type=int)

    def handle(self, *args, **options):
        email = options["email"].strip().lower()
        if User.objects.filter(email=email).exists():
            raise CommandError("Email is already registered.")
        if options["shop_name"] and options["role"] != "owner":
            raise CommandError("A new shop must have an owner.")
        password = options.get("password")
        if not password:
            password = getpass("Password: ")
            if password != getpass("Confirm password: "):
                raise CommandError("Passwords do not match.")
        shop_type = options["shop_type"]
        try:
            with transaction.atomic():
                if options["shop_name"]:
                    shop = Shop.objects.create(name=options["shop_name"])
                    ShopIndustry.objects.create(shop=shop, code=shop_type, is_primary=True)
                    cfg = merged_personalization([shop_type])
                    ShopPersonalization.objects.create(
                        shop=shop,
                        dashboard_widgets=cfg["dashboard_widgets"],
                        enabled_automations=cfg["automations"],
                        expiry_alert_days=cfg["expiry_alert_days"],
                        label_preference=cfg["label_preference"],
                    )
                else:
                    shop = Shop.objects.get(pk=options["shop_id"])
                user = User(email=email, name=options["name"], role=options["role"], shop=shop)
                validate_password(password, user)
                user = User.objects.create_user(email, password, shop=shop, name=user.name, role=user.role)
                if options["shop_name"]:
                    from tracking.industry_catalogues import import_industry_catalogues
                    import_industry_catalogues(shop, [shop_type])
        except (Shop.DoesNotExist, ValidationError) as error:
            raise CommandError(str(error)) from error
        self.stdout.write(self.style.SUCCESS(f"Created {user.role} for shop {shop.pk}: {shop.name} ({shop_type})"))
