from pathlib import Path

from django.conf import settings
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import expect
from tests.e2e import test_buyer_flow as buyer_flow


@override_settings(MIDDLEWARE=[m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware'])
class NavigationLayoutTests(LiveServerTestCase):
    host = '127.0.0.1'
    port = 0
    setUp = buyer_flow.BuyerJourneyTests.setUp
    tearDown = buyer_flow.BuyerJourneyTests.tearDown
    login = buyer_flow.BuyerJourneyTests.login

    def test_account_settings_language_persistence_links_and_responsive_layout(self):
        page = self.login(self.case.customer.email)
        if page.viewport_size['width'] <= 900: page.locator('#workspace-menu').click()
        page.locator('[data-nav=settings]').click()
        expect(page.locator('.account-identity')).to_contain_text(self.case.customer.email)
        expect(page.locator('[data-account-language=en]')).to_have_attribute('aria-pressed', 'true')
        page.locator('[data-account-language=zh]').click()
        expect(page.locator('#content h1')).to_have_text('账户设置')
        expect(page.locator('[data-account-language=zh]')).to_have_attribute('aria-pressed', 'true')
        page.locator('[data-account-language=zh]').click()
        expect(page.locator('#content h1')).to_have_text('账户设置')
        page.reload()
        expect(page.locator('[data-account-language=zh]')).to_have_attribute('aria-pressed', 'true')
        output = Path(__file__).resolve().parents[2] / 'test-results'
        output.mkdir(exist_ok=True)
        page.locator('#content h1').click()
        page.screenshot(path=str(output / 'account-settings-desktop.png'), full_page=True)
        for width in [360, 390, 768, 1440, 1920]:
            page.set_viewport_size({'width': width, 'height': 1000})
            self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth'), width)
        page.set_viewport_size({'width': 390, 'height': 844})
        page.screenshot(path=str(output / 'account-settings-mobile.png'), full_page=True)
        page.locator('[data-account-language=zh]').focus()
        page.keyboard.press('Tab')
        expect(page.locator('[data-account-language=en]')).to_be_focused()
        self.assertNotEqual(page.locator('[data-account-language=en]').evaluate('(el)=>getComputedStyle(el).outlineStyle'), 'none')
        page.keyboard.press('Enter')
        expect(page.locator('#content h1')).to_have_text('Account settings')
        page.locator('.account-support a[href="#help"]').click()
        expect(page.locator('#content h1')).to_have_text('Workspace guide')
        if page.viewport_size['width'] <= 900: page.locator('#workspace-menu').click()
        page.locator('[data-nav=settings]').click()
        page.locator('.account-support a[href="#company"]').click()
        expect(page.locator('#company-form')).to_be_visible()
        if page.viewport_size['width'] <= 900: page.locator('#workspace-menu').click()
        page.locator('[data-nav=settings]').click()
        page.locator('#content a[href="/app/password/"]').click()
        page.wait_for_url(self.live_server_url + '/app/password/')

    def test_six_menus_share_shell_and_keep_content_during_loading(self):
        page = self.login(self.case.customer.email)
        expect(page.locator('#content')).not_to_have_attribute('aria-busy', 'true')
        page.locator('#language-toggle').click()
        expect(page.locator('#content')).not_to_have_attribute('aria-busy', 'true')
        page.emulate_media(reduced_motion='reduce')
        page.evaluate('window.originalNav = document.querySelector("#navigation a")')
        routes = ['overview', 'inquiries', 'orders', 'company', 'files', 'settings']
        output = Path(__file__).resolve().parents[2] / 'test-results'
        output.mkdir(exist_ok=True)
        loading_checks = []

        def inspect_pending(request):
            loading_checks.append(page.evaluate('''() => ({
                title: !!document.querySelector('#content h1'),
                inert: document.querySelector('#content').inert,
                sameNav: originalNav === document.querySelector('#navigation a')
            })'''))
            request.continue_()

        page.route('**/app/api/orders/**', inspect_pending)
        for width in [1920, 1440, 1024, 390]:
            page.set_viewport_size({'width': width, 'height': 1000})
            geometry = []
            for route in routes:
                if width <= 900: page.locator('#workspace-menu').click()
                page.locator(f'#navigation [data-nav="{route}"]').click()
                expect(page.locator('#content')).not_to_have_attribute('aria-busy', 'true')
                expect(page.locator(f'[data-nav="{route}"]')).to_have_attribute('aria-current', 'page')
                expect(page.locator('#topbar-title')).to_have_text(page.locator(f'[data-nav="{route}"] > span').nth(1).inner_text())
                expect(page.locator('[data-nav="overview"] .dashboard-nav-count')).to_have_count(1)
                geometry.append(page.evaluate('''() => {
                    const box = selector => {
                        const b = document.querySelector(selector).getBoundingClientRect();
                        return [b.x, b.width, b.height];
                    };
                    const title = document.querySelector('#content h1').getBoundingClientRect();
                    return {sidebar: box('.sidebar'), topbar: box('.topbar'),
                        titleX: title.x, titleY: title.y,
                        content: box('#content').slice(0,2)};
                }'''))
                self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                if width == 1920:
                    page.screenshot(path=str(output / f'unified-{route}.png'))
            for item in geometry[1:]:
                for selector in ['sidebar', 'topbar', 'content']:
                    for actual, expected in zip(item[selector], geometry[0][selector]):
                        self.assertAlmostEqual(actual, expected, delta=1, msg=f'{width}: {selector}')
                self.assertAlmostEqual(item['titleX'], geometry[0]['titleX'], delta=1)
                if width >= 1440:
                    self.assertAlmostEqual(item['titleY'], geometry[0]['titleY'], delta=1)
        self.assertTrue(loading_checks)
        self.assertTrue(all(item['title'] and item['inert'] and item['sameNav'] for item in loading_checks))

        page.evaluate('location.hash="tasks"; setTimeout(()=>location.hash="files",0)')
        expect(page.locator('#topbar-title')).to_have_text('文件中心')
        expect(page.locator('#content')).not_to_have_attribute('aria-busy', 'true')
        expect(page.locator('#content h1')).to_have_text('文件中心')
        self.assertFalse(page.locator('#content').evaluate('el=>el.inert'))
        page.set_viewport_size({'width':1920,'height':1000})
        page.locator('#workspace-help').click()
        expect(page.locator('#content h1')).to_have_text('使用说明')
        expect(page.locator('#topbar-title')).to_have_text('使用说明')
        expect(page.locator('#content a[href="#notifications"]')).to_be_visible()
        if page.viewport_size['width'] <= 900: page.locator('#workspace-menu').click()
        page.locator('[data-nav=settings]').click()
        expect(page.locator('#content')).to_contain_text(self.case.customer.email)
        expect(page.locator('#content a[href="/app/password/"]')).to_be_visible()
        page.locator('#settings-language').click()
        expect(page.locator('#content h1')).to_have_text('Account settings')
        page.locator('#notification-link').click()
        expect(page.locator('#topbar-title')).to_have_text('Notifications')
