"""The gateway for the Hermit app. Customers open the app at its own address (HERMIT_APP_HOST) and type their organization's access code once; every request then runs through here
before it reaches the engine, so Felixa Master stays in charge: Pause, an ended trial and the monthly cap stop new reads, the reader is the one the owner chose (never the visitor's pick),
only the parts of the engine the pilot needs are reachable, and every finished read is counted for its organization. Standard library only; it runs inside the dashboard process (no new service, no new cost).

What a visitor can do:  open the app, upload a chat, read it, see the result, delete the upload, and read an uploaded source with the word rules.
A visitor can have one public page a minute-limited number of times read from a link (/api/sources/link). What a visitor cannot do: scrape sites, store keys, push live messages, ask the engine's other routes, or see another organization's uploads, sources or jobs.
The lock is one access code per organization (made and shown by Felixa Master). It is a pilot lock: anyone who knows the code is let in.
People an admin adds on the Members page have an account of their own: they accept an invitation, then sign in with e-mail, password and the passcode of their authenticator app, and the gateway knows who is asking."""
import base64, contextlib, hashlib, hmac, http.client, json, os, re, secrets, sqlite3, threading, time, urllib.error, urllib.parse

import auth, config, engine_connector, passkey, recordings, store, terms

COOKIE = "hg_session"
MCOOKIE = "hg_member"          # a person who signed in with an account instead of the access code: e-mail, organization, code generation, expiry, signature
MAX_MEMBERS = 200
LIFE = max(30 * 86400, min(config.SESSION_HOURS * 3600, 400 * 86400))        # the same length as Master's sign-in (HERMIT_SESSION_HOURS), 30 days at least
MAX_BODY = 100 * 1024 * 1024
GATE_FILES = {"/terms-accept.html": ("terms-accept.html", "text/html"), "/terms-accept.js": ("terms-accept.js", "text/javascript"), "/hermit-logo.png": ("hermit-logo.png", "image/png"), "/felixa-logo.webp": ("felixa-logo.webp", "image/webp"), "/terms-globe.webp": ("terms-globe.webp", "image/webp"), "/terms-name.png": ("terms-name.png", "image/png"), "/terms-name-vip.png": ("terms-name-vip.png", "image/png"), "/login.html": ("gate-login.html", "text/html"), "/gate-login.js": ("gate-login.js", "text/javascript"), "/gate-login.css": ("gate-login.css", "text/css"), "/felixa-infinity.js": ("felixa-infinity.js", "text/javascript"), "/felixa-infinity-poster.webp": ("felixa-infinity-poster.webp", "image/webp"),
              "/join.html": ("gate-join.html", "text/html"), "/gate-join.js": ("gate-join.js", "text/javascript")}
TRIAL_ROUTES = frozenset({("GET", "/api/license/config"), ("POST", "/api/license/signup"), ("POST", "/api/license/activate"), ("POST", "/api/license/member/setup"), ("POST", "/api/license/request")})
REQUEST_STATUS = re.compile(r"/api/license/request/[A-Za-z0-9-]{4,40}")        # how a request stands; answered only with the secret that came back with it
PASSKEY_ROUTES = {"/api/gate/passkey/options": "/api/passkey/login/options", "/api/gate/passkey": "/api/passkey/login",              # sign in with a passkey
                  "/api/gate/passkey/register/options": "/api/passkey/register/options", "/api/gate/passkey/register": "/api/passkey/register"}      # add one, right after typing the password
OPEN_PUBLIC = frozenset({"/manifest.webmanifest", "/sw.js", "/favicon.ico"})        # a browser asks for these without the cookie when it installs the app; they hold nothing private
HOP = {"connection", "keep-alive", "transfer-encoding", "te", "trailer", "upgrade", "proxy-authenticate", "proxy-authorization", "content-length", "content-encoding", "set-cookie", "server", "date"}
ID = r"[A-Za-z0-9_-]{4,64}"
LOCK = threading.Lock()
NOT_YET = (("/api/sources/scrape", "Reading a link is not available yet. Copy or export the chat, then upload or paste it."),          # what people meet in the app: say what to do instead
           ("/api/ocr", "Screenshots are not read yet. Upload the chat as a file, or paste its text."),
           ("/api/sources", "Live connections are not available yet. Export the chat and upload it."),
           ("/api/ingest", "Live connections are not available yet. Export the chat and upload it."))
OWN: dict[str, set] = {}          # organization -> ids (uploads, sources, jobs) it made through this gateway
JOB_LABEL: dict[str, str] = {}    # job -> the reader's name, for the numbers
RECORDED: set = set()             # jobs already counted
JOB_BILL: dict[str, tuple] = {}   # job on a paid engine -> (service, model, app), for the bill
WATCH_EVERY, WATCH_FOR = 3.0, 6 * 3600      # how often and how long a paid run is followed (seconds)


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


def make_cookie(org, gen, life=None, sid=None):
    """organization.generation.expiry.session id.signature. The session id stays the same when the cookie is renewed; Logout ends that session on the server (store.revoke_session)."""
    exp = int(time.time()) + (life or LIFE); sid = sid or secrets.token_hex(8)
    return f"{org}.{gen}.{exp}.{sid}.{_sig(org + '|' + sid, gen, exp)}"


def open_token(org):
    """A link that signs the owner in to the app as this organization. Valid for 2 minutes; made only by the owner in Felixa Master."""
    gen = store.app_code_generation(org); exp = int(time.time()) + 120
    return f"{org}.{gen}.{exp}.{_sig('open|' + org, gen, exp)}"


def _open(h, query):
    try:
        org, gen, exp, sig = (urllib.parse.parse_qs(query).get("t") or [""])[0].split(".")
        ok = int(exp) >= time.time() and hmac.compare_digest(sig, _sig("open|" + org, int(gen), int(exp))) and store.app_code_generation(org) == int(gen)
    except (ValueError, TypeError): ok = False
    if not ok: return h._send(302, b"", "text/plain", headers=[("Location", "/login.html")])
    h._send(302, b"", "text/plain", headers=[("Location", "/"), _cookie_header(make_cookie(org, int(gen)), LIFE)])


def _b64(t):
    return base64.urlsafe_b64encode(t.encode()).decode().rstrip("=")


def _unb64(t):
    return base64.urlsafe_b64decode(t + "=" * (-len(t) % 4)).decode()


def _msig(email, org, gen, exp):
    return hmac.new(config.SECRET.encode(), f"member|{email}|{org}|{gen}|{exp}".encode(), hashlib.sha256).hexdigest()


def make_member_cookie(email, org, gen, life=None, sid=None):
    exp = int(time.time()) + (life or LIFE); sid = sid or secrets.token_hex(8)
    return f"{_b64(email)}.{org}.{gen}.{exp}.{sid}.{_msig(email, org + '|' + sid, gen, exp)}"


def _legacy_sid(v):
    return "v" + hashlib.sha256(v.encode()).hexdigest()[:16]              # a cookie made before session ids existed: it is its own id


