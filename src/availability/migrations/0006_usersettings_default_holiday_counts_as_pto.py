from django.db import migrations, models

# Nile refuses the DROP DEFAULT that AddField emits, so the column is added by hand.
ADD_COLUMN = """
ALTER TABLE availability_usersettings
    ADD COLUMN IF NOT EXISTS default_holiday_counts_as_pto boolean NOT NULL DEFAULT true;
"""

DROP_COLUMN = """
ALTER TABLE availability_usersettings DROP COLUMN IF EXISTS default_holiday_counts_as_pto;
"""


class Migration(migrations.Migration):

    dependencies = [
        ('availability', '0005_drop_federal_holiday_columns'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[migrations.RunSQL(ADD_COLUMN, DROP_COLUMN)],
            state_operations=[
                migrations.AddField(
                    model_name='usersettings',
                    name='default_holiday_counts_as_pto',
                    field=models.BooleanField(
                        default=True,
                        help_text='Whether time off with no holiday tab charges the PTO allowance',
                    ),
                ),
            ],
        ),
    ]
