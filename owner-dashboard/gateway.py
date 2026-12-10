"""The gateway for the Hermit app. Customers open the app at its own address (HERMIT_APP_HOST) and type their organization's access code once; every request then runs through here
before it reaches the engine, so Hermit Master stays in charge: Pause, an ended trial and the monthly cap stop new reads, the reader is the one the owner chose (never the visitor's pick),
only the parts of the engine the pilot needs are reachable, and every finished read is counted for its organization. Standard library only; it runs inside the dashboard process (no new service, no new cost).

What a visitor can do:  open the app, upload a chat, read it, see the result, delete the upload, and read an uploaded source with the word rules.
What a visitor cannot do: scrape sites, store keys, push live messages, ask the engine's other routes, or see another organization's uploads, sources or jobs.
The lock is one access code per organization (made and shown by Hermit Master). It is a pilot lock, not a system of accounts: anyone who knows the code is let in."""
import hashlib, hmac, http.client, json, os, re, threading, time, urllib.parse

import auth, config, engine_connector, store

COOKIE = "hg_session"
LIFE = max(30 * 86400, min(config.SESSION_HOURS * 3600, 400 * 86400))        # the same length as Master's sign-in (HERMIT_SESSION_HOURS), 30 days at least
MAX_BODY = 100 * 1024 * 1024
GATE_FILES = {"/hermit-logo.png": ("hermit-logo.png", "image/png"), "/login.html": ("gate-login.html", "text/html"), "/gate-login.js": ("gate-login.js", "text/javascript"), "/gate-login.css": ("gate-login.css", "text/css")}
OPEN_PUBLIC = frozenset({"/manifest.webmanifest", "/sw.js", "/favicon.ico"})        # a browser asks for these without the cookie when it installs the app; they hold nothing private
HOP = {"connection", "keep-alive", "transfer-encoding", "te", "trailer", "upgrade", "proxy-authenticate", "proxy-authorization", "content-length", "content-encoding", "set-cookie", "server", "date"}
ID = r"[A-Za-z0-9_-]{4,64}"
LOCK = threading.Lock()
OWN: dict[str, set] = {}          # organization -> ids (uploads, sources, jobs) it made through this gateway
JOB_LABEL: dict[str, str] = {}    # job -> the reader's name, for the numbers
RECORDED: set = set()             # jobs already counted


def app_host():
    return os.environ.get("HERMIT_APP_HOST", "").strip().lower()


def is_app_host(h):
    host = (h.headers.get("Host") or "").split(":")[0].strip().lower()
    return bool(app_host()) and host == app_host()


def enabled():
    return bool(app_host())


# ---- the session cookie: organization, code generation, expiry, signature
def _sig(org, gen, exp):
    return hmac.new(config.SECRET.encode(), f"gate|{org}|{gen}|{exp}".encode(), hashlib.sha256).hexdigest()


def make_cookie(org, gen, life=None):
    exp = int(time.time()) + (life or LIFE)
    return f"{org}.{gen}.{exp}.{_sig(org, gen, exp)}"


def open_token(org):
    """A link that signs the owner in to the app as this organization. Valid for 2 minutes; made only by the owner in Hermit Master."""
    gen = store.app_code_generation(org); exp = int(time.time()) + 120
    return f"{org}.{gen}.{exp}.{_sig('open|' + org, gen, exp)}"


def _open(h, query):
    try:
        org, gen, exp, sig = (urllib.parse.parse_qs(query).get("t") or [""])[0].split(".")
        ok = int(exp) >= time.time() and hmac.compare_digest(sig, _sig("open|" + org, int(gen), int(exp))) and store.app_code_generation(org) == int(gen)
    except (ValueError, TypeError): ok = False
    if not ok: return h._send(302, b"", "text/plain", headers=[("Location", "/login.html")])
    h._send(302, b"", "text/plain", headers=[("Location", "/"), _cookie_header(make_cookie(org, int(gen)), LIFE)])


