"""Build three offline role manuals and printable PDFs from audited Markdown."""
from pathlib import Path
import base64
import html
import json
import re
from datetime import datetime
from zipfile import ZipFile, ZIP_DEFLATED
from playwright.sync_api import sync_playwright
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
DATE = '2026-10-09'
BOOKS = [
    ('01-用户操作手册', '企业用户', '创建账号、企业认证、询价与合同确认', '从第一次注册到核对合同，每一步都有入口、操作和结果。', 'user'),
    ('02-管理员操作手册', '管理员', '身份审核、销售分配与业务监督', '建立准确的资料来源，安排负责人，管理账户与版本交接。', 'admin'),
    ('03-销售操作手册', '销售', '需求、报价、合同与执行核对', '围绕本单下一步工作，完成普通询价和定向订单两条路线。', 'sales'),
]
CSS = r'''
:root{--ink:#213c33;--muted:#5f716a;--paper:#f5f4ef;--line:#dbe2d9;--accent:#a25636;--soft:#eef3ed;--gold:#b49a65}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--paper);color:var(--ink);font-family:"Microsoft YaHei","PingFang SC",Arial,sans-serif;font-size:15px;line-height:1.85}a{color:var(--accent);text-underline-offset:4px}a:focus-visible,button:focus-visible,summary:focus-visible{outline:3px solid var(--gold);outline-offset:4px}button{font:inherit;cursor:pointer}header.top{max-width:1280px;margin:0 auto;padding:28px 28px;display:flex;justify-content:space-between;gap:20px;align-items:center}.brand{font-weight:700;letter-spacing:.2em;font-size:24px}.brand small{display:block;font-size:9px;letter-spacing:.15em;font-weight:400}.top-actions{display:flex;gap:20px;align-items:center;font-size:13px}.print-button{border:1px solid var(--line);border-radius:6px;background:#fff;padding:8px 16px;color:var(--ink)}.layout{max-width:1280px;margin:0 auto 60px;display:grid;grid-template-columns:250px minmax(0,1fr);gap:26px;padding:0 28px}.sidebar{align-self:start;position:sticky;top:18px;max-height:calc(100vh - 36px);overflow:auto;padding:18px 14px 18px 0}.sidebar h2{font-size:13px;letter-spacing:.12em;margin:0 0 16px}.sidebar a,.contents a{display:block;text-decoration:none;border-left:2px solid transparent;padding:7px 12px;font-size:13px;line-height:1.65;color:var(--muted)}.sidebar a:hover,.sidebar a[aria-current="location"]{border-color:var(--accent);background:#eee7dd;color:var(--ink)}.book{background:#fff;border:1px solid var(--line);border-radius:12px;overflow:hidden;min-width:0;box-shadow:0 14px 40px #233b3310}.cover{padding:52px 50px 40px;background:linear-gradient(130deg,#f7faf5,#fff 80%);border-bottom:1px solid var(--line)}.eyebrow{color:var(--accent);font-size:11px;font-weight:700;letter-spacing:.13em}.role-number{font-size:68px;color:#c9d5cb;line-height:1;font-weight:600;float:right}.cover h1{font-size:36px;font-weight:600;line-height:1.5;letter-spacing:.03em;margin:28px 0 12px}.cover .subtitle{font-size:18px;color:var(--ink);margin:0 0 18px}.cover .intro{color:var(--muted);max-width:580px}.cover .cover-meta{display:flex;flex-wrap:wrap;gap:8px 24px;padding-top:24px;margin-top:30px;border-top:1px solid var(--line);font-size:12px;color:var(--muted)}.cover .principle{padding:18px 20px;background:var(--ink);color:#fff;margin-top:28px;border-radius:6px;font-size:14px}.mobile-toc{display:none}.print-toc{display:none}.body{padding:12px 50px 40px}section.chapter{padding-top:32px;margin-bottom:38px;scroll-margin-top:16px}section.chapter>h2{font-size:23px;border-bottom:2px solid var(--ink);padding-bottom:15px;margin:0 0 26px;line-height:1.5}h3{font-size:17px;margin:24px 0 12px;padding-left:12px;border-left:3px solid var(--gold);line-height:1.5}p{margin:12px 0}strong{font-weight:700}ol,ul{padding-left:24px;margin:14px 0}li{padding-left:3px;margin:6px 0}blockquote{margin:16px 0;padding:13px 18px;border-left:3px solid var(--gold);background:var(--soft);color:var(--muted)}code{font-family:Consolas,"Microsoft YaHei",monospace;font-size:.92em;padding:1px 4px;background:#edf1ed;border-radius:3px;overflow-wrap:anywhere}table{width:100%;border-collapse:collapse;margin:20px 0;table-layout:fixed;font-size:13px;line-height:1.75}th,td{text-align:left;vertical-align:top;padding:11px 12px;border:1px solid var(--line);overflow-wrap:anywhere}th{background:var(--soft);font-weight:700}td:first-child{width:27%;font-weight:500}tr:nth-child(even) td{background:#fbfcfa}figure{margin:26px 0 20px;border:1px solid var(--line);border-radius:6px;overflow:hidden;background:#fafbf8}figure img{display:block;width:100%;height:auto}figcaption{padding:10px 12px;border-top:1px solid var(--line);font-size:12px;color:var(--muted);line-height:1.5}.example-note{color:var(--accent);margin-right:10px;font-weight:600}.end-note{border-top:1px solid var(--line);margin-top:36px;padding-top:18px;font-size:12px;color:var(--muted)}.home{max-width:1160px;padding:0 28px;margin:0 auto 60px}.home .hero{border-top:2px solid var(--ink);padding:36px 0}.home h1{font-size:36px;line-height:1.5;margin:10px 0}.home .lead{color:var(--muted);max-width:780px}.role-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:20px}.role-card{background:#fff;border:1px solid var(--line);border-radius:10px;padding:26px;min-width:0}.role-card h2{font-size:23px;margin:14px 0}.role-card p{color:var(--muted);font-size:14px}.role-card .role-action{display:block;padding:10px 15px;background:var(--ink);color:#fff;border-radius:6px;text-decoration:none;text-align:center;margin:20px 0 12px}.role-card .links{display:flex;justify-content:space-between;gap:14px;font-size:13px}.facts{background:#fff;border:1px solid var(--line);border-radius:10px;padding:28px;margin-top:28px}.facts h2{font-size:21px;margin:0 0 16px}.download-all{display:inline-block;background:var(--accent);color:#fff;padding:10px 22px;text-decoration:none;border-radius:6px}.counts{font-size:12px;color:var(--muted)}
@media(max-width:850px){header.top{padding:20px}.layout{display:block;padding:0 16px}.sidebar{display:none}.cover{padding:32px 25px}.cover h1{font-size:28px}.cover .subtitle{font-size:16px}.role-number{font-size:50px}.body{padding:0 24px 30px}.mobile-toc{display:block;background:var(--soft);padding:16px 24px;border-bottom:1px solid var(--line)}.mobile-toc summary{cursor:pointer}section.chapter>h2{font-size:21px}.home{padding:0 20px}.home h1{font-size:28px}.role-grid{grid-template-columns:1fr}.facts{padding:20px}.top-actions{gap:12px}.print-button{display:none}th,td{padding:8px;font-size:12px}.brand{font-size:21px}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
@page{size:A4;margin:18mm 16mm 19mm}
@media print{html{scroll-behavior:auto}body{background:#fff;color:#20362f;font-size:10pt;line-height:1.65;-webkit-print-color-adjust:exact;print-color-adjust:exact}header.top,.sidebar,.mobile-toc{display:none}.layout{display:block;margin:0;padding:0;max-width:none}.book{border:0;border-radius:0;box-shadow:none;overflow:visible}.cover{position:relative;padding:12mm 8mm;min-height:248mm;background:#fff;break-after:page;border:0}.cover:before{content:"OECN / OPERATIONS";display:block;background:#203c32;color:#fff;padding:9mm;margin:-12mm -8mm 25mm;font-size:12pt;letter-spacing:.18em}.role-number{font-size:80pt;color:#cfdace;margin-top:0}.cover h1{font-size:28pt;margin:18mm 0 8mm;line-height:1.5}.cover .subtitle{font-size:14pt}.cover .intro{font-size:11pt}.cover .principle{margin-top:16mm;padding:7mm;font-size:10pt}.cover .cover-meta{position:absolute;bottom:15mm;left:8mm;right:8mm;font-size:9pt}.print-toc{display:block;min-height:240mm;padding:4mm 4mm 8mm;break-after:page}.print-toc h2{font-size:20pt;margin:0 0 9mm;border-bottom:2px solid var(--ink);padding-bottom:5mm}.contents a{font-size:10.5pt;padding:3mm 0;border:0;color:var(--ink);text-decoration:none}.contents-note{margin-top:10mm;border-top:1px solid var(--line);padding-top:6mm;font-size:9pt;color:var(--muted)}.body{padding:0}section.chapter{break-before:auto;padding-top:7mm;margin:0 0 3mm}section.chapter:first-child{padding-top:0}section.chapter>h2{font-size:17pt;margin:0 0 6mm;padding-bottom:4mm;break-after:avoid}h3{font-size:11.5pt;margin:5mm 0 3mm;break-after:avoid}p{margin:3mm 0;orphans:3;widows:3}ol,ul{margin:3mm 0;padding-left:6mm}li{margin:1.6mm 0;break-inside:avoid}blockquote{padding:3mm 4mm;font-size:9.5pt;break-inside:avoid}table{font-size:8.7pt;line-height:1.55;margin:4.5mm 0;break-inside:auto}thead{display:table-header-group}tr{break-inside:avoid}th,td{padding:2.7mm 2.8mm}figure{break-inside:avoid;margin:5mm 0;border-radius:0}figure img{max-height:78mm;width:100%;object-fit:contain;background:#f5f7f2}figcaption{font-size:8pt;padding:2mm 3mm}.end-note{font-size:8.5pt;break-inside:avoid}.body>.end-note{display:none}.home{margin:0;padding:0}.role-grid{display:block}.role-card{margin:5mm 0;break-inside:avoid}a{color:var(--ink)}code{font-size:.92em}}
'''

