from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('myapp', '0001_initial')]
    operations = [migrations.AddField(
        model_name='workshop', name='previous_scheduled_date',
        field=models.DateField(blank=True, editable=False, null=True),
    )]
