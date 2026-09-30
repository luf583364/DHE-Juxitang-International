from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.test import override_settings
from tempfile import TemporaryDirectory
from unittest.mock import patch
from accounts.models import Company, Membership, User
from documents.services import store_document
from documents.storage import document_path
from documents.tests.test_storage import image_upload
from events.models import AuditEvent, Notification
from trading.models import CompanySubmission
from trading.services import save_company, submit_company, review_company


class VerificationTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        settings = override_settings(MEDIA_ROOT=temp.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.admin = User.objects.create_user('verification-admin@example.test', role='admin')
        self.customer = User.objects.create_user('verification-buyer@example.test')
        self.sales = User.objects.create_user('verification-sales@example.test', role='sales')
        self.company = Company.objects.create(name='Test enterprise', assigned_sales=self.sales)
        Membership.objects.create(user=self.customer, company=self.company)

    def ready(self):
        documents = {kind: store_document(actor=self.customer, company_id=self.company.pk,
                     kind=kind, uploaded_file=image_upload()).pk for kind in ('license', 'registration')}
        self.company = save_company(actor=self.customer, company_id=self.company.pk,
            expected_revision=self.company.revision, data={
                'full_registered_name': 'Testing Incorporated', 'country': 'Test country',
                'registration_number': 'TEST-ONLY-001', 'registered_address': 'Test street 1',
                'head_office_address': 'Test street 2', 'phone': '+1 555 0100', 'documents': documents})
        return self.company

    def submit(self):
        return submit_company(actor=self.customer, company_id=self.company.pk,
                              expected_revision=self.company.revision)

    def approve(self):
        submission = self.submit()
        review_company(actor=self.admin, submission_id=submission.pk, approve=True)
        self.company.refresh_from_db()
        return submission

    def test_save_draft_does_not_mean_verified_and_submit_requires_documents(self):
        company = save_company(actor=self.customer, company_id=self.company.pk,
                               data={'phone': '+1 555 0100'}, expected_revision=0)
        self.assertEqual(company.verification_status, 'draft')
        with self.assertRaises(ValidationError):
            submit_company(actor=self.customer, company_id=company.pk, expected_revision=company.revision)

    def test_cannot_edit_another_company_or_forge_status(self):
        other = Company.objects.create(name='Other')
        with self.assertRaises(PermissionDenied):
            save_company(actor=self.customer, company_id=other.pk, data={'name': 'hack'}, expected_revision=0)
        with self.assertRaises(ValidationError):
            save_company(actor=self.customer, company_id=self.company.pk,
                         data={'verification_status': 'approved'}, expected_revision=0)

    def test_return_requires_reason_and_resubmission_preserves_history(self):
        self.ready()
        first = self.submit()
        with self.assertRaisesMessage(ValidationError, 'reason_required'):
            review_company(actor=self.admin, submission_id=first.pk, approve=False)
        review_company(actor=self.admin, submission_id=first.pk, approve=False, reason='Upload clearer test license')
        self.company.refresh_from_db()
        second = self.submit()
        self.assertGreater(second.revision, first.revision)
        first.refresh_from_db()
        self.assertEqual(first.reason, 'Upload clearer test license')
        self.assertEqual(first.status, 'returned')
        self.assertEqual(CompanySubmission.objects.count(), 2)
        self.assertTrue(Notification.objects.filter(recipient=self.customer, event__action='company.returned').exists())

    def test_sales_cannot_approve_or_edit_even_assigned_company(self):
        self.ready()
        submission = self.submit()
        with self.assertRaises(PermissionDenied):
            review_company(actor=self.sales, submission_id=submission.pk, approve=True)
        self.company.refresh_from_db()
        with self.assertRaises(PermissionDenied):
            save_company(actor=self.sales, company_id=self.company.pk, data={'phone': '123'},
                         expected_revision=self.company.revision)

    def test_edit_during_review_cannot_approve_old_snapshot(self):
        self.ready()
        submission = self.submit()
        self.company.refresh_from_db()
        save_company(actor=self.customer, company_id=self.company.pk, data={'phone': 'Changed contact'},
                     expected_revision=self.company.revision)
        with self.assertRaisesMessage(ValidationError, 'version_conflict'):
            review_company(actor=self.admin, submission_id=submission.pk, approve=True)
        self.company.refresh_from_db()
        self.assertEqual(self.company.verification_status, 'draft')
        self.assertEqual(submission.snapshot['phone'], '+1 555 0100')

    def test_critical_change_revokes_approval_but_contact_change_does_not(self):
        self.ready()
        self.approve()
        self.company = save_company(actor=self.customer, company_id=self.company.pk,
            data={'phone': 'Updated phone'}, expected_revision=self.company.revision)
        self.assertEqual(self.company.verification_status, 'approved')
        self.company = save_company(actor=self.customer, company_id=self.company.pk,
            data={'registration_number': 'NEW-TEST-NUMBER'}, expected_revision=self.company.revision)
        self.assertEqual(self.company.verification_status, 'draft')

    def test_replacing_required_document_revokes_approval_and_preserves_old_id(self):
        self.ready()
        submission = self.approve()
        old_id = self.company.documents['license']
        new_document = store_document(actor=self.customer, company_id=self.company.pk,
                                      kind='license', uploaded_file=image_upload())
        self.company = save_company(actor=self.customer, company_id=self.company.pk,
            data={'documents': {**self.company.documents, 'license': new_document.pk}},
            expected_revision=self.company.revision)
        self.assertEqual(self.company.verification_status, 'draft')
        self.assertEqual(submission.snapshot['documents']['license'], old_id)

    def test_invalid_file_kind_other_company_and_missing_file_rejected(self):
        self.ready()
        other = Company.objects.create(name='Private other')
        document = store_document(actor=self.admin, company_id=other.pk,
                                  kind='license', uploaded_file=image_upload())
        for mapping in ({'license': document.pk}, {'license': self.company.documents['registration']},
                        {'license': True}, {'unknown': self.company.documents['license']}):
            with self.assertRaises(ValidationError):
                save_company(actor=self.customer, company_id=self.company.pk, data={'documents': mapping},
                             expected_revision=self.company.revision)
        from documents.models import StoredDocument
        license_doc = StoredDocument.objects.get(pk=self.company.documents['license'])
        document_path(license_doc.storage_name).unlink()
        with self.assertRaisesMessage(ValidationError, 'document_missing'):
            self.submit()

    def test_missing_required_field_and_stale_save_rejected(self):
        self.ready()
        with self.assertRaisesMessage(ValidationError, 'version_conflict'):
            save_company(actor=self.customer, company_id=self.company.pk,
                         data={'name': 'Conflict'}, expected_revision=0)
        self.company = save_company(actor=self.customer, company_id=self.company.pk,
            data={'country': ''}, expected_revision=self.company.revision)
        with self.assertRaisesMessage(ValidationError, 'company_fields_required'):
            self.submit()

    def test_event_failure_rolls_back_company_change(self):
        with patch('events.services.record_event', side_effect=RuntimeError('forced failure')):
            with self.assertRaises(RuntimeError):
                save_company(actor=self.customer, company_id=self.company.pk,
                             data={'phone': 'Changed'}, expected_revision=0)
        self.company.refresh_from_db()
        self.assertEqual(self.company.phone, '')
        self.assertEqual(self.company.revision, 0)

    def test_repeated_submit_creates_single_submission_and_event(self):
        self.ready()
        first = self.submit()
        self.company.refresh_from_db()
        second = self.submit()
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(AuditEvent.objects.filter(action='company.submitted').count(), 1)

    def test_company_api_filters_and_admin_can_create(self):
        self.client.force_login(self.customer)
        response = self.client.get('/app/api/companies/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([company['id'] for company in response.json()['companies']], [self.company.pk])
        response = self.client.post('/app/api/companies/', {'name': 'Unauthorized'}, content_type='application/json')
        self.assertEqual(response.status_code, 403)
        self.client.force_login(self.admin)
        response = self.client.post('/app/api/companies/', {'name': 'Test new business'}, content_type='application/json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['verification_status'], 'draft')

    def test_company_api_review_flow_and_scoped_read(self):
        self.ready()
        self.client.force_login(self.customer)
        response = self.client.post(f'/app/api/companies/{self.company.pk}/submit/',
            {'expected_revision': self.company.revision}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        submission_id = response.json()['id']
        self.client.force_login(self.admin)
        response = self.client.post(f'/app/api/company-submissions/{submission_id}/review/',
                                   {'approve': True}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        outsider = User.objects.create_user('outsider-verification@example.test')
        self.client.force_login(outsider)
        response = self.client.get(f'/app/api/companies/{self.company.pk}/')
        self.assertEqual(response.status_code, 403)
        self.assertNotIn('registered_address', response.json())

    def test_multiple_documents_preserve_snapshot_and_enforce_ownership_kind_and_limit(self):
        self.ready()
        second = store_document(actor=self.customer, company_id=self.company.pk,
            kind='license', uploaded_file=image_upload()).pk
        ids = [self.company.documents['license'], second]
        self.company = save_company(actor=self.customer, company_id=self.company.pk,
            expected_revision=self.company.revision, data={'documents':{**self.company.documents, 'license':ids}})
        submission = self.submit()
        self.assertEqual(submission.snapshot['documents']['license'],ids)
        self.company.refresh_from_db()
        other = Company.objects.create(name='Other tenant')
        foreign = store_document(actor=self.admin, company_id=other.pk,
            kind='license', uploaded_file=image_upload()).pk
        for invalid_ids in [[], ids*3, [ids[0],ids[0]], [foreign], [self.company.documents['registration']], [True]]:
            with self.subTest(ids=invalid_ids), self.assertRaises(ValidationError):
                save_company(actor=self.customer, company_id=self.company.pk,
                    expected_revision=self.company.revision,
                    data={'documents':{**self.company.documents, 'license':invalid_ids}})
        submission.refresh_from_db()
        self.assertEqual(submission.snapshot['documents']['license'],ids)