def inline(text):
    text = html.escape(text, quote=False)
    text = re.sub(r'`([^`]+)`', r'<code>\1</code>', text)
    text = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', text)
    text = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', lambda m:'<a href="'+html.escape(m[2], quote=True)+'">'+m[1]+'</a>', text)
    return text


def render_md(source):
    lines = source.splitlines()
    result, toc = [], []
    i, chapter = 0, False
    while i < len(lines):
        text = lines[i].strip()
        if not text or text.startswith('# '):
            i += 1
            continue
        if text.startswith('## '):
            if chapter: result.append('</section>')
            number = len(toc) + 1
            title, anchor = text[3:], f'section-{number:02d}'
            toc.append((anchor, title))
            result.append(f'<section class="chapter" id="{anchor}"><h2>{inline(title)}</h2>')
            chapter = True
            i += 1
            continue
        if text.startswith('### '):
            result.append('<h3>'+inline(text[4:])+'</h3>'); i += 1; continue
        if text.startswith('> '):
            # The opening scope statement appears on the cover, not twice.
            if chapter: result.append('<blockquote>'+inline(text[2:])+'</blockquote>')
            i += 1; continue
        if text.startswith('|'):
            rows = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                row = [v.strip() for v in lines[i].strip().strip('|').split('|')]
                if not all(re.fullmatch(r':?-+:?', v) for v in row): rows.append(row)
                i += 1
            result.append('<table><thead><tr>' + ''.join('<th scope="col">'+inline(v)+'</th>' for v in rows[0])+'</tr></thead><tbody>')
            for row in rows[1:]: result.append('<tr>'+''.join('<td>'+inline(v)+'</td>' for v in row)+'</tr>')
            result.append('</tbody></table>'); continue
        match = re.fullmatch(r'!\[([^\]]+)\]\(([^)]+)\)', text)
        if match:
            asset = (ROOT / match[2]).resolve()
            assert asset.is_relative_to(ROOT / 'assets') and asset.exists(), asset
            uri = 'data:image/jpeg;base64,' + base64.b64encode(asset.read_bytes()).decode()
            caption = html.escape(match[1])
            result.append(f'<figure><img src="{uri}" alt="{caption}" loading="eager"><figcaption><span class="example-note">培训样例</span>{caption}</figcaption></figure>')
            i += 1; continue
        numbered, bulleted = bool(re.match(r'\d+\. ', text)), text.startswith('- ')
        if numbered or bulleted:
            kind = 'ol' if numbered else 'ul'
            result.append('<'+kind+'>')
            while i < len(lines):
                item = lines[i].strip()
                same = bool(re.match(r'\d+\. ', item)) if numbered else item.startswith('- ')
                if not same: break
                content = re.sub(r'^\d+\. ', '', item) if numbered else item[2:]
                result.append('<li>'+inline(content)+'</li>'); i += 1
            result.append('</'+kind+'>'); continue
        paragraph = [text]; i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r'^(#|\||!\[|>|- |\d+\. )', lines[i].strip()):
            paragraph.append(lines[i].strip()); i += 1
        result.append('<p>'+inline(' '.join(paragraph))+'</p>')
    if chapter: result.append('</section>')
    return '\n'.join(result), toc


