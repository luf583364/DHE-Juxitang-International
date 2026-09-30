from datetime import timedelta
import hashlib
import hmac
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.utils import timezone
from config.api import endpoint, payload
from accounts.models import Invitation, LoginThrottle, User
from accounts.policies import companies_for, current_user, require_admin, require_company
from accounts.services import accept_invitation, assign_sales, change_password, create_invitation, link_member, set_account_active, revoke_invitation


def user_data(user):
    return {'id': user.pk, 'email': user.email, 'role': user.role, 'language': user.language, 'full_name':user.full_name, 'country':user.country, 'mobile':user.mobile, 'self_registered':user.self_registered}


@endpoint('GET', public=True)
def session_info(request):
    user = current_user(request.user) if request.user.is_authenticated else None
    return JsonResponse({'user': user_data(user) if user else None, 'csrf_token': get_token(request)})


def throttle_key(value):
    return hmac.new(settings.SECRET_KEY.encode(), value.encode(), hashlib.sha256).hexdigest()


@transaction.atomic
def permit_attempt(email, address):
    now = timezone.now()
    counters = []
    for value, limit in [('email:' + email, 5), ('ip:' + address, 30)]:
        counter, _ = LoginThrottle.objects.get_or_create(key=throttle_key(value), defaults={'window_start': now})
        if counter.window_start <= now - timedelta(minutes=15):
            counter.window_start, counter.attempts = now, 0
        if counter.attempts >= limit:
            return False
        counters.append(counter)
    for counter in counters:
        counter.attempts += 1
        counter.save(update_fields=['attempts', 'window_start'])
    return True


@endpoint('POST', public=True)
def login_user(request):
    data = payload(request, ['email', 'password'], ['email', 'password'])
    email, password = data['email'], data['password']
    if not isinstance(email, str) or len(email) > 254 or not isinstance(password, str) or len(password) > 128:
        raise ValidationError('invalid_credentials', code='invalid_credentials')
    email = email.strip().lower()
    if not permit_attempt(email, request.META['REMOTE_ADDR']):
        response = JsonResponse({'error': 'too_many_attempts'}, status=429)
        response['Retry-After'] = '900'
        return response
    user = authenticate(request, email=email, password=password)
    if user is None:
        return JsonResponse({'error': 'invalid_credentials'}, status=400)
    LoginThrottle.objects.filter(key=throttle_key('email:' + email)).delete()
    login(request, user)
    return JsonResponse({'user': user_data(user), 'csrf_token': get_token(request)})


@endpoint('POST')
def logout_user(request):
    logout(request)
    return JsonResponse({'ok': True})


@endpoint('GET', 'POST')
def invitations(request):
    if request.method == 'GET':
        require_admin(request.user)
        return JsonResponse({'invitations': list(Invitation.objects.order_by('-id').values(
            'id', 'email', 'role', 'company_id', 'expires_at', 'consumed_at', 'revoked_at'))})
    data = payload(request, ['email', 'role', 'company_id', 'reset'], ['email', 'role'])
    for name in ['company_id']:
        if data.get(name) is not None and (type(data[name]) is not int or data[name] <= 0):
            raise ValidationError('invalid_fields', code='invalid_fields')
    if 'reset' in data and type(data['reset']) is not bool:
        raise ValidationError('invalid_fields', code='invalid_fields')
    invite, token = create_invitation(actor=request.user, **data)
    return JsonResponse({'id': invite.pk, 'token': token, 'email': invite.email,
                         'expires_at': invite.expires_at.isoformat()}, status=201)


@endpoint('POST', public=True)
def accept(request):
    data = payload(request, ['token', 'email', 'password'], ['token', 'email', 'password'])
    address = request.META['REMOTE_ADDR']
    if not permit_attempt('invite:' + address, address):
        return JsonResponse({'error': 'too_many_attempts'}, status=429)
    user = accept_invitation(**data)
    return JsonResponse({'user': user_data(user)}, status=201)


@endpoint('POST')
def password(request):
    data = payload(request, ['old_password', 'new_password'], ['old_password', 'new_password'])
    change_password(actor=request.user, **data)
    logout(request)  # All sessions must re-authenticate after a password change.
    return JsonResponse({'ok': True})


@endpoint('POST')
def member_link(request):
    data = payload(request, ['user_id', 'company_id'], ['user_id', 'company_id'])
    if type(data['user_id']) is not int or (data['company_id'] is not None and type(data['company_id']) is not int):
        raise ValidationError('invalid_fields', code='invalid_fields')
    link_member(actor=request.user, **data)
    return JsonResponse({'ok': True})


@endpoint('POST')
def sales_assignment(request, company_id):
    data = payload(request, ['sales_id'], ['sales_id'])
    if data['sales_id'] is not None and type(data['sales_id']) is not int:
        raise ValidationError('invalid_fields', code='invalid_fields')
    assign_sales(actor=request.user, company_id=company_id, **data)
    return JsonResponse({'ok': True})


@endpoint('GET')
def accounts_list(request):
    require_admin(request.user)
    return JsonResponse({'users': list(User.objects.order_by('id').values('id', 'email', 'role', 'is_active', 'membership__company_id'))})


@endpoint('POST')
def account_status(request, user_id):
    data = payload(request, ['active'], ['active'])
    set_account_active(actor=request.user, user_id=user_id, active=data['active'])
    return JsonResponse({'ok': True})


@endpoint('POST')
def invitation_revoke(request, invitation_id):
    revoke_invitation(actor=request.user, invitation_id=invitation_id)
    return JsonResponse({'ok': True})
