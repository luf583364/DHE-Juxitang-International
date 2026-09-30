from datetime import timedelta
from unittest.mock import patch
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.test import Client
from django.db import IntegrityError, OperationalError, transaction
from django.utils import timezone

from accounts.models import Company
from tests.factories import account_case
from trading.models import Product
from trading.inquiry_models import Inquiry, InquiryRevision
from trading.quote_models import QuoteRevision
from trading.quotes import save_quote_draft, publish_quote, withdraw_quote, quotes_for


def quote_case():
    case = account_case()
    case.company.verification_status = 'approved'
    case.company.save(update_fields=['verification_status'])
    case.product = Product.objects.create(model='TEST PP', family='pp', name_en='Test', name_zh='测试', unit='kg',
        description_en='Internal trial sample text', description_zh='内部试运行测试介绍')
    case.inquiry = Inquiry.objects.create(company=case.company, product=case.product, status='submitted',
        quantity_milli=1000500, unit='kg', currency='USD', revision=1, created_by=case.customer,
        details={'requirements': 'Original customer requirement'})
    InquiryRevision.objects.create(inquiry=case.inquiry, revision=1,
        snapshot={'product_id': case.product.pk, 'details': case.inquiry.details}, actor=case.customer, kind='submitted')
    return case


def quote_data(**overrides):
    return {'quantity': '1000.500', 'unit': 'kg', 'currency': 'USD', 'unit_price': '1.1234',
            'expires_at': (timezone.now() + timedelta(days=7)).isoformat(),
            'terms': {'trade_terms': 'FOB Shanghai', 'payment_terms': 'Net 30',
                      'transport_mode': 'Sea',
                      'delivery_time': '30 days after confirmation', 'destination': 'Singapore',
                      'tax_status': 'excluded', 'fees_note': 'All quoted non-tax costs included in unit price',
                      'fees_final': True}, **overrides}


def publish_case(case):
    latest = QuoteRevision.objects.filter(inquiry=case.inquiry).order_by('-version').first()
    quote = save_quote_draft(actor=case.sales, inquiry_id=case.inquiry.pk, data=quote_data(),
                            expected_latest_version=latest.version if latest else 0)
    return publish_quote(actor=case.sales, quote_id=quote.pk)


