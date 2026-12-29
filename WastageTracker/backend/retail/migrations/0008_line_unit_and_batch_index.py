from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("retail", "0007_batch_number_mfg_date"),
    ]

    operations = [
        migrations.AlterField(
            model_name="line",
            name="unit",
            field=models.CharField(max_length=16),
        ),
        migrations.AddIndex(
            model_name="stockbatch",
            index=models.Index(fields=["shop", "expiry"], name="retail_stoc_shop_ex_idx"),
        ),
    ]
