from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from django.conf import settings
from django.test import Client
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase, override_settings
from documents.tests.test_storage import pdf_upload
from trading.tests.test_quotes import quote_case, publish_case
from trading.quotes import accept_quote
from trading.contracts import upload_contract, confirm_contract, mark_executing
from trading.contract_models import ContractRevision, Confirmation
from trading.contract_models import OrderRevision
from documents.models import StoredDocument
from documents.storage import document_path
from events.models import AuditEvent
from accounts.models import Company


class ContractCase(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        settings = override_settings(MEDIA_ROOT=temp.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.case = quote_case()
        self.order = accept_quote(actor=self.case.customer, quote_id=publish_case(self.case).pk)

    def upload(self, **kwargs):
        self.order.refresh_from_db()
        return upload_contract(actor=self.case.sales, order_id=self.order.pk, uploaded_file=pdf_upload(),
                               expected_revision=self.order.revision, **kwargs)

    def execute(self):
        contract = self.upload()
        self.order.refresh_from_db()
        confirm_contract(actor=self.case.customer, contract_id=contract.pk, expected_revision=self.order.revision)
        self.order.refresh_from_db()
        return mark_executing(actor=self.case.sales, order_id=self.order.pk, expected_revision=self.order.revision)


class ContractTests(ContractCase):
    def test_cannot_execute_without_current_customer_confirmation(self):
        with self.assertRaises(ValidationError):
            mark_executing(actor=self.case.sales, order_id=self.order.pk, expected_revision=self.order.revision)
        contract = self.upload()
        self.order.refresh_from_db()
        with self.assertRaises(ValidationError):
            mark_executing(actor=self.case.sales, order_id=self.order.pk, expected_revision=self.order.revision)
        confirm_contract(actor=self.case.customer, contract_id=contract.pk, expected_revision=self.order.revision)
        self.order.refresh_from_db()
        order = mark_executing(actor=self.case.sales, order_id=self.order.pk, expected_revision=self.order.revision)
        self.assertEqual(order.status, 'executing')

    def test_upload_event_failure_rolls_back_files_documents_and_versions(self):
        with patch('trading.contracts.record_event', side_effect=RuntimeError('forced business event failure')):
            with self.assertRaises(RuntimeError):
                self.upload()
        self.assertEqual(StoredDocument.objects.count(), 0)
        self.assertEqual(ContractRevision.objects.count(), 0)
        self.assertEqual(OrderRevision.objects.count(), 0)
        self.assertEqual(list(Path(settings.MEDIA_ROOT).glob('*')), [])
        self.order.refresh_from_db()
        self.assertEqual(self.order.revision, 1)

    def test_upload_storage_failure_is_explicit_and_preserves_order(self):
        self.client.force_login(self.case.sales)
        with patch('documents.storage.write_file', side_effect=OSError('private path and disk failure')):
            response = self.client.post(f'/app/api/orders/{self.order.pk}/contracts/',
                                       {'expected_revision': self.order.revision, 'file': pdf_upload()})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {'error': 'file_storage_unavailable'})
        self.order.refresh_from_db()
        self.assertEqual(self.order.revision, 1)
        self.assertEqual(StoredDocument.objects.count(), 0)
        self.assertEqual(ContractRevision.objects.count(), 0)

    def test_stale_version_cannot_replace_contract_and_does_not_store_extra_file(self):
        self.upload()
        with self.assertRaisesMessage(ValidationError, 'version_conflict'):
            upload_contract(actor=self.case.sales, order_id=self.order.pk, uploaded_file=pdf_upload(),
                            expected_revision=1, reason='Concurrent stale replacement')
        self.assertEqual(ContractRevision.objects.count(), 1)
        self.assertEqual(StoredDocument.objects.count(), 1)

    def test_one_confirmation_per_contract_and_repeat_execution_no_duplicate_events(self):
        contract = self.upload()
        self.order.refresh_from_db()
        confirm_contract(actor=self.case.customer, contract_id=contract.pk, expected_revision=self.order.revision)
        self.order.refresh_from_db()
        existing = confirm_contract(actor=self.case.colleague, contract_id=contract.pk,
                                     expected_revision=self.order.revision)
        self.assertEqual(existing.customer_id, self.case.customer.pk)
        self.assertEqual(Confirmation.objects.count(), 1)
        order = mark_executing(actor=self.case.sales, order_id=self.order.pk, expected_revision=self.order.revision)
        mark_executing(actor=self.case.sales, order_id=order.pk, expected_revision=order.revision)
        self.assertEqual(AuditEvent.objects.filter(action='contract.confirmed').count(), 1)
        self.assertEqual(AuditEvent.objects.filter(action='order.executing').count(), 1)

    def test_missing_contract_file_blocks_confirmation(self):
        contract = self.upload()
        document_path(contract.document.storage_name).unlink()
        self.order.refresh_from_db()
        with self.assertRaisesMessage(ValidationError, 'document_missing'):
            confirm_contract(actor=self.case.customer, contract_id=contract.pk, expected_revision=self.order.revision)
        self.assertFalse(Confirmation.objects.exists())

    def test_roles_tenant_scope_and_reassigned_sales_rechecked(self):
        for actor in (self.case.customer, self.case.outsider, self.case.other_sales):
            with self.assertRaises(PermissionDenied):
                upload_contract(actor=actor, order_id=self.order.pk, uploaded_file=pdf_upload(),
                                expected_revision=self.order.revision)
        contract = self.upload()
        self.order.refresh_from_db()
        for actor in (self.case.sales, self.case.outsider, self.case.other_sales):
            with self.assertRaises(PermissionDenied):
                confirm_contract(actor=actor, contract_id=contract.pk, expected_revision=self.order.revision)
        Company.objects.filter(pk=self.case.company.pk).update(assigned_sales=self.case.other_sales)
        with self.assertRaises(PermissionDenied):
            upload_contract(actor=self.case.sales, order_id=self.order.pk, uploaded_file=pdf_upload(),
                            expected_revision=self.order.revision, reason='Former owner')
        self.client.force_login(self.case.sales)
        self.assertEqual(self.client.get(f'/app/api/documents/{contract.document_id}/download/').status_code, 403)

    def test_old_and_new_files_remain_accessible_only_to_authorized_users(self):
        old = self.upload()
        new = self.upload(reason='Replace test document')
        self.client.force_login(self.case.customer)
        for contract in (old, new):
            response = self.client.get(f'/app/api/documents/{contract.document_id}/download/')
            self.assertEqual(response.status_code, 200)
            raw = b''.join(response.streaming_content)
            self.assertEqual(raw, document_path(contract.document.storage_name).read_bytes())
        self.client.force_login(self.case.outsider)
        for contract in (old, new):
            self.assertEqual(self.client.get(f'/app/api/documents/{contract.document_id}/download/').status_code, 403)

    def test_api_full_contract_flow_scoped_order_read_and_csrf(self):
        self.client.force_login(self.case.sales)
        response = self.client.post(f'/app/api/orders/{self.order.pk}/contracts/',
                                   {'expected_revision': self.order.revision, 'file': pdf_upload()})
        self.assertEqual(response.status_code, 201)
        contract_id = response.json()['contracts'][0]['id']
        self.order.refresh_from_db()
        self.client.force_login(self.case.customer)
        response = self.client.post(f'/app/api/contracts/{contract_id}/confirm/',
                                   {'expected_revision': self.order.revision}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'pending_sales_review')
        self.order.refresh_from_db()
        self.client.force_login(self.case.sales)
        response = self.client.post(f'/app/api/orders/{self.order.pk}/execute/',
                                   {'expected_revision': self.order.revision}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'executing')
        self.client.force_login(self.case.outsider)
        self.assertEqual(self.client.get('/app/api/orders/').json()['orders'], [])
        self.assertEqual(self.client.get(f'/app/api/orders/{self.order.pk}/').status_code, 403)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.case.sales)
        self.assertEqual(csrf.post(f'/app/api/orders/{self.order.pk}/contracts/',
            {'expected_revision': 4, 'file': pdf_upload(), 'reason': 'Replacement', 'changes': '{}'}).status_code, 403)

    def test_replacement_retains_history_and_invalidates_previous_confirmation(self):
        self.execute()
        previous = ContractRevision.objects.get(order=self.order)
        new = self.upload(reason='Revised test contract', changes={})
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'pending_contract')
        self.assertNotEqual(new.document_id, previous.document_id)
        self.assertTrue(Confirmation.objects.filter(contract=previous).exists())
        with self.assertRaises(ValidationError):
            confirm_contract(actor=self.case.customer, contract_id=previous.pk, expected_revision=self.order.revision)
        with self.assertRaises(ValidationError):
            mark_executing(actor=self.case.sales, order_id=self.order.pk, expected_revision=self.order.revision)
