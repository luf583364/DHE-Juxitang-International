"""Actual browser interactions against an isolated file-backed trial database."""
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory
from django.conf import settings
from django.core.management import call_command
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import sync_playwright, expect
from tests.factories import account_case
from documents.tests.test_storage import pdf_upload


@override_settings(MIDDLEWARE=[m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware'])
class BuyerJourneyTests(LiveServerTestCase):
    host = '127.0.0.1'
    port = 0

    def setUp(self):
        self.media = TemporaryDirectory()
        self.settings = override_settings(MEDIA_ROOT=self.media.name)
        self.settings.enable()
        self.case = account_case()
        self.password = secrets.token_urlsafe(24)
        for user in [self.case.customer, self.case.sales, self.case.admin, self.case.colleague]:
            user.set_password(self.password)
            user.save()
        call_command('seed_products', verbosity=0)
        self.pdf = {'name': 'INTERNAL-TEST-document.pdf', 'mimeType': 'application/pdf', 'buffer': pdf_upload().read()}
        self.pw = sync_playwright().start()
        self.browser = self.pw.chromium.launch(channel='chrome', headless=True)
        self.errors = []
        self.contexts = []

    def tearDown(self):
        self.browser.close()
        self.pw.stop()
        self.settings.disable()
        self.media.cleanup()
        self.assertEqual(self.errors, [])

    def login(self, email):
        context = self.browser.new_context(viewport={'width': 1440, 'height': 1000})
        self.contexts.append(context)
        page = context.new_page()
        page.on('pageerror', lambda error: self.errors.append(str(error)))
        page.on('dialog', lambda dialog: dialog.accept())
        page.goto(self.live_server_url + '/app/login/')
        page.locator('[name=email]').fill(email)
        page.locator('[name=password]').fill(self.password)
        page.locator('button[type=submit]').click()
        page.wait_for_url(self.live_server_url + '/app/')
        expect(page.locator('#content h1')).to_be_visible()
        return page

    def route(self, page, route, selector='h1'):
        target = self.live_server_url + '/app/#' + route
        if page.url == target:
            page.reload()
        else:
            page.goto(target)
        page.locator('#content').locator(selector).first.wait_for(state='attached')
        page.wait_for_function('document.querySelector("#content").getAttribute("aria-busy") !== "true"')
        page.locator('#content').locator(selector).first.evaluate("el=>{for(let p=el;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;}")
        page.locator('#content').locator(selector).first.wait_for()

    def test_company_inquiry_quote_contract_execution_and_change_in_browser(self):
        buyer = self.login(self.case.customer.email)
        sales = self.login(self.case.sales.email)
        admin = self.login(self.case.admin.email)
        company_id = self.case.company.pk
        self.route(buyer, 'company', '#company-form')
        values = {'full_registered_name': 'INTERNAL TEST Company A Ltd', 'country': 'Test country',
                  'registration_number': 'TEST-REG-001', 'registered_address': 'Test registered address',
                  'head_office_address': 'Test office address', 'phone': '+00 000 TEST'}
        for key, value in values.items():
            buyer.locator(f'#company-form [name={key}]').fill(value)
        buyer.locator('button[form=company-form]').click()
        expect(buyer.locator('#global-message')).to_have_text('Company information saved.')
        for kind in ['license', 'registration']:
            form = buyer.locator(f'.document-picker[data-kind={kind}]')
            form.locator('input[type=file]').set_input_files(self.pdf)
        buyer.locator('button[form=company-form]').click()
        expect(buyer.locator('#global-message')).to_have_text('Company information saved.')
        buyer.locator('#submit-company button').click()
        expect(buyer.locator('#global-message')).to_have_text('Current company version submitted for review.')
        # Inquiries are allowed while company review is still pending.
        self.route(buyer, 'inquiry-new', '#inquiry-form')
        product_id = buyer.request.get(self.live_server_url + '/app/api/products/').json()['products'][0]['id']
        buyer.locator('[name=product_id]').select_option(str(product_id))
        buyer.locator('#inquiry-form [name=unit]').select_option('t')
        for name, value in {'quantity':'1250.125','requirements':'Original customer text / 保留原文',
                            'trade_terms':'FOB test port','transport_mode':'Sea freight',
                            'destination':'Test port','delivery_date':'2099-10-12','payment_terms':'Test payment terms'}.items():
            buyer.locator(f'#inquiry-form [name={name}]').fill(value)
        buyer.locator('button[form=inquiry-form]').click()
        buyer.locator('#submit-inquiry').wait_for()
        inquiry_id = int(buyer.url.split('#inquiry-')[1])
        buyer.reload()
        expect(buyer.locator('[name=requirements]')).to_have_value('Original customer text / 保留原文')
        buyer.locator('#submit-inquiry').click()
        expect(buyer.locator('#global-message')).to_have_text('Inquiry submitted to sales.')
        # Admin approves the exact saved submission.
        self.route(admin, f'company-{company_id}', '.review-company')
        admin.locator('.review-company [name=approve]').select_option('true')
        admin.locator('.review-company [name=reason]').fill('Internal test document checked')
        admin.locator('.review-company button[type=submit]').click()
        expect(admin.locator('#global-message')).to_have_text('审核结论已记录。')
        # Sales creates and explicitly publishes a complete quotation.
        self.route(sales, f'inquiry-{inquiry_id}', '#quote-form')
        sales.locator('#quote-form [name=delivery_time_preset]').select_option('custom')
        sales.locator('#quote-form [name=expires_in_days]').select_option('7')
        expect(sales.locator('#quote-form [name=unit]')).to_have_value('t')
        for name, value in {'unit_price':'2.3456',
                            'delivery_time':'Test delivery schedule','fees_note':'All test fees included in unit price'}.items():
            sales.locator(f'#quote-form [name={name}]').fill(value)
        sales.locator('#quote-form [name=tax_status]').select_option('included')
        sales.locator('#quote-form [name=fees_final]').check()
        sales.locator('button[form=quote-form]').click()
        sales.locator('.publish-quote').wait_for()
        sales.locator('.publish-quote').click()
        expect(sales.locator('#global-message')).to_have_text('报价已发布给客户。')
        self.route(buyer, f'inquiry-{inquiry_id}', '.accept-quote')
        buyer.locator('.accept-quote').click()
        buyer.wait_for_url('**/#order-*')
        order_id = int(buyer.url.split('#order-')[1])
        expect(buyer.locator('#content h1')).to_have_text(f'ORD-{order_id}')
        self.route(sales, f'order-{order_id}', '#upload-contract')
        sales.locator('#upload-contract [name=file]').set_input_files(self.pdf)
        sales.locator('#upload-contract button[type=submit]').click()
        expect(sales.locator('#global-message')).to_have_text('新合同版本已上传，需客户重新确认。')
        self.route(buyer, f'order-{order_id}', '#confirm-contract')
        buyer.locator('#confirm-contract [name=acknowledge]').check()
        buyer.locator('button[form=confirm-contract]').click()
        expect(buyer.locator('#global-message')).to_have_text('This contract version is confirmed. Awaiting an execution check by sales or an administrator.')
        self.route(sales, f'order-{order_id}', '#execute-order')
        sales.locator('#execute-order [name=acknowledge]').check()
        sales.locator('button[form=execute-order]').click()
        expect(sales.locator('#global-message')).to_have_text('订单已标记为执行中。')
        order = sales.request.get(self.live_server_url + f'/app/api/orders/{order_id}/').json()
        self.assertEqual(order['status'], 'executing')
        self.assertEqual(order['snapshot']['quote']['quantity_milli'], 1250125)
        # Execution amendments pause the workflow and preserve the original snapshot.
        form = sales.locator('#upload-contract')
        form.evaluate("el=>{for(let p=el.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true}")
        form.locator('input[type=file]').set_input_files(self.pdf)
        form.locator('[name=reason]').fill('Test quantity amendment')
        form.locator('[name=change_commercial]').check()
        form.locator('[name=quantity]').fill('1500.000')
        form.locator('[name=fees_final]').check()
        form.locator('[name=pause_acknowledgement]').check()
        form.locator('button[type=submit]').click()
        expect(sales.locator('#global-message')).to_have_text('新合同版本已上传，需客户重新确认。')
        changed = sales.request.get(self.live_server_url + f'/app/api/orders/{order_id}/').json()
        self.assertEqual(changed['status'], 'pending_contract')
        self.assertEqual(changed['current_snapshot']['quote']['quantity_milli'], 1500000)
        self.assertEqual(changed['snapshot'], order['snapshot'])
        self.assertEqual(len(changed['contracts']), 2)
        self.route(buyer, f'order-{order_id}', '#confirm-contract')
        expect(buyer.locator('button[form=confirm-contract]')).to_have_text('Confirm contract v2')
        out = Path(__file__).resolve().parents[2] / 'test-results'
        out.mkdir(exist_ok=True)
        review = buyer.locator('.order-review-grid')
        expect(review.locator('.order-commercial-panel')).to_be_visible()
        expect(review.locator('.contract-review-panel')).to_be_visible()
        expect(review.locator('.contract-previous')).to_have_count(1)
        expect(review.locator('.contract-previous .contract-record')).to_be_hidden()
        review.locator('.contract-previous summary').click()
        expect(review.locator('.contract-previous .contract-record')).to_be_visible()
        review.locator('.contract-previous summary').click()
        buyer.screenshot(path=str(out / 'buyer-order-review-live.png'), full_page=True)
        for width in [360,390,768,1440,1920]:
            buyer.set_viewport_size({'width':width,'height':900})
            overflow=buyer.evaluate('document.documentElement.scrollWidth > innerWidth')
            if overflow:
                buyer.screenshot(path=str(out / f'buyer-order-review-overflow-{width}.png'), full_page=True)
            details=buyer.evaluate('Array.from(document.querySelectorAll("main *")).filter(el=>el.getBoundingClientRect().right>innerWidth).slice(0,12).map(el=>({tag:el.tagName,cls:el.className,width:el.getBoundingClientRect().width,text:el.textContent.slice(0,80)}))') if overflow else []
            self.assertFalse(overflow, {'viewport':width,'elements':details})
            if width in (390,1440):
                review.screenshot(path=str(out / f'buyer-order-review-panel-{width}.png'))
            if width==1440:
                left=review.locator('.order-commercial-panel').bounding_box()
                right=review.locator('.contract-review-panel').bounding_box()
                self.assertLess(left['x']+left['width'],right['x'])
        buyer.locator('#language-toggle').click()
        expect(buyer.locator('button[form=confirm-contract]')).to_have_text('确认合同 v2')
        buyer.set_viewport_size({'width':390,'height':844})
        buyer.screenshot(path=str(out / 'buyer-order-review-mobile-live.png'), full_page=True)

    def test_failed_save_has_no_success_and_keeps_entries(self):
        buyer = self.login(self.case.customer.email)
        self.route(buyer, 'inquiry-new', '#inquiry-form')
        buyer.locator('[name=requirements]').fill('Keep this unsaved customer text')
        buyer.route('**/app/api/inquiries/', lambda route: route.abort() if route.request.method == 'POST' else route.continue_())
        buyer.locator('button[form=inquiry-form]').click()
        expect(buyer.locator('#global-message.error')).to_be_visible()
        expect(buyer.locator('[name=requirements]')).to_have_value('Keep this unsaved customer text')
        self.assertEqual(buyer.request.get(self.live_server_url + '/app/api/inquiries/').json()['inquiries'], [])


    def test_company_review_submission_does_not_discard_unsaved_profile_edits(self):
        buyer = self.login(self.case.customer.email)
        self.route(buyer, 'company', '#company-form')
        original = buyer.locator('#company-form [name=name]').input_value()
        buyer.locator('#company-form [name=name]').fill(original + ' unsaved')
        buyer.locator('#submit-company button').click()
        expect(buyer.locator('#global-message.error')).to_have_text('Save your company edits before submitting this version.')
        expect(buyer.locator('#company-form [name=name]')).to_have_value(original + ' unsaved')
        stored = buyer.request.get(self.live_server_url + f'/app/api/companies/{self.case.company.pk}/').json()
        self.assertEqual(stored['name'], original)
        self.assertEqual(stored['verification_status'], 'draft')
