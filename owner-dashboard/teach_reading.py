"""Turns one engine reading of a chat into the marks the Teach page shows, and compares two readings.

A reading has five marks, all by message position (0 is the first message):
  T, I, E, B   the first message at FEM stage 1, 2, 3 and 4 (one each from a reader, always in that order, any may be missing)
  tox       messages with toxic wording: a TEM match at stage 2 or higher that counts and is not game banter
  hr        messages that carry a High Risk act
"""
from __future__ import annotations
import hashlib

MARKS = ("T", "I", "E", "B")      # the first message at FEM stage 1, 2, 3 and 4. T and B are marked once; a teacher can mark I and E on more messages (I_more, E_more). De-escalation (de) can sit on any number of messages.
EXTRA = ("tox", "hr", "de")      # Toxic, High Risk and de-escalation (a message that tries to calm things down). The readers do not mark de-escalation yet; only teachers do.
REACT_KINDS = ("upset", "irritated", "sarcasm", "dismissive", "self_centred", "confused")     # T-prime (T_react): the six tense signals, docs/TENSION_SIGNALS.md
STAGE_OF = {"T": 1, "I": 2, "E": 3, "B": 4}


def marks_from_result(res: dict, n: int) -> dict:
    """res is the engine's job result (with the escalation track). n is the number of messages."""
    fem = [0] * n
    for exr in ((res.get("fem") or {}).get("exchange_results") or []):
        for bm in (exr.get("loud") or {}).get("by_message") or []:
            i = int(bm["n"]) - 1
            if 0 <= i < n:
                fem[i] = int(bm["stage"])
    tem = ((res.get("safety") or {}).get("tem") or {})
    tox, hr = set(), set()
    for m in tem.get("matches") or []:
        i = int(m["n"]) - 1
        if not 0 <= i < n:
            continue
        if m.get("hr"):
            hr.add(i)
        elif int(m.get("stage", 0)) >= 2 and m.get("counted", True) and not m.get("game_banter"):
            tox.add(i)
    out = marks_from_stages(fem, sorted(tox), sorted(hr))
    tension = (res.get("fem") or {}).get("tension") or {}
    if tension.get("applied"):          # the tension layer was ON and a tense signal moved T (engine/server/ptb_app/felixa_fem/tension.py): T is that mark, not the first message at stage 1. Nothing else changes.
        t = next((int(m["n"]) - 1 for m in (res["fem"].get("marks") or []) if m.get("mark") == "T" and m.get("source") == "tension"), None)
        if t is not None and 0 <= t < n:
            out["T"] = t
    return out


def marks_from_stages(fem: list[int], tox=(), hr=()) -> dict:
    out: dict = {}
    for k in MARKS:
        i = next((j for j, s in enumerate(fem) if s >= STAGE_OF[k]), None)
        if i is not None:
            out[k] = i
    out["tox"] = sorted(set(tox))
    out["hr"] = sorted(set(hr))
    return out


def in_order(m: dict) -> bool:
    """The first T, then the first I, then the first E, then B, each on a later message than the one before. The one exception: I and E may sit on the same message (a message that attacks and hits back at once). A mark may be missing."""
    present = [(k, m[k]) for k in MARKS if m.get(k) is not None]
    for (k1, v1), (k2, v2) in zip(present, present[1:]):
        if v2 < v1 or (v2 == v1 and not (k1 == "I" and k2 == "E")):
            return False
    return True


def clean_react(v, n: int, t) -> list:
    """T-prime: [{"n": 0-based message, "kind": one of REACT_KINDS}] -> the same, sorted by message, repeats of the same entry dropped.
    Rules: a closed list of kinds; strictly after T (so a T is needed, and never on the T message); one kind per message. Raises ValueError, same as the other marks."""
    if v in (None, []):
        return []
    if not isinstance(v, list):
        raise ValueError("T-prime marks are a list")
    seen: dict = {}
    for r in v:
        if not isinstance(r, dict) or not isinstance(r.get("n"), int) or isinstance(r.get("n"), bool) or not 0 <= r["n"] < n:
            raise ValueError("a T-prime mark is outside the chat")
        if r.get("kind") not in REACT_KINDS:
            raise ValueError("T-prime needs one of: " + ", ".join(REACT_KINDS))
        if seen.setdefault(r["n"], r["kind"]) != r["kind"]:
            raise ValueError("a message can show only one T-prime kind")
    if not seen:
        return []
    if t is None:
        raise ValueError("T-prime needs a T: the first tense message is the T itself")
    if any(i <= t for i in seen):
        raise ValueError(f"T-prime comes after T (message {t + 1}) and never on its message")
    return [{"n": i, "kind": seen[i]} for i in sorted(seen)]


def react_key(m: dict) -> tuple:
    return tuple((r["n"], r["kind"]) for r in sorted(m.get("T_react") or [], key=lambda r: r["n"]))


def react_diffs(a: dict, b: dict) -> list[str]:
    """T-prime is compared apart from the five marks: this list is [] or ["T_react"], and diffs() never changes because of it, so old agreement numbers do not move."""
    return ["T_react"] if react_key(a) != react_key(b) else []


def diffs(a: dict, b: dict) -> list[str]:
    """Which of the five marks differ between two readings."""
    out = [k for k in MARKS if a.get(k) != b.get(k)]
    out += [k for k in EXTRA if sorted(a.get(k) or []) != sorted(b.get(k) or [])]
    return out


def block_of(mark: str) -> str:
    return "tie" if mark in MARKS else "th"


def differing_blocks(a: dict, b: dict) -> set[str]:
    return {block_of(k) for k in diffs(a, b)}


def held_out(item_id: str, share: float = 0.2) -> bool:
    """Fixed by the item, so the same item is held out every time the queue is rebuilt."""
    h = int(hashlib.sha256(item_id.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return h < share


def pick_queue(items: list[dict], agree_share: float = 0.10, seed: str = "teach") -> list[dict]:
    """Every item where the two readers differ, then a fixed 10% sample of the items where they agree.
    The sample is chosen by hashing the item id, so it does not change between runs."""
    dis = [i for i in items if diffs(i["a"], i["b"]) or not in_order(i["a"]) or not in_order(i["b"])]
    agr = [i for i in items if i not in dis]
    agr.sort(key=lambda i: hashlib.sha256((seed + i["id"]).encode()).hexdigest())
    take = max(1, round(len(agr) * agree_share)) if agr else 0
    return dis + agr[:take]
