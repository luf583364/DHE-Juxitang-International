"""Run with python -m unittest tests.test_docker_backup on Linux; Docker is mocked."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


@unittest.skipUnless(os.name == 'posix' and shutil.which('bash'), 'Linux bash wrapper')
class DockerBackupTests(unittest.TestCase):
    def test_backup_preserves_running_state_even_on_failure(self):
        root = Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            docker = base / 'docker'
            docker.write_text('''#!/bin/sh
printf '%s\\n' "$*" >> "$OECN_DOCKER_TRACE"
case "$*" in
  'compose ps --status running --quiet app')
    if [ "$OECN_FAKE_RUNNING" = 1 ]; then printf '%s\\n' container-id; fi ;;
  'compose stop app') exit "$OECN_FAKE_STOP_FAILURE" ;;
  'compose run '*) exit "$OECN_FAKE_BACKUP_FAILURE" ;;
esac
''')
            docker.chmod(0o700)
            # Exercise the locking entry path without touching /srv on the test host.
            flock = base / 'flock'
            flock.write_text('#!/bin/sh\nshift 2\nexec "$@"\n')
            flock.chmod(0o700)
            trace = base / 'trace'
            for running, backup_failure, stop_failure in ((1, 0, 0), (0, 0, 0), (1, 1, 0), (1, 0, 1)):
                with self.subTest(running=running, backup_failure=backup_failure, stop_failure=stop_failure):
                    trace.unlink(missing_ok=True)
                    result = subprocess.run(
                        ['bash', 'deploy/docker/backup.sh'], cwd=root, capture_output=True, text=True,
                        env={**os.environ, 'PATH': str(base) + os.pathsep + os.environ['PATH'],
                             'OECN_DOCKER_TRACE': str(trace), 'OECN_FAKE_RUNNING': str(running),
                             'OECN_FAKE_BACKUP_FAILURE': str(backup_failure),
                             'OECN_FAKE_STOP_FAILURE': str(stop_failure)}, timeout=15,
                    )
                    lines = trace.read_text().splitlines()
                    self.assertEqual(result.returncode, int(bool(backup_failure or stop_failure)), result.stderr)
                    self.assertEqual(lines[0], 'compose ps --status running --quiet app')
                    if running:
                        self.assertEqual(lines[1], 'compose stop app')
                        self.assertEqual(lines[-1], 'compose start app')
                    else:
                        self.assertFalse(any('start app' in line or 'stop app' in line for line in lines))
                    calls = [line for line in lines if line.startswith('compose run ')]
                    self.assertEqual(len(calls), 0 if stop_failure else 1)
                    if calls:
                        self.assertIn('--data-dir /var/lib/oecn --output /backups/oecn-', calls[0])
