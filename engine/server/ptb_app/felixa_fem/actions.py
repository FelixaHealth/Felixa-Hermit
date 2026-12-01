"""Action indicators of T (owner decision 2026-12-01, docs/MARKS_DEFINITIONS_v2_DRAFT.md, section T): what the message marked T does, measured against the sender's OWN baseline (their last 5 messages in the chat). Pure word and number rules, no model:
same input, same output. Every threshold is a STARTING VALUE, not tuned on any human label.
  TA-1  less effort (a short message that is friendly or asks a question is not less effort): at most half the sender's usual length (words) AND at most 4 words, or only a curt word (ok, k, fine, sure, whatever, idc, hm, "if you say so"). A person whose usual message is itself that short does not trigger it (an always-terse person).
  TA-3  more distance: a small phrase list for formal or distancing wording (warmth.distance plus FORMAL below)
  TA-6  a limit or a no (the refusal reading FEM already has: the checked "boundary" events, BND). A refusal is not an attack.
  TA-7  a late reply: at least 3 times the sender's usual reply gap, only when the chat has times
  TA-8  a tense attribute on the sender: a message that carries a tense tag from the tension layer (the AI; felixa_fem/tension.py) and is not an attack
Code rules of the proposed set (spec section 3b), each one SWITCHABLE with the `options` list (default: only the five of section 3, TA-1 TA-3 TA-6 TA-7 TA-8; the whole tension layer is itself OFF by default). All are weak. UNTUNED starting values:
  TA-9  flooding: 3 messages in a row by one sender within 10 minutes with no reply between, short fragments (median at most 4 words) or 5 in a row; a sender who already flooded earlier in the chat is not flagged again
  TA-10 repetition: the same or near-identical text sent again (2 times weak, 3 or more strong); a few acknowledgement words are not repetition
  TA-11 check-in pings: warmth.checkin or a bare "??" / "hello?" right after the sender's own unanswered message; one polite nudge is not T, a second ping is
  TA-12 mass mention: @everyone, @here, @all, @channel, or three or more @names; not an announcement of a plan or event
  TA-15 punctuation or capitalisation shift against the sender's own last messages ("Fine.", "k.", "ok..."; a casual writer who turns formal; a formal writer who turns bare)
  TA-16 a cool emoji (thumbs-up, slight smile, neutral face, eye-roll ...) or a sticker as the only reply to a long, personal or asking message; not for a sender who often replies with emoji
  TA-20 withdrawal signs code can read: leaves or mutes the chat, deletes or unsends a message, and a silence of at least 3 times the usual gap inside the exchange (delay rule below)
  TA-23 reduced reciprocity: after asking questions in their turns, the sender asks none for 3 turns in a row while the other side does
  TA-24 initiative drop: the sender started at least half of the earlier exchanges (at least 2) and then 3 exchanges in a row are started by the other side; the mark is the sender's first message in the third one
  Pressure after a refusal: TA-9, TA-10, TA-11 and TA-12 right after a clear no to the same sender are NOT T (they are I, pressure after a refusal): no indicator, and `pressure_after_refusal` lists them.
Delays (TA-7 and the silence of TA-20, owner decision 2026-12-01): a gap is measured inside ONE exchange against the sender's usual gap there, never across a long break (more than BREAK_HOURS between two messages starts a new exchange). While no tension is present
in the exchange, a gap that crosses the sender's usual sleeping hours (23:00 to 07:00 in the chat's own clock; the sender's own quiet hours when their messages show them) is ignored. When tension is already present in the exchange (an earlier tense tag, an earlier standing action
indicator or a message the caller names in `tense_ns`, such as the T the old rule placed), the sleeping-hours exception is NOT applied and the exchange is not cut by a long break (up to CARRY_HOURS): a long silence after tension is withdrawal and counts, whatever the hour.
Not read here, said so in the result: TA-2 (less warmth), TA-4 (withheld engagement), TA-5 (flat or negative evaluation). They need more than a word list can judge; the AI's tags cover part of TA-4 (dismissive) and TA-5 (sarcasm).
The first message of a chat has no baseline: only TA-6 and TA-8 can apply to it. A sender needs at least BASE_MIN earlier messages for TA-1 and TA-7. Friendly banter (the caller's `is_banter`: laughter or a fond word) carries no action indicator.
TA-1, TA-6 and TA-7 are WEAK: on their own they place T only when the next reply by someone else (within 3 messages) is not warm (one "ok" in a fast chat when the reply stays warm is not T); with no reply yet they stand alone. TA-3 and TA-8 are strong.
Pure standard library plus warmth.py; imports nothing from the app."""
from __future__ import annotations
import re
from statistics import median
from typing import Any, Callable, Mapping, Sequence

