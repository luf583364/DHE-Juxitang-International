from pathlib import Path
from django.conf import settings
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import expect
from tests.e2e import test_buyer_flow as buyer_flow


@override_settings(MIDDLEWARE=[m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware'])
class AccountsLayoutTests(LiveServerTestCase):
    host = '127.0.0.1'
    port = 0
    setUp = buyer_flow.BuyerJourneyTests.setUp
    tearDown = buyer_flow.BuyerJourneyTests.tearDown
    login = buyer_flow.BuyerJourneyTests.login
    route = buyer_flow.BuyerJourneyTests.route

    def test_columns_and_native_company_picker(self):
        page = self.login(self.case.admin.email)
        page.set_viewport_size({'width':1920, 'height':1000})
        self.route(page, 'admin-users', '.accounts-panel')
        panel = page.locator('.accounts-panel')
        row = panel.locator(f'tr[data-user="{self.case.customer.pk}"]')
        for index in range(5):
            heading = panel.locator('th').nth(index)
            cell = row.locator('td').nth(index)
            h, c = heading.bounding_box(), cell.bounding_box()
            self.assertAlmostEqual(h['x'] + h['width']/2, c['x'] + c['width']/2, delta=1)
            self.assertEqual(heading.evaluate('(e) => getComputedStyle(e).textAlign'), 'center')
            self.assertGreaterEqual(float(heading.evaluate('(e) => parseFloat(getComputedStyle(e).fontSize)')), 14)
        select = row.locator('select')
        original = str(self.case.company.pk)
        expect(select).to_have_value(original)
        select.click()
        self.assertTrue(select.evaluate('(e) => e.matches(":open")'))
        self.assertEqual(select.evaluate('(e) => getComputedStyle(e, "::picker(select)").borderRadius'), '12px')
        output = Path(__file__).resolve().parents[2] / 'test-results'
        output.mkdir(exist_ok=True)
        page.screenshot(path=str(output / 'accounts-picker-updated.png'))
        page.keyboard.press('Escape')
        select.focus()
        page.keyboard.press('Space')
        page.keyboard.press('End')
        page.keyboard.press('Enter')
        expect(select).to_have_value(str(self.case.other_company.pk))
        self.assertEqual(row.locator('form').evaluate('(e) => new FormData(e).get("company_id")'), str(self.case.other_company.pk))
        select.select_option(original)
        for width in [1440, 768, 390]:
            page.set_viewport_size({'width':width, 'height':1000})
            self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        page.screenshot(path=str(output / 'accounts-table-mobile.png'))
        page.set_viewport_size({'width':1920,'height':1000})
        role=page.locator('#invite-form [name=role]')
        company=page.locator('#invite-form [name=company_id]')
        for control in [role,company]:
            control.click()
            self.assertTrue(control.evaluate('(e)=>e.matches(":open")'))
            self.assertEqual(control.evaluate('(e)=>getComputedStyle(e,"::picker(select)").borderRadius'),'12px')
            page.keyboard.press('Escape')
        role.select_option('sales')
        expect(company).to_be_disabled()
        self.assertFalse(company.evaluate('(e)=>e.required'))
        role.select_option('admin')
        expect(company).to_be_disabled()
        role.select_option('customer')
        expect(company).to_be_enabled()
        self.assertTrue(company.evaluate('(e)=>e.required'))
        company.click()
        page.screenshot(path=str(output / 'invitation-dropdown-updated.png'))
        page.keyboard.press('End')
        page.keyboard.press('Enter')
        expect(company).to_have_value(str(self.case.other_company.pk))
