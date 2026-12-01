"""The reading of the finalised Felixa Escalation Model (docs/FEM_THEORETICAL_MODEL.md, sections 2 to 5 and 10) that the earlier code did not have. Everything here is behind the engine option `model_v2` (OFF by default; engine/docs/ESCALATION_MODEL_SPEC.md,
section "model_v2"). Pure word and number rules, no model: same input, same output. Every threshold is a STARTING VALUE (section 10 of the model: "starting values ... a setting profile adjusts them"); none was tuned on any label.
Five parts, each can be asked for alone (`parts`): prompt (the wording, in escalation_ai.py; nothing here), threat (the loud track holds a threat that stands alone: loud.py), pursuit, delay (actions.py carries tension over any gap) and quiet.
  - the kind of I: image (ESC-01, 02, 03, 05) or freedom (ESC-04, 06, 07), worked out from the code of the checked event, never asked of the model (`i_kind`, `i_kinds`)
  - pursuit: a message that asks again, pings or checks in after a clear no, a request for space or a stated need for time is pressure (ESC-04, an I of the freedom kind): `pursuit_candidates`
  - the quiet track Q0 to Q3 in its four forms (section 3.2): exclusion, withdrawal (stonewalling, punitive silence, fading), push and pull, and the calming pause (D, never Q). `quiet_read` asks the five questions of section 3.2 in order:
      1 tension before the silence?  2 announced?  3 who is silent toward whom?  4 active elsewhere / how the other side behaves?  5 how does it end?
    Levels as in the model: Q1 a message waits longer than k times the usual reply time; Q2 three unanswered messages in one silence (in a pair the unanswered messages keep arriving), Q3 ten messages with no reply or the person leaves; k and the ten are profile values.
    The report says "consistent with ..." and never gives a motive. A silence is read in hindsight: a warm or neutral return shows a pause.
Imports nothing from the app (tests/test_felixa_fem.py keeps that)."""
from __future__ import annotations
import re
import time as _time_mod
from difflib import SequenceMatcher
from statistics import median
from typing import Any, Mapping, Sequence

from . import actions as A
from . import refusals as RF
from . import warmth as W

# ---- values (profile values with the current defaults; a profile can name its own) -------------------------------------------------------------------------------------------------------------------
PARAMS = {"default": {"q2_events": 3, "q3_messages": 10, "min_wait": 300.0, "gap_cap": 12 * 3600.0, "min_gaps": 3, "pause_default_hours": 24.0, "pause_floor": 3600.0, "pause_grace": 900.0, "min_effort_words": 6.0}}


def params_for(profile_name: Any) -> dict:
    return {**PARAMS["default"], **PARAMS.get(str(profile_name or ""), {})}


# ---- the kind of I -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------
IMAGE_CODES = ("ESC-01", "ESC-02", "ESC-03", "ESC-05")                  # an attack on a person's image: aims at the person, contempt, blame, humiliation (IA-1 to IA-3)
FREEDOM_CODES = ("ESC-04", "ESC-06", "ESC-07")                          # pressure on a person's freedom to act: pressure, a threat of consequence, punishment (IA-4, IA-5)


def i_kind(codes: Sequence[str]) -> str | None:
    """"image", "freedom" or "both" for the codes of a message; None when it carries neither kind (a call to exclude, a refusal, a repair). Section 4.3 and 10 of the model."""
    img = any(c in IMAGE_CODES for c in codes or ()); fr = any(c in FREEDOM_CODES for c in codes or ())
    return "both" if img and fr else "image" if img else "freedom" if fr else None


def i_kinds(fem: Mapping) -> dict:
    """The kind of I of every message that makes a person the target (a counted harm event of strength 2 or more with an act sign), from the checked events of a FEM result. A threat that is held (it stands alone) is not listed here: see `held_threats`.
    {"messages": [{"n", "exchange_id", "kind", "codes"}], "first": the first of them or None, "counts": {"image", "freedom", "both"}}."""
    held = {h["n"] for ex in fem.get("exchange_results") or [] for h in (ex.get("loud") or {}).get("held_threats") or [] if h.get("released_at") is None}
    out = []
    for e in fem.get("events") or []:
        if e.get("kind") != "harm" or not e.get("counts") or (e.get("strength") or 0) < 2 or not (set(e.get("signs") or ()) & {3, 5, 6}) or e["n"] in held: continue
        k = i_kind(e.get("codes") or ())
        if k: out.append({"n": e["n"], "exchange_id": e.get("exchange_id"), "kind": k, "codes": [c for c in e["codes"] if c in IMAGE_CODES + FREEDOM_CODES]})
    out.sort(key=lambda x: x["n"])
    return {"messages": out, "first": out[0] if out else None, "counts": {k: sum(1 for x in out if x["kind"] == k) for k in ("image", "freedom", "both")}}


def held_threats(fem: Mapping) -> list[dict]:
    """The threats of consequence that stood alone (the loud track held them): {"n", "exchange_id", "speaker", "target", "released_at" (the message where a later sign made them count, or None), "kind_if_counted"}."""
    return [{**h, "exchange_id": ex.get("exchange_id"), "kind_if_counted": "freedom"} for ex in fem.get("exchange_results") or [] for h in (ex.get("loud") or {}).get("held_threats") or []]