def _parse_org(v):
    """(organization, generation, expiry, session id) of an access-code cookie whose signature and expiry hold, else None. Not yet asked: the code generation or a Logout."""
    try:
        parts = v.split(".")
        if len(parts) == 4: org, gen, exp, sig = parts; sid = _legacy_sid(v); ok = hmac.compare_digest(sig, _sig(org, int(gen), int(exp)))
        elif len(parts) == 5: org, gen, exp, sid, sig = parts; ok = hmac.compare_digest(sig, _sig(org + "|" + sid, int(gen), int(exp)))
        else: return None
        return (org, int(gen), int(exp), sid) if ok and int(exp) >= time.time() else None
    except (ValueError, TypeError): return None


def _parse_member(v):
    """(e-mail, organization, generation, expiry, session id) of a member cookie whose signature and expiry hold, else None."""
    try:
        e64, rest = v.split(".", 1); email = _unb64(e64); parts = rest.split(".")
        if len(parts) == 4: org, gen, exp, sig = parts; sid = _legacy_sid(v); ok = hmac.compare_digest(sig, _msig(email, org, int(gen), int(exp)))
        elif len(parts) == 5: org, gen, exp, sid, sig = parts; ok = hmac.compare_digest(sig, _msig(email, org + "|" + sid, int(gen), int(exp)))
        else: return None
        return (email, org, int(gen), int(exp), sid) if ok and int(exp) >= time.time() else None
    except (ValueError, TypeError): return None


def _org_session(h, v):
    """The organization of a valid access-code cookie value, or None. A new code (new generation) ends every old session; so does Logout, for that session."""
    got = _parse_org(v)
    if not got: return None
    org, gen, exp, sid = got
    if store.app_code_generation(org) != gen or store.session_revoked(sid): return None
    left = exp - time.time()
    if 2 * 86400 < left < LIFE - 86400: h._gate_renew = _cookie_header(make_cookie(org, gen, None, sid), LIFE)      # used again after a day: the cookie starts over, as the same session (a short "keep me signed in" off session is left alone)
    return org


def _member_session(h, v):
    """(organization, e-mail) of a valid member cookie value, or None: the signature holds, the code has not been renewed, Logout has not ended it and the organization still has this person."""
    got = _parse_member(v)
    if not got: return None
    email, org, gen, exp, sid = got
    if store.app_code_generation(org) != gen or store.session_revoked(sid) or not store.is_member(org, email): return None
    left = exp - time.time()
    if 2 * 86400 < left < LIFE - 86400: h._gate_renew = _cookie_header(make_member_cookie(email, org, gen, None, sid), LIFE, MCOOKIE)
    return org, email


def end_sessions(h):
    """Logout: the sessions this request carries end here, on the server, so a copy of the cookie stops working too."""
    for part in (h.headers.get("Cookie") or "").split(";"):
        k, _, v = part.strip().partition("=")
        got = _parse_org(v) if k == COOKIE else _parse_member(v) if k == MCOOKIE else None
        if got: store.revoke_session(got[-1], got[-2] if k == MCOOKIE else got[2])


def who(h):
    """(organization, e-mail or None) of this request, or None when nobody is signed in. A person who signed in with an account is named, and counts only while the organization still has them.
    Somebody who typed the organization's access code is the organization itself (no e-mail), as before."""
    jar = {}
    for part in (h.headers.get("Cookie") or "").split(";"):
        k, _, v = part.strip().partition("=")
        if k in (COOKIE, MCOOKIE) and k not in jar: jar[k] = v
    if MCOOKIE in jar:
        got = _member_session(h, jar[MCOOKIE])
        if got: return got
    if COOKIE in jar:
        org = _org_session(h, jar[COOKIE])
        if org: return org, None
    return None


def session(h):
    """The organization of this request, or None. A new code (new generation) ends every old session."""
    got = who(h)
    return got[0] if got else None


def _cookie_header(value, max_age, name=COOKIE):
    return ("Set-Cookie", f"{name}={value}; Path=/; HttpOnly; SameSite=Lax" + (f"; Max-Age={max_age}" if max_age is not None else "") + ("; Secure" if config.SECURE_COOKIE else ""))


# ---- small helpers
def _ip(h):
    return h.client_ip() if hasattr(h, "client_ip") else h.client_address[0]


def _msg(h, code, key, message, headers=()):
    h._json(code, {"code": key, "message": message}, headers=headers)


def _body(h):
    n = int(h.headers.get("Content-Length") or 0)
    if n > MAX_BODY: raise ValueError("too large")
    return h.rfile.read(n) if n else b""


KEPT_PER_ORG = 50          # added files one organization keeps when the server keeps them at all (PTB_KEEP_UPLOADS=1); by default each person's device does
FULL_FILES = f"You have {KEPT_PER_ORG} files. Remove one under Database first."


def _keeping():
    return os.environ.get("PTB_KEEP_UPLOADS") == "1"


@contextlib.contextmanager
def _added_db():
    """Whose each added file is, so it is still theirs after a restart. Ids and organizations only: no name and no word of a chat."""
    c = sqlite3.connect(os.path.join(config.DATA, "added.db"), timeout=10)
    try:
        with c:
            c.execute("CREATE TABLE IF NOT EXISTS added(id TEXT PRIMARY KEY, org TEXT NOT NULL)")
            yield c
    finally:
        c.close()


def _full(org):
    if not _keeping(): return False
    with _added_db() as c: return c.execute("SELECT COUNT(*) FROM added WHERE org=?", (str(org),)).fetchone()[0] >= KEPT_PER_ORG


def _forget(ident):
    with _added_db() as c: c.execute("DELETE FROM added WHERE id=?", (ident,))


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
    kept = [(i, str(org)) for i in ids if i.startswith("up_")]
    if kept and _keeping():
        with _added_db() as c: c.executemany("INSERT OR IGNORE INTO added(id, org) VALUES(?, ?)", kept)          # the first owner stays the owner


def _owns(org, ident):
    with LOCK:
        if ident in OWN.get(org, ()): return True
    if not ident.startswith("up_"): return False          # (also the files an earlier version kept on the server: still theirs, to take to their device and to remove)
    with _added_db() as c: return c.execute("SELECT 1 FROM added WHERE id=? AND org=?", (ident, str(org))).fetchone() is not None


def _anothers(org, ident):
    """True when an added file is known to belong to another organization: its number cannot be taken by sending a file under it."""
    with LOCK:
        if any(ident in ids for other, ids in OWN.items() if other != org): return True
    with _added_db() as c: return c.execute("SELECT 1 FROM added WHERE id=? AND org<>?", (ident, str(org))).fetchone() is not None


def _reads_blocked(org):
    """The reason a new read is refused, or None: paused, trial ended, or the monthly cap reached."""
    return store.access(org) or ("The monthly cost cap is reached" if store.cap_reached(org) else None)


def _plan(org):
    if not config.LICENSE: return None
    import licensing
    return licensing.plan_of(org)


LINKS_A_MINUTE = 10
LINK_TIMES: dict[str, list] = {}     # organization -> when it asked for a link in the last minute


def _link_turn(org):
    """True when this organization may have another page fetched now."""
    now = time.time()
    with LOCK:
        recent = [t for t in LINK_TIMES.get(org, []) if now - t < 60]
        ok = len(recent) < LINKS_A_MINUTE
        LINK_TIMES[org] = recent + [now] if ok else recent
    return ok


