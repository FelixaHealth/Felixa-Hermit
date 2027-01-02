"""Routes of the Asclepios practice page, under /api/asclepios/. The owner adds invented chats, invites the raters, sets the limits and reads the results;
an invited rater rates and sees only their own answers. Sign-in and the same-origin check happen in server.py."""
from __future__ import annotations
import re
from urllib.parse import parse_qs, urlsplit, unquote
import store, teach_store as T
import asclepios_clusters as C, asclepios_import as F, asclepios_datasets as D, asclepios_demo as M, asclepios_join as J, asclepios_store as A, asclepios_team as W, asclepios_train as R
import config, contribute, mailout, teach_routes as TR

MAX_BODY = 512 * 1024
EMAIL = re.compile(r"[^@\s]{1,64}@[^@\s]{1,200}\.[^@\s.]{2,}")


SYNCS = tuple("/api/asclepios/" + x for x in ("lock", "agreed", "limits", "projects/delete", "chats/delete", "chats/labels", "projects/topic", "projects/set", "projects/signals", "projects/part", "sets/question", "sets/question/delete", "datasets/delete", "projects/train"))  # what can change what training holds


def can_rate(who) -> bool:
    return bool(who) and (who[1] or bool(A.spaces_of(who[0]) or W.roles(who[0])))


def _state(who) -> dict:
    return {"owner": who[1], "team": {} if who[1] else W.roles(who[0]), "rater_id": T.rater_id(who[0]), "limits": A.limits(), "waiting": A.waiting_topics(who[0]), "clusters": C.waiting(who[0]), **A.progress(who[0])}


def _admin() -> dict:
    A.seed()
    if A.prune_app():
        R.sync()
    people = sorted({e for p in A.projects() for e in p["raters"]} | set(A.rated()))
    sent = T.research_counts()
    cut, spans, own = C.setups(), C.ranges(), M.setups()
    return {"chats": [{**x, "clusters": spans.get(x["id"], "")} for x in A.labelled()], "clusterDefault": C.DEFAULT, "shared": _shared_chats(), "demoStandard": M.STANDARD, "projects": A.ordered("projects", [{**p, "cluster": cut.get(p["id"]), "patterned": C.started(p["id"]), "demo": own.get(p["id"]), "asked": p["questions"], "questions": len(p["questions"]), "sent": sent.get(p["id"], 0)} for p in A.projects()]),
            "sets": A.ordered("sets", A.sets()), "scenarios": A.scenarios(), "notes": A.scenario_notes(), "locks": A.locks(), "counts": A.counts(),
            "people": [{"email": e, "rater_id": T.rater_id(e), "rated": e in set(A.rated())} for e in people],
            "limits": A.limits(), "apps": A.apps_waiting(), "ranges": {k: v[1:] for k, v in A.LIMITS.items()}}


def _team(pid: int, email: str, owner: bool) -> dict:
    return {"members": W.members(pid) if owner else [], "notes": W.notes(pid, email, owner)}


def _team_admin(email: str) -> dict:
    """What a collaborator's screen is made of: their own projects and nothing of any other."""
    mine = W.roles(email)
    full = _admin()
    projects = [{**p, "team": _team(p["id"], email, False)} for p in full["projects"] if p["id"] in mine and p["kind"] != "finetune"]
    ids = {p["id"] for p in projects}
    chats = [x for x in full["chats"] if x["project"] in ids]
    raters = {e for p in projects for e in p["raters"]}
    return {**full, "projects": projects, "chats": chats, "shared": {}, "apps": 0, "counts": {k: v for k, v in full["counts"].items() if k in ids},
            "ranges": full["ranges"], "people": [x for x in full["people"] if x["email"] in raters]}


def _team_get(h, p: str, q: dict, email: str) -> bool:
    mine = W.roles(email)
    if p == "/api/asclepios/admin":
        h._json(200, _team_admin(email)); return True
    if p == "/api/asclepios/calendar":
        h._json(200, {"sittings": []}); return True
    space = int(q["space"]) if q.get("space") else None
    if space not in mine:
        h._err(404, "Not found"); return True
    if p == "/api/asclepios/raters":
        h._json(200, {"people": [{**x, "rater_id": T.rater_id(x["email"]), "old": False, "answered": 0, "unsent": ""} for x in A.raters(space)]}); return True
    if p == "/api/asclepios/results":
        a, b = _email(q.get("a", "")), _email(q.get("b", ""))
        h._json(200, {**A.results(a, b, space), "pattern": C.agreement(a, b, space)}); return True
    h._err(404, "Not found"); return True


