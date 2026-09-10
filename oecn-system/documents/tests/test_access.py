from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.test import Client, override_settings
from django.core.files.uploadedfile import SimpleUploadedFile

from accounts.models import Company, Membership, User
from documents.services import accessible_document
from documents.storage import MAX_BYTES, document_path
from documents.tests.test_storage import DocumentCase, image_upload
from events.models import AuditEvent


class AccessTests(DocumentCase):
    def setUp(self):
        super().setUp()
        self.document = self.store()
        self.url = f'/app/api/documents/{self.document.pk}/download/'

    def test_authorized_download_original_bytes_and_headers_and_audit(self):
        for user in [self.customer, self.peer, self.sales, self.admin]:
            self.client.force_login(user)
            response = self.client.get(self.url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(b''.join(response.streaming_content), document_path(self.document.storage_name).read_bytes())
            self.assertEqual(response['Content-Type'], 'image/png')
            self.assertTrue(response['Content-Disposition'].startswith('attachment;'))
            self.assertEqual(response['X-Content-Type-Options'], 'nosniff')
            self.assertIn('no-store', response['Cache-Control'])
        self.assertEqual(AuditEvent.objects.filter(action='document.downloaded').count(), 4)

    def test_anonymous_cross_company_and_unassigned_sales_denied(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)
        for user in [self.outsider, self.other_sales]:
            self.client.force_login(user)
            response = self.client.get(self.url)
            self.assertEqual(response.status_code, 403)
            self.assertNotIn(self.document.original_name, response.content.decode())
            with self.assertRaises(PermissionDenied):
                self.store(actor=user)
        with self.assertRaises(PermissionDenied):
            self.store(actor=AnonymousUser())
        self.assertFalse(AuditEvent.objects.filter(action='document.downloaded').exists())

    def test_old_urls_recheck_sales_assignment_membership_and_active_flag(self):
        self.client.force_login(self.sales)
        Company.objects.filter(pk=self.company.pk).update(assigned_sales=self.other_sales)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        with self.assertRaises(PermissionDenied):
            accessible_document(actor=self.sales, document_id=self.document.pk)
        self.client.force_login(self.customer)
        Membership.objects.filter(user=self.customer).delete()
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.client.force_login(self.peer)
        User.objects.filter(pk=self.peer.pk).update(is_active=False)
        self.assertIn(self.client.get(self.url).status_code, [401, 403])
        with self.assertRaises(PermissionDenied):
            accessible_document(actor=self.peer, document_id=self.document.pk)

    def test_missing_document_returns_no_file_and_private_directory_never_served(self):
        self.client.force_login(self.customer)
        document_path(self.document.storage_name).unlink()
        self.assertEqual(self.client.get(self.url).status_code, 404)
        for url in ['/media/', '/never-public-media/', '/var/private-media/',
                    f'/never-public-media/{self.document.storage_name}', '/app/api/documents/../secret.key']:
            self.assertNotEqual(self.client.get(url).status_code, 200)

    def test_product_files_require_admin_upload_and_logged_in_download(self):
        for actor in [self.customer, self.sales]:
            with self.assertRaises(PermissionDenied):
                self.store(actor=actor, company_id=None, kind='product')
        document = self.store(actor=self.admin, company_id=None, kind='product')
        url = f'/app/api/documents/{document.pk}/download/'
        self.assertEqual(self.client.get(url).status_code, 401)
        self.client.force_login(self.outsider)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(b''.join(response.streaming_content))

    def test_customer_cannot_upload_a_contract(self):
        with self.assertRaises(PermissionDenied):
            self.store(kind='contract')
        self.store(actor=self.sales, kind='contract')

    def test_multipart_upload_checks_csrf_and_ignores_no_authority_fields(self):
        self.client.force_login(self.customer)
        response = self.client.post('/app/api/documents/', {
            'kind': 'license', 'company_id': self.company.pk, 'file': image_upload()})
        self.assertEqual(response.status_code, 201)
        bad = self.client.post('/app/api/documents/', {
            'kind': 'license', 'company_id': self.company.pk, 'role': 'admin', 'file': image_upload()})
        self.assertEqual(bad.status_code, 400)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.customer)
        self.assertEqual(csrf.post('/app/api/documents/', {
            'kind': 'license', 'company_id': self.company.pk, 'file': image_upload()}).status_code, 403)

    def test_storage_failure_is_explicit_http_error(self):
        self.client.force_login(self.customer)
        with patch('documents.storage.write_file', side_effect=OSError('disk full')):
            response = self.client.post('/app/api/documents/', {
                'kind': 'license', 'company_id': self.company.pk, 'file': image_upload()})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['error'], 'file_storage_unavailable')

    @override_settings(FILE_UPLOAD_HANDLERS=[
        'documents.storage.SizeLimitUploadHandler',
        'django.core.files.uploadhandler.MemoryFileUploadHandler',
        'django.core.files.uploadhandler.TemporaryFileUploadHandler',
    ])
    def test_streaming_oversize_rejected_with_explicit_error(self):
        self.client.force_login(self.customer)
        response = self.client.post('/app/api/documents/', {
            'kind': 'license', 'company_id': self.company.pk,
            'file': SimpleUploadedFile('too-large.pdf', b'0' * (MAX_BYTES + 1))})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error'], 'file_too_large')

    @override_settings(FILE_UPLOAD_HANDLERS=[
        'documents.storage.SizeLimitUploadHandler',
        'django.core.files.uploadhandler.MemoryFileUploadHandler',
        'django.core.files.uploadhandler.TemporaryFileUploadHandler',
    ])
    def test_streaming_multiple_files_cannot_bypass_total_limit(self):
        self.client.force_login(self.customer)
        response = self.client.post('/app/api/documents/', {
            'kind': 'license', 'company_id': self.company.pk,
            'file': [SimpleUploadedFile('one.pdf', b'0' * (MAX_BYTES // 2 + 1)),
                     SimpleUploadedFile('two.pdf', b'0' * (MAX_BYTES // 2 + 1))]})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error'], 'file_too_large')

    def test_missing_or_multiple_files_rejected_without_success(self):
        self.client.force_login(self.customer)
        for files, code in [({}, 'file_required'),
                            ({'file': [image_upload(), image_upload()]}, 'multiple_files_not_allowed')]:
            response = self.client.post('/app/api/documents/', {
                'kind': 'license', 'company_id': self.company.pk, **files})
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json()['error'], code)
