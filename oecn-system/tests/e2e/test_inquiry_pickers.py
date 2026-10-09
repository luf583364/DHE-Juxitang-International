from pathlib import Path
from django.conf import settings
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import expect
from tests.e2e import test_buyer_flow as buyer_flow


@override_settings(MIDDLEWARE=[m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware'])
class InquiryPickerTests(LiveServerTestCase):
    host = '127.0.0.1'
    port = 0
    setUp = buyer_flow.BuyerJourneyTests.setUp
    tearDown = buyer_flow.BuyerJourneyTests.tearDown
    login = buyer_flow.BuyerJourneyTests.login
    route = buyer_flow.BuyerJourneyTests.route

    def test_quote_validity_dropdown_and_delivery_date(self):
        buyer = self.login(self.case.customer.email)
        self.route(buyer, 'inquiry-new', '#inquiry-form')
        product_id = buyer.request.get(
            f'{self.live_server_url}/app/api/products/').json()['products'][0]['id']
        form = buyer.locator('#inquiry-form')
        form.locator('[name=product_id]').select_option(str(product_id))
        form.locator('[name=unit]').select_option('t')
        for name, value in {
            'quantity': '10', 'requirements': 'Test material', 'trade_terms': 'FOB',
            'transport_mode': 'Sea', 'destination': 'Test port',
            'delivery_date': '2099-10-12', 'payment_terms': 'T/T',
        }.items():
            form.locator(f'[name={name}]').fill(value)
        buyer.locator('button[form=inquiry-form]').click()
        buyer.locator('#submit-inquiry').click()
        inquiry_id = int(buyer.url.split('#inquiry-')[1])
        sales = self.login(self.case.sales.email)
        self.route(sales, f'inquiry-{inquiry_id}', '#quote-form')
        form = sales.locator('#quote-form')
        expect(form.locator('[name=unit]')).to_have_value('t')
        expect(form.locator('[name=unit]')).to_have_attribute('readonly', '')
        validity = form.locator('[name=expires_in_days]')
        expect(validity.locator('option')).to_have_count(8)
        expect(validity).to_have_value('')
        validity.select_option('2')
        form.locator('[name=unit_price]').fill('2.3456')
        form.locator('[name=delivery_time_preset]').select_option('15')
        expect(form.locator('[name=delivery_time]')).to_have_value('收到预付款后 15 天')
        sales.locator('button[form=quote-form]').click()
        expect(sales.locator('.quote-editor h2')).to_contain_text('v2')
        quote = sales.request.get(
            f'{self.live_server_url}/app/api/inquiries/{inquiry_id}/quotes/').json()['quotes'][0]
        self.assertEqual(quote['terms']['delivery_time'], '收到预付款后 15 天')
        remaining = sales.evaluate('value => new Date(value).getTime() - Date.now()', quote['expires_at'])
        self.assertGreater(remaining, 2*86400000-20000)
        self.assertLess(remaining, 2*86400000+20000)
        expect(form.locator('[name=expires_in_days]')).to_have_value('')
        expect(form.locator('[name=delivery_time_preset]')).to_have_value('15')
        form.locator('[name=expires_in_days]').evaluate("el=>{for(let p=el.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true}")
        form.locator('[name=expires_in_days]').select_option('7')
        form.locator('[name=delivery_time_preset]').select_option('custom')
        expect(form.locator('.quote-delivery-custom')).to_be_visible()
        delivery_date = form.locator('[name=delivery_date_choice]')
        delivery_date.fill('2099-11-05')
        form.locator('.quote-delivery-custom .date-picker-toggle').click()
        form.locator('.quote-delivery-custom .workspace-calendar [data-date="2099-11-05"]').click()
        expect(form.locator('[name=delivery_time]')).to_have_value('2099-11-05')
        sales.locator('button[form=quote-form]').click()
        expect(sales.locator('.quote-editor h2')).to_contain_text('v3')
        updated = sales.request.get(
            f'{self.live_server_url}/app/api/inquiries/{inquiry_id}/quotes/').json()['quotes'][0]
        self.assertEqual(updated['terms']['delivery_time'], '2099-11-05')
        expect(form.locator('[name=delivery_time_preset]')).to_have_value('custom')
        form.locator('[name=delivery_time]').evaluate("el=>{for(let p=el.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true}")
        form.locator('[name=delivery_time]').fill('收到预付款后 21 天')
        expect(form.locator('[name=delivery_date_choice]')).to_have_value('')

    def test_dropdown_calendar_keyboard_clear_and_saved_date(self):
        page = self.login(self.case.customer.email)
        page.locator('#language-toggle').click()
        self.route(page, 'inquiry-new', '#inquiry-form')
        form = page.locator('#inquiry-form')
        currency = form.locator('[name=currency]')
        self.assertEqual(currency.evaluate('(el)=>getComputedStyle(el).appearance'), 'base-select')
        output = Path(__file__).resolve().parents[2] / 'test-results'
        output.mkdir(exist_ok=True)
        currency.click()
        page.screenshot(path=str(output / 'inquiry-currency-picker.png'), full_page=True)
        page.keyboard.press('ArrowDown')
        page.keyboard.press('Enter')
        expect(currency).to_have_value('EUR')
        date = form.locator('[name=delivery_date]')
        display = form.locator('.date-picker-display')
        expect(display).to_have_text('\u5e74 / \u6708 / \u65e5')
        date.fill('2028-02-29')
        toggle = form.locator('.date-picker-toggle')
        toggle.click()
        calendar = page.locator('.workspace-calendar')
        expect(calendar).to_be_visible()
        expect(calendar.locator('[data-date="2028-02-29"]')).to_be_focused()
        page.screenshot(path=str(output / 'inquiry-calendar-desktop.png'), full_page=True)
        page.keyboard.press('ArrowRight')
        expect(calendar.locator('[data-date="2028-03-01"]')).to_be_focused()
        page.keyboard.press('Enter')
        expect(date).to_have_value('2028-03-01')
        expect(display).to_have_text('2028\u5e743\u67081\u65e5')
        expect(toggle).to_be_focused()
        toggle.click()
        calendar.locator('[data-clear]').click()
        expect(date).to_have_value('')
        expect(display).to_have_text('\u5e74 / \u6708 / \u65e5')
        toggle.click()
        calendar.locator('[data-today]').click()
        self.assertEqual(date.input_value(), page.evaluate('new Date().toLocaleDateString("en-CA")'))
        date.fill('2028-02-29')
        for width in [390, 768, 1440]:
            page.set_viewport_size({'width':width,'height':900})
            toggle.click()
            expect(calendar).to_be_visible()
            box=calendar.bounding_box()
            self.assertGreaterEqual(box['x'], 0)
            self.assertLessEqual(box['x']+box['width'], width)
            self.assertGreaterEqual(box['width'], 330)
            if width == 390:
                page.screenshot(path=str(output / 'inquiry-calendar-mobile.png'), full_page=False)
            page.keyboard.press('Escape')
            expect(calendar).not_to_be_visible()
        form.locator('[name=quantity]').fill('100')
        page.locator('button[form=inquiry-form]').click()
        expect(page.locator('#global-message')).to_have_text('草稿已保存到数据库，现在可提交给销售。')
        inquiry_id=page.url.split('#inquiry-')[1]
        saved=page.request.get(f'{self.live_server_url}/app/api/inquiries/{inquiry_id}/').json()
        self.assertEqual(saved['delivery_date'], '2028-02-29')
        self.assertEqual(saved['currency'], 'EUR')
