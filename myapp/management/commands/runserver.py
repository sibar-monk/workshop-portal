"""Keep Django's local server convenient in assessment mode, never for hosting."""
from django.conf import settings
from django.contrib.staticfiles.management.commands.runserver import Command as StaticRunserver
from django.core.management.base import CommandError


class Command(StaticRunserver):
    def handle(self, *args, **options):
        if settings.IS_PRODUCTION:
            raise CommandError('Production mode requires a production application server and HTTPS. '
                               'Use assessment or development mode for localhost.')
        return super().handle(*args, **options)

    def get_handler(self, *args, **options):
        if settings.MODE == 'assessment':
            if self.addr not in {'127.0.0.1', '::1', 'localhost'}:
                raise CommandError('Assessment mode must bind to localhost only.')
            # Django's native static handler, even with DEBUG=False. Local only.
            options['insecure_serving'] = True
        return super().get_handler(*args, **options)
