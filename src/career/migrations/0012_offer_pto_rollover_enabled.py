from django.db import migrations, models

TABLE = "career_offer"
COLUMN = "pto_rollover_enabled"


def add_column(apps, schema_editor):
    exists = "IF NOT EXISTS " if schema_editor.connection.vendor == "postgresql" else ""
    schema_editor.execute(
        f"ALTER TABLE {TABLE} ADD COLUMN {exists}{COLUMN} boolean NOT NULL DEFAULT false"
    )
    # A cap was the only way to carry days before this flag, so those roles already roll over.
    schema_editor.execute(
        f"UPDATE {TABLE} SET {COLUMN} = true WHERE pto_rollover_max_days > 0"
    )


def drop_column(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(f"ALTER TABLE {TABLE} DROP COLUMN IF EXISTS {COLUMN}")


class Migration(migrations.Migration):

    dependencies = [
        ('career', '0011_offer_equity_vesting_stopped_on'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[migrations.RunPython(add_column, drop_column)],
            state_operations=[
                migrations.AddField(
                    model_name='offer',
                    name='pto_rollover_enabled',
                    field=models.BooleanField(
                        default=False,
                        help_text='Carry the year-end balance into next year, a shortfall included',
                    ),
                ),
                migrations.AlterField(
                    model_name='offer',
                    name='pto_rollover_max_days',
                    field=models.PositiveSmallIntegerField(
                        default=0,
                        help_text='Ceiling on the unused days that carry. 0 means no ceiling.',
                    ),
                ),
            ],
        ),
    ]
