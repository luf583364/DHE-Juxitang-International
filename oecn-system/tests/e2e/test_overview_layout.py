from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from django.conf import settings
from django.db import connections
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import expect
from tests.e2e import test_buyer_flow as buyer_flow
from trading.models import Inquiry, Product
from trading.inquiries import save_inquiry, submit_inquiry
from trading.tests.test_quotes import publish_case
from trading.quotes import accept_quote
from trading.contracts import upload_contract, confirm_contract, mark_executing
from documents.tests.test_storage import pdf_upload


@override_settings(MIDDLEWARE=[m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware'])
class OverviewLayoutTests(LiveServerTestCase):
    host='127.0.0.1'
    port=0
    setUp=buyer_flow.BuyerJourneyTests.setUp
    tearDown=buyer_flow.BuyerJourneyTests.tearDown
    login=buyer_flow.BuyerJourneyTests.login
    route=buyer_flow.BuyerJourneyTests.route

    def seed(self):
        try:
            case=self.case
            case.company.verification_status='approved'
            case.company.save(update_fields=['verification_status'])
            case.product=Product.objects.first()
            self.orders=[]
            for index in range(5):
                inquiry=save_inquiry(actor=case.customer,data={'product_id':case.product.pk,'quantity':'1000.500',
                    'unit':case.product.unit,'currency':'USD','requirements':'Test requirements','trade_terms':'FOB',
                    'transport_mode':'Sea','destination':'Singapore','delivery_date':'2099-10-12','payment_terms':'T/T'})
                case.inquiry=submit_inquiry(actor=case.customer,inquiry_id=inquiry.pk,expected_revision=inquiry.revision)
                if index==4:
                    break
                quote=publish_case(case)
                if index==3:
                    self.quoted_id=inquiry.pk
                    continue
                order=accept_quote(actor=case.customer,quote_id=quote.pk)
                if index<2:
                    contract=upload_contract(actor=case.sales,order_id=order.pk,uploaded_file=pdf_upload(),expected_revision=order.revision)
                    order.refresh_from_db()
                    if index==1:
                        confirm_contract(actor=case.customer,contract_id=contract.pk,expected_revision=order.revision)
                        order.refresh_from_db()
                        mark_executing(actor=case.sales,order_id=order.pk,expected_revision=order.revision)
                self.orders.append(order.pk)
            save_inquiry(actor=case.customer,data={'requirements':'Unfinished draft'})
            Inquiry.objects.create(company=case.other_company,created_by=case.outsider,details={'requirements':'Private tenant data'})
            case.company.verification_status='draft'
            case.company.full_registered_name='Test Company A Ltd'
            case.company.country='China'
            case.company.phone='Test phone'
            case.company.save()
        finally:
            connections.close_all()

    def test_real_metrics_tasks_links_progress_and_responsive_icons(self):
        with ThreadPoolExecutor(max_workers=1) as executor:
            executor.submit(self.seed).result()
        page=self.login(self.case.customer.email)
        page.locator('#language-toggle').click()
        expect(page.locator('.buyer-dashboard')).to_be_visible()
        for key,count in [('awaiting_quote','01'),('awaiting_confirmation','01'),('executing','01'),('tasks','04')]:
            expect(page.locator(f'[data-metric={key}] > strong')).to_have_text(count)
        expect(page.locator('.dashboard-company progress')).to_have_attribute('value','4')
        expect(page.locator('.dashboard-progress-heading strong')).to_have_text('44%')
        expect(page.locator('.dashboard-task-list .dashboard-task')).to_have_count(3)
        expect(page.locator('.dashboard-task-list')).to_contain_text(f'ORD-{self.orders[0]}')
        expect(page.locator('.dashboard-task-list')).not_to_contain_text(f'ORD-{self.orders[2]}')
        expect(page.locator('.dashboard-orders tbody tr')).to_have_count(3)
        expect(page.locator('.dashboard-orders')).to_contain_text('USD 1123.96')
        output=Path(__file__).resolve().parents[2]/'test-results'
        output.mkdir(exist_ok=True)
        for width in [360,390,768,1024,1440,1920]:
            page.set_viewport_size({'width':width,'height':1000})
            self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth'),width)
            if width in [390,1920]:
                page.screenshot(path=str(output/f'overview-aligned-{width}.png'),full_page=True)
        page.locator('[data-metric=awaiting_quote]').click()
        expect(page.locator('[data-inquiry-filter=awaiting_quote]')).to_have_attribute('aria-pressed','true')
        expect(page.locator('#inquiry-table tbody tr')).to_have_count(1)
        expect(page.locator('#organization-name')).to_have_text('企业采购空间')
        page.locator('[data-nav=overview]').click()
        page.locator('[data-metric=executing]').click()
        expect(page.locator('#content tbody tr')).to_have_count(1)
        expect(page.locator('#content tbody')).to_contain_text(f'ORD-{self.orders[1]}')
        page.locator('[data-nav=overview]').click()
        page.locator('[data-metric=tasks]').click()
        expect(page.locator('.dashboard-task-list .dashboard-task')).to_have_count(4)
        page.locator('.dashboard-task').first.click()
        expect(page.locator('#confirm-contract')).to_be_visible()
        page.locator('[data-nav=overview]').click()
        page.locator('.dashboard-heading-actions [href="#inquiry-new"]').click()
        expect(page.locator('#inquiry-form')).to_be_visible()
        page.locator('[data-nav=overview]').click()
        expect(page.locator('.dashboard-metrics')).to_be_visible()
        glyphs=page.locator('.dashboard-metric .dashboard-icon svg').evaluate_all('(els)=>els.map(el=>el.innerHTML)')
        self.assertEqual(len(set(glyphs)),4)
        for svg in page.locator('.dashboard-icon svg').all():
            expect(svg).to_have_attribute('aria-hidden','true')
            expect(svg).to_have_attribute('viewBox','0 0 24 24')
        page.locator('[data-metric=executing]').focus()
        page.keyboard.press('Tab')
        expect(page.locator('[data-metric=tasks]')).to_be_focused()
        self.assertNotEqual(page.locator('[data-metric=tasks]').evaluate('(el)=>getComputedStyle(el).outlineStyle'),'none')

    def test_empty_overview_and_pending_company_have_no_false_tasks(self):
        def pending_company():
            try:
                self.case.company.verification_status='pending'
                self.case.company.save(update_fields=['verification_status'])
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=1) as executor:
            executor.submit(pending_company).result()
        page=self.login(self.case.customer.email)
        expect(page.locator('[data-metric=tasks] > strong')).to_have_text('00')
        expect(page.locator('.dashboard-clear')).to_be_visible()
        expect(page.locator('.dashboard-orders .empty')).to_be_visible()
        expect(page.locator('.dashboard-company-status')).to_have_text('Under review')
        page.route('**/app/api/orders/',lambda route:route.fulfill(status=503,content_type='application/json',body='{"error":"network"}'))
        page.locator('#refresh-workspace').click()
        expect(page.locator('#retry-page')).to_be_visible()
        expect(page.locator('.dashboard-metric')).to_have_count(0)
        page.unroute('**/app/api/orders/')
        page.locator('#retry-page').click()
        expect(page.locator('[data-metric=tasks] > strong')).to_have_text('00')


    def test_admin_pending_queue_refreshes_without_manual_reload(self):
        with ThreadPoolExecutor(max_workers=1) as executor:
            executor.submit(self.seed).result()
        page=self.login(self.case.admin.email)
        page.route('**/app/api/accounts/',lambda route:route.abort())
        page.locator('#refresh-workspace').click()
        expect(page.locator('#content')).not_to_have_attribute('aria-busy','true')
        expect(page.locator('link[rel=stylesheet][href^="/static/css/workflow.css"]')).to_have_count(1)
        expect(page.locator('#attention-panel')).to_be_visible()
        expect(page.locator('.attention-total')).to_have_text('2')
        expect(page.locator('#attention-count')).to_have_text('2')
        expect(page.locator('[data-nav=inquiries] [data-inquiry-count]')).to_have_text('1')
        expect(page.locator('[data-nav=orders] [data-order-count]')).to_have_text('1')
        self.assertEqual(page.locator('.attention-links a').nth(1).get_attribute('href'),
                         f'#order-{self.orders[2]}')
        expect(page.locator('.attention-links a')).to_have_count(2)
        expect(page.locator('#pending-alert')).to_have_count(0)
        expect(page.locator('.attention-links a[href="#inquiries?status=awaiting_quote"]')).to_be_visible()
        expect(page.locator('[data-nav=overview] [data-overview-count]')).to_have_text('2')
        self.assertIn('待处理',page.locator('#attention-panel').inner_text())
        for width in [360,390,1440]:
            page.set_viewport_size({'width':width,'height':1000})
            self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth'),width)

        def submit_review():
            try:
                self.case.company.verification_status='pending'
                self.case.company.save(update_fields=['verification_status'])
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=1) as executor:
            executor.submit(submit_review).result()
        expect(page.locator('.attention-total')).to_have_text('3',timeout=12000)
        expect(page.locator('[data-nav=company] [data-review-count]')).to_have_text('1')
        expect(page.locator('[data-admin-review-heading]')).to_contain_text('3 项业务等待处理')
        expect(page.locator('[data-nav=overview] [data-overview-count]')).to_have_text('3')
        page.locator('.attention-links a').first.click()
        expect(page.locator('#content h1')).to_have_text('企业管理')
        expect(page.locator('#attention-count')).to_have_text('3')
        sales=self.login(self.case.sales.email)
        expect(sales.locator('#attention-panel')).to_be_visible()
        expect(sales.locator('.attention-total')).to_have_text('2')
        expect(sales.locator('#attention-count')).to_have_text('2')
        expect(sales.locator('.attention-links a')).to_have_count(2)
        expect(sales.locator('#pending-alert')).to_have_count(0)
