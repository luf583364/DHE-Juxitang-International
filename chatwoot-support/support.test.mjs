import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { runInNewContext } from 'node:vm';
import { createSupportServer } from './server.mjs';

test('HTTP exposes public config and assets, excludes private files and writes', async () => {
  const server = createSupportServer({
    enabled: true, baseUrl: 'https://chat.example.com', websiteToken: 'public-test-token',
    apiAccessToken: 'must-not-leak',
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const base = `http://127.0.0.1:${server.address().port}`;
  try {
    const response = await fetch(`${base}/api/chatwoot/config`);
    assert.deepEqual(await response.json(), {
      enabled: true, baseUrl: 'https://chat.example.com', websiteToken: 'public-test-token',
    });
    for (const path of ['/', '/support.js', '/style.css']) {
      assert.equal((await fetch(base + path)).status, 200);
    }
    for (const path of ['/config.json', '/server.mjs', '/README.md', '/__proto__', '/..%2fconfig.json']) {
      assert.equal((await fetch(base + path)).status, 404);
    }
    assert.equal((await fetch(`${base}/api/chatwoot/config`, { method: 'POST' })).status, 405);
    assert.equal(await (await fetch(base, { method: 'HEAD' })).text(), '');
  } finally {
    await new Promise(resolve => server.close(resolve));
  }
});

const source = await readFile(new URL('./public/support.js', import.meta.url), 'utf8');
async function widget({ enabled = true, fail = false, protocol = 'http:', baseUrl = 'http://localhost:3000' } = {}) {
  const button = { disabled: true, addEventListener() {} };
  const status = {};
  const events = new Map();
  const scripts = [];
  const calls = [];
  const window = {
    addEventListener: (name, callback) => events.set(name, callback),
    removeEventListener: name => events.delete(name),
    chatwootSDK: { run(config) {
      calls.push(config);
      window.$chatwoot = { toggle: state => calls.push(state) };
      events.get('chatwoot:ready')();
    } },
  };
  const context = {
    window, URL, AbortSignal, setTimeout, clearTimeout, location: { protocol },
    fetch: async () => ({ ok: true, json: async () => ({ enabled, baseUrl, websiteToken: 'test-token' }) }),
    document: {
      currentScript: { dataset: {} }, querySelectorAll: () => [button], getElementById: () => status,
      createElement: () => ({}),
      head: { appendChild(script) { scripts.push(script); fail ? script.onerror() : script.onload(); } },
    },
  };
  runInNewContext(source, context);
  await new Promise(resolve => setImmediate(resolve));
  return { window, button, status, scripts, calls, context };
}

test('unconfigured widget stays disabled without loading remote code', async () => {
  const ui = await widget({ enabled: false });
  assert.equal(ui.button.disabled, true);
  assert.equal(ui.scripts.length, 0);
  assert.equal(ui.window.DHESupport.open(), false);
  assert.match(ui.status.textContent, /尚未启用/);
});

test('ready event enables controls and repeated inclusion does not install twice', async () => {
  const ui = await widget();
  assert.equal(ui.button.disabled, false);
  assert.equal(ui.scripts[0].src, 'http://localhost:3000/packs/js/sdk.js');
  assert.equal(ui.calls[0].websiteToken, 'test-token');
  assert.equal(ui.window.DHESupport.open(), true);
  assert.equal(ui.calls.at(-1), 'open');
  ui.window.DHESupport.close();
  assert.equal(ui.calls.at(-1), 'close');
  runInNewContext(source, ui.context);
  assert.equal(ui.scripts.length, 1);
});

test('SDK network failures are visible and do not enable chat', async () => {
  const ui = await widget({ fail: true });
  assert.equal(ui.button.disabled, true);
  assert.match(ui.status.textContent, /无法连接客服/);
});

test('HTTPS page rejects HTTP Chatwoot before browser mixed-content failure', async () => {
  const ui = await widget({ protocol: 'https:' });
  assert.equal(ui.scripts.length, 0);
  assert.match(ui.status.textContent, /HTTPS/);
});
