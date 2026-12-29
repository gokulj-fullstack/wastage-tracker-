from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("retail", "0006_document_voided_alter_salesreport_status"),
    ]

    operations = [
        migrations.AddField(
            model_name="stockbatch",
            name="batch_number",
            field=models.CharField(blank=True, default="", max_length=64),
        ),
        migrations.AddField(
            model_name="stockbatch",
            name="mfg_date",
            field=models.DateField(blank=True, null=True),
        ),
    ]