def _team_may(email: str, p: str, b: dict) -> bool:
    """Whether a collaborator with full access to the project may do this to it."""
    full = {pid for pid, role in W.roles(email).items() if role == "full"}
    name = p.removeprefix("/api/asclepios/")
    if name in ("projects/play", "projects/set", "projects/signals", "projects/part", "projects/scenario", "projects/cluster", "projects/demo", "clusters/make", "invite", "uninvite"):
        return b.get("id") in full
    if name == "chats":
        return b.get("project") in full
    if name == "clusters/chat":
        return A.project_of(int(b.get("chat") or 0)) in full
    if name == "chats/delete":
        return A.project_of(int(b.get("id") or 0)) in full
    if name == "chats/labels":
        here = A.project_of(int(b.get("id") or 0))
        return here in full and b.get("project") == here
    return False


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
            pid = int(q["project"]) if q.get("project") else None
            item = C.next_item(who[0], pid) or A.next_item(who[0], pid)
            if item and not who[1]:                              # an invited rater passes the practice check first, each sitting
                item = M.next_card(who[0], A.project_of(item["chat"])) or item
            h._json(200, {"item": item}); return True
        if p == "/api/asclepios/previous":
            h._json(200, {"item": A.previous_item(who[0], int(q.get("chat", 0)), int(q.get("n", 0)))}); return True
        if p == "/api/asclepios/chat":
            h._json(200, {"chat": A.locked_chat(who[0], int(q.get("id", 0)))}); return True
        if not who[1] and W.roles(who[0]):
            return _team_get(h, p, q, who[0])
        if not who[1]:
            h._err(404, "Not found"); return True
        if p == "/api/asclepios/datasets/search":
            h._json(200, {"found": D.search(q.get("q", ""))}); return True
        if p == "/api/asclepios/raters":
            h._json(200, {"people": _people(int(q["space"]) if q.get("space") else None)}); return True
        if p == "/api/asclepios/admin":
            data = _admin(); data["projects"] = [{**x, "team": _team(x["id"], who[0], True)} for x in data["projects"]]; h._json(200, data); return True
        if p == "/api/asclepios/calendar":
            h._json(200, {"sittings": [{**x, "rater_id": T.rater_id(x["email"])} for x in A.sittings()]}); return True
        if p == "/api/asclepios/results":
            a, b, sp = _email(q.get("a", "")), _email(q.get("b", "")), int(q["space"]) if q.get("space") else None
            h._json(200, {**A.results(a, b, sp), "pattern": C.agreement(a, b, sp)}); return True
    except LookupError:
        h._err(404, "Not found"); return True
    except ValueError as e:
        h._err(400, str(e) if p == "/api/asclepios/datasets/search" else "Bad request"); return True
    return False


MAX_FILE = 25 * 1024 * 1024


def _file(h, who) -> bool:
    """The owner adds a chat export: the body is the file, X-Filename its name, ?real=1 for real chats, which go into training only."""
    if not who[1]:
        h._err(403, "Only the owner can do this"); return True
    if not h._same_origin() or "application/octet-stream" not in (h.headers.get("Content-Type") or ""):
        h._err(400, "Bad request"); return True
    n = int(h.headers.get("Content-Length") or 0)
    if not 0 < n <= MAX_FILE:
        h._err(413, "The file is empty or larger than 25 MB"); return True
    real = parse_qs(urlsplit(h.path).query).get("real", ["0"])[0] == "1"
    name = unquote(h.headers.get("X-Filename") or "chat.txt")[:120]
    try:
        added = F.bring(name, h.rfile.read(n), real)
    except ValueError as e:
        h._err(400, str(e)); return True
    store.audit(who[0], "asclepios.file", None, f"{added} chats, {'real' if real else 'invented'}")
    h._json(200, {"added": added}); return True


