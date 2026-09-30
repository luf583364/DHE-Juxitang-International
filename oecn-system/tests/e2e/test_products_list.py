from pathlib import Path
from django.conf import settings
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import expect
from tests.e2e import test_buyer_flow as buyer_flow
from tests.e2e.test_admin_pages import db_call
from trading.models import Product


@override_settings(MIDDLEWARE=[m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware'])
class ProductsListTests(LiveServerTestCase):
    host = '127.0.0.1'
    port = 0
    setUp = buyer_flow.BuyerJourneyTests.setUp
    tearDown = buyer_flow.BuyerJourneyTests.tearDown
    login = buyer_flow.BuyerJourneyTests.login
    route = buyer_flow.BuyerJourneyTests.route

    def test_alignment_pagination_and_actions(self):
        page=self.login(self.case.admin.email)
        page.set_viewport_size({'width':1920,'height':1000})
        self.route(page,'admin-products','.products-panel')
        for index in range(9):
            heading=page.locator('.products-panel th').nth(index)
            cell=page.locator('.products-panel tbody tr').first.locator('td').nth(index)
            h,c=heading.bounding_box(),cell.bounding_box()
            self.assertAlmostEqual(h['x']+h['width']/2,c['x']+c['width']/2,delta=1)
            self.assertEqual(heading.evaluate('(e)=>getComputedStyle(e).textAlign'),'center')
            self.assertGreaterEqual(heading.evaluate('(e)=>parseFloat(getComputedStyle(e).fontSize)'),14)
        expect(page.locator('[data-product-page="-1"]')).to_be_disabled()
        expect(page.locator('[data-product-page="1"]')).to_be_disabled()
        output=Path(__file__).resolve().parents[2]/'test-results'
        output.mkdir(exist_ok=True)
        page.screenshot(path=str(output/'products-list-updated.png'))
        db_call(lambda:Product.objects.bulk_create([
            Product(model=f'INTERNAL TEST {i:02d}',family='pp',name_zh=f'测试产品 {i}',name_en=f'Test product {i}') for i in range(18)
        ]))
        self.route(page,'admin-products','.products-panel')
        rows=page.locator('.products-panel tbody tr')
        expect(rows).to_have_count(10)
        first=set(rows.evaluate_all('(rows)=>rows.map(r=>r.dataset.product)'))
        page.locator('[data-product-page="1"]').click()
        expect(rows).to_have_count(10)
        second=set(rows.evaluate_all('(rows)=>rows.map(r=>r.dataset.product)'))
        self.assertFalse(first & second)
        product_id=rows.first.get_attribute('data-product')
        rows.first.locator('[data-toggle-product]').click()
        expect(page.locator('.products-page-number')).to_have_text('第 2 / 3 页')
        expect(page.locator(f'tr[data-product="{product_id}"] .badge')).to_have_text('已下架')
        self.assertFalse(db_call(lambda:Product.objects.get(pk=product_id).is_active))
        page.locator('[data-product-page="1"]').click()
        expect(rows).to_have_count(3)
        third=set(rows.evaluate_all('(rows)=>rows.map(r=>r.dataset.product)'))
        self.assertEqual(len(first | second | third),23)
        expect(page.locator('[data-product-page="1"]')).to_be_disabled()
        expect(page.locator('.products-list-footer [role=status]')).to_have_text('显示 21–23，共 23 个产品')
        page.locator('[data-product-page="-1"]').click()
        expect(rows).to_have_count(10)
        for width in [1440,768,390]:
            page.set_viewport_size({'width':width,'height':1000})
            self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        page.set_viewport_size({'width':1440,'height':1000})
        rows.first.locator('a').first.click()
        expect(page.locator('#product-form')).to_be_visible()

    def test_empty_product_pagination(self):
        page=self.login(self.case.admin.email)
        page.route('**/app/api/products/',lambda route:route.fulfill(json={'products':[]}))
        self.route(page,'admin-products','.products-panel')
        expect(page.locator('.products-panel .empty')).to_be_visible()
        expect(page.locator('[data-product-page="-1"]')).to_be_disabled()
        expect(page.locator('[data-product-page="1"]')).to_be_disabled()
        expect(page.locator('.products-list-footer [role=status]')).to_have_text('显示 0，共 0 个产品')

    def test_product_dropdowns_mouse_keyboard_and_form_values(self):
        page=self.login(self.case.admin.email)
        page.set_viewport_size({'width':1920,'height':1100})
        self.route(page,'admin-product-new','#product-form')
        for name,value in [('family','cf'),('unit','t'),('is_active','false')]:
            select=page.locator(f'#product-form select[name="{name}"]')
            select.click()
            self.assertTrue(select.evaluate('(e)=>e.matches(":open")'))
            self.assertEqual(select.evaluate('(e)=>getComputedStyle(e,"::picker(select)").borderRadius'),'12px')
            self.assertEqual(select.evaluate('(e)=>getComputedStyle(e).borderRadius'),'10px')
            if name=='is_active':
                output=Path(__file__).resolve().parents[2]/'test-results'
                output.mkdir(exist_ok=True)
                page.screenshot(path=str(output/'product-dropdown-updated.png'))
            page.keyboard.press('End')
            page.keyboard.press('Enter')
            expect(select).to_have_value(value)
        self.assertEqual(page.locator('#product-form').evaluate('(e)=>{const data=new FormData(e);return [data.get("family"),data.get("unit"),data.get("is_active")]}'),['cf','t','false'])
        page.set_viewport_size({'width':390,'height':1000})
        select=page.locator('#product-form select[name=family]')
        select.click()
        self.assertTrue(select.evaluate('(e)=>e.matches(":open")'))
        self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        page.keyboard.press('Escape')


    def test_move_buttons_persist_order_and_cross_page_boundaries(self):
        page=self.login(self.case.admin.email)
        self.route(page,'admin-products','.products-panel')
        rows=page.locator('.products-panel tbody tr')
        expect(rows).to_have_count(5)
        expect(rows.first.locator('[data-direction=up]')).to_be_disabled()
        expect(rows.last.locator('[data-direction=down]')).to_be_disabled()
        first_id=rows.nth(0).get_attribute('data-product')
        second_id=rows.nth(1).get_attribute('data-product')
        panel=page.locator('.products-panel').element_handle()
        top_before=page.locator('main').bounding_box()['y']
        rows.first.locator('[data-direction=down]').click()
        expect(rows.first).to_have_attribute('data-product', second_id)
        expect(rows.nth(1)).to_have_attribute('data-product', first_id)
        self.assertTrue(page.locator('.products-panel').evaluate('(el,previous)=>el===previous',panel))
        self.assertAlmostEqual(page.locator('main').bounding_box()['y'],top_before,delta=1)
        expect(page.locator('#global-message')).to_be_hidden()
        expect(page.locator('.products-move-announcement')).to_contain_text('排序已保存')
        expect(rows.nth(1).locator('[data-direction=up]')).to_be_enabled()
        public=page.request.get(self.live_server_url+'/app/api/products/').json()['products']
        self.assertEqual([str(item['id']) for item in public[:2]], [second_id,first_id])
        site=page.context.new_page()
        site.goto(self.live_server_url+'/')
        expect(site.locator('.grade-row').first).to_have_attribute('data-code', public[0]['model'])
        site.close()
        self.route(page,'admin-products','.products-panel')
        expect(rows.first).to_have_attribute('data-product', second_id)

        db_call(lambda:Product.objects.bulk_create([
            Product(model=f'MOVE TEST {i:02d}',family='pp',name_zh='测试排序',name_en='Order test')
            for i in range(7)
        ]))
        self.route(page,'admin-products','.products-panel')
        page.locator('[data-product-page="1"]').click()
        crossing_id=rows.first.get_attribute('data-product')
        rows.first.locator('[data-direction=up]').click()
        expect(page.locator('.products-page-number')).to_have_text('第 1 / 2 页')
        expect(rows.last).to_have_attribute('data-product', crossing_id)
        page.set_viewport_size({'width':390,'height':1000})
        self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
