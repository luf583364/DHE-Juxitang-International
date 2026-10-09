"""Real browser: order details -> saved preview -> generated PDF -> customer confirmation."""
from pathlib import Path
import re
from django.conf import settings
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import expect
from tests.e2e import test_contract_layout as layouts
from trading.tests.test_contract_generation import complete_values


@override_settings(MIDDLEWARE=[m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware'])
class GeneratedContractBrowserTests(LiveServerTestCase):
    host = '127.0.0.1'
    port = 0
    setUp = layouts.ContractLayoutTests.setUp
    tearDown = layouts.ContractLayoutTests.tearDown
    login = layouts.ContractLayoutTests.login
    route = layouts.ContractLayoutTests.route

    def test_snapshot_card_reuses_saved_seller_details(self):
        admin=self.login(self.case.admin.email)
        self.route(admin,'admin-contract-preset','#contract-preset-form')
        preset=admin.locator('#contract-preset-form')
        for key,value in complete_values().items():
            control=preset.locator(f'[name="{key}"]')
            if control.count(): control.fill(value)
        preset.locator('button[type=submit]').click()
        expect(admin.locator('#global-message')).to_contain_text('已保存')
        admin.locator('#contract-snapshot-form [name=label]').fill('Nanjing seller account')
        admin.locator('#contract-snapshot-form button').click()
        expect(admin.locator('.contract-snapshot-library .contract-snapshot-card')).to_contain_text('Nanjing seller account')
        admin.locator('.contract-snapshot-library').screenshot(path=str(self.output/'contract-snapshot-library.png'))
        self.route(admin,f'order-{self.order.pk}','.contract-snapshot-picker')
        admin.locator('[data-preset-snapshot]').click()
        expect(admin.locator('#global-message')).to_contain_text('快照资料已带入')
        admin.locator('.contract-snapshot-picker').evaluate("el=>{for(let p=el.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true}")
        expect(admin.locator('.contract-snapshot-card.is-applied')).to_be_visible()
        expect(admin.locator('.contract-auto-summary')).to_contain_text('Test seller Ltd')
        admin.locator('.contract-snapshot-picker').screenshot(path=str(self.output/'contract-snapshot-order.png'))
        admin.set_viewport_size({'width':390,'height':844})
        self.assertFalse(admin.evaluate('document.documentElement.scrollWidth > innerWidth'))

    def test_admin_can_prefill_contract_sources_before_editing_an_order(self):
        admin=self.login(self.case.admin.email)
        self.route(admin,'admin-contract-preset','#contract-preset-form')
        preset=admin.locator('#contract-preset-form')
        preset.locator('[name=seller_name]').fill('Verified Seller Ltd')
        preset.locator('[name=bank_name]').fill('Verified Bank')
        preset.locator('[name=bank_swift]').fill('VERIFYSG')
        preset.locator('[name=bank_address]').fill('Bank street')
        preset.locator('[name=bank_account]').fill('ACCOUNT-123')
        preset.locator('[name=operations_name]').fill('Operations Team')
        preset.locator('[name=operations_email]').fill('ops@example.test')
        admin.evaluate('window.scrollTo(0,0)')
        admin.screenshot(path=str(self.output/'contract-prefill-settings.png'))
        preset.locator('button[type=submit]').click()
        expect(admin.locator('#global-message')).to_contain_text('已保存')
        self.route(admin,f'admin-product-{self.case.product.pk}','#product-form')
        product=admin.locator('#product-form')
        product.locator('[name=contract_origin]').fill('China')
        product.locator('[name=contract_hs_code]').fill('390210')
        product.locator('[name=contract_packing]').fill('25 kg bags')
        product.locator('button[type=submit]').click()
        expect(admin.locator('.products-panel')).to_be_visible()
        self.route(admin,f'order-{self.order.pk}','.contract-generation')
        expect(admin.locator('.contract-quick-fields')).to_be_visible()
        admin.locator('.contract-quick-fields').scroll_into_view_if_needed()
        admin.screenshot(path=str(self.output/'contract-prefill-order.png'))
        expect(admin.locator('.contract-quick-fields')).to_be_visible()
        form=admin.locator('#contract-details-form')
        expect(form.locator('[name=seller_name]')).to_have_value('Verified Seller Ltd')
        expect(form.locator('[name=origin]')).to_have_value('China')
        expect(form.locator('[name=hs_code]')).to_have_value('390210')
        expect(form.locator('[name=latest_shipment]')).to_have_value('')

    def test_order_to_generated_pdf_and_customer_confirmation(self):
        sales = self.login(self.case.sales.email)
        sales.evaluate("localStorage.setItem('oecn-language','en')")
        sales.reload()
        self.route(sales, f'order-{self.order.pk}', '.contract-generation')
        sales.locator('#language-toggle').click()
        expect(sales.locator('#contract-completeness')).to_contain_text('Missing sources')
        expect(sales.locator('#contract-details-form')).to_be_visible()
        expect(sales.locator('.contract-auto-summary')).to_contain_text(self.case.company.full_registered_name)
        with sales.expect_popup() as automatic:
            sales.locator('#contract-preview-link').click()
        automatic.value.wait_for_load_state()
        expect(automatic.value.locator('body')).to_contain_text('[To be completed]')
        expect(automatic.value.locator('body')).to_contain_text('1123.96')
        automatic.value.close()

        sales.locator('#contract-details-form').evaluate("el=>el.querySelectorAll(':scope > details').forEach(d=>d.open=true)")
        form = sales.locator('#contract-details-form')
        for key,value in complete_values().items():
            if key.startswith('clause_'):
                continue
            form.locator(f'[name={key}]').fill(value)
        form.locator('.contract-clause-section').nth(1).locator('summary').first.click()
        form.locator('[data-clause-key=clause_general_7] > summary').click()
        form.locator('[name=clause_general_7]').fill('LIMITATION OF LIABILITY-Custom terms for this order.')
        form.locator('[name=clause_general_7]').scroll_into_view_if_needed()
        sales.screenshot(path=str(self.output/'contract-clause-editor-desktop.png'))
        sales.set_viewport_size({'width':390,'height':844})
        self.assertFalse(sales.evaluate('document.documentElement.scrollWidth > innerWidth'))
        form.locator('[name=clause_general_7]').scroll_into_view_if_needed()
        sales.screenshot(path=str(self.output/'contract-clause-editor-mobile.png'))
        sales.set_viewport_size({'width':1440,'height':1000})
        sales.locator('button[form=contract-details-form]').click()
        expect(sales.locator('#global-message')).to_have_text('Contract draft saved.')
        with sales.expect_popup() as opened:
            sales.locator('#contract-preview-link').click()
        preview=opened.value
        preview.wait_for_load_state()
        expect(preview.locator('body')).to_contain_text('Test beneficiary bank')
        expect(preview.locator('body')).to_contain_text('19.HEADINGS')
        expect(preview.locator('body')).to_contain_text('Custom terms for this order.')
        expect(preview.locator('.toolbar-heading')).to_contain_text('Not sent to customer')
        expect(preview.locator('.toolbar-print')).to_be_visible()
        for width in [390,1440]:
            preview.set_viewport_size({'width':width,'height':1000})
            bounds=preview.locator('.toolbar').bounding_box()
            self.assertGreaterEqual(bounds['x'],0)
            self.assertLessEqual(bounds['x']+bounds['width'],width+1)
            preview.screenshot(path=str(self.output/f'generated-contract-preview-{width}.png'),full_page=True)
        preview.emulate_media(media='print')
        expect(preview.locator('.toolbar')).to_be_hidden()
        preview.emulate_media(media='screen')
        expect(preview.locator('body')).to_contain_text('DRAFT')
        expect(preview.locator('.toolbar-back')).to_have_attribute('href', f'/app/#order-{self.order.pk}')
        preview.close()
        sales.locator('#contract-details-form').evaluate("el=>el.querySelectorAll(':scope > details').forEach(d=>d.open=true)")
        form = sales.locator('#contract-details-form')
        form.locator('[name=draft_quantity]').fill('2000')
        form.locator('[name=draft_unit_price]').fill('2.5000')
        form.locator('[name=draft_payment_terms]').fill('Net 45')
        sales.locator('#contract-preview-link').click()
        expect(sales.locator('#global-message')).to_have_text('Save the contract draft first.')
        sales.locator('button[form=contract-details-form]').click()
        expect(sales.locator('#global-message')).to_have_text('Contract draft saved.')
        expect(sales.locator('.contract-draft-total')).to_contain_text('5000.00')
        with sales.expect_popup() as revised:
            sales.locator('#contract-preview-link').click()
        revised.value.wait_for_load_state()
        expect(revised.value.locator('body')).to_contain_text('5000.00')
        expect(revised.value.locator('body')).to_contain_text('Net 45')
        revised.value.close()
        sales.locator('#contract-review-action').click()
        sales.locator('#generate-contract-form [name=reason]').fill('Revised quantity and payment terms')
        for width in [390,1440]:
            sales.set_viewport_size({'width':width,'height':1000})
            self.assertFalse(sales.evaluate('document.documentElement.scrollWidth > innerWidth'),width)
            sales.locator('.contract-generation').scroll_into_view_if_needed()
            sales.screenshot(path=str(self.output/f'contract-generation-form-{width}.png'))
        sales.locator('#generate-contract-form [name=reviewed]').check()
        sales.locator('#generate-contract-form button[type=submit]').click()
        expect(sales.locator('#global-message')).to_have_text(
            'PDF contract generated. Awaiting customer confirmation.',timeout=60000)
        expect(sales.locator('.contract-record')).to_have_count(1)
        pdf=sales.request.get(self.live_server_url + sales.locator('.contract-document-link').first.get_attribute('href'))
        self.assertEqual(pdf.status,200)
        self.assertTrue(pdf.body().startswith(b'%PDF-'))
        (self.output/'generated-order-contract-test.pdf').write_bytes(pdf.body())
        buyer=self.login(self.case.customer.email)
        buyer.evaluate("localStorage.setItem('oecn-language','en')")
        buyer.reload()
        self.route(buyer,f'order-{self.order.pk}','#confirm-contract')
        self.assertEqual(buyer.locator('#generate-contract-form').count(),0)
        self.assertEqual(buyer.locator('#contract-details-form [name=bank_account]').count(),0)
        buyer.locator('#confirm-contract [name=acknowledge]').check()
        buyer.locator('button[form=confirm-contract]').click()
        expect(buyer.locator('#global-message')).to_contain_text('This contract version is confirmed.')
        self.route(sales,f'order-{self.order.pk}','#execute-order')
        sales.locator('#execute-order [name=acknowledge]').check()
        sales.locator('button[form=execute-order]').click()
        expect(sales.locator('#global-message')).to_have_text(re.compile('Order marked as in execution.|订单已标记为执行中。'))
