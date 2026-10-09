"""Inline file previews use the same protected document lookup as downloads."""
from django.test import Client
from documents.tests import test_storage as storage

class InlineDocumentPreviewTests(storage.DocumentCase):
    def test_inline_pdf_keeps_original_bytes_scope_and_private_headers(self):
        upload=storage.pdf_upload()
        original=upload.read()
        upload.seek(0)
        doc=self.store(upload)
        url=f'/app/api/documents/{doc.pk}/download/'
        client=Client()
        client.force_login(self.customer)
        response=client.get(url+'?inline=1')
        self.assertEqual(response.status_code,200)
        self.assertEqual(b''.join(response.streaming_content),original)
        self.assertTrue(response['Content-Disposition'].startswith('inline'))
        self.assertEqual(response['X-Frame-Options'],'SAMEORIGIN')
        self.assertEqual(response['Cache-Control'],'private, no-store')
        self.assertIn("frame-ancestors 'self'",response['Content-Security-Policy'])

        response=client.get(url)
        self.assertEqual(b''.join(response.streaming_content),original)
        self.assertTrue(response['Content-Disposition'].startswith('attachment'))
        self.assertEqual(response['X-Frame-Options'],'DENY')
        self.assertIn("frame-ancestors 'none'",response['Content-Security-Policy'])

        client.force_login(self.outsider)
        self.assertIn(client.get(url+'?inline=1').status_code,[403,404])
        client.logout()
        self.assertEqual(client.get(url+'?inline=1').status_code,401)
