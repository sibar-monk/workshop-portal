from django.contrib.admin.apps import AdminConfig


class PortalAdminConfig(AdminConfig):
    default_site = 'myapp.admin_site.OperationsAdminSite'
