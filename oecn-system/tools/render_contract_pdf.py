"""Render a trusted server template in an isolated, network-disabled browser."""
import sys
from playwright.sync_api import sync_playwright


def main():
    rendered = sys.stdin.buffer.read(1024 * 1024 + 1)
    if len(rendered) > 1024 * 1024:
        raise ValueError('Contract too large')
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel='chrome', headless=True)
        except Exception:
            browser = p.chromium.launch(headless=True)
        context = browser.new_context(java_script_enabled=False)
        context.route('**/*', lambda route: route.abort())
        page = context.new_page()
        page.set_content(rendered.decode('utf-8'), wait_until='load', timeout=15000)
        data = page.pdf(format='A4', print_background=True, display_header_footer=True,
                        header_template='<span></span>',
                        footer_template='<div style="font-size:8px;width:100%;text-align:center;color:#777">Page <span class="pageNumber"></span> / <span class="totalPages"></span></div>',
                        margin={'top':'12mm','bottom':'15mm','left':'13mm','right':'13mm'})
        browser.close()
    sys.stdout.buffer.write(data)


if __name__ == '__main__':
    main()
