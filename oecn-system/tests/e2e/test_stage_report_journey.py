"""Reproducible September stage-report journey; browser actions use an isolated DB.

Run with OECN_TEST_DB pointing at a fresh temporary file. This live server binds
an OS-assigned port and never touches the normal service on port 8877.
"""
import json
import hashlib
import secrets
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from django.core.management import call_command
from django.conf import settings
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import sync_playwright, expect

from tests.factories import account_case


OUTPUT = Path(__file__).resolve().parents[2] / 'stage-report-2026-09-09'


@override_settings(MIDDLEWARE=[m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware'])
class StageReportJourneyTests(LiveServerTestCase):
    host = '127.0.0.1'
    port = 0

    def setUp(self):
        self.media = TemporaryDirectory(prefix='oecn-report-media-')
        self.setting = override_settings(MEDIA_ROOT=self.media.name)
        self.setting.enable()
        self.case = account_case()
        self.password = secrets.token_urlsafe(24)
        for user, address in [(self.case.customer, 'buyer@hailan.example.test'),
                              (self.case.sales, 'sales@oecn.example.test'),
                              (self.case.admin, 'admin@oecn.example.test'),
                              (self.case.colleague, 'colleague@hailan.example.test')]:
            user.email = address
            user.language = 'zh-hans'
            user.set_password(self.password)
            user.save()
        self.case.company.name = '海岚新材采购有限公司'
        self.case.company.save()
        call_command('seed_products', verbosity=0)
        (OUTPUT / 'screenshots').mkdir(parents=True, exist_ok=True)
        (OUTPUT / 'evidence').mkdir(parents=True, exist_ok=True)
        self.manifest = {'date': '2026-09-09', 'purpose': '阶段汇报；所有业务数据均为虚构演示数据',
                         'server': self.live_server_url, 'viewport': '1920x1080',
                         'email_transport': '仅本机测试发件箱，无 SMTP，无外发',
                         'contract_generation': '验收脚本单独生成演示 PDF，系统负责上传、版本、确认与执行核对',
                         'steps': [], 'screenshots': [], 'status': 'running'}
        self.pw = sync_playwright().start()
        self.browser = self.pw.chromium.launch(channel='chrome', headless=True)
        self.errors = []
        self.pages = []
        self.demo_pdf = self.create_demo_pdf()
        self.write_manifest()

    def tearDown(self):
        if self.manifest['status'] == 'running':
            self.manifest['status'] = 'INCOMPLETE'
        self.manifest['browser_errors'] = self.errors
        self.write_manifest()
        self.browser.close()
        self.pw.stop()
        self.setting.disable()
        self.media.cleanup()
        self.assertEqual(self.errors, [])

    def create_demo_pdf(self):
        pdf = OUTPUT / 'evidence' / 'DEMO-HAILAN-PPHY40-CONTRACT.pdf'
        page = self.browser.new_page()
        page.set_content('''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><style>
        body{font-family:"Microsoft YaHei",Arial,sans-serif;color:#193241;padding:45px;font-size:14px;line-height:1.8}
        .demo{color:#ac5235;background:#fbefe7;padding:12px 18px;font-weight:bold;border-left:4px solid #ac5235}
        h1{font-size:30px;margin:30px 0 4px}small{color:#72838e}table{border-collapse:collapse;width:100%;margin:30px 0}
        td{padding:12px;border-bottom:1px solid #dae2e6}td:first-child{color:#72838e;width:28%}h2{font-size:18px}
        </style><body><div class="demo">演示合同样本 · 仅用于系统验收 · 非真实交易 · 不构成签署文件</div>
        <h1>聚丙烯采购合同</h1><small>DEMO-HAILAN-20260909-001 / 2026 年 9 月 9 日</small>
        <table><tr><td>采购方（虚构）</td><td>海岚新材采购有限公司<br>Hailan Materials Procurement Ltd</td></tr>
        <tr><td>供应方（演示）</td><td>OECN 演示供应方</td></tr><tr><td>产品型号</td><td>PPH Y40 · 聚丙烯</td></tr>
        <tr><td>采购数量</td><td>25,000.000 kg（25 吨）</td></tr><tr><td>含税单价</td><td>CNY 8.2000 / kg</td></tr>
        <tr><td>合同总额</td><td><strong>CNY 205,000.00</strong></td></tr><tr><td>交付</td><td>2026-10-15 前；国内公路运输至苏州演示仓库</td></tr>
        <tr><td>付款约定</td><td>30% 预付款，发货前付清余款（仅业务演示）</td></tr><tr><td>费用说明</td><td>税费与国内运费已计入单价，无额外费用</td></tr></table>
        <h2>系统验收说明</h2><p>本 PDF 由独立验收脚本生成，然后通过管理端上传成为合同 v1；不代表系统具备内建合同自动生成能力。
        客户对指定版本的确认仅作为系统操作记录，后续由管理端核对并标记执行中。</p>
        <p>证明资料、公司地址及本合同均为虚构测试内容；没有电子签章、真实付款或实际发货。</p></body></html>''')
        page.pdf(path=str(pdf), format='A4', print_background=True)
        page.close()
        return str(pdf)

    def write_manifest(self):
        (OUTPUT / 'evidence' / 'journey-manifest.json').write_text(
            json.dumps(self.manifest, ensure_ascii=False, indent=2), encoding='utf-8')

    def record(self, step, role, result, **data):
        self.manifest['steps'].append({'step': step, 'role': role, 'result': result,
                                       'verified_at': datetime.now(timezone.utc).isoformat(), **data})
        self.write_manifest()

    def screenshot(self, page, filename, role, description, selector=None):
        if selector:
            page.locator(selector).first.evaluate('(el) => el.scrollIntoView({block:"center",behavior:"instant"})')
        else:
            page.evaluate('window.scrollTo(0,0)')
        page.wait_for_timeout(250)
        page.screenshot(path=str(OUTPUT / 'screenshots' / filename), animations='disabled')
        self.manifest['screenshots'].append({'file': 'screenshots/' + filename, 'role': role,
                                            'page': page.url.replace(self.live_server_url, ''),
                                            'description': description, 'viewport': '1920x1080'})
        self.write_manifest()

    def new_page(self):
        context = self.browser.new_context(viewport={'width': 1920, 'height': 1080},
                                           locale='zh-CN', timezone_id='Asia/Shanghai')
        context.add_init_script('localStorage.setItem("oecn-language", "zh")')
        page = context.new_page()
        page.on('pageerror', lambda error: self.errors.append(str(error)))
        page.on('dialog', lambda dialog: dialog.accept())
        self.pages.append(page)
        return page

    def sign_in(self, page, email):
        page.locator('[name=email]').fill(email)
        page.locator('[name=password]').fill(self.password)
        page.locator('button[type=submit]').click()
        page.wait_for_url(lambda url: urlsplit(url).path == '/app/')
        expect(page.locator('#content h1')).to_be_visible()

    def login(self, email):
        page = self.new_page()
        page.goto(self.live_server_url + '/app/login/')
        self.sign_in(page, email)
        return page

    def route(self, page, route, selector='h1'):
        target = self.live_server_url + '/app/#' + route
        if page.url == target:
            page.reload()
        else:
            page.goto(target)
        page.locator('#content').locator(selector).first.wait_for()
        page.wait_for_function('document.querySelector("#content").getAttribute("aria-busy") !== "true"')

    def saved(self, page, text):
        expect(page.locator('#global-message')).to_have_text(text)

    def test_website_customer_sales_admin_contract_journey(self):
        buyer = self.new_page()
        buyer.goto(self.live_server_url + '/')
        expect(buyer.locator('.grade-row[data-code="PPH Y40"]')).to_be_attached()
        self.screenshot(buyer, '01-public-home.png', '访客', '真实官网，公开浏览材料目录，询价进入登录后的业务工作台')
        grade = buyer.locator('.grade-row[data-code="PPH Y40"] .grade-quote')
        self.screenshot(buyer, '02-public-product-entry.png', '访客', '选择 PPH Y40，点击获取报价', '.grade-row[data-code="PPH Y40"]')
        grade.click()
        buyer.wait_for_url('**/app/login/**')
        self.screenshot(buyer, '03-login-required.png', '访客', '未登录询价进入账号登录；查询参数保留产品与询价目标')
        self.record('官网选择牌号后要求登录', '访客', 'PASS', path=buyer.url.replace(self.live_server_url, ''))
        self.sign_in(buyer, self.case.customer.email)
        expect(buyer.locator('#inquiry-form')).to_be_visible()
        expect(buyer.locator('#organization-name')).to_have_text(self.case.company.name)
        product_id = buyer.locator('#inquiry-form [name=product_id]').input_value()
        selected = buyer.request.get(self.live_server_url + '/app/api/products/').json()['products']
        self.assertEqual(next(p['model'] for p in selected if str(p['id']) == product_id), 'PPH Y40')
        buyer.locator('#inquiry-form [name=currency]').select_option('CNY')
        values = {'quantity': '25000.000', 'requirements': '阶段汇报演示采购：PPH Y40 聚丙烯，用于无纺布生产试单；25 kg/袋，批次检验资料随货提供。',
                  'trade_terms': '国内含税到仓', 'transport_mode': '公路运输', 'destination': '江苏省苏州市海岚演示仓库',
                  'delivery_date': '2026-10-15', 'payment_terms': '30% 预付款，发货前付清余款（演示）'}
        for name, value in values.items():
            buyer.locator(f'#inquiry-form [name={name}]').fill(value)
        self.screenshot(buyer, '04-buyer-inquiry-form.png', '客户', '牌号自动带入，填写 25,000 kg 与交付、付款需求')
        buyer.locator('#inquiry-form button[type=submit]').click()
        buyer.locator('#submit-inquiry').wait_for()
        inquiry_id = int(buyer.url.split('#inquiry-')[1])
        buyer.locator('#submit-inquiry').click()
        self.saved(buyer, '询价已提交给销售。')
        self.screenshot(buyer, '05-buyer-inquiry-submitted.png', '客户', '询价提交成功，形成 RFQ 单号和可跟踪状态')
        self.record('登录后提交真实询价单', '客户', 'PASS', inquiry_id=inquiry_id, product='PPH Y40', quantity_kg='25000.000')

        sales = self.login(self.case.sales.email)
        admin = self.login(self.case.admin.email)
        self.route(sales, 'inquiries')
        expect(sales.locator(f'a[href="#inquiry-{inquiry_id}"]').first).to_be_visible()
        self.screenshot(sales, '06-sales-inquiry-list.png', '销售', '销售工作台收到客户询价，可从列表进入处理')
        received = admin.request.get(self.live_server_url + '/app/api/test-mail/').json()['items']
        inquiry_mails = [mail for mail in received if mail['subject'] == 'inquiry.submitted']
        self.assertTrue(any(mail['recipient'] == self.case.sales.email for mail in inquiry_mails))
        self.route(admin, 'admin-mail')
        self.screenshot(admin, '07-test-outbox.png', '管理员', '询价事件自动进入测试发件箱；邮件作为通知，处理在系统内完成')
        self.record('后台收到询价与事件邮件通知', '销售/管理员', 'PASS', smtp=False,
                    mail_count=len(inquiry_mails))

        self.route(buyer, 'company', '#company-form')
        company_values = {'full_registered_name': '海岚新材采购有限公司 / Hailan Materials Procurement Ltd',
                          'country': '中国', 'registration_number': 'DEMO-HAILAN-20260909',
                          'registered_address': '江苏省苏州市演示产业园 88 号（虚构地址）',
                          'head_office_address': '江苏省苏州市演示产业园 88 号（虚构地址）', 'phone': '+86 000 0000 0000',
                          'immediate_parent': '无', 'ultimate_parent': '无', 'ownership_status': '民营企业（演示）'}
        for key, value in company_values.items():
            buyer.locator(f'#company-form [name={key}]').fill(value)
        for kind in ['license', 'registration']:
            buyer.locator(f'.document-picker[data-kind={kind}] input[type=file]').set_input_files(self.demo_pdf)
        expect(buyer.locator('.readiness-heading strong')).to_have_text('100%')
        self.screenshot(buyer, '08-company-live-checklist.png', '客户', '必填资料与所选证明文件实时计入100%，尚未保存文件有提示')
        buyer.locator('button[form=company-form]').click()
        self.saved(buyer, '企业资料已保存。')
        buyer.locator('#submit-company button').click()
        self.saved(buyer, '当前企业版本已提交审核。')
        self.record('企业资料实时检查、保存及提交审核', '客户', 'PASS', completeness=100, proof_documents='2 份演示 PDF；非真实工商材料')
        self.route(admin, f'company-{self.case.company.pk}', '.review-company')
        admin.locator('.review-company [name=approve]').select_option('true')
        admin.locator('.review-company [name=reason]').fill('阶段汇报演示：已核对本次提交版本及两份测试证明文件。')
        self.screenshot(admin, '09-admin-company-review.png', '管理员', '审核企业本次已提交版本，记录审核结论及意见', '.review-company')
        admin.locator('.review-company button[type=submit]').click()
        self.saved(admin, '审核结论已记录。')
        reviewed = admin.request.get(self.live_server_url + f'/app/api/companies/{self.case.company.pk}/').json()
        self.assertEqual(reviewed['verification_status'], 'approved')
        self.record('管理员审核企业', '管理员', 'PASS', company_id=self.case.company.pk, status='approved')

        self.route(sales, f'inquiry-{inquiry_id}', '#quote-form')
        sales.locator('#quote-form [name=delivery_time_preset]').select_option('custom')
        sales.locator('#quote-form [name=expires_in_days]').select_option('7')
        quote_values = {'unit_price': '8.2000',
                        'delivery_time': '2026-10-15 前送达', 'fees_note': '税费及国内运输费均已计入单价，无额外费用。'}
        sales.locator('#quote-form [name=currency]').select_option('CNY')
        for name, value in quote_values.items():
            sales.locator(f'#quote-form [name={name}]').fill(value)
        sales.locator('#quote-form [name=tax_status]').select_option('included')
        sales.locator('#quote-form [name=fees_final]').check()
        self.screenshot(sales, '10-sales-quotation-draft.png', '销售', '形成完整商业报价，25,000 kg × CNY 8.20，费用已明确', '#quote-form')
        sales.locator('#quote-form button[type=submit]').click()
        sales.locator('.publish-quote').wait_for()
        sales.locator('.publish-quote').click()
        self.saved(sales, '报价已发布给客户。')
        self.record('销售保存并发布报价 v1', '销售', 'PASS', currency='CNY', unit_price='8.2000', total='205000.00')
        self.route(buyer, f'inquiry-{inquiry_id}', '.accept-quote')
        self.screenshot(buyer, '11-buyer-quotation.png', '客户', '客户看到正式有效报价 v1，并可接受报价创建订单', '.accept-quote')
        buyer.locator('.accept-quote').click()
        buyer.wait_for_url('**/#order-*')
        order_id = int(buyer.url.split('#order-')[1])
        expect(buyer.locator('#content h1')).to_have_text(f'ORD-{order_id}')
        order = buyer.request.get(self.live_server_url + f'/app/api/orders/{order_id}/').json()
        self.assertEqual(order['status'], 'pending_contract')
        self.assertEqual(order['snapshot']['quote']['total_minor'], 20500000)
        self.assertEqual(order['snapshot']['quote']['quantity_milli'], 25000000)
        self.screenshot(buyer, '12-buyer-order-created.png', '客户', '接受报价后生成订单，成交报价快照与服务器计算总额保留')
        self.record('客户接受有效报价生成订单', '客户', 'PASS', order_id=order_id, total_minor=20500000, status='pending_contract')

        self.route(admin, f'order-{order_id}', '#upload-contract')
        admin.locator('#upload-contract [name=file]').set_input_files(self.demo_pdf)
        admin.locator('#upload-contract [name=reason]').fill('阶段汇报：上传独立生成的演示合同 PDF，内容与本次成交报价一致。')
        self.screenshot(admin, '13-admin-contract-upload.png', '管理员', '上传独立生成的演示 PDF，系统将创建合同与商业条款版本', '#upload-contract')
        admin.locator('#upload-contract button[type=submit]').click()
        self.saved(admin, '新合同版本已上传，需客户重新确认。')
        self.route(buyer, f'order-{order_id}', '#confirm-contract')
        contract = buyer.request.get(self.live_server_url + f'/app/api/orders/{order_id}/').json()['contracts'][0]
        response = buyer.request.get(self.live_server_url + f'/app/api/documents/{contract["document_id"]}/download/')
        self.assertEqual(response.status, 200)
        self.assertTrue(response.body().startswith(b'%PDF-'))
        buyer.locator('#confirm-contract [name=acknowledge]').check()
        self.screenshot(buyer, '14-buyer-contract-confirmation.png', '客户', '受权限保护的合同文件可下载，客户仅确认指定合同 v1', '#confirm-contract')
        buyer.locator('#confirm-contract button').click()
        self.saved(buyer, '已确认此合同版本，待销售或管理员核对后执行。')
        self.record('演示合同上传、客户下载与指定版本确认', '管理员/客户', 'PASS', contract_version=1,
                    contract_id=contract['id'], system_generates_pdf=False, electronic_signature=False)
        self.route(admin, 'orders')
        pending_row = admin.locator(f'tr:has(a[href="#order-{order_id}"])')
        expect(pending_row.locator('.badge')).to_have_text('待执行核对')
        expect(pending_row).to_contain_text('销售或管理员核对')
        self.route(admin, f'order-{order_id}', '#execute-order')
        expect(admin.locator('#execute-order').locator('..').locator('h2')).to_have_text('执行前核对')
        admin.locator('#execute-order [name=acknowledge]').check()
        self.screenshot(admin, '15-admin-execution-review.png', '管理员', '管理员在执行前核对合同版本与商业条款', '#execute-order')
        admin.locator('#execute-order button').click()
        self.saved(admin, '订单已标记为执行中。')
        self.route(admin, 'orders')
        self.screenshot(admin, '16-admin-order-executing.png', '管理员', '核对后订单进入执行中，管理端订单中心显示最终金额和状态')
        self.route(buyer, f'order-{order_id}')
        final = buyer.request.get(self.live_server_url + f'/app/api/orders/{order_id}/').json()
        self.assertEqual(final['status'], 'executing')
        self.assertEqual(final['snapshot'], order['snapshot'])
        self.assertIsNotNone(final['contracts'][0]['confirmation'])
        self.screenshot(buyer, '17-buyer-order-executing.png', '客户', '客户刷新后看到同一订单进入执行中，证明保存后的跨端数据联动')
        self.record('管理员核对执行并同步客户端', '管理员/客户', 'PASS', status='executing', original_snapshot_unchanged=True)
        self.route(admin, 'admin-audit')
        self.screenshot(admin, '18-admin-audit-trail.png', '管理员', '询价、报价、企业审核、合同确认和执行的操作记录')
        self.route(admin, 'admin-mail')
        self.screenshot(admin, '19-test-mail-lifecycle.png', '管理员', '完整闭环各阶段通知进入本机测试发件箱')
        self.route(buyer, 'overview')
        self.screenshot(buyer, '20-buyer-overview.png', '客户', '采购工作概览展示当前企业、询价与订单进展')
        self.route(admin, 'overview')
        self.screenshot(admin, '21-admin-overview.png', '管理员', '管理工作概览汇总询价、订单和审核待办')
        self.manifest['final_order'] = final
        self.manifest['contract_pdf'] = {'file': 'evidence/DEMO-HAILAN-PPHY40-CONTRACT.pdf',
                                        'sha256': hashlib.sha256(Path(self.demo_pdf).read_bytes()).hexdigest()}
        self.manifest['events'] = admin.request.get(self.live_server_url + '/app/api/audit/').json()['items']
        self.manifest['mail_events'] = admin.request.get(self.live_server_url + '/app/api/test-mail/').json()['items']
        self.manifest['status'] = 'PASS'
        self.write_manifest()
        lines = ['# 阶段汇报业务闭环验收', '', '日期：2026-09-09；结果：PASS。',
                 '', '独立临时数据库、随机本机端口、真实 Chrome UI 和 HTTP 请求。未修改 8877 运行数据，未发送真实邮件。',
                 '', '演示企业：海岚新材采购有限公司 / Hailan Materials Procurement Ltd。',
                 f'企业 ID {self.case.company.pk}；RFQ-{inquiry_id}；ORD-{order_id}；合同 v1。',
                 'PPH Y40 × 25,000.000 kg；单价 CNY 8.2000/kg；总额 CNY 205,000.00；最终状态 executing。',
                 '', '## 业务步骤', '']
        lines.extend(f'- {step["step"]}（{step["role"]}）：{step["result"]}' for step in self.manifest['steps'])
        lines.extend(['', '## 实际能力边界', '',
                      '- 网站询价先登录，系统保存询价并向负责销售生成本地事件通知；没有以 SMTP 邮件回复驱动报价的流程。',
                      '- 管理员可完成订单执行前核对；当前没有独立的订单审批模块。',
                      '- 演示合同 PDF 由验收脚本独立生成后上传。系统负责合同版本、下载权限、客户指定版本确认及管理端执行核对。',
                      '- 客户确认属于系统操作记录，不是电子签署；没有真实支付或物流。',
                      '- 客户与管理端共享保存后的数据，另一端刷新后可见；没有跨端自动推送未保存输入。',
                      '', '详尽证据见 journey-manifest.json；网页截图见 ../screenshots/。'])
        (OUTPUT / 'evidence' / 'journey-results.md').write_text('\n'.join(lines), encoding='utf-8')
