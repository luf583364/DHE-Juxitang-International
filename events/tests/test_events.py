from unittest.mock import patch

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.contrib.admin.sites import AdminSite
from django.test import Client, RequestFactory, TestCase, override_settings

from accounts.models import Membership, User
from events.models import AuditEvent, Notification, TestMail
from events.admin import AuditEventAdmin, TestMailAdmin
from events.services import queue_test_mail, record_event
from tests.factories import account_case


@override_settings(ROOT_URLCONF='events.tests.urls')
class EventTests(TestCase):
    def setUp(self):
        self.case = account_case()

    def event(self, **kwargs):
        c = self.case
        return record_event(**dict(actor=c.sales, action='quote.published', target='quote:1',
                                   company=c.company, version=1, detail={'currency': 'USD'},
                                   recipients=[c.customer, c.colleague], event_key='quote:1:published') | kwargs)

    def test_transaction_rollback_has_no_event_notification_or_mail(self):
        with self.assertRaises(RuntimeError), transaction.atomic():
            self.event()
            raise RuntimeError('business write failed')
        self.assertEqual(AuditEvent.objects.count(), 0)
        self.assertEqual(Notification.objects.count(), 0)
        self.assertEqual(TestMail.objects.count(), 0)

    def test_outbox_failure_rolls_back_event_and_notifications(self):
        with patch('events.services.queue_test_mail', side_effect=RuntimeError('disk unavailable')):
            with self.assertRaises(RuntimeError):
                self.event()
        self.assertFalse(AuditEvent.objects.exists())
        self.assertFalse(Notification.objects.exists())
        self.assertFalse(TestMail.objects.exists())

    def test_conflicting_event_key_does_not_return_unrelated_event(self):
        self.event()
        with self.assertRaises(ValidationError):
            self.event(target='quote:2')
        self.assertEqual(AuditEvent.objects.count(), 1)

    def test_deduplication_and_unread_are_per_user(self):
        with patch('smtplib.SMTP', side_effect=AssertionError('SMTP forbidden')):
            first = self.event(recipients=[self.case.customer, self.case.customer, self.case.colleague])
            self.assertEqual(self.event().pk, first.pk)
        self.assertEqual(AuditEvent.objects.count(), 1)
        self.assertEqual(Notification.objects.count(), 2)
        self.assertEqual(TestMail.objects.count(), 2)
        own = Notification.objects.get(recipient=self.case.customer)
        self.client.force_login(self.case.customer)
        response = self.client.get('/app/api/notifications/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['unread_count'], 1)
        self.assertEqual([n['id'] for n in response.json()['items']], [own.pk])
        self.assertEqual(self.client.post(f'/app/api/notifications/{own.pk}/read/').status_code, 200)
        self.assertEqual(self.client.post(f'/app/api/notifications/{own.pk}/read/').status_code, 200)
        self.assertEqual(self.client.get('/app/api/notifications/').json()['unread_count'], 0)
        self.assertIsNone(Notification.objects.get(recipient=self.case.colleague).read_at)

    def test_notification_pagination_keeps_total_unread_and_rejects_invalid_cursor(self):
        for index in range(102):
            event = AuditEvent.objects.create(actor=self.case.admin, action='test', target=f'test:{index}')
            Notification.objects.create(event=event, recipient=self.case.customer)
        self.client.force_login(self.case.customer)
        first = self.client.get('/app/api/notifications/').json()
        self.assertEqual(len(first['items']), 100)
        self.assertEqual(first['unread_count'], 102)
        second = self.client.get('/app/api/notifications/', {'before': first['next_cursor']}).json()
        self.assertEqual(len(second['items']), 2)
        self.assertEqual(second['unread_count'], 102)
        self.assertIsNone(second['next_cursor'])
        self.assertEqual(self.client.get('/app/api/notifications/', {'before': '-1'}).status_code, 400)

    def test_other_users_cannot_read_or_mark_notification(self):
        self.event()
        own = Notification.objects.get(recipient=self.case.customer)
        for actor in [self.case.outsider, self.case.colleague, self.case.admin]:
            self.client.force_login(actor)
            self.assertEqual(self.client.post(f'/app/api/notifications/{own.pk}/read/').status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get('/app/api/notifications/').status_code, 401)
        self.assertEqual(self.client.post(f'/app/api/notifications/{own.pk}/read/').status_code, 401)

    def test_membership_revocation_removes_business_notification_access(self):
        self.event()
        notification = Notification.objects.get(recipient=self.case.customer)
        self.client.force_login(self.case.customer)
        Membership.objects.filter(user=self.case.customer).delete()
        self.assertEqual(self.client.get('/app/api/notifications/').json()['items'], [])
        self.assertEqual(self.client.post(f'/app/api/notifications/{notification.pk}/read/').status_code, 404)

    def test_test_mail_is_admin_only_and_never_sent(self):
        self.event()
        for actor in [self.case.customer, self.case.sales, self.case.outsider]:
            self.client.force_login(actor)
            self.assertEqual(self.client.get('/app/api/test-mail/').status_code, 403)
        self.client.force_login(self.case.admin)
        response = self.client.get('/app/api/test-mail/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()['items']), 2)
        self.assertTrue(all(item['status'] == 'not_sent' for item in response.json()['items']))

    def test_invitation_mail_is_private_and_secrets_never_enter_audit_or_logs(self):
        secret = 'private-invitation-test-token'
        with self.assertNoLogs('events'), patch('smtplib.SMTP', side_effect=AssertionError('SMTP forbidden')):
            event = self.event(recipients=[])
            first = queue_test_mail(event=event, recipient='invite@example.test', subject='Invitation', body=secret)
            second = queue_test_mail(event=event, recipient='invite@example.test', subject='Invitation', body=secret)
        self.assertEqual(first.pk, second.pk)
        self.assertNotIn(secret, str(AuditEvent.objects.values().get()))
        self.assertFalse(Notification.objects.exists())
        self.client.force_login(self.case.customer)
        self.assertNotContains(self.client.get('/app/api/test-mail/'), secret, status_code=403)

    def test_mark_read_requires_post_and_csrf(self):
        self.event()
        own = Notification.objects.get(recipient=self.case.customer)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.case.customer)
        url = f'/app/api/notifications/{own.pk}/read/'
        self.assertEqual(client.get(url).status_code, 405)
        self.assertEqual(client.post(url).status_code, 403)
        self.assertIsNone(Notification.objects.get(pk=own.pk).read_at)

    def test_admin_audit_and_mail_are_read_only_and_role_restricted(self):
        request = RequestFactory().get('/app/admin/')
        for model, admin_class in [(AuditEvent, AuditEventAdmin), (TestMail, TestMailAdmin)]:
            model_admin = admin_class(model, AdminSite())
            for actor in [self.case.customer, self.case.sales, self.case.admin]:
                request.user = actor
                self.assertEqual(model_admin.has_view_permission(request), actor == self.case.admin)
                self.assertFalse(model_admin.has_add_permission(request))
                self.assertFalse(model_admin.has_change_permission(request))
                self.assertFalse(model_admin.has_delete_permission(request))

    def test_disabled_stale_actor_rejected_and_secret_fields_not_audited(self):
        with self.assertRaises(ValidationError):
            self.event(detail={'password': 'do-not-record-this'})
        self.assertFalse(AuditEvent.objects.exists())
        User.objects.filter(pk=self.case.sales.pk).update(is_active=False)
        with self.assertRaises(PermissionDenied):
            self.event()

    def test_audit_is_append_only_at_application_boundary(self):
        event = self.event()
        event.action = 'tampered'
        for operation in [event.save, event.delete,
                          lambda: AuditEvent.objects.filter(pk=event.pk).update(action='tampered'),
                          lambda: AuditEvent.objects.filter(pk=event.pk).delete(),
                          lambda: AuditEvent.objects.bulk_update([event], ['action'])]:
            with self.assertRaises(ValidationError):
                operation()
        self.assertEqual(AuditEvent.objects.get(pk=event.pk).action, 'quote.published')