from . import warmth as W
from . import refusals as RF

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
# The fixes of docs/CASE_STUDIES_AND_PRACTICE.md ("After the fixes"), each behind the engine option `action_fixes` (OFF by default; the `fixes` argument below). Starting values, written before the untouched chats were run.
POLITE = re.compile(r"^\W*(?:(?:and\s+)?(?:you|u)(?:\s+too)?\W+)?(?:thanks?|thank\s+you|thx|ty|you(?:'re|\s+are)\s+welcome|welcome|my\s+pleasure|pleasure|no\s+problem|no\s+worries|np|anytime|cheers|(?:good\s?)?bye|goodbye|farewell|see\s+you|take\s+care|have\s+a\s+(?:nice|good|great|lovely)|good\s+(?:morning|night|evening|afternoon)|you\s+too|same\s+to\s+you|of\s+course|certainly|will\s+do|likewise)\b", re.I)          # a polite closer, thanks or a greeting: never less effort
THANKS = re.compile(r"\b(?:thanks?|thank\s+you|thx)\b", re.I)
BID = re.compile(r"\?|\b(?:please|can\s+you|could\s+you|would\s+you|will\s+you|let'?s|we\s+(?:should|could|can|will)|shall\s+we|how\s+about|do\s+you\s+want|want\s+to|need\s+you|let\s+me\s+know|remember\s+to|don'?t\s+forget|if\s+you\s+can|i(?:'ll|\s+will)\s+\w+)\b", re.I)          # what a short reply answers: a question, a request, a proposal or a plan put to the sender (a thanks or a compliment is none of these)
FRIENDLY_CANCEL = re.compile(r"\b(?:thanks|thank you|thx|great|lovely|glad|happy|perfect|awesome|sounds good|no worries|no problem)\b|[:;]-?[)D]|[\U0001F600-\U0001F64F\u2764]", re.I)          # FRIENDLY without "sorry": an apology is not a warm reply (the cancel test of a weak indicator)
BREAK_HOURS = 3.0               # more than this between two messages ends the exchange (no delay indicator across it) ...
CARRY_HOURS = 24.0              # ... unless tension is present: then a silence counts up to this long
SLEEP_START, SLEEP_LEN = 23, 8  # the default sleeping hours: 23:00 to 07:00 in the chat's own clock (the times as the chat shows them)
SLEEP_SHARE = 0.5               # a gap "crosses" the sleeping hours when at least this share of it lies inside them
QUIET_MIN_MSGS, QUIET_MIN_RUN = 30, 4      # the sender's own quiet hours need this many timed messages and a run of at least this many hours with none
SILENCE_MIN_GAPS = 2            # TA-20 silence: at least this many earlier gaps of the one who ends the silence, inside the exchange
FLOOD_N, FLOOD_SECONDS, FLOOD_WORDS, FLOOD_LONG = 3, 600.0, 4, 5
PING_MIN_GAP = 60.0
REPEAT_RATIO, REPEAT_RECENT = 0.9, 8
TREND_TURNS, TREND_BASE_TURNS, INIT_STARTS, INIT_BASE_MIN = 3, 2, 3, 2
DEFAULT_OPTIONS = ("TA-1", "TA-3", "TA-6", "TA-7", "TA-8")                    # what the spec's section 3 already uses
NEW_OPTIONS = ("TA-9", "TA-10", "TA-11", "TA-12", "TA-15", "TA-16", "TA-20", "TA-23", "TA-24")
ALL_OPTIONS = DEFAULT_OPTIONS + NEW_OPTIONS
WEAK = ("TA-1", "TA-6", "TA-7") + NEW_OPTIONS
NOT_READ = ("TA-2", "TA-4", "TA-5")
DELAY = ("TA-7", "TA-20")
CLEAR_NO = re.compile(r"\b(?:i said no|no,? thanks|no,? thank you|not now|not interested|i don'?t want to|i do not want to|please stop|stop asking|stop messaging|leave me alone|the answer is no|my answer is no|i can'?t (?:do|come|make|help|join|go|take|cover|lend|give|meet)|i won'?t)\b|^\W*no\b[,.!]|^\W*no\W*$", re.I)
PING_BARE = re.compile(r"^\W*(?:\?{2,}|(?:hello+|hey+|hi+|yo+|helloo+)\s*\?+|anyone\s*\?+|\?\s*\?)\W*$", re.I)
SOFT = re.compile(r"\b(?:no rush|when you (?:can|get a chance|have a (?:moment|minute))|whenever|if you (?:have|get) (?:a )?(?:moment|chance|time)|please|thanks|thank you|sorry to bug|just checking in)\b", re.I)
MASS = re.compile(r"@(?:everyone|here|all|channel|room)\b", re.I)
MENTION = re.compile(r"@\w+")
ANNOUNCE = re.compile(r"\b(?:reminder|meeting|party|reunion|dinner|lunch|deadline|welcome|congrats|congratulations|happy birthday|schedule|agenda|potluck|kick-?off|stand-?up)\b", re.I)
STOP_REPEAT = {"ok", "okay", "yes", "yep", "yeah", "nope", "no", "thanks", "thx", "lol", "haha", "hehe", "hi", "hey", "hello", "gg", "wp", "nice", "k", "kk", "thank you"}
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2764\uFE0F\u200d\U0001F3FB-\U0001F3FF]")
STICKER = re.compile(r"^\W*(?:<|\[|\()?\s*(?:sticker|gif|image|photo)(?: omitted| attached)?\s*(?:>|\]|\))?\W*$|\b(?:sticker|gif) omitted\b", re.I)
COOL_EMOJI = set("\U0001F44D\U0001F642\U0001F610\U0001F644\U0001F612\U0001F611\U0001F636\U0001F937\U0001F44C\U0001F643\U0001F615\U0001F624")
LEAVE = re.compile(r"\b(?:left|has left|exited|quit) (?:the )?(?:chat|group|conversation|channel|server|lobby|party|thread|call)\b|^\W*\w+(?: \w+)? left\W*$", re.I)
MUTE = re.compile(r"\bmuted (?:this |the )?(?:chat|group|conversation|notifications|channel)\b|\bturned off notifications\b", re.I)
DELETE = re.compile(r"^\W*(?:this message was deleted|you deleted this message|message (?:deleted|unsent|removed)|\[deleted\]|\(deleted\)|<message deleted>|.{0,40} unsent a message)\W*$", re.I)
PERSONAL = re.compile(r"\b(?:i feel|i felt|i miss|i love|i'?m (?:sad|worried|scared|upset)|how are you|are you ok|are you okay|what do you think)\b", re.I)


