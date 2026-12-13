from django.contrib.admin import AdminSite
from .models import Workshop, Registration


class OperationsAdminSite(AdminSite):
    site_header = 'YourWorkshop | Operations Desk'
    site_title = 'YourWorkshop staff'
    index_title = 'Operations Desk'
    index_template = 'admin/operations_index.html'

    def index(self, request, extra_context=None):
        context = {}
        workshop_admin = self._registry[Workshop]
        registration_admin = self._registry[Registration]
        if workshop_admin.has_view_or_change_permission(request):
            workshops = workshop_admin.get_queryset(request)
            context['workshop_total'] = workshops.count()
            context['workshop_open'] = workshops.filter(registration_open=True).count()
            context['show_workshops'] = True
        if registration_admin.has_view_or_change_permission(request):
            registrations = registration_admin.get_queryset(request)
            context['registration_counts'] = [(status.label, registrations.filter(status=status).count())
                                               for status in Registration.Status]
            context['show_registrations'] = True
        return super().index(request, extra_context={**context, **(extra_context or {})})
