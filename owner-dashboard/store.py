"""All data. SQLite. Numbers and names of organizations and workplaces only: no chat text, no names of people."""
import contextlib, hashlib, hmac, json, sqlite3, time
import config, vault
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
    CREATE TABLE IF NOT EXISTS app_members(org_id TEXT NOT NULL REFERENCES orgs(id) ON DELETE CASCADE, email TEXT NOT NULL, name TEXT NOT NULL DEFAULT '',
        app_role TEXT NOT NULL DEFAULT 'Collaborator' CHECK(app_role IN ('Admin','Collaborator','Guest')), envs TEXT NOT NULL DEFAULT 'all', added INTEGER NOT NULL, last_active INTEGER, PRIMARY KEY(org_id, email));
    CREATE TABLE IF NOT EXISTS resets(token_hash TEXT PRIMARY KEY, email TEXT NOT NULL REFERENCES users(email) ON DELETE CASCADE, expires INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS kv_settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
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
    CREATE TABLE IF NOT EXISTS live_reads(id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, org_id TEXT NOT NULL REFERENCES orgs(id) ON DELETE CASCADE, service TEXT NOT NULL, messages INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, kind TEXT NOT NULL, install TEXT NOT NULL DEFAULT '', channel TEXT NOT NULL DEFAULT '',
        app_version TEXT NOT NULL DEFAULT '', org_id TEXT, workplace_id INTEGER);
    CREATE INDEX IF NOT EXISTS ix_events ON events(kind, ts);
    CREATE TABLE IF NOT EXISTS fleet(workplace_id INTEGER PRIMARY KEY REFERENCES workplaces(id) ON DELETE CASCADE, ts INTEGER NOT NULL,
        app_version TEXT NOT NULL DEFAULT '', engine_version TEXT NOT NULL DEFAULT '', reader TEXT NOT NULL DEFAULT '');
    CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS addons(org_id TEXT NOT NULL REFERENCES orgs(id) ON DELETE CASCADE, addon TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 0, ts INTEGER NOT NULL, PRIMARY KEY(org_id, addon));
    CREATE TABLE IF NOT EXISTS org_sources(org_id TEXT NOT NULL REFERENCES orgs(id) ON DELETE CASCADE, source TEXT NOT NULL, secret TEXT NOT NULL, ts INTEGER NOT NULL, PRIMARY KEY(org_id, source));
    CREATE TABLE IF NOT EXISTS purchases(id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, org_id TEXT NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
        kind TEXT NOT NULL, qty INTEGER NOT NULL, amount_cents INTEGER NOT NULL, note TEXT NOT NULL DEFAULT '');
    """)
    have = {r[1] for r in c.execute("PRAGMA table_info(stats)")}
    for col in ("conflict", "disagreement", "peak_stage", "resolved"):   # numbers from the engine's conflict, disagreement and escalation readings
        if col not in have: c.execute(f"ALTER TABLE stats ADD COLUMN {col} INTEGER NOT NULL DEFAULT 0")
    if "mode" not in have: c.execute("ALTER TABLE stats ADD COLUMN mode TEXT NOT NULL DEFAULT 'report'")     # live (a chat read as it happens) or report (a finished chat or file)
    if "mode" not in {r[1] for r in c.execute("PRAGMA table_info(usage)")}: c.execute("ALTER TABLE usage ADD COLUMN mode TEXT NOT NULL DEFAULT 'report'")
    if c.execute("SELECT 1 FROM sqlite_master WHERE name='owners'").fetchone():
        c.execute("INSERT OR IGNORE INTO users(email,pw_hash,totp_secret,totp_last,is_owner,created) SELECT email,pw_hash,totp_secret,totp_last,1,created FROM owners")
        c.execute("DROP TABLE owners"); c.commit()
    c.execute("UPDATE usage SET service='hermit_engine' WHERE service='felixa_engine'")
    if "key" in {r[1] for r in c.execute("PRAGMA table_info(settings)")}:       # a database made before the two lines were joined: the plain key/value settings (switches, Teach options) move to kv_settings, and `settings` is the price table
        c.execute("INSERT OR IGNORE INTO kv_settings(key,value) SELECT key, value FROM settings")
        c.execute("DROP TABLE settings")
        c.execute("CREATE TABLE settings(k TEXT PRIMARY KEY, v TEXT NOT NULL)")
    ocols = {r[1] for r in c.execute("PRAGMA table_info(orgs)")}               # pilot controls: when a trial ends, a monthly cost cap, whether teaching data may be kept
    if "trial_end" not in ocols: c.execute("ALTER TABLE orgs ADD COLUMN trial_end INTEGER")
    if "cap_cents" not in ocols: c.execute("ALTER TABLE orgs ADD COLUMN cap_cents INTEGER NOT NULL DEFAULT 0")
    if "share_teaching" not in ocols: c.execute("ALTER TABLE orgs ADD COLUMN share_teaching INTEGER NOT NULL DEFAULT 0")
    if "totp_off" not in {r[1] for r in c.execute("PRAGMA table_info(users)")}: c.execute("ALTER TABLE users ADD COLUMN totp_off INTEGER NOT NULL DEFAULT 0")      # 1: this person chose to sign in without the authenticator code
    c.execute("CREATE TABLE IF NOT EXISTS passkeys(id TEXT PRIMARY KEY, email TEXT NOT NULL, pub TEXT NOT NULL, sign_count INTEGER NOT NULL DEFAULT 0, label TEXT NOT NULL DEFAULT '', created INTEGER NOT NULL, last_used INTEGER)")
    for tbl in ("events", "stats", "usage"):                                  # which app a count belongs to: hermit (all earlier counts) or phantom
        if "app" not in {r[1] for r in c.execute(f"PRAGMA table_info({tbl})")}: c.execute(f"ALTER TABLE {tbl} ADD COLUMN app TEXT NOT NULL DEFAULT 'hermit'")
        c.execute(f"UPDATE {tbl} SET app='phantom' WHERE app='community'")
    if "test_readers" not in ocols: c.execute("ALTER TABLE orgs ADD COLUMN test_readers INTEGER NOT NULL DEFAULT 0")      # a testing organization: its people may pick the Claude login in the app
    for col, ddl in (("app_code_hash", "TEXT"), ("app_code_enc", "TEXT"), ("app_code_gen", "INTEGER NOT NULL DEFAULT 0")):      # the access code of the Hermit app, one per organization
        if col not in ocols: c.execute(f"ALTER TABLE orgs ADD COLUMN {col} {ddl}")
    for tbl, pk in (("keys", "id"), ("org_sources", "rowid")):              # keys saved before encryption existed are encrypted now
        for r in c.execute(f"SELECT {pk} k, secret FROM {tbl}").fetchall():
            if not vault.is_encrypted(r["secret"]): c.execute(f"UPDATE {tbl} SET secret=? WHERE {pk}=?", (vault.seal(r["secret"]), r["k"]))
    c.commit()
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

def set_totp_off(email, off):
    with db() as c: c.execute("UPDATE users SET totp_off=? WHERE email=?", (1 if off else 0, email.lower()))

def put_owner(email, pw_hash, totp_secret, is_owner=True):
    with db() as c:
        c.execute("INSERT OR REPLACE INTO users(email,pw_hash,totp_secret,totp_last,is_owner,created) VALUES(?,?,?,0,?,?)", (email.lower(), pw_hash, totp_secret, int(is_owner), int(time.time())))

def owner_emails():
    """The owner accounts, the oldest first."""
    with db() as c: return [r["email"] for r in c.execute("SELECT email FROM users WHERE is_owner=1 ORDER BY created, email")]

def set_totp_last(email, counter):
    with db() as c:
        c.execute("UPDATE users SET totp_last=? WHERE email=?", (counter, email.lower()))

def memberships_of(email):
    """{org_id: role} for a customer, only for organizations that are open (not Paused, trial not ended)."""
    return {k: v for k, v in all_memberships(email).items() if access(k) is None}

def all_memberships(email):
    with db() as c:
        return {r["org_id"]: r["role"] for r in c.execute("SELECT org_id, role FROM memberships WHERE email=?", (email,))}

def org_names(ids):
    with db() as c:
        return {r["id"]: r["name"] for r in c.execute("SELECT id, name FROM orgs") if r["id"] in ids}

def list_users(org_id):
    with db() as c:
        return [dict(r) for r in c.execute("SELECT email, role FROM memberships WHERE org_id=? ORDER BY email", (org_id,))]

# ---- people management (members, roles, sign-in reset, audit)
_AI_NAMES = {"claude": "Claude login", "openai": "OpenAI login"}
_AI_DOES = {"reconnect": "sign-in started", "code": "code sent", "connected": "connected", "signed_out": "signed out"}

def plain_action(action):
    """A few audit actions in plain words for the activity list; any other action is shown as it is."""
    a = str(action or "")
    if a == "ollama.fix": return "Hermit engine restart tried"
    if a == "app.preview": return "Opened the Hermit app as the organization"
    m = re.fullmatch(r"(\w+?)_login\.(\w+)", a)
    if m and m.group(2) in _AI_DOES: return f"{_AI_NAMES.get(m.group(1), m.group(1).capitalize() + ' login')} {_AI_DOES[m.group(2)]}"
    return a

def get_setting(key, default=""):
    with db() as c:
        r = c.execute("SELECT value FROM kv_settings WHERE key=?", (key,)).fetchone()
    return r["value"] if r else default

def set_setting(key, value):
    with db() as c:
        c.execute("INSERT INTO kv_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))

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

# ---- the Members page of the Hermit app: what the admin typed (name, role, environments) kept next to the account, the membership and the invitation made above
APP_ROLES = ("Admin", "Collaborator", "Guest")

def member_role(org_id, email):
    """'admin', 'viewer' or None: what an account is in an organization."""
    with db() as c:
        r = c.execute("SELECT role FROM memberships WHERE org_id=? AND email=?", (org_id, email.lower())).fetchone()
    return r["role"] if r else None

def _envs_in(v):
    return "all" if v == "all" else json.dumps(list(v))

def _envs_out(v):
    if v == "all": return "all"
    try: out = json.loads(v)
    except ValueError: return []
    return out if isinstance(out, list) else []

def app_member_put(org_id, email, name, app_role, envs):
    if app_role not in APP_ROLES: raise ValueError("unknown role")
    with db() as c:
        c.execute("INSERT INTO app_members(org_id,email,name,app_role,envs,added) VALUES(?,?,?,?,?,?) ON CONFLICT(org_id,email) DO UPDATE SET name=excluded.name, app_role=excluded.app_role, envs=excluded.envs",
                  (org_id, email.lower(), name, app_role, _envs_in(envs), int(time.time())))

def app_members(org_id):
    """Everybody of an organization for the Members page: people with an account (status active) and people who have not accepted yet (status invited).
    The role the page shows follows the membership: an admin in Master is an Admin there, and an Admin who was made a viewer in Master is a Guest."""
    now = int(time.time())
    with db() as c:
        prof = {r["email"]: r for r in c.execute("SELECT * FROM app_members WHERE org_id=?", (org_id,))}
        active = c.execute("SELECT email, role FROM memberships WHERE org_id=? ORDER BY email", (org_id,)).fetchall()
        waiting = c.execute("SELECT email, role, expires FROM invites WHERE org_id=? AND expires>? ORDER BY email", (org_id, now)).fetchall()
    out, seen = [], set()
    def one(email, master, status, expires=None):
        p = prof.get(email); role = p["app_role"] if p else ("Admin" if master == "admin" else "Guest")
        if (master == "admin") != (role == "Admin"): role = "Admin" if master == "admin" else "Guest"
        out.append({"email": email, "name": (p["name"] if p and p["name"] else email.split("@")[0]), "role": role, "envs": "all" if role == "Admin" else (_envs_out(p["envs"]) if p else "all"),
                    "status": status, "added": p["added"] if p else None, "last_active": p["last_active"] if p else None, "expires": expires})
        seen.add(email)
    for r in active: one(r["email"], r["role"], "active")
    for r in waiting:
        if r["email"] not in seen: one(r["email"], r["role"], "invited", r["expires"])
    return out

def app_member_update(org_id, email, role=None, envs=None):
    """A new role and/or new environments for a member, or for a person who has not accepted yet. LookupError: nobody like that. ValueError: an organization needs an admin."""
    email = email.lower()
    if role is not None and role not in APP_ROLES: raise ValueError("unknown role")
    with db() as c:
        active = c.execute("SELECT role FROM memberships WHERE org_id=? AND email=?", (org_id, email)).fetchone()
        waiting = None if active else c.execute("SELECT 1 FROM invites WHERE org_id=? AND email=? AND expires>?", (org_id, email, int(time.time()))).fetchone()
    if not active and not waiting: raise LookupError("nobody like that")
    if role is not None:
        master = "admin" if role == "Admin" else "viewer"
        if active: set_role(org_id, email, master)
        else:
            with db() as c: c.execute("UPDATE invites SET role=? WHERE org_id=? AND email=?", (master, org_id, email))
    with db() as c:
        cur = c.execute("SELECT app_role, envs FROM app_members WHERE org_id=? AND email=?", (org_id, email)).fetchone()
        new_role = role or (cur["app_role"] if cur else ("Admin" if active and active["role"] == "admin" else "Guest"))
        new_envs = _envs_in(envs) if envs is not None else (cur["envs"] if cur else "all")
        if new_role == "Admin": new_envs = "all"
        c.execute("INSERT INTO app_members(org_id,email,name,app_role,envs,added) VALUES(?,?,?,?,?,?) ON CONFLICT(org_id,email) DO UPDATE SET app_role=excluded.app_role, envs=excluded.envs",
                  (org_id, email, email.split("@")[0], new_role, new_envs, int(time.time())))

def app_member_remove(org_id, email):
    """Removes a member (the account goes too when it belongs nowhere else) or cancels an invitation that was not accepted. LookupError: nobody like that. ValueError: the last admin."""
    email = email.lower()
    if is_member(org_id, email): remove_member(org_id, email)
    else: revoke_invite(org_id, email)
    with db() as c: c.execute("DELETE FROM app_members WHERE org_id=? AND email=?", (org_id, email))

def app_member_seen(org_id, email):
    """A member signed in to the Hermit app just now: the Members page shows it as their last activity."""
    email = email.lower(); r = member_role(org_id, email)
    if not r: return
    now = int(time.time())
    with db() as c:
        c.execute("INSERT INTO app_members(org_id,email,name,app_role,envs,added,last_active) VALUES(?,?,?,?,'all',?,?) ON CONFLICT(org_id,email) DO UPDATE SET last_active=excluded.last_active",
                  (org_id, email, email.split("@")[0], "Admin" if r == "admin" else "Guest", now, now))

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

def add_member_account(email, org_id, role, pw_hash):
    """An account made at sign-up for the organisation's contact: e-mail and password, no authenticator. False when the address already has an account."""
    email = email.lower()
    with db() as c:
        if c.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone(): return False
        c.execute("INSERT INTO users(email,pw_hash,totp_secret,totp_last,is_owner,created) VALUES(?,?,?,0,0,?)", (email, pw_hash, None, int(time.time())))
        c.execute("INSERT OR REPLACE INTO memberships VALUES(?,?,?)", (email, org_id, role))
    return True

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

def refresh_session(th, hours):
    """A session in use renews itself (a short one, from "Keep me signed in" off, does not): when more than a day has passed since it was last extended, it is extended to `hours` from now. True when it was."""
    now = int(time.time()); new = now + hours * 3600
    with db() as c: return c.execute("UPDATE sessions SET expires=? WHERE token_hash=? AND expires>? AND expires>? AND expires<?", (new, th, now, now + 2 * 86400, new - 86400)).rowcount > 0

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
        c.execute("INSERT INTO orgs(id,name,region,plan,status,created) VALUES(?,?,?,?,?,?)", (org_id, name, region, plan, status, int(time.time())))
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

MODES = ("live", "report")

def _mode(m):
    m = "report" if m in (None, "") else m
    if m not in MODES: raise ValueError("mode must be live or report")
    return m

APPS = ("hermit", "phantom")
def _app(a):
    a = "hermit" if a in (None, "") else str(a)
    if a == "community": a = "phantom"                    # Felixa Community Health is now Felixa Phantom; the old name still works for a sender that has not changed
    if a not in APPS: raise ValueError("unknown app")
    return a

def record_usage(org_id, workplace, service, calls, tokens_in, tokens_out, model="", ts=None, mode="report", app="hermit"):
    mode = _mode(mode); app = _app(app)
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
        c.execute("INSERT INTO usage(ts,workplace_id,service,model,calls,tokens_in,tokens_out,mode,app) VALUES(?,?,?,?,?,?,?,?,?)",
                  (ts or int(time.time()), wid, service, model, calls, tokens_in, tokens_out, mode, app))

def record_stats(org_id, workplace, chats, low, medium, high, held, people=None, ts=None, conflict=0, disagreement=0, peak_stage=0, resolved=0, mode="report", app="hermit"):
    mode = _mode(mode); app = _app(app)
    wid = find_workplace(org_id, workplace)
    if wid is None: raise ValueError("unknown workplace")
    vals = [_n(v, n) for v, n in ((chats, "chats"), (low, "low"), (medium, "medium"), (high, "high"), (held, "held"))]
    ex = [_n(v, n) for v, n in ((conflict, "conflict"), (disagreement, "disagreement"), (peak_stage, "peak_stage"), (resolved, "resolved"))]
    if ex[2] > 4: raise ValueError("peak_stage must be 0 to 4")
    with db() as c:
        c.execute("INSERT INTO stats(ts,workplace_id,chats,low,medium,high,held,conflict,disagreement,peak_stage,resolved,mode,app) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", (ts or int(time.time()), wid, *vals, *ex, mode, app))
        if people is not None:
            c.execute("UPDATE workplaces SET people=? WHERE id=?", (_n(people, "people"), wid))

def record_live_read(org_id, service, messages):
    """One AI reading of the live screen: when, who read and how many lines. No text."""
    with db() as c:
        c.execute("INSERT INTO live_reads(ts,org_id,service,messages) VALUES(?,?,?,?)", (int(time.time()), org_id, service, int(messages)))

def org_usage(org_id, days=30, rows=50):
    """What the app's Usage page shows one organization: each finished analysis (newest first) and the live AI readings, over `days`. Numbers only."""
    since = int(time.time()) - days * DAY; pr = pricing()
    name = lambda s: SERVICES.get(s, {"label": s})["label"]
    with db() as c:
        got = c.execute("SELECT u.ts, u.service, u.model, u.calls, u.tokens_in, u.tokens_out FROM usage u JOIN workplaces w ON w.id=u.workplace_id WHERE w.org_id=? AND u.ts>=? ORDER BY u.ts DESC, u.id DESC",
                        (org_id, since)).fetchall()
        live = c.execute("SELECT service, COUNT(*) n, SUM(messages) m, MAX(ts) last FROM live_reads WHERE org_id=? AND ts>=? GROUP BY service ORDER BY last DESC", (org_id, since)).fetchall()
    runs = []
    for r in got:
        ai = bool(SERVICES.get(r["service"], {}).get("ai"))          # a paid engine's line carries its AI calls and tokens; any other the messages it read
        runs.append({"ts": r["ts"], "service": r["service"], "label": name(r["service"]), "paid": ai, "messages": None if ai else r["calls"], "calls": r["calls"] if ai else None,
                     "tokens_in": r["tokens_in"] if ai else None, "tokens_out": r["tokens_out"] if ai else None, "cost": _cost(r["model"], r["tokens_in"], r["tokens_out"], pr) if ai else 0.0})
    return {"days": days, "currency": pr["currency"], "analyses": len(runs), "tokens_in": sum(x["tokens_in"] or 0 for x in runs), "tokens_out": sum(x["tokens_out"] or 0 for x in runs),
            "cost": round(sum(x["cost"] for x in runs), 2), "runs": runs[:rows], "live": [{"service": r["service"], "label": name(r["service"]), "readings": r["n"], "messages": r["m"], "ts": r["last"]} for r in live]}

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
                             "SELECT MAX(u.ts) FROM usage u JOIN workplaces w ON w.id=u.workplace_id WHERE w.org_id=? UNION ALL "
                             "SELECT MAX(e.ts) FROM events e JOIN workplaces w ON w.id=e.workplace_id WHERE w.org_id=? UNION ALL "
                             "SELECT MAX(f.ts) FROM fleet f JOIN workplaces w ON w.id=f.workplace_id WHERE w.org_id=?)", (o["id"], o["id"], o["id"], o["id"])).fetchone()["m"]
            fl = c.execute("SELECT f.app_version av, f.reader rd FROM fleet f JOIN workplaces w ON w.id=f.workplace_id WHERE w.org_id=? ORDER BY f.ts DESC LIMIT 1", (o["id"],)).fetchone()
            sg = c.execute("SELECT COUNT(*) n, COALESCE(SUM(high),0) h, COALESCE(SUM(low+medium+high+held),0) f FROM stats s JOIN workplaces w ON w.id=s.workplace_id WHERE w.org_id=? AND s.ts>=?", (o["id"], wk)).fetchone()
            u = _usage_rows(c, "AND w.org_id=?", [o["id"]])
            orgs.append({"id": o["id"], "name": o["name"], "region": o["region"], "plan": o["plan"], "status": o["status"], "workplaces": wps["n"],
                         "people": wps["p"], "tokens": u["tokens"], "cost": u["cost"], "last_active": _ago(last), "last_ts": last or 0,
                         "runs_week": sg["n"], "flags_week": sg["f"], "high_week": sg["h"], "state": org_state(o), "trial_end": o["trial_end"], "cap_cents": o["cap_cents"], "share_teaching": bool(o["share_teaching"]), "app_version": (fl["av"] if fl else "") or "", "reader": (fl["rd"] if fl else "") or ""})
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
            la = c.execute("SELECT MAX(t) m FROM (SELECT MAX(ts) t FROM stats WHERE workplace_id=? UNION ALL SELECT MAX(ts) FROM usage WHERE workplace_id=? UNION ALL "
                           "SELECT MAX(ts) FROM events WHERE workplace_id=? UNION ALL SELECT MAX(ts) FROM fleet WHERE workplace_id=?)", (w["id"],) * 4).fetchone()["m"]
            fl = c.execute("SELECT app_version av, engine_version ev, reader rd FROM fleet WHERE workplace_id=?", (w["id"],)).fetchone()
            out.append({"id": w["id"], "name": w["name"], "people": w["people"], "status": w["status"], "chats_week": s["ch"], "flags_week": s["fl"], "tokens": u["tokens"], "cost": u["cost"],
                        "last_active": _ago(la), "app_version": (fl["av"] if fl else "") or "", "engine_version": (fl["ev"] if fl else "") or "", "reader": (fl["rd"] if fl else "") or ""})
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
        cur = c.execute("INSERT INTO keys(kind,label,fingerprint,secret,created) VALUES(?,?,?,?,?)", (kind, label, fp, vault.seal(secret), int(time.time())))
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
        return vault.unseal(r["secret"]) if r else None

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