def _usual_words(prior: Sequence[Mapping]) -> float | None:
    own = [W.words(m.get("text") or "") for m in prior[-BASE_N:]]
    return median(own) if len(own) >= BASE_MIN else None


def normalise_options(options: Sequence[str] | None) -> tuple[str, ...]:
    """The indicators that are switched on: None gives DEFAULT_OPTIONS (the five of spec section 3); a list keeps only known codes, in order. An empty list switches every action indicator off."""
    if options is None: return DEFAULT_OPTIONS
    want = {str(x).strip().upper() for x in options}
    return tuple(c for c in ALL_OPTIONS if c in want)


def indicators(msgs: Sequence[Mapping], boundary_ns: Sequence[int] = (), tags: Mapping[int, Sequence[str]] | None = None, attack_ns: Sequence[int] = (), is_banter: Callable[[str], bool] | None = None,
               options: Sequence[str] | None = None, tense_ns: Sequence[int] = (), fixes: bool = False, carry_open: bool = False, delay_attack_ns: Sequence[int] | None = None) -> list[dict]:
    """The action indicators of a chat, in message order: [{"n", "code", "weak": bool}] (at most one entry for a code and message). `msgs`: the whole chat in order, each {"n", "speaker", "text", "t"} (t may be None); `boundary_ns`: the messages FEM
    read as a limit or a refusal (BND, counted); `tags`: message number -> the tense kinds the AI proposed for it (any non-empty list gives TA-8); `attack_ns`: messages that are attacks or sit at or after the first I (no TA-8 there: an attack is I, not T);
    `options`: the indicators switched on (see normalise_options; default the five of spec section 3); `tense_ns`: messages the caller already knows to be tense (for example the T the old rule placed): they count as tension present for the delay rule.
    `fixes` (engine option `action_fixes`, OFF by default): TA-1 leaves out polite closers and thanks, and the curt-word rule needs a sender whose usual message is long (LONG_USUAL words) and a message that answers a question, a request, a proposal or a plan, or follows a limit;
    TA-6 also reads the refusals and limits the fixed rule reader finds (felixa_fem/refusals.py), so it no longer depends on the escalation reader's limit event; a weak indicator is cancelled by a warm next reply, and an apology is not warm.
    `carry_open` (engine option `model_v2`, part `delay`; OFF by default): once tension is present the exchange stays open past BREAK_HOURS and past CARRY_HOURS until someone answers or the chat ends (docs/FEM_THEORETICAL_MODEL.md, section 5, point 4). `delay_attack_ns`: with `carry_open`, the messages that are attacks themselves (stage 2 or more, an I, E or B mark); only they carry no delay indicator,
    so a late reply AFTER the first I is read as a delay too (it cannot place T after an I, but the result lists it: the silence after tension is part of the build-up)."""
    opts = set(normalise_options(options)); out: list[dict] = []; tags = tags or {}; attack = set(attack_ns); bnd = set(boundary_ns)
    if fixes: bnd |= set(RF.refusal_ns(msgs))
    def banter(text: str) -> bool:
        try: return bool(is_banter and is_banter(text))
        except Exception: return False                                                                   # noqa: BLE001
    by: dict = {}
    for k, m in enumerate(msgs):
        n, who, text = m["n"], m.get("speaker"), str(m.get("text") or ""); prior = by.setdefault(who, [])
        add = lambda code: out.append({"n": n, "code": code, "weak": code in WEAK}) if code in opts else None
        if n in bnd and n not in attack and not banter(text): add("TA-6")
        if tags.get(n) and n not in attack: add("TA-8")
        near_banter = k > 0 and banter(str(msgs[k - 1].get("text") or ""))                                  # the message before is friendly banter: the same light tone goes on
        if k > 0 and n not in attack and not banter(text) and not near_banter:                                                # the first message of the chat has no baseline: no TA-1 to TA-5 or TA-7 (TA-3 is a phrase list, still not read on it)
            usual = _usual_words(prior); w = W.words(text)
            curt = bool(CURT.match(text)); short = usual is not None and usual >= LONG_USUAL and w <= SHORT_WORDS and w <= HALF * usual and not CLOSER.match(text) and not FRIENDLY.search(text) and "?" not in text
            if fixes:
                if POLITE.match(text) or (w <= SHORT_WORDS and THANKS.search(text)): curt = short = False                                          # a polite closer, thanks or a goodbye is no less effort
                else:
                    if curt: short = False                                                                                                                # a curt word is judged by the curt-word rule only (it is also "short", which would make the length route fire on every "ok")
                    curt = curt and usual is not None and usual >= LONG_USUAL and _bid_before(msgs, k, bnd)                                              # the curt word counts when the sender usually writes more and it answers something put to them
            if usual is not None and usual > TERSE_USUAL and (curt or short): add("TA-1")          # TERSE_USUAL: an always-terse person does not trigger it by being terse
            if W.distance(text) or FORMAL.search(text): add("TA-3")
        prior.append(m)
    extra, _ = _extra(msgs, opts, bnd, attack, banter)
    out += extra
    if opts & set(DELAY):
        tense = {n for n, v in tags.items() if v} | set(tense_ns) | {a["n"] for a in out if a["code"] not in DELAY and (not a["weak"] or stands(a, msgs, None, is_banter, fixes))}
        out += _delays(msgs, opts, tense, set(delay_attack_ns) if (carry_open and delay_attack_ns is not None) else attack, banter, carry_open)
    pos = {m["n"]: k for k, m in enumerate(msgs)}; seen: set = set(); res: list[dict] = []
    for a in sorted(out, key=lambda a: pos.get(a["n"], 0)):
        if (a["n"], a["code"]) not in seen: seen.add((a["n"], a["code"])); res.append(a)
    return res


