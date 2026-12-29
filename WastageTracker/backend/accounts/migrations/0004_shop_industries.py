from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0003_shop_closed_at_user_deletion_requested_at_and_more"),
    ]

    operations = [
        migrations.CreateModel(
            name="ShopIndustry",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("code", models.CharField(max_length=40)),
                ("is_primary", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("shop", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="industries", to="accounts.shop")),
            ],
            options={
                "indexes": [models.Index(fields=["shop", "is_primary"], name="accounts_sh_shop_id_19c4af_idx")],
                "constraints": [models.UniqueConstraint(fields=("shop", "code"), name="unique_shop_industry_code")],
            },
        ),
        migrations.CreateModel(
            name="ShopPersonalization",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("dashboard_widgets", models.JSONField(default=list)),
                ("enabled_automations", models.JSONField(default=list)),
                ("expiry_alert_days", models.PositiveIntegerField(default=3)),
                ("label_preference", models.CharField(default="price_a4", max_length=24)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("shop", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="personalization", to="accounts.shop")),
            ],
        ),
    ]
