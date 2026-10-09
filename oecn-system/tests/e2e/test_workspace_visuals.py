from pathlib import Path
from django.test import LiveServerTestCase, override_settings
from django.conf import settings
from playwright.sync_api import expect
from tests.e2e import test_buyer_flow as buyer_flow


@override_settings(MIDDLEWARE=[m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware'])
class WorkspaceVisualTests(LiveServerTestCase):
    host = '127.0.0.1'
    port = 0
    setUp = buyer_flow.BuyerJourneyTests.setUp
    tearDown = buyer_flow.BuyerJourneyTests.tearDown
    login = buyer_flow.BuyerJourneyTests.login
    route = buyer_flow.BuyerJourneyTests.route

    def test_demo_palette_svg_icons_keyboard_and_five_widths(self):
        page = self.login(self.case.customer.email)
        page.locator('#language-toggle').click()
        expect(page.locator('html')).to_have_attribute('lang', 'zh-CN')
        expect(page.locator('#content')).not_to_have_attribute('aria-busy', 'true')
        expect(page.locator('#navigation a')).to_have_count(6)
        expect(page.locator('#navigation a svg.ui-icon')).to_have_count(6)
        expect(page.locator('.dashboard-metric .dashboard-icon .ui-icon')).to_have_count(4)
        expect(page.locator('#notification-label .ui-icon')).to_have_count(1)
        brand = page.locator('.brand')
        expect(brand.locator('img')).to_have_attribute('src', '/static/assets/dhe-brand-seal-sidebar.png')
        page.wait_for_function('document.querySelector(".brand-mark").naturalWidth > 0')
        self.assertGreaterEqual(int(brand.locator('strong').evaluate('(el)=>getComputedStyle(el).fontWeight')), 600)
        expect(brand.locator('small')).to_have_text('采购工作台')
        expect(page.locator('[data-nav=orders]')).to_have_text('我的订单与合同')
        expect(page.locator('[data-nav=settings]')).to_have_text('账户设置')
        expect(page.locator('#workspace-help')).to_have_text('使用说明')
        paths = page.locator('#navigation svg').evaluate_all('(els)=>els.map(el=>el.innerHTML)')
        self.assertEqual(len(set(paths)), 6)
        for svg in page.locator('#navigation svg').all():
            expect(svg).to_have_attribute('aria-hidden', 'true')
            expect(svg).to_have_attribute('stroke-width', '1.7')
        self.assertEqual(page.evaluate('getComputedStyle(document.body).backgroundColor'), 'rgb(243, 244, 241)')
        self.assertEqual(page.locator('#navigation .active').evaluate('(el)=>getComputedStyle(el).backgroundColor'), 'rgb(243, 232, 223)')
        expect(page.locator('#navigation .active')).to_have_attribute('aria-current','page')
        page.locator('#navigation a').first.focus()
        page.keyboard.press('Tab')
        self.assertTrue(page.locator('#navigation a').nth(1).evaluate('(el)=>el===document.activeElement'))
        self.assertNotEqual(page.locator('#navigation a').nth(1).evaluate('(el)=>getComputedStyle(el).outlineStyle'), 'none')
        page.locator('#content h1').click()
        output = Path(__file__).resolve().parents[2] / 'test-results'
        output.mkdir(exist_ok=True)
        page.screenshot(path=str(output / 'workspace-overview-current.png'), full_page=True)
        for width in [360,390,768,1440,1920]:
            page.set_viewport_size({'width':width,'height':900})
            self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth'), width)
            if width <= 900: page.locator('#workspace-menu').click()
            self.assertTrue(page.locator('#navigation .nav-mark').first.is_visible(), width)
            if width <= 900: page.locator('.workspace-nav-backdrop').click()
            self.assertTrue(brand.evaluate('(el)=>el.scrollWidth <= el.clientWidth'), width)
            self.assertTrue(brand.evaluate('(el)=>el.getBoundingClientRect().right <= el.closest("aside").getBoundingClientRect().right'), width)
        page.set_viewport_size({'width':390,'height':844})
        page.screenshot(path=str(output / 'workspace-overview-mobile-current.png'), full_page=True)
        page.emulate_media(reduced_motion='reduce')
        self.assertEqual(page.locator('#navigation a').first.evaluate('(el)=>getComputedStyle(el).transitionDuration'), '0s')
        page.set_viewport_size({'width':1440,'height':1000})
        self.route(page,'company','#company-form')
        # Every explicit label targets exactly one input, including six file inputs.
        self.assertEqual(page.locator('label[for]').evaluate_all('(els)=>els.filter(el=>document.querySelectorAll(`[id="${el.htmlFor}"]`).length!==1).length'),0)
        page.screenshot(path=str(output / 'workspace-company-current.png'), full_page=True)

    def test_admin_overview_uses_same_system_and_remains_reachable_on_short_screens(self):
        page = self.login(self.case.admin.email)
        expect(page.locator('#navigation a')).to_have_count(11)
        expect(page.locator('#organization-name')).to_have_text('OECN 管理中心')
        expect(page.locator('#role-label')).to_have_text('管理后台')
        expect(page.locator('.stat')).to_have_count(4)
        expect(page.locator('.command-list a')).to_have_count(3)
        expect(page.locator('.control-links a')).to_have_count(3)
        output = Path(__file__).resolve().parents[2] / 'test-results'
        output.mkdir(exist_ok=True)
        page.screenshot(path=str(output / 'workspace-admin-overview.png'), full_page=True)
        page.emulate_media(reduced_motion='reduce')
        for width in [360,390,768,1024,1440,1920]:
            page.set_viewport_size({'width':width,'height':1000})
            self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth'),width)
            expect(page.locator('.business-status a')).to_have_count(4)
        page.set_viewport_size({'width':1920,'height':1080})
        page.locator('.business-status').scroll_into_view_if_needed()
        page.screenshot(path=str(output / 'v3-overview-status-desktop.png'))
        page.set_viewport_size({'width':390,'height':844})
        page.locator('.business-status').scroll_into_view_if_needed()
        page.screenshot(path=str(output / 'v3-overview-status-mobile.png'))
        page.locator('.business-status a').nth(1).click()
        expect(page.locator('[data-inquiry-filter=awaiting_quote]')).to_have_attribute('aria-pressed','true')
        self.route(page,'overview','.business-status')
        page.locator('.business-status a').nth(3).click()
        expect(page.locator('[data-order-filter=pending_sales_review]')).to_have_attribute('aria-pressed','true')
        self.route(page,'overview','.business-status')
        page.set_viewport_size({'width': 1024, 'height': 600})
        self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth'))
        page.locator('.nav-settings > summary').click()
        last = page.locator('#navigation a').last
        last.scroll_into_view_if_needed()
        expect(last).to_be_visible()
        self.assertGreater(page.locator('#navigation').evaluate('(el)=>el.scrollTop'), 0)
        page.screenshot(path=str(output / 'workspace-admin-short.png'), full_page=False)
