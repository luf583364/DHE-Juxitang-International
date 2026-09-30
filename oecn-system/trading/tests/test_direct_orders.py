from uuid import uuid4
from unittest.mock import patch
from django.core.exceptions import PermissionDenied, ValidationError
from accounts.models import Company
from documents.tests.test_storage import pdf_upload
from events.models import Notification
from trading.tests.test_contracts import ContractCase
from trading.tests.test_quotes import quote_data
from trading.tests.test_contract_generation import complete_values
from trading.direct_orders import create_direct_order
from trading.contract_generation import save_details, generate_contract
from trading.contracts import orders_for, scoped_order, confirm_contract, mark_executing, upload_contract
from trading.quote_models import Order
from trading.contract_models import Confirmation


class DirectOrderTests(ContractCase):
    def data(self):
        return {'company_id':self.case.company.pk,'company_revision':self.case.company.revision,
                'product_id':self.case.product.pk,'request_id':str(uuid4()),'quantity':'2000.500',
                'unit':'kg','currency':'USD','unit_price':'2.1234','terms':quote_data()['terms'],
                'requirements':'Customer requested a directed order'}

    def create(self):
        return create_direct_order(actor=self.case.sales,data=self.data())

    def publish(self,order):
        order=save_details(actor=self.case.sales,order_id=order.pk,expected_revision=order.revision,values=complete_values())
        with patch('trading.contract_generation.render_pdf',return_value=pdf_upload().read()):
            return generate_contract(actor=self.case.sales,order_id=order.pk,expected_revision=order.revision)

    def test_private_draft_no_fake_inquiry_or_acceptance_and_idempotency(self):
        count=Notification.objects.count()
        data=self.data()
        order=create_direct_order(actor=self.case.sales,data=data)
        self.assertEqual(create_direct_order(actor=self.case.sales,data=data).pk,order.pk)
        self.assertEqual(order.source,'direct')
        self.assertEqual(order.status,'direct_draft')
        self.assertIsNone(order.inquiry_id)
        self.assertIsNone(order.accepted_quote_id)
        self.assertEqual(Notification.objects.count(),count)
        self.assertNotIn(order,orders_for(self.case.customer))
        with self.assertRaises(PermissionDenied):
            scoped_order(self.case.customer,order.pk)
        self.assertIn(order,orders_for(self.case.sales))

    def test_customer_confirmation_completes_and_locks_direct_order(self):
        order=self.create()
        contract=self.publish(order)
        order.refresh_from_db()
        self.assertEqual(order.status,'pending_contract')
        self.assertIn(order,orders_for(self.case.customer))
        confirm_contract(actor=self.case.customer,contract_id=contract.pk,expected_revision=order.revision)
        order.refresh_from_db()
        self.assertEqual(order.status,'completed')
        confirm_contract(actor=self.case.customer,contract_id=contract.pk,expected_revision=order.revision)
        self.assertEqual(Confirmation.objects.filter(contract=contract).count(),1)
        with self.assertRaises(ValidationError):
            mark_executing(actor=self.case.sales,order_id=order.pk,expected_revision=order.revision)
        with self.assertRaises(ValidationError):
            upload_contract(actor=self.case.sales,order_id=order.pk,expected_revision=order.revision,
                            uploaded_file=pdf_upload(),reason='Overwrite completed')
        with self.assertRaises(ValidationError):
            save_details(actor=self.case.sales,order_id=order.pk,expected_revision=order.revision,values={'buyer_name':'Overwrite'})

    def test_scope_tampering_and_certification_before_publication(self):
        for actor in [self.case.customer,self.case.other_sales,self.case.outsider]:
            with self.assertRaises(PermissionDenied):
                create_direct_order(actor=actor,data=self.data())
        with self.assertRaises(ValidationError):
            create_direct_order(actor=self.case.sales,data={**self.data(),'total_minor':1})
        with self.assertRaises(ValidationError):
            create_direct_order(actor=self.case.sales,data={**self.data(),'company_revision':999})
        order=self.create()
        Company.objects.filter(pk=order.company_id).update(verification_status='pending')
        with self.assertRaisesMessage(ValidationError,'company_not_approved'):
            self.publish(order)
        self.assertFalse(order.contracts.exists())

    def test_api_sales_entry_customer_notification_and_draft_access_denied(self):
        self.client.force_login(self.case.sales)
        r=self.client.post('/app/api/orders/direct/',self.data(),content_type='application/json')
        self.assertEqual(r.status_code,201)
        order=Order.objects.get(pk=r.json()['id'])
        self.client.force_login(self.case.customer)
        self.assertEqual(self.client.get(f'/app/api/orders/{order.pk}/').status_code,403)
        self.assertEqual(self.client.get(f'/app/api/orders/{order.pk}/contract-preview/?revision=1').status_code,403)
        self.publish(order)
        r=self.client.get('/app/api/notifications/')
        matching=[n for n in r.json()['items'] if n['order_id']==order.pk]
        self.assertTrue(matching)
        self.assertEqual(self.client.get(f'/app/api/orders/{order.pk}/').status_code,200)

    def test_unlinked_company_and_immutable_source(self):
        Company.objects.filter(pk=self.case.company.pk).update(assigned_sales=self.case.other_sales)
        with self.assertRaises(PermissionDenied):
            self.create()
        data=self.data()
        company=Company.objects.create(name='No customer')
        data.update(company_id=company.pk,company_revision=company.revision)
        with self.assertRaisesMessage(ValidationError,'direct_customer_required'):
            create_direct_order(actor=self.case.admin,data=data)
        self.order.source='direct'
        with self.assertRaises(ValidationError):
            self.order.save()
