from django.test import TestCase
from events.models import AuditEvent
from events.services import record_event
from tests.factories import account_case


class AuditApiTests(TestCase):
    def setUp(self):
        self.case = account_case()

    def test_admin_only_read_only_and_no_credential_fields(self):
        record_event(actor=self.case.admin, action='company.created', target='company:1',
                     detail={'changed_fields': ['name']}, event_key='internal-idempotency-only')
        self.assertEqual(self.client.get('/app/api/audit/').status_code, 401)
        for actor in (self.case.customer, self.case.sales):
            self.client.force_login(actor)
            self.assertEqual(self.client.get('/app/api/audit/').status_code, 403)
        self.client.force_login(self.case.admin)
        response = self.client.get('/app/api/audit/')
        self.assertEqual(response.status_code, 200)
        item = response.json()['items'][0]
        self.assertEqual(item['actor_email'], self.case.admin.email)
        self.assertNotIn('event_key', item)
        self.assertNotIn('password', str(response.json()))
        self.assertNotIn('internal-idempotency-only', str(response.json()))
        self.assertEqual(self.client.post('/app/api/audit/', {}, content_type='application/json').status_code, 405)

    def test_cursor_pagination_is_disjoint_and_validated(self):
        for i in range(105):
            record_event(actor=self.case.admin, action='test.event', target=f'company:{i}')
        self.client.force_login(self.case.admin)
        first = self.client.get('/app/api/audit/').json()
        second = self.client.get('/app/api/audit/', {'before': first['next_cursor']}).json()
        self.assertEqual(len(first['items']), 100)
        self.assertEqual(len(second['items']), 5)
        self.assertFalse({row['id'] for row in first['items']} & {row['id'] for row in second['items']})
        for cursor in ('-1', 'oops', '0', '9' * 40):
            self.assertEqual(self.client.get('/app/api/audit/', {'before': cursor}).status_code, 400)
