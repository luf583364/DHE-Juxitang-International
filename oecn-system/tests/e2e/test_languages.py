"""System-message coverage and client language behavior, not translation of customer content."""
import ast
import re
import secrets
from datetime import timedelta
from pathlib import Path

from django.core.management import call_command
from django.test import LiveServerTestCase, SimpleTestCase
from django.utils import timezone
from playwright.sync_api import sync_playwright, expect

from documents.models import StoredDocument
from events.services import record_event
from tests.factories import account_case
from trading.inquiries import save_inquiry, submit_inquiry
from trading.models import CompanySubmission, Product
from trading.services import company_snapshot

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / 'static' / 'js'


def dictionary(filename, name):
    source = (JS / filename).read_text(encoding='utf-8')
    block = re.search(r'(?:export\s+)?const\s+' + re.escape(name) + r'\s*=\s*\{(.*?)\n\s*\};', source, re.S)
    if not block:
        raise AssertionError(f'Missing translation dictionary {filename}:{name}')
    pairs = {}
    for match in re.finditer(r'''(?:'([^']+)'|"([^"]+)"|(\w+))\s*:\s*(\[(?:\s|,|'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")*\])''', block.group(1)):
        key = next(part for part in match.groups()[:3] if part is not None)
        pairs[key] = ast.literal_eval(match.group(4))
    return pairs


def source_calls():
    for app in ['accounts', 'trading', 'documents', 'events', 'config']:
        for path in (ROOT / app).rglob('*.py'):
            if 'tests' in path.parts or 'migrations' in path.parts:
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding='utf-8-sig'))):
                yield node


class LanguageCatalogTests(SimpleTestCase):
    def test_every_backend_error_and_framework_validation_has_both_languages(self):
        base = dictionary('ui.js', 'errors')
        extra = dictionary('i18n-extra.js', 'extraErrors')
        self.assertFalse(set(base) & set(extra), 'Avoid duplicate error-message definitions')
        support = dictionary('support.js', 'strings')
        defined = base | extra | {key: value for key, value in support.items() if key.startswith('support_')}
        emitted = {'invalid', 'required', 'invalid_choice', 'max_length', 'unique',
                   'password_too_short', 'password_too_common', 'password_too_similar', 'password_entirely_numeric'}
        for node in source_calls():
            if isinstance(node, ast.Call):
                name = getattr(node.func, 'id', getattr(node.func, 'attr', ''))
                if name == 'invalid' and node.args and isinstance(node.args[0], ast.Constant):
                    emitted.add(node.args[0].value)
                if name == 'ValidationError':
                    for keyword in node.keywords:
                        if keyword.arg == 'code' and isinstance(keyword.value, ast.Constant):
                            emitted.add(keyword.value.value)
            if isinstance(node, ast.Dict):
                for key, value in zip(node.keys, node.values):
                    if isinstance(key, ast.Constant) and key.value == 'error' and isinstance(value, ast.Constant):
                        emitted.add(value.value)
        self.assertFalse(emitted - set(defined), 'Missing backend error translations: ' + str(sorted(emitted - set(defined))))
        for code, values in defined.items():
            self.assertEqual(len(values), 2, code)
            self.assertTrue(all(isinstance(value, str) and value.strip() and value != code for value in values), code)
            self.assertRegex(values[1], r'[\u3400-\u9fff]', code)

    def test_events_and_document_categories_cover_runtime_values(self):
        events = dictionary('workspace.js', 'eventNames') | dictionary('i18n-extra.js', 'extraEvents')
        emitted = {'company.approved', 'company.returned', 'account.enabled', 'account.disabled',
                   'order.cancellation_approved', 'order.cancellation_rejected'}
        for node in source_calls():
            if isinstance(node, ast.Call) and getattr(node.func, 'id', '') == 'record_event':
                for keyword in node.keywords:
                    if keyword.arg == 'action' and isinstance(keyword.value, ast.Constant):
                        emitted.add(keyword.value.value)
        self.assertFalse(emitted - set(events), str(sorted(emitted - set(events))))
        labels = dictionary('i18n-extra.js', 'documentLabels')
        self.assertEqual(set(labels), set(StoredDocument.Kind.values))
        for name, values in (events | labels).items():
            self.assertEqual(len(values), 2, name)
            self.assertTrue(all(isinstance(value, str) and value.strip() for value in values), name)

    def test_customer_status_and_role_enums_have_labels(self):
        from accounts.models import Company, User
        from trading.models import CancellationRequest, Inquiry, Order, QuoteRevision
        labels = dictionary('ui.js', 'states')
        for model, field in [(User, 'role'), (Company, 'verification_status'),
                             (CompanySubmission, 'status'), (Inquiry, 'status'),
                             (QuoteRevision, 'status'), (Order, 'status'), (CancellationRequest, 'state')]:
            values = {value for value, _ in model._meta.get_field(field).choices}
            self.assertFalse(values - set(labels), f'{model.__name__}.{field}: {values - set(labels)}')