def _people(space) -> list:
    """The rater list: the study's people, or everyone, with the raters of the earlier queue and any invitation still waiting to be sent."""
    people = A.raters(space)
    old = {t["email"]: t for t in TR.rater_screen() if t.get("status") != "removed"}
    if space is None:
        have = {x["email"] for x in people}
        people += [{"email": e, "name": "", "projects": [], "play": [], "rated": 0, "secs": 0, "sittings": [], "notes": []}
                   for e in old if e not in have and not (store.get_owner(e) or {"is_owner": 0})["is_owner"]]
    waiting = {}
    for m in reversed(mailout.list_outbox()):
        if m.get("kind") == "invite":
            waiting[str(m.get("to", "")).lower()] = m.get("body", "")
    return [{**x, "rater_id": T.rater_id(x["email"]), "old": x["email"] in old, "answered": (old.get(x["email"]) or {}).get("answered", 0), "unsent": waiting.get(x["email"], "")} for x in people]


def _new_link(email: str, by: str) -> dict:
    """A fresh way in for someone who is locked out. For an account with a password it resets the password and authenticator."""
    u = store.get_owner(email)
    if u and u["is_owner"]:
        raise LookupError("no such rater")
    spaces = sorted(A.spaces_of(email))
    if spaces and J.simple(email):
        return J.invite(spaces[0], email, by)
    if u and T.is_teacher(email):
        link = TR.new_link(email)
        out = TR._invite_mail(email, link)
        return {"mail": out.get("emailed"), **({} if out.get("emailed") == "sent" else {"link": config.PUBLIC_URL + link})}
    if spaces:
        return J.invite(spaces[0], email, by)
    raise LookupError("no such rater")


def _shared_chats() -> dict:
    """For the chats people shared from Hermit: when each one's sharer agreed, and what still waits to be read."""
    if not config.CONTRIBUTE:
        return {}
    data = contribute.contributors()
    by = {x["install_id"]: x for x in data["installs"]}
    with contribute._db() as c:
        items = {r["item_id"]: by.get(r["install_id"]) for r in c.execute("SELECT item_id, install_id FROM contrib_items")}
    with A.db() as c:
        chats = {r["id"]: r["app"] for r in c.execute("SELECT id, app FROM chats WHERE app!=''")}
    return {"consent": {cid: {"at": items[item]["consented_at"], "terms": items[item]["terms_version"]} for cid, item in chats.items() if items.get(item)},
            "inbox": data["inbox"], "key": bool(config.CONTRIB_WORKER == "pull" and config.WORKER_KEY)}


