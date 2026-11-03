from django.db import migrations, models

TABLE = "career_offer"
COLUMN = "pto_rollover_from_year"


def add_column(apps, schema_editor):
    exists = "IF NOT EXISTS " if schema_editor.connection.vendor == "postgresql" else ""
    schema_editor.execute(
        f"ALTER TABLE {TABLE} ADD COLUMN {exists}{COLUMN} smallint NOT NULL DEFAULT 0"
    )
    year = "EXTRACT(YEAR FROM CURRENT_DATE) + 1"
    if schema_editor.connection.vendor != "postgresql":
        year = "CAST(STRFTIME('%Y', 'now') AS INTEGER) + 1"
    # A role already rolling over adopts the new rule, so the year in progress stops changing.
    schema_editor.execute(
        f"UPDATE {TABLE} SET {COLUMN} = {year} WHERE pto_rollover_enabled"
    )


def drop_column(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(f"ALTER TABLE {TABLE} DROP COLUMN IF EXISTS {COLUMN}")


class Migration(migrations.Migration):

    dependencies = [
        ('career', '0012_offer_pto_rollover_enabled'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[migrations.RunPython(add_column, drop_column)],
            state_operations=[
                migrations.AddField(
                    model_name='offer',
                    name='pto_rollover_from_year',
                    field=models.PositiveSmallIntegerField(
                        default=0,
                        help_text='First year the carry lands in. 0 carries with no restriction.',
                    ),
                ),
            ],
        ),
    ]
