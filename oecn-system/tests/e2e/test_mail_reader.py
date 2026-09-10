from pathlib import Path

from django.conf import settings
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import expect

from events.models import AuditEvent, TestMail
from tests.e2e import test_buyer_flow as buyer_flow
from tests.e2e.test_admin_pages import db_call


@override_settings(MIDDLEWARE=[m for m in settings.MIDDLEWARE if m != 'config.middleware.LocalTrialMiddleware'])
class MailReaderTests(LiveServerTestCase):
    host = '127.0.0.1'
    port = 0
    setUp = buyer_flow.BuyerJourneyTests.setUp
    tearDown = buyer_flow.BuyerJourneyTests.tearDown
    login = buyer_flow.BuyerJourneyTests.login
    route = buyer_flow.BuyerJourneyTests.route

    def seed_mail(self, subject, body, recipient='buyer@example.test'):
        event = AuditEvent.objects.create(actor=self.case.admin, action='mail.preview', target='account:1')
        return TestMail.objects.create(event=event, subject=subject, body=body, recipient=recipient)

    def test_read_search_copy_dialog_and_mobile(self):
        db_call(lambda: self.seed_mail('账号开通通知', '您好，\n\n您的试用账号已开通。\n请在当前本机试运行环境中核对账号信息。\n\nOECN 管理中心'))
        newest = db_call(lambda: self.seed_mail('试用邀请 · 请核对账号信息', '您好，\n\n请使用以下邀请链接设置密码并进入试用系统：\nhttp://127.0.0.1:8877/app/join/#test-only-token\n\n该链接仅用于本机测试，请勿转发。\n\nOECN 管理中心', 'invite@example.test'))
        page = self.login(self.case.admin.email)
        self.route(page, 'admin-mail', '.mail-workbench')
        reader = page.locator('.mail-reader')
        expect(reader.locator('h2')).to_have_text(newest.subject)
        expect(reader.locator('.mail-body')).to_have_text(newest.body)
        expect(reader.get_by_role('button', name='上一封', exact=True)).to_be_disabled()
        reader.get_by_role('button', name='下一封', exact=True).click()
        expect(reader.locator('h2')).to_have_text('账号开通通知')
        expect(reader.get_by_role('button', name='下一封', exact=True)).to_be_disabled()
        reader.get_by_role('button', name='上一封', exact=True).click()
        search = page.get_by_role('searchbox', name='搜索已加载邮件')
        for query in ['invite@example.test', 'test-only-token', '试用邀请']:
            search.fill(query)
            expect(page.locator('.mail-item')).to_have_count(1)
            expect(reader.locator('h2')).to_have_text(newest.subject)
        search.fill('没有这个内容')
        expect(page.locator('.mail-item')).to_have_count(0)
        expect(reader).to_contain_text('没有匹配的邮件')
        page.get_by_role('button', name='清除搜索', exact=True).click()
        expect(page.locator('.mail-item')).to_have_count(2)
        reader.get_by_role('button', name='原始正文', exact=True).click()
        expect(reader.locator('.mail-body')).to_have_class('mail-body is-original')
        self.assertEqual(reader.locator('.mail-body').text_content(), newest.body)
        reader.get_by_role('button', name='阅读视图', exact=True).click()
        page.context.grant_permissions(['clipboard-read', 'clipboard-write'])
        reader.get_by_role('button', name='复制正文', exact=True).click()
        expect(reader.locator('[role=status]')).to_have_text('正文已复制')
        self.assertEqual(page.evaluate('navigator.clipboard.readText()').replace('\r\n', '\n'), newest.body)
        page.evaluate("() => { navigator.clipboard.writeText = async () => { throw new Error('denied'); }; }")
        reader.get_by_role('button', name='复制正文', exact=True).click()
        expect(reader.locator('[role=status]')).to_contain_text('正文已选中')
        self.assertEqual(page.evaluate('getSelection().toString()'), newest.body)
        page.evaluate('getSelection().removeAllRanges()')
        reader.get_by_role('button', name='放大阅读', exact=True).click()
        dialog = page.get_by_role('dialog')
        expect(dialog).to_be_visible()
        expect(dialog.locator('.mail-body')).to_have_text(newest.body)
        page.keyboard.press('Escape')
        expect(dialog).to_be_hidden()
        expect(reader.get_by_role('button', name='放大阅读', exact=True)).to_be_focused()
        reader.get_by_role('button', name='阅读视图', exact=True).click()
        output = Path(__file__).resolve().parents[2] / 'test-results'
        output.mkdir(exist_ok=True)
        page.set_viewport_size({'width': 1920, 'height': 1000})
        page.screenshot(path=str(output / 'mail-reader-desktop.png'), full_page=True)
        reader.get_by_role('button', name='放大阅读', exact=True).click()
        page.screenshot(path=str(output / 'mail-reader-expanded.png'))
        page.keyboard.press('Escape')
        for width in [360, 390, 768, 900, 1024, 1440, 1920]:
            page.set_viewport_size({'width': width, 'height': 1000})
            self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth'), width)
        page.set_viewport_size({'width': 390, 'height': 900})
        reader.get_by_role('button', name='邮件列表', exact=False).click()
        expect(reader).to_be_hidden()
        expect(page.locator('.mail-sidebar')).to_be_visible()
        page.screenshot(path=str(output / 'mail-reader-mobile-list.png'), full_page=True)
        page.locator('.mail-item').first.click()
        expect(reader).to_be_visible()
        expect(page.locator('.mail-sidebar')).to_be_hidden()
        page.screenshot(path=str(output / 'mail-reader-mobile-detail.png'), full_page=True)
        reader.get_by_role('button', name='放大阅读', exact=True).click()
        self.assertFalse(dialog.evaluate('(el) => el.scrollWidth > el.clientWidth'))
        dialog.get_by_role('button', name='关闭', exact=False).click()
        expect(dialog).to_be_hidden()
        self.assertNotIn('test-only-token', page.evaluate('JSON.stringify({...localStorage, ...sessionStorage})'))

    def test_empty_escaped_long_body_pagination_and_audit(self):
        page = self.login(self.case.admin.email)
        self.route(page, 'admin-mail', '.mail-workbench')
        expect(page.locator('.mail-sidebar')).to_contain_text('暂无测试邮件')
        self.assertFalse(page.locator('[data-mail-more]').is_visible())

        def seed():
            self.seed_mail('历史检索目标', 'older-only-body')
            for index in range(99):
                self.seed_mail(f'测试通知 {index}', '')
            return self.seed_mail('<img src=x onerror=alert(1)>' + '超长主题仅展示摘要' * 10, '<script>window.badMail=true</script>\n' + 'long-link-' * 700)

        newest = db_call(seed)
        self.route(page, 'admin-mail', '.mail-workbench')
        expect(page.locator('.mail-item')).to_have_count(100)
        expect(page.locator('.mail-reader h2')).to_have_text(newest.subject)
        expect(page.locator('.mail-reader img, .mail-reader script')).to_have_count(0)
        # A long subject stays on one line; list scrolling does not move the reader or page.
        subject = page.locator('.mail-item strong').first
        self.assertTrue(subject.evaluate('(el) => el.scrollWidth > el.clientWidth'))
        self.assertLess(subject.bounding_box()['height'], 22)
        self.assertRegex(page.locator('.mail-item time').first.inner_text(), r'^\d{4}/\d{2}/\d{2}$')
        mail_list = page.locator('.mail-list')
        self.assertTrue(mail_list.evaluate('(el) => el.scrollHeight > el.clientHeight'))
        initial_y = page.evaluate('scrollY')
        reader_y = page.locator('.mail-reader').bounding_box()['y']
        mail_list.hover()
        page.mouse.wheel(0, 500)
        page.wait_for_function('document.querySelector(".mail-list").scrollTop > 0')
        self.assertEqual(page.evaluate('scrollY'), initial_y)
        self.assertEqual(page.locator('.mail-reader').bounding_box()['y'], reader_y)
        row = page.locator('.mail-item').nth(10)
        row.scroll_into_view_if_needed()
        previous_scroll = mail_list.evaluate('(el) => el.scrollTop')
        row.click()
        self.assertAlmostEqual(mail_list.evaluate('(el) => el.scrollTop'), previous_scroll, delta=1)
        page.locator('.mail-item').first.click()
        output = Path(__file__).resolve().parents[2] / 'test-results'
        output.mkdir(exist_ok=True)
        page.screenshot(path=str(output / 'mail-list-scroll-desktop.png'), full_page=True)
        page.locator('[data-mail-expand]').click()
        expect(page.locator('.mail-dialog img, .mail-dialog script')).to_have_count(0)
        page.keyboard.press('Escape')
        for width in [360, 768, 1024, 1920]:
            page.set_viewport_size({'width': width, 'height': 1000})
            if width <= 900:
                if page.locator('.mail-sidebar').is_hidden():
                    page.locator('[data-mail-back]').click()
                page.locator('.mail-item').first.click()
            self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth'), width)
            if width <= 900:
                page.locator('[data-mail-back]').click()
        search = page.get_by_role('searchbox')
        search.fill('older-only-body')
        expect(page.locator('.mail-item')).to_have_count(0)
        expect(page.locator('.mail-load-note')).to_have_text('搜索范围：已加载邮件')
        # A failed fetch must leave the current search and loaded data usable for retry.
        page.route('**/app/api/test-mail/?before=*', lambda route: route.abort())
        page.locator('[data-mail-more]').click()
        expect(page.locator('#global-message.error')).to_be_visible()
        expect(search).to_have_value('older-only-body')
        page.unroute('**/app/api/test-mail/?before=*')
        page.locator('[data-mail-more]').click()
        expect(page.locator('.mail-item')).to_have_count(1)
        expect(page.locator('.mail-reader h2')).to_have_text('历史检索目标')
        expect(page.locator('[data-mail-more]')).to_be_hidden()
        page.get_by_role('button', name='清除搜索', exact=True).click()
        expect(page.locator('.mail-item')).to_have_count(101)
        page.locator('.mail-item').nth(1).click()
        expect(page.locator('.mail-no-body')).to_have_text('这封邮件没有正文。')
        self.route(page, 'admin-audit', 'table')
        expect(page.locator('h1')).to_have_text('操作审计')
        expect(page.locator('[data-before]')).to_be_visible()
        page.locator('[data-before]').click()
        expect(page.locator('[data-latest]')).to_be_visible()
        page.locator('[data-latest]').click()
        expect(page.locator('[data-before]')).to_be_visible()
