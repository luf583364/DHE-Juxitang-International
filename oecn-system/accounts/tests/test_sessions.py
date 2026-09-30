import secrets
from unittest.mock import patch
from django.db import OperationalError
from django.test import Client, TestCase
from accounts.models import Invitation, LoginThrottle, Membership, User
from accounts.services import create_invitation, set_account_active
from tests.factories import account_case


class SessionTests(TestCase):
    def setUp(self):
        self.case = account_case()
        self.password = secrets.token_urlsafe(24)
        self.case.customer.set_password(self.password)
        self.case.customer.save()
        self.browser = Client(enforce_csrf_checks=True)

    def post(self, path, data, browser=None):
        browser = browser or self.browser
        token = browser.get('/app/api/session/').json()['csrf_token']
        return browser.post(path, data, content_type='application/json', HTTP_X_CSRFTOKEN=token)

    def login(self, browser=None):
        return self.post('/app/api/login/', {'email': self.case.customer.email, 'password': self.password}, browser)

    def test_csrf_required_even_on_login_and_invitation(self):
        for path in ['/app/api/login/', '/app/api/invitations/accept/']:
            with self.subTest(path=path):
                self.assertEqual(self.browser.post(path, {}, content_type='application/json').status_code, 403)

    def test_login_logout_and_cookie_boundaries(self):
        result = self.login()
        self.assertEqual(result.status_code, 200)
        cookie = self.browser.cookies['oecn_trial_session']
        self.assertTrue(cookie['httponly'])
        self.assertEqual(cookie['samesite'], 'Strict')
        self.assertEqual(cookie['path'], '/app/')
        self.assertEqual(self.browser.get('/app/api/companies/').status_code, 200)
        self.assertEqual(self.browser.get('/app/api/logout/').status_code, 405)
        self.assertEqual(self.post('/app/api/logout/', {}).status_code, 200)
        self.assertEqual(self.browser.get('/app/api/companies/').status_code, 401)

    def test_password_change_invalidates_all_sessions(self):
        second = Client(enforce_csrf_checks=True)
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(self.login(second).status_code, 200)
        self.assertEqual(self.post('/app/api/password/', {'old_password': self.password,
                                                        'new_password': secrets.token_urlsafe(24)}).status_code, 200)
        self.assertEqual(self.browser.get('/app/api/companies/').status_code, 401)
        self.assertEqual(second.get('/app/api/companies/').status_code, 401)

    def test_reset_invalidates_existing_session(self):
        self.login()
        invite, token = create_invitation(actor=self.case.admin, email=self.case.customer.email,
                                          role='customer', company_id=self.case.company.pk, reset=True)
        anon = Client(enforce_csrf_checks=True)
        response = self.post('/app/api/invitations/accept/', {'token': token, 'email': invite.email,
                                                             'password': secrets.token_urlsafe(24)}, anon)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.browser.get('/app/api/companies/').status_code, 401)

    def test_disabled_account_and_removed_membership(self):
        self.login()
        Membership.objects.filter(user=self.case.customer).delete()
        self.assertEqual(self.browser.get('/app/api/companies/').json()['companies'], [])
        self.assertEqual(self.browser.get(f'/app/api/companies/{self.case.company.pk}/').status_code, 403)
        User.objects.filter(pk=self.case.customer.pk).update(is_active=False)
        self.assertEqual(self.browser.get('/app/api/companies/').status_code, 401)

    def test_reenabled_account_does_not_resurrect_old_sessions(self):
        self.login()
        set_account_active(actor=self.case.admin, user_id=self.case.customer.pk, active=False)
        set_account_active(actor=self.case.admin, user_id=self.case.customer.pk, active=True)
        self.assertEqual(self.browser.get('/app/api/companies/').status_code, 401)
        self.assertEqual(self.login().status_code, 200)

    def test_cross_tenant_and_mass_assignment_fail(self):
        self.login()
        self.assertEqual(self.browser.get(f'/app/api/companies/{self.case.other_company.pk}/').status_code, 403)
        self.assertEqual(self.post('/app/api/memberships/', {'user_id': self.case.customer.pk,
                                                          'company_id': self.case.other_company.pk}).status_code, 403)
        response = self.post('/app/api/invitations/accept/', {'token': 'not-a-real-invitation-token',
                             'email': 'x@example.test', 'password': self.password, 'role': 'admin'})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error'], 'invalid_fields')
        self.assertEqual(self.post('/app/api/companies/1/sales/', {'sales_id': []}).status_code, 400)

    def test_bad_credentials_are_generic_and_rate_limited(self):
        results = []
        for _ in range(6):
            results.append(self.post('/app/api/login/', {'email': 'absent@example.test', 'password': 'wrong'}))
        self.assertTrue(all(r.json()['error'] == 'invalid_credentials' for r in results[:5]))
        self.assertEqual(results[-1].status_code, 429)
        self.assertNotIn('absent', str(list(LoginThrottle.objects.values())))

    def test_public_registration_available_but_private_paths_rejected(self):
        self.assertEqual(self.browser.get('/app/register/').status_code, 200)
        for path in ['/var/app.sqlite3', '/var/secret.key', '/never-public-media/', '/config/settings.py']:
            with self.subTest(path=path):
                self.assertEqual(self.browser.get(path).status_code, 404)
        self.assertEqual(self.post('/app/api/invitations/', {'email': 'x@example.test', 'role': 'admin'}).status_code, 401)

    def test_proxy_and_remote_origins_cannot_open_trial(self):
        self.assertEqual(self.browser.get('/health/', HTTP_HOST='public.example.com').status_code, 400)
        self.assertEqual(self.browser.get('/health/', REMOTE_ADDR='172.16.1.1').status_code, 403)
        token = self.browser.get('/app/api/session/').json()['csrf_token']
        response = self.browser.post('/app/api/login/', {'email': self.case.customer.email, 'password': self.password},
                                     content_type='application/json', HTTP_X_CSRFTOKEN=token,
                                     HTTP_ORIGIN='http://127.0.0.1:8765')
        self.assertEqual(response.status_code, 403)

    def test_database_failure_never_reports_success_or_details(self):
        with patch('accounts.views.authenticate', side_effect=OperationalError('database secret internal')):
            response = self.login()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {'error': 'service_unavailable'})

    def test_malformed_json_and_unicode_are_client_errors(self):
        token = self.browser.get('/app/api/session/').json()['csrf_token']
        bodies = [b'{"email":"\\ud800@example.test","password":"bad"}', b'[' * 10000 + b'0' + b']' * 10000]
        for body in bodies:
            with self.subTest(length=len(body)):
                response = self.browser.post('/app/api/login/', body, content_type='application/json', HTTP_X_CSRFTOKEN=token)
                self.assertEqual(response.status_code, 400)

    def test_admin_can_revoke_invite_without_reissuing(self):
        invite, token = create_invitation(actor=self.case.admin, email='invitee@example.test',
                                          role='customer', company_id=self.case.company.pk)
        self.browser.force_login(self.case.admin)
        self.assertEqual(self.post(f'/app/api/invitations/{invite.pk}/revoke/', {}).status_code, 200)
        invite.refresh_from_db()
        self.assertIsNotNone(invite.revoked_at)
        self.assertEqual(self.browser.get('/app/api/invitations/').status_code, 200)
        self.assertNotIn(token, self.browser.get('/app/api/invitations/').content.decode())
