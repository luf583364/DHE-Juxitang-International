"""Photo-backed CF: detail inspection, motion/accessibility and no WebGL dependency."""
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
    cf = page.locator('#carbon-fiber')
    photo = page.locator('#specimen-image')
    expect(cf).to_be_hidden()
    page.locator('[data-specimen-tab="cf"]').click()
    expect(cf).to_be_visible()
    expect(page.locator('#pellet-pile')).to_be_hidden()
    expect(cf).to_have_attribute('data-mode', 'overview')
    expect(photo).to_have_attribute('src', 'assets/carbon-fiber-hero-crisp-v6.png')
    photo.evaluate('(el) => el.decode()')
    expect(page.locator('[data-family="cf"] .family-art img')).to_have_attribute('src', 'assets/carbon-fiber-tow-v1.png')
    assert photo.evaluate('(el) => el.complete && el.naturalWidth > 1000 && getComputedStyle(el).opacity === "1"')
    page.wait_for_timeout(750)
    page.screenshot(path=str(ROOT / 'preview-carbon-photo.png'))
    initial = photo.evaluate('(el) => getComputedStyle(el).transform')
    rect = cf.bounding_box()
    page.mouse.move(rect['x'] + rect['width']*.7, rect['y'] + rect['height']*.45, steps=15)
    page.wait_for_timeout(750)
    assert photo.evaluate('(el) => getComputedStyle(el).transform') == initial, 'Hover must preserve full framing'
    assert photo.evaluate('(el) => getComputedStyle(el).objectFit') == 'contain'
    expect(cf).to_have_class('loupe-visible')
    expect(page.locator('.carbon-loupe')).to_be_visible()
    assert page.locator('.carbon-loupe').evaluate('(el) => Number(el.dataset.sourcePixels) >= Number(el.dataset.displayPixels) - 1')
    page.screenshot(path=str(ROOT / 'preview-carbon-loupe.png'))
    page.mouse.click(rect['x'] + rect['width']*.55, rect['y'] + rect['height']*.4)
    expect(cf).to_have_attribute('aria-pressed', 'true')
    page.wait_for_timeout(750)
    assert photo.evaluate('(el) => new DOMMatrix(getComputedStyle(el).transform).a') > 1.7
    page.screenshot(path=str(ROOT / 'preview-carbon-detail.png'))
    before_drag = photo.evaluate('(el) => getComputedStyle(el).transform')
    page.mouse.move(rect['x']+rect['width']*.5, rect['y']+rect['height']*.4)
    page.mouse.down()
    page.mouse.move(rect['x']+rect['width']*.68, rect['y']+rect['height']*.49, steps=15)
    page.mouse.up()
    expect(cf).to_have_attribute('data-mode', 'detail')
    expect(cf).to_have_attribute('data-state', 'resting', timeout=4000)
    assert photo.evaluate('(el) => getComputedStyle(el).transform') != before_drag
    stable = photo.evaluate('(el) => getComputedStyle(el).transform')
    page.wait_for_timeout(250)
    assert photo.evaluate('(el) => getComputedStyle(el).transform') == stable
    page.locator('#carbon-reset').click()
    expect(cf).to_have_attribute('data-mode', 'overview')
    cf.focus()
    page.keyboard.press('Space')
    expect(cf).to_have_attribute('data-mode', 'detail')
    page.keyboard.press('ArrowRight')
    page.keyboard.press('Escape')
    expect(cf).to_have_attribute('data-mode', 'overview')
    page.locator('#language-toggle').click()
    expect(cf).to_have_attribute('aria-label', '碳纤维材质细节。悬停局部放大，点击或按空格进入细节；鼠标拖动或方向键移动查看，R 或 Escape 返回。AI 示意图，非实拍。')
    expect(page.locator('#carbon-reset')).to_contain_text('完整视图')
    page.locator('[data-specimen-tab="pp"]').click()
    expect(cf).to_be_hidden()
    expect(page.locator('#pellet-pile')).to_be_visible()
    page.locator('[data-specimen-tab="cf"]').click()
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function('getComputedStyle(document.querySelector("#specimen-image")).transform === "none"')
    assert photo.evaluate('(el) => getComputedStyle(el).transform') == 'none'
    assert photo.evaluate('(el) => getComputedStyle(el).transitionDuration') == '0s'
    cf.focus()
    page.keyboard.press('Space')
    expect(cf).to_have_attribute('data-mode', 'detail')
    assert photo.evaluate('(el) => getComputedStyle(el).transitionDuration') == '0s'

    phone = browser.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    mobile = phone.new_page()
    mobile.goto(URL, wait_until='networkidle')
    mobile.locator('[data-specimen-tab="cf"]').click()
    mcf = mobile.locator('#carbon-fiber')
    r = mcf.bounding_box()
    mobile.touchscreen.tap(r['x']+r['width']*.5, r['y']+r['height']*.45)
    expect(mcf).to_have_attribute('data-mode', 'detail')
    mobile.locator('#carbon-reset').click()
    mobile.wait_for_timeout(750)
    mobile.screenshot(path=str(ROOT / 'preview-carbon-photo-mobile.png'))
    assert mcf.evaluate('(el) => getComputedStyle(el).touchAction') == 'pan-y'
    assert mobile.evaluate('document.documentElement.scrollWidth <= innerWidth')
    retina = browser.new_context(viewport={'width':1920,'height':1080}, device_scale_factor=2)
    highdpi = retina.new_page()
    highdpi.goto(URL, wait_until='networkidle')
    highdpi.locator('[data-specimen-tab="cf"]').click()
    highdpi.locator('#specimen-image').evaluate('(el) => el.decode()')
    highrect = highdpi.locator('#carbon-fiber').bounding_box()
    highdpi.mouse.move(highrect['x']+highrect['width']*.55, highrect['y']+highrect['height']*.45)
    expect(highdpi.locator('.carbon-loupe')).to_be_visible()
    assert highdpi.locator('.carbon-loupe').evaluate('(el) => Number(el.dataset.sourcePixels) >= Number(el.dataset.displayPixels) - 1')
    assert highdpi.locator('.carbon-loupe canvas').evaluate('(el) => el.width >= el.clientWidth * devicePixelRatio - 1')
    highdpi.locator('#carbon-fiber').click(position={'x':highrect['width']*.5,'y':highrect['height']*.4})
    expect(highdpi.locator('#carbon-fiber')).to_have_attribute('data-state', 'resting', timeout=4000)
    assert highdpi.locator('#specimen-image').evaluate('''el => {
      const scale = new DOMMatrix(getComputedStyle(el).transform).a;
      const field = el.parentElement;
      const fit = Math.min(field.clientWidth / el.naturalWidth, field.clientHeight / el.naturalHeight);
      return scale <= Math.max(1, 1 / (fit * devicePixelRatio)) + .001;
    }'''), 'Detail view must respect source resolution on dense screens'
    highdpi.screenshot(path=str(ROOT / 'preview-carbon-loupe-retina.png'))
    fallback = browser.new_page()
    fallback.add_init_script('''const native = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function(type, ...args) {
      return type === 'webgl2' ? null : native.call(this, type, ...args);
    };''')
    fallback.goto(URL, wait_until='networkidle')
    fallback.locator('[data-specimen-tab="cf"]').click()
    expect(fallback.locator('#carbon-fiber')).to_be_visible()
    fallback.locator('#specimen-image').evaluate('(el) => el.decode()')
    assert fallback.locator('#specimen-image').evaluate('(el) => el.complete && el.naturalWidth > 0 && getComputedStyle(el).opacity === "1"')
    assert not errors, errors
    browser.close()
    print('PASS: uncropped static CF overview, loupe, click/keyboard/touch detail view, reset, PP switch, Chinese, reduced motion and no-WebGL support.')
