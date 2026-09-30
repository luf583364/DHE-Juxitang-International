"""Public website to authenticated inquiry, using an isolated random-port server."""
import secrets
from urllib.parse import quote

from django.conf import settings
from django.core.management import call_command
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import expect, sync_playwright

from tests.factories import account_case
from trading.models import Product


@override_settings(MIDDLEWARE=[
    middleware for middleware in settings.MIDDLEWARE
    if middleware != 'config.middleware.LocalTrialMiddleware'
])
class WebsiteEntryBrowserTests(LiveServerTestCase):
    # Only omit the production fixed-port guard; authentication and CSRF remain.
    host = '127.0.0.1'
    port = 0

    def setUp(self):
        self.case = account_case()
        call_command('seed_products', verbosity=0)
        self.product = Product.objects.get(model='PPH Y40')
        self.password = secrets.token_urlsafe(24)
        self.case.customer.set_password(self.password)
        self.case.customer.save()
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(channel='chrome', headless=True)
        self.page = self.browser.new_page(viewport={'width': 1440, 'height': 1000})
        self.errors = []
        self.page.on('pageerror', lambda error: self.errors.append(str(error)))

    def tearDown(self):
        self.browser.close()
        self.playwright.stop()
        self.assertEqual(self.errors, [])

    def sign_in(self):
        self.page.locator('[name=email]').fill(self.case.customer.email)
        self.page.locator('[name=password]').fill(self.password)
        self.page.locator('button[type=submit]').click()

    def test_catalog_row_signs_in_and_preserves_grade_and_return_target(self):
        target = f'/app/?product={self.product.pk}#inquiry-new'
        self.page.goto(self.live_server_url + '/')
        link = self.page.locator('.grade-row[data-code="PPH Y40"] .grade-quote')
        expect(link).to_have_attribute('href', '/app/login/?next=' + quote(target, safe=''))
        arrow = link.locator('i')
        expect(arrow).to_have_text('↗')
        link.hover()
        self.page.wait_for_timeout(250)
        rotation = arrow.evaluate('(node) => new DOMMatrixReadOnly(getComputedStyle(node).transform).a')
        self.assertAlmostEqual(rotation, 0.707, delta=0.05)
        link.click()
        dialog = self.page.locator('#inquiry-entry-dialog')
        expect(dialog).to_be_visible()
        expect(dialog.locator('#inquiry-dialog-model')).to_have_text('PPH Y40')
        expect(dialog.locator('#inquiry-dialog-login')).to_have_attribute('href', '/app/login/?next=' + quote(target, safe=''))
        dialog.locator('#inquiry-dialog-login').click()
        self.page.wait_for_url(lambda url: '/app/login/?next=' in url)
        self.sign_in()
        self.page.wait_for_url(self.live_server_url + target)
        expect(self.page.locator('[name=product_id]')).to_have_value(str(self.product.pk))
        expect(self.page.locator('#organization-name')).to_have_text(self.case.company.name)
        # A bookmark or another tab can still carry the login URL after login.
        self.page.goto(self.live_server_url + '/app/login/?next=' + quote(target, safe=''))
        self.page.wait_for_url(self.live_server_url + target)
        expect(self.page.locator('[name=product_id]')).to_have_value(str(self.product.pk))
        expect(self.page.locator('#organization-name')).to_have_text(self.case.company.name)

    def test_generic_inquiry_requires_login_and_continues_to_form(self):
        self.page.goto(self.live_server_url + '/')
        self.page.locator('.header-quote').click()
        dialog = self.page.locator('#inquiry-entry-dialog')
        expect(dialog).to_be_visible()
        expect(dialog.locator('#inquiry-dialog-model')).to_have_text('New inquiry')
        expect(dialog.locator('#inquiry-dialog-saved')).to_be_hidden()
        dialog.locator('#inquiry-dialog-login').click()
        self.page.wait_for_url(lambda url: '/app/login/?next=' in url)
        self.sign_in()
        self.page.wait_for_url(self.live_server_url + '/app/#inquiry-new')
        expect(self.page.locator('#inquiry-form')).to_be_visible()
        expect(self.page.locator('#organization-name')).to_have_text(self.case.company.name)

    def test_signed_in_customer_goes_directly_to_selected_inquiry(self):
        self.page.goto(self.live_server_url + '/app/login/')
        self.sign_in()
        self.page.wait_for_url(self.live_server_url + '/app/')
        self.page.goto(self.live_server_url + '/')
        self.page.locator('.grade-row[data-code="PPH Y40"] .grade-quote').click()
        self.page.wait_for_url(self.live_server_url + f'/app/?product={self.product.pk}#inquiry-new')
        expect(self.page.locator('[name=product_id]')).to_have_value(str(self.product.pk))

    def test_contact_section_opens_customer_service(self):
        self.page.goto(self.live_server_url + '/#contact')
        expect(self.page.locator('#contact')).to_contain_text('callinhao@chinadhe.com')
        self.page.locator('#sales-contact-open').click()
        expect(self.page.locator('#support-panel')).to_be_visible()
        expect(self.page.locator('#support-input')).to_be_focused()

    def test_malformed_next_still_completes_login(self):
        self.page.goto(self.live_server_url + '/app/login/?next=' + quote('http://[', safe=''))
        self.sign_in()
        self.page.wait_for_url(self.live_server_url + '/app/')
        expect(self.page.get_by_role('navigation', name='Workspace navigation')).to_be_visible()
