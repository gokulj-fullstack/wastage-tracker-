from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):
    dependencies = [("tracking", "0002_seed_catalogue")]

    operations = [
        migrations.CreateModel(
            name="CloudStorageConnection",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("cloud_name", models.CharField(max_length=100)),
                ("api_key_encrypted", models.TextField()),
                ("api_secret_encrypted", models.TextField()),
                ("active", models.BooleanField(default=True)),
                ("verified_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("shop", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="cloud_connections", to="accounts.shop")),
            ],
            options={"indexes": [models.Index(fields=["shop", "active"], name="tracking_cl_shop_id_3c9145_idx")]},
        ),
        migrations.AddField(model_name="item", name="photo_connection", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="product_photos", to="tracking.cloudstorageconnection")),
        migrations.AddField(model_name="wastage", name="photo_connection", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="proof_photos", to="tracking.cloudstorageconnection")),
    ]
