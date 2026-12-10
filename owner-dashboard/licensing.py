"""Licences: who may use the Hermit app, how much, and until when (docs/LICENSE_API.md). Off until HERMIT_LICENSE=1.

One licence per organisation (the existing `orgs` row): trial end, paid-until date, caps for analyses per rolling 7, 30 and 365 days, a price and a pay note.
A device holds an install token (only its hash is stored). The state is computed each time and never stored: trial, active or locked.
Money is manual: the owner records charges, fees and payments in an append-only ledger. A locked licence stops new analysis; nothing is deleted.
No chat text is ever sent here: the routes carry counts and account details only. The visitor's address is used for a counter in memory only."""
from __future__ import annotations
import contextlib, hashlib, hmac, json, logging, math, os, re, secrets, threading, time
from urllib.parse import parse_qs, urlsplit
import config, store
import contribute as C
import mailout as mailer
import mail_html

log = logging.getLogger("hermit")
DAY = 86400
WINDOWS = (("week", 7), ("month", 30), ("year", 365))
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_DAYS = 14
SIGNUP_PER_HOUR, REQUEST_PER_HOUR, ACTIVATE_PER_HOUR = 5, 5, 10
MAX_BODY = 8192
SYNC_MAIL = False              # tests set True: notices are sent before the answer instead of in a short background thread
EMAIL = re.compile(r"[^@\s]{1,64}@[^@\s]{1,200}")
PERIODS = ("month", "year", "once")
KINDS = ("charge", "fee", "payment")
EVENT_KINDS = ("signup", "request", "activate", "locked", "unlocked", "payment", "set")