def _not_in_plan(org, feature):
    """True when the organization's plan leaves this feature out."""
    plan = _plan(org)
    return bool(plan) and plan["features"].get(feature) is False


NOT_IN_PLAN = "This option is not part of your plan. Please ask the Felixa team."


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
    if method == "GET" and target.startswith("/icons/"):                 # the welcome film is asked for in parts (Safari plays no video without that)
        for k in ("Range", "If-Range"):
            if h.headers.get(k): hdrs[k] = h.headers[k]
    if body and "Content-Type" not in hdrs: hdrs["Content-Type"] = "application/json"      # a request the page sent with no body, filled in here: the engine refuses a body that does not say what it is
    if getattr(h, "_org", None): hdrs["X-Hermit-Org"] = urllib.parse.quote(str(h._org), safe="")      # set here only: whatever a browser sends under this name is not passed on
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
    if resp.status == 206 and resp.getheader("Content-Length"): h.send_header("Content-Length", resp.getheader("Content-Length"))      # a part of a file says how long it is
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
    h._json(200, {"ok": True, "organization": name}, headers=[_cookie_header("", 0, MCOOKIE), _cookie_header(make_cookie(org, gen, None if keep else 12 * 3600), LIFE if keep else None)])


LICENCE_LIFE = 12 * 3600          # a sign-in made from a licence: short, never renewed (it is shorter than the renewal's two days), so the licence is asked again


def _licence(h):
    """A device that already holds a licence of this organization is signed in with it, so its people are not asked for a code when the web app moves to the full copy. The licence itself is asked every
    time: a locked licence, a revoked device or a paused organization gets nothing."""
    import licensing
    if not config.LICENSE: return _msg(h, 404, "not_found", "Not found.")
    ip = _ip(h); key = f"gate|{ip}"
    if auth.blocked(key) or _all_blocked(): return _msg(h, 429, "slow_down", "Too many tries. Wait a few minutes and try again.")
    got = licensing.device_of(h)
    if not got:
        auth.fail(key); return _msg(h, 401, "no_licence", "This device has no licence that works here.")     # counted for this address only: an old token never pauses everyone's sign-in
    org, member, state = got
    why = store.access(org) or ("This licence is locked" if state in ("locked", "setup") else None)
    if why: return _msg(h, 403, "not_allowed", why + ". Please contact Felixa.")
    store.app_code(org, create=True)
    gen = store.app_code_generation(org)
    who_ = member if member and store.is_member(org, member) else None
    store.audit(who_ or "lic:" + org, "app.login", org, None)
    if who_: store.app_member_seen(org, who_)
    heads = ([_cookie_header("", 0), _cookie_header(make_member_cookie(who_, org, gen, LICENCE_LIFE), LICENCE_LIFE, MCOOKIE)] if who_
             else [_cookie_header("", 0, MCOOKIE), _cookie_header(make_cookie(org, gen, LICENCE_LIFE), LICENCE_LIFE)])
    h._json(200, {"ok": True, "organization": (store.org_names([org]) or {}).get(org, org)}, headers=heads)


def _signed_out_mark():
    """Read by the sign-in page: after Logout a device does not sign itself in again with its licence."""
    return ("Set-Cookie", "hg_out=1; Path=/; SameSite=Lax; Max-Age=2592000" + ("; Secure" if config.SECURE_COOKIE else ""))


def finish_member(h, email, remember=True, enrol=False):
    """A person with an account signs in to the Hermit page: they enter their organization (the first open one they belong to). A member is named in the cookie, so removing them ends their access at once
    and the Members page knows who is asking; a platform owner enters the Master organization as the organization itself.
    With enrol=True (they just typed their password) the answer also holds a one-time ticket, so the page can offer to add a passkey to this device."""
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
    if orgs: store.app_member_seen(org, email)
    try: store.record_event("open", "gate-" + org, "web", "", org_id=org)
    except Exception: pass
    name = (store.org_names([org]) or {}).get(org, org)
    age, life = (None, LIFE) if remember else (12 * 3600, None)         # "Keep me signed in" off: 12 hours and a cookie that goes when the browser closes
    if orgs: heads = [_cookie_header("", 0), _cookie_header(make_member_cookie(email, org, gen, age), life, MCOOKIE)]
    else: heads = [_cookie_header("", 0, MCOOKIE), _cookie_header(make_cookie(org, gen, age), life)]
    out = {"ok": True, "organization": name}
    if enrol: out["enrol"] = passkey.new_challenge("enrol", email)[0]
    h._json(200, out, headers=heads)


def _may_enrol(u):
    """May this person add a passkey on the Hermit page? Yes, unless Master would also ask them for the authenticator code at sign-in:
    a password alone must not turn into a passkey that skips that code."""
    return passkey.OK and not auth.needs_code(u)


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
    if u["totp_secret"] and not config.NO_2FA and not u["totp_off"]:   # the same rule as at Master's own sign-in: the passcode of the authenticator app comes next
        return h._json(200, {"step": "code", "ticket": auth.make_ticket(email)})
    auth.clear(key)
    return finish_member(h, email, b.get("remember") is not False, enrol=_may_enrol(u))


def _signin_code(h):
    """The second step: the 6-digit passcode of the person's authenticator app, with the ticket the password step gave."""
    ip = _ip(h)
    try: b = _small(h)
    except ValueError: b = {}
    email = auth.read_ticket(str(b.get("ticket", "")))
    if not email: return _msg(h, 401, "again", "Sign in again.")
    key = f"gatecode|{ip}|{email}"
    if auth.blocked(key) or _all_blocked(): return _msg(h, 429, "slow_down", "Too many tries. Wait a few minutes and try again.")
    u = store.get_owner(email)
    c = auth.check_totp(u["totp_secret"], str(b.get("code", "")), u["totp_last"]) if u and u["totp_secret"] else None
    if c is None:
        auth.fail(key); _all_fail(); return _msg(h, 401, "bad_passcode", "That passcode is not right.")
    store.set_totp_last(email, c); auth.clear(key); auth.clear(f"gatepw|{ip}")
    return finish_member(h, email, b.get("remember") is not False)


# ---- an invitation from the Members page: the person opens the link, chooses a password and adds the app to their authenticator
def _invite_info(h, p):
    key = f"join|{_ip(h)}"
    if auth.blocked(key): return _msg(h, 429, "slow_down", "Too many tries. Wait a few minutes and try again.")
    inv = store.read_invite(auth.token_hash(p.rsplit("/", 1)[-1]))
    if not inv: auth.fail(key); return _msg(h, 404, "gone", "This invitation is not valid any more.")
    h._json(200, {"email": inv["email"], "organization": inv["org_name"], "min_password": config.MIN_PASSWORD})


