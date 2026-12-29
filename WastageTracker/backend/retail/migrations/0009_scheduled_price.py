from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("tracking", "0011_universal_product_and_units"),
        ("retail", "0008_line_unit_and_batch_index"),
    ]

    operations = [
        migrations.CreateModel(
            name="ScheduledPrice",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("effective_date", models.DateField()),
                ("cost_price", models.DecimalField(blank=True, decimal_places=2, max_digits=10, null=True)),
                ("regular_price", models.DecimalField(blank=True, decimal_places=2, max_digits=10, null=True)),
                ("selling_price", models.DecimalField(decimal_places=2, max_digits=10)),
                ("status", models.CharField(choices=[("pending", "Pending"), ("applied", "Applied"), ("cancelled", "Cancelled")], default="pending", max_length=12)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("applied_at", models.DateTimeField(blank=True, null=True)),
                ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ("item", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="tracking.item")),
                ("shop", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="accounts.shop")),
            ],
            options={
                "indexes": [models.Index(fields=["shop", "status", "effective_date"], name="retail_sche_shop_id_st_idx")],
            },
        ),
    ]
