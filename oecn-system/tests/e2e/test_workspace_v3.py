"""Production V3 workspace checks against a real, isolated Django server."""
import re
from pathlib import Path
from django.conf import settings
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import expect
from tests.e2e import test_contract_layout as layouts
from tests.e2e.test_admin_pages import db_call
from trading.tests.test_contract_generation import complete_values
from trading.contract_generation import save_details
from accounts.models import Company

@override_settings(MIDDLEWARE=[m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware'])
class WorkspaceV3Tests(LiveServerTestCase):
    host='127.0.0.1'
    port=0
    setUp=layouts.ContractLayoutTests.setUp
    tearDown=layouts.ContractLayoutTests.tearDown
    login=layouts.ContractLayoutTests.login
    route=layouts.ContractLayoutTests.route

    def complete_order(self):
        return db_call(lambda: save_details(actor=self.case.sales,order_id=self.order.pk,
            expected_revision=self.order.revision,values=complete_values()))

    def test_contract_preview_edit_preservation_pdf_customer_confirmation_and_execution(self):
        self.complete_order()
        sales=self.login(self.case.sales.email)
        self.route(sales,f'order-{self.order.pk}','.contract-workspace-grid')
        expect(sales.locator('.contract-preview-frame')).to_be_visible()
        expect(sales.frame_locator('.contract-preview-frame').locator('.page').first).to_be_visible()
        response=sales.request.get(self.live_server_url+sales.locator('#contract-preview-link').get_attribute('href'))
        self.assertEqual(response.status,200)
        self.assertEqual(response.headers['x-frame-options'],'SAMEORIGIN')
        self.assertEqual(response.headers['cache-control'],'private, no-store')
        sales.screenshot(path=str(self.output/'v3-contract-desktop.png'),full_page=True)
        payment=sales.locator('#contract-details-form [name=draft_payment_terms]')
        payment.evaluate("el=>{for(let p=el.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;}")
        payment.fill('Net 45 - retained unsaved edit')
        sales.locator('#navigation [data-nav=files]').click()
        expect(sales.locator('#content h1')).to_have_text('文件中心')
        self.route(sales,f'order-{self.order.pk}','.contract-workspace-grid')
        expect(sales.locator('#contract-details-form [name=draft_payment_terms]')).to_have_value('Net 45 - retained unsaved edit')
        sales.locator('#contract-review-action').click()
        expect(sales.locator('#global-message.error')).to_be_visible()
        self.assertEqual(sales.evaluate("new FormData(document.querySelector('#contract-details-form')).get('draft_payment_terms')"),'Net 45 - retained unsaved edit')
        with sales.expect_response(lambda r: '/contract-details/' in r.url and r.request.method == 'POST') as saved_response:
            sales.locator('button[form=contract-details-form]').click()
        self.assertEqual(saved_response.value.status,200)
        expect(sales.locator('#global-message')).to_contain_text(re.compile('saved|合同草稿已保存', re.I))
        saved=sales.request.get(self.live_server_url+f'/app/api/orders/{self.order.pk}/contract-details/').json()
        self.assertEqual(saved['commercial']['terms']['payment_terms'],'Net 45 - retained unsaved edit')
        expect(sales.frame_locator('.contract-preview-frame').locator('body')).to_contain_text('Net 45 - retained unsaved edit')
        sales.locator('#contract-review-action').click()
        sales.locator('#generate-contract-form [name=reason]').fill('Test terms revision')
        sales.locator('#generate-contract-form [name=reviewed]').check()
        sales.locator('#generate-contract-form button[type=submit]').click()
        expect(sales.locator('#global-message')).to_contain_text('PDF',timeout=60000)
        record=sales.request.get(self.live_server_url+f'/app/api/orders/{self.order.pk}/').json()
        self.assertEqual(record['status'],'pending_contract')
        self.assertEqual(len(record['contracts']),1)
        self.assertEqual(record['current_snapshot']['quote']['terms']['payment_terms'],'Net 45 - retained unsaved edit')
        self.assertNotEqual(record['snapshot']['quote']['terms']['payment_terms'],'Net 45 - retained unsaved edit')
        buyer=self.login(self.case.customer.email)
        self.route(buyer,f'order-{self.order.pk}','#confirm-contract')
        expect(buyer.locator('.workflow-stage')).to_contain_text(re.compile('confirm the displayed formal contract version|确认当前正式版本'))
        self.assertEqual(buyer.locator('.contract-generation,#contract-details-form').count(),0)
        self.assertEqual(buyer.locator('#navigation a').count(),6)
        buyer.screenshot(path=str(self.output/'v3-customer-contract-desktop.png'),full_page=True)
        for width in [360,390,768,1024,1440,1920]:
            buyer.set_viewport_size({'width':width,'height':900})
            self.assertFalse(buyer.evaluate('document.documentElement.scrollWidth > innerWidth'),width)
        buyer.locator('#confirm-contract [name=acknowledge]').check()
        buyer.locator('button[form=confirm-contract]').click()
        expect(buyer.locator('#global-message')).to_contain_text('confirmed')
        expect(buyer.locator('.workflow-stage')).to_contain_text(re.compile('Sales will complete the execution review|等待销售完成执行核对'))
        self.route(sales,f'order-{self.order.pk}','#execute-order')
        sales.locator('#execute-order [name=acknowledge]').check()
        sales.locator('button[form=execute-order]').click()
        expect(sales.locator('#global-message')).to_contain_text('执行中')
        self.assertEqual(sales.request.get(self.live_server_url+f'/app/api/orders/{self.order.pk}/').json()['status'],'executing')

    def test_navigation_mobile_search_order_filter_and_company_assignment(self):
        admin=self.login(self.case.admin.email)
        self.assertEqual(admin.locator('#navigation a').count(),11)
        admin.screenshot(path=str(self.output/'v3-admin-overview-desktop.png'),full_page=True)
        self.route(admin,'orders','#order-results')
        admin.locator('#order-search').fill('NO-MATCH')
        expect(admin.locator('#order-count')).to_contain_text('0')
        admin.locator('#order-search').fill(f'ORD-{self.order.pk}')
        expect(admin.locator('#order-count')).to_contain_text('1')
        admin.locator('[data-order-filter=completed]').click()
        expect(admin.locator('#order-count')).to_contain_text('0')
        admin.locator('[data-order-filter=all]').click()
        admin.screenshot(path=str(self.output/'v3-orders-desktop.png'),full_page=True)
        self.route(admin,f'company-{self.case.company.pk}','#company-sales-assignment')
        expect(admin.locator('#company-sales-assignment [name=sales_id]')).to_have_value(str(self.case.sales.pk))
        admin.locator('#company-sales-assignment [name=sales_id]').select_option('')
        admin.locator('#company-sales-assignment button').click()
        expect(admin.locator('#global-message')).to_contain_text('负责销售已保存')
        self.assertIsNone(db_call(lambda:Company.objects.get(pk=self.case.company.pk).assigned_sales_id))
        admin.locator('#company-sales-assignment [name=sales_id]').select_option(str(self.case.sales.pk))
        admin.locator('#company-sales-assignment button').click()
        expect(admin.locator('#global-message')).to_contain_text('负责销售已保存')
        admin.set_viewport_size({'width':390,'height':844})
        admin.locator('#workspace-menu').click()
        expect(admin.locator('#navigation [data-nav=orders]')).to_be_visible()
        admin.wait_for_function("Math.abs(document.querySelector('.sidebar').getBoundingClientRect().left)<1")
        expect(admin.locator('.sidebar #workspace-menu')).to_be_visible()
        expect(admin.locator('.sidebar .account-menu summary')).to_be_visible()
        admin.locator('.sidebar .account-menu summary').click()
        expect(admin.locator('.sidebar #logout')).to_be_visible()
        admin.locator('.sidebar .account-menu summary').click()
        self.assertEqual(admin.locator('#navigation').evaluate("el=>getComputedStyle(el).display"),'block')
        links=admin.locator('#navigation [data-nav]')
        self.assertGreater(links.nth(1).bounding_box()['y'],links.nth(0).bounding_box()['y'])
        admin.screenshot(path=str(self.output/'v3-mobile-navigation.png'))
        admin.locator('.sidebar #workspace-menu').click()
        expect(admin.locator('#workspace-menu')).to_have_attribute('aria-expanded','false')
        admin.locator('#workspace-menu').click()
        admin.locator('#navigation [data-nav=orders]').click()
        expect(admin.locator('#workspace-menu')).to_have_attribute('aria-expanded','false')
        for width in [360,390,768,1024,1440,1920]:
            admin.set_viewport_size({'width':width,'height':900})
            self.assertFalse(admin.evaluate('document.documentElement.scrollWidth > innerWidth'),width)
        admin.keyboard.press('Control+k')
        expect(admin.locator('.workspace-command')).to_be_visible()
        admin.locator('.workspace-command input').fill('定向')
        admin.keyboard.press('Enter')
        expect(admin.locator('#direct-order-form')).to_be_visible()
        sales=self.login(self.case.sales.email)
        self.assertEqual(sales.locator('#navigation [data-nav^=admin-]').count(),0)
        self.route(sales,'contract-schemes','.scheme-order-link')
        expect(sales.locator('.scheme-order-link')).to_contain_text(f'ORD-{self.order.pk}')

    def test_only_missing_dates_are_open_with_responsive_preview(self):
        values=complete_values()
        date_value=values['latest_shipment']
        values['latest_shipment']=values['advance_date']=''
        db_call(lambda:save_details(actor=self.case.sales,order_id=self.order.pk,expected_revision=1,values=values))
        sales=self.login(self.case.sales.email)
        sales.locator('#language-toggle').click()
        self.route(sales,f'order-{self.order.pk}','.contract-quick-fields')
        expect(sales.locator('.contract-quick-fields .field')).to_have_count(2)
        expect(sales.locator('.contract-quick-fields .date-picker-display.is-placeholder')).to_have_count(2)
        expect(sales.locator('.contract-quick-fields .date-picker-display').first).to_have_text('YYYY-MM-DD')
        for width in [360,390,768,1024,1440,1920]:
            sales.set_viewport_size({'width':width,'height':900})
            self.assertFalse(sales.evaluate('document.documentElement.scrollWidth > innerWidth'),width)
            expect(sales.locator('[name=latest_shipment]')).to_be_visible()
            expect(sales.locator('[name=advance_date]')).to_be_visible()
        sales.set_viewport_size({'width':1440,'height':1000})
        sales.screenshot(path=str(self.output/'v3-contract-focused-desktop.png'))
        sales.set_viewport_size({'width':390,'height':844})
        sales.wait_for_function("document.querySelector('.sidebar').getBoundingClientRect().right<1")
        self.assertTrue(sales.locator('.sidebar').evaluate('el=>el.inert'))
        sales.screenshot(path=str(self.output/'v3-contract-mobile.png'))
        quick=sales.locator('.contract-quick-fields')
        expect(quick.locator('.date-picker-toggle')).to_have_count(2)
        for key in ('latest_shipment','advance_date'):
            control=quick.locator(f'[name={key}]')
            control.locator('xpath=..').locator('.date-picker-toggle').click()
            calendar=sales.locator('.workspace-calendar:popover-open')
            expect(calendar).to_be_visible()
            if key == 'latest_shipment':
                bounds=calendar.bounding_box()
                self.assertGreaterEqual(bounds['x'],0)
                self.assertLessEqual(bounds['x']+bounds['width'],390)
                sales.screenshot(path=str(self.output/'v3-contract-calendar-mobile.png'))
            for _ in range(2):
                if calendar.locator(f'[data-date="{date_value}"]').count():
                    break
                calendar.locator('[data-month="1"]').click()
            calendar.locator(f'[data-date="{date_value}"]').click()
            expect(control).to_have_value(date_value)
            self.assertRegex(control.locator('xpath=..').locator('.date-picker-display').inner_text(), r'^\d{2} [A-Za-z]{3} \d{4}$')
        expect(sales.locator('#contract-details-form')).to_have_attribute('data-dirty','1')
        sales.locator('button[form=contract-details-form]').click()
        expect(sales.locator('#global-message')).to_contain_text('saved')
        data=sales.request.get(self.live_server_url+f'/app/api/orders/{self.order.pk}/contract-details/').json()
        self.assertEqual(data['missing'],[])

    def test_stale_unsaved_edits_are_kept_for_review_without_overwriting_new_version(self):
        self.complete_order()
        sales=self.login(self.case.sales.email)
        self.route(sales,f'order-{self.order.pk}','.contract-workspace-grid')
        field=sales.locator('[name=draft_payment_terms]')
        field.evaluate("el=>{for(let p=el.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;}")
        field.fill('Stale payment edit kept for comparison')
        db_call(lambda:save_details(actor=self.case.sales,order_id=self.order.pk,expected_revision=2,
            values={'seller_address':'Newly verified seller address'}))
        sales.locator('#navigation [data-nav=files]').click()
        expect(sales.locator('#content h1')).to_have_text('文件中心')
        self.route(sales,f'order-{self.order.pk}','.draft-conflict')
        expect(sales.locator('[name=draft_payment_terms]')).to_have_value('Net 30')
        expect(sales.locator('[name=seller_address]')).to_have_value('Newly verified seller address')
        expect(sales.locator('.draft-conflict')).to_contain_text('Stale payment edit kept for comparison')
        self.assertEqual(sales.request.get(self.live_server_url+f'/app/api/orders/{self.order.pk}/').json()['revision'],3)