def _bid_before(msgs: Sequence[Mapping], k: int, refusals: set) -> bool:
    """Does message k answer something put to the sender: the latest message before it by someone else is a question, a request, a proposal or a plan (BID), or a limit (a refusal the rule reader or FEM found)?"""
    who = msgs[k].get("speaker")
    for j in range(k - 1, -1, -1):
        if msgs[j].get("speaker") != who: return bool(BID.search(str(msgs[j].get("text") or ""))) or msgs[j]["n"] in refusals
    return False


def pressure_after_refusal(msgs: Sequence[Mapping], boundary_ns: Sequence[int] = (), attack_ns: Sequence[int] = (), is_banter: Callable[[str], bool] | None = None) -> list[dict]:
    """The messages where TA-9, TA-10, TA-11 or TA-12 would fire right after a clear no to the same sender: [{"n", "code"}]. They are pressure after a refusal (I), not T, so `indicators` leaves them out; this lists them."""
    def banter(text: str) -> bool:
        try: return bool(is_banter and is_banter(text))
        except Exception: return False                                                                   # noqa: BLE001
    return _extra(msgs, set(NEW_OPTIONS), set(boundary_ns), set(attack_ns), banter)[1]


# ---- times: exchanges, sleeping hours, delays --------------------------------------------------------------------------------------------------------------------------------------------

