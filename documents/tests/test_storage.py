from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.test import TestCase, override_settings

from accounts.models import Company, Membership, User
from documents.models import StoredDocument
from documents.services import file_transaction, store_document
from documents.storage import MAX_BYTES, document_path, write_file


def image_upload(name='test.png', image_format='PNG'):
    from PIL import Image
    buffer = BytesIO()
    Image.new('RGB', (8, 8), 'white').save(buffer, image_format)
    return SimpleUploadedFile(name, buffer.getvalue(), 'application/octet-stream')


def pdf_upload():
    from pypdf import PdfWriter
    buffer = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.write(buffer)
    return SimpleUploadedFile('test.pdf', buffer.getvalue(), 'application/pdf')


class DocumentCase(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = override_settings(MEDIA_ROOT=self.temp.name)
        self.settings.enable()
        self.addCleanup(self.settings.disable)
        self.admin = User.objects.create_user('admin@example.test', role='admin')
        self.sales = User.objects.create_user('sales@example.test', role='sales')
        self.other_sales = User.objects.create_user('other-sales@example.test', role='sales')
        self.company = Company.objects.create(name='Test A', assigned_sales=self.sales)
        self.other = Company.objects.create(name='Test B', assigned_sales=self.other_sales)
        self.customer = User.objects.create_user('buyer@example.test')
        self.peer = User.objects.create_user('peer@example.test')
        self.outsider = User.objects.create_user('outsider@example.test')
        Membership.objects.create(user=self.customer, company=self.company)
        Membership.objects.create(user=self.peer, company=self.company)
        Membership.objects.create(user=self.outsider, company=self.other)

    def store(self, uploaded_file=None, **kwargs):
        return store_document(actor=kwargs.pop('actor', self.customer),
                              company_id=kwargs.pop('company_id', self.company.pk),
                              kind=kwargs.pop('kind', 'license'),
                              uploaded_file=uploaded_file or image_upload(), **kwargs)

    def files(self):
        return list(Path(self.temp.name).rglob('*'))


class StorageTests(DocumentCase):
    def test_valid_types_preserve_original_bytes_and_metadata(self):
        for upload in [image_upload(), image_upload('test.jpg', 'JPEG'), pdf_upload()]:
            raw = upload.read()
            upload.seek(0)
            doc = self.store(upload)
            self.assertEqual(document_path(doc.storage_name).read_bytes(), raw)
            self.assertEqual(doc.size, len(raw))
            self.assertNotEqual(doc.storage_name, doc.original_name)
            self.assertEqual(len(doc.sha256), 64)

    def test_rejects_spoofed_extensions_truncated_images_and_fake_pdf(self):
        invalid = [image_upload('photo.jpg'), SimpleUploadedFile('x.png', b'<html>evil</html>'),
                   SimpleUploadedFile('x.svg', b'<svg/>'), SimpleUploadedFile('x.pdf', b'%PDF-1.7\nnot a PDF\n%%EOF'),
                   SimpleUploadedFile('x.png', image_upload().read()[:45]), SimpleUploadedFile('x.exe', b'MZ')]
        for upload in invalid:
            with self.subTest(upload=upload.name), self.assertRaises(ValidationError):
                self.store(upload)
        self.assertFalse(StoredDocument.objects.exists())
        self.assertFalse(self.files())

    def test_enforces_actual_byte_limit_not_reported_upload_size(self):
        upload = SimpleUploadedFile('large.pdf', b'x' * (MAX_BYTES + 1))
        upload.size = 1
        with self.assertRaises(ValidationError):
            self.store(upload)
        self.assertFalse(self.files())

    def test_path_traversal_rejected_and_file_name_never_used_as_path(self):
        for value in ['../secret.key', 'C:/secret.key', '..\\secret.key', '/tmp/x', 'abc/def']:
            with self.assertRaises(ValidationError):
                document_path(value)
        upload = image_upload()
        upload._name = '../secret.png'
        with self.assertRaises(ValidationError):
            self.store(upload)
        self.assertFalse(self.files())

    def test_database_failure_cleans_new_file(self):
        with patch.object(StoredDocument.objects, 'create', side_effect=RuntimeError('DB failure')):
            with self.assertRaises(RuntimeError):
                self.store()
        self.assertFalse(self.files())

    def test_audit_failure_cleans_file_and_rolls_back_row(self):
        with patch('documents.services.record_event', side_effect=RuntimeError('audit failure')):
            with self.assertRaises(RuntimeError):
                self.store()
        self.assertFalse(self.files())
        self.assertFalse(StoredDocument.objects.exists())

    def test_partial_disk_write_is_removed(self):
        original_open = Path.open

        class FailedWrite:
            def __init__(inner, path, mode):
                inner.handle = original_open(path, mode)

            def __enter__(inner):
                return inner

            def __exit__(inner, *args):
                inner.handle.close()

            def write(inner, raw):
                inner.handle.write(raw[:5])
                raise OSError('disk full')

        path = document_path('a' * 32 + '.png')
        with patch.object(Path, 'open', autospec=True, side_effect=FailedWrite):
            with self.assertRaises(OSError):
                write_file(path, b'partial content')
        self.assertFalse(path.exists())

    def test_outer_business_failure_rolls_back_file_and_row(self):
        existing = self.store()
        with self.assertRaises(RuntimeError):
            with file_transaction():
                self.store()
                raise RuntimeError('business failed')
        self.assertEqual(StoredDocument.objects.count(), 1)
        self.assertEqual(self.files(), [document_path(existing.storage_name)])

    def test_caught_nested_savepoint_rollback_does_not_leave_orphan_file(self):
        with file_transaction():
            try:
                with transaction.atomic():
                    self.store()
                    raise RuntimeError('inner savepoint failed')
            except RuntimeError:
                pass
        self.assertFalse(StoredDocument.objects.exists())
        self.assertFalse(self.files())

    def test_storage_failure_leaves_no_success_row(self):
        with patch('documents.storage.write_file', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.store()
        self.assertFalse(StoredDocument.objects.exists())
        self.assertFalse(self.files())

    def test_unmanaged_business_transaction_rejected(self):
        with transaction.atomic(), self.assertRaises(RuntimeError):
            self.store()

    def test_kind_and_company_invariants(self):
        for kind, company_id in [('other', None), ('unknown', self.company.pk), ('product', self.company.pk)]:
            with self.assertRaises(ValidationError):
                self.store(actor=self.admin, kind=kind, company_id=company_id)