# ---- Felixa Master: installs, versions, last active, activity, audit log, price
import hashlib, re
EVENT_KINDS = ("install", "first_open", "deciphier_download", "open")
CHANNELS = ("web", "desktop", "phone", "mac", "unknown")
_ID = re.compile(r"[A-Za-z0-9_-]{6,64}")
_VER = re.compile(r"[0-9A-Za-z.+-]{1,20}")
_RDR = re.compile(r"[a-z_]{2,24}")

def _ver(v, what):
    v = "" if v in (None, "") else str(v)
    if v and not _VER.fullmatch(v): raise ValueError(f"{what} is not a version number")
    return v

def record_event(kind, install="", channel="unknown", app_version="", org_id=None, workplace=None, ts=None, app="hermit"):
    """An anonymous ping from an app: a random install id (only a short hash of it is kept), the kind, the channel and the app version. No names, no text.
    Returns True when it was stored. An install and a first open count once per install id; an open counts once an hour."""
    if kind not in EVENT_KINDS: raise ValueError("unknown event")
    app = _app(app)
    install = "" if install in (None, "") else str(install)
    if install and not _ID.fullmatch(install): raise ValueError("bad install id")
    ih = hashlib.sha256(install.encode()).hexdigest()[:16] if install else ""
    channel = channel if channel in CHANNELS else "unknown"
    ver = _ver(app_version, "app_version"); now = ts or int(time.time())
    wid = find_workplace(org_id, workplace) if org_id and workplace else None
    with db() as c:
        if kind in ("install", "first_open") and ih and c.execute("SELECT 1 FROM events WHERE kind=? AND install=?", (kind, ih)).fetchone(): return False
        if kind == "open" and ih and c.execute("SELECT 1 FROM events WHERE kind='open' AND install=? AND ts>?", (ih, now - 3600)).fetchone(): return False
        c.execute("INSERT INTO events(ts,kind,install,channel,app_version,org_id,workplace_id,app) VALUES(?,?,?,?,?,?,?,?)", (now, kind, ih, channel, ver, org_id if wid else None, wid, app))
    return True