def _time(m: Mapping) -> float | None:
    t = m.get("t")
    try: return None if t is None else float(t)
    except (TypeError, ValueError): return None


def quiet_window(msgs: Sequence[Mapping], who: Any) -> tuple[int, int]:
    """(first hour, length in hours) of the sender's sleeping hours in the chat's own clock: the longest run of clock hours (round the clock) in which the sender wrote nothing, when they have at least QUIET_MIN_MSGS timed messages and the run is at
    least QUIET_MIN_RUN hours long; else the default 23:00 to 07:00."""
    import time as _t
    hours = [_t.gmtime(t).tm_hour for m in msgs if m.get("speaker") == who and (t := _time(m)) is not None]
    if len(hours) < QUIET_MIN_MSGS: return SLEEP_START, SLEEP_LEN
    used = {h for h in hours}; best = (0, 0)
    for start in range(24):
        run = 0
        while run < 24 and (start + run) % 24 not in used: run += 1
        if run > best[1]: best = (start, run)
    return best if best[1] >= QUIET_MIN_RUN and best[1] < 24 else (SLEEP_START, SLEEP_LEN)


def _asleep_share(t0: float, t1: float, window: tuple[int, int]) -> float:
    """The share of the gap t0..t1 that lies inside the sleeping window (hours of the day, round the clock)."""
    if t1 <= t0: return 0.0
    start, length = window; over = 0.0; day = int(t0 // 86400) - 1
    while day * 86400 <= t1:
        a = day * 86400 + start * 3600; b = a + length * 3600; over += max(0.0, min(b, t1) - max(a, t0)); day += 1
    return over / (t1 - t0)


def _delays(msgs: Sequence[Mapping], opts: set, tense: set, attack: set, banter: Callable[[str], bool], carry_open: bool = False) -> list[dict]:
    """TA-7 and the silence of TA-20 with the delay rule: a gap is read inside one exchange; no tension present: a gap across the sender's sleeping hours is ignored, and a gap longer than BREAK_HOURS starts a new exchange; tension present: neither applies (up to CARRY_HOURS)."""
    out: list[dict] = []; start = 0; brk = BREAK_HOURS * 3600; carry = CARRY_HOURS * 3600; quiet: dict = {}
    def gap(j: int) -> float | None:
        a, b = _time(msgs[j - 1]), _time(msgs[j]) if j >= 1 else None
        return None if a is None or b is None or b < a else b - a
    for k in range(1, len(msgs)):
        g = gap(k)
        if g is None: continue
        tension = any(msgs[j]["n"] in tense for j in range(start, k))
        if g > brk:
            if not (tension and (carry_open or g <= carry)): start = k; continue                                        # a new exchange: nothing is measured across the break
        n, who, text = msgs[k]["n"], msgs[k].get("speaker"), str(msgs[k].get("text") or "")
        if n in attack or banter(text): continue
        if not tension:
            window = quiet.setdefault(who, quiet_window(msgs, who))
            if _asleep_share(float(_time(msgs[k - 1])), float(_time(msgs[k])), window) >= SLEEP_SHARE: continue      # no tension: a night gap is sleep, not a late reply
        before = [(j, gap(j)) for j in range(start + 1, k) if gap(j) is not None and gap(j) <= brk]
        if "TA-7" in opts and msgs[k - 1].get("speaker") != who and g >= LATE_MIN_SECONDS:
            own = [x for j, x in before if msgs[j].get("speaker") == who and msgs[j - 1].get("speaker") != who][-BASE_N:]
            if len(own) >= BASE_MIN and g >= LATE_TIMES * median(own): out.append({"n": n, "code": "TA-7", "weak": True})
        if "TA-20" in opts and g >= LATE_MIN_SECONDS:
            last = [x for j, x in before if msgs[j].get("speaker") == who][-BASE_N:]                       # the usual gap of the one who ends the silence (a slow replier is not withdrawing)
            if len(last) >= SILENCE_MIN_GAPS and g >= LATE_TIMES * median(last): out.append({"n": n, "code": "TA-20", "weak": True, "kind": "silence"})
    return out


# ---- the proposed code rules (spec section 3b) ----------------------------------------------------------------------------------------------------------------------------------------------

def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"(.)\1{2,}", r"\1", re.sub(r"[^\w\s@]", "", text.lower()))).strip()


