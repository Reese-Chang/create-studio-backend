from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("content", "0007_serviceitem_url"),
    ]

    operations = [
        migrations.AddField(
            model_name="serviceitem",
            name="category",
            field=models.CharField(
                choices=[("powder-brows", "霧眉"), ("hairline", "髮際線")],
                default="powder-brows",
                max_length=50,
                verbose_name="服務分類",
            ),
        ),
    ]
