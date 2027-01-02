"""Felixa VIP: Hermit for one person, by the month. Record, transcript, folders and analysis (20 a month).

A VIP person is an ordinary Hermit organisation of one, marked plan 'VIP', so the sign-in, the codes, the limits and the recordings are the ones Hermit already has.
An organisation that already uses Hermit can have VIP as an add-on (licenses.vip_until): that only decides the microphone. A paid Hermit organisation has the microphone anyway.

Money is taken by Stripe, on Stripe's own page (HERMIT_VIP_PAY_URL, a Payment Link). Stripe tells this server about it at /api/stripe/webhook, signed with
HERMIT_STRIPE_WEBHOOK_SECRET; no card and no key of Stripe's API is ever here. Until both are set VIP is not on sale and nothing changes for anybody.
The owner can also add or extend VIP by hand in Master (a payment by e-Transfer, or a gift)."""
from __future__ import annotations
import hashlib, hmac, json, logging, os, time, urllib.parse

import config, mail_html, store

log = logging.getLogger("hermit")

PRICE_CENTS = 499                   # the default; the price in force is the one set in Master (store.get_settings)


def price_cents(c=None) -> int:
    try:
        return int(store.get_settings(c)["vip_cents"])
    except Exception:
        return PRICE_CENTS


def price_text(db=None) -> str:
    c, cur = price_cents(db), store.vip_currency(db)        # VIP is paid through one Stripe payment link: its currency is set here to match that link
    return ("US$%d.%02d" % (c // 100, c % 100)) if cur == "USD" else ("%d.%02d %s" % (c // 100, c % 100, cur))
MONTH_LIMIT = 20
MONTH_DAYS = 31
GRACE_DAYS = 3                      # a card that fails on the day of renewal is tried again before anything closes
TOLERANCE = 300                     # seconds between Stripe's signature and now
MAX_BODY = 512_000
ON = ("analysis", "upload", "results", "stage", "escalation", "toxic", "deescalation", "patternmap")


def pay_url() -> str:
    u = (os.environ.get("HERMIT_VIP_PAY_URL") or "").strip()
    return u if u.startswith("https://") else ""


def _secret() -> str:
    return (os.environ.get("HERMIT_STRIPE_WEBHOOK_SECRET") or "").strip()


def on_sale() -> bool:
    """A link to pay with and the means to hear that somebody paid: both, or VIP is not offered."""
    return bool(pay_url() and _secret())


def features() -> dict:
    return {k: k in ON for k in config.FEATURE_KEYS}


def app_link() -> str:
    return config.APP_LINK or "https://www.felixahealth.com/hermit/app/"


def vip_link() -> str:
    """Felixa VIP's own address, beside the Hermit app's: the website's second door to the same server (site/web/serve.py)."""
    u = app_link()
    return u[:u.index("/hermit/app")] + "/vip/" if "/hermit/app" in u else u


def buy(h) -> None:
    """GET /api/stripe/vip: the website's button. On to Stripe's page, or to the app when VIP is not on sale."""
    return h._send(302, b"", "text/plain", headers=[("Location", checkout_url() or vip_link())])


def public() -> dict:
    """What the website and the app may show."""
    return {"on_sale": on_sale(), "price": price_text(), "month_limit": MONTH_LIMIT, "pay_url": pay_url() if on_sale() else ""}


def is_vip(c, org_id: str) -> bool:
    r = c.execute("SELECT plan FROM orgs WHERE id=?", (org_id,)).fetchone()
    return bool(r and r["plan"] == "VIP")


def mic_allowed(c, lic, org_id: str, state: str, now: int) -> bool:
    """Who may record. Everybody until VIP is on sale. Then: VIP, a paid licence, an organisation the owner set to Active, and the owner's own organisation."""
    if not on_sale():
        return True
    if state == "active" or (lic["vip_until"] or 0) >= now:
        return True
    import licensing as L
    r = c.execute("SELECT name, status FROM orgs WHERE id=?", (org_id,)).fetchone()
    owner = L._owner_org_name("hermit").lower()
    return bool(r and (r["status"] == "Active" or r["name"].lower() == owner or org_id == owner))


def checkout_url(org_id: str = "", email: str = "") -> str:
    """Stripe's page for this organisation: what is paid there comes back with its id, and the address is already filled in."""
    u = pay_url() if on_sale() else ""
    q = {k: v for k, v in (("client_reference_id", org_id), ("prefilled_email", email)) if v}
    return u + (("&" if "?" in u else "?") + urllib.parse.urlencode(q) if u and q else "")


def plan_extra(c, lic, org_id: str, state: str, now: int) -> dict:
    """What the app needs on top of the plan: may this organisation record, is it a VIP one (its own colours), and where to buy."""
    can = mic_allowed(c, lic, org_id, state, now)
    out = {"record": can, "brand": "vip" if is_vip(c, org_id) else ""}
    if not can:
        out["vip"] = {"price": price_text(c), "month_limit": MONTH_LIMIT, "url": checkout_url(org_id, lic["contact_email"] or "")}
    return out


def _become(c, org_id: str, until: int) -> None:
    """The organisation becomes a VIP one: VIP's functions, 20 analyses a month, open until the paid month ends."""
    c.execute("UPDATE licenses SET features=?, limit_week=NULL, limit_month=?, limit_year=NULL, trial_ends=NULL, paid_until=?, vip_until=?, price_cents=?, price_period='month', currency=? WHERE org_id=?",
              (json.dumps(features()), MONTH_LIMIT, until, until, price_cents(c), store.vip_currency(c), org_id))
    c.execute("UPDATE orgs SET plan='VIP', status='Active' WHERE id=?", (org_id,))


def settle(c, org_id: str, now: int | None = None) -> None:
    """A trial organisation that bought VIP keeps its trial as it was; on the day the trial ends, VIP is what stays."""
    now = int(time.time()) if now is None else now
    r = c.execute("SELECT l.vip_until, l.trial_ends, l.paid_until, o.plan FROM licenses l JOIN orgs o ON o.id=l.org_id WHERE l.org_id=? AND l.removed IS NULL", (org_id,)).fetchone()
    if not r or r["plan"] == "VIP" or (r["vip_until"] or 0) < now:
        return
    if (r["trial_ends"] or 0) >= now or (r["paid_until"] or 0) >= now:
        return
    _become(c, org_id, r["vip_until"])


def leave(c, org_id: str) -> bool:
    """The owner gave a VIP person a full Hermit plan: an ordinary organisation again, all functions and the usual caps. A VIP month still running stays as the add-on."""
    if not is_vip(c, org_id):
        return False
    import licensing as L
    w, m, y = config.DEFAULT_LIMITS
    c.execute("UPDATE licenses SET features=?, limit_week=?, limit_month=?, limit_year=? WHERE org_id=?", (json.dumps(L.default_features(c, "hermit")), w, m, y, org_id))
    c.execute("UPDATE orgs SET plan='Trial' WHERE id=?", (org_id,))
    return True


def _find(c, email: str):
    """The Hermit licence this address already has, a VIP one first."""
    if not email:
        return None
    return c.execute("SELECT l.*, o.plan AS org_plan, o.name AS org_name FROM licenses l JOIN orgs o ON o.id=l.org_id "
                     "WHERE lower(l.contact_email)=? AND l.product='hermit' AND l.removed IS NULL ORDER BY o.plan='VIP' DESC, l.created LIMIT 1", (email,)).fetchone()


def grant(c, email: str, name: str, until: int, org_id: str | None = None) -> dict:
    """VIP for this person up to `until`; a later date already there is kept. Returns {org_id, new, addon, code, until}. The caller sends the mail with mail()."""
    import licensing as L
    now = int(time.time())
    L.ensure_license(org_id, c) if org_id else None
    lic = c.execute("SELECT l.*, o.plan AS org_plan, o.name AS org_name FROM licenses l JOIN orgs o ON o.id=l.org_id WHERE l.org_id=? AND l.product='hermit' AND l.removed IS NULL",
                    (org_id,)).fetchone() if org_id else None
    lic = lic or _find(c, email)
    if lic and lic["org_plan"] != "VIP":                       # they already use Hermit: VIP is the add-on
        first = (lic["vip_until"] or 0) < now
        until = max(until, lic["vip_until"] or 0)
        c.execute("UPDATE licenses SET vip_until=? WHERE org_id=?", (until, lic["org_id"]))
        settle(c, lic["org_id"], now)                            # an ended trial becomes VIP at once
        return {"org_id": lic["org_id"], "new": first, "addon": True, "code": None, "until": until}
    new = lic is None
    if new:
        who = (name or email.split("@")[0]).strip()[:60] or "Felixa VIP"
        oid = L._new_org(c, who, "US", "Personal", email, name[:60], plan="VIP")
        until = max(until, now)
        _become(c, oid, until)
    else:                                                       # a VIP person paying again: what the owner changed on their licence stays
        oid = lic["org_id"]
        until = max(until, lic["paid_until"] or 0)
        c.execute("UPDATE licenses SET paid_until=?, vip_until=?, trial_ends=NULL WHERE org_id=?", (until, until, oid))
        c.execute("UPDATE orgs SET status='Active' WHERE id=?", (oid,))
    c.execute("UPDATE licenses SET last_state='active' WHERE org_id=?", (oid,))
    code = L._make_code(c, oid, 5)[0] if new else None
    return {"org_id": oid, "new": new, "addon": False, "code": code, "until": until}


def mail(email: str, got: dict) -> None:
    """The welcome, once: a code to open the app with, or the word that the add-on is on. Renewals are Stripe's receipts."""
    import licensing as L
    if not got["new"]:
        return
    if got["addon"]:
        head, line, rows, button = "Felixa VIP is on", "The microphone is now part of your Hermit. Open the app and press the microphone button.", [], "Open the app"
    else:
        head, line = "Welcome to Felixa VIP", "Open the app, choose \u201cI have a code\u201d, enter the code below and choose a password."
        rows, button = [("Your code", got["code"]), ("Analyses a month", str(MONTH_LIMIT))], "Open Felixa VIP"
    link = app_link() if got["addon"] else vip_link().rstrip("/") + "/?join=1"      # a Hermit customer stays where they are
    L._mail(email, head, mail_html.text(head, line, rows, button, link), "vip_welcome", mail_html.to_customer(head, line, rows, button, link))


def _tell_owner(c, email: str, got: dict, how: str) -> None:
    import licensing as L
    if not got["new"]:
        return
    what = "added Felixa VIP" if got["addon"] else "joined Felixa VIP"
    L._event(c, "signup", got["org_id"], f"{email} {what} ({how}).", product="hermit")
    L._notify_form("signup", f"Felixa VIP: {email}", "hermit", "New Felixa VIP", f"{email} {what}.", [("E-mail", email), ("Paid with", how), ("Organisation ID", got["org_id"])],
                   "Open in Master", f"{config.PUBLIC_URL}/licences.html?org={got['org_id']}", "Since")


# ---- Stripe
def verify(body: bytes, header: str, now: int | None = None) -> bool:
    """Stripe-Signature: t=<time>,v1=<hex>. The hex is HMAC-SHA256 of "<time>.<body>" with the endpoint's signing secret."""
    key = _secret()
    parts = [p.split("=", 1) for p in str(header or "").split(",") if "=" in p]
    t = next((v for k, v in parts if k.strip() == "t"), "")
    if not key or not t.isdigit() or abs((int(time.time()) if now is None else now) - int(t)) > TOLERANCE:
        return False
    want = hmac.new(key.encode(), t.encode() + b"." + body, hashlib.sha256).hexdigest()
    return any(k.strip() == "v1" and hmac.compare_digest(want, v.strip()) for k, v in parts)


def _s(v, n: int = 200) -> str:
    return v.strip()[:n] if isinstance(v, str) else ""


def handle_event(event: dict) -> str:
    """One event from Stripe, taken once. Returns a short word for the log. The first month comes with the finished checkout, the later ones with the paid renewal invoice."""
    import licensing as L
    eid, kind = _s(event.get("id"), 100), _s(event.get("type"), 100)
    o = ((event.get("data") or {}).get("object") or {})
    if not eid or not isinstance(o, dict):
        return "ignored"
    now, after = int(time.time()), None
    with L._db(immediate=True) as c:
        if c.execute("SELECT 1 FROM vip_events WHERE id=?", (eid,)).fetchone():
            return "seen"
        c.execute("INSERT INTO vip_events(id, ts) VALUES(?,?)", (eid, now))
        out = "ignored"
        other = _s((o.get("metadata") or {}).get("felixa"), 20) not in ("", "vip")      # a later product of the same Stripe account says so in its metadata
        if kind == "checkout.session.completed" and not other and o.get("mode") == "subscription" and o.get("payment_status") in ("paid", "no_payment_required"):
            who = o.get("customer_details") or {}
            email = _s(who.get("email") or o.get("customer_email")).lower()
            if L.EMAIL.fullmatch(email):
                ref = _s(o.get("client_reference_id"), 80) or None            # set by the app: the organisation the person was signed in to
                if ref and not c.execute("SELECT 1 FROM orgs WHERE id=?", (ref,)).fetchone():
                    ref = None
                got = grant(c, email, _s(who.get("name"), 60), now + (MONTH_DAYS + GRACE_DAYS) * L.DAY, ref)
                c.execute("INSERT OR REPLACE INTO vip_subs(sub, org_id) VALUES(?,?)", (_s(o.get("subscription"), 100) or eid, got["org_id"]))
                _tell_owner(c, email, got, "card")
                after, out = (email, got), "granted"
        elif kind == "invoice.paid" and o.get("billing_reason") == "subscription_cycle":
            details = ((o.get("parent") or {}).get("subscription_details") or {})
            sub = _s(details.get("subscription") or o.get("subscription"), 100)
            r = c.execute("SELECT org_id FROM vip_subs WHERE sub=?", (sub,)).fetchone()
            ends = [(ln.get("period") or {}).get("end") for ln in ((o.get("lines") or {}).get("data") or []) if isinstance(ln, dict)]
            end = max([e for e in ends if isinstance(e, int)], default=now + MONTH_DAYS * L.DAY)
            email = _s(o.get("customer_email")).lower()
            if r:
                got = grant(c, email, _s(o.get("customer_name"), 60), end + GRACE_DAYS * L.DAY, r["org_id"])
                L._event(c, "payment", got["org_id"], f"Felixa VIP renewed: {email or got['org_id']}.", product="hermit")
                after, out = (email, got), "renewed"
        elif kind == "customer.subscription.deleted":
            r = c.execute("SELECT org_id FROM vip_subs WHERE sub=?", (_s(o.get("id"), 100),)).fetchone()
            if r:                                                             # nothing to close now: the paid time runs out by itself
                L._event(c, "declined", r["org_id"], "Felixa VIP was cancelled; it ends with the month already paid.", product="hermit")
                out = "cancelled"
    if after and L.EMAIL.fullmatch(after[0]):
        mail(*after)
    return out


def webhook(h) -> None:
    """POST /api/stripe/webhook. Only Stripe's signature opens it. A failure answers 500, so Stripe sends the event again."""
    def say(status, **d):
        return h._json(status, d)
    if not on_sale():
        return say(404, message="Not found")
    n = int(h.headers.get("Content-Length") or 0)
    if not 0 < n <= MAX_BODY:
        h.close_connection = True
        return say(413, message="Too large")
    body = h.rfile.read(n)
    if not verify(body, h.headers.get("Stripe-Signature")):
        return say(400, message="Bad signature")
    try:
        event = json.loads(body)
        out = handle_event(event) if isinstance(event, dict) else "ignored"
    except Exception as e:
        log.warning("stripe event failed: %s", type(e).__name__)
        return say(500, message="Try again")
    log.info("stripe event: %s", out)
    return say(200, ok=True)


# ---- Master, "Personal use"
def listing() -> dict:
    import licensing as L
    now = int(time.time())
    with L._db() as c:
        rows = c.execute("SELECT l.org_id, l.contact_email, l.vip_until, l.paid_until, l.suspended, o.plan, o.name FROM licenses l JOIN orgs o ON o.id=l.org_id "
                         "WHERE l.removed IS NULL AND (o.plan='VIP' OR l.vip_until IS NOT NULL) ORDER BY l.vip_until DESC").fetchall()
        people = []
        for r in rows:
            used = c.execute("SELECT COALESCE(SUM(n),0) FROM lic_use WHERE org_id=? AND ts>?", (r["org_id"], now - 30 * L.DAY)).fetchone()[0]
            people.append({"org_id": r["org_id"], "name": r["name"], "email": r["contact_email"], "until": r["vip_until"], "addon": r["plan"] != "VIP",
                           "on": (r["vip_until"] or 0) >= now and not r["suspended"], "used": used})
    return {**public(), "people": people, "webhook": f"{config.PUBLIC_URL}/api/stripe/webhook", "has_link": bool(pay_url()), "has_secret": bool(_secret())}


def add_by_hand(who: str, b: dict) -> tuple[int, dict]:
    """The owner adds or extends VIP: an e-Transfer arrived, or a gift. {email, name?, days?}"""
    import licensing as L
    email = _s(b.get("email")).lower()
    days = b.get("days", MONTH_DAYS)
    if not L.EMAIL.fullmatch(email) or isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= 3650:
        return 400, {"message": "Give a valid e-mail address and a number of days from 1 to 3650."}
    now = int(time.time())
    with L._db(immediate=True) as c:
        old = _find(c, email)
        start = max(now, ((old["vip_until"] if old else 0) or 0))           # days are added after what is left
        got = grant(c, email, _s(b.get("name"), 60), start + days * L.DAY)
        L.store_audit(c, who, "lic.vip", got["org_id"], f"{days} days")
        _tell_owner(c, email, got, "added in Master")
    mail(email, got)
    return 200, {"ok": True, "org_id": got["org_id"], "until": got["until"], "new": got["new"], "code": got["code"]}