def _accept(h):
    key = f"join|{_ip(h)}"
    if auth.blocked(key): return _msg(h, 429, "slow_down", "Too many tries. Wait a few minutes and try again.")
    try: b = _small(h)
    except ValueError: b = {}
    tok = str(b.get("token", "")); pw = str(b.get("password", "")); th = auth.token_hash(tok)
    if len(pw) < config.MIN_PASSWORD or len(pw) > 200: return _msg(h, 400, "short_password", f"Use a password of at least {config.MIN_PASSWORD} characters.")
    inv = store.read_invite(th)
    if not inv: auth.fail(key); return _msg(h, 404, "gone", "This invitation is not valid any more.")
    secret = None if config.NO_2FA else auth.new_totp_secret()
    try: email = store.accept_invite(th, auth.hash_password(pw), secret)
    except sqlite3.IntegrityError: return _msg(h, 409, "has_account", "That e-mail address already has an account. Sign in with it.")
    if not email: return _msg(h, 404, "gone", "This invitation is not valid any more.")
    store.audit(email, "member.accept", inv["org_id"], None)
    out = {"ok": True, "email": email, "organization": inv["org_name"]}
    if secret: out.update(secret=secret, uri=f"otpauth://totp/Felixa%20Hermit:{email}?secret={secret}&issuer=Felixa%20Hermit")
    h._json(200, out)


# ---- the Members page of the app
EMAIL = re.compile(r"[^@\s]{1,64}@[^@\s]{1,200}")                       # the same rule as Master's invitation route
ENV_ID = re.compile(r"[A-Za-z0-9_.:-]{1,64}")
ADMINS_ONLY = "Only an admin can add or change an admin."


def _small(h, limit=20000):
    n = int(h.headers.get("Content-Length") or 0)
    if n > limit: raise ValueError("too large")
    try: b = json.loads(h.rfile.read(n)) if n else {}
    except Exception: b = {}
    return b if isinstance(b, dict) else {}


def _envs(v, role):
    """'all' for an Admin (and when asked for), else the list of environment ids; None when there is no usable list."""
    if role == "Admin" or v == "all": return "all"
    if isinstance(v, list) and 1 <= len(v) <= 50 and all(isinstance(x, str) and ENV_ID.fullmatch(x) for x in v): return list(dict.fromkeys(v))
    return None


def _person(org, email):
    return next((m for m in store.app_members(org) if m["email"] == email), None)


def _members(h, method, p, org, actor):
    """Everybody signed in may read the list. Changing it is for somebody who typed the organization's access code and for a member who is an admin (the Master role decides, never the page).
    The access code is a shared pilot lock, so it never makes an admin: only an admin gives, changes or removes the Admin role, and only an admin adds a person who already has an account (of another organization, say)."""
    boss = actor is not None and store.member_role(org, actor) == "admin"
    admin = actor is None or boss
    if method == "GET" and p == "/api/gate/members":
        return h._json(200, {"members": store.app_members(org), "can_manage": admin, "can_admin": boss, "you": actor, "passcode": not config.NO_2FA})
    if method != "POST" or p not in ("/api/gate/members", "/api/gate/members/update", "/api/gate/members/remove", "/api/gate/members/invite"):
        return _msg(h, 404, "not_found", "Not found.")
    if not admin: return _msg(h, 403, "admins_only", "Only an admin can change the members.")
    try: b = _small(h)
    except ValueError: return _msg(h, 413, "too_large", "That is too large.")
    by = actor or "app:" + org
    email = str(b.get("email", "")).strip().lower()
    if not EMAIL.fullmatch(email): return _msg(h, 400, "bad_email", "Enter their email, so the invitation can be sent.")
    mine = {"hours": 72, "passcode": not config.NO_2FA}
    if p == "/api/gate/members":
        name = " ".join(str(b.get("name", "")).split())[:80]
        if len(name) < 2: return _msg(h, 400, "bad_name", "Enter a name.")
        role = str(b.get("role", ""))
        if role not in store.APP_ROLES: return _msg(h, 400, "bad_role", "Pick a role.")
        if role == "Admin" and not boss: return _msg(h, 403, "admins_only", ADMINS_ONLY)
        envs = _envs(b.get("envs"), role)
        if envs is None: return _msg(h, 400, "bad_envs", "Pick at least one environment.")
        if store.is_member(org, email): return _msg(h, 409, "already", "That person is already a member.")
        if not boss and store.get_owner(email): return _msg(h, 409, "has_account", "That e-mail address already has an account. An admin has to add them.")
        if len(store.app_members(org)) >= MAX_MEMBERS: return _msg(h, 400, "full", "That is as many people as one workplace can hold for now.")
        try: store.revoke_invite(org, email)                           # an older invitation to the same address stops working: only the newest link does
        except LookupError: pass
        tok = auth.new_token()
        try: res = store.create_invite(email, org, "admin" if role == "Admin" else "viewer", auth.token_hash(tok))
        except ValueError as e: return _msg(h, 400, "bad", str(e))
        store.app_member_put(org, email, name, role, envs); store.audit(by, "member.add", org, email)
        return h._json(200, {**mine, "member": _person(org, email), "existing": res == "existing", "link": None if res == "existing" else "/join.html?token=" + tok})
    cur = _person(org, email)
    if not cur: return _msg(h, 404, "not_found", "There is no such member.")
    if cur["role"] == "Admin" and not boss: return _msg(h, 403, "admins_only", ADMINS_ONLY)
    if p == "/api/gate/members/remove":
        try: store.app_member_remove(org, email)
        except LookupError: return _msg(h, 404, "not_found", "There is no such member.")
        except ValueError as e: return _msg(h, 400, "bad", str(e))
        store.audit(by, "member.remove", org, email)
        return h._json(200, {"ok": True})
    if p == "/api/gate/members/invite":                                # a new link for somebody who has not accepted: the old one stops working
        if cur["status"] != "invited": return _msg(h, 409, "joined", "They have already joined.")
        try: store.revoke_invite(org, email)
        except LookupError: pass
        tok = auth.new_token()
        try: res = store.create_invite(email, org, "admin" if cur["role"] == "Admin" else "viewer", auth.token_hash(tok))
        except ValueError as e: return _msg(h, 400, "bad", str(e))
        store.audit(by, "member.invite", org, email)
        return h._json(200, {**mine, "member": _person(org, email), "existing": res == "existing", "link": None if res == "existing" else "/join.html?token=" + tok})
    role = b.get("role"); role = None if role is None else str(role)         # update: a new role and/or new environments
    if role is not None and role not in store.APP_ROLES: return _msg(h, 400, "bad_role", "Pick a role.")
    if role == "Admin" and not boss: return _msg(h, 403, "admins_only", ADMINS_ONLY)
    envs = None
    if "envs" in b:
        envs = _envs(b.get("envs"), role or cur["role"])
        if envs is None: return _msg(h, 400, "bad_envs", "Pick at least one environment.")
    if role is None and envs is None: return _msg(h, 400, "nothing", "Nothing to change.")
    try: store.app_member_update(org, email, role, envs)
    except LookupError: return _msg(h, 404, "not_found", "There is no such member.")
    except ValueError as e: return _msg(h, 400, "bad", str(e))
    store.audit(by, "member.update", org, email)
    return h._json(200, {"member": _person(org, email)})


def _file(h, name, ctype):
    try:
        with open(os.path.join(config.ROOT, "web", name), "rb") as f: body = f.read()
    except OSError: return h._send(404, b"Not found", "text/plain")
    h._send(200, body, ctype)


