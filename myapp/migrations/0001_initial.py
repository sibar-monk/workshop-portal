from django.db import migrations, models
import django.db.models.deletion
import myapp.models


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name="Workshop",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("code", models.CharField(max_length=20, unique=True)),
                ("title", models.CharField(max_length=200)),
                ("description", models.TextField()),
                ("duration", models.CharField(max_length=50)),
                ("venue", models.CharField(max_length=200)),
                ("scheduled_date", models.DateField()),
                ("registration_open", models.BooleanField(default=True)),
            ],
        ),
        migrations.CreateModel(
            name="Registration",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("full_name", models.CharField(max_length=200)),
                ("email", models.EmailField(max_length=254)),
                ("phone", models.CharField(max_length=30)),
                ("message", models.TextField(blank=True)),
                ("status", models.CharField(choices=[("pending", "Pending"), ("confirmed", "Confirmed"), ("cancelled", "Cancelled")], default="pending", max_length=10)),
                ("submitted_at", models.DateTimeField(auto_now_add=True)),
                ("registration_id", models.CharField(default=myapp.models.generate_registration_id, editable=False, max_length=12, unique=True)),
                ("workshop", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="myapp.workshop")),
            ],
        ),
    ]
