from copy import deepcopy
from django.core.exceptions import ValidationError
from trading.tests.test_contracts import ContractCase
from trading.contracts import confirm_contract, mark_executing
from trading.contract_models import OrderRevision, ContractRevision
from trading.money import money_total


class OrderChangeTests(ContractCase):
    def test_commercial_changes_are_versioned_recalculated_and_require_new_confirmation(self):
        self.execute()
        accepted = deepcopy(self.order.snapshot)
        previous = OrderRevision.objects.get(order=self.order)
        original = deepcopy(previous.snapshot)
        contract = self.upload(reason='Customer requested revised quantity and test price',
                               changes={'quantity': '1200.250', 'unit_price': '2.3456',
                                        'terms': {'destination': 'Updated test destination'}})
        self.order.refresh_from_db()
        self.assertEqual(self.order.snapshot, accepted)
        previous.refresh_from_db()
        self.assertEqual(previous.snapshot, original)
        commercial = contract.order_revision
        self.assertEqual(commercial.snapshot['quote']['quantity_milli'], 1200250)
        self.assertEqual(commercial.snapshot['quote']['unit_price_10000'], 23456)
        self.assertEqual(commercial.snapshot['quote']['total_minor'], money_total(1200250, 23456))
        self.assertIn('quantity_milli', commercial.differences)
        self.assertEqual(self.order.status, 'pending_contract')
        with self.assertRaises(ValidationError):
            mark_executing(actor=self.case.sales, order_id=self.order.pk, expected_revision=self.order.revision)
        confirm_contract(actor=self.case.customer, contract_id=contract.pk, expected_revision=self.order.revision)
        self.order.refresh_from_db()
        order = mark_executing(actor=self.case.sales, order_id=self.order.pk, expected_revision=self.order.revision)
        self.assertEqual(order.status, 'executing')

    def test_illegal_changes_and_unresolved_costs_do_not_write_contracts(self):
        for changes in ({'total': '0.01'}, {'product': 2}, {'quantity': '-1'}, {'unit_price': 'NaN'},
                        {'unit': 't'}, {'currency': 'EUR'}, {'currency': 'JPY', 'unit_price': '2'},
                        {'terms': {'fees_final': False}}, {'terms': {'tax_status': 'pending'}}):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                self.upload(reason='Test change', changes=changes)
        self.assertFalse(ContractRevision.objects.exists())
        self.assertFalse(OrderRevision.objects.exists())

    def test_currency_change_requires_manual_price_and_never_converts_automatically(self):
        contract = self.upload(reason='Manually agreed EUR quote', changes={'currency': 'EUR', 'unit_price': '3.5000'})
        self.assertEqual(contract.order_revision.snapshot['quote']['currency'], 'EUR')
        self.assertEqual(contract.order_revision.snapshot['quote']['unit_price_10000'], 35000)
        self.assertEqual(self.order.snapshot['quote']['currency'], 'USD')

    def test_execution_replacement_needs_explicit_pause_and_reason(self):
        self.execute()
        with self.assertRaisesMessage(ValidationError, 'pause_acknowledgement_required'):
            self.upload(reason='Changed file')
        with self.assertRaisesMessage(ValidationError, 'reason_required'):
            self.upload(changes={})
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'executing')
        self.assertEqual(ContractRevision.objects.count(), 1)

    def test_commercial_and_contract_history_are_immutable(self):
        contract = self.upload()
        for record in (contract, contract.order_revision):
            with self.assertRaises(ValidationError):
                record.save()
            with self.assertRaises(ValidationError):
                type(record).objects.filter(pk=record.pk).delete()
            with self.assertRaises(ValidationError):
                type(record).objects.filter(pk=record.pk).update(reason='Rewrite')
