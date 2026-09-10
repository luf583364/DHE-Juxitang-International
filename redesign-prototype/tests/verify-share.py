"""Smoke-test the shared preview without submitting any customer data."""
import sys
from urllib.request import urlopen
from urllib.error import HTTPError
from playwright.sync_api import sync_playwright

base = (sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8876').rstrip('/')
for path in ('/', '/sales.js', '/workspace.css', '/assets/dhe-brand-seal-sidebar.png'):
    with urlopen(base + path, timeout=30) as response:
        assert response.status == 200, path
        assert 'noindex' in response.headers.get('X-Robots-Tag', ''), path
for path in ('/preview.py', '/share_preview.py', '/assets/', '/snapshots/',
             '/assets/README.md', '/.env', '/%2e%2e/preview.py',
             '/app/api/accounts/', '/oecn-system/var/app.sqlite3'):
    try:
        urlopen(base + path, timeout=30)
        raise AssertionError('Private path exposed: ' + path)
    except HTTPError as error:
        allowed = (400, 404) if '%2e' in path else (404,)
        assert error.code in allowed, (path, error.code)

with sync_playwright() as p:
    browser = p.chromium.launch(channel='chrome', headless=True)
    page = browser.new_page(viewport={'width': 1440, 'height': 1000})
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(base, wait_until='networkidle', timeout=90000)
    assert page.title().startswith('OECN')
    assert page.locator('#specimen-image').evaluate('(image) => image.complete && image.naturalWidth > 0')
    page.locator('[data-screen-target="workspace"]').click()
    assert page.locator('#wb-content').is_visible()
    page.locator('[data-screen-target="home"]').click()
    assert not errors, errors
    browser.close()
print('PASS: public pages, private-path blocking, homepage and buyer workspace:', base)
