"""The one door from the Research Lab to the Training Lab. A project sends nothing unless the owner switched its training on and confirmed consent.
Only finished chats go: two raters locked every message and every difference between them is settled. They go as they were agreed, one exchange a row.
sync() writes the whole picture each time, so switching a project off, deleting or moving a chat, or reopening a difference takes the rows back out."""
from __future__ import annotations
import itertools, json
import asclepios_questions as Q, asclepios_store as A, teach_store as T

MARKS = ("T", "I", "E", "B")
DECIDING = ("tension", "incident", "escalation", "breakdown")      # an unsettled answer to one of these leaves the exchange's marks unknown


def agreed_codes(cid: int, size: int):
    """(the two raters, {message: {question: answer}}) for the first pair who locked the chat and settled every difference, or None. An unresolved answer stays 'c'."""
    locked = {e: c for e in sorted(A.rated()) if len(c := A._codes(e, cid)) == size}
    solo = A.project_of(cid) in A.solo_projects()
    if solo:                                                    # a set only the owner rates: their finished answers stand, no second rater
        for e in sorted(A.rated()):
            with A.db() as c:
                mine = A._mine(c, e)
            if all((cid, n) in mine for n in range(1, size + 1)):
                return (e,), {n: json.loads(mine[(cid, n)]["codes"]) for n in range(1, size + 1)}
        return None
    for a, b in itertools.combinations(locked, 2):
        settled = A.settled(a, b, cid)
        out, open_ = {}, False
        for n in range(1, size + 1):
            out[n] = {}
            for k in A.keys_of(cid):
                p, q = locked[a][n][k], locked[b][n][k]
                v = p if p == q else settled.get((n, k))
                open_ = open_ or v is None
                out[n][k] = "c" if v == A.UNRESOLVED else v
        if not open_:
            return (a, b), out
    return None


def parts_of(project: int, questions: list, marked: bool) -> list:
    """The groups of signals this project trains: the escalation group learns the turning points, every group learns its other signals."""
    p = A.space(project)
    asked, turning = {x[0]: x for x in questions}, set(DECIDING) | {"deesc"}
    library = {s["id"]: s for s in A.sets()}
    out = []
    for sid in p["signals"]:
        if sid in p["skip"] or sid not in library:
            continue
        marks = sid == 0 and marked
        keys = [x[0] for x in library[sid]["questions"] if x[0] in asked and not (marks and x[0] in turning)]
        signals = [{"key": k, "name": asked[k][1], "question": asked[k][2], "definition": asked[k][3]} for k in keys]
        if marks or signals:
            out.append({"part": "Escalation" if sid == 0 else library[sid]["name"], "marks": marks, "signals": signals})
    return out


def rows_of(project: int, chat: dict) -> list:
    """The training rows of one chat: the marks are worked out per exchange, so T, I, E and B keep their order inside each row."""
    hit = agreed_codes(chat["id"], len(chat["messages"]))
    if not hit:
        return []
    pair, codes = hit
    questions = A.questions_by_chat()[chat["id"]]
    marked = Q.marked(questions)                                           # the turning points need the ten escalation signals
    parts = parts_of(project, questions, marked)
    asked = {x[0]: x[3] for x in questions}
    defs = {m: asked[k] for m, k in (("T", "tension"), ("I", "incident"), ("E", "escalation"), ("B", "breakdown"), ("de_escalation", "deesc")) if asked.get(k)}
    msgs, lim = chat["messages"], A.limits()
    ex = A.exchanges(msgs, lim["silence"])
    marks = A.marks_of(msgs, codes, lim["silence"], lim["reply"]) if marked else {k: [] for k in ("T", "T'", "I", "E", "B", "D")}
    out = []
    for e in sorted(set(ex)):
        ns = [n for n in range(1, len(msgs) + 1) if ex[n - 1] == e]
        if not 2 <= len(ns) <= T.MAX_MSG:
            continue
        unsure = lambda keys: any(codes[n].get(k) == "c" for n in ns for k in keys)
        here = []                                                     # a part with an answer nobody could give is left out of this exchange
        for p in parts:
            turning = p["marks"] and not unsure(DECIDING)
            signals = p["signals"] if not unsure([s["key"] for s in p["signals"]]) else []
            if turning or signals:
                here.append({"part": p["part"], "marks": turning, "signals": signals})
        if not here:
            continue
        at = {n: i for i, n in enumerate(ns)}
        target = {m: next((at[n] for n in marks[m] if n in at), None) for m in MARKS}
        if not T.R.in_order(target):
            continue
        clock = lambda m: "" if m["at"] is None else f"{m['at'] % 1440 // 60:02d}:{m['at'] % 60:02d}"
        out.append({"id": f"res-{project}-{chat['id']}-{e}", "chat": f"res-{project}-{chat['id']}",
                    "messages": [{"who": msgs[n - 1]["who"], "text": msgs[n - 1]["text"], "t": clock(msgs[n - 1])} for n in ns],
                    "target": target, "definitions": defs, "rater_ids": [T.rater_id(x) for x in pair],
                    "research": {"parts": here, "answers": [codes[n] for n in ns], "t_prime": [at[n] for n in marks["T'"] if n in at], "de": [at[n] for n in marks["D"] if n in at]}})
    return out


def sync() -> None:
    A.prune_app()      # a chat its sharer took back goes before anything is written for training
    projects = {p["id"] for p in A.projects() if p["train"]} | A.solo_projects()
    where = {c["id"]: c["project"] for c in A.labelled()}
    T.set_research([(where[c["id"]], row) for c in A.chats() if where[c["id"]] in projects for row in rows_of(where[c["id"]], c)])