DDL = """
CREATE TABLE IF NOT EXISTS licenses(org_id TEXT PRIMARY KEY REFERENCES orgs(id) ON DELETE CASCADE, created INTEGER NOT NULL, trial_ends INTEGER, paid_until INTEGER,
    suspended INTEGER NOT NULL DEFAULT 0, limit_week INTEGER, limit_month INTEGER, limit_year INTEGER, price_cents INTEGER NOT NULL DEFAULT 0, price_period TEXT,
    currency TEXT NOT NULL DEFAULT 'USD', next_charge INTEGER, pay_note TEXT NOT NULL DEFAULT '', contact_email TEXT NOT NULL DEFAULT '', contact_name TEXT NOT NULL DEFAULT '',
    last_state TEXT, features TEXT);
CREATE TABLE IF NOT EXISTS lic_installs(token_hash TEXT PRIMARY KEY, org_id TEXT NOT NULL REFERENCES orgs(id) ON DELETE CASCADE, label TEXT NOT NULL DEFAULT '',
    created INTEGER NOT NULL, revoked_at INTEGER, last_seen INTEGER);
CREATE TABLE IF NOT EXISTS lic_use(id INTEGER PRIMARY KEY, org_id TEXT NOT NULL, ts INTEGER NOT NULL, n INTEGER NOT NULL, ref TEXT, UNIQUE(org_id, ref));
CREATE INDEX IF NOT EXISTS ix_lic_use ON lic_use(org_id, ts);
CREATE TABLE IF NOT EXISTS lic_ledger(id INTEGER PRIMARY KEY, org_id TEXT NOT NULL, ts INTEGER NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('charge','fee','payment')),
    amount_cents INTEGER NOT NULL CHECK(amount_cents > 0), label TEXT NOT NULL, actor TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS lic_ledger_no_update BEFORE UPDATE ON lic_ledger BEGIN SELECT RAISE(ABORT, 'the ledger is append only'); END;
CREATE TRIGGER IF NOT EXISTS lic_ledger_no_delete BEFORE DELETE ON lic_ledger BEGIN SELECT RAISE(ABORT, 'the ledger is append only'); END;
CREATE TABLE IF NOT EXISTS lic_codes(code_hash TEXT PRIMARY KEY, org_id TEXT NOT NULL REFERENCES orgs(id) ON DELETE CASCADE, created INTEGER NOT NULL, expires INTEGER NOT NULL,
    max_uses INTEGER NOT NULL, uses INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS lic_requests(id TEXT PRIMARY KEY, ts INTEGER NOT NULL, name TEXT NOT NULL, email TEXT NOT NULL, org_name TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
    secret_hash TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','denied')), decided_ts INTEGER, org_id TEXT, code TEXT);
CREATE TABLE IF NOT EXISTS lic_events(id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, kind TEXT NOT NULL, org_id TEXT, text TEXT NOT NULL, read INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS lic_settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""
_READY: set = set()
_INIT_LOCK = threading.Lock()


@contextlib.contextmanager
def _db(immediate: bool = False):
    """The dashboard database with the licence tables. immediate: take the write lock at once (read, decide, write with no other writer in between)."""
    with store.db() as c:
        if config.DB_PATH not in _READY:
            with _INIT_LOCK:
                if config.DB_PATH not in _READY:
                    c.executescript(DDL)
                    if "features" not in {r["name"] for r in c.execute("PRAGMA table_info(licenses)").fetchall()}:
                        c.execute("ALTER TABLE licenses ADD COLUMN features TEXT")      # a database made before the options existed: NULL means every option on
                    for tbl in ("licenses", "lic_requests"):                            # which app the organisation or request came from: its mails carry that app's look
                        if "app" not in {r["name"] for r in c.execute(f"PRAGMA table_info({tbl})").fetchall()}:
                            c.execute(f"ALTER TABLE {tbl} ADD COLUMN app TEXT NOT NULL DEFAULT 'hermit'")
                    c.commit(); _READY.add(config.DB_PATH)
        if immediate:
            c.commit()                       # store.conn() leaves a small transaction open; end it, then take the write lock
            c.execute("BEGIN IMMEDIATE")
        yield c


def _now() -> int:
    return int(time.time())


# ---- settings, defaults, notices
def self_signup(c=None) -> bool:
    def read(cc):
        r = cc.execute("SELECT value FROM lic_settings WHERE key='self_signup'").fetchone()
        return config.SELF_SIGNUP if r is None else r["value"] == "1"
    if c is not None:
        return read(c)
    with _db() as cc:
        return read(cc)


def default_features(c=None) -> dict:
    """The options a new organisation starts with: the master default saved in the dashboard, else HERMIT_DEFAULT_FEATURES (all on when unset)."""
    def read(cc):
        r = cc.execute("SELECT value FROM lic_settings WHERE key='default_features'").fetchone()
        if r is None:
            return dict(config.DEFAULT_FEATURES)
        try:
            d = json.loads(r["value"])
        except ValueError:
            d = {}
        return {k: bool(d.get(k, True)) for k in config.FEATURE_KEYS}
    if c is not None:
        return read(c)
    with _db() as cc:
        return read(cc)


def features_of(lic) -> dict:
    """All keys, true or false, for one licence row. A row from before the options existed (NULL) has every option on; a key missing from the stored object counts as on."""
    raw = lic["features"]
    try:
        d = json.loads(raw) if raw else {}
    except ValueError:
        d = {}
    return {k: bool(d.get(k, True)) for k in config.FEATURE_KEYS}


def _mail(to: str, subject: str, body: str, kind: str, html: str | None = None, sender: str | None = None) -> None:
    def go():
        if sender:
            mailer.send(to, subject, body, kind, html=html, sender=sender)
        elif html:
            mailer.send(to, subject, body, kind, html=html)
        else:
            mailer.send(to, subject, body, kind)
    if SYNC_MAIL:
        go()
    else:
        threading.Thread(target=go, daemon=True).start()


def _notify(subject: str, body: str, kind: str, html: str | None = None) -> None:
    _mail(config.MASTER_EMAIL, subject, body, kind, html)


def _notify_form(kind: str, subject: str, app: str, heading: str, intro: str, fields: list, button: str, url: str, stamp_label: str = "Received") -> None:
    """The branded notice to the master for a new form (a workspace set up in the app, or an access request): every field, and a button into Master."""
    stamp = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
    fields = fields + [(stamp_label, stamp)]
    _notify(subject, mail_html.text(heading, intro, fields, button, url), "license_" + kind, mail_html.render(app, heading, intro, fields, button, url))


def _event(c, kind: str, org_id, text: str, notify: str | None = None) -> None:
    """A row in the dashboard list of events; with notify, also a mail to the master (outbox mode when no SMTP)."""
    c.execute("INSERT INTO lic_events(ts, kind, org_id, text) VALUES(?,?,?,?)", (_now(), kind, org_id, text[:300]))
    if notify:
        _notify(notify, text + "\n\n" + time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "license_" + kind)


def ensure_license(org_id: str, c=None, trial_days: int | None = None, contact_email: str = "", contact_name: str = "") -> None:
    """Gives the organisation a default licence (a new trial with the default caps) when it has none. Safe to call again. Called for every new organisation (store.add_org)."""
    def go(cc):
        if cc.execute("SELECT 1 FROM licenses WHERE org_id=?", (org_id,)).fetchone() or not cc.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone():
            return
        w, m, y = config.DEFAULT_LIMITS
        now = _now()
        cc.execute("INSERT INTO licenses(org_id, created, trial_ends, limit_week, limit_month, limit_year, contact_email, contact_name, features) VALUES(?,?,?,?,?,?,?,?,?)",
                   (org_id, now, now + (trial_days or config.TRIAL_DAYS) * DAY, w, m, y, contact_email, contact_name, json.dumps(default_features(cc))))
    if c is not None:
        return go(c)
    with _db() as cc:
        go(cc)


# ---- state
def compute(lic, now: int | None = None) -> tuple[str, str | None]:
    """(state, reason). trial / active / locked. Paid time wins over the trial. Boundaries are inclusive: the last second of a trial or paid period still counts."""
    now = _now() if now is None else now
    if lic["suspended"]:
        return "locked", "suspended"
    if lic["paid_until"] is not None and now <= lic["paid_until"]:
        return "active", None
    if lic["trial_ends"] is not None and now <= lic["trial_ends"]:
        return "trial", None
    return "locked", ("payment_overdue" if lic["paid_until"] is not None else "trial_ended")


def _used(c, org_id: str, now: int) -> dict:
    return {k: c.execute("SELECT COALESCE(SUM(n),0) FROM lic_use WHERE org_id=? AND ts>?", (org_id, now - d * DAY)).fetchone()[0] for k, d in WINDOWS}


def _limits_of(lic) -> dict:
    return {"week": lic["limit_week"], "month": lic["limit_month"], "year": lic["limit_year"]}


_APP_SHA: dict = {}


def app_version() -> str | None:
    """sha256 of the app file the master serves, or None when there is none. Cached by size and time of the file."""
    try:
        st = os.stat(config.APP_FILE)
    except OSError:
        return None
    key = (config.APP_FILE, st.st_size, st.st_mtime_ns)
    if _APP_SHA.get("key") != key:
        with open(config.APP_FILE, "rb") as f:
            _APP_SHA.update(key=key, sha=hashlib.sha256(f.read()).hexdigest())
    return _APP_SHA["sha"]


def _days_left(ts: int, now: int) -> int:
    return max(0, math.ceil((ts - now) / DAY))


def _message(state: str, reason, lic, now: int) -> str:
    if state == "trial":
        n = _days_left(lic["trial_ends"], now)
        return f"Trial: {n} day{'s' if n != 1 else ''} left."
    if state == "active":
        n = _days_left(lic["paid_until"], now)
        return f"Paid. {n} day{'s' if n != 1 else ''} left in this period."
    return {"suspended": "This account is paused by the Hermit master.", "trial_ended": "Your trial has ended.",
            "payment_overdue": "Your paid period has ended."}.get(reason, "This licence is locked.")


def status_of(c, org_id: str, now: int | None = None) -> dict:
    """The status fields of route 4 for one organisation. Also notes a change of state (locked / unlocked) once, as an event and a notice."""
    now = _now() if now is None else now
    ensure_license(org_id, c)
    lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone()
    org = c.execute("SELECT name FROM orgs WHERE id=?", (org_id,)).fetchone()
    state, reason = compute(lic, now)
    _observe(c, lic, org_id, org["name"] if org else org_id, state, reason)
    used, limits = _used(c, org_id, now), _limits_of(lic)
    out = {"org_id": org_id, "org_name": org["name"] if org else org_id, "state": state, "reason": reason, "trial_ends": lic["trial_ends"], "paid_until": lic["paid_until"],
           "limits": limits, "used": used, "remaining": {k: (None if limits[k] is None else max(0, limits[k] - used[k])) for k, _ in WINDOWS},
           "features": features_of(lic), "message": _message(state, reason, lic, now), "pay_note": lic["pay_note"], "server_time": now, "check_again_s": config.STATUS_TTL}
    v = app_version()
    if v:
        out["app_version"] = v
    return out


def _observe(c, lic, org_id: str, org_name: str, state: str, reason) -> None:
    prev = lic["last_state"]
    if prev == state:
        return
    c.execute("UPDATE licenses SET last_state=? WHERE org_id=?", (state, org_id))
    if prev is None:
        return                                                  # the first time we look: nothing changed yet
    if state == "locked":
        _event(c, "locked", org_id, f"{org_name} is locked ({reason}).")
        app = mail_html.app_of(lic["app"] if "app" in lic.keys() else "")
        short = mail_html.APPS[app][0].split()[-1]
        _notify_form("locked", f"{short} licence locked: {org_name}", app, "Licence locked",
                     f"{org_name} can no longer use {mail_html.APPS[app][0]}. Open it in Master to extend the trial, record a payment or lift the suspension.",
                     [("Organisation", org_name), ("Reason", str(reason or "")), ("Organisation ID", org_id)], "Open in Master", f"{config.PUBLIC_URL}/licences.html?org={org_id}", "Locked at")
    elif prev == "locked":
        _event(c, "unlocked", org_id, f"{org_name} is unlocked ({state}).", None)
    _sync_org_status(c, org_id, state)


def _sync_org_status(c, org_id: str, state: str) -> None:
    c.execute("UPDATE orgs SET status=? WHERE id=?", ({"trial": "Trial", "active": "Active", "locked": "Paused"}[state], org_id))


# ---- counters (memory only)
_HITS: dict = {}
_HITS_LOCK = threading.Lock()


def _too_many(h, what: str, limit: int) -> bool:
    """Counts this try; True when the address already had `limit` tries of this kind in the last hour. Keyed by a salted hash of the address."""
    key = what + ":" + C._client_key(h)
    now = time.time()
    with _HITS_LOCK:
        if len(_HITS) > 5000:
            for k in [k for k, v in _HITS.items() if not v or v[-1] < now - 3600]:
                del _HITS[k]
        v = [t for t in _HITS.get(key, []) if t > now - 3600]
        over = len(v) >= limit
        if not over:
            v.append(now)
        _HITS[key] = v
        return over


# ---- http helpers (CORS, answers, the token)
def _reply(h, code: int, obj: dict) -> None:
    h._json(code, obj, headers=C._cors(h))


def _fail(h, code: int, msg: str) -> None:
    _reply(h, code, {"error": msg})


def _body(h, limit: int = MAX_BODY) -> dict:
    return C._json_body(h, limit)


def _query(h) -> dict:
    return {k: v[0] for k, v in parse_qs(urlsplit(h.path).query).items()}


def _thash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _install(h, c):
    """(install row) for a valid, not revoked Bearer token, or None. Constant-time compare of the hash."""
    a = h.headers.get("Authorization") or ""
    if not a.startswith("Bearer ") or not 20 <= len(a) <= 200:
        return None
    th = _thash(a[7:].strip())
    r = c.execute("SELECT * FROM lic_installs WHERE token_hash=? AND revoked_at IS NULL", (th,)).fetchone()
    return r if r and hmac.compare_digest(r["token_hash"], th) else None


def _slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:30] or "org"
    return s


def _new_org(c, name: str, region: str, workplace: str, email: str, contact_name: str, plan: str = "Trial") -> str:
    base, i = _slug(name), 0
    while True:
        org_id = base if i == 0 else f"{base}-{i + 1}"
        if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone():
            break
        i += 1
    c.execute("INSERT INTO orgs(id,name,region,plan,status,created) VALUES(?,?,?,?,?,?)", (org_id, name, region, plan, "Trial", _now()))
    c.execute("INSERT INTO workplaces(org_id, name, people, status) VALUES(?,?,?,?)", (org_id, workplace or "Main", 0, "Active"))
    ensure_license(org_id, c, contact_email=email, contact_name=contact_name)
    return org_id


def _new_token(c, org_id: str, label: str) -> str:
    t = secrets.token_urlsafe(32)
    c.execute("INSERT INTO lic_installs(token_hash, org_id, label, created, last_seen) VALUES(?,?,?,?,?)", (_thash(t), org_id, label, _now(), _now()))
    return t


def _norm_code(s) -> str:
    return re.sub(r"[\s-]", "", str(s or "")).upper()


def _make_code(c, org_id: str, max_uses: int = 5) -> tuple[str, int]:
    code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(12))
    exp = _now() + CODE_DAYS * DAY
    c.execute("INSERT INTO lic_codes(code_hash, org_id, created, expires, max_uses) VALUES(?,?,?,?,?)", (_thash(code), org_id, _now(), exp, max_uses))
    return code, exp


# ---- public routes (for the Hermit app)
def options(h, p: str) -> None:
    if not C._origin_ok(h):
        return _fail(h, 403, "This address is not allowed")
    h._send(204, b"", headers=C._cors(h))


def get(h, p: str) -> None:
    if not C._origin_ok(h):
        return _fail(h, 403, "This address is not allowed")
    if p == "/api/license/config":
        return _reply(h, 200, {"enabled": True, "self_signup": self_signup(), "trial_days": config.TRIAL_DAYS,
                               "terms_note": "Trial and paid use are set by Felixa. Charges are invoiced by hand."})
    if p == "/api/license/status":
        with _db(immediate=True) as c:
            r = _install(h, c)
            if not r:
                return _fail(h, 401, "Not allowed")
            c.execute("UPDATE lic_installs SET last_seen=? WHERE token_hash=?", (_now(), r["token_hash"]))
            st = status_of(c, r["org_id"])
        return _reply(h, 200, st)
    if p == "/api/license/app":
        return serve_app(h)
    m = re.fullmatch(r"/api/license/request/([A-Za-z0-9-]{4,40})", p)
    if m:
        return poll_request(h, m.group(1))
    if p == "/api/license/keys" or p.startswith("/api/license/keys/"):
        return _keys(h, "GET", p)
    return _fail(h, 404, "Not found")


def _keys(h, method: str, p: str) -> None:
    """Keys kept in Master (keys.py), for an install with a licence token: the state of each, a request for one, or the key itself."""
    import keys
    with _db() as c:
        r = _install(h, c)
        org, label = (r["org_id"], r["label"]) if r else (None, "")
        st = status_of(c, org)["state"] if org else ""
    if not org:
        return _fail(h, 401, "Not allowed")
    if st == "locked":
        return _fail(h, 403, "This licence is locked")
    try:
        if method == "GET" and p == "/api/license/keys":
            return _reply(h, 200, keys.status(org))
        if method == "POST" and p == "/api/license/keys/request":
            b = _body(h)
            who = b.get("who") if isinstance(b.get("who"), str) and b.get("who").strip() else label
            return _reply(h, 201, keys.request(org, who, str(b.get("source") or ""), str(b.get("note") or "")))
        m = re.fullmatch(r"/api/license/keys/([a-z]{3,12})", p)
        if method == "GET" and m:
            k = keys.reveal(org, m.group(1))
            return _reply(h, 200, {"key": k}) if k else _fail(h, 404, "No key yet")
    except ValueError as e:
        return _fail(h, 400, str(e))
    return _fail(h, 404, "Not found")


def post(h, p: str) -> None:
    if not C._origin_ok(h):
        return _fail(h, 403, "This address is not allowed")
    try:
        if p == "/api/license/signup":
            return signup(h)
        if p == "/api/license/activate":
            return activate(h)
        if p == "/api/license/use":
            return use(h)
        if p == "/api/license/deciphier":
            return deciphier_access(h)
        if p == "/api/license/request":
            return request_access(h)
        if p == "/api/license/keys/request":
            return _keys(h, "POST", p)
    except C._TooBig:
        return _fail(h, 413, "That is too much to send at once")
    except (ValueError, TypeError, AttributeError):
        return _fail(h, 400, "Bad request")
    return _fail(h, 404, "Not found")


def _text(b: dict, key: str, lo: int, hi: int):
    v = b.get(key)
    if not isinstance(v, str):
        return None
    v = " ".join(v.split())
    return v if lo <= len(v) <= hi else None


def signup(h) -> None:
    if _too_many(h, "signup", SIGNUP_PER_HOUR):
        return _fail(h, 429, "Too many tries. Try again later.")
    b = _body(h)
    with _db(immediate=True) as c:
        if not self_signup(c):
            return _fail(h, 403, "self_signup_off")
        org_name, contact = _text(b, "org_name", 1, 80), _text(b, "contact_name", 1, 80)
        email = (b.get("contact_email") or "").strip().lower() if isinstance(b.get("contact_email"), str) else ""
        region = b.get("region")
        wp = _text(b, "workplace", 1, 80) if b.get("workplace") else "Main"
        if not org_name or not contact or not EMAIL.fullmatch(email) or region not in ("EU", "US") or not wp:
            return _fail(h, 400, "Give the organisation name, your name, a valid e-mail address and the region (EU or US)")
        if c.execute("SELECT 1 FROM licenses WHERE lower(contact_email)=?", (email,)).fetchone():
            return _fail(h, 409, "This e-mail address already has an organisation. Use a code instead.")
        org_id = _new_org(c, org_name, region, wp, email, contact)
        c.execute("UPDATE licenses SET app=? WHERE org_id=?", (mail_html.app_of(b.get("app")), org_id))
        token = _new_token(c, org_id, "signup")
        st = status_of(c, org_id)
        store_audit(c, contact, "lic.signup", org_id, email)
        _event(c, "signup", org_id, f"New workspace set up in the app: {org_name} ({region}), contact {contact} <{email}>.")
        app = mail_html.app_of(b.get("app"))
        name = mail_html.APPS[app][0]
        _notify_form("signup", f"New {name.split()[-1]} workspace: {org_name}", app, f"New {name.split()[-1]} workspace",
                     f"Someone set up a new workspace in {name}. It is on a trial now. Open it in Master to set the account up, approve it and set the price.",
                     [("Organisation name", org_name), ("Name", contact), ("E-mail", email), ("Region", region), ("First workplace", wp),
                      ("Organisation ID", org_id), ("Trial ends", time.strftime("%Y-%m-%d", time.gmtime(st["trial_ends"])) if st.get("trial_ends") else "")],
                     "Open in Master", f"{config.PUBLIC_URL}/licences.html?org={org_id}")
    log.info("license signup %s", org_id)
    return _reply(h, 201, {"org_id": org_id, "token": token, "state": st["state"], "trial_ends": st["trial_ends"], "features": st["features"]})


def store_audit(c, actor: str, action: str, org_id, target) -> None:
    """The audit row, written inside the caller's transaction (store.audit opens its own connection and would wait for the write lock)."""
    c.execute("INSERT INTO audit(ts,actor,action,org_id,target) VALUES(?,?,?,?,?)", (_now(), actor, action, org_id, target))


