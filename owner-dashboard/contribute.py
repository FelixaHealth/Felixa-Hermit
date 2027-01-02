"""Chats contributed from the Hermit app, and the confidentiality agreement of raters (docs/CONTRIBUTE_API.md). Off until HERMIT_CONTRIBUTE=1.

A contributor registers once (consent is logged, append only) and gets a token (only its hash is kept). A shared chat is masked on receipt (contact details, then the names inside the text,
speakers as P1, P2: teach_store.mask_who_report) and waits in an inbox. One background worker reads inbox chats one at a time through teach_ingest.process into the pool real:app,
with the Claude box OFF (local Ollama only), and keeps the id of every queued window in contrib_items so a revoke can remove exactly that person's material.
With HERMIT_CONTRIB_WORKER=pull no thread starts here: the pull worker (pull_worker.py, on the computer that has Ollama) leases chats over three routes (X-Hermit-Worker-Key), reads them locally and sends the
windows back, which are stored exactly as the thread would store them.
No message text is written to a log. The IP address is used for a counter in memory only."""
from __future__ import annotations
import contextlib, hashlib, hmac, json, logging, os, re, secrets, threading, time
from urllib.parse import parse_qs, urlsplit
import atrest, config, store
import mailout, mail_html
import teach_ingest as I
import teach_patterns as P
import teach_store as T

log = logging.getLogger("hermit")
HERE = os.path.dirname(os.path.abspath(__file__))
TERMS_PATH = os.path.join(HERE, "contribute_terms.md")
TERMS_PATHS = {"hermit": TERMS_PATH, "phantom": os.path.join(HERE, "contribute_terms_phantom.md")}      # each product shows its own wording
AGREEMENT_PATH = os.path.join(HERE, "rater_agreement.md")

MAX_BODY = 5 * 1024 * 1024
MIN_MESSAGES, MAX_MESSAGES = 4, 20000
MAX_TEXT = 4000
DAILY_CAP = 20
REGISTER_PER_HOUR = 10
SYNC_MAIL = False              # tests set True: notices are sent before the answer instead of in a short background thread
RETRY_MAX = 3                  # a chat the engine could not read is tried again later, this many times in all
RETRY_DELAY = 600              # seconds between tries
BUSY_WAIT = 5                  # seconds the worker waits while an import is running
LEASE_SECONDS = 30 * 60        # pull mode: how long a worker may hold a chat before it is offered again
PULL_MAX = 5                   # most chats one pending call may lease
COMPLETE_MAX_BODY = 6 * 1024 * 1024
COMPLETE_MAX_ITEMS = 2000
WORKER_PER_MINUTE = 120        # calls on the worker routes per address
WORKER_BAD_KEYS = 20           # wrong or missing keys per address in WORKER_BAD_WINDOW seconds, then 429
WORKER_BAD_WINDOW = 600
PERMANENT_REASONS = ("no_windows",)      # a fail reason that ends the chat at once (the chat has no window of 4 messages), as the in-process worker does
WORKER_PATHS = ("/api/contribute/inbox/pending", "/api/contribute/inbox/complete", "/api/contribute/inbox/fail",
                "/api/contribute/worker/export/train", "/api/contribute/worker/export/heldout",
                "/api/contribute/worker/status")     # the last two: the Mac training agent fetches the Teach exports with the same worker key

INBOX_DDL = """
CREATE TABLE IF NOT EXISTS contrib_inbox(chat_id TEXT PRIMARY KEY, install_id TEXT NOT NULL, content_hash TEXT NOT NULL, messages TEXT NOT NULL, size INTEGER NOT NULL, created INTEGER NOT NULL,
    state TEXT NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','working','leased','done','failed')), attempts INTEGER NOT NULL DEFAULT 0, not_before INTEGER NOT NULL DEFAULT 0,
    lease_until INTEGER NOT NULL DEFAULT 0, UNIQUE(install_id, content_hash));
"""
DDL = """
CREATE TABLE IF NOT EXISTS contrib_installs(install_id TEXT PRIMARY KEY, token_hash TEXT NOT NULL UNIQUE, created INTEGER NOT NULL, terms_version TEXT NOT NULL, terms_hash TEXT NOT NULL,
    revoked_at INTEGER, day_count INTEGER NOT NULL DEFAULT 0, day TEXT NOT NULL DEFAULT '', product TEXT NOT NULL DEFAULT 'hermit');
CREATE TABLE IF NOT EXISTS contrib_consents(id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, install_id TEXT NOT NULL, version TEXT NOT NULL, hash TEXT NOT NULL,
    action TEXT NOT NULL CHECK(action IN ('give','revoke')));
CREATE TRIGGER IF NOT EXISTS contrib_consents_no_update BEFORE UPDATE ON contrib_consents BEGIN SELECT RAISE(ABORT, 'the consent log is append only'); END;
CREATE TRIGGER IF NOT EXISTS contrib_consents_no_delete BEFORE DELETE ON contrib_consents BEGIN SELECT RAISE(ABORT, 'the consent log is append only'); END;
CREATE TABLE IF NOT EXISTS contrib_items(install_id TEXT NOT NULL, item_id TEXT NOT NULL, PRIMARY KEY(install_id, item_id));
"""
_READY: set = set()
_INIT_LOCK = threading.Lock()


def _setup(c) -> None:
    """Creates the tables. An inbox made before pull mode has no 'leased' state and no lease column; SQLite cannot change a CHECK, so that table is rebuilt once with its rows kept."""
    c.executescript(DDL + INBOX_DDL)
    if "product" not in {r[1] for r in c.execute("PRAGMA table_info(contrib_installs)").fetchall()}:
        c.execute("ALTER TABLE contrib_installs ADD COLUMN product TEXT NOT NULL DEFAULT 'hermit'")      # an install made before Phantom is a Hermit one
    row = c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='contrib_inbox'").fetchone()
    if row and "'leased'" not in row[0]:
        c.executescript("ALTER TABLE contrib_inbox RENAME TO contrib_inbox_old;" + INBOX_DDL +
                        "INSERT INTO contrib_inbox(chat_id, install_id, content_hash, messages, size, created, state, attempts, not_before) "
                        "SELECT chat_id, install_id, content_hash, messages, size, created, state, attempts, not_before FROM contrib_inbox_old; DROP TABLE contrib_inbox_old;")
    if "claude" not in {r[1] for r in c.execute("PRAGMA table_info(contrib_inbox)").fetchall()}:
        c.execute("ALTER TABLE contrib_inbox ADD COLUMN claude INTEGER NOT NULL DEFAULT 0")          # 1: shared under an agreement that names Claude as a reader