def shell(title, content):
    return '<!doctype html><html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="description" content="OECN 三角色完整操作手册，含实际页面示例与步骤"><title>'+html.escape(title)+'</title><style>'+CSS+'</style></head><body>'+content+'</body></html>'


def write_books():
    for index, (stem, role, subtitle, intro, key) in enumerate(BOOKS, 1):
        source = (ROOT/(stem+'.md')).read_text(encoding='utf-8')
        body, toc = render_md(source)
        title = source.splitlines()[0][2:]
        toc_links = ''.join(f'<a href="#{anchor}">{html.escape(label)}</a>' for anchor,label in toc)
        content = f'''<header class="top"><div class="brand">OECN<small>ORIENTAL MATERIALS · 操作手册</small></div><div class="top-actions"><a href="index.html">全部手册</a><a href="{stem}.pdf" download>下载 PDF</a><button class="print-button" onclick="window.print()">打印手册</button></div></header>
<div class="layout"><nav class="sidebar" aria-label="手册目录"><h2>{role} · 目录</h2>{toc_links}</nav><article class="book">
<div class="cover"><div class="eyebrow">OPERATIONS MANUAL / {key.upper()}</div><span class="role-number">0{index}</span><h1>{html.escape(title)}</h1><p class="subtitle">{subtitle}</p><p class="intro">{intro}</p><div class="principle">从当前阶段找到下一步。<br>先核对资料与版本，再完成本角色的操作。</div><p class="intro">适用于当前 OECN 工作台。中文操作说明，支持与中英文界面对照使用。页面截图均为虚构培训业务，不可用于真实交易。</p><div class="cover-meta"><span>编制日期 {DATE}</span><span>{len(toc)} 个操作章节</span><span>离线阅读 · 可打印</span></div></div>
<details class="mobile-toc"><summary>查看操作目录 · {len(toc)} 章</summary><div class="contents">{toc_links}</div></details>
<div class="print-toc"><h2>操作目录</h2><div class="contents">{toc_links}</div><p class="contents-note">PDF 目录可点击跳转。请结合角色、当前阶段与业务版本阅读。<br>界面或流程升级后，应重新核对手册；本版依据 {DATE} 当前实现。</p></div>
<div class="body">{body}<p class="end-note">OECN · {role}操作手册 · {DATE}<br>资料说明：依据当前页面、权限与业务服务编写。截图为隔离测试数据；本手册不包含有效密码、邀请凭证或个人 API Token。</p></div></article></div>
<script>const links=[...document.querySelectorAll('.sidebar a')];if('IntersectionObserver' in window){{const observer=new IntersectionObserver(entries=>{{for(const e of entries)if(e.isIntersecting){{for(const a of links)a.removeAttribute('aria-current');document.querySelector('.sidebar a[href="#'+e.target.id+'"]')?.setAttribute('aria-current','location');}}}},{{rootMargin:'-10% 0px -70% 0px'}});document.querySelectorAll('section.chapter').forEach(s=>observer.observe(s));}}</script>'''
        (ROOT/(stem+'.html')).write_text(shell(title, content), encoding='utf-8')


