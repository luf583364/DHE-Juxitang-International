from ipaddress import ip_address
from django.conf import settings
from django.http import HttpResponseForbidden


class LocalTrialMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            local = ip_address(request.META.get('REMOTE_ADDR', '')).is_loopback
        except ValueError:
            local = False
        hosts = {'127.0.0.1:8877', 'localhost:8877'}
        if settings.TESTING:
            hosts.add('testserver')
        if not local or request.get_host() not in hosts:
            return HttpResponseForbidden('Local trial only.')
        response = self.get_response(request)
        response['Cache-Control'] = 'no-store'
        response['X-Robots-Tag'] = 'noindex, nofollow, noarchive'
        response['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
        response['Content-Security-Policy'] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; connect-src 'self'; object-src 'none'; "
            "base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
        )
        return response
