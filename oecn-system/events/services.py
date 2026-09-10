import json

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction

from accounts.models import User
from accounts.policies import current_user, require_company
from events.models import AuditEvent, Notification, TestMail


def _safe_detail(detail):
    """Reject credential-shaped fields; callers supply summaries, never request bodies."""
    if isinstance(detail, dict):
        for key, value in detail.items():
            normalized = str(key).lower().replace('-', '_')
            if any(word in normalized for word in ('password', 'token', 'secret', 'cookie', 'authorization')):
                raise ValidationError('unsafe_audit_detail', code='unsafe_audit_detail')
            _safe_detail(value)
    elif isinstance(detail, list):
        for value in detail:
            _safe_detail(value)


@transaction.atomic
def queue_test_mail(*, event, recipient, subject, body):
    """Invitation URLs belong here, not in audit detail, notifications, or logs."""
    recipient = recipient.email if isinstance(recipient, User) else recipient
    if not isinstance(recipient, str) or not isinstance(subject, str) or not isinstance(body, str):
        raise ValidationError('invalid_test_mail', code='invalid_test_mail')
    recipient = recipient.strip().lower()
    validate_email(recipient)
    if not subject or len(subject) > 200 or len(body) > 65536 or '\n' in subject or '\r' in subject:
        raise ValidationError('invalid_test_mail', code='invalid_test_mail')
    mail, _ = TestMail.objects.get_or_create(event=event, recipient=recipient,
                                            defaults={'subject': subject, 'body': body})
    return mail


@transaction.atomic
def record_event(*, actor, action, target, company=None, version=None, detail=None,
                 recipients=(), event_key=None):
    actor = current_user(actor)
    if company is not None:
        company = require_company(actor, company.pk)
    detail = {} if detail is None else detail
    if not isinstance(detail, dict):
        raise ValidationError('invalid_audit_detail', code='invalid_audit_detail')
    _safe_detail(detail)
    try:
        encoded = json.dumps(detail, allow_nan=False)
    except (TypeError, ValueError):
        raise ValidationError('invalid_audit_detail', code='invalid_audit_detail') from None
    if len(encoded) > 8192:
        raise ValidationError('audit_detail_too_large', code='audit_detail_too_large')
    event = AuditEvent(actor=actor, action=action, target=target, company=company, version=version,
                       detail=detail, event_key=event_key or None)
    event.full_clean(validate_unique=False)
    if event.event_key:
        event, created = AuditEvent.objects.get_or_create(event_key=event.event_key, defaults={
            'actor': actor, 'action': action, 'target': target, 'company': company,
            'version': version, 'detail': detail,
        })
        if not created:
            identity = (action, target, company.pk if company else None, version)
            if (event.action, event.target, event.company_id, event.version) != identity:
                raise ValidationError('event_key_conflict', code='event_key_conflict')
            return event
    else:
        event.save()
    recipient_ids = {user.pk for user in recipients}
    for recipient in User.objects.filter(pk__in=recipient_ids, is_active=True):
        if company is not None:
            require_company(recipient, company.pk)
        Notification.objects.create(event=event, recipient=recipient)
        queue_test_mail(event=event, recipient=recipient, subject=action,
                        body=f'{action}\n{target}\nOpen the trial system to view this update.')
    return event
