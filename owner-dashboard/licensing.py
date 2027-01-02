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
import mailer as customer
import vip
import terms

log = logging.getLogger("hermit")
DAY = 86400
WINDOWS = (("week", 7), ("month", 30), ("year", 365))
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_DAYS = 14
SIGNUP_PER_HOUR, REQUEST_PER_HOUR, ACTIVATE_PER_HOUR = 5, 5, 10
OPTIONS_PER_HOUR = 120
MAX_BODY = 8192
SYNC_MAIL = False              # tests set True: notices are sent before the answer instead of in a short background thread
EMAIL = re.compile(r"[^@\s]{1,64}@[^@\s]{1,200}")
PERIODS = ("month", "year", "once")
KINDS = ("charge", "fee", "payment")
EVENT_KINDS = ("signup", "request", "notify", "activate", "locked", "unlocked", "payment", "set", "setup", "removal", "wish", "declined", "denied")
ASK_KINDS = ("signup", "request", "locked", "removal", "wish", "declined", "denied")   # what a customer did or what happened to them: the Activity list on Master's first page
ASKED_ACTIONS = ("lic.wish", "lic.declined", "lic.request", "lic.renew_request", "lic.signup", "key.request", "product.request")   # audit lines that the same list shows in plain words
WISH_PER_HOUR, WISH_MAX = 10, 120
FEATURE_LABELS = {"analysis": "New analysis", "upload": "Upload chats and screenshots", "live": "Live (Radar, live sources)", "stage": "Stage chart and Profiles", "escalation": "Escalation (FEM)",
                  "toxic": "Toxic (TEM)", "deescalation": "De-escalation (DEM)", "patternmap": "Pattern Map", "results": "Results and Insights", "predictive": "Forecast",
                  "tension": "Tension layer", "decipher": "Deciphier", "chat": "Felixa Chat", "teach": "Sharing chats for training",
                  "health": "Community Health", "tracks": "Track graphs", "highrisk": "High Risk", "pdf": "Report", "vibe": "Vibe Check", "sentiment": "Sentiment", "heated": "Heated language", "empathy": "Empathy", "badges": "Badges & Alerts"}
# The options a person can ask for on a request form, per product (docs/REQUEST_OPTIONS_API.md). `teach` is never here: it is the owner's own switch, not something a customer picks.
# kind "product" is a row that is not a switch: on the Hermit form Felixa Phantom is a product with its own request page and licence.
CATALOGS = {
    "hermit": (("analysis", "New analysis", "Read a chat and see how it moves. Part of every plan.", "function"),
               ("upload", "Upload chats and screenshots", "Bring your own chats into Hermit.", "function"),
               ("live", "Live (Radar, live sources)", "Watch a conversation while it happens.", "function"),
               ("stage", "Stage chart and Profiles", "See each person's stage over time.", "function"),
               ("escalation", "Escalation (FEM)", "Follow how a conversation heats up.", "function"),
               ("toxic", "Toxic (TEM)", "Mark toxic moments and High Risk messages.", "function"),
               ("deescalation", "De-escalation (DEM)", "See what calms a conversation down.", "function"),
               ("patternmap", "Pattern Map", "A map of the patterns across chats.", "function"),
               ("results", "Results and Insights", "Summaries of what a chat showed.", "function"),
               ("predictive", "Forecast", "A forecast of the next stretch of a chat.", "function"),
               ("tension", "Tension layer", "A view of where tension builds.", "function"),
               ("decipher", "Deciphier", "Plain-language reading of what a message means.", "function"),
               ("chat", "Felixa Chat", "Talk through a chat with Felixa.", "function"),
               ("health", "Community Health", "The community overview and trends: Vibe Check, Sentiment, Badges & Alerts, Heated language and Empathy.", "function"),
               ("phantom", "Felixa Phantom", "Reads a group chat and follows how it moves: who gets targeted, where the tone turns and what tends to come next, so a team can step in early.", "product")),
    "phantom": (("analysis", "New analysis", "Read a chat and see how it moves. Part of every plan.", "function"),
                ("upload", "Upload chats", "Bring your own chat files into Phantom.", "function"),
                ("vibe", "Vibe Check", "A snapshot of the overall mood of your community\u2019s conversations.", "function"),
                ("sentiment", "Sentiment", "A breakdown of messages by positive, neutral and negative tone.", "function"),
                ("heated", "Heated language", "Exchanges flagged for increasingly intense or hostile language.", "function"),
                ("empathy", "Empathy", "Examples of replies that acknowledge someone\u2019s feelings or offer support.", "function"),
                ("badges", "Badges & Alerts", "Badges highlighting positive interactions and alerts for exchanges that may need attention.", "function"),
                ("highrisk", "High Risk", "Messages flagged for possible serious concerns, such as threats or discriminatory language, for you to review.", "function"),
                ("pdf", "Report", "A community report summarizing key findings from the conversations reviewed.", "function")),
}
CATALOG = CATALOGS["hermit"]                                    # kept for the Hermit callers and tests
CATALOG_KEYS = tuple(k for k, _, _, _ in CATALOG)
PERIOD_WORDS = {"month": "per month", "year": "per year", "once": "one time", "days60": "every 60 days", "days90": "every 90 days", "months6": "every 6 months"}
LIC_PERIODS = PERIODS + ("days60", "days90", "months6")        # the periods one organisation can be billed in; the public price list keeps month, year and once
# What the owner can choose when approving: how long the access runs from now and the billing period it is priced in. "trial" runs the trial days; "once" is a single analysis, valid for 30 days.
PLANS = {"trial": (None, None), "days30": (30, "month"), "days60": (60, "days60"), "days90": (90, "days90"), "months6": (182, "months6"), "year": (365, "year"), "once": (30, "once")}
MAX_PRICE = 10**8
SETUP_FIELDS = ("plan", "engine", "openai_login", "features", "limits", "trial_days", "price_cents", "price_period", "currency", "pay_note")

DDL = """
CREATE TABLE IF NOT EXISTS licenses(org_id TEXT PRIMARY KEY REFERENCES orgs(id) ON DELETE CASCADE, created INTEGER NOT NULL, trial_ends INTEGER, paid_until INTEGER,
    suspended INTEGER NOT NULL DEFAULT 0, limit_week INTEGER, limit_month INTEGER, limit_year INTEGER, price_cents INTEGER NOT NULL DEFAULT 0, price_period TEXT,
    currency TEXT NOT NULL DEFAULT 'USD', next_charge INTEGER, pay_note TEXT NOT NULL DEFAULT '', contact_email TEXT NOT NULL DEFAULT '', contact_name TEXT NOT NULL DEFAULT '',
    last_state TEXT, features TEXT, engine TEXT NOT NULL DEFAULT 'claude_login', setup TEXT NOT NULL DEFAULT 'ready', product TEXT NOT NULL DEFAULT 'hermit',
    removal_requested INTEGER, removal_note TEXT NOT NULL DEFAULT '', removed INTEGER);
CREATE TABLE IF NOT EXISTS lic_installs(token_hash TEXT PRIMARY KEY, org_id TEXT NOT NULL REFERENCES orgs(id) ON DELETE CASCADE, label TEXT NOT NULL DEFAULT '',
    created INTEGER NOT NULL, revoked_at INTEGER, last_seen INTEGER, member TEXT);
CREATE TABLE IF NOT EXISTS lic_workplaces(org_id TEXT NOT NULL REFERENCES orgs(id) ON DELETE CASCADE, wid TEXT NOT NULL, data TEXT NOT NULL, source TEXT NOT NULL, updated INTEGER NOT NULL, PRIMARY KEY(org_id, wid));
CREATE TABLE IF NOT EXISTS lic_use(id INTEGER PRIMARY KEY, org_id TEXT NOT NULL, ts INTEGER NOT NULL, n INTEGER NOT NULL, ref TEXT, UNIQUE(org_id, ref));
CREATE INDEX IF NOT EXISTS ix_lic_use ON lic_use(org_id, ts);
CREATE TABLE IF NOT EXISTS lic_tokens(org_id TEXT NOT NULL, ref TEXT NOT NULL, ts INTEGER NOT NULL, UNIQUE(org_id, ref));
CREATE TABLE IF NOT EXISTS lic_ledger(id INTEGER PRIMARY KEY, org_id TEXT NOT NULL, ts INTEGER NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('charge','fee','payment')),
    amount_cents INTEGER NOT NULL CHECK(amount_cents > 0), label TEXT NOT NULL, actor TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS lic_ledger_no_update BEFORE UPDATE ON lic_ledger BEGIN SELECT RAISE(ABORT, 'the ledger is append only'); END;
CREATE TRIGGER IF NOT EXISTS lic_ledger_no_delete BEFORE DELETE ON lic_ledger BEGIN SELECT RAISE(ABORT, 'the ledger is append only'); END;
CREATE TABLE IF NOT EXISTS dec_installs(token_hash TEXT PRIMARY KEY, org_id TEXT, owner INTEGER NOT NULL DEFAULT 0, created INTEGER NOT NULL, last_seen INTEGER, revoked_at INTEGER);
CREATE TABLE IF NOT EXISTS lic_codes(code_hash TEXT PRIMARY KEY, org_id TEXT NOT NULL REFERENCES orgs(id) ON DELETE CASCADE, created INTEGER NOT NULL, expires INTEGER NOT NULL,
    max_uses INTEGER NOT NULL, uses INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS lic_requests(id TEXT PRIMARY KEY, ts INTEGER NOT NULL, name TEXT NOT NULL, email TEXT NOT NULL, org_name TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
    secret_hash TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','denied')), decided_ts INTEGER, org_id TEXT, code TEXT, product TEXT NOT NULL DEFAULT 'hermit',
    options TEXT NOT NULL DEFAULT '[]');
CREATE TABLE IF NOT EXISTS lic_events(id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, kind TEXT NOT NULL, org_id TEXT, text TEXT NOT NULL, read INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS vip_events(id TEXT PRIMARY KEY, ts INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS vip_subs(sub TEXT PRIMARY KEY, org_id TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS lic_newsletter(email TEXT PRIMARY KEY, ts INTEGER NOT NULL, topic TEXT NOT NULL DEFAULT '', token TEXT NOT NULL, unsub_ts INTEGER, confirmed_ts INTEGER);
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
                    have = {r["name"] for r in c.execute("PRAGMA table_info(licenses)").fetchall()}
                    if "vip_until" not in have:
                        c.execute("ALTER TABLE licenses ADD COLUMN vip_until INTEGER")                              # Felixa VIP, paid up to this moment (vip.py); NULL: never
                    if "engine" not in have:
                        c.execute("ALTER TABLE licenses ADD COLUMN engine TEXT NOT NULL DEFAULT 'claude_login'")      # a database made before the setup gate: every old organisation keeps the Claude login reader
                    if "setup" not in have:
                        c.execute("ALTER TABLE licenses ADD COLUMN setup TEXT NOT NULL DEFAULT 'ready'")             # and counts as set up
                    if "engine_models" not in have:
                        c.execute("ALTER TABLE licenses ADD COLUMN engine_models TEXT")                             # the extra engines (models of the price list) the owner assigned; NULL: none
                    if "product" not in have:
                        c.execute("ALTER TABLE licenses ADD COLUMN product TEXT NOT NULL DEFAULT 'hermit'")          # every old organisation is a Hermit one
                    if "product" not in {r["name"] for r in c.execute("PRAGMA table_info(lic_events)").fetchall()}:
                        c.execute("ALTER TABLE lic_events ADD COLUMN product TEXT")                                # which app an event is about, for the Activity list of one app
                    for col, ddl in (("removal_requested", "INTEGER"), ("removal_note", "TEXT NOT NULL DEFAULT ''"), ("removed", "INTEGER")):
                        if col not in have:
                            c.execute(f"ALTER TABLE licenses ADD COLUMN {col} {ddl}")                                 # a database made before the removal request: nothing asked, nothing removed
                    if "product" not in {r["name"] for r in c.execute("PRAGMA table_info(lic_requests)").fetchall()}:
                        c.execute("ALTER TABLE lic_requests ADD COLUMN product TEXT NOT NULL DEFAULT 'hermit'")
                    if "profile" not in {r["name"] for r in c.execute("PRAGMA table_info(lic_requests)").fetchall()}:
                        c.execute("ALTER TABLE lic_requests ADD COLUMN profile TEXT NOT NULL DEFAULT '{}'")
                    if "options" not in {r["name"] for r in c.execute("PRAGMA table_info(lic_requests)").fetchall()}:
                        c.execute("ALTER TABLE lic_requests ADD COLUMN options TEXT NOT NULL DEFAULT '[]'")           # a database made before the request options: no options asked for
                    if "renew_org" not in {r["name"] for r in c.execute("PRAGMA table_info(lic_requests)").fetchall()}:
                        c.execute("ALTER TABLE lic_requests ADD COLUMN renew_org TEXT")                              # a request made with one tap in a reminder mail: the organisation it renews
                    if "member" not in {r["name"] for r in c.execute("PRAGMA table_info(lic_installs)").fetchall()}:
                        c.execute("ALTER TABLE lic_installs ADD COLUMN member TEXT")                                 # a database made before people signed in: those devices belong to nobody in particular
                    if "confirmed_ts" not in {r["name"] for r in c.execute("PRAGMA table_info(lic_newsletter)").fetchall()}:
                        c.execute("ALTER TABLE lic_newsletter ADD COLUMN confirmed_ts INTEGER")                      # a list made before the confirm link: everyone on it is already confirmed
                        c.execute("UPDATE lic_newsletter SET confirmed_ts=ts")
                    if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='lic_workplace'").fetchone():          # the first version kept one workplace per organisation: it becomes the entry 'main'
                        c.execute("INSERT OR IGNORE INTO lic_workplaces(org_id, wid, data, source, updated) SELECT org_id, 'main', data, source, updated FROM lic_workplace")
                        c.execute("DROP TABLE lic_workplace")
                    if not c.execute("SELECT 1 FROM lic_settings WHERE key='cad_start'").fetchone():               # every account starts in CAD: one that has no price yet is set to it once
                        c.execute("UPDATE licenses SET currency='CAD' WHERE currency='USD' AND COALESCE(price_cents,0)=0")
                        c.execute("INSERT OR IGNORE INTO lic_settings(key, value) VALUES('cad_start', '1')")
                    c.commit(); _READY.add(config.DB_PATH)
        if immediate:
            c.commit()                       # store.conn() leaves a small transaction open; end it, then take the write lock
            c.execute("BEGIN IMMEDIATE")
        yield c


def _now() -> int:
    return int(time.time())


# ---- settings, defaults, notices
class _Quiet:
    """Stands in for a request while the system decides one: keeps the answer instead of sending it."""
    out = None
    def _json(self, status, d): self.out = (status, d)
    def _err(self, status, msg): self.out = (status, {"error": msg})


def auto_trials(c=None) -> bool:
    """An access request becomes a trial at once, and its code goes to the person's address. Off: the owner decides each request."""
    def read(cc):
        r = cc.execute("SELECT value FROM lic_settings WHERE key='auto_trials'").fetchone()
        return config.AUTO_TRIALS if r is None else r["value"] == "1"
    if c is not None:
        return read(c)
    with _db() as cc:
        return read(cc)


def self_signup(c=None) -> bool:
    def read(cc):
        r = cc.execute("SELECT value FROM lic_settings WHERE key='self_signup'").fetchone()
        return config.SELF_SIGNUP if r is None else r["value"] == "1"
    if c is not None:
        return read(c)
    with _db() as cc:
        return read(cc)


def product_of(x) -> str:
    """The product of a licence row (or a plain word). Anything unknown counts as hermit."""
    try:
        v = x if isinstance(x, str) else x["product"]
    except (KeyError, IndexError, TypeError):
        v = "hermit"
    return v if v in config.PRODUCTS else "hermit"


def fkeys(product: str) -> tuple:
    return config.PRODUCTS[product_of(product)]["features"]


def ekeys(product: str) -> tuple:
    return config.PRODUCTS[product_of(product)]["engines"]


def engine_norm(product, value):
    """The reader(s) of an organisation as one text, or None when a word is unknown. Hermit has one reader. Felixa Phantom can have several (Claude login, OpenAI login, Ollama, Claude key), kept as a comma list in the order given."""
    keys = ekeys(product)
    if not isinstance(value, str):
        return None
    parts = [x.strip() for x in value.split(",") if x.strip()] if product_of(product) == "phantom" else [value]
    parts = list(dict.fromkeys(parts))
    if not parts or any(x not in keys for x in parts):
        return None
    return ",".join(parts)


def pname(product) -> str:
    return config.PRODUCTS[product_of(product)]["name"]


def pshort(product) -> str:
    """Hermit or Phantom: the word the notices to the master use in their subject."""
    return pname(product).replace("Felixa ", "")


def _skey(base: str, product: str) -> str:
    return base if product_of(product) == "hermit" else f"{base}:{product_of(product)}"


def default_features(c=None, product: str = "hermit") -> dict:
    """The options a new organisation starts with: the master default saved in the dashboard, else HERMIT_DEFAULT_FEATURES (all on when unset)."""
    def read(cc):
        r = cc.execute("SELECT value FROM lic_settings WHERE key=?", (_skey("default_features", product),)).fetchone()
        if r is None:
            return dict(config.DEFAULT_FEATURES) if product_of(product) == "hermit" else {k: True for k in fkeys(product)}
        try:
            d = json.loads(r["value"])
        except ValueError:
            d = {}
        return {k: bool(d.get(k, True)) for k in fkeys(product)}
    if c is not None:
        return read(c)
    with _db() as cc:
        return read(cc)


def default_engine(c=None, product: str = "hermit") -> str:
    """The reader a new organisation starts with: the master default saved in the dashboard, else HERMIT_DEFAULT_ENGINE (claude_login when unset)."""
    def read(cc):
        r = cc.execute("SELECT value FROM lic_settings WHERE key=?", (_skey("default_engine", product),)).fetchone()
        return r["value"] if r is not None and r["value"] in ekeys(product) else (config.DEFAULT_ENGINE if product_of(product) == "hermit" else config.PRODUCTS[product_of(product)]["engine"])
    if c is not None:
        return read(c)
    with _db() as cc:
        return read(cc)


# ---- the options catalogue and the price list (docs/REQUEST_OPTIONS_API.md). The owner sets the prices; a fresh master has none and every option reads "Included".
def catalog(c, product: str = "hermit") -> dict:
    """{"currency", "items": [{key,label,description,kind,offered,price_cents,period}, ...]} for every catalogue item of one product. price_cents is None (and period None) when the option is included."""
    product = product_of(product)
    r = c.execute("SELECT value FROM lic_settings WHERE key=?", (_skey("options_catalog", product),)).fetchone()
    try:
        d = json.loads(r["value"]) if r else {}
    except ValueError:
        d = {}
    d = d if isinstance(d, dict) else {}
    raw = d.get("items") if isinstance(d.get("items"), dict) else {}
    cur = store.price_currency(c)                                 # one currency for every price
    items = []
    for key, label, desc, kind in CATALOGS[product]:
        it = raw.get(key) if isinstance(raw.get(key), dict) else {}
        price, period = it.get("price_cents"), it.get("period")
        if key == "analysis" or isinstance(price, bool) or not isinstance(price, int) or price <= 0 or period not in PERIODS:
            price, period = None, None
        items.append({"key": key, "label": label, "description": desc, "kind": kind, "offered": key == "analysis" or it.get("offered", True) is not False, "price_cents": price, "period": period})
    return {"currency": cur, "items": items}


