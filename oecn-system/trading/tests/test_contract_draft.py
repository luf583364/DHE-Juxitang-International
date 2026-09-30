from copy import deepcopy
from unittest.mock import patch
from django.core.exceptions import PermissionDenied, ValidationError
from documents.tests.test_storage import pdf_upload
from documents.models import StoredDocument
from events.models import Notification
from trading.contract_models import OrderContractDetails
from trading.contract_generation import save_details, details_data, generation_context, generate_contract
from trading.contract_views import order_data
from trading.tests.test_contracts import ContractCase
from trading.tests.test_contract_generation import complete_values


class ContractDraftTests(ContractCase):
    def save_draft(self, changes=None):
        self.order.refresh_from_db()
        self.order = save_details(actor=self.case.sales, order_id=self.order.pk,
            expected_revision=self.order.revision, values=complete_values(),
            changes=changes if changes is not None else {'quantity':'2000', 'unit_price':'2.5000',
                                                       'terms':{'payment_terms':'Net 45'}})

    def generate(self, **kwargs):
        self.order.refresh_from_db()
        return generate_contract(actor=self.case.sales, order_id=self.order.pk,
            expected_revision=self.order.revision, **kwargs)

    def test_draft_is_not_published_and_customer_cannot_read_or_edit_sales_draft(self):
        original = deepcopy(self.order.snapshot)
        notifications = Notification.objects.count()
        self.save_draft()
        self.assertEqual(self.order.snapshot, original)
        self.assertEqual(order_data(self.order)['current_snapshot'], original)
        self.assertFalse(self.order.commercial_revisions.exists())
        self.assertFalse(self.order.contracts.exists())
        self.assertEqual(Notification.objects.count(), notifications)
        sales = details_data(self.case.sales, self.order)
        self.assertTrue(sales['has_commercial_changes'])
        self.assertEqual(sales['commercial']['total'], '5000.00')
        customer = details_data(self.case.customer, self.order)
        self.assertNotIn('commercial', customer)
        self.assertNotIn('bank_account', customer['values'])
        self.assertEqual({f['group'] for f in customer['fields']}, {'buyer'})
        with self.assertRaises(PermissionDenied):
            save_details(actor=self.case.customer, order_id=self.order.pk,
                expected_revision=self.order.revision, values={}, changes={'quantity':'1'})
        self.order = save_details(actor=self.case.customer, order_id=self.order.pk,
            expected_revision=self.order.revision, values={'buyer_tel':'555000'})
        self.assertEqual(generation_context(self.order)['amount'], '5000.00')

    def test_preview_uses_saved_changes_and_publication_freezes_new_version(self):
        original = deepcopy(self.order.snapshot)
        self.save_draft()
        self.client.force_login(self.case.sales)
        response = self.client.get(f'/app/api/orders/{self.order.pk}/contract-preview/?revision={self.order.revision}')
        self.assertEqual(response.status_code, 200)
        for text in ['5000.00', 'Net 45', 'DRAFT', 'Edit order']:
            self.assertContains(response, text)
        self.assertFalse(self.order.contracts.exists())
        with patch('trading.contract_generation.render_pdf', side_effect=lambda _:pdf_upload().read()):
            with self.assertRaisesMessage(ValidationError, 'reason_required'):
                self.generate()
            contract = self.generate(reason='Customer agreed revised quantity and terms')
        self.order.refresh_from_db()
        self.assertEqual(self.order.snapshot, original)
        self.assertEqual(contract.order_revision.snapshot['quote']['total_minor'], 500000)
        self.assertEqual(contract.generation_snapshot['amount'], '5000.00')
        self.assertEqual(contract.order_revision.snapshot, contract.generation_snapshot['snapshot'])
        self.assertEqual(contract.order_revision.differences['quantity_milli']['before'], 1000500)
        self.assertEqual(OrderContractDetails.objects.get(order=self.order).proposed_changes, {})
        self.assertFalse(details_data(self.case.sales,self.order)['has_commercial_changes'])
        self.assertEqual(self.order.status, 'pending_contract')
        self.assertTrue(Notification.objects.filter(event__action='contract.uploaded',
                                                   recipient=self.case.customer).exists())

    def test_old_draft_cannot_overwrite_new_published_order(self):
        self.save_draft()
        self.upload(reason='Another sales update', changes={'quantity':'3000'})
        self.order.refresh_from_db()
        self.assertTrue(details_data(self.case.sales,self.order)['draft_stale'])
        with self.assertRaisesMessage(ValidationError,'contract_draft_stale'):
            generation_context(self.order)
        with self.assertRaisesMessage(ValidationError,'contract_draft_stale'):
            self.generate(reason='Stale draft')
        self.save_draft(changes={})
        context = generation_context(self.order)
        self.assertEqual(context['quantity'],'3000.000')
        self.assertFalse(context['commercial_differences'])

    def test_invalid_draft_changes_are_rejected_without_partial_save(self):
        for changes in [{'total_minor':1}, {'quantity':'0'}, {'quantity':'1.0001'},
                        {'unit_price':'-1'}, {'unit':'unknown'},
                        {'currency':'EUR'}, {'terms':{'fees_final':False}}]:
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                self.save_draft(changes)
            self.assertFalse(OrderContractDetails.objects.exists())

    def test_render_or_transaction_failure_preserves_draft_and_existing_version(self):
        first = self.upload()
        self.save_draft()
        draft = deepcopy(OrderContractDetails.objects.get(order=self.order).proposed_changes)
        with patch('trading.contract_generation.render_pdf', side_effect=ValidationError('renderer failed')):
            with self.assertRaises(ValidationError):
                self.generate(reason='Amendment')
        with patch('trading.contract_generation.render_pdf', side_effect=lambda _:pdf_upload().read()), \
                patch('trading.contracts.record_event', side_effect=RuntimeError('event failed')):
            with self.assertRaises(RuntimeError):
                self.generate(reason='Amendment')
        self.assertEqual(OrderContractDetails.objects.get(order=self.order).proposed_changes,draft)
        self.assertEqual(self.order.contracts.count(),1)
        self.assertEqual(StoredDocument.objects.count(),1)
        first.refresh_from_db()
        self.assertEqual(first.order_revision.snapshot['quote']['quantity_milli'],1000500)

    def test_save_api_accepts_draft_and_rejects_customer_changes(self):
        endpoint=f'/app/api/orders/{self.order.pk}/contract-details/'
        self.client.force_login(self.case.sales)
        result=self.client.post(endpoint, {'expected_revision':self.order.revision,
            'values':complete_values(),'changes':{'currency':'EUR','unit_price':'2'}},
            content_type='application/json')
        self.assertEqual(result.status_code,200)
        self.assertEqual(result.json()['commercial']['currency'],'EUR')
        self.assertEqual(result.json()['commercial']['total'],'2001.00')
        self.client.force_login(self.case.customer)
        result=self.client.post(endpoint, {'expected_revision':result.json()['revision'],
            'values':{},'changes':{}},content_type='application/json')
        self.assertEqual(result.status_code,403)
