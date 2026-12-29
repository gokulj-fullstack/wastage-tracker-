from django.db import migrations
from django.utils import timezone

def seed(apps,schema_editor):
    Balance=apps.get_model("retail","Balance")
    Batch=apps.get_model("retail","StockBatch")
    for b in Balance.objects.filter(quantity__gt=0).iterator():
        Batch.objects.create(shop_id=b.shop_id,item_id=b.item_id,acquired=timezone.localdate(),source="legacy",reference="migration-opening",initial=b.quantity,remaining=b.quantity,cost=b.average_cost)

class Migration(migrations.Migration):
    dependencies=[("retail","0003_device_sales_enabled_document_source_line_cost_total_and_more")]
    operations=[migrations.RunPython(seed,migrations.RunPython.noop)]
