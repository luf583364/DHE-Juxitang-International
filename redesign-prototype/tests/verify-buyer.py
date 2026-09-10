"""Acceptance of local buyer flows; no calls to the original business site."""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
URL = 'http://127.0.0.1:8765/'

with sync_playwright() as p:
    browser = p.chromium.launch(channel='chrome', headless=True)
    context = browser.new_context(viewport={'width': 1440, 'height': 1050}, accept_downloads=True)
    page = context.new_page()
    errors, requests = [], []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('request', lambda r: requests.append((r.method, r.url)))
    page.goto(URL + '#workspace/dashboard', wait_until='networkidle')
    root = page.locator('[data-screen="workspace"]')
    content = page.locator('#wb-content')
    dialog = page.locator('#wb-dialog')

    def navigate(name):
        page.locator(f'.side-item[data-workspace-target="{name}"]').click()

    def click_action(name, scope=None):
        (scope if scope is not None else root).locator(f'[data-wb-action="{name}"]').first.click()

    expect(root).to_be_visible()
    expect(page.locator('#wb-task-count')).to_have_text('3')
    for removed in ['物流追踪', '在途动态', '在途批次', '预计到达', '运输中', '司机']:
        assert removed not in root.inner_text(), removed
    expect(content.locator('.wb-metric')).to_have_count(4)
    # Main text, action and state colors stay legible on their actual surfaces.
    contrasts = page.evaluate('''() => {
      function rgb(s) { return (s.match(/[\\d.]+/g)||[]).slice(0,3).map(Number); }
      function luminance(c) { return c.map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4;}).reduce((a,v,i)=>a+v*[.2126,.7152,.0722][i],0); }
      return ['.wb-welcome h2','.wb-metric>b','.wb-task-row b','.wb-record strong','.wb-button.primary','.wb-status.amber','.wb-status.sage'].map(selector=>{
        const el=document.querySelector(selector);let bg=el;
        while(bg&&getComputedStyle(bg).backgroundColor==='rgba(0, 0, 0, 0)')bg=bg.parentElement;
        const a=luminance(rgb(getComputedStyle(el).color)),b=luminance(rgb(getComputedStyle(bg).backgroundColor));
        return [selector,(Math.max(a,b)+.05)/(Math.min(a,b)+.05)];
      });
    }''')
    assert all(ratio>=4.5 for _,ratio in contrasts),contrasts
    click_action('metric')
    expect(page.locator('#workspace-title')).to_have_text('询价管理')
    expect(content.locator('tbody tr')).to_have_count(2)
    expect(content.locator('.wb-tabs .is-active')).to_have_text('待报价')
    page.locator('#wb-search').fill('NO-RESULT')
    expect(content.locator('.wb-empty')).to_be_visible()
    page.locator('#wb-search').fill('Y26')
    expect(content.locator('tbody tr')).to_have_count(1)

    # Save an incomplete draft, close, reload and complete every original RFQ group.
    click_action('new-inquiry')
    form = page.locator('#wb-inquiry-form')
    form.locator('[name="product"]').fill('OEGQ800')
    form.locator('[name="quantity"]').fill('6.5')
    click_action('save-inquiry', dialog)
    expect(page.locator('#wb-draft-state')).to_contain_text('草稿已保存')
    page.keyboard.press('Escape')
    expect(dialog).not_to_be_visible()
    page.reload(wait_until='networkidle')
    expect(page.locator('#workspace-title')).to_have_text('询价管理')
    click_action('new-inquiry')
    expect(form.locator('[name="product"]')).to_have_value('OEGQ800')
    expect(form.locator('[name="quantity"]')).to_have_value('6.5')
    form.locator('[type="submit"]').click()
    expect(dialog.locator('#wb-dialog-title')).to_have_text('新建采购询价')
    form.locator('[name="category"]').select_option('碳纤维')
    form.locator('[name="unit"]').select_option('千克')
    form.locator('[name="currency"]').select_option('EUR')
    form.locator('[name="trade"]').select_option('CIF')
    form.locator('[name="shipping"]').select_option('空运')
    form.locator('[name="payment"]').select_option('L/C')
    form.locator('[name="destination"]').fill('Hamburg')
    form.locator('[name="date"]').fill('2026-12-01')
    form.locator('[name="targetPrice"]').fill('85')
    form.locator('[name="budget"]').fill('900')
    form.locator('[name="leadTime"]').fill('30')
    form.locator('[name="notes"]').fill('Need specification <script>window.BAD=true</script>')
    form.locator('[type="submit"]').click()
    expect(dialog.locator('#wb-dialog-title')).to_have_text('核对询价内容')
    for text in ['EUR', 'CIF', '空运', 'L/C', 'Hamburg', '2026-12-01', '85', '900', '30 天']:
        expect(dialog).to_contain_text(text)
    assert page.evaluate('window.BAD') is None
    click_action('submit-inquiry', dialog)
    expect(content.locator('tbody tr')).to_have_count(6)
    page.reload(wait_until='networkidle')
    expect(content.locator('tbody tr')).to_have_count(6)

    # Existing quotation converts once and creates a contract task.
    root.locator('[data-wb-action="filter"][data-filter="待确认报价"]').click()
    click_action('inquiry', content)
    click_action('convert', dialog)
    expect(page.locator('#workspace-title')).to_have_text('订单中心')
    expect(content.locator('tbody tr')).to_have_count(5)
    data = page.evaluate("JSON.parse(localStorage.getItem('oecn-buyer-v2'))")
    converted = next(r for r in data['inquiries'] if r['id'] == 'RFQ-260908-001')
    assert converted['status'] == '已转订单'
    new_order = next(r for r in data['orders'] if r['id'] == converted['orderId'])
    assert new_order['amount'] == 58240
    navigate('dashboard')
    expect(page.locator('#wb-task-count')).to_have_text('3')
    root.locator('.wb-task-row[data-id="RD-260908-018"]').click()
    click_action('confirm-order', dialog)
    expect(page.locator('#wb-task-count')).to_have_text('2')
    navigate('orders')
    root.locator('[data-wb-action="filter"][data-filter="执行中"]').click()
    expect(content.locator('tbody tr')).to_have_count(3)
    with page.expect_download() as dl:
        click_action('export-orders')
    exported = Path(dl.value.path()).read_text(encoding='utf-8-sig')
    assert len(exported.splitlines()) == 4
    assert 'RD-260908-018' in exported and 'RD-260825-006' not in exported

    # Files: exact selected bytes, filtering, unsupported and over-size uploads.
    navigate('files')
    expect(content.locator('.wb-file-list article')).to_have_count(4)
    with page.expect_download() as dl:
        click_action('download', content)
    assert '非正式合同' in Path(dl.value.path()).read_text(encoding='utf-8-sig')
    page.locator('#wb-file-upload').set_input_files({'name':'local-notes.txt','mimeType':'text/plain','buffer':b'local attachment'})
    root.locator('[data-wb-action="filter"][data-filter="本地文件"]').click()
    expect(content.locator('.wb-file-list article')).to_have_count(1)
    with page.expect_download() as dl:
        click_action('download', content)
    assert Path(dl.value.path()).read_bytes() == b'local attachment'
    page.locator('#wb-file-upload').set_input_files({'name':'invalid.exe','mimeType':'application/octet-stream','buffer':b'not executable'})
    expect(page.locator('#wb-toast')).to_contain_text('不支持')
    expect(content.locator('.wb-file-list article')).to_have_count(1)
    page.locator('#wb-file-upload').set_input_files({'name':'too-large.pdf','mimeType':'application/pdf','buffer':b'0' * (10*1024*1024+1)})
    expect(page.locator('#wb-toast')).to_contain_text('不超过 10 MB')

    # Company: all 13 original fields and six document categories.
    navigate('verification')
    company = page.locator('#company-form')
    expect(company.locator('.wb-fields input')).to_have_count(13)
    expect(company.locator('[data-certificate]')).to_have_count(6)
    company.locator('[name="registration"]').fill('DEMO-1234')
    company.locator('[name="address"]').fill('Demo registered address')
    company.locator('[name="headOffice"]').fill('Demo headquarters')
    click_action('save-company')
    page.reload(wait_until='networkidle')
    expect(company.locator('[name="registration"]')).to_have_value('DEMO-1234')
    company.locator('[type="submit"]').click()
    expect(page.locator('#wb-toast')).to_contain_text('还需完善 2 项')
    for name in ['营业执照','公司注册证明']:
        company.locator(f'[data-certificate="{name}"]').set_input_files({'name':'demo.pdf','mimeType':'application/pdf','buffer':b'%PDF-1.4\n demo'})
    company.locator('[type="submit"]').click()
    expect(dialog.locator('#wb-dialog-title')).to_have_text('资料预检通过')
    page.keyboard.press('Escape')
    navigate('dashboard')
    expect(page.locator('#wb-task-count')).to_have_text('1')
    page.reload(wait_until='networkidle')
    expect(page.locator('#wb-task-count')).to_have_text('2')

    # Account preferences persist; password entry does not collect secrets.
    navigate('settings')
    page.locator('#wb-profile-form [name="name"]').fill('测试采购员')
    page.locator('#wb-profile-form [type="submit"]').click()
    page.locator('#wb-preferences-form [name="quotation"]').uncheck()
    page.locator('#wb-preferences-form [type="submit"]').click()
    page.reload(wait_until='networkidle')
    expect(page.locator('#wb-profile-form [name="name"]')).to_have_value('测试采购员')
    expect(page.locator('#wb-preferences-form [name="quotation"]')).not_to_be_checked()
    click_action('password')
    expect(dialog).to_contain_text('Update Password')
    expect(dialog.locator('input[type="password"]')).to_have_count(0)
    page.keyboard.press('Escape')

    # Fresh screenshots and every page at desktop/tablet/mobile sizes.
    fresh = browser.new_context(viewport={'width': 1440,'height': 1080})
    shot = fresh.new_page()
    shot.on('pageerror', lambda e: errors.append(str(e)))
    shot.goto(URL+'#workspace/dashboard', wait_until='networkidle')
    for name in ['dashboard','inquiries','orders','tasks','files','verification','settings']:
        shot.locator(f'.side-item[data-workspace-target="{name}"]').click()
        shot.screenshot(path=str(ROOT/f'preview-buyer-{name}.png'),full_page=True)
    for width in [1920,1440,1024,768,720,390,360]:
        shot.set_viewport_size({'width':width,'height':960})
        for name in ['dashboard','inquiries','orders','tasks','files','verification','settings']:
            shot.locator(f'.side-item[data-workspace-target="{name}"]').click()
            assert shot.evaluate('document.documentElement.scrollWidth <= innerWidth'),f'Overflow: {width}px / {name}'
        shot.locator('.side-item[data-workspace-target="inquiries"]').click()
        shot.locator('[data-wb-action="new-inquiry"]').click()
        assert shot.locator('#wb-dialog').evaluate('(el)=>el.scrollWidth<=el.clientWidth+1'),f'Dialog overflow {width}'
        shot.keyboard.press('Escape')
    shot.set_viewport_size({'width':390,'height':844})
    shot.locator('.side-item[data-workspace-target="dashboard"]').click()
    shot.screenshot(path=str(ROOT/'preview-buyer-mobile.png'),full_page=True)
    shot.locator('[data-wb-action="new-inquiry"]').click()
    shot.screenshot(path=str(ROOT/'preview-buyer-inquiry-mobile.png'))
    shot.keyboard.press('Escape')
    shot.set_viewport_size({'width':1440,'height':1080})
    shot.locator('[data-wb-action="new-inquiry"]').click()
    shot.screenshot(path=str(ROOT/'preview-buyer-inquiry-form.png'))
    # Native modal keyboard containment and focus return.
    shot.locator('#wb-inquiry-form [type="submit"]').focus()
    shot.keyboard.press('Tab')
    assert shot.evaluate("document.querySelector('#wb-dialog').contains(document.activeElement)")
    shot.keyboard.press('Escape')
    expect(shot.locator('[data-wb-action="new-inquiry"]')).to_be_focused()
    shot.locator('[data-screen-target="home"]').click()
    expect(shot.locator('.sales-home')).to_be_visible()
    expect(shot.locator('.grade-row')).to_have_count(5)
    shot.locator('.header-quote').click()
    expect(shot.locator('.rfq-drawer')).to_be_visible()
    shot.keyboard.press('Escape')
    assert not errors,errors
    assert all(method=='GET' and url.startswith(URL) for method,url in requests),requests
    print('PASS: draft restore, complete RFQ, literal unsafe text, quote/order transitions, calculated tasks, CSV, file bytes and validation, company persistence/precheck, account settings, seven pages at seven widths, native dialog focus, sales entry; no JS errors or external submissions.')
    browser.close()