def touch_fleet(org_id, workplace, app_version="", engine_version="", reader="", ts=None):
    """Remembers which app version, engine version and reader a workplace is using now. A part left out keeps its last known value."""
    wid = find_workplace(org_id, workplace)
    if wid is None: raise ValueError("unknown workplace")
    av, ev = _ver(app_version, "app_version"), _ver(engine_version, "engine_version")
    reader = "" if reader in (None, "") else str(reader)
    if reader and not _RDR.fullmatch(reader): raise ValueError("reader is not valid")
    with db() as c:
        old = c.execute("SELECT app_version a, engine_version e, reader r FROM fleet WHERE workplace_id=?", (wid,)).fetchone()
        if old: av, ev, reader = av or old["a"], ev or old["e"], reader or old["r"]
        c.execute("INSERT OR REPLACE INTO fleet(workplace_id,ts,app_version,engine_version,reader) VALUES(?,?,?,?,?)", (wid, ts or int(time.time()), av, ev, reader))

def _bins(stamps, since, now, n=12):
    out = [0] * n; span = max(1, now - since)
    for t in stamps:
        if since <= t <= now: out[min(n - 1, int((t - since) * n / span))] += 1
    return out

EVENT_TEXT = {"install": "App installed", "first_open": "First open", "deciphier_download": "Deciphier downloaded", "open": "App opened"}

