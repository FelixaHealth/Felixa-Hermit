"""The practice check: before a sitting, an invited rater answers a few invented examples whose answers are known, and starts rating once all are right.

The owner keeps the examples of each study; until then the standard ones are used, for the signals the study asks. A sitting ends after a pause, so the next
one begins with the check again. Every attempt is kept, apart from the ratings."""
from __future__ import annotations
import hashlib, json, time
import asclepios_questions as Q, asclepios_store as A

# Clear cases under the standard definitions.
STANDARD = [
    {"text": "P1: Can you send me the log?\nP2: Fine. If I have to.", "key": "tension", "answer": "y", "why": "P2 agrees and sounds resentful."},
    {"text": "P1: The upload failed again.\nP2: You are useless at this.", "key": "incident", "answer": "y", "why": "P2 insults a person."},
    {"text": "P1: We could start at nine.\nP2: I disagree, ten works better for the team.", "key": "incident", "answer": "n", "why": "P2 disagrees with the plan and blames nobody."},
    {"text": "P1: You are useless at this.\nP2: Look who is talking. You never get anything right.", "key": "escalation", "answer": "y", "why": "P2 attacks back after an insult."},
    {"text": "P1: You ignored what I said.\nP2: You are right, I cut you off. Sorry.", "key": "deesc", "answer": "y", "why": "P2 accepts the concern and apologises."},
]
MAX_CARDS = 12


def _stored(pid: int):
    with A.db() as c:
        r = c.execute("SELECT demo FROM projects WHERE id=?", (pid,)).fetchone()
    return json.loads(r["demo"]) if r and r["demo"] else None


def cards(pid: int) -> list:
    """The examples of one study whose signal the study asks."""
    mine = _stored(pid)
    asked = {q[0] for q in A.space(pid)["questions"]} if pid else set()
    return [x for x in (STANDARD if mine is None else mine) if x["key"] in asked]


def setups() -> dict:
    """{study: its own examples} for those the owner has changed."""
    with A.db() as c:
        return {r["id"]: json.loads(r["demo"]) for r in c.execute("SELECT id, demo FROM projects WHERE demo!=''")}


def configure(pid: int, new) -> None:
    """The owner's examples for one study; an empty list switches the check off, None goes back to the standard ones."""
    asked = {q[0] for q in A.space(pid)["questions"]}
    text = ""
    if new is not None:
        if not isinstance(new, list) or len(new) > MAX_CARDS:
            raise ValueError(f"A check holds up to {MAX_CARDS} examples")
        out = []
        for x in new:
            lines = [" ".join(s.split()) for s in str(x.get("text") or "").splitlines() if s.strip()]
            why = " ".join(str(x.get("why") or "").split())[:200]
            if not lines or len(lines) > 8 or any(len(s) > 300 for s in lines):
                raise ValueError("Write one to eight short messages")
            if x.get("key") not in asked and x.get("key") not in {s["key"] for s in STANDARD}:
                raise ValueError("Choose a signal of this study")
            if x.get("answer") not in ("y", "n") or not why:
                raise ValueError("Give the right answer and why")
            out.append({"text": "\n".join(lines), "key": x["key"], "answer": x["answer"], "why": why})
        text = json.dumps(out)
    with A.db() as c:
        c.execute("UPDATE projects SET demo=? WHERE id=?", (text, pid))


def _id(card: dict) -> str:
    return hashlib.sha256(json.dumps(card, sort_keys=True).encode()).hexdigest()[:16]


def _sitting(c, email: str, now: int) -> int:
    """When this rater's present sitting began."""
    start = now
    for (at,) in c.execute("SELECT at FROM work WHERE email=? UNION ALL SELECT ts FROM demo_log WHERE email=? ORDER BY 1 DESC", (email, email)):
        if start - at > A.BREAK:
            break
        start = at
    return start


def next_card(email: str, pid: int):
    """The next example to get right before rating, or None."""
    mine, email = cards(pid), email.lower()
    if not mine:
        return None
    with A.db() as c:
        since = _sitting(c, email, int(time.time()))
        right = {r[0] for r in c.execute("SELECT card FROM demo_log WHERE email=? AND project=? AND ok=1 AND ts>=?", (email, pid, since))}
    left = [x for x in mine if _id(x) not in right]
    if not left:
        return None
    x = left[0]
    q = next(q for q in A.space(pid)["questions"] if q[0] == x["key"])
    return {"demo": True, "project": pid, "card": _id(x), "n": len(mine) - len(left) + 1, "of": len(mine), "name": q[1], "question": q[2], "def": q[3], "plain": Q.plain(q[0], q[3]),
            "lines": x["text"].split("\n")}


def answer(email: str, pid: int, card: str, value: str) -> dict:
    if pid not in A.spaces_of(email):
        raise LookupError("no such study")
    x = next((x for x in cards(pid) if _id(x) == card), None)
    if not x or value not in ("y", "n"):
        raise LookupError("no such example")
    ok = value == x["answer"]
    with A.db() as c:
        c.execute("INSERT INTO demo_log VALUES(?,?,?,?,?,?)", (email.lower(), pid, card, value, int(ok), int(time.time())))
    return {"ok": ok, "answer": x["answer"], "why": x["why"]}
