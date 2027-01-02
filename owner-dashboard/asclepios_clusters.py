"""The cluster step of a study: after rating a chat message by message, a rater reads a group of its messages and names the pattern in it.

The owner alone sets it up. Every rater gets the same clusters, so their answers can be compared. A rater's message answers for a chat lock before its first
cluster is shown, and each cluster answer keeps the question and the list the rater saw."""
from __future__ import annotations
import json, re, time
import asclepios_store as A

RULES = ("every", "flagged", "chat", "hand")
NONE, OTHER = "No pattern", "Something else"
FLAGS = ("tension", "incident", "escalation", "breakdown")
DEFAULT = {"rule": "every", "size": 10, "question": "Which pattern do you see in these messages?",
           "patterns": ["Blame and defend", "Piling on one person", "Withdrawal", "Dismissing", "Both sides escalating", "Repair"]}
STARTED = "Raters have started the cluster step"


def _names(setup: dict) -> list:
    return [x.partition(":")[0] for x in setup["patterns"]]


def setups() -> dict:
    with A.db() as c:
        return {r["id"]: json.loads(r["cluster"]) for r in c.execute("SELECT id, cluster FROM projects WHERE cluster!=''")}


def started(pid: int) -> bool:
    with A.db() as c:
        return bool(c.execute("SELECT 1 FROM step2 JOIN chats ON chats.id = step2.chat WHERE chats.project=? LIMIT 1", (pid,)).fetchone())


def _free(pid: int) -> None:
    if started(pid):
        raise ValueError(STARTED)


def configure(pid: int, setup) -> None:
    """Switches the step on with this setup, or off with None."""
    A.space(pid)
    _free(pid)
    text = ""
    if setup is not None:
        rule, size = setup.get("rule"), int(setup.get("size") or 0)
        question = " ".join(str(setup.get("question") or "").split())[:200]
        lines = {}
        for x in setup.get("patterns") or []:                       # "Name: what it looks like; another point"
            name, _, help_ = " ".join(str(x).split()).partition(":")
            if name.strip() and name.strip() not in (NONE, OTHER):
                lines.setdefault(name.strip()[:60], help_.strip()[:300])
        names = [f"{k}: {v}" if v else k for k, v in lines.items()]
        if rule not in RULES:
            raise ValueError("Choose how clusters are made")
        if not 2 <= size <= 100:
            raise ValueError("A cluster holds 2 to 100 messages")
        if not question or not 1 <= len(names) <= 20:
            raise ValueError("Write the question and 1 to 20 patterns")
        text = json.dumps({"rule": rule, "size": size, "question": question, "patterns": names})
    with A.db() as c:
        c.execute("UPDATE projects SET cluster=? WHERE id=?", (text, pid))
        if setup is None:
            c.execute("DELETE FROM clusters WHERE chat IN (SELECT id FROM chats WHERE project=?)", (pid,))


def ranges() -> dict:
    """{chat: "1-10, 11-20"}"""
    out = {}
    with A.db() as c:
        for r in c.execute("SELECT chat, first, last FROM clusters ORDER BY chat, first, last"):
            out.setdefault(r["chat"], []).append(f"{r['first']}-{r['last']}")
    return {k: ", ".join(v) for k, v in out.items()}


def _write(c, cid: int, spans) -> None:
    c.execute("DELETE FROM clusters WHERE chat=?", (cid,))
    c.executemany("INSERT INTO clusters VALUES(?,?,?)", [(cid, a, b) for a, b in spans])


def set_ranges(cid: int, text: str) -> None:
    """The owner's own choice for one chat: "1-8, 9-15"."""
    n = len(A.chat(cid)["messages"])
    with A.db() as c:
        row = c.execute("SELECT project FROM chats WHERE id=?", (cid,)).fetchone()
    _free(row["project"])
    spans = set()
    for part in filter(None, (x.strip() for x in str(text or "").split(","))):
        m = re.fullmatch(r"(\d+)\s*[-–]\s*(\d+)", part)
        if not m or not 1 <= int(m[1]) < int(m[2]) <= n:
            raise ValueError(f"Write clusters as 1-8, 9-15 within 1 to {n}")
        spans.add((int(m[1]), int(m[2])))
    with A.db() as c:
        _write(c, cid, sorted(spans))


def _every(n: int, size: int) -> list:
    spans = [(a, min(n, a + size - 1)) for a in range(1, n + 1, size)]
    if len(spans) > 1 and spans[-1][0] == spans[-1][1]:          # a lone last message joins the group before it
        spans[-2:] = [(spans[-2][0], n)]
    return [(a, b) for a, b in spans if b > a]


