"""Where is each organization on the way from first contact to first paying read? Derived from what Hermit already knows: nothing is asked of the customer."""
import time
import store

STEPS = (
    ("created", "Organization created", "Create it in Hermit Master."),
    ("invited", "Admin invited", "Invite the customer's admin from the organization panel."),
    ("signed_in", "Admin signed in", "Waiting for the admin to open the invitation link and sign in."),
    ("workplace", "First workplace added", "Ask the admin to add a workplace (a guild, a school, a team)."),
    ("app", "App connected", "Waiting for the app to send its first message to Hermit Master."),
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
