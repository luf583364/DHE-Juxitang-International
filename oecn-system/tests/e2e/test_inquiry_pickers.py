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
        expect(toggle).to_be_focused()
        toggle.click()
        calendar.locator('[data-clear]').click()
        expect(date).to_have_value('')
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
        form.locator('button[type=submit]').click()
        expect(page.locator('#global-message')).to_have_text('草稿已保存到数据库，现在可提交给销售。')
        inquiry_id=page.url.split('#inquiry-')[1]
        saved=page.request.get(f'{self.live_server_url}/app/api/inquiries/{inquiry_id}/').json()
        self.assertEqual(saved['delivery_date'], '2028-02-29')
        self.assertEqual(saved['currency'], 'EUR')
