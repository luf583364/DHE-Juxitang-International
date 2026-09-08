from playwright.sync_api import expect
from tests.e2e.test_materials import HomeBrowserCase


class ResponsiveHomeTests(HomeBrowserCase):
    def test_bilingual_widths_mobile_menu_and_material_taps(self):
        self.page.goto(self.live_server_url + '/', wait_until='networkidle')
        expect(self.page.locator('.grade-row')).to_have_count(5)
        for language in ['en', 'zh-CN']:
            if language == 'zh-CN':
                self.page.locator('#language-toggle').click()
            for width in [360, 390, 768, 1440, 1920]:
                self.page.set_viewport_size({'width': width, 'height': 900})
                self.assertFalse(self.page.evaluate('document.documentElement.scrollWidth > innerWidth'), (language, width))
        self.page.set_viewport_size({'width': 390, 'height': 844})
        self.page.locator('#sales-menu').click()
        expect(self.page.locator('#sales-menu')).to_have_attribute('aria-expanded', 'true')
        self.page.keyboard.press('Escape')
        expect(self.page.locator('#sales-menu')).to_have_attribute('aria-expanded', 'false')
        self.page.emulate_media(reduced_motion='reduce')
        self.page.screenshot(path=str(self.output / 'home-mobile-zh.png'), full_page=True)
        phone = self.browser.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        mobile = phone.new_page()
        mobile.on('pageerror', lambda error: self.errors.append(str(error)))
        mobile.goto(self.live_server_url + '/', wait_until='networkidle')
        pile = mobile.locator('#pellet-pile')
        pile.scroll_into_view_if_needed()
        rect = pile.bounding_box()
        mobile.touchscreen.tap(rect['x'] + rect['width'] / 2, rect['y'] + rect['height'] * .46)
        expect(pile).to_have_attribute('data-state', 'moving')
        mobile.locator('[data-specimen-tab=cf]').click()
        surface = mobile.locator('#carbon-fiber')
        rect = surface.bounding_box()
        mobile.touchscreen.tap(rect['x'] + rect['width'] / 2, rect['y'] + rect['height'] * .4)
        expect(surface).to_have_attribute('data-mode', 'detail')
        mobile.locator('#carbon-reset').click()
        expect(surface).to_have_attribute('data-mode', 'overview')
        mobile.screenshot(path=str(self.output / 'home-cf-mobile.png'))
        phone.close()