def claude_wanted(flag) -> bool:
    """Whether Claude reads this chat beside Hermit: the person agreed to it, and the owner's Claude login switch is on."""
    import engine_connector
    return bool(flag) and engine_connector._claude_login_on()


def claude_here() -> bool:
    """Whether the engine this process reads with has both Hermit and Claude."""
    import engine_connector
    try:
        engines = {e["key"]: e for e in engine_connector._get("/api/options", 5)["engines"]}
    except Exception:
        return False
    return all(engines.get(k, {}).get("available") for k in ("ollama", "claude_cli"))


@contextlib.contextmanager
def _db(immediate: bool = False):
    """The teach database with the contribution tables. immediate: take the write lock at once (read, decide, write without another writer in between)."""
    with T.db() as c:
        if T.PATH not in _READY:
            with _INIT_LOCK:
                if T.PATH not in _READY:
                    _setup(c); _READY.add(T.PATH)
        if immediate:
            c.execute("BEGIN IMMEDIATE")
        yield c


def _now() -> int:
    return int(time.time())


# ---- the terms (served and hashed without the DRAFT comment) and the raters' agreement
def _read_text(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        raw = f.read()
    raw = re.sub(r"<!--.*?-->", "", raw, flags=re.S).replace("\r\n", "\n").strip()
    first, _, rest = raw.partition("\n")
    m = re.fullmatch(r"version:\s*(\S+)", first.strip())
    if not m:
        raise RuntimeError("the first line of " + os.path.basename(path) + " must be 'version: ...'")
    return {"version": m.group(1), "text": rest.strip()}


def _product(x) -> str:
    return x if x in TERMS_PATHS else "hermit"


def terms(product: str = "hermit") -> dict:
    """{"version", "text", "hash"}. hash = sha256 of version + newline + text. Read from the file each time, so a changed text and version are served at once."""
    t = _read_text(TERMS_PATH if _product(product) == "hermit" else TERMS_PATHS[_product(product)])   # Hermit reads TERMS_PATH at call time (tests point it elsewhere)
    return {**t, "hash": hashlib.sha256((t["version"] + "\n" + t["text"]).encode("utf-8")).hexdigest()}


def agreement() -> dict:
    return _read_text(AGREEMENT_PATH)


def needs_agreement(email: str) -> bool:
    """A rater (not the owner) who has not accepted the current agreement. False while contributions are off."""
    if not config.CONTRIBUTE:
        return False
    v = agreement()["version"]
    with T.db() as c:
        return not c.execute("SELECT 1 FROM rater_agreements WHERE email=? AND version=?", (email.lower(), v)).fetchone()


def agree(email: str) -> str:
    v = agreement()["version"]
    with T.db() as c:
        c.execute("INSERT OR IGNORE INTO rater_agreements(email, ts, version) VALUES(?,?,?)", (email.lower(), _now(), v))
    return v


# ---- masking on receipt
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_URL = re.compile(r"(?:https?://|www\.)\S+", re.I)
_HANDLE = re.compile(r"(?<![\w@])@\w{2,}")
_PHONE = re.compile(r"(?<![\w.])\+?\(?\d[\d\s().-]{5,}\d(?![\w])")
_DATE = re.compile(r"\d{1,4}[-./]\d{1,2}[-./]\d{1,4}")


def mask_contacts(text: str) -> str:
    """E-mail addresses, links, @handles and phone numbers become [email], [link], [handle], [phone]. Dates and times are left alone."""
    text = _EMAIL.sub("[email]", text)
    text = _URL.sub("[link]", text)
    text = _HANDLE.sub("[handle]", text)

    def phone(m):
        s = m.group(0)
        return s if _DATE.fullmatch(s.strip()) or not 7 <= len(re.sub(r"\D", "", s)) <= 15 else "[phone]"
    return _PHONE.sub(phone, text)


def mask_chat(messages: list[dict]) -> list[dict]:
    """[{who, text, at}] -> the same with speakers as P1, P2 ..., names inside the text replaced and contact details masked. `at` is kept for cutting windows."""
    pre = [{"who": m["who"], "text": mask_contacts(m["text"]), "t": ""} for m in messages]
    out, _ = T.mask_who_report(pre)
    return [{"who": o["who"], "text": o["text"], "at": m["at"]} for o, m in zip(out, messages)]


# ---- the counter for register (memory only; the address itself is never kept)
_SALT = secrets.token_bytes(16)
_HITS: dict = {}
_HITS_LOCK = threading.Lock()


def client_ip(h) -> str:
    """The visitor's address for a counter. With HERMIT_CLIENT_IP_HEADER set (a proxy in front, such as Railway: X-Real-IP) that header, last entry when it is a list; the connecting address when the header is missing."""
    if config.CLIENT_IP_HEADER:
        v = (h.headers.get(config.CLIENT_IP_HEADER) or "").split(",")[-1].strip()[:64]
        if v:
            return v
    return h.client_address[0]


def _client_key(h) -> str:
    ip = client_ip(h)
    if not config.CLIENT_IP_HEADER and ip in ("127.0.0.1", "::1") and h.headers.get("CF-Connecting-IP"):         # behind the tunnel the connection comes from this machine; the tunnel sets this header
        ip = h.headers.get("CF-Connecting-IP").strip()[:64]
    return hashlib.sha256(_SALT + ip.encode()).hexdigest()


def _too_many(key: str) -> bool:
    """Counts this try; True when the key already had REGISTER_PER_HOUR tries in the last hour."""
    now = time.time()
    with _HITS_LOCK:
        if len(_HITS) > 5000:
            for k in [k for k, v in _HITS.items() if not v or v[-1] < now - 3600]:
                del _HITS[k]
        v = [t for t in _HITS.get(key, []) if t > now - 3600]
        over = len(v) >= REGISTER_PER_HOUR
        if not over:
            v.append(now)
        _HITS[key] = v
        return over


# ---- mail notices for the master (no personal data)
def _notify(subject: str, body: str, kind: str, html: str | None = None) -> None:
    def go():
        if html:
            mailout.send(config.MASTER_EMAIL, subject, body, kind, html=html)
        else:
            mailout.send(config.MASTER_EMAIL, subject, body, kind)
    if SYNC_MAIL:
        go()
    else:
        threading.Thread(target=go, daemon=True).start()


def _stamp() -> str:
    return time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())


