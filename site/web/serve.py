#!/usr/bin/env python3
"""Serves the built website folder (standard library only). The root opens /hermit/. /healthz answers 200 for Railway.
/master/... is passed through to Felixa Master (HERMIT_MASTER_UPSTREAM, proved with HERMIT_PROXY_SECRET), so the owner opens Master at www.felixahealth.com/master.
/phantom/app/... is passed through to the Phantom app the same way (PHANTOM_UPSTREAM, default https://phantomapp.felixahealth.com; set it to off to switch this off): the app then lives on this address, so it installs like Hermit.
Phantom itself is unchanged: this server presents the upstream's own host to it and rewrites the app's absolute paths, redirects and cookie paths to /phantom/app.
The Hermit app with its engine can be passed through too (HERMIT_APP_UPSTREAM, proved with HERMIT_PROXY_SECRET), at HERMIT_APP_PATH (default /hermit/app; a test address such as /hermit/try first). It is OFF until HERMIT_APP_UPSTREAM is set."""
import http.client, os, re, sys
from urllib.parse import urlsplit
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = sys.argv[1] if len(sys.argv) > 1 else "/srv/www"
SECURITY = {"X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Frame-Options": "SAMEORIGIN"}

PREFIX = "/master"
UPSTREAM = os.environ.get("HERMIT_MASTER_UPSTREAM", "").strip().rstrip("/")
SECRET = os.environ.get("HERMIT_PROXY_SECRET", "")
HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailer", "transfer-encoding", "upgrade", "host", "content-length"}
MAX_BODY = 30 * 1024 * 1024

PH_PREFIX = "/phantom/app"
PH_UP = os.environ.get("PHANTOM_UPSTREAM", "https://phantomapp.felixahealth.com").strip().rstrip("/")   # on by default; PHANTOM_UPSTREAM=off turns it off
if PH_UP.lower() in ("off", "none", "0"): PH_UP = ""
# The first path word of every Phantom page lives in PH_SEGS below; a new top-level page in Phantom needs its word added here.
PH_STATIC = {PH_PREFIX + "/sw.js": None, PH_PREFIX + "/manifest.webmanifest": "/assets/phantom.webmanifest"}   # these two come from the site so the installed app's scope is /phantom/app/
PH_MAX_BODY = 80 * 1024 * 1024      # Phantom's own limits are the real ones: a recording is up to 45 MB, five chat files up to 75 MB. A smaller limit here refused what Phantom accepts.
PH_SEGS = "analysis|ask|dashboard|demo|go|health|login|logout|new|search|settings|update|vault|static|v|favicon\\.ico|favicon\\.svg|apple-touch-icon\\.png|logo\\.png|logo-side\\.png|logo-anim\\.webp|icon-192\\.png|icon-512\\.png|icon-maskable-192\\.png|icon-maskable-512\\.png|manifest\\.webmanifest|sw\\.js|pwa\\.js"
PH_PATH = re.compile(r"""(["'`(=])/(""" + PH_SEGS + r""")(?=[/?#"'`)\s&]|$)""")
PH_ROOT = re.compile(r"""((?:href|action)=["']|location\.(?:href\s*=|replace\()\s*["']|\|\|\s*["']|:\s*["'])/(?=["'])""")   # also the home fallbacks `|| '/'` and `: '/'`
PH_INLINE = re.compile(r"(<script(?![^>]*\bsrc=)[^>]*>.*?</script>)", re.S | re.I)   # inline scripts are left alone: the page's content-security hashes name their exact text

def phantom_rewrite(data, ctype, prefix=PH_PREFIX):
    """The app's text with every absolute path moved under the prefix."""
    if not re.match(r"(text/(html|css|javascript)|application/(javascript|json))", ctype or "", re.I): return data
    t = data.decode("utf-8", "replace")
    def fix(x): return PH_ROOT.sub(lambda m: m.group(1) + prefix + "/", PH_PATH.sub(lambda m: m.group(1) + prefix + "/" + m.group(2), x))
    if "html" in ctype.lower():
        parts = PH_INLINE.split(t)
        t = "".join(p if i % 2 else fix(p) for i, p in enumerate(parts))
    else: t = fix(t)
    return t.encode("utf-8")

