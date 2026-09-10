from pathlib import Path
from django.conf import settings
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import expect
from tests.e2e import test_buyer_flow as buyer_flow
from tests.e2e.test_admin_pages import db_call
from accounts.models import Company


@override_settings(MIDDLEWARE=[m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware'])
class CompanyDirectoryTests(LiveServerTestCase):
    host = '127.0.0.1'
    port = 0
    setUp = buyer_flow.BuyerJourneyTests.setUp
    tearDown = buyer_flow.BuyerJourneyTests.tearDown
    login = buyer_flow.BuyerJourneyTests.login
    route = buyer_flow.BuyerJourneyTests.route

    def test_directory_search_filters_navigation_and_creation(self):
        page = self.login(self.case.admin.email)
        page.set_viewport_size({'width':1920, 'height':1000})
        self.route(page, 'company', '.company-directory')
        expect(page.locator('[data-count=all]')).to_have_text('02')
        expect(page.locator('[data-count=incomplete]')).to_have_text('02')
        search = page.locator('.directory-search input')
        search.fill('company a')
        expect(page.locator('.directory-company-name')).to_have_count(1)
        expect(page.locator('.directory-company-name')).to_have_text(self.case.company.name)
        search.fill('No such company')
        expect(page.locator('.directory-empty')).to_be_visible()
        search.fill('')
        page.locator('[data-company-filter=pending]').click()
        expect(page.locator('.directory-empty')).to_be_visible()
        page.locator('[data-company-filter=incomplete]').click()
        expect(page.locator('.directory-company-name')).to_have_count(2)
        page.locator('[data-company-filter=all]').click()
        output = Path(__file__).resolve().parents[2] / 'test-results'
        output.mkdir(exist_ok=True)
        listing=page.locator('.directory-list').bounding_box()
        creation=page.locator('.directory-create').bounding_box()
        self.assertAlmostEqual(listing['y'],creation['y'],delta=1)
        self.assertAlmostEqual(listing['height'],creation['height'],delta=1)
        page.screenshot(path=str(output / 'company-directory-desktop.png'))
        for width in [1440, 1024, 768, 390]:
            page.set_viewport_size({'width':width, 'height':1000})
            self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        page.screenshot(path=str(output / 'company-directory-mobile.png'), full_page=True)
        page.set_viewport_size({'width':1440, 'height':1000})
        page.locator('.directory-view').first.click()
        expect(page.locator('#company-form')).to_be_visible()
        self.route(page, 'company', '.company-directory')
        page.locator('#create-company [name=name]').fill('INTERNAL TEST New Company')
        page.locator('#create-company button').click()
        expect(page.locator('#company-form [name=name]')).to_have_value('INTERNAL TEST New Company')
        self.route(page, 'company', '.company-directory')
        expect(page.locator('[data-count=all]')).to_have_text('03')
        expect(page.locator('.directory-company-name')).to_have_count(3)

    def test_ten_companies_per_page_and_filter_reset(self):
        db_call(lambda: Company.objects.bulk_create([
            Company(name=f'Pagination Company {index:02d}') for index in range(21)
        ]))
        page=self.login(self.case.admin.email)
        page.set_viewport_size({'width':1920,'height':1000})
        self.route(page,'company','.company-directory')
        rows=page.locator('.directory-company-name')
        previous=page.locator('[data-page-step="-1"]')
        next_page=page.locator('[data-page-step="1"]')
        expect(rows).to_have_count(10)
        expect(previous).to_be_disabled()
        first=set(rows.all_text_contents())
        next_page.click()
        expect(rows).to_have_count(10)
        second=set(rows.all_text_contents())
        self.assertFalse(first & second)
        next_page.click()
        expect(rows).to_have_count(3)
        third=set(rows.all_text_contents())
        self.assertEqual(len(first | second | third),23)
        expect(next_page).to_be_disabled()
        expect(page.locator('.directory-result-count')).to_have_text('显示 21–23，共 23 家企业')
        for width in [1920,1440]:
            page.set_viewport_size({'width':width,'height':1000})
            self.assertAlmostEqual(page.locator('.directory-list').bounding_box()['height'],page.locator('.directory-create').bounding_box()['height'],delta=1)
        previous.click()
        expect(rows).to_have_count(10)
        page.locator('.directory-search input').fill('Company A')
        expect(rows).to_have_count(1)
        expect(previous).to_be_disabled()
        expect(next_page).to_be_disabled()
        page.locator('.directory-search input').fill('')
        next_page.click()
        page.locator('[data-company-filter=pending]').click()
        expect(page.locator('.directory-empty')).to_be_visible()
        expect(page.locator('.directory-result-count')).to_have_text('显示 0，共 0 家企业')
        expect(previous).to_be_disabled()
        expect(next_page).to_be_disabled()
        page.locator('[data-company-filter=all]').click()
        expect(rows).to_have_count(10)
        expect(previous).to_be_disabled()
