"""Action indicators of T (owner decision 2026-12-01, docs/MARKS_DEFINITIONS_v2_DRAFT.md, section T): what the message marked T does, measured against the sender's OWN baseline (their last 5 messages in the chat). Pure word and number rules, no model:
same input, same output. Every threshold is a STARTING VALUE, not tuned on any human label.
  TA-1  less effort (a short message that is friendly or asks a question is not less effort): at most half the sender's usual length (words) AND at most 4 words, or only a curt word (ok, k, fine, sure, whatever, idc, hm, "if you say so"). A person whose usual message is itself that short does not trigger it (an always-terse person).
  TA-3  more distance: a small phrase list for formal or distancing wording (warmth.distance plus FORMAL below)
  TA-6  a limit or a no (the refusal reading FEM already has: the checked "boundary" events, BND). A refusal is not an attack.
  TA-7  a late reply: at least 3 times the sender's usual reply gap, only when the chat has times
  TA-8  a tense attribute on the sender: a message that carries a tense tag from the tension layer (the AI; felixa_fem/tension.py) and is not an attack
Not read here, said so in the result: TA-2 (less warmth), TA-4 (withheld engagement), TA-5 (flat or negative evaluation). They need more than a word list can judge; the AI's tags cover part of TA-4 (dismissive) and TA-5 (sarcasm).
The first message of a chat has no baseline: only TA-6 and TA-8 can apply to it. A sender needs at least BASE_MIN earlier messages for TA-1 and TA-7. Friendly banter (the caller's `is_banter`: laughter or a fond word) carries no action indicator.
TA-1, TA-6 and TA-7 are WEAK: on their own they place T only when the next reply by someone else (within 3 messages) is not warm (one "ok" in a fast chat when the reply stays warm is not T); with no reply yet they stand alone. TA-3 and TA-8 are strong.
Pure standard library plus warmth.py; imports nothing from the app."""
from __future__ import annotations
import re
from statistics import median
from typing import Any, Callable, Mapping, Sequence

from . import warmth as W

BASE_N = 5                      # the sender's last this many messages are the baseline
BASE_MIN = 2                    # at least this many earlier messages by the sender for TA-1 and TA-7 (reply gaps: BASE_MIN + 1 messages)
HALF = 0.5                      # TA-1: at most this share of the usual length ...
SHORT_WORDS = 4                 # ... and at most this many words
LONG_USUAL = 6.0                # the length route needs a usual message of at least this many words (half of it is then 3 words or fewer)
TERSE_USUAL = 2.0               # an always-terse sender: a usual length (median words) at or below this is no baseline for a curt word
LATE_TIMES = 3.0                # TA-7: the gap is at least this many times the sender's usual gap ...
LATE_MIN_SECONDS = 300.0        # ... and at least this long
REPLY_WITHIN = 3                # the reply that shows whether a weak indicator stands
CURT = re.compile(r"^\W*(?:ok|okay|k|kk|fine|sure|whatever|idc|hm+|mhm|if you say so)\W*$", re.I)
FORMAL = re.compile("|".join([r"\bas per my (?:last|previous) (?:message|email|mail)\b", r"\blet'?s keep (?:it|this|things) (?:professional|formal|civil)\b", r"\bkindly note\b", r"\bas (?:previously|already) (?:stated|mentioned)\b",
                              r"\bwith all due respect\b", r"\bfor the record\b", r"\bgoing forward\b.{0,20}\bplease\b", r"\bi would appreciate it if\b"]), re.I)
FRIENDLY = re.compile(r"\b(?:thanks|thank you|thx|great|lovely|glad|happy|perfect|awesome|sounds good|no worries|no problem|sorry)\b|[:;]-?[)D]|[\U0001F600-\U0001F64F\u2764]", re.I)
CLOSER = re.compile(r"^\W*(?:see you|talk\b|speak\b|on my way|bye|good ?night|cheers|take care|later\b|deal\b|correct\b|done\b|noted\b|got it|will do|yeah\b|yep\b|no problem|np\b|right\b|exactly\b|agreed\b)", re.I)          # logistics, a polite close or a plain agreement: not less effort (the length route only)
WEAK = ("TA-1", "TA-6", "TA-7")
NOT_READ = ("TA-2", "TA-4", "TA-5")


def _usual_words(prior: Sequence[Mapping]) -> float | None:
    own = [W.words(m.get("text") or "") for m in prior[-BASE_N:]]
    return median(own) if len(own) >= BASE_MIN else None