def activity(days=30, app=None, hide=()):
    """Owner view: installs, downloads, who is active, runs and flags, with a short trend and a feed of what just happened."""
    days = max(1, min(int(days), 365)); now = int(time.time()); since = now - days * DAY; wk = now - 7 * DAY
    app = _app(app) if app else None
    A, P = (" AND app=?", (app,)) if app else ("", ())
    with db() as c:
        ev = lambda k, a: [r[0] for r in c.execute("SELECT ts FROM events WHERE kind=? AND ts>=?" + A, (k, a, *P))]
        ins, dls, fo = ev("install", since), ev("deciphier_download", since), ev("first_open", since)
        runs = [r[0] for r in c.execute("SELECT ts FROM stats WHERE ts>=?" + A, (since, *P))]
        live_runs = c.execute("SELECT COUNT(*) FROM stats WHERE ts>=? AND mode='live'" + A, (since, *P)).fetchone()[0]
        flags = c.execute("SELECT COALESCE(SUM(low+medium+high+held),0) f, COALESCE(SUM(high),0) h FROM stats WHERE ts>=?" + A, (since, *P)).fetchone()
        flag_ts = [r[0] for r in c.execute("SELECT ts FROM stats WHERE ts>=? AND low+medium+high+held>0" + A, (since, *P))]
        total = c.execute("SELECT COUNT(*) FROM workplaces").fetchone()[0] if not app else c.execute("SELECT COUNT(*) FROM (SELECT workplace_id FROM stats WHERE app=? UNION SELECT workplace_id FROM usage WHERE app=? UNION SELECT workplace_id FROM events WHERE app=? AND workplace_id IS NOT NULL)", (app,) * 3).fetchone()[0]
        act = c.execute("SELECT COUNT(*) FROM (SELECT workplace_id FROM stats WHERE ts>=?" + A + " UNION SELECT workplace_id FROM usage WHERE ts>=?" + A + " UNION "
                        "SELECT workplace_id FROM events WHERE ts>=? AND workplace_id IS NOT NULL" + A + (" UNION SELECT workplace_id FROM fleet WHERE ts>=?)" if not app else ")"), (wk, *P, wk, *P, wk, *P, *((wk,) if not app else ()))).fetchone()[0]
        cost = _usage_rows(c, "AND u.app=?" if app else "", [app] if app else [], days)["cost"]
        feed = []
        for r in c.execute("SELECT e.ts, e.kind, e.channel, o.name org FROM events e LEFT JOIN orgs o ON o.id=e.org_id" + (" WHERE e.app=?" if app else "") + " ORDER BY e.ts DESC LIMIT 40", P):
            feed.append({"ts": r["ts"], "kind": {"install": "install", "first_open": "install", "deciphier_download": "download", "open": "open"}[r["kind"]], "organization": r["org"],
                         "text": EVENT_TEXT[r["kind"]] + (f" ({r['channel']})" if r["channel"] not in ("", "unknown") else "")})
        for r in c.execute("SELECT s.ts, s.mode, o.name org, s.high, s.low+s.medium+s.high+s.held fl FROM stats s JOIN workplaces w ON w.id=s.workplace_id JOIN orgs o ON o.id=w.org_id" + (" WHERE s.app=?" if app else "") + " ORDER BY s.ts DESC LIMIT 40", P):
            feed.append({"ts": r["ts"], "kind": "run", "organization": r["org"], "text": ("Live read" if r["mode"] == "live" else "Report finished") + f", {r['fl']} flag{'' if r['fl'] == 1 else 's'}" + (f", {r['high']} High Risk" if r["high"] else "")})
        for r in ([] if app == "phantom" else c.execute("SELECT a.ts, a.actor, a.action, o.name org FROM audit a LEFT JOIN orgs o ON o.id=a.org_id"
                                                      + (" WHERE a.action NOT IN (" + ",".join("?" * len(hide)) + ")" if hide else "") + " ORDER BY a.ts DESC LIMIT 40", tuple(hide))):
            app = r["action"] == "app.login"
            feed.append({"ts": r["ts"], "kind": "login" if r["action"] in ("login", "app.login") else "change", "organization": r["org"],
                         "text": ("Someone signed in to the app with the access code" if app else f"{r['actor']} signed in" if r["action"] == "login" else f"{r['actor']}: {plain_action(r['action'])}")})
    feed.sort(key=lambda x: -x["ts"])
    wkn = lambda a: len([t for t in a if t >= wk])
    return {"days": days, "installs": len(ins), "first_opens": len(fo), "downloads": len(dls), "installs_week": wkn(ins), "downloads_week": wkn(dls),
            "workplaces": total, "active_workplaces": act, "quiet_workplaces": total - act, "runs": len(runs), "runs_live": live_runs, "runs_report": len(runs) - live_runs, "flags": flags["f"], "high": flags["h"], "cost": cost,
            "series": {"installs": _bins(ins, since, now), "downloads": _bins(dls, since, now), "runs": _bins(runs, since, now), "flags": _bins(flag_ts, since, now)},
            "feed": feed[:40]}

