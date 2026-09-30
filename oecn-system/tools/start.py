"""Local-only launcher. Control identity is authenticated; a PID is never killed."""
import argparse
from contextlib import closing, contextmanager
import hashlib
import hmac
import http.client
import json
import os
from pathlib import Path
import secrets
import sqlite3
import socket
from socketserver import ThreadingMixIn
import subprocess
import sys
from threading import Thread
import time
import webbrowser
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer

ROOT = Path(__file__).resolve().parent.parent
BIND = ('127.0.0.1', 8877)
URL = 'http://127.0.0.1:8877/app/'


class TrialError(RuntimeError):
    pass


def checked_root(root):
    root = Path(root).resolve()
    if root != ROOT or not (root / 'manage.py').is_file() or not (root / 'config/settings.py').is_file():
        raise TrialError('Wrong project root. No directory will be served.')
    return root


def checked_data_dir(data_dir):
    data = Path(data_dir).resolve()
    for public in [ROOT / 'static', ROOT / 'static-built', ROOT.parent / 'redesign-prototype']:
        if data == public.resolve() or public.resolve() in data.parents:
            raise TrialError('Data directory must not be inside a public website directory.')
    if data == ROOT or data in ROOT.parents:
        raise TrialError('A dedicated private data directory is required.')
    return data


@contextmanager
def lifecycle_lock(data_dir):
    data = checked_data_dir(data_dir)
    data.mkdir(parents=True, exist_ok=True)
    path = data / 'maintenance.lock'
    try:
        with path.open('x', encoding='ascii') as handle:
            handle.write(str(os.getpid()))
    except FileExistsError:
        raise TrialError('Another startup/backup is active. Do not remove its maintenance.lock while running.') from None
    try:
        yield
    finally:
        path.unlink(missing_ok=True)


def read_state(data_dir):
    path = Path(data_dir) / 'run.json'
    if not path.exists():
        return None
    try:
        state = json.loads(path.read_text(encoding='utf8'))
        if (state.get('root') != str(ROOT) or state.get('data_dir') != str(Path(data_dir).resolve())
                or type(state.get('pid')) is not int or not isinstance(state.get('token'), str)
                or len(state['token']) != 64):
            raise ValueError
        return state
    except (OSError, ValueError, TypeError, AttributeError):
        raise TrialError('Invalid local process state; no process was stopped.') from None


def proof(token, action, nonce):
    return hmac.new(token.encode('ascii'), f'{action}:{nonce}'.encode('ascii'), hashlib.sha256).hexdigest()


def request_control(state, action):
    nonce = secrets.token_hex(24)
    body = {'action': action, 'nonce': nonce}
    if action == 'stop':
        body['proof'] = proof(state['token'], action, nonce)
    client = http.client.HTTPConnection(*BIND, timeout=3)
    try:
        client.request('POST', '/__trial-control/', json.dumps(body), {'Content-Type': 'application/json'})
        response = client.getresponse()
        raw = response.read(4097)
        if response.status != 200 or len(raw) > 4096:
            raise ValueError
        data = json.loads(raw)
        if (data.get('root') != state['root'] or data.get('data_dir') != state['data_dir']
                or data.get('pid') != state['pid'] or not hmac.compare_digest(
                    data.get('proof', ''), proof(state['token'], 'reply-' + action, nonce))):
            raise ValueError
        return data
    except (OSError, ValueError, TypeError, http.client.HTTPException):
        raise TrialError('Port 8877 is not the recorded trial instance; no unknown process was stopped.') from None
    finally:
        client.close()


def control_service(data_dir, action='status'):
    state = read_state(data_dir)
    if state is None:
        raise TrialError('No recorded trial instance. Unknown listeners will not be controlled.')
    request_control(state, 'status')
    return request_control(state, action) if action != 'status' else state


def port_free():
    with socket.socket() as sock:
        if os.name == 'nt':
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            sock.bind(BIND)
        except OSError:
            return False
    return True


@contextmanager
def process_exit_probe(pid):
    """Observe the already-authenticated Windows instance; never terminate it."""
    if os.name != 'nt':
        yield lambda: True  # Non-Windows file handles do not prevent cleanup after server drain.
        return
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE only: no process-control permission.
    if not handle:
        if ctypes.get_last_error() == 87:  # The verified process has already exited.
            yield lambda: True
            return
        raise TrialError('Cannot observe the verified trial process exit; stop cancelled safely.')
    try:
        yield lambda: kernel.WaitForSingleObject(handle, 0) == 0
    finally:
        kernel.CloseHandle(handle)


def stop_service(data_dir):
    if port_free():
        return False
    state = control_service(data_dir, 'status')
    with process_exit_probe(state['pid']) as exited:
        control_service(data_dir, 'stop')
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if port_free() and not (Path(data_dir) / 'run.json').exists() and exited():
                return True
            time.sleep(.1)
    raise TrialError('Trial is still finishing requests. Backup/start was cancelled; no force kill.')


def child_environment(data_dir):
    env = dict(os.environ)
    env.pop('OECN_TESTING', None)
    env.pop('OECN_TEST_DB', None)
    env['OECN_VAR_DIR'] = str(data_dir)
    env['DJANGO_SETTINGS_MODULE'] = 'config.settings'
    env['PYTHONUTF8'] = '1'
    return env