# ---- the words of a request for space, a stated need for time, a ping, an announced pause and a return ------------------------------------------------------------------------------------------
SPACE = re.compile("|".join([r"\bneed\s+(?:some\s+|a\s+bit\s+of\s+|a\s+little\s+)?(?:space|time|a\s+break|a\s+breather)\b", r"\bgive\s+me\s+(?:some\s+|a\s+bit\s+of\s+)?(?:space|time|until|till)\b", r"\bplease\s+(?:don'?t|do\s+not)\s+(?:message|text|call|contact|write\s+to)\s+me\b",
                             r"\b(?:don'?t|do\s+not)\s+(?:message|text|call|contact)\s+me\b", r"\bleave\s+me\s+(?:alone|be)\b", r"\blet\s+me\s+be\b", r"\bnot\s+(?:right\s+)?now\b", r"\bi\s+(?:will|'ll)\s+(?:get\s+back|reply|answer|call|text|message)\s+(?:to\s+you\s+)?(?:later|tomorrow|tonight|when)\b",
                             r"\bafter\s+i\s+(?:have\s+)?(?:thought|decided|slept)\b", r"\buntil\s+(?:friday|monday|tuesday|wednesday|thursday|saturday|sunday|tomorrow|tonight)\b"]), re.I)
PURSUE_WORDS = re.compile(r"\b(?:answer\s+me|just\s+(?:tell|say|answer|reply)|please\s+(?:answer|reply|respond|say\s+something|talk\s+to\s+me)|say\s+something|why\s+(?:aren'?t|are\s+you\s+not|won'?t)\s+you\s+(?:answering|replying|talking)|are\s+you\s+(?:there|ignoring\s+me)|did\s+you\s+see\s+my|hello\s*\?+|\?\s*\?+)", re.I)
ANNOUNCE = re.compile("|".join([r"\bneed\s+(?:a\s+|an\s+|some\s+|a\s+few\s+|a\s+couple\s+of\s+)?(?:minutes?|moments?|while|bit|break|hours?|days?|time|space|breather)\b", r"\bgive\s+me\s+(?:a\s+|an\s+|some\s+)?(?:minutes?|moments?|hours?|time|space|break|day)\b",
                                r"\b(?:let'?s|we\s+can|can\s+we)\s+(?:talk|speak|continue|pick\s+this\s+up|discuss)(?:\s+(?:this|about\s+it))?\s+(?:later|tonight|tomorrow|after|when|in\s+the\s+morning|this\s+evening|at\s+\d)", r"\b(?:i'?ll|i\s+will)\s+(?:message|text|call|write|get\s+back\s+to|reply\s+to|answer|talk\s+to|speak\s+to)(?:\s+to)?\s+you(?:\s+back)?\s+(?:at|in|after|later|tonight|tomorrow|this|when)\b",
                                r"\b(?:i'?ll|i\s+will|i'?m\s+going\s+to)\s+(?:be\s+back|come\s+back|take\s+a\s+break|step\s+away|cool\s+off|calm\s+down)\b", r"\bneed\s+to\s+(?:cool|calm)\s+(?:off|down)\b", r"\btak(?:e|ing)\s+(?:a\s+break|some\s+time)\b", r"\bbrb\b", r"\bbe\s+right\s+back\b", r"\btalk\s+(?:to\s+you\s+)?(?:later|tonight|tomorrow)\b"]), re.I)
WARM_WORDS = re.compile(r"\b(?:sorry|my\s+bad|thanks|thank\s+you|thx|love\s+you|miss\s+you|i'?m\s+back|can\s+we\s+talk|let'?s\s+talk|hug)\b|[❤\U0001F495\U0001F60A\U0001F642\U0001F618\U0001F970\U0001F600-\U0001F60D]", re.I)
COLD_WORDS = re.compile(r"\b(?:whatever|do\s+what\s+you\s+want|i\s+don'?t\s+care|not\s+my\s+problem|leave\s+me\s+alone|stop\s+asking|keep\s+this\s+professional|as\s+per\s+my)\b", re.I)
CHECK_WORDS = re.compile(r"\?")
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
DAY = 86400.0


def _t(m: Mapping) -> float | None:
    t = m.get("t")
    try: return None if t is None or isinstance(t, bool) else float(t)
    except (TypeError, ValueError): return None


def is_space_request(text: Any) -> bool:
    """A request for space, a stated need for time or a wish not to be messaged (the message that makes later asking-again pressure)."""
    return bool(SPACE.search(str(text or "").replace("’", "'")))


def pursuit_candidates(msgs: Sequence[Mapping]) -> list[dict]:
    """Pressure candidates (ESC-04, strength 2, endorsed) for the messages of a pursuer: a ping, a check-in, a question asked again or a plea to answer, sent by X after Y said no, asked for space or stated a need for time, while Y has not written anything else since.
    A floor only: the AI reader covers the rest through the prompt wording. `msgs`: each {"n", "speaker", "text"} in order. The writer's own refusal is never pressure. Each candidate says why (source_ref)."""
    out: list[dict] = []; order = [m for m in msgs if m.get("speaker") is not None]
    for k, m in enumerate(order):
        x, text = m["speaker"], str(m.get("text") or "").replace("’", "'")
        if not text.strip() or RF.is_refusal(text) or is_space_request(text): continue
        ref = None
        for j in range(k - 1, -1, -1):                                                                  # the latest message by someone else; the no or the request must be the last thing Y said
            if order[j]["speaker"] == x: continue
            y = order[j]["speaker"]; yt = str(order[j].get("text") or "")
            asked = next((q.get("text") for q in reversed(order[:j]) if q["speaker"] != y), None)
            if RF.is_refusal(yt, asked) or is_space_request(yt): ref = (order[j], y)
            break
        if ref is None: continue
        ping = bool(W.checkin(text) or PURSUE_WORDS.search(text)); again = False
        if "?" in text:
            norm = A._norm(text)
            again = any(order[i]["speaker"] == x and len(A._norm(str(order[i].get("text") or ""))) >= 4 and A._close(A._norm(str(order[i].get("text") or "")), norm) for i in range(k))
            if not again: again = any(order[i]["speaker"] == x and "?" in str(order[i].get("text") or "") and _overlap(str(order[i].get("text") or ""), text) for i in range(max(0, k - 6), k))
        if ping or again:
            out.append({"n": m["n"], "codes": ["ESC-04"], "intensity": 2, "target": ref[1], "stance": "endorsed", "source": "rules", "source_ref": "model_v2: " + ("a ping or a plea" if ping else "a question asked again") + " after a clear no, a request for space or a stated need for time"})
    return out


