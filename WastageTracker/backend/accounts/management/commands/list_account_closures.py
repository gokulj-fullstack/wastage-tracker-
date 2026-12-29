from django.core.management.base import BaseCommand
from accounts.models import User
class Command(BaseCommand):
    help="List retained account closure/deletion requests for authorized operator review (no personal contact details)."
    def handle(self,*args,**options):
        for user in User.objects.filter(deletion_requested_at__isnull=False).select_related("shop").order_by("deletion_requested_at","pk"):
            self.stdout.write(f"shop_id={user.shop_id} user_id={user.pk} role={user.role} requested={user.deletion_requested_at.isoformat()} shop_closed={bool(user.shop.closed_at)}")