def phantom_location(v, up_origin, prefix=PH_PREFIX):
    if v.startswith(up_origin): v = v[len(up_origin):] or "/"
    if v.startswith("/") and not v.startswith("//"):
        v = prefix + v
        v = re.sub(r"([?&]next=)/(?!/)(?!" + re.escape(prefix.lstrip("/")) + r"(?:/|$))", lambda m: m.group(1) + prefix + "/", v)   # the sign-in page returns to where the visitor was: keep that inside the app too
    return v

PH_HOSTX = "__Secure-hostx-"
def phantom_cookie(v, prefix=PH_PREFIX):
    v = re.sub(r"^\s*__Host-", PH_HOSTX, v)   # browsers refuse a __Host- cookie on any path but /: the same cookie under a name that allows /phantom/app
    v = re.sub(r";\s*Domain=[^;]*", "", v, flags=re.I)
    return re.sub(r"(;\s*Path=)[^;]*", lambda m: m.group(1) + prefix, v, flags=re.I) if re.search(r";\s*Path=", v, re.I) else v + "; Path=" + prefix

# the Hermit app with its engine, from its own address. Off until HERMIT_APP_UPSTREAM is set; HERMIT_APP_PATH is where it shows.
HA_UP = os.environ.get("HERMIT_APP_UPSTREAM", "").strip().rstrip("/")
HA_PREFIX = "/" + (os.environ.get("HERMIT_APP_PATH", "").strip().strip("/") or "hermit/app")
HA_FILES = {"/terms-accept.html", "/terms-accept.js", "/legal.css", "/login.html", "/gate-login.js", "/gate-login.css", "/join.html", "/gate-join.js", "/felixa-infinity.js", "/felixa-infinity-poster.webp", "/felixa-logo.webp", "/hermit-logo.png", "/__open"}      # the sign-in pages ask for these at the root, as they do for /api/
HA_MAX_BODY = 100 * 1024 * 1024
# Felixa VIP: the same app and server behind its own address, with its own name and icon, so it installs as its own app. The app shows its one VIP page there.
VIP_PREFIX = "/vip"
# the doors: each has its own address, name, colour and icons, and shows its own page of the one app
DOORS = {"/vip": ("Felixa VIP", "#170C04", "vip"), "/wizard": ("Wizard", "#0B0709", "wizard")}
VIP_STATIC = {d + "/manifest.webmanifest": "/assets/" + v[2] + ".webmanifest" for d, v in DOORS.items()}
def door_of(p):
    """The door a path belongs to (/vip or /wizard), or ''."""
    return next((d for d in DOORS if p == d or p.startswith(d + "/")), "")

def vip_rewrite(data, path, door=VIP_PREFIX):
    """The pages' name and icons, for a door's address. Only the head is touched."""
    if path not in ("/", "/index.html", "/login.html", "/join.html", "/terms-accept.html"): return data
    name, color, key = DOORS[door]
    head, sep, rest = data.partition(b"</head>")
    for pat, new in ((rb"<title>[^<]*</title>", b"<title>" + name.encode() + b"</title>"),
                     (rb'(<meta name="apple-mobile-web-app-title" content=")[^"]*', rb"\1" + name.encode()),
                     (rb'(<meta name="theme-color" content=")[^"]*', rb"\1" + color.encode()),
                     (rb'(<link rel="apple-touch-icon" href=")[^"]*', rb"\1/assets/" + key.encode() + b"-180.png"),
                     (rb'(<link rel="icon" type="image/png" href=")[^"]*', rb"\1/assets/" + key.encode() + b"-favicon.png")):
        head = re.sub(pat, new, head, count=1)
    if path in ("/login.html", "/join.html"):                      # its script sends the visitor on: it has to be the copy that knows this address
        for nm in (b"/gate-login.js", b"/gate-join.js"): rest = rest.replace(b'src="' + nm, b'src="' + door.encode() + nm)
    return head + sep + rest