def session(h):
    """The organization of a valid cookie, or None. A new code (new generation) ends every old session."""
    for part in (h.headers.get("Cookie") or "").split(";"):
        k, _, v = part.strip().partition("=")
        if k != COOKIE: continue
        try:
            org, gen, exp, sig = v.split(".")
            if int(exp) < time.time() or not hmac.compare_digest(sig, _sig(org, int(gen), int(exp))): return None
            if store.app_code_generation(org) != int(gen): return None
            left = int(exp) - time.time()
            if 2 * 86400 < left < LIFE - 86400: h._gate_renew = _cookie_header(make_cookie(org, int(gen)), LIFE)      # used again after a day: the cookie starts over (a short "keep me signed in" off session is left alone)
            return org
        except (ValueError, TypeError): return None
    return None


def _cookie_header(value, max_age):
    return ("Set-Cookie", f"{COOKIE}={value}; Path=/; HttpOnly; SameSite=Lax" + (f"; Max-Age={max_age}" if max_age is not None else "") + ("; Secure" if config.SECURE_COOKIE else ""))


# ---- small helpers
def _ip(h):
    return h.client_ip() if hasattr(h, "client_ip") else h.client_address[0]


def _msg(h, code, key, message, headers=()):
    h._json(code, {"code": key, "message": message}, headers=headers)


def _body(h):
    n = int(h.headers.get("Content-Length") or 0)
    if n > MAX_BODY: raise ValueError("too large")
    return h.rfile.read(n) if n else b""


def _add(org, obj):
    """Remember the ids an answer holds, so only this organization can use them."""
    ids = set()
    def walk(o, depth=0):
        if depth > 3: return
        if isinstance(o, dict):
            for k in ("id", "upload_id", "job_id", "source_id"):
                v = o.get(k)
                if isinstance(v, str) and re.fullmatch(ID, v): ids.add(v)
            for v in o.values():
                if isinstance(v, (dict, list)): walk(v, depth + 1)
        elif isinstance(o, list):
            for v in o[:200]: walk(v, depth + 1)
    walk(obj)
    with LOCK:
        s = OWN.setdefault(org, set())
        if len(s) > 20000: s.clear()
        s |= ids


def _owns(org, ident):
    with LOCK: return ident in OWN.get(org, ())


def _reads_blocked(org):
    """The reason a new read is refused, or None: paused, trial ended, or the monthly cap reached."""
    return store.access(org) or ("The monthly cost cap is reached" if store.cap_reached(org) else None)


def _workplace(org):
    with store.db() as c:
        r = c.execute("SELECT name FROM workplaces WHERE org_id=? ORDER BY id LIMIT 1", (org,)).fetchone()
    if r: return r["name"]
    store.add_workplace(org, "Hermit app", 0); return "Hermit app"


# ---- the engine behind the gateway
def _upstream(h, method, target, body=None, timeout=120):
    u = urllib.parse.urlsplit(engine_connector.BASE)
    conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=timeout)
    hdrs = {"Accept": h.headers.get("Accept", "*/*"), "Accept-Encoding": "identity"}
    for k in ("Content-Type", "If-None-Match", "If-Modified-Since"):
        if h.headers.get(k): hdrs[k] = h.headers[k]
    conn.request(method, target, body=body, headers=hdrs)
    return conn, conn.getresponse()


def _common(h):
    h.send_header("X-Content-Type-Options", "nosniff"); h.send_header("Referrer-Policy", "no-referrer")
    if getattr(h, "_gate_renew", None): h.send_header(*h._gate_renew)
    if config.SECURE_COOKIE: h.send_header("Strict-Transport-Security", "max-age=31536000; includeSubDomains")


def _relay(h, resp, body=None):
    """Send the engine's answer on. `body` is the whole answer when it was read here (so it can be counted or filtered); None streams it."""
    h.send_response(resp.status)
    for k, v in resp.getheaders():
        if k.lower() not in HOP: h.send_header(k, v)
    _common(h)
    if body is not None:
        h.send_header("Content-Length", str(len(body))); h.end_headers()
        if h.command != "HEAD": h.wfile.write(body)
        return
    h.send_header("Connection", "close"); h.close_connection = True; h.end_headers()
    while True:
        chunk = resp.read(65536)
        if not chunk: break
        h.wfile.write(chunk)