def write_index(records):
    cards = []
    for book, record in zip(BOOKS, records):
        stem, role, subtitle, intro, key = book
        cards.append(f'<article class="role-card"><div class="eyebrow">{key.upper()} / {record["chapters"]} CHAPTERS</div><h2>{role}</h2><p>{subtitle}</p><p>{intro}</p><div class="counts">PDF {record["pages"]} 页 · {record["screenshots"]} 张界面示例</div><a class="role-action" href="{stem}.html">打开{role}手册 ↗</a><div class="links"><a href="{stem}.pdf" download>下载 PDF</a><a href="{stem}.md" download>编辑源稿</a></div></article>')
    content = f'''<header class="top"><div class="brand">OECN<small>ORIENTAL MATERIALS · 操作手册</small></div><div class="eyebrow">{DATE}</div></header><main class="home"><div class="hero"><div class="eyebrow">从注册到合同确认</div><h1>选对角色，找到下一步。</h1><p class="lead">三份完整手册覆盖企业注册与认证、询价与报价、普通和定向订单、合同预览与修订、确认与执行核对，以及权限、文件、账号和常见问题。依据当前系统，配有虚构样例的真实界面截图。</p><a class="download-all" href="OECN-三角色操作手册-2026-10-09.zip" download>下载完整手册包 ↓</a></div><div class="role-grid">{''.join(cards)}</div><section class="facts"><h2>两条业务路线</h2><table><thead><tr><th>路线</th><th>完整交接</th><th>系统内结果</th></tr></thead><tbody><tr><td>普通询价订单</td><td>客户提交询价 → 销售发布报价 → 客户接受 → 销售提交合同 → 客户确认 → 销售执行核对</td><td>执行中；当前无物流、收款和普通履约完成按钮</td></tr><tr><td>定向订单</td><td>销售选客户企业 → 内部订单草稿 → 合同预览与提交 → 客户确认</td><td>已完成；结束合同确认流程，不代表交割完成</td></tr></tbody></table><p><strong>保存草稿不会发布给客户；最终合同提交会生成正式文件并发出站内确认任务。</strong>当前不自动把合同 PDF 发到外部邮箱，合同确认不是电子签署。</p></section><section class="facts"><h2>如何使用这套手册</h2><p>网页版本适合边操作边查，左侧目录可快速跳转；PDF 适合打印、培训与分发；Markdown 源稿用于之后维护。单份 HTML 已内嵌截图，无需联网加载图片。完整包同时包含 PDF、HTML、源稿及图片。</p><p>注册测试码 <code>111111</code> 只适用于配置为本地测试模式的环境，正式发件使用实际收到的验证码。系统地址以管理员提供的部署地址为准。</p><p class="end-note">编制日期 {DATE}。界面截图为隔离虚构数据；没有修改应用业务代码、真实客户订单或发送外部消息。PDF 目录可点击跳转。</p></section></main>'''
    (ROOT/'index.html').write_text(shell('OECN 三角色操作手册', content), encoding='utf-8')