def _save_catalog(c, me: str, b: dict) -> dict:
    """The body of POST /api/license/admin/options. Items left out keep their value; price_cents null clears a price. Nothing is saved when anything is wrong. `product` picks the price list (hermit when left out)."""
    if not isinstance(b, dict) or any(k not in ("currency", "items", "product") for k in b):
        raise ValueError("Give currency and items")
    product = b.get("product", "hermit")
    if product not in config.PRODUCTS:
        raise ValueError("Unknown product")
    state = catalog(c, product)
    cur = state["currency"]
    if "currency" in b:
        cur = b["currency"].upper() if isinstance(b["currency"], str) else b["currency"]
        if cur not in store.CURRENCIES:
            raise ValueError("currency must be USD, CAD or EUR")
    items = b.get("items", {})
    if not isinstance(items, dict):
        raise ValueError("items must be an object")
    have = {it["key"]: {"offered": it["offered"], "price_cents": it["price_cents"], "period": it["period"]} for it in state["items"]}
    for key, v in items.items():
        if key not in have:
            raise ValueError("unknown option: " + str(key)[:30])
        if not isinstance(v, dict) or any(k not in ("offered", "price_cents", "period") for k in v):
            raise ValueError(f"{key}: give offered, price_cents and period")
        it = have[key]
        if "offered" in v:
            if not isinstance(v["offered"], bool):
                raise ValueError(f"{key}: offered must be true or false")
            it["offered"] = v["offered"]
        if "price_cents" in v:
            pc = v["price_cents"]
            if pc is not None and (isinstance(pc, bool) or not isinstance(pc, int) or not 0 <= pc <= MAX_PRICE):
                raise ValueError(f"{key}: price_cents must be a whole number from 0 up, or null")
            it["price_cents"] = pc or None
        if "period" in v:
            if v["period"] is not None and v["period"] not in PERIODS:
                raise ValueError(f"{key}: period must be month, year or once")
            it["period"] = v["period"]
        if it["price_cents"] is None:
            it["period"] = None
        elif it["period"] not in PERIODS:
            raise ValueError(f"{key}: give a period (month, year or once) with a price")
        if key == "analysis" and (it["price_cents"] is not None or not it["offered"]):
            raise ValueError("New analysis is part of every plan: it has no price and is always offered")
    store.set_price_currency(cur, c)                                  # the currency is one for the whole organization; saved with the list, after the list was checked
    c.execute("INSERT INTO lic_settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (_skey("options_catalog", product), json.dumps({"currency": cur, "items": have})))
    priced = sorted(k for k, it in have.items() if it["price_cents"])
    store_audit(c, me, "lic.options", None, f"{product}; {cur}; priced: {', '.join(priced) or 'none'}; hidden: {', '.join(sorted(k for k, it in have.items() if not it['offered'])) or 'none'}")
    return {"product": product, **catalog(c, product)}


def _money(cents: int, cur: str) -> str:
    return f"${cents / 100:.2f}" if cur == "USD" else f"{cents / 100:.2f} {cur}"      # USD reads $15.00; another currency reads 15.00 EUR


def _price_hint(c, keys, product: str = "hermit") -> dict:
    """The price-list total of the options a request asked for: only the priced ones count. cents is None when none of them has a price."""
    cat = catalog(c, product)
    priced = [it for it in cat["items"] if it["key"] in keys and it["price_cents"]]
    periods = sorted({it["period"] for it in priced})
    out = {"price_hint_cents": sum(it["price_cents"] for it in priced) if priced else None, "price_hint_currency": cat["currency"] if priced else None,
           "price_hint_period": periods[0] if len(periods) == 1 else None}
    if len(periods) > 1:
        out["price_hint_note"] = "mixed periods"
    return out


def _asked_for(c, keys, product: str = "hermit") -> str:
    """The options a request chose, as the owner reads them: labels, with the price-list total when something has a price."""
    labels = {k: lab for k, lab, _, _ in CATALOGS[product_of(product)]}
    txt = ", ".join(labels[k] for k in keys if k in labels)
    h = _price_hint(c, keys, product)
    if txt and h["price_hint_cents"] is not None:
        txt += f" (price list total {_money(h['price_hint_cents'], h['price_hint_currency'])}" + (f" {PERIOD_WORDS[h['price_hint_period']]}" if h["price_hint_period"] else ", mixed periods") + ")"
    return txt


def _request_options(v, cat: dict) -> list | None:
    """The `options` of a request: a list of offered catalogue keys. None when it is wrong. `analysis` is part of every plan and is dropped."""
    if v is None:
        return []
    if not isinstance(v, list) or len(v) > 20 or any(not isinstance(k, str) for k in v) or len(set(v)) != len(v):
        return None
    offered = {it["key"] for it in cat["items"] if it["offered"]}
    if any(k not in offered for k in v):
        return None
    return [k for k in v if k != "analysis"]


WIZARD_FEATURES = ("live", "upload", "analysis", "heated", "sentiment")      # what a personal account (Wizard) can open: listening, reading an uploaded or pasted chat, and its two extra cards
WIZARD_FUNCTIONS = (("analysis", "New analysis", "Read a chat and see how it moves. Part of every plan."), ("upload", "Upload and paste chats", "Bring a chat file, a zip, a pasted text or a pasted picture into Wizard."),
                    ("live", "Live listening and Record", "Listen to a conversation while it happens and read it every 3 seconds."), ("heated", "Heated language", "The moments where the wording gets heated: who, when and how heated."),
                    ("sentiment", "Sentiment", "A breakdown of messages by positive, neutral and negative tone, for the chat and for each person."))
WIZARD_KEYS = tuple(k for k, _, _ in WIZARD_FUNCTIONS)


def wizard_switches(c, org_id: str) -> dict:
    """The functions of a personal account that Master keeps on or switches off: every one is on until the owner switches it off."""
    r = c.execute("SELECT value FROM lic_settings WHERE key=?", (f"wizard:{org_id}",)).fetchone()
    try: d = json.loads(r["value"]) if r else {}
    except ValueError: d = {}
    return {k: bool(d.get(k, True)) for k in WIZARD_KEYS}
def phantom_switches(c, org_id: str) -> dict:
    """The functions of Felixa Phantom for an account that has it as an add-on: every one is on until the owner switches it off."""
    r = c.execute("SELECT value FROM lic_settings WHERE key=?", (f"phantomfn:{org_id}",)).fetchone()
    try: d = json.loads(r["value"]) if r else {}
    except ValueError: d = {}
    return {k: bool(d.get(k, True)) for k in fkeys("phantom")}
PROFILE_SIZES = ("0–5", "6–20", "21–100", "101+")


def _profile(b) -> dict:
    """The optional `profile` of a trial or access request: goals, group size, admins, devices and the features asked for. Anything wrong or too long is dropped; the rest is kept as short text."""
    p = b.get("profile") if isinstance(b, dict) else None
    if not isinstance(p, dict):
        return {}
    def words(v, n, m):
        return [" ".join(x.split())[:m] for x in v[:n] if isinstance(x, str) and x.strip()] if isinstance(v, list) else []
    def num(v):
        return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 10_000_000 else None
    out = {"goals": words(p.get("goals"), 8, 40), "features": words(p.get("features"), 12, 40)}
    detail = p.get("detail")
    if isinstance(detail, str) and detail.strip():
        out["detail"] = " ".join(detail.split())[:300]
    if p.get("size") in PROFILE_SIZES:
        out["size"] = p["size"]
    for k in ("estimate", "admins", "devices"):
        if num(p.get(k)) is not None:
            out[k] = num(p[k])
    ok, dob = _personal(b)
    if ok:
        out["plan"] = "personal"
        out["dob"] = dob
        out["features"] = ["Wizard"]
        if b.get("disclaimer") is True:
            out["disclaimer_at"] = time.strftime("%Y-%m-%d", time.gmtime())
        ok_c, got = _consents(b)
        if ok_c:
            today = time.strftime("%Y-%m-%d", time.gmtime())
            out["terms_at"] = today; out["ai_at"] = today
            out["training"] = "yes " + today if got["training"] else "no " + today
    return {k: v for k, v in out.items() if v not in ([], None, "")}


def _consents(b):
    """What a personal sign-up agreed to: (True when the terms and the reading of chats by an AI are both agreed, {"terms": bool, "ai": bool, "training": bool})."""
    c = b.get("consents") if isinstance(b, dict) else None
    c = c if isinstance(c, dict) else {}
    got = {k: c.get(k) is True for k in ("terms", "ai", "training")}
    return got["terms"] and got["ai"], got


CONSENT_MESSAGE = "Please agree to the terms and privacy policy, and to Wizard reading your chats with an AI"


def consent_state(c, org_id: str) -> dict:
    """What this account agreed to: done when the terms and the reading of chats by an AI are both agreed; training is yes, no or not asked."""
    p = _stored_profile(c, org_id)
    tr = str(p.get("training") or "")
    return {"done": bool(p.get("terms_at") and p.get("ai_at")), "training": tr[:3].strip() if tr else "", "at": p.get("terms_at", "")}


def record_consents(c, org_id: str, b: dict) -> dict | None:
    """Saves the answers of an account that was set up before the consents existed (or changes the training answer). None when the terms and the AI reading are not both agreed."""
    ok, got = _consents({"consents": b})
    if not ok: return None
    today = time.strftime("%Y-%m-%d", time.gmtime())
    p = dict(_stored_profile(c, org_id))
    p.setdefault("terms_at", today); p.setdefault("ai_at", today); p["training"] = ("yes " if got["training"] else "no ") + today
    c.execute("INSERT INTO lic_settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (f"profile:{org_id}", json.dumps(p)))
    return consent_state(c, org_id)


def _personal(b):
    """A personal-use request: (None, None) for an organisation, (True, 'YYYY-MM-DD') for an adult, (False, None) when the date of birth is missing, wrong or under 18."""
    if not isinstance(b, dict) or b.get("plan") != "personal":
        return None, None
    d = b.get("dob")
    if not isinstance(d, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        return False, None
    try:
        y, m, day = int(d[:4]), int(d[5:7]), int(d[8:])
        t = time.gmtime()
        if not (1900 <= y <= t.tm_year) or not (1 <= m <= 12) or not (1 <= day <= 31):
            return False, None
        time.strptime(d, "%Y-%m-%d")
        age = t.tm_year - y - ((t.tm_mon, t.tm_mday) < (m, day))
    except ValueError:
        return False, None
    return (age >= 18), d


PERSONAL_PRICE = {"trial_days": 14, "price_cents": 699, "price_period": "month", "currency": "CAD"}


def _with_personal(req, sp, c=None):
    """A personal request (Wizard) is approved at CA$6.99 a month after 14 free days, unless the setup already says otherwise."""
    if not isinstance(sp, dict) or not req:
        return sp
    try:
        prof = json.loads(req["profile"] or "{}")
    except (ValueError, TypeError):
        prof = {}
    if not isinstance(prof, dict) or prof.get("plan") != "personal":
        return sp
    try:
        cents = int(store.get_settings(c)["wizard_cents"])
    except Exception:
        cents = PERSONAL_PRICE["price_cents"]
    return {**PERSONAL_PRICE, "price_cents": cents, "currency": store.price_currency(c), **sp}


def _profile_rows(p: dict) -> list:
    rows = []
    if p.get("plan") == "personal":
        rows.append(("Plan", "Personal use (Wizard), 14 days free then CA$6.99 a month"))
        rows.append(("Date of birth", p.get("dob", "")))
        if p.get("disclaimer_at"):
            rows.append(("Agreed: Wizard cannot recognise an emergency", p["disclaimer_at"]))
        if p.get("terms_at"):
            rows.append(("Agreed: terms and privacy policy", p["terms_at"]))
        if p.get("ai_at"):
            rows.append(("Agreed: chats are read by an AI", p["ai_at"]))
        if p.get("training"):
            rows.append(("Sharing chats for training", p["training"]))
    if p.get("goals"):
        rows.append(("Goals", ", ".join(p["goals"])))
    if p.get("detail"):
        rows.append(("About the goal", p["detail"]))
    if p.get("size"):
        rows.append(("Group size", p["size"] + (f" (about {p['estimate']})" if p.get("estimate") else "")))
    if p.get("admins") is not None or p.get("devices") is not None:
        rows.append(("Admins and devices", f"{p.get('admins', '?')} admins, {p.get('devices', '?')} devices"))
    if p.get("features"):
        rows.append(("Features asked for", ", ".join(p["features"])))
    return rows


def mailer_app_link(product: str) -> str:
    """Where the button of a mail about an app leads."""
    if mail_html.app_of(product) == "phantom":
        return config.PHANTOM_APP_LINK or config.PHANTOM_URL or "https://www.felixahealth.com/phantom/app/"
    return config.APP_LINK or "https://www.felixahealth.com/hermit/app/"


def features_of(lic) -> dict:
    """All keys, true or false, for one licence row. A row from before the options existed (NULL) has every option on except the off-by-default ones (Phantom); a key missing from the stored object counts as on, or as off for those."""
    raw = lic["features"]
    try:
        d = json.loads(raw) if raw else {}
    except ValueError:
        d = {}
    return {k: bool(d.get(k, True)) for k in fkeys(product_of(lic))}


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


def _event(c, kind: str, org_id, text: str, notify: str | None = None, product: str | None = None) -> None:
    """A row in the dashboard list of events; with notify, also a mail to the master (outbox mode when no SMTP)."""
    c.execute("INSERT INTO lic_events(ts, kind, org_id, text, product) VALUES(?,?,?,?,?)", (_now(), kind, org_id, text[:300], product))
    if notify:
        _notify(notify, text + "\n\n" + time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "license_" + kind)


def ensure_license(org_id: str, c=None, trial_days: int | None = None, contact_email: str = "", contact_name: str = "", hold: bool = False, product: str = "hermit") -> None:
    """Gives the organisation a default licence (a new trial with the default caps) when it has none. Safe to call again. Called for every new organisation (store.add_org).
    hold: the organisation waits for the master's setup (no trial dates, setup 'pending'; docs/SETUP_GATE_API.md)."""
    def go(cc):
        if cc.execute("SELECT 1 FROM licenses WHERE org_id=?", (org_id,)).fetchone() or not cc.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone():
            return
        w, m, y = config.DEFAULT_LIMITS
        now = _now()
        cc.execute("INSERT INTO licenses(org_id, created, trial_ends, limit_week, limit_month, limit_year, contact_email, contact_name, features, engine, setup, product, currency) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (org_id, now, None if hold else now + (trial_days or config.TRIAL_DAYS) * DAY, w, m, y, contact_email, contact_name, json.dumps(default_features(cc, product)), default_engine(cc, product), "pending" if hold else "ready", product_of(product), store.price_currency(cc)))
    if c is not None:
        return go(c)
    with _db() as cc:
        go(cc)


# ---- state
def compute(lic, now: int | None = None) -> tuple[str, str | None]:
    """(state, reason). trial / active / locked. Paid time wins over the trial. Boundaries are inclusive: the last second of a trial or paid period still counts."""
    now = _now() if now is None else now
    if lic["removed"]:
        return "locked", "removed"                                # removed by the owner: locked for good, whatever the dates say (docs/OWNER_ENGINE_AND_DANGER_API.md)
    if lic["setup"] == "pending":
        return "setup", "awaiting_setup"                          # the master has not chosen the reader, functions and fees yet: no trial, no code
    if lic["suspended"]:
        return "locked", "suspended"
    if lic["paid_until"] is not None and now <= lic["paid_until"]:
        return "active", None
    if (lic["vip_until"] or 0) >= now and not (lic["trial_ends"] is not None and now <= lic["trial_ends"]):
        return "active", None                                    # Felixa VIP outlives the trial it was added to (vip.settle then narrows the plan)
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
    if state == "setup":
        return "The Felixa team is setting up this account."
    if state == "trial":
        n = _days_left(lic["trial_ends"], now)
        return f"Trial: {n} day{'s' if n != 1 else ''} left."
    if state == "active":
        n = _days_left(lic["paid_until"], now)
        return f"Paid. {n} day{'s' if n != 1 else ''} left in this period."
    return {"removed": "This organisation was removed.", "suspended": "This account is paused by the Felixa team.", "trial_ended": "Your trial has ended.",
            "payment_overdue": "Your paid period has ended."}.get(reason, "This licence is locked.")


def status_of(c, org_id: str, now: int | None = None) -> dict:
    """The status fields of route 4 for one organisation. Also notes a change of state (locked / unlocked) once, as an event and a notice."""
    now = _now() if now is None else now
    ensure_license(org_id, c)
    vip.settle(c, org_id, now)
    lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone()
    org = c.execute("SELECT name, test_readers FROM orgs WHERE id=?", (org_id,)).fetchone()
    state, reason = compute(lic, now)
    _observe(c, lic, org_id, org["name"] if org else org_id, state, reason, now)
    used, limits = _used(c, org_id, now), _limits_of(lic)
    out = {"org_id": org_id, "org_name": org["name"] if org else org_id, "state": state, "reason": reason, "trial_ends": lic["trial_ends"], "paid_until": lic["paid_until"],
           "limits": limits, "used": used, "remaining": {k: (None if limits[k] is None else max(0, limits[k] - used[k])) for k, _ in WINDOWS},
           "features": features_of(lic), "engine": lic["engine"], "testing": bool(org and org["test_readers"]), "product": product_of(lic), "removal_requested": lic["removal_requested"], "message": _message(state, reason, lic, now), "pay_note": lic["pay_note"], "server_time": now, "check_again_s": config.STATUS_TTL}
    if _phantom_on(c, org_id):                                  # the functions of Phantom that stay on for an account that has it
        out["phantom_features"] = phantom_switches(c, org_id)
    v = app_version()
    if v:
        out["app_version"] = v
    return out


def _observe(c, lic, org_id: str, org_name: str, state: str, reason, now: int | None = None) -> None:
    prev = lic["last_state"]
    if prev == state:
        return
    c.execute("UPDATE licenses SET last_state=? WHERE org_id=?", (state, org_id))
    if state == "setup":
        return                                                  # waiting for setup: nothing changed yet
    if prev is None:                                            # the first time we look: nothing changed yet, except a trial or period that ran out unseen
        end = lic["paid_until"] if reason == "payment_overdue" else lic["trial_ends"] if reason == "trial_ended" else None
        if not end or (_now() if now is None else now) - end > REMIND_AFTER_DAYS * DAY:
            return
    if state == "locked":
        _event(c, "locked", org_id, f"{org_name} is locked ({reason}).", product=product_of(lic))
        app = mail_html.app_of(product_of(lic))
        short = mail_html.APPS[app][0].split()[-1]
        _notify_form("locked", f"{short} licence locked: {org_name}", app, "Licence locked",
                     f"{org_name} can no longer use {mail_html.APPS[app][0]}. Open it in Master to extend the trial, record a payment or lift the suspension.",
                     [("Organisation", org_name), ("Reason", str(reason or "")), ("Organisation ID", org_id)], "Open in Master", f"{config.PUBLIC_URL}/licences.html?org={org_id}", "Locked at")
    elif prev == "locked":
        _event(c, "unlocked", org_id, f"{org_name} is unlocked ({state}).", None)
    _sync_org_status(c, org_id, state)


def _sync_org_status(c, org_id: str, state: str) -> None:
    new = {"trial": "Trial", "active": "Active", "locked": "Paused"}.get(state)
    if new:                                                     # waiting for setup ('setup') keeps the status the organisation was made with
        c.execute("UPDATE orgs SET status=? WHERE id=?", (new, org_id))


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
    """(install row) for a valid, not revoked Bearer token, or None. Constant-time compare of the hash.
    A device a person signed in on (lic_members.py) stops with that person: once they are no longer a member of the organisation, whichever page removed them, the token is not valid."""
    a = h.headers.get("Authorization") or ""
    if not a.startswith("Bearer ") or not 20 <= len(a) <= 200:
        return None
    th = _thash(a[7:].strip())
    r = c.execute("SELECT * FROM lic_installs WHERE token_hash=? AND revoked_at IS NULL", (th,)).fetchone()
    if not (r and hmac.compare_digest(r["token_hash"], th)):
        return None
    if r["member"] and not c.execute("SELECT 1 FROM memberships WHERE org_id=? AND email=?", (r["org_id"], r["member"])).fetchone():
        acct = c.execute("SELECT is_owner FROM users WHERE email=?", (r["member"],)).fetchone()         # the same connection: another one would find the database locked
        if not (acct and acct["is_owner"] and (r["label"] or "").startswith("owner ")):          # the owner of this Master signs in to the owner's own organisation without being a member of it
            return None
    return r


TOKENS_MAX = 50_000_000            # more than one analysis can use: anything above is a fault, not a bill


def usage(h) -> None:
    """What a paid read used, reported by the product that made it (Phantom): the model and numbers, never text. Counted once per ref, on the organisation's bill."""
    b = _body(h)
    ref, model = b.get("ref"), b.get("model")
    nums = [b.get(k) for k in ("calls", "tokens_in", "tokens_out")]
    service = {"claude-": "anthropic_api", "gpt-": "openai_api"}
    service = next((v for k, v in service.items() if isinstance(model, str) and model.startswith(k)), None)
    if (not isinstance(ref, str) or not 1 <= len(ref) <= 40 or service is None or model not in store.pricing()["models"]
            or any(isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= TOKENS_MAX for v in nums)):
        return _fail(h, 400, "ref, a model on the price list and whole numbers for calls, tokens_in and tokens_out are needed")
    with _db(immediate=True) as c:
        r = _install(h, c)
        if not r:
            return _fail(h, 401, "Not allowed")
        org_id = r["org_id"]
        if c.execute("SELECT 1 FROM lic_tokens WHERE org_id=? AND ref=?", (org_id, ref)).fetchone():
            return _reply(h, 200, {"counted": True})
        c.execute("INSERT INTO lic_tokens(org_id, ref, ts) VALUES(?,?,?)", (org_id, ref, _now()))
    with store.db() as c:
        w = c.execute("SELECT name FROM workplaces WHERE org_id=? ORDER BY id LIMIT 1", (org_id,)).fetchone()
    if not w:
        store.add_workplace(org_id, "Phantom app", 0)
    store.record_usage(org_id, w["name"] if w else "Phantom app", service, nums[0], nums[1], nums[2], model, app="phantom")
    return _reply(h, 200, {"counted": True})


def device_of(h):
    """(organisation, the member this device belongs to or None, the licence's state) for a valid, not revoked device token, or None. Used by the app's sign-in page (gateway._licence)."""
    with _db(immediate=True) as c:
        r = _install(h, c)
        if not r:
            return None
        st = status_of(c, r["org_id"])
    return r["org_id"], r["member"], st["state"]


def _terms_who(r) -> tuple:
    """(e-mail or None, account identifier) of a licensed device, for the record of who accepted the agreement: the person it belongs to, else the device itself."""
    return (r["member"], "user:" + r["member"].lower()) if r["member"] else (None, "device:" + r["token_hash"][:32])


def _terms(h, method: str) -> None:
    """The accept screen of an app that signs in with a licence (Phantom): what to show, and "Accept and Continue"."""
    with _db(immediate=True) as c:
        r = _install(h, c)
    if not r:
        return _fail(h, 401, "Not allowed")
    email, account = _terms_who(r)
    product = (_query(h).get("product") or "phantom")
    training = True                                  # the first-run screen always has every box; whether chats can then be sent is still the plan's
    if method == "GET":
        out = terms.state(h, email, product, "", account, training=training)
        for box in out.get("boxes", []) + ([out["training"]] if "training" in out else []):
            box["url"] = config.PUBLIC_URL + "/" + box["url"]                    # the app is at another address than the documents
        return _reply(h, 200, out)
    if _too_many(h, "terms", 30):
        return _fail(h, 429, "Too many tries. Try again later.")
    status, out, _ = terms.accept(h, _body(h), email, r["org_id"], product, account, training=training)
    return _reply(h, status, out)


def _slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:30] or "org"
    return s


def _new_org(c, name: str, region: str, workplace: str, email: str, contact_name: str, plan: str = "Trial", hold: bool = False, product: str = "hermit") -> str:
    base, i = _slug(name), 0
    while True:
        org_id = base if i == 0 else f"{base}-{i + 1}"
        if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone():
            break
        i += 1
    c.execute("INSERT INTO orgs(id,name,region,plan,status,created) VALUES(?,?,?,?,?,?)", (org_id, name, region, plan, "Trial", _now()))
    c.execute("INSERT INTO workplaces(org_id, name, people, status) VALUES(?,?,?,?)", (org_id, workplace or "Main", 0, "Active"))
    ensure_license(org_id, c, contact_email=email, contact_name=contact_name, hold=hold, product=product)
    c.execute("UPDATE licenses SET app=? WHERE org_id=?", (product, org_id))            # the mail look follows the product
    return org_id


def _new_token(c, org_id: str, label: str) -> str:
    t = secrets.token_urlsafe(32)
    c.execute("INSERT INTO lic_installs(token_hash, org_id, label, created, last_seen) VALUES(?,?,?,?,?)", (_thash(t), org_id, label, _now(), _now()))
    return t


def _norm_code(s) -> str:
    return re.sub(r"[\s-]", "", str(s or "")).upper()


OWNER_ORG = "Master"          # the organisation the owner's code joins: the name HERMIT_APP_CODE and the Hermit page already use for the owner's own place


def _owner_code() -> str:
    """The Master code from HERMIT_OWNER_CODE (the environment), written the way codes are compared. Unset or shorter than 4 characters: off. A code chosen in Master's settings replaces it."""
    o = _norm_code(os.environ.get("HERMIT_OWNER_CODE", ""))
    return o if len(o) >= 4 else ""


_MC: dict = {}          # database path -> the Master code chosen in settings, stored as a salted hash ("" when none); read without a write lock so it is safe inside a licence transaction


def _mc_stored() -> str:
    p = config.DB_PATH
    if p in _MC:
        return _MC[p]
    try:
        import sqlite3
        cc = sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=5)
        try:
            r = cc.execute("SELECT v FROM settings WHERE k='master_code'").fetchone()
        finally:
            cc.close()
    except Exception:
        return ""
    _MC[p] = r[0] if r else ""
    return _MC[p]


def _mc_hash(code: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", code.encode(), salt, 120000).hex()


def master_code_source() -> str:
    """Where the Master code comes from: "settings" (chosen in Master), "environment" or "none". Never the code itself."""
    return "settings" if _mc_stored() else "environment" if _owner_code() else "none"


def set_master_code(code) -> str:
    """Choose the Master code in settings: 4 to 64 letters, digits, spaces or dashes. Stored as a salted hash; the code itself is never kept."""
    n = _norm_code(code)
    if not isinstance(code, str) or len(n) < 4 or len(n) > 64 or not re.fullmatch(r"[A-Z0-9]+", n):
        raise ValueError("The Master code is 4 to 64 letters or digits")
    salt = secrets.token_bytes(16)
    v = "pbkdf2$" + salt.hex() + "$" + _mc_hash(n, salt)
    with store.db() as cc:
        cc.execute("INSERT OR REPLACE INTO settings(k,v) VALUES('master_code',?)", (v,))
    _MC[config.DB_PATH] = v
    return "settings"


def _is_owner_code(code: str) -> bool:
    s = _mc_stored()
    if s:
        try:
            _, salt, h = s.split("$")
            return hmac.compare_digest(_mc_hash(code, bytes.fromhex(salt)).encode(), h.encode())
        except ValueError:
            return False
    o = _owner_code()
    return bool(o) and hmac.compare_digest(code.encode(), o.encode())          # bytes: a typed character outside ASCII must give "not valid", not an error


WIZARD_DOOR = "wizard"        # the door the code was typed at (the Wizard address): the owner's code then opens the owner's own personal account, Master Wizard


def _owner_org_name(product: str, door: str = "") -> str:
    if door == WIZARD_DOOR:
        return f"{OWNER_ORG} Wizard"
    return OWNER_ORG if product == "hermit" else f"{OWNER_ORG} {config.PRODUCTS[product]['name'].split()[-1]}"


def _find_owner_org(product: str = "hermit", door: str = ""):
    """The oldest organisation named Master (Master Phantom for Felixa Phantom, Master Wizard at the Wizard door), or None when there is none yet. Makes nothing."""
    name = _owner_org_name(product, door).lower()
    with _db() as c:
        r = c.execute("SELECT id FROM orgs WHERE lower(name)=? OR id=? ORDER BY created, id LIMIT 1", (name, name)).fetchone()
    return r["id"] if r else None


def owner_org_ids(c=None) -> set:
    """The owner's own organisations: Master, Master Phantom and Master Wizard (the oldest of each name). The owner's code opens them, so they are never removed."""
    def find(cc):
        out = set()
        for prod, door in (("hermit", ""), ("phantom", ""), ("hermit", WIZARD_DOOR)):
            name = _owner_org_name(prod, door).lower()
            r = cc.execute("SELECT id FROM orgs WHERE lower(name)=? OR id=? ORDER BY created, id LIMIT 1", (name, name)).fetchone()
            if r: out.add(r["id"])
        return out
    if c is not None: return find(c)
    with _db() as cc: return find(cc)


def _owner_org(product: str = "hermit", door: str = "") -> str:
    """The oldest organisation named Master, made when there is none. The owner's code adds devices to it.
    For another product (Felixa Phantom asks with product "phantom") it is the owner's own organisation of that product, named "Master Phantom": the same code, a place of its own,
    so the owner can open each app and a Hermit organisation is never mixed with a Phantom one."""
    org = _find_owner_org(product, door) or store.create_org(_owner_org_name(product, door), "US", "Team", "Active")
    if door == WIZARD_DOOR:                                                      # a person, not an organisation: the same one page and switches as every personal account. The owner agrees to the emergency notice in the app like everybody.
        with _db(immediate=True) as c:
            c.execute("INSERT OR IGNORE INTO lic_settings(key, value) VALUES(?, ?)", (f"profile:{org}", json.dumps({"plan": "personal"})))
    return org


def _keep_open(c, org_id: str, product: str = "hermit") -> None:
    """Using the owner's code gives the owner's own organisation full access: every function of the product on, no weekly, monthly or yearly limit, and a trial end that always stays a year ahead (so it never locks on a date).
    A pause, a removal and a setup that still waits stay as they are."""
    lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone()
    if not lic or lic["removed"] or lic["suspended"] or lic["setup"] == "pending":
        return
    t = _now() + 365 * DAY
    c.execute("UPDATE licenses SET trial_ends=MAX(COALESCE(trial_ends,0), ?), limit_week=NULL, limit_month=NULL, limit_year=NULL, features=? WHERE org_id=?",
              (t, json.dumps({k: True for k in fkeys(product)}), org_id))
    if product_of(product) == "hermit":                                          # the owner's Hermit organisation also has every product switched on (the Hermit app and Community read these)
        for addon in ("hermit", "phantom", "environment"):
            store.set_addon(org_id, addon, True, c)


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
                               "terms_note": "Trial and paid use are set by Felixa."})
    if p == "/api/license/vip":                                  # the website shows Felixa VIP only when it can be bought
        return _reply(h, 200, {k: v for k, v in vip.public().items() if k != "pay_url"})
    if p == "/api/license/newsletter/confirm":
        return newsletter_confirm(h)
    if p == "/api/license/newsletter/unsubscribe":
        return newsletter_unsubscribe(h)
    if p == "/api/license/deciphier/status":
        return deciphier_status(h)
    if p == "/api/license/status":
        with _db(immediate=True) as c:
            r = _install(h, c)
            if not r:
                return _fail(h, 401, "Not allowed")
            c.execute("UPDATE lic_installs SET last_seen=? WHERE token_hash=?", (_now(), r["token_hash"]))
            st = status_of(c, r["org_id"])
        st["terms"] = terms.needed(h, *_terms_who(r))              # true: the app shows the accept screen before it opens
        return _reply(h, 200, st)
    if p == "/api/license/terms":
        return _terms(h, "GET")
    if p == "/api/license/app":
        return serve_app(h)
    if p == "/api/license/options":
        if _too_many(h, "options", OPTIONS_PER_HOUR):
            return _fail(h, 429, "Too many tries. Try again later.")
        prod = (_query(h).get("product") or "hermit")
        if prod not in config.PRODUCTS:
            return _fail(h, 400, "Unknown product")
        with _db() as c:
            cat = catalog(c, prod)
        return _reply(h, 200, {"currency": cat["currency"], "items": [{"key": it["key"], "label": it["label"], "description": it["description"], "kind": it["kind"],
                                                                         "included": it["price_cents"] is None, "price_cents": it["price_cents"], "period": it["period"]} for it in cat["items"] if it["offered"]]})
    m = re.fullmatch(r"/api/license/request/([A-Za-z0-9-]{4,40})", p)
    if m:
        return poll_request(h, m.group(1))
    if p == "/api/license/keys" or p.startswith("/api/license/keys/"):
        return _keys(h, "GET", p)
    if p == "/api/license/products":
        return _products(h, "GET", p)
    if p == "/api/license/members":
        import lic_members                                     # the people of an organisation: sign-in, invitations and the Members list (lic_members.py)
        return lic_members.get(h, p)
    return _fail(h, 404, "Not found")


def _products(h, method: str, p: str) -> None:
    """Which products the organisation has and a request for one it lacks, for an install with a licence token: what the app on www draws its Hermit and Phantom tabs from."""
    import product_requests
    with _db() as c:
        r = _install(h, c)
        org, label = (r["org_id"], r["label"]) if r else (None, "")
    if not org:
        return _fail(h, 401, "Not allowed")
    try:
        if method == "GET" and p == "/api/license/products":
            return _reply(h, 200, product_requests.status(org))
        if method == "POST" and p == "/api/license/products/request":
            return _reply(h, 201, product_requests.request(org, label or org, str(_body(h).get("product") or "")))
    except ValueError as e:
        return _fail(h, 400, str(e))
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
        if p == "/api/license/terms":
            return _terms(h, "POST")
        if p == "/api/license/signup":
            return signup(h)
        if p == "/api/license/activate":
            return activate(h)
        if p == "/api/license/use":
            return use(h)
        if p == "/api/license/usage":
            return usage(h)
        if p == "/api/license/workplace":
            return workplace(h)
        if p == "/api/license/deciphier":
            return deciphier_access(h)
        if p == "/api/license/request":
            return request_access(h)
        if p == "/api/license/renew":
            return renew(h)
        if p == "/api/license/wish":
            return wish_request(h)
        if p == "/api/license/notify":
            return notify_me(h)
        if p == "/api/license/keys/request":
            return _keys(h, "POST", p)
        if p == "/api/license/products/request":
            return _products(h, "POST", p)
        if p == "/api/license/members" or p.startswith(("/api/license/members/", "/api/license/member/")):
            import lic_members
            return lic_members.post(h, p)
        if p == "/api/license/reissue":
            return reissue(h)
        if p == "/api/license/removal-request":
            return removal_request(h)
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


def _product_in(b: dict, strict: bool = False):
    """The product a form asks for. The forms send `product` (Hermit's licence layer) or `app` (the Phantom pages); both words work. Unknown: hermit, or None when strict."""
    v = b.get("product") if b.get("product") is not None else b.get("app")
    v = str(v if v is not None else "hermit").strip().lower()
    v = "phantom" if v == "community" else v
    if v in config.PRODUCTS:
        return v
    return None if strict else "hermit"


def signup(h) -> None:
    if _too_many(h, "signup", SIGNUP_PER_HOUR):
        return _fail(h, 429, "Too many tries. Try again later.")
    b = _body(h)
    with _db(immediate=True) as c:
        if not self_signup(c):
            return _fail(h, 403, "self_signup_off")
        org_name, contact = _text(b, "org_name", 1, 80), _text(b, "contact_name", 1, 80)
        adult, _dob = _personal(b)
        if adult is False:
            return _fail(h, 400, "You must be 18 or older to use Felixa")
        if adult and b.get("disclaimer") is not True:
            return _fail(h, 400, "Please confirm that you understand Wizard cannot recognise an emergency")
        if adult and not _consents(b)[0]:
            return _fail(h, 400, CONSENT_MESSAGE)
        if adult:
            org_name = contact
        email = (b.get("contact_email") or "").strip().lower() if isinstance(b.get("contact_email"), str) else ""
        region = b.get("region")
        wp = _text(b, "workplace", 1, 80) if b.get("workplace") else "Main"
        if not org_name or not contact or not EMAIL.fullmatch(email) or region not in ("EU", "US") or not wp:
            return _fail(h, 400, "Give the organisation name, your name, a valid e-mail address and the region (EU or US)")
        if c.execute("SELECT 1 FROM licenses WHERE lower(contact_email)=? AND removed IS NULL", (email,)).fetchone():
            return _fail(h, 409, "This e-mail address already has an organisation. Use a code instead.")
        product = _product_in(b)
        org_id = _new_org(c, org_name, region, wp, email, contact, product=product)
        want_code = b.get("want_code") is True                       # the app shows a code to activate, instead of opening at once
        code = _make_code(c, org_id, max_uses=1)[0] if want_code else None
        token = None if want_code else _new_token(c, org_id, "signup")
        st = status_of(c, org_id)
        store_audit(c, contact, "lic.signup", org_id, email)
        prof = _profile(b)
        if prof:
            c.execute("INSERT OR REPLACE INTO lic_settings(key, value) VALUES(?,?)", (f"profile:{org_id}", json.dumps(prof)))
        _event(c, "signup", org_id, f"New workspace set up in the app: {org_name} ({region}), contact {contact} <{email}>.", product=product)
        app = mail_html.app_of(product)
        name = mail_html.APPS[app][0]
        _notify_form("signup", f"New {name.split()[-1]} workspace: {org_name}", app, f"New {name.split()[-1]} workspace",
                     f"Someone set up a new workspace in {name}. It is on a trial now. Open it in Master to set the account up, approve it and set the price.",
                     [("Organisation name", org_name), ("Name", contact), ("E-mail", email), ("Region", region), ("First workplace", wp),
                      ] + _profile_rows(prof) + [("Organisation ID", org_id), ("Trial ends", time.strftime("%Y-%m-%d", time.gmtime(st["trial_ends"])) if st.get("trial_ends") else "")],
                     "Open in Master", f"{config.PUBLIC_URL}/licences.html?org={org_id}")
    log.info("license signup %s", org_id)
    if want_code:
        import mailer as customer_mail                               # the code goes to the address that asked; with no mail set up it is shown on the screen
        mailed = bool(customer_mail.enabled() and customer_mail.activation_code(email, org_name, product, code))
        return _reply(h, 201, {"org_id": org_id, "state": st["state"], "trial_ends": st["trial_ends"], "mailed": mailed, **({} if mailed else {"code": code})})
    return _reply(h, 201, {"org_id": org_id, "token": token, "state": st["state"], "trial_ends": st["trial_ends"], "features": st["features"], "engine": st["engine"]})


REMOVAL_PER_DAY = 3
PRODUCT_CODE_PER_DAY = 20          # tries of the code box on the Phantom page, per organisation and day (on top of the per-address limit)
_ORG_HITS: dict = {}


def _org_too_many(org_id: str, limit: int, window: int = DAY) -> bool:
    """Counts this try for one organisation (memory only); True when it already had `limit` in the window."""
    now = time.time()
    with _HITS_LOCK:
        v = [t for t in _ORG_HITS.get(org_id, []) if t > now - window]
        over = len(v) >= limit
        if not over:
            v.append(now)
        _ORG_HITS[org_id] = v
        return over


def removal_request(h) -> None:
    """A device asks the Felixa team to remove its organisation. Only the owner can remove one (admin/remove-org). Idempotent: the first time stays."""
    b = _body(h)
    note = b.get("note", "")
    if note is None:
        note = ""
    if not isinstance(note, str):
        return _fail(h, 400, "The note must be text of at most 300 characters")
    note = " ".join(note.split())
    if len(note) > 300:
        return _fail(h, 400, "The note must be text of at most 300 characters")
    with _db(immediate=True) as c:
        r = _install(h, c)
        if not r:
            return _fail(h, 401, "Not allowed")
        org_id, now = r["org_id"], _now()
        if _org_too_many(org_id, REMOVAL_PER_DAY):
            return _fail(h, 429, "Too many tries. Try again later.")
        lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone()
        if lic["removal_requested"]:
            return _reply(h, 200, {"requested": lic["removal_requested"]})      # the same call again: the first time and note stay
        name = c.execute("SELECT name FROM orgs WHERE id=?", (org_id,)).fetchone()["name"]
        c.execute("UPDATE licenses SET removal_requested=?, removal_note=? WHERE org_id=?", (now, note, org_id))
        store_audit(c, "app", "lic.removal_request", org_id, None)
        _event(c, "removal", org_id, f"{name} asks to be removed." + (f" Note: {note}" if note else ""), f"Removal requested: {name}", product=product_of(lic))
    return _reply(h, 200, {"requested": now})


def store_audit(c, actor: str, action: str, org_id, target) -> None:
    """The audit row, written inside the caller's transaction (store.audit opens its own connection and would wait for the write lock)."""
    c.execute("INSERT INTO audit(ts,actor,action,org_id,target) VALUES(?,?,?,?,?)", (_now(), actor, action, org_id, target))


def activate(h) -> None:
    if _too_many(h, "activate", ACTIVATE_PER_HOUR):
        return _fail(h, 429, "Too many tries. Try again later.")
    b = _body(h)
    code = _norm_code(b.get("code"))
    prod = b.get("product") if b.get("product") in config.PRODUCTS else "hermit"
    door = WIZARD_DOOR if b.get("door") == WIZARD_DOOR else ""
    owner_org = _owner_org(prod, door) if _is_owner_code(code) else None        # before the transaction: store.create_org opens its own connection
    with _db(immediate=True) as c:
        if owner_org:
            ensure_license(owner_org, c, product=prod)
            r = {"org_id": owner_org}
        else:
            r = c.execute("SELECT * FROM lic_codes WHERE code_hash=?", (_thash(code),)).fetchone() if len(code) == 12 else None
            if not r or r["uses"] >= r["max_uses"] or r["expires"] < _now():
                return _fail(h, 404, "This code is not valid")
        want = b.get("product")
        if want is not None and (want not in config.PRODUCTS or c.execute("SELECT product FROM licenses WHERE org_id=?", (r["org_id"],)).fetchone()["product"] != want):
            return _fail(h, 404, "This code is not valid")                      # a Hermit code does not open Phantom and the other way round
        if owner_org:
            _keep_open(c, owner_org, prod)
        else:
            c.execute("UPDATE lic_codes SET uses=uses+1 WHERE code_hash=?", (r["code_hash"],))
        token = _new_token(c, r["org_id"], "Master code" if owner_org else "code")
        st = status_of(c, r["org_id"])
        store_audit(c, "app", "lic.activate_owner" if owner_org else "lic.activate", r["org_id"], None)
        _event(c, "activate", r["org_id"], f"A device was added to {st['org_name']} with " + ("the Master code." if owner_org else "a code."), None)
        if vip.is_vip(c, r["org_id"]) and not c.execute("SELECT 1 FROM lic_installs WHERE org_id=? AND member IS NOT NULL", (r["org_id"],)).fetchone():
            st["first_login"] = c.execute("SELECT contact_email FROM licenses WHERE org_id=?", (r["org_id"],)).fetchone()[0]      # no login yet: the sign-in page asks for a password
    return _reply(h, 200, {"token": token, **st})


def redeem_product_code(h, org_id: str, who: str, product: str, code) -> tuple[int, dict]:
    """A signed-in person of a Hermit organisation types a code on the Phantom page of the Hermit app. A valid code of that product (the 12 characters made for a request the master
    approved) or the owner's own code switches Phantom on for their organisation, the same switch the master uses in the Engine folder (store.set_addon).
    Returns (200, {"state": "ready"}), (404, {"error"}) for any code that does not open it (nothing says which part was wrong), or (429, {"error"}) when the tries run out.
    Each switch uses up one use of the licence code; the owner's code is never used up. The licence behind a code must still work (in its trial or paid for): a suspended, removed or ended one opens nothing. The code itself is never written down.
    Raises ValueError for a request that cannot be read."""
    if product != "phantom":
        raise ValueError("unknown product")                                      # Hermit is on for everybody: only Phantom is switched on with a code
    if _too_many(h, "product_code", ACTIVATE_PER_HOUR) or _org_too_many("product_code:" + str(org_id), PRODUCT_CODE_PER_DAY):
        return 429, {"error": "Too many tries. Try again later."}
    if store.product_on(org_id, "phantom"):                                      # before the transaction: product_on opens its own connection
        return 200, {"state": "ready"}                                           # it already has it: the code stays unused
    code = _norm_code(code)
    owner = _is_owner_code(code)
    with _db(immediate=True) as c:
        if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone():
            raise ValueError("unknown organization")
        if not owner:
            r = c.execute("SELECT * FROM lic_codes WHERE code_hash=?", (_thash(code),)).fetchone() if len(code) == 12 else None
            lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (r["org_id"],)).fetchone() if r else None
            if not r or not lic or lic["product"] != "phantom" or r["uses"] >= r["max_uses"] or r["expires"] < _now() or compute(lic)[0] not in ("trial", "active"):
                return 404, {"error": "This code is not valid"}                   # a Hermit code does not open Phantom, and neither does a code of a licence that is suspended, removed, over or not set up yet
            c.execute("UPDATE lic_codes SET uses=uses+1 WHERE code_hash=?", (r["code_hash"],))
        store.set_addon(org_id, "phantom", True, c)
        name = c.execute("SELECT name FROM orgs WHERE id=?", (org_id,)).fetchone()["name"]
        store_audit(c, who, "lic.product_code_owner" if owner else "lic.product_code", org_id, "phantom")
        _event(c, "activate", org_id, f"Felixa Phantom was switched on for {name} with " + ("the Master code." if owner else "a code."), None)
    return 200, {"state": "ready"}


