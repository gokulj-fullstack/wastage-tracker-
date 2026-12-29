from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tracking", "0009_item_regular_price"),
    ]

    operations = [
        migrations.AlterField(
            model_name="item",
            name="unit",
            field=models.CharField(
                choices=[
                    ("kg", "kg"),
                    ("gram", "gram"),
                    ("piece", "piece"),
                    ("bunch", "bunch"),
                    ("packet", "packet"),
                    ("dozen", "dozen"),
                ],
                default="kg",
                max_length=8,
            ),
        ),
    ]