# ---- http helpers
def _cors(h) -> list:
    """CORS for the allowed origins only: the origin is echoed back (never *), Vary: Origin always. No cookies are involved; the token is in the Authorization header."""
    hdr = [("Vary", "Origin")]
    o = (h.headers.get("Origin") or "").rstrip("/")
    if o and o in config.CONTRIB_ORIGINS:
        hdr += [("Access-Control-Allow-Origin", o), ("Access-Control-Allow-Methods", "GET, POST, OPTIONS"), ("Access-Control-Allow-Headers", "Authorization, Content-Type"), ("Access-Control-Max-Age", "600")]
    return hdr


def _origin_ok(h) -> bool:
    o = h.headers.get("Origin")
    return o is None or o.rstrip("/") in config.CONTRIB_ORIGINS


def _reply(h, code: int, obj: dict) -> None:
    h._json(code, obj, headers=_cors(h))


def _fail(h, code: int, msg: str) -> None:
    _reply(h, code, {"error": msg})


def _auth(h):
    """The install row for a valid, not revoked Bearer token, or None. Only a hash of the token is stored; compared in constant time."""
    a = h.headers.get("Authorization") or ""
    if not a.startswith("Bearer ") or not 20 <= len(a) <= 200:
        return None
    th = hashlib.sha256(a[7:].strip().encode()).hexdigest()
    with _db() as c:
        r = c.execute("SELECT * FROM contrib_installs WHERE token_hash=? AND revoked_at IS NULL", (th,)).fetchone()
    return r if r and hmac.compare_digest(r["token_hash"], th) else None


class _TooBig(Exception):
    pass


def _json_body(h, limit: int) -> dict:
    n = int(h.headers.get("Content-Length") or 0)
    if n > limit:
        left = min(n, 16 * 1024 * 1024)                                  # read and drop what was sent (up to 16 MB), so the sender can still read the answer
        while left > 0:
            got = h.rfile.read(min(left, 65536))
            if not got: break
            left -= len(got)
        raise _TooBig()
    if "application/json" not in (h.headers.get("Content-Type") or ""):
        raise ValueError("bad request")
    b = json.loads(h.rfile.read(n) or b"{}")
    if not isinstance(b, dict):
        raise ValueError("bad request")
    return b


# ---- routes
def options(h, p: str) -> None:
    """The preflight. 204 with the CORS headers for an allowed origin, 403 for any other origin. The worker routes are not for browsers: 404."""
    if p in WORKER_PATHS:
        return _fail(h, 404, "Not found")
    if not _origin_ok(h):
        return _fail(h, 403, "This address is not allowed")
    h._send(204, b"", headers=_cors(h))


def get(h, p: str) -> None:
    if p in WORKER_PATHS:
        return worker_get(h, p)
    if not _origin_ok(h):
        return _fail(h, 403, "This address is not allowed")
    if p == "/api/contribute/terms":
        return _reply(h, 200, terms(parse_qs(urlsplit(h.path).query).get("product", ["hermit"])[0]))
    if p == "/api/contribute/status":
        r = _auth(h)
        if not r:
            return _fail(h, 401, "Not allowed")
        with _db() as c:
            chats = c.execute("SELECT COUNT(*) FROM contrib_inbox WHERE install_id=?", (r["install_id"],)).fetchone()[0]
            wins = c.execute("SELECT COUNT(*) FROM contrib_items WHERE install_id=?", (r["install_id"],)).fetchone()[0]
        cur = terms(r["product"])
        return _reply(h, 200, {"install_id": r["install_id"], "consented": True, "revoked": False, "shared_chats": chats, "shared_windows": wins,
                               "terms_version": r["terms_version"], "needs_reconsent": r["terms_version"] != cur["version"] or r["terms_hash"] != cur["hash"]})
    return _fail(h, 404, "Not found")


def post(h, p: str) -> None:
    if p in WORKER_PATHS:
        return worker_post(h, p)
    if not _origin_ok(h):
        return _fail(h, 403, "This address is not allowed")
    try:
        if p == "/api/contribute/register":
            return register(h)
        if p == "/api/contribute/chat":
            return chat(h)
        if p == "/api/contribute/revoke":
            return revoke(h)
    except _TooBig:
        return _fail(h, 413, "That is too much to send at once")
    except (ValueError, TypeError, AttributeError):
        return _fail(h, 400, "Bad request")
    return _fail(h, 404, "Not found")


def _install_id(c) -> str:
    for _ in range(20):
        i = "INS-" + "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(6))
        if not c.execute("SELECT 1 FROM contrib_installs WHERE install_id=?", (i,)).fetchone():
            return i
    raise RuntimeError("could not make an install id")


def register(h) -> None:
    if _too_many(_client_key(h)):
        return _fail(h, 429, "Too many tries. Try again later.")
    b = _json_body(h, 4096)
    if b.get("consent") is not True:
        return _fail(h, 400, "Consent must be true")
    product = b.get("product", "hermit")
    if product not in TERMS_PATHS:
        return _fail(h, 400, "Unknown product")
    cur = terms(product)
    if b.get("terms_version") != cur["version"] or b.get("terms_hash") != cur["hash"]:
        return _fail(h, 409, "The terms have changed. Fetch them again.")
    iid, token = give(product, cur)
    _reply(h, 200, {"install_id": iid, "token": token})


