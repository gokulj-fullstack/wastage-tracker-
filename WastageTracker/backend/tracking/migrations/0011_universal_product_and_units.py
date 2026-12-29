from django.core.validators import MinValueValidator
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tracking", "0010_item_unit_choices"),
    ]

    operations = [
        migrations.AlterField(
            model_name="item",
            name="category",
            field=models.CharField(
                choices=[
                    ("vegetable", "Vegetables"),
                    ("fruit", "Fruits"),
                    ("leafy", "Leafy"),
                    ("grain", "Grains & Pulses"),
                    ("dairy", "Dairy & Eggs"),
                    ("bakery", "Bakery & Snacks"),
                    ("dry_fruit", "Dry Fruits & Nuts"),
                    ("spice", "Spices & Masala"),
                    ("meat_fish", "Meat & Fish"),
                    ("flower", "Flowers & Pooja"),
                    ("grocery", "Groceries"),
                    ("beverage", "Beverages"),
                    ("other", "Other products"),
                ],
                max_length=32,
            ),
        ),
        migrations.AlterField(
            model_name="item",
            name="unit",
            field=models.CharField(
                choices=[
                    ("kg", "kg"),
                    ("gram", "gram"),
                    ("litre", "litre"),
                    ("ml", "ml"),
                    ("piece", "piece"),
                    ("bunch", "bunch"),
                    ("packet", "packet"),
                    ("dozen", "dozen"),
                    ("half_dozen", "half_dozen"),
                    ("box", "box"),
                    ("carton", "carton"),
                    ("bag", "bag"),
                    ("sack", "sack"),
                    ("bottle", "bottle"),
                    ("tray", "tray"),
                    ("bundle", "bundle"),
                    ("custom", "custom"),
                ],
                default="kg",
                max_length=16,
            ),
        ),
        migrations.AddField(model_name="item", name="subcategory", field=models.CharField(blank=True, default="", max_length=100)),
        migrations.AddField(model_name="item", name="custom_unit_name", field=models.CharField(blank=True, default="", max_length=32)),
        migrations.AddField(model_name="item", name="base_unit", field=models.CharField(blank=True, default="", max_length=16)),
        migrations.AddField(model_name="item", name="conversion_factor", field=models.DecimalField(decimal_places=4, default=1, max_digits=12, validators=[MinValueValidator(0)])),
        migrations.AddField(model_name="item", name="min_stock_threshold", field=models.DecimalField(decimal_places=3, default=0, max_digits=12, validators=[MinValueValidator(0)])),
        migrations.AddField(model_name="item", name="preferred_supplier_id", field=models.IntegerField(blank=True, null=True)),
        migrations.AddField(model_name="item", name="tax_rate", field=models.DecimalField(decimal_places=2, default=0, max_digits=5, validators=[MinValueValidator(0)])),
        migrations.AddField(model_name="item", name="hsn_code", field=models.CharField(blank=True, default="", max_length=24)),
        migrations.AddField(model_name="item", name="storage_requirement", field=models.CharField(blank=True, default="", max_length=64)),
        migrations.AddField(model_name="item", name="industry_tag", field=models.CharField(blank=True, default="", max_length=40)),
    ]
