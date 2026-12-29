from django.db import migrations
from tracking.catalogue import CATALOGUE, TYPES, PIECE_ITEMS

def seed(apps, schema_editor):
    Type = apps.get_model("tracking", "WastageType")
    Item = apps.get_model("tracking", "Item")
    Shop = apps.get_model("accounts", "Shop")
    for label in TYPES:
        Type.objects.get_or_create(name=label)
    for shop in Shop.objects.all().iterator():
        Item.objects.bulk_create([Item(shop_id=shop.pk, name_en=en, name_ta=ta, category=cat,
                                     unit="piece" if en in PIECE_ITEMS else "kg")
                                  for cat, entries in CATALOGUE.items() for en, ta in entries],
                                 ignore_conflicts=True)
class Migration(migrations.Migration):
    dependencies = [("tracking", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