def _emoji_only(text: str) -> list[str] | None:
    """The emoji of a message that holds nothing else (a sticker or GIF marker gives ["sticker"]); None when the message has words."""
    t = text.strip()
    if STICKER.search(t): return ["sticker"]
    chars = [c for c in t if EMOJI.match(c) and c not in "\uFE0F\u200d" and not "\U0001F3FB" <= c <= "\U0001F3FF"]
    rest = EMOJI.sub("", t); return chars if chars and not re.search(r"\w", rest) else None


def _extra(msgs: Sequence[Mapping], opts: set, bnd: set, attack: set, banter: Callable[[str], bool]) -> tuple[list[dict], list[dict]]:
    """(the indicators of the proposed code rules that are switched on, the ones left out as pressure after a refusal)."""
    out: list[dict] = []; pressure: list[dict] = []
    if not opts & set(NEW_OPTIONS): return out, pressure
    text_of = lambda k: str(msgs[k].get("text") or ""); who_of = lambda k: msgs[k].get("speaker"); N = lambda k: msgs[k]["n"]
    brk = BREAK_HOURS * 3600
    def refused(k: int) -> bool:
        """a clear no from someone else to this sender shortly before message k (a no that FEM read as a limit, or a plain no wording)"""
        for j in range(max(0, k - 8), k):
            if who_of(j) != who_of(k) and (N(j) in bnd or CLEAR_NO.search(text_of(j))):
                a, b = _time(msgs[j]), _time(msgs[k])
                if a is None or b is None or b - a <= brk: return True
        return False
    def put(k: int, code: str, weak: bool = True, spam: bool = False, **more) -> None:
        if code not in opts or N(k) in attack or banter(text_of(k)): return
        if spam and refused(k): pressure.append({"n": N(k), "code": code}); return
        out.append({"n": N(k), "code": code, "weak": weak, **more})
    flooded: set = set()
    for k, m in enumerate(msgs):
        text, who = text_of(k), who_of(k); prior = [j for j in range(k) if who_of(j) == who]
        # TA-9 flooding: FLOOD_N in a row by one sender within FLOOD_SECONDS, no reply between; short fragments or a long run; not a sender who already did it earlier
        if "TA-9" in opts and k >= FLOOD_N - 1 and who not in flooded and all(who_of(j) == who for j in range(k - FLOOD_N + 1, k + 1)):
            first = k - FLOOD_N + 1; ts = [_time(msgs[j]) for j in range(first, k + 1)]
            lo, hi = first, k
            while lo > 0 and who_of(lo - 1) == who: lo -= 1
            while hi + 1 < len(msgs) and who_of(hi + 1) == who: hi += 1
            if all(t is not None for t in ts) and ts[-1] - ts[0] <= FLOOD_SECONDS and (median(W.words(text_of(j)) for j in range(first, k + 1)) <= FLOOD_WORDS or hi - lo + 1 >= FLOOD_LONG) and not _burst_before(msgs, who, first):
                flooded.add(who); put(k, "TA-9", spam=True)
        # TA-10 repetition: the same text again, recently, in the same exchange
        norm = _norm(text)
        if "TA-10" in opts and len(norm) >= 4 and norm not in STOP_REPEAT:
            same = [j for j in prior[-REPEAT_RECENT:] if _close(_norm(text_of(j)), norm) and _within(msgs, j, k, brk)]
            if same: put(k, "TA-10", weak=len(same) < 2, spam=True, times=len(same) + 1)
        # TA-11 check-in pings: a ping right after the sender's own unanswered message; one polite nudge is not T
        ping = bool(W.checkin(text) or PING_BARE.match(text))
        if "TA-11" in opts and ping and k > 0 and who_of(k - 1) == who:
            a, b = _time(msgs[k - 1]), _time(msgs[k]); earlier = [j for j in range(max(0, k - 4), k) if who_of(j) == who and (W.checkin(text_of(j)) or PING_BARE.match(text_of(j)))]
            if (a is None or b is None or b - a >= PING_MIN_GAP) and (earlier or not SOFT.search(text)): put(k, "TA-11", spam=True, pings=len(earlier) + 1)
        # TA-12 mass mention
        if "TA-12" in opts and (MASS.search(text) or len(set(x.lower() for x in MENTION.findall(text))) >= 3) and not W.plan(text) and not ANNOUNCE.search(text): put(k, "TA-12", spam=True)
    if "TA-15" in opts: _shift(msgs, put)
    if "TA-16" in opts: _emoji_reply(msgs, put)
    if "TA-20" in opts:
        for k in range(len(msgs)):
            t = text_of(k)
            if W.words(t) <= 8 and (LEAVE.search(t) or MUTE.search(t)): put(k, "TA-20", kind="leaves" if LEAVE.search(t) else "mutes")
            elif DELETE.match(t): put(k, "TA-20", kind="deletes")
    if "TA-23" in opts: _reciprocity(msgs, put)
    if "TA-24" in opts: _initiative(msgs, put)
    return out, pressure


