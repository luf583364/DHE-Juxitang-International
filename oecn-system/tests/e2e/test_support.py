from pathlib import Path
import json
from tempfile import TemporaryDirectory
from unittest.mock import patch
from django.core.cache import cache
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import sync_playwright, expect
from trading.support_views import SupportError


class SupportBrowserTests(LiveServerTestCase):
    host = '127.0.0.1'
    port = 8877

    def test_side_entry_draft_and_real_same_origin_message_flow(self):
        cache.clear()
        output = Path(__file__).resolve().parents[2] / 'var' / 'screenshots'
        output.mkdir(parents=True, exist_ok=True)
        errors = []
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel='chrome', headless=True)
            page = browser.new_page(viewport={'width': 1440, 'height': 1000})
            page.on('pageerror', lambda error: errors.append(str(error)))
            with patch('trading.support_views.configuration', side_effect=SupportError('support_not_configured', 503)):
                page.goto(self.live_server_url + '/')
                page.locator('#language-toggle').click()
                page.locator('#products').scroll_into_view_if_needed()
                launcher = page.locator('#support-launcher')
                expect(launcher).to_have_css('width', '52px')
                expect(launcher.locator('span')).to_have_css('opacity', '0')
                page.screenshot(path=str(output / 'support-icon.png'))
                launcher.hover()
                expect(launcher).to_have_css('width', launcher.evaluate("el => el.style.getPropertyValue('--support-expanded-width')"))
                self.assertLess(launcher.bounding_box()['width'], 140)
                expect(launcher.locator('span')).to_have_css('opacity', '1')
                page.screenshot(path=str(output / 'support-hover.png'))
                page.mouse.move(50, 100)
                expect(launcher).to_have_css('width', '52px')
                page.locator('#support-launcher').click()
                expect(page.locator('#support-panel')).to_be_visible()
                expect(page.locator('#support-status')).to_contain_text('暂未接通')
                page.locator('[data-support-topic=materials]').click()
                expect(page.locator('#support-input')).to_have_value('你好，我想咨询产品选型。')
                page.locator('[data-support-topic=order]').click()
                expect(page.locator('#support-input')).to_have_value('你好，我想咨询订单进度。')
                page.locator('[data-support-topic=purchase]').click()
                expect(page.locator('#support-input')).to_have_value('你好，我想了解采购报价与交期。')
                expect(page.locator('#support-input')).to_be_focused()
                expect(page.locator('.support-message')).to_have_count(0)
                page.locator('#support-input').fill('请问 PPH Y40 的交期是多久？')
                expect(page.locator('#support-send')).to_be_disabled()
                page.screenshot(path=str(output / 'support-desktop.png'))
                page.keyboard.press('Escape')
                expect(page.locator('#support-panel')).to_be_hidden()
                page.locator('#support-launcher').click()
                expect(page.locator('#support-input')).to_have_value('请问 PPH Y40 的交期是多久？')
                page.set_viewport_size({'width': 390, 'height': 844})
                expect(launcher).to_have_css('width', '52px')
                page.screenshot(path=str(output / 'support-mobile.png'))
                box = page.locator('#support-panel').bounding_box()
                self.assertGreaterEqual(box['x'], 0)
                self.assertLessEqual(box['x'] + box['width'], 390)
            values = []
            greeting_dir = self.enterContext(TemporaryDirectory())
            self.enterContext(override_settings(VAR_DIR=Path(greeting_dir)))
            (Path(greeting_dir) / 'chatwoot-greetings.json').write_text(json.dumps([{
                'source': '<b>客服回复</b>：请提供采购数量。',
                'zh': '<b>客服回复</b>：请提供采购数量。',
                'en': 'Hello! Please share the quantity you need.',
            }]), encoding='utf-8')

            def remote(config, method, suffix, data=None):
                if suffix == 'contacts':
                    return {'source_id': 'test-only-contact'}
                if suffix.endswith('/conversations'):
                    return {'id': 1}
                if method == 'POST':
                    message = {'id': 1, 'content': data['content'], 'message_type': 0}
                    values.extend([message, {'id': 2, 'content': '<b>客服回复</b>：请提供采购数量。', 'message_type': 3}])
                    return message
                return values

            with patch('trading.support_views.configuration', return_value=('http://test.invalid', 'test', '')), patch('trading.support_views.chatwoot', side_effect=remote):
                page.locator('#support-retry').click()
                expect(page.locator('#support-send')).to_be_enabled()
                page.locator('#support-send').click()
                expect(page.locator('.support-message.visitor')).to_contain_text('PPH Y40')
                expect(page.locator('#support-input')).to_have_value('')
                expect(page.locator('.support-welcome')).to_be_hidden()
                expect(page.locator('#support-send svg')).to_be_visible()
                expect(page.locator('.support-message.agent')).to_contain_text('<b>客服回复</b>', timeout=10000)
                self.assertEqual(page.locator('.support-message.agent b').count(), 0)
                page.set_viewport_size({'width': 1440, 'height': 1000})
                page.screenshot(path=str(output / 'support-simulated-conversation.png'))
                page.locator('#language-toggle').click()
                expect(page.locator('#support-title')).to_have_text('Customer service')
                expect(page.locator('.support-message.agent')).to_have_text('Hello! Please share the quantity you need.')
                expect(page.locator('.support-message.visitor')).to_contain_text('PPH Y40')
                page.locator('#language-toggle').click()
                expect(page.locator('.support-message.agent')).to_contain_text('客服回复')
                page.emulate_media(reduced_motion='reduce')
                expect(page.locator('#support-panel')).to_have_css('animation-name', 'none')
            browser.close()
        self.assertEqual(errors, [])

    def test_drag_persistence_boundaries_and_touch(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel='chrome', headless=True)
            page = browser.new_page(viewport={'width': 1440, 'height': 1000})
            page.goto(self.live_server_url + '/')
            launcher = page.locator('#support-launcher')
            icon = launcher.locator('svg').bounding_box()
            page.mouse.move(icon['x'] + icon['width'] / 2, icon['y'] + icon['height'] / 2)
            page.mouse.down()
            page.mouse.move(120, 180, steps=12)
            page.mouse.up()
            expect(page.locator('#support-panel')).to_be_hidden()
            self.assertIn('is-left', launcher.get_attribute('class'))
            page.mouse.move(500, 400)
            expect(launcher).to_have_css('width', '52px')
            expect(launcher).to_have_css('left', '12px')
            before = launcher.bounding_box()
            self.assertAlmostEqual(before['x'], 12, delta=1)
            page.reload()
            after = launcher.bounding_box()
            self.assertAlmostEqual(before['x'], after['x'], delta=2)
            self.assertAlmostEqual(before['y'], after['y'], delta=2)
            launcher.click()
            expect(page.locator('#support-panel')).to_be_visible()
            page.set_viewport_size({'width': 390, 'height': 700})
            for selector in ['#support-launcher', '#support-panel']:
                box = page.locator(selector).bounding_box()
                self.assertGreaterEqual(box['x'], 0)
                self.assertGreaterEqual(box['y'], 0)
                self.assertLessEqual(box['x'] + box['width'], 390)
                self.assertLessEqual(box['y'] + box['height'], 700)
            page.keyboard.press('Escape')
            launcher.focus()
            launcher.press('ArrowDown')
            expect(page.locator('#support-panel')).to_be_hidden()
            page.close()

            context = browser.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
            mobile = context.new_page()
            mobile.goto(self.live_server_url + '/')
            icon = mobile.locator('#support-launcher svg').bounding_box()
            cdp = context.new_cdp_session(mobile)
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': icon['x'] + 11, 'y': icon['y'] + 11}]})
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': 70, 'y': 160}]})
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
            expect(mobile.locator('#support-panel')).to_be_hidden()
            self.assertLess(mobile.locator('#support-launcher').bounding_box()['y'], 200)
            mobile.locator('#support-launcher').tap()
            expect(mobile.locator('#support-panel')).to_be_visible()
            self.assertAlmostEqual(mobile.locator('#support-launcher').bounding_box()['x'], 12, delta=1)
            self.assertEqual(mobile.locator('.support-welcome-mark').count(), 0)
            context.close()
            browser.close()
