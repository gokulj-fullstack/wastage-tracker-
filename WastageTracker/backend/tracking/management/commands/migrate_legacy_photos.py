"""Copy legacy private S3/local photos to a verified shop Cloudinary connection."""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from tracking.cloud_storage import active_connection, upload
from tracking.models import Item, Wastage
from tracking.photos import s3_client


class Command(BaseCommand):
    help = "Copy a shop's legacy photos to its Cloudinary account; never delete originals."

    def add_arguments(self, parser):
        parser.add_argument("--shop-id", type=int, required=True)
        parser.add_argument("--execute", action="store_true", help="Perform verified copies; default is dry run")

    def handle(self, *args, **options):
        shop_id = options["shop_id"]
        connection = active_connection(shop_id)
        if not connection:
            raise CommandError("This shop has no active Cloudinary connection.")
        count = 0
        for model, field, section in ((Item, "photo", "products"), (Wastage, "photo_key", "wastage")):
            rows = model.objects.filter(shop_id=shop_id, photo_connection__isnull=True).exclude(**{field: ""}).order_by("pk")
            for obj in rows.iterator():
                old_key = getattr(obj, field)
                count += 1
                if not options["execute"]:
                    continue
                if settings.PHOTO_BUCKET:
                    try:
                        data = s3_client().get_object(Bucket=settings.PHOTO_BUCKET, Key=old_key)["Body"].read()
                    except Exception as exc:
                        raise CommandError(f"Cannot read legacy photo for {model.__name__} {obj.pk}.") from exc
                elif settings.DEBUG:
                    path = (settings.PRIVATE_PHOTO_ROOT / old_key).resolve()
                    root = settings.PRIVATE_PHOTO_ROOT.resolve()
                    if root not in path.parents:
                        raise CommandError("Invalid legacy photo path.")
                    try:
                        data = path.read_bytes()
                    except OSError as exc:
                        raise CommandError(f"Cannot read legacy photo for {model.__name__} {obj.pk}.") from exc
                else:
                    raise CommandError("Legacy photo storage is not configured.")
                public_id = f"wastage-tracker/{shop_id}/{section}/{obj.pk}"
                upload(connection, data, public_id)
                with transaction.atomic():
                    changed = model.objects.filter(pk=obj.pk, shop_id=shop_id, photo_connection__isnull=True, **{field: old_key}).update(
                        **{field: public_id, "photo_connection": connection})
                if not changed:
                    raise CommandError(f"Photo reference changed during migration for {model.__name__} {obj.pk}.")
        self.stdout.write(f"{'Migrated' if options['execute'] else 'Found'} {count} legacy photos for shop {shop_id}. Originals retained.")
