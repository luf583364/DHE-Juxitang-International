from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET


@require_GET
def login_page(request):
    if request.user.is_authenticated:
        return redirect('/app/')
    return render(request, 'accounts/auth.html', {'mode': 'login'})


@require_GET
def join_page(request):
    return render(request, 'accounts/auth.html', {'mode': 'join'})


@login_required
@require_GET
def password_page(request):
    return render(request, 'accounts/auth.html', {'mode': 'password'})
