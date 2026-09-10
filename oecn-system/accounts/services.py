import hashlib
import secrets
from datetime import timedelta
from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone
from django.conf import settings
from accounts.models import Company, Invitation, Membership, User
from accounts.policies import current_user, require_admin
from events.services import queue_test_mail, record_event


def valid_email(email):
    if not isinstance(email, str) or len(email) > 254:
        raise ValidationError('email_invalid', code='email_invalid')
    email = email.strip().lower()
    try:
        email.encode('utf-8')
    except UnicodeError:
        raise ValidationError('email_invalid', code='email_invalid') from None
    validate_email(email)
    return email


def company_or_error(company_id):
    company = Company.objects.filter(pk=company_id).first()
    if company is None:
        raise ValidationError('company_invalid', code='company_invalid')
    return company


@transaction.atomic
def create_invitation(*, actor, email, role, company_id=None, reset=False):
    actor = require_admin(actor)
    email = valid_email(email)
    if role not in User.Role.values:
        raise ValidationError('role_invalid', code='role_invalid')
    company = company_or_error(company_id) if company_id is not None else None
    if (role == User.Role.CUSTOMER) != (company is not None):
        raise ValidationError('company_binding_invalid', code='company_binding_invalid')
    existing = User.objects.filter(email=email).first()
    if reset:
        if existing is None or not existing.is_active or existing.role != role:
            raise ValidationError('reset_binding_invalid', code='reset_binding_invalid')
        bound = Membership.objects.filter(user=existing).values_list('company_id', flat=True).first()
        if bound != company_id:
            raise ValidationError('reset_binding_invalid', code='reset_binding_invalid')
    elif existing:
        raise ValidationError('account_exists', code='account_exists')
    now = timezone.now()
    Invitation.objects.filter(email=email, consumed_at=None, revoked_at=None).update(revoked_at=now)
    token = secrets.token_urlsafe(32)
    invitation = Invitation.objects.create(
        email=email, role=role, company=company, token_digest=hashlib.sha256(token.encode()).hexdigest(),
        expires_at=now + timedelta(hours=72), created_by=actor, reset_user=existing if reset else None,
    )
    event = record_event(actor=actor, action='invitation.created', target=f'invitation:{invitation.pk}',
                         company=company, detail={'role': role, 'reset': reset},
                         event_key=f'invitation.created:{invitation.pk}')
    queue_test_mail(event=event, recipient=email, subject='OECN trial invitation',
                    body=f'Internal test only. Not sent.\n{getattr(settings, "PUBLIC_BASE_URL", "http://127.0.0.1:8877")}/app/join/#{token}\nExpires: {invitation.expires_at.isoformat()}')
    return invitation, token  # Shown once to the authenticated administrator; never logged.


def pending_invitation(token, email):
    if not isinstance(token, str) or not token.isascii() or not 20 <= len(token) <= 128:
        raise ValidationError('invitation_invalid', code='invitation_invalid')
    invite = Invitation.objects.filter(
        token_digest=hashlib.sha256(token.encode()).hexdigest(), email=email,
        expires_at__gt=timezone.now(), consumed_at=None, revoked_at=None,
    ).first()
    if invite is None:
        raise ValidationError('invitation_invalid', code='invitation_invalid')
    return invite


def accept_invitation(*, token, email, password):
    email = valid_email(email)
    invite = pending_invitation(token, email)
    if not isinstance(password, str) or len(password) > 128:
        raise ValidationError('password_invalid', code='password_invalid')
    validate_password(password, User(email=email))
    # Password hashing is intentionally outside the SQLite write lock.
    password_hash = make_password(password)
    with transaction.atomic():
        invite = pending_invitation(token, email)
        if invite.reset_user_id:
            user = User.objects.filter(pk=invite.reset_user_id, email=email, is_active=True).first()
            bound = Membership.objects.filter(user=user).values_list('company_id', flat=True).first()
            if user is None or user.role != invite.role or bound != invite.company_id:
                raise ValidationError('reset_binding_invalid', code='reset_binding_invalid')
            user.password = password_hash
            user.save(update_fields=['password'])
        else:
            if User.objects.filter(email=email).exists():
                raise ValidationError('invitation_invalid', code='invitation_invalid')
            user = User.objects.create(email=email, password=password_hash, role=invite.role,
                                       is_staff=invite.role == User.Role.ADMIN)
            if invite.company_id:
                Membership.objects.create(user=user, company_id=invite.company_id)
        invite.consumed_at = timezone.now()
        invite.save(update_fields=['consumed_at'])
        record_event(actor=user, action='invitation.accepted', target=f'account:{user.pk}',
                     company=invite.company, event_key=f'invitation.accepted:{invite.pk}')
        return user