def _overlap(a: str, b: str) -> bool:
    """Two questions that share most of their content words (the same ask in other words)."""
    wa = {w for w in re.findall(r"[a-z']{4,}", a.lower())}; wb = {w for w in re.findall(r"[a-z']{4,}", b.lower())}
    return bool(wa and wb) and len(wa & wb) / min(len(wa), len(wb)) >= 0.6


# ---- the calming pause ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------
def _hm(t: float) -> tuple[int, int]:
    g = _time_mod.gmtime(t); return g.tm_hour, g.tm_min


def _next_clock(t: float, hour: int, minute: int, ampm: str | None) -> float:
    """The next time after t at hour:minute in the chat's own clock (am or pm as written, else the next one of the two)."""
    base = t // DAY * DAY; hs = [hour % 24] if (ampm is None and hour > 12) else [(hour % 12) + (12 if (ampm or "").lower().startswith("p") else 0)] if ampm else [hour % 12, hour % 12 + 12]
    cands = sorted(base + d * DAY + h * 3600 + minute * 60 for d in range(0, 3) for h in hs)
    return next(c for c in cands if c > t + 60)


def stated_deadline(text: str, t: float | None, p: Mapping) -> tuple[float | None, bool, str]:
    """(the time the pause was meant to end, whether the text named one, how it was read). Not named: the profile's default (pause_default_hours). A stated "minute" is not taken literally: a pause lasts at least pause_floor. None when the message has no time."""
    if t is None: return None, False, "no time on the message"
    s = str(text or "").replace("’", "'")
    m = re.search(r"\b(?:at|around|by|before|after)\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?(?!\d)", s, re.I)
    if m and int(m.group(1)) <= 24 and not re.match(r"\s*(?:min|hour|hr|day)", s[m.end():], re.I):
        ap = (m.group(3) or "").replace(".", "").lower() or None
        return _next_clock(t, int(m.group(1)), int(m.group(2) or 0), ap), True, "a clock time"
    m = re.search(r"\b(\d+|a|an|one|two|three|four|five|six|a\s+few|a\s+couple\s+of|half\s+an?)\s+(?:more\s+)?(min(?:ute)?s?|hours?|hrs?|days?)\b", s, re.I)
    if m:
        w = m.group(1).lower(); num = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "a few": 3, "a couple of": 2}.get(re.sub(r"\s+", " ", w)) or (0.5 if w.startswith("half") else float(w) if w.isdigit() else 1)
        unit = m.group(2).lower(); sec = num * (60 if unit.startswith("min") else 86400 if unit.startswith("day") else 3600)
        return t + max(sec, p["pause_floor"]), True, "a stated length"
    if re.search(r"\btonight\b|\bthis\s+evening\b", s, re.I):
        h, _ = _hm(t); return t // DAY * DAY + (23 * 3600 if h < 21 else 26 * 3600), True, "tonight"
    if re.search(r"\btomorrow\b|\bin\s+the\s+morning\b", s, re.I): return (t // DAY + 1) * DAY + 12 * 3600, True, "tomorrow"
    m = re.search(r"\b(?:until|till|by|on)\s+(" + "|".join(WEEKDAYS) + r")\b", s, re.I)
    if m:
        want = WEEKDAYS.index(m.group(1).lower()); today = int((t // DAY + 3) % 7); add = (want - today) % 7 or 7
        return (t // DAY + add) * DAY + 23 * 3600, True, "a weekday"
    return t + p["pause_default_hours"] * 3600, False, "no time named: the profile's default"


def return_class(text: Any) -> str:
    """How a message that ends a silence reads: "announce" (it announces another pause), "warm" (warmth, thanks, an apology or a repair), "cold" (a curt word, distance wording, a dismissal) or "neutral" (anything else of normal length)."""
    s = str(text or "").replace("’", "'")
    if ANNOUNCE.search(s): return "announce"
    if W.warm(s) or WARM_WORDS.search(s): return "warm"
    if W.cold(s) or W.distance(s) or A.FORMAL.search(s) or COLD_WORDS.search(s) or A.CURT.match(s) or W.words(s) <= 3: return "cold"
    return "neutral"


# ---- who is addressed ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
class _Chat:
    """The speech of a chat for the quiet track: order, times, who is addressed (a reply link, a name, else the previous other speaker) and the usual reply time."""
    def __init__(self, msgs: Sequence[Mapping], names: Mapping[str, str] | None, p: Mapping):
        self.m = [m for m in msgs if m.get("speaker") is not None and (m.get("_readable", True))]; self.p = p; self.pos = {m["n"]: i for i, m in enumerate(self.m)}
        self.speakers = sorted({m["speaker"] for m in self.m}, key=lambda s: next(i for i, m in enumerate(self.m) if m["speaker"] == s)); self.group = len(self.speakers) >= 3
        self.tok = {}
        for lab in self.speakers:
            nm = str((names or {}).get(lab) or "").strip(); first = re.findall(r"[A-Za-z]{2,}", nm)
            self.tok[lab] = first[0].lower() if first and nm != lab else None
        ids = {m.get("message_id"): i for i, m in enumerate(self.m) if m.get("message_id")}; self.reply = {i: ids[m["reply_to"]] for i, m in enumerate(self.m) if m.get("reply_to") in ids}
        self.times = [_t(m) for m in self.m]; self.end_t = max([t for t in self.times if t is not None], default=None)
        gaps = []                                                                                           # (index, reply gap): time from the last message by someone else
        for i, m in enumerate(self.m):
            j = next((q for q in range(i - 1, -1, -1) if self.m[q]["speaker"] != m["speaker"]), None)
            if j is not None and self.times[i] is not None and self.times[j] is not None and self.times[i] >= self.times[j]: gaps.append((i, self.times[i] - self.times[j]))
        self.gaps = gaps

    def usual(self, i: int) -> float | None:
        g = [x for j, x in self.gaps if j < i and x <= self.p["gap_cap"]]
        return median(g) if len(g) >= self.p["min_gaps"] and median(g) > 0 else None

    def named(self, i: int) -> set:
        text = self.m[i]["text"].lower() if isinstance(self.m[i].get("text"), str) else ""
        return {lab for lab, tk in self.tok.items() if tk and lab != self.m[i]["speaker"] and re.search(r"(?<![a-z])" + re.escape(tk) + r"(?![a-z])", text)}

    def to(self, i: int, who: str) -> bool:
        """Is message i addressed to `who`? A pair: always the other. A group: a reply link, else the names in the message, else (no name at all) the previous other speaker."""
        if not self.group: return self.m[i]["speaker"] != who
        if i in self.reply: return self.m[self.reply[i]]["speaker"] == who
        nm = self.named(i)
        if nm: return who in nm
        prev = next((q for q in range(i - 1, -1, -1) if self.m[q]["speaker"] != self.m[i]["speaker"]), None)
        return prev is not None and self.m[prev]["speaker"] == who


QNAMES = {0: "Q0 Nothing", 1: "Q1 Possibly ignored", 2: "Q2 Frozen out / repeated", 3: "Q3 Shut out"}
SAYS = {"exclusion": "Consistent with being frozen out: a pattern of unanswered messages while others keep talking. It cannot tell busy from ignoring, and says nothing about motive.",
        "stonewalling": "Consistent with stonewalling: replies stop after a fight while the other side keeps writing. It cannot tell a person who is busy from one who is avoiding, and says nothing about motive.",
        "punitive_silence": "Consistent with a silence toward one person while the silent person stays active elsewhere in the chat. It cannot tell busy from avoiding, and says nothing about motive.",
        "fading": "Consistent with fading: effort and warmth fell with no fight and then messages waited. It cannot tell busy from withdrawing, and says nothing about motive.",
        "push_pull": "Consistent with push and pull: one side checks in and asks again while the other answers late, briefly or not at all. It marks both sides without naming a villain, and says nothing about motive.",
        "withdrawal": "Consistent with withdrawal after tension: messages waited longer than usual. It cannot tell busy from avoiding, and says nothing about motive.",
        "calming_pause": "Consistent with a calming pause (D): the silence was announced and bounded, and it is not a quiet-track finding.",
        "calming_pause_expired": "A pause was announced, but the stated time passed with no return, or the return was cold: consistent with withdrawal, not with a calming pause. It says nothing about motive."}


def _find_pauses(c: _Chat, tension_pos: int | None, p: Mapping) -> list[dict]:
    """Every announced pause: the message, the stated time, how it ended. kept (a warm or neutral return), cold_return, expired (the stated time passed, later messages exist, no return) or open (the chat ended before the stated time)."""
    out = []
    for i, m in enumerate(c.m):
        if not ANNOUNCE.search(str(m.get("text") or "").replace("’", "'")): continue
        t = c.times[i]; dl, named, how = stated_deadline(str(m.get("text") or ""), t, p)
        nxt = next((q for q in range(i + 1, len(c.m)) if c.m[q]["speaker"] == m["speaker"]), None)
        if nxt is not None and t is not None and c.times[nxt] is not None and dl is not None and c.times[nxt] - t < 0.5 * (dl - t): continue          # back long before the stated time: the person kept writing, there was no silence to call a pause
        if nxt is not None:
            cl = return_class(c.m[nxt].get("text")); outcome = "cold_return" if cl == "cold" else "kept"
        elif dl is not None and c.end_t is not None and c.end_t > dl + p["pause_grace"]: cl = None; outcome = "expired"
        else: cl = None; outcome = "open"
        out.append({"n": m["n"], "person": m["speaker"], "until_t": dl, "bounded": named, "read": how, "outcome": outcome, "return_n": c.m[nxt]["n"] if nxt is not None else None, "return_class": cl, "d": outcome in ("kept", "open")})
    return out


def _stretches(c: _Chat, w: str, p_: str) -> list[dict]:
    """The runs of messages by `p_` to `w` that `w` did not answer: [{"members": indexes, "ans": the index of w's answer or None}]."""
    out, cur = [], None
    for i, m in enumerate(c.m):
        if m["speaker"] == p_ and c.to(i, w):
            if cur is None: cur = {"members": [i], "ans": None}
            else: cur["members"].append(i)
        elif m["speaker"] == w and cur is not None and c.to(i, p_):
            cur["ans"] = i; out.append(cur); cur = None
    if cur is not None: out.append(cur)
    return out


def _events(c: _Chat, s: Mapping, p: Mapping) -> dict:
    """The messages of one silence that waited longer than k times the usual reply time (at least min_wait): "unanswered" (the next message from the same writer, or the end of the chat, came first) and "late" (answered, but late)."""
    k = c.k; un, late = [], []; mem = s["members"]
    for r, i in enumerate(mem):
        u = c.usual(i); t0 = c.times[i]
        if u is None or t0 is None: continue
        thr = max(k * u, p["min_wait"])
        if r + 1 < len(mem):
            t1 = c.times[mem[r + 1]]
            if t1 is not None and t1 - t0 > thr: un.append(i)
        elif s["ans"] is not None:
            t1 = c.times[s["ans"]]
            if t1 is not None and t1 - t0 > thr: late.append(i)
        elif c.end_t is not None and c.end_t - t0 > thr: un.append(i)
    return {"unanswered": un, "late": late}


ANSWER_TOKEN = re.compile(r"^\W*(?:yes|yeah|yep|yup|no|nope|sure|ok|okay|thanks|thank\s+you|great|perfect|sounds\s+good|will\s+do|me\s+too|same|agreed|good\s+idea|i'?m\s+in|in|count\s+me\s+in|lol|haha|nice|cool|awesome|congrats|welcome)\b", re.I)
ACK_WORDS = 6                       # an answer that is only a word or two of agreement is short: at most this many words


def _acknowledged(c: _Chat, i: int) -> bool:
    """In a group chat with no reply links: is message i answered? The next message by someone else answers it when that someone is named in it, when it names the writer, or when it is a short word of agreement that is not already the answer to a message that named that person.
    A proxy: from the words alone a group's answer cannot always be told from a remark to everyone."""
    x = c.m[i]["speaker"]; j = next((q for q in range(i + 1, len(c.m)) if c.m[q]["speaker"] != x), None)
    if j is None: return False
    if j in c.reply and c.reply[j] == i: return True
    r = c.m[j]["speaker"]
    if r in c.named(i) or x in c.named(j): return True
    if c.named(j) or W.words(str(c.m[j].get("text") or "")) > ACK_WORDS or not ANSWER_TOKEN.match(str(c.m[j].get("text") or "")): return False
    return not any(r in c.named(q) and c.m[q]["speaker"] != x for q in range(max(0, j - 3), j))        # "Will do." after "Kurt, bring the dice" answers that message, not the one before it


def _named_exclusion(c: _Chat, skip: set, p: Mapping) -> list[dict]:
    """Exclusion in a group chat that has no reply links (so who answered whom cannot be read from the links): by words. A person is left out when nobody ever names them and none of their messages is answered (`_acknowledged`) while at least one other person's messages mostly are, and at least 3 of their
    messages are each followed by two or more messages from others before they write again. A proxy for "the group stops answering one person"; the finding says basis "words". A group that answers nobody cannot be read this way."""
    out = []; rate = {}; named = {x: sum(1 for i in range(len(c.m)) if x in c.named(i)) for x in c.speakers}              # a person the others name is not left out, even when most of their lines get no answer in words
    for x in c.speakers:
        idx = [i for i, m in enumerate(c.m) if m["speaker"] == x]; got = [_acknowledged(c, i) for i in idx if any(c.m[j]["speaker"] != x for j in range(i + 1, len(c.m)))]
        rate[x] = (sum(got) / len(got)) if got else None
    for x in c.speakers:
        idx = [i for i, m in enumerate(c.m) if m["speaker"] == x]
        if x in skip or len(idx) < 3 or rate[x] != 0 or named[x] or not any((r or 0) >= 0.5 for y, r in rate.items() if y != x): continue
        ign = []
        for r, i in enumerate(idx):
            end = idx[r + 1] if r + 1 < len(idx) else len(c.m)
            if sum(1 for j in range(i + 1, end) if c.m[j]["speaker"] != x) >= 2: ign.append(i)
        if not ign: continue
        lvl = 1; q2 = q3 = None
        if len(ign) >= p["q2_events"]:
            lvl = 2; q2 = c.m[ign[p["q2_events"] - 1]]["n"]; seen = 0
            for j in range(ign[p["q2_events"] - 1] + 1, len(c.m)):
                if c.m[j]["speaker"] != x: seen += 1
                if seen >= p["q3_messages"]: lvl = 3; q3 = c.m[j]["n"]; break
        out.append({"person": x, "role": "excluded", "form": "exclusion", "level": lvl, "level_name": QNAMES[lvl], "toward": None, "q1_ns": [c.m[i]["n"] for i in ign], "q2_n": q2, "q3_n": q3, "events": {"unanswered": len(ign), "late": 0}, "pause": None, "return": None, "hindsight": False, "pursuit": None,
                    "says": SAYS["exclusion"], "confidence": "possible" if lvl == 1 else "pattern", "basis": "words",
                    "questions": [{"q": 1, "answer": "not needed: others are answered and this person is not (the contrast is the evidence)"}, {"q": 2, "answer": "no announcement"}, {"q": 3, "answer": "the group toward one person: exclusion"}, {"q": 4, "answer": "others keep talking to each other"}, {"q": 5, "answer": "no return" if lvl >= 2 else "too early to say"}]})
    return out


def _effort_fell(c: _Chat, w: str, before: int, p: Mapping) -> bool:
    """The silent person's last two messages before the silence were short against that person's own earlier messages (fading: effort falls with no fight)."""
    mine = [c.m[i] for i in range(before) if c.m[i]["speaker"] == w]
    if len(mine) < 4: return False
    words = [W.words(str(m.get("text") or "")) for m in mine]; usual = median(words[:-2])
    return usual >= p["min_effort_words"] and all(x <= max(4, 0.5 * usual) for x in words[-2:])


def _pursues(c: _Chat, members: Sequence[int], ev_ns: set) -> dict:
    ci = [c.m[i]["n"] for i in members if W.checkin(str(c.m[i].get("text") or "")) or A.PING_BARE.match(str(c.m[i].get("text") or "")) or PURSUE_WORDS.search(str(c.m[i].get("text") or ""))]
    qs = [c.m[i]["n"] for i in members if CHECK_WORDS.search(str(c.m[i].get("text") or ""))]; nos = [c.m[i]["n"] for i in members if c.m[i]["n"] in ev_ns]
    return {"check_ins": ci, "questions": qs, "after_no": nos, "present": bool(ci or qs or nos)}


def _tension_positions(fem: Mapping, c: _Chat) -> dict:
    """Where tension is present, by message number: T, T-prime, an I or later mark, a message at stage 1 or more, and an action indicator that stands (the tension layer, when it ran)."""
    ns: dict = {}
    for m in fem.get("marks") or []:
        if m.get("track") == "loud" and m.get("mark") in ("T", "I", "E", "B"): ns.setdefault(m["n"], m["mark"])
    for ex in fem.get("exchange_results") or []:
        for x in (ex.get("loud") or {}).get("by_message") or []:
            if x["stage"] >= 1: ns.setdefault(x["n"], "S%d" % x["stage"])
    tn = fem.get("tension") or {}
    for r in tn.get("t_react") or []: ns.setdefault(r["n"], "T-prime")
    for a in tn.get("actions") or []:
        if a.get("stands"): ns.setdefault(a["n"], a["code"])
    return ns


def quiet_read(fem: Mapping, msgs: Sequence[Mapping], names: Mapping[str, str] | None = None) -> dict:
    """The quiet track in its four forms for a FEM result and the run's messages (fem_adapter.fem_messages). Never raises; a result FEM did not read, or read from words and order only, has no quiet track and says so."""
    p = params_for((fem.get("profile") or {}).get("name"))
    if fem.get("status") != "read" or fem.get("mode") == "order_only": return {"status": "off", "reason": "FEM did not read this chat with times: the quiet track needs reply times.", "findings": [], "pauses": [], "top": None, "params": p}
    c = _Chat(msgs, names, p); c.k = int((fem.get("profile") or {}).get("ignored_after_k") or fem.get("behaviour", {}).get("ignored_after_k") or 2)
    tens = _tension_positions(fem, c); tpos = sorted(c.pos[n] for n in tens if n in c.pos)
    marks = {m["mark"]: m["n"] for m in reversed(fem.get("marks") or []) if m.get("track") == "loud" and m.get("mark") in ("I", "E")}
    fight_pos = min([c.pos[n] for n in (marks.get("I"), marks.get("E")) if n in c.pos], default=None)
    esc04 = {e["n"] for e in fem.get("events") or [] if "ESC-04" in (e.get("codes") or ()) and e.get("counts") and e.get("kind") == "harm"}
    findings: list[dict] = []; pauses = _find_pauses(c, tpos[0] if tpos else None, p)
    # -- exclusion: the group stops answering one person (the existing track's reading, with the ten-message rule for Q3)
    excluded: set = set()
    per = {x["n"]: x for x in (fem.get("behaviour") or {}).get("per_message") or []}
    for ex in fem.get("exchange_results") or []:
        for q in ex.get("quiet") or []:
            if q["stage"] < 1: continue
            lvl, q3 = q["stage"], q.get("q3_n")
            if lvl == 2 and q.get("q2_n") is not None:
                seen = 0; after = [n for n in ex["ns"] if n in c.pos and c.pos[n] > c.pos[q["q2_n"]]]
                for n in after:
                    sp = c.m[c.pos[n]]["speaker"]
                    if sp == q["person"]:
                        if per.get(n, {}).get("answered_by") is not None: break
                        continue
                    seen += 1
                    if seen >= p["q3_messages"]: lvl, q3 = 3, n; break
            excluded.add(q["person"])
            findings.append({"person": q["person"], "role": "excluded", "form": "exclusion", "level": lvl, "level_name": QNAMES[lvl], "toward": None, "q1_ns": list(q.get("ignored_ns") or []), "q2_n": q.get("q2_n"), "q3_n": q3, "events": {"unanswered": len(q.get("ignored_ns") or []), "late": 0},
                             "pause": None, "return": None, "hindsight": False, "pursuit": None, "says": SAYS["exclusion"], "confidence": "possible" if lvl == 1 else "pattern",
                             "questions": [{"q": 1, "answer": "not needed: the group answers others and skips this person (the contrast is the evidence)"}, {"q": 2, "answer": "no announcement"}, {"q": 3, "answer": "the group toward one person: exclusion"}, {"q": 4, "answer": "others keep talking to each other"}, {"q": 5, "answer": "no return" if lvl >= 2 else "too early to say"}]})
    if c.group and (fem.get("behaviour") or {}).get("reply_basis") == "order":
        for f in _named_exclusion(c, excluded, p): excluded.add(f["person"]); findings.append(f)
    # -- one person toward one other: withdrawal, push and pull, the calming pause (the five questions, in order)
    for w in c.speakers:
        for p_ in c.speakers:
            if w == p_ or p_ in excluded: continue
            for s in _stretches(c, w, p_):
                i0 = s["members"][0]; qa: list[dict] = []
                ev = _events(c, s, p); n_un, n_late = len(ev["unanswered"]), len(ev["late"])
                if n_un + n_late == 0: continue
                last_w = next((q for q in range(i0 - 1, -1, -1) if c.m[q]["speaker"] == w), None)
                # 1. tension before the silence?
                before = [n for n in tens if n in c.pos and c.pos[n] <= i0]
                qa.append({"q": 1, "answer": ("yes: " + ", ".join(f"{tens[n]} at {n}" for n in sorted(before, key=lambda n: c.pos[n])[:3])) if before else "no: rest, work or sleep, no mark"})
                if not before: continue
                # 2. announced, with a reason or a time?
                pz = next((z for z in pauses if last_w is not None and z["n"] == c.m[last_w]["n"]), None)
                qa.append({"q": 2, "answer": (f"yes: a pause announced at {pz['n']} ({pz['read']}); it " + {"kept": "ended with a warm or neutral return", "cold_return": "ended with a cold return", "expired": "ran past the stated time with no return", "open": "was still inside the stated time when the chat ended"}[pz["outcome"]]) if pz else "no"})
                if pz and pz["d"]:
                    findings.append({"person": w, "role": "pause", "form": "calming_pause", "level": 0, "level_name": QNAMES[0], "toward": p_, "q1_ns": [], "q2_n": None, "q3_n": None, "events": {"unanswered": n_un, "late": n_late}, "pause": pz, "return": {"n": pz["return_n"], "class": pz["return_class"]} if pz["return_n"] else None,
                                     "hindsight": pz["outcome"] == "kept", "pursuit": None, "says": SAYS["calming_pause"], "confidence": None, "questions": qa + [{"q": 3, "answer": "one person toward one other"}, {"q": 4, "answer": "not needed: announced"}, {"q": 5, "answer": "a warm or neutral return shows a pause" if pz["outcome"] == "kept" else "still inside the stated time"}]})
                    continue
                # 3. who is silent toward whom?
                qa.append({"q": 3, "answer": f"{w} toward {p_}" + (" in a group" if c.group else " in a pair")})
                # 4. active elsewhere? how does the other side behave?
                end_i = s["ans"] if s["ans"] is not None else len(c.m)
                elsewhere = c.group and any(c.m[q]["speaker"] == w and not c.to(q, p_) for q in range(i0, end_i))
                purs = _pursues(c, s["members"], esc04)
                fight = fight_pos is not None and fight_pos <= i0
                if elsewhere: form = "punitive_silence"; why4 = f"{w} writes to others in the same stretch and skips {p_}"
                elif fight: form = "stonewalling"; why4 = f"the silence comes after an I or an E ({', '.join(f'{k} at {marks[k]}' for k in ('I', 'E') if k in marks)}) and the other side keeps writing"
                elif purs["present"]: form = "push_pull"; why4 = f"{p_} checks in, asks again or presses while {w} answers late, briefly or not at all"
                elif _effort_fell(c, w, i0, p): form = "fading"; why4 = f"{w}'s effort fell with no fight and {p_} does not pursue"
                else: form = "withdrawal"; why4 = "messages waited after tension, with no sign of a fight, pursuit or a fall in effort"
                qa.append({"q": 4, "answer": why4})
                # 5. how does it end?
                ret = c.m[s["ans"]] if s["ans"] is not None else None; cls = return_class(ret.get("text")) if ret is not None else None
                lifted = bool(pz and pz["outcome"] in ("expired", "cold_return"))
                if ret is not None and cls in ("warm", "neutral") and not lifted:
                    qa.append({"q": 5, "answer": f"a {cls} return at {ret['n']}: the silence was a pause, read in hindsight"})
                    findings.append({"person": w, "role": "pause", "form": "calming_pause", "level": 0, "level_name": QNAMES[0], "toward": p_, "q1_ns": [], "q2_n": None, "q3_n": None, "events": {"unanswered": n_un, "late": n_late}, "pause": pz, "return": {"n": ret["n"], "class": cls},
                                     "hindsight": True, "pursuit": None, "says": SAYS["calming_pause"], "confidence": None, "questions": qa})
                    continue
                qa.append({"q": 5, "answer": (f"a cold return at {ret['n']}" if ret is not None and cls == "cold" else f"a return that announces another pause at {ret['n']}" if ret is not None else "no return") + (": the pause did not hold" if lifted else "")})
                # levels
                lvl = 1; q2 = q3 = None; members_n = [c.m[i]["n"] for i in s["members"]]
                if n_un >= p["q2_events"]:
                    lvl = 2; q2 = c.m[sorted(ev["unanswered"])[p["q2_events"] - 1]]["n"]
                    gone = [e for e in (fem.get("behaviour") or {}).get("presence") or [] if e.get("speaker") == w and e.get("presence") == "left" and c.pos.get(e["n"], -1) > i0]
                    if len(s["members"]) >= p["q3_messages"]: lvl = 3; q3 = members_n[p["q3_messages"] - 1]
                    elif gone: lvl = 3; q3 = gone[0]["n"]
                form = "calming_pause_expired" if lifted else form
                if form == "calming_pause_expired": qa[-1]["answer"] += " (read as withdrawal)"
                findings.append({"person": w, "role": "withdrawing", "form": form, "level": lvl, "level_name": QNAMES[lvl], "toward": p_, "q1_ns": [c.m[i]["n"] for i in sorted(ev["unanswered"] + ev["late"])], "q2_n": q2, "q3_n": q3, "events": {"unanswered": n_un, "late": n_late}, "pause": pz,
                                 "return": {"n": ret["n"], "class": cls} if ret is not None else None, "hindsight": False, "pursuit": {"pursuer": p_, **purs} if (purs["present"] and form in ("push_pull", "calming_pause_expired", "stonewalling", "withdrawal")) else None,
                                 "says": SAYS[form], "confidence": "possible" if lvl == 1 else "pattern", "questions": qa})
    merged: dict = {}                                                                                    # one reading per person and the one they are silent toward: the levels of the separate silences are not added, the events are
    for f in [f for f in findings if f["role"] == "withdrawing"]:
        k = (f["person"], f["toward"]); g = merged.get(k)
        if g is None: merged[k] = dict(f, stretches=1)
        else:
            best = f if (f["level"], 1) >= (g["level"], 0) else g
            merged[k] = dict(best, events={"unanswered": g["events"]["unanswered"] + f["events"]["unanswered"], "late": g["events"]["late"] + f["events"]["late"]}, q1_ns=sorted(set(g["q1_ns"]) | set(f["q1_ns"])), stretches=g["stretches"] + 1, level=max(g["level"], f["level"]))
            merged[k]["level_name"] = QNAMES[merged[k]["level"]]
    findings = [f for f in findings if f["role"] != "withdrawing"] + list(merged.values())
    for pz in pauses:                                                                                   # an announced pause that is still on, or ended well, is reported even when no message waited long enough to measure
        if pz["d"] and not any(f.get("pause") and f["pause"]["n"] == pz["n"] for f in findings):
            after = [m for m in c.m[c.pos[pz["n"]] + 1:] if m["speaker"] != pz["person"]] if pz["n"] in c.pos else []
            if after: findings.append({"person": pz["person"], "role": "pause", "form": "calming_pause", "level": 0, "level_name": QNAMES[0], "toward": after[0]["speaker"], "q1_ns": [], "q2_n": None, "q3_n": None, "events": {"unanswered": 0, "late": 0}, "pause": pz, "return": {"n": pz["return_n"], "class": pz["return_class"]} if pz["return_n"] else None,
                                       "hindsight": pz["outcome"] == "kept", "pursuit": None, "says": SAYS["calming_pause"], "confidence": None, "questions": [{"q": 2, "answer": f"yes: a pause announced at {pz['n']} ({pz['read']})"}]})
    # the top finding: the highest level, then the latest; a pause or a hindsight pause is Q0 and never the top of the quiet track
    live = [f for f in findings if f["level"] >= 1]; top = max(live, key=lambda f: (f["level"], f["q1_ns"][-1] if f["q1_ns"] else 0), default=None)
    if top is None: top = next((f for f in reversed(findings) if f["form"] == "calming_pause"), None)
    return {"status": "on", "params": p, "findings": findings, "pauses": pauses, "top": top, "people": [{"person": f["person"], "form": f["form"], "level": f["level"], "toward": f["toward"]} for f in findings]}


def apply(fem: dict, msgs: Sequence[Mapping], parts: Sequence[str], names: Mapping[str, str] | None = None, pursuit_ns: Sequence[int] = ()) -> dict:
    """Writes `fem["model_v2"]` for a FEM result, in place (new key only; no existing key changes): the kind of I of every I message, the threats that stood alone, what the delay rule and the pursuit rule found (from the tension layer's own result when it ran) and the quiet track in its four forms.
    `parts`: which parts are on (config.model_v2_parts). `pursuit_ns`: the messages the pursuit rule proposed as pressure before FEM read the chat. Never raises."""
    info: dict = {"on": True, "parts": list(parts), "model_text": "docs/FEM_THEORETICAL_MODEL.md", "i_kind": None, "held_threats": None, "delay": None, "pursuit": None, "quiet": None}
    try:
        fem["model_v2"] = info
        if fem.get("status") != "read": info["reason"] = "FEM did not read this chat"; return fem
        info["i_kind"] = i_kinds(fem)
        if "threat" in parts: info["held_threats"] = held_threats(fem)
        tn = fem.get("tension") or {}; acts = tn.get("actions") or []
        if "delay" in parts: info["delay"] = {"carry_open": bool(tn.get("on")), "late_replies": [a["n"] for a in acts if a["code"] == "TA-7"], "silences": [a["n"] for a in acts if a["code"] == "TA-20" and a.get("stands")], "rule": "once tension is present an unanswered message counts at any hour and the exchange stays open until someone answers or the chat ends"}
        if "pursuit" in parts: info["pursuit"] = {"proposed_as_pressure": sorted(pursuit_ns), "check_in_indicators": [a["n"] for a in acts if a["code"] in ("TA-10", "TA-11")], "pressure_after_refusal": list(tn.get("pressure_after_refusal") or [])}
        if "quiet" in parts: info["quiet"] = quiet_read(fem, msgs, names)
    except Exception as e:                                                                                  # noqa: BLE001
        info["reason"] = f"the model_v2 reading failed ({type(e).__name__}); nothing else in the result changed"
    return fem
