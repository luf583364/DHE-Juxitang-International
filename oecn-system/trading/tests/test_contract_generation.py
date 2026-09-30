from datetime import timedelta
from io import BytesIO
from unittest.mock import patch
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client
from django.utils import timezone
from pypdf import PdfReader
from accounts.models import Company
from documents.models import StoredDocument
from documents.storage import document_path
from documents.tests.test_storage import pdf_upload
from trading.contract_models import ContractRevision, OrderContractDetails, ContractPresetSnapshot
from trading.contract_clauses import DEFAULT_CLAUSES
from trading.contract_generation import (FIELDS, details_data, save_details, generation_context,
                                         render_contract, generate_contract, number_words, save_preset,
                                         create_preset_snapshot, apply_preset_snapshot)
from trading.contracts import confirm_contract, mark_executing
from trading.tests.test_contracts import ContractCase


def complete_values():
    future = (timezone.localdate() + timedelta(days=30)).isoformat()
    values = {key: '' for key, *_ in FIELDS}
    values.update(DEFAULT_CLAUSES)
    values.update(
        buyer_name='Test buyer Ltd', buyer_address='Test buyer address', buyer_tel='+1 555 0100',
        seller_name='Test seller Ltd', seller_address='Test seller address', seller_tel='+65 555 0101',
        origin='CHINA', hs_code='390210', packing='25 kg bags', load_port='Shanghai',
        discharge_port='Singapore', latest_shipment=future, advance_date=future,
        bank_name='Test beneficiary bank', bank_swift='TESTSGSG', bank_address='Test bank address',
        bank_account='TEST-ACCOUNT-NOT-FOR-PAYMENT', trader1_name='Test sales',
        trader1_email='sales@example.test', operations_name='Test operations', operations_email='ops@example.test',
    )
    return values


