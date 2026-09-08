import secrets
from pathlib import Path
from django.test import LiveServerTestCase
from playwright.sync_api import sync_playwright
from accounts.models import User
from accounts.services import create_invitation
from tests.factories import account_case


class AuthBrowserTests(LiveServerTestCase):
    host = '127.0.0.1'
    port = 8877

    def setUp(self):
        self.case = account_case()
        self.password = secrets.token_urlsafe(24)
        self.case.customer.set_password(self.password)
        self.case.customer.save()
        self.invite, self.token = create_invitation(actor=self.case.admin, email='invited@example.test',
            role='customer', company_id=self.case.company.pk)
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(channel='chrome', headless=True)
        self.page = self.browser.new_page(viewport={'width': 1440, 'height': 1000})
        self.errors = []
        self.page.on('pageerror', lambda error: self.errors.append(str(error)))

    def tearDown(self):
        self.browser.close()
        self.playwright.stop()
        self.assertEqual(self.errors, [])

    def test_real_invitation_signup_and_login(self):
        invite, token = self.invite, self.token
        self.page.goto(self.live_server_url + '/app/join/#' + token)
        self.page.wait_for_function('location.hash === ""')
        self.page.locator('[name=email]').fill(invite.email)
        self.page.locator('[name=password]').fill(self.password)
        self.page.locator('[name=confirmation]').fill(self.password)
        self.page.locator('button[type=submit]').click()
        self.page.locator('#account-status.success').wait_for()
        self.page.locator('#return-login').click()
        self.page.locator('[name=email]').fill(invite.email)
        self.page.locator('[name=password]').fill(self.password)
        self.page.locator('button[type=submit]').click()
        self.page.wait_for_url(self.live_server_url + '/app/')
        session = self.page.request.get(self.live_server_url + '/app/api/session/').json()
        self.assertEqual(session['user']['email'], invite.email)

    def test_language_errors_and_mobile_layout(self):
        self.page.goto(self.live_server_url + '/app/login/')
        self.page.locator('[data-lang=zh]').click()
        self.assertEqual(self.page.locator('h2').inner_text(), '欢迎回来。')
        self.page.locator('[name=email]').fill('absent@example.test')
        self.page.locator('[name=password]').fill('incorrect-password')
        self.page.locator('button[type=submit]').click()
        self.page.get_by_text('邮箱或密码不正确。', exact=True).wait_for()
        output = Path(__file__).resolve().parents[2] / 'test-results'
        output.mkdir(exist_ok=True)
        self.page.screenshot(path=str(output / 'auth-desktop.png'), full_page=True)
        for width in [360, 390, 768, 1440, 1920]:
            self.page.set_viewport_size({'width': width, 'height': 900})
            self.assertFalse(self.page.evaluate('document.documentElement.scrollWidth > innerWidth'))
        self.page.set_viewport_size({'width': 390, 'height': 844})
        self.page.screenshot(path=str(output / 'auth-mobile.png'), full_page=True)
        self.page.reload()
        self.assertEqual(self.page.locator('h2').inner_text(), '欢迎回来。')