def _may_share(org) -> bool:
    """May this organization's people share chats for training? Every app offers it, VIP too, unless Master switched teaching off in the plan."""
    plan = _plan(org) or {}
    return config.CONTRIBUTE and (plan.get("features") or {}).get("teach") is not False


def _terms(h, method, org, actor):
    """The accept screen's two calls: what to show, and "Accept and Continue"."""
    training = True                                  # the first-run screen always has every box; whether chats can then be sent is still _may_share
    if method == "GET": return h._json(200, terms.state(h, actor, "hermit", "api/gate/logout", training=training))
    if method != "POST": return _msg(h, 404, "not_found", "Not found.")
    import licensing
    if licensing._too_many(h, "terms", 30): h.close_connection = True; return _msg(h, 429, "slow_down", "Too many tries. Try again later.")
    try: b = _small(h)
    except ValueError: h.close_connection = True; return _msg(h, 413, "too_large", "That is too large.")
    status, out, heads = terms.accept(h, b, actor, org, training=training, install=True)
    if status != 200: return _msg(h, status, "terms", out["error"])
    store.audit(actor or "app:" + org, "terms.accept", org, None)
    h._json(200, out, headers=heads)


# ---- the routes a customer may use
def handle(h):
    method = h.command; parts = urllib.parse.urlsplit(h.path); p = urllib.parse.unquote(parts.path); target = parts.path + (("?" + parts.query) if parts.query else "")
    if method == "GET" and p == "/__open": return _open(h, parts.query)
    if method in ("GET", "HEAD") and terms.public(h, p): return      # the agreement and the policies are open to everyone
    if method == "GET" and p == "/api/gate/terms-text": return h._json(200, terms.wording("hermit"))
    if method == "POST" and p == "/api/gate/login": return _login(h)
    if method == "POST" and p == "/api/gate/licence": return _licence(h)
    if config.LICENSE and ((method, p) in TRIAL_ROUTES or (method == "GET" and REQUEST_STATUS.fullmatch(p))):   # the free trial and "Request access" of the sign-in page: Master's own licence routes, with their own limits
        import licensing
        return (licensing.get if method == "GET" else licensing.post)(h, p)
    if method == "POST" and p == "/api/gate/signin": return _signin(h)
    if method == "POST" and p == "/api/gate/signin/code": return _signin_code(h)
    if method == "GET" and p.startswith("/api/gate/invite/"): return _invite_info(h, p)
    if method == "POST" and p == "/api/gate/accept": return _accept(h)
    if method == "POST" and p == "/api/gate/forgot": return h._forgot()
    if method == "GET" and p == "/api/gate/passkey/available": return h._json(200, {"enabled": passkey.OK})
    if method == "POST" and p in PASSKEY_ROUTES: return h._passkey(PASSKEY_ROUTES[p], gate=True)
    if method == "POST" and p == "/api/gate/logout":
        end_sessions(h)
        return h._json(200, {"ok": True}, headers=[_cookie_header("", 0, MCOOKIE), _cookie_header("", 0), _signed_out_mark()])
    if method in ("GET", "HEAD") and p in GATE_FILES: return _file(h, *GATE_FILES[p])
    got = who(h); org, actor = got if got else (None, None)
    h._org = org
    if method == "GET" and p == "/api/gate/session":              # is this browser signed in? Asked before the organization's state, so a paused organization or an ended trial is still "signed in" (the Login/Logout row of the app)
        if not org: return _msg(h, 401, "locked", "Enter your access code first.")
        return h._json(200, {"in": True, "you": actor, "blocked": store.access(org), "space": hashlib.sha256(("hermit-space:" + str(org)).encode()).hexdigest()[:16]})          # `space`: the app keeps one organization's folders apart from another's in a browser
    public = method in ("GET", "HEAD") and (p in OPEN_PUBLIC or p.startswith("/icons/"))
    if not org and not public:
        if p.startswith("/api/"): return _msg(h, 401, "locked", "Enter your access code first.")
        q = urllib.parse.parse_qs(parts.query)               # the website's "Free Trial" button (?start=1 or ?trial=1): the sign-in page opens the trial
        wants = p in ("/", "/index.html") and "1" in q.get("start", []) + q.get("trial", [])
        join = p in ("/", "/index.html") and "1" in q.get("join", [])          # the link in a VIP welcome mail: straight to the code box
        return h._send(302, b"", "text/plain", headers=[("Location", "/login.html?trial=1" if wants else "/login.html?join=1" if join else "/login.html")])
    if org:
        why = store.access(org)
        if why:
            if p.startswith("/api/"): return _msg(h, 403, "not_allowed", why + ". Please contact Felixa.")
            return h._send(302, b"", "text/plain", headers=[("Location", "/login.html"), _cookie_header("", 0)])
    # --- the agreement: nobody gets further than the accept screen until the current version is accepted
    if org and terms.active():
        if p == "/api/terms": return _terms(h, method, org, actor)
        if not public and terms.needed(h, actor):
            if p.startswith("/api/"): h.close_connection = True; return _msg(h, 403, "terms_required", "Accept the terms to continue.")
            if method in ("GET", "HEAD") and (p == "/" or re.fullmatch(r"/[^/]+\.html", p)): return h._send(302, b"", "text/plain", headers=[("Location", "terms-accept.html")])
    if p == "/api/terms" and method == "GET": return h._json(200, {"needed": False})
    if p == "/api/gate/usage" and method == "GET":                   # the app's Usage page: this organization's own numbers, for its admins
        if not org: return _msg(h, 401, "locked", "Enter your access code first.")
        if actor and store.member_role(org, actor) == "viewer": return _msg(h, 403, "admins_only", "Only an admin can see usage.")
        return h._json(200, _usage_of(org))
    if p == "/api/gate/sharing" and method == "GET":                 # where the app sends a chat its person agreed to share: this server, or nowhere
        return h._json(200, {"master_url": config.PUBLIC_URL if org and _may_share(org) else None})
    if p == "/api/gate/recordings" and method == "POST" and (_plan(org) or {}).get("features", {}).get("record") is False:
        h.close_connection = True                                   # the sound is not read: it must not be taken for the next request
        return _msg(h, 403, "not_in_plan", "Recording is part of Felixa VIP.")
    if p == "/api/gate/recordings" or p.startswith("/api/gate/recordings/"): return recordings.handle(h, method, p, org, actor)      # voice recordings saved in the app, kept for every device
    # --- the Members page of the app
    if p == "/api/gate/members" or p.startswith("/api/gate/members/"): return _members(h, method, p, org, actor)
    # --- which products the organization has (the Hermit app draws its Hermit and Phantom tabs from this), a request for one it lacks, and a code that switches it on
    if p in ("/api/gate/products", "/api/gate/products/request", "/api/gate/products/code"):
        import product_requests
        try:
            if method == "GET" and p == "/api/gate/products": return h._json(200, product_requests.status(org))
            if method == "POST" and p == "/api/gate/products/request":
                b = _body(h); b = json.loads(b or b"{}") if isinstance(b, (bytes, bytearray)) else (b or {})
                return h._json(201, product_requests.request(org, str(actor or org), str((b or {}).get("product") or "")))
            if method == "POST" and p == "/api/gate/products/code":        # a code from the owner switches the product on at once (licensing.redeem_product_code)
                import licensing
                b = _body(h); b = json.loads(b or b"{}") if isinstance(b, (bytes, bytearray)) else (b or {})
                if not isinstance(b, dict): raise ValueError("Send the code as a JSON object.")
                st, d = licensing.redeem_product_code(h, org, str(actor or org), str(b.get("product") or ""), b.get("code"))
                return h._json(200, d) if st == 200 else _msg(h, st, "too_many" if st == 429 else "bad_code", d["error"])
        except ValueError as e: return _msg(h, 400, "bad", str(e))
        return _msg(h, 404, "not_found", "Not found.")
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
    # --- a source, feature or connection that is not there yet: it goes to Master
    if method == "POST" and p == "/api/gate/wish":
        import licensing
        b = _body(h); b = json.loads(b or b"{}") if isinstance(b, (bytes, bytearray)) else (b or {})
        text = licensing.wish_text(b.get("text")) if isinstance(b, dict) else None
        if not text: return _msg(h, 400, "bad", "Say what you need, in one short line.")
        if licensing._too_many(h, "wish", licensing.WISH_PER_HOUR): return _msg(h, 429, "too_many", "Too many tries. Try again later.")
        with licensing._db(immediate=True) as c:
            licensing.wish(c, org, str(actor or org), "hermit", text)
        return h._json(201, {"ok": True})
    if p == "/api/gate/consent" and method in ("GET", "POST") and config.LICENSE:       # the agreements of this account: asked once by the Wizard page when an older account has none on record
        import licensing
        if method == "GET":
            with licensing._db() as c: return h._json(200, licensing.consent_state(c, org))
        b = _body(h); b = json.loads(b or b"{}") if isinstance(b, (bytes, bytearray)) else (b or {})
        with licensing._db(immediate=True) as c:
            got = licensing.record_consents(c, org, b if isinstance(b, dict) else {})
        return h._json(200, got) if got else _msg(h, 400, "bad", "Agree to the terms and to the AI reading first.")
    if method == "GET" and p == "/api/gate/plan": return h._json(200, {"plan": _plan(org)})      # the app hides what the plan leaves out; the server refuses it anyway
    # --- the parts of the engine the pilot needs
    if method == "GET" and p == "/api/options":
        def mine(st, d):                                             # who reads is chosen by a testing organization only; for everyone else the page shows no choice (`may_pick`)
            if st != 200 or not isinstance(d, dict): return None
            testing = _testing(org)
            if testing:          # a login that is switched off or not signed in is not offered, so the page never shows a choice that is then dropped
                for e in d.get("engines") or []:
                    if isinstance(e, dict) and e.get("key") in ("claude_cli", "codex_cli") and e.get("available") and not engine_connector.tester_reader(e["key"]): e["available"] = False
            return {**d, "may_pick": testing, "choices": engine_connector.paid_choices(org, d.get("engines")), "hosted": True}          # `choices`: the paid engines this organization may pick; `hosted`: reading happens on Felixa's server
        return _proxy(h, "GET", target, None, mine)
    if method == "POST" and p in ("/api/upload", "/api/sources/upload"):
        why = _reads_blocked(org)
        if why: return _msg(h, 403, "not_allowed", why + ". Please contact Felixa.")
        if _not_in_plan(org, "upload"): return _msg(h, 403, "not_in_plan", NOT_IN_PLAN)
        if p == "/api/sources/upload" and _full(org): h.close_connection = True; return _msg(h, 409, "too_many", FULL_FILES)
        try: body = _body(h)
        except ValueError: return _msg(h, 413, "too_large", "That file is too large.")
        return _proxy(h, "POST", target, body, lambda st, d: (_add(org, d) if st < 300 else None))
    if method == "POST" and p == "/api/sources/link":           # the engine fetches one public page (linkfetch.py refuses private addresses) into a source of this organization
        why = _reads_blocked(org)
        if why: return _msg(h, 403, "not_allowed", why + ". Please contact Felixa.")
        if _not_in_plan(org, "upload"): return _msg(h, 403, "not_in_plan", NOT_IN_PLAN)
        if _full(org): h.close_connection = True; return _msg(h, 409, "too_many", FULL_FILES)
        if not _link_turn(org): return _msg(h, 429, "slow_down", "That is many links at once. Try again in a minute.")
        try: body = _body(h)
        except ValueError: return _msg(h, 413, "too_large", "That is too large.")
        return _proxy(h, "POST", target, body, lambda st, d: (_add(org, d) if st < 300 else None))
    if method == "POST" and p == "/api/sources/restore":        # a file the server no longer holds, sent again by the device that kept it
        why = _reads_blocked(org)
        if why: h.close_connection = True; return _msg(h, 403, "not_allowed", why + ". Please contact Felixa.")
        if _not_in_plan(org, "upload"): h.close_connection = True; return _msg(h, 403, "not_in_plan", NOT_IN_PLAN)
        try:
            body = _body(h); ident = json.loads(body)["id"]
        except ValueError: return _msg(h, 413, "too_large", "That is too large.")
        except (KeyError, TypeError): return _msg(h, 400, "bad_request", "That request could not be read.")
        if not (isinstance(ident, str) and re.fullmatch(r"up_[0-9a-f]{12}", ident)) or _anothers(org, ident): return _msg(h, 409, "not_yours", "That file could not be added again.")
        return _proxy(h, "POST", target, body, lambda st, d: (_add(org, d) if st < 300 else None))
    if method == "POST" and p == "/api/analyse": return _analyse(h, org, target)
    if method == "POST" and p in ("/api/parents/record", "/api/parents/read"):        # Parent ID records: the engine seals and opens them, the device keeps them (engine parents.py)
        if actor and store.member_role(org, actor) == "viewer": h.close_connection = True; return _msg(h, 403, "admins_only", "Only an admin can work with these records.")
        try: body = _body(h)
        except ValueError: return _msg(h, 413, "too_large", "That is too large.")
        return _proxy(h, "POST", target, body)
    if method == "POST" and p == "/api/live/read": return _live_read(h, org, target)
    if method == "POST" and p == "/api/ai/read": return _ai_read(h, org, target)
    m = re.fullmatch(rf"/api/jobs/({ID})/alongside", p)                                # what only Ollama marked (a testing organization's run)
    if m and method == "GET":
        if not _owns(org, m.group(1)): return _msg(h, 404, "not_found", "There is no such job.")
        return _proxy(h, "GET", target)
    m = re.fullmatch(rf"/api/jobs/({ID})", p)
    if m and method == "GET":
        if not _owns(org, m.group(1)): return _msg(h, 404, "not_found", "There is no such job.")
        return _proxy(h, "GET", target, None, lambda st, d: _count(org, m.group(1), st, d))
    m = re.fullmatch(rf"/api/jobs/({ID})/phantom/([A-Za-z0-9_/-]{{0,80}})", p)               # Phantom's own result pages of a job (the engine draws them; the frame in the app shows them): only for the organization that made the job
    if m and method == "GET":
        if not _owns(org, m.group(1)): return _msg(h, 404, "not_found", "There is no such job.")
        return _proxy(h, "GET", target)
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
    m = re.fullmatch(rf"/api/sources/({ID})(/segments|/speakers|/analyse|/copy)?", p)
    if m and m.group(1) not in ("upload", "scrape", "keys", "link", "restore"):
        sub = m.group(2) or ""
        if (method, sub) in (("DELETE", ""), ("GET", "/segments"), ("GET", "/copy"), ("PUT", "/speakers"), ("POST", "/analyse")):
            if not _owns(org, m.group(1)): return _msg(h, 404, "not_found", "There is no such source.")
            if sub == "/analyse":
                why = _reads_blocked(org)
                if why: return _msg(h, 403, "not_allowed", why + ". Please contact Felixa.")
                try: req = json.loads(_body(h) or b"{}")
                except Exception: return _msg(h, 400, "bad_request", "That request could not be read.")
                if not isinstance(req, dict): return _msg(h, 400, "bad_request", "That request could not be read.")
                return _read(h, org, target, req)
            try: body = _body(h) if method in ("PUT", "POST") else None
            except ValueError: return _msg(h, 413, "too_large", "That is too large.")
            gone = (lambda st, d: _forget(m.group(1)) if st < 300 else None) if method == "DELETE" else None
            return _proxy(h, method, target, body, gone)
    # --- the app's own files
    if method in ("GET", "HEAD") and not p.startswith("/api/"): return _proxy(h, method, target)
    return _msg(h, 403, "not_in_pilot", next((why for start, why in NOT_YET if p == start or p.startswith(start + "/")), "This part of Hermit is not part of the pilot yet."))


