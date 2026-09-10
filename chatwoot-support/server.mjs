import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

const root = new URL('./', import.meta.url);

export async function loadConfig() {
  let file = {};
  try {
    file = JSON.parse(await readFile(new URL('config.json', root), 'utf8'));
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
  }
  const baseUrl = (process.env.CHATWOOT_BASE_URL ?? file.baseUrl ?? '').trim();
  const websiteToken = (process.env.CHATWOOT_WEBSITE_TOKEN ?? file.websiteToken ?? '').trim();
  if (baseUrl) {
    const url = new URL(baseUrl);
    if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password ||
        url.search || url.hash || url.pathname !== '/') {
      throw new Error('baseUrl 必须是 http(s) 服务根地址，例如 http://localhost:3000');
    }
  }
  return { enabled: Boolean(baseUrl && websiteToken), baseUrl: baseUrl.replace(/\/$/, ''), websiteToken };
}

// Only serve explicitly listed public files; config.json and source stay private.
const assets = {
  '/': ['public/index.html', 'text/html; charset=utf-8'],
  '/support.js': ['public/support.js', 'text/javascript; charset=utf-8'],
  '/style.css': ['public/style.css', 'text/css; charset=utf-8'],
};

export function createSupportServer(config) {
  return createServer(async (req, res) => {
    const send = (status, type, body) => {
      res.writeHead(status, {
        'Content-Type': type, 'Cache-Control': 'no-store',
        'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'strict-origin-when-cross-origin',
      });
      res.end(req.method === 'HEAD' ? undefined : body);
    };
    if (!['GET', 'HEAD'].includes(req.method)) {
      res.setHeader('Allow', 'GET, HEAD');
      return send(405, 'text/plain; charset=utf-8', 'Method not allowed');
    }
    try {
      const path = new URL(req.url, 'http://localhost').pathname;
      if (path === '/api/chatwoot/config') {
        return send(200, 'application/json; charset=utf-8', JSON.stringify({
          enabled: config.enabled, baseUrl: config.baseUrl, websiteToken: config.websiteToken,
        }));
      }
      if (!Object.hasOwn(assets, path)) return send(404, 'text/plain', 'Not found');
      const [file, type] = assets[path];
      send(200, type, await readFile(new URL(file, root)));
    } catch {
      send(500, 'text/plain; charset=utf-8', '服务暂时不可用');
    }
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  try {
    const config = await loadConfig();
    const port = Number(process.env.PORT || 8899);
    const host = process.env.HOST || '127.0.0.1';
    const server = createSupportServer(config);
    server.on('error', error => { console.error(error.message); process.exitCode = 1; });
    server.listen(port, host, () => {
      console.log(`客服演示页：http://${host}:${port}/`);
      if (!config.enabled) console.log('尚未配置 Chatwoot：请参照 README.md 填写 config.json 后重启。');
    });
  } catch (error) {
    console.error(`启动失败：${error.message}`);
    process.exitCode = 1;
  }
}
