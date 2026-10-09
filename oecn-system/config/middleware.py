from ipaddress import ip_address
from django.conf import settings
from django.http import HttpResponseForbidden


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.get_host()  # Validate the host even for views that never read it.
        response = self.get_response(request)
        existing_cache = response.get('Cache-Control', '')
        response['Cache-Control'] = existing_cache if 'no-store' in existing_cache else 'no-store'
        response['X-Robots-Tag'] = 'noindex, nofollow, noarchive'
        response['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
        frame_ancestors = "'self'" if response.get('X-Frame-Options') == 'SAMEORIGIN' else "'none'"
        policy = response.get('Content-Security-Policy') or (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; connect-src 'self'; object-src 'none'; "
            "base-uri 'self'; form-action 'self'"
        )
        response['Content-Security-Policy'] = policy if 'frame-ancestors' in policy else policy + f'; frame-ancestors {frame_ancestors}'
        return response


class LocalTrialMiddleware(SecurityHeadersMiddleware):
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
        return super().__call__(request)
