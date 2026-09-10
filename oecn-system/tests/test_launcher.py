import json
import http.client
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import skipUnless
from unittest.mock import patch

from django.test import SimpleTestCase
from tools.start import (TrialError, ROOT, BIND, checked_root, checked_data_dir, lifecycle_lock,
                         read_state, control_service, start_service, stop_service, port_free, child_environment)


class LauncherUnitTests(SimpleTestCase):
    def test_wrong_root_is_rejected_without_serving_directory(self):
        with TemporaryDirectory() as directory:
            with self.assertRaises(TrialError):
                checked_root(Path(directory))

    def test_lifecycle_lock_is_exclusive_and_preserves_existing_lock(self):
        with TemporaryDirectory() as directory:
            data = Path(directory)
            with lifecycle_lock(data):
                before = (data / 'maintenance.lock').read_bytes()
                with self.assertRaises(TrialError):
                    with lifecycle_lock(data):
                        self.fail('must not steal maintenance lock')
                self.assertEqual((data / 'maintenance.lock').read_bytes(), before)
            self.assertFalse((data / 'maintenance.lock').exists())

    def test_missing_state_does_not_send_stop_to_unknown_server(self):
        with TemporaryDirectory() as directory, patch('tools.start.request_control') as request:
            self.assertIsNone(read_state(Path(directory)))
            with self.assertRaises(TrialError):
                control_service(Path(directory), action='stop')
            request.assert_not_called()

    def test_untrusted_state_pid_is_never_used_to_kill_process(self):
        with TemporaryDirectory() as directory:
            data = Path(directory)
            (data / 'run.json').write_text(json.dumps({'pid': 1, 'root': 'C:/wrong', 'token': 'fake'}))
            with patch('tools.start.request_control', side_effect=TrialError('identity mismatch')):
                with self.assertRaises(TrialError):
                    control_service(data, action='stop')

    def test_public_data_directories_are_rejected(self):
        for path in [ROOT, ROOT / 'static/private', ROOT.parent / 'redesign-prototype/new-system']:
            with self.assertRaises(TrialError):
                checked_data_dir(path)


@skipUnless(os.environ.get('OECN_LIVE_LAUNCHER_TESTS') == '1',
            'Explicitly reserve loopback port 8877 before running live launcher tests.')
class LiveLauncherTests(SimpleTestCase):
    def test_real_start_duplicate_unknown_listener_restart_and_backup_restore(self):
        from contextlib import closing
        from tools.backup import create_backup
        from tools.restore import restore_backup
        self.assertTrue(port_free(), '8877 must be reserved for this test; never stop another trial.')
        with TemporaryDirectory() as temporary:
            base = Path(temporary)
            data = base / 'source'
            data.mkdir()
            (data / 'secret.key').write_text(secrets.token_urlsafe(64))
            result = subprocess.run([sys.executable, str(ROOT / 'manage.py'), 'migrate', '--noinput'],
                cwd=base, env=child_environment(data), capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            active = data
            try:
                start_service(data, open_browser=False)
                first = read_state(data)
                start_service(data, open_browser=False)
                self.assertEqual(read_state(data)['pid'], first['pid'])
                other = base / 'unrelated'
                other.mkdir()
                with self.assertRaises(TrialError):
                    stop_service(other)
                control_service(data, 'status')
                client = http.client.HTTPConnection(*BIND, timeout=5)
                try:
                    client.request('GET', '/var/secret.key')
                    response = client.getresponse()
                    self.assertEqual(response.status, 404)
                    response.read()
                finally:
                    client.close()
                self.assertTrue(stop_service(data))
                self.assertTrue(port_free())
                with socket.socket() as unknown:
                    if os.name == 'nt':
                        unknown.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                    unknown.bind(BIND)
                    unknown.listen()
                    with self.assertRaises(TrialError):
                        start_service(data, open_browser=False)
                    with self.assertRaises(TrialError):
                        stop_service(data)
                    self.assertEqual(unknown.getsockname(), BIND)
                with closing(sqlite3.connect(data / 'app.sqlite3')) as db:
                    migrations_before = db.execute('SELECT COUNT(*) FROM django_migrations').fetchone()[0]
                start_service(data, open_browser=False)
                archive = create_backup(data, base / 'live-backup.zip')
                self.assertTrue(port_free())
                self.assertFalse((data / 'run.json').exists())
                restored = restore_backup(archive, base / 'restored')
                active = restored
                start_service(restored, open_browser=False)
                with closing(sqlite3.connect(restored / 'app.sqlite3')) as db:
                    self.assertEqual(db.execute('SELECT COUNT(*) FROM django_migrations').fetchone()[0], migrations_before)
                    self.assertEqual(db.execute('SELECT COUNT(*) FROM accounts_user').fetchone()[0], 0)
                self.assertTrue(stop_service(restored))
            finally:
                if read_state(active) is not None and not port_free():
                    stop_service(active)
