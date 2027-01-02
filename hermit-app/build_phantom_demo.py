#!/usr/bin/env python3
"""Builds the Community demo that sits inside hermit-app/index.html: Phantom's own result pages for each of the app's three sample chats.

Usage: start an engine with Phantom on (HERMIT_PHANTOM=1; any reader works, Phantom's tests/fake_ollama.py is enough), then
    python3 hermit-app/build_phantom_demo.py http://127.0.0.1:8795
It uploads each demo chat of index.html, runs the engine on it, crawls every page Phantom shows for it (with each filter and tab it links to),
and writes them, one gzip-compressed block per sample, between the markers <!--PH-DEMO-BEGIN--> and <!--PH-DEMO-END--> of index.html. Links between the pages become #ph:<page> so
the app can open them without an engine. The chats are made up."""
import base64, collections, gzip, html, json, re, sys, time, urllib.parse as up, urllib.request as ur, uuid
from pathlib import Path

ENGINE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8795").rstrip("/")
APP = Path(__file__).resolve().parent / "index.html"
BEGIN, END = "<!--PH-DEMO-BEGIN-->", "<!--PH-DEMO-END-->"

def get(path):
    return ur.urlopen(ENGINE + path, timeout=60).read()

def post_json(path, body):
    r = ur.Request(ENGINE + path, data=json.dumps(body).encode(), method="POST", headers={"Content-Type": "application/json"})
    return json.load(ur.urlopen(r, timeout=60))

src = APP.read_text(encoding="utf-8")

def build(end):
    chat = json.loads(re.search(r'<script[^>]*id="demo-chat%s"[^>]*>(.*?)</script>' % end, src, re.S).group(1))
    text = "\n".join(f"[{m['at'].replace('T', ' ')}] {m['who']}: {m['text']}" for m in chat)
    bd = "----demo" + uuid.uuid4().hex
    body = (f'--{bd}\r\nContent-Disposition: form-data; name="text"\r\n\r\n{text}\r\n--{bd}\r\nContent-Disposition: form-data; name="name"\r\n\r\nSample chat\r\n--{bd}--\r\n').encode()
    up_ = json.load(ur.urlopen(ur.Request(ENGINE + "/api/upload", data=body, method="POST", headers={"Content-Type": "multipart/form-data; boundary=" + bd}), timeout=60))
    assert up_["messages"] == len(chat), "the engine read %s of %s messages" % (up_["messages"], len(chat))
    job = post_json("/api/analyse", {"upload_id": up_["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced",
                                     "engine": {"key": "claude_cli", "model": "haiku", "consent_cloud": True, "family": "both"}, "context": {"key": "online_community", "areas": []}})
    for _ in range(1500):
        j = json.loads(get("/api/jobs/" + job["job_id"]))
        if j["state"] in ("done", "error"): break
        time.sleep(1)
    ph = (j.get("result") or {}).get("phantom") or {}
    assert j["state"] == "done" and ph.get("status") == "complete", "Phantom did not finish: %s" % (ph.get("message") or j.get("error"))
    assert ph.get("pages_base"), "no pages: %s" % {k: v for k, v in ph.items() if k in ("status", "message", "pages_error", "pages")}
    base = ph["pages_base"]

    pages, q = {}, collections.deque(["results"])
    def key_of(href, cur):
        full = up.urljoin("http://x" + base + cur.split("?")[0], href)
        p = up.urlparse(full)
        if not p.path.startswith(base): return None
        return p.path[len(base):] + ("?" + p.query if p.query else "")
    while q:
        k = q.popleft()
        if k in pages: continue
        try: pages[k] = get(base + k).decode("utf-8")
        except Exception: pages[k] = None; continue
        for m in re.finditer(r'href="([^"#][^"]*)"', pages[k]):
            t = html.unescape(m.group(1))
            if t.startswith(("/phantom-static", "mailto:", "javascript:")): continue
            n = key_of(t, k)
            if n is not None and n not in pages and not n.startswith("report"): q.append(n)
    pages = {k: v for k, v in pages.items() if v}

    def asset(name): return get("/phantom-static/" + name).decode("utf-8")
    css, theme, app = asset("style.css"), asset("theme.js"), asset("app.js")
    PIXEL = "data:image/gif;base64,R0lGODlhAQABAAAAACw="
    def clean(k, h):
        h = re.sub(r'<link rel="stylesheet" href="/phantom-static/style\.css[^"]*">', "<!--PH-CSS-->", h)
        h = re.sub(r'<script src="/phantom-static/theme\.js"></script>', "<!--PH-THEME-->", h)
        h = re.sub(r'<script src="/phantom-static/app\.js[^"]*" defer></script>', "<!--PH-APP-->", h)
        h = re.sub(r'(src|href)="/phantom-static/[^"]*\.(?:png|webp|jpg|svg|ico)[^"]*"', lambda m: f'{m.group(1)}="{PIXEL}"', h)
        def link(m):
            t = html.unescape(m.group(1))
            if t.startswith(("/phantom-static", "mailto:", "javascript:", "data:")): return m.group(0)
            n = key_of(t, k)
            return 'href="#ph:%s"' % html.escape(n if n in pages else "~", quote=True)
        return re.sub(r'href="([^"#][^"]*)"', link, h)
    bundle = {"pages": {k: clean(k, v) for k, v in pages.items()}, "css": css, "theme": theme, "app": app}
    raw = json.dumps(bundle, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    blob = base64.b64encode(gzip.compress(raw, 9)).decode("ascii")
    print("sample%s: %d messages, %d demo pages, raw %d KB, packed %d KB" % (end or "-1", len(chat), len(pages), len(raw) // 1024, len(blob) // 1024))
    return f'<script type="text/plain" id="ph-demo-pages{end}">{blob}</script>'

block = BEGIN + "\n" + "\n".join(build(end) for end in ("", "-2", "-3")) + "\n" + END
if BEGIN in src: src = re.sub(re.escape(BEGIN) + r".*?" + re.escape(END), lambda m: block, src, count=1, flags=re.S)
else:
    i = src.rfind("</body>")                      # the last one: earlier ones sit inside strings of the app
    src = src[:i] + block + "\n" + src[i:]
APP.write_text(src, encoding="utf-8")
