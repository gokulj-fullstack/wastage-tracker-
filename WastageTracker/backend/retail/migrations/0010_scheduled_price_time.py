from datetime import time
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("retail", "0009_scheduled_price"),
    ]

    operations = [
        migrations.AddField(
            model_name="scheduledprice",
            name="effective_time",
            field=models.TimeField(default=time(0, 0)),
        ),
    ]
