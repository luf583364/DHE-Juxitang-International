"""Real browser coverage: registration, company documents, directed order and completion."""
import re
from unittest.mock import patch
from django.conf import settings
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import expect
from accounts.models import RegistrationMail
from tests.e2e import test_contract_layout as layouts
from tests.e2e.test_admin_pages import db_call
from trading.tests.test_contract_generation import complete_values
from trading.tests.test_quotes import quote_data


@override_settings(REGISTRATION_EMAIL_MODE='local',
    MIDDLEWARE=[m for m in settings.MIDDLEWARE if m!='config.middleware.LocalTrialMiddleware'])
class RegistrationDirectJourneyTests(LiveServerTestCase):
    host='127.0.0.1'
    port=0
    setUp=layouts.ContractLayoutTests.setUp
    tearDown=layouts.ContractLayoutTests.tearDown
    login=layouts.ContractLayoutTests.login
    route=layouts.ContractLayoutTests.route

    def test_registration_verification_direct_contract_completion(self):
        context=self.browser.new_context(viewport={'width':1440,'height':1000})
        self.contexts.append(context)
        buyer=context.new_page()
        buyer.on('pageerror',lambda error:self.errors.append(str(error)))
        buyer.goto(self.live_server_url+'/app/login/')
        buyer.locator('a[href="/app/register/"]').click()
        form=buyer.locator('#registration-form')
        form.locator('[name=email]').fill('registered-browser@example.test')
        form.locator('[name=captcha]').fill('TEST1')
        with patch('accounts.registration.check_captcha'):
            expect(form.locator('button[type=submit]')).to_contain_text('Send code & continue')
            form.locator('button[type=submit]').click()
            expect(buyer.locator('#registration-status')).to_contain_text('Local trial')
            expect(form.locator('button[type=submit]')).to_contain_text('Create account & continue')
        code=db_call(lambda:re.search(r'\d{6}',RegistrationMail.objects.get(recipient='registered-browser@example.test').body).group())
        expect(form.locator('[name=mobile]')).to_be_disabled()
        form.locator('[name=phone_region]').select_option('SG')
        expect(form.locator('[name=mobile]')).to_be_enabled()
        fields={'code':code,'full_name':'Browser Registered Buyer','country':'Singapore','mobile':'5550100',
                'company_name':'Browser Registered Company','company_address':'Verified Road 12',
                'password':'Browser-registration-92!','confirmation':'Browser-registration-92!'}
        for key,value in fields.items():
            form.locator(f'[name={key}]').fill(value)
        for width in [390,1440]:
            buyer.set_viewport_size({'width':width,'height':1000})
            self.assertFalse(buyer.evaluate('document.documentElement.scrollWidth>innerWidth'))
            buyer.screenshot(path=str(self.output/f'registration-{width}.png'),full_page=True)
        buyer.locator('[data-lang=zh]').click()
        buyer.locator('[data-lang=en]').click()
        expect(form.locator('[name=code]')).to_have_value(code)
        expect(form.locator('[name=phone_region]')).to_have_value('SG')
        expect(form.locator('[name=mobile]')).to_have_value('5550100')
        form.locator('button[type=submit]').click()
        expect(buyer.locator('#registration-success')).to_be_visible()
        expect(buyer.locator('#registration-countdown')).to_have_text('3')
        buyer.wait_for_timeout(500)
        buyer.screenshot(path=str(self.output/'registration-success.png'),full_page=True)
        buyer.wait_for_url('**/app/login/')
        expect(buyer.locator('#form-title')).to_have_text('Account created.')
        expect(buyer.locator('#account-form [name=email]')).to_have_value('registered-browser@example.test')
        buyer.locator('#account-form [name=password]').fill(fields['password'])
        buyer.locator('#account-form button[type=submit]').click()
        buyer.wait_for_url('**/app/')
        expect(buyer.locator('.buyer-dashboard')).to_be_visible()
        buyer.locator('.dashboard-company a[href="#company"]').click()
        expect(buyer.locator('#company-form')).to_be_visible()
        expect(buyer.locator('#company-form [name=registered_address]')).to_have_value('Verified Road 12')
        company_id=buyer.request.get(self.live_server_url+'/app/api/companies/').json()['companies'][0]['id']
        buyer.locator('#company-form [name=registration_number]').fill('REG-BROWSER-001')
        buyer.locator('#company-form [name=fax]').fill('+65 5550101')
        for kind in ['license','registration']:
            files=[{**self.pdf,'name':kind+'-1.pdf'}]
            if kind=='license': files.append({**self.pdf,'name':kind+'-2.pdf'})
            buyer.locator(f'.document-picker[data-kind={kind}] input').set_input_files(files)
        buyer.locator('button[form=company-form]').click()
        expect(buyer.locator('#global-message')).to_have_text('Company information saved.')
        buyer.locator('#submit-company button').click()
        expect(buyer.locator('#global-message')).to_have_text('Current company version submitted for review.')
        saved=buyer.request.get(self.live_server_url+f'/app/api/companies/{company_id}/').json()
        self.assertEqual(len(saved['documents']['license']),2)
        self.assertEqual(saved['fax'],'+65 5550101')
        self.assertEqual(saved['phone'],'+655550100')
        admin=self.login(self.case.admin.email)
        # Non-loopback HTTP provides getRandomValues, but not randomUUID.
        admin.evaluate("Object.defineProperty(crypto,'randomUUID',{value:undefined})")
        self.route(admin,f'company-{company_id}','.review-company')
        admin.locator('.review-company [name=approve]').select_option('true')
        admin.locator('.review-company button[type=submit]').click()
        expect(admin.locator('#global-message')).to_have_text('审核结论已记录。')
        self.route(admin,'order-new','#direct-order-form')
        order_form=admin.locator('#direct-order-form')
        order_form.locator('[name=company_id]').select_option(str(company_id))
        expect(order_form.locator('.direct-company-check')).to_be_visible()
        expect(order_form.locator('.direct-company-check')).to_have_css('color','rgb(63, 134, 87)')
        expect(order_form.locator('#direct-company-info')).to_have_count(0)
        order_form.locator('[name=product_id]').select_option(str(self.case.product.pk))
        for key,value in {'quantity':'2000.500','unit_price':'2.1234','requirements':'Registered customer direct request'}.items():
            order_form.locator(f'[name={key}]').fill(value)
        order_form.locator('[name=trade_terms]').select_option('custom')
        order_form.locator('[name=trade_terms_custom]').fill(quote_data()['terms']['trade_terms'])
        order_form.locator('[name=payment_terms]').select_option('Net 30')
        order_form.locator('[name=transport_mode]').select_option('Sea')
        order_form.locator('[name=delivery_time_preset]').select_option('30')
        expect(order_form.locator('[name=delivery_time]')).not_to_have_value('')
        order_form.locator('[name=delivery_time_preset]').select_option('custom')
        order_form.locator('.date-picker-toggle').click()
        expect(admin.locator('.workspace-calendar:popover-open')).to_be_visible()
        admin.locator('.workspace-calendar [data-today]').click()
        expect(order_form.locator('[name=delivery_time]')).to_have_value(re.compile(r'^\d{4}-\d{2}-\d{2}$'))
        for key in ['destination','fees_note']:
            order_form.locator(f'[name={key}]').fill(quote_data()['terms'][key])
        order_form.locator('[name=tax_status]').select_option(quote_data()['terms']['tax_status'])
        order_form.locator('[name=fees_final]').check()
        for width in [390,1440]:
            admin.set_viewport_size({'width':width,'height':1000})
            self.assertFalse(admin.evaluate('document.documentElement.scrollWidth>innerWidth'))
            admin.screenshot(path=str(self.output/f'direct-order-{width}.png'),full_page=True)
        with admin.expect_request('**/app/api/orders/direct/') as direct_request:
            admin.locator('button[form=direct-order-form]').click()
        self.assertRegex(direct_request.value.post_data_json['request_id'],
                         r'^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$')
        expect(admin.locator('.contract-generation')).to_be_visible()
        order_id=int(admin.url.split('#order-')[1])
        saved_terms=admin.request.get(self.live_server_url+f'/app/api/orders/{order_id}/').json()['current_snapshot']['quote']['terms']
        self.assertEqual(saved_terms['trade_terms'],'FOB Shanghai')
        self.assertEqual(saved_terms['payment_terms'],'Net 30')
        self.assertEqual(saved_terms['transport_mode'],'Sea')
        self.assertRegex(saved_terms['delivery_time'],r'^\d{4}-\d{2}-\d{2}$')
        self.assertEqual(buyer.request.get(self.live_server_url+f'/app/api/orders/{order_id}/').status,403)
        with admin.expect_popup() as opened:
            admin.locator('#contract-preview-link').click()
        preview=opened.value
        preview.wait_for_load_state()
        expect(preview.locator('body')).to_contain_text('Browser Registered Company')
        preview.close()
        admin.locator('#contract-details-form').evaluate("el=>el.querySelectorAll(':scope > details').forEach(d=>d.open=true)")
        for key,value in complete_values().items():
            if not key.startswith(('buyer_', 'clause_')):
                admin.locator(f'#contract-details-form [name={key}]').fill(value)
        admin.locator('button[form=contract-details-form]').click()
        expect(admin.locator('#global-message')).to_have_text('合同草稿已保存。')
        admin.locator('#contract-review-action').click()
        admin.locator('#generate-contract-form [name=reviewed]').check()
        admin.locator('#generate-contract-form button[type=submit]').click()
        expect(admin.locator('#global-message')).to_have_text('PDF 合同已生成并提交，等待客户确认此版本。',timeout=60000)
        self.route(buyer,'notifications','#notification-items')
        link=buyer.locator(f'a[href="#order-{order_id}"]')
        expect(link).to_be_visible()
        link.click()
        expect(buyer.locator('#confirm-contract')).to_be_visible()
        buyer.locator('#confirm-contract [name=acknowledge]').check()
        buyer.locator('button[form=confirm-contract]').click()
        expect(buyer.locator('#global-message')).to_have_text('Contract confirmed. This order is completed.')
        result=buyer.request.get(self.live_server_url+f'/app/api/orders/{order_id}/').json()
        self.assertEqual(result['status'],'completed')
        self.assertEqual(buyer.locator('#execute-order').count(),0)
        buyer.screenshot(path=str(self.output/'direct-order-completed.png'),full_page=True)
