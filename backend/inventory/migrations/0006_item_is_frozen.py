from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("inventory", "0005_event_completion"),
    ]

    operations = [
        migrations.AddField(
            model_name="inventoryitem",
            name="is_frozen",
            field=models.BooleanField(default=False),
        ),
    ]
