from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("ingredients", "0003_enable_pg_trgm"),
    ]

    operations = [
        migrations.AddField(
            model_name="ingredientgroup",
            name="keep_days",
            field=models.PositiveSmallIntegerField(default=14),
        ),
    ]
