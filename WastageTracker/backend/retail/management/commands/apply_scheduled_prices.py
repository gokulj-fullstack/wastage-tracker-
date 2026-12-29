from django.core.management.base import BaseCommand
from accounts.models import Shop
from retail.price_schedule import apply_due_scheduled_prices


class Command(BaseCommand):
    help = "Apply any pending scheduled price changes whose effective date has arrived."

    def handle(self, *args, **options):
        total = 0
        for shop_id in Shop.objects.values_list("id", flat=True):
            total += apply_due_scheduled_prices(shop_id)
        self.stdout.write(self.style.SUCCESS(f"Applied {total} scheduled price change(s)."))
