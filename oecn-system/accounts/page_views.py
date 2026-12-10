import re
from urllib.parse import parse_qs, urlencode, urlsplit

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET


def login_target(request):
    """Preserve supported workspace and document destinations after sign-in."""
    target = request.GET.get('next', '/app/')
    if not url_has_allowed_host_and_scheme(target, {request.get_host()}, require_https=request.is_secure()):
        return '/app/'
    parsed = urlsplit(target)
    if parsed.scheme and parsed.scheme != request.scheme:
        return '/app/'
    if (re.fullmatch(r'/app/api/documents/[1-9][0-9]*/download/', parsed.path)
            and not parsed.query and not parsed.fragment):
        return parsed.path
    if parsed.path != '/app/':
        return '/app/'
    product = parse_qs(parsed.query).get('product', [''])[0]
    if product and product.isascii() and product.isdecimal():
        return f'/app/?product={product}#inquiry-new'
    return '/app/#inquiry-new' if parsed.fragment == 'inquiry-new' else '/app/'


@require_GET
def login_page(request):
    target = login_target(request)
    if request.user.is_authenticated:
        return redirect(target)
    registered_email = request.session.pop('registration_complete_email', '')
    return render(request, 'accounts/auth.html', {'mode': 'login', 'login_target': target,
                                                  'registered_email': registered_email,
                                                  'registration_enabled': settings.REGISTRATION_EMAIL_MODE != 'disabled'})


@require_GET
def join_page(request):
    return render(request, 'accounts/auth.html', {'mode': 'join'})


@login_required
@require_GET
def password_page(request):
    return render(request, 'accounts/auth.html', {'mode': 'password'})


@require_GET
def register_page(request):
    if request.user.is_authenticated:
        return redirect('/app/')
    if settings.REGISTRATION_EMAIL_MODE == 'disabled':
        target = login_target(request)
        return redirect('/app/login/' + ('?' + urlencode({'next': target}) if target != '/app/' else ''))
    return render(request, 'accounts/register.html', {'login_target': login_target(request)})
