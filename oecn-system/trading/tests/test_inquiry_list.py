from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from trading.tests.test_quotes import quote_case, publish_case, quote_data
from trading.quotes import save_quote_draft, withdraw_quote
from trading.models import Inquiry


class InquiryListStatusTests(TestCase):
    def setUp(self):
        self.case=quote_case()
        self.client.force_login(self.case.customer)

    def status(self):
        response=self.client.get('/app/api/inquiries/')
        self.assertEqual(response.status_code,200)
        return response.json()['inquiries'][0]['management_status']

    def test_published_quote_and_new_private_draft_then_withdrawal(self):
        self.assertEqual(self.status(),'awaiting_quote')
        quote=publish_case(self.case)
        self.assertEqual(self.status(),'awaiting_confirmation')
        save_quote_draft(actor=self.case.sales,inquiry_id=self.case.inquiry.pk,
            data=quote_data(),expected_latest_version=quote.version)
        self.assertEqual(self.status(),'awaiting_confirmation')
        withdraw_quote(actor=self.case.sales,quote_id=quote.pk,reason='Test withdrawal')
        self.assertEqual(self.status(),'awaiting_quote')

    def test_expired_and_old_revision_quotes_are_not_awaiting_confirmation(self):
        quote=publish_case(self.case)
        from unittest.mock import patch
        with patch('trading.inquiry_views.timezone') as clock:
            clock.now.return_value=quote.expires_at+timedelta(seconds=1)
            self.assertEqual(self.status(),'awaiting_quote')
        Inquiry.objects.filter(pk=self.case.inquiry.pk).update(revision=self.case.inquiry.revision+1)
        self.assertEqual(self.status(),'awaiting_quote')
