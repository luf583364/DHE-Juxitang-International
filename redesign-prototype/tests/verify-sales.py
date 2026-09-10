"""Local, frontend-only acceptance checks. No inquiry is sent externally."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
URL = 'http://127.0.0.1:8765/'


def check_width(page, width, height=900):
    page.set_viewport_size({'width': width, 'height': height})
    page.wait_for_timeout(160)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), f'Overflow at {width}px'


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel='chrome', headless=True)
    context = browser.new_context(viewport={'width': 1440, 'height': 1000})
    page = context.new_page()
    errors = []
    requests = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda request: requests.append((request.method, request.url)))
    page.goto(URL, wait_until='networkidle')
    expect(page.locator('html')).to_have_attribute('lang', 'en')
    expect(page.locator('.grade-row')).to_have_count(5)
    expect(page.locator('#sales-title')).to_contain_text('Polypropylene.')
    assert page.locator('#specimen-image').evaluate('(el) => el.complete && el.naturalWidth > 0')
    expect(page.locator('#specimen-image')).to_have_attribute('src', 'assets/polypropylene-natural-pellets-v1.png')
    page.screenshot(path=str(ROOT / 'preview-sales-en.png'))

    page.locator('#language-toggle').click()
    expect(page.locator('html')).to_have_attribute('lang', 'zh-CN')
    expect(page.locator('#sales-title')).to_contain_text('聚丙烯')
    page.reload(wait_until='networkidle')
    expect(page.locator('html')).to_have_attribute('lang', 'zh-CN')
    page.screenshot(path=str(ROOT / 'preview-sales-zh.png'))
    page.locator('#language-toggle').click()

    page.locator('[data-specimen-tab="cf"]').click()
    expect(page.locator('#specimen-model')).to_have_text('OEGQ800')
    expect(page.locator('#specimen-image')).to_have_attribute('src', 'assets/carbon-fiber-hero-crisp-v6.png')
    expect(page.locator('#specimen-image')).to_have_attribute('alt', 'AI illustration of continuous black carbon fiber tow on a cardboard core; not a specific grade photograph')
    page.locator('[data-specimen-tab="pp"]').click()
    page.locator('[data-grade-filter="cf"]').click()
    expect(page.locator('.grade-row')).to_have_count(2)
    expect(page.locator('#grade-preview-model')).to_have_text('OEGQ800')
    page.locator('[data-grade-filter="pp"]').click()
    expect(page.locator('.grade-row')).to_have_count(3)
    page.locator('[data-grade-filter="all"]').click()
    page.locator('#grade-search').fill('Y26')
    expect(page.locator('.grade-row')).to_have_count(1)
    expect(page.locator('#grade-preview-model')).to_have_text('PPH Y26')
    page.locator('.grade-quote').click()
    expect(page.locator('input[name="product"]')).to_have_value('PPH Y26')
    expect(page.locator('main')).to_have_attribute('inert', '')
    page.locator('input[name="quantity"]').fill('20')
    page.locator('input[name="destination"]').fill('Rotterdam')
    page.locator('input[name="company"]').fill('Preview Test Company')
    page.locator('input[name="email"]').fill('preview@example.com')
    page.locator('textarea[name="notes"]').fill('Please confirm technical information and lead time.')
    page.locator('#rfq-form button[type="submit"]').click()
    expect(page.locator('.form-status')).to_contain_text('nothing has been sent')
    expect(page.locator('.form-status')).to_contain_text('PPH Y26')
    page.screenshot(path=str(ROOT / 'preview-sales-inquiry.png'))
    page.locator('#rfq-form button[type="submit"]').focus()
    page.keyboard.press('Tab')
    expect(page.locator('.drawer-head [data-close-rfq]')).to_be_focused()
    page.keyboard.press('Escape')
    expect(page.locator('.grade-quote')).to_be_focused()
    expect(page.locator('.rfq-drawer')).to_have_attribute('inert', '')

    page.locator('#grade-search').fill('NOT-A-GRADE')
    expect(page.locator('.grade-empty')).to_be_visible()
    expect(page.locator('.grade-row')).to_have_count(0)
    page.locator('#grade-search').fill('')
    page.locator('.grade-select').filter(has_text='OEGQ1000').click()
    expect(page.locator('#grade-preview-model')).to_have_text('OEGQ1000')
    expect(page.locator('#grade-preview-image')).to_have_attribute('src', 'assets/carbon-fiber-tow-v1.png')
    page.locator('#language-toggle').click()
    expect(page.locator('#grade-preview-model')).to_have_text('OEGQ1000')
    page.locator('#language-toggle').click()
    page.locator('.header-quote').click()
    expect(page.locator('input[name="quantity"]')).to_have_value('20')
    expect(page.locator('input[name="email"]')).to_have_value('preview@example.com')
    expect(page.locator('input[name="product"]')).to_have_value('')
    page.locator('#rfq-form button[type="submit"]').click()
    expect(page.locator('.form-status')).to_have_text('')
    page.keyboard.press('Escape')

    page.locator('#products').scroll_into_view_if_needed()
    page.evaluate("window.scrollTo(0, document.querySelector('#products').offsetTop - 90)")
    page.wait_for_timeout(750)
    page.screenshot(path=str(ROOT / 'preview-sales-products.png'))
    for width in [1440, 1024, 768, 390, 360]:
        check_width(page, width)
    page.set_viewport_size({'width': 390, 'height': 844})
    page.evaluate('window.scrollTo(0, 0)')
    page.wait_for_timeout(300)
    page.screenshot(path=str(ROOT / 'preview-sales-mobile.png'))
    page.locator('#sales-menu').click()
    expect(page.locator('#sales-menu')).to_have_attribute('aria-expanded', 'true')
    page.locator('#sales-nav a[href="#products"]').click()
    expect(page.locator('#sales-menu')).to_have_attribute('aria-expanded', 'false')
    page.locator('.grade-select').filter(has_text='PPH Y16').click()
    expect(page.locator('#grade-preview-model')).to_have_text('PPH Y16')
    page.locator('#language-toggle').click()
    for width in [390, 768, 1024, 1440]:
        check_width(page, width)
    page.locator('#language-toggle').click()
    page.locator('[data-screen-target="workspace"]').click()
    expect(page.locator('[data-screen="workspace"]')).to_be_visible()
    page.locator('.side-item[data-workspace-target="orders"]').click()
    expect(page.locator('#workspace-title')).to_have_text('订单中心')
    page.locator('[data-screen-target="home"]').click()
    expect(page.locator('.sales-home')).to_be_visible()
    reduced = browser.new_context(viewport={'width': 390, 'height': 844}, reduced_motion='reduce')
    reduced_page = reduced.new_page()
    reduced_page.goto(URL, wait_until='networkidle')
    reduced_page.locator('[data-specimen-tab="cf"]').click()
    expect(reduced_page.locator('#specimen-model')).to_have_text('OEGQ800')
    first = reduced_page.locator('#specimen-image').evaluate('(el) => getComputedStyle(el).transform')
    reduced_page.wait_for_timeout(200)
    second = reduced_page.locator('#specimen-image').evaluate('(el) => getComputedStyle(el).transform')
    assert first == second, 'Reduced-motion photograph should stay static'
    assert first == 'none'
    for image in page.locator('.sales-home img').all():
        image.scroll_into_view_if_needed()
        expect(image).to_have_js_property('complete', True)
        assert image.evaluate('(el) => el.naturalWidth > 0'), 'Broken product image'
    assert not errors, errors
    assert not any(method == 'POST' for method, _ in requests), 'Preview must not submit inquiries'
    assert all(url.startswith(URL) for _, url in requests), requests
    print('PASS: bilingual content and persistence, five grades, filters, inquiry context and validation, focus trap, mobile navigation, responsive widths, workspace, reduced motion; no JS errors or external submissions.')
    browser.close()
