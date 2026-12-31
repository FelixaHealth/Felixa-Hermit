"""Routes of the Asclepios practice page, under /api/asclepios/. The owner adds invented chats, chooses the raters, sets the limits and reads the results;
a chosen rater rates and sees only their own answers. Sign-in and the same-origin check happen in server.py."""
from __future__ import annotations
import re
from urllib.parse import parse_qs, urlsplit
import store, teach_store as T
import asclepios_join as J, asclepios_store as A

MAX_BODY = 512 * 1024
EMAIL = re.compile(r"[^@\s]{1,64}@[^@\s]{1,200}\.[^@\s.]{2,}")


def can_rate(who) -> bool:
    return bool(who) and (who[1] or (who[0].lower() in A.raters() and T.is_teacher(who[0])) or bool(A.spaces_of(who[0])))


def _state(who) -> dict:
    return {"owner": who[1], "rater_id": T.rater_id(who[0]), "limits": A.limits(), "waiting": A.waiting_topics(who[0]), **A.progress(who[0])}


def _admin() -> dict:
    chosen, seen = A.raters(), set(A.rated())
    lab = set(T.teachers())
    return {"chats": A.labelled(), "projects": A.projects(),
            "people": [{"email": e, "rater_id": T.rater_id(e), "on": e in chosen, "rated": e in seen, "owner": bool((store.get_owner(e) or {"is_owner": 0})["is_owner"])} for e in sorted(lab | chosen | seen)],
            "limits": A.limits(), "ranges": {k: v[1:] for k, v in A.LIMITS.items()}}


def _email(rid: str) -> str:
    hit = next((e for e, r in T.rid_map().items() if r == rid), None)
    if not hit:
        raise LookupError("no such rater")
    return hit


def get(h, p: str, who) -> bool:
    if not can_rate(who):
        h._err(404, "Not found"); return True
    q = {k: v[0] for k, v in parse_qs(urlsplit(h.path).query).items()}
    try:
        if p == "/api/asclepios/state":
            J.accepted(who[0])                                       # a person who signs in as usual accepts by opening the page
            h._json(200, _state(who)); return True
        if p == "/api/asclepios/next":
            h._json(200, {"item": A.next_item(who[0])}); return True
        if p == "/api/asclepios/previous":
            h._json(200, {"item": A.previous_item(who[0], int(q.get("chat", 0)), int(q.get("n", 0)))}); return True
        if p == "/api/asclepios/chat":
            h._json(200, {"chat": A.locked_chat(who[0], int(q.get("id", 0)))}); return True
        if not who[1]:
            h._err(404, "Not found"); return True
        if p == "/api/asclepios/admin":
            h._json(200, _admin()); return True
        if p == "/api/asclepios/calendar":
            h._json(200, {"sittings": [{**x, "rater_id": T.rater_id(x["email"])} for x in A.sittings()]}); return True
        if p == "/api/asclepios/results":
            h._json(200, A.results(_email(q.get("a", "")), _email(q.get("b", "")))); return True
    except LookupError:
        h._err(404, "Not found"); return True
    except ValueError:
        h._err(400, "Bad request"); return True
    return False


def post(h, p: str, who) -> bool:
    if not can_rate(who):
        h._err(404, "Not found"); return True
    owner_only = p in ("/api/asclepios/chats", "/api/asclepios/chats/delete", "/api/asclepios/chats/practice", "/api/asclepios/chats/labels", "/api/asclepios/projects", "/api/asclepios/projects/delete", "/api/asclepios/projects/topic", "/api/asclepios/invite", "/api/asclepios/uninvite", "/api/asclepios/raters", "/api/asclepios/limits", "/api/asclepios/agreed")
    if owner_only and not who[1]:
        h._err(403, "Only the owner can do this"); return True
    try:
        b = h._body(limit=MAX_BODY)
        if p == "/api/asclepios/step1":
            A.save_step1(who[0], int(b.get("chat")), int(b.get("n")), b.get("codes"), b.get("note"), bool(b.get("unsure")), int(b.get("secs") or 0))
        elif p == "/api/asclepios/lock":
            A.lock(who[0])
        elif p == "/api/asclepios/chats":
            if b.get("invented") is not True:
                raise ValueError("Tick the box: invented chats only")
            A.add_chat(b.get("title") or "", b.get("text") or "", b.get("project"), b.get("day"), b.get("kind"), b.get("env"))
            store.audit(who[0], "asclepios.chat.add", None, "")
        elif p == "/api/asclepios/chats/labels":
            A.label_chat(int(b.get("id")), b.get("project"), b.get("day"), b.get("kind"), b.get("env"))
        elif p == "/api/asclepios/projects":
            A.add_project(b.get("name"), b.get("topic"))
        elif p == "/api/asclepios/projects/topic":
            A.set_topic(int(b.get("id")), b.get("topic"))
        elif p in ("/api/asclepios/invite", "/api/asclepios/uninvite"):
            email = str(b.get("email") or "").strip().lower()
            if not EMAIL.fullmatch(email):
                raise ValueError("That e-mail address is not valid")
            if p.endswith("uninvite"):
                J.uninvite(int(b.get("id")), email); store.audit(who[0], "asclepios.uninvite", None, email)
            else:
                out = J.invite(int(b.get("id")), email, who[0]); store.audit(who[0], "asclepios.invite", None, email)
                h._json(200, out); return True
        elif p == "/api/asclepios/projects/delete":
            A.delete_project(int(b.get("id")))
        elif p == "/api/asclepios/chats/delete":
            A.delete_chat(int(b.get("id")))
            store.audit(who[0], "asclepios.chat.delete", None, str(b.get("id")))
        elif p == "/api/asclepios/chats/practice":
            A.add_practice()
        elif p == "/api/asclepios/raters":
            email = str(b.get("email") or "").strip().lower()
            if b.get("on") is True and not T.is_teacher(email):
                raise ValueError("Invite this person to the Training Lab first")
            A.set_rater(email, b.get("on") is True)
            store.audit(who[0], "asclepios.rater", None, f"{email} {b.get('on') is True}")
        elif p == "/api/asclepios/limits":
            A.set_limit(str(b.get("key")), b.get("value"))
        elif p == "/api/asclepios/agreed":
            A.agree(_email(str(b.get("a"))), _email(str(b.get("b"))), int(b.get("chat")), int(b.get("n")), str(b.get("code")), str(b.get("value") or ""), b.get("note") or "")
        else:
            h._err(404, "Not found"); return True
    except LookupError:
        h._err(404, "Not found"); return True
    except ValueError as e:
        h._err(400, str(e)); return True
    except TypeError:
        h._err(400, "Bad request"); return True
    h._json(200, {"ok": True}); return True