def activate(h) -> None:
    if _too_many(h, "activate", ACTIVATE_PER_HOUR):
        return _fail(h, 429, "Too many tries. Try again later.")
    b = _body(h)
    code = _norm_code(b.get("code"))
    with _db(immediate=True) as c:
        r = c.execute("SELECT * FROM lic_codes WHERE code_hash=?", (_thash(code),)).fetchone() if len(code) == 12 else None
        if not r or r["uses"] >= r["max_uses"] or r["expires"] < _now():
            return _fail(h, 404, "This code is not valid")
        c.execute("UPDATE lic_codes SET uses=uses+1 WHERE code_hash=?", (r["code_hash"],))
        token = _new_token(c, r["org_id"], "code")
        st = status_of(c, r["org_id"])
        store_audit(c, "app", "lic.activate", r["org_id"], None)
        _event(c, "activate", r["org_id"], f"A device was added to {st['org_name']} with a code.", None)
    return _reply(h, 200, {"token": token, **st})


def deciphier_access(h) -> None:
    """May this visitor download Deciphier? Yes for a valid, unexpired licence code (not used up by asking), or for the owner's own code from HERMIT_OWNER_CODE
    (set in the environment only; unset = off). A wrong guess counts toward the same hourly limit as activation."""
    if _too_many(h, "activate", ACTIVATE_PER_HOUR):
        return _fail(h, 429, "Too many tries. Try again later.")
    code = _norm_code(_body(h).get("code"))
    owner = _norm_code(os.environ.get("HERMIT_OWNER_CODE", ""))
    ok = bool(owner) and len(owner) >= 4 and hmac.compare_digest(code, owner)
    if not ok and len(code) == 12:
        with _db() as c:
            r = c.execute("SELECT * FROM lic_codes WHERE code_hash=?", (_thash(code),)).fetchone()
            ok = bool(r) and r["uses"] < r["max_uses"] and r["expires"] >= _now()
    if not ok:
        return _fail(h, 404, "This code is not valid")
    return _reply(h, 200, {"ok": True})


