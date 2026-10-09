"""Load private JSON configuration, then serve or run a Django management command."""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
SERVER_OPTIONS = {
    'listen': '127.0.0.1:8878', 'threads': 4,
    'trusted_proxy': '127.0.0.1', 'trusted_proxy_count': 1,
    'trusted_proxy_headers': {'x-forwarded-for', 'x-forwarded-proto'},
    'clear_untrusted_proxy_headers': True, 'expose_tracebacks': False,
    'max_request_body_size': 12 * 1024 * 1024,
    'max_request_header_size': 32 * 1024,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if not args.command:
        parser.error('Specify serve or a Django management command.')
    values = json.loads(args.config.read_text(encoding='utf-8-sig'))
    if not isinstance(values, dict) or any(not key.startswith('OECN_') or not isinstance(value, str)
                                           for key, value in values.items()):
        parser.error('Private configuration must contain OECN_ string values only.')
    if not all(values.get(key) for key in ('OECN_VAR_DIR', 'OECN_HOST', 'OECN_STATIC_ROOT')):
        parser.error('Private configuration requires data, host and static paths.')
    public_root = Path(values['OECN_STATIC_ROOT']).resolve().parent
    if args.config.resolve().is_relative_to(public_root):
        parser.error('The private configuration must be outside the public site root.')
    os.environ.update(values)
    os.environ['OECN_TESTING'] = '0'
    os.environ['DJANGO_SETTINGS_MODULE'] = 'config.production'
    data = Path(values['OECN_VAR_DIR'])
    if not data.is_absolute():
        parser.error('OECN_VAR_DIR must be absolute.')
    # Buffered uploads and renderer temporary files must also remain private.
    temporary = data / 'tmp'
    temporary.mkdir(exist_ok=True)
    os.environ['TMP'] = os.environ['TEMP'] = os.environ['TMPDIR'] = str(temporary)
    browser = Path(values.get('OECN_BROWSER_DIR', str(data / 'browsers')))
    if not browser.is_absolute() or browser.resolve().is_relative_to(public_root):
        parser.error('The browser directory must be absolute and private.')
    os.environ['PLAYWRIGHT_BROWSERS_PATH'] = str(browser)
    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)
    if args.command == ['serve']:
        import django
        django.setup()
        from django.core.management import call_command
        call_command('check', deploy=True, fail_level='ERROR')
        call_command('migrate', check=True, verbosity=0)
        from config.wsgi import application
        from waitress import serve
        serve(application, **SERVER_OPTIONS)
    else:
        from django.core.management import execute_from_command_line
        execute_from_command_line(['manage.py', *args.command])


if __name__ == '__main__':
    main()
