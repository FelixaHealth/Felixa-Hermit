"""All data. SQLite. Numbers and names of organizations and workplaces only: no chat text, no names of people."""
import contextlib, json, sqlite3, time
import config
from services import SERVICES, ORDER

DAY = 86400

def conn():
    c = sqlite3.connect(config.DB_PATH, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(email TEXT PRIMARY KEY, pw_hash TEXT NOT NULL, totp_secret TEXT, totp_last INTEGER NOT NULL DEFAULT 0,
        is_owner INTEGER NOT NULL DEFAULT 0, created INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS memberships(email TEXT NOT NULL REFERENCES users(email) ON DELETE CASCADE, org_id TEXT NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
        role TEXT NOT NULL CHECK(role IN ('admin','viewer')), PRIMARY KEY(email, org_id));
    CREATE TABLE IF NOT EXISTS invites(token_hash TEXT PRIMARY KEY, email TEXT NOT NULL, org_id TEXT NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
        role TEXT NOT NULL CHECK(role IN ('admin','viewer')), expires INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS resets(token_hash TEXT PRIMARY KEY, email TEXT NOT NULL REFERENCES users(email) ON DELETE CASCADE, expires INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, org_id TEXT, target TEXT);
    CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, email TEXT NOT NULL, expires INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS orgs(id TEXT PRIMARY KEY, name TEXT NOT NULL, region TEXT NOT NULL CHECK(region IN ('EU','US')),
        plan TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('Active','Trial','Paused')), created INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS workplaces(id INTEGER PRIMARY KEY, org_id TEXT NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
        name TEXT NOT NULL, people INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'Active', UNIQUE(org_id, name));
    CREATE TABLE IF NOT EXISTS stats(id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, workplace_id INTEGER NOT NULL REFERENCES workplaces(id) ON DELETE CASCADE,
        chats INTEGER NOT NULL, low INTEGER NOT NULL, medium INTEGER NOT NULL, high INTEGER NOT NULL, held INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS usage(id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, workplace_id INTEGER NOT NULL REFERENCES workplaces(id) ON DELETE CASCADE,
        service TEXT NOT NULL, model TEXT NOT NULL DEFAULT '', calls INTEGER NOT NULL, tokens_in INTEGER NOT NULL, tokens_out INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS keys(id INTEGER PRIMARY KEY, kind TEXT NOT NULL, label TEXT NOT NULL, fingerprint TEXT NOT NULL UNIQUE, secret TEXT NOT NULL,
        created INTEGER NOT NULL, last_used INTEGER, revoked INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE IF NOT EXISTS key_grants(key_id INTEGER NOT NULL REFERENCES keys(id) ON DELETE CASCADE, org_id TEXT NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
        workplace_id INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(key_id, org_id, workplace_id));
    CREATE INDEX IF NOT EXISTS ix_stats ON stats(workplace_id, ts);
    CREATE INDEX IF NOT EXISTS ix_usage ON usage(workplace_id, ts);
    """)
    have = {r[1] for r in c.execute("PRAGMA table_info(stats)")}
    for col in ("conflict", "disagreement", "peak_stage", "resolved"):   # numbers from the engine's conflict, disagreement and escalation readings
        if col not in have: c.execute(f"ALTER TABLE stats ADD COLUMN {col} INTEGER NOT NULL DEFAULT 0")
    if c.execute("SELECT 1 FROM sqlite_master WHERE name='owners'").fetchone():
        c.execute("INSERT OR IGNORE INTO users(email,pw_hash,totp_secret,totp_last,is_owner,created) SELECT email,pw_hash,totp_secret,totp_last,1,created FROM owners")
        c.execute("DROP TABLE owners"); c.commit()
    c.execute("UPDATE usage SET service='hermit_engine' WHERE service='felixa_engine'")
    return c

@contextlib.contextmanager
def db():
    c = conn()
    try:
        yield c
        c.commit()
    finally:
        c.close()

def pricing():
    return json.load(open(config.PRICING_PATH))

# ---- people and sessions
def get_owner(email):
    with db() as c:
        return c.execute("SELECT * FROM users WHERE email=?", (email.lower(),)).fetchone()

def put_owner(email, pw_hash, totp_secret, is_owner=True):
    with db() as c:
        c.execute("INSERT OR REPLACE INTO users(email,pw_hash,totp_secret,totp_last,is_owner,created) VALUES(?,?,?,0,?,?)", (email.lower(), pw_hash, totp_secret, int(is_owner), int(time.time())))

def set_totp_last(email, counter):
    with db() as c:
        c.execute("UPDATE users SET totp_last=? WHERE email=?", (counter, email.lower()))

def memberships_of(email):
    """{org_id: role} for a customer."""
    with db() as c:
        return {r["org_id"]: r["role"] for r in c.execute("SELECT org_id, role FROM memberships WHERE email=?", (email,))}

def org_names(ids):
    with db() as c:
        return {r["id"]: r["name"] for r in c.execute("SELECT id, name FROM orgs") if r["id"] in ids}

def list_users(org_id):
    with db() as c:
        return [dict(r) for r in c.execute("SELECT email, role FROM memberships WHERE org_id=? ORDER BY email", (org_id,))]

# ---- people management (members, roles, sign-in reset, audit)
def get_setting(key, default=""):
    with db() as c:
        r = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return r["value"] if r else default

def set_setting(key, value):
    with db() as c:
        c.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))

def audit(actor, action, org_id=None, target=None):
    with db() as c:
        c.execute("INSERT INTO audit(ts,actor,action,org_id,target) VALUES(?,?,?,?,?)", (int(time.time()), actor, action, org_id, target))

def members(org_id):
    with db() as c:
        m = [dict(r) for r in c.execute("SELECT email, role FROM memberships WHERE org_id=? ORDER BY role, email", (org_id,))]
        p = [dict(r) for r in c.execute("SELECT email, role, expires FROM invites WHERE org_id=? AND expires>? ORDER BY email", (org_id, int(time.time())))]
    return {"members": m, "pending": p}

def _admins(c, org_id):
    return c.execute("SELECT COUNT(*) FROM memberships WHERE org_id=? AND role='admin'", (org_id,)).fetchone()[0]

def set_role(org_id, email, role):
    email = email.lower()
    if role not in ("admin", "viewer"): raise ValueError("role must be admin or viewer")
    with db() as c:
        cur = c.execute("SELECT role FROM memberships WHERE org_id=? AND email=?", (org_id, email)).fetchone()
        if not cur: raise LookupError("not a member")
        if cur["role"] == "admin" and role != "admin" and _admins(c, org_id) <= 1: raise ValueError("An organization needs at least one admin")
        c.execute("UPDATE memberships SET role=? WHERE org_id=? AND email=?", (role, org_id, email))

def remove_member(org_id, email):
    email = email.lower()
    with db() as c:
        cur = c.execute("SELECT role FROM memberships WHERE org_id=? AND email=?", (org_id, email)).fetchone()
        if not cur: raise LookupError("not a member")
        if cur["role"] == "admin" and _admins(c, org_id) <= 1: raise ValueError("An organization needs at least one admin")
        c.execute("DELETE FROM memberships WHERE org_id=? AND email=?", (org_id, email))
        if not c.execute("SELECT 1 FROM memberships WHERE email=?", (email,)).fetchone() and not c.execute("SELECT 1 FROM users WHERE email=? AND is_owner=1", (email,)).fetchone():
            c.execute("DELETE FROM sessions WHERE email=?", (email,)); c.execute("DELETE FROM users WHERE email=?", (email,))

def revoke_invite(org_id, email):
    with db() as c:
        if c.execute("DELETE FROM invites WHERE org_id=? AND email=?", (org_id, email.lower())).rowcount == 0: raise LookupError("no such invitation")

def is_member(org_id, email):
    with db() as c:
        return c.execute("SELECT 1 FROM memberships WHERE org_id=? AND email=?", (org_id, email.lower())).fetchone() is not None

def create_reset(email, token_hash, hours=24):
    with db() as c:
        c.execute("DELETE FROM resets WHERE expires<? OR email=?", (int(time.time()), email.lower()))
        c.execute("INSERT INTO resets VALUES(?,?,?)", (token_hash, email.lower(), int(time.time()) + hours * 3600))

def read_reset(token_hash):
    with db() as c:
        r = c.execute("SELECT email FROM resets WHERE token_hash=? AND expires>?", (token_hash, int(time.time()))).fetchone()
        return r["email"] if r else None

def complete_reset(token_hash, pw_hash, totp_secret):
    """New password and new authenticator key; every open session of that person ends."""
    email = read_reset(token_hash)
    if not email: return None
    with db() as c:
        c.execute("UPDATE users SET pw_hash=?, totp_secret=?, totp_last=0 WHERE email=?", (pw_hash, totp_secret, email))
        c.execute("DELETE FROM sessions WHERE email=?", (email,)); c.execute("DELETE FROM resets WHERE token_hash=?", (token_hash,))
    return email

def change_password(email, pw_hash, keep_session_hash):
    with db() as c:
        c.execute("UPDATE users SET pw_hash=? WHERE email=?", (pw_hash, email.lower()))
        c.execute("DELETE FROM sessions WHERE email=? AND token_hash<>?", (email.lower(), keep_session_hash))

def drop_all_sessions(email):
    with db() as c:
        c.execute("DELETE FROM sessions WHERE email=?", (email.lower(),))

# ---- invitations (the link is shown to the person who invites; Felixa Hermit sends no e-mail)
def create_invite(email, org_id, role, token_hash, hours=72):
    email = email.lower()
    with db() as c:
        if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone(): raise ValueError("unknown organization")
        if role not in ("admin", "viewer"): raise ValueError("role must be admin or viewer")
        if c.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
            c.execute("INSERT OR REPLACE INTO memberships VALUES(?,?,?)", (email, org_id, role)); return "existing"
        c.execute("DELETE FROM invites WHERE expires<?", (int(time.time()),))
        c.execute("INSERT OR REPLACE INTO invites VALUES(?,?,?,?,?)", (token_hash, email, org_id, role, int(time.time()) + hours * 3600))
    return "invited"

def read_invite(token_hash):
    with db() as c:
        r = c.execute("SELECT i.*, o.name org_name FROM invites i JOIN orgs o ON o.id=i.org_id WHERE token_hash=? AND expires>?", (token_hash, int(time.time()))).fetchone()
        return dict(r) if r else None

def accept_invite(token_hash, pw_hash, totp_secret):
    inv = read_invite(token_hash)
    if not inv: return None
    with db() as c:
        c.execute("INSERT INTO users(email,pw_hash,totp_secret,totp_last,is_owner,created) VALUES(?,?,?,0,0,?)", (inv["email"], pw_hash, totp_secret, int(time.time())))
        c.execute("INSERT OR REPLACE INTO memberships VALUES(?,?,?)", (inv["email"], inv["org_id"], inv["role"]))
        c.execute("DELETE FROM invites WHERE token_hash=?", (token_hash,))
    return inv["email"]

def add_session(th, email, hours):
    with db() as c:
        c.execute("DELETE FROM sessions WHERE expires<?", (int(time.time()),))
        c.execute("INSERT INTO sessions VALUES(?,?,?)", (th, email, int(time.time()) + hours * 3600))

def session_email(th):
    with db() as c:
        r = c.execute("SELECT email FROM sessions WHERE token_hash=? AND expires>?", (th, int(time.time()))).fetchone()
        return r["email"] if r else None

def drop_session(th):
    with db() as c:
        c.execute("DELETE FROM sessions WHERE token_hash=?", (th,))

# ---- organizations
def add_org(org_id, name, region, plan="Team", status="Active"):
    with db() as c:
        c.execute("INSERT INTO orgs VALUES(?,?,?,?,?,?)", (org_id, name, region, plan, status, int(time.time())))
    if config.LICENSE:                                       # a new organisation starts with a default trial licence (docs/LICENSE_API.md)
        import licensing; licensing.ensure_license(org_id)

def add_workplace(org_id, name, people=0, status="Active"):
    with db() as c:
        return c.execute("INSERT INTO workplaces(org_id,name,people,status) VALUES(?,?,?,?)", (org_id, name, people, status)).lastrowid

def find_workplace(org_id, name):
    with db() as c:
        r = c.execute("SELECT id FROM workplaces WHERE org_id=? AND name=?", (org_id, name)).fetchone()
        return r["id"] if r else None

def has_orgs():
    with db() as c:
        return c.execute("SELECT 1 FROM orgs LIMIT 1").fetchone() is not None

# ---- numbers in
def _n(v, name):
    if isinstance(v, bool) or not isinstance(v, int) or v < 0 or v > 10**12:
        raise ValueError(f"{name} must be a whole number, 0 or more")
    return v

def record_usage(org_id, workplace, service, calls, tokens_in, tokens_out, model="", ts=None):
    spec = SERVICES.get(service)
    if not spec: raise ValueError("unknown service")
    wid = find_workplace(org_id, workplace)
    if wid is None: raise ValueError("unknown workplace")
    calls, tokens_in, tokens_out = _n(calls, "calls"), _n(tokens_in, "tokens_in"), _n(tokens_out, "tokens_out")
    if spec["ai"]:
        if model not in pricing()["models"]: raise ValueError("unknown model")
    else:
        model, tokens_in, tokens_out = "", 0, 0
    with db() as c:
        c.execute("INSERT INTO usage(ts,workplace_id,service,model,calls,tokens_in,tokens_out) VALUES(?,?,?,?,?,?,?)",
                  (ts or int(time.time()), wid, service, model, calls, tokens_in, tokens_out))

def record_stats(org_id, workplace, chats, low, medium, high, held, people=None, ts=None, conflict=0, disagreement=0, peak_stage=0, resolved=0):
    wid = find_workplace(org_id, workplace)
    if wid is None: raise ValueError("unknown workplace")
    vals = [_n(v, n) for v, n in ((chats, "chats"), (low, "low"), (medium, "medium"), (high, "high"), (held, "held"))]
    ex = [_n(v, n) for v, n in ((conflict, "conflict"), (disagreement, "disagreement"), (peak_stage, "peak_stage"), (resolved, "resolved"))]
    if ex[2] > 4: raise ValueError("peak_stage must be 0 to 4")
    with db() as c:
        c.execute("INSERT INTO stats(ts,workplace_id,chats,low,medium,high,held,conflict,disagreement,peak_stage,resolved) VALUES(?,?,?,?,?,?,?,?,?,?,?)", (ts or int(time.time()), wid, *vals, *ex))
        if people is not None:
            c.execute("UPDATE workplaces SET people=? WHERE id=?", (_n(people, "people"), wid))

# ---- numbers out
def _cost(model, ti, to, pr):
    m = pr["models"].get(model)
    return round((ti * m["in"] + to * m["out"]) / 1e6, 2) if m else 0.0

def _usage_rows(c, where, args, days=30):
    pr = pricing()
    q = f"SELECT u.service, u.model, SUM(u.calls) calls, SUM(u.tokens_in) ti, SUM(u.tokens_out) tout FROM usage u JOIN workplaces w ON w.id=u.workplace_id WHERE u.ts>=? {where} GROUP BY u.service, u.model"
    rows = c.execute(q, [int(time.time()) - days * DAY, *args]).fetchall()
    out = []
    for r in sorted(rows, key=lambda r: (ORDER.index(r["service"]) if r["service"] in ORDER else 99, r["model"])):
        s = SERVICES.get(r["service"], {"label": r["service"], "role": ""})
        out.append({"service": r["service"], "label": s["label"], "role": s["role"], "model": r["model"], "calls": r["calls"],
                    "tokens_in": r["ti"], "tokens_out": r["tout"], "tokens": r["ti"] + r["tout"], "cost": _cost(r["model"], r["ti"], r["tout"], pr)})
    return {"services": out, "currency": pr["currency"], "prices_confirmed": pr["confirmed"], "prices": pr["models"],
            "tokens_in": sum(x["tokens_in"] for x in out), "tokens_out": sum(x["tokens_out"] for x in out),
            "tokens": sum(x["tokens"] for x in out), "calls": sum(x["calls"] for x in out), "cost": round(sum(x["cost"] for x in out), 2)}

def _ago(ts):
    if not ts: return "Never"
    d = (int(time.time()) - ts) // DAY
    return "Today" if d < 1 else "Yesterday" if d < 2 else f"{d} days ago"

def _public_usage(u):
    """What a customer sees of usage: which services ran and how often. No tokens, models or prices."""
    return {"services": [{k: x[k] for k in ("service", "label", "role", "calls")} for x in u["services"]], "calls": u["calls"]}

def overview(org_ids=None, owner=True):
    now = int(time.time()); wk = now - 7 * DAY
    with db() as c:
        orgs = []
        for o in c.execute("SELECT * FROM orgs ORDER BY name"):
            if org_ids is not None and o["id"] not in org_ids: continue
            wps = c.execute("SELECT COUNT(*) n, COALESCE(SUM(people),0) p FROM workplaces WHERE org_id=?", (o["id"],)).fetchone()
            last = c.execute("SELECT MAX(t) m FROM (SELECT MAX(s.ts) t FROM stats s JOIN workplaces w ON w.id=s.workplace_id WHERE w.org_id=? UNION ALL "
                             "SELECT MAX(u.ts) FROM usage u JOIN workplaces w ON w.id=u.workplace_id WHERE w.org_id=?)", (o["id"], o["id"])).fetchone()["m"]
            u = _usage_rows(c, "AND w.org_id=?", [o["id"]])
            orgs.append({"id": o["id"], "name": o["name"], "region": o["region"], "plan": o["plan"], "status": o["status"], "workplaces": wps["n"],
                         "people": wps["p"], "tokens": u["tokens"], "cost": u["cost"], "last_active": _ago(last)})
        ids = [o["id"] for o in orgs]; ph = ",".join("?" * len(ids)) or "''"
        flags = c.execute(f"SELECT COALESCE(SUM(s.low+s.medium+s.high+s.held),0) f FROM stats s JOIN workplaces w ON w.id=s.workplace_id WHERE s.ts>=? AND w.org_id IN ({ph})", [wk, *ids]).fetchone()["f"]
        t = c.execute(f"SELECT COUNT(*) FROM workplaces WHERE org_id IN ({ph})", ids).fetchone()[0]
        u = _usage_rows(c, f"AND w.org_id IN ({ph})", ids)
    totals = {"organizations": len(orgs), "workplaces": t, "people": sum(o["people"] for o in orgs), "flags_week": flags}
    if owner:
        totals.update({"tokens": u["tokens"], "cost": u["cost"], "currency": u["currency"], "prices_confirmed": u["prices_confirmed"]})
    else:
        for o in orgs: o.pop("tokens"); o.pop("cost")
    return {"totals": totals, "organizations": orgs, "demo": config.DEMO}

def workplaces(org_id, owner=True):
    wk = int(time.time()) - 7 * DAY
    with db() as c:
        o = c.execute("SELECT name FROM orgs WHERE id=?", (org_id,)).fetchone()
        if not o: return None
        out = []
        for w in c.execute("SELECT * FROM workplaces WHERE org_id=? ORDER BY name", (org_id,)):
            s = c.execute("SELECT COALESCE(SUM(chats),0) ch, COALESCE(SUM(low+medium+high+held),0) fl FROM stats WHERE workplace_id=? AND ts>=?", (w["id"], wk)).fetchone()
            u = _usage_rows(c, "AND w.id=?", [w["id"]])
            out.append({"id": w["id"], "name": w["name"], "people": w["people"], "status": w["status"], "chats_week": s["ch"], "flags_week": s["fl"], "tokens": u["tokens"], "cost": u["cost"]})
            if not owner: out[-1].pop("tokens"); out[-1].pop("cost")
    return {"organization": o["name"], "workplaces": out}

def results(org_id, wid, owner=True):
    now = int(time.time())
    with db() as c:
        w = c.execute("SELECT w.*, o.name oname, o.region FROM workplaces w JOIN orgs o ON o.id=w.org_id WHERE w.id=? AND w.org_id=?", (wid, org_id)).fetchone()
        if not w: return None
        weeks = []
        for i in range(7, -1, -1):
            a, b = now - (i + 1) * 7 * DAY, now - i * 7 * DAY + (1 if i == 0 else 0)   # +1: a number saved in this very second counts
            s = c.execute("SELECT COALESCE(SUM(chats),0) ch, COALESCE(SUM(low+medium+high+held),0) fl FROM stats WHERE workplace_id=? AND ts>=? AND ts<?", (wid, a, b)).fetchone()
            weeks.append({"label": "Now" if i == 0 else f"-{i}w", "chats": s["ch"], "flags": s["fl"]})
        lv = c.execute("SELECT COALESCE(SUM(low),0) l, COALESCE(SUM(medium),0) m, COALESCE(SUM(high),0) h, COALESCE(SUM(held),0) d FROM stats WHERE workplace_id=? AND ts>=?", (wid, now - 30 * DAY)).fetchone()
        bh = c.execute("SELECT COALESCE(SUM(conflict),0) c, COALESCE(SUM(disagreement),0) d, COALESCE(SUM(resolved),0) r, COALESCE(MAX(peak_stage),0) p FROM stats WHERE workplace_id=? AND ts>=?", (wid, now - 30 * DAY)).fetchone()
        usage = _usage_rows(c, "AND w.id=?", [wid])
    cw, fw = weeks[-1]["chats"], weeks[-1]["flags"]
    return {"organization": w["oname"], "workplace": w["name"], "region": w["region"], "people": w["people"], "chats_week": cw, "flags_week": fw,
            "flag_rate": round(100 * fw / cw, 2) if cw else 0, "weeks": weeks,
            "levels": [{"level": n, "count": v} for n, v in zip(("Low", "Medium", "High", "Held for review"), (lv["l"], lv["m"], lv["h"], lv["d"]))],
            "behaviour": [{"label": "Conflict incidents", "count": bh["c"]}, {"label": "Disagreements", "count": bh["d"]}, {"label": "Episodes resolved", "count": bh["r"]}, {"label": "Highest stage (S0 to S4)", "count": bh["p"]}],
            "usage": usage if owner else _public_usage(usage)}


# ---- keys: the owner remembers every key of the Felixa apps (Radar source keys, bot keys, YouTube and Reddit keys) and allows each one, per organization or per workplace
KEY_KINDS = ("radar_source", "discord_bot", "youtube", "reddit", "other")

def key_fingerprint(secret):
    import hashlib
    return hashlib.sha256(secret.encode()).hexdigest()[:12]

def register_key(kind, label, secret):
    """Remembers a key (idempotent by fingerprint). Nothing is allowed until the owner allows it. The key itself never leaves the owner screens: lists show only the fingerprint."""
    kind = kind if kind in KEY_KINDS else "other"
    label = str(label or "").strip()[:80] or kind
    secret = str(secret or "")
    if not 8 <= len(secret) <= 512: raise ValueError("A key is 8 to 512 characters")
    fp = key_fingerprint(secret)
    with db() as c:
        row = c.execute("SELECT id FROM keys WHERE fingerprint=?", (fp,)).fetchone()
        if row:
            c.execute("UPDATE keys SET label=?, kind=? WHERE id=?", (label, kind, row["id"])); return row["id"], fp
        cur = c.execute("INSERT INTO keys(kind,label,fingerprint,secret,created) VALUES(?,?,?,?,?)", (kind, label, fp, secret, int(time.time())))
        return cur.lastrowid, fp

def list_keys():
    with db() as c:
        out = []
        for k in c.execute("SELECT id,kind,label,fingerprint,created,last_used,revoked FROM keys ORDER BY created DESC, id DESC"):
            g = c.execute("SELECT g.org_id, o.name org, g.workplace_id, COALESCE(w.name,'') wp FROM key_grants g JOIN orgs o ON o.id=g.org_id "
                          "LEFT JOIN workplaces w ON w.id=g.workplace_id WHERE g.key_id=? ORDER BY o.name, wp", (k["id"],)).fetchall()
            out.append({**dict(k), "revoked": bool(k["revoked"]), "grants": [{"org_id": x["org_id"], "organization": x["org"], "workplace_id": x["workplace_id"], "workplace": x["wp"] or None} for x in g]})
        return out

def reveal_key(key_id):
    with db() as c:
        r = c.execute("SELECT secret FROM keys WHERE id=?", (key_id,)).fetchone()
        return r["secret"] if r else None

def set_grant(key_id, org_id, workplace_id, allowed):
    """workplace_id 0 = the whole organization."""
    with db() as c:
        if not c.execute("SELECT 1 FROM keys WHERE id=?", (key_id,)).fetchone(): raise ValueError("unknown key")
        if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone(): raise ValueError("unknown organization")
        if workplace_id and not c.execute("SELECT 1 FROM workplaces WHERE id=? AND org_id=?", (workplace_id, org_id)).fetchone(): raise ValueError("unknown workplace")
        if allowed: c.execute("INSERT OR IGNORE INTO key_grants(key_id,org_id,workplace_id) VALUES(?,?,?)", (key_id, org_id, workplace_id))
        else: c.execute("DELETE FROM key_grants WHERE key_id=? AND org_id=? AND workplace_id=?", (key_id, org_id, workplace_id))

def set_revoked(key_id, revoked):
    with db() as c:
        if not c.execute("UPDATE keys SET revoked=? WHERE id=?", (int(bool(revoked)), key_id)).rowcount: raise ValueError("unknown key")

def key_allowed(fingerprint, org_id, workplace=None):
    """May the key with this fingerprint be used for this organization (and workplace)? A whole-organization grant covers every workplace of it."""
    wid = find_workplace(org_id, workplace) if workplace else None          # before the connection below: a second connection must not wait on this one
    with db() as c:
        k = c.execute("SELECT id,revoked FROM keys WHERE fingerprint=?", (str(fingerprint or ""),)).fetchone()
        if not k or k["revoked"]: return False
        ok = c.execute("SELECT 1 FROM key_grants WHERE key_id=? AND org_id=? AND (workplace_id=0 OR workplace_id=?)", (k["id"], str(org_id or ""), wid or -1)).fetchone() is not None
        if ok: c.execute("UPDATE keys SET last_used=? WHERE id=?", (int(time.time()), k["id"]))
        return ok