def give(product: str, cur: dict) -> tuple[str, str]:
    """Records one "yes" to the sharing terms `cur` and makes the install that may share: (install id, its token)."""
    token = secrets.token_urlsafe(32)
    with _db(immediate=True) as c:
        iid = _install_id(c)
        c.execute("INSERT INTO contrib_installs(install_id, token_hash, created, terms_version, terms_hash, product) VALUES(?,?,?,?,?,?)", (iid, hashlib.sha256(token.encode()).hexdigest(), _now(), cur["version"], cur["hash"], product))
        c.execute("INSERT INTO contrib_consents(ts, install_id, version, hash, action) VALUES(?,?,?,?,'give')", (_now(), iid, cur["version"], cur["hash"]))
        total = c.execute("SELECT COUNT(*), SUM(revoked_at IS NULL) FROM contrib_installs").fetchone()
    log.info("contribute register %s terms=%s", iid, cur["version"])
    _notify(f"{'Phantom' if product == 'phantom' else 'Hermit'}: a person agreed to share chats ({iid})",
            f"Time: {_stamp()}\nInstall: {iid}\nTerms version: {cur['version']}\nInstalls so far: {total[0]} ({total[1] or 0} not revoked)\n\nThis notice holds no personal data.\n", "contribute.register",
            mail_html.render("phantom" if product == "phantom" else "hermit", "New chat sharer", "A person agreed to share chats to help teach " + ("Phantom" if product == "phantom" else "Hermit") + ". This notice holds no personal data.",
                             [("Install", iid), ("Terms version", cur["version"]), ("Installs so far", f"{total[0]} ({total[1] or 0} still sharing)"), ("Time", _stamp())], "Open Teach in Master", f"{config.PUBLIC_URL}/teach.html"))
    return iid, token


def _valid_messages(raw) -> list[dict] | None:
    if not isinstance(raw, list) or not MIN_MESSAGES <= len(raw) <= MAX_MESSAGES:
        return None
    out = []
    for m in raw:
        if not isinstance(m, dict) or not isinstance(m.get("who"), str) or not isinstance(m.get("text"), str) or len(m["who"]) > 200:
            return None
        at = m.get("at")
        if at is not None and (not isinstance(at, str) or len(at) > 40):
            return None
        if len(m["text"]) > MAX_TEXT:
            return None
        out.append({"who": m["who"], "text": m["text"], "at": at})
    return out


