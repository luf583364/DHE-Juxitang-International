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

    def test_readable_summary_without_disclosure(self):
        detail={'contract_id':2,'contract_version':1}
        db_call(lambda:AuditEvent.objects.create(actor=self.case.admin,action='account.enabled',target='account:1'))
        db_call(lambda:AuditEvent.objects.create(actor=self.case.admin,action='order.executing',target='order:3',version=4,detail=detail))
        page=self.login(self.case.admin.email)
        page.set_viewport_size({'width':1920,'height':1000})
        self.route(page,'admin-audit','.audit-panel tbody tr')
        row=page.locator('.audit-panel tbody tr').first
        expect(row.locator('.audit-action-name')).to_have_text('订单进入执行')
        expect(row.locator('.audit-object-name')).to_have_text('订单 #3 · v4')
        expect(row.locator('.audit-summary')).to_have_text('关联合同 #2 · v1')
        empty_row=page.locator('.audit-panel tbody tr').filter(has_text='account.enabled').first
        expect(empty_row.locator('.audit-summary-empty')).to_have_text('—')
        self.assertEqual(page.locator('.audit-record-toggle,.audit-record,.audit-raw').count(),0)
        events=page.request.get(self.live_server_url+'/app/api/audit/').json()['items']
        self.assertEqual(events[0]['detail'],detail)
        output=Path(__file__).resolve().parents[2]/'test-results'
        output.mkdir(exist_ok=True)
        page.screenshot(path=str(output/'audit-record-updated.png'))
        for width in [1440,768,390]:
            page.set_viewport_size({'width':width,'height':1000})
            self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
