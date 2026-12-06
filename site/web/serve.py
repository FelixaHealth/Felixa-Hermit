#!/usr/bin/env python3
"""Serves the built website folder (standard library only). The root opens /hermit/. /healthz answers 200 for Railway.
/master/... is passed through to Hermit Master (HERMIT_MASTER_UPSTREAM, proved with HERMIT_PROXY_SECRET), so the owner opens Master at www.felixahealth.com/master."""
import http.client, os, re, sys
from urllib.parse import urlsplit
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = sys.argv[1] if len(sys.argv) > 1 else "/srv/www"
SECURITY = {"X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY"}

PREFIX = "/master"
UPSTREAM = os.environ.get("HERMIT_MASTER_UPSTREAM", "").strip().rstrip("/")
SECRET = os.environ.get("HERMIT_PROXY_SECRET", "")
HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailer", "transfer-encoding", "upgrade", "host", "content-length"}
MAX_BODY = 30 * 1024 * 1024

def _ip_ok(v): return bool(re.fullmatch(r"[0-9a-fA-F:.]{3,45}", v or ""))

class H(SimpleHTTPRequestHandler):
    _raw = False
    def _master(self):
        """True when the request is for Master: it was answered here (passed through, or /master sent on to /master/)."""
        p = self.path.split("?")[0]
        if p != PREFIX and not p.startswith(PREFIX + "/"): return False
        if not UPSTREAM or len(SECRET) < 16: self._plain(404, b"Not found"); return True
        if p == PREFIX: self.send_response(301); self.send_header("Location", PREFIX + "/" + self.path[len(PREFIX):]); self.send_header("Content-Length", "0"); self.end_headers(); return True
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY: self._plain(413, b"Too large"); return True
        body = self.rfile.read(n) if n else None
        up = urlsplit(UPSTREAM)
        hdr = {k: v for k, v in self.headers.items() if k.lower() not in HOP and not k.lower().startswith(("x-hermit-", "x-forwarded-", "x-real-ip", "forwarded"))}
        ip = (self.headers.get("X-Real-Ip") or "").strip() or (self.headers.get("X-Forwarded-For") or "").split(",")[-1].strip() or self.client_address[0]
        hdr.update({"Host": up.netloc, "X-Hermit-Proxy": SECRET, "X-Forwarded-Host": self.headers.get("Host") or "", "X-Forwarded-Prefix": PREFIX, "X-Forwarded-Proto": "https"})
        if _ip_ok(ip): hdr["X-Hermit-Client-Ip"] = ip
        if body is not None: hdr["Content-Length"] = str(len(body))
        conn = (http.client.HTTPSConnection if up.scheme == "https" else http.client.HTTPConnection)(up.netloc, timeout=120)
        try:
            conn.request(self.command, (up.path or "") + (self.path[len(PREFIX):] or "/"), body=body, headers=hdr)
            r = conn.getresponse(); data = r.read()
        except (OSError, http.client.HTTPException):
            self._plain(502, b"Master is not reachable right now."); return True
        finally: conn.close()
        self._raw = True
        self.send_response(r.status)
        for k, v in r.getheaders():
            if k.lower() not in HOP: self.send_header(k, v)
        self.send_header("Content-Length", str(len(data))); self.end_headers()
        if self.command != "HEAD": self.wfile.write(data)
        return True
    def _plain(self, code, b):
        self.send_response(code); self.send_header("Content-Type", "text/plain"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_HEAD(self):
        if not self._master(): super().do_HEAD()
    def do_POST(self):
        if not self._master(): self._plain(405, b"Not allowed")
    do_PUT = do_DELETE = do_OPTIONS = do_PATCH = do_POST
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".webmanifest": "application/manifest+json", ".webp": "image/webp", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", "": "application/octet-stream"}
    def __init__(self, *a, **k): super().__init__(*a, directory=ROOT, **k)
    def do_GET(self):
        if self._master(): return
        if self.path.split("?")[0] == "/healthz":
            self.send_response(200); self.send_header("Content-Type", "text/plain"); self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b"ok"); return
        if self.path.split("?")[0] == "/": self.send_response(302); self.send_header("Location", "/hermit/"); self.send_header("Content-Length", "0"); self.end_headers(); return
        super().do_GET()
    def end_headers(self):
        if self._raw: return super().end_headers()           # Master's own answer: its headers as they came
        for k, v in SECURITY.items(): self.send_header(k, v)
        p = self.path.split("?")[0]
        self.send_header("Cache-Control", "no-cache" if p.endswith(("sw.js", ".html", "/")) else "public, max-age=3600")
        super().end_headers()
    def log_message(self, *a): pass

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), H).serve_forever()
