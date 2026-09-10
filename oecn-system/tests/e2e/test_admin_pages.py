import secrets
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import sync_playwright
from playwright.sync_api import expect
from accounts.models import Invitation, User, Membership
from tests.factories import account_case
from trading.models import Product
from documents.tests.test_storage import pdf_upload
from events.models import AuditEvent
from django.db import close_old_connections


def db_call(function):
    def run():
        close_old_connections()
        try:
            return function()
        finally:
            close_old_connections()
    with ThreadPoolExecutor(max_workers=1) as executor:
        return executor.submit(run).result()


class AdminBrowserTests(LiveServerTestCase):
    host = '127.0.0.1'
    port = 8877

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        settings = override_settings(MEDIA_ROOT=temp.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.case = account_case()
        self.password = secrets.token_urlsafe(24)
        self.case.admin.set_password(self.password)
        self.case.admin.save()
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(channel='chrome', headless=True)
        self.page = self.browser.new_page(viewport={'width': 1440, 'height': 1050})
        self.errors = []
        self.js_responses = []
        self.console_errors = []
        self.page.on('pageerror', lambda error: self.errors.append(error.stack or str(error)))
        self.page.on('response', lambda response: self.js_responses.append(response) if '/static/js/' in response.url else None)
        self.page.on('console', lambda message: self.console_errors.append((message.text, message.location)) if message.type == 'error' else None)
        self.page.add_init_script("window.addEventListener('error', event => console.error(JSON.stringify({message:event.message, file:event.filename, line:event.lineno, column:event.colno})))")
        self.page.on('dialog', lambda dialog: dialog.accept())
        self.page.goto(self.live_server_url + '/app/login/')
        self.page.locator('[name=email]').fill(self.case.admin.email)
        self.page.locator('[name=password]').fill(self.password)
        self.page.locator('button[type=submit]').click()
        self.page.wait_for_url(self.live_server_url + '/app/')

    def tearDown(self):
        self.browser.close()
        self.playwright.stop()
        self.assertEqual(self.errors, [])

    def go(self, route, heading):
        self.js_responses.clear()
        self.page.goto(self.live_server_url + '/app/#' + route)
        try:
            self.page.get_by_role('heading', name=heading, exact=True).wait_for(timeout=10000)
        except Exception:
            import hashlib
            print('Browser diagnostics:', self.console_errors)
            for response in self.js_responses:
                filename = response.url.split('/')[-1]
                try:
                    body = response.body()
                except Exception:
                    continue
                local = (Path(__file__).resolve().parents[2] / 'static/js' / filename).read_bytes()
                print('JS bytes:', filename, response.status, len(body), len(local), body == local,
                      hashlib.sha256(body).hexdigest(), hashlib.sha256(local).hexdigest())
            raise

    def test_invitation_link_revoke_reset_and_no_persistent_token(self):
        self.go('admin-users', '账号与邀请')
        form = self.page.locator('#invite-form')
        form.locator('[name=email]').fill('admin-page-invite@example.test')
        form.locator('[name=company_id]').select_option(str(self.case.company.pk))
        form.locator('button[type=submit]').click()
        self.page.locator('#invite-result').wait_for()
        invite = db_call(lambda: Invitation.objects.get(email='admin-page-invite@example.test'))
        link = self.page.locator('[name=invitation_link]').input_value()
        token = link.split('#')[1]
        self.assertTrue(link.startswith(self.live_server_url + '/app/join/#'))
        storage = self.page.evaluate('JSON.stringify({local: {...localStorage}, session: {...sessionStorage}})')
        self.assertNotIn(token, storage)
        self.page.reload()
        self.page.get_by_role('heading', name='账号与邀请', exact=True).wait_for()
        self.assertEqual(self.page.locator('#invite-result').count(), 0)
        self.page.locator(f'[data-revoke="{invite.pk}"]').click()
        self.page.get_by_text('邀请已撤销。', exact=True).wait_for()
        db_call(invite.refresh_from_db)
        self.assertIsNotNone(invite.revoked_at)
        self.page.locator(f'[data-reset="{self.case.customer.pk}"]').click()
        self.page.locator('#invite-result').wait_for()
        reset = db_call(lambda: Invitation.objects.filter(reset_user=self.case.customer).latest('id'))
        self.assertIsNone(reset.consumed_at)

    def test_member_association_and_account_status_are_real(self):
        self.go('admin-users', '账号与邀请')
        form = self.page.locator(f'.member-form[data-user-id="{self.case.customer.pk}"]')
        form.locator('select').select_option(str(self.case.other_company.pk))
        form.locator('button[type=submit]').click()
        self.page.get_by_text('企业关联已保存。', exact=True).wait_for()
        self.assertEqual(db_call(lambda: Membership.objects.get(user=self.case.customer).company_id), self.case.other_company.pk)
        self.page.locator(f'[data-status="{self.case.customer.pk}"]').click()
        self.page.get_by_text('账号状态已更新。', exact=True).wait_for()
        self.assertFalse(db_call(lambda: User.objects.get(pk=self.case.customer.pk).is_active))
        self.page.locator(f'[data-status="{self.case.customer.pk}"]').click()
        self.page.wait_for_function('(id) => document.querySelector(`[data-user="${id}"] .badge.approved`) !== null',
                                    arg=self.case.customer.pk)
        self.assertTrue(db_call(lambda: User.objects.get(pk=self.case.customer.pk).is_active))

    def test_product_bilingual_attachment_unlisting_and_read_only_records(self):
        self.go('admin-product-new', '新增产品')
        form = self.page.locator('#product-form')
        for name, value in {'model': 'BROWSER TEST PP', 'name_zh': '浏览器测试树脂', 'name_en': 'Browser test resin',
                            'description_zh': '仅限内部测试', 'description_en': 'Internal testing only'}.items():
            form.locator(f'[name={name}]').fill(value)
        upload = pdf_upload()
        file_payload = {'name': upload.name, 'mimeType': 'application/pdf', 'buffer': upload.read()}
        form.locator('[name=file]').set_input_files(file_payload)
        expect(form.locator('#product-file-title')).to_have_text(upload.name)
        form.locator('#clear-product-file').click()
        self.assertEqual(form.locator('[name=file]').evaluate('(el)=>el.files.length'), 0)
        expect(form.locator('#clear-product-file')).to_be_hidden()
        expect(form.locator('[name=file]')).to_be_focused()
        form.locator('[name=file]').set_input_files(file_payload)
        output = Path(__file__).resolve().parents[2] / 'test-results'
        output.mkdir(exist_ok=True)
        self.page.screenshot(path=str(output / 'admin-product-editor-desktop.png'), full_page=True)
        for width in [360, 390, 768, 1440, 1920]:
            self.page.set_viewport_size({'width': width, 'height': 1000})
            self.assertFalse(self.page.evaluate('document.documentElement.scrollWidth > innerWidth'), width)
        self.page.set_viewport_size({'width': 390, 'height': 900})
        self.page.screenshot(path=str(output / 'admin-product-editor-mobile.png'), full_page=True)
        self.page.set_viewport_size({'width': 1440, 'height': 1050})
        form.locator('button[type=submit]').click()
        self.page.get_by_role('heading', name='产品维护', exact=True).wait_for()
        product = db_call(lambda: Product.objects.get(model='BROWSER TEST PP'))
        self.assertEqual(product.description_en, 'Internal testing only')
        self.assertIsNotNone(product.technical_document_id)
        self.go(f'admin-product-{product.pk}', '编辑产品 · BROWSER TEST PP')
        expect(self.page.get_by_text('已保存的附件', exact=True)).to_be_visible()
        self.page.locator('[name=model]').fill('UNSAVED EDIT')
        self.page.locator('.product-cancel').click()
        self.page.get_by_role('heading', name='产品维护', exact=True).wait_for()
        db_call(product.refresh_from_db)
        self.assertEqual(product.model, 'BROWSER TEST PP')
        self.page.locator(f'[data-toggle-product="{product.pk}"]').click()
        self.page.get_by_text('产品上下架状态已更新。', exact=True).wait_for()
        db_call(product.refresh_from_db)
        self.assertFalse(product.is_active)
        self.go('admin-audit', '操作审计')
        self.page.get_by_text('product.saved', exact=True).first.wait_for()
        self.assertFalse(self.page.locator('input[name=password]').count())
        self.go('admin-mail', '测试发件箱')
        self.page.get_by_text('测试发件箱 · 未发送。', exact=False).wait_for()

    def test_admin_responsive_layout_and_rendered_user_text_is_escaped(self):
        db_call(lambda: Product.objects.create(model='<img src=x onerror=alert(1)>', family='pp', name_en='<script>bad</script>',
                                               name_zh='仅测试', unit='kg'))
        self.go('admin-products', '产品维护')
        self.assertEqual(self.page.locator('main img').count(), 0)
        output = Path(__file__).resolve().parents[2] / 'test-results'
        output.mkdir(exist_ok=True)
        self.page.screenshot(path=str(output / 'admin-products-desktop.png'), full_page=True)
        for width in [360, 390, 768, 1440, 1920]:
            self.page.set_viewport_size({'width': width, 'height': 900})
            self.assertFalse(self.page.evaluate('document.documentElement.scrollWidth > innerWidth'))
        self.page.set_viewport_size({'width': 390, 'height': 900})
        self.page.screenshot(path=str(output / 'admin-products-mobile.png'), full_page=True)

    def test_stale_product_save_shows_error_and_keeps_unsaved_entries(self):
        product = db_call(lambda: Product.objects.create(model='STALE TEST PP', family='pp', name_en='Test resin', name_zh='测试树脂', unit='kg'))
        self.go(f'admin-product-{product.pk}', '编辑产品 · STALE TEST PP')
        form = self.page.locator('#product-form')
        form.locator('[name=description_zh]').fill('这段尚未保存的内容必须保留')
        db_call(lambda: Product.objects.filter(pk=product.pk).update(revision=2, name_en='Updated elsewhere'))
        form.locator('button[type=submit]').click()
        self.page.locator('#global-message.error').wait_for()
        self.assertIn('版本已变更', self.page.locator('#global-message').inner_text())
        self.assertEqual(form.locator('[name=description_zh]').input_value(), '这段尚未保存的内容必须保留')
        db_call(product.refresh_from_db)
        self.assertEqual(product.description_zh, '')
        self.assertEqual(product.name_en, 'Updated elsewhere')
