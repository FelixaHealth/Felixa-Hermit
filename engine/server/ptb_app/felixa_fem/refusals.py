"""A fixed rule reader for refusals and limits, and the guard on who is pressing (the fixes of docs/CASE_STUDIES_AND_PRACTICE.md, section "After the fixes"). Pure word rules, no model: same input, same output. Every list is a STARTING VALUE.

Two uses, each behind its own engine option that is OFF by default:
  - `refusal_ns` reads the messages that carry a refusal or a limit ("not now", "I can't", "please stop asking", "no thanks", "I'd rather not", "leave it"). TA-6 uses it, so TA-6 no longer depends on the escalation reader's limit event (option `action_fixes`).
  - `guard_pressure` checks every pressure candidate (ESC-04, a demand repeated or made stronger after a no) against the speaker. Pressure is by the person who asks again after a no. The person who refused, repeats a refusal, gives a reason or offers
    an alternative is setting a boundary (BND), not pressing; and a demand with no earlier no by someone else is not "after a no" (option `who_presses`). A refusal is not harm.
Pure standard library; imports nothing from the app (tests/test_felixa_fem.py keeps that)."""
from __future__ import annotations
import re
from typing import Any, Mapping, Sequence

NOT_REFUSALS = r"(?!\s+(?:wait|believe|stop\s+(?:laughing|smiling|thinking)|thank|stand\s+(?:it|him|her)\s+(?:how|enough)|help\s+(?:but|laughing)|get\s+over|tell\s+you\s+how|express|live\s+without|imagine)\b)"
REFUSAL = re.compile("|".join([
    r"\bnot\s+(?:right\s+)?now\b", r"\bnot\s+today\b", r"\bi\s+(?:really\s+|just\s+)?can(?:'?t|not)\b" + NOT_REFUSALS, r"\bi\s+can\s+not\b", r"\bi\s+(?:will\s+not|won'?t)\s+(?:do|go|come|join|take|help|cover|pay|send|discuss|talk|allow|accept|continue|trade|sell|give|lend|share|tell|be\s+(?:able|doing|going|coming|joining|taking|helping|part))\b", r"\bi\s+(?:do\s+not\s+want\s+to|don'?t\s+want\s+to|am\s+not\s+(?:going|able|comfortable)|'?m\s+not\s+(?:going|able|comfortable))\b",
    r"\b(?:please\s+)?stop\s+(?:asking|messaging|texting|pushing|it)\b", r"\bplease\s+stop\b", r"\bno,?\s+thanks?\b", r"\bno,?\s+thank\s+you\b", r"\bi(?:'d|\s+would)\s+rather\s+not\b", r"\bleave\s+(?:it|me)(?:\s+alone)?\b", r"\bdrop\s+it\b",
    r"\bi\s+said\s+(?:no|stop)\b", r"\b(?:my|the)\s+answer\s+(?:is|stays)\s+(?:still\s+|the\s+same|no)", r"\b(?:it|that)(?:'s|\s+is)\s+a\s+no\b", r"\bnot\s+interested\b", r"\bi\s+refuse\b"]), re.I)
BARE_NO = re.compile(r"^\W*no\W*$|^\W*no[,.!]\s", re.I)                                    # a bare "No." or "No, ..." is a refusal only when it answers a request (it also answers a plain question: "Did you eat?" "No, not yet.")
REQUEST = re.compile(r"\b(?:please|can\s+you|could\s+you|would\s+you|will\s+you|let'?s|shall\s+(?:we|i)|how\s+about|do\s+you\s+want|want\s+to|need\s+you|are\s+you\s+free|come\s+on|join|come\s+(?:to|with|over)|cover|trade|take\s+it|accept)\b", re.I)
NEG_BEFORE = re.compile(r"\b(?:if|when|whenever|why|how\s+come)\b[^.!?]*$", re.I)         # "if I can't make it", "why can't I": a condition or a question, not a refusal
ALL_CODES_BND = "BND"
LOOK_BACK = 12                          # an earlier no counts as "the no" for this long (messages)
WHY_BND = "A refusal or a limit (also repeated, with a reason or an alternative) is a boundary, not pressure."


def _norm(text: Any) -> str: return str(text or "").replace("’", "'").replace("‘", "'")


def is_refusal(text: Any, asked: Any = None) -> bool:
    """Does this message carry a refusal or a limit? A condition ("if I can't make it") or a question ("why can't I") does not. `asked`: the message it answers (by someone else), if known; a bare "No." counts only when that message is a request."""
    t = _norm(text)
    for m in REFUSAL.finditer(t):
        if NEG_BEFORE.search(t[:m.start()]): continue
        return True
    return bool(asked is not None and BARE_NO.search(t) and REQUEST.search(_norm(asked)))


def refusal_ns(msgs: Sequence[Mapping]) -> list[int]:
    """The numbers of the messages that carry a refusal or a limit, in order. `msgs`: each {"n", "speaker", "text"}."""
    out: list[int] = []
    for k, m in enumerate(msgs):
        who = m.get("speaker"); asked = next((x.get("text") for x in reversed(msgs[:k]) if x.get("speaker") != who), None)
        if is_refusal(m.get("text"), asked): out.append(m["n"])
    return out


def guard_pressure(cands: Sequence[Mapping], msgs: Sequence[Mapping]) -> list[dict]:
    """The candidates with every pressure code (ESC-04) put on the right speaker. For a candidate on message n by x:
      - x's own message is a refusal or a limit: x is not pressing. ESC-04 is taken off; when nothing else is left the candidate becomes a refusal (BND, strength 0).
      - a candidate that claims "a demand after a no" (an AI or a flag candidate; the word rule for an ultimatum needs no earlier no) needs an earlier refusal by SOMEONE ELSE within LOOK_BACK messages
        (a message the rule reader reads as a refusal, or one the candidates already mark BND). Without it ESC-04 is taken off, and the candidate goes when nothing else is left.
    Every other candidate is passed on as it is. Never raises: on anything unexpected the candidates are returned unchanged."""
    try:
        who = {m["n"]: m.get("speaker") for m in msgs}; order = [m["n"] for m in msgs]; at = {n: k for k, n in enumerate(order)}
        ref = set(refusal_ns(msgs)) | {c["n"] for c in cands if ALL_CODES_BND in (c.get("codes") or ())}
        out: list[dict] = []
        for c in cands:
            codes = list(c.get("codes") or ())
            if "ESC-04" not in codes or c.get("n") not in who: out.append(dict(c)); continue
            n = c["n"]; x = who[n]; rest = [k for k in codes if k != "ESC-04"]
            own = n in ref
            earlier = any(j in at and at[j] < at[n] and at[n] - at[j] <= LOOK_BACK and who.get(j) != x for j in ref)
            needs = c.get("source_ref") != "ultimatum" and c.get("source") != "rules"
            if own:
                if rest: out.append({**c, "codes": rest, "source_ref": f"{c.get('source_ref')}; pressure taken off: the speaker's own message is a refusal"})
                else: out.append({**c, "codes": [ALL_CODES_BND], "intensity": 0, "target": c.get("target"), "stance": "endorsed", "source_ref": "who_presses: " + WHY_BND})
            elif needs and not earlier:
                if rest: out.append({**c, "codes": rest, "source_ref": f"{c.get('source_ref')}; pressure taken off: no earlier no by someone else"})
            else: out.append(dict(c))
        return out
    except Exception:                                                                                  # noqa: BLE001
        return [c for c in cands] if isinstance(cands, (list, tuple)) else []