def fleet_summary():
    """Which app version, engine version and reader each workplace reports, and who is behind the newest release."""
    latest = config.LATEST_VERSION
    with db() as c:
        rows = c.execute("SELECT w.name wn, o.name org, f.app_version av, f.engine_version ev, f.reader rd, f.ts FROM workplaces w JOIN orgs o ON o.id=w.org_id "
                         "LEFT JOIN fleet f ON f.workplace_id=w.id ORDER BY o.name, w.name").fetchall()
    ver, rdr, behind = {}, {}, []
    for r in rows:
        v = r["av"] or "unknown"; ver[v] = ver.get(v, 0) + 1
        k = r["rd"] or "unknown"; rdr[k] = rdr.get(k, 0) + 1
        if r["av"] and r["av"] != latest: behind.append({"organization": r["org"], "workplace": r["wn"], "version": r["av"]})
    order = lambda d: [{"name": k, "workplaces": n} for k, n in sorted(d.items(), key=lambda x: (-x[1], x[0]))]
    eng = {}
    for r in rows: k = r["ev"] or "unknown"; eng[k] = eng.get(k, 0) + 1
    return {"latest": latest, "workplaces": len(rows), "versions": order(ver), "engine_versions": order(eng), "readers": order(rdr), "behind": behind}

def audit_log(limit=100, org_id=None):
    limit = max(1, min(int(limit), 500))
    with db() as c:
        q = "SELECT a.ts, a.actor, a.action, a.target, o.name org FROM audit a LEFT JOIN orgs o ON o.id=a.org_id"
        args = []
        if org_id: q += " WHERE a.org_id=?"; args.append(org_id)
        return [{"ts": r["ts"], "actor": r["actor"], "action": r["action"], "target": r["target"], "organization": r["org"]} for r in c.execute(q + " ORDER BY a.ts DESC, a.id DESC LIMIT ?", [*args, limit])]

# ---- price: one monthly fee that follows usage, in two lines: Live (a chat read as it happens) and Reports (finished chats and files).
# AI cost passes through at the engine's list price, with a markup per line that is 0 by default (no margin). An optional fee per 1,000 messages read can be set per line.
# Word rules and Ollama on the customer's machine have no AI cost. Deciphier is a one-time optional fee.
PRICE_DEFAULTS = {"report_markup_pct": 0, "live_markup_pct": 0, "report_per_1k_cents": 0, "live_per_1k_cents": 0, "min_monthly_cents": 0, "deciphier_cents": 1999, "environment_per_use_cents": 500, "wizard_cents": 699, "vip_cents": 499}
PRICE_LIMITS = {"report_markup_pct": (0, 1000), "live_markup_pct": (0, 1000), "report_per_1k_cents": (0, 100000), "live_per_1k_cents": (0, 100000), "min_monthly_cents": (0, 1000000), "deciphier_cents": (0, 100000), "environment_per_use_cents": (0, 10000), "wizard_cents": (0, 100000), "vip_cents": (0, 100000)}

def get_settings(c=None):
    """c: the connection of a caller that already holds one (the licence tables share this file, so a second connection would wait on its write lock)."""
    if c is None:
        with db() as c2: return get_settings(c2)
    got = {r["k"]: r["v"] for r in c.execute("SELECT k, v FROM settings")}
    return {k: (int(got[k]) if k in got and re.fullmatch(r"\d+", got[k]) else d) for k, d in PRICE_DEFAULTS.items()}

CURRENCIES = ("USD", "CAD", "EUR")
CURRENCY_DEFAULT = "CAD"                # every price and every setup, until the owner chooses another

def price_currency(c=None):
    """The one currency of every price Master shows and invoices: plan, products and setup."""
    try:
        if c is None:
            with db() as c2: r = c2.execute("SELECT v FROM settings WHERE k='price_currency'").fetchone()
        else: r = c.execute("SELECT v FROM settings WHERE k='price_currency'").fetchone()
    except Exception: return CURRENCY_DEFAULT
    return r["v"] if r and r["v"] in CURRENCIES else CURRENCY_DEFAULT

def vip_currency(c=None):
    """The currency of the VIP payment link. It changes only when the owner has changed that link."""
    try:
        if c is None:
            with db() as c2: r = c2.execute("SELECT v FROM settings WHERE k='vip_currency'").fetchone()
        else: r = c.execute("SELECT v FROM settings WHERE k='vip_currency'").fetchone()
    except Exception: return CURRENCY_DEFAULT
    return r["v"] if r and r["v"] in CURRENCIES else CURRENCY_DEFAULT

def set_vip_currency(cur):
    if not isinstance(cur, str) or cur not in CURRENCIES: raise ValueError("Choose USD, CAD or EUR")
    with db() as c: c.execute("INSERT OR REPLACE INTO settings(k,v) VALUES('vip_currency',?)", (cur,))
    return cur

def set_price_currency(cur, c=None):
    if not isinstance(cur, str) or cur not in CURRENCIES: raise ValueError("Choose USD, CAD or EUR")
    if c is None:
        with db() as c2: c2.execute("INSERT OR REPLACE INTO settings(k,v) VALUES('price_currency',?)", (cur,))
    else: c.execute("INSERT OR REPLACE INTO settings(k,v) VALUES('price_currency',?)", (cur,))
    return cur

def set_settings(**kw):
    for k, v in kw.items():
        if k not in PRICE_LIMITS: raise ValueError("unknown setting")
        lo, hi = PRICE_LIMITS[k]
        if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi: raise ValueError(f"{k} must be a whole number from {lo} to {hi}")
    with db() as c:
        for k, v in kw.items(): c.execute("INSERT OR REPLACE INTO settings(k,v) VALUES(?,?)", (k, str(v)))
    return get_settings()

def price_list():
    """Every engine with the provider's price per 1 million tokens and what a customer pays on each line (Reports, Live)."""
    s, pr = get_settings(), pricing(); fr, fl = 1 + s["report_markup_pct"] / 100, 1 + s["live_markup_pct"] / 100
    return {"currency": pr["currency"], "prices_confirmed": pr["confirmed"], "report_markup_pct": s["report_markup_pct"], "live_markup_pct": s["live_markup_pct"],
            "report_per_1k_cents": s["report_per_1k_cents"], "live_per_1k_cents": s["live_per_1k_cents"],
            "models": [{"model": m, "label": p.get("label", m), "provider": p.get("provider", ""), "cost_in": p["in"], "cost_out": p["out"],
                        "report_in": round(p["in"] * fr, 2), "report_out": round(p["out"] * fr, 2), "live_in": round(p["in"] * fl, 2), "live_out": round(p["out"] * fl, 2)} for m, p in pr["models"].items()]}

def _line(c, org_id, mode, days, since, markup_pct, per_1k_cents):
    u = _usage_rows(c, "AND w.org_id=? AND u.mode=?", [org_id, mode], days)
    st = c.execute("SELECT COUNT(*) n, COALESCE(SUM(s.chats),0) m FROM stats s JOIN workplaces w ON w.id=s.workplace_id WHERE w.org_id=? AND s.mode=? AND s.ts>=?", (org_id, mode, since)).fetchone()
    cost_c = round(u["cost"] * 100)
    return {"runs": st["n"], "messages": st["m"], "calls": u["calls"], "tokens": u["tokens"], "ai_cost_cents": cost_c,
            "usage_cents": round(cost_c * (1 + markup_pct / 100)) + round(st["m"] / 1000 * per_1k_cents)}