def preflight(data_dir):
    checked_root(ROOT)
    if not (data_dir / 'secret.key').is_file() or not (data_dir / 'app.sqlite3').is_file():
        raise TrialError('Initialize once: python tools/setup_local.py, python manage.py migrate, then python manage.py createsuperuser. See docs/runbook.md.')
    for command in [('check',), ('migrate', '--check')]:
        result = subprocess.run([sys.executable, str(ROOT / 'manage.py'), *command], cwd=ROOT,
                                env=child_environment(data_dir), capture_output=True, text=True)
        if result.returncode:
            raise TrialError('Configuration or migrations need attention; run manage.py check and migrate explicitly. Database was not changed.')
    try:
        with closing(sqlite3.connect(data_dir / 'app.sqlite3', timeout=5)) as database:
            database.execute('BEGIN IMMEDIATE')
            database.execute(f'CREATE TABLE "__trial_write_probe_{secrets.token_hex(8)}" (id INTEGER)')
            database.rollback()
    except sqlite3.OperationalError as error:
        raise TrialError('Trial database is not writable; start the service with access to the private data directory.') from error


class QuietHandler(WSGIRequestHandler):
    def log_message(self, *args):
        pass  # Request URLs may contain invitation tokens; never log them.


class LocalServer(ThreadingMixIn, WSGIServer):
    daemon_threads = False
    block_on_close = True
    allow_reuse_address = False

    def server_bind(self):
        if os.name == 'nt':
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def serve(data_dir):
    checked_root(ROOT)
    preflight(data_dir)
    os.environ.update(child_environment(data_dir))
    os.environ.pop('OECN_TESTING', None)
    sys.path.insert(0, str(ROOT))
    from django.core.wsgi import get_wsgi_application
    application = get_wsgi_application()
    state = {'root': str(ROOT), 'data_dir': str(data_dir), 'pid': os.getpid(), 'token': secrets.token_hex(32)}

    with LocalServer(BIND, QuietHandler) as server:
        def app(environ, start_response):
            if environ.get('PATH_INFO') != '/__trial-control/':
                return application(environ, start_response)
            try:
                if (environ.get('REQUEST_METHOD') != 'POST' or environ.get('CONTENT_TYPE') != 'application/json'
                        or environ.get('HTTP_ORIGIN') or environ.get('HTTP_HOST') != '127.0.0.1:8877'):
                    raise ValueError
                length = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < length <= 1024:
                    raise ValueError
                data = json.loads(environ['wsgi.input'].read(length))
                action, nonce = data['action'], data['nonce']
                if action not in ('status', 'stop') or not isinstance(nonce, str) or len(nonce) != 48:
                    raise ValueError
                if action == 'stop' and not hmac.compare_digest(data.get('proof', ''), proof(state['token'], action, nonce)):
                    raise ValueError
                result = {key: state[key] for key in ('root', 'data_dir', 'pid')}
                result['proof'] = proof(state['token'], 'reply-' + action, nonce)
                body = json.dumps(result).encode()
                start_response('200 OK', [('Content-Type', 'application/json'), ('Cache-Control', 'no-store'),
                                          ('Content-Length', str(len(body)))])
                if action == 'stop':
                    Thread(target=server.shutdown, daemon=True).start()
                return [body]
            except (ValueError, KeyError, TypeError, UnicodeError):
                start_response('403 Forbidden', [('Content-Length', '0')])
                return [b'']

        server.set_app(app)
        state_path = data_dir / 'run.json'
        temporary = data_dir / ('run-' + secrets.token_hex(8) + '.tmp')
        temporary.write_text(json.dumps(state), encoding='utf8')
        os.replace(temporary, state_path)
        try:
            server.serve_forever(poll_interval=.1)
        finally:
            server.server_close()  # Wait for in-flight request threads before removing our state.
            current = read_state(data_dir)
            if current and current['token'] == state['token']:
                state_path.unlink(missing_ok=True)


def start_service(data_dir, *, open_browser=True):
    data_dir = checked_data_dir(data_dir)
    with lifecycle_lock(data_dir):
        if not port_free():
            control_service(data_dir, 'status')
            if open_browser:
                webbrowser.open(URL)
            return URL
        preflight(data_dir)
        with (data_dir / 'server.log').open('ab') as log:
            process = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), 'serve', '--data-dir', str(data_dir)],
                cwd=ROOT, env=child_environment(data_dir), stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        try:
            # Keep the lifecycle lock while this exact child is still starting.
            # A slow startup is not evidence that it died and must not spawn a duplicate.
            while True:
                if process.poll() is not None:
                    raise TrialError('Trial failed to start; inspect the private server.log. No database was rebuilt.')
                try:
                    control_service(data_dir, 'status')
                    if open_browser:
                        webbrowser.open(URL)
                    return URL
                except TrialError:
                    time.sleep(.1)
        except BaseException:
            if process.poll() is None:
                # Only this just-spawned child handle, never a PID from a state file.
                process.terminate()
                process.wait(timeout=10)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', nargs='?', choices=['start', 'stop', 'status', 'serve'], default='start')
    parser.add_argument('--data-dir', type=Path, default=ROOT / 'var')
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args()
    try:
        data = checked_data_dir(args.data_dir)
        if args.action == 'serve':
            serve(data)
        elif args.action == 'start':
            print(start_service(data, open_browser=not args.no_browser))
        elif args.action == 'stop':
            with lifecycle_lock(data):
                print('Stopped.' if stop_service(data) else 'Already stopped.')
        else:
            control_service(data, 'status')
            print('Trial running: ' + URL)
    except (TrialError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
