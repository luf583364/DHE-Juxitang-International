"""Capture current pages on an isolated test database; never use live customer records."""
from pathlib import Path
from uuid import uuid4
from copy import deepcopy
from django.conf import settings
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import expect
from tests.e2e import test_contract_layout as layouts
from tests.e2e.test_admin_pages import db_call
from trading.tests.test_contract_generation import complete_values
from trading.tests.test_quotes import quote_data
from trading.contract_generation import save_details, generate_contract, save_preset, create_preset_snapshot
from trading.quotes import save_quote_draft, publish_quote
from trading.contracts import confirm_contract
from trading.direct_orders import create_direct_order
from trading.models import Inquiry, CompanySubmission
from trading.inquiry_models import InquiryRevision
from accounts.models import Company
from documents.tests.test_storage import pdf_upload
from documents.services import store_document

@override_settings(MIDDLEWARE=[m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware'])
class ManualScreens(LiveServerTestCase):
    host = '127.0.0.1'
    port = 0
    setUp = layouts.ContractLayoutTests.setUp
    tearDown = layouts.ContractLayoutTests.tearDown
    login = layouts.ContractLayoutTests.login
    route = layouts.ContractLayoutTests.route

    def photo(self, page, name):
        page.evaluate('document.fonts.ready')
        page.wait_for_timeout(250)
        page.screenshot(path=str(self.output / (name + '.jpg')), type='jpeg', quality=88)

    def zh_login(self, user):
        page = self.login(user.email)
        page.evaluate("localStorage.setItem('oecn-language', 'zh')")
        page.reload()
        expect(page.locator('#content h1')).to_be_visible()
        return page

    def test_capture(self):
        self.output = Path(__file__).resolve().parents[1] / 'assets'
        self.output.mkdir(exist_ok=True)
        case = self.case
        def setup_fixture():
            case.company.name = '示例客户贸易有限公司'
            case.company.full_registered_name = 'SAMPLE CUSTOMER TRADING LTD. (DEMO)'
            case.company.country = '中国'
            case.company.registration_number = 'DEMO-REGISTRATION-001'
            case.company.registered_address = '示例市示例路 100 号（测试资料）'
            case.company.head_office_address = '示例市示例路 100 号（测试资料）'
            case.company.phone = '+86 13800000000'
            case.company.save()
            case.product.model = 'PPH Y40'
            case.product.name_zh = '聚丙烯（样例）'
            case.product.name_en = 'Polypropylene (demo)'
            case.product.save()
            pending = Company.objects.create(name='示例待审核企业', full_registered_name='DEMO COMPANY LTD.',
                country='中国', registration_number='DEMO-002', registered_address='示例地址',
                head_office_address='示例总部地址', phone='+86 13900000000', verification_status='pending', revision=2)
            doc = store_document(actor=case.admin, company_id=pending.pk, kind='license', uploaded_file=pdf_upload())
            doc2 = store_document(actor=case.admin, company_id=pending.pk, kind='registration', uploaded_file=pdf_upload())
            pending.documents = {'license':[doc.pk], 'registration':[doc2.pk]}
            pending.save()
            CompanySubmission.objects.create(company=pending, revision=2, submitted_by=case.admin,
                snapshot={key:getattr(pending,key) for key in ('name','full_registered_name','country','registration_number','registered_address','head_office_address','phone','documents')})
            values = complete_values()
            preset_values = {key:value for key,value in values.items() if key in (
                'seller_name','seller_address','seller_tel','seller_fax','bank_name','bank_swift','bank_address','bank_account','corrs_bank','bank_swift2','trader1_name','trader1_email','trader1_mobile','operations_name','operations_email','operations_mobile','load_port')}
            preset = save_preset(actor=case.admin, expected_revision=0, values=preset_values)
            create_preset_snapshot(actor=case.admin, expected_revision=preset['revision'], label='示例卖方与收款方案（仅供培训）')
            quote_inquiry = Inquiry.objects.create(company=case.company, product=case.product, status='submitted',
                quantity_milli=25000000, unit='t', currency='USD', revision=1, created_by=case.customer,
                details={'requirements':'用于注塑生产，请提供产品规格书并确认交付计划（样例）',
                         'trade_terms':'FOB Shanghai','transport_mode':'海运','destination':'Singapore',
                         'delivery_date':'2026-11-15','payment_terms':'T/T 预付款（样例）'})
            InquiryRevision.objects.create(inquiry=quote_inquiry, revision=1, snapshot={'product_id':case.product.pk, 'details':quote_inquiry.details}, actor=case.customer, kind='submitted')
            quote = save_quote_draft(actor=case.sales, inquiry_id=quote_inquiry.pk,
                data=quote_data(quantity='25.000',unit='t',unit_price='1000.0000',expires_at=None,expires_in_days=7), expected_latest_version=0)
            self.order.refresh_from_db()
            values_missing = dict(values, latest_shipment='', advance_date='')
            db_call(lambda:save_details(actor=case.sales,order_id=self.order.pk,expected_revision=self.order.revision,values=values_missing))

            return pending, quote_inquiry, quote, values
        pending, quote_inquiry, quote, values = db_call(setup_fixture)

        public_context = self.browser.new_context(viewport={'width':1440,'height':1000})
        self.contexts.append(public_context)
        public_context.add_init_script("localStorage.setItem('oecn-language','zh')")
        public = public_context.new_page()
        public.goto(self.live_server_url + '/app/login/')
        expect(public.locator('[name=email]')).to_be_visible()
        self.photo(public, 'common-login')
        public.goto(self.live_server_url + '/app/register/')
        expect(public.locator('#registration-form [name=mobile]')).to_be_visible()
        self.photo(public, 'user-registration')
        public.goto(self.live_server_url + '/')
        public.locator('.header-quote').click()
        expect(public.locator('#inquiry-entry-dialog')).to_be_visible()
        self.photo(public, 'user-website-inquiry')

        admin = self.zh_login(case.admin)
        self.photo(admin, 'admin-overview')
        for route, selector, filename in (
            (f'company-{pending.pk}','.review-company','admin-company-review'),
            ('admin-users','#invite-form','admin-accounts'),
            ('admin-products','table','admin-products'),
            ('admin-contract-preset','#contract-preset-form','admin-contract-schemes'),
            ('admin-audit','table','admin-audit'),
        ):
            self.route(admin, route, selector)
            self.photo(admin, filename)
        sales = self.zh_login(case.sales)
        self.photo(sales, 'sales-overview')
        self.route(sales, f'inquiry-{quote_inquiry.pk}', '#quote-form')
        self.photo(sales, 'sales-quotation')
        self.route(sales, 'order-new', '#direct-order-form')
        self.photo(sales, 'sales-direct-order')
        self.route(sales, f'order-{self.order.pk}', '.contract-workspace-grid')
        self.photo(sales, 'sales-contract-workspace')
        quote = db_call(lambda:publish_quote(actor=case.sales,quote_id=quote.pk))
        buyer = self.zh_login(case.customer)
        self.photo(buyer, 'user-tasks')
        self.route(buyer, 'company', '#company-form')
        self.photo(buyer, 'user-company')
        self.route(buyer, 'inquiry-new', '#inquiry-form')
        self.photo(buyer, 'user-inquiry-form')
        self.route(buyer, f'inquiry-{quote_inquiry.pk}', '.accept-quote')
        self.photo(buyer, 'user-quotation-review')
        db_call(self.order.refresh_from_db)
        db_call(lambda:save_details(actor=case.sales,order_id=self.order.pk,expected_revision=self.order.revision,values=values))
        db_call(self.order.refresh_from_db)
        contract = db_call(lambda:generate_contract(actor=case.sales,order_id=self.order.pk,expected_revision=self.order.revision,reason='培训样例合同，禁止用于交易'))
        self.route(buyer, f'order-{self.order.pk}', '#confirm-contract')
        self.photo(buyer, 'user-contract-review')
        db_call(self.order.refresh_from_db)
        db_call(lambda:confirm_contract(actor=case.customer,contract_id=contract.pk,expected_revision=self.order.revision))
        self.route(sales, f'order-{self.order.pk}', '#execute-order')
        self.photo(sales, 'sales-execution-review')
        self.route(buyer, 'files', '.panel')
        self.photo(buyer, 'user-files')
        self.route(buyer, 'notifications', '.panel')
        self.photo(buyer, 'user-notifications')
        # Capture completed direct order separately, preserving the ordinary execution queue.
        db_call(case.company.refresh_from_db)
        direct = db_call(lambda:create_direct_order(actor=case.sales, data={
            'company_id':case.company.pk,'company_revision':case.company.revision,
            'product_id':case.product.pk,'request_id':str(uuid4()),'quantity':'25.000','unit':'t',
            'currency':'USD','unit_price':'1000.0000','requirements':'培训用定向订单', 'terms':quote_data()['terms']}))
        db_call(lambda:save_details(actor=case.sales,order_id=direct.pk,expected_revision=direct.revision,values=values))
        db_call(direct.refresh_from_db)
        direct_contract = db_call(lambda:generate_contract(actor=case.sales,order_id=direct.pk,expected_revision=direct.revision,reason='培训用定向合同'))
        db_call(direct.refresh_from_db)
        db_call(lambda:confirm_contract(actor=case.customer,contract_id=direct_contract.pk,expected_revision=direct.revision))
        self.route(buyer, f'order-{direct.pk}', '.workflow-stage')
        self.photo(buyer, 'user-direct-completed')
        print('Captured 22 current-role screenshots using isolated demo records.')