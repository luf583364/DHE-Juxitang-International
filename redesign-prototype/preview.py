"""Start the local website preview with Python's standard library."""

import argparse
import functools
import http.client
import socket
import sys
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def is_this_site(port):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
    try:
        connection.request("GET", "/index.html")
        response = connection.getresponse()
        expected = (ROOT / "index.html").read_bytes()
        return response.status == 200 and response.read(len(expected) + 1) == expected
    except (OSError, http.client.HTTPException):
        return False
    finally:
        connection.close()


class PreviewHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


class PreviewServer(ThreadingHTTPServer):
    allow_reuse_address = False

    def server_bind(self):
        if sys.platform == "win32":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def show_url(port, open_browser):
    url = "http://127.0.0.1:{}/".format(port)
    print("网站预览：" + url, flush=True)
    if open_browser:
        try:
            if not webbrowser.open(url):
                print("请复制上面的地址到浏览器打开。", flush=True)
        except webbrowser.Error:
            print("请复制上面的地址到浏览器打开。", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-browser", action="store_true", help="Do not open a browser")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if not (ROOT / "index.html").is_file():
        print("找不到 index.html，请将启动程序放在网站文件夹内。")
        return 1

    handler = functools.partial(PreviewHandler, directory=str(ROOT))
    for port in range(8765, 8776):
        try:
            server = PreviewServer(("127.0.0.1", port), handler)
            break
        except OSError:
            if is_this_site(port):
                print("网站已经启动，正在打开已有预览。", flush=True)
                show_url(port, not args.no_browser)
                return 0
    else:
        print("8765–8775 端口暂时无法使用，请关闭旧预览窗口后重试。")
        return 1

    print("启动成功。浏览期间请保留此窗口；关闭窗口或按 Ctrl+C 即可停止。", flush=True)
    show_url(port, not args.no_browser)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n预览已停止。")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
