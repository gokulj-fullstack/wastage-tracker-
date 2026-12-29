from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("tracking", "0003_cloud_storage")]
    operations = [migrations.AddField(model_name="item", name="icon_key", field=models.CharField(max_length=20, blank=True, default=""))]
