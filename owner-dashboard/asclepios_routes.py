"""Routes of the Asclepios practice page, under /api/asclepios/. The owner adds invented chats, invites the raters, sets the limits and reads the results;
an invited rater rates and sees only their own answers. Sign-in and the same-origin check happen in server.py."""
from __future__ import annotations
import re
from urllib.parse import parse_qs, urlsplit
import store, teach_store as T
import asclepios_clusters as C, asclepios_datasets as D, asclepios_demo as M, asclepios_join as J, asclepios_store as A, asclepios_train as R

MAX_BODY = 512 * 1024
EMAIL = re.compile(r"[^@\s]{1,64}@[^@\s]{1,200}\.[^@\s.]{2,}")


SYNCS = tuple("/api/asclepios/" + x for x in ("lock", "agreed", "limits", "chats/delete", "chats/labels", "projects/topic", "projects/set", "projects/signals", "projects/part", "sets/question", "sets/question/delete", "datasets/delete", "projects/train"))  # what can change what training holds


def can_rate(who) -> bool:
    return bool(who) and (who[1] or bool(A.spaces_of(who[0])))


def _state(who) -> dict:
    return {"owner": who[1], "rater_id": T.rater_id(who[0]), "limits": A.limits(), "waiting": A.waiting_topics(who[0]), "clusters": C.waiting(who[0]), **A.progress(who[0])}


def _admin() -> dict:
    A.seed()
    if A.prune_app():
        R.sync()
    people = sorted({e for p in A.projects() for e in p["raters"]} | set(A.rated()))
    sent = T.research_counts()
    cut, spans, own = C.setups(), C.ranges(), M.setups()
    return {"chats": [{**x, "clusters": spans.get(x["id"], "")} for x in A.labelled()], "clusterDefault": C.DEFAULT, "demoStandard": M.STANDARD, "projects": A.ordered("projects", [{**p, "cluster": cut.get(p["id"]), "patterned": C.started(p["id"]), "demo": own.get(p["id"]), "asked": p["questions"], "questions": len(p["questions"]), "sent": sent.get(p["id"], 0)} for p in A.projects()]),
            "sets": A.ordered("sets", A.sets()), "scenarios": A.scenarios(), "notes": A.scenario_notes(), "locks": A.locks(), "counts": A.counts(),
            "people": [{"email": e, "rater_id": T.rater_id(e), "rated": e in set(A.rated())} for e in people],
            "limits": A.limits(), "apps": A.apps_waiting(), "ranges": {k: v[1:] for k, v in A.LIMITS.items()}}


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
        if not who[1]:
            h._err(404, "Not found"); return True
        if p == "/api/asclepios/datasets/search":
            h._json(200, {"found": D.search(q.get("q", ""))}); return True
        if p == "/api/asclepios/raters":
            h._json(200, {"people": [{**x, "rater_id": T.rater_id(x["email"])} for x in A.raters(int(q["space"]) if q.get("space") else None)]}); return True
        if p == "/api/asclepios/admin":
            h._json(200, _admin()); return True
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


def post(h, p: str, who) -> bool:
    if not can_rate(who):
        h._err(404, "Not found"); return True
    owner_only = p in ("/api/asclepios/chats", "/api/asclepios/chats/delete", "/api/asclepios/chats/practice", "/api/asclepios/chats/labels", "/api/asclepios/projects", "/api/asclepios/projects/delete", "/api/asclepios/projects/topic", "/api/asclepios/projects/train", "/api/asclepios/projects/play", "/api/asclepios/projects/set", "/api/asclepios/projects/signals", "/api/asclepios/projects/lock", "/api/asclepios/projects/part", "/api/asclepios/sets/lock", "/api/asclepios/projects/scenario", "/api/asclepios/scenarios", "/api/asclepios/scenarios/describe", "/api/asclepios/order", "/api/asclepios/sets/order", "/api/asclepios/datasets", "/api/asclepios/datasets/delete", "/api/asclepios/apps", "/api/asclepios/sets", "/api/asclepios/sets/delete", "/api/asclepios/sets/question", "/api/asclepios/sets/move", "/api/asclepios/sets/question/delete", "/api/asclepios/invite", "/api/asclepios/uninvite", "/api/asclepios/limits", "/api/asclepios/agreed", "/api/asclepios/projects/cluster", "/api/asclepios/clusters/make", "/api/asclepios/clusters/chat", "/api/asclepios/projects/demo")
    if owner_only and not who[1]:
        h._err(403, "Only the owner can do this"); return True
    try:
        b = h._body(limit=MAX_BODY)
        if p == "/api/asclepios/step1":
            A.save_step1(who[0], int(b.get("chat")), int(b.get("n")), b.get("codes"), b.get("note"), bool(b.get("unsure")), int(b.get("secs") or 0))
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
            elif A.space(int(b.get("id")))["source"] == A.APPS:
                raise ValueError("Only you can rate chats shared through apps")
            else:
                out = J.invite(int(b.get("id")), email, who[0]); A.set_name(email, b.get("name")); store.audit(who[0], "asclepios.invite", None, email)
                h._json(200, out); return True
        elif p == "/api/asclepios/projects/delete":
            A.delete_project(int(b.get("id")))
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
