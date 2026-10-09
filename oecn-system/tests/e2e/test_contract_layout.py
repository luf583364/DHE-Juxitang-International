"""Contract attachment interaction and real version transitions in Chrome."""
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import expect, sync_playwright

from documents.tests.test_storage import pdf_upload
from tests.e2e import test_buyer_flow as buyer_flow
from tests.e2e.test_admin_pages import db_call
from trading.contracts import confirm_contract, mark_executing, upload_contract
from trading.quotes import accept_quote
from trading.tests.test_quotes import publish_case, quote_case


@override_settings(MIDDLEWARE=[m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware'])
class ContractLayoutTests(LiveServerTestCase):
    host = '127.0.0.1'
    port = 0
    login = buyer_flow.BuyerJourneyTests.login
    route = buyer_flow.BuyerJourneyTests.route
    tearDown = buyer_flow.BuyerJourneyTests.tearDown

    def setUp(self):
        self.media = TemporaryDirectory(prefix='oecn-contract-layout-')
        self.settings = override_settings(MEDIA_ROOT=self.media.name)
        self.settings.enable()
        self.case = quote_case()
        self.password = secrets.token_urlsafe(24)
        for user in [self.case.customer, self.case.admin, self.case.sales]:
            user.set_password(self.password)
            user.save()
        self.order = accept_quote(actor=self.case.customer, quote_id=publish_case(self.case).pk)
        self.pdf = {'name': 'INTERNAL-TEST-CONTRACT-' + 'REVIEWVERSION' * 9 + '.pdf',
                    'mimeType': 'application/pdf', 'buffer': pdf_upload().read()}
        self.output = Path(__file__).resolve().parents[2] / 'test-results'
        self.output.mkdir(exist_ok=True)
        self.pw = sync_playwright().start()
        self.browser = self.pw.chromium.launch(channel='chrome', headless=True)
        self.errors = []
        self.contexts = []

    def open_contract(self, user):
        page = self.login(user.email)
        self.route(page, f'order-{self.order.pk}', '.contract-upload-section')
        expect(page.locator('.contract-file-picker')).to_be_visible()
        return page

    def order_data(self, page):
        return page.request.get(self.live_server_url + f'/app/api/orders/{self.order.pk}/').json()

    def assert_no_overflow(self, page, *, screenshots=False):
        page.locator('#upload-contract').evaluate("el=>{for(let p=el.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true}")
        for width in [390, 768, 1920]:
            page.set_viewport_size({'width': width, 'height': 1080})
            self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth'), width)
            reason = page.locator('#upload-contract [name=reason]').bounding_box()
            options = page.locator('.contract-option-items').bounding_box()
            if width == 1920:
                self.assertAlmostEqual(reason['y'], options['y'], delta=1)
                self.assertAlmostEqual(reason['y'] + reason['height'], options['y'] + options['height'], delta=1)
            else:
                self.assertAlmostEqual(reason['x'], options['x'], delta=1)
                self.assertGreaterEqual(options['y'], reason['y'] + reason['height'])
            if screenshots:
                page.locator('.contract-upload-section').scroll_into_view_if_needed()
                page.screenshot(path=str(self.output / f'contract-upload-card-{width}.png'))

    def screenshot_contract_area(self, page, filename):
        page.evaluate('window.scrollTo(0,0)')
        clip = page.locator('.contract-records, .contract-upload-section').evaluate_all('''elements => {
            const boxes=elements.map(element=>element.getBoundingClientRect());
            const x=Math.min(...boxes.map(box=>box.left)), y=Math.min(...boxes.map(box=>box.top));
            return {x,y,width:Math.max(...boxes.map(box=>box.right))-x,
                    height:Math.max(...boxes.map(box=>box.bottom))-y};
        }''')
        page.screenshot(path=str(self.output / filename), clip=clip, full_page=True)

    def test_admin_file_card_select_clear_long_name_and_real_upload(self):
        page = self.open_contract(self.case.admin)
        form = page.locator('#upload-contract')
        file_input = form.locator('[name=file]')
        expect(page.locator('#contract-file-remove')).to_be_hidden()
        with page.expect_file_chooser() as chooser:
            page.locator('.contract-file-picker').click()
        chooser.value.set_files(self.pdf)
        expect(page.locator('#contract-file-name')).to_have_text(self.pdf['name'])
        expect(page.locator('#contract-file-remove')).to_be_visible()
        self.assertEqual(file_input.evaluate('(input) => input.files[0].name'), self.pdf['name'])
        self.assert_no_overflow(page, screenshots=True)
        page.locator('#contract-file-remove').click()
        self.assertEqual(file_input.evaluate('(input) => input.files.length'), 0)
        expect(page.locator('#contract-file-remove')).to_be_hidden()
        expect(file_input).to_be_focused()
        file_input.set_input_files(self.pdf)
        form.locator('[name=change_commercial]').check()
        form.locator('[name=quantity]').fill('-1')
        form.locator('[name=change_commercial]').uncheck()
        expect(page.locator('#commercial-fields')).to_be_hidden()
        form.locator('[name=reason]').fill('内部验收：按已成交条款上传首次合同。')
        form.locator('button[type=submit]').click()
        expect(page.locator('#global-message')).to_have_text('新合同版本已上传，需客户重新确认。')
        order = self.order_data(page)
        self.assertEqual(order['status'], 'pending_contract')
        self.assertEqual(len(order['contracts']), 1)
        self.assertEqual(order['contracts'][0]['version'], 1)
        self.assertEqual(order['contracts'][0]['filename'], self.pdf['name'])
        self.assertEqual(order['contracts'][0]['uploaded_by'], self.case.admin.pk)
        self.assertEqual(order['current_snapshot'], order['snapshot'])
        self.assert_no_overflow(page)
        self.screenshot_contract_area(page, 'contract-records-and-upload-desktop.png')
        buyer = self.login(self.case.customer.email)
        self.route(buyer, f'order-{self.order.pk}', '#confirm-contract')
        expect(buyer.locator('.contract-upload-section')).to_have_count(0)
        download = buyer.request.get(self.live_server_url + f'/app/api/documents/{order["contracts"][0]["document_id"]}/download/')
        self.assertEqual(download.status, 200)
        self.assertEqual(download.body(), self.pdf['buffer'])

    def test_sales_invalid_files_and_failed_upload_preserve_selection_for_retry(self):
        page = self.open_contract(self.case.sales)
        form = page.locator('#upload-contract')
        file_input = form.locator('[name=file]')
        uploads = []

        def upload(route):
            uploads.append(route.request)
            if len(uploads) == 1:
                route.fulfill(status=503, json={'error': 'file_storage_unavailable'})
            else:
                route.continue_()

        page.route(f'**/app/api/orders/{self.order.pk}/contracts/', upload)
        invalid_files = [
            {'name': 'unsupported.txt', 'mimeType': 'text/plain', 'buffer': b'not a supported contract'},
            {'name': 'too-large.pdf', 'mimeType': 'application/pdf', 'buffer': b'%PDF-' + b'0' * (10 * 1024 * 1024)},
        ]
        for payload in invalid_files:
            file_input.set_input_files(payload)
            expect(page.locator('#contract-file-error')).to_be_visible()
            self.assertTrue(page.locator('#contract-file-error').inner_text().strip())
            form.locator('button[type=submit]').click()
            self.assertEqual(len(uploads), 0)
            self.assertEqual(self.order_data(page)['contracts'], [])
        file_input.set_input_files(self.pdf)
        expect(page.locator('#contract-file-error')).to_be_hidden()
        reason = 'Keep this selection and explanation after a storage failure / 上传失败后保留。'
        form.locator('[name=reason]').fill(reason)
        form.locator('button[type=submit]').click()
        expect(page.locator('#global-message.error')).to_be_visible()
        self.assertEqual(len(uploads), 1)
        self.assertEqual(self.order_data(page)['contracts'], [])
        expect(form.locator('[name=reason]')).to_have_value(reason)
        expect(page.locator('#contract-file-name')).to_have_text(self.pdf['name'])
        self.assertEqual(file_input.evaluate('(input) => input.files[0].name'), self.pdf['name'])
        expect(page.locator('#contract-file-remove')).to_be_enabled()
        expect(form.locator('button[type=submit]')).to_be_enabled()
        form.locator('button[type=submit]').click()
        expect(page.locator('#global-message')).to_have_text('新合同版本已上传，需客户重新确认。')
        self.assertEqual(len(uploads), 2)
        order = self.order_data(page)
        self.assertEqual(len(order['contracts']), 1)
        self.assertEqual(order['contracts'][0]['reason'], reason)
        self.assertEqual(order['contracts'][0]['uploaded_by'], self.case.sales.pk)

    def test_executing_replacement_requires_pause_and_confirmed_commercial_fees(self):
        def execute():
            uploaded = pdf_upload()
            uploaded.name = 'OECN-聚丙烯采购合同-v1.pdf'
            contract = upload_contract(actor=self.case.sales, order_id=self.order.pk, uploaded_file=uploaded,
                                       expected_revision=self.order.revision)
            self.order.refresh_from_db()
            confirm_contract(actor=self.case.customer, contract_id=contract.pk, expected_revision=self.order.revision)
            self.order.refresh_from_db()
            return mark_executing(actor=self.case.sales, order_id=self.order.pk, expected_revision=self.order.revision)

        self.order = db_call(execute)
        page = self.open_contract(self.case.admin)
        before = self.order_data(page)
        self.assertEqual(before['status'], 'executing')
        form = page.locator('#upload-contract')
        file_input = form.locator('[name=file]')
        file_input.set_input_files({**self.pdf, 'name': 'OECN-聚丙烯采购合同-v2.pdf'})
        form.locator('[name=reason]').fill('内部验收：数量调整，暂停执行并重新确认合同。')
        expect(page.locator('#commercial-fields')).to_be_hidden()
        for width in [1920, 390]:
            page.set_viewport_size({'width': width, 'height': 1080})
            self.screenshot_contract_area(page, f'contract-executing-upload-preview-{width}.png')
        form.locator('[name=change_commercial]').check()
        expect(page.locator('#commercial-fields')).to_be_visible()
        form.locator('[name=quantity]').fill('1500.000')
        form.locator('[name=change_commercial]').uncheck()
        expect(page.locator('#commercial-fields')).to_be_hidden()
        form.locator('[name=change_commercial]').check()
        expect(form.locator('[name=quantity]')).to_have_value('1500.000')
        expect(form.locator('[name=pause_acknowledgement]')).to_be_visible()
        self.assert_no_overflow(page)
        uploads = []
        page.on('request', lambda request: uploads.append(request)
                if request.method == 'POST' and request.url.endswith(f'/orders/{self.order.pk}/contracts/') else None)
        form.locator('[name=pause_acknowledgement]').check()
        form.locator('button[type=submit]').click()
        expect(page.locator('#global-message.error')).to_be_visible()
        self.assertEqual(len(uploads), 0)
        form.locator('[name=fees_final]').check()
        form.locator('[name=pause_acknowledgement]').uncheck()
        form.locator('button[type=submit]').click()
        expect(page.locator('#global-message.error')).to_be_visible()
        expect(form.locator('[name=pause_acknowledgement]')).to_be_focused()
        self.assertEqual(len(uploads), 0)
        self.assertEqual(self.order_data(page)['status'], 'executing')
        form.locator('[name=pause_acknowledgement]').check()
        form.locator('button[type=submit]').click()
        expect(page.locator('#global-message')).to_have_text('新合同版本已上传，需客户重新确认。')
        self.assertEqual(len(uploads), 1)
        after = self.order_data(page)
        self.assertEqual(after['status'], 'pending_contract')
        self.assertEqual(len(after['contracts']), 2)
        self.assertEqual(after['current_snapshot']['quote']['quantity_milli'], 1500000)
        self.assertEqual(after['snapshot'], before['snapshot'])
        latest = max(after['contracts'], key=lambda contract: contract['version'])
        self.assertEqual(latest['version'], 2)
        self.assertIsNone(latest['confirmation'])