def _live_read(h, org, target):
    """The live Radar of a recording: nothing is billed and no analysis of the plan is taken. It is part of recording (Felixa VIP), and an organization gets only the engines it has.
    With "ai": true the page asks for an AI reading as well: the same readers as a full analysis (the testing organization's Claude or OpenAI login, else the engine's own Hermit engine), never a key-based API."""
    why = _reads_blocked(org)
    if why: return _msg(h, 403, "not_allowed", why + ". Please contact Felixa.")
    if (_plan(org) or {}).get("features", {}).get("record") is False or _not_in_plan(org, "analysis"): return _msg(h, 403, "not_in_plan", NOT_IN_PLAN)
    try: req = json.loads(_body(h) or b"{}")
    except Exception: return _msg(h, 400, "bad_request", "That request could not be read.")
    owned = store.family_for(org)
    if not isinstance(req, dict) or req.get("engine") not in ("hermit", "phantom") or owned not in (req.get("engine"), "both"):
        return _msg(h, 403, "not_entitled", "That engine is not switched on for your organization.")
    wish = req.pop("ai", None)                                      # the page never names the reader itself
    if wish and req["engine"] == "hermit":
        engine = _live_reader(org)
        if not engine: return h._json(200, {"ai": None})
        if not _live_turn(org): return _msg(h, 429, "slow_down", "Still reading the last lines.")
        label = next((k for k, v in engine_connector.KEYS.items() if v == engine.get("key")), "")
        if label: store.record_live_read(org, label, len(req.get("messages") or []))
        req["ai"] = engine
    return _proxy(h, "POST", target, json.dumps(req).encode())


