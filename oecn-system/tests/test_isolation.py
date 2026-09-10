"""Configuration boundary checks runnable before the application exists."""
import importlib
import hashlib
import json
import os
from pathlib import Path
import unittest


class IsolationTests(unittest.TestCase):
    def test_configuration_is_private_by_default(self):
        os.environ['OECN_TESTING'] = '1'
        settings = importlib.import_module('config.settings')
        self.assertFalse(settings.DEBUG)
        self.assertEqual(settings.ALLOWED_HOSTS, ['127.0.0.1', 'localhost', 'testserver'])
        self.assertEqual(settings.TRIAL_BIND, ('127.0.0.1', 8877))
        self.assertNotEqual(settings.SESSION_COOKIE_NAME, 'sessionid')
        self.assertNotEqual(settings.CSRF_COOKIE_NAME, 'csrftoken')
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertNotIn('smtp', settings.EMAIL_BACKEND.lower())
        self.assertFalse(settings.MEDIA_ROOT.is_relative_to(settings.STATIC_ROOT))
        self.assertFalse(settings.BASE_DIR.is_relative_to(settings.BASE_DIR.parent / 'redesign-prototype'))

    def test_original_demo_is_unchanged(self):
        root = Path(__file__).resolve().parent.parent
        baseline = json.loads((root / 'docs/demo-baseline.json').read_text(encoding='utf-8'))
        for name, digest in baseline.items():
            with self.subTest(file=name):
                actual = hashlib.sha256((root.parent / 'redesign-prototype' / name).read_bytes()).hexdigest()
                self.assertEqual(actual.upper(), digest)