def chat(h) -> None:
    inst = _auth(h)
    if not inst:
        return _fail(h, 401, "Not allowed")
    cur = terms(inst["product"])
    if (inst["terms_version"], inst["terms_hash"]) != (cur["version"], cur["hash"]):
        return _fail(h, 409, "The sharing terms changed. Read and agree again in Settings, under Sharing for training.")
    b = _json_body(h, MAX_BODY)
    if b.get("rights") is not True:
        return _fail(h, 400, "Confirm that you have the right to share this chat")
    msgs = _valid_messages(b.get("messages"))
    if msgs is None:
        return _fail(h, 400, f"A chat has {MIN_MESSAGES} to {MAX_MESSAGES} messages, each with who and text of at most {MAX_TEXT} characters")
    masked = mask_chat(msgs)
    chash = hashlib.sha256(json.dumps([[m["who"], m["text"]] for m in masked], ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    body = json.dumps(masked, ensure_ascii=False)
    cid, day = secrets.token_hex(8), time.strftime("%Y-%m-%d", time.gmtime())
    with _db(immediate=True) as c:
        r = c.execute("SELECT revoked_at, day, day_count FROM contrib_installs WHERE install_id=?", (inst["install_id"],)).fetchone()
        if not r or r["revoked_at"] is not None:
            return _fail(h, 401, "Not allowed")
        if c.execute("SELECT 1 FROM contrib_inbox WHERE install_id=? AND content_hash=?", (inst["install_id"], chash)).fetchone():
            return _reply(h, 200, {"accepted": True, "duplicate": True})
        if r["day"] == day and r["day_count"] >= DAILY_CAP:
            return _fail(h, 429, f"At most {DAILY_CAP} chats a day. Try again tomorrow.")
        c.execute("UPDATE contrib_installs SET day=?, day_count=? WHERE install_id=?", (day, (r["day_count"] + 1) if r["day"] == day else 1, inst["install_id"]))
        c.execute("INSERT INTO contrib_inbox(chat_id, install_id, content_hash, messages, size, created, claude) VALUES(?,?,?,?,?,?,?)", (cid, inst["install_id"], chash, atrest.enc_text(body), len(body), _now(), int(inst["product"] == "hermit")))
        pos = c.execute("SELECT COUNT(*) FROM contrib_inbox WHERE state IN ('pending','working','leased')").fetchone()[0]
    log.info("contribute chat accepted %s messages=%d", inst["install_id"], len(masked))
    start_worker()
    _reply(h, 202, {"accepted": True, "chat_id": cid, "position": pos})


_CANCELLED: set = set()                    # installs revoked while a chat of theirs was being read


def revoke(h) -> None:
    inst = _auth(h)
    if not inst:
        return _fail(h, 401, "Not allowed")
    iid = inst["install_id"]
    _CANCELLED.add(iid)
    with _db(immediate=True) as c:
        if not c.execute("UPDATE contrib_installs SET revoked_at=? WHERE install_id=? AND revoked_at IS NULL", (_now(), iid)).rowcount:
            return _fail(h, 401, "Not allowed")
        waiting = c.execute("SELECT COUNT(*) FROM contrib_inbox WHERE install_id=? AND state!='done'", (iid,)).fetchone()[0]
        c.execute("DELETE FROM contrib_inbox WHERE install_id=?", (iid,))
        mine = [r[0] for r in c.execute("SELECT item_id FROM contrib_items WHERE install_id=?", (iid,))]
        c.execute("DELETE FROM contrib_items WHERE install_id=?", (iid,))
        gone = 0
        for item in mine:
            if not c.execute("SELECT 1 FROM contrib_items WHERE item_id=?", (item,)).fetchone():       # an item another install also sent stays until that install revokes too
                gone += T.delete_item(item, c)
        c.execute("INSERT INTO contrib_consents(ts, install_id, version, hash, action) VALUES(?,?,?,?,'revoke')", (_now(), iid, inst["terms_version"], inst["terms_hash"]))
    store.audit("contributor:" + iid, "contribute.revoke", None, f"{gone} windows")
    import asclepios_train
    asclepios_train.sync()      # the copies the Research Lab holds leave with the chats
    log.info("contribute revoke %s inbox=%d items=%d", iid, waiting, gone)
    _notify(f"Hermit: a person stopped sharing ({iid})",
            f"Time: {_stamp()}\nInstall: {iid}\nTerms version: {inst['terms_version']}\nChats removed from the waiting list: {waiting}\nWindows removed from the queue: {gone}\n\nThis notice holds no personal data.\n", "contribute.revoke",
            mail_html.render("hermit", "A sharer stopped sharing", "A person withdrew consent to share chats. Their waiting chats and queued windows were deleted. This notice holds no personal data.",
                             [("Install", iid), ("Terms version", inst["terms_version"]), ("Chats removed from the waiting list", waiting), ("Windows removed from the queue", gone), ("Time", _stamp())], "Open Teach in Master", f"{config.PUBLIC_URL}/teach.html"))
    _reply(h, 200, {"revoked": True, "inbox_deleted": waiting, "items_deleted": gone})


# ---- the worker: one thread, one chat at a time
class _Job(dict):
    """The job dict teach_ingest.process fills. It reads as cancelled as soon as the install is revoked."""
    def __init__(self, install_id: str):
        super().__init__(state="queued", step="file", error=None, cancel=False, claude=False, source="contribute")
        self.install_id = install_id

    def get(self, k, d=None):
        if k == "cancel":
            return bool(super().get("cancel")) or self.install_id in _CANCELLED
        return super().get(k, d)


_WLOCK = threading.Lock()
_WORKER = None


def start_worker() -> None:
    """Starts the worker thread if none is running. Called when a chat is accepted and at boot. In pull mode nothing starts: the chat waits for the pull worker."""
    global _WORKER
    if config.CONTRIB_WORKER != "local":
        return
    with _WLOCK:
        if _WORKER is not None and _WORKER.is_alive():
            return
        _WORKER = threading.Thread(target=_loop, daemon=True, name="contribute-worker")
        _WORKER.start()


def resume() -> None:
    """At boot: a chat that was being read when the program stopped goes back to waiting; the worker starts if anything is waiting.
    Pull mode: nothing starts, and a lease stays as it is (the pull worker may still be reading; an expired lease is released by the next pending call)."""
    if config.CONTRIB_WORKER != "local":
        return
    with _db() as c:
        c.execute("UPDATE contrib_inbox SET state='pending' WHERE state IN ('working','leased')")
        n = c.execute("SELECT COUNT(*) FROM contrib_inbox WHERE state='pending'").fetchone()[0]
    if n:
        start_worker()


def startup() -> None:
    """Called by server.main() when contributions are on: checks the pull worker's settings, then resume()."""
    if config.WORKER_KEY and (len(config.WORKER_KEY) < config.WORKER_KEY_MIN or config.WORKER_KEY == config.INGEST_KEY):
        raise SystemExit(f"HERMIT_WORKER_KEY must be at least {config.WORKER_KEY_MIN} characters and must not be the ingest key.")
    if config.CONTRIB_WORKER == "pull":
        if not config.WORKER_KEY:
            log.warning("HERMIT_CONTRIB_WORKER=pull but HERMIT_WORKER_KEY is not set: shared chats will wait unread, the pull routes answer 404")
        log.info("contributions on, chats are read by the pull worker (no reader thread here)")
    resume()


def _link(install_id: str, item_id: str) -> None:
    """Records that this install's chat is in the queue as item_id. If the install was revoked in the meantime the window is removed again at once (unless another install also sent it)."""
    with _db(immediate=True) as c:
        live = c.execute("SELECT 1 FROM contrib_installs WHERE install_id=? AND revoked_at IS NULL", (install_id,)).fetchone()
        if live:
            c.execute("INSERT OR IGNORE INTO contrib_items(install_id, item_id) VALUES(?,?)", (install_id, item_id))
        elif not c.execute("SELECT 1 FROM contrib_items WHERE item_id=?", (item_id,)).fetchone():
            T.delete_item(item_id, c)


def _next():
    now = _now()
    with _db(immediate=True) as c:
        rows = c.execute("SELECT chat_id, install_id, messages, attempts, claude FROM contrib_inbox WHERE state='pending' AND not_before<=? ORDER BY created", (now,)).fetchall()
        both = any(claude_wanted(x["claude"]) for x in rows) and claude_here()
        r = next((x for x in rows if both or not claude_wanted(x["claude"])), None)
        if not r:
            if rows:                                                     # waiting for Claude: look again later
                return None, now + RETRY_DELAY
            return None, c.execute("SELECT MIN(not_before) FROM contrib_inbox WHERE state='pending'").fetchone()[0]
        c.execute("UPDATE contrib_inbox SET state='working' WHERE chat_id=?", (r["chat_id"],))
        return dict(r), None


def _finish(chat_id: str, state: str, attempts: int, delay: int = 0) -> None:
    """done and failed rows drop their text (the queue holds the windows that were chosen); a row that will be tried again keeps it."""
    with _db(immediate=True) as c:
        if state == "retry":
            c.execute("UPDATE contrib_inbox SET state='pending', attempts=?, not_before=? WHERE chat_id=?", (attempts, _now() + delay, chat_id))
        else:
            c.execute("UPDATE contrib_inbox SET state=?, attempts=?, messages='[]' WHERE chat_id=?", (state, attempts, chat_id))


def _prefix_for(install_id: str) -> str:
    """Chats shared from Phantom go to the Phantom engine's pool (ids phn-), those from Hermit to real:app (ids app-)."""
    with _db() as c:
        r = c.execute("SELECT product FROM contrib_installs WHERE install_id=?", (install_id,)).fetchone()
    return "phn-" if r and r["product"] == "phantom" else "app-"


def _run_one(row: dict) -> None:
    import teach_routes as TR
    job = _Job(row["install_id"])
    jid = "c" + secrets.token_hex(5)
    while True:                                                           # never at the same time as an import the owner started
        with TR._JOBS_LOCK:
            if not any(j["state"] in ("queued", "reading") for j in TR._JOBS.values()):
                TR._JOBS[jid] = job; job.update(state="reading", id=jid)
                break
        time.sleep(BUSY_WAIT)
    try:
        msgs = json.loads(atrest.dec_text(row["messages"]))
        claude = claude_wanted(row.get("claude"))
        I.process(job, msgs, claude, 1.0 if claude else 0.10, id_prefix=_prefix_for(row["install_id"]), on_item=lambda item: _link(row["install_id"], item))
        _finish(row["chat_id"], "done", row["attempts"] + 1)
    except I.Cancelled:
        pass                                                              # revoked: the row is already gone
    except atrest.Locked:                                                 # the storage key is missing or wrong: the chat waits, and no try is counted against it
        _finish(row["chat_id"], "retry", row["attempts"], RETRY_DELAY)
    except Exception as e:
        log.warning("contribute chat could not be read: %s", type(e).__name__)
        n = row["attempts"] + 1
        permanent = str(e).startswith("No chat in the file has")
        _finish(row["chat_id"], "failed" if permanent or n >= RETRY_MAX else "retry", n, RETRY_DELAY)
    finally:
        with TR._JOBS_LOCK:
            TR._JOBS.pop(jid, None)


def _loop() -> None:
    global _WORKER
    while True:
        try:
            row, later = _next()
            if row is None:
                with _WLOCK:                                              # re-check while holding the lock: a chat may have arrived while this thread was deciding to stop
                    with _db() as c:
                        waiting = c.execute("SELECT COUNT(*) FROM contrib_inbox WHERE state='pending'").fetchone()[0]
                    if not waiting:
                        _WORKER = None
                        return
                time.sleep(min(30, max(1, (later or 0) - _now())) if later else 1)
                continue
            _run_one(row)
        except Exception as e:                                            # the worker must not die
            log.warning("contribute worker: %s", type(e).__name__)
            time.sleep(2)


# ---- pull mode: the routes of the pull worker (X-Hermit-Worker-Key). The key opens these three routes and nothing else; no other key opens them.
_WHITS: dict = {}
_WBAD: dict = {}


def _recent(d: dict, key: str, window: float, now: float) -> list:
    if len(d) > 5000:
        for k in [k for k, v in d.items() if not v or v[-1] < now - window]:
            del d[k]
    return [t for t in d.get(key, []) if t > now - window]


def _worker_gate(h) -> bool:
    """True when this call may use a worker route. Otherwise the answer has been sent: 404 with no worker key set, 403 from a browser (an Origin header), 429 over the limits, 401 for a wrong or missing key.
    The comparison is constant time; the ingest key never opens these routes, even if the two keys were set to the same text."""
    if not config.WORKER_KEY:
        _fail(h, 404, "Not found"); return False
    if h.headers.get("Origin") is not None:
        h._json(403, {"error": "This address is not allowed"}); return False
    k, now = _client_key(h), time.time()
    with _HITS_LOCK:
        calls, bad = _recent(_WHITS, k, 60, now), _recent(_WBAD, k, WORKER_BAD_WINDOW, now)
        over = len(calls) >= WORKER_PER_MINUTE or len(bad) >= WORKER_BAD_KEYS
        if not over:
            calls.append(now)
        _WHITS[k] = calls
    if over:
        h._json(429, {"error": "Too many calls. Try again later."}); return False
    given = (h.headers.get("X-Hermit-Worker-Key") or "").encode("utf-8", "replace")
    ok = hmac.compare_digest(given, config.WORKER_KEY.encode()) and not hmac.compare_digest(given, config.INGEST_KEY.encode())
    if not ok:
        with _HITS_LOCK:
            _WBAD[k] = _recent(_WBAD, k, WORKER_BAD_WINDOW, now) + [now]
        h._json(401, {"error": "Not allowed"}); return False
    return True


def _expire_leases(c, now: int) -> None:
    """A lease that ran out ends: the chat is offered again, and the try counts. The third failed try marks it failed and drops its text."""
    for r in c.execute("SELECT chat_id, attempts FROM contrib_inbox WHERE state='leased' AND lease_until<=?", (now,)).fetchall():
        n = r["attempts"] + 1
        if n >= RETRY_MAX:
            c.execute("UPDATE contrib_inbox SET state='failed', attempts=?, lease_until=0, messages='[]' WHERE chat_id=?", (n, r["chat_id"]))
        else:
            c.execute("UPDATE contrib_inbox SET state='pending', attempts=?, lease_until=0, not_before=? WHERE chat_id=?", (n, now, r["chat_id"]))


def lease(limit: int, now: int | None = None, both: bool = False) -> list[dict]:
    """Leases up to `limit` waiting chats for LEASE_SECONDS, oldest first. Returns [{"chat_id", "messages": [{who, text, at}]}] (the masked text; never the install id)."""
    now = _now() if now is None else now
    out = []
    with _db(immediate=True) as c:
        _expire_leases(c, now)
        for r in c.execute("SELECT chat_id, messages, claude FROM contrib_inbox WHERE state='pending' AND not_before<=? ORDER BY created, chat_id", (now,)).fetchall():
            if len(out) >= limit:
                break
            claude = claude_wanted(r["claude"])
            if claude and not both:                                      # it waits for a worker that can read with Hermit and Claude
                continue
            c.execute("UPDATE contrib_inbox SET state='leased', lease_until=? WHERE chat_id=?", (now + LEASE_SECONDS, r["chat_id"]))
            out.append({"chat_id": r["chat_id"], **({"claude": True} if claude else {}), "messages": [{"who": m["who"], "text": m["text"], "at": m.get("at")} for m in json.loads(atrest.dec_text(r["messages"]))]})
    return out


def worker_get(h, p: str) -> None:
    if p not in (WORKER_PATHS[0], WORKER_PATHS[3], WORKER_PATHS[4]):
        return _fail(h, 404, "Not found")
    if not _worker_gate(h):
        return
    if p in (WORKER_PATHS[3], WORKER_PATHS[4]):                     # Teach answers for training on the owner's Mac: the same rows as the owner's export (masked, consent only, no gold)
        held = p.endswith("heldout")
        rows = T.export_rows(held)
        store.audit("mac", "teach.export." + ("heldout" if held else "train"), None, f"{len(rows)} rows, worker key")
        body = ("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + ("\n" if rows else "")).encode()
        return h._send(200, body, "application/x-ndjson")
    q = parse_qs(urlsplit(h.path).query).get("limit", ["1"])[0]
    if not q.isdigit() or not 1 <= int(q) <= PULL_MAX:
        return h._json(400, {"error": f"limit is a number from 1 to {PULL_MAX}"})
    chats = lease(int(q), both=parse_qs(urlsplit(h.path).query).get("claude", [""])[0] == "1")
    if chats:
        log.info("contribute lease chats=%d", len(chats))
    h._json(200, {"chats": chats})


_REASON = re.compile(r"[a-z0-9_.-]{1,40}")
_ITEM_ID = re.compile(r"app-[0-9a-f]{24}")


def _check_item(it) -> dict:
    """One item of a complete call, checked like load_items checks one (T.add_item does the rest when it is stored). Raises ValueError. Returns the arguments for T.add_item."""
    if not isinstance(it, dict):
        raise ValueError("an item is an object")
    iid = it.get("id")
    if not isinstance(iid, str) or not _ITEM_ID.fullmatch(iid):
        raise ValueError("an item id starts with app- and has 24 hex characters")
    if it.get("source") not in ("real", "real:app"):
        raise ValueError("source must be real:app")
    msgs = it.get("messages")
    if not isinstance(msgs, list) or not 2 <= len(msgs) <= T.MAX_MSG:
        raise ValueError(f"a window has 2 to {T.MAX_MSG} messages")
    clean = []
    for m in msgs:
        if not isinstance(m, dict) or not isinstance(m.get("who"), str) or not isinstance(m.get("text"), str) or len(m["who"]) > 200 or len(m["text"]) > MAX_TEXT:
            raise ValueError("a message has who and text")
        clean.append({"who": m["who"], "text": m["text"], "t": str(m.get("t") or "")[:8]})
    a, b = it.get("a") or {}, it.get("b") or {}
    if not isinstance(a, dict) or not isinstance(b, dict):
        raise ValueError("a and b are objects")
    T._clean_marks(a, len(clean)); T._clean_marks(b, len(clean))               # marks inside the window, as add_item will check again
    ra, rb = it.get("reader_a") or "ollama", it.get("reader_b") or "rules"
    if ra not in ("ollama", "rules") or rb not in ("ollama", "rules", "claude"):
        raise ValueError("readers are ollama, rules or claude")
    stages = it.get("stages")
    if stages is not None and not isinstance(stages, list):
        raise ValueError("stages is a list")
    pattern = it.get("pattern")
    if pattern is not None and (not isinstance(pattern, str) or (pattern != P.NONE and pattern not in P.KEYS)):
        raise ValueError("pattern is a key of the pattern library or none")
    if stages and (len(stages) != len(clean) or any((not isinstance(x, int)) or isinstance(x, bool) or not 0 <= x <= 4 for x in stages)):
        raise ValueError("stages are one number from 0 to 4 per message")
    return {"item_id": iid, "source": "real", "messages": clean, "a": a, "b": b, "reader_a": ra, "reader_b": rb, "consent": True, "pattern": pattern, "stages": stages,
            "suggestions": it.get("suggestions")}


def _gone(h):
    h._json(410, {"error": "This chat is not waiting any more"})


def complete(h) -> None:
    b = _json_body(h, COMPLETE_MAX_BODY)
    cid = b.get("chat_id")
    items = b.get("items")
    stats = b.get("stats") or {}
    if not isinstance(cid, str) or not 1 <= len(cid) <= 64 or not isinstance(items, list) or len(items) > COMPLETE_MAX_ITEMS or not isinstance(stats, dict):
        return h._json(400, {"error": "Bad request"})
    args = [_check_item(it) for it in items]                                    # all checked before any is stored
    with _db(immediate=True) as c:
        _expire_leases(c, _now())
        row = c.execute("SELECT install_id, state, claude FROM contrib_inbox WHERE chat_id=?", (cid,)).fetchone()
        live = row and c.execute("SELECT 1 FROM contrib_installs WHERE install_id=? AND revoked_at IS NULL", (row["install_id"],)).fetchone()
    if not row or not live:
        return _gone(h)                                                         # revoked while the chat was being read: nothing is stored
    if row["state"] == "done":
        return h._json(200, {"ok": True, "already_done": True, "added": 0, "skipped": 0})
    if row["state"] not in ("leased", "pending"):
        return h._json(409, {"error": "This chat is not waiting for the pull worker"})
    if not row["claude"] and any(a["reader_b"] == "claude" for a in args):
        return h._json(400, {"error": "This chat was not shared for Claude to read"})
    added = skipped = 0
    if _prefix_for(row["install_id"]) == "phn-":                                # a chat shared from Phantom belongs to the Phantom engine's pool
        for a in args:
            a["item_id"] = "phn-" + a["item_id"][4:]
    for a in args:                                                              # T.add_item is the one writer, as in the in-process worker; _link then records it, or removes it again if the install was revoked meanwhile
        ok = T.add_item(**a)
        added += ok; skipped += (not ok)
        _link(row["install_id"], a["item_id"])
    with _db(immediate=True) as c:
        if not c.execute("SELECT 1 FROM contrib_installs WHERE install_id=? AND revoked_at IS NULL", (row["install_id"],)).fetchone() or \
                not c.execute("SELECT 1 FROM contrib_inbox WHERE chat_id=?", (cid,)).fetchone():
            return _gone(h)
        c.execute("UPDATE contrib_inbox SET state='done', attempts=attempts+1, lease_until=0, messages='[]' WHERE chat_id=?", (cid,))
    n = {str(k)[:40]: v for k, v in stats.items() if isinstance(v, int) and not isinstance(v, bool)}
    log.info("contribute chat read by the pull worker added=%d skipped=%d %s", added, skipped, " ".join(f"{k}={v}" for k, v in sorted(n.items())[:20]))
    h._json(200, {"ok": True, "added": added, "skipped": skipped})


def fail(h) -> None:
    b = _json_body(h, 4096)
    cid, reason = b.get("chat_id"), b.get("reason")
    if not isinstance(cid, str) or not 1 <= len(cid) <= 64 or not isinstance(reason, str) or not _REASON.fullmatch(reason):
        return h._json(400, {"error": "Bad request"})
    now = _now()
    with _db(immediate=True) as c:
        _expire_leases(c, now)
        row = c.execute("SELECT state, attempts FROM contrib_inbox WHERE chat_id=?", (cid,)).fetchone()
        if not row:
            return _gone(h)
        if row["state"] != "leased":                                            # already released (the lease ran out and was counted) or finished: nothing more to count
            return h._json(200, {"ok": True, "released": False})
        n = row["attempts"] + 1
        if reason in PERMANENT_REASONS or n >= RETRY_MAX:
            c.execute("UPDATE contrib_inbox SET state='failed', attempts=?, lease_until=0, messages='[]' WHERE chat_id=?", (n, cid))
            state = "failed"
        else:
            c.execute("UPDATE contrib_inbox SET state='pending', attempts=?, lease_until=0, not_before=? WHERE chat_id=?", (n, now + RETRY_DELAY, cid))
            state = "pending"
    log.warning("contribute chat could not be read by the pull worker: %s (try %d, now %s)", reason, n, state)
    h._json(200, {"ok": True, "released": True, "state": state})


TRAINER_PATHS = (WORKER_PATHS[3], WORKER_PATHS[4], WORKER_PATHS[5])          # the three routes of the Mac training agent
TRAINER_STATES = ("starting", "running", "completed", "failed", "stopped")


def _clip(v, n):
    return str(v)[:n] if isinstance(v, (str, int, float)) and not isinstance(v, bool) else None


def clean_trainer_status(b: dict) -> dict:
    """What the Mac training agent may tell Master: a job id, a state, the step it is on and plain numbers. Text is cut short and only known fields are kept; no chat text ever belongs here."""
    st = _clip(b.get("state"), 20)
    if st not in TRAINER_STATES:
        raise ValueError("bad state")
    num = lambda v: v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    steps = [{"name": _clip(x.get("name"), 40), "at": num(x.get("at"))} for x in (b.get("steps") or [])[-20:] if isinstance(x, dict)]
    counts = {k: int(b["dataset"][k]) for k in ("items", "train", "valid") if isinstance(b.get("dataset"), dict) and isinstance(b["dataset"].get(k), int)}
    return {"job": _clip(b.get("job"), 60), "kind": _clip(b.get("kind"), 20), "state": st, "step": _clip(b.get("step"), 40), "started": num(b.get("started")),
            "finished": num(b.get("finished")), "error": _clip(b.get("error"), 300), "steps": steps, "dataset": counts, "received": int(time.time())}


def trainer_status() -> dict | None:
    try:
        return json.loads(store.get_setting("trainer_status", "") or "null")
    except ValueError:
        return None


def worker_post(h, p: str) -> None:
    if p not in WORKER_PATHS[1:3] + (WORKER_PATHS[5],):
        return _fail(h, 404, "Not found")
    if not _worker_gate(h):
        return
    try:
        if p == WORKER_PATHS[5]:
            store.set_setting("trainer_status", json.dumps(clean_trainer_status(_json_body(h, 8192))))
            return h._json(200, {"ok": True})
        complete(h) if p == WORKER_PATHS[1] else fail(h)
    except _TooBig:
        h._json(413, {"error": "That is too much to send at once"})
    except (ValueError, TypeError, AttributeError, KeyError):
        h._json(400, {"error": "Bad request"})


# ---- the owner's view and the invites
def contributors() -> dict:
    with _db() as c:
        rows = c.execute("""SELECT i.install_id, i.created, i.terms_version, i.revoked_at,
              (SELECT COUNT(*) FROM contrib_inbox x WHERE x.install_id=i.install_id) chats,
              (SELECT COUNT(*) FROM contrib_inbox x WHERE x.install_id=i.install_id AND x.state IN ('pending','working','leased')) pending,
              (SELECT COUNT(*) FROM contrib_items y WHERE y.install_id=i.install_id) windows
              FROM contrib_installs i ORDER BY i.created DESC, i.install_id""").fetchall()
        states = {r[0]: r[1] for r in c.execute("SELECT state, COUNT(*) FROM contrib_inbox GROUP BY state")}
    inbox = {"waiting": states.get("pending", 0), "reading": states.get("working", 0) + states.get("leased", 0), "failed": states.get("failed", 0), "done": states.get("done", 0), "mode": config.CONTRIB_WORKER}
    return {"inbox": inbox, "installs": [{"install_id": r["install_id"], "consented_at": r["created"], "terms_version": r["terms_version"], "chats": r["chats"], "pending": r["pending"],
                          "windows": r["windows"], "revoked_at": r["revoked_at"]} for r in rows], "outbox": len(mailout.list_outbox())}


def send_invite(email: str, rater_id: str, link: str) -> str:
    """The invite mail for a rater: ID, link (72 hours), what the work is, the confidentiality line, who to ask. No password is made or sent. Returns the mailer's answer."""
    url = config.PUBLIC_URL + link
    body = (f"Hello,\n\nYou have been invited to help rate chats for Felixa Hermit. Your rater ID is {rater_id}. It is the only name your answers carry.\n\n"
            f"Use this link to choose your own password and set up your authenticator. It works for 72 hours:\n{url}\n\n"
            "The work: you read short chats in which the speakers are shown as P1, P2 and so on, and you mark where the mood turns tense, where it escalates and where someone tries to calm it. "
            "It takes a few minutes per chat and you can stop any time.\n\n"
            "Please keep every chat you see confidential. Do not copy, share or discuss them. You will be asked to agree to this in writing the first time you sign in.\n\n"
            f"Questions: write to {config.MASTER_EMAIL}.\n")
    html = mail_html.to_customer("Rate chats for Felixa Hermit",
                                 "You have been invited to help rate chats. Choose your own password and set up your authenticator; the link works for 72 hours. You read short chats with the speakers shown as P1, P2 and so on, "
                                 f"and mark where the mood turns tense. Please keep every chat confidential. Questions: write to {config.MASTER_EMAIL}.",
                                 [("Your rater ID", rater_id)], "Choose your password", url)
    return mailout.send(email, "Your invitation to rate chats for Felixa Hermit", body, "invite", html=html)