def post(h, p: str, who) -> bool:
    if not can_rate(who):
        h._err(404, "Not found"); return True
    owner_only = p in ("/api/asclepios/chats", "/api/asclepios/chats/delete", "/api/asclepios/chats/practice", "/api/asclepios/chats/labels", "/api/asclepios/projects", "/api/asclepios/projects/delete", "/api/asclepios/projects/topic", "/api/asclepios/projects/train", "/api/asclepios/projects/play", "/api/asclepios/projects/set", "/api/asclepios/projects/signals", "/api/asclepios/projects/lock", "/api/asclepios/projects/part", "/api/asclepios/sets/lock", "/api/asclepios/projects/scenario", "/api/asclepios/scenarios", "/api/asclepios/scenarios/describe", "/api/asclepios/order", "/api/asclepios/sets/order", "/api/asclepios/datasets", "/api/asclepios/datasets/delete", "/api/asclepios/apps", "/api/asclepios/sets", "/api/asclepios/sets/delete", "/api/asclepios/sets/question", "/api/asclepios/sets/move", "/api/asclepios/sets/question/delete", "/api/asclepios/invite", "/api/asclepios/uninvite", "/api/asclepios/limits", "/api/asclepios/agreed", "/api/asclepios/projects/cluster", "/api/asclepios/clusters/make", "/api/asclepios/clusters/chat", "/api/asclepios/projects/demo", "/api/asclepios/raters/link")
    owner_only = owner_only or p.startswith("/api/asclepios/team/")
    if p == "/api/asclepios/file":
        return _file(h, who)
    try:
        b = h._body(limit=MAX_BODY)
        if p.startswith("/api/asclepios/note"):                      # every collaborator, and the owner, on a project of their own
            pid = int(b.get("project"))
            if not who[1] and pid not in W.roles(who[0]):
                h._err(404, "Not found"); return True
            if p == "/api/asclepios/note":
                W.add_note(pid, who[0], who[1], b.get("text"))
            elif p == "/api/asclepios/note/delete":
                W.delete_note(pid, int(b.get("id")), who[0], who[1])
            elif p == "/api/asclepios/note/share" and who[1]:
                W.share(pid, int(b.get("id")), b.get("on") is True)
            else:
                h._err(404, "Not found"); return True
            h._json(200, {"ok": True}); return True
        if owner_only and not who[1] and not _team_may(who[0], p, b):
            h._err(403, "Only the owner can do this"); return True
        if p.startswith("/api/asclepios/team/"):
            email = str(b.get("email") or "").strip().lower()
            if not EMAIL.fullmatch(email):
                raise ValueError("That e-mail address is not valid")
            if p.endswith("/add"):
                out = J.invite(int(b.get("id")), email, who[0], str(b.get("role")), str(b.get("name") or ""))
                store.audit(who[0], "asclepios.team.add", None, f"{email} {b.get('role')}"); h._json(200, out); return True
            if p.endswith("/role"):
                W.set_role(int(b.get("id")), email, str(b.get("role")))
            elif p.endswith("/remove"):
                J.remove_collaborator(int(b.get("id")), email)
            else:
                h._err(404, "Not found"); return True
            store.audit(who[0], "asclepios.team.change", None, email); h._json(200, {"ok": True}); return True
        if p == "/api/asclepios/step1":
            A.save_step1(who[0], int(b.get("chat")), int(b.get("n")), b.get("codes"), b.get("note"), bool(b.get("unsure")), int(b.get("secs") or 0))
            if A.project_of(int(b.get("chat"))) in A.solo_projects():
                R.sync()
        elif p == "/api/asclepios/demo":
            h._json(200, M.answer(who[0], int(b.get("project")), str(b.get("card")), str(b.get("value")))); return True
        elif p == "/api/asclepios/projects/demo":
            M.configure(int(b.get("id")), b.get("cards"))
        elif p == "/api/asclepios/step2/open":
            C.open_chat(who[0], int(b.get("chat")))
        elif p == "/api/asclepios/step2":
            C.save(who[0], int(b.get("chat")), int(b.get("first")), int(b.get("last")), str(b.get("pattern") or ""), b.get("note"), int(b.get("secs") or 0))
        elif p == "/api/asclepios/projects/cluster":
            C.configure(int(b.get("id")), b.get("setup"))
            store.audit(who[0], "asclepios.cluster.setup", None, str(b.get("id")))
        elif p == "/api/asclepios/clusters/make":
            C.make(int(b.get("id")))
        elif p == "/api/asclepios/clusters/chat":
            C.set_ranges(int(b.get("chat")), b.get("ranges"))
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
        elif p == "/api/asclepios/datasets":
            D.connect(str(b.get("id")))
            store.audit(who[0], "asclepios.dataset.connect", None, str(b.get("id"))[:200])
        elif p == "/api/asclepios/datasets/delete":
            A.delete_dataset(int(b.get("id")))
            store.audit(who[0], "asclepios.dataset.delete", None, str(b.get("id")))
        elif p == "/api/asclepios/projects/set":
            A.choose_set(int(b.get("id")), int(b.get("set")))
        elif p == "/api/asclepios/projects/signals":
            A.choose_signals(int(b.get("id")), b.get("ids"))
        elif p == "/api/asclepios/projects/lock":
            A.lock_project(int(b.get("id")), bool(b.get("on")))
        elif p == "/api/asclepios/projects/part":
            A.set_part(int(b.get("id")), int(b.get("set")), bool(b.get("on")))
        elif p == "/api/asclepios/sets/lock":
            A.set_lock(str(b.get("key")), bool(b.get("on")))
        elif p == "/api/asclepios/projects/scenario":
            A.set_scenario(int(b.get("id")), str(b.get("name") or ""))
        elif p == "/api/asclepios/scenarios":
            A.set_scenarios(b.get("names"))
        elif p == "/api/asclepios/scenarios/describe":
            A.describe_scenario(str(b.get("name") or ""), b.get("text"))
        elif p == "/api/asclepios/order":
            A.set_order(str(b.get("list")), b.get("ids"))
        elif p == "/api/asclepios/sets/order":
            A.order_questions(int(b.get("id")), b.get("keys"))
        elif p == "/api/asclepios/sets":
            sid = A.add_set(b.get("name"), b.get("topic"), None if b.get("copy") is None else int(b.get("copy")))
            h._json(200, {"id": sid}); return True
        elif p == "/api/asclepios/sets/delete":
            A.delete_set(int(b.get("id")))
        elif p == "/api/asclepios/sets/question":
            A.save_question(int(b.get("id")), str(b.get("key") or ""), b.get("q"), b.get("def"), b.get("name") or "")
        elif p == "/api/asclepios/sets/move":
            A.move_question(int(b.get("id")), str(b.get("key")), int(b.get("step")))
        elif p == "/api/asclepios/sets/question/delete":
            A.delete_question(int(b.get("id")), str(b.get("key")))
        elif p == "/api/asclepios/projects/play":
            A.set_play(int(b.get("id")), b.get("on") is True)
        elif p == "/api/asclepios/apps":
            store.audit(who[0], "asclepios.apps.add", None, str(A.add_apps()))
        elif p == "/api/asclepios/projects/train":
            A.set_train(int(b.get("id")), b.get("on") is True, b.get("consent"))
            store.audit(who[0], "asclepios.train." + ("on" if b.get("on") is True else "off"), None, str(b.get("id")))
        elif p in ("/api/asclepios/invite", "/api/asclepios/uninvite"):
            email = str(b.get("email") or "").strip().lower()
            if not EMAIL.fullmatch(email):
                raise ValueError("That e-mail address is not valid")
            if p.endswith("uninvite"):
                J.uninvite(int(b.get("id")), email); store.audit(who[0], "asclepios.uninvite", None, email)
            elif A.space(int(b.get("id")))["source"] in A.SOLO:
                raise ValueError("Only you can rate real chats")
            else:
                out = J.invite(int(b.get("id")), email, who[0]); A.set_name(email, b.get("name")); store.audit(who[0], "asclepios.invite", None, email)
                h._json(200, out if who[1] else {"mail": out["mail"]}); return True      # a sign-in link is the owner's alone to pass on
        elif p == "/api/asclepios/raters/link":
            email = str(b.get("email") or "").strip().lower()
            out = _new_link(email, who[0]); store.audit(who[0], "asclepios.link", None, email)
            h._json(200, out); return True
        elif p == "/api/asclepios/projects/delete":
            pid = int(b.get("id")); space = A.space(pid)
            if space["kind"] != "finetune" and space["source"] not in A.SOLO:   # its people lose their way in with it
                for email in space["raters"]:
                    J.uninvite(pid, email)
                for m in W.members(pid):
                    J.remove_collaborator(pid, m["email"])
            A.delete_project(pid)
            store.audit(who[0], "asclepios.project.delete", None, str(pid))
        elif p == "/api/asclepios/chats/delete":
            A.delete_chat(int(b.get("id")))
            store.audit(who[0], "asclepios.chat.delete", None, str(b.get("id")))
        elif p == "/api/asclepios/chats/practice":
            A.add_practice()
        elif p == "/api/asclepios/limits":
            A.set_limit(str(b.get("key")), b.get("value"))
        elif p == "/api/asclepios/agreed":
            A.agree(_email(str(b.get("a"))), _email(str(b.get("b"))), int(b.get("chat")), int(b.get("n")), str(b.get("code")), str(b.get("value") or ""), b.get("note") or "")
        else:
            h._err(404, "Not found"); return True
        if p in SYNCS:
            R.sync()
    except LookupError:
        h._err(404, "Not found"); return True
    except ValueError as e:
        h._err(400, str(e)); return True
    except TypeError:
        h._err(400, "Bad request"); return True
    h._json(200, {"ok": True}); return True
