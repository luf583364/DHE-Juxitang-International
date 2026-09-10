import json
from contextlib import closing
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

from django.db import connection
from django.test import TransactionTestCase, override_settings
from documents.tests.test_storage import pdf_upload
from trading.tests.test_quotes import quote_case, publish_case
from trading.quotes import accept_quote
from trading.contracts import upload_contract
from tools.backup import create_backup
from tools.restore import restore_backup
from tools.start import TrialError, ROOT, child_environment


class BackupTests(TransactionTestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.source = self.base / 'source'
        self.source.mkdir()
        self.media = self.source / 'private-media'
        self.override = override_settings(MEDIA_ROOT=self.media)
        self.override.enable()
        self.addCleanup(self.override.disable)
        self.case = quote_case()
        self.order = accept_quote(actor=self.case.customer, quote_id=publish_case(self.case).pk)
        self.contract = upload_contract(actor=self.case.sales, order_id=self.order.pk,
                                       uploaded_file=pdf_upload(), expected_revision=1)
        with closing(sqlite3.connect(self.source / 'app.sqlite3')) as target:
            connection.connection.backup(target)
        (self.source / 'secret.key').write_text('private-local-secret-not-for-backup')

    def backup(self):
        return create_backup(self.source, self.base / 'backup.zip')

    def test_backup_and_restore_preserve_database_documents_and_exclude_secret(self):
        archive = self.backup()
        with zipfile.ZipFile(archive) as zf:
            self.assertNotIn('secret.key', zf.namelist())
            self.assertIn('manifest.json', zf.namelist())
        restored = restore_backup(archive, self.base / 'restored')
        with closing(sqlite3.connect(restored / 'app.sqlite3')) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM trading_order').fetchone()[0], 1)
            self.assertEqual(db.execute('SELECT id FROM trading_contractrevision').fetchone()[0], self.contract.pk)
        original = next(self.media.iterdir())
        self.assertEqual((restored / 'private-media' / original.name).read_bytes(), original.read_bytes())
        self.assertNotEqual((restored / 'secret.key').read_text(), (self.source / 'secret.key').read_text())

    def test_missing_attachment_never_produces_success_backup(self):
        next(self.media.iterdir()).unlink()
        with self.assertRaises(TrialError):
            self.backup()
        self.assertFalse((self.base / 'backup.zip').exists())

    def test_corrupt_backup_and_path_traversal_are_rejected_without_overwrite(self):
        archive = self.backup()
        corrupt = self.base / 'corrupt.zip'
        with zipfile.ZipFile(archive) as source, zipfile.ZipFile(corrupt, 'w') as target:
            for name in source.namelist():
                target.writestr(name, b'tampered' if name.startswith('private-media/') else source.read(name))
        with self.assertRaises(TrialError):
            restore_backup(corrupt, self.base / 'bad')
        self.assertFalse((self.base / 'bad').exists())
        with zipfile.ZipFile(archive, 'a') as zf:
            zf.writestr('../escaped.txt', b'no')
        with self.assertRaises(TrialError):
            restore_backup(archive, self.base / 'escape')
        self.assertFalse((self.base / 'escaped.txt').exists())

    def test_restore_rejects_existing_directory_and_backup_never_overwrites(self):
        archive = self.backup()
        with self.assertRaises(TrialError):
            restore_backup(archive, self.source)
        before = archive.read_bytes()
        with self.assertRaises(TrialError):
            self.backup()
        self.assertEqual(archive.read_bytes(), before)

    def test_restored_isolated_django_process_preserves_download_and_tenant_permissions(self):
        restored = restore_backup(self.backup(), self.base / 'restored-runtime')
        script = f'''
import hashlib
import django
django.setup()
from django.test import Client
from accounts.models import User
from trading.quote_models import Order
from trading.contract_models import ContractRevision
from documents.models import StoredDocument
assert Order.objects.count() == 1
contract = ContractRevision.objects.order_by('-version').first()
assert contract.pk == {self.contract.pk}
document = StoredDocument.objects.get(pk=contract.document_id)
url = f'/app/api/documents/{{document.pk}}/download/'
client = Client()
assert client.get(url, HTTP_HOST='127.0.0.1:8877').status_code == 401
client.force_login(User.objects.get(pk={self.case.customer.pk}))
response = client.get(url, HTTP_HOST='127.0.0.1:8877')
assert response.status_code == 200
assert hashlib.sha256(b''.join(response.streaming_content)).hexdigest() == document.sha256
client.force_login(User.objects.get(pk={self.case.outsider.pk}))
assert client.get(url, HTTP_HOST='127.0.0.1:8877').status_code == 403
print('restored orders, current contract, original bytes, anonymous and tenant isolation verified')
'''
        result = subprocess.run([sys.executable, '-c', script], cwd=ROOT, env=child_environment(restored),
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
