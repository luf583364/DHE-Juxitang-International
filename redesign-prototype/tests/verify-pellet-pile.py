"""Exercise the local interactive pile, including its static accessibility fallback."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
URL = 'http://127.0.0.1:8765/'

with sync_playwright() as p:
    browser = p.chromium.launch(channel='chrome', headless=True)
    page = browser.new_page(viewport={'width': 1440, 'height': 1000})
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(URL, wait_until='networkidle')
    pile = page.locator('#pellet-pile')
    expect(pile).to_be_visible()
    assert int(pile.get_attribute('data-grains')) > 200
    original = pile.evaluate('(el) => el.toDataURL()')
    page.screenshot(path=str(ROOT / 'preview-pile-before.png'))
    box = pile.bounding_box()
    x, y = box['x'] + box['width'] / 2, box['y'] + box['height'] * .47
    page.evaluate('''() => {
      window.frameTimes = []; let previous = performance.now();
      function measure(now) { window.frameTimes.push(now - previous); previous = now;
        if (window.frameTimes.length < 100) requestAnimationFrame(measure); }
      requestAnimationFrame(measure);
    }''')
    page.mouse.move(x - 150, y)
    page.mouse.move(x + 150, y, steps=20)
    page.mouse.move(x, y - 65, steps=12)
    expect(pile).to_have_attribute('data-state', 'moving')
    page.mouse.move(500, 150)
    page.wait_for_timeout(400)
    assert pile.evaluate('(el) => el.toDataURL()') != original
    page.screenshot(path=str(ROOT / 'preview-pile-scatter.png'))
    expect(pile).to_have_attribute('data-state', 'resting', timeout=15000)
    settled = pile.evaluate('(el) => el.toDataURL()')
    page.wait_for_timeout(300)
    assert pile.evaluate('(el) => el.toDataURL()') == settled
    page.locator('#pile-reset').click()
    page.wait_for_timeout(100)
    assert pile.evaluate('(el) => el.toDataURL()') == original, 'Reset must restore initial pile'
    pile.focus()
    page.keyboard.press('ArrowRight')
    expect(pile).to_have_attribute('data-state', 'moving')
    page.keyboard.press('r')
    expect(pile).to_have_attribute('data-state', 'resting')
    page.locator('[data-specimen-tab="cf"]').click()
    expect(pile).to_be_hidden()
    expect(page.locator('#pile-reset')).to_be_hidden()
    page.locator('[data-specimen-tab="pp"]').click()
    expect(pile).to_be_visible()
    timings = page.evaluate('window.frameTimes.slice(5)')
    print(f'Grains: {pile.get_attribute("data-grains")}; measured mean frame: {sum(timings)/len(timings):.1f} ms')
    page.emulate_media(reduced_motion='reduce')
    expect(pile).to_be_hidden()
    assert page.locator('#specimen-image').evaluate('(el) => getComputedStyle(el).opacity') == '1'
    page.emulate_media(reduced_motion='no-preference')
    expect(pile).to_be_visible()
    assert pile.evaluate('(el) => el.getContext("webgl2").getError()') == 0
    pile.evaluate('(el) => el.getContext("webgl2").getExtension("WEBGL_lose_context").loseContext()')
    expect(pile).to_be_hidden()
    assert page.locator('#specimen-image').evaluate('(el) => getComputedStyle(el).opacity') == '1'

    fallback = browser.new_page()
    fallback.add_init_script('''const nativeContext = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function(type, ...args) {
        return type === 'webgl2' ? null : nativeContext.call(this, type, ...args);
      };''')
    fallback.goto(URL, wait_until='networkidle')
    expect(fallback.locator('#pellet-pile')).to_be_hidden()
    expect(fallback.locator('#pile-reset')).to_be_hidden()
    assert fallback.locator('#specimen-image').evaluate('(el) => el.complete && el.naturalWidth > 0 && getComputedStyle(el).opacity === "1"')

    phone = browser.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    mobile = phone.new_page()
    mobile.on('pageerror', lambda error: errors.append(str(error)))
    mobile.goto(URL, wait_until='networkidle')
    mobile_pile = mobile.locator('#pellet-pile')
    mobile_pile.scroll_into_view_if_needed()
    rect = mobile_pile.bounding_box()
    mobile.touchscreen.tap(rect['x'] + rect['width']/2, rect['y'] + rect['height']*.46)
    expect(mobile_pile).to_have_attribute('data-state', 'moving')
    assert mobile_pile.evaluate('(el) => getComputedStyle(el).touchAction') == 'pan-y'
    assert mobile.evaluate('document.documentElement.scrollWidth <= innerWidth')
    mobile.screenshot(path=str(ROOT / 'preview-pile-mobile.png'))
    assert not errors, errors
    browser.close()
    print('PASS: pointer scatter, settling with no idle redraw, reset, keyboard, material switch, reduced-motion fallback, mobile tap, no JS errors.')
