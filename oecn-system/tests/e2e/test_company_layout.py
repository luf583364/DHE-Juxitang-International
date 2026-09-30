"""Verify the preview layout against real APIs in an isolated test database."""
from pathlib import Path
from django.conf import settings
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import expect
from tests.e2e import test_buyer_flow as buyer_flow


# Retain auth, CSRF and API checks; only the production fixed-port gate is excluded.
@override_settings(MIDDLEWARE=[m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware'])
class CompanyLayoutTests(LiveServerTestCase):
    host = '127.0.0.1'
    port = 0
    login = buyer_flow.BuyerJourneyTests.login
    route = buyer_flow.BuyerJourneyTests.route

    def setUp(self):
        buyer_flow.BuyerJourneyTests.setUp(self)

    tearDown = buyer_flow.BuyerJourneyTests.tearDown

    def test_checklist_tracks_unsaved_fields_files_and_locates_missing_inputs(self):
        page = self.login(self.case.customer.email)
        self.route(page, 'company', '#company-form')
        progress = page.locator('.readiness-heading strong')
        expect(progress).to_have_text('11%')
        name = page.locator('#company-form [name=name]')
        name.fill('   ')
        expect(progress).to_have_text('0%')
        name.fill(self.case.company.name)
        expect(progress).to_have_text('11%')
        values = {'full_registered_name': 'Live Test Company Ltd', 'country': 'Test country',
                  'registration_number': 'LIVE-TEST-001', 'registered_address': 'Test address',
                  'head_office_address': 'Test office', 'phone': '+00 123456'}
        for index, (field_name, value) in enumerate(values.items(), start=2):
            page.locator(f'#company-form [name={field_name}]').fill(value)
            expect(page.locator(f'[data-check="{field_name}"]')).to_have_attribute('data-ready', 'true')
            expect(page.locator('.profile-progress')).to_have_attribute('value', str(index))
        expect(progress).to_have_text('78%')
        page.locator('#company-form [name=immediate_parent]').fill('Optional parent')
        expect(progress).to_have_text('78%')
        phone = page.locator('#company-form [name=phone]')
        phone.fill('  ')
        expect(progress).to_have_text('67%')
        page.locator('[data-check-target=phone]').click()
        expect(phone).to_be_focused()
        phone.fill(values['phone'])
        license_input = page.locator('[name=document_license]')
        registration_input = page.locator('[name=document_registration]')
        license_input.set_input_files(self.pdf)
        expect(progress).to_have_text('89%')
        registration_input.set_input_files(self.pdf)
        expect(progress).to_have_text('100%')
        expect(page.locator('.readiness-live-note')).to_contain_text('2 files awaiting save')
        expect(page.locator('.profile-save-state')).to_have_text('Unsaved changes')
        license_input.set_input_files({'name': 'invalid.txt', 'mimeType': 'text/plain', 'buffer': b'not a document'})
        expect(progress).to_have_text('89%')
        expect(page.locator('[data-check=document_license] b')).to_have_text('Replace file')
        license_input.set_input_files([])
        expect(progress).to_have_text('89%')
        license_input.set_input_files(self.pdf)
        expect(progress).to_have_text('100%')
        saved = page.request.get(self.live_server_url + f'/app/api/companies/{self.case.company.pk}/').json()
        self.assertEqual(saved['full_registered_name'], '')
        self.assertFalse(saved['documents'].get('license'))
        page.locator('#submit-company button').click()
        expect(page.locator('#global-message')).to_contain_text('Save your company edits')
        page.locator('button[form=company-form]').click()
        expect(page.locator('#global-message')).to_have_text('Company information saved.')
        expect(progress).to_have_text('100%')
        expect(page.locator('.readiness-live-note')).not_to_contain_text('unsaved')
        expect(page.locator('[data-check=document_license] b')).to_have_text('✓')
        license_input.set_input_files(self.pdf)
        expect(page.locator('[data-check=document_license] b')).to_have_text('Selected · unsaved')
        license_input.set_input_files([])
        expect(progress).to_have_text('100%')
        expect(page.locator('[data-check=document_license] b')).to_have_text('✓')

        admin = self.login(self.case.admin.email)
        self.route(admin, f'company-{self.case.company.pk}', '#company-form')
        admin.locator('#company-form [name=phone]').fill('')
        expect(admin.locator('.readiness-heading strong')).to_have_text('89%')
        expect(admin.locator('.readiness-live-note')).to_contain_text('未保存')
        output = Path(__file__).resolve().parents[2] / 'test-results'
        output.mkdir(exist_ok=True)
        admin.screenshot(path=str(output / 'company-live-checklist.png'), full_page=True)
        sales = self.login(self.case.sales.email)
        self.route(sales, f'company-{self.case.company.pk}', '.readiness-card')
        expect(sales.locator('.readiness-heading strong')).to_have_text('100%')
        expect(sales.locator('[data-check-target]')).to_have_count(0)

    def test_selected_files_survive_failed_save_and_retry_without_duplicate_upload(self):
        page=self.login(self.case.customer.email)
        self.route(page,'company','#company-form')
        uploads=[]
        def upload(route):
            uploads.append(route.request)
            if len(uploads)==2:
                route.fulfill(status=503,content_type='application/json',body='{"error":"network"}')
            else:
                route.continue_()
        page.route('**/app/api/documents/',upload)
        page.locator('#company-form [name=ownership_status]').fill('Keep this draft')
        for kind in ['license','registration']:
            page.locator(f'.document-picker[data-kind={kind}] input').set_input_files(self.pdf)
        self.assertEqual(len(uploads),0)
        page.locator('button[form=company-form]').click()
        expect(page.locator('#global-message.error')).to_be_visible()
        expect(page.locator('#company-form [name=ownership_status]')).to_have_value('Keep this draft')
        expect(page.locator('#company-form [name=ownership_status]')).to_be_enabled()
        expect(page.locator('#company-form')).to_have_attribute('data-dirty','1')
        expect(page.locator('.file-current-download')).to_have_count(0)
        for kind in ['license','registration']:
            expect(page.locator(f'.document-picker[data-kind={kind}] .file-choice-name')).to_have_text(self.pdf['name'])
        page.locator('button[form=company-form]').click()
        expect(page.locator('#global-message')).to_have_text('Company information saved.')
        self.assertEqual(len(uploads),3)
        expect(page.locator('.file-current-download')).to_have_count(2)
        page.reload()
        expect(page.locator('#company-form [name=ownership_status]')).to_have_value('Keep this draft')
        expect(page.locator('.file-current-download')).to_have_count(2)

    def test_grouped_profile_save_upload_review_and_responsive_layout(self):
        page = self.login(self.case.customer.email)
        page.locator('#language-toggle').click()
        self.route(page, 'company', '#company-form')
        expect(page.locator('#content h1')).to_have_text('一次整理，清晰完善。')
        expect(page.locator('#organization-name')).to_have_text(self.case.company.name)
        expect(page.locator('.company-profile-card')).to_have_count(1)
        expect(page.locator('#company-form .profile-section')).to_have_count(3)
        expect(page.locator('#company-form .profile-section').nth(0).locator('input')).to_have_count(9)
        expect(page.locator('#company-form .profile-section').nth(1).locator('input')).to_have_count(4)
        expect(page.locator('.profile-upload-grid .document-picker')).to_have_count(6)
        expect(page.locator('.profile-upload-grid button')).to_have_count(0)
        expect(page.locator('.company-review-history')).to_have_count(0)
        expect(page.locator('.company-main > section.panel')).to_have_count(0)
        expect(page.locator('.profile-save-actions button')).to_have_count(2)
        expect(page.locator('button[form=company-form]')).to_have_text('保存草稿')
        expect(page.locator('.profile-save-actions #submit-company button')).to_have_text('提交审核 →')
        self.assertEqual(page.locator('label[for]').evaluate_all('(els)=>els.filter(el=>document.querySelectorAll(`[id="${el.htmlFor}"]`).length!==1).length'), 0)
        output = Path(__file__).resolve().parents[2] / 'test-results'
        output.mkdir(exist_ok=True)
        for width in [360,390,744,768,1024,1440,1920]:
            page.set_viewport_size({'width':width,'height':1000})
            self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth'), width)
            if width >= 1024:
                self.assertGreater(page.locator('.company-readiness').bounding_box()['x'], page.locator('.company-profile-card').bounding_box()['x'])
            if width in [390,1440,1920]:
                page.screenshot(path=str(output/f'company-preview-aligned-{width}.png'), full_page=True)
            if width == 1920:
                page.screenshot(path=str(output/'company-preview-aligned-desktop.png'))
        page.locator('.profile-documents').screenshot(path=str(output/'company-documents-compact.png'))
        page.locator('.profile-save-actions').scroll_into_view_if_needed()
        page.screenshot(path=str(output/'company-footer-compact.png'))
        self.assertAlmostEqual(page.locator('.file-row').first.bounding_box()['height'],116,delta=1)
        self.assertGreater(page.locator('.profile-save-actions').bounding_box()['y'],page.locator('.profile-documents').bounding_box()['y'])
        page.set_viewport_size({'width':1440,'height':1000})
        values={'full_registered_name':'INTERNAL TEST Company A Ltd','country':'Test country','registration_number':'TEST-REG-001','registered_address':'Test registered address','head_office_address':'Test office address','phone':'+00 000 TEST','immediate_parent':'Test parent','ultimate_parent':'Test group','ownership_status':'Private','exchange_symbol':'N/A','website':'https://example.com'}
        for name,value in values.items():
            page.locator(f'#company-form [name={name}]').fill(value)
        expect(page.locator('.profile-save-state')).to_have_text('有未保存的修改')
        page.locator('#submit-company button').click()
        expect(page.locator('#global-message')).to_contain_text('请先保存')
        page.locator('button[form=company-form]').click()
        expect(page.locator('#global-message')).to_have_text('企业资料已保存。')
        page.reload()
        expect(page.locator('#company-form [name=website]')).to_have_value('https://example.com')
        expect(page.locator('#company-form [name=immediate_parent]')).to_have_value('Test parent')
        for kind in ['license','registration']:
            form=page.locator(f'.document-picker[data-kind={kind}]')
            form.locator('input').set_input_files(self.pdf)
            expect(form.locator('.file-choice-name')).to_have_text(self.pdf['name'])
        expect(page.locator('.readiness-heading strong')).to_have_text('100%')
        page.locator('#submit-company button').click()
        expect(page.locator('#global-message')).to_contain_text('请先保存')
        page.locator('button[form=company-form]').click()
        expect(page.locator('#global-message')).to_have_text('企业资料已保存。')
        expect(page.locator('.readiness-heading strong')).to_have_text('100%')
        page.locator('#submit-company button').click()
        expect(page.locator('#global-message')).to_have_text('当前企业版本已提交审核。')
        expect(page.locator('#submit-company button')).to_be_disabled()
        expect(page.locator('#submit-company button')).to_have_text('审核中')
        expect(page.locator('.profile-secondary-panel .version')).to_have_count(1)
        expect(page.locator('.company-review-history')).not_to_have_attribute('open','')
        expect(page.locator('.company-review-history .version')).not_to_be_visible()
        page.locator('.company-review-history > summary').click()
        expect(page.locator('.company-review-history .version')).to_be_visible()
        page.locator('#language-toggle').click()
        expect(page.locator('#content h1')).to_have_text('One profile. Everything in place.')
        sales=self.login(self.case.sales.email)
        self.route(sales,f'company-{self.case.company.pk}', '.company-profile-card')
        expect(sales.locator('#company-form')).to_have_count(0)
        expect(sales.locator('.document-picker')).to_have_count(0)
        expect(sales.locator('.company-profile-card .detail-grid')).to_have_count(2)
        admin=self.login(self.case.admin.email)
        self.route(admin,f'company-{self.case.company.pk}', '.review-company')
        expect(admin.locator('#assign-sales')).to_have_count(0)
        expect(admin.locator('.review-company')).to_be_visible()
        admin.locator('.review-company [name=approve]').select_option('false')
        admin.locator('.review-company [name=reason]').fill('Please provide a clearer registration certificate.')
        admin.locator('.review-company button').click()
        expect(admin.locator('#global-message')).to_have_text('审核结论已记录。')
        page.reload()
        expect(page.locator('.company-review-history')).to_have_attribute('open','')
        expect(page.locator('.company-review-history')).to_contain_text('Please provide a clearer registration certificate.')
        expect(page.locator('#submit-company button')).to_be_enabled()
