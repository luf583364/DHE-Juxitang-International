from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone

from accounts.policies import companies_for, current_user, require_admin
from config.api import endpoint
from events.models import AuditEvent, Notification, TestMail


def _notifications(actor):
    actor = current_user(actor)
    return Notification.objects.filter(recipient=actor).filter(
        Q(event__company__isnull=True) | Q(event__company__in=companies_for(actor)))


def _page(request, queryset):
    cursor = request.GET.get('before')
    if cursor is not None:
        if not cursor.isascii() or not cursor.isdecimal() or len(cursor) > 18 or int(cursor) < 1:
            raise ValidationError('invalid_cursor', code='invalid_cursor')
        queryset = queryset.filter(pk__lt=int(cursor))
    rows = list(queryset[:101])
    return rows[:100], rows[99].pk if len(rows) > 100 else None


@endpoint('GET')
def notifications(request):
    queryset = _notifications(request.user).select_related('event', 'event__company')
    rows, next_cursor = _page(request, queryset)
    items = [{'id': row.pk, 'action': row.event.action, 'target': row.event.target,
              'company_id': row.event.company_id,
              'company_name': row.event.company.name if row.event.company_id else None,
              'order_id': row.event.detail.get('order_id') if row.event.action=='contract.uploaded' else None,
              'version': row.event.version, 'created_at': row.event.created_at,
              'read_at': row.read_at} for row in rows]
    return JsonResponse({'items': items, 'next_cursor': next_cursor,
                         'unread_count': queryset.filter(read_at__isnull=True).count()})


@endpoint('POST')
def mark_read(request, notification_id):
    notification = get_object_or_404(_notifications(request.user), pk=notification_id)
    Notification.objects.filter(pk=notification.pk, read_at__isnull=True).update(read_at=timezone.now())
    return JsonResponse({'id': notification.pk, 'read': True})


@endpoint('GET')
def test_mail(request):
    require_admin(request.user)
    rows, next_cursor = _page(request, TestMail.objects.all())
    items = [{'id': row.pk, 'recipient': row.recipient, 'subject': row.subject,
              'body': row.body, 'created_at': row.created_at, 'status': 'not_sent'} for row in rows]
    return JsonResponse({'items': items, 'next_cursor': next_cursor})


@endpoint('GET')
def audit(request):
    require_admin(request.user)
    rows, next_cursor = _page(request, AuditEvent.objects.select_related('actor').order_by('-id'))
    items = [{'id': row.pk, 'actor_id': row.actor_id, 'actor_email': row.actor.email,
              'company_id': row.company_id, 'action': row.action, 'target': row.target,
              'version': row.version, 'created_at': row.created_at, 'detail': row.detail} for row in rows]
    return JsonResponse({'items': items, 'next_cursor': next_cursor})
