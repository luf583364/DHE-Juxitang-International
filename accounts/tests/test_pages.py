from django.test import TestCase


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
