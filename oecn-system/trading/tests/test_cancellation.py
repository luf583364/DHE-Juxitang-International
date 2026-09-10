from django.core.exceptions import PermissionDenied, ValidationError
from trading.tests.test_contracts import ContractCase
from trading.contracts import cancel_order, apply_cancel, review_cancel
from trading.contract_models import CancellationRequest
from events.models import AuditEvent
from unittest.mock import patch


class CancellationTests(ContractCase):
    def test_admin_can_cancel_before_execution_with_audited_reason(self):
        order = cancel_order(actor=self.case.admin, order_id=self.order.pk,
                             expected_revision=self.order.revision, reason='Admin test cancellation')
        self.assertEqual(order.status, 'cancelled')
        event = AuditEvent.objects.get(action='order.cancelled')
        self.assertEqual(event.actor_id, self.case.admin.pk)
        self.assertEqual(event.detail['reason'], 'Admin test cancellation')

    def test_responsible_sales_can_cancel_before_execution(self):
        order = cancel_order(actor=self.case.sales, order_id=self.order.pk,
                             expected_revision=self.order.revision, reason='Sales test cancellation')
        self.assertEqual(order.status, 'cancelled')

    def test_failed_review_event_rolls_back_decision(self):
        self.order = self.execute()
        cancellation = apply_cancel(actor=self.case.customer, order_id=self.order.pk,
            expected_revision=self.order.revision, reason='Cancel test purchase')
        self.order.refresh_from_db()
        with patch('trading.contracts.record_event', side_effect=RuntimeError('event failure')):
            with self.assertRaises(RuntimeError):
                review_cancel(actor=self.case.sales, cancellation_id=cancellation.pk,
                    expected_revision=self.order.revision, approve=True, reason='Approve test cancellation')
        cancellation.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(cancellation.state, 'pending')
        self.assertEqual(self.order.status, 'cancel_pending')

    def test_before_execution_customer_can_cancel_with_reason_only(self):
        with self.assertRaisesMessage(ValidationError, 'reason_required'):
            cancel_order(actor=self.case.customer, order_id=self.order.pk, expected_revision=self.order.revision, reason=' ')
        order = cancel_order(actor=self.case.customer, order_id=self.order.pk,
                             expected_revision=self.order.revision, reason='Test purchase cancelled')
        self.assertEqual(order.status, 'cancelled')
        cancel_order(actor=self.case.customer, order_id=order.pk,
                     expected_revision=order.revision, reason='Test purchase cancelled')
        self.assertEqual(AuditEvent.objects.filter(action='order.cancelled').count(), 1)

    def test_executing_requires_customer_application_and_sales_decision(self):
        self.order = self.execute()
        with self.assertRaisesMessage(ValidationError, 'cancellation_request_required'):
            cancel_order(actor=self.case.customer, order_id=self.order.pk,
                         expected_revision=self.order.revision, reason='Cancel test purchase')
        cancellation = apply_cancel(actor=self.case.customer, order_id=self.order.pk,
            expected_revision=self.order.revision, reason='Cancel test purchase')
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'cancel_pending')
        with self.assertRaisesMessage(ValidationError, 'cancellation_pending'):
            apply_cancel(actor=self.case.customer, order_id=self.order.pk,
                         expected_revision=self.order.revision, reason='Repeat')
        with self.assertRaises(ValidationError):
            self.upload(changes={}, reason='Cannot change while cancelling')
        with self.assertRaises(PermissionDenied):
            review_cancel(actor=self.case.customer, cancellation_id=cancellation.pk,
                          expected_revision=self.order.revision, approve=True, reason='Self approve')
        review_cancel(actor=self.case.sales, cancellation_id=cancellation.pk,
                      expected_revision=self.order.revision, approve=True, reason='Agreed test cancellation')
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'cancelled')
        cancellation.refresh_from_db()
        self.assertEqual(cancellation.state, 'approved')

    def test_rejected_application_resumes_execution_and_new_application_retains_history(self):
        self.order = self.execute()
        cancellation = apply_cancel(actor=self.case.customer, order_id=self.order.pk,
            expected_revision=self.order.revision, reason='First request')
        self.order.refresh_from_db()
        with self.assertRaisesMessage(ValidationError, 'reason_required'):
            review_cancel(actor=self.case.sales, cancellation_id=cancellation.pk,
                          expected_revision=self.order.revision, approve=False, reason='')
        review_cancel(actor=self.case.sales, cancellation_id=cancellation.pk,
                      expected_revision=self.order.revision, approve=False, reason='Discuss test fulfilment first')
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'executing')
        second = apply_cancel(actor=self.case.customer, order_id=self.order.pk,
            expected_revision=self.order.revision, reason='Second request with new facts')
        self.order.refresh_from_db()
        with self.assertRaisesMessage(ValidationError, 'version_conflict'):
            review_cancel(actor=self.case.sales, cancellation_id=cancellation.pk,
                          expected_revision=self.order.revision, approve=True, reason='Stale review')
        self.assertNotEqual(cancellation.pk, second.pk)
        self.assertEqual(CancellationRequest.objects.count(), 2)

    def test_cross_company_and_unrelated_sales_cannot_cancel_or_review(self):
        self.order = self.execute()
        cancellation = apply_cancel(actor=self.case.customer, order_id=self.order.pk,
            expected_revision=self.order.revision, reason='Test request')
        self.order.refresh_from_db()
        for actor in (self.case.other_sales, self.case.outsider):
            with self.assertRaises(PermissionDenied):
                review_cancel(actor=actor, cancellation_id=cancellation.pk,
                              expected_revision=self.order.revision, approve=True, reason='Not assigned')
        self.assertEqual(CancellationRequest.objects.get(pk=cancellation.pk).state, 'pending')

    def test_api_cancellation_round_trip(self):
        self.order = self.execute()
        self.client.force_login(self.case.customer)
        response = self.client.post(f'/app/api/orders/{self.order.pk}/cancellations/',
            {'expected_revision': self.order.revision, 'reason': 'API test cancellation'}, content_type='application/json')
        self.assertEqual(response.status_code, 201)
        self.order.refresh_from_db()
        self.client.force_login(self.case.sales)
        response = self.client.post(f'/app/api/cancellations/{response.json()["id"]}/review/',
            {'expected_revision': self.order.revision, 'approve': False, 'reason': 'API test declined'},
            content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['state'], 'rejected')
