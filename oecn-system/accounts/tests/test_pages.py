from django.test import TestCase
from accounts.models import User


class AccountPageTests(TestCase):
    def test_login_and_join_are_bilingual_semantic_forms(self):
        for path in ['/app/login/', '/app/join/']:
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'id="account-form"')
            self.assertContains(response, 'data-zh=')
            self.assertContains(response, 'autocomplete="')
            self.assertNotContains(response, 'https://fonts.')

    def test_password_page_requires_login(self):
        response = self.client.get('/app/password/')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/app/login/', response['Location'])

    def test_login_preserves_supported_target_for_guests_and_active_sessions(self):
        user = User.objects.create_user('returning@example.test')
        targets = {
            '/app/?product=42#inquiry-new': '/app/?product=42#inquiry-new',
            '/app/#inquiry-new': '/app/#inquiry-new',
            'http://testserver/app/?product=42#inquiry-new': '/app/?product=42#inquiry-new',
            '/app/?product=bad#inquiry-new': '/app/#inquiry-new',
            '/app/': '/app/',
            '/app/api/documents/42/download/': '/app/api/documents/42/download/',
            'http://testserver/app/api/documents/42/download/': '/app/api/documents/42/download/',
        }
        for authenticated in [False, True]:
            if authenticated:
                self.client.force_login(user)
            for supplied, expected in targets.items():
                with self.subTest(authenticated=authenticated, target=supplied):
                    response = self.client.get('/app/login/', {'next': supplied})
                    if authenticated:
                        self.assertRedirects(response, expected, fetch_redirect_response=False)
                    else:
                        self.assertContains(response, f'data-login-target="{expected}"')

    def test_unsupported_or_malformed_login_targets_fall_back_to_workspace(self):
        targets = [
            'https://elsewhere.example/app/?product=42', '//elsewhere.example/app/',
            'http://[', 'javascript:alert(1)', '/app/api/accounts/',
            'https://testserver/app/?product=42', '/app/?product=１２',
            '/app/api/documents/0/download/', '/app/api/documents/42/download/?next=//elsewhere.example',
            '/app/api/documents/42/download/#inquiry-new',
            'https://elsewhere.example/app/api/documents/42/download/',
        ]
        for authenticated in [False, True]:
            if authenticated:
                self.client.force_login(User.objects.create_user('active@example.test'))
            for target in targets:
                with self.subTest(authenticated=authenticated, target=target):
                    response = self.client.get('/app/login/', {'next': target})
                    if authenticated:
                        self.assertRedirects(response, '/app/', fetch_redirect_response=False)
                    else:
                        self.assertContains(response, 'data-login-target="/app/"')

    def test_registration_keeps_only_supported_inquiry_destinations(self):
        for target, expected in [('/app/?product=42#inquiry-new', '/app/?product=42#inquiry-new'),
                                 ('https://elsewhere.example/app/', '/app/'),
                                 ('/app/api/accounts/', '/app/')]:
            response = self.client.get('/app/register/', {'next': target})
            self.assertContains(response, f'data-login-target="{expected}"')
        response = self.client.get('/app/login/', {'next': '/app/?product=42#inquiry-new'})
        self.assertContains(response, '/app/register/?next=/app/%3Fproduct%3D42%23inquiry-new')
