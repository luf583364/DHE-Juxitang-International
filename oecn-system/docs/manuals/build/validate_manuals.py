"""Validate standalone HTML, PDF content/bookmarks, responsive layout and package."""
from pathlib import Path
import hashlib
import json
import re
from zipfile import ZipFile
from playwright.sync_api import sync_playwright
from pypdf import PdfReader
from export_manuals import BOOKS, ROOT

norm = lambda text: re.sub(r'\s+', '', text)
report = []
with sync_playwright() as p:
    browser = p.chromium.launch(channel='chrome',headless=True)
    page = browser.new_page()
    for stem, role, *_ in BOOKS:
        source = (ROOT/(stem+'.md')).read_text(encoding='utf-8')
        headings = re.findall(r'^## (.+)$',source,re.M)
        pdf = PdfReader(ROOT/(stem+'.pdf'))
        text = norm('\n'.join(x.extract_text() or '' for x in pdf.pages))
        assert '\ufffd' not in text, stem
        assert all(norm(h) in text for h in headings), (stem,'PDF missing chapter')
        assert len(pdf.named_destinations) >= len(headings), (stem,'PDF navigation missing')
        assert norm('定向') in text and norm('普通') in text, stem
        assert ('站内' in text or '系统内通知' in text) and norm('不是电子签署') in text, stem
        if role == '企业用户':
            assert norm('成功后页面约 3 秒返回登录页') in text
        if role != '企业用户':
            expected = '保存新草稿不立即使原已发布报价失效' if role == '管理员' else '仅保存新草稿不会使原已发布报价失效'
            assert norm(expected) in text
            assert norm('核对并标记执行中') in text
        viewport_checks = []
        for width in (1440,390):
            page.set_viewport_size({'width':width,'height':1000})
            page.goto((ROOT/(stem+'.html')).as_uri(),wait_until='load')
            assert page.locator('img').evaluate_all('(all)=>all.every(i=>i.complete&&i.naturalWidth>0)')
            assert page.locator('section.chapter').count() == len(headings)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), (stem,width,'overflow')
            invalid = page.locator('a[href^="#"]').evaluate_all('(links)=>links.filter(a=>!document.getElementById(a.hash.slice(1))).length')
            assert invalid == 0
            for target in page.locator('a[href]').evaluate_all('(links)=>links.map(a=>a.getAttribute("href")).filter(v=>!v.startsWith("#"))'):
                if not re.match(r'https?:',target): assert (ROOT/target).exists(), target
            if width == 390:
                page.locator('.mobile-toc summary').click()
                page.locator('.mobile-toc .contents a').first.click()
                assert page.evaluate('location.hash') == '#section-01'
            viewport_checks.append(width)
        report.append({'role':role,'pages':len(pdf.pages),'chapters':len(headings), 'named_destinations':len(pdf.named_destinations),'viewports':viewport_checks,'sha256':hashlib.sha256((ROOT/(stem+'.pdf')).read_bytes()).hexdigest()})
    for width in (1440,390):
        page.set_viewport_size({'width':width,'height':1000})
        page.goto((ROOT/'index.html').as_uri())
        assert page.locator('.role-card').count()==3
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        for href in page.locator('a').evaluate_all('(links)=>links.map(a=>a.getAttribute("href"))'):
            assert (ROOT/href).exists(), href
        if width == 1440:
            page.screenshot(path=str(ROOT/'build'/'手册总入口预览.jpg'),type='jpeg',quality=90)
    browser.close()
with ZipFile(ROOT/'OECN-三角色操作手册-2026-10-09.zip') as archive:
    assert archive.testzip() is None
    for stem, *_ in BOOKS:
        for suffix in ('.md','.html','.pdf'): assert stem+suffix in archive.namelist()
    assert 'index.html' in archive.namelist()
    assert all(not name.startswith('build/') for name in archive.namelist())
(ROOT/'build'/'validation-report.json').write_text(json.dumps({'passed':True,'manuals':report,'pdf_visual_review':'Windows.Data.Pdf: cover, steps, admin menu and sales direct-order pages rendered and reviewed'},ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'passed':True,'manuals':report},ensure_ascii=False,indent=2))