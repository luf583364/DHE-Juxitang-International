import json
from pathlib import Path
from tempfile import TemporaryDirectory
from io import BytesIO
from unittest.mock import patch
from urllib.error import URLError
from django.core.cache import cache
from django.test import Client, TestCase, SimpleTestCase, override_settings
from trading.support_views import SupportError, chatwoot, public_message

CONFIG = ('http://172.18.0.195:3000', 'private-inbox', 'private-hmac')
MESSAGE = {'id': 10, 'content': '你好', 'message_type': 0}


class SupportTests(TestCase):
    def setUp(self):
        cache.clear()
        self.config = patch('trading.support_views.configuration', return_value=CONFIG)
        self.config.start()
        self.addCleanup(self.config.stop)
        self.client = Client(enforce_csrf_checks=True)
        self.csrf = self.client.get('/app/api/support/config/').json()['csrfToken']

    def post(self, data):
        return self.client.post('/app/api/support/messages/', json.dumps(data), content_type='application/json', HTTP_X_CSRFTOKEN=self.csrf)

    @patch('trading.support_views.chatwoot')
    def test_roundtrip_filters_notes_and_isolates_visitors(self, remote):
        remote.side_effect = [{'source_id': 'secret-source'}, {'id': 7}, MESSAGE]
        response = self.post({'content': '你好'})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(remote.call_args_list[0].args[2], 'contacts')
        contact = remote.call_args_list[0].args[3]
        self.assertTrue(contact['identifier'].startswith('oecn-visitor-'))
        self.assertEqual(len(contact['identifier_hash']), 64)
        self.assertIn('/secret-source/conversations/7/messages', remote.call_args.args[2])
        self.assertNotContains(response, 'secret-source', status_code=201)
        remote.side_effect = None
        remote.return_value = [MESSAGE, {'id': 11, 'content': '回复', 'message_type': 1},
                               {'id': 12, 'content': 'internal note', 'message_type': 1, 'private': True},
                               {'id': 13, 'content': 'activity', 'message_type': 2},
                               {'id': 14, 'content': '欢迎咨询', 'message_type': 3},
                               {'id': 15, 'content': 'private template', 'message_type': 3, 'private': True}]
        response = self.client.get('/app/api/support/messages/')
        self.assertEqual([x['role'] for x in response.json()['messages']], ['visitor', 'agent', 'agent'])
        self.assertNotContains(response, 'internal note')
        self.assertNotContains(response, 'private template')
        self.assertEqual(response.json()['messages'][-1]['content'], '欢迎咨询')
        other = Client()
        other.get('/app/api/support/config/')
        remote.reset_mock()
        self.assertEqual(other.get('/app/api/support/messages/?conversation_id=7').json(), {'messages': []})
        remote.assert_not_called()

    @patch('trading.support_views.chatwoot')
    def test_csrf_and_forged_ids_rejected_before_remote_call(self, remote):
        response = self.client.post('/app/api/support/messages/', {'content': 'test'}, content_type='application/json')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.post({'content': 'test', 'conversation_id': 2}).status_code, 400)
        for content in ['', ' ', 'x' * 2001, {'unexpected': 'object'}]:
            self.assertEqual(self.post({'content': content}).status_code, 400)
        remote.assert_not_called()

    @patch('trading.support_views.chatwoot')
    def test_config_is_private_and_disabled_never_sends(self, remote):
        data = self.client.get('/app/api/support/config/').content.decode()
        for secret in CONFIG:
            self.assertNotIn(secret, data)
        with patch('trading.support_views.configuration', side_effect=SupportError('support_not_configured', 503)):
            self.assertFalse(self.client.get('/app/api/support/config/').json()['enabled'])
            self.assertEqual(self.post({'content': 'test'}).status_code, 503)
        remote.assert_not_called()

    @patch('trading.support_views.chatwoot')
    def test_partial_failure_keeps_contact_and_conversation_for_reconnect(self, remote):
        remote.side_effect = [{'source_id': 'source'}, {'id': 7}, SupportError('support_unreachable')]
        self.assertEqual(self.post({'content': 'test'}).status_code, 502)
        state = self.client.session['support_chat']
        self.assertEqual(state['conversation'], 7)
        self.assertEqual(self.post({'content': 'again'}).status_code, 429)
        remote.side_effect = None
        remote.return_value = []
        self.assertEqual(self.client.get('/app/api/support/messages/').status_code, 200)
        self.assertEqual(remote.call_args.args[1:3], ('GET', 'contacts/source/conversations/7/messages'))

    def test_homepage_contains_accessible_launcher(self):
        response = self.client.get('/')
        self.assertContains(response, 'id="support-launcher"')
        self.assertContains(response, 'aria-labelledby="support-title" hidden')


class TransportTests(SimpleTestCase):
    def test_only_matching_public_greetings_receive_translations(self):
        with TemporaryDirectory() as directory, override_settings(VAR_DIR=Path(directory)):
            path = Path(directory) / 'chatwoot-greetings.json'
            path.write_text(json.dumps([{'source': '欢迎咨询', 'zh': '欢迎咨询', 'en': 'How can we help?'}]), encoding='utf-8')
            greeting = {'id': 2, 'message_type': 3, 'content': '欢迎咨询'}
            self.assertEqual(public_message(greeting)['translations']['en'], 'How can we help?')
            self.assertEqual(public_message({**greeting, 'message_type': 'template'})['role'], 'agent')
            self.assertIsNone(public_message({**greeting, 'private': True}))
            self.assertNotIn('translations', public_message({**greeting, 'message_type': 0}))
            self.assertNotIn('translations', public_message({**greeting, 'content': '新问候'}))
            path.write_text('invalid json', encoding='utf-8')
            self.assertEqual(public_message(greeting)['content'], '欢迎咨询')

    @patch('trading.support_views.build_opener')
    def test_transport_uses_api_inbox_path_and_timeout(self, opener):
        opener.return_value.open.return_value = BytesIO(b'{"id": 5}')
        self.assertEqual(chatwoot(CONFIG, 'POST', 'contacts', {'name': 'Visitor'}), {'id': 5})
        req = opener.return_value.open.call_args.args[0]
        self.assertEqual(req.full_url, 'http://172.18.0.195:3000/public/api/v1/inboxes/private-inbox/contacts')
        self.assertEqual(json.loads(req.data), {'name': 'Visitor'})
        self.assertEqual(opener.return_value.open.call_args.kwargs['timeout'], 8)

    @patch('trading.support_views.build_opener')
    def test_transport_hides_network_details(self, opener):
        opener.return_value.open.side_effect = URLError('secret address')
        with self.assertRaises(SupportError) as raised:
            chatwoot(CONFIG, 'GET', 'contacts')
        self.assertEqual(raised.exception.code, 'support_unreachable')
