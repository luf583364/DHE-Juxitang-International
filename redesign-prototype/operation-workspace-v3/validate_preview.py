"""Exercise the isolated V3 preview in Chrome. No production services involved."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent
URL='http://127.0.0.1:8892/index.html'
fixture_number=0
results={'checks':[], 'layouts':[], 'errors':[], 'failed_assets':[], 'external_requests':[]}

def check(name, condition):
    assert condition, name
    results['checks'].append(name)

def navigate(page, target):
    page.evaluate('(target)=>navigate(target)', target)
    page.wait_for_timeout(40)

def fixture(page, name):
    global fixture_number
    fixture_number+=1
    page.goto(URL+'?fixture='+str(fixture_number)+'#'+name)
    page.wait_for_timeout(40)

def state(page, expression):
    return page.evaluate(expression)

def layout(page, name, width, height):
    page.set_viewport_size({'width':width,'height':height})
    page.wait_for_timeout(35)
    metrics=page.evaluate('''() => ({
        width:innerWidth, scroll:document.documentElement.scrollWidth,
        heading:!!document.querySelector('h1')?.textContent,
        action:document.querySelector('#actionbar').getBoundingClientRect().bottom,
        actionTop:document.querySelector('#actionbar').getBoundingClientRect().top,
        bodyHeight:innerHeight
    })''')
    check('layout '+name+' '+str(width), metrics['scroll']<=width+1 and metrics['heading'] and metrics['action']<=height+1 and metrics['actionTop']>=0)
    results['layouts'].append({'view':name,'width':width,**metrics})

with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome',headless=True)
    page=browser.new_page(viewport={'width':1440,'height':1000},device_scale_factor=1)
    page.on('pageerror',lambda error:results['errors'].append(str(error)))
    page.on('response',lambda response:results['failed_assets'].append(str(response.status)+' '+response.url) if response.status>=400 else None)
    page.on('request',lambda request:results['external_requests'].append(request.url) if not request.url.startswith('http://127.0.0.1:8892/') and not request.url.startswith('data:') else None)

    fixture(page,'contract')
    check('sales navigation exposes seven useful modules',page.locator('#side-nav [data-nav-view]').count()==7)
    check('sales has no administrator configuration group',page.locator('#side-nav [data-action="toggle-admin"]').count()==0)
    navigate(page,'ordersList')
    check('sales navigation retains sales role',page.locator('#role-select').input_value()=='sales')
    page.locator('[data-filter="executing"]').click()
    check('execution status is distinct from completed orders', page.locator('.data-table tbody tr:visible').count()==1)
    page.locator('[data-filter="done"]').click()
    check('completed filter excludes executing and draft orders', page.locator('.data-table tbody tr:visible').count()==0)
    page.locator('[data-filter="all"]').click()
    page.locator('.data-table [data-nav-view="contract"]').click()
    check('orders list opens current contract without role switch',state(page,"view==='contract'&&role==='sales'"))
    page.locator('[name="shipment"]').fill('2026-12-08')
    page.locator('[name="payment"]').fill('2026-11-20')
    navigate(page,'files')
    navigate(page,'contract')
    check('contract edits survive module navigation',page.locator('[name="shipment"]').input_value()=='2026-12-08' and state(page,'state.dirty'))
    page.locator('[data-action="contract-save"]').click()
    check('saved contract preview has expected amount',state(page,'state.contractSaved.total===205000&&!state.dirty'))
    page.locator('[data-action="order-edit"]').click()
    page.locator('#order-edit-form [name="quantity"]').fill('26000')
    page.locator('[data-action="order-edit-apply"]').click()
    check('modified draft blocks issue until saved',page.locator('[data-action="contract-review"]').is_disabled())
    page.locator('[data-action="contract-save"]').click()
    check('new draft amount and original accepted quote remain distinct',state(page,'state.contractSaved.total===213200&&state.acceptedQuote.total===205000'))
    page.locator('[data-action="contract-review"]').click()
    page.locator('#submit-ack').check()
    page.locator('[data-action="contract-issue"]').click()
    check('issue hands off to customer specified version',state(page,"role==='customer'&&view==='customerContract'&&state.contractIssued.total===213200"))
    page.locator('#contract-ack').check()
    page.locator('[data-action="contract-confirm"]').click()
    check('normal order confirmation does not skip execution',state(page,'state.confirmed&&!state.executing&&!state.direct'))
    page.select_option('#role-select','sales')
    navigate(page,'execution')
    page.locator('#execution-ack').check()
    page.locator('[data-action="execution-submit"]').click()
    check('normal order enters execution after sales review',state(page,'state.executing'))

    fixture(page,'quote')
    page.locator('#quote-form [name="quantity"]').fill('27000')
    navigate(page,'files')
    navigate(page,'inquiriesList')
    page.locator('.data-table [data-nav-view="quote"]').click()
    check('unsaved quotation fields survive navigation',page.locator('#quote-form [name="quantity"]').input_value()=='27000')
    page.locator('[data-action="quote-save"]').click()
    check('quote save lands on the saved version',state(page,"view==='quoteReview'&&state.quoteVersion===1&&state.quantity===27000"))
    page.locator('#quote-ack').check()
    page.locator('[data-action="quote-publish"]').click()
    check('quotation publication still works',state(page,'state.published'))

    fixture(page,'dashboard')
    check('administrator sees full grouped navigation',state(page,"role==='admin'") and page.locator('#side-nav [data-nav-view]').count()==11)
    page.locator('#side-nav [data-action="toggle-admin"]').click()
    check('administrator configuration expands',page.locator('#group-admin').is_visible())
    page.locator('#side-nav [data-nav-view="products"]').click()
    check('product entry retains administrator role',state(page,"role==='admin'&&view==='products'"))
    page.locator('#side-nav [data-action="toggle-admin"]').click()
    check('configuration can collapse while a configuration page is active',not page.locator('#group-admin').is_visible())
    navigate(page,'ordersList')
    page.locator('.data-table [data-nav-view="contract"]').click()
    check('administrator browsing a contract stays administrator',state(page,"role==='admin'&&view==='contract'"))
    navigate(page,'presets')
    old_seller=state(page,'state.seller')
    page.locator('[data-action="preset-edit"]').click()
    page.locator('#preset-preview-form [name="seller"]').fill('OECN EXAMPLE SELLER V2')
    page.locator('[data-action="preset-preview-save"]').click()
    check('master data becomes new version without changing existing order',state(page,'shellState.preset.version===2') and state(page,'state.seller')==old_seller)
    navigate(page,'contract')
    page.locator('[data-expand="seller-info"]').click()
    page.locator('[data-action="switch-seller"]').click()
    page.locator('[data-action="seller-apply"]').click()
    check('explicit scheme selection changes only current draft',state(page,"state.seller==='OECN EXAMPLE SELLER V2'&&state.dirty"))

    navigate(page,'accounts')
    page.locator('[data-action="invite-preview"]').click()
    page.locator('#invite-preview-form [name="name"]').fill('Example Sales')
    page.locator('#invite-preview-form [name="email"]').fill('new.sales@example.test')
    page.locator('[data-action="invite-preview-save"]').click()
    check('invitation preview is local only',state(page,'shellState.invites.length===1'))
    page.locator('#list-search').fill('missing-record')
    check('empty search has clear recovery',page.locator('#list-empty').is_visible())
    page.locator('[data-action="clear-filter"]').click()
    check('clear filter restores list',not page.locator('#list-empty').is_visible())
    page.keyboard.press('Control+k')
    check('keyboard function search opens',page.locator('#modal').is_visible() and page.locator('#command-input').evaluate('(el)=>el===document.activeElement'))
    page.locator('#command-input').fill('products')
    page.locator('#command-results [data-nav-view="products"]').click()
    check('command search opens allowed module',state(page,"view==='products'&&role==='admin'"))
    page.locator('[data-action="product-detail"]').first.click()
    page.locator('#product-preview-form [name="note"]').fill('Example product note')
    page.locator('[data-action="product-preview-save"]').click()
    check('product example edits remain in local preview',state(page,"shellState.productNotes['PPH Y40']==='Example product note'"))

    page.select_option('#role-select','customer')
    check('customer sees only six procurement/account modules',page.locator('#side-nav [data-nav-view]').count()==6 and page.locator('#side-nav [data-nav-view="accounts"]').count()==0)
    navigate(page,'files')
    check('customer files exclude internal contract draft',page.locator('.data-table [data-nav-view="contract"]').count()==0)

    fixture(page,'customerWait')
    navigate(page,'ordersList')
    check('customer without accepted quote sees no invented order', page.locator('.data-table tbody tr').count()==0 and page.locator('#list-empty').is_visible())

    fixture(page,'direct')
    page.locator('[data-action="direct-create"]').click()
    page.locator('[name="shipment"]').fill('2026-12-08')
    page.locator('[name="payment"]').fill('2026-11-20')
    page.locator('[data-action="contract-save"]').click()
    page.locator('[data-action="contract-review"]').click()
    page.locator('#submit-ack').check()
    page.locator('[data-action="contract-issue"]').click()
    page.locator('#contract-ack').check()
    page.locator('[data-action="contract-confirm"]').click()
    check('direct order completes after customer confirmation',state(page,"state.direct&&state.confirmed&&view==='completed'"))

    modules=['dashboard','companies','inquiriesList','ordersList','files','presets','products','accounts','audit','mail','notifications','settings']
    core=['register','enterprise','inquiry','companyReview','intake','quote','quoteReview','buyerQuote','contract','customerContract','execution','direct']
    for name in modules+core:
        fixture(page,name)
        layout(page,name,1440,1000)
        layout(page,name,390,844)
    for name in ['dashboard','ordersList','contract','accounts']:
        fixture(page,name)
        layout(page,name,360,800)
        layout(page,name,1024,768)

    page.set_viewport_size({'width':390,'height':844})
    fixture(page,'dashboard')
    page.locator('[data-action="mobile-navigation"]').click()
    page.locator('#mobile-navigation [data-action="toggle-admin"]').click()
    page.screenshot(path=str(ROOT/'navigation-mobile.png'))
    page.locator('#mobile-navigation [data-nav-view="accounts"]').click()
    check('mobile navigation reaches administrator modules and closes',state(page,"view==='accounts'&&role==='admin'") and not page.locator('#nav-drawer').is_visible())
    page.locator('[data-action="mobile-navigation"]').click()
    page.keyboard.press('Escape')
    check('mobile navigation supports escape',not page.locator('#nav-drawer').is_visible())

    shots=[('contract','contract-desktop.png'),('dashboard','admin-desktop.png'),('ordersList','orders-desktop.png'),('customerContract','customer-desktop.png')]
    for name,filename in shots:
        fixture(page,name);page.set_viewport_size({'width':1440,'height':1000})
        if name=='dashboard':page.locator('#side-nav [data-action="toggle-admin"]').click()
        page.screenshot(path=str(ROOT/filename))
    fixture(page,'contract');page.set_viewport_size({'width':390,'height':844});page.screenshot(path=str(ROOT/'contract-mobile.png'),full_page=True)
    check('no JavaScript errors',not results['errors'])
    check('no failed local assets',not results['failed_assets'])
    check('no API or external requests',not results['external_requests'])
    results['status']='pass'
    results['check_count']=len(results['checks'])
    (ROOT/'validation.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'status':'pass','checks':len(results['checks']),'layouts':len(results['layouts']),'errors':results['errors'],'external_requests':results['external_requests']}))
    browser.close()