HA_MOVES = (('"/manifest.webmanifest', '"%s/manifest.webmanifest'), ('"/icons/', '"%s/icons/'), ("register('/sw.js')", "register('%s/sw.js')"), ("location.replace('/')", "location.replace('%s/')"),
            ("? '/wizard/' : '/';", "? '/wizard/' : '%s/';"),                 # after a sign-in the page sends the visitor to the app of its own address, not to the website
            ("location.href = '/login.html#account'", "location.href = '%s/login.html#account'"))

def hermit_rewrite(data, path, prefix):
    """The sign-in page and its script name a few root addresses that belong under the app's path (the manifest, the icons, the service worker, the app itself). Nothing else is changed."""
    if path not in ("/login.html", "/join.html", "/gate-login.js", "/gate-join.js"): return data
    t = data.decode("utf-8", "replace")
    for old, new in HA_MOVES: t = t.replace(old, new % prefix)
    return t.encode("utf-8")

def _no_hermit_cookies(v):
    return "; ".join(p for p in (x.strip() for x in v.split(";")) if p and not p.startswith(("hg_session=", "hg_member=", "hg_out=", "hg_try=", "hg_terms=")))

def _ask(conn, method, url, body, headers):
    """Sends the request on and returns the app's answer. An app may answer before it has read a large body (not signed in, say) and close: that answer is the one to pass on, not "not reachable"."""
    try: conn.request(method, url, body=body, headers=headers)
    except (BrokenPipeError, ConnectionResetError): pass
    return conn.getresponse()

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
        hdr.update({"Host": up.netloc, "X-Hermit-Proxy": SECRET, "X-Hermit-Host": self.headers.get("Host") or "", "X-Hermit-Prefix": PREFIX, "X-Forwarded-Proto": "https"})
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
    def _terms(self):
        """The agreement and the policies have short public addresses here; their text comes from Felixa Master, the one place it is kept."""
        p = self.path.split("?")[0].rstrip("/")
        m = re.fullmatch(r"/(terms|privacy-policy|acceptable-use)(/\d+\.\d+)?", p)
        if m: self.path = PREFIX + "/legal/" + m.group(1) + (m.group(2) or "")
        elif p == "/legal.css" or p.startswith("/legal/"): self.path = PREFIX + p
    def _phantom(self):
        """True when the request is for the Phantom app and was answered here (PHANTOM_UPSTREAM set). Otherwise the site's own launcher page answers."""
        p = self.path.split("?")[0]
        if p != PH_PREFIX and not p.startswith(PH_PREFIX + "/"): return False
        if not PH_UP: return False
        if p in PH_STATIC:
            if PH_STATIC[p]: self.path = PH_STATIC[p]
            return False
        if p == PH_PREFIX: self.send_response(301); self.send_header("Location", PH_PREFIX + "/" + self.path[len(PH_PREFIX):]); self.send_header("Content-Length", "0"); self.end_headers(); return True
        n = int(self.headers.get("Content-Length") or 0)
        if n > PH_MAX_BODY: self._plain(413, b"Too large"); return True
        body = self.rfile.read(n) if n else None
        up = urlsplit(PH_UP); origin = up.scheme + "://" + up.netloc
        www = "https://" + (self.headers.get("Host") or "")
        hdr = {k: v for k, v in self.headers.items() if k.lower() not in HOP and k.lower() not in ("accept-encoding", "x-real-ip") and not k.lower().startswith(("x-forwarded-", "forwarded", "x-hermit-"))}
        if "Cookie" in hdr: hdr["Cookie"] = _no_hermit_cookies(hdr["Cookie"].replace(PH_HOSTX, "__Host-"))          # Hermit's sign-in is for Hermit: Phantom never sees it
        for k in ("Origin", "Referer"):
            if k in hdr: hdr[k] = hdr[k].replace(www, origin, 1)
        ip = (self.headers.get("X-Real-Ip") or "").strip() or (self.headers.get("X-Forwarded-For") or "").split(",")[-1].strip() or self.client_address[0]
        hdr.update({"Host": up.netloc, "Accept-Encoding": "identity", "X-Forwarded-Proto": "https"})
        if _ip_ok(ip): hdr["X-Forwarded-For"] = ip
        if body is not None: hdr["Content-Length"] = str(len(body))
        conn = (http.client.HTTPSConnection if up.scheme == "https" else http.client.HTTPConnection)(up.netloc, timeout=120)
        try:
            r = _ask(conn, self.command, (up.path or "") + (self.path[len(PH_PREFIX):] or "/"), body, hdr); data = r.read()
        except (OSError, http.client.HTTPException):
            self._plain(502, b"Phantom is not reachable right now."); return True
        finally: conn.close()
        ctype = r.getheader("Content-Type") or ""
        data = phantom_rewrite(data, ctype)
        self._raw = True
        self.send_response(r.status)
        for k, v in r.getheaders():
            lk = k.lower()
            if lk in HOP or lk == "content-encoding": continue
            if lk == "location": v = phantom_location(v, origin)
            elif lk == "set-cookie": v = phantom_cookie(v)
            elif lk == "content-security-policy": v = v.replace(origin, "")
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data))); self.end_headers()
        if self.command != "HEAD": self.wfile.write(data)
        return True
    def _hermit(self):
        """True when the request is for the Hermit app with its engine and was answered here (HERMIT_APP_UPSTREAM set). Otherwise the site's own copy answers."""
        p = self.path.split("?")[0]
        if not HA_UP or len(SECRET) < 16: return False
        door = door_of(p); vip = bool(door)
        if p in ("/wizard/app", "/wizard/app/"):                     # the app's address, spelled like Hermit's
            self.send_response(302); self.send_header("Location", "/wizard/"); self.send_header("Content-Length", "0"); self.end_headers(); return True
        prefix = door if vip else HA_PREFIX
        if p in VIP_STATIC: self.path = VIP_STATIC[p]; return False
        if p == prefix: self.send_response(301); self.send_header("Location", prefix + "/" + self.path[len(prefix):]); self.send_header("Content-Length", "0"); self.end_headers(); return True
        under = p.startswith(prefix + "/")
        trying = HA_PREFIX != "/hermit/app"                  # at a test address the root addresses pass only for a browser that opened it, so the public app is as before for everyone else
        if not trying and (p == HA_PREFIX + "/app.html" or p == "/hermit/try" or p.startswith("/hermit/try/")):     # links to the older app file and to the test address
            self.send_response(302); self.send_header("Location", HA_PREFIX + "/"); self.send_header("Cache-Control", "no-store"); self.send_header("Content-Length", "0"); self.end_headers(); return True
        tried = "hg_try=1" in (x.strip() for x in (self.headers.get("Cookie") or "").split(";"))
        if not (under or ((p.startswith("/api/") or p in HA_FILES) and (tried or not trying))): return False
        target = self.path[len(prefix):] if under else self.path
        n = int(self.headers.get("Content-Length") or 0)
        if n > HA_MAX_BODY: self._plain(413, b"Too large"); return True
        body = self.rfile.read(n) if n else None
        up = urlsplit(HA_UP); origin = up.scheme + "://" + up.netloc
        hdr = {k: v for k, v in self.headers.items() if k.lower() not in HOP and k.lower() not in ("accept-encoding", "forwarded", "x-real-ip") and not k.lower().startswith(("x-hermit-", "x-forwarded-"))}
        ip = (self.headers.get("X-Real-Ip") or "").strip() or (self.headers.get("X-Forwarded-For") or "").split(",")[-1].strip() or self.client_address[0]
        hdr.update({"Host": up.netloc, "Accept-Encoding": "identity", "X-Hermit-Proxy": SECRET, "X-Hermit-Host": self.headers.get("Host") or "", "X-Forwarded-Proto": "https"})
        if _ip_ok(ip): hdr["X-Hermit-Client-Ip"] = ip
        if body is not None: hdr["Content-Length"] = str(len(body))
        conn = (http.client.HTTPSConnection if up.scheme == "https" else http.client.HTTPConnection)(up.netloc, timeout=300)
        try:
            r = _ask(conn, self.command, (up.path or "") + (target or "/"), body, hdr); data = r.read()
        except (OSError, http.client.HTTPException):
            self._plain(502, b"Hermit is not reachable right now."); return True
        finally: conn.close()
        data = hermit_rewrite(data, target.split("?")[0], prefix)
        if vip and (r.getheader("Content-Type") or "").startswith("text/html"): data = vip_rewrite(data, target.split("?")[0], door)
        self._raw = True
        self.send_response(r.status)
        for k, v in r.getheaders():
            lk = k.lower()
            if lk in HOP or lk == "content-encoding": continue
            if lk == "location":
                if v.startswith(origin): v = v[len(origin):] or "/"
                if v == "/": v = HA_PREFIX + "/"
                if vip and v.startswith("/") and not v.startswith("//"): v = door + ("/" if v == HA_PREFIX + "/" else v)      # the sign-in page and the app stay inside the VIP address
            self.send_header(k, v)
        if under and not vip and trying and not tried: self.send_header("Set-Cookie", "hg_try=1; Path=/; Secure; HttpOnly; SameSite=Lax")
        self.send_header("Content-Length", str(len(data))); self.end_headers()
        if self.command != "HEAD": self.wfile.write(data)
        return True
    def _plain(self, code, b):
        self.send_response(code); self.send_header("Content-Type", "text/plain"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_HEAD(self):
        self._terms()
        if not (self._master() or self._phantom() or self._hermit()): super().do_HEAD()
    def do_POST(self):
        if not (self._master() or self._phantom() or self._hermit()): self._plain(405, b"Not allowed")
    do_PUT = do_DELETE = do_OPTIONS = do_PATCH = do_POST
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".webmanifest": "application/manifest+json", ".webp": "image/webp", ".mp4": "video/mp4", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", "": "application/octet-stream"}
    def __init__(self, *a, **k): super().__init__(*a, directory=ROOT, **k)
    def do_GET(self):
        self._terms()
        if self._master() or self._phantom() or self._hermit(): return
        if self.path.split("?")[0] == "/healthz":
            self.send_response(200); self.send_header("Content-Type", "text/plain"); self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b"ok"); return
        if self.path.split("?")[0] == "/hermit/app/app.html":        # the app file is never served from here: a device with no stored copy starts at the loader's Welcome screen
            self.send_response(302); self.send_header("Location", "/hermit/app/?welcome=1"); self.send_header("Cache-Control", "no-store"); self.send_header("Content-Length", "0"); self.end_headers(); return
        if self.path.split("?")[0] == "/": self.path = "/hermit/"       # the home page opens at the root, no redirect to remember
        if self.path.split("?")[0].endswith(".mp4") and self._video_range(): return
        super().do_GET()
    def _video_range(self):
        """Safari plays a video only when the server answers byte ranges (206). Answers a `Range: bytes=a-b` request for a video file here; True when it did."""
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", (self.headers.get("Range") or "").strip())
        f = self.translate_path(self.path.split("?")[0])
        if not m or not os.path.isfile(f): return False
        size = os.path.getsize(f)
        a, b = m.group(1), m.group(2)
        start, end = (size - int(b), size - 1) if not a and b else (int(a or 0), min(int(b), size - 1) if b else size - 1)
        if start > end or start >= size:
            self.send_response(416); self.send_header("Content-Range", f"bytes */{size}"); self.send_header("Content-Length", "0"); self.end_headers(); return True
        self.send_response(206); self.send_header("Content-Type", "video/mp4"); self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}"); self.send_header("Content-Length", str(end - start + 1)); self.end_headers()
        with open(f, "rb") as fh:
            fh.seek(start); left = end - start + 1
            while left > 0:
                chunk = fh.read(min(65536, left))
                if not chunk: break
                self.wfile.write(chunk); left -= len(chunk)
        return True
    def end_headers(self):
        if self._raw: return super().end_headers()           # Master's own answer: its headers as they came
        for k, v in SECURITY.items(): self.send_header(k, v)
        p = self.path.split("?")[0]
        if p.endswith(".mp4"): self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-cache" if p.endswith(("sw.js", ".html", "/")) else "public, max-age=3600")
        super().end_headers()
    def log_message(self, *a): pass

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), H).serve_forever()
