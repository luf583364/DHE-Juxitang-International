"""Current approved PP/CF interactions against the real local catalog API."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from django.db import connections
from django.core.management import call_command
from django.test import LiveServerTestCase
from playwright.sync_api import sync_playwright, expect
from trading.models import Product


class HomeBrowserCase(LiveServerTestCase):
    host = '127.0.0.1'
    port = 8877

    def setUp(self):
        call_command('seed_products', verbosity=0)
        self.product = Product.objects.get(model='PPH Y40')
        self.product.description_en = 'Description maintained by the administrator.'
        self.product.description_zh = '管理员维护的产品介绍。'
        self.product.save()
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(channel='chrome', headless=True)
        self.page = self.browser.new_page(viewport={'width': 1440, 'height': 1000})
        self.errors = []
        self.page.on('pageerror', lambda error: self.errors.append(str(error)))
        self.output = Path(__file__).resolve().parents[2] / 'test-results'
        self.output.mkdir(exist_ok=True)

    def tearDown(self):
        self.browser.close()
        self.playwright.stop()
        self.assertEqual(self.errors, [])


class MaterialsBrowserTests(HomeBrowserCase):
    def test_real_catalog_selection_languages_and_error_retry(self):
        product = self.product
        self.page.goto(self.live_server_url + '/')
        expect(self.page.locator('.grade-row')).to_have_count(5)
        expect(self.page.locator('#grade-description')).to_have_text(product.description_en)
        expect(self.page.locator('#grade-preview-quote')).to_have_attribute('data-business-target', f'/app/?product={product.pk}#inquiry-new')
        expect(self.page.locator('#grade-preview-quote')).to_have_attribute('href', f'/app/login/?next=%2Fapp%2F%3Fproduct%3D{product.pk}%23inquiry-new')
        self.page.locator('#language-toggle').click()
        expect(self.page.locator('#grade-description')).to_have_text(product.description_zh)
        self.page.locator('[data-grade-filter=cf]').click()
        expect(self.page.locator('.grade-row')).to_have_count(2)
        self.page.locator('#grade-search').fill('1000')
        expect(self.page.locator('.grade-row')).to_have_count(1)
        expect(self.page.locator('#grade-preview-model')).to_have_text('OEGQ1000')
        self.assertEqual(self.page.locator('form:not(#support-form), .rfq-drawer').count(), 0)
        self.page.route('**/app/api/products/', lambda route: route.fulfill(status=503, body='Unavailable'))
        self.page.reload()
        expect(self.page.locator('#catalog-status')).to_have_text('产品目录暂时不可用，请重试。')
        expect(self.page.locator('.grade-row')).to_have_count(0)
        self.page.unroute('**/app/api/products/')
        self.page.locator('#catalog-retry').click()
        expect(self.page.locator('.grade-row')).to_have_count(5)
        def unlist():
            try:
                Product.objects.update(is_active=False)
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=1) as executor:
            executor.submit(unlist).result()
        self.page.reload()
        expect(self.page.locator('#catalog-status')).to_have_text('目前暂无上架产品。')
        expect(self.page.locator('.grade-row')).to_have_count(0)

    def test_preserved_pp_cf_pointer_keyboard_reduced_motion_and_assets(self):
        self.page.goto(self.live_server_url + '/', wait_until='networkidle')
        pile = self.page.locator('#pellet-pile')
        expect(pile).to_be_visible()
        self.assertGreater(int(pile.get_attribute('data-grains')), 200)
        original = pile.evaluate('(el) => el.toDataURL()')
        self.page.screenshot(path=str(self.output / 'home-pp-desktop.png'))
        pile.focus()
        self.page.keyboard.press('ArrowRight')
        expect(pile).to_have_attribute('data-state', 'moving')
        self.page.keyboard.press('r')
        expect(pile).to_have_attribute('data-state', 'resting')
        self.assertEqual(pile.evaluate('(el) => el.toDataURL()'), original)
        self.page.locator('[data-specimen-tab=cf]').click()
        cf = self.page.locator('#carbon-fiber')
        photo = self.page.locator('#specimen-image')
        expect(pile).to_be_hidden()
        expect(cf).to_be_visible()
        expect(photo).to_have_attribute('src', '/static/catalog/assets/carbon-fiber-hero-detail-v7.png')
        photo.evaluate('(el) => el.decode()')
        rect = cf.bounding_box()
        self.page.mouse.move(rect['x'] + rect['width'] * .6, rect['y'] + rect['height'] * .4)
        expect(self.page.locator('.carbon-loupe')).to_be_visible()
        expect(self.page.locator('.carbon-loupe')).to_have_attribute('data-magnification', '3')
        self.assertGreaterEqual(self.page.locator('.carbon-loupe').bounding_box()['width'], 210)
        self.page.screenshot(path=str(self.output / 'home-cf-desktop.png'))
        crop=self.page.locator('.carbon-loupe canvas').evaluate('(el)=>el.toDataURL()')
        self.page.mouse.move(rect['x'] + rect['width'] * .4, rect['y'] + rect['height'] * .6)
        self.assertNotEqual(crop,self.page.locator('.carbon-loupe canvas').evaluate('(el)=>el.toDataURL()'))
        self.page.mouse.move(10,10)
        expect(self.page.locator('.carbon-loupe')).not_to_be_visible()
        cf.focus()
        self.page.keyboard.press('Space')
        expect(cf).to_have_attribute('data-mode', 'detail')
        self.page.keyboard.press('Escape')
        expect(cf).to_have_attribute('data-mode', 'overview')
        self.page.emulate_media(reduced_motion='reduce')
        self.page.locator('[data-specimen-tab=pp]').click()
        expect(pile).to_be_hidden()
        self.assertTrue(photo.evaluate('(el) => el.complete && el.naturalWidth > 0 && getComputedStyle(el).opacity === "1"'))
        assets = ['polypropylene-natural-pellets-v1.png', 'carbon-fiber-tow-v1.png', 'carbon-fiber-hero-detail-v7.png']
        for asset in assets:
            self.assertEqual(self.page.request.get(self.live_server_url + '/static/catalog/assets/' + asset).status, 200)

    def test_carbon_loupe_on_dense_display(self):
        context=self.browser.new_context(viewport={'width':1920,'height':1100},device_scale_factor=2)
        page=context.new_page()
        page.on('pageerror',lambda error:self.errors.append(str(error)))
        page.goto(self.live_server_url+'/',wait_until='networkidle')
        page.locator('[data-specimen-tab=cf]').click()
        page.locator('#specimen-image').evaluate('(el)=>el.decode()')
        rect=page.locator('#carbon-fiber').bounding_box()
        page.mouse.move(rect['x']+rect['width']*.55,rect['y']+rect['height']*.40)
        expect(page.locator('.carbon-loupe')).to_be_visible()
        expect(page.locator('.carbon-loupe')).to_have_attribute('data-magnification','3')
        page.screenshot(path=str(self.output/'home-cf-retina.png'))
        context.close()