def _burst_before(msgs: Sequence[Mapping], who: Any, k: int) -> list[bool]:
    """the earlier runs of FLOOD_N or more messages by this sender (a habit, not a change) before message k"""
    runs: list[bool] = []; size = 0
    for j in range(k):
        size = size + 1 if msgs[j].get("speaker") == who else 0
        if size == FLOOD_N: runs.append(True)
    return runs


def _close(a: str, b: str) -> bool:
    if not a or not b: return False
    if a == b: return True
    import difflib
    return difflib.SequenceMatcher(None, a, b).ratio() >= REPEAT_RATIO


def _within(msgs: Sequence[Mapping], j: int, k: int, brk: float) -> bool:
    a, b = _time(msgs[j]), _time(msgs[k]); return a is None or b is None or b - a <= brk


def _style(text: str) -> tuple[bool, bool]:
    """(ends with a full stop or ellipsis, starts with a capital letter)"""
    t = text.strip(); return bool(re.search(r"(?:\.|\u2026)\s*$", t)), bool(re.match(r"\W*[A-Z]", t))


def _shift(msgs: Sequence[Mapping], put: Callable) -> None:
    """TA-15: punctuation or capitalisation against the sender's own last BASE_N messages (at least 3 of them)."""
    by: dict = {}
    for k, m in enumerate(msgs):
        who, text = m.get("speaker"), str(m.get("text") or ""); prior = by.setdefault(who, [])
        base = [_style(str(p.get("text") or "")) for p in prior[-BASE_N:]]; prior.append(m)
        if k == 0 or len(base) < 3 or "!" in text or "?" in text or FRIENDLY.search(text) or _emoji_only(text): continue
        stop, cap = _style(text); share_stop = sum(b[0] for b in base) / len(base); share_cap = sum(b[1] for b in base) / len(base); w = W.words(text)
        if stop and w <= 4 and share_stop <= 0.2: put(k, "TA-15", shift="full stop")
        elif stop and cap and w >= 3 and share_stop <= 0.2 and share_cap <= 0.2: put(k, "TA-15", shift="turns formal")
        elif len(base) >= 4 and share_stop >= 0.8 and share_cap >= 0.8 and not stop and not cap and w >= 1: put(k, "TA-15", shift="turns bare")


def _emoji_reply(msgs: Sequence[Mapping], put: Callable) -> None:
    """TA-16: a cool emoji or a sticker as the only reply to a long, personal or asking message, from a sender who does not usually reply that way."""
    for k in range(1, len(msgs)):
        em = _emoji_only(str(msgs[k].get("text") or ""))
        if not em or (em != ["sticker"] and not all(e in COOL_EMOJI for e in em)): continue
        who = msgs[k].get("speaker"); j = next((i for i in range(k - 1, max(-1, k - 4), -1) if msgs[i].get("speaker") != who), None)
        if j is None: continue
        prev = str(msgs[j].get("text") or ""); mine = [str(m.get("text") or "") for m in msgs[:k] if m.get("speaker") == who][-BASE_N:]
        if len(mine) < BASE_MIN or sum(1 for t in mine if _emoji_only(t)) >= 2: continue            # no baseline yet, or this sender often replies with emoji: not a change
        if W.words(prev) >= 8 or "?" in prev or PERSONAL.search(prev) or W.warm(prev): put(k, "TA-16", kind="sticker" if em == ["sticker"] else "emoji")