def deciphier_access(h) -> None:
    """May this visitor download Decipher? Yes for a valid licence code (not used up by asking) or the owner's own code from HERMIT_OWNER_CODE (environment only; unset = off).
    The answer carries a Decipher token that the downloaded script sends back to GET /api/license/deciphier/status. Running Decipher needs a purchase or a paid Hermit licence."""
    if _too_many(h, "activate", ACTIVATE_PER_HOUR):
        return _fail(h, 429, "Too many tries. Try again later.")
    code = _norm_code(_body(h).get("code"))
    org_id, owner = None, False
    with _db(immediate=True) as c:
        if _is_owner_code(code):
            owner = True
        elif len(code) == 12:
            r = c.execute("SELECT * FROM lic_codes WHERE code_hash=?", (_thash(code),)).fetchone()
            if r and r["uses"] < r["max_uses"] and r["expires"] >= _now():
                org_id = r["org_id"]
        if not owner and not org_id:
            return _fail(h, 404, "This code is not valid")
        now = _now()
        t = secrets.token_urlsafe(24)
        c.execute("INSERT INTO dec_installs(token_hash, org_id, owner, created, last_seen) VALUES(?,?,?,?,?)", (_thash(t), org_id, 1 if owner else 0, now, now))
        if not owner:
            _event(c, "set", org_id, "Decipher downloaded.")
    return _reply(h, 200, {"ok": True, "token": t, "owner": owner})


