"""Keys for the sources (YouTube, Reddit, Twitch) live in Master, once per organization.

A person who needs one asks for it in the Hermit app. Master e-mails the owner. The owner approves the request and adds the key
when it is ready (the same day or later). From then on every person of that organization who uses the function gets the key from
Master; nobody pastes it anywhere. Keys are stored encrypted (vault.py) in org_sources and are never listed, only fetched by name.

Who may ask and fetch: a signed-in member of the Hermit page (gateway cookie) or an install with a licence token. Who decides: the owner.
"""
from __future__ import annotations
import contextlib, os, re, secrets, threading, time
import config, store, vault
import mailout, mail_html

DDL = """CREATE TABLE IF NOT EXISTS key_requests(id TEXT PRIMARY KEY, ts INTEGER NOT NULL, org_id TEXT NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    source TEXT NOT NULL, who TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','denied','done')), decided_ts INTEGER);
CREATE INDEX IF NOT EXISTS ix_keyreq ON key_requests(org_id, source, status);"""
_READY: set = set()
_LOCK = threading.Lock()
LABEL = {"youtube": "YouTube", "reddit": "Reddit", "twitch": "Twitch"}
PER_ORG_OPEN = 20          # open requests an organization may have at once (a flood stops here)


@contextlib.contextmanager
def _Conn():
    with store.db() as c:
        if config.DB_PATH not in _READY:
            with _LOCK:
                if config.DB_PATH not in _READY:
                    c.executescript(DDL); c.commit(); _READY.add(config.DB_PATH)
        yield c


def _now() -> int:
    return int(time.time())


def _mail(to: str, subject: str, body: str, kind: str, html: str | None = None) -> None:
    threading.Thread(target=lambda: mailout.send(to, subject, body, kind, html=html) if html else mailout.send(to, subject, body, kind), daemon=True).start()


APP_URL = os.environ.get("HERMIT_APP_URL", "https://app.felixahealth.com").rstrip("/")      # where customers open the Hermit app; the button in their mails


def _org_name_now(org_id: str) -> str:
    with _Conn() as c:
        return _org_name(c, org_id)


def _org_name(c, org_id: str) -> str:
    r = c.execute("SELECT name FROM orgs WHERE id=?", (org_id,)).fetchone()
    return r["name"] if r else org_id


def status(org_id: str) -> dict:
    """{source: state} for one organization. state: ready (a key is in Master), approved (waiting for the key), requested, denied, none. No secret."""
    out = {}
    with _Conn() as c:
        have = {r["source"] for r in c.execute("SELECT source FROM org_sources WHERE org_id=?", (org_id,))}
        last = {}
        for r in c.execute("SELECT source, status FROM key_requests WHERE org_id=? ORDER BY ts", (org_id,)):
            last[r["source"]] = r["status"]
    for s in store.SOURCE_KINDS:
        if s in have: out[s] = "ready"
        else: out[s] = {"pending": "requested", "approved": "approved", "denied": "denied"}.get(last.get(s), "none")
    return {"org_id": org_id, "services": out, "labels": LABEL}


def request(org_id: str, who: str, source: str, note: str = "") -> dict:
    if source not in store.SOURCE_KINDS: raise ValueError("unknown source")
    who = (who or "someone").strip()[:120]; note = (note or "").strip()[:300]
    with _Conn() as c:
        if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone(): raise ValueError("unknown organization")
        if c.execute("SELECT 1 FROM org_sources WHERE org_id=? AND source=?", (org_id, source)).fetchone():
            return {"state": "ready"}                                                # the key is already there: nothing to ask
        if c.execute("SELECT 1 FROM key_requests WHERE org_id=? AND source=? AND status IN ('pending','approved')", (org_id, source)).fetchone():
            return {"state": "requested"}                                            # already asked: no second mail
        if c.execute("SELECT COUNT(*) FROM key_requests WHERE org_id=? AND status='pending'", (org_id,)).fetchone()[0] >= PER_ORG_OPEN:
            raise ValueError("Too many open requests. Ask your admin.")
        rid = "KEY-" + secrets.token_hex(3).upper()
        c.execute("INSERT INTO key_requests(id,ts,org_id,source,who,note) VALUES(?,?,?,?,?,?)", (rid, _now(), org_id, source, who, note))
        org = _org_name(c, org_id)
    store.audit(who, "key.request", org_id, source)
    import licensing                                                               # here, not above: licensing imports this module
    licensing.note("wish", org_id, f"{org} asks for a {LABEL[source]} key.", "hermit")
    _mail(config.MASTER_EMAIL, f"Key request: {LABEL[source]} for {org}",
          f"{who} in {org} wants to use {LABEL[source]} and needs a key.\n\nOpen Master, Keys, approve the request and add the key. "
          f"From then on everyone in {org} can use {LABEL[source]}.\n" + (f"\nNote: {note}\n" if note else "") + f"\nRequest {rid}.", "key_request",
          mail_html.render("hermit", "Key request", f"Someone wants to use {LABEL[source]} and needs a key. Approve the request in Master and add the key. From then on everyone in {org} can use {LABEL[source]}.",
                           [("Who asked", who), ("Organisation", org), ("Source", LABEL[source]), ("Note", note or ""), ("Request ID", rid)], "Open Keys in Master", f"{config.PUBLIC_URL}/keys.html"))
    return {"state": "requested", "request_id": rid}


