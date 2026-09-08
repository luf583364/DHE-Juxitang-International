from django.test import Client
from documents.models import StoredDocument
from documents.tests.test_storage import pdf_upload
from events.models import AuditEvent, Notification
from trading.quote_models import Order
from tests.test_full_journey import JourneyCase, post


class CrossModuleSecurityTests(JourneyCase):
    def test_all_sensitive_details_and_mutations_reject_other_tenant_sales_and_anonymous(self):
        case = self.case
        company, inquiry, quote, order, contract = case.company, case.inquiry, case.quote, case.order, case.contract
        reads = [f"/app/api/companies/{company['id']}/", f"/app/api/inquiries/{inquiry['id']}/",
                 f"/app/api/inquiries/{inquiry['id']}/quotes/", f"/app/api/quotes/{quote['id']}/",
                 f"/app/api/orders/{order['id']}/"]
        reads += [f'/app/api/documents/{doc.pk}/download/' for doc in StoredDocument.objects.all()]
        writes = [
            (f"/app/api/companies/{company['id']}/", {'expected_revision': company['revision'], 'phone': 'malicious change'}),
            (f"/app/api/companies/{company['id']}/submit/", {'expected_revision': company['revision']}),
            (f"/app/api/company-submissions/{case.submission['id']}/review/", {'approve': True}),
            (f"/app/api/inquiries/{inquiry['id']}/", {'expected_revision': inquiry['revision'], 'quantity': '1'}),
            (f"/app/api/inquiries/{inquiry['id']}/submit/", {'expected_revision': inquiry['revision']}),
            (f"/app/api/inquiries/{inquiry['id']}/changes/", {'note': 'unauthorized change'}),
            (f"/app/api/inquiries/{inquiry['id']}/clarify-product/", {'expected_revision': inquiry['revision'], 'product_id': case.product['id'], 'note': 'test'}),
            (f"/app/api/inquiries/{inquiry['id']}/quotes/", {'expected_latest_version': 1}),
            (f"/app/api/quotes/{quote['id']}/publish/", {}),
            (f"/app/api/quotes/{quote['id']}/withdraw/", {'reason': 'test'}),
            (f"/app/api/quotes/{quote['id']}/accept/", {}),
            (f"/app/api/contracts/{contract['id']}/confirm/", {'expected_revision': order['revision']}),
            (f"/app/api/orders/{order['id']}/execute/", {'expected_revision': order['revision']}),
            (f"/app/api/orders/{order['id']}/cancel/", {'expected_revision': order['revision'], 'reason': 'test'}),
            (f"/app/api/orders/{order['id']}/cancellations/", {'expected_revision': order['revision'], 'reason': 'test'}),
        ]
        before_events = AuditEvent.objects.count()
        for client in [case.people['outsider'].client, case.people['other_sales'].client, Client(enforce_csrf_checks=True)]:
            for url in reads:
                with self.subTest(url=url, method='GET'):
                    response = client.get(url)
                    self.assertIn(response.status_code, [401, 403, 404])
                    self.assertNotIn('Original buyer requirement', response.content.decode())
            token = client.get('/app/api/session/').json()['csrf_token']
            for url, data in writes:
                with self.subTest(url=url, method='POST'):
                    response = client.post(url, data, content_type='application/json', HTTP_X_CSRFTOKEN=token)
                    self.assertIn(response.status_code, [401, 403, 404])
            for url, data in [('/app/api/documents/', {'company_id': company['id'], 'kind': 'license', 'file': pdf_upload()}),
                              (f"/app/api/orders/{order['id']}/contracts/", {'expected_revision': order['revision'], 'file': pdf_upload()})]:
                response = client.post(url, data, HTTP_X_CSRFTOKEN=token)
                self.assertIn(response.status_code, [401, 403, 404])
        self.assertEqual(AuditEvent.objects.count(), before_events)
        self.assertEqual(Order.objects.get().status, 'executing')
        self.assertEqual(StoredDocument.objects.count(), 3)

    def test_lists_accounts_notifications_and_private_outbox_are_scoped(self):
        for key in ['outsider', 'other_sales']:
            client = self.case.people[key].client
            companies = client.get('/app/api/companies/').json()['companies']
            self.assertNotIn(self.case.company['id'], [row['id'] for row in companies])
            for url, field in [('/app/api/inquiries/', 'inquiries'), ('/app/api/orders/', 'orders'),
                               ('/app/api/documents/list/', 'documents')]:
                self.assertEqual(client.get(url).json()[field], [])
            for url in ['/app/api/accounts/', '/app/api/invitations/', '/app/api/audit/', '/app/api/test-mail/']:
                self.assertEqual(client.get(url).status_code, 403)
        own_docs = self.case.people['buyer'].client.get('/app/api/documents/list/').json()['documents']
        self.assertEqual(len(own_docs), 3)
        self.assertTrue(all('storage_name' not in item and 'sha256' not in item for item in own_docs))
        self.assertEqual(len(self.case.admin_client.get('/app/api/accounts/').json()['users']), 6)
        notification = Notification.objects.filter(recipient=self.case.people['buyer'].user).first()
        outsider = self.case.people['outsider'].client
        token = outsider.get('/app/api/session/').json()['csrf_token']
        self.assertEqual(outsider.post(f'/app/api/notifications/{notification.pk}/read/', {},
            content_type='application/json', HTTP_X_CSRFTOKEN=token).status_code, 404)
        notification.refresh_from_db()
        self.assertIsNone(notification.read_at)

    def test_no_static_private_files_no_public_admin_writes_and_no_network_bypass(self):
        client = Client()
        for url in ['/var/app.sqlite3', '/var/secret.key', '/var/run.json', '/.git/config',
                    '/static/../var/app.sqlite3', '/never-public-media/', '/media/']:
            self.assertIn(client.get(url).status_code, [400, 403, 404])
        self.assertEqual(client.get('/app/api/session/', REMOTE_ADDR='172.16.1.2').status_code, 403)
        self.assertEqual(client.get('/app/api/session/', HTTP_HOST='127.0.0.1:8765').status_code, 403)
        # Only product descriptions are intentionally readable anonymously.
        self.assertEqual(client.get('/app/api/products/').status_code, 200)
        response = client.post('/app/api/products/', {'model': 'unauthorized'}, content_type='application/json')
        self.assertEqual(response.status_code, 403)

    def test_forged_roles_company_links_and_sales_assignment_never_mutate(self):
        client = self.case.people['buyer'].client
        for url, data in [('/app/api/memberships/', {'user_id': self.case.people['buyer'].user.pk, 'company_id': self.case.other_company['id']}),
                          (f"/app/api/companies/{self.case.company['id']}/sales/", {'sales_id': self.case.people['other_sales'].user.pk}),
                          (f"/app/api/accounts/{self.case.admin.pk}/status/", {'active': False})]:
            token = client.get('/app/api/session/').json()['csrf_token']
            self.assertEqual(client.post(url, data, content_type='application/json', HTTP_X_CSRFTOKEN=token).status_code, 403)
        token = client.get('/app/api/session/').json()['csrf_token']
        forged = client.post('/app/api/inquiries/', {'role': 'admin', 'company_id': self.case.other_company['id']},
                             content_type='application/json', HTTP_X_CSRFTOKEN=token)
        self.assertEqual(forged.status_code, 400)
        self.assertEqual(client.get('/app/api/session/').json()['user']['role'], 'customer')

    def test_cancellation_review_is_not_available_to_other_sales_or_other_tenant(self):
        buyer = self.case.people['buyer'].client
        cancellation = post(buyer, f"/app/api/orders/{self.case.order['id']}/cancellations/", {
            'expected_revision': self.case.order['revision'], 'reason': 'Test cancellation request'}, status=201)
        revision = buyer.get(f"/app/api/orders/{self.case.order['id']}/").json()['revision']
        for client in [self.case.people['outsider'].client, self.case.people['other_sales'].client, Client(enforce_csrf_checks=True)]:
            token = client.get('/app/api/session/').json()['csrf_token']
            response = client.post(f"/app/api/cancellations/{cancellation['id']}/review/", {
                'expected_revision': revision, 'approve': True, 'reason': 'unauthorized decision'},
                content_type='application/json', HTTP_X_CSRFTOKEN=token)
            self.assertIn(response.status_code, [401, 403, 404])
        self.assertEqual(Order.objects.get().status, 'cancel_pending')