def deciphier_status(h) -> None:
    """What the Decipher script asks before it runs: {allowed, state: owner | purchased | included | unpaid}. Decipher costs a one-time CA$27.99 by e-Transfer (one recorded purchase,
    Master > organisation > purchase, never expires) and is free while the organisation's Hermit licence is paid (state active). A Hermit trial does not include it."""
    a = h.headers.get("Authorization") or ""
    if not a.startswith("Bearer ") or not 20 <= len(a) <= 200:
        return _fail(h, 401, "Not allowed")
    th = _thash(a[7:].strip())
    with _db(immediate=True) as c:
        r = c.execute("SELECT * FROM dec_installs WHERE token_hash=? AND revoked_at IS NULL", (th,)).fetchone()
        if not r:
            return _fail(h, 401, "Not allowed")
        now = _now()
        c.execute("UPDATE dec_installs SET last_seen=? WHERE token_hash=?", (now, th))
        if r["owner"]:
            return _reply(h, 200, {"allowed": True, "state": "owner"})
        if c.execute("SELECT 1 FROM purchases WHERE org_id=? AND kind='deciphier'", (r["org_id"],)).fetchone():
            return _reply(h, 200, {"allowed": True, "state": "purchased"})
        lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (r["org_id"],)).fetchone()
        if lic and compute(lic, now)[0] == "active" and (lic["paid_until"] or 0) >= now and not vip.is_vip(c, r["org_id"]):      # Decipher comes with paid Hermit, not with Felixa VIP
            return _reply(h, 200, {"allowed": True, "state": "included"})
    return _reply(h, 200, {"allowed": False, "state": "unpaid"})


# ---- The workplace of an organisation: who and where it is, as the app or the owner describes it. Labels and numbers only, never chat text.
WORKPLACE_FIELDS = (("environment", "Environment"), ("workplace_name", "Workplace"), ("members", "Members"), ("time_zone", "Time zone"),
                    ("area", "Area"), ("channel", "Chat tool"), ("role", "Role of the person who set it up"), ("goals", "Goals"))


def _parse_workplace(d) -> dict:
    """The workplace object as a clean dict: known keys only, short text, empty values dropped. An empty object clears it."""
    if not isinstance(d, dict):
        raise ValueError("workplace must be an object")
    known = dict(WORKPLACE_FIELDS)
    bad = [k for k in d if k not in known]
    if bad:
        raise ValueError("unknown workplace field: " + ", ".join(sorted(str(k)[:30] for k in bad)))
    out: dict = {}
    for k in known:
        v = d.get(k)
        if v is None or v == "" or v == []:
            continue
        if k == "goals":
            if not isinstance(v, list) or len(v) > 10 or any(not isinstance(x, str) or len(x) > 200 for x in v):
                raise ValueError("goals must be a list of at most 10 short texts")
            v = [x.strip() for x in v if x.strip()]
            if v:
                out[k] = v
            continue
        if isinstance(v, bool) or not isinstance(v, (str, int)):
            raise ValueError(f"{k} must be text")
        v = str(v).strip()
        if len(v) > 200:
            raise ValueError(f"{k} must be at most 200 characters")
        if v:
            out[k] = v
    return out


WORKPLACE_MAX = 20


def _wid(v) -> str:
    """The id of one workplace of an organisation: what the app or the owner calls it. Left out, it is 'main'."""
    if v is None or v == "":
        return "main"
    if not isinstance(v, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,40}", v):
        raise ValueError("workplace_id must be 1 to 40 letters, digits, dots, dashes or underscores")
    return v


def _save_workplace(c, org_id: str, wid: str, data: dict, source: str, now: int) -> None:
    """An empty workplace removes that entry. A new entry is refused beyond WORKPLACE_MAX."""
    if not data:
        c.execute("DELETE FROM lic_workplaces WHERE org_id=? AND wid=?", (org_id, wid))
        return
    if not c.execute("SELECT 1 FROM lic_workplaces WHERE org_id=? AND wid=?", (org_id, wid)).fetchone() and c.execute("SELECT COUNT(*) FROM lic_workplaces WHERE org_id=?", (org_id,)).fetchone()[0] >= WORKPLACE_MAX:
        raise ValueError(f"at most {WORKPLACE_MAX} workplaces per organisation")
    c.execute("INSERT INTO lic_workplaces(org_id, wid, data, source, updated) VALUES(?,?,?,?,?) ON CONFLICT(org_id, wid) DO UPDATE SET data=excluded.data, source=excluded.source, updated=excluded.updated",
              (org_id, wid, json.dumps(data, ensure_ascii=False), source, now))


def _workplace_view(c, org_id: str) -> dict:
    """Every workplace of the organisation, newest first. `workplace`, `source` and `updated` are the newest one (for a reader that knows one)."""
    out = []
    for r in c.execute("SELECT wid, data, source, updated FROM lic_workplaces WHERE org_id=? ORDER BY updated DESC, wid", (org_id,)).fetchall():
        try:
            d = json.loads(r["data"])
        except ValueError:
            d = {}
        out.append({"id": r["wid"], "workplace": d, "source": r["source"], "updated": r["updated"]})
    last = out[0] if out else None
    return {"org_id": org_id, "fields": [{"key": k, "label": l} for k, l in WORKPLACE_FIELDS], "workplaces": out,
            "workplace": last["workplace"] if last else {}, "source": last["source"] if last else None, "updated": last["updated"] if last else None}


def workplace(h) -> None:
    """The app tells Master about one of its workplaces (Bearer token of a device). The object replaces that workplace; an empty one removes it."""
    b = _body(h)
    try:
        data = _parse_workplace(b.get("workplace"))
        wid = _wid(b.get("workplace_id"))
    except ValueError as e:
        return _fail(h, 400, str(e))
    with _db(immediate=True) as c:
        r = _install(h, c)
        if not r:
            return _fail(h, 401, "Not allowed")
        now = _now()
        c.execute("UPDATE lic_installs SET last_seen=? WHERE token_hash=?", (now, r["token_hash"]))
        if c.execute("SELECT removed FROM licenses WHERE org_id=?", (r["org_id"],)).fetchone()["removed"]:
            return _fail(h, 401, "Not allowed")
        try:
            _save_workplace(c, r["org_id"], wid, data, "app", now)
        except ValueError as e:
            return _fail(h, 400, str(e))
    return _reply(h, 200, {"ok": True})


# ---- the plan, for the full web app (gateway.py): the server itself keeps to it, whatever the page does
def _planned(c, org_id: str):
    """The licence of an organisation that has a plan: it signed up, asked for access or activated a code. None for one the owner made by hand and nobody activated: it has a default record only, and keeps working as before."""
    lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone()
    if not lic or not (lic["contact_email"] or c.execute("SELECT 1 FROM lic_installs WHERE org_id=?", (org_id,)).fetchone()):
        return None
    return lic


def plan_of(org_id: str) -> dict | None:
    """What the plan allows. Reads only: status_of also notes changes of state and moves the organisation's status, which a page load must not do."""
    with _db() as c:
        now = _now()
        vip.settle(c, org_id, now)
        lic = _planned(c, org_id)
        if not lic:
            return None
        state, reason = compute(lic, now)
        extra = vip.plan_extra(c, lic, org_id, state, now)
        feats = {**features_of(lic), "record": extra.pop("record")}
        if not extra.get("brand") and _stored_profile(c, org_id).get("plan") == "personal":      # a person, not an organisation: Wizard, with its one page
            extra["brand"] = "wizard"
            extra["disclaimer_at"] = _stored_profile(c, org_id).get("disclaimer_at", "")
            wz = wizard_switches(c, org_id)
            feats = {k: (k in WIZARD_FEATURES or k == "record") and v is not False and wz.get(k, True) for k, v in {**feats, "heated": True, "sentiment": True}.items()}
        return {"state": state, "features": feats, **extra, "limits": _limits_of(lic), "used": _used(c, org_id, now),
                "message": _message(state, reason, lic, now) if state in ("trial", "active") else ""}


def take_use(org_id: str, ref: str) -> tuple[str, int] | None:
    """Counts one analysis against the plan's limits. (window, limit) when that window is full, and then nothing is counted."""
    with _db(immediate=True) as c:
        now = _now()
        vip.settle(c, org_id, now)
        lic = _planned(c, org_id)
        if not lic:
            return None
        used, limits = _used(c, org_id, now), _limits_of(lic)
        for k, _ in WINDOWS:
            if limits[k] is not None and used[k] + 1 > limits[k]:
                return k, limits[k]
        c.execute("INSERT INTO lic_use(org_id, ts, n, ref) VALUES(?,?,?,?)", (org_id, now, 1, ref))
    return None


def give_back(org_id: str, ref: str) -> None:
    """An analysis the engine did not start is not counted."""
    with _db(immediate=True) as c:
        c.execute("DELETE FROM lic_use WHERE org_id=? AND ref=?", (org_id, ref))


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
    adult, _dob = _personal(b)
    if adult is False:
        return _fail(h, 400, "You must be 18 or older to use Felixa")
    if adult and b.get("disclaimer") is not True:
        return _fail(h, 400, "Please confirm that you understand Wizard cannot recognise an emergency")
    if adult and not _consents(b)[0]:
        return _fail(h, 400, CONSENT_MESSAGE)
    if adult:
        org_name = name
    email = (b.get("email") or "").strip().lower() if isinstance(b.get("email"), str) else ""
    note = _text(b, "note", 0, 300) if b.get("note") else ""
    if not name or not org_name or not EMAIL.fullmatch(email) or note is None:
        return _fail(h, 400, "Give your name, the organisation name and a valid e-mail address")
    product = _product_in(b, strict=True)
    if product is None:
        return _fail(h, 400, "Unknown product")
    secret = secrets.token_urlsafe(16)
    with _db(immediate=True) as c:
        opts = _request_options(b.get("options"), catalog(c, product))
        if opts is None:
            return _fail(h, 400, "options must be a list of up to 20 different options from the request form")
        rid = "REQ-" + "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
        prof = _profile(b)
        c.execute("INSERT INTO lic_requests(id, ts, name, email, org_name, note, secret_hash, product, options, profile) VALUES(?,?,?,?,?,?,?,?,?,?)", (rid, _now(), name, email, org_name, note, _thash(secret), product, json.dumps(opts), json.dumps(prof)))
        c.execute("UPDATE lic_requests SET app=? WHERE id=?", (product, rid))
        store_audit(c, name, "lic.request", None, rid)
        asked = _asked_for(c, opts, product)
        auto = auto_trials(c)
        _event(c, "request", None, f"{name} <{email}> asks for access to {pname(product)} for {org_name}. Request {rid}." + (f" Asked for: {asked}." if asked else "") + (f" Note: {note}" if note else ""), product=product)
        app = mail_html.app_of(product)
        short = mail_html.APPS[app][0].split()[-1]
        _notify_form("request", f"{short} access request: {org_name}", app, f"New {short} access request",
                     f"Someone asked for access to {mail_html.APPS[app][0]}. " + ("It is approved: a trial has started and the code was sent." if auto else "Review it in Master: approve it to create the organisation and send the code, or deny it."),
                     [("Organisation name", org_name), ("Name", name), ("E-mail", email)] + ([("Asked for", asked)] if asked else []) + _profile_rows(prof) + [("Note", note), ("Request ID", rid)],
                     "Open in Master" if auto else "Review in Master", f"{config.PUBLIC_URL}/licences.html?req={rid}")
        if auto:                                                       # a trial needs nobody: the organisation is made with the default trial and the code is mailed
            q = _Quiet(); c.execute("SAVEPOINT auto_trial")
            try:
                _admin_decide(q, c, "Felixa", {"request_id": rid, "decision": "approve", "setup": {}})
                ok = bool(q.out) and q.out[0] == 200
            except Exception:
                log.exception("automatic trial for %s failed", rid); ok = False
            if ok:
                c.execute("RELEASE auto_trial")
            else:
                c.execute("ROLLBACK TO auto_trial"); c.execute("RELEASE auto_trial"); log.warning("automatic trial for %s was not made: %s; the owner decides it", rid, q.out)
    return _reply(h, 201, {"request_id": rid, "poll_secret": secret})


NOTIFY_PER_HOUR = 5
LIBRARY_URL = os.environ.get("HERMIT_LIBRARY_URL", "https://www.felixahealth.com/hermit/library/").strip()


def notify_me(h) -> None:
    """The Library's "Notify me" is the sign-up for the newsletter: new white papers and research notes. It is not an access request: no request row, no organisation, no code, no prices.
    Double opt-in: the address gets one mail with a confirm link, and is on the list only after that link is opened, so nobody can sign someone else up. Every mail also carries a one-click unsubscribe link.
    The answer is the same for every address. A pending address gets its confirm mail again only after a day; a confirmed one gets nothing, so the form cannot be used to mail anyone over and over."""
    if _too_many(h, "notify", NOTIFY_PER_HOUR):
        return _fail(h, 429, "Too many tries. Try again later.")
    b = _body(h)
    email = (b.get("email") or "").strip().lower() if isinstance(b.get("email"), str) else ""
    topic = _text(b, "topic", 0, 200) if b.get("topic") else ""
    if not EMAIL.fullmatch(email) or len(email) > 120 or topic is None:
        return _fail(h, 400, "Give a valid e-mail address")
    token = secrets.token_urlsafe(24)
    with _db(immediate=True) as c:
        row = c.execute("SELECT token, ts, unsub_ts, confirmed_ts FROM lic_newsletter WHERE email=?", (email,)).fetchone()
        now = _now()
        if row and row["unsub_ts"] is None and (row["confirmed_ts"] is not None or row["ts"] > now - 86400):
            return _reply(h, 200, {"ok": True})                       # on the list, or asked for a confirm mail less than a day ago: nothing more is sent
        if row:
            token = row["token"]
            c.execute("UPDATE lic_newsletter SET ts=?, topic=?, unsub_ts=NULL, confirmed_ts=NULL WHERE email=?", (now, topic, email))
        else:
            c.execute("INSERT INTO lic_newsletter(email, ts, topic, token) VALUES(?,?,?,?)", (email, now, topic, token))
        confirm = f"{config.PUBLIC_URL}/api/license/newsletter/confirm?t={token}"
        intro = "Please confirm that you want the Felixa Hermit newsletter. We write when a new white paper, research note or guide is published. If this was not you, ignore this mail."
        _mail(email, "Confirm your Felixa Hermit newsletter", mail_html.text("Confirm your subscription", intro, [], "Confirm my subscription", confirm), "newsletter_confirm",
              mail_html.render("hermit", "Confirm your subscription", intro, [], "Confirm my subscription", confirm))
    return _reply(h, 200, {"ok": True})