def use(h) -> None:
    b = _body(h)
    n, ref = b.get("n"), b.get("ref")
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 50 or (ref is not None and (not isinstance(ref, str) or not 1 <= len(ref) <= 40)):
        return _fail(h, 400, "n must be a whole number from 1 to 50")
    with _db(immediate=True) as c:
        r = _install(h, c)
        if not r:
            return _fail(h, 401, "Not allowed")
        org_id, now = r["org_id"], _now()
        c.execute("UPDATE lic_installs SET last_seen=? WHERE token_hash=?", (now, r["token_hash"]))
        st = status_of(c, org_id, now)
        if ref and c.execute("SELECT 1 FROM lic_use WHERE org_id=? AND ref=?", (org_id, ref)).fetchone():
            return _reply(h, 200, {"allowed": True, **st})                      # the same call again: counted once
        if st["state"] == "locked":
            return _reply(h, 402, {**st, "allowed": False, "reason": st["reason"]})
        for k, _ in WINDOWS:
            lim = st["limits"][k]
            if lim is not None and st["used"][k] + n > lim:
                return _reply(h, 402, {**st, "allowed": False, "reason": "limit_" + k})
        c.execute("INSERT INTO lic_use(org_id, ts, n, ref) VALUES(?,?,?,?)", (org_id, now, n, ref))
        st = status_of(c, org_id, now)
    return _reply(h, 200, {"allowed": True, **st})


