"""The selected grade survives normal registration and login; mobile content stays usable."""
import re
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import expect

from accounts.models import RegistrationMail
from tests.e2e import test_buyer_flow as buyer_flow
from tests.e2e.test_admin_pages import db_call


@override_settings(REGISTRATION_EMAIL_MODE='local',
    MIDDLEWARE=[m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware'])
class FrontendPriorityTests(LiveServerTestCase):
    host = '127.0.0.1'
    port = 0
    setUp = buyer_flow.BuyerJourneyTests.setUp
    tearDown = buyer_flow.BuyerJourneyTests.tearDown

    def test_selected_grade_registration_login_and_mobile_layout(self):
        self.output = Path(__file__).resolve().parents[2] / 'test-results'
        self.output.mkdir(exist_ok=True)
        context = self.browser.new_context(viewport={'width':390, 'height':844})
        self.contexts.append(context)
        page = context.new_page()
        page.on('pageerror', lambda error:self.errors.append(str(error)))
        page.goto(self.live_server_url + '/')
        expect(page.locator('.grade-row').first).to_be_visible()
        self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth'))
        self.assertLess(page.locator('.sales-products').bounding_box()['height'], 1800)
        self.assertLess(page.locator('#grade-list').bounding_box()['y'],
                        page.locator('.grade-preview').bounding_box()['y'])
        expect(page.locator('.sales-header-actions #support-launcher')).to_be_visible()
        page.locator('#support-launcher').click()
        expect(page.locator('#support-panel')).to_be_visible()
        page.keyboard.press('Escape')
        expect(page.locator('#support-panel')).to_be_hidden()
        page.set_viewport_size({'width':1440, 'height':1000})
        expect(page.locator('.sales-header-actions #support-launcher')).to_have_count(0)
        expect(page.locator('#support-launcher')).to_be_visible()
        page.set_viewport_size({'width':390, 'height':844})
        expect(page.locator('.sales-header-actions #support-launcher')).to_be_visible()
        page.locator('.sales-products').scroll_into_view_if_needed()
        page.screenshot(path=str(self.output/'frontend-products-mobile.png'))
        quote = page.locator('.grade-quote').first
        product_id = re.search(r'product=(\d+)', quote.get_attribute('data-business-target')).group(1)
        quote.click()
        expect(page.locator('#inquiry-entry-dialog')).to_be_visible()
        page.screenshot(path=str(self.output/'frontend-entry-mobile.png'))
        page.locator('#inquiry-dialog-register').click()
        form = page.locator('#registration-form')
        email = 'selected-grade-browser@example.test'
        password = 'Selected-grade-registration-92!'
        form.locator('[name=email]').fill(email)
        form.locator('[name=captcha]').fill('TEST1')
        with patch('accounts.registration.check_captcha'):
            form.locator('#send-code').click()
            expect(page.locator('#registration-status')).to_contain_text('Local trial')
        code = db_call(lambda:re.search(r'\d{6}', RegistrationMail.objects.get(recipient=email).body).group())
        form.locator('[name=phone_region]').select_option('SG')
        for key, value in {'code':code, 'full_name':'Selected Grade Buyer', 'country':'Singapore',
                           'mobile':'5550100', 'company_name':'Selected Grade Company',
                           'company_address':'Material Road 12', 'password':password,
                           'confirmation':password}.items():
            form.locator(f'[name={key}]').fill(value)
        form.locator('button[type=submit]').click()
        expect(page.locator('#registration-success')).to_be_visible()
        expect(page.locator('#registration-countdown')).to_have_text('3')
        page.wait_for_url('**/app/login/?next=*')
        expect(page.locator('#account-form [name=email]')).to_have_value(email)
        page.locator('#account-form [name=password]').fill(password)
        page.locator('#account-form button[type=submit]').click()
        page.wait_for_url('**/app/?product=*#inquiry-new')
        expect(page.locator('#inquiry-form [name=product_id]')).to_have_value(product_id)
        self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth'))
