"""A client asks for a product (Phantom) it does not have yet.

The Hermit app shows the Phantom tab pale for an organization without Phantom. The tab offers "Request access". Master e-mails the owner once per
organization and product, until the owner switches the product on (or the request is cleared). Asking switches nothing on:
the owner decides in Master (Engine folder of the organization), or a purchase does, or the person types a code the owner gave them
(the "Have a code?" box of the same page: POST /api/gate/products/code, licensing.redeem_product_code).
"""
from __future__ import annotations
import contextlib, threading, time
import config, store
import mailout, mail_html

DDL = """CREATE TABLE IF NOT EXISTS product_requests(org_id TEXT NOT NULL REFERENCES orgs(id) ON DELETE CASCADE, product TEXT NOT NULL, ts INTEGER NOT NULL, who TEXT NOT NULL,
    PRIMARY KEY(org_id, product));"""
_READY: set = set()
_LOCK = threading.Lock()
LABEL = {"phantom": "Phantom", "hermit": "Hermit"}


@contextlib.contextmanager
def _Conn():
    with store.db() as c:
        if config.DB_PATH not in _READY:
            with _LOCK:
                if config.DB_PATH not in _READY:
                    c.executescript(DDL); c.commit(); _READY.add(config.DB_PATH)
        yield c


def status(org_id: str) -> dict:
    """What the Hermit app needs to draw its product tabs: which products the organization has, and which it already asked for."""
    have = {p: store.product_on(org_id, p) for p in ("hermit", "phantom")}
    with _Conn() as c:
        asked = {r["product"] for r in c.execute("SELECT product FROM product_requests WHERE org_id=?", (org_id,))}
    return {**have, "requested": {p: (p in asked and not have[p]) for p in have}}


def request(org_id: str, who: str, product: str) -> dict:
    if product not in LABEL: raise ValueError("unknown product")
    if store.product_on(org_id, product): return {"state": "ready"}                      # the organization has it: nothing to ask
    who = (who or "someone").strip()[:120]
    with _Conn() as c:
        org = c.execute("SELECT name FROM orgs WHERE id=?", (org_id,)).fetchone()
        if not org: raise ValueError("unknown organization")
        if c.execute("SELECT 1 FROM product_requests WHERE org_id=? AND product=?", (org_id, product)).fetchone(): return {"state": "requested"}   # already asked: no second mail
        c.execute("INSERT INTO product_requests(org_id,product,ts,who) VALUES(?,?,?,?)", (org_id, product, int(time.time()), who)); c.commit()
        name = org["name"]
    store.audit(who, "product.request", org_id, product)
    label = LABEL[product]
    import licensing                                                                                              # here, not above: licensing imports this module
    licensing.note("wish", org_id, f"{name} asks for access to {label}.", product)
    body = f"{who} in {name} asked for access to {label}.\n\nOpen Master, the organization's Engine folder, to switch {label} on for them."
    html = mail_html.render("hermit", f"{label} access request", f"{who} in {name} asked for access to {label}. Switch it on in the organization's Engine folder in Master.",
                            [("Who asked", who), ("Organisation", name), ("Product", label)], "Open Master", config.PUBLIC_URL)
    threading.Thread(target=lambda: mailout.send(config.MASTER_EMAIL, f"{label} request: {name}", body, "product_request", html=html), daemon=True).start()
    return {"state": "requested"}
