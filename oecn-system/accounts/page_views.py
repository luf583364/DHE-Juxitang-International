from urllib.parse import parse_qs, urlsplit

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET


def login_target(request):
    """Restore only supported workspace destinations, for both login paths."""
    target = request.GET.get('next', '/app/')
    if not url_has_allowed_host_and_scheme(target, {request.get_host()}, require_https=request.is_secure()):
        return '/app/'
    parsed = urlsplit(target)
    if parsed.path != '/app/' or (parsed.scheme and parsed.scheme != request.scheme):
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
    return render(request, 'accounts/auth.html', {'mode': 'login', 'login_target': target})


@require_GET
def join_page(request):
    return render(request, 'accounts/auth.html', {'mode': 'join'})


@login_required
@require_GET
def password_page(request):
    return render(request, 'accounts/auth.html', {'mode': 'password'})
