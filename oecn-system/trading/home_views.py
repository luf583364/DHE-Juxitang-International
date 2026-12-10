from django.conf import settings
from django.shortcuts import render


def home(request):
    return render(request, 'home.html', {
        'registration_enabled': settings.REGISTRATION_EMAIL_MODE != 'disabled',
    })