def billing(days=30):
    """Per organization for the last `days`: the monthly fee that follows usage, Live and Reports apart, plus Deciphier fees recorded in the period.
    An Active organization that ran something pays at least the monthly minimum. Trial is free. There is no margin line: AI cost passes through at the list price."""
    days = max(1, min(int(days), 365)); since = int(time.time()) - days * DAY; s = get_settings(); pr = pricing(); out = []
    with db() as c:
        for o in c.execute("SELECT * FROM orgs ORDER BY name").fetchall():
            live = _line(c, o["id"], "live", days, since, s["live_markup_pct"], s["live_per_1k_cents"])
            rep = _line(c, o["id"], "report", days, since, s["report_markup_pct"], s["report_per_1k_cents"])
            use_c = live["usage_cents"] + rep["usage_cents"]; active = live["runs"] + rep["runs"] > 0 or live["calls"] + rep["calls"] > 0; note = ""
            if o["status"] == "Trial": use_c, note = 0, "Trial, not billed"
            elif o["status"] == "Active" and active: use_c = max(use_c, s["min_monthly_cents"])
            elif o["status"] == "Paused" and not use_c: note = "Paused"
            env_on = bool(c.execute("SELECT enabled FROM addons WHERE org_id=? AND addon='environment'", (o["id"],)).fetchone() and c.execute("SELECT enabled FROM addons WHERE org_id=? AND addon='environment'", (o["id"],)).fetchone()["enabled"])
            ec = c.execute("SELECT COALESCE(SUM(u.calls),0) n FROM usage u JOIN workplaces w ON w.id=u.workplace_id WHERE w.org_id=? AND u.service='environment_search' AND u.ts>=?", (o["id"], since)).fetchone()["n"]
            env_c = ec * s["environment_per_use_cents"] if env_on and o["status"] != "Trial" else 0
            use_c += env_c
            p = c.execute("SELECT COALESCE(SUM(qty),0) q, COALESCE(SUM(amount_cents),0) a FROM purchases WHERE org_id=? AND kind='deciphier' AND ts>=?", (o["id"], since)).fetchone()
            out.append({"id": o["id"], "name": o["name"], "status": o["status"], "live": live, "report": rep, "runs": live["runs"] + rep["runs"], "messages": live["messages"] + rep["messages"],
                        "tokens": live["tokens"] + rep["tokens"], "ai_cost_cents": live["ai_cost_cents"] + rep["ai_cost_cents"], "usage_cents": use_c, "environment": {"enabled": env_on, "searches": ec, "cents": env_c},
                        "deciphier_qty": p["q"], "deciphier_cents": p["a"], "total_cents": use_c + p["a"], "note": note})
    tot_env = {"searches": sum(x["environment"]["searches"] for x in out), "cents": sum(x["environment"]["cents"] for x in out), "workplaces_on": sum(1 for x in out if x["environment"]["enabled"])}
    keys = ("runs", "messages", "tokens", "ai_cost_cents", "usage_cents", "deciphier_qty", "deciphier_cents", "total_cents")
    tot = {k: sum(x[k] for x in out) for k in keys}
    tot["environment"] = tot_env
    tot["live_messages"] = sum(x["live"]["messages"] for x in out); tot["report_messages"] = sum(x["report"]["messages"] for x in out)
    tot["live_usage_cents"] = sum(x["live"]["usage_cents"] for x in out); tot["report_usage_cents"] = sum(x["report"]["usage_cents"] for x in out)
    return {"days": days, "currency": pr["currency"], "prices_confirmed": pr["confirmed"], "settings": s, "organizations": out, "totals": tot}

def record_purchase(org_id, kind="deciphier", qty=1, amount_cents=None, note=""):
    """The owner records that an organization bought Deciphier (one time, optional). Payment itself is handled outside Hermit for now."""
    if kind != "deciphier": raise ValueError("unknown purchase")
    if isinstance(qty, bool) or not isinstance(qty, int) or not 1 <= qty <= 1000: raise ValueError("qty must be a whole number from 1 to 1000")
    amount = qty * get_settings()["deciphier_cents"] if amount_cents is None else amount_cents
    if isinstance(amount, bool) or not isinstance(amount, int) or not 0 <= amount <= 10**7: raise ValueError("amount must be whole cents, 0 or more")
    with db() as c:
        if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone(): raise ValueError("unknown organization")
        return c.execute("INSERT INTO purchases(ts,org_id,kind,qty,amount_cents,note) VALUES(?,?,?,?,?,?)", (int(time.time()), org_id, kind, qty, amount, str(note or "")[:120])).lastrowid

def list_purchases(limit=50):
    with db() as c:
        return [dict(r) for r in c.execute("SELECT p.id, p.ts, p.org_id, o.name organization, p.kind, p.qty, p.amount_cents, p.note FROM purchases p JOIN orgs o ON o.id=p.org_id ORDER BY p.ts DESC, p.id DESC LIMIT ?", (max(1, min(int(limit), 200)),))]


# ---- optional add-ons: off for every organization until the owner turns them on. Environment research is billed per use: every lookup counts, whether a free or a paid source answered.
ADDONS = ("environment", "hermit", "phantom")      # hermit and phantom are the products an organization may use (see product_on)
PRODUCT_DEFAULT = {"hermit": True, "phantom": False}     # with no switch saved: Hermit stays on (no existing customer loses it), Phantom needs a switch or a purchase

def set_addon(org_id, addon, enabled, c=None):
    """c: a connection the caller already has open (its own transaction, which also holds the write lock); without it the switch opens its own."""
    if addon not in ADDONS: raise ValueError("unknown add-on")
    if not isinstance(enabled, bool): raise ValueError("enabled must be true or false")
    def go(cc):
        if not cc.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone(): raise ValueError("unknown organization")
        cc.execute("INSERT OR REPLACE INTO addons(org_id,addon,enabled,ts) VALUES(?,?,?,?)", (org_id, addon, int(enabled), int(time.time())))
    if c is not None: go(c)
    else:
        with db() as cc: go(cc)
    return enabled

def addon_on(org_id, addon):
    with db() as c:
        r = c.execute("SELECT enabled FROM addons WHERE org_id=? AND addon=?", (org_id, addon)).fetchone()
    return bool(r and r["enabled"])

def product_on(org_id, product):
    """Whether an organization may use a product ("hermit" or "phantom"). During a trial that has not ended every product is open. After it, the organization has what the owner switched on, or what a purchase switched on;
    with no switch saved, Hermit counts as on and Phantom as off (PRODUCT_DEFAULT)."""
    if product not in PRODUCT_DEFAULT: raise ValueError("unknown product")
    with db() as c:
        o = c.execute("SELECT status, trial_end FROM orgs WHERE id=?", (str(org_id or ""),)).fetchone()
        r = c.execute("SELECT enabled FROM addons WHERE org_id=? AND addon=?", (str(org_id or ""), product)).fetchone()
    if o and org_state(o) == "Trial": return True
    return bool(r["enabled"]) if r is not None else PRODUCT_DEFAULT[product]

def family_for(org_id):
    """The engines Master runs for an organization: everything it owns. "both" when it has Hermit and Phantom, else the one it has, None when it has neither. The client never chooses this."""
    h, p = product_on(org_id, "hermit"), product_on(org_id, "phantom")
    return "both" if h and p else "hermit" if h else "phantom" if p else None

def list_addons():
    with db() as c:
        rows = c.execute("SELECT o.id, o.name, o.status, o.trial_end, (SELECT enabled FROM addons a WHERE a.org_id=o.id AND a.addon='environment') e, (SELECT enabled FROM addons a WHERE a.org_id=o.id AND a.addon='hermit') h, (SELECT enabled FROM addons a WHERE a.org_id=o.id AND a.addon='phantom') p FROM orgs o ORDER BY o.name").fetchall()
    return [{"org_id": r["id"], "organization": r["name"], "environment": bool(r["e"]), "hermit": product_on(r["id"], "hermit"), "phantom": product_on(r["id"], "phantom"),
             "hermit_switch": bool(r["h"]) if r["h"] is not None else PRODUCT_DEFAULT["hermit"], "phantom_switch": bool(r["p"]) if r["p"] is not None else PRODUCT_DEFAULT["phantom"],
             "trial": org_state(r) == "Trial", "trial_end": r["trial_end"]} for r in rows]


# ---- sources an organization connects for Environment Setup. The secret is stored here and never returned: lists show only that a source is connected.
SOURCE_KINDS = ("youtube", "twitch", "reddit")

