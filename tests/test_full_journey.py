"""A real API journey, with CSRF and invitation registration (no business fixtures)."""
from datetime import timedelta
import hashlib
import json
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from django.test import Client, TestCase, override_settings
from django.utils import timezone
from accounts.models import User, Invitation
from documents.models import StoredDocument
from documents.tests.test_storage import image_upload, pdf_upload
from events.models import AuditEvent, Notification, TestMail
from trading.quote_models import Order
from trading.tests.test_quotes import quote_data


def post(client, url, data, *, status=200, multipart=False):
    token = client.get('/app/api/session/').json()['csrf_token']
    kwargs = {} if multipart else {'content_type': 'application/json'}
    response = client.post(url, data, HTTP_X_CSRFTOKEN=token, **kwargs)
    assert response.status_code == status, (url, response.status_code, response.json().get('error', 'unexpected response'))
    return response.json()


def logged_client(email, password):
    client = Client(enforce_csrf_checks=True)
    post(client, '/app/api/login/', {'email': email, 'password': password})
    return client


def build_journey():
    password = secrets.token_urlsafe(24)
    admin = User.objects.create_superuser('journey-admin@example.test', password)
    admin_client = logged_client(admin.email, password)
    company = post(admin_client, '/app/api/companies/', {'name': 'TEST ONLY Company A'}, status=201)
    other_company = post(admin_client, '/app/api/companies/', {'name': 'TEST ONLY Company B'}, status=201)
    people, tokens = {}, []
    for key, role, bound_company in [('sales', 'sales', None), ('other_sales', 'sales', None),
                                     ('buyer', 'customer', company['id']), ('peer', 'customer', company['id']),
                                     ('outsider', 'customer', other_company['id'])]:
        email = key + '@journey.example.test'
        invitation = post(admin_client, '/app/api/invitations/', {
            'email': email, 'role': role, 'company_id': bound_company}, status=201)
        tokens.append(invitation['token'])
        register_client = Client(enforce_csrf_checks=True)
        user = post(register_client, '/app/api/invitations/accept/', {
            'token': invitation['token'], 'email': email, 'password': password}, status=201)['user']
        people[key] = SimpleNamespace(user=User.objects.get(pk=user['id']), client=logged_client(email, password))
    post(admin_client, f"/app/api/companies/{company['id']}/sales/", {'sales_id': people['sales'].user.pk})
    post(admin_client, f"/app/api/companies/{other_company['id']}/sales/", {'sales_id': people['other_sales'].user.pk})
    product = post(admin_client, '/app/api/products/', {
        'model': 'TEST-PP-FLOW', 'family': 'pp', 'name_en': 'Trial polypropylene', 'name_zh': '试运行聚丙烯',
        'unit': 'kg', 'is_active': True, 'technical_document': None}, status=201)
    buyer = people['buyer'].client
    documents = {}
    for kind, upload in [('license', image_upload('test-license.png')), ('registration', pdf_upload())]:
        document = post(buyer, '/app/api/documents/', {'company_id': company['id'], 'kind': kind, 'file': upload},
                        status=201, multipart=True)
        documents[kind] = document['id']
    company = post(buyer, f"/app/api/companies/{company['id']}/", {
        'expected_revision': company['revision'], 'name': company['name'],
        'full_registered_name': 'TEST ONLY Company A Limited', 'country': 'Singapore',
        'registration_number': 'TEST-ONLY-0001', 'registered_address': 'Test registration address',
        'head_office_address': 'Test head office', 'phone': '+65 0000 0000', 'documents': documents})
    submission = post(buyer, f"/app/api/companies/{company['id']}/submit/", {'expected_revision': company['revision']})
    inquiry = post(buyer, '/app/api/inquiries/', {
        'product_id': product['id'], 'quantity': '1000.500', 'unit': 'kg', 'currency': 'USD',
        'target_price': '1.1000', 'budget': '1500.00', 'requirements': '测试客户原文 / Original buyer requirement',
        'trade_terms': 'FOB Shanghai', 'transport_mode': 'Sea', 'destination': 'Singapore',
        'delivery_date': (timezone.localdate() + timedelta(days=45)).isoformat(), 'payment_terms': 'Net 30'}, status=201)
    inquiry = post(buyer, f"/app/api/inquiries/{inquiry['id']}/submit/", {'expected_revision': inquiry['revision']})
    # A submitted inquiry is valid while certification is still pending.
    assert buyer.get(f"/app/api/companies/{company['id']}/").json()['verification_status'] == 'pending'
    post(admin_client, f"/app/api/company-submissions/{submission['id']}/review/", {'approve': True, 'reason': 'Internal test files checked'})
    quote = post(people['sales'].client, f"/app/api/inquiries/{inquiry['id']}/quotes/",
                 {**quote_data(), 'expected_latest_version': 0}, status=201)
    quote = post(people['sales'].client, f"/app/api/quotes/{quote['id']}/publish/", {})
    accepted = post(buyer, f"/app/api/quotes/{quote['id']}/accept/", {})
    order = post(people['sales'].client, f"/app/api/orders/{accepted['order_id']}/contracts/",
                 {'expected_revision': accepted['revision'], 'file': pdf_upload()}, status=201, multipart=True)
    contract = max(order['contracts'], key=lambda row: row['version'])
    order = post(people['peer'].client, f"/app/api/contracts/{contract['id']}/confirm/", {'expected_revision': order['revision']})
    order = post(people['sales'].client, f"/app/api/orders/{order['id']}/execute/", {'expected_revision': order['revision']})
    return SimpleNamespace(**locals())


class JourneyCase(TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        settings = override_settings(MEDIA_ROOT=Path(temporary.name))
        settings.enable()
        self.addCleanup(settings.disable)
        smtp = patch('smtplib.SMTP', side_effect=AssertionError('External SMTP is forbidden'))
        smtp_ssl = patch('smtplib.SMTP_SSL', side_effect=AssertionError('External SMTP SSL is forbidden'))
        self.smtp, self.smtp_ssl = smtp.start(), smtp_ssl.start()
        self.addCleanup(smtp.stop)
        self.addCleanup(smtp_ssl.stop)
        self.case = build_journey()


class FullJourneyTests(JourneyCase):
    def test_invitation_to_execution_persists_real_records_without_smtp(self):
        self.assertEqual(self.case.order['status'], 'executing')
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(Invitation.objects.filter(consumed_at__isnull=False).count(), 5)
        self.assertEqual(StoredDocument.objects.count(), 3)
        self.assertGreater(TestMail.objects.count(), 0)
        self.assertGreater(Notification.objects.count(), 0)
        self.smtp.assert_not_called()
        self.smtp_ssl.assert_not_called()
        audit_text = json.dumps(list(AuditEvent.objects.values('action', 'target', 'detail')))
        self.assertNotIn(self.case.password, audit_text)
        for token in self.case.tokens:
            self.assertNotIn(token, audit_text)
        for document in StoredDocument.objects.all():
            response = self.case.people['buyer'].client.get(f'/app/api/documents/{document.pk}/download/')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(hashlib.sha256(b''.join(response.streaming_content)).hexdigest(), document.sha256)
        confirmation = self.case.order['contracts'][0]['confirmation']
        self.assertEqual(confirmation['customer_id'], self.case.people['peer'].user.pk)
        outbox = self.case.admin_client.get('/app/api/test-mail/').json()['items']
        self.assertTrue(all(item['status'] == 'not_sent' for item in outbox))
