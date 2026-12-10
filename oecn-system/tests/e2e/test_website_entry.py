"""Public website to authenticated inquiry, using an isolated random-port server."""
import secrets
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote

from django.conf import settings
from django.core.management import call_command
from django.db import connections
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import expect, sync_playwright

from tests.factories import account_case
from trading.models import Product
from documents.services import store_document
from documents.tests.test_storage import pdf_upload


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
        expect(self.page.locator('#organization-name')).to_have_text('Company purchasing space')
        # A bookmark or another tab can still carry the login URL after login.
        self.page.goto(self.live_server_url + '/app/login/?next=' + quote(target, safe=''))
        self.page.wait_for_url(self.live_server_url + target)
        expect(self.page.locator('[name=product_id]')).to_have_value(str(self.product.pk))
        expect(self.page.locator('#organization-name')).to_have_text('Company purchasing space')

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
        expect(self.page.locator('#organization-name')).to_have_text('Company purchasing space')

    def test_registration_setting_matches_home_dialog_and_login(self):
        target = f'/app/?product={self.product.pk}#inquiry-new'
        for mode in ('local', 'smtp', 'disabled'):
            with self.subTest(mode=mode), override_settings(REGISTRATION_EMAIL_MODE=mode):
                self.page.goto(self.live_server_url + '/')
                self.page.locator('.grade-row[data-code="PPH Y40"] .grade-quote').click()
                dialog = self.page.locator('#inquiry-entry-dialog')
                expect(dialog).to_be_visible()
                expect(dialog.locator('#inquiry-dialog-login')).to_have_attribute(
                    'href', '/app/login/?next=' + quote(target, safe=''))
                if mode == 'disabled':
                    expect(dialog.locator('#inquiry-dialog-register')).to_have_count(0)
                    expect(dialog).to_contain_text('Self-registration is temporarily unavailable')
                    self.page.locator('#inquiry-dialog-close').click()
                    self.page.locator('#language-toggle').click()
                    self.page.locator('.header-quote').click()
                    expect(dialog).to_be_visible()
                    expect(dialog).to_contain_text('自助注册暂时关闭，请联系管理员开通账号。')
                    expect(dialog.locator('#inquiry-dialog-register')).to_have_count(0)
                    self.page.locator('#inquiry-dialog-close').click()
                    self.page.locator('#language-toggle').click()
                    self.page.locator('.grade-row[data-code="PPH Y40"] .grade-quote').click()
                else:
                    expect(dialog.locator('#inquiry-dialog-register')).to_have_attribute(
                        'href', '/app/register/?next=' + quote(target, safe=''))
                dialog.locator('#inquiry-dialog-login').click()
                self.page.wait_for_url(lambda url: '/app/login/?next=' in url)
                expect(self.page.locator('.registration-entry a')).to_have_count(
                    0 if mode == 'disabled' else 1)
                if mode == 'disabled':
                    self.sign_in()
                    self.page.wait_for_url(self.live_server_url + target)
                    expect(self.page.locator('[name=product_id]')).to_have_value(str(self.product.pk))

    def test_signed_in_customer_goes_directly_to_selected_inquiry(self):
        self.page.goto(self.live_server_url + '/app/login/')
        self.sign_in()
        self.page.wait_for_url(self.live_server_url + '/app/')
        self.page.goto(self.live_server_url + '/')
        self.page.locator('.grade-row[data-code="PPH Y40"] .grade-quote').click()
        self.page.wait_for_url(self.live_server_url + f'/app/?product={self.product.pk}#inquiry-new')
        expect(self.page.locator('[name=product_id]')).to_have_value(str(self.product.pk))

    def test_technical_document_download_continues_after_sign_in(self):
        def attach_document():
            try:
                document = store_document(actor=self.case.admin, company_id=None, kind='product',
                                          uploaded_file=pdf_upload())
                Product.objects.filter(pk=self.product.pk).update(technical_document=document)
                return document.pk
            finally:
                connections.close_all()
        with TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            with ThreadPoolExecutor(max_workers=1) as executor:
                document_id = executor.submit(attach_document).result()
            target = f'/app/api/documents/{document_id}/download/'
            self.page.goto(self.live_server_url + '/')
            self.page.locator('.grade-row[data-code="PPH Y40"] .grade-select').click()
            self.page.locator('#grade-document').click()
            self.page.wait_for_url(self.live_server_url + '/app/login/?next=' + quote(target, safe=''))
            with self.page.expect_download() as pending:
                self.sign_in()
            download = pending.value
            self.assertIsNone(download.failure())
            self.assertEqual(download.url, self.live_server_url + target)
            self.assertTrue(Path(download.path()).read_bytes().startswith(b'%PDF'))
            expect(self.page.locator('#inquiry-form')).to_have_count(0)

    def test_contact_section_opens_customer_service(self):
        self.page.goto(self.live_server_url + '/#contact')
        expect(self.page.locator('.sales-contact-email')).to_have_text('cailinhao@chinadhe.com')
        expect(self.page.locator('.sales-contact-email')).to_have_attribute('href', 'mailto:cailinhao@chinadhe.com')
        self.page.locator('#sales-contact-open').click()
        expect(self.page.locator('#support-panel')).to_be_visible()
        expect(self.page.locator('#support-input')).to_be_focused()

    def test_grade_preview_applications_follow_selection_and_language(self):
        applications = {
            'PPH Y16': ('appliance housings', '家电外壳'),
            'PPH Y26': ('artificial grass yarn', '草坪丝'),
            'PPH Y40': ('filter fabrics', '滤布'),
            'OEGQ800': ('robotics', '机器人'),
            'OEGQ1000': ('premium sports equipment', '高端运动器材'),
        }
        self.page.goto(self.live_server_url + '/')
        description = self.page.locator('#grade-description')
        caption = self.page.locator('.grade-preview .material-image-note')
        for width in (1440, 390):
            self.page.set_viewport_size({'width': width, 'height': 1000})
            for language, index in (('en', 0), ('zh-CN', 1)):
                if self.page.locator('html').get_attribute('lang') != language:
                    self.page.locator('#language-toggle').click()
                expect(caption).to_have_text('Material illustration · not a grade photograph' if index == 0 else '材料示意图·非具体牌号实拍')
                for model, expected in applications.items():
                    self.page.locator(f'.grade-row[data-code="{model}"] .grade-select').focus()
                    expect(self.page.locator('#grade-preview-model')).to_have_text(model)
                    expect(description).to_contain_text(expected[index])
                    expect(description).to_be_visible()
                self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'))

        # Existing editable product descriptions override the published defaults.
        self.product.description_en = 'Custom application for this grade.'
        self.product.description_zh = '此牌号的自定义应用介绍。'
        with ThreadPoolExecutor(max_workers=1) as executor:
            executor.submit(self.product.save).result()
            executor.submit(Product.objects.create, model='CUSTOM PP', family='pp').result()
        self.page.reload()
        self.page.locator('.grade-row[data-code="PPH Y40"] .grade-select').focus()
        expect(description).to_have_text(self.product.description_zh)
        self.page.locator('#language-toggle').click()
        expect(description).to_have_text(self.product.description_en)
        self.page.locator('.grade-row[data-code="CUSTOM PP"] .grade-select').focus()
        expect(description).to_be_hidden()
        expect(description).to_be_empty()

    def test_selection_opens_customer_service_before_and_after_sign_in(self):
        for signed_in in (False, True):
            with self.subTest(signed_in=signed_in):
                if signed_in:
                    self.page.goto(self.live_server_url + '/app/login/')
                    self.sign_in()
                    self.page.wait_for_url(self.live_server_url + '/app/')
                self.page.goto(self.live_server_url + '/#selection')
                self.page.locator('#sales-selection-open').click()
                expect(self.page.locator('#support-panel')).to_be_visible()
                expect(self.page.locator('#support-input')).to_be_focused()
                expect(self.page.locator('#inquiry-entry-dialog')).to_be_hidden()
                expect(self.page).to_have_url(self.live_server_url + '/#selection')
                self.page.keyboard.press('Escape')
                expect(self.page.locator('#support-panel')).to_be_hidden()

    def test_malformed_next_still_completes_login(self):
        self.page.goto(self.live_server_url + '/app/login/?next=' + quote('http://[', safe=''))
        self.sign_in()
        self.page.wait_for_url(self.live_server_url + '/app/')
        expect(self.page.get_by_role('navigation', name='Workspace navigation')).to_be_visible()