def _proxy(h, method, target, body=None, inspect=None):
    """Forward one request. `inspect(status, parsed_json)` may return a replacement answer (a JSON object) or None."""
    try: conn, resp = _upstream(h, method, target, body)
    except Exception: return _msg(h, 502, "engine_down", "Reading is not available right now. Try again in a minute.")
    try:
        if inspect is None:
            return _relay(h, resp)
        raw = resp.read()
        try: data = json.loads(raw)
        except Exception: data = None
        if data is not None:
            repl = inspect(resp.status, data)
            if repl is not None: raw = json.dumps(repl).encode()
        _relay(h, resp, raw)
    finally:
        conn.close()


# ---- login: 5 wrong codes from one address lock that address, and 40 wrong codes from anywhere in 10 minutes pause the login for everyone for a few minutes
_FAILS: list = []

def _all_fail():
    with LOCK: _FAILS.append(time.time())

def _all_blocked():
    with LOCK:
        _FAILS[:] = [t for t in _FAILS if t > time.time() - 600]
        return len(_FAILS) >= 40


def _login(h):
    ip = _ip(h); key = f"gate|{ip}"
    if auth.blocked(key) or _all_blocked(): return _msg(h, 429, "slow_down", "Too many tries. Wait a few minutes and try again.")
    try: b = json.loads(_body(h) or b"{}")
    except Exception: b = {}
    hit = store.org_for_app_code(b.get("code") if isinstance(b, dict) else "")
    if not hit:
        auth.fail(key); _all_fail(); return _msg(h, 401, "bad_code", "That code is not right.")
    org, gen = hit
    why = store.access(org)
    if why: return _msg(h, 403, "not_allowed", why + ". Please contact Felixa.")
    auth.clear(key)
    store.audit("app:" + org, "app.login", org, None)
    try: store.record_event("open", "gate-" + org, "web", "", org_id=org)
    except Exception: pass
    name = (store.org_names([org]) or {}).get(org, org)
    keep = not (isinstance(b, dict) and b.get("remember") is False)                    # "Keep me signed in" off: 12 hours and a cookie that goes when the browser closes
    h._json(200, {"ok": True, "organization": name}, headers=[_cookie_header(make_cookie(org, gen, None if keep else 12 * 3600), LIFE if keep else None)])


def finish_member(h, email, remember=True):
    """A person with an account signs in to the Hermit page: they enter their organization (the first open one they belong to)."""
    orgs = store.memberships_of(email)
    u = store.get_owner(email)
    if orgs: org = sorted(orgs)[0]
    elif u and u["is_owner"]:                                           # a platform owner always gets in with their own account: into the Master organization (or the first one)
        org = store.owner_home_org()
        if not org: return _msg(h, 403, "no_org", "There is no organization yet. Make one in Master first.")
    else:
        return _msg(h, 403, "no_org", "This account has no open organization. Ask your admin.")
    store.app_code(org, create=True)                                   # an organization that never had a code gets one, so it has a generation
    gen = store.app_code_generation(org)
    store.audit(email, "app.login", org, None)
    try: store.record_event("open", "gate-" + org, "web", "", org_id=org)
    except Exception: pass
    name = (store.org_names([org]) or {}).get(org, org)
    h._json(200, {"ok": True, "organization": name}, headers=[_cookie_header(make_cookie(org, gen, None if remember else 12 * 3600), LIFE if remember else None)])


def _signin(h):
    ip = _ip(h); key = f"gatepw|{ip}"
    if auth.blocked(key) or _all_blocked(): return _msg(h, 429, "slow_down", "Too many tries. Wait a few minutes and try again.")
    try: b = json.loads(_body(h) or b"{}")
    except Exception: b = {}
    b = b if isinstance(b, dict) else {}
    email = str(b.get("email", "")).strip().lower()[:200]; u = store.get_owner(email) if email else None
    ok = auth.check_password(str(b.get("password", ""))[:200], u["pw_hash"] if u else "scrypt$AAAAAAAAAAAAAAAAAAAAAA==$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=") and bool(u)
    if not ok:
        auth.fail(key); _all_fail(); return _msg(h, 401, "bad_login", "Email or password is not right.")
    auth.clear(key)
    return finish_member(h, email, b.get("remember") is not False)


