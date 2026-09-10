"""Anonymous support, proxied through the Chatwoot Client API (API inbox)."""
import hashlib
import hmac
import json
import os
import secrets
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse
from django.middleware.csrf import get_token
from config.api import endpoint, payload


class SupportError(Exception):
    def __init__(self, code, status=502):
        self.code, self.status = code, status


def configuration():
    try:
        path = settings.VAR_DIR / 'chatwoot.json'
        values = json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else {}
        base = os.environ.get('CHATWOOT_BASE_URL', values.get('base_url', '')).strip().rstrip('/')
        inbox = os.environ.get('CHATWOOT_INBOX_IDENTIFIER', values.get('inbox_identifier', '')).strip()
        secret = os.environ.get('CHATWOOT_HMAC_SECRET', values.get('hmac_secret', '')).strip()
        if not base or not inbox:
            raise SupportError('support_not_configured', 503)
        url = urlsplit(base)
        if url.scheme not in ('http', 'https') or not url.hostname or url.username or url.password or url.path or url.query or url.fragment:
            raise ValueError('Invalid root URL')
        return base, inbox, secret
    except SupportError:
        raise
    except (OSError, ValueError, TypeError, AttributeError):
        raise SupportError('support_configuration_error', 503) from None


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def chatwoot(config, method, suffix, data=None):
    base, inbox, _ = config
    url = f'{base}/public/api/v1/inboxes/{quote(inbox, safe="")}/{suffix}'
    body = json.dumps(data).encode('utf-8') if data is not None else None
    req = Request(url, data=body, method=method, headers={'Content-Type': 'application/json', 'Accept': 'application/json'})
    try:
        with build_opener(NoRedirect()).open(req, timeout=8) as response:
            content = response.read(2_000_001)
            if len(content) > 2_000_000:
                raise ValueError('Oversized response')
            return json.loads(content)
    except HTTPError as error:
        if error.code in (401, 403):
            raise SupportError('support_configuration_error', 503) from None
        raise SupportError('support_upstream_error') from None
    except (URLError, TimeoutError, OSError, ValueError):
        raise SupportError('support_unreachable') from None


def state_for(request, config):
    fingerprint = hashlib.sha256('\n'.join(config).encode()).hexdigest()
    state = request.session.get('support_chat', {})
    if state.get('config') != fingerprint:
        state = {'config': fingerprint}
        request.session['support_chat'] = state
    return state


def save_state(request, state):
    request.session['support_chat'] = state
    # Django skips automatic session persistence on 5xx responses. Keep successful
    # upstream creation steps even when a subsequent request times out.
    request.session.save()


def conversation_path(state):
    return f'contacts/{quote(state["source"], safe="")}/conversations/{state["conversation"]}/messages'


def public_message(value):
    if not isinstance(value, dict) or not isinstance(value.get('id'), int):
        raise SupportError('support_upstream_error')
    # Chatwoot greetings are public template messages (3), not activity (2).
    # Continue excluding private notes regardless of their message type.
    kind = value.get('message_type')
    if value.get('private') or kind not in (0, 1, 3, 'incoming', 'outgoing', 'template'):
        return None
    message = {'id': value['id'], 'content': value.get('content') or '',
            'role': 'visitor' if kind in (0, 'incoming') else 'agent',
            'attachment_only': bool(value.get('attachments')) and not value.get('content')}
    if kind in (3, 'template'):
        # Translate only a configured greeting whose original text matches exactly.
        # Never replace an unrelated message or manufacture an unsent greeting.
        try:
            entries = json.loads((settings.VAR_DIR / 'chatwoot-greetings.json').read_text(encoding='utf-8-sig'))
            for entry in entries:
                if entry.get('source') == message['content']:
                    message['translations'] = {language: entry[language] for language in ('zh', 'en')
                                               if isinstance(entry.get(language), str) and entry[language].strip()}
                    break
        except (OSError, ValueError, TypeError, AttributeError):
            pass  # Translation configuration must not prevent the original message being delivered.
    return message


@endpoint('GET', public=True)
def support_config(request):
    # Establish an anonymous server-side session; cookies remain scoped to /app/.
    if not request.session.session_key:
        request.session.create()
    try:
        configuration()
        enabled, code = True, None
    except SupportError as error:
        enabled, code = False, error.code
    return JsonResponse({'enabled': enabled, 'error': code, 'csrfToken': get_token(request)})


@endpoint('GET', 'POST', public=True)
def support_messages(request):
    lock_key = None
    try:
        config = configuration()
        if not request.session.session_key:
            return JsonResponse({'error': 'support_session_required'}, status=409)
        state = state_for(request, config)
        if request.method == 'GET':
            if not state.get('conversation'):
                return JsonResponse({'messages': []})
            # before pagination is offered by the public API; only numeric cursors accepted.
            before = request.GET.get('before')
            if before and (not before.isascii() or not before.isdigit() or len(before) > 18):
                return JsonResponse({'error': 'invalid_request'}, status=400)
            suffix = conversation_path(state) + (f'?before={before}' if before else '')
            values = chatwoot(config, 'GET', suffix)
            if not isinstance(values, list):
                raise SupportError('support_upstream_error')
            messages = [item for value in values if (item := public_message(value)) is not None]
            return JsonResponse({'messages': sorted(messages, key=lambda item: item['id'])})

        data = payload(request, allowed={'content'}, required={'content'})
        content = data['content']
        if not isinstance(content, str) or not content.strip() or len(content) > 2000:
            return JsonResponse({'error': 'support_invalid_message'}, status=400)
        if not cache.add('support-send-' + request.session.session_key, True, timeout=2):
            return JsonResponse({'error': 'support_rate_limited'}, status=429)
        candidate = 'support-inflight-' + request.session.session_key
        if not cache.add(candidate, True, timeout=45):
            return JsonResponse({'error': 'support_rate_limited'}, status=429)
        lock_key = candidate
        if not state.get('source'):
            # Random visitor identity is generated only on the server, never supplied by a browser.
            identifier = state.setdefault('identifier', 'oecn-visitor-' + secrets.token_hex(24))
            save_state(request, state)
            contact = {'identifier': identifier, 'name': 'Website visitor'}
            if config[2]:
                contact['identifier_hash'] = hmac.new(config[2].encode(), identifier.encode(), hashlib.sha256).hexdigest()
            result = chatwoot(config, 'POST', 'contacts', contact)
            if not isinstance(result, dict) or not isinstance(result.get('source_id'), str) or not result['source_id']:
                raise SupportError('support_upstream_error')
            state['source'] = result['source_id']
            save_state(request, state)
        if not state.get('conversation'):
            result = chatwoot(config, 'POST', f'contacts/{quote(state["source"], safe="")}/conversations', {})
            if not isinstance(result, dict) or type(result.get('id')) is not int:
                raise SupportError('support_upstream_error')
            state['conversation'] = result['id']
            save_state(request, state)
        result = chatwoot(config, 'POST', conversation_path(state), {'content': content.strip()})
        message = public_message(result)
        if message is None:
            raise SupportError('support_upstream_error')
        return JsonResponse({'message': message}, status=201)
    except SupportError as error:
        return JsonResponse({'error': error.code}, status=error.status)
    finally:
        if lock_key:
            cache.delete(lock_key)