class ClientLanguageBrowserTests(LiveServerTestCase):
    host = '127.0.0.1'
    port = 8877

    def setUp(self):
        self.case = account_case()
        self.password = secrets.token_urlsafe(24)
        self.case.customer.set_password(self.password)
        self.case.customer.save()
        call_command('seed_products', verbosity=0)
        self.product = Product.objects.get(model='PPH Y40')
        self.original = '客户原文：保留这一句 / Keep this exact sentence.'
        self.reason = '管理员原始意见 / Original reviewer wording.'
        inquiry = save_inquiry(actor=self.case.customer, data={
            'product_id': self.product.pk, 'quantity': '20', 'unit': 'kg', 'currency': 'USD',
            'requirements': self.original, 'trade_terms': 'FOB', 'transport_mode': 'Sea freight / 海运原文',
            'destination': 'Original destination 原文', 'payment_terms': 'T/T',
            'delivery_date': (timezone.localdate() + timedelta(days=30)).isoformat(),
        })
        self.inquiry = submit_inquiry(actor=self.case.customer, inquiry_id=inquiry.pk, expected_revision=inquiry.revision)
        self.draft = save_inquiry(actor=self.case.customer, data={'product_id': self.product.pk})
        self.case.company.verification_status = 'returned'
        self.case.company.save()
        submission = CompanySubmission.objects.create(company=self.case.company, revision=1,
            snapshot=company_snapshot(self.case.company), submitted_by=self.case.customer,
            status='returned', reason=self.reason, reviewed_by=self.case.admin, reviewed_at=timezone.now())
        # Listing-only fixture: no download is attempted; storage authorization is tested by documents.tests.
        StoredDocument.objects.create(company=self.case.company, uploaded_by=self.case.customer,
            kind='license', original_name='原文 licence.pdf', storage_name='language-listing-only.pdf',
            size=32, sha256='0' * 64, content_type='application/pdf')
        record_event(actor=self.case.admin, action='company.returned', target=f'company_submission:{submission.pk}',
            company=self.case.company, recipients=[self.case.customer])
        record_event(actor=self.case.admin, action='invitation.accepted', target=f'account:{self.case.customer.pk}',
            company=self.case.company, recipients=[self.case.customer])
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(channel='chrome', headless=True)
        self.page = self.browser.new_page(viewport={'width': 1440, 'height': 1000})
        self.errors = []
        self.page.on('pageerror', lambda error: self.errors.append(str(error)))

    def tearDown(self):
        self.browser.close()
        self.playwright.stop()
        self.assertEqual(self.errors, [])

    def test_customer_system_labels_errors_and_original_text(self):
        self.page.goto(self.live_server_url + '/app/login/')
        self.page.locator('[name=email]').fill(self.case.customer.email)
        self.page.locator('[name=password]').fill(self.password)
        self.page.locator('button[type=submit]').click()
        self.page.wait_for_url(self.live_server_url + '/app/')
        for code, document_label, event_label, error_label in [
            ('en', 'Business registration licence', 'Invitation accepted',
             'Enter a positive quantity and complete every required inquiry field before submitting.'),
            ('zh-CN', '营业执照', '邀请已接受', '提交前请输入正数数量，并补全所有必填询价信息。'),
        ]:
            if code == 'zh-CN':
                self.page.locator('#language-toggle').click()
                expect(self.page.locator('html')).to_have_attribute('lang', code)
            self.page.goto(self.live_server_url + '/app/#files')
            expect(self.page.locator('#content')).to_contain_text(document_label)
            expect(self.page.get_by_text('原文 licence.pdf', exact=True)).to_be_visible()
            self.page.goto(self.live_server_url + '/app/#notifications')
            expect(self.page.locator('#content')).to_contain_text(event_label)
            expect(self.page.locator('#content')).not_to_contain_text('company_submission:')
            self.page.goto(self.live_server_url + '/app/#company')
            expect(self.page.get_by_text(self.reason, exact=True)).to_be_visible()
            self.page.goto(self.live_server_url + f'/app/#inquiry-{self.inquiry.pk}')
            expect(self.page.get_by_text(self.original, exact=True).first).to_be_visible()
            self.page.goto(self.live_server_url + f'/app/#inquiry-{self.draft.pk}')
            self.page.locator('#submit-inquiry').click()
            expect(self.page.locator('#global-message')).to_contain_text(error_label)
            expect(self.page.locator('#global-message')).not_to_contain_text('inquiry_fields_required')
        output = ROOT / 'test-results'
        output.mkdir(exist_ok=True)
        self.page.screenshot(path=str(output / 'client-language-errors-zh.png'))
        self.page.goto(self.live_server_url + '/app/#inquiry-new')
        # Hash navigation retains the previous draft during its API request.
        # Wait for the new form before editing so this checks unsaved-input protection.
        expect(self.page.locator('#content h1')).to_have_text('创建材料询价')
        expect(self.page.locator('#content')).not_to_have_attribute('aria-busy', 'true')
        self.page.locator('[name=requirements]').fill(self.original)
        self.page.locator('#language-toggle').click()
        expect(self.page.locator('html')).to_have_attribute('lang', 'zh-CN')
        expect(self.page.locator('[name=requirements]')).to_have_value(self.original)
        expect(self.page.locator('#global-message')).to_be_visible()
