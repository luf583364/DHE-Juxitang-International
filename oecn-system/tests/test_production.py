"""Production boundaries; no live mail, real data or fixed trial port needed."""
import json
import logging
import os
import sqlite3
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing

from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, override_settings


ROOT = Path(__file__).resolve().parent.parent


class ProductionTests(SimpleTestCase):
    def test_disabled_email_starts_without_smtp_configuration(self):
        with tempfile.TemporaryDirectory(prefix='oecn-no-mail-') as temporary:
            data=Path(temporary)/'data'
            data.mkdir()
            (data/'secret.key').write_text('random-test-key-'*8,encoding='ascii')
            config=Path(temporary)/'production.json'
            values={
                'OECN_VAR_DIR':str(data),'OECN_STATIC_ROOT':str(Path(temporary)/'public'/'static'),
                'OECN_HOST':'172.18.0.195','OECN_LAN_ORIGIN':'http://172.18.0.195:3030',
                'OECN_REGISTRATION_EMAIL_MODE':'disabled',
            }
            for smtp in ({},{'OECN_SMTP_HOST':'REPLACE_ME','OECN_SMTP_USER':'REPLACE_ME',
                             'OECN_SMTP_PASSWORD':'REPLACE_ME','OECN_SMTP_FROM':'REPLACE_ME',
                             'OECN_SMTP_PORT':'REPLACE_ME','OECN_SMTP_TLS':'1','OECN_SMTP_SSL':'1'}):
                with self.subTest(smtp=bool(smtp)):
                    config.write_text(json.dumps({**values,**smtp}),encoding='utf-8')
                    result=subprocess.run([sys.executable,'tools/production.py','--config',str(config),
                                           'check','--deploy','--fail-level','ERROR'],cwd=ROOT,
                                          capture_output=True,text=True,timeout=30)
                    self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([sys.executable,'-c',
                "import django; django.setup(); from django.conf import settings; assert settings.EMAIL_BACKEND == 'django.core.mail.backends.dummy.EmailBackend'"],
                cwd=ROOT,env={**os.environ,**values,'OECN_TESTING':'0','DJANGO_SETTINGS_MODULE':'config.production'},
                capture_output=True,text=True,timeout=15)
            self.assertEqual(result.returncode,0,result.stderr)
            for mode in ('local','smtp'):
                with self.subTest(rejected_mode=mode):
                    config.write_text(json.dumps({**values,'OECN_REGISTRATION_EMAIL_MODE':mode}),encoding='utf-8')
                    result=subprocess.run([sys.executable,'tools/production.py','--config',str(config),'check'],
                                          cwd=ROOT,capture_output=True,text=True,timeout=15)
                    self.assertNotEqual(result.returncode,0)

    def test_private_lan_http_login_and_origin_boundary(self):
        with tempfile.TemporaryDirectory(prefix='oecn-lan-') as temporary:
            data = Path(temporary) / 'data'
            data.mkdir()
            (data / 'secret.key').write_text('random-test-key-' * 8, encoding='ascii')
            config = Path(temporary) / 'production.json'
            values = {
                'OECN_VAR_DIR': str(data), 'OECN_STATIC_ROOT': str(Path(temporary) / 'public' / 'static'),
                'OECN_HOST': '172.18.0.195', 'OECN_LAN_ORIGIN': 'http://172.18.0.195:3030',
                'OECN_REGISTRATION_EMAIL_MODE': 'smtp', 'OECN_SMTP_HOST': 'smtp.example.com',
                'OECN_SMTP_USER': 'user', 'OECN_SMTP_PASSWORD': 'fake-test-password',
                'OECN_SMTP_FROM': 'trade@example.com',
            }
            config.write_text(json.dumps(values), encoding='utf-8')
            result = subprocess.run([sys.executable, 'tools/production.py', '--config', str(config),
                                     'migrate', '--noinput'], cwd=ROOT, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            script = '''
import django,json,http.client
django.setup()
from django.conf import settings
from accounts.models import User
from config.wsgi import application
from tools.production import SERVER_OPTIONS
from waitress import create_server
from threading import Thread
from contextlib import closing
from http.cookies import SimpleCookie
User.objects.create_user(email='lan-test@example.com',password='LAN-test-password-123')
assert settings.CSRF_TRUSTED_ORIGINS == ['http://172.18.0.195:3030']
assert not settings.SECURE_SSL_REDIRECT and not settings.SECURE_HSTS_SECONDS
server=create_server(application,**{**SERVER_OPTIONS,'listen':'127.0.0.1:0'})
Thread(target=server.run,daemon=True).start()
def request(path,method='GET',body=None,extra=None):
    headers={'Host':'172.18.0.195:3030','X-Forwarded-Proto':'http'}
    headers.update(extra or {})
    with closing(http.client.HTTPConnection('127.0.0.1',int(server.effective_port),timeout=10)) as c:
        c.request(method,path,body=body,headers=headers)
        r=c.getresponse()
        return r.status,dict(r.getheaders()),r.read()
try:
    status,headers,body=request('/health/')
    assert status==200 and 'Strict-Transport-Security' not in headers,(status,headers)
    assert request('/health/',extra={'Host':'untrusted.example.org'})[0]==400
    assert request('/app/login/')[0]==200
    status,headers,body=request('/app/api/session/')
    assert status==200,(status,body)
    cookies=SimpleCookie();cookies.load(headers['Set-Cookie'])
    assert not cookies['oecn_csrf']['secure']
    token=json.loads(body)['csrf_token']
    extra={'Cookie':'oecn_csrf='+cookies['oecn_csrf'].value,'X-CSRFToken':token,
           'Origin':'http://172.18.0.195:3030','Content-Type':'application/json'}
    body=json.dumps({'email':'lan-test@example.com','password':'LAN-test-password-123'})
    assert request('/app/api/login/','POST',body,{**extra,'Origin':'http://attacker.example.org'})[0]==403
    status,headers,body=request('/app/api/login/','POST',body,extra)
    assert status==200,(status,body)
    cookies=SimpleCookie();cookies.load(headers['Set-Cookie'])
    assert cookies['oecn_session']['httponly'] and not cookies['oecn_session']['secure']
    assert cookies['oecn_session']['samesite']=='Strict'
finally:
    server.close();server.task_dispatcher.shutdown()
'''
            result = subprocess.run([sys.executable, '-c', script], cwd=ROOT,
                                    env={**os.environ, **values, 'OECN_TESTING': '0', 'DJANGO_SETTINGS_MODULE': 'config.production'},
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            broken = [
                {'OECN_HOST': '8.8.8.8', 'OECN_LAN_ORIGIN': 'http://8.8.8.8:3030'},
                {'OECN_LAN_ORIGIN': 'http://172.18.0.196:3030'},
                {'OECN_LAN_ORIGIN': 'http://172.18.0.195'},
                {'OECN_LAN_ORIGIN': 'http://172.18.0.195:0'},
                {'OECN_LAN_ORIGIN': 'http://172.18.0.195:65536'},
                {'OECN_LAN_ORIGIN': 'http://172.18.0.195:3030/path'},
                {'OECN_LAN_ORIGIN': 'http://user@172.18.0.195:3030'},
            ]
            for change in broken:
                with self.subTest(change=change):
                    config.write_text(json.dumps({**values, **change}), encoding='utf-8')
                    result = subprocess.run([sys.executable, 'tools/production.py', '--config', str(config), 'check'],
                                            cwd=ROOT, capture_output=True, text=True, timeout=15)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertNotIn('fake-test-password', result.stderr)

    def test_private_config_and_deploy_checks(self):
        with tempfile.TemporaryDirectory(prefix='oecn-production-') as temporary:
            data = Path(temporary) / 'data'
            data.mkdir()
            (data / 'secret.key').write_text('random-test-key-' * 8, encoding='ascii')
            config = Path(temporary) / 'production.json'
            values = {
                'OECN_VAR_DIR': str(data), 'OECN_HOST': 'trade.example.com',
                'OECN_STATIC_ROOT': str(Path(temporary) / 'public' / 'static'),
                'OECN_REGISTRATION_EMAIL_MODE': 'smtp', 'OECN_SMTP_HOST': 'smtp.example.com',
                'OECN_SMTP_USER': 'user', 'OECN_SMTP_PASSWORD': 'fake-test-password',
                'OECN_SMTP_FROM': 'trade@example.com',
            }
            config.write_text(json.dumps(values), encoding='utf-8')
            def check():
                return subprocess.run(
                    [sys.executable, 'tools/production.py', '--config', str(config),
                     'check', '--deploy', '--fail-level', 'ERROR'], cwd=ROOT,
                    capture_output=True, text=True, timeout=30,
                )
            result = check()
            self.assertEqual(result.returncode, 0, result.stderr)
            import re
            self.assertEqual(set(re.findall(r'security\.W\d+', result.stderr)), {'security.W005', 'security.W021'})
            script = '''
import django
django.setup()
from config.wsgi import application
from tools.production import SERVER_OPTIONS
from waitress import create_server
from threading import Thread
from contextlib import closing
import http.client
server = create_server(application, **{**SERVER_OPTIONS, 'listen':'127.0.0.1:0'})
Thread(target=server.run, daemon=True).start()
def request(path, extra=None, method='GET'):
    headers = {'Host':'trade.example.com', 'X-Forwarded-Proto':'https', 'X-Forwarded-For':'203.0.113.7'}
    headers.update(extra or {})
    with closing(http.client.HTTPConnection('127.0.0.1', int(server.effective_port), timeout=10)) as connection:
        connection.request(method, path, headers=headers)
        response = connection.getresponse()
        return response.status, dict(response.getheaders()), response.read()
try:
    status, headers, body = request('/health/')
    assert status == 200, (status, body)
    assert headers['Strict-Transport-Security'] == 'max-age=3600'
    assert headers['Cache-Control'] == 'no-store'
    assert request('/health/', {'X-Forwarded-Proto':'http'})[0] == 301
    assert request('/health/', {'Host':'untrusted.example.org'})[0] == 400
    assert request('/static/js/workspace.js')[0] == 404
    assert request('/app/login/')[0] == 200
    assert request('/app/api/documents/1/download/')[0] == 401
    status, headers, body = request('/app/api/session/')
    assert status == 200, (status, body)
    cookie = headers.get('Set-Cookie', '')
    assert 'Secure' in cookie and 'HttpOnly' in cookie and 'SameSite=Strict' in cookie, cookie
    assert request('/app/api/login/', method='POST')[0] == 403
finally:
    server.close()
    server.task_dispatcher.shutdown()
'''
            result = subprocess.run([sys.executable, '-c', script], cwd=ROOT,
                                    env={**os.environ, **values, 'OECN_TESTING': '0', 'DJANGO_SETTINGS_MODULE': 'config.production'},
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            for key, value in [('OECN_REGISTRATION_EMAIL_MODE', 'local'),
                               ('OECN_HOST', '*'), ('OECN_SMTP_PASSWORD', ''),
                               ('OECN_SMTP_PASSWORD', 'REPLACE_ME'),
                               ('OECN_SMTP_TLS', '0'),
                               ('OECN_BROWSER_DIR', str(Path(temporary) / 'public' / 'browsers')),
                               ('OECN_STATIC_ROOT', str(data / 'public'))]:
                with self.subTest(key=key):
                    broken = {**values, key: value}
                    config.write_text(json.dumps(broken), encoding='utf-8')
                    result = check()
                    self.assertNotEqual(result.returncode, 0)
                    self.assertNotIn('fake-test-password', result.stderr)
            config = Path(temporary) / 'public' / 'production.json'
            config.parent.mkdir()
            config.write_text(json.dumps(values), encoding='utf-8')
            self.assertNotEqual(check().returncode, 0)
            config = Path(temporary) / 'production.json'
            config.write_text(json.dumps(values), encoding='utf-8')
            (data / 'secret.key').write_text('weak', encoding='ascii')
            self.assertNotEqual(check().returncode, 0)

    def test_production_request_headers_and_static_boundary(self):
        from config.middleware import SecurityHeadersMiddleware
        request = RequestFactory().get('/app/', secure=True)
        response = SecurityHeadersMiddleware(lambda request: HttpResponse())(request)
        self.assertEqual(response['Cache-Control'], 'no-store')
        self.assertIn("frame-ancestors 'none'", response['Content-Security-Policy'])
        preview = HttpResponse(headers={'X-Frame-Options': 'SAMEORIGIN',
                                        'Content-Security-Policy': "default-src 'none'; sandbox"})
        response = SecurityHeadersMiddleware(lambda request: preview)(request)
        self.assertIn("frame-ancestors 'self'", response['Content-Security-Policy'])
        self.assertIn("default-src 'none'; sandbox", response['Content-Security-Policy'])
        with override_settings(SERVE_LOCAL_STATIC=False):
            from config import urls
            import importlib
            try:
                importlib.reload(urls)
                self.assertFalse(any(str(pattern.pattern).startswith('^static/')
                                     for pattern in urls.urlpatterns))
            finally:
                with override_settings(SERVE_LOCAL_STATIC=True):
                    importlib.reload(urls)

    def test_logs_never_include_request_or_exception_secrets(self):
        from config.logging import PrivateFormatter
        try:
            raise ValueError('secret-invitation-token')
        except ValueError:
            record = logging.LogRecord('django.request', logging.ERROR, __file__, 1,
                                       '/app/invite/secret-token/?password=private', (), sys.exc_info())
        record.status_code = 500
        line = PrivateFormatter().format(record)
        self.assertIn('status=500', line)
        self.assertIn('ValueError', line)
        self.assertNotIn('secret', line)
        self.assertNotIn('private', line)

    def test_waitress_proxy_settings(self):
        from tools.production import SERVER_OPTIONS
        self.assertEqual(SERVER_OPTIONS['listen'], '127.0.0.1:8878')
        self.assertEqual(SERVER_OPTIONS['trusted_proxy'], '127.0.0.1')
        self.assertEqual(SERVER_OPTIONS['trusted_proxy_count'], 1)
        self.assertEqual(SERVER_OPTIONS['trusted_proxy_headers'], {'x-forwarded-for', 'x-forwarded-proto'})
        self.assertTrue(SERVER_OPTIONS['clear_untrusted_proxy_headers'])
        self.assertFalse(SERVER_OPTIONS['expose_tracebacks'])
        from waitress.proxy_headers import proxy_headers_middleware
        observed = []
        def capture(environ, start_response):
            observed.append(environ)
            return []
        proxy = proxy_headers_middleware(capture, trusted_proxy=SERVER_OPTIONS['trusted_proxy'],
                                        trusted_proxy_count=SERVER_OPTIONS['trusted_proxy_count'],
                                        trusted_proxy_headers=SERVER_OPTIONS['trusted_proxy_headers'],
                                        clear_untrusted=SERVER_OPTIONS['clear_untrusted_proxy_headers'])
        for peer in ('127.0.0.1', '198.51.100.7'):
            proxy({'REMOTE_ADDR': peer, 'SERVER_NAME': 'trade.example.com', 'SERVER_PORT': '80',
                   'wsgi.url_scheme': 'http', 'HTTP_X_FORWARDED_PROTO': 'https',
                   'HTTP_X_FORWARDED_FOR': 'spoofed-client, 203.0.113.7',
                   'HTTP_X_FORWARDED_HOST': 'spoofed.example.org'}, lambda *args: None)
        self.assertEqual((observed[0]['REMOTE_ADDR'], observed[0]['wsgi.url_scheme']), ('203.0.113.7', 'https'))
        self.assertEqual((observed[1]['REMOTE_ADDR'], observed[1]['wsgi.url_scheme']), ('198.51.100.7', 'http'))
        self.assertNotIn('HTTP_X_FORWARDED_HOST', observed[0])
        self.assertNotIn('HTTP_X_FORWARDED_FOR', observed[1])

    @unittest.skipUnless(os.name == 'nt', 'Windows backup wrapper')
    def test_backup_wrapper_restores_task_state_on_success_and_failure(self):
        with tempfile.TemporaryDirectory(prefix='oecn-task-backup-') as temporary:
            root = Path(temporary)
            data = root / 'data'
            data.mkdir()
            with closing(sqlite3.connect(data / 'app.sqlite3')) as database:
                database.execute('CREATE TABLE documents_storeddocument (id INTEGER, storage_name TEXT, size INTEGER, sha256 TEXT)')
                database.commit()
            config = root / 'config.json'
            config.write_text(json.dumps({'OECN_VAR_DIR': str(data), 'OECN_STATIC_ROOT': str(root / 'public' / 'static')}), encoding='utf-8')
            def quote(value):
                return "'" + str(value).replace("'", "''") + "'"
            # Only task/network cmdlets are mocked; the actual verified backup runs.
            script = '''
$ErrorActionPreference = 'Stop'
$global:events = @()
function Get-ScheduledTask { param($TaskName) [pscustomobject]@{State=$global:taskState;Settings=[pscustomobject]@{Enabled=($global:taskState -ne 'Disabled')}} }
function Disable-ScheduledTask { param($TaskName) $global:events += 'disable' }
function Stop-ScheduledTask { param($TaskName) $global:events += 'stop' }
function Enable-ScheduledTask { param($TaskName) $global:events += 'enable' }
function Start-ScheduledTask { param($TaskName) $global:events += 'start' }
function Get-NetTCPConnection { param($LocalPort,$State,$ErrorAction) }
'''
            invocation = (f'& {quote(ROOT / "deploy/windows/backup.ps1")} -Project {quote(ROOT)} '
                          f'-Config {quote(config)} -Destination {quote(root / "backups")}')
            for state, failure, expected in [('Running', False, 'disable,stop,enable,start'),
                                             ('Ready', False, 'disable,enable'),
                                             ('Disabled', False, ''),
                                             ('Running', True, 'disable,stop,enable,start')]:
                if failure:
                    (data / 'app.sqlite3').unlink()
                command = script + f"\n$global:taskState='{state}'\n$failed=$false\ntry {{ {invocation} }} catch {{ $failed=$true }}\n"
                command += f"if ($failed -ne ${str(failure).lower()}) {{ throw 'Wrong backup result' }}\n"
                command += f"if (($global:events -join ',') -ne '{expected}') {{ throw 'Task state was not restored' }}"
                result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', command],
                                        capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(list((root / 'backups').glob('*.zip'))), 3)