def _plain_page(h, msg: str) -> None:
    page = f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Felixa newsletter</title></head><body><h1>Felixa newsletter</h1><p>{msg}</p><p><a href="{LIBRARY_URL}">Back to the Library</a></p></body></html>'
    h._send(200, page.encode(), ctype="text/html")


def newsletter_confirm(h) -> None:
    """The link in the confirm mail. The address joins the list now; the master gets its notice now, and the person a welcome with the unsubscribe link."""
    t = _query(h).get("t") or ""
    if not 10 <= len(t) <= 80:
        return _plain_page(h, "This link is not valid.")
    with _db(immediate=True) as c:
        row = c.execute("SELECT email, topic, unsub_ts, confirmed_ts FROM lic_newsletter WHERE token=?", (t,)).fetchone()
        if not row or row["unsub_ts"] is not None:
            return _plain_page(h, "This link is not valid. If you want the newsletter, sign up again on the Library page.")
        if row["confirmed_ts"] is None:
            email, topic = row["email"], row["topic"]
            c.execute("UPDATE lic_newsletter SET confirmed_ts=? WHERE token=?", (_now(), t))
            _event(c, "notify", None, f"{email} joined the newsletter." + (f" Asked about: {topic}" if topic else ""), None)
            _notify_form("notify", "Newsletter: a new subscriber", "hermit", "New newsletter subscriber", "Someone confirmed their address for the newsletter. They are on the list now.",
                         [("E-mail", email)] + ([("Asked about", topic)] if topic else []), "Open Master", f"{config.PUBLIC_URL}/licences.html", "Joined")
            unsub = f"{config.PUBLIC_URL}/api/license/newsletter/unsubscribe?t={t}"
            intro = "You are on the Felixa Hermit newsletter. We write when a new white paper, research note or guide is published."
            small = ("Changed your mind?", "Unsubscribe", unsub)
            _mail(email, "You are on the Felixa Hermit newsletter", mail_html.text("Welcome to the newsletter", intro, [], "Read the Library", LIBRARY_URL, small), "newsletter_welcome",
                  mail_html.render("hermit", "Welcome to the newsletter", intro, [], "Read the Library", LIBRARY_URL, small=small))
    return _plain_page(h, "You are subscribed. A welcome note is on its way.")


def newsletter_unsubscribe(h) -> None:
    """The link in every newsletter mail. One click, no sign-in. A plain page, because the master's pages may not carry inline style."""
    t = _query(h).get("t") or ""
    done = False
    if 10 <= len(t) <= 80:
        with _db(immediate=True) as c:
            done = c.execute("UPDATE lic_newsletter SET unsub_ts=? WHERE token=? AND unsub_ts IS NULL", (_now(), t)).rowcount == 1
            gone = done or c.execute("SELECT 1 FROM lic_newsletter WHERE token=?", (t,)).fetchone() is not None
    else:
        gone = False
    _plain_page(h, "You are unsubscribed. You will not get the newsletter any more." if gone else "This link is not valid.")


REISSUE_PER_HOUR = 5
REISSUE_PER_ORG_HOUR = 3


def reissue(h) -> None:
    """A lost code: the person gives the e-mail address they asked with and, when an organisation of that product has it as its contact, a fresh code is mailed there. The answer is the same
    whether or not there is one, so nobody can use this to find out who is a customer. Nothing is sent for an organisation that still waits for setup."""
    if _too_many(h, "reissue", REISSUE_PER_HOUR):
        return _fail(h, 429, "Too many tries. Try again later.")
    b = _body(h)
    email = (b.get("email") or "").strip().lower() if isinstance(b.get("email"), str) else ""
    product = b.get("product", "hermit")
    if product not in config.PRODUCTS or not EMAIL.fullmatch(email):
        return _fail(h, 400, "Give a valid e-mail address")
    with _db(immediate=True) as c:
        for lic in c.execute("SELECT * FROM licenses WHERE lower(contact_email)=? AND product=? AND setup='ready'", (email, product)).fetchall():
            recent = c.execute("SELECT COUNT(*) FROM lic_codes WHERE org_id=? AND created>?", (lic["org_id"], _now() - 3600)).fetchone()[0]
            if recent >= REISSUE_PER_ORG_HOUR:
                continue                                           # a code mailed three times in the last hour is enough: this keeps the address from being flooded
            org_name = c.execute("SELECT name FROM orgs WHERE id=?", (lic["org_id"],)).fetchone()["name"]
            code, _ = _make_code(c, lic["org_id"], 5)
            who = lic["contact_name"] or "there"
            body = (f"Hello {who},\n\nYou asked for a new code for {pname(lic)} for {org_name}.\nYour code: {code}\nIt is valid for {CODE_DAYS} days.\n"
                    "Open the app, choose \"I have a code\" and enter it.\n\nIf you did not ask for this, you can ignore this e-mail.\n")
            _mail(email, f"Your new {pname(lic)} code", body, "license_code",
                  mail_html.to_customer("Your new code", f"Hello {who}, here is the new code you asked for. Open the app, choose \u201cI have a code\u201d and enter it. If you did not ask for this, ignore this mail.",
                                        [("Your code", code), ("Organisation", org_name), ("Valid for", f"{CODE_DAYS} days")], f"Open {pname(lic)}", mailer_app_link(product), product))
            store_audit(c, "app", "lic.reissue", lic["org_id"], None)
            _event(c, "activate", lic["org_id"], f"A new code was mailed to the contact of {org_name}.", None)
    return _reply(h, 200, {"ok": True})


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


PHANTOM = "phantom"                  # the Phantom engine: assigned like an engine in the Engine page, kept as the organization's add-on (store.product_on), shown in `engine_models`


def _phantom_on(c, org_id: str) -> bool:
    """Whether the owner assigned the Phantom engine to the organization (its add-on is on)."""
    r = c.execute("SELECT enabled FROM addons WHERE org_id=? AND addon=?", (org_id, PHANTOM)).fetchone()
    return bool(r and r["enabled"])


def models_of(lic) -> list:
    """The extra engines assigned to the organisation: ids of the price list's models. Hermit engine and Claude login are the reader (`engine`), not part of this list."""
    try:
        v = json.loads(lic["engine_models"]) if lic["engine_models"] else []
    except (ValueError, KeyError, IndexError):
        return []
    return [m for m in v if isinstance(m, str)] if isinstance(v, list) else []


def assigned_models(org_id: str) -> list:
    """The engines (ids of the price list's models) the owner ticked for this organisation in Master."""
    with _db() as c:
        r = c.execute("SELECT engine_models FROM licenses WHERE org_id=?", (org_id,)).fetchone()
    return models_of(r) if r else []


def personal_ids() -> set:
    """The ids of the accounts that belong to a person, not an organization: Personal use (Wizard) and Felixa VIP."""
    with _db() as c:
        return {r["id"] for r in c.execute("SELECT id, plan FROM orgs").fetchall() if r["plan"] == "VIP" or _stored_profile(c, r["id"]).get("plan") == "personal"}


def _stored_profile(c, org_id: str) -> dict:
    """What the person said on the trial form (goals, group size, admins, devices, features), or what they said on the access form that was approved for this organisation."""
    r = c.execute("SELECT value FROM lic_settings WHERE key=?", (f"profile:{org_id}",)).fetchone()
    if not r:
        r = c.execute("SELECT profile AS value FROM lic_requests WHERE org_id=? AND profile!='{}' ORDER BY ts DESC LIMIT 1", (org_id,)).fetchone()
    try:
        d = json.loads(r["value"]) if r else {}
    except ValueError:
        d = {}
    return d if isinstance(d, dict) else {}


def _is_mine(c, org_id: str, name: str, email: str) -> bool:
    """An account of the owner: its contact or a member has an owner's e-mail, or its name is Master (or starts with the word Master)."""
    owners = {r[0].lower() for r in c.execute("SELECT email FROM users WHERE is_owner=1").fetchall()}
    if (email or "").lower() in owners:
        return True
    if owners and any((r[0] or "").lower() in owners for r in c.execute("SELECT email FROM memberships WHERE org_id=?", (org_id,)).fetchall()):
        return True
    return bool(re.match(r"(?i)^(master|mater)\b", name or ""))


def owner_org(org_id: str) -> bool:
    """True for an account of the owner (see _is_mine): it is the master account, so it gets the tester features."""
    try:
        with _db() as c:
            o = c.execute("SELECT name FROM orgs WHERE id=?", (str(org_id or ""),)).fetchone()
            if not o: return False
            lic = c.execute("SELECT contact_email FROM licenses WHERE org_id=?", (str(org_id),)).fetchone()
            return _is_mine(c, str(org_id), o["name"], (lic["contact_email"] if lic else "") or "")
    except Exception:
        return False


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
    return {"org_id": org_id, "org_name": o["name"], "plan": o["plan"], "region": o["region"], "state": state, "reason": reason, "trial_ends": lic["trial_ends"], "paid_until": lic["paid_until"],
            "suspended": bool(lic["suspended"]), "limits": _limits_of(lic), "used": _used(c, org_id, now), "price_cents": lic["price_cents"], "price_period": lic["price_period"],
            "currency": lic["currency"], "next_charge": lic["next_charge"], "balance_cents": bal, "installs": inst[0], "last_seen": inst[1], "pay_note": lic["pay_note"],
            "testing": bool(o["test_readers"]), "mine": _is_mine(c, org_id, o["name"], lic["contact_email"]), "contact_email": lic["contact_email"], "contact_name": lic["contact_name"], "profile": _stored_profile(c, org_id), "features": features_of(lic), "vip_until": lic["vip_until"], "wizard": wizard_switches(c, org_id), "phantom_features": phantom_switches(c, org_id), "wizard_functions": [{"key": k, "label": l, "description": d} for k, l, d in WIZARD_FUNCTIONS], "engine": lic["engine"], "engine_models": models_of(lic) + ([PHANTOM] if _phantom_on(c, org_id) else []), "setup": lic["setup"], "product": product_of(lic), "app": product_of(lic),
            "removal_requested": lic["removal_requested"], "removal_note": lic["removal_note"], "removed": lic["removed"],
            "owner_org": org_id in owner_org_ids(c),
            "reports_total": c.execute("SELECT COALESCE(SUM(n),0) FROM lic_use WHERE org_id=?", (org_id,)).fetchone()[0],
            "first_seen": c.execute("SELECT MIN(created) FROM lic_installs WHERE org_id=?", (org_id,)).fetchone()[0],
            "archived": bool(c.execute("SELECT 1 FROM lic_settings WHERE key=?", (f"archived:{org_id}",)).fetchone()),
            "decipher_qty": c.execute("SELECT COALESCE(SUM(qty),0) FROM purchases WHERE org_id=? AND kind='deciphier'", (org_id,)).fetchone()[0]}      # Decipher is a product of its own: bought once, whatever other apps the account has


