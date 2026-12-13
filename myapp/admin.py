from datetime import timedelta

from django import forms
from django.contrib import admin, messages
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.db import transaction
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils import timezone

from .models import Workshop, Registration


class DateShiftForm(forms.Form):
    days = forms.IntegerField(min_value=1, max_value=365, label='Number of days',
        help_text='Enter a number of days between 1 and 365.',
        error_messages={'min_value': 'Enter a number of days between 1 and 365.',
                        'max_value': 'Enter a number of days between 1 and 365.'})


class RegistrationInline(admin.TabularInline):
    model = Registration
    extra = 0
    fields = ('registration_id', 'full_name', 'status', 'submitted_at')
    readonly_fields = ('registration_id', 'full_name', 'submitted_at')
    can_delete = False
    show_change_link = True

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Workshop)
class WorkshopAdmin(admin.ModelAdmin):
    list_display = ('code', 'title', 'scheduled_date', 'registration_open')
    search_fields = ('code', 'title')
    list_filter = ('registration_open',)
    ordering = ('code',)
    inlines = [RegistrationInline]
    readonly_fields = ('previous_scheduled_date',)
    actions = ('open_registration', 'close_registration', 'extend_date', 'advance_date')

    def save_model(self, request, obj, form, change):
        # Keep only the immediately previous date; this is not an audit history.
        if change and 'scheduled_date' in form.changed_data:
            obj.previous_scheduled_date = Workshop.objects.get(pk=obj.pk).scheduled_date
        super().save_model(request, obj, form, change)

    @admin.action(permissions=['change'], description='Open registration for selected workshops')
    def open_registration(self, request, queryset):
        count = queryset.filter(registration_open=False).update(registration_open=True)
        self.message_user(request, f'{count} workshop(s) opened.', messages.SUCCESS)

    @admin.action(permissions=['change'], description='Close registration for selected workshops')
    def close_registration(self, request, queryset):
        count = queryset.filter(registration_open=True).update(registration_open=False)
        self.message_user(request, f'{count} workshop(s) closed.', messages.SUCCESS)

    @admin.action(permissions=['change'], description='Extend scheduled date (later)')
    def extend_date(self, request, queryset):
        return self._shift_dates(request, queryset, 1, 'extend_date')

    @admin.action(permissions=['change'], description='Bring scheduled date forward (earlier)')
    def advance_date(self, request, queryset):
        return self._shift_dates(request, queryset, -1, 'advance_date')

    def _shift_dates(self, request, queryset, direction, action):
        form = DateShiftForm(request.POST if 'confirm_shift' in request.POST else None)
        if form.is_bound and form.is_valid():
            with transaction.atomic():
                selected = list(queryset.select_for_update())
                changes = []
                for workshop in selected:
                    try:
                        new_date = workshop.scheduled_date + timedelta(days=direction * form.cleaned_data['days'])
                    except OverflowError:
                        form.add_error('days', 'The resulting date is outside the supported range.')
                        break
                    if new_date < timezone.localdate():
                        form.add_error('days', 'The resulting date cannot be in the past. No dates changed.')
                        break
                    workshop.previous_scheduled_date = workshop.scheduled_date
                    workshop.scheduled_date = new_date
                    changes.append(workshop)
                if not form.errors:
                    Workshop.objects.bulk_update(changes, ['previous_scheduled_date', 'scheduled_date'])
                    self.message_user(request, f'{len(changes)} workshop date(s) changed. Registrations retained.', messages.SUCCESS)
                    return redirect(reverse('admin:myapp_workshop_changelist'))
        return TemplateResponse(request, 'admin/myapp/workshop/shift_dates.html', {
            **self.admin_site.each_context(request), 'opts': self.model._meta,
            'title': 'Extend scheduled dates' if direction == 1 else 'Bring scheduled dates forward',
            'form': form, 'workshops': queryset, 'action': action,
            'action_checkbox_name': ACTION_CHECKBOX_NAME,
        })


@admin.register(Registration)
class RegistrationAdmin(admin.ModelAdmin):
    list_display = ('registration_id', 'full_name', 'workshop', 'status', 'submitted_at')
    search_fields = ('registration_id', 'full_name', 'email')
    list_filter = ('workshop', 'status')
    readonly_fields = ('registration_id', 'submitted_at', 'workshop')
    ordering = ('-submitted_at',)
    actions = ('mark_pending', 'mark_confirmed', 'mark_cancelled')

    def has_add_permission(self, request):
        return False

    def _set_status(self, request, queryset, status):
        count = queryset.exclude(status=status).update(status=status)
        self.message_user(request, f'{count} registration(s) marked {status.label}.', messages.SUCCESS)

    @admin.action(permissions=['change'], description='Mark selected registrations as Pending')
    def mark_pending(self, request, queryset):
        self._set_status(request, queryset, Registration.Status.PENDING)

    @admin.action(permissions=['change'], description='Mark selected registrations as Confirmed')
    def mark_confirmed(self, request, queryset):
        self._set_status(request, queryset, Registration.Status.CONFIRMED)

    @admin.action(permissions=['change'], description='Mark selected registrations as Cancelled')
    def mark_cancelled(self, request, queryset):
        self._set_status(request, queryset, Registration.Status.CANCELLED)