def _testing(org):
    """A testing organization (the owner's tick), and for now every Wizard account: they are read by the Claude or OpenAI login when the owner switched it on."""
    if store.test_readers(org) or (_plan(org) or {}).get("brand") == "wizard": return True
    if not config.LICENSE: return False
    import licensing
    return licensing.owner_org(org)                    # the owner's own account is the master account: it picks the reader like a testing organization


def _live_reader(org):
    """The AI that reads a live conversation, or None. A testing organization: the Claude login, else the OpenAI login (each only when the owner switched it on and it is signed in). Anyone else: the Hermit engine when a
    full analysis would use it. "Tension signals" (the owner's definition of T) are on when the plan has them."""
    engine = None
    if _testing(org):
        for key in ("claude_cli", "codex_cli"):
            pick = engine_connector.tester_reader(key)
            if pick: engine = pick[1]; break
    if not engine:
        _, engine = engine_connector.reader_for_app()
    if not engine or engine.get("reader") != "hermit": return None
    wizard = (_plan(org) or {}).get("brand") == "wizard"                  # Wizard's tone words (Upset, Sarcastic, ...) are its core, whatever the plan limits
    return engine if _not_in_plan(org, "tension") and not wizard else {**engine, "tension_layer": True}


def _ai_read(h, org, target):
    """The Check step of an Environment: one AI answer about the pasted pages of a place (never a chat). The server picks the reader, as for an analysis; nothing is billed."""
    why = _reads_blocked(org)
    if why: return _msg(h, 403, "not_allowed", why + ". Please contact Felixa.")
    if _not_in_plan(org, "analysis"): return _msg(h, 403, "not_in_plan", NOT_IN_PLAN)
    try: req = json.loads(_body(h) or b"{}")
    except Exception: req = None
    if not isinstance(req, dict) or not isinstance(req.get("prompt"), str): return _msg(h, 400, "bad_request", "That request could not be read.")
    engine = None
    if _testing(org):                                     # a testing organization: the Claude or OpenAI login the owner switched on
        for key in ("claude_cli", "codex_cli"):
            pick = engine_connector.tester_reader(key)
            if pick: engine = pick[1]; break
    if not engine:
        _, engine = engine_connector.reader_for_app()
    if not engine or engine.get("key") == "rules": return _msg(h, 409, "no_ai", "AI reading is not switched on yet. Please contact Felixa.")
    body = {"prompt": req["prompt"], "engine": {k: v for k, v in engine.items() if k in ("key", "model", "consent_cloud")}}
    return _proxy(h, "POST", target, json.dumps(body).encode())


def _usage_of(org):
    got = store.org_usage(org)
    if not store.test_readers(org):                                  # tokens and prices are the owner's business: a customer sees what ran and how often
        for k in ("tokens_in", "tokens_out", "cost", "currency"): got.pop(k, None)
        for r in got["runs"]:
            for k in ("tokens_in", "tokens_out", "cost"): r.pop(k, None)
    return got


LIVE_AI_EVERY = 20                                                  # seconds between two AI readings of one organization
_LIVE_AI: dict = {}
def _live_turn(org):
    now = time.time()
    with LOCK:
        if now - _LIVE_AI.get(org, 0) < LIVE_AI_EVERY: return False
        _LIVE_AI[org] = now
    return True


def _analyse(h, org, target):
    why = _reads_blocked(org)
    if why: return _msg(h, 403, "not_allowed", why + ". Please contact Felixa.")
    try: req = json.loads(_body(h) or b"{}")
    except Exception: return _msg(h, 400, "bad_request", "That request could not be read.")
    if not isinstance(req, dict) or not _owns(org, str(req.get("upload_id", ""))): return _msg(h, 404, "not_found", "There is no such upload.")
    return _read(h, org, target, req)


