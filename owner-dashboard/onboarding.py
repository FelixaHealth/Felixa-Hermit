"""Where is each organization on the way from first contact to first paying read? Derived from what Hermit already knows: nothing is asked of the customer."""
import time
import store, mailer

STEPS = (
    ("created", "Organization created", "Create it in Felixa Master."),
    ("invited", "Admin invited", "Invite the customer's admin from the organization panel."),
    ("signed_in", "Admin signed in", "Waiting for the admin to open the invitation link and sign in."),
    ("workplace", "First workplace added", "Ask the admin to add a workplace (a guild, a school, a team)."),
    ("app", "App connected", "Waiting for the app to send its first message to Felixa Master."),
    ("first_read", "First chat read", "Waiting for the first chat to be read."),
    ("active", "Switched to Active", "Switch the organization from Trial to Active when they say yes."),
)

def steps(org_id):
    """The checklist: [{key, label, done, hint}] in order, with the first open step marked `next`."""
    with store.db() as c:
        o = c.execute("SELECT status FROM orgs WHERE id=?", (org_id,)).fetchone()
        if not o: return None
        admins = [r["email"] for r in c.execute("SELECT email FROM memberships WHERE org_id=? AND role='admin'", (org_id,))]
        pending = c.execute("SELECT 1 FROM invites WHERE org_id=? AND role='admin' AND expires>?", (org_id, int(time.time()))).fetchone() is not None
        signed = False
        if admins:
            ph = ",".join("?" * len(admins))
            signed = c.execute(f"SELECT 1 FROM audit WHERE action='login' AND actor IN ({ph}) LIMIT 1", admins).fetchone() is not None
        wps = c.execute("SELECT COUNT(*) n FROM workplaces WHERE org_id=?", (org_id,)).fetchone()["n"]
        app = c.execute("SELECT 1 FROM fleet f JOIN workplaces w ON w.id=f.workplace_id WHERE w.org_id=? LIMIT 1", (org_id,)).fetchone() is not None \
            or c.execute("SELECT 1 FROM events WHERE org_id=? LIMIT 1", (org_id,)).fetchone() is not None
        read = c.execute("SELECT 1 FROM stats s JOIN workplaces w ON w.id=s.workplace_id WHERE w.org_id=? LIMIT 1", (org_id,)).fetchone() is not None \
            or c.execute("SELECT 1 FROM usage u JOIN workplaces w ON w.id=u.workplace_id WHERE w.org_id=? AND u.service!='environment_search' LIMIT 1", (org_id,)).fetchone() is not None
    done = {"created": True, "invited": bool(admins) or pending, "signed_in": signed, "workplace": wps > 0, "app": app, "first_read": read, "active": o["status"] == "Active"}
    out, nxt = [], None
    for key, label, hint in STEPS:
        d = bool(done[key]); out.append({"key": key, "label": label, "done": d, "hint": hint, "next": False})
        if not d and nxt is None: nxt = out[-1]; nxt["next"] = True
    return out

def progress(org_id):
    s = steps(org_id)
    if s is None: return None
    n = sum(1 for x in s if x["done"]); nxt = next((x for x in s if x["next"]), None)
    return {"done": n, "total": len(s), "next": nxt["label"] if nxt else None}


DAY = 86400

def remind(org_id, actor, now=None):
    """E-mail every admin of the organization the next step. Refused when mail is off, when everything is done, or when one went out in the last day."""
    now = int(now or time.time()); p = progress(org_id)
    if p is None: return {"error": "Unknown organization", "code": 404}
    if not mailer.enabled(): return {"error": "E-mail is not set up on this server", "code": 409}
    if not p["next"]: return {"error": "Every step is done", "code": 409}
    with store.db() as c:
        o = c.execute("SELECT name FROM orgs WHERE id=?", (org_id,)).fetchone()
        last = c.execute("SELECT MAX(ts) t FROM audit WHERE action='mail.remind' AND org_id=?", (org_id,)).fetchone()["t"]
        admins = [r["email"] for r in c.execute("SELECT email FROM memberships WHERE org_id=? AND role='admin'", (org_id,))]
    if last and now - last < DAY: return {"error": "A reminder already went out in the last day", "code": 429}
    if not admins: return {"error": "No admin has joined yet: invite one first", "code": 409}
    sent = [e for e in admins if mailer.reminder(e, o["name"], p["next"], p["done"], p["total"])]
    if sent: store.audit(actor, "mail.remind", org_id, p["next"])
    return {"sent": len(sent), "of": len(admins), "next": p["next"]}

def stuck(min_age_days=3):
    """Organizations older than `min_age_days`, not finished, with an admin, that have not had a reminder in 7 days. For the daily job (`manage.py remind`)."""
    out = []; now = int(time.time())
    with store.db() as c:
        for o in c.execute("SELECT id, created, status FROM orgs").fetchall():
            if o["status"] == "Paused" or now - o["created"] < min_age_days * DAY: continue
            last = c.execute("SELECT MAX(ts) t FROM audit WHERE action='mail.remind' AND org_id=?", (o["id"],)).fetchone()["t"]
            if last and now - last < 7 * DAY: continue
            out.append(o["id"])
    return [i for i in out if (progress(i) or {}).get("next")]