# ---- API keys of the engines an organization is given (the providers of the price list). Same vault table, source ids api_<provider>; never part of SOURCE_KINDS, so no app and no customer list shows them.
def engine_key_provider(source):
    """The price-list provider a source id stands for (api_openai -> OpenAI), or None when it is not an engine key of a provider in the price list."""
    if not isinstance(source, str) or not re.fullmatch(r"api_[a-z0-9]{2,20}", source): return None
    for m in pricing()["models"].values():
        p = str(m.get("provider") or "")
        if p and "api_" + re.sub(r"[^a-z0-9]", "", p.lower()) == source: return p
    return None

def engine_key_source(provider):
    return "api_" + re.sub(r"[^a-z0-9]", "", str(provider).lower())

def engine_keys(org_id):
    """For the owner only: one row per provider of the price list: whether this organization has a key (never the key)."""
    with db() as c: got = {r["source"]: r["ts"] for r in c.execute("SELECT source, ts FROM org_sources WHERE org_id=? AND source LIKE 'api\\_%' ESCAPE '\\'", (org_id,))}
    provs = []
    for m in pricing()["models"].values():
        p = str(m.get("provider") or "")
        if p and p not in provs: provs.append(p)
    return [{"source": engine_key_source(p), "provider": p, "connected": engine_key_source(p) in got, "since": got.get(engine_key_source(p))} for p in provs]

def set_org_source(org_id, source, secret):
    eng = engine_key_provider(source)
    if source not in SOURCE_KINDS and not eng: raise ValueError("unknown source")
    secret = str(secret or "").strip()
    if not 8 <= len(secret) <= 300: raise ValueError("A key is 8 to 300 characters")
    if not eng and source != "youtube" and not re.fullmatch(r"[^:\s]+:[^:\s]+", secret): raise ValueError("Write it as id:secret")
    with db() as c:
        if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone(): raise ValueError("unknown organization")
        c.execute("INSERT OR REPLACE INTO org_sources(org_id,source,secret,ts) VALUES(?,?,?,?)", (org_id, source, vault.seal(secret), int(time.time())))

def remove_org_source(org_id, source):
    if source not in SOURCE_KINDS and not engine_key_provider(source): raise ValueError("unknown source")
    with db() as c: c.execute("DELETE FROM org_sources WHERE org_id=? AND source=?", (org_id, source))

def org_sources(org_id):
    with db() as c: got = {r["source"]: r["ts"] for r in c.execute("SELECT source, ts FROM org_sources WHERE org_id=?", (org_id,))}
    return [{"source": k, "connected": k in got, "since": got.get(k)} for k in SOURCE_KINDS]

def org_source_secrets(org_id):
    with db() as c: return {r["source"]: vault.unseal(r["secret"]) for r in c.execute("SELECT source, secret FROM org_sources WHERE org_id=?", (org_id,))}


# ---- pilot controls: Pause really stops access, a trial can end, and a monthly cap stops new reads. The owner sets them; nothing here touches the numbers already recorded.
TRIAL_DAYS = config.TRIAL_DAYS          # 14 days: one length for every new organization (config.py)

def org_state(o):
    """Active, Trial, Paused or Expired (a Trial whose end date has passed)."""
    if o["status"] == "Trial" and o["trial_end"] and o["trial_end"] < int(time.time()): return "Expired"
    return o["status"]

def licence_trial_over(org_id, c=None):
    """True when the licence layer is on, the organization is still on a trial and its licence trial (14 days by default) has ended with nothing paid.
    The app door (gateway) and the numbers route have their own, older trial clock; this makes the licence's clock count there too, so a self sign-up trial stops after its days everywhere.
    An organization the owner set to Active is the owner's decision and is not touched."""
    if not config.LICENSE: return False
    try:
        if c is None:
            with db() as cc: return licence_trial_over(org_id, cc)
        r = c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone()
    except sqlite3.OperationalError:
        return False                                          # no licence table yet: nothing to follow
    if not r or r["trial_ends"] is None: return False
    now = int(time.time())
    if "vip_until" in r.keys() and (r["vip_until"] or 0) >= now: return False      # Felixa VIP keeps the door open
    return now > r["trial_ends"] and not (r["paid_until"] is not None and now <= r["paid_until"])

def access(org_id):
    """None when the organization may sign in, send numbers and read chats. Otherwise the plain reason."""
    with db() as c:
        o = c.execute("SELECT status, trial_end FROM orgs WHERE id=?", (str(org_id or ""),)).fetchone()
        if not o: return None                      # an unknown organization is the route's own error, not a pause
        st = org_state(o)
        if st == "Trial" and licence_trial_over(str(org_id), c): st = "Expired"
    if st == "Paused": return "This organization is paused"
    if st == "Expired": return "The trial has ended"
    return None

def month_cost_cents(org_id, days=30):
    """What the customer would be billed for reading in the last `days`: AI cost plus fees, Live and Reports. Used for the cap."""
    s = get_settings(); since = int(time.time()) - days * DAY
    with db() as c:
        return (_line(c, org_id, "live", days, since, s["live_markup_pct"], s["live_per_1k_cents"])["usage_cents"]
                + _line(c, org_id, "report", days, since, s["report_markup_pct"], s["report_per_1k_cents"])["usage_cents"])

def cap_reached(org_id):
    with db() as c: o = c.execute("SELECT cap_cents FROM orgs WHERE id=?", (str(org_id or ""),)).fetchone()
    return bool(o and o["cap_cents"] and month_cost_cents(org_id) >= o["cap_cents"])

def org_limits(org_id):
    with db() as c: o = c.execute("SELECT status, trial_end, cap_cents, share_teaching FROM orgs WHERE id=?", (org_id,)).fetchone()
    return {"status": o["status"], "state": org_state(o), "trial_end": o["trial_end"], "cap_cents": o["cap_cents"], "share_teaching": bool(o["share_teaching"])} if o else None

def set_org_limits(org_id, status=None, trial_end="keep", cap_cents=None, share_teaching=None):
    """Owner only (the route checks). trial_end is a whole number of seconds, or None for no end. cap_cents 0 means no cap."""
    with db() as c:
        if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone(): raise ValueError("unknown organization")
        if status is not None:
            if status not in ("Active", "Trial", "Paused"): raise ValueError("status must be Active, Trial or Paused")
            c.execute("UPDATE orgs SET status=? WHERE id=?", (status, org_id))
        if trial_end != "keep":
            if trial_end is not None and (isinstance(trial_end, bool) or not isinstance(trial_end, int) or not 0 < trial_end < 4102444800): raise ValueError("trial end is not a valid date")
            c.execute("UPDATE orgs SET trial_end=? WHERE id=?", (trial_end, org_id))
        if cap_cents is not None:
            if isinstance(cap_cents, bool) or not isinstance(cap_cents, int) or not 0 <= cap_cents <= 10**7: raise ValueError("the cap must be whole cents, 0 or more")
            c.execute("UPDATE orgs SET cap_cents=? WHERE id=?", (cap_cents, org_id))
        if share_teaching is not None:
            if not isinstance(share_teaching, bool): raise ValueError("teaching must be true or false")
            c.execute("UPDATE orgs SET share_teaching=? WHERE id=?", (int(share_teaching), org_id))
    return org_limits(org_id)

def teaching_consent(org_id):
    """May masked examples from this organization be kept for teaching? Off by default. The Teach pipeline asks this before it keeps anything."""
    with db() as c: o = c.execute("SELECT share_teaching FROM orgs WHERE id=?", (str(org_id or ""),)).fetchone()
    return bool(o and o["share_teaching"]) and access(org_id) is None

