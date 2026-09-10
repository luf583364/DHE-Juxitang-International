"""Read-only public preview origin: serve only the site's explicit web assets."""

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit
import socket

ROOT = Path(__file__).resolve().parent
PUBLIC_FILES = frozenset({
    'index.html', 'styles.css', 'sales.css', 'workspace.css',
    'app.js', 'sales.js', 'pellet-renderer.js', 'pellet-pile.js', 'carbon-fiber.js',
    'assets/polypropylene-natural-pellets-v1.png',
    'assets/carbon-fiber-tow-v1.png',
    'assets/carbon-fiber-hero-crisp-v6.png',
    'assets/dhe-brand-seal-sidebar.png',
})


class ShareHandler(SimpleHTTPRequestHandler):
    server_version = 'Preview'
    sys_version = ''

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def send_head(self):
        path = unquote(urlsplit(self.path).path)
        name = 'index.html' if path == '/' else path.removeprefix('/')
        if name not in PUBLIC_FILES:
            self.send_error(404)
            return None
        target = ROOT / name
        if target.resolve() != target or not target.is_file():
            self.send_error(404)
            return None
        return super().send_head()

    def list_directory(self, path):
        self.send_error(404)
        return None

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Robots-Tag', 'noindex, nofollow, noarchive')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        super().end_headers()


class ShareServer(ThreadingHTTPServer):
    allow_reuse_address = False

    def server_bind(self):
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


if __name__ == '__main__':
    with ShareServer(('127.0.0.1', 8876), ShareHandler) as server:
        print('Allowlisted preview: http://127.0.0.1:8876/', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