def _file(h, name, ctype):
    try:
        with open(os.path.join(config.ROOT, "web", name), "rb") as f: body = f.read()
    except OSError: return h._send(404, b"Not found", "text/plain")
    h._send(200, body, ctype)


# ---- the routes a customer may use
def handle(h):
    method = h.command; parts = urllib.parse.urlsplit(h.path); p = urllib.parse.unquote(parts.path); target = parts.path + (("?" + parts.query) if parts.query else "")
    if method == "GET" and p == "/__open": return _open(h, parts.query)
    if method == "POST" and p == "/api/gate/login": return _login(h)
    if method == "POST" and p == "/api/gate/signin": return _signin(h)
    if method == "POST" and p == "/api/gate/forgot": return h._forgot()
    if method == "GET" and p == "/api/gate/passkey/available": return h._json(200, {"enabled": __import__("passkey").OK})
    if method == "POST" and p in ("/api/gate/passkey/options", "/api/gate/passkey"):
        return h._passkey("/api/passkey/login/options" if p.endswith("options") else "/api/passkey/login", gate=True)
    if method == "POST" and p == "/api/gate/logout": return h._json(200, {"ok": True}, headers=[_cookie_header("", 0)])
    if method in ("GET", "HEAD") and p in GATE_FILES: return _file(h, *GATE_FILES[p])
    org = session(h)
    public = method in ("GET", "HEAD") and (p in OPEN_PUBLIC or p.startswith("/icons/"))
    if not org and not public:
        if p.startswith("/api/"): return _msg(h, 401, "locked", "Enter your access code first.")
        return h._send(302, b"", "text/plain", headers=[("Location", "/login.html")])
    if org:
        why = store.access(org)
        if why:
            if p.startswith("/api/"): return _msg(h, 403, "not_allowed", why + ". Please contact Felixa.")
            return h._send(302, b"", "text/plain", headers=[("Location", "/login.html"), _cookie_header("", 0)])
    # --- keys that live in Master: ask for one, see what is ready, fetch one (everyone of the organization gets the same key)
    if p == "/api/gate/keys" or p.startswith("/api/gate/keys/"):
        import keys
        try:
            if method == "GET" and p == "/api/gate/keys": return h._json(200, keys.status(org))
            if method == "POST" and p == "/api/gate/keys/request":
                b = _body(h); b = json.loads(b or b"{}") if isinstance(b, (bytes, bytearray)) else (b or {})
                return h._json(201, keys.request(org, str(b.get("who") or "") or org, str(b.get("source") or ""), str(b.get("note") or "")))
            m = re.fullmatch(r"/api/gate/keys/([a-z]{3,12})", p)
            if method == "GET" and m:
                k = keys.reveal(org, m.group(1))
                return h._json(200, {"key": k}) if k else _msg(h, 404, "no_key", "No key yet.")
        except ValueError as e: return _msg(h, 400, "bad", str(e))
        return _msg(h, 404, "not_found", "Not found.")
    # --- the parts of the engine the pilot needs
    if method == "GET" and p == "/api/options": return _proxy(h, "GET", target)
    if method == "POST" and p in ("/api/upload", "/api/sources/upload"):
        why = _reads_blocked(org)
        if why: return _msg(h, 403, "not_allowed", why + ". Please contact Felixa.")
        try: body = _body(h)
        except ValueError: return _msg(h, 413, "too_large", "That file is too large.")
        return _proxy(h, "POST", target, body, lambda st, d: (_add(org, d) if st < 300 else None))
    if method == "POST" and p == "/api/analyse": return _analyse(h, org, target)
    m = re.fullmatch(rf"/api/jobs/({ID})", p)
    if m and method == "GET":
        if not _owns(org, m.group(1)): return _msg(h, 404, "not_found", "There is no such job.")
        return _proxy(h, "GET", target, None, lambda st, d: _count(org, m.group(1), st, d))
    m = re.fullmatch(rf"/api/uploads/({ID})(/messages)?", p)
    if m and ((method == "GET" and m.group(2)) or (method == "DELETE" and not m.group(2))):
        if not _owns(org, m.group(1)): return _msg(h, 404, "not_found", "There is no such upload.")
        return _proxy(h, method, target)
    if method == "GET" and p == "/api/sources":
        def mine(st, d):
            if st < 300 and isinstance(d, dict) and isinstance(d.get("sources"), list):
                return {**d, "sources": [x for x in d["sources"] if isinstance(x, dict) and _owns(org, str(x.get("id", "")))]}
            return d
        return _proxy(h, "GET", target, None, mine)
    m = re.fullmatch(rf"/api/sources/({ID})(/segments|/speakers|/analyse)?", p)
    if m and m.group(1) not in ("upload", "scrape", "keys"):
        sub = m.group(2) or ""
        if (method, sub) in (("DELETE", ""), ("GET", "/segments"), ("PUT", "/speakers"), ("POST", "/analyse")):
            if not _owns(org, m.group(1)): return _msg(h, 404, "not_found", "There is no such source.")
            if sub == "/analyse":
                why = _reads_blocked(org)
                if why: return _msg(h, 403, "not_allowed", why + ". Please contact Felixa.")
                def started(st, d):
                    if st < 300 and isinstance(d, dict):
                        _add(org, d)
                        if isinstance(d.get("job_id"), str):
                            with LOCK: JOB_LABEL[d["job_id"]] = "word_rules"
                return _proxy(h, "POST", target, _body(h), started)
            try: body = _body(h) if method in ("PUT", "POST") else None
            except ValueError: return _msg(h, 413, "too_large", "That is too large.")
            return _proxy(h, method, target, body)
    # --- the app's own files
    if method in ("GET", "HEAD") and not p.startswith("/api/"): return _proxy(h, method, target)
    return _msg(h, 403, "not_in_pilot", "This part of Hermit is not part of the pilot yet.")


