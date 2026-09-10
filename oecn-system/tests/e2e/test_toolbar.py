from pathlib import Path
from django.conf import settings
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import expect
from tests.e2e import test_buyer_flow as buyer_flow


@override_settings(MIDDLEWARE=[m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware'])
class ToolbarTests(LiveServerTestCase):
    host = '127.0.0.1'
    port = 0
    setUp = buyer_flow.BuyerJourneyTests.setUp
    tearDown = buyer_flow.BuyerJourneyTests.tearDown
    login = buyer_flow.BuyerJourneyTests.login
    route = buyer_flow.BuyerJourneyTests.route

    def test_language_refresh_feedback_and_unsaved_inputs(self):
        page = self.login(self.case.customer.email)
        expect(page.locator('#content')).not_to_have_attribute('aria-busy', 'true')
        language = page.locator('#language-toggle')
        refresh = page.locator('#refresh-workspace')
        expect(language.locator('.is-current')).to_have_text('EN')
        language.click()
        expect(language.locator('.is-current')).to_have_text('中文')
        expect(page.locator('#content')).not_to_have_attribute('aria-busy', 'true')
        original_width = refresh.bounding_box()['width']
        feedback = []

        def check_busy(request):
            feedback.append(page.evaluate('''() => ({
                disabled: document.querySelector('#refresh-workspace').disabled,
                busy: document.querySelector('#refresh-workspace').getAttribute('aria-busy'),
                width: document.querySelector('#refresh-workspace').getBoundingClientRect().width,
                text: document.querySelector('#refresh-workspace').textContent
            })'''))
            request.continue_()

        page.route('**/app/api/orders/**', check_busy)
        refresh.click()
        expect(refresh).to_have_attribute('aria-busy', 'false')
        expect(refresh).to_be_enabled()
        self.assertTrue(feedback)
        self.assertTrue(all(row['disabled'] and row['busy']=='true' and row['width']==original_width and '刷新中' in row['text'] for row in feedback))
        page.unroute('**/app/api/orders/**', check_busy)
        output = Path(__file__).resolve().parents[2] / 'test-results'
        output.mkdir(exist_ok=True)
        page.set_viewport_size({'width':1920,'height':1000})
        page.screenshot(path=str(output / 'toolbar-updated-zh.png'))
        for width in [1024,768,390,360]:
            page.set_viewport_size({'width':width,'height':1000})
            self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            expect(language).to_be_visible()
            expect(refresh).to_be_visible()
        page.screenshot(path=str(output / 'toolbar-updated-mobile.png'))
        self.route(page, 'company', '#company-form')
        field = page.locator('#company-form [name=name]')
        field.fill('Unsaved company')
        language.click()
        expect(language.locator('.is-current')).to_have_text('中文')
        expect(field).to_have_value('Unsaved company')
        page.evaluate('window.confirm = () => false')
        refresh.click()
        expect(field).to_have_value('Unsaved company')
        expect(refresh).to_have_attribute('aria-busy', 'false')