def indicators(msgs: Sequence[Mapping], boundary_ns: Sequence[int] = (), tags: Mapping[int, Sequence[str]] | None = None, attack_ns: Sequence[int] = (), is_banter: Callable[[str], bool] | None = None) -> list[dict]:
    """The action indicators of a chat, in message order: [{"n", "code", "weak": bool}] (at most one entry for a code and message). `msgs`: the whole chat in order, each {"n", "speaker", "text", "t"} (t may be None); `boundary_ns`: the messages FEM
    read as a limit or a refusal (BND, counted); `tags`: message number -> the tense kinds the AI proposed for it (any non-empty list gives TA-8); `attack_ns`: messages that are attacks or sit at or after the first I (no TA-8 there: an attack is I, not T)."""
    out: list[dict] = []; tags = tags or {}; attack = set(attack_ns); bnd = set(boundary_ns)
    def banter(text: str) -> bool:
        try: return bool(is_banter and is_banter(text))
        except Exception: return False                                                                   # noqa: BLE001
    by: dict = {}
    for k, m in enumerate(msgs):
        n, who, text = m["n"], m.get("speaker"), str(m.get("text") or ""); prior = by.setdefault(who, [])
        add = lambda code: out.append({"n": n, "code": code, "weak": code in WEAK})
        if n in bnd and n not in attack and not banter(text): add("TA-6")
        if tags.get(n) and n not in attack: add("TA-8")
        near_banter = k > 0 and banter(str(msgs[k - 1].get("text") or ""))                                  # the message before is friendly banter: the same light tone goes on
        if k > 0 and n not in attack and not banter(text) and not near_banter:                                                # the first message of the chat has no baseline: no TA-1 to TA-5 or TA-7 (TA-3 is a phrase list, still not read on it)
            usual = _usual_words(prior); w = W.words(text)
            if usual is not None and usual > TERSE_USUAL and (CURT.match(text) or (usual >= LONG_USUAL and w <= SHORT_WORDS and w <= HALF * usual and not CLOSER.match(text) and not FRIENDLY.search(text) and "?" not in text)): add("TA-1")          # TERSE_USUAL: an always-terse person does not trigger it by being terse
            if W.distance(text) or FORMAL.search(text): add("TA-3")
            gaps = _gaps(msgs, who, k)
            if gaps is not None and gaps[0] >= LATE_MIN_SECONDS and gaps[0] >= LATE_TIMES * gaps[1]: add("TA-7")
        prior.append(m)
    return out


def _gaps(msgs: Sequence[Mapping], who: Any, k: int) -> tuple[float, float] | None:
    """(this message's reply gap, the sender's usual reply gap) in seconds, or None. A reply gap is the time since the message before it, when that one was by someone else; the usual gap is the median of the sender's last BASE_N of them."""
    def gap(i: int) -> float | None:
        if i < 1 or msgs[i].get("t") is None or msgs[i - 1].get("t") is None or msgs[i - 1].get("speaker") == msgs[i].get("speaker"): return None
        g = float(msgs[i]["t"]) - float(msgs[i - 1]["t"]); return g if g >= 0 else None
    now = gap(k)
    if now is None: return None
    before = [g for g in (gap(i) for i in range(k) if msgs[i].get("speaker") == who) if g is not None][-BASE_N:]
    return (now, float(median(before))) if len(before) >= BASE_MIN else None


def _safe(rule: Callable[[str], bool] | None, text: str) -> bool:
    try: return bool(rule and rule(text))
    except Exception: return False                                                                       # noqa: BLE001


def stands(ind: Mapping, msgs: Sequence[Mapping], is_warm: Callable[[str], bool] | None = None, is_banter: Callable[[str], bool] | None = None) -> bool:
    """Does this indicator place T? A strong one always does. A weak one does unless the next reply by someone else, within REPLY_WITHIN messages, is warm (the one "ok" in a fast chat when the reply stays warm); with no such reply it stands."""
    if not ind.get("weak"): return True
    pos = next((k for k, m in enumerate(msgs) if m["n"] == ind["n"]), None)
    if pos is None: return False
    who = msgs[pos].get("speaker"); warm = is_warm or (lambda t: W.warm(t) or bool(FRIENDLY.search(t)) or _safe(is_banter, t))
    for m in msgs[pos + 1:pos + 1 + REPLY_WITHIN]:
        if m.get("speaker") != who: return not warm(str(m.get("text") or ""))
    return True
