from django import forms
from django.conf import settings
import re
from .models import Registration, Workshop


# Format validation only; this does not verify ownership or reachability.
PHONE_PATTERN = r"\+?[0-9]+(?:[ -][0-9]+)*"
PHONE_ERROR = "Enter a valid phone number (7 to 15 digits, optional +, spaces or hyphens)."


class RegistrationForm(forms.ModelForm):
    class Meta:
        model = Registration
        fields = ["full_name", "email", "phone", "workshop", "message"]
        widgets = {"message": forms.Textarea(attrs={"rows": 3}),
                   "phone": forms.TextInput(attrs={"type": "tel", "autocomplete": "tel",
                       "data-phone-pattern": PHONE_PATTERN, "data-phone-error": PHONE_ERROR})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["workshop"].queryset = Workshop.objects.filter(
            registration_open=True).order_by("code")
        self.fields["workshop"].error_messages["invalid_choice"] = (
            "Select an open workshop. The selected workshop is closed or does not exist.")
        self.fields["message"].label = "Message (optional)"
        self.fields["phone"].help_text = "Example: 01712345678 or +8801712345678."

    def clean_phone(self):
        phone = self.cleaned_data["phone"]
        digits = len(re.sub(r"[^0-9]", "", phone))
        if not re.fullmatch(PHONE_PATTERN, phone) or not 7 <= digits <= 15:
            raise forms.ValidationError(PHONE_ERROR)
        return phone

    def clean_workshop(self):
        workshop = self.cleaned_data["workshop"]
        if not Workshop.objects.filter(pk=workshop.pk, registration_open=True).exists():
            raise forms.ValidationError("Registration for this workshop is closed.")
        return workshop


class RegistrationStatusForm(forms.Form):
    registration_id = forms.CharField(
        label="Registration ID", max_length=12,
        widget=forms.TextInput(attrs={"placeholder": "REG-A7C9D2F1"}),
        error_messages={"required": "Enter your registration ID.",
                        "max_length": "Use the format REG- followed by 8 hexadecimal characters."})

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if settings.STATUS_EMAIL_REQUIRED:
            self.fields['email'] = forms.EmailField(
                label='Email used for registration', max_length=254,
                error_messages={'required': 'Enter the email used for registration.'})

    def clean_registration_id(self):
        code = self.cleaned_data["registration_id"].upper()
        if not re.fullmatch(r"REG-[0-9A-F]{8}", code):
            raise forms.ValidationError("Use the format REG- followed by 8 hexadecimal characters.")
        return code