def _read(h, org, target, req):
    """Starts one reading, for an uploaded file and for a source of the Analytics window alike: the same engine family, the same rule for who reads, the same plan limits, the same counting and the same billing."""
    if _not_in_plan(org, "analysis"): return _msg(h, 403, "not_in_plan", NOT_IN_PLAN)
    owned = store.family_for(org)                                    # which engines this client has: Master decides, the page never does (whatever it sends in engine.family is dropped)
    if owned is None: return _msg(h, 403, "not_entitled", "Your organization has no engine switched on yet. Please contact Felixa.")
    can = engine_connector.families()                                # and which the engine computer can run
    runs = [f for f in ("hermit", "phantom") if f in can and owned in (f, "both")]
    if not runs: return _msg(h, 503, "engine_down", "The Phantom engine is not available right now. Try again in a minute.")
    family = "both" if len(runs) == 2 else runs[0]
    door = req.pop("wizard", None) is True
    wiz = (_plan(org) or {}).get("brand") == "wizard" or door          # Wizard (a personal account, or the Wizard door of a testing organization): the Claude login, never the word rules
    asked, second = req.pop("engine", None), req.pop("alongside", None)              # Ollama beside the Claude login: only a testing organization's pick can ask for it
    asked = asked if isinstance(asked, dict) else {}
    service = None
    if asked.get("key") in ("anthropic", "openai"):                  # a paid engine: only one the owner ticked for this organization, and only with the tick that the text leaves for that provider
        if asked.get("consent_cloud") is not True: return _msg(h, 400, "consent_required", "Confirm that your chat may be sent to the engine's provider first.")
        pick = engine_connector.paid_pick(org, asked.get("key"), asked.get("model"))
        if not pick: return _msg(h, 403, "engine_not_yours", "That engine is not available for your organization. Pick another one.")          # never read with something else than what was asked and priced
        label, engine, service = pick
    else:
        label, engine = engine_connector.reader_for_app()
        if _testing(org):                                  # a testing organization: its people may pick the Claude or OpenAI login (the owner switched it on), the Hermit engine or the word rules
            pick = engine_connector.tester_reader((asked.get("key") if asked.get("key") in ("claude_cli", "codex_cli", "ollama") else "claude_cli") if wiz else asked.get("key"), asked.get("model"))          # Wizard: the Claude login unless the tester picked the Hermit engine in the app; never the word rules
            if pick:
                label, engine = pick
                if wiz and engine.get("key") == "claude_cli" and engine.get("model"): engine = {**engine, "tracks_model": engine["model"]}          # Wizard reads the Tracks with the model it chose, so Faster is faster all the way
                if second == "ollama" and engine["key"] == "claude_cli": req["alongside"] = "ollama"
    if not engine: return _msg(h, 503, "engine_down", "Reading is not available right now. Try again in a minute.")
    if engine.get("key") == "rules" and wiz: return _msg(h, 503, "engine_down", "Reading is not available right now. Try again in a minute.")
    if asked.get("tension_layer") is True and engine.get("reader") == "hermit" and not _not_in_plan(org, "tension"):      # "Tension signals: On": only the AI reader can do it, and only when the plan has it
        engine = {**engine, "tension_layer": True}
    if req.get("mood") and (_not_in_plan(org, "sentiment") or not wiz): req.pop("mood")          # the mood pass is Wizard's, and only while Master leaves Sentiment on for the account
    req["engine"] = {**engine, "family": family} if family != "hermit" else engine      # the owner's reader (or the person's allowed pick), whatever the page asked for; the family is the one Master assigned
    ref, accepted = None, []
    if config.LICENSE:                                               # one analysis of the plan is taken here and given back when the engine does not start it
        import licensing
        ref = "gw-" + secrets.token_hex(8)
        full = licensing.take_use(org, ref)
        if full:
            window = {"week": "weekly", "month": "monthly", "year": "yearly"}[full[0]]
            return _msg(h, 403, "plan_limit", f"Your plan's {window} limit of {full[1]} {'analysis' if full[1] == 1 else 'analyses'} is used up. Please ask the Felixa team.")
    def started(st, d):
        if st < 300 and isinstance(d, dict) and isinstance(d.get("job_id"), str): accepted.append(True)
        if st < 300 and isinstance(d, dict):
            _add(org, d)
            if isinstance(d.get("job_id"), str):
                jid = d["job_id"]
                with LOCK:
                    JOB_LABEL[jid] = label
                    if service: JOB_BILL[jid] = (service, engine["model"], "phantom" if family == "phantom" else "hermit")
                if service: threading.Thread(target=_watch, args=(org, jid), daemon=True, name="bill-" + jid[:8]).start()
    try:
        return _proxy(h, "POST", target, json.dumps(req).encode(), started)
    finally:
        if ref and not accepted: licensing.give_back(org, ref)


def _watch(org, jid):
    """A run on a paid engine is followed to its end by the server itself, so it is counted and billed even when the page is closed."""
    end = time.time() + WATCH_FOR
    while time.time() < end:
        time.sleep(WATCH_EVERY)
        try: data = engine_connector._get(f"/api/jobs/{jid}", 10)
        except urllib.error.HTTPError as e:
            if e.code == 404: return                              # stopped or forgotten: there is nothing left to count
            continue
        except Exception: continue
        if data.get("state") == "running": continue
        _count(org, jid, 200, data)
        return


def _count(org, jid, status, data):
    """A finished job is counted once for its organization: numbers only, never text."""
    if status != 200 or not isinstance(data, dict) or data.get("state") != "done" or not isinstance(data.get("result"), dict): return None
    with LOCK:
        if jid in RECORDED: return None
        RECORDED.add(jid); label = JOB_LABEL.get(jid, "word_rules")
        if len(RECORDED) > 50000: RECORDED.clear()
    try:
        res = data["result"]; nums, extra = engine_connector.numbers_from_result(jid, res)
        family = res.get("family") or "hermit"; ph = res.get("phantom") if isinstance(res.get("phantom"), dict) else {}
        if family != "phantom": engine_connector.record_numbers(org, _workplace(org), label, nums, extra)                  # a Phantom-only client has no Hermit run: the word-rule shell is not counted as one
        if family in ("phantom", "both") and ph.get("status") == "complete":                                               # the Phantom engine's own run, counted under Phantom
            seen = {**nums, "chats": int(ph.get("read") or 0), "low": 0, "medium": 0, "high": 0, "held": int(ph.get("set_aside") or 0)}
            engine_connector.record_numbers(org, _workplace(org), label, seen, {"conflict": 0, "disagreement": 0, "peak_stage": 0, "resolved": 0}, app="phantom")      # Hermit's escalation numbers are not Phantom's
        bill = JOB_BILL.get(jid); used = data.get("usage")
        if bill and isinstance(used, dict) and (used.get("tokens_in") or used.get("tokens_out")):                                              # a paid engine: the tokens go on this organization's bill
            service, model, app = bill
            store.record_usage(org, _workplace(org), service, used.get("calls") or 0, used.get("tokens_in") or 0, used.get("tokens_out") or 0, model, app=app)
    except Exception:
        with LOCK: RECORDED.discard(jid)
    return None
