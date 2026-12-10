from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client, TestCase
from unittest.mock import patch
from accounts.models import Company, Membership, User
from trading.models import Product, Inquiry, InquiryRevision
from trading.inquiries import save_inquiry, submit_inquiry, request_change, clarify_product
from events.models import AuditEvent, Notification


class InquiryTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user('inquiry-admin@example.test', role='admin')
        self.sales = User.objects.create_user('inquiry-sales@example.test', role='sales')
        self.company = Company.objects.create(name='Inquiry Test Company', assigned_sales=self.sales)
        self.customer = User.objects.create_user('inquiry-buyer@example.test')
        self.peer = User.objects.create_user('inquiry-peer@example.test')
        Membership.objects.create(user=self.customer, company=self.company)
        Membership.objects.create(user=self.peer, company=self.company)
        self.other_company = Company.objects.create(name='Other Inquiry Company')
        self.other = User.objects.create_user('inquiry-other@example.test')
        Membership.objects.create(user=self.other, company=self.other_company)
        self.product = Product.objects.create(model='TEST PP', family='pp', name_en='Test resin', name_zh='测试树脂')
        self.data = {'product_id': self.product.pk, 'quantity': '10.125', 'unit': 'kg', 'currency': 'USD',
                     'target_price': '2.3456', 'budget': '25.00', 'requirements': 'Only test material',
                     'trade_terms': 'FOB', 'transport_mode': 'Sea', 'destination': 'Test port',
                     'delivery_date': '2099-01-01', 'payment_terms': 'T/T'}

    def draft(self):
        return save_inquiry(actor=self.customer, data=self.data)

    def submit(self):
        inquiry = self.draft()
        return submit_inquiry(actor=self.customer, inquiry_id=inquiry.pk, expected_revision=inquiry.revision)

    def test_draft_is_persistent_and_company_scoped(self):
        inquiry = self.draft()
        self.assertEqual(Inquiry.objects.get(pk=inquiry.pk).quantity_milli, 10125)
        self.assertEqual(inquiry.company, self.company)
        self.assertEqual(inquiry.created_by, self.customer)
        self.assertEqual(inquiry.status, 'draft')
        inquiry = save_inquiry(actor=self.peer, inquiry_id=inquiry.pk, expected_revision=inquiry.revision,
                               data={'quantity': '20'})
        self.assertEqual(inquiry.quantity_milli, 20000)
        with self.assertRaises(PermissionDenied):
            save_inquiry(actor=self.other, inquiry_id=inquiry.pk, expected_revision=inquiry.revision,
                         data={'quantity': '1'})

    def test_unverified_company_can_submit_immutable_snapshot(self):
        inquiry = self.submit()
        self.assertEqual(inquiry.status, 'submitted')
        self.assertEqual(self.company.verification_status, 'draft')
        revision = InquiryRevision.objects.get(inquiry=inquiry)
        self.assertEqual(revision.snapshot['quantity_milli'], 10125)
        with self.assertRaises(ValidationError):
            save_inquiry(actor=self.customer, inquiry_id=inquiry.pk, expected_revision=inquiry.revision,
                         data={'quantity': '99'})

    def test_untrusted_fields_and_invalid_numbers_rejected(self):
        for bad in ({'company_id': self.other_company.pk}, {'status': 'submitted'}, {'created_by': self.other.pk},
                    {'quantity': '-1'}, {'quantity': 'NaN'}, {'quantity': '1.1234'}, {'currency': 'XXX'},
                    {'unit': 'tonnes'}, {'product_id': [self.product.pk]}):
            with self.subTest(bad=bad), self.assertRaises(ValidationError):
                save_inquiry(actor=self.customer, data={**self.data, **bad})

    def test_partial_draft_allowed_but_incomplete_submission_rejected(self):
        inquiry = save_inquiry(actor=self.customer, data={'requirements': 'Still choosing a material'})
        self.assertIsNone(inquiry.product_id)
        self.assertIsNone(inquiry.quantity_milli)
        with self.assertRaisesMessage(ValidationError, 'inquiry_fields_required'):
            submit_inquiry(actor=self.customer, inquiry_id=inquiry.pk, expected_revision=inquiry.revision)
        self.assertFalse(InquiryRevision.objects.exists())

    def test_unknown_material_can_be_submitted_and_sales_binds_versioned_product(self):
        self.data['product_id'] = None
        inquiry = self.submit()
        before = InquiryRevision.objects.get(inquiry=inquiry)
        self.assertIsNone(before.snapshot['product'])
        inquiry = clarify_product(actor=self.sales, inquiry_id=inquiry.pk, product_id=self.product.pk,
                                   note='Discussed test grade with buyer', expected_revision=inquiry.revision)
        before.refresh_from_db()
        self.assertIsNone(before.snapshot['product'])
        self.assertEqual(inquiry.product_id, self.product.pk)
        self.assertEqual(InquiryRevision.objects.filter(inquiry=inquiry).count(), 2)
        self.assertTrue(Notification.objects.filter(recipient=self.customer,
            event__action='inquiry.product_clarified').exists())

    def test_customer_request_does_not_overwrite_snapshot_and_retry_deduplicates(self):
        inquiry = self.submit()
        before = InquiryRevision.objects.get(inquiry=inquiry).snapshot
        change = request_change(actor=self.peer, inquiry_id=inquiry.pk, note='Please quote 15 kg instead.')
        retry = request_change(actor=self.peer, inquiry_id=inquiry.pk, note='Please quote 15 kg instead.')
        self.assertEqual(change.pk, retry.pk)
        inquiry.refresh_from_db()
        self.assertEqual(inquiry.quantity_milli, 10125)
        self.assertEqual(InquiryRevision.objects.get(inquiry=inquiry).snapshot, before)
        self.assertEqual(AuditEvent.objects.filter(action='inquiry.change_requested').count(), 1)

    def test_history_cannot_be_overwritten_or_deleted(self):
        inquiry = self.submit()
        revision = InquiryRevision.objects.get(inquiry=inquiry)
        with self.assertRaises(ValidationError):
            revision.save()
        with self.assertRaises(ValidationError):
            InquiryRevision.objects.filter(pk=revision.pk).update(snapshot={})
        with self.assertRaises(ValidationError):
            revision.delete()

    def test_sales_scope_is_rechecked_after_reassignment(self):
        inquiry = self.submit()
        new_sales = User.objects.create_user('new-inquiry-sales@example.test', role='sales')
        self.company.assigned_sales = new_sales
        self.company.save(update_fields=['assigned_sales'])
        self.client.force_login(self.sales)
        self.assertEqual(self.client.get(f'/app/api/inquiries/{inquiry.pk}/').status_code, 403)
        self.client.force_login(new_sales)
        self.assertEqual(self.client.get(f'/app/api/inquiries/{inquiry.pk}/').status_code, 200)
        with self.assertRaises(PermissionDenied):
            clarify_product(actor=self.sales, inquiry_id=inquiry.pk, product_id=self.product.pk,
                            note='No longer assigned', expected_revision=inquiry.revision)

    def test_customer_and_other_sales_cannot_clarify_product(self):
        self.data['product_id'] = None
        inquiry = self.submit()
        unrelated = User.objects.create_user('unrelated-inquiry-sales@example.test', role='sales')
        for actor in (self.customer, self.other, unrelated):
            with self.assertRaises(PermissionDenied):
                clarify_product(actor=actor, inquiry_id=inquiry.pk, product_id=self.product.pk,
                                note='Not authorized', expected_revision=inquiry.revision)

    def test_stale_edit_repeat_submit_and_product_unavailable(self):
        inquiry = self.draft()
        with self.assertRaisesMessage(ValidationError, 'version_conflict'):
            save_inquiry(actor=self.customer, inquiry_id=inquiry.pk, expected_revision=0, data={'quantity': '1'})
        submitted = submit_inquiry(actor=self.customer, inquiry_id=inquiry.pk, expected_revision=inquiry.revision)
        again = submit_inquiry(actor=self.customer, inquiry_id=inquiry.pk, expected_revision=inquiry.revision)
        self.assertEqual(submitted.pk, again.pk)
        self.assertEqual(InquiryRevision.objects.filter(inquiry=inquiry).count(), 1)
        self.assertEqual(AuditEvent.objects.filter(action='inquiry.submitted').count(), 1)
        draft = self.draft()
        self.product.is_active = False
        self.product.save(update_fields=['is_active'])
        with self.assertRaisesMessage(ValidationError, 'product_unavailable'):
            submit_inquiry(actor=self.customer, inquiry_id=draft.pk, expected_revision=draft.revision)

    def test_assigned_submission_notifies_sales_and_admin(self):
        inquiry = self.draft()
        submit_inquiry(actor=self.customer, inquiry_id=inquiry.pk, expected_revision=inquiry.revision)
        recipients = set(Notification.objects.filter(event__action='inquiry.submitted',
            event__target=f'inquiry:{inquiry.pk}').values_list('recipient_id', flat=True))
        self.assertEqual(recipients, {self.sales.pk, self.admin.pk})

    def test_change_request_falls_back_to_active_admin_when_sales_is_inactive_or_unassigned(self):
        inquiry = self.submit()
        User.objects.create_user('inactive-admin@example.test', role='admin', is_active=False)
        for assignment in ('active', 'inactive', 'unassigned'):
            with self.subTest(assignment=assignment):
                self.sales.is_active = assignment == 'active'
                self.sales.save(update_fields=['is_active'])
                self.company.assigned_sales = self.sales if assignment != 'unassigned' else None
                self.company.save(update_fields=['assigned_sales'])
                change = request_change(actor=self.customer, inquiry_id=inquiry.pk, note=assignment)
                recipients = set(Notification.objects.filter(event__target=f'inquiry_change:{change.pk}')
                                 .values_list('recipient_id', flat=True))
                self.assertEqual(recipients, {self.sales.pk} if assignment == 'active' else {self.admin.pk})

    def test_unassigned_submission_notifies_admin_and_event_failure_rolls_back(self):
        self.company.assigned_sales = None
        self.company.save(update_fields=['assigned_sales'])
        inquiry = self.draft()
        with patch('trading.inquiries.record_event', side_effect=RuntimeError('forced event failure')):
            with self.assertRaises(RuntimeError):
                submit_inquiry(actor=self.customer, inquiry_id=inquiry.pk, expected_revision=inquiry.revision)
        inquiry.refresh_from_db()
        self.assertEqual(inquiry.status, 'draft')
        self.assertFalse(InquiryRevision.objects.filter(inquiry=inquiry).exists())
        submit_inquiry(actor=self.customer, inquiry_id=inquiry.pk, expected_revision=inquiry.revision)
        self.assertTrue(Notification.objects.filter(recipient=self.admin, event__action='inquiry.submitted').exists())

    def test_cross_browser_api_persistence_scope_and_error_responses(self):
        self.client.force_login(self.customer)
        response = self.client.post('/app/api/inquiries/', self.data, content_type='application/json')
        self.assertEqual(response.status_code, 201)
        inquiry_id = response.json()['id']
        another_browser = Client()
        another_browser.force_login(self.peer)
        persisted = another_browser.get(f'/app/api/inquiries/{inquiry_id}/')
        self.assertEqual(persisted.status_code, 200)
        self.assertEqual(persisted.json()['quantity'], '10.125')
        self.assertEqual(persisted.json()['requirements'], 'Only test material')
        outsider = Client()
        outsider.force_login(self.other)
        self.assertEqual(outsider.get('/app/api/inquiries/').json()['inquiries'], [])
        self.assertEqual(outsider.get(f'/app/api/inquiries/{inquiry_id}/').status_code, 403)
        self.assertEqual(outsider.post(f'/app/api/inquiries/{inquiry_id}/submit/',
            {'expected_revision': 1}, content_type='application/json').status_code, 403)
        response = self.client.post('/app/api/inquiries/', {**self.data, 'quantity': 'bad'},
                                    content_type='application/json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('error', response.json())
        self.assertEqual(Inquiry.objects.count(), 1)

    def test_api_submit_change_and_clarify(self):
        self.data['product_id'] = None
        inquiry = self.draft()
        self.client.force_login(self.customer)
        response = self.client.post(f'/app/api/inquiries/{inquiry.pk}/submit/',
            {'expected_revision': inquiry.revision}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        response = self.client.post(f'/app/api/inquiries/{inquiry.pk}/changes/',
            {'note': 'Please find a suitable test grade'}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.client.force_login(self.sales)
        response = self.client.post(f'/app/api/inquiries/{inquiry.pk}/clarify-product/',
            {'expected_revision': inquiry.revision, 'product_id': self.product.pk, 'note': 'Agreed test model'},
            content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()['revisions']), 2)

    def test_mutations_require_csrf_and_active_customer_membership(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.customer)
        self.assertEqual(csrf_client.post('/app/api/inquiries/', self.data,
            content_type='application/json').status_code, 403)
        unbound = User.objects.create_user('unbound-inquiry@example.test')
        with self.assertRaises(PermissionDenied):
            save_inquiry(actor=unbound, data=self.data)
        User.objects.filter(pk=self.customer.pk).update(is_active=False)
        with self.assertRaises(PermissionDenied):
            save_inquiry(actor=self.customer, data=self.data)

    def test_ordered_inquiries_reject_requirements_changes_and_product_binding(self):
        inquiry = self.submit()
        Inquiry.objects.filter(pk=inquiry.pk).update(status='ordered')
        with self.assertRaisesMessage(ValidationError, 'inquiry_locked'):
            request_change(actor=self.customer, inquiry_id=inquiry.pk, note='Change ordered item')
        with self.assertRaisesMessage(ValidationError, 'inquiry_locked'):
            clarify_product(actor=self.sales, inquiry_id=inquiry.pk, product_id=self.product.pk,
                            note='Change ordered item', expected_revision=inquiry.revision)
