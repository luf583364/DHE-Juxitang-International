import json
from pathlib import Path
from django.conf import settings
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import expect
from tests.e2e import test_buyer_flow as buyer_flow
from tests.e2e.test_admin_pages import db_call
from events.models import AuditEvent


@override_settings(MIDDLEWARE=[m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware'])
class AuditRecordTests(LiveServerTestCase):
    host='127.0.0.1'
    port=0
    setUp=buyer_flow.BuyerJourneyTests.setUp
    tearDown=buyer_flow.BuyerJourneyTests.tearDown
    login=buyer_flow.BuyerJourneyTests.login
    route=buyer_flow.BuyerJourneyTests.route

    def test_disclosure_keyboard_and_readable_details(self):
        detail={'role':'admin','source':'local_trial_setup'}
        db_call(lambda:AuditEvent.objects.create(actor=self.case.admin,action='account.created',target='user:1',detail=detail))
        page=self.login(self.case.admin.email)
        page.set_viewport_size({'width':1920,'height':1000})
        self.route(page,'admin-audit','.audit-record')
        record=page.locator('.audit-record').first
        summary=record.locator('summary')
        row=page.locator('.audit-panel tbody tr').first
        before=row.locator('td').first.bounding_box()
        expect(record).not_to_have_attribute('open','')
        summary.click()
        expect(record).to_have_attribute('open','')
        expect(record.locator('.audit-label-open')).to_be_visible()
        self.assertEqual(json.loads(record.locator('pre').text_content()),detail)
        self.assertAlmostEqual(before['y'],row.locator('td').first.bounding_box()['y'],delta=1)
        self.assertEqual(record.locator('.audit-record-content').evaluate('(e)=>getComputedStyle(e).borderRadius'),'10px')
        output=Path(__file__).resolve().parents[2]/'test-results'
        output.mkdir(exist_ok=True)
        page.screenshot(path=str(output/'audit-record-updated.png'))
        summary.focus()
        page.keyboard.press('Enter')
        expect(record).not_to_have_attribute('open','')
        page.keyboard.press('Space')
        expect(record).to_have_attribute('open','')
        for width in [1440,768,390]:
            page.set_viewport_size({'width':width,'height':1000})
            self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
