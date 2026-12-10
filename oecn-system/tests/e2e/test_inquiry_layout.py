"""Real list API, filters and navigation in an isolated browser/database."""
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from django.db import connections
from pathlib import Path
from django.conf import settings
from django.test import LiveServerTestCase, override_settings
from django.utils import timezone
from playwright.sync_api import expect
from tests.e2e import test_buyer_flow as buyer_flow
from trading.models import Inquiry, Product
from trading.inquiry_models import InquiryRevision
from trading.quote_models import QuoteRevision


@override_settings(MIDDLEWARE=[m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware'])
class InquiryLayoutTests(LiveServerTestCase):
    host='127.0.0.1'
    port=0
    login=buyer_flow.BuyerJourneyTests.login
    route=buyer_flow.BuyerJourneyTests.route
    tearDown=buyer_flow.BuyerJourneyTests.tearDown

    def setUp(self):
        buyer_flow.BuyerJourneyTests.setUp(self)
        try:
            with ThreadPoolExecutor(max_workers=1) as executor:
                executor.submit(self.seed_inquiries).result()
        except BaseException:
            self.tearDown()
            raise

    def seed_inquiries(self):
        try:
            self.create_inquiries()
        finally:
            connections.close_all()

    def test_draft_footer_actions(self):
        page=self.login(self.case.customer.email)
        self.route(page,'inquiry-new','#inquiry-form')
        expect(page.locator('#content')).not_to_have_attribute('aria-busy','true')
        page.locator('#language-toggle').click()
        expect(page.locator('#content')).not_to_have_attribute('aria-busy','true')
        page.set_viewport_size({'width':1920,'height':1000})
        actions=page.locator('.inquiry-form-actions')
        back=actions.locator('a')
        save=actions.locator('button')
        actions.scroll_into_view_if_needed()
        b,s=back.bounding_box(),save.bounding_box()
        self.assertLess(b['x'],s['x'])
        self.assertAlmostEqual(b['height'],s['height'],delta=1)
        self.assertAlmostEqual(s['x']+s['width'],actions.bounding_box()['x']+actions.bounding_box()['width'],delta=1)
        output=Path(__file__).resolve().parents[2]/'test-results'
        output.mkdir(exist_ok=True)
        page.screenshot(path=str(output/'inquiry-footer-updated.png'))
        page.locator('#inquiry-form [name=quantity]').fill('100')
        page.evaluate('window.confirm=()=>false')
        back.click()
        expect(page.locator('#inquiry-form [name=quantity]')).to_have_value('100')
        save.click()
        expect(page.locator('#global-message')).to_contain_text('草稿已保存')
        page.locator('.inquiry-back').click()
        expect(page.locator('.inquiry-management')).to_be_visible()
        self.route(page,'inquiry-new','#inquiry-form')
        page.set_viewport_size({'width':390,'height':1000})
        actions.scroll_into_view_if_needed()
        self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        self.assertAlmostEqual(back.bounding_box()['width'],save.bounding_box()['width'],delta=1)

    def test_workspace_cards_keep_the_same_content_grid_between_pages(self):
        page=self.login(self.case.customer.email)
        routes=[('tasks','.dashboard-tasks'),
                ('inquiries','.inquiry-list-card'),
                (f'inquiry-{self.rows[1].pk}','.submitted-result'),
                ('orders','.panel'),
                ('company','.company-page-grid')]
        for width in [390,600,1024,1920]:
            page.set_viewport_size({'width':width,'height':1000})
            bounds=[]
            for route,selector in routes:
                page.goto(self.live_server_url+'/app/#'+route)
                card=page.locator('#content').locator(selector).first
                expect(card).to_be_visible()
                expect(page.locator('#content')).not_to_have_attribute('aria-busy','true')
                box=card.bounding_box()
                bounds.append((route,box))
                self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth'))
            reference=bounds[0][1]
            for route,box in bounds[1:]:
                self.assertAlmostEqual(box['x'],reference['x'],delta=1,msg=f'{width}px {route} left edge')
                self.assertAlmostEqual(box['width'],reference['width'],delta=1,msg=f'{width}px {route} width')
                self.assertAlmostEqual(box['y'],reference['y'],delta=1,msg=f'{width}px {route} top edge')

    def create_inquiries(self):
        self.rows=[]
        for index,(status,destination) in enumerate([('draft','Bangkok'),('submitted','Singapore'),('submitted','Hamburg'),('ordered','Rotterdam'),('submitted','Shanghai')]):
            product=Product.objects.all()[index]
            row=Inquiry.objects.create(company=self.case.company,created_by=self.case.customer,
                product=product,status=status,quantity_milli=(index+1)*10000,unit=product.unit,currency='USD',
                details={'destination':destination,'delivery_date':'2099-10-12','trade_terms':'FOB'})
            self.rows.append(row)
            if index in (2,4):
                QuoteRevision.objects.create(inquiry=row,version=1,inquiry_revision=row.revision,
                    status='published',quantity_milli=10000,unit=product.unit,currency='USD',
                    unit_price_10000=10000,total_minor=1000,expires_at=timezone.now()+timedelta(days=7 if index==2 else -1),
                    inquiry_snapshot={},created_by=self.case.sales)
        Inquiry.objects.create(company=self.case.other_company,created_by=self.case.outsider,
            details={'destination':'PRIVATE OTHER COMPANY'})

    def test_preview_layout_filters_search_navigation_and_scope(self):
        page=self.login(self.case.customer.email)
        page.locator('#language-toggle').click()
        page.locator('#navigation [data-nav=inquiries]').click()
        expect(page.locator('.inquiry-management h1')).to_have_text('从采购需求，到明确报价。')
        expect(page.locator('#inquiry-form')).to_have_count(0)
        expect(page.locator('#inquiry-table tbody tr')).to_have_count(5)
        expect(page.locator('#inquiry-table th')).to_have_count(6)
        first=page.locator('#inquiry-table tbody tr').first
        expect(first.locator('.inquiry-product')).to_have_text(f'RFQ-{self.rows[-1].pk}')
        expect(first.locator('td').first.locator('small')).to_have_text(self.rows[-1].product.model)
        expect(page.locator('#inquiry-table')).not_to_contain_text('PRIVATE OTHER COMPANY')
        expect(page.locator('#inquiry-count')).to_have_text('共 5 条记录')
        output=Path(__file__).resolve().parents[2]/'test-results'
        output.mkdir(exist_ok=True)
        for width in [360,390,768,1024,1440,1920]:
            page.set_viewport_size({'width':width,'height':1000})
            if page.evaluate('document.documentElement.scrollWidth > innerWidth'):
                page.screenshot(path=str(output/'inquiries-overflow.png'),full_page=True)
                self.fail(str((width,page.locator('body *').evaluate_all('(els)=>els.filter(el=>el.getBoundingClientRect().right>innerWidth).slice(0,12).map(el=>[el.tagName,el.className,el.getBoundingClientRect().width])'))))
            if width in [390,1920]:
                if width==390:
                    page.wait_for_function("document.querySelector('.sidebar').getBoundingClientRect().right<1")
                page.screenshot(path=str(output/f'inquiries-aligned-{width}.png'),full_page=True)
            if width<=600:
                self.assertTrue(page.locator('#inquiry-table td').evaluate_all('(cells)=>cells.every(cell=>cell.dataset.label)'))
        for status,count in [('draft',1),('awaiting_quote',2),('awaiting_confirmation',1),('ordered',1)]:
            control=page.locator(f'[data-inquiry-filter={status}]')
            control.click()
            expect(control).to_have_attribute('aria-pressed','true')
            expect(page.locator('#inquiry-table tbody tr')).to_have_count(count)
        page.locator('[data-inquiry-filter=awaiting_quote]').click()
        page.locator('#inquiry-search').fill(' shangHAI ')
        expect(page.locator('#inquiry-table tbody tr')).to_have_count(1)
        expect(page.locator('#inquiry-table')).to_contain_text('Shanghai')
        page.locator('#inquiry-search').fill('Hamburg')
        expect(page.locator('#inquiry-table .empty')).to_be_visible()
        page.locator('[data-inquiry-filter=all]').click()
        expect(page.locator('#inquiry-table tbody tr')).to_have_count(1)
        page.locator('#inquiry-search').fill(f'RFQ-{self.rows[0].pk}')
        page.locator('.inquiry-view').click()
        expect(page.locator('#inquiry-form')).to_be_visible()
        expect(page.locator('#inquiry-form [name=destination]')).to_have_value('Bangkok')
        page.locator('#navigation [data-nav=inquiries]').click()
        page.locator('.inquiry-create').click()
        expect(page.locator('#inquiry-form')).to_be_visible()
        expect(page.locator('#inquiry-form [name=destination]')).to_have_value('')
        page.locator('#navigation [data-nav=inquiries]').click()
        page.locator('#language-toggle').click()
        expect(page.locator('.inquiry-management h1')).to_have_text('From requirements to a clear quotation.')
        sales=self.login(self.case.sales.email)
        self.route(sales,'inquiries','.inquiry-list-card')
        expect(sales.locator('.inquiry-create')).to_have_count(0)
        expect(sales.locator('#inquiry-table tbody tr')).to_have_count(5)
        expect(sales.locator('#inquiry-table')).to_contain_text(self.case.company.name)
        expect(sales.locator('#inquiry-table')).not_to_contain_text('PRIVATE OTHER COMPANY')
        expect(sales.locator('#inquiry-table th')).to_have_count(7)
        expect(sales.locator('#inquiry-table tbody tr').first.locator('td').nth(1)).to_have_text(self.case.company.name)
        self.assertEqual(sales.locator('#inquiry-table .table-wrap').evaluate('el=>getComputedStyle(el).borderTopWidth'),'1px')
        self.assertEqual(sales.locator('.inquiry-product').first.evaluate('el=>getComputedStyle(el).textDecorationLine'),'underline')
        for width in [390,1920]:
            sales.set_viewport_size({'width':width,'height':1000})
            self.assertFalse(sales.evaluate('document.documentElement.scrollWidth > innerWidth'))
            if width==390:
                sales.wait_for_function("document.querySelector('.sidebar').getBoundingClientRect().right<1")
            sales.screenshot(path=str(output/f'inquiries-table-staff-{width}.png'),full_page=True)

    def test_submitted_customer_result_keeps_requirements_and_next_step_clear(self):
        inquiry=self.rows[1]
        with ThreadPoolExecutor(max_workers=1) as executor:
            executor.submit(self.fill_submitted_example,inquiry.pk).result()
        page=self.login(self.case.customer.email)
        page.locator('#language-toggle').click()
        self.route(page,f'inquiry-{inquiry.pk}','.submitted-record')
        expect(page.locator('.submitted-result h2')).to_have_text('询价已提交给销售')
        expect(page.locator('.submitted-result-next')).to_contain_text('等待销售报价')
        expect(page.locator('#submitted-quotes')).to_have_count(0)
        for value in [inquiry.product.model,self.case.company.name,'20.000', 'USD',
                      '9000.0000','9200.00','Test production material','FOB Shanghai',
                      'Sea','Singapore','2099-10-12','30% advance, 70% before dispatch']:
            expect(page.locator('.submitted-record')).to_contain_text(value)
        output=Path(__file__).resolve().parents[2]/'test-results'
        output.mkdir(exist_ok=True)
        for width in [360,390,768,1440]:
            page.set_viewport_size({'width':width,'height':960})
            self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth'))
            if width in [390,1440]:
                page.screenshot(path=str(output/f'inquiry-submitted-live-{width}.png'),full_page=True)
        expect(page.locator('#request-change')).to_be_hidden()
        page.locator('#toggle-change-request').click()
        expect(page.locator('#request-change')).to_be_visible()
        page.locator('#request-change [name=note]').fill('Move delivery to 2099-10-20')
        page.locator('#request-change button[type=submit]').click()
        expect(page.locator('.submitted-changes .timeline')).to_contain_text('Move delivery to 2099-10-20')
        self.route(page,f'inquiry-{self.rows[2].pk}','.submitted-record')
        expect(page.locator('.submitted-result h2')).to_have_text('报价已发布，请核对')
        expect(page.locator('.submitted-result-next a')).to_have_attribute('href','#submitted-quotes')
        expect(page.locator('.accept-quote')).to_be_visible()
        self.route(page,f'inquiry-{self.rows[4].pk}','.submitted-record')
        expect(page.locator('.submitted-result-next')).to_contain_text('等待新报价')
        expect(page.locator('.accept-quote')).to_have_count(0)

    def fill_submitted_example(self,inquiry_id):
        try:
            inquiry=Inquiry.objects.get(pk=inquiry_id)
            inquiry.target_price_10000=90000000
            inquiry.budget_minor=920000
            inquiry.details.update({
                'requirements':'Test production material',
                'trade_terms':'FOB Shanghai',
                'transport_mode':'Sea',
                'destination':'Singapore',
                'delivery_date':'2099-10-12',
                'payment_terms':'30% advance, 70% before dispatch',
            })
            inquiry.save(update_fields=['target_price_10000','budget_minor','details'])
        finally:
            connections.close_all()

    def test_unsent_change_request_requires_confirmation_before_leaving(self):
        page = self.login(self.case.customer.email)
        inquiry = self.rows[1]
        self.route(page, f'inquiry-{inquiry.pk}', '.submitted-record')
        page.locator('#toggle-change-request').click()
        note = page.locator('#request-change [name=note]')
        note.fill('Keep this unsent delivery change')
        page.evaluate('() => {window.leavePrompts=0;window.confirm=()=>{window.leavePrompts++;return false;};}')
        page.locator('#navigation [data-nav=orders]').click()
        expect(page).to_have_url(self.live_server_url + f'/app/#inquiry-{inquiry.pk}')
        expect(note).to_have_value('Keep this unsent delivery change')
        self.assertEqual(page.evaluate('window.leavePrompts'), 1)
        page.evaluate('() => {window.confirm=()=>{window.leavePrompts++;return true;};}')
        page.locator('#navigation [data-nav=orders]').click()
        expect(page.locator('.order-list')).to_be_visible()
        self.assertEqual(page.evaluate('window.leavePrompts'), 2)
        self.assertEqual(page.request.get(self.live_server_url + f'/app/api/inquiries/{inquiry.pk}/')
                         .json()['change_requests'], [])

    def create_incomplete_quote(self):
        try:
            return self._create_incomplete_quote()
        finally:
            connections.close_all()

    def _create_incomplete_quote(self):
        product = Product.objects.filter(unit='kg').first()
        inquiry = Inquiry.objects.create(company=self.case.company, product=product, status='submitted',
            quantity_milli=1000000, unit='kg', currency='USD', created_by=self.case.customer,
            details={'requirements': 'Internal test requirement'})
        InquiryRevision.objects.create(inquiry=inquiry, revision=1, actor=self.case.customer,
            kind='submitted', snapshot={'product_id': product.pk, 'details': inquiry.details})
        QuoteRevision.objects.create(inquiry=inquiry, version=1, inquiry_revision=1, status='draft',
            quantity_milli=1000000, unit='kg', currency='USD', unit_price_10000=10000,
            total_minor=10000, expires_at=timezone.now()+timedelta(days=7),
            terms={'trade_terms': 'FOB Shanghai', 'payment_terms': 'Net 30',
                   'transport_mode': 'Sea', 'delivery_time': '30 days',
                   'destination': 'Singapore', 'tax_status': 'excluded'},
            product_snapshot={'id': product.pk, 'unit': product.unit, 'model': product.model},
            inquiry_snapshot={}, created_by=self.case.sales)
        return inquiry.pk

    def create_quote_history(self):
        try:
            inquiry_id = self._create_incomplete_quote()
            inquiry = Inquiry.objects.get(pk=inquiry_id)
            product = inquiry.product
            QuoteRevision.objects.create(inquiry=inquiry, version=2, inquiry_revision=1, status='draft',
                quantity_milli=1000000, unit='kg', currency='USD', unit_price_10000=82000,
                total_minor=820000, expires_at=timezone.now()+timedelta(days=7),
                terms={'trade_terms': 'FOB Shanghai', 'payment_terms': '30% advance',
                       'transport_mode': 'Sea', 'delivery_time': '3 days after advance payment',
                       'destination': 'Singapore', 'tax_status': 'included',
                       'fees_note': 'All costs included', 'fees_final': True},
                product_snapshot={'id': product.pk, 'unit': product.unit, 'model': product.model},
                inquiry_snapshot={}, created_by=self.case.sales)
            return inquiry_id
        finally:
            connections.close_all()

    def test_sales_quote_history_prioritizes_latest_and_preserves_older_details(self):
        with ThreadPoolExecutor(max_workers=1) as executor:
            inquiry_id = executor.submit(self.create_quote_history).result()
        sales = self.login(self.case.sales.email)
        self.route(sales, f'inquiry-{inquiry_id}', '.quote-history-panel')
        panel = sales.locator('.quote-history-panel')
        expect(panel.locator('.quote-history-current')).to_be_visible()
        expect(panel.locator('.quote-history-current')).to_contain_text('v2')
        expect(panel.locator('.publish-quote')).to_be_visible()
        expect(panel.locator('.quote-history-older')).to_have_count(1)
        expect(panel.locator('.quote-history-older-content')).to_be_hidden()
        panel.locator('.quote-history-fold summary').click()
        expect(panel.locator('.quote-history-older-content')).to_be_visible()
        expect(panel.locator('.quote-history-older-content')).to_contain_text('FOB Shanghai')
        panel.locator('.quote-history-fold summary').click()
        output=Path(__file__).resolve().parents[2]/'test-results'
        output.mkdir(exist_ok=True)
        for width in [390, 1440]:
            sales.set_viewport_size({'width':width,'height':1100})
            panel.screenshot(path=str(output/f'quote-history-live-{width}.png'))
            self.assertTrue(sales.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        sales.locator('#language-toggle').click()
        panel.locator('.publish-quote').click()
        expect(sales.locator('#global-message')).to_have_text('Quotation published to the customer.')

    def test_incomplete_quote_draft_has_visible_completion_path(self):
        with ThreadPoolExecutor(max_workers=1) as executor:
            inquiry_id = executor.submit(self.create_incomplete_quote).result()
        sales = self.login(self.case.sales.email)
        sales.locator('#language-toggle').click()
        self.route(sales, f'inquiry-{inquiry_id}', '#quote-form')
        self.assertTrue(sales.locator('#content').evaluate("el => el.children[1].classList.contains('quote-editor')"))
        expect(sales.locator('.quote-editor h2')).to_contain_text('Complete quotation terms')
        expect(sales.locator('.complete-quote')).to_be_visible()
        expect(sales.locator('.publish-quote')).to_have_count(0)
        expect(sales.locator('#quote-form [name=expires_in_days]')).to_have_value('')
        sales.locator('#quote-form [name=expires_in_days]').select_option('7')
        sales.locator('.complete-quote').click()
        expect(sales.locator('#quote-form [name=fees_note]')).to_be_focused()
        sales.locator('#quote-form [name=fees_note]').fill('All costs included')
        sales.locator('#quote-form [name=fees_final]').check()
        sales.locator('#quote-form button[type=submit]').click()
        expect(sales.locator('.publish-quote')).to_be_visible()
        sales.locator('.publish-quote').click()
        expect(sales.locator('#global-message')).to_have_text('Quotation published to the customer.')