def _analyse(h, org, target):
    why = _reads_blocked(org)
    if why: return _msg(h, 403, "not_allowed", why + ". Please contact Felixa.")
    try: req = json.loads(_body(h) or b"{}")
    except Exception: return _msg(h, 400, "bad_request", "That request could not be read.")
    if not isinstance(req, dict) or not _owns(org, str(req.get("upload_id", ""))): return _msg(h, 404, "not_found", "There is no such upload.")
    owned = store.family_for(org)                                    # which engines this client has: Master decides, the page never does (whatever it sends in engine.family is dropped)
    if owned is None: return _msg(h, 403, "not_entitled", "Your organization has no engine switched on yet. Please contact Felixa.")
    can = engine_connector.families()                                # and which the engine computer can run
    runs = [f for f in ("hermit", "phantom") if f in can and owned in (f, "both")]
    if not runs: return _msg(h, 503, "engine_down", "The Phantom engine is not available right now. Try again in a minute.")
    family = "both" if len(runs) == 2 else runs[0]
    label, engine = engine_connector.reader_for_app()
    if store.test_readers(org):                                      # a testing organization: its people may pick the Claude login (the owner switched it on), the Hermit engine or the word rules
        pick = engine_connector.tester_reader((req.get("engine") or {}).get("key") if isinstance(req.get("engine"), dict) else None)
        if pick: label, engine = pick
    if not engine: return _msg(h, 503, "engine_down", "Reading is not available right now. Try again in a minute.")
    req["engine"] = {**engine, "family": family} if family != "hermit" else engine      # the owner's reader (or a tester's pick), whatever the page asked for; the family is the one Master assigned
    def started(st, d):
        if st < 300 and isinstance(d, dict):
            _add(org, d)
            if isinstance(d.get("job_id"), str):
                with LOCK: JOB_LABEL[d["job_id"]] = label
    return _proxy(h, "POST", target, json.dumps(req).encode(), started)


def _count(org, jid, status, data):
    """A finished job is counted once for its organization: numbers only, never text."""
    if status != 200 or not isinstance(data, dict) or data.get("state") != "done" or not isinstance(data.get("result"), dict): return None
    with LOCK:
        if jid in RECORDED: return None
        RECORDED.add(jid); label = JOB_LABEL.get(jid, "word_rules")
        if len(RECORDED) > 50000: RECORDED.clear()
    try:
        nums, extra = engine_connector.numbers_from_result(jid, data["result"])
        engine_connector.record_numbers(org, _workplace(org), label, nums, extra)
    except Exception:
        with LOCK: RECORDED.discard(jid)
    return None