@transaction.atomic
def link_member(*, actor, user_id, company_id):
    actor = require_admin(actor)
    user = User.objects.filter(pk=user_id, role=User.Role.CUSTOMER, is_active=True).first()
    if user is None:
        raise ValidationError('member_invalid', code='member_invalid')
    old_company_id = Membership.objects.filter(user=user).values_list('company_id', flat=True).first()
    if company_id is None:
        Membership.objects.filter(user=user).delete()
    else:
        company = company_or_error(company_id)
        Membership.objects.update_or_create(user=user, defaults={'company': company})
    Invitation.objects.filter(reset_user=user, consumed_at=None, revoked_at=None).update(revoked_at=timezone.now())
    record_event(actor=actor, action='membership.changed', target=f'account:{user.pk}',
                 detail={'previous_company': old_company_id, 'company': company_id})


@transaction.atomic
def assign_sales(*, actor, company_id, sales_id):
    actor = require_admin(actor)
    company = company_or_error(company_id)
    sales = None
    if sales_id is not None:
        sales = User.objects.filter(pk=sales_id, role=User.Role.SALES, is_active=True).first()
        if sales is None:
            raise ValidationError('sales_invalid', code='sales_invalid')
    old_sales_id = company.assigned_sales_id
    company.assigned_sales = sales
    company.save(update_fields=['assigned_sales'])
    record_event(actor=actor, action='company.sales_assigned', target=f'company:{company.pk}', company=company,
                 detail={'previous_sales': old_sales_id, 'sales': sales_id}, recipients=[sales] if sales else [])
    return company


def change_password(*, actor, old_password, new_password):
    actor = current_user(actor)
    if not isinstance(old_password, str) or len(old_password) > 128 or not actor.check_password(old_password):
        raise ValidationError('password_current_invalid', code='password_current_invalid')
    if not isinstance(new_password, str) or len(new_password) > 128:
        raise ValidationError('password_invalid', code='password_invalid')
    validate_password(new_password, actor)
    hashed = make_password(new_password)
    with transaction.atomic():
        fresh = current_user(actor)
        if fresh.password != actor.password:
            raise ValidationError('account_changed', code='account_changed')
        fresh.password = hashed
        fresh.save(update_fields=['password'])
        Invitation.objects.filter(reset_user=fresh, consumed_at=None, revoked_at=None).update(revoked_at=timezone.now())
        record_event(actor=fresh, action='account.password_changed', target=f'account:{fresh.pk}')
    return fresh


@transaction.atomic
def set_account_active(*, actor, user_id, active):
    actor = require_admin(actor)
    user = User.objects.filter(pk=user_id).first()
    if user is None or type(active) is not bool:
        raise ValidationError('account_invalid', code='account_invalid')
    if not active and user.role == User.Role.ADMIN and not User.objects.filter(role=User.Role.ADMIN, is_active=True).exclude(pk=user.pk).exists():
        raise ValidationError('last_admin_required', code='last_admin_required')
    if not active and user.pk == actor.pk:
        raise ValidationError('cannot_disable_self', code='cannot_disable_self')
    if user.is_active == active:
        return user
    user.is_active = active
    user.session_version += 1
    user.save(update_fields=['is_active', 'session_version'])
    if not active:
        Invitation.objects.filter(reset_user=user, consumed_at=None, revoked_at=None).update(revoked_at=timezone.now())
    record_event(actor=actor, action='account.enabled' if active else 'account.disabled', target=f'account:{user.pk}')
    return user


@transaction.atomic
def revoke_invitation(*, actor, invitation_id):
    actor = require_admin(actor)
    invite = Invitation.objects.filter(pk=invitation_id).first()
    if invite is None or invite.consumed_at:
        raise ValidationError('invitation_invalid', code='invitation_invalid')
    if invite.revoked_at is None:
        invite.revoked_at = timezone.now()
        invite.save(update_fields=['revoked_at'])
        record_event(actor=actor, action='invitation.revoked', target=f'invitation:{invite.pk}',
                     company=invite.company, event_key=f'invitation.revoked:{invite.pk}')
    return invite
