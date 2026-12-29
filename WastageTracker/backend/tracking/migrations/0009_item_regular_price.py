from django.core.validators import MinValueValidator
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tracking", "0008_subscription_plan_code"),
    ]

    operations = [
        migrations.AddField(
            model_name="item",
            name="regular_price",
            field=models.DecimalField(decimal_places=2, default=0, max_digits=10, validators=[MinValueValidator(0)]),
        ),
    ]
