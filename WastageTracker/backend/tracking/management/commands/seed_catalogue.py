from django.core.management.base import BaseCommand
from accounts.models import Shop
from tracking.catalogue import TYPES
from tracking.industry_catalogues import import_industry_catalogues
from tracking.models import WastageType


class Command(BaseCommand):
    help = "Seed predefined categories and shop-specific starter items without overwriting edits."

    def add_arguments(self, parser):
        parser.add_argument("--shop-id", type=int)

    def handle(self, *args, **options):
        for label in TYPES:
            WastageType.objects.get_or_create(name=label)
        shops = Shop.objects.all()
        if options["shop_id"]:
            shops = shops.filter(pk=options["shop_id"])
        added_total = 0
        for shop in shops:
            added_total += import_industry_catalogues(shop, shop.industry_codes())
        self.stdout.write(
            self.style.SUCCESS(f"Catalogue verified ({added_total} missing starter item(s) added without overwriting prices).")
        )