def _around(hits: list, n: int, size: int) -> list:
    spans = []
    for h in hits:
        a = max(1, min(h - size // 2, n - size + 1))
        b = min(n, a + size - 1)
        if spans and a <= spans[-1][1]:
            spans[-1] = (spans[-1][0], b)
        elif b > a:
            spans.append((a, b))
    return spans


def _flags(pid: int, chats: list) -> dict:
    """{chat: message numbers any rater flagged}, once every rater has rated every message."""
    people = set(A.space(pid)["raters"])
    with A.db() as c:
        rows = c.execute("SELECT step1.email, chat, n, codes FROM step1 JOIN chats ON chats.id = step1.chat WHERE chats.project=?", (pid,)).fetchall()
    done = {}
    for r in rows:
        done.setdefault(r["email"], set()).add((r["chat"], r["n"]))
    every = {(x["id"], n) for x in chats for n in range(1, len(x["messages"]) + 1)}
    if not rows or any(every - done.get(e, set()) for e in people or done):
        raise ValueError("Every rater finishes the messages first")
    out = {}
    for r in rows:
        if any(json.loads(r["codes"]).get(k) == "y" for k in FLAGS):
            out.setdefault(r["chat"], set()).add(r["n"])
    return {k: sorted(v) for k, v in out.items()}


def make(pid: int) -> int:
    """Makes the clusters of every chat of the study by its rule."""
    setup = setups().get(pid)
    if not setup or setup["rule"] == "hand":
        raise ValueError("Choose a rule first")
    _free(pid)
    with A.db() as c:
        inside = {r[0] for r in c.execute("SELECT id FROM chats WHERE project=?", (pid,))}
    chats = [x for x in A.chats() if x["id"] in inside]
    flags = _flags(pid, chats) if setup["rule"] == "flagged" else {}
    total = 0
    with A.db() as c:
        for x in chats:
            n, size = len(x["messages"]), setup["size"]
            spans = _every(n, size) if setup["rule"] == "every" else [(1, n)] if setup["rule"] == "chat" else _around(flags.get(x["id"], []), n, size)
            _write(c, x["id"], spans)
            total += len(spans)
    return total


def _todo(email: str, project=None) -> list:
    """[(chat, first, last, setup)] for the chats this rater has rated message by message, in the rater's own order."""
    on, out = setups(), []
    with A.db() as c:
        where = {r["id"]: r["project"] for r in c.execute("SELECT id, project FROM chats")}
        mine = A._mine(c, email)
        have = {(r["chat"], r["first"], r["last"]) for r in c.execute("SELECT chat, first, last FROM step2 WHERE email=?", (email.lower(),))}
        spans = c.execute("SELECT chat, first, last FROM clusters ORDER BY first, last").fetchall()
    chats = {x["id"]: x for x in A.rating_chats(email) if where[x["id"]] in on and (project is None or where[x["id"]] == project)
             and all((x["id"], n) in mine for n in range(1, len(x["messages"]) + 1))}
    for cid in sorted(chats, key=lambda i: A._order(email, i, 0)):
        out += [(chats[cid], r["first"], r["last"], on[where[cid]]) for r in spans if r["chat"] == cid and (cid, r["first"], r["last"]) not in have]
    return out


def waiting(email: str) -> int:
    return len(_todo(email))


def next_item(email: str, project=None):
    """The next cluster; first, for a chat whose message answers are still open, the step that locks them."""
    todo = _todo(email, project)
    if not todo:
        return None
    x, first, last, setup = todo[0]
    cid = x["id"]
    with A.db() as c:
        open_ = c.execute("SELECT 1 FROM step1 WHERE email=? AND chat=? AND locked=0 LIMIT 1", (email.lower(), cid)).fetchone()
    if open_:
        return {"seal": True, "chat": cid}
    return {"cluster": True, "chat": cid, "first": first, "last": last, "left": len(todo), "play": A.play_of(email, cid),
            "question": setup["question"], "patterns": [*_names(setup), NONE, OTHER], "help": [x for x in setup["patterns"] if ":" in x],
            "messages": [dict(x["messages"][n - 1], n=n) for n in range(first, last + 1)]}


def open_chat(email: str, cid: int) -> None:
    if not any(t[0]["id"] == cid for t in _todo(email)):
        raise LookupError("no such chat")
    with A.db() as c:
        c.execute("UPDATE step1 SET locked=1 WHERE email=? AND chat=?", (email.lower(), cid))


def save(email: str, cid: int, first: int, last: int, pattern: str, note: str, secs: int = 0) -> None:
    hit = next((t for t in _todo(email) if (t[0]["id"], t[1], t[2]) == (cid, first, last)), None)
    if not hit or (next_item(email) or {}).get("seal"):
        raise LookupError("no such cluster")
    setup, note = hit[3], str(note or "").strip()[:A.MAX_NOTE]
    if pattern not in [*_names(setup), NONE, OTHER]:
        raise ValueError("Choose one answer")
    if pattern == OTHER and not note:
        raise ValueError("Name the pattern")
    seen = json.dumps({"question": setup["question"], "patterns": setup["patterns"]})
    with A.db() as c:
        c.execute("INSERT INTO step2 VALUES(?,?,?,?,?,?,?,?)", (email.lower(), cid, first, last, pattern, note, seen, int(time.time())))
        c.execute("INSERT INTO work VALUES(?,?,?,?,?)", (email.lower(), cid, first, int(time.time()), max(0, min(int(secs), A.MAX_SECS))))


def agreement(a: str, b: str, space=None) -> dict:
    with A.db() as c:
        rows = c.execute("SELECT step2.email, step2.chat, first, last, pattern, chats.project AS p FROM step2 JOIN chats ON chats.id = step2.chat").fetchall()
    got = [{(r["chat"], r["first"], r["last"]): r["pattern"] for r in rows if r["email"] == e.lower() and (space is None or r["p"] == space)} for e in (a, b)]
    return A.kappa([(got[0][k], got[1][k]) for k in sorted(set(got[0]) & set(got[1]))])
