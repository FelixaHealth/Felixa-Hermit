#!/usr/bin/env python3
"""Serves the built website folder (standard library only). The root opens /hermit/. /healthz answers 200 for Railway."""
import os, sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = sys.argv[1] if len(sys.argv) > 1 else "/srv/www"
SECURITY = {"X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY"}

class H(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".webmanifest": "application/manifest+json", ".webp": "image/webp", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", "": "application/octet-stream"}
    def __init__(self, *a, **k): super().__init__(*a, directory=ROOT, **k)
    def do_GET(self):
        if self.path.split("?")[0] == "/healthz":
            self.send_response(200); self.send_header("Content-Type", "text/plain"); self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b"ok"); return
        if self.path.split("?")[0] == "/": self.send_response(302); self.send_header("Location", "/hermit/"); self.send_header("Content-Length", "0"); self.end_headers(); return
        super().do_GET()
    def end_headers(self):
        for k, v in SECURITY.items(): self.send_header(k, v)
        p = self.path.split("?")[0]
        self.send_header("Cache-Control", "no-cache" if p.endswith(("sw.js", ".html", "/")) else "public, max-age=3600")
        super().end_headers()
    def log_message(self, *a): pass

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), H).serve_forever()
