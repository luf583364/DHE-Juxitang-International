from django.test import TestCase, override_settings
from tempfile import TemporaryDirectory
from accounts.models import Company
from documents.services import store_document
from documents.tests.test_storage import pdf_upload
from tests.factories import account_case


class FileListTests(TestCase):
    def test_list_matches_download_scope_and_returns_no_storage_paths(self):
        c = account_case()
        with TemporaryDirectory() as folder, override_settings(MEDIA_ROOT=folder):
            doc = store_document(actor=c.customer, company_id=c.company.pk, kind='license', uploaded_file=pdf_upload())
            for user, expected in [(c.customer,[doc.pk]),(c.colleague,[doc.pk]),(c.sales,[doc.pk]),(c.outsider,[]),(c.other_sales,[])]:
                self.client.force_login(user)
                result = self.client.get('/app/api/documents/list/').json()
                self.assertEqual([row['id'] for row in result['documents']], expected)
                self.assertNotIn('storage_name', str(result))
            Company.objects.filter(pk=c.company.pk).update(assigned_sales=c.other_sales)
            self.client.force_login(c.sales)
            self.assertEqual(self.client.get('/app/api/documents/list/').json()['documents'], [])
            self.client.logout()
            self.assertEqual(self.client.get('/app/api/documents/list/').status_code, 401)