def _turns(msgs: Sequence[Mapping]) -> list[tuple[Any, list[int]]]:
    out: list[tuple[Any, list[int]]] = []
    for k, m in enumerate(msgs):
        if out and out[-1][0] == m.get("speaker"): out[-1][1].append(k)
        else: out.append((m.get("speaker"), [k]))
    return out


def _reciprocity(msgs: Sequence[Mapping], put: Callable) -> None:
    """TA-23: the sender asked questions in their turns, then asks none for TREND_TURNS turns in a row while the other side keeps asking."""
    turns = _turns(msgs); asks = [any("?" in str(msgs[k].get("text") or "") for k in idx) for _, idx in turns]
    for who in {w for w, _ in turns}:
        mine = [i for i, (w, _) in enumerate(turns) if w == who]
        for pos in range(TREND_TURNS, len(mine)):
            run = mine[pos - TREND_TURNS + 1:pos + 1]; before = mine[:pos - TREND_TURNS + 1]
            if len(before) >= TREND_BASE_TURNS and asks[before[-1]] and sum(asks[i] for i in before) / len(before) >= 0.5 and not any(asks[i] for i in run) and any(asks[i] for i, (w, _) in enumerate(turns) if w != who and run[0] <= i <= run[-1]):
                put(turns[run[-1]][1][0], "TA-23", turns=TREND_TURNS)
                break


def _initiative(msgs: Sequence[Mapping], put: Callable) -> None:
    """TA-24: needs times. Exchanges start after a gap of more than BREAK_HOURS. The sender started at least half of the earlier exchanges (at least INIT_BASE_MIN) and then INIT_STARTS in a row are started by the other side: the mark is the sender's first message in the last of those."""
    brk = BREAK_HOURS * 3600; starts: list[int] = []
    for k in range(len(msgs)):
        if k == 0: starts.append(0); continue
        a, b = _time(msgs[k - 1]), _time(msgs[k])
        if a is None or b is None: return
        if b - a > brk: starts.append(k)
    if len(starts) < INIT_BASE_MIN + INIT_STARTS: return
    owner = [msgs[s].get("speaker") for s in starts]; ends = starts[1:] + [len(msgs)]
    for who in {m.get("speaker") for m in msgs}:
        for i in range(INIT_BASE_MIN, len(starts) - INIT_STARTS + 1):
            before, run = owner[:i], owner[i:i + INIT_STARTS]
            if before.count(who) >= INIT_BASE_MIN and before.count(who) / len(before) >= 0.5 and all(o != who for o in run):
                last = i + INIT_STARTS - 1; mark = next((k for k in range(starts[last], ends[last]) if msgs[k].get("speaker") == who), None)
                if mark is not None: put(mark, "TA-24", exchanges=INIT_STARTS)
                break


def _safe(rule: Callable[[str], bool] | None, text: str) -> bool:
    try: return bool(rule and rule(text))
    except Exception: return False                                                                       # noqa: BLE001


def stands(ind: Mapping, msgs: Sequence[Mapping], is_warm: Callable[[str], bool] | None = None, is_banter: Callable[[str], bool] | None = None, fixes: bool = False) -> bool:
    """Does this indicator place T? A strong one always does. A weak one does unless the next reply by someone else, within REPLY_WITHIN messages, is warm (the one "ok" in a fast chat when the reply stays warm); with no such reply it stands.
    `fixes` (engine option `action_fixes`): an apology ("Sorry ...", "yes sorry") is not a warm reply, so it does not cancel the indicator."""
    if not ind.get("weak"): return True
    pos = next((k for k, m in enumerate(msgs) if m["n"] == ind["n"]), None)
    if pos is None: return False
    who = msgs[pos].get("speaker"); friendly = FRIENDLY_CANCEL if fixes else FRIENDLY; warm = is_warm or (lambda t: W.warm(t) or bool(friendly.search(t)) or _safe(is_banter, t))
    for m in msgs[pos + 1:pos + 1 + REPLY_WITHIN]:
        if m.get("speaker") != who: return not warm(str(m.get("text") or ""))
    return True