def request_access(h) -> None:
    if _too_many(h, "request", REQUEST_PER_HOUR):
        return _fail(h, 429, "Too many tries. Try again later.")
    b = _body(h)
    name, org_name = _text(b, "name", 1, 80), _text(b, "org_name", 1, 80)
    email = (b.get("email") or "").strip().lower() if isinstance(b.get("email"), str) else ""
    note = _text(b, "note", 0, 300) if b.get("note") else ""
    if not name or not org_name or not EMAIL.fullmatch(email) or note is None:
        return _fail(h, 400, "Give your name, the organisation name and a valid e-mail address")
    secret = secrets.token_urlsafe(16)
    with _db(immediate=True) as c:
        rid = "REQ-" + "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
        c.execute("INSERT INTO lic_requests(id, ts, name, email, org_name, note, secret_hash, app) VALUES(?,?,?,?,?,?,?,?)", (rid, _now(), name, email, org_name, note, _thash(secret), mail_html.app_of(b.get("app"))))
        store_audit(c, name, "lic.request", None, rid)
        _event(c, "request", None, f"{name} <{email}> asks for access for {org_name}. Request {rid}." + (f" Note: {note}" if note else ""))
        app = mail_html.app_of(b.get("app"))
        short = mail_html.APPS[app][0].split()[-1]
        _notify_form("request", f"{short} access request: {org_name}", app, f"New {short} access request",
                     f"Someone asked for access to {mail_html.APPS[app][0]}. Review it in Master: approve it to create the organisation and send the code, or deny it.",
                     [("Organisation name", org_name), ("Name", name), ("E-mail", email), ("Note", note), ("Request ID", rid)],
                     "Review in Master", f"{config.PUBLIC_URL}/licences.html?req={rid}")
    return _reply(h, 201, {"request_id": rid, "poll_secret": secret})


