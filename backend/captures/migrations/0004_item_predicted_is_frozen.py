from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("captures", "0003_capture_hash_and_is_food"),
    ]

    operations = [
        migrations.AddField(
            model_name="captureitem",
            name="predicted_is_frozen",
            field=models.BooleanField(default=False),
        ),
    ]
