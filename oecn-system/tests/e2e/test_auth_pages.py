import secrets
from pathlib import Path
from django.conf import settings
from django.test import LiveServerTestCase, override_settings
from django.core.management import call_command
from playwright.sync_api import sync_playwright
from accounts.models import User
from accounts.services import create_invitation
from tests.factories import account_case
from trading.models import Product


@override_settings(MIDDLEWARE=[m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware'])
class AuthBrowserTests(LiveServerTestCase):
    host = '127.0.0.1'
    port = 0

    def setUp(self):
        self.case = account_case()
        call_command('seed_products', verbosity=0)
        self.product = Product.objects.get(model='PPH Y40')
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
        password = 'invited8'
        self.page.goto(self.live_server_url + '/app/join/#' + token)
        self.page.wait_for_function('location.hash === ""')
        self.assertEqual(self.page.locator('body').get_attribute('class'), 'auth-designed auth-join')
        self.assertGreater(self.page.locator('.story-material img').evaluate('image=>image.naturalWidth'), 0)
        self.assertEqual(self.page.locator('[name=password]').get_attribute('minlength'), '8')
        self.page.locator('[name=email]').fill(invite.email)
        self.page.locator('[name=password]').fill(password)
        self.page.locator('[name=confirmation]').fill(password)
        self.page.locator('[data-lang=zh]').click()
        self.assertIn('8', self.page.locator('#password-hint').inner_text())
        output = Path(__file__).resolve().parents[2] / 'test-results'
        output.mkdir(exist_ok=True)
        for width in [360, 390, 768, 1440, 1920]:
            self.page.set_viewport_size({'width': width, 'height': 1080 if width == 1920 else 900})
            self.assertFalse(self.page.evaluate('document.documentElement.scrollWidth > innerWidth'), width)
            if width in [390, 1920]:
                self.page.screenshot(path=str(output / f'auth-join-{width}.png'), full_page=True, animations='disabled')
        self.page.locator('button[type=submit]').click()
        self.page.locator('#account-status.success').wait_for()
        self.page.locator('#return-login').click()
        self.page.locator('[name=email]').fill(invite.email)
        self.page.locator('[name=password]').fill(password)
        self.page.locator('button[type=submit]').click()
        self.page.wait_for_url(self.live_server_url + '/app/')
        session = self.page.request.get(self.live_server_url + '/app/api/session/').json()
        self.assertEqual(session['user']['email'], invite.email)
        self.page.goto(self.live_server_url + '/app/password/')
        self.assertEqual(self.page.locator('body').get_attribute('class'), 'auth-designed auth-password')
        for width in [390, 1920]:
            self.page.set_viewport_size({'width': width, 'height': 1080 if width == 1920 else 844})
            self.assertFalse(self.page.evaluate('document.documentElement.scrollWidth > innerWidth'), width)
            self.page.screenshot(path=str(output / f'auth-password-{width}.png'), full_page=True, animations='disabled')
        self.page.locator('[name=old_password]').fill(password)
        self.page.locator('[name=password]').fill('invited9')
        self.page.locator('[name=confirmation]').fill('invited9')
        self.page.locator('button[type=submit]').click()
        self.page.locator('#account-status.success').wait_for()
        self.assertIsNone(self.page.request.get(self.live_server_url + '/app/api/session/').json()['user'])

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

    def test_home_workspace_and_selected_quote_continue_after_login(self):
        product = self.product
        self.page.goto(self.live_server_url + '/')
        workspace = self.page.locator('header [data-workspace-link]')
        workspace.wait_for()
        self.assertTrue(workspace.is_visible())
        self.page.wait_for_function("document.querySelector('header [data-workspace-link]').getAttribute('href').startsWith('/app/login/')")
        self.page.wait_for_function(f"document.querySelector('#grade-preview-quote').dataset.businessTarget.includes('product={product.pk}')")
        self.page.locator('#grade-preview-quote').click()
        self.page.locator('#inquiry-dialog-login').click()
        self.page.wait_for_url(lambda url: '/app/login/?next=' in url)
        self.page.locator('[name=email]').fill(self.case.customer.email)
        self.page.locator('[name=password]').fill(self.password)
        self.page.locator('button[type=submit]').click()
        self.page.wait_for_url(f'{self.live_server_url}/app/?product={product.pk}#inquiry-new')
        self.page.locator('#inquiry-form').wait_for()
        self.assertEqual(self.page.locator('[name=product_id]').input_value(), str(product.pk))
