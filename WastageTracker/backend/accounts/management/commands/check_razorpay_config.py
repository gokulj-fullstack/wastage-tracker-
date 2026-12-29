"""Check local configuration only. Never contacts the payment provider."""
from django.conf import settings
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Show which Razorpay settings are present, without revealing credentials."

    def handle(self, *args, **options):
        key = settings.RAZORPAY_KEY_ID
        mode = ("test" if key.startswith("rzp_test_") else
                "live" if key.startswith("rzp_live_") else "unknown/not configured")
        self.stdout.write(f"Razorpay key mode: {mode}")
        checks = {
            "API key ID": bool(key),
            "API secret": bool(settings.RAZORPAY_KEY_SECRET),
            "Monthly plan": bool(settings.RAZORPAY_MONTHLY_PLAN_ID or settings.RAZORPAY_PLAN_ID),
            "Yearly plan": bool(settings.RAZORPAY_YEARLY_PLAN_ID),
            "Webhook secret": bool(settings.RAZORPAY_WEBHOOK_SECRET),
        }
        for label, present in checks.items():
            self.stdout.write(f"{label}: {'present' if present else 'missing'}")
        self.stdout.write("Local presence check only; provider validity and checkout are not verified.")
