#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
UID Checker - local server + CORS proxy.

Chay:  python proxy.py            (mac dinh cong 8080)
Mo:    http://localhost:8080

May chu nay lam 2 viec:
  1. Phuc vu index.html (cung thu muc).
  2. Proxy  GET /api/info?uid=...  ->  https://info.botshiff.com/info?uid=...
     va tu them header Access-Control-Allow-Origin de trinh duyet khong chan.
Khong can cai them thu vien nao (chi dung thu vien chuan).
"""

import http.server
import socketserver
import urllib.request
import urllib.error
import urllib.parse
import os
import sys

PORT = int(os.environ.get("PORT", "8080"))
UPSTREAM = "https://info.botshiff.com/info"
ROOT = os.path.dirname(os.path.abspath(__file__))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    # ---- tien ich ----
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Accept")
        self.send_header("Access-Control-Max-Age", "86400")

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._cors()
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        # dam bao moi phan hoi tinh (html/css/js) cung co CORS
        if not getattr(self, "_cors_done", False):
            self._cors_done = True
            try:
                self.send_header("Access-Control-Allow-Origin", "*")
            except Exception:
                pass
        super().end_headers()

    def log_message(self, fmt, *args):
        sys.stderr.write("[uidchecker] %s\n" % (fmt % args))

    # ---- CORS preflight ----
    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    # ---- proxy ----
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path.rstrip("/") in ("/api/info", "/api/check", "/api"):
            qs = urllib.parse.parse_qs(parsed.query)
            uid = (qs.get("uid") or [""])[0].strip()
            if not uid.isdigit() or not (5 <= len(uid) <= 15):
                return self._send(400, '{"error":"UID khong hop le. Chi chap nhan day so tu 5-15 ky tu."}')
            return self._proxy(uid)
        # mac dinh: phuc vu file tinh (index.html, ...)
        return super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path.rstrip("/") in ("/api/info", "/api/check", "/api"):
            try:
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length).decode("utf-8") if length else "{}"
                import json
                body = json.loads(raw or "{}")
                uid = str(body.get("uid", "")).strip()
            except Exception:
                uid = ""
            if not uid.isdigit() or not (5 <= len(uid) <= 15):
                return self._send(400, '{"error":"UID khong hop le. Chi chap nhan day so tu 5-15 ky tu."}')
            return self._proxy(uid)
        self._send(404, '{"error":"Not found"}')

    def _proxy(self, uid):
        url = UPSTREAM + "?uid=" + urllib.parse.quote(uid)
        req = urllib.request.Request(url, headers={
            "User-Agent": UA,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "vi,en;q=0.9",
            "Referer": "https://info.botshiff.com/",
        })
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                data = r.read()
                ctype = r.headers.get("Content-Type", "application/json; charset=utf-8")
                return self._send(200, data, ctype)
        except urllib.error.HTTPError as e:
            body = e.read() or b'{"error":"Upstream HTTP error"}'
            return self._send(e.code, body, "application/json; charset=utf-8")
        except Exception as e:
            return self._send(502, '{"error":"Proxy khong goi duoc upstream: %s"}' % str(e).replace('"', "'"))


class ThreadedServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


if __name__ == "__main__":
    os.chdir(ROOT)
    with ThreadedServer(("127.0.0.1", PORT), Handler) as httpd:
        print("=" * 56)
        print("  UID Checker đang chạy")
        print("  Mở trình duyệt:  http://localhost:%d" % PORT)
        print("  Proxy API:       http://localhost:%d/api/info?uid=..." % PORT)
        print("  Nhấn Ctrl+C để dừng")
        print("=" * 56)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nĐã dừng máy chủ.")