def reveal(org_id: str, source: str):
    """The key of one source for one organization, or None. Only when the organization may use the app at all."""
    if source not in store.SOURCE_KINDS or store.access(org_id): return None
    return store.org_source_secrets(org_id).get(source)


# ---- the owner's side
def admin_view() -> dict:
    with _Conn() as c:
        reqs = [dict(r) for r in c.execute("SELECT r.id, r.ts, r.org_id, o.name AS org_name, r.source, r.who, r.note, r.status, r.decided_ts FROM key_requests r JOIN orgs o ON o.id=r.org_id ORDER BY (r.status IN ('pending','approved')) DESC, r.ts DESC LIMIT 200")]
        orgs = [{"org_id": o["id"], "org_name": o["name"]} for o in c.execute("SELECT id, name FROM orgs ORDER BY name")]
    for o in orgs:
        o["sources"] = store.org_sources(o["org_id"])
        o["engine_keys"] = store.engine_keys(o["org_id"])                       # API keys of the engines of the price list: only whether one is in place
    for r in reqs: r["label"] = LABEL.get(r["source"], r["source"])
    return {"requests": reqs, "orgs": orgs, "sources": [{"source": s, "label": LABEL[s], "format": "API key" if s == "youtube" else "id:secret"} for s in store.SOURCE_KINDS]}


def decide(owner: str, rid: str, action: str) -> None:
    if action not in ("approve", "deny"): raise ValueError("Bad action")
    with _Conn() as c:
        r = c.execute("SELECT * FROM key_requests WHERE id=?", (rid,)).fetchone()
        if not r: raise ValueError("Not found")
        c.execute("UPDATE key_requests SET status=?, decided_ts=? WHERE id=?", ("approved" if action == "approve" else "denied", _now(), rid))
    store.audit(owner, "key." + action, r["org_id"], r["source"])
    if "@" in r["who"]:
        if action == "approve":
            _mail(r["who"], f"{LABEL[r['source']]} approved", f"Your request to use {LABEL[r['source']]} is approved. The key is added by Felixa. You will get a note when it is ready.", "key_approved", mail_html.to_customer(f"{LABEL[r['source']]} approved", f"Your request to use {LABEL[r['source']]} is approved. Felixa adds the key for you. You will get a note when it is ready.", [("Source", LABEL[r['source']]), ("Organisation", _org_name_now(r["org_id"]))], "Open Felixa Hermit", APP_URL))
        else:
            _mail(r["who"], f"{LABEL[r['source']]} not approved", f"Your request to use {LABEL[r['source']]} was not approved. Ask your admin if you need it.", "key_denied", mail_html.to_customer(f"{LABEL[r['source']]} not approved", f"Your request to use {LABEL[r['source']]} was not approved. Ask your admin if you need it.", [("Source", LABEL[r['source']]), ("Organisation", _org_name_now(r["org_id"]))], "Open Felixa Hermit", APP_URL))


def set_key(owner: str, org_id: str, source: str, secret: str | None, remove: bool = False) -> None:
    """Add, replace or remove the key. Adding it also closes the open requests for it and tells the people who asked."""
    if remove:
        store.remove_org_source(org_id, source); store.audit(owner, "source.remove", org_id, source); return
    store.set_org_source(org_id, source, secret)           # checks the format and encrypts
    store.audit(owner, "source.connect", org_id, source)
    with _Conn() as c:
        asked = [r["who"] for r in c.execute("SELECT DISTINCT who FROM key_requests WHERE org_id=? AND source=? AND status IN ('pending','approved')", (org_id, source))]
        c.execute("UPDATE key_requests SET status='done', decided_ts=? WHERE org_id=? AND source=? AND status IN ('pending','approved')", (_now(), org_id, source))
    for w in asked:
        if "@" in w:
            _mail(w, f"{LABEL[source]} is ready", f"The {LABEL[source]} key is now in place. Open Hermit and use {LABEL[source]}. Nothing to paste.", "key_ready", mail_html.to_customer(f"{LABEL[source]} is ready", f"The {LABEL[source]} key is now in place. Open Hermit and use {LABEL[source]}. Nothing to paste.",
                                                                   [("Source", LABEL[source]), ("Organisation", _org_name_now(org_id))], "Open Felixa Hermit", APP_URL))