def main():
    write_books()
    records = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='chrome', headless=True)
        page = browser.new_page(viewport={'width':1440,'height':1000})
        for stem, role, *_ in BOOKS:
            page.goto((ROOT/(stem+'.html')).as_uri(),wait_until='load')
            page.evaluate('document.fonts.ready')
            assert page.locator('img').evaluate_all('(images)=>images.every(i=>i.complete&&i.naturalWidth>0)'), stem
            pdf_path = ROOT/(stem+'.pdf')
            footer = f'<div style="font-family:Microsoft YaHei,Arial,sans-serif;font-size:8px;color:#62716a;width:100%;padding:0 16mm;display:flex;justify-content:space-between;"><span>OECN · {role}操作手册 · {DATE}</span><span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>'
            page.pdf(path=str(pdf_path), prefer_css_page_size=True,print_background=True,display_header_footer=True,header_template='<span></span>',footer_template=footer,outline=True,tagged=True)
            reader = PdfReader(pdf_path)
            texts = [q.extract_text() or '' for q in reader.pages]
            assert all(len(t.strip())>35 for t in texts), (stem,'blank page')
            def outline_count(nodes):
                return sum(outline_count(n) if isinstance(n,list) else 1 for n in nodes)
            bookmarks = outline_count(reader.outline)
            assert bookmarks >= 10, (stem,'missing bookmarks')
            combined = '\n'.join(texts)
            for phrase in ('合同','草稿','当前','版本'):
                assert phrase in combined, (stem, phrase)
            if role != '销售': assert '111111' in combined, stem
            assert re.search(r'电子\s*签署',combined), stem
            source = (ROOT/(stem+'.md')).read_text(encoding='utf-8')
            records.append({'file':stem,'pages':len(reader.pages),'chapters':len(re.findall(r'^## ',source,re.M)), 'screenshots':len(re.findall(r'^!\[',source,re.M)), 'characters':len(source),'pdf_bytes':pdf_path.stat().st_size, 'bookmarks':bookmarks})
            page.screenshot(path=str(ROOT/'build'/(stem+'-阅读预览.jpg')), type='jpeg', quality=90)
        browser.close()
    write_index(records)
    readme = '''# OECN 三角色操作手册\n\n编制日期：2026-10-09。适用于当前 Django 工作台。\n\n- 打开 `index.html` 选择企业用户、管理员或销售。\n- `.pdf` 为可打印版本，有目录链接和书签。\n- `.html` 为离线阅读版，截图已内嵌，可独立复制单份文件。\n- `.md` 为维护源稿；源稿截图位于 `assets/`。\n- `OECN-三角色操作手册-2026-10-09.zip` 为完整交付包。\n\n截图由隔离 LiveServerTestCase、虚构样例业务和临时文件目录生成，没有操作真实客户数据库或外发消息。示例账号与收款资料不可用于交易。\n\n手册按当前实现编写：注册后返回登录；普通订单合同确认后需执行核对；定向确认后完成；合同通过站内通知和下载交付；确认不是电子签署。\n\n维护：修改角色 Markdown 后运行 `.venv\\Scripts\\python.exe docs/manuals/build/export_manuals.py`。截图脚本仅在需要更新界面示例时通过隔离测试运行。正式功能变化后需重新核对文案。\n'''
    (ROOT/'README.md').write_text(readme,encoding='utf-8')
    (ROOT/'build'/'export-report.json').write_text(json.dumps({'date':DATE,'manuals':records},ensure_ascii=False,indent=2),encoding='utf-8')
    zip_path = ROOT/f'OECN-三角色操作手册-{DATE}.zip'
    with ZipFile(zip_path,'w',ZIP_DEFLATED) as archive:
        for path in sorted(ROOT.iterdir()):
            if path.suffix in ('.md','.pdf','.html'):
                archive.write(path,path.name)
        for path in sorted((ROOT/'assets').glob('*.jpg')):
            archive.write(path,'assets/'+path.name)
    with ZipFile(zip_path) as archive:
        assert archive.testzip() is None
        assert not any('build/' in n or n.endswith('.py') for n in archive.namelist())
    print(json.dumps({'manuals':records,'zip_bytes':zip_path.stat().st_size},ensure_ascii=False,indent=2))

if __name__ == '__main__':
    main()