"""Run current regression tests without stopping the local trial on port 8877."""
import json
import os
from pathlib import Path
import sys
import tempfile
from time import perf_counter
import unittest

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'stage-report-2026-09-09'
sys.path.insert(0, str(ROOT))
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
os.environ['OECN_TESTING'] = '1'
os.environ.setdefault('OECN_TEST_DB', str(Path(tempfile.gettempdir()) / 'oecn-stage-full-regression.sqlite3'))

import django
django.setup()
from django.conf import settings
from django.test import LiveServerTestCase, override_settings
from django.test.runner import DiscoverRunner


def cases(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from cases(test)
        else:
            yield test


class StageRunner(DiscoverRunner):
    def build_suite(self, *args, **kwargs):
        suite = super().build_suite(*args, **kwargs)
        browser_classes = {type(test) for test in cases(suite) if isinstance(test, LiveServerTestCase)}
        for cls in browser_classes:
            cls.port = 0
            # Only browser test classes bypass the fixed production port restriction.
            middleware = [m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware']
            override_settings(MIDDLEWARE=middleware)(cls)
        return suite

    def run_suite(self, suite, **kwargs):
        started = perf_counter()
        result = super().run_suite(suite, **kwargs)
        report = {
            'tests_run': result.testsRun,
            'elapsed_seconds': round(perf_counter() - started, 2),
            'failures': [{'test': test.id(), 'detail': detail} for test, detail in result.failures],
            'errors': [{'test': test.id(), 'detail': detail} for test, detail in result.errors],
            'skipped': [{'test': test.id(), 'reason': reason} for test, reason in result.skipped],
            'successful': result.wasSuccessful(),
            'scope': 'Current repository regression; browser classes use random ports and isolated test database. Fixed-port middleware remains covered by non-browser tests. Live launcher stop/start tests opt in separately.',
        }
        OUTPUT.mkdir(parents=True, exist_ok=True)
        result_name = Path(os.environ.get('OECN_STAGE_RESULT', 'regression-results.json')).name
        (OUTPUT / result_name).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        return result


if __name__ == '__main__':
    runner = StageRunner(verbosity=2, interactive=False)
    raise SystemExit(bool(runner.run_tests(sys.argv[1:] or ['accounts', 'trading', 'documents', 'events', 'tests'])))
