"""The one door from the Research Lab to the Training Lab. A project sends nothing unless the owner switched its training on and confirmed consent.
Only finished chats go: two raters locked every message and every difference between them is settled. They go as they were agreed, one exchange a row.
sync() writes the whole picture each time, so switching a project off, deleting or moving a chat, or reopening a difference takes the rows back out."""
from __future__ import annotations
import itertools
import asclepios_questions as Q, asclepios_store as A, teach_store as T

MARKS = ("T", "I", "E", "B")
DECIDING = ("tension", "incident", "escalation", "breakdown")      # an unsettled answer to one of these leaves the exchange's marks unknown


def agreed_codes(cid: int, size: int):
    """(the two raters, {message: {question: answer}}) for the first pair who locked the chat and settled every difference, or None. An unresolved answer stays 'c'."""
    locked = {e: c for e in sorted(A.rated()) if len(c := A._codes(e, cid)) == size}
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


def rows_of(project: int, chat: dict) -> list:
    """The training rows of one chat: the marks are worked out per exchange, so T, I, E and B keep their order inside each row."""
    hit = agreed_codes(chat["id"], len(chat["messages"]))
    if not hit or not Q.marked(A.questions_by_chat()[chat["id"]]):      # the marks need the ten built-in questions
        return []
    pair, codes = hit
    asked = {x[0]: x[3] for x in A.questions_by_chat()[chat["id"]]}
    defs = {m: asked[k] for m, k in (("T", "tension"), ("I", "incident"), ("E", "escalation"), ("B", "breakdown"), ("de_escalation", "deesc")) if asked.get(k)}
    msgs, lim = chat["messages"], A.limits()
    ex = A.exchanges(msgs, lim["silence"])
    marks = A.marks_of(msgs, codes, lim["silence"], lim["reply"])
    out = []
    for e in sorted(set(ex)):
        ns = [n for n in range(1, len(msgs) + 1) if ex[n - 1] == e]
        if not 2 <= len(ns) <= T.MAX_MSG or any(codes[n][k] == "c" for n in ns for k in DECIDING):
            continue
        at = {n: i for i, n in enumerate(ns)}
        target = {m: next((at[n] for n in marks[m] if n in at), None) for m in MARKS}
        if not T.R.in_order(target):
            continue
        clock = lambda m: "" if m["at"] is None else f"{m['at'] % 1440 // 60:02d}:{m['at'] % 60:02d}"
        out.append({"id": f"res-{project}-{chat['id']}-{e}", "chat": f"res-{project}-{chat['id']}",
                    "messages": [{"who": msgs[n - 1]["who"], "text": msgs[n - 1]["text"], "t": clock(msgs[n - 1])} for n in ns],
                    "target": target, "definitions": defs, "rater_ids": [T.rater_id(x) for x in pair],
                    "research": {"answers": [codes[n] for n in ns], "t_prime": [at[n] for n in marks["T'"] if n in at], "de": [at[n] for n in marks["D"] if n in at]}})
    return out


def sync() -> None:
    projects = {p["id"] for p in A.projects() if p["train"]}
    where = {c["id"]: c["project"] for c in A.labelled()}
    T.set_research([(where[c["id"]], row) for c in A.chats() if where[c["id"]] in projects for row in rows_of(where[c["id"]], c)])