class ContractGenerationTests(ContractCase):
    def save_complete(self, **overrides):
        self.order.refresh_from_db()
        self.order = save_details(actor=self.case.sales, order_id=self.order.pk,
                                 expected_revision=self.order.revision, values={**complete_values(), **overrides})

    def generate(self, **kwargs):
        return generate_contract(actor=self.case.sales, order_id=self.order.pk,
                                 expected_revision=self.order.revision, **kwargs)

    def test_incomplete_and_invalid_fields_do_not_generate_documents(self):
        with self.assertRaisesMessage(ValidationError, 'contract_details_required'):
            self.generate()
        for values in [{'unit_price':'0.01'}, {'bank_name':False}, {'latest_shipment':'2026-99-01'},
                       {'trader1_email':'not-an-email'}]:
            with self.subTest(values=values), self.assertRaises(ValidationError):
                save_details(actor=self.case.sales, order_id=self.order.pk,
                             expected_revision=self.order.revision, values=values)
        self.assertFalse(StoredDocument.objects.exists())
        self.assertFalse(ContractRevision.objects.exists())

    def test_roles_scope_csrf_and_customer_field_ownership(self):
        for actor in [self.case.outsider, self.case.other_sales]:
            with self.assertRaises(PermissionDenied):
                save_details(actor=actor, order_id=self.order.pk, expected_revision=1, values={'buyer_name':'Other'})
        with self.assertRaises(PermissionDenied):
            save_details(actor=self.case.customer, order_id=self.order.pk, expected_revision=1,
                         values={'bank_account':'changed'})
        order = save_details(actor=self.case.customer, order_id=self.order.pk, expected_revision=1,
                             values={'buyer_name':'Customer confirmed name'})
        with self.assertRaises(PermissionDenied):
            generate_contract(actor=self.case.customer, order_id=order.pk, expected_revision=order.revision)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.case.sales)
        self.assertEqual(client.post(f'/app/api/orders/{order.pk}/contracts/generate/',
                                    {'expected_revision':order.revision}, content_type='application/json').status_code,403)
        self.client.force_login(self.case.outsider)
        self.assertEqual(self.client.get(f'/app/api/orders/{order.pk}/contract-details/').status_code,403)
        self.assertEqual(self.client.get(f'/app/api/orders/{order.pk}/contract-preview/?revision=2').status_code,403)

    def test_prefill_uses_accepted_buyer_snapshot_and_saves_partial_drafts(self):
        before = details_data(self.case.sales, self.order)
        Company.objects.filter(pk=self.case.company.pk).update(name='Changed after order')
        self.order.refresh_from_db()
        self.assertEqual(details_data(self.case.sales, self.order)['values']['buyer_name'], before['values']['buyer_name'])
        save_details(actor=self.case.customer, order_id=self.order.pk, expected_revision=1,
                     values={'buyer_address':'Customer address'})
        self.assertTrue(OrderContractDetails.objects.exists())
        with self.assertRaisesMessage(ValidationError,'version_conflict'):
            save_details(actor=self.case.sales, order_id=self.order.pk, expected_revision=1, values={'origin':'CHINA'})

    def test_admin_preset_and_product_data_fill_unsaved_order_but_keep_order_override(self):
        url='/app/api/contract-preset/'
        self.client.force_login(self.case.customer)
        self.assertEqual(self.client.get(url).status_code,403)
        self.client.force_login(self.case.sales)
        self.assertEqual(self.client.post(url, {'expected_revision':0,'values':{'seller_name':'Wrong'}},
            content_type='application/json').status_code,403)
        self.client.force_login(self.case.admin)
        payload={'expected_revision':0,'values':{'seller_name':'Verified Seller Ltd',
            'bank_name':'Verified Bank','bank_swift':'VERIFYSG','bank_address':'Bank street',
            'bank_account':'ACCOUNT-123','operations_name':'Operations Team',
            'operations_email':'ops@example.test','load_port':'Shanghai'}}
        self.assertEqual(self.client.post(url,payload,content_type='application/json').status_code,200)
        self.assertEqual(self.client.post(url,payload,content_type='application/json').status_code,409)
        product_id=self.order.snapshot['product']['id']
        from trading.models import Product
        Product.objects.filter(pk=product_id).update(contract_origin='China',
            contract_hs_code='390210',contract_packing='25 kg bags')
        values=details_data(self.case.sales,self.order)['values']
        for key,expected in [('seller_name','Verified Seller Ltd'),('bank_account','ACCOUNT-123'),
                             ('origin','China'),('hs_code','390210'),('packing','25 kg bags'),
                             ('load_port','Shanghai')]:
            self.assertEqual(values[key],expected)
        self.assertFalse(values['latest_shipment'])
        save_details(actor=self.case.sales,order_id=self.order.pk,expected_revision=self.order.revision,
                     values={'seller_name':'Order-specific Seller'})
        self.assertEqual(details_data(self.case.sales,self.order)['values']['seller_name'],'Order-specific Seller')

    def test_saved_snapshot_stays_fixed_and_can_be_applied_to_order(self):
        values={key:complete_values()[key] for key in (
            'seller_name','seller_address','seller_tel','load_port','bank_name','bank_swift',
            'bank_address','bank_account','trader1_name','trader1_email',
            'operations_name','operations_email')}
        with self.assertRaisesMessage(ValidationError,'contract_preset_incomplete'):
            create_preset_snapshot(actor=self.case.admin,expected_revision=0,label='Incomplete')
        save_preset(actor=self.case.admin,expected_revision=0,values=values)
        self.client.force_login(self.case.admin)
        response=self.client.post('/app/api/contract-preset/snapshots/',
                                  {'expected_revision':1,'label':'Original seller'},
                                  content_type='application/json')
        self.assertEqual(response.status_code,201)
        created=response.json()
        snapshot=ContractPresetSnapshot.objects.get()
        self.assertEqual(created['snapshots'][0]['label'],'Original seller')
        with self.assertRaisesMessage(ValidationError,'contract_snapshot_exists'):
            create_preset_snapshot(actor=self.case.admin,expected_revision=1,label='Duplicate')
        save_preset(actor=self.case.admin,expected_revision=1,
                    values={'seller_name':'New seller','seller_fax':'New fax'})
        snapshot.refresh_from_db()
        self.assertEqual(snapshot.values['seller_name'],'Test seller Ltd')
        with self.assertRaises(PermissionDenied):
            apply_preset_snapshot(actor=self.case.customer,order_id=self.order.pk,
                                  expected_revision=self.order.revision,snapshot_id=snapshot.pk)
        self.client.force_login(self.case.sales)
        response=self.client.post(f'/app/api/orders/{self.order.pk}/contract-preset/apply/',
                                  {'expected_revision':self.order.revision,'snapshot_id':snapshot.pk},
                                  content_type='application/json')
        self.assertEqual(response.status_code,200)
        result=response.json()
        self.assertEqual(result['values']['seller_name'],'Test seller Ltd')
        self.assertEqual(result['values']['seller_fax'],'')
        self.assertEqual(result['values']['bank_account'],'TEST-ACCOUNT-NOT-FOR-PAYMENT')
        self.assertEqual(result['applied_snapshot_id'],snapshot.pk)
        self.assertEqual(generation_context(self.order,preview=True)['details']['seller_name'],'Test seller Ltd')
        self.assertNotEqual(result['values']['buyer_name'],'')
        with self.assertRaisesMessage(ValidationError,'version_conflict'):
            apply_preset_snapshot(actor=self.case.sales,order_id=self.order.pk,
                                  expected_revision=self.order.revision,snapshot_id=snapshot.pk)

    def test_real_pdf_uses_exact_order_terms_and_all_template_clauses(self):
        self.save_complete(buyer_name='买方测试企业 Test Buyer')
        contract = self.generate()
        reader = PdfReader(BytesIO(document_path(contract.document.storage_name).read_bytes()))
        text = '\n'.join(page.extract_text() for page in reader.pages)
        self.assertGreaterEqual(len(reader.pages),5)
        for expected in ['1.1234', '1000.500', '1123.96', 'FOB Shanghai', 'Net 30',
                         'GENERAL TERMS AND CONDITIONS', '19.HEADINGS', 'COMPANY STAMP',
                         'TEST-ACCOUNT-NOT-FOR-PAYMENT', 'Original customer requirement']:
            self.assertIn(expected,text)
        self.assertEqual(contract.generation_snapshot['amount'],'1123.96')
        self.assertIn('96/100 ONLY',contract.generation_snapshot['amount_words'])
        self.assertNotIn('@Model',text)
        self.assertNotIn('[BUYER',text)
        self.assertNotIn('8 MARINA VIEW',text)
        self.assertNotIn('Not yet issued',text)
        self.order.refresh_from_db()
        confirm_contract(actor=self.case.customer,contract_id=contract.pk,expected_revision=self.order.revision)
        self.order.refresh_from_db()
        mark_executing(actor=self.case.sales,order_id=self.order.pk,expected_revision=self.order.revision)

    def test_html_autoescapes_customer_fields_and_uses_actual_currency(self):
        self.save_complete(buyer_name='<script>alert(1)</script>')
        context=generation_context(self.order)
        html=render_contract(context)
        self.assertIn('&lt;script&gt;',html)
        self.assertNotIn('<script>alert(1)</script>',html)
        self.assertEqual(number_words(100000001),'ONE HUNDRED MILLION ONE')
        for currency,expected in [('CNY','CHINESE YUAN'),('EUR','EUROS')]:
            snapshot=self.order.snapshot.copy()
            snapshot['quote']={**snapshot['quote'],'currency':currency}
            with patch('trading.contract_generation.current_snapshot',return_value=snapshot):
                context=generation_context(self.order)
                self.assertTrue(context['amount_words'].startswith(expected))
                self.assertIn(currency+' '+context['unit_price'],render_contract(context))

    def test_contract_clauses_are_editable_in_draft_and_frozen_in_generated_version(self):
        changed = 'LIMITATION OF LIABILITY-Reviewed for this order <script>alert(1)</script>'
        self.save_complete(clause_general_7=changed,
                           clause_additional_conditions='ADDITIONAL CONDITIONS:\n1) Agreed for this order.')
        data = details_data(self.case.sales, self.order)
        self.assertEqual(data['values']['clause_general_7'], changed)
        self.assertEqual(data['clause_defaults']['clause_general_7'], DEFAULT_CLAUSES['clause_general_7'])
        html = render_contract(generation_context(self.order, preview=True))
        self.assertIn('Reviewed for this order &lt;script&gt;', html)
        self.assertNotIn('<script>alert(1)</script>', html)
        self.assertIn('1) Agreed for this order.', html)
        self.assertNotIn(DEFAULT_CLAUSES['clause_general_7'], html)
        with self.assertRaises(PermissionDenied):
            save_details(actor=self.case.customer, order_id=self.order.pk,
                         expected_revision=self.order.revision, values={'clause_general_7':'Changed by buyer'})
        with patch('trading.contract_generation.render_pdf', side_effect=lambda _:pdf_upload().read()):
            contract = self.generate()
        self.assertEqual(contract.generation_snapshot['details']['clause_general_7'], changed)
        self.assertEqual(contract.generation_snapshot['details']['clause_additional_conditions'],
                         'ADDITIONAL CONDITIONS:\n1) Agreed for this order.')

    def test_generation_failure_and_concurrent_update_leave_no_document(self):
        self.save_complete()
        with patch('trading.contract_generation.render_pdf',side_effect=ValidationError('contract_renderer_unavailable')):
            with self.assertRaises(ValidationError):
                self.generate()
        self.assertFalse(StoredDocument.objects.exists())
        def concurrent_save(_):
            save_details(actor=self.case.sales,order_id=self.order.pk,expected_revision=self.order.revision,
                         values={'packing':'Revised packing'})
            return pdf_upload().read()
        with patch('trading.contract_generation.render_pdf',side_effect=concurrent_save):
            with self.assertRaisesMessage(ValidationError,'version_conflict'):
                self.generate()
        self.assertFalse(StoredDocument.objects.exists())
        self.assertFalse(ContractRevision.objects.exists())

    def test_version_snapshot_and_duplicate_request_protection(self):
        self.save_complete()
        with patch('trading.contract_generation.render_pdf',side_effect=lambda _:pdf_upload().read()):
            first=self.generate()
            with self.assertRaisesMessage(ValidationError,'version_conflict'):
                self.generate()
            self.order.refresh_from_db()
            confirm_contract(actor=self.case.customer,contract_id=first.pk,expected_revision=self.order.revision)
            self.order.refresh_from_db()
            mark_executing(actor=self.case.sales,order_id=self.order.pk,expected_revision=self.order.revision)
            self.save_complete(bank_account='REVISED-TEST-ACCOUNT')
            with self.assertRaisesMessage(ValidationError,'pause_acknowledgement_required'):
                self.generate(reason='Changed bank')
            second=self.generate(reason='Changed bank',pause_acknowledgement=True)
        first.refresh_from_db()
        self.assertEqual(first.generation_snapshot['details']['bank_account'],'TEST-ACCOUNT-NOT-FOR-PAYMENT')
        self.assertEqual(second.generation_snapshot['details']['bank_account'],'REVISED-TEST-ACCOUNT')
        self.assertNotEqual(first.document_id,second.document_id)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status,'pending_contract')
        with self.assertRaises(ValidationError):
            mark_executing(actor=self.case.sales,order_id=self.order.pk,expected_revision=self.order.revision)
        with self.assertRaises(ValidationError):
            first.save()

    def test_api_preview_and_generate(self):
        self.save_complete()
        self.client.force_login(self.case.sales)
        preview=self.client.get(f'/app/api/orders/{self.order.pk}/contract-preview/?revision={self.order.revision}')
        self.assertEqual(preview.status_code,200)
        self.assertContains(preview,'Test buyer Ltd')
        with patch('trading.contract_generation.render_pdf',side_effect=lambda _:pdf_upload().read()):
            response=self.client.post(f'/app/api/orders/{self.order.pk}/contracts/generate/',
                                     {'expected_revision':self.order.revision},content_type='application/json')
        self.assertEqual(response.status_code,201)
        self.assertEqual(response.json()['contracts'][0]['source'],'generated')


    def test_preview_without_retyping_or_saving_certified_company_details(self):
        self.client.force_login(self.case.sales)
        response=self.client.get(f'/app/api/orders/{self.order.pk}/contract-preview/?revision={self.order.revision}')
        self.assertEqual(response.status_code,200)
        self.assertContains(response,self.order.snapshot['buyer']['name'])
        self.assertContains(response,'1123.96')
        self.assertContains(response,'[To be completed]')
        self.assertContains(response,'DRAFT')
        self.assertFalse(OrderContractDetails.objects.exists())
        self.assertFalse(ContractRevision.objects.exists())
        with self.assertRaisesMessage(ValidationError,'contract_details_required'):
            self.generate()

    def test_legacy_order_prefers_approved_certification_and_quote_author(self):
        from trading.models import CompanySubmission
        from trading.contract_generation import initial_details
        CompanySubmission.objects.create(company=self.case.company,revision=1,
            snapshot={'full_registered_name':'Certified Buyer','registered_address':'Certified address',
                      'phone':'555000'},status='approved',submitted_by=self.case.customer)
        CompanySubmission.objects.create(company=self.case.company,revision=2,
            snapshot={'full_registered_name':'Unapproved edit'},status='pending',submitted_by=self.case.customer)
        self.order.snapshot={key:value for key,value in self.order.snapshot.items() if key!='buyer'}
        self.order.company.assigned_sales=None
        values=initial_details(self.order)
        self.assertEqual(values['buyer_name'],'Certified Buyer')
        self.assertEqual(values['buyer_address'],'Certified address')
        self.assertEqual(values['buyer_tel'],'555000')
        self.assertEqual(values['trader1_email'],self.order.accepted_quote.created_by.email)
        self.assertNotIn('bank_account',values)
        self.assertNotIn('seller_name',values)
