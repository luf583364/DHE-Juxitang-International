from datetime import timedelta
from unittest.mock import patch
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.utils import timezone

from accounts.models import Company, Membership, User
from events.models import AuditEvent, Notification
from trading.models import Product
from trading.inquiry_models import Inquiry
from trading.quote_models import QuoteRevision, Order
from trading.quotes import accept_quote, publish_quote, save_quote_draft, withdraw_quote
from trading.tests.test_quotes import quote_case, quote_data, publish_case


class AcceptanceTests(TestCase):
    def setUp(self):
        self.case = quote_case()
        self.quote = publish_case(self.case)

    def test_repeated_acceptance_returns_one_order_and_one_event_group(self):
        first = accept_quote(actor=self.case.customer, quote_id=self.quote.pk)
        again = accept_quote(actor=self.case.colleague, quote_id=self.quote.pk)
        self.assertEqual(first.pk, again.pk)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(first.status, 'pending_contract')
        events = AuditEvent.objects.filter(action='quote.accepted')
        self.assertEqual(events.count(), 1)
        self.assertEqual(Notification.objects.filter(event__in=events).count(), 3)
        self.assertEqual(first.created_by, self.case.customer)

    def test_order_snapshot_freezes_quoted_product_price_and_original_requirements(self):
        Product.objects.filter(pk=self.case.product.pk).update(model='NEW NAME', name_en='Edited later',
                                                              description_en='New description after quotation')
        order = accept_quote(actor=self.case.customer, quote_id=self.quote.pk)
        self.assertEqual(order.snapshot['product']['model'], 'TEST PP')
        self.assertEqual(order.snapshot['product']['description_en'], 'Internal trial sample text')
        self.assertEqual(order.snapshot['quote']['unit_price_10000'], 11234)
        self.assertEqual(order.snapshot['inquiry']['details']['requirements'], 'Original customer requirement')
        order.snapshot['quote']['unit_price_10000'] = 1
        with self.assertRaises(ValidationError):
            order.save()
        with self.assertRaises(ValidationError):
            Order.objects.filter(pk=order.pk).update(snapshot={})
        with self.assertRaises(ValidationError):
            QuoteRevision.objects.filter(pk=self.quote.pk).update(unit_price_10000=1)

    def test_acceptance_rechecks_membership_active_account_and_certification(self):
        for state in ['draft', 'pending', 'returned']:
            Company.objects.filter(pk=self.case.company.pk).update(verification_status=state)
            with self.assertRaises(ValidationError):
                accept_quote(actor=self.case.customer, quote_id=self.quote.pk)
        Company.objects.filter(pk=self.case.company.pk).update(verification_status='approved')
        Membership.objects.filter(user=self.case.customer).delete()
        with self.assertRaises(PermissionDenied):
            accept_quote(actor=self.case.customer, quote_id=self.quote.pk)
        User.objects.filter(pk=self.case.colleague.pk).update(is_active=False)
        with self.assertRaises(PermissionDenied):
            accept_quote(actor=self.case.colleague, quote_id=self.quote.pk)
        self.assertFalse(Order.objects.exists())

    def test_cross_tenant_and_sales_cannot_accept_even_after_order_created(self):
        for actor in [self.case.outsider, self.case.sales, self.case.admin]:
            with self.assertRaises(PermissionDenied):
                accept_quote(actor=actor, quote_id=self.quote.pk)
        accept_quote(actor=self.case.customer, quote_id=self.quote.pk)
        with self.assertRaises(PermissionDenied):
            accept_quote(actor=self.case.outsider, quote_id=self.quote.pk)

    def test_stale_withdrawn_inactive_and_changed_inquiry_quotes_cannot_be_accepted(self):
        new = save_quote_draft(actor=self.case.sales, inquiry_id=self.case.inquiry.pk,
                              data=quote_data(), expected_latest_version=1)
        publish_quote(actor=self.case.sales, quote_id=new.pk)
        with self.assertRaises(ValidationError):
            accept_quote(actor=self.case.customer, quote_id=self.quote.pk)
        withdraw_quote(actor=self.case.sales, quote_id=new.pk, reason='No longer offered')
        with self.assertRaises(ValidationError):
            accept_quote(actor=self.case.customer, quote_id=new.pk)
        new = publish_case(self.case)
        Product.objects.filter(pk=self.case.product.pk).update(is_active=False)
        with self.assertRaises(ValidationError):
            accept_quote(actor=self.case.customer, quote_id=new.pk)
        Product.objects.filter(pk=self.case.product.pk).update(is_active=True)
        Inquiry.objects.filter(pk=self.case.inquiry.pk).update(revision=2)
        with self.assertRaises(ValidationError):
            accept_quote(actor=self.case.customer, quote_id=new.pk)

    def test_server_clock_controls_expiry(self):
        with patch('trading.quotes.timezone.now', return_value=self.quote.expires_at + timedelta(seconds=1)):
            with self.assertRaises(ValidationError):
                accept_quote(actor=self.case.customer, quote_id=self.quote.pk)

    def test_old_quote_cannot_return_an_order_created_from_a_different_version(self):
        new = save_quote_draft(actor=self.case.sales, inquiry_id=self.case.inquiry.pk,
                              data=quote_data(), expected_latest_version=1)
        publish_quote(actor=self.case.sales, quote_id=new.pk)
        order = accept_quote(actor=self.case.customer, quote_id=new.pk)
        with self.assertRaises(ValidationError):
            accept_quote(actor=self.case.customer, quote_id=self.quote.pk)
        self.assertEqual(accept_quote(actor=self.case.customer, quote_id=new.pk).pk, order.pk)

    def test_accepted_inquiry_cannot_be_requoted_or_rewithdrawn(self):
        accept_quote(actor=self.case.customer, quote_id=self.quote.pk)
        with self.assertRaises(ValidationError):
            save_quote_draft(actor=self.case.sales, inquiry_id=self.case.inquiry.pk,
                             data=quote_data(), expected_latest_version=1)
        with self.assertRaises(ValidationError):
            withdraw_quote(actor=self.case.sales, quote_id=self.quote.pk, reason='Repricing')
        with self.assertRaises(ValidationError):
            publish_quote(actor=self.case.sales, quote_id=self.quote.pk)

    def test_audit_failure_rolls_back_all_business_changes(self):
        with patch('trading.quotes.record_event', side_effect=RuntimeError('audit unavailable')):
            with self.assertRaises(RuntimeError):
                accept_quote(actor=self.case.customer, quote_id=self.quote.pk)
        self.assertFalse(Order.objects.exists())
        self.quote.refresh_from_db()
        self.case.inquiry.refresh_from_db()
        self.assertEqual(self.quote.status, 'published')
        self.assertEqual(self.case.inquiry.status, 'submitted')
