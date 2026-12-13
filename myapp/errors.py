"""Branded HTTP error responses without bypassing Django security checks."""
from django.conf import settings
from django.shortcuts import render
from django.views.csrf import csrf_failure as django_csrf_failure
from django.views.decorators.cache import never_cache


@never_cache
def csrf_failure(request, reason=''):
    """Keep diagnostics in development; provide a safe fresh-form link otherwise."""
    if settings.DEBUG:
        return django_csrf_failure(request, reason=reason)
    # Use known route names, never an untrusted redirect or submitted form data.
    match = request.resolver_match
    fallback = 'admin:index' if match and match.namespace == 'admin' else 'myapp:home'
    retry = {
        'myapp:registration_status': 'myapp:registration_status',
        'myapp:register': 'myapp:register',
        'admin:login': 'admin:login',
    }.get(match.view_name if match else '', fallback)
    return render(request, 'csrf_failure.html', {'retry_route': retry}, status=403)


class BrandedMethodNotAllowedMiddleware:
    """Brand HTML 405 responses while retaining their original status and Allow header."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if (not settings.DEBUG and response.status_code == 405
                and not response.streaming
                and response.headers.get('Content-Type', '').startswith('text/html')):
            page = render(request, '405.html', status=405)
            response.content = page.content
            # CommonMiddleware calculates the new length on its way out.
            if 'Content-Length' in response:
                del response['Content-Length']
        return response