class QuoteTests(TestCase):
    def setUp(self):
        self.case = quote_case()

    def test_new_draft_does_not_hide_published_price_but_new_publication_supersedes(self):
        first = publish_case(self.case)
        second = save_quote_draft(actor=self.case.sales, inquiry_id=self.case.inquiry.pk,
                                 data=quote_data(unit_price='1.2'), expected_latest_version=1)
        first.refresh_from_db()
        self.assertEqual(first.status, 'published')
        self.assertEqual(list(quotes_for(self.case.customer).values_list('pk', flat=True)), [first.pk])
        publish_quote(actor=self.case.sales, quote_id=second.pk)
        first.refresh_from_db()
        self.assertEqual(first.status, 'superseded')
        self.assertEqual(first.unit_price_10000, 11234)

    def test_publication_requires_complete_resolved_terms_and_future_aware_expiry(self):
        for data in [quote_data(terms={}), quote_data(expires_at='2000-01-01T00:00:00Z'),
                     quote_data(expires_at='2099-01-01T00:00:00'),
                     quote_data(terms={**quote_data()['terms'], 'fees_final': False}),
                     quote_data(terms={**quote_data()['terms'], 'tax_status': 'pending'})]:
            with self.subTest(data=data), self.assertRaises(ValidationError):
                draft = save_quote_draft(actor=self.case.sales, inquiry_id=self.case.inquiry.pk, data=data,
                    expected_latest_version=QuoteRevision.objects.filter(inquiry=self.case.inquiry).count())
                publish_quote(actor=self.case.sales, quote_id=draft.pk)

    def test_money_currency_unit_and_extra_total_validation(self):
        for override in [{'quantity': '1.0001'}, {'unit_price': '1.00001'}, {'unit_price': '-1'},
                         {'unit_price': 'NaN'}, {'unit_price': '1000000001'}, {'currency': 'JPY'},
                         {'unit': 't'}, {'total': '0.01'}]:
            with self.subTest(override=override), self.assertRaises(ValidationError):
                draft = save_quote_draft(actor=self.case.sales, inquiry_id=self.case.inquiry.pk,
                    data=quote_data(**override), expected_latest_version=QuoteRevision.objects.filter(inquiry=self.case.inquiry).count())
                publish_quote(actor=self.case.sales, quote_id=draft.pk)
        quote = publish_case(self.case)
        self.assertEqual(quote.total_minor, 112396)

    def test_inquiry_tonnes_can_be_quoted_when_catalog_default_is_kg(self):
        self.case.inquiry.unit = 't'
        self.case.inquiry.save(update_fields=['unit'])
        draft = save_quote_draft(actor=self.case.sales, inquiry_id=self.case.inquiry.pk,
            data=quote_data(unit='t', quantity='10000'), expected_latest_version=0)
        self.assertEqual(publish_quote(actor=self.case.sales, quote_id=draft.pk).unit, 't')

    def test_validity_days_are_limited_and_calculated_by_server(self):
        before = timezone.now()
        draft = save_quote_draft(actor=self.case.sales, inquiry_id=self.case.inquiry.pk,
            data=quote_data(expires_at=None, expires_in_days=3), expected_latest_version=0)
        self.assertAlmostEqual((draft.expires_at-before).total_seconds(), 3*86400, delta=5)
        for days in (0, 8, 1.5, True, '2'):
            with self.subTest(days=days), self.assertRaises(ValidationError):
                save_quote_draft(actor=self.case.sales, inquiry_id=self.case.inquiry.pk,
                    data=quote_data(expires_at=None, expires_in_days=days), expected_latest_version=1)

    def test_customer_and_other_sales_cannot_write_or_read_prices(self):
        quote = publish_case(self.case)
        for actor in [self.case.customer, self.case.other_sales, self.case.outsider]:
            with self.assertRaises(PermissionDenied):
                save_quote_draft(actor=actor, inquiry_id=self.case.inquiry.pk, data=quote_data(), expected_latest_version=1)
        self.assertFalse(quotes_for(self.case.outsider).exists())
        self.assertFalse(quotes_for(self.case.other_sales).exists())
        Company.objects.filter(pk=self.case.company.pk).update(assigned_sales=self.case.other_sales)
        with self.assertRaises(PermissionDenied):
            withdraw_quote(actor=self.case.sales, quote_id=quote.pk, reason='Changed')

    def test_publication_rejects_unknown_inactive_or_changed_product_unit(self):
        for product_id, active in [(None, True), (self.case.product.pk, False)]:
            self.case.inquiry.product_id = product_id
            self.case.inquiry.save(update_fields=['product'])
            Product.objects.filter(pk=self.case.product.pk).update(is_active=active)
            draft = save_quote_draft(actor=self.case.sales, inquiry_id=self.case.inquiry.pk, data=quote_data(),
                expected_latest_version=QuoteRevision.objects.filter(inquiry=self.case.inquiry).count())
            with self.assertRaises(ValidationError):
                publish_quote(actor=self.case.sales, quote_id=draft.pk)
        self.case.inquiry.product = self.case.product
        self.case.inquiry.save(update_fields=['product'])
        Product.objects.filter(pk=self.case.product.pk).update(is_active=True, unit='kg')
        draft = save_quote_draft(actor=self.case.sales, inquiry_id=self.case.inquiry.pk, data=quote_data(),
            expected_latest_version=QuoteRevision.objects.filter(inquiry=self.case.inquiry).count())
        Product.objects.filter(pk=self.case.product.pk).update(unit='t')
        with self.assertRaises(ValidationError):
            publish_quote(actor=self.case.sales, quote_id=draft.pk)

    def test_stale_draft_save_publication_and_withdrawal_reason(self):
        first = publish_case(self.case)
        with self.assertRaises(ValidationError):
            save_quote_draft(actor=self.case.sales, inquiry_id=self.case.inquiry.pk, data=quote_data(), expected_latest_version=0)
        with self.assertRaises(ValidationError):
            withdraw_quote(actor=self.case.sales, quote_id=first.pk, reason='')
        withdraw_quote(actor=self.case.sales, quote_id=first.pk, reason='Repricing')
        first.refresh_from_db()
        self.assertEqual(first.status, 'withdrawn')
        with self.assertRaises(ValidationError):
            publish_quote(actor=self.case.sales, quote_id=first.pk)

    def test_incomplete_draft_is_private_and_database_cannot_publish_null_amounts(self):
        draft = save_quote_draft(actor=self.case.sales, inquiry_id=self.case.inquiry.pk,
                                data={}, expected_latest_version=0)
        self.assertEqual(draft.status, 'draft')
        with self.assertRaises(ValidationError):
            publish_quote(actor=self.case.sales, quote_id=draft.pk)
        with self.assertRaises(IntegrityError), transaction.atomic():
            QuoteRevision.objects.filter(pk=draft.pk).update(status='published')

    def test_http_quote_and_price_scope_draft_hiding_and_csrf(self):
        draft = save_quote_draft(actor=self.case.sales, inquiry_id=self.case.inquiry.pk,
                                data=quote_data(), expected_latest_version=0)
        detail_url = f'/app/api/quotes/{draft.pk}/'
        list_url = f'/app/api/inquiries/{self.case.inquiry.pk}/quotes/'
        self.assertEqual(self.client.get(detail_url).status_code, 401)
        self.client.force_login(self.case.customer)
        self.assertEqual(self.client.get(detail_url).status_code, 403)
        self.assertEqual(self.client.get(list_url).json()['quotes'], [])
        publish_quote(actor=self.case.sales, quote_id=draft.pk)
        self.assertEqual(self.client.get(detail_url).status_code, 200)
        for actor in [self.case.outsider, self.case.other_sales]:
            self.client.force_login(actor)
            self.assertEqual(self.client.get(detail_url).status_code, 403)
            self.assertEqual(self.client.get(list_url).status_code, 403)
            self.assertEqual(self.client.post(f'{detail_url}accept/', {}, content_type='application/json').status_code, 403)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.case.customer)
        self.assertEqual(client.post(f'{detail_url}accept/', {}, content_type='application/json').status_code, 403)

    def test_http_rejects_client_total_and_success_comes_from_persisted_order(self):
        quote = publish_case(self.case)
        self.client.force_login(self.case.customer)
        url = f'/app/api/quotes/{quote.pk}/accept/'
        self.assertEqual(self.client.post(url, {'total': '0.01'}, content_type='application/json').status_code, 400)
        response = self.client.post(url, {}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        again = self.client.post(url, {}, content_type='application/json')
        self.assertEqual(response.json()['order_id'], again.json()['order_id'])

    def test_http_database_lock_is_retryable_error_not_success(self):
        quote = publish_case(self.case)
        self.client.force_login(self.case.customer)
        with patch('trading.quote_views.accept_quote', side_effect=OperationalError('database is locked')):
            response = self.client.post(f'/app/api/quotes/{quote.pk}/accept/', {}, content_type='application/json')
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['error'], 'service_unavailable')

    def test_repeated_publication_does_not_duplicate_events(self):
        from events.models import AuditEvent
        quote = publish_case(self.case)
        self.assertEqual(publish_quote(actor=self.case.sales, quote_id=quote.pk).pk, quote.pk)
        self.assertEqual(AuditEvent.objects.filter(action='quote.published').count(), 1)