def poll_request(h, rid: str) -> None:
    secret = _query(h).get("secret") or ""
    with _db() as c:
        r = c.execute("SELECT * FROM lic_requests WHERE id=?", (rid,)).fetchone()
        if not r or not hmac.compare_digest(r["secret_hash"], _thash(secret)):
            return _fail(h, 404, "Not found")
        out = {"status": r["status"]}
        if r["status"] == "approved" and r["code"]:
            cr = c.execute("SELECT * FROM lic_codes WHERE code_hash=?", (_thash(r["code"]),)).fetchone()
            if cr and cr["uses"] < cr["max_uses"] and cr["expires"] >= _now():
                out["code"] = r["code"]
    return _reply(h, 200, out)


def serve_app(h) -> None:
    with _db(immediate=True) as c:
        r = _install(h, c)
        if not r:
            return _fail(h, 401, "Not allowed")
        st = status_of(c, r["org_id"])
    if st["state"] == "locked":
        return _reply(h, 402, {**st, "allowed": False, "reason": st["reason"]})
    try:
        with open(config.APP_FILE, "rb") as f:
            body = f.read()
    except OSError:
        return _fail(h, 404, "Not found")
    h._send(200, body, "text/html", headers=C._cors(h))


# ---- owner routes (signed-in owner session; the server already applied the same-origin rule to POST)
def _owner(h):
    who = h._who()
    if not who:
        h._err(401, "Not signed in"); return None
    if not who[1]:
        h._err(403, "Only the owner can do this"); return None
    return who


def _int_or_none(v, name: str, lo: int = 0, hi: int = 10**12):
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
        raise ValueError(name)
    return v


def _org_row(c, org_id: str, now: int | None = None) -> dict | None:
    now = _now() if now is None else now
    o = c.execute("SELECT * FROM orgs WHERE id=?", (org_id,)).fetchone()
    if not o:
        return None
    ensure_license(org_id, c)
    lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone()
    state, reason = compute(lic, now)
    _observe(c, lic, org_id, o["name"], state, reason)
    bal = c.execute("SELECT COALESCE(SUM(CASE kind WHEN 'payment' THEN -amount_cents ELSE amount_cents END),0) FROM lic_ledger WHERE org_id=?", (org_id,)).fetchone()[0]
    inst = c.execute("SELECT COUNT(*), MAX(last_seen) FROM lic_installs WHERE org_id=? AND revoked_at IS NULL", (org_id,)).fetchone()
    return {"org_id": org_id, "org_name": o["name"], "region": o["region"], "state": state, "reason": reason, "trial_ends": lic["trial_ends"], "paid_until": lic["paid_until"],
            "suspended": bool(lic["suspended"]), "limits": _limits_of(lic), "used": _used(c, org_id, now), "price_cents": lic["price_cents"], "price_period": lic["price_period"],
            "currency": lic["currency"], "next_charge": lic["next_charge"], "balance_cents": bal, "installs": inst[0], "last_seen": inst[1], "pay_note": lic["pay_note"],
            "contact_email": lic["contact_email"], "contact_name": lic["contact_name"], "features": features_of(lic)}


def admin_get(h, p: str) -> None:
    who = _owner(h)
    if not who:
        return
    q = _query(h)
    with _db(immediate=True) as c:
        if p == "/api/license/admin/overview":
            orgs = [_org_row(c, r["id"]) for r in c.execute("SELECT id FROM orgs ORDER BY name").fetchall()]
            unread = c.execute("SELECT COUNT(*) FROM lic_events WHERE read=0").fetchone()[0]
            return h._json(200, {"orgs": orgs, "self_signup": self_signup(c), "events_unread": unread, "default_features": default_features(c), "feature_keys": list(config.FEATURE_KEYS)})
        if p == "/api/license/admin/ledger":
            org = _org_row(c, q.get("org_id", ""))
            if not org:
                return h._err(404, "Not found")
            rows = c.execute("SELECT id, ts, kind, amount_cents, label, actor FROM lic_ledger WHERE org_id=? ORDER BY id DESC", (org["org_id"],)).fetchall()
            return h._json(200, {"org_id": org["org_id"], "balance_cents": org["balance_cents"], "currency": org["currency"], "entries": [dict(r) for r in rows]})
        if p == "/api/license/admin/requests":
            rows = c.execute("SELECT id, ts, name, email, org_name, note, status, decided_ts, org_id, code, app FROM lic_requests ORDER BY ts DESC").fetchall()
            out = []
            for r in rows:
                d = dict(r)
                if d["code"]:
                    cr = c.execute("SELECT uses, max_uses, expires FROM lic_codes WHERE code_hash=?", (_thash(d["code"]),)).fetchone()
                    if not cr or cr["uses"] >= cr["max_uses"] or cr["expires"] < _now():
                        d["code"] = None
                out.append(d)
            return h._json(200, {"requests": out})
        if p == "/api/license/admin/events":
            rows = c.execute("SELECT id, ts, kind, org_id, text, read FROM lic_events ORDER BY id DESC LIMIT 200").fetchall()
            unread = c.execute("SELECT COUNT(*) FROM lic_events WHERE read=0").fetchone()[0]
            return h._json(200, {"events": [dict(r) for r in rows], "unread": unread})
        if p == "/api/license/admin/installs":
            if not c.execute("SELECT 1 FROM orgs WHERE id=?", (q.get("org_id", ""),)).fetchone():
                return h._err(404, "Not found")
            rows = c.execute("SELECT token_hash, label, created, last_seen, revoked_at FROM lic_installs WHERE org_id=? ORDER BY created", (q["org_id"],)).fetchall()
            return h._json(200, {"installs": [{"token_prefix": r["token_hash"][:10], "label": r["label"], "created": r["created"], "last_seen": r["last_seen"], "revoked": r["revoked_at"] is not None} for r in rows]})
    return h._err(404, "Not found")