def create_org(name, region="US", plan="Team", status="Trial"):
    """A new organization with a url-safe id. A Trial gets an end date TRIAL_DAYS from now."""
    name = re.sub(r"\s+", " ", str(name or "")).strip()
    if not 2 <= len(name) <= 80: raise ValueError("Give the organization a name (2 to 80 characters)")
    if region not in ("US", "EU"): raise ValueError("region must be US or EU")
    if status not in ("Active", "Trial", "Paused"): raise ValueError("status must be Active, Trial or Paused")
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "org"; oid, n = base, 1
    with db() as c:
        while c.execute("SELECT 1 FROM orgs WHERE id=?", (oid,)).fetchone(): n += 1; oid = f"{base}-{n}"
        c.execute("INSERT INTO orgs(id,name,region,plan,status,created,trial_end) VALUES(?,?,?,?,?,?,?)",
                  (oid, name, region, str(plan or "Team")[:40], status, int(time.time()), int(time.time()) + TRIAL_DAYS * DAY if status == "Trial" else None))
    return oid


# ---- the access code of the Hermit app: one per organization. The gateway (gateway.py) lets a visitor in with it. Easy to read and to type, easy to replace.
APP_WORDS = ("amber", "anchor", "apple", "arrow", "aspen", "atlas", "badge", "baker", "beach", "birch", "blaze", "bloom", "brave", "bridge", "brook", "cabin", "candle", "canyon", "cedar", "cherry",
             "cliff", "cloud", "clover", "coast", "comet", "coral", "crane", "creek", "daisy", "dawn", "delta", "desert", "dune", "eagle", "ember", "falcon", "fern", "field", "flame", "forest",
             "frost", "garden", "glade", "glow", "grove", "harbor", "hazel", "heron", "hill", "honey", "island", "ivory", "jade", "jewel", "juniper", "kite", "lake", "lantern", "laurel", "lemon",
             "light", "lilac", "lotus", "maple", "meadow", "mint", "misty", "moon", "moss", "north", "oasis", "ocean", "olive", "orchid", "otter", "pearl", "pebble", "pine", "plum", "pond",
             "poppy", "quartz", "quiet", "rain", "raven", "reed", "ridge", "river", "robin", "rose", "sage", "sand", "shell", "silver", "sky", "snow", "spark", "spring", "star", "stone",
             "storm", "summit", "sun", "swan", "thistle", "tide", "tulip", "valley", "velvet", "violet", "walnut", "wave", "willow", "wind", "winter", "wren", "yarrow", "zephyr", "zinnia", "zest")

def _code_hash(code):
    return hmac.new(config.SECRET.encode(), b"appcode|" + code.encode(), hashlib.sha256).hexdigest()

def normalize_app_code(code):
    return re.sub(r"[\s_]+", "-", str(code or "").strip().lower())[:60]

def _new_app_code():
    import secrets as _s
    return "-".join(_s.choice(APP_WORDS) for _ in range(3)) + "-" + f"{_s.randbelow(10000):04d}"

def app_code(org_id, create=True):
    """The organization's access code, or None. Made on first ask when `create` is true."""
    with db() as c:
        o = c.execute("SELECT app_code_enc FROM orgs WHERE id=?", (org_id,)).fetchone()
        if not o: return None
        if o["app_code_enc"]: return vault.unseal(o["app_code_enc"])
    return regenerate_app_code(org_id)["code"] if create else None

def regenerate_app_code(org_id):
    """A new code. Everyone who was let in with the old one is signed out (the generation number goes up)."""
    code = _new_app_code()
    with db() as c:
        if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone(): raise ValueError("unknown organization")
        c.execute("UPDATE orgs SET app_code_hash=?, app_code_enc=?, app_code_gen=app_code_gen+1 WHERE id=?", (_code_hash(code), vault.seal(code), org_id))
        gen = c.execute("SELECT app_code_gen g FROM orgs WHERE id=?", (org_id,)).fetchone()["g"]
    return {"code": code, "generation": gen}

def set_app_code(org_id, code):
    """The owner picks the organization's code (4 to 60 characters). Everyone let in with the old code is signed out."""
    code = normalize_app_code(code)
    if not 4 <= len(code) <= 60: raise ValueError("A code needs 4 to 60 characters")
    with db() as c:
        if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone(): raise ValueError("unknown organization")
        c.execute("UPDATE orgs SET app_code_hash=?, app_code_enc=?, app_code_gen=app_code_gen+1 WHERE id=?", (_code_hash(code), vault.seal(code), org_id))

def find_org(name_or_id):
    with db() as c:
        r = c.execute("SELECT id FROM orgs WHERE id=? OR lower(name)=lower(?)", (str(name_or_id), str(name_or_id))).fetchone()
    return r["id"] if r else None

def owner_home_org():
    """The organization a platform owner enters at the Hermit page: the one named Master if there is one, otherwise the first by name."""
    with db() as c:
        r = c.execute("SELECT id FROM orgs WHERE lower(name)='master' OR lower(id)='master' ORDER BY name LIMIT 1").fetchone() or c.execute("SELECT id FROM orgs ORDER BY name LIMIT 1").fetchone()
    return r["id"] if r else None

def org_for_app_code(code):
    """(org_id, generation) for a code someone typed, or None."""
    code = normalize_app_code(code)
    if len(code) < 4: return None
    with db() as c:
        o = c.execute("SELECT id, app_code_gen g FROM orgs WHERE app_code_hash=?", (_code_hash(code),)).fetchone()
    return (o["id"], o["g"]) if o else None

def test_readers(org_id):
    with db() as c:
        o = c.execute("SELECT test_readers t FROM orgs WHERE id=?", (str(org_id or ""),)).fetchone()
    return bool(o and o["t"])

def set_test_readers(org_id, on):
    with db() as c: c.execute("UPDATE orgs SET test_readers=? WHERE id=?", (1 if on else 0, org_id))

def app_code_generation(org_id):
    with db() as c:
        o = c.execute("SELECT app_code_gen g FROM orgs WHERE id=?", (org_id,)).fetchone()
    return o["g"] if o else None


# ---- passkeys (Face ID, Touch ID, Windows Hello): only the public key is kept
def add_passkey(email, cred_id, pub, count=0, label=""):
    with db() as c: c.execute("INSERT INTO passkeys(id,email,pub,sign_count,label,created) VALUES(?,?,?,?,?,?)", (cred_id, email.lower(), json.dumps(pub), int(count), str(label)[:60], int(time.time())))

def get_passkey(cred_id):
    with db() as c: r = c.execute("SELECT id,email,pub,sign_count FROM passkeys WHERE id=?", (str(cred_id),)).fetchone()
    return {"id": r["id"], "email": r["email"], "pub": json.loads(r["pub"]), "sign_count": r["sign_count"]} if r else None

def list_passkeys(email):
    with db() as c: return [dict(r) for r in c.execute("SELECT id,label,created,last_used FROM passkeys WHERE email=? ORDER BY created", (email.lower(),))]

def touch_passkey(cred_id, count):
    with db() as c: c.execute("UPDATE passkeys SET sign_count=?, last_used=? WHERE id=?", (int(count), int(time.time()), cred_id))

def remove_passkey(email, cred_id):
    with db() as c: c.execute("DELETE FROM passkeys WHERE id=? AND email=?", (cred_id, email.lower()))


# ---- Hermit app sessions ended by Logout (the gateway's cookies carry a session id; the id stays here until the cookie would have expired anyway)
_REVOKED_READY = set()

def _revoked_table(c):
    if config.DB_PATH not in _REVOKED_READY:
        c.execute("CREATE TABLE IF NOT EXISTS gate_revoked(sid TEXT PRIMARY KEY, until INTEGER NOT NULL)"); _REVOKED_READY.add(config.DB_PATH)

def revoke_session(sid, until):
    with db() as c:
        _revoked_table(c)
        c.execute("DELETE FROM gate_revoked WHERE until < ?", (int(time.time()),))
        c.execute("INSERT OR REPLACE INTO gate_revoked(sid, until) VALUES(?,?)", (str(sid)[:64], int(until)))

def session_revoked(sid):
    with db() as c:
        _revoked_table(c)
        return c.execute("SELECT 1 FROM gate_revoked WHERE sid=?", (str(sid)[:64],)).fetchone() is not None
