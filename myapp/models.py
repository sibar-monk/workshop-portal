from django.db import models
import secrets


class Workshop(models.Model):
    code = models.CharField(max_length=20, unique=True)
    title = models.CharField(max_length=200)
    description = models.TextField()
    duration = models.CharField(max_length=50)
    venue = models.CharField(max_length=200)
    scheduled_date = models.DateField()
    registration_open = models.BooleanField(default=True)
    previous_scheduled_date = models.DateField(null=True, blank=True, editable=False)

    def __str__(self):
        return f"{self.code} - {self.title}"


def generate_registration_id():
    while True:
        code = "REG-" + secrets.token_hex(4).upper()
        if not Registration.objects.filter(registration_id=code).exists():
            return code


class Registration(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"

    full_name = models.CharField(max_length=200)
    email = models.EmailField()
    phone = models.CharField(max_length=30)
    workshop = models.ForeignKey(Workshop, on_delete=models.PROTECT)
    message = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices,
                              default=Status.PENDING)
    submitted_at = models.DateTimeField(auto_now_add=True)
    registration_id = models.CharField(max_length=12, unique=True,
                                       default=generate_registration_id,
                                       editable=False)

    def __str__(self):
        return f"{self.registration_id} - {self.full_name}"