def admin_post(h, p: str) -> None:
    who = _owner(h)
    if not who:
        return
    me = who[0]
    try:
        b = h._body(limit=MAX_BODY)
        with _db(immediate=True) as c:
            if p == "/api/license/admin/set":
                return _admin_set(h, c, me, b)
            if p == "/api/license/admin/ledger":
                return _admin_ledger(h, c, me, b)
            if p == "/api/license/admin/code":
                org_id = str(b.get("org_id") or "")
                mu = b.get("max_uses", 5)
                if isinstance(mu, bool) or not isinstance(mu, int) or not 1 <= mu <= 20:
                    return h._err(400, "max_uses must be a whole number from 1 to 20")
                if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone():
                    return h._err(404, "Not found")
                ensure_license(org_id, c)
                code, exp = _make_code(c, org_id, mu)
                store_audit(c, me, "lic.code", org_id, None)
                return h._json(200, {"code": code, "expires": exp})
            if p == "/api/license/admin/requests/decide":
                return _admin_decide(h, c, me, b)
            if p == "/api/license/admin/events/read":
                c.execute("UPDATE lic_events SET read=1"); return h._json(200, {"ok": True})
            if p == "/api/license/admin/settings":
                if "self_signup" not in b and "default_features" not in b:
                    return h._err(400, "Nothing to change")
                if "self_signup" in b and not isinstance(b["self_signup"], bool):
                    return h._err(400, "self_signup must be true or false")
                feats = _feature_changes(b["default_features"]) if "default_features" in b else None
                if "self_signup" in b:
                    c.execute("INSERT INTO lic_settings(key, value) VALUES('self_signup', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", ("1" if b["self_signup"] else "0",))
                    store_audit(c, me, "lic.self_signup", None, "on" if b["self_signup"] else "off")
                if feats is not None:
                    new = {**default_features(c), **feats}
                    c.execute("INSERT INTO lic_settings(key, value) VALUES('default_features', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (json.dumps(new),))
                    store_audit(c, me, "lic.default_features", None, _feature_text(feats))
                return h._json(200, {"self_signup": self_signup(c), "default_features": default_features(c)})
            if p == "/api/license/admin/revoke-install":
                org_id, pre = str(b.get("org_id") or ""), str(b.get("token_prefix") or "")
                if not re.fullmatch(r"[0-9a-f]{6,64}", pre):
                    return h._err(400, "Bad token prefix")
                rows = c.execute("SELECT token_hash FROM lic_installs WHERE org_id=? AND token_hash LIKE ? AND revoked_at IS NULL", (org_id, pre + "%")).fetchall()
                if not rows:
                    return h._err(404, "Not found")
                if len(rows) > 1:
                    return h._err(409, "More than one device matches. Use a longer prefix.")
                c.execute("UPDATE lic_installs SET revoked_at=? WHERE token_hash=?", (_now(), rows[0]["token_hash"]))
                store_audit(c, me, "lic.revoke_install", org_id, pre)
                return h._json(200, {"ok": True})
    except (ValueError, TypeError, AttributeError) as e:
        return h._err(400, str(e) if isinstance(e, ValueError) and str(e) and not str(e).startswith("bad request") else "Bad request")
    return h._err(404, "Not found")


def _feature_changes(v) -> dict:
    """The `features` object of a request: only known keys, only true or false."""
    if not isinstance(v, dict) or not v:
        raise ValueError("features must be an object of option keys with true or false")
    bad = [k for k in v if k not in config.FEATURE_KEYS]
    if bad:
        raise ValueError("unknown option: " + ", ".join(sorted(str(k)[:30] for k in bad)))
    if any(not isinstance(x, bool) for x in v.values()):
        raise ValueError("every option must be true or false")
    return dict(v)


def _feature_text(ch: dict) -> str:
    return ", ".join(f"{k} {'on' if v else 'off'}" for k, v in sorted(ch.items())) or "no change"


def _admin_set(h, c, me: str, b: dict) -> None:
    org_id = str(b.get("org_id") or "")
    if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone():
        return h._err(404, "Not found")
    ensure_license(org_id, c)
    lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone()
    upd: dict = {}
    now = _now()
    if "trial_ends" in b:
        upd["trial_ends"] = _int_or_none(b["trial_ends"], "trial_ends must be a time stamp or null")
    if "extend_trial_days" in b:
        d = _int_or_none(b["extend_trial_days"], "extend_trial_days must be a whole number of days", 1, 3650)
        if d is None:
            raise ValueError("extend_trial_days must be a whole number of days")
        upd["trial_ends"] = max(now, upd.get("trial_ends", lic["trial_ends"]) or now) + d * DAY
    if "paid_until" in b:
        upd["paid_until"] = _int_or_none(b["paid_until"], "paid_until must be a time stamp or null")
    if "suspended" in b:
        if not isinstance(b["suspended"], bool):
            raise ValueError("suspended must be true or false")
        upd["suspended"] = int(b["suspended"])
    if "limits" in b:
        lm = b["limits"]
        if not isinstance(lm, dict):
            raise ValueError("limits must be an object")
        for k, _ in WINDOWS:
            if k in lm:
                upd["limit_" + k] = _int_or_none(lm[k], f"limits.{k} must be a whole number or null")
    changed_features = None
    if "features" in b:
        changed_features = _feature_changes(b["features"])
        have = features_of(lic)
        changed_features = {k: v for k, v in changed_features.items() if have[k] != v}      # only what really changes is written and audited
        upd["features"] = json.dumps({**have, **changed_features})
    if "price_cents" in b:
        v = _int_or_none(b["price_cents"], "price_cents must be a whole number of cents")
        upd["price_cents"] = v or 0
    if "price_period" in b:
        if b["price_period"] is not None and b["price_period"] not in PERIODS:
            raise ValueError("price_period must be month, year, once or null")
        upd["price_period"] = b["price_period"]
    if "currency" in b:
        if not isinstance(b["currency"], str) or not re.fullmatch(r"[A-Za-z]{3}", b["currency"]):
            raise ValueError("currency must be 3 letters")
        upd["currency"] = b["currency"].upper()
    if "next_charge" in b:
        upd["next_charge"] = _int_or_none(b["next_charge"], "next_charge must be a time stamp or null")
    if "pay_note" in b:
        if not isinstance(b["pay_note"], str) or len(b["pay_note"]) > 500:
            raise ValueError("pay_note must be text of at most 500 characters")
        upd["pay_note"] = b["pay_note"].strip()
    if not upd:
        raise ValueError("Nothing to change")
    c.execute("UPDATE licenses SET " + ", ".join(f"{k}=?" for k in upd) + " WHERE org_id=?", (*upd.values(), org_id))
    row = _org_row(c, org_id)
    _sync_org_status(c, org_id, row["state"])
    names = sorted(k for k in upd if k != "features") + (["features (" + _feature_text(changed_features) + ")"] if changed_features is not None else [])
    store_audit(c, me, "lic.set", org_id, ",".join(names))
    _event(c, "set", org_id, f"{row['org_name']}: {', '.join(names)} changed by the owner.", None)
    return h._json(200, row)


def _admin_ledger(h, c, me: str, b: dict) -> None:
    org_id, kind = str(b.get("org_id") or ""), b.get("kind")
    if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone():
        return h._err(404, "Not found")
    amt, label = b.get("amount_cents"), b.get("label")
    if kind not in KINDS or isinstance(amt, bool) or not isinstance(amt, int) or not 1 <= amt <= 10**9 or not isinstance(label, str) or not 1 <= len(label.strip()) <= 120:
        raise ValueError("Give kind (charge, fee or payment), amount_cents (a whole number above 0) and a label of 1 to 120 characters")
    days = b.get("extend_paid_days")
    if days is not None and (kind != "payment" or isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= 3650):
        raise ValueError("extend_paid_days is for payments only: a whole number of days from 1 to 3650")
    nxt = _int_or_none(b.get("set_next_charge"), "set_next_charge must be a time stamp")
    ensure_license(org_id, c)
    now = _now()
    eid = c.execute("INSERT INTO lic_ledger(org_id, ts, kind, amount_cents, label, actor) VALUES(?,?,?,?,?,?)", (org_id, now, kind, amt, label.strip(), me)).lastrowid
    lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone()
    paid = lic["paid_until"]
    if days:
        paid = max(now, paid or 0) + days * DAY
        c.execute("UPDATE licenses SET paid_until=? WHERE org_id=?", (paid, org_id))
    if nxt is not None:
        c.execute("UPDATE licenses SET next_charge=? WHERE org_id=?", (nxt, org_id))
    row = _org_row(c, org_id)
    _sync_org_status(c, org_id, row["state"])
    store_audit(c, me, "lic.ledger", org_id, f"{kind}:{amt}")
    if kind == "payment":
        _event(c, "payment", org_id, f"Payment of {amt / 100:.2f} {row['currency']} recorded for {row['org_name']}.", None)
    return h._json(200, {"entry_id": eid, "balance_cents": row["balance_cents"], "paid_until": paid})


def _admin_decide(h, c, me: str, b: dict) -> None:
    rid, dec = str(b.get("request_id") or ""), b.get("decision")
    r = c.execute("SELECT * FROM lic_requests WHERE id=?", (rid,)).fetchone()
    if not r:
        return h._err(404, "Not found")
    if dec not in ("approve", "deny"):
        raise ValueError("decision must be approve or deny")
    if r["status"] != "pending":
        return h._err(409, "This request was already decided")
    now = _now()
    if dec == "deny":
        c.execute("UPDATE lic_requests SET status='denied', decided_ts=? WHERE id=?", (now, rid))
        store_audit(c, me, "lic.request_deny", None, rid)
        return h._json(200, {"request_id": rid, "status": "denied"})
    org_id = str(b.get("org_id") or "")
    if org_id:
        if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone():
            return h._err(404, "Not found")
        ensure_license(org_id, c)
    else:
        name = _text(b, "org_name", 1, 80) if b.get("org_name") else r["org_name"]
        if not name:
            raise ValueError("org_name must be 1 to 80 characters")
        org_id = _new_org(c, name, "EU", "Main", r["email"].lower(), r["name"])
        c.execute("UPDATE licenses SET app=? WHERE org_id=?", (mail_html.app_of(r["app"]), org_id))
    code, exp = _make_code(c, org_id, 5)
    c.execute("UPDATE lic_requests SET status='approved', decided_ts=?, org_id=?, code=? WHERE id=?", (now, org_id, code, rid))
    store_audit(c, me, "lic.request_approve", org_id, rid)
    org_name = c.execute("SELECT name FROM orgs WHERE id=?", (org_id,)).fetchone()["name"]
    app = mail_html.app_of(r["app"]); full = mail_html.APPS[app][0]
    body = (f"Hello {r['name']},\n\nYour access to {full} for {org_name} is approved.\nYour code: {code}\nIt is valid for {CODE_DAYS} days.\n"
            "Open the app, choose \"I have a code\" and enter it.\n")
    link = config.PHANTOM_URL if app == "phantom" else os.environ.get("HERMIT_APP_URL", "https://app.felixahealth.com").rstrip("/")
    _mail(r["email"], f"Your {full} access is approved", body, "license_code",
          mail_html.to_customer("Your access is approved", f"Hello {r['name']}, your access to {full} for {org_name} is approved. Open the app, choose \u201cI have a code\u201d and enter the code below.",
                                [("Your code", code), ("Valid for", f"{CODE_DAYS} days")], f"Open {full}", link, app),
          config.PHANTOM_MAIL_FROM if app == "phantom" else None)
    return h._json(200, {"request_id": rid, "status": "approved", "org_id": org_id, "code": code, "expires": exp})