def admin_get(h, p: str) -> None:
    who = _owner(h)
    if not who:
        return
    q = _query(h)
    if p == "/api/license/admin/vip":
        return h._json(200, vip.listing())
    with _db(immediate=True) as c:
        if p == "/api/license/admin/overview":
            orgs = [_org_row(c, r["id"]) for r in c.execute("SELECT id FROM orgs ORDER BY name").fetchall()]
            unread = c.execute("SELECT COUNT(*) FROM lic_events WHERE read=0").fetchone()[0]
            return h._json(200, {"orgs": orgs, "self_signup": self_signup(c), "events_unread": unread, "default_features": default_features(c), "feature_keys": list(config.FEATURE_KEYS),
                               "default_engine": default_engine(c), "engine_keys": list(config.ENGINE_KEYS),
                               "products": {k: {"name": v["name"], "feature_keys": list(v["features"]), "engine_keys": list(v["engines"]), "default_features": default_features(c, k), "default_engine": default_engine(c, k)} for k, v in config.PRODUCTS.items()}, "default_limits": list(config.DEFAULT_LIMITS), "trial_days": config.TRIAL_DAYS})
        if p == "/api/license/admin/workplace":
            org = _org_row(c, q.get("org_id", ""))
            if not org:
                return h._err(404, "Not found")
            return h._json(200, {**_workplace_view(c, org["org_id"]), "product": org["product"]})
        if p == "/api/license/admin/ledger":
            org = _org_row(c, q.get("org_id", ""))
            if not org:
                return h._err(404, "Not found")
            rows = c.execute("SELECT id, ts, kind, amount_cents, label, actor FROM lic_ledger WHERE org_id=? ORDER BY id DESC", (org["org_id"],)).fetchall()
            return h._json(200, {"org_id": org["org_id"], "balance_cents": org["balance_cents"], "currency": org["currency"], "entries": [dict(r) for r in rows]})
        if p == "/api/license/admin/requests":
            rows = c.execute("SELECT id, ts, name, email, org_name, note, status, decided_ts, org_id, renew_org, code, product, options, app, profile FROM lic_requests ORDER BY ts DESC").fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["product"] = product_of(d["product"])
                try:
                    d["profile"] = json.loads(d.get("profile") or "{}")
                except ValueError:
                    d["profile"] = {}
                ck = {k for k, _, _, _ in CATALOGS[d["product"]]}
                try:
                    d["options"] = [k for k in json.loads(d["options"] or "[]") if k in ck]
                except ValueError:
                    d["options"] = []
                d.update(_price_hint(c, d["options"], d["product"]))
                if d["status"] == "pending" and d["org_id"]:
                    d["status"] = "reviewing"                      # approved without a setup: the organisation waits for the master's setup (route 7 still answers pending)
                if d["code"]:
                    cr = c.execute("SELECT uses, max_uses, expires FROM lic_codes WHERE code_hash=?", (_thash(d["code"]),)).fetchone()
                    if not cr or cr["uses"] >= cr["max_uses"] or cr["expires"] < _now():
                        d["code"] = None
                out.append(d)
            return h._json(200, {"requests": out})
        if p == "/api/license/admin/options":
            prod = q.get("product") or "hermit"
            if prod not in config.PRODUCTS:
                return h._err(400, "Unknown product")
            return h._json(200, {"product": prod, **catalog(c, prod)})
        if p == "/api/license/admin/newsletter":
            rows = c.execute("SELECT email, ts, topic, unsub_ts, confirmed_ts FROM lic_newsletter ORDER BY ts DESC").fetchall()
            on = [dict(email=r["email"], ts=r["confirmed_ts"], topic=r["topic"]) for r in rows if r["unsub_ts"] is None and r["confirmed_ts"] is not None]
            st = lambda r: "unsubscribed" if r["unsub_ts"] is not None else "confirmed" if r["confirmed_ts"] is not None else "pending"
            return h._json(200, {"count": len(on), "unsubscribed": sum(1 for r in rows if st(r) == "unsubscribed"), "pending": sum(1 for r in rows if st(r) == "pending"), "subscribers": on,
                                 "rows": [{"email": r["email"], "ts": r["ts"], "topic": r["topic"], "status": st(r), "confirmed_ts": r["confirmed_ts"], "unsub_ts": r["unsub_ts"]} for r in rows]})
        if p == "/api/license/admin/events":
            rows = c.execute("SELECT id, ts, kind, org_id, text, read FROM lic_events ORDER BY id DESC LIMIT 200").fetchall()
            unread = c.execute("SELECT COUNT(*) FROM lic_events WHERE read=0").fetchone()[0]
            return h._json(200, {"events": [dict(r) for r in rows], "unread": unread})
        if p == "/api/license/admin/needs":                  # what asks for the owner, until it is marked done
            return h._json(200, {"needs": _need_items(c, _now())})
        if p == "/api/license/admin/note":                   # the owner's private note about one account
            org = q.get("org_id", "")
            if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org,)).fetchone():
                return h._err(404, "Not found")
            r = c.execute("SELECT value FROM lic_settings WHERE key=?", (f"note:{org}",)).fetchone()
            return h._json(200, {"note": r["value"] if r else ""})
        if p == "/api/license/admin/mail":                   # who may be written to for one account, and what was sent
            org = q.get("org_id", "")
            if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org,)).fetchone():
                return h._err(404, "Not found")
            sent = [{"ts": r["ts"], "to": r["target"].split("\n", 1)[0], "subject": (r["target"].split("\n", 1) + [""])[1]} for r in c.execute("SELECT ts, target FROM audit WHERE org_id=? AND action='lic.mail' ORDER BY id DESC LIMIT 20", (org,)).fetchall()]
            return h._json(200, {"to": _mail_targets(c, org), "sent": sent})
        if p == "/api/license/admin/usage":                  # reports counted for one account, by day, week or month
            org = q.get("org_id", "")
            if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org,)).fetchone():
                return h._err(404, "Not found")
            unit = q.get("unit", "day"); size, count = {"day": (DAY, 14), "week": (7 * DAY, 12), "month": (30 * DAY, 12)}.get(unit, (DAY, 14)); unit = unit if unit in ("day", "week", "month") else "day"
            now = _now(); end = (now // DAY + 1) * DAY; start = end - size * count
            pts = [{"start": start + i * size, "n": 0} for i in range(count)]
            for r in c.execute("SELECT ts, n FROM lic_use WHERE org_id=? AND ts>=? AND ts<?", (org, start, end)).fetchall():
                pts[min(count - 1, (r["ts"] - start) // size)]["n"] += r["n"]
            total = c.execute("SELECT COALESCE(SUM(n),0) FROM lic_use WHERE org_id=?", (org,)).fetchone()[0]
            return h._json(200, {"unit": unit, "points": pts, "total": total})
        if p == "/api/license/admin/activity":               # everything that happened to one account: the events and the owner's changes, newest first
            org = q.get("org_id", "")
            if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org,)).fetchone():
                return h._err(404, "Not found")
            items = [{"ts": r["ts"], "kind": r["kind"], "text": r["text"]} for r in c.execute("SELECT ts, kind, text FROM lic_events WHERE org_id=? ORDER BY id DESC LIMIT 150", (org,)).fetchall()]
            items += [{"ts": r["ts"], "kind": "audit", "text": r["actor"] + ": " + r["action"] + ((" " + r["target"]) if r["target"] else "")} for r in c.execute("SELECT ts, actor, action, target FROM audit WHERE org_id=? ORDER BY id DESC LIMIT 150", (org,)).fetchall()]
            items.sort(key=lambda x: -x["ts"])
            return h._json(200, {"items": items[:200]})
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
        if p == "/api/license/admin/vip":                        # its own transaction, and the mail goes out after it
            status, out = vip.add_by_hand(me, b)
            return h._json(status, out)
        with _db(immediate=True) as c:
            if p == "/api/license/admin/set":
                return _admin_set(h, c, me, b)
            if p == "/api/license/admin/ledger":
                return _admin_ledger(h, c, me, b)
            if p == "/api/license/admin/wizard":                  # a personal account: which of Wizard's functions stay on
                org_id = str(b.get("org_id") or "")
                if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone(): return h._err(404, "Not found")
                new = b.get("switches")
                if not isinstance(new, dict) or not new or any(k not in WIZARD_KEYS or not isinstance(v, bool) for k, v in new.items()): return h._err(400, "switches must be an object of Wizard function keys with true or false")
                now = {**wizard_switches(c, org_id), **new}
                c.execute("INSERT INTO lic_settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (f"wizard:{org_id}", json.dumps(now)))
                store_audit(c, me, "lic.wizard", org_id, ",".join(f"{k}={'on' if v else 'off'}" for k, v in sorted(new.items())))
                return h._json(200, {"wizard": now})
            if p == "/api/license/admin/phantom":                 # an account that has Phantom: which of its functions stay on
                org_id = str(b.get("org_id") or "")
                if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone(): return h._err(404, "Not found")
                new = b.get("switches")
                if not isinstance(new, dict) or not new or any(k not in fkeys("phantom") or not isinstance(v, bool) for k, v in new.items()): return h._err(400, "switches must be an object of Phantom function keys with true or false")
                now = {**phantom_switches(c, org_id), **new}
                c.execute("INSERT INTO lic_settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (f"phantomfn:{org_id}", json.dumps(now)))
                store_audit(c, me, "lic.phantom", org_id, ",".join(f"{k}={'on' if v else 'off'}" for k, v in sorted(new.items())))
                return h._json(200, {"phantom_features": now})
            if p == "/api/license/admin/workplace":
                org_id = str(b.get("org_id") or "")
                if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone():
                    return h._err(404, "Not found")
                data = _parse_workplace(b.get("workplace"))
                wid = _wid(b.get("workplace_id"))
                _save_workplace(c, org_id, wid, data, "owner", _now())
                store_audit(c, me, "lic.workplace", org_id, wid + ": " + (",".join(sorted(data)) or "removed"))
                return h._json(200, _workplace_view(c, org_id))
            if p == "/api/license/admin/code":
                org_id = str(b.get("org_id") or "")
                mu = b.get("max_uses", 5)
                if isinstance(mu, bool) or not isinstance(mu, int) or not 1 <= mu <= 20:
                    return h._err(400, "max_uses must be a whole number from 1 to 20")
                if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone():
                    return h._err(404, "Not found")
                ensure_license(org_id, c)
                if c.execute("SELECT removed FROM licenses WHERE org_id=?", (org_id,)).fetchone()["removed"]:
                    return h._err(409, "This organisation was removed.")
                if c.execute("SELECT setup FROM licenses WHERE org_id=?", (org_id,)).fetchone()["setup"] == "pending":
                    return h._err(409, "This organisation is waiting for setup. Set it up first.")
                code, exp = _make_code(c, org_id, mu)
                store_audit(c, me, "lic.code", org_id, None)
                return h._json(200, {"code": code, "expires": exp})
            if p == "/api/license/admin/requests/decide":
                return _admin_decide(h, c, me, b)
            if p == "/api/license/admin/requests/remove":
                return _admin_remove_request(h, c, me, b)
            if p == "/api/license/admin/setup/confirm":
                return _admin_setup_confirm(h, c, me, b)
            if p == "/api/license/admin/remove-org":
                return _admin_remove_org(h, c, me, b)
            if p == "/api/license/admin/restore-org":
                return _admin_restore_org(h, c, me, b)
            if p == "/api/license/admin/archive-org":
                return _admin_archive_org(h, c, me, b)
            if p == "/api/license/admin/edit-org":
                return _admin_edit_org(h, c, me, b)
            if p == "/api/license/admin/options":
                return h._json(200, _save_catalog(c, me, b))
            if p == "/api/license/admin/newsletter/remove":
                email = (b.get("email") or "").strip().lower() if isinstance(b.get("email"), str) else ""
                if not c.execute("DELETE FROM lic_newsletter WHERE email=?", (email,)).rowcount:
                    return h._err(404, "That address is not on the list")
                store_audit(c, me, "lic.newsletter_remove", None, email)
                return h._json(200, {"ok": True})
            if p == "/api/license/admin/need-done":
                org, kind, token = b.get("org_id"), str(b.get("kind") or ""), str(b.get("token") or "")
                n = {"org_id": org if isinstance(org, str) and org else None, "kind": kind, "token": token}
                if not kind or not token or len(kind) > 20 or len(token) > 64:
                    raise ValueError("Say which item is done")
                c.execute("INSERT OR REPLACE INTO lic_settings(key, value) VALUES(?,?)", (_need_key("needdone", n), str(_now())))
                store_audit(c, me, "lic.need_done", n["org_id"], kind)
                return h._json(200, {"ok": True})
            if p == "/api/license/admin/note":
                org, note = str(b.get("org_id") or ""), b.get("note")
                if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org,)).fetchone():
                    return h._err(404, "Not found")
                if not isinstance(note, str) or len(note) > 2000:
                    raise ValueError("A note is text of at most 2000 characters")
                if note.strip():
                    c.execute("INSERT OR REPLACE INTO lic_settings(key, value) VALUES(?,?)", (f"note:{org}", note.strip()))
                else:
                    c.execute("DELETE FROM lic_settings WHERE key=?", (f"note:{org}",))
                store_audit(c, me, "lic.note", org, None)
                return h._json(200, {"ok": True})
            if p == "/api/license/admin/mail":
                return _admin_mail(h, c, me, b)
            if p == "/api/license/admin/events/read":
                org = b.get("org_id")
                if isinstance(org, str) and org: c.execute("UPDATE lic_events SET read=1 WHERE org_id=?", (org,))      # one account's news is read
                else: c.execute("UPDATE lic_events SET read=1")
                return h._json(200, {"ok": True})
            if p == "/api/license/admin/settings":
                if "self_signup" not in b and "default_features" not in b and "default_engine" not in b:
                    return h._err(400, "Nothing to change")
                prod = b.get("product", "hermit")
                if prod not in config.PRODUCTS:
                    return h._err(400, "Unknown product")
                if "default_engine" in b and b["default_engine"] not in ekeys(prod):
                    return h._err(400, "default_engine must be one of: " + ", ".join(ekeys(prod)))
                if "self_signup" in b and not isinstance(b["self_signup"], bool):
                    return h._err(400, "self_signup must be true or false")
                feats = _feature_changes(b["default_features"], prod) if "default_features" in b else None
                if "self_signup" in b:
                    c.execute("INSERT INTO lic_settings(key, value) VALUES('self_signup', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", ("1" if b["self_signup"] else "0",))
                    store_audit(c, me, "lic.self_signup", None, "on" if b["self_signup"] else "off")
                if feats is not None:
                    new = {**default_features(c, prod), **feats}
                    c.execute("INSERT INTO lic_settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (_skey("default_features", prod), json.dumps(new)))
                    store_audit(c, me, "lic.default_features", None, _feature_text(feats))
                if "default_engine" in b:
                    c.execute("INSERT INTO lic_settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (_skey("default_engine", prod), b["default_engine"]))
                    store_audit(c, me, "lic.default_engine", None, b["default_engine"])
                return h._json(200, {"self_signup": self_signup(c), "default_features": default_features(c, prod), "default_engine": default_engine(c, prod)})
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


def _feature_changes(v, product: str = "hermit") -> dict:
    """The `features` object of a request: only known keys, only true or false."""
    if not isinstance(v, dict) or not v:
        raise ValueError("features must be an object of option keys with true or false")
    bad = [k for k in v if k not in fkeys(product)]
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
    if lic["removed"]:
        return h._err(409, "This organisation was removed. Nothing about it can be changed.")
    if b.get("plan") in PLANS and vip.leave(c, org_id):        # a full plan chosen in Master ends the one-page VIP app
        lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone()
    upd: dict = {}
    phantom_to = None                                        # set when the owner assigns or takes away the Phantom engine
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
    if "plan" in b:
        # change plan: a billing plan or one time use grants its period from now; "trial" starts a new trial of trial_days (default 14)
        pl = b["plan"]
        if pl not in PLANS:
            raise ValueError("plan must be one of: " + ", ".join(PLANS))
        if PLANS[pl][0] is None:
            td = b.get("trial_days", config.TRIAL_DAYS)
            if isinstance(td, bool) or not isinstance(td, int) or not 1 <= td <= 3650:
                raise ValueError("trial_days must be a whole number of days from 1 to 3650")
            upd.update(trial_ends=now + td * DAY, paid_until=None, next_charge=None)
        else:
            days, per = PLANS[pl]
            upd.update(paid_until=now + days * DAY, next_charge=None if per == "once" else now + days * DAY, price_period=per, trial_ends=None)
            if pl == "once":
                upd.update(limit_week=1, limit_month=1, limit_year=1)
    if "suspended" in b:
        if not isinstance(b["suspended"], bool):
            raise ValueError("suspended must be true or false")
        upd["suspended"] = int(b["suspended"])
        if not b["suspended"]:
            c.execute("DELETE FROM lic_settings WHERE key=?", (f"archived:{org_id}",))      # resumed by hand: no longer archived
    if "limits" in b:
        lm = b["limits"]
        if not isinstance(lm, dict):
            raise ValueError("limits must be an object")
        for k, _ in WINDOWS:
            if k in lm:
                upd["limit_" + k] = _int_or_none(lm[k], f"limits.{k} must be a whole number or null")
    changed_features = None
    if "features" in b:
        changed_features = _feature_changes(b["features"], lic)
        have = features_of(lic)
        changed_features = {k: v for k, v in changed_features.items() if have[k] != v}      # only what really changes is written and audited
        upd["features"] = json.dumps({**have, **changed_features})
    if "engine" in b:
        eng = engine_norm(lic, b["engine"])
        if eng is None:
            raise ValueError("engine must be one of: " + ", ".join(ekeys(lic)))
        if eng != lic["engine"]:
            upd["engine"] = eng
    if "engine_models" in b:
        em = b["engine_models"]
        known = set(store.pricing()["models"]) | {"openai_login", PHANTOM}   # the price list's engines, the OpenAI login as a reader, and the Phantom engine
        if not isinstance(em, list) or len(em) > 40 or any(not isinstance(x, str) or x not in known for x in em) or len(set(em)) != len(em):
            raise ValueError("engine_models must be a list of different engines from the price list, openai_login or phantom")
        keep = [x for x in em if x != PHANTOM]                                  # Phantom is not a model of the price list: it is the organization's add-on
        if sorted(keep) != sorted(models_of(lic)):
            upd["engine_models"] = json.dumps(keep)
        if (PHANTOM in em) != _phantom_on(c, org_id):
            phantom_to = PHANTOM in em
    if "price_cents" in b:
        v = _int_or_none(b["price_cents"], "price_cents must be a whole number of cents")
        upd["price_cents"] = v or 0
    if "price_period" in b and "plan" not in b:
        if b["price_period"] is not None and b["price_period"] not in LIC_PERIODS:
            raise ValueError("price_period must be one of: " + ", ".join(LIC_PERIODS) + " or null")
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
    if not upd and phantom_to is None:
        raise ValueError("Nothing to change")
    before = lic
    if upd:
        c.execute("UPDATE licenses SET " + ", ".join(f"{k}=?" for k in upd) + " WHERE org_id=?", (*upd.values(), org_id))
    if phantom_to is not None:
        c.execute("INSERT OR REPLACE INTO addons(org_id,addon,enabled,ts) VALUES(?,?,?,?)", (org_id, PHANTOM, int(phantom_to), now))
    row = _org_row(c, org_id)
    _sync_org_status(c, org_id, row["state"])
    names = sorted(k for k in upd if k != "features") + (["features (" + _feature_text(changed_features) + ")"] if changed_features is not None else [])
    if phantom_to is not None: names.append("phantom engine " + ("on" if phantom_to else "off"))
    store_audit(c, me, "lic.set", org_id, ",".join(names))
    _event(c, "set", org_id, f"{row['org_name']}: {', '.join(names)} changed by the owner.", None)
    _tell_access(c, org_id, before, now)
    return h._json(200, row)


def _mail_targets(c, org_id: str) -> list:
    """The addresses an e-mail may go to for one account: its contact, its members and the people who asked for it."""
    out, seen = [], set()
    def add(email, label):
        e = (email or "").strip().lower()
        if e and e not in seen and re.fullmatch(r"[^@\s]{1,64}@[^@\s]{1,200}", e):
            seen.add(e); out.append({"email": e, "label": label})
    lic = c.execute("SELECT contact_email, contact_name FROM licenses WHERE org_id=?", (org_id,)).fetchone()
    if lic:
        add(lic["contact_email"], lic["contact_name"] or "Contact")
    for r in c.execute("SELECT email, role FROM memberships WHERE org_id=? ORDER BY email", (org_id,)).fetchall():
        add(r["email"], r["role"])
    for r in c.execute("SELECT email, name FROM lic_requests WHERE org_id=? OR renew_org=? ORDER BY ts DESC", (org_id, org_id)).fetchall():
        add(r["email"], r["name"] or "Requested")
    return out


def _admin_mail(h, c, me: str, b: dict) -> None:
    """A mail the owner writes to one account: only to an address that belongs to it, in the house look, signed by the Felixa Health team."""
    org_id = str(b.get("org_id") or "")
    o = c.execute("SELECT name FROM orgs WHERE id=?", (org_id,)).fetchone()
    if not o:
        return h._err(404, "Not found")
    to = str(b.get("to") or "").strip().lower()
    subject, body = _text(b, "subject", 1, 120), b.get("body")
    if to not in {t["email"] for t in _mail_targets(c, org_id)}:
        raise ValueError("Choose an address of this account")
    if not subject:
        raise ValueError("Write a subject of 1 to 120 characters")
    if not isinstance(body, str) or not 1 <= len(body.strip()) <= 5000:
        raise ValueError("Write a message of 1 to 5000 characters")
    body = body.strip() + "\n\nBest regards,\nThe Felixa Health team\n"
    _mail(to, subject, body, "license_custom", mail_html.from_text(subject, body.rsplit("\n\nBest regards", 1)[0], "hermit"))
    store_audit(c, me, "lic.mail", org_id, to + "\n" + subject)
    return h._json(200, {"ok": True, "to": to})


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
    paid, before = lic["paid_until"], lic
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
    _tell_access(c, org_id, before, now)
    return h._json(200, {"entry_id": eid, "balance_cents": row["balance_cents"], "paid_until": paid})


def _parse_setup(lic, sp) -> dict:
    """The setup object of route 3 / 4 as a full set of values. A field that is left out keeps what the organisation has now (a new one has the master defaults)."""
    if not isinstance(sp, dict):
        raise ValueError("setup must be an object")
    bad = [k for k in sp if k not in SETUP_FIELDS]
    if bad:
        raise ValueError("unknown setup field: " + ", ".join(sorted(str(k)[:30] for k in bad)))
    engine = sp.get("engine", lic["engine"])
    engine = engine_norm(lic, engine)
    if engine is None:
        raise ValueError("engine must be one of: " + ", ".join(ekeys(lic)))
    ol = sp.get("openai_login")
    if ol is not None and not isinstance(ol, bool):
        raise ValueError("openai_login must be true or false")
    feats = features_of(lic)
    if "features" in sp:
        if sp["features"] != {}:
            feats = {**feats, **_feature_changes(sp["features"], lic)}
    limits = _limits_of(lic)
    if "limits" in sp:
        if not isinstance(sp["limits"], dict) or any(k not in dict(WINDOWS) for k in sp["limits"]):
            raise ValueError("limits must be an object with week, month and year")
        for k, _ in WINDOWS:
            if k in sp["limits"]:
                limits[k] = _int_or_none(sp["limits"][k], f"limits.{k} must be a whole number or null")
    td = sp.get("trial_days", config.TRIAL_DAYS)
    if isinstance(td, bool) or not isinstance(td, int) or not 1 <= td <= 3650:
        raise ValueError("trial_days must be a whole number of days from 1 to 3650")
    price = _int_or_none(sp.get("price_cents", lic["price_cents"]), "price_cents must be a whole number of cents") or 0
    period = sp.get("price_period", lic["price_period"])
    if period is not None and period not in LIC_PERIODS:
        raise ValueError("price_period must be one of: " + ", ".join(LIC_PERIODS) + " or null")
    plan = sp.get("plan", "trial")
    if plan not in PLANS:
        raise ValueError("plan must be one of: " + ", ".join(PLANS))
    if plan != "trial":
        period = PLANS[plan][1]                                        # a billing plan sets its own period
        if plan == "once":
            limits = {k: 1 for k, _ in WINDOWS}                        # one time use: one analysis
    cur = sp.get("currency", lic["currency"])
    if not isinstance(cur, str) or not re.fullmatch(r"[A-Za-z]{3}", cur):
        raise ValueError("currency must be 3 letters")
    note = sp.get("pay_note", lic["pay_note"])
    if not isinstance(note, str) or len(note) > 500:
        raise ValueError("pay_note must be text of at most 500 characters")
    return {"plan": plan, "engine": engine, "openai_login": ol, "features": feats, "limits": limits, "trial_days": td, "price_cents": price, "price_period": period, "currency": cur.upper(), "pay_note": note.strip()}


def _apply_setup(c, org_id: str, v: dict, now: int) -> None:
    """Writes the parsed setup and marks the organisation as set up. A trial plan starts the trial now; a billing plan or one time use grants its first period now (paid until, next charge) and has no trial.
    last_state is cleared so the change from 'setup' to 'trial' or 'active' raises no lock or unlock event."""
    vip.leave(c, org_id)                                        # the setup writes its own functions and caps below
    _apply_openai(c, org_id, v)
    days = PLANS[v.get("plan", "trial")][0]
    trial_ends, paid_until = (now + v["trial_days"] * DAY, None) if days is None else (None, now + days * DAY)
    c.execute("UPDATE licenses SET engine=?, features=?, limit_week=?, limit_month=?, limit_year=?, trial_ends=?, paid_until=?, next_charge=?, price_cents=?, price_period=?, currency=?, pay_note=?, setup='ready', last_state=NULL WHERE org_id=?",
              (v["engine"], json.dumps(v["features"]), v["limits"]["week"], v["limits"]["month"], v["limits"]["year"], trial_ends, paid_until, None if v["price_period"] == "once" else paid_until, v["price_cents"], v["price_period"], v["currency"], v["pay_note"], org_id))


def _apply_openai(c, org_id: str, v: dict) -> None:
    """The setup can add the OpenAI login as a reader of the organisation (kept with the other extra engines)."""
    if v.get("openai_login") is None:
        return
    r = c.execute("SELECT engine_models FROM licenses WHERE org_id=?", (org_id,)).fetchone()
    try:
        have = [x for x in json.loads(r["engine_models"]) if isinstance(x, str)] if r and r["engine_models"] else []
    except ValueError:
        have = []
    have = [x for x in have if x != "openai_login"] + (["openai_login"] if v["openai_login"] else [])
    c.execute("UPDATE licenses SET engine_models=? WHERE org_id=?", (json.dumps(have) if have else None, org_id))


def _setup_text(lic, now: int) -> str:
    """The plain lines for the customer's mail: what they may use, the caps, the trial and the price. Never the reader and never an internal note."""
    f = features_of(lic)
    keys = [k for k in fkeys(lic) if k != "teach"]            # `teach` is the owner's own switch, not a function the customer chose
    lab = {**FEATURE_LABELS, **{k: l for k, l, _, _ in CATALOGS[product_of(lic)]}}      # the names the customer saw on the request form
    off = [lab[k] for k in keys if not f[k]]
    caps = " / ".join("no cap" if lic["limit_" + k] is None else str(lic["limit_" + k]) for k, _ in WINDOWS)
    on = [lab[k] for k in keys if f[k]]
    lines = ["Functions: all." if not off else ("Functions: all except " + ", ".join(off) + ".") if len(off) <= len(on) else ("Functions: " + ", ".join(on) + ".")]   # the shorter list reads better
    lines.append(f"Analyses per 7 / 30 / 365 days: {caps}.")
    if lic["trial_ends"] and not lic["paid_until"]:
        lines.append(f"Trial until {time.strftime('%Y-%m-%d', time.gmtime(lic['trial_ends']))}.")
    if lic["paid_until"]:
        lines.append(f"Access until {time.strftime('%Y-%m-%d', time.gmtime(lic['paid_until']))}.")
    if lic["price_cents"]:
        lines.append(f"Price: {_money(lic['price_cents'], lic['currency'])}" + (f" {PERIOD_WORDS.get(lic['price_period'], '')}" if lic["price_period"] else "") + ".")
    return "\n".join(lines)


def _release(c, me: str, org_id: str, to: str, who: str, now: int) -> tuple[str, int]:
    """Makes the code and mails it with the setup lines. The caller has applied the setup and records the request."""
    code, exp = _make_code(c, org_id, 5)
    org_name = c.execute("SELECT name FROM orgs WHERE id=?", (org_id,)).fetchone()["name"]
    lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone()
    link = config.PHANTOM_APP_LINK if product_of(lic) == "phantom" else config.APP_LINK
    how = (f"Open the app: {link}\nThen choose \"I have a code\" and enter it.\n" if link else "Open the app, choose \"I have a code\" and enter it.\n")
    body = (f"Hello {who},\n\nYour access to {pname(lic)} for {org_name} is approved.\nYour code: {code}\nIt is valid for {CODE_DAYS} days.\n"
            + how + "\n" + _setup_text(lic, now) + "\n\n"
            "If anything does not work, reply to this e-mail.\n\nBest regards,\nThe Felixa Health team\n")
    if to:
        app = mail_html.app_of(product_of(lic))
        button = link or (config.PHANTOM_URL if app == "phantom" else os.environ.get("HERMIT_APP_URL", "https://app.felixahealth.com").rstrip("/"))      # the plain text has no link line when none is set; the button needs an address
        html = None
        if button:
            html = mail_html.to_customer("Your access is approved",
                                         f"Hello {who}, your access to {pname(lic)} for {org_name} is approved. Open the app, choose \u201cI have a code\u201d and enter the code below.",
                                         [("Your code", code), ("Valid for", f"{CODE_DAYS} days"), ("Your plan", " ".join(_setup_text(lic, now).split("\n")))],
                                         f"Open {pname(lic)}", button, app)
        _mail(to, f"Your {pname(lic)} access is approved", body, "license_code", html, config.PHANTOM_MAIL_FROM if app == "phantom" else None)
    return code, exp


def _admin_remove_request(h, c, me: str, b: dict) -> None:
    """Takes a request off the list for good: a request nobody has answered yet, or one that was denied. The person is not told. One with an account waiting for set-up is denied first."""
    rid = str(b.get("request_id") or "")
    r = c.execute("SELECT * FROM lic_requests WHERE id=?", (rid,)).fetchone()
    if not r:
        return h._err(404, "Not found")
    if r["status"] == "approved":
        return h._err(409, "An approved request belongs to its account.")
    if r["status"] == "pending" and r["org_id"]:
        return h._err(409, "This request has an account waiting for set-up. Deny it first.")
    c.execute("DELETE FROM lic_requests WHERE id=?", (rid,))
    store_audit(c, me, "lic.request_remove", None, rid)
    return h._json(200, {"ok": True})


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
    if r["renew_org"]:
        return _decide_renewal(h, c, me, b, r, dec, now)
    if dec == "deny":
        if r["org_id"]:                                      # it was waiting for setup: the organisation made for it has no device, no code and no use yet, so it goes with it
            c.execute("DELETE FROM orgs WHERE id=? AND id IN (SELECT org_id FROM licenses WHERE setup='pending')", (r["org_id"],))
        c.execute("UPDATE lic_requests SET status='denied', decided_ts=?, org_id=NULL WHERE id=?", (now, rid))
        _event(c, "denied", None, f"{r['org_name']}: you denied the request. Request {rid}.", product=product_of(r["product"]))
        store_audit(c, me, "lic.request_deny", None, rid)
        _customer(customer.request_denied, r["email"], r["org_name"], product_of(r["product"]))
        return h._json(200, {"request_id": rid, "status": "denied"})
    if r["org_id"]:
        return h._err(409, "This request is waiting for setup. Use set up to finish it.")
    hold = b.get("hold", False)
    if not isinstance(hold, bool):
        raise ValueError("hold must be true or false")
    if "setup" in b and hold:
        raise ValueError("Give a setup, or hold, not both")
    org_id = str(b.get("org_id") or "")
    if org_id:
        if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone():
            return h._err(404, "Not found")
        ensure_license(org_id, c)
        lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone()
        if lic["removed"]:
            return h._err(409, "This organisation was removed.")
        if hold:
            raise ValueError("An organisation that exists cannot be held for setup")
        if "setup" not in b and lic["setup"] == "ready":
            sp = None                                         # an organisation that is already set up: the code is released as before, nothing about it changes
        else:
            sp = _parse_setup(lic, _with_personal(r, b.get("setup", {}), c))
    else:
        name = _text(b, "org_name", 1, 80) if b.get("org_name") else r["org_name"]
        if not name:
            raise ValueError("org_name must be 1 to 80 characters")
        if "setup" not in b:
            org_id = _new_org(c, name, "EU", "Main", r["email"].lower(), r["name"], hold=True, product=r["product"])
            c.execute("UPDATE lic_requests SET org_id=? WHERE id=?", (org_id, rid))        # the request stays 'pending' for the person asking; the owner list shows it as reviewing
            store_audit(c, me, "lic.request_hold", org_id, rid)
            _event(c, "setup", org_id, f"{name} waits for setup (reader, functions, caps and fees). Request {rid}.", None)
            return h._json(200, {"request_id": rid, "status": "reviewing", "org_id": org_id, "released": False})
        org_id = _new_org(c, name, "EU", "Main", r["email"].lower(), r["name"], product=r["product"])
        lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone()
        sp = _parse_setup(lic, _with_personal(r, b["setup"], c))
    if sp is not None:
        _apply_setup(c, org_id, sp, now)
    code, exp = _release(c, me, org_id, r["email"], r["name"], now)
    c.execute("UPDATE lic_requests SET status='approved', decided_ts=?, org_id=?, code=? WHERE id=?", (now, org_id, code, rid))
    row = _org_row(c, org_id)
    _sync_org_status(c, org_id, row["state"])
    store_audit(c, me, "lic.request_approve", org_id, rid)
    return h._json(200, {"request_id": rid, "status": "approved", "org_id": org_id, "code": code, "expires": exp, "released": True})


def _admin_remove_org(h, c, me: str, b: dict) -> None:
    """The only way an organisation is removed. A SOFT removal (docs/OWNER_ENGINE_AND_DANGER_API.md): the licence is marked removed (locked for good, reason 'removed'), the activation codes go,
    every device answers 'locked, removed'. Nothing is deleted from the database: the ledger, the audit log and the usage counts stay. The owner must type the organisation's name."""
    org_id = str(b.get("org_id") or "")
    o = c.execute("SELECT * FROM orgs WHERE id=?", (org_id,)).fetchone()
    if not o:
        return h._err(404, "Not found")
    if org_id in owner_org_ids(c):
        return h._err(409, "This is your own organisation. Your code opens it, so it cannot be removed.")
    confirm = b.get("confirm_name")
    if not isinstance(confirm, str) or confirm.strip() != o["name"]:
        return h._err(400, "Type the name of the organisation exactly to remove it")
    ensure_license(org_id, c)
    lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone()
    if lic["removed"]:
        return h._err(409, "This organisation was removed already")
    now = _now()
    codes = c.execute("DELETE FROM lic_codes WHERE org_id=?", (org_id,)).rowcount
    c.execute("UPDATE licenses SET removed=?, last_state='locked' WHERE org_id=?", (now, org_id))      # last_state 'locked': no 'licence locked' notice for this
    c.execute("UPDATE orgs SET status='Paused' WHERE id=?", (org_id,))
    store_audit(c, me, "lic.remove", org_id, f"codes deleted: {codes}")
    _event(c, "removal", org_id, f"{o['name']} was removed by the owner.", None)
    return h._json(200, {"org_id": org_id, "removed": now, "codes_deleted": codes})


def _admin_restore_org(h, c, me: str, b: dict) -> None:
    """Brings a removed organisation back: the removal mark goes, the state follows its dates again and the organisation is no longer Paused for that reason.
    The activation codes the removal deleted stay gone (make a new one); the ledger, the audit log and the usage counts were never touched."""
    org_id = str(b.get("org_id") or "")
    o = c.execute("SELECT * FROM orgs WHERE id=?", (org_id,)).fetchone()
    if not o:
        return h._err(404, "Not found")
    state = restore_core(c, org_id, me)
    if state is None:
        return h._err(409, "This organisation is not removed")
    return h._json(200, {"org_id": org_id, "state": state})


def restore_core(c, org_id: str, who: str):
    """Takes the removal mark off and returns the new state, or None when the organisation was not removed."""
    o = c.execute("SELECT * FROM orgs WHERE id=?", (org_id,)).fetchone()
    lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone()
    if not o or not lic or not lic["removed"]:
        return None
    c.execute("UPDATE licenses SET removed=NULL WHERE org_id=?", (org_id,))
    state, _reason = compute(c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone())
    c.execute("UPDATE licenses SET last_state=? WHERE org_id=?", (state, org_id))
    _sync_org_status(c, org_id, state)
    store_audit(c, who, "lic.restore", org_id, None)
    _event(c, "restore", org_id, f"{o['name']} was brought back by the owner.", None)
    return state


def archived_ids() -> set:
    """The ids of the organisations the owner archived (tidied out of the lists; locked like a pause until they come back)."""
    with _db() as c:
        return {r["key"][9:] for r in c.execute("SELECT key FROM lic_settings WHERE key LIKE 'archived:%'").fetchall()}


def apps_of() -> dict:
    """{org_id: [app names]}: which of Felixa's apps an account uses. Wizard for a personal account, Felixa VIP for VIP, else Hermit or Phantom by its product; Phantom also where the add-on is on; Decipher once it was bought or downloaded."""
    names = {"hermit": "Hermit", "phantom": "Phantom"}
    with _db() as c:
        personal = personal_ids()
        deciph = {r[0] for r in c.execute("SELECT DISTINCT org_id FROM purchases WHERE kind='deciphier' AND qty>0").fetchall()}
        deciph |= {r[0] for r in c.execute("SELECT DISTINCT w.org_id FROM events e JOIN workplaces w ON w.id=e.workplace_id WHERE e.kind='deciphier_download'").fetchall()}
        phantom_on = {r[0] for r in c.execute("SELECT org_id FROM addons WHERE addon='phantom' AND enabled=1").fetchall()}
        out = {}
        for r in c.execute("SELECT o.id, o.plan, l.product FROM orgs o LEFT JOIN licenses l ON l.org_id=o.id").fetchall():
            apps = []
            if r["id"] in personal:
                apps.append("Felixa VIP" if r["plan"] == "VIP" else "Wizard")
            else:
                apps.append(names.get(r["product"] or "hermit", "Hermit"))
                if r["id"] in phantom_on and "Phantom" not in apps: apps.append("Phantom")
            if r["id"] in deciph: apps.append("Decipher")
            out[r["id"]] = apps
        return out


def contact_emails() -> dict:
    with _db() as c:
        return {r["org_id"]: r["contact_email"] or "" for r in c.execute("SELECT org_id, contact_email FROM licenses").fetchall()}


def removed_ids() -> set:
    with _db() as c:
        return {r["org_id"] for r in c.execute("SELECT org_id FROM licenses WHERE removed IS NOT NULL").fetchall()}


def _admin_archive_org(h, c, me: str, b: dict) -> None:
    """{org_id, archive: true|false}. Archiving pauses the organisation (every device locks at its next check) and keeps whether it was paused before; archiving back puts that back.
    Nothing is deleted. A removed organisation cannot be archived: bring it back first."""
    org_id = str(b.get("org_id") or ""); on = b.get("archive")
    if not isinstance(on, bool):
        return h._err(400, "archive must be true or false")
    o = c.execute("SELECT * FROM orgs WHERE id=?", (org_id,)).fetchone()
    if not o:
        return h._err(404, "Not found")
    ensure_license(org_id, c)
    lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone()
    if lic["removed"]:
        return h._err(409, "This organisation was removed. Bring it back first.")
    key = f"archived:{org_id}"; mark = c.execute("SELECT value FROM lic_settings WHERE key=?", (key,)).fetchone()
    if on and not mark:
        c.execute("INSERT INTO lic_settings(key, value) VALUES(?, ?)", (key, json.dumps({"prior": int(lic["suspended"]), "ts": _now()})))
        c.execute("UPDATE licenses SET suspended=1 WHERE org_id=?", (org_id,))
    elif not on and mark:
        try:
            prior = int(json.loads(mark["value"]).get("prior", 0))
        except (ValueError, AttributeError):
            prior = 0
        c.execute("DELETE FROM lic_settings WHERE key=?", (key,))
        c.execute("UPDATE licenses SET suspended=? WHERE org_id=?", (prior, org_id))
    else:
        return h._json(200, {"org_id": org_id, "archived": on})
    row = _org_row(c, org_id)
    c.execute("UPDATE licenses SET last_state=? WHERE org_id=?", (row["state"], org_id))      # no "licence locked" notice for a tidy-up
    _sync_org_status(c, org_id, row["state"])
    store_audit(c, me, "lic.archive" if on else "lic.unarchive", org_id, None)
    _event(c, "archive", org_id, f"{o['name']} was {'archived' if on else 'taken out of the archive'} by the owner.", None)
    return h._json(200, {"org_id": org_id, "archived": on, "state": row["state"]})


def _admin_edit_org(h, c, me: str, b: dict) -> None:
    """{org_id, name?, contact_email?, region?}: the plain details of an organisation or a person. The id never changes."""
    org_id = str(b.get("org_id") or "")
    o = c.execute("SELECT * FROM orgs WHERE id=?", (org_id,)).fetchone()
    if not o:
        return h._err(404, "Not found")
    ensure_license(org_id, c)
    upd_o, upd_l, said = {}, {}, []
    if "name" in b:
        name = " ".join(str(b["name"] or "").split())
        if not 1 <= len(name) <= 80:
            return h._err(400, "The name must be 1 to 80 characters")
        if name != o["name"]:
            upd_o["name"] = name; said.append("name")
    if "region" in b:
        if b["region"] not in ("US", "EU"):
            return h._err(400, "The region is US or EU")
        if b["region"] != o["region"]:
            upd_o["region"] = b["region"]; said.append("region")
    if "contact_email" in b:
        mail = str(b["contact_email"] or "").strip().lower()
        if mail and not EMAIL.fullmatch(mail):
            return h._err(400, "That e-mail address does not look right")
        if mail != (c.execute("SELECT contact_email FROM licenses WHERE org_id=?", (org_id,)).fetchone()[0] or ""):
            upd_l["contact_email"] = mail; said.append("e-mail")
    if not said:
        return h._json(200, {"org_id": org_id, "changed": []})
    if upd_o:
        c.execute("UPDATE orgs SET " + ", ".join(f"{k}=?" for k in upd_o) + " WHERE id=?", (*upd_o.values(), org_id))
    if upd_l:
        c.execute("UPDATE licenses SET " + ", ".join(f"{k}=?" for k in upd_l) + " WHERE org_id=?", (*upd_l.values(), org_id))
    store_audit(c, me, "lic.edit", org_id, ",".join(said))
    return h._json(200, {"org_id": org_id, "changed": said})


def _admin_setup_confirm(h, c, me: str, b: dict) -> None:
    org_id = str(b.get("org_id") or "")
    if not c.execute("SELECT 1 FROM orgs WHERE id=?", (org_id,)).fetchone():
        return h._err(404, "Not found")
    ensure_license(org_id, c)
    lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone()
    if lic["removed"]:
        return h._err(409, "This organisation was removed.")
    if lic["setup"] != "pending":
        return h._err(409, "This organisation is already set up")
    req = c.execute("SELECT * FROM lic_requests WHERE org_id=? AND status='pending' ORDER BY ts DESC LIMIT 1", (org_id,)).fetchone()
    sp = _parse_setup(lic, _with_personal(req, b.get("setup") if "setup" in b else None, c))
    now = _now()
    _apply_setup(c, org_id, sp, now)
    to = req["email"] if req else (lic["contact_email"] or "")
    code, exp = _release(c, me, org_id, to, req["name"] if req else (lic["contact_name"] or "there"), now)
    if req:
        c.execute("UPDATE lic_requests SET status='approved', decided_ts=?, code=? WHERE id=?", (now, code, req["id"]))
    row = _org_row(c, org_id)
    _sync_org_status(c, org_id, row["state"])
    store_audit(c, me, "lic.setup_confirm", org_id, req["id"] if req else None)
    _event(c, "setup", org_id, f"{row['org_name']} is set up: reader {sp['engine']}, " + (f"trial {sp['trial_days']} days" if sp["plan"] == "trial" else f"plan {sp['plan']}") + ". The code was " + (f"mailed to {to}." if to else "made; there is no address to mail it to."), None)
    out = {"released": True, "code_sent": bool(to), "org_id": org_id, "expires": exp}
    if not to:
        out["code"] = code                                   # nobody to mail it to: the owner passes it on
    return h._json(200, out)


# ---------- access mails: reminders before and after a period ends, one tap in them to ask for more, and the answer by mail
REMIND_BEFORE_DAYS = 3                      # a trial is mailed this close to its end
REMIND_PAID_DAYS = 7                        # a paid period earlier: a payment takes longer to arrange
REMIND_AGAIN_DAYS = 7                       # one more mail this long after the end, when nobody has asked
REMIND_AFTER_DAYS = 14                      # a long-gone period is not mailed late
LINK_DAYS = 60                              # how long the button in a mail works
RENEW_PER_HOUR = 20
RENEW_PLANS = ("trial", "days30", "days60", "days90", "months6", "year")


def _customer(fn, *args, **kw) -> None:
    """One mail to a customer (mailer.py), off the request thread. Tests set SYNC_MAIL."""
    if SYNC_MAIL:
        fn(*args, **kw)
    else:
        threading.Thread(target=fn, args=args, kwargs=kw, daemon=True).start()


def _date(ts: int) -> str:
    return time.strftime("%d %B %Y", time.gmtime(ts)).lstrip("0")


def _until(lic, now: int) -> int | None:
    """The last moment of access as things stand, or None when the organisation cannot use the app."""
    state, _ = compute(lic, now)
    return lic["paid_until"] if state == "active" else lic["trial_ends"] if state == "trial" else None


def renew_link(c, org_id: str, product: str, now: int) -> str:
    """The address behind the button of a reminder mail. Only a hash of its token is kept; it can do one thing: ask for this organisation."""
    token = secrets.token_urlsafe(24)
    c.execute("INSERT INTO lic_settings(key, value) VALUES(?,?)", ("renewlink:" + _thash(token), f"{org_id}|{now + LINK_DAYS * DAY}"))
    return f"{config.PUBLIC_URL}/renew.html?a={mail_html.app_of(product)}&t={token}"


def renew(h) -> None:
    """One tap in a reminder mail asks for renewal (a paid organisation) or full access (a trial). The token says which organisation; nothing else is taken from the caller.
    A second tap while a request waits sends nothing more, and an organisation with more than REMIND_PAID_DAYS left is told so."""
    if _too_many(h, "renew", RENEW_PER_HOUR):
        return _fail(h, 429, "Too many tries. Try again later.")
    b = _body(h)
    token = b.get("t") if isinstance(b.get("t"), str) else ""
    if not 20 <= len(token) <= 80:
        return _fail(h, 404, "This link is no longer valid")
    now = _now()
    with _db(immediate=True) as c:
        row = c.execute("SELECT value FROM lic_settings WHERE key=?", ("renewlink:" + _thash(token),)).fetchone()
        org_id, _, good = (row["value"] if row else "").partition("|")
        lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone() if row and int(good) >= now else None
        org = c.execute("SELECT name FROM orgs WHERE id=?", (org_id,)).fetchone() if lic else None
        if not org or lic["removed"] or not lic["contact_email"]:
            return _fail(h, 404, "This link is no longer valid")
        product, name = product_of(lic), org["name"]
        app = mail_html.app_of(product)
        short = mail_html.APPS[app][0].split()[-1]
        out = {"ok": True, "app": app, "org_name": name, "open": customer.SITE_APP[app]}
        until = _until(lic, now)
        if until and until - now > REMIND_PAID_DAYS * DAY:
            return _reply(h, 200, {**out, "current": True, "until": until})
        said_no = "declined:" + org_id
        end = lic["paid_until"] if lic["paid_until"] is not None else lic["trial_ends"]
        if b.get("no") is True:
            _decline(c, lic, org_id, name, said_no, end, now)
            return _reply(h, 200, {**out, "declined": True})
        c.execute("DELETE FROM lic_settings WHERE key=?", (said_no,))              # asking after a "no" takes the "no" back
        if c.execute("SELECT 1 FROM lic_requests WHERE renew_org=? AND status='pending'", (org_id,)).fetchone():
            return _reply(h, 200, {**out, "already": True})
        paid = lic["paid_until"] is not None
        what = "renewal" if paid else "full access"
        rid = "REQ-" + "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
        who = lic["contact_name"] or name
        c.execute("INSERT INTO lic_requests(id, ts, name, email, org_name, note, secret_hash, product, renew_org) VALUES(?,?,?,?,?,?,?,?,?)",
                  (rid, now, who, lic["contact_email"], name, f"Asked for {what} from the e-mail", _thash(secrets.token_urlsafe(16)), product, org_id))
        c.execute("UPDATE lic_requests SET app=? WHERE id=?", (product, rid))
        store_audit(c, who, "lic.renew_request", org_id, rid)
        _event(c, "request", org_id, f"{name} asks for {what} of {pname(product)}. Request {rid}.", product=product)
        _notify_form("renew", f"{short} {what} request: {name}", app, f"{short} {what} request",
                     f"{name} asks for {what}. Open it in Master and choose how long.",
                     [("Organisation name", name), ("Name", who), ("E-mail", lic["contact_email"])] + ([("Ended" if end < now else "Ends", _date(end))] if end else []) + [("Request ID", rid)],
                     "Review in Master", f"{config.PUBLIC_URL}/licences.html?req={rid}")
        _customer(customer.request_received, lic["contact_email"], name, product)
    return _reply(h, 201, out)


def _decline(c, lic, org_id: str, name: str, key: str, end, now: int) -> None:
    """The organisation said no in a reminder mail: no more reminders for this period, a request that waits is taken back, and the master is told once."""
    row = c.execute("SELECT value FROM lic_settings WHERE key=?", (key,)).fetchone()
    if row and row["value"] == str(end):
        return
    c.execute("INSERT OR REPLACE INTO lic_settings(key, value) VALUES(?,?)", (key, str(end)))
    c.execute("UPDATE lic_requests SET status='denied', decided_ts=? WHERE renew_org=? AND status='pending'", (now, org_id))
    product = product_of(lic)
    app = mail_html.app_of(product)
    short = mail_html.APPS[app][0].split()[-1]
    what = "renewal" if lic["paid_until"] is not None else "full access"
    who = lic["contact_name"] or name
    store_audit(c, who, "lic.declined", org_id, None)
    _event(c, "declined", org_id, f"{name} said no to {what} of {pname(product)}.", product=product)
    _notify_form("declined", f"{short} {what} declined: {name}", app, f"{short} {what} declined",
                 f"{name} said no to {what}. We stop reminding them.",
                 [("Organisation name", name), ("Name", who), ("E-mail", lic["contact_email"])],
                 "Open in Master", f"{config.PUBLIC_URL}/licences.html?org={org_id}")


def wish(c, org_id: str, who: str, product: str, text: str) -> None:
    """A source, feature, key or connection someone asks for in an app: one row in the Activity list and one mail to the master.
    The same words from the same organisation within a day are counted once."""
    name = c.execute("SELECT name FROM orgs WHERE id=?", (org_id,)).fetchone()["name"]
    line = f"{name} asks for: {text}"[:300]
    if c.execute("SELECT 1 FROM lic_events WHERE kind='wish' AND org_id=? AND text=? AND ts>?", (org_id, line, _now() - DAY)).fetchone():
        return
    app = mail_html.app_of(product)
    short = mail_html.APPS[app][0].split()[-1]
    store_audit(c, who, "lic.wish", org_id, text[:100])
    _event(c, "wish", org_id, line, product=product)
    _notify_form("wish", f"{short} request: {text[:60]} ({name})", app, f"{short}: something new is asked for",
                 f"{name} asks for a source, feature or connection that is not there yet.",
                 [("Asked for", text), ("Organisation name", name), ("Who", who)],
                 "Open in Master", f"{config.PUBLIC_URL}/licences.html?org={org_id}")


def wish_text(v) -> str | None:
    """One line of what is asked for, or None when there is nothing usable."""
    t = " ".join("".join(ch if ch.isprintable() else " " for ch in v).split()) if isinstance(v, str) else ""
    return t if 0 < len(t) <= WISH_MAX else None


def wish_request(h) -> None:
    """POST /api/license/wish: an app with a licence token asks for something it does not have."""
    if _too_many(h, "wish", WISH_PER_HOUR):
        return _fail(h, 429, "Too many tries. Try again later.")
    b = _body(h)
    text = wish_text(b.get("text"))
    if not text:
        return _fail(h, 400, "Say what you need, in one short line")
    with _db(immediate=True) as c:
        r = _install(h, c)
        if not r:
            return _fail(h, 401, "Not allowed")
        lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (r["org_id"],)).fetchone()
        product = b.get("product") if b.get("product") in config.PRODUCTS else product_of(lic) if lic else "hermit"
        wish(c, r["org_id"], r["label"] or "a device", product, text)
    return _reply(h, 201, {"ok": True})


def note(kind: str, org_id: str, text: str, product: str) -> None:
    """For the other parts of the server (keys, products): one row in the Activity list. They send their own mail."""
    with _db() as c:
        _event(c, kind, org_id, text, product=product)


def activity_rows(app: str | None = None, limit: int = 40) -> list[dict]:
    """What customers did or what happened to them, for the Activity list on Master's first page: newest first, each with the page where the master acts on it."""
    out = []
    with _db() as c:
        rows = c.execute("SELECT e.ts, e.kind, e.org_id, e.text, e.product, o.name AS org, l.product AS lic_product FROM lic_events e LEFT JOIN orgs o ON o.id=e.org_id "
                         "LEFT JOIN licenses l ON l.org_id=e.org_id WHERE e.kind IN (" + ",".join("?" * len(ASK_KINDS)) + ") ORDER BY e.id DESC LIMIT 400", ASK_KINDS).fetchall()
        for r in rows:
            found = re.search(r"Request (REQ-[A-Z0-9]+)", r["text"])
            req = c.execute("SELECT org_name, product, status FROM lic_requests WHERE id=?", (found[1],)).fetchone() if found else None
            product = product_of(r["product"] or (req["product"] if req else None) or r["lic_product"])
            if app and product != app:
                continue
            kind, text = r["kind"], r["text"]
            org = r["org"] or (req["org_name"] if req else "") or ""
            url = f"licences.html?org={r['org_id']}" if r["org_id"] else "licences.html"
            icon = "ask"
            if kind == "locked":
                if "(trial_ended)" in text:
                    what, icon = "Trial ended", "ended"
                elif "(payment_overdue)" in text:
                    what, icon = "Paid period ended", "ended"
                else:
                    continue                                    # paused or removed: the master did that
            elif kind == "request":
                what = "Asks to renew" if "asks for renewal" in text else "Asks for full access" if "asks for full access" in text else "Asks for access"
                if req and req["status"] == "pending":
                    url = f"licences.html?req={found[1]}"
            elif kind == "declined":
                what, icon = ("Said no to renewal" if "said no to renewal" in text else "Said no to full access"), "no"
            elif kind == "denied":
                what, icon = "You denied the request", "no"
            elif kind == "signup":
                what = "Started a trial"
            elif kind == "removal":
                if "removed by the owner" in text:
                    continue
                what = "Asks to be removed"
            else:                                               # wish: the words are kept after the organisation's name
                what = text[len(org) + 1:] if org and text.startswith(org + " ") else text
                what = what[:1].upper() + what[1:]
                if " a " in what[:12] and what.endswith("key."):
                    url = "keys.html"
                what = what.rstrip(".")
            out.append({"ts": r["ts"], "kind": "ask", "icon": icon, "organization": org, "text": f"{what} · {pshort(product)}", "url": url})
            if len(out) >= limit:
                break
    return out


def watch_states(now: int | None = None) -> None:
    """Looks at every licence, so a trial or a paid period that ran out is noted and mailed to the master even when nobody opens the app or Master."""
    now = int(now if now is not None else time.time())
    with _db(immediate=True) as c:
        for lic in c.execute("SELECT l.*, o.name AS org_name FROM licenses l JOIN orgs o ON o.id=l.org_id WHERE l.removed IS NULL AND l.setup != 'pending'").fetchall():
            vip.settle(c, lic["org_id"], now)
            lic = c.execute("SELECT l.*, o.name AS org_name FROM licenses l JOIN orgs o ON o.id=l.org_id WHERE l.org_id=?", (lic["org_id"],)).fetchone()
            state, reason = compute(lic, now)
            _observe(c, lic, lic["org_id"], lic["org_name"], state, reason, now)


def _grant(c, org_id: str, lic, plan: str, now: int) -> int:
    """Gives more time, added to what is left so no day is lost. Returns the new end."""
    base = max(now, lic["paid_until"] or 0, lic["trial_ends"] or 0)
    days, per = PLANS[plan]
    end = base + (config.TRIAL_DAYS if days is None else days) * DAY
    upd = {"trial_ends": end, "paid_until": None, "next_charge": None} if days is None else {"paid_until": end, "trial_ends": None, "next_charge": end, "price_period": per}
    upd["suspended"] = 0
    if lic["price_period"] == "once":                        # a one time use is capped at one analysis: more time comes with the ordinary caps
        upd.update(zip(("limit_week", "limit_month", "limit_year"), config.DEFAULT_LIMITS))
    c.execute("UPDATE licenses SET " + ", ".join(f"{k}=?" for k in upd) + " WHERE org_id=?", (*upd.values(), org_id))
    return end


def _decide_renewal(h, c, me: str, b: dict, r, dec: str, now: int) -> None:
    rid, org_id, product = r["id"], r["renew_org"], product_of(r["product"])
    if dec == "deny":
        c.execute("UPDATE lic_requests SET status='denied', decided_ts=? WHERE id=?", (now, rid))
        store_audit(c, me, "lic.request_deny", org_id, rid)
        _event(c, "denied", org_id, f"{r['org_name']}: you denied the request. Request {rid}.", product=product)
        _customer(customer.request_denied, r["email"], r["org_name"], product)
        return h._json(200, {"request_id": rid, "status": "denied"})
    plan = b.get("plan")
    if plan not in RENEW_PLANS:
        raise ValueError("plan must be one of: " + ", ".join(RENEW_PLANS))
    lic = c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone()
    if not lic or lic["removed"]:
        return h._err(409, "This organisation was removed.")
    had = _until(lic, now) is not None
    end = _grant(c, org_id, lic, plan, now)
    c.execute("UPDATE lic_requests SET status='approved', decided_ts=?, org_id=? WHERE id=?", (now, org_id, rid))
    row = _org_row(c, org_id)
    _sync_org_status(c, org_id, row["state"])
    store_audit(c, me, "lic.request_approve", org_id, f"{rid}:{plan}")
    _event(c, "set", org_id, f"{row['org_name']}: access until {_date(end)}. Request {rid}.", None)
    _customer(customer.access_granted, r["email"], row["org_name"], product, _date(end), had)
    return h._json(200, {"request_id": rid, "status": "approved", "org_id": org_id, "until": end})


def _tell_access(c, org_id: str, before, now: int) -> None:
    """After an owner change: mails the contact when access was paused, opened or made longer. Anything else (caps, functions, price) sends nothing."""
    after = c.execute("SELECT * FROM licenses WHERE org_id=?", (org_id,)).fetchone()
    if not after or after["removed"] or after["setup"] == "pending":
        return
    paused = bool(after["suspended"] and not before["suspended"])
    old, end = _until(before, now), _until(after, now)
    longer = end is not None and (old is None or end - old > DAY // 2)
    if longer:                                               # a request that waits is answered by this change
        c.execute("UPDATE lic_requests SET status='approved', decided_ts=?, org_id=? WHERE renew_org=? AND status='pending'", (now, org_id, org_id))
    to = after["contact_email"]
    if not to or not (paused or longer):
        return
    name = c.execute("SELECT name FROM orgs WHERE id=?", (org_id,)).fetchone()["name"]
    if paused:
        _customer(customer.access_paused, to, name, product_of(after))
    else:
        _customer(customer.access_granted, to, name, product_of(after), _date(end), old is not None)


def send_trial_reminders(now: int | None = None) -> int:
    """Mails the contact of each organisation when a trial or a paid period is about to end, when it has ended and once more a week later. Returns how many were sent.
    Every mail carries the one-tap button. Paused, removed and not yet set-up organisations are left alone, and so is one whose request waits.
    What was sent is kept in lic_settings, so a restart never mails twice."""
    if not customer.enabled():
        return 0
    now = int(now if now is not None else time.time())
    sent = 0
    with _db(immediate=True) as c:
        rows = c.execute("SELECT l.org_id, l.trial_ends, l.paid_until, l.contact_email, l.product, o.name FROM licenses l JOIN orgs o ON o.id=l.org_id "
                         "WHERE (l.trial_ends IS NOT NULL OR l.paid_until IS NOT NULL) AND l.suspended=0 AND l.removed IS NULL AND l.removal_requested IS NULL AND l.setup != 'pending' AND o.plan != 'VIP' AND COALESCE(l.vip_until,0) < strftime('%s','now') AND l.contact_email != ''").fetchall()
        for r in rows:
            paid = r["paid_until"] is not None and (r["trial_ends"] is None or r["paid_until"] >= r["trial_ends"])
            end = r["paid_until"] if paid else r["trial_ends"]
            key = lambda kind: f"{'paid' if paid else 'trial'}mail:{r['org_id']}:{kind}:{end}"
            done = lambda kind: c.execute("SELECT value FROM lic_settings WHERE key=?", (key(kind),)).fetchone()
            left, kind = 0, ""
            if end > now:
                left = (end - now + DAY - 1) // DAY
                kind = "before" if left <= (REMIND_PAID_DAYS if paid else REMIND_BEFORE_DAYS) else ""
            elif now - end <= REMIND_AFTER_DAYS * DAY:
                first = done("after")
                if not first:
                    kind = "after"
                elif now - end >= REMIND_AGAIN_DAYS * DAY and now - int(first["value"]) >= (REMIND_AGAIN_DAYS - 1) * DAY:
                    kind = "again"
            if not kind or done(kind) or c.execute("SELECT 1 FROM lic_requests WHERE renew_org=? AND status='pending'", (r["org_id"],)).fetchone():
                continue
            if c.execute("SELECT 1 FROM lic_settings WHERE key=? AND value=?", ("declined:" + r["org_id"], str(end))).fetchone():
                continue
            product = r["product"] or "hermit"
            url = renew_link(c, r["org_id"], product, now)
            if customer.trial_reminder(r["contact_email"], r["name"], product, left, url, paid=paid, no_url=url + "&no=1"):
                c.execute("INSERT INTO lic_settings(key, value) VALUES(?,?)", (key(kind), str(now)))
                sent += 1
    return sent


# ---------- what asks for the owner: listed, marked done by hand, and mailed again until it is done
OWNER_REMIND_HOURS = 12                                  # an open item is mailed to the owner this often until it is marked done


def _need_items(c, now: int) -> list:
    """Everything that asks for the owner now: [{org_id, org_name, kind, token, text}]. A token names this one case (a request, an end date, a balance), so a new case is a new item."""
    out, arch, owners = [], {r["key"][9:] for r in c.execute("SELECT key FROM lic_settings WHERE key LIKE 'archived:%'").fetchall()}, owner_org_ids(c)
    names = {r["id"]: r["name"] for r in c.execute("SELECT id, name FROM orgs").fetchall()}
    for r in c.execute("SELECT id, org_id, renew_org, org_name FROM lic_requests WHERE status='pending' ORDER BY ts").fetchall():
        org = r["renew_org"] or r["org_id"]
        if org in arch:
            continue
        out.append({"org_id": org, "org_name": names.get(org) or r["org_name"], "kind": "request", "token": r["id"], "text": "A request waits for your answer"})
    soon = now + 3 * DAY                                  # only the licences that can ask for something are read in full
    cand = {r["org_id"] for r in c.execute("SELECT org_id FROM licenses WHERE removed IS NULL AND (setup='pending' OR removal_requested IS NOT NULL OR (trial_ends IS NOT NULL AND trial_ends<=?) OR (paid_until IS NOT NULL AND paid_until<=?))", (soon, soon)).fetchall()}
    cand |= {r["org_id"] for r in c.execute("SELECT DISTINCT org_id FROM lic_ledger").fetchall()}
    for org_id in sorted(cand & set(names)):
        if org_id in arch:
            continue
        row = _org_row(c, org_id, now)
        if not row or row.get("removed"):
            continue
        nm = row["org_name"]
        if row["state"] == "setup":
            out.append({"org_id": org_id, "org_name": nm, "kind": "setup", "token": "setup", "text": "Waiting for set-up"})
        end = row["paid_until"] if row["state"] == "active" else row["trial_ends"]
        left = math.ceil((end - now) / DAY) if end else None
        if org_id not in owners and ((row["state"] in ("trial", "active") and left is not None and left <= 3) or (row["state"] == "locked" and row["reason"] in ("trial_ended", "payment_overdue"))):
            out.append({"org_id": org_id, "org_name": nm, "kind": "ending", "token": str(end or 0), "text": "Ends in %d day%s" % (left, "" if left == 1 else "s") if left is not None and left > 0 else "Time has ended"})
        if row["balance_cents"] > 0:
            out.append({"org_id": org_id, "org_name": nm, "kind": "unpaid", "token": str(row["balance_cents"]), "text": "Unpaid: " + _money(row["balance_cents"], row["currency"])})
        if row["removal_requested"]:
            out.append({"org_id": org_id, "org_name": nm, "kind": "removal", "token": str(row["removal_requested"]), "text": "Asks to be removed"})
    try:                                                   # the key requests live in the same database: read them on this connection (another one would wait for this write lock)
        import keys
        for k in c.execute("SELECT r.id, r.org_id, r.source, o.name AS org_name FROM key_requests r JOIN orgs o ON o.id=r.org_id WHERE r.status='pending'").fetchall():
            if k["org_id"] not in arch:
                out.append({"org_id": k["org_id"], "org_name": k["org_name"], "kind": "keyreq", "token": k["id"], "text": "Asks for " + keys.LABEL.get(k["source"], k["source"])})
    except Exception:
        log.exception("key requests for the needs list")
    done = {r["key"] for r in c.execute("SELECT key FROM lic_settings WHERE key LIKE 'needdone:%'").fetchall()}
    return [n for n in out if _need_key("needdone", n) not in done]


def _need_key(prefix: str, n: dict) -> str:
    return f"{prefix}:{n['org_id'] or '-'}:{n['kind']}:{n['token']}"


def send_owner_reminders(now: int | None = None) -> int:
    """One mail to the owner that lists every open item that is due, and again every OWNER_REMIND_HOURS until each is marked done. Returns how many items it listed."""
    now = int(now if now is not None else time.time())
    with _db(immediate=True) as c:
        due = []
        for n in _need_items(c, now):
            last = c.execute("SELECT value FROM lic_settings WHERE key=?", (_need_key("needmail", n),)).fetchone()
            if not last or now - int(last["value"]) >= OWNER_REMIND_HOURS * 3600:
                due.append(n)
        if not due:
            return 0
        fields = [(n["org_name"] or "A new customer", n["text"]) for n in due][:40]
        word = "item waits" if len(due) == 1 else "items wait"
        _notify(f"Needs you: {len(due)} {word}", mail_html.text("Needs you", f"{len(due)} {word} for you. This mail comes again until each one is marked done.", fields, "Open Manage Access", f"{config.PUBLIC_URL}/#access"), "license_needs",
                mail_html.render("hermit", "Needs you", f"{len(due)} {word} for you. This mail comes again until each one is marked done.", fields, "Open Manage Access", f"{config.PUBLIC_URL}/#access"))
        for n in due:
            c.execute("INSERT OR REPLACE INTO lic_settings(key, value) VALUES(?,?)", (_need_key("needmail", n), str(now)))
        return len(due)



def start_trial_reminders(every: int = 3600) -> threading.Thread:
    """Once an hour: note what ran out (and mail the master), send the customer reminders that are due, and send again the master's mails that did not go through."""
    def loop():
        while True:
            for name, job in (("licence watch", watch_states), ("trial reminders", send_trial_reminders), ("owner reminders", send_owner_reminders), ("owner mail retry", lambda: mailer.retry_failed(config.MASTER_EMAIL))):
                try:
                    n = job()
                    if n:
                        log.info("%s: %s", name, n)
                except Exception:
                    log.exception("%s failed", name)
            time.sleep(every)
    t = threading.Thread(target=loop, daemon=True, name="trial-reminders")
    t.start()
    return t
