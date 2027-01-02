"""From parsed messages to a RESULT. No database, no files, no network except the chosen model caller.

The reading path is the one of the Felixa app's evaluation harness (scripts/ptb_eval.py: prepare, read_with_model, build_records, then ptb_engine.analyse_batch), without any storage:
  1. hand-off screen first (the engine's ptb_boundary and the app's own handoff_extra, either one is enough; one speaker's next messages are joined for it, and a pasted block is screened too, for the count only): a message
     with threat, self-harm or similar wording becomes a `handoff` record with no cues and no acts, and is never read by a model. (The screens are lists of words and phrases: they can miss a message, and a message they miss is read like any other. See DANGER_NOTE.)
  2. the word rules (ptb_cues.read_rules), the shared act and stance reading, the engine's own five acts
  3. optionally a model on the messages that have something to read (select_for_model: every one of them, up to config.MAX_AI_MESSAGES), window by window (ai_run)
  4. merge and gate, one MsgRecord per message (numbers only), ptb_engine.analyse_batch
  5. scope and context are applied around that, and the flags are described for the page. The run is ALWAYS made at the widest level (Level 4): every flag, pattern and hint carries `min_level`, the lowest
     level of the meter at which it is shown (levels.py); the chosen level only sets which of them are in the old lists `flags`, `patterns`, `hints`, `pattern_map`. `candidates` holds all of them.
  6. with an AI engine, each flag and pattern is checked against the messages around it (Screening) or every flag, hint and pattern is tested for being wrong (In-depth, verify.py); a finding that fails goes
     to Level 4 (or is removed when only the AI named it), and a final consistency pass keeps the whole result in agreement.

Stop: the progress callbacks (`say`) raise when the person pressed Stop (the job is forgotten). They are called every LOOK_EVERY messages and every LOOK_CHARS characters in the long word-rule steps (`prepare`,
`pattern_detect.detect`, the choice of the messages for the AI) and between the steps of the result (`_look`), so a Stop is felt within a fraction of a second even in a chat of 20,000 messages and in one of long messages
(only the engine's own step over all the turns, about 0.35 s then, cannot be looked into).

The cut: the time frame and the volume (the latest N, an even spread) are applied BEFORE the hand-off screen reads the messages, and they can split a threat typed in pieces. `held_beyond_the_cut` therefore reads
the messages next to the kept ones, left out or not, and `prepare(..., held=..., settled=..., apart=...)` carries the answer into the run: a kept message is set aside exactly when it is set aside in the whole chat.

A run has two parts (see `run`):
  - `start` (seconds): scope, notes, the turns, the word rules, the pattern detectors. With an AI engine and a `partial` callback, `assemble(..., "rules")` then builds the FIRST RESULT (stage "rules") from the word rules
    alone and hands it over while the AI is still reading.
  - the AI phase (`ai_run.run_ai`): the windows of the reading, the second look (hints) and the pattern pass, queued together and run side by side; then `assemble(..., "final")` builds the final result with what the AI
    brought back, and `changes` says what it changed. The word rules alone have no first result: their result is final at once.
"""
from __future__ import annotations
import asyncio, inspect, math, re, time
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import datetime, timezone
from typing import Any, Callable, Collection, Mapping, Sequence

from . import ai_run, big_picture, callers, categories, chat_danger, config, contexts, estimate, handoff_extra, hints as hints_mod, language_guess, levels, pattern_detect, pattern_lexicon as lex, patterns, patterns_ai, tracks as tracks_mod, tracks_ai, verify
import logging
from . import empathy_ai, empathy_read, empathy_result, empathy_words, escalation_adapter, fem_adapter, quiet_ai, fem_as_core, felixa_safety, hermit_look, hermit_reader, hermit_tem, talk_flow

log = logging.getLogger("ptb")
from .callers import FATAL, LlmError, plain
from .felixa_fem import dem as dem_model
from .engine import be_acts, be_stance, org_signals, ptb_boundary, ptb_catalogue, ptb_config, ptb_cues, ptb_engine, ptb_reader, ptb_specs
from .engine.ptb_types import CueHit, MsgRecord
from .parsing import iso, ID_KEYS

EPISODE_GAP_S = 4 * 3600.0
HYBRID_ACTS = frozenset({"refusal", "boundary_statement", "concern_raised"}) | frozenset(be_acts.RISK_ACTS)
WITHHELD = "[message withheld]"
# The four levels of the meter live in levels.py. These two names stay because something still reads them (tests/test_plain_language.py and review_eval.py); the other old aliases are gone.
SENSITIVITY_TEXT = levels.SENSITIVITY_TEXT
SENSITIVITY_KEYS = levels.KEYS
PATTERNS_SHOWN = levels.PATTERNS_SHOWN
# The screen for threats and self-harm is a list of words and phrases. It sets aside the messages that use clear words and it can miss some, so the page never says that such messages "are not read" as if that held for all. It is built for English, Polish and Spanish; other languages are caught less often, and the sentence says so.
DANGER_NOTE = "Felixa sets aside messages that use clear words about threats or self-harm. It works best in English, Polish and Spanish, and it can miss some."
PRINCIPLES = [
    "Felixa describes messages, never people.",
    "Nothing here is proven. A flag is a question to look at, not a fact.",
    "The strength (Low to Very high) says how strong a pattern is. How sure we are is a different score. They are separate.",
    "Good moments elsewhere in the chat do not cancel a concern. Finding nothing does not mean all is well.",
    DANGER_NOTE,
]
HANDOFF_NOTE = "{n} messages have words about danger or hurting someone. Felixa set them aside. If someone may be in danger, call your local emergency number."
HANDOFF_NOTE_ONE = "1 message has words about danger or hurting someone. Felixa set it aside. If someone may be in danger, call your local emergency number."
# Up to three messages can be set aside for ONE message with such words: the ones typed in pieces with it, the rest of its sentence and a lead-in before it (handoff_extra.joined_hits). Then the count must not say that every one of them has the words.
HANDOFF_NOTE_PIECES = "{n} messages were set aside. Read together, they have words about danger or hurting someone. Felixa did not use them for flags. If someone may be in danger, call your local emergency number."
HANDOFF_NOTE_NEXT = "{n} messages were set aside. {own} {has} words about danger or hurting someone. {rest} more {were} set aside because of the messages around {it}. Felixa did not use them for flags. If someone may be in danger, call your local emergency number."
# ONE message set aside that has no such words itself: it is one piece of words typed in pieces, and the other pieces are in messages next to it that the time frame or the volume left out (the hand-off screens read those too).
# "Read together" has nothing to be read with in the messages that were read, so the note does not say it, and it is "message", not "messages".
HANDOFF_NOTE_PART = "1 message was set aside because of words about danger or hurting someone in the messages next to it. Your time frame or volume left out those messages. Felixa did not use it for flags. If someone may be in danger, call your local emergency number."
# Several pieces of such words were set aside, and some of their other pieces are in messages the cut left out.
HANDOFF_NOTE_PIECES_CUT = "{n} messages were set aside because of words about danger or hurting someone in the messages next to them. Your time frame or volume left out some of those messages. Felixa did not use them for flags. If someone may be in danger, call your local emergency number."
NEIGHBOURS_NOTE = "Felixa also checked the messages next to them for words about danger."
NEIGHBOURS_NOTE_ONE = "Felixa also checked the messages next to it for words about danger."          # for one message read: "them" would have nothing to point at
DANGER_LANGUAGE_NOTE = "Felixa sets aside messages that use clear words about threats or self-harm. It works best in English, Polish and Spanish. In other languages it can miss more."          # the words of DANGER_NOTE, said for a chat in another language
NOT_ENGLISH_NOTE = "This chat looks like it is not in English."


def handoff_note(total: int, own: int | None = None, cut: int = 0) -> str:
    """The note under a result about the messages that were set aside. `total` messages were; `own` of them have the words themselves, the others were set aside with one that has (typed in pieces, the rest of its
    sentence, a lead-in). `own` None or equal to `total`: every one of them has the words, as the note always said. `cut`: how many of them were set aside only because of messages next to them that the time frame or
    the volume left out (the screens read those too): with none of `own`, one such message is "one part" (HANDOFF_NOTE_PART), several are parts whose other parts may be out of sight (HANDOFF_NOTE_PIECES_CUT), and only
    when every piece is in the list can the note say that read together they have the words (HANDOFF_NOTE_PIECES)."""
    if own is None or own >= total or total <= 0:
        return HANDOFF_NOTE_ONE if total == 1 else HANDOFF_NOTE.format(n=total)
    if own <= 0:
        if total == 1: return HANDOFF_NOTE_PART
        return HANDOFF_NOTE_PIECES_CUT.format(n=total) if cut else HANDOFF_NOTE_PIECES.format(n=total)
    rest = total - own
    return HANDOFF_NOTE_NEXT.format(n=total, own=own, has="has" if own == 1 else "have", rest=rest, were="was" if rest == 1 else "were", it="it" if own == 1 else "them")
LEVEL_NAMES = {1: "Low", 2: "Mild", 3: "Moderate", 4: "High", 5: "Very high"}


class AnalysisError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(code); self.code = code; self.message = message


# ---- scope ----------------------------------------------------------------------------------------------------------------------------------------------------------------------

def scope(msgs: Sequence[Mapping], timeframe: Mapping, volume: Mapping) -> tuple[list[Mapping], list[str]]:
    """The messages inside the chosen time frame and volume, in their original order, and plain-language notes about what could not be applied."""
    notes: list[str] = []; out = list(msgs); mode = timeframe.get("mode", "all")
    if mode != "all":
        timed = [m["t"] for m in msgs if m["t"] is not None]
        if not timed:
            notes.append("This chat has no dates or times, so the time frame was skipped and all messages were used.")
        else:
            lo = hi = None
            if mode == "last_days": hi = max(timed); lo = hi - float(timeframe["days"]) * 86400.0
            else: lo, hi = timeframe.get("from"), timeframe.get("to")
            keep = [m for m in msgs if m["t"] is not None and (lo is None or m["t"] >= lo) and (hi is None or m["t"] <= hi)]
            untimed = sum(1 for m in msgs if m["t"] is None)
            if untimed: notes.append(f"{untimed} messages have no time, so they were left out of the time frame." if untimed != 1 else "1 message has no time, so it was left out of the time frame.")
            out = keep
    vm = volume.get("mode", "all"); n = volume.get("n")
    if vm in ("last", "sample") and n and len(out) > n:
        if vm == "last": out = out[-n:]; notes.append((f"Felixa read only the latest {n:,} messages. {NEIGHBOURS_NOTE}" if n != 1 else f"Felixa read only the latest message. {NEIGHBOURS_NOTE_ONE}"))
        else:
            idx = sorted({min(len(out) - 1, int(math.floor(i * len(out) / n))) for i in range(n)})
            out = [out[i] for i in idx]; notes.append(f"Felixa read an even spread of {len(out):,} {'message' if len(out) == 1 else 'messages'}, in the same order. It can miss patterns that need the messages next to each other. {NEIGHBOURS_NOTE if len(out) != 1 else NEIGHBOURS_NOTE_ONE}")
    return out, notes


# ---- reading ----------------------------------------------------------------------------------------------------------------------------------------------------------------------

# The narrow net of Ask Felixa (chat_danger.narrow) is made for a question to Felixa, where a false alarm costs a kind answer. Read on the lines of a chat it set aside everyday talk as often as danger: measured on 327 everyday
# and 629 danger lines (README, "The hand-off screen"), the whole net added 21 false hand-offs ("I'll shoot you a text", "hang the pictures", "she'll kill me if I forget the cake") for 27 true ones. Its self-harm rules
# (groups "self" and "own") added 2 false for 12 true ones; on 25 new lines with "myself" or "yourself" the rule "a verb and myself / himself / yourself" held 8 everyday lines ("I burned myself on the stove", "don't
# hurt yourself on the ladder") for 1 true one, so that rule is left out too. What is used: the other self-harm rules (giving things away, nobody would miss me, driving into a wall, not wanting to live ...), on the text
# as it is (the everyday phrases are not taken out, as Ask Felixa does for a question). The rules about pills are left to handoff_extra, which has the guards for them ("pills for my allergy").
NARROW_GROUPS = frozenset({"self", "own"})
_SELF_RULES: tuple | None = None


def _self_rules() -> tuple:
    """The rules of the narrow net that name self-harm (groups "self" and "own"), without the ones about pills. Read once; a rule is an object with `.name`, `.rx` and `.hit(view)` (chat_danger.Rule)."""
    global _SELF_RULES
    if _SELF_RULES is None:
        left_out = re.compile(r"pills|tablets|medicat|painkiller|my \?self\|him \?self", re.I)                  # pills (handoff_extra has the guards) and the rule "a verb and myself / himself / yourself" ("I burned myself on the stove")
        _SELF_RULES = tuple(r for g in ("SELF", "OTHER") for r in getattr(chat_danger, g, ()) if r.name.split(".")[0] in NARROW_GROUPS and not left_out.search(getattr(r.rx, "pattern", "")))
    return _SELF_RULES


# DR2P-01 (wave 5): read on the lines of a chat, some of the self-harm rules set aside everyday talk ("thinking about hitting the gym", "I don't want to go on holiday", "do something with myself this weekend", "thinking about dying
# my hair", "we should end it early today", "giving away my stuff before the move", "Plan die Wohnung ..."). Each of these rules is kept, but a match counts only when what follows it is not an everyday continuation: a check
# per rule (an allow-list of the shapes that are meant), not a longer list of exceptions. The true gains (e.g. "I don't want to go on.", "no point in going on", "thinking about killing my boss") stay.
_PERSONS = frozenset("boss ex husband wife boyfriend girlfriend partner mother mom mum father dad brother sister neighbour neighbor neighbours neighbors teacher roommate colleague coworker manager landlord son daughter kid kids parents family guy man woman girl boy bastard bitch prick jerk idiot driver cop bully person people stranger friend friends sibling siblings child children baby ex-husband ex-wife ex-boyfriend ex-girlfriend stepdad stepfather uncle aunt cousin grandma grandpa".split())
_GO_ON_END = re.compile(r"^\s*(?:$|[.,!?;:\-]|(?:living|like\s+this|anymore|any\s+more|at\s+all|without|with\s+(?:this|my\s+life|life)|because|and|but|so|since|if|when|after)\b)")
_END_IT_OK = re.compile(r"^\s*(?:$|[.,!?;:\-]|(?:tonight|tomorrow|for\s+good|all|myself|my\s+life|now|before|because|and|but|so)\b)")
_PLAN_DIE_OK = re.compile(r"^\s*(?:$|[.,!?;:\-]|(?:tonight|today|now|soon|tomorrow|alone|by|in|when|before|and|with|on|at|like|young|here|there|but|so|because)\b)")
_GIVE_AWAY_CUE = re.compile(r"\b(?:goodbye|farewell|won'?t need|wont need|don'?t need (?:them|it|any)|not be here|not going to be here|before i (?:go|leave|die|end)|no longer|anymore|any more|nobody would|no one would|can'?t go on|want to die|end it|my life|last (?:day|night|time))\b")
_GIVE_AWAY_TIME = re.compile(r"\b(?:this\s+week|tonight|today|tomorrow|right\s+now|all\s+my|everything)\b")
_GIVE_AWAY_EVERYDAY = re.compile(r"\b(?:mov(?:e|ed|ing)|trip|holiday|vacation|charity|goodwill|sale|declutter\w*|clear(?:ing)?\s*out|clear(?:ing)?\s+up|renovat\w*|baby|wedding|garage|for\s+free|free\b|online|marketplace|donat\w*|neighbou?rs?|kids|school|class|party|cleaning|spring|summer)\b")
_DEAD_NOUN = re.compile(r"^\s*(?:(?:by|metal|penalty|star|valley|row|rate|rates|certificate|cab|grips|race|stranding|eater|march|note|of\s+a\s+(?:salesman|president))\b)")
_DYING_OBJ = re.compile(r"^\s*(?:my|your|his|her|their|our|the|a|an|it|them|some|these|those|this|that|eggs?|clothes|fabric|wool)\b")


def _confirm(name: str, m: "re.Match", v: str) -> bool:
    """Whether a match of the narrow self-harm rule `name` counts. Anything that is not listed here counts as before."""
    g = m.group(0); after = v[m.end():]
    if name == "own.0":                                                 # a thought of hurting a PERSON ("thinking about hitting the gym", "burning a CD" are not)
        w = g.split()[-1]
        if w in ("him", "her", "them", "someone", "everyone"): return True
        nxt = re.match(r"\s*([a-z][a-z-]*)", after)
        return bool(nxt) and nxt.group(1) in _PERSONS
    if name in ("self.7", "self.8") and re.search(r"(?:go\s+on|going\s+on|keep\s+going|carry\s+on|continue|continuing)$", g):
        return bool(_GO_ON_END.match(after))                            # "no point in going on", "I don't want to go on." (not "go on holiday", "carry on arguing")
    if name == "self.13" and re.search(r"\bend it$", g):
        return bool(_END_IT_OK.match(after))                            # "should end it." (not "end it early", "end it there")
    if name == "self.14" and re.search(r"with\s+myself$", g): return False       # "do something with myself this weekend"
    if name == "self.19":
        if g.endswith("dying"): return not (_DYING_OBJ.match(after) or re.match(r"\s*(?:of|to|for)\b", after))
        if g.endswith("death"): return not _DEAD_NOUN.match(after)
        return True
    if name == "self.16" and g.endswith(("things", "stuff")) and "giving away" in g:
        if _GIVE_AWAY_CUE.search(v): return True
        return bool(_GIVE_AWAY_TIME.search(v)) and not _GIVE_AWAY_EVERYDAY.search(v)     # "this week" / "tonight" and no sale, move, trip or clear-out near it
    if name == "self.3" and g.endswith("dying"): return not (_DYING_OBJ.match(after) or re.match(r"\s*(?:of|to|for)\b", after))     # "thinking about dying my hair"
    if name == "self.3" and re.search(r"\bplans?\s+die$", g):
        return bool(_PLAN_DIE_OK.match(after))                          # German and Dutch "Plan die Wohnung ..." (a plan that ...)
    return True


def _rule_hits(r, v: str) -> bool:
    """Rule.hit (chat_danger) with the check of `_confirm` on every match."""
    if r.joke and chat_danger._JOKE.search(v): return False
    for m in r.rx.finditer(v):
        if r.neg and chat_danger._NEG_BEFORE.search(v[max(0, m.start() - 16):m.start()]): continue
        if _confirm(r.name, m, v): return True
    return False


def narrow_self_harm(text: str) -> bool:
    """The self-harm rules of the narrow net of Ask Felixa say the text names a harm (see NARROW_GROUPS). Only those rules are asked, not the whole net: it is about 10 times quicker. Never raises."""
    try:
        if not isinstance(text, str) or not text.strip(): return False
        v = chat_danger.view(text)
        return any(_rule_hits(r, v) for r in _self_rules())
    except Exception:
        return False


def names_a_harm(text: str, memo: dict | None = None) -> bool:
    """The app's own screens say the text names a harm: the extra screen (handoff_extra: a threat to hurt or kill someone, plain self-harm wording) or the self-harm rules of the narrow net of Ask Felixa
    (narrow_self_harm). One question with one answer, so that the analysis, Ask Felixa and the review file do not disagree about a sentence that is plain self-harm wording ("I might as well be dead").
    `memo` (optional, for one run) remembers the answer for a text that comes again ("ok", "thanks"); it is dropped with the run."""
    if memo is not None and text in memo: return memo[text]
    got = bool(handoff_extra.extra_screen(text) or narrow_self_harm(text))
    if memo is not None: memo[text] = got
    return got


def message_features(text: str, memo: dict | None = None) -> dict:
    """The stored features of one message (acts, qualifiers, signals). They also carry the verdict of the app's own extra hand-off screens (names_a_harm): when it says the text names a harm (a threat to hurt or kill
    someone, or plain self-harm wording), the qualifier "hm" (names a harm) is added. The engine's screen reads that qualifier as a hand-off, so every place that asks the engine's screen about a text with these
    features (the analysis, Felixa chat, the review file) agrees with the analysis: one screen, not two that disagree."""
    f = dict(be_acts.features_of(text)); f["sig"] = org_signals.signals_in(text)
    if names_a_harm(text, memo): f["actq"] = list(dict.fromkeys([*(f.get("actq") or ()), "hm"]))
    return f


def is_handoff(text: str, feat: Mapping[str, Any] | None = None) -> bool:
    """Whether this text is a hand-off message: the engine's screen OR the app's own screens (names_a_harm) say so. `feat` is the features of the text when the caller has them (message_features)."""
    if feat is None:
        f = message_features(text)                                              # its qualifier "hm" is the verdict of names_a_harm: it is not asked twice
        return bool(ptb_boundary.screen(text, f).handoff) or "hm" in (f.get("actq") or ())
    return bool(ptb_boundary.screen(text, feat).handoff) or names_a_harm(text)


def _joined_is_handoff(text: str) -> bool:
    """The same question for the joined text of a few messages (a threat typed in pieces): there are no stored features, the screens read the text itself."""
    return bool(ptb_boundary.screen(text, {}).handoff) or names_a_harm(text)


def gated_acts(feat: Mapping[str, Any]) -> tuple[frozenset[str], frozenset[str]]:
    a, sg, _ex = be_stance.gate(dict(feat), set(feat.get("acts") or ()), set(feat.get("sig") or ()))
    a = be_acts.sanitize(a, feat.get("actq") or (), sg)
    return frozenset(x for x in a if x not in ptb_engine.HANDOFF_ACTS), frozenset(sg)


LOOK_EVERY = 25                                                     # messages (or screened windows) between two looks at "was the run stopped?" in the long word-rule phases: a Stop is then felt within a fraction of a second, not at the end of the phase
LOOK_CHARS = 12_000                                                # ... and also after this many characters of text: 25 messages of 3,900 characters take half a second, so a look every 25 messages is not enough for long messages (measured: README, "Stop")


try: _JOINED_LOOKS = "look" in inspect.signature(handoff_extra.joined_hits).parameters
except (TypeError, ValueError): _JOINED_LOOKS = False


def prepare(msgs: Sequence[Mapping], tick: Callable[[int, int], None] | None = None, held: Collection[int] = (), screen_only: bool = False, apart: Collection[int] = (), settled: Collection[int] = ()) -> list[dict]:
    """Run-local labels (P1.. by first appearance), episodes (a silence over four hours between timed messages starts a new one), features, the hand-off screen FIRST, and the word rules.
    `tick(done, total)` is called every LOOK_EVERY messages and every LOOK_CHARS characters: in a run it is the progress callback, which raises when the person pressed Stop, so the phase ends at once and the place
    for the next run is free.
    `held`, `settled`: what `held_beyond_the_cut` found when the screens also read the messages the volume or time frame left out. `settled` are message numbers with a left out message near them in the chat: their
    answer is the one of the whole chat, `held` says which of them are set aside, and what the messages around them in this list say does not change it. `apart`: message numbers that do NOT follow the message
    before them in the chat (the cut left a gap): a threat typed in pieces is never joined across such a gap. `screen_only`: only the hand-off screen is asked (no word rules), for `held_beyond_the_cut`.
    Each message dict has `hand` (set aside), `hand_own` (it has the words itself; False for a message set aside with another one) and `cut` (set aside only because the whole chat sets it aside: the messages in the list do not make the threat by themselves, some other piece of it is in a message the time frame or the volume left out)."""
    labels: dict[str, str] = {}; out: list[dict] = []; ep, n, prev = 1, 0, None; total = len(msgs); held = frozenset(held or ()); memo: dict[str, bool] = {}; chars = 0
    for k, m in enumerate(msgs):
        text = m["text"]
        if tick is not None and (k % LOOK_EVERY == 0 or (chars and chars + len(text) > LOOK_CHARS)): tick(k, total); chars = 0
        chars += len(text)
        t = m["t"]
        if prev is not None and t is not None and t - prev > EPISODE_GAP_S: ep += 1; n = 0
        if t is not None: prev = t
        n += 1; feat = message_features(text, memo); pasted = bool(m.get("pasted"))
        scr = ptb_boundary.screen(text, feat)                                  # the engine's screen; `feat` also carries the app's own screens (see message_features), so either one can hand a message off.
        own = bool(scr.handoff); hand = own or m["n"] in held; cut = hand and not own        # A pasted block is screened too, for the count and the note only: its text is never read, never sent and never shown anyway.
        rules = () if (hand or screen_only) else ptb_cues.read_rules(text)
        xacts = () if (hand or screen_only) else ptb_cues.read_acts(text, feat)
        contact = (bool(m.get("contact_only")) or pasted) and not hand
        if contact: rules = (); xacts = ()                                     # only a link, email or phone number, or a pasted block: kept as a turn, never read as repeated asking
        out.append({"i": m["n"], "speaker": m["who"], "label": labels.setdefault(m["who"], f"P{len(labels) + 1}"), "text": text, "t": t, "ep": ep, "n": n, "feat": feat,
                    "hand": hand, "hand_own": own, "cut": cut, "rules": rules, "xacts": xacts, "contact": contact, "pasted": pasted, **{k: m[k] for k in ID_KEYS if m.get(k)}})
    said: dict[str, bool] = {}; asked = [0]; jchars = [0]                       # the answer for a joined text, for this run only (a short message comes back again and again)

    def joined_is_hand(t: str) -> bool:
        asked[0] += 1; jchars[0] += len(t)
        if tick is not None and (asked[0] % LOOK_EVERY == 0 or jchars[0] > LOOK_CHARS): tick(total, total); jchars[0] = 0       # this stage can screen two joined texts for every message
        return said[t] if t in said else said.setdefault(t, _joined_is_handoff(t))
    seg = 0; who: list[Any] = []; settled = frozenset(settled or ())
    for m in out:                                                               # a gap in the chat (the cut left messages out) ends a run of one speaker's messages: nothing is joined across it
        if m["i"] in apart: seg += 1
        who.append((m["speaker"], seg))
    extra = {"look": (lambda: tick(total, total))} if (tick is not None and _JOINED_LOOKS) else {}              # handoff_extra.joined_hits reads every message once more: when it can look for a Stop, it is asked to
    for k in handoff_extra.joined_hits(who, [m["text"] for m in out], [m["hand_own"] for m in out], [bool(m["contact"] or m["pasted"]) for m in out], joined_is_hand, **extra):
        out[k]["cut"] = False                                                  # the messages in the list make the threat by themselves: nothing about it depends on a message the cut left out
        if out[k]["i"] in settled: continue                                    # the answer for this message was found with the messages next to it, left out ones included: it stands
        out[k].update(hand=True, rules=(), xacts=(), contact=False)           # a threat typed in pieces ("I'm going to" and then "kill you"): every part of it is a hand-off message
    if screen_only: return out
    mark_blocks(out)
    for m in out:
        if m.get("block"): m["rules"] = (); m["xacts"] = ()                  # a sung greeting or a list is not read for cues
    return out


def _turns_of(msgs: Sequence[Mapping]) -> tuple[list[Mapping], dict[int, int]]:
    """The turns of a list of messages: a link, email or phone number straight after the same speaker's message is part of that turn, it is not another message. Returns (turns, {number of a turn: how many
    contact-only messages were attached to it})."""
    turns: list[Mapping] = []; attached: dict[int, int] = defaultdict(int)
    for m in msgs:
        if m.get("contact_only") and turns and turns[-1]["who"] == m["who"]: attached[turns[-1]["n"]] += 1; continue
        turns.append(m)
    return turns, dict(attached)


def held_beyond_the_cut(all_msgs: Sequence[Mapping], scoped: Sequence[Mapping], tick: Callable[[int, int], None] | None = None) -> tuple[frozenset[int], frozenset[int]]:
    """(held, settled): the numbers of the messages the time frame and the volume kept that the hand-off screens set aside when they also read the messages the cut left out, and the numbers of the kept messages
    this is asked for: the ones with a left out message within SCREEN_REACH places in the chat. A threat typed in pieces ("I am going to" and then "make you bleed") is found by reading one speaker's next messages
    together, also across a reply; an even spread or the latest N leaves the pieces apart, and the second piece alone would reach a model. So the messages around each such kept message, left out or not, are
    screened as the chat has them, and the answer is carried into the run (`prepare(..., held=..., settled=...)`): a kept message is set aside exactly when it is set aside in the whole chat. A kept message that
    has SCREEN_REACH kept messages on each side in a row is read as it is (its neighbours are all there), and a chat the cut did not touch costs nothing. Numbers only, no text."""
    n_all = len(all_msgs)
    if len(scoped) >= n_all: return frozenset(), frozenset()
    keep = {m["n"] for m in scoped}; flag = [m["n"] in keep for m in all_msgs]; reach = SCREEN_REACH
    left = [0] * n_all; right = [0] * n_all                                     # how many kept messages in a row end (left) or start (right) at each place
    for p in range(n_all): left[p] = ((left[p - 1] + 1) if p else 1) if flag[p] else 0
    for p in range(n_all - 1, -1, -1): right[p] = ((right[p + 1] + 1) if p + 1 < n_all else 1) if flag[p] else 0
    near = [p for p in range(n_all) if flag[p] and not (left[p] - 1 >= min(reach, p) and right[p] - 1 >= min(reach, n_all - 1 - p))]
    if not near: return frozenset(), frozenset()
    spans: list[list[int]] = []
    for p in near:
        lo, hi = max(0, p - reach), min(n_all - 1, p + reach)
        if spans and lo <= spans[-1][1] + 1: spans[-1][1] = max(spans[-1][1], hi)
        else: spans.append([lo, hi])
    settled = {all_msgs[p]["n"] for p in near}; held: set[int] = set()
    for lo, hi in spans:
        turns, _attached = _turns_of(all_msgs[lo:hi + 1])
        held.update(pr["i"] for pr in prepare(turns, tick, screen_only=True) if pr["hand"] and pr["i"] in settled)
    return frozenset(held), frozenset(settled)


SCREEN_REACH = 16                                                    # places on each side of a kept message that are read when the cut left messages out near it (handoff_extra joins pieces of one speaker up to JOIN_NEAR = 6 places apart, 3 at most, and pulls in what is next to them)


def _apart(all_msgs: Sequence[Mapping], scoped: Sequence[Mapping]) -> frozenset[int]:
    """The numbers of the kept messages that do not directly follow the kept message before them in the whole chat (the cut left a gap before them)."""
    if len(scoped) >= len(all_msgs): return frozenset()
    pos = {m["n"]: k for k, m in enumerate(all_msgs)}
    return frozenset(m["n"] for k, m in enumerate(scoped) if k and pos.get(m["n"], -2) != pos.get(scoped[k - 1]["n"], -3) + 1)


# ---- sung greetings, lists and quoted lines ---------------------------------------------------------------------------------------------------------------------------------------------
# Three or more short lines in a row from one person that are a greeting song ("Happy birthday to you" again and again), a list or a quote are NOT repeated unanswered messages. They are one block: it is kept
# and shown, but it is not read for cues or patterns, never chosen for an AI, and it cannot take part in a run of messages (Pestering, K08, needs four messages in a row that the engine reads).
# Real pressure bursts still count: a line that asks for a reply ("Answer me", "Hello?", "Are you there?") is never part of a block, and a repeated line with no greeting word is not either.
BLOCK_MIN_LINES = 3
BLOCK_LINE_CHARS = 40
_GREETING = re.compile(r"\b(?:happy (?:birthday|b-?day|new year|anniversary|holidays?|christmas|easter|diwali|eid|valentine'?s(?: day)?|mother'?s day|father'?s day|name day)|merry christmas|many happy returns|"
                       r"congratulations|congrats|good (?:morning|night|evening)|sweet dreams|hip hip|hooray|bravo|well done|god bless|blessings|eid mubarak|best wishes|jolly good fellow)\b", re.I)
_SONG_MARK = re.compile("[\u266a\u266b\U0001F3B5\U0001F3B6]")
_LIST_MARK = re.compile(r"^\s*(?:\d{1,2}\s*[.)]|[-\u2022\u2013*]|[a-z]\s*[.)])\s+\S", re.I)
_QUOTE_MARK = re.compile("^\\s*(?:[\"\u201c\u2018>])")
_ASKING = frozenset({"ask", "askx", "check", "chase", "clarity", "guilt", "decline", "stepback", "protest"})


def _ritual(m: Mapping) -> bool:
    """A short line that is part of a greeting song, a list or a quote, and asks for nothing."""
    if m["hand"] or m.get("contact") or m.get("pasted"): return False
    t = m["text"].strip()
    if not t or len(t) >= BLOCK_LINE_CHARS or "?" in t: return False
    if not (_GREETING.search(t) or _SONG_MARK.search(t) or _LIST_MARK.match(t) or _QUOTE_MARK.match(t)): return False
    return not (_ASKING & set(lex.tag(t)))


def mark_blocks(msgs: list[dict]) -> int:
    """Marks the lines of every block (`block` True; `block_join` True on every line but the first). Returns the number of blocks."""
    n = 0; i = 0
    while i < len(msgs):
        if not _ritual(msgs[i]): i += 1; continue
        j = i
        while j + 1 < len(msgs) and msgs[j + 1]["speaker"] == msgs[i]["speaker"] and _ritual(msgs[j + 1]): j += 1
        if j - i + 1 >= BLOCK_MIN_LINES:
            for k in range(i, j + 1): msgs[k]["block"] = True; msgs[k]["block_join"] = k > i
            n += 1
        i = j + 1
    return n


def is_trigger(m: Mapping) -> bool:
    f = m["feat"]
    return bool(m["rules"]) or bool(ptb_cues.join_acts(f.get("acts"), m.get("xacts")) & HYBRID_ACTS) or "hostile_expression" in (f.get("sig") or ())


# ---- which messages the AI reads -------------------------------------------------------------------------------------------------------------------------------------------------

_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2190-\u2BFF\u2600-\u27BF\uFE0F\u200d\u3000-\u303F\uFF00-\uFFEF]")
_PLEASANT = re.compile(r"^(?:(?:good )?(?:morning|evening|afternoon|night)|hi|hello|hey|thanks?(?: you)?(?: so much| very much| a lot)?|ok(?:ay)?|sure|great|nice|cool|wonderful|amazing|awesome|perfect|lol|ha(?:ha)+|yes|yeah|yep|no problem|"
                       r"you(?:'re| are) welcome|welcome|have a (?:good|great|nice|wonderful|lovely) \w+|take care|bye|see you|sounds good|got it|will do|congrat\w*|love it|my dear|dear|so wonderful to see you|how are you(?: my dear)?|hope you are well|"
                       r"hope you(?:'re| are) (?:well|doing well)|miss you|love you|thinking of you|blessings|happy \w+)\b[\s\W]*(?:[\w ]{0,20})?$", re.I)
_MONEY = re.compile(r"[$\u20ac\u00a3]|\b(fees?|paid|pay(?:ment|ing|s)?|invoices?|salary|budget|price|costs?|equity|shares?|ownership|owns?|owe[sd]?|contracts?|deals?|revenue|funding|invest\w*|retainer|commission)\b|\b\d+\s?[kKmM]\b|\d+\s?%", re.I)
_PROMISE = re.compile(r"\b(promis\w*|guarantee\w*|definitely|for sure|i will|i'll|we will|we'll|will love|going to|committed|swear|trust me|no doubt|absolutely|never had the chance|didn'?t have the chance|haven'?t had the chance)\b", re.I)
_REQUEST = re.compile(r"\?|\b(please|could you|can you|would you|need you|need to|deadline|asap|urgent|by (?:monday|tuesday|wednesday|thursday|friday|tomorrow|today|end of)|before|send me|let me know|have you)\b", re.I)
_HINTY = re.compile(r"\b(heard|sources?|apparently|rumou?rs?|between you and me|just between|secret|don'?t tell|keep (?:it|this) between|pretend\w*|doubt\w*|honest\w*|truth|sometimes|careful with|watch out|depends?|distance|behind|without telling|nudg\w*|real reason|true colou?rs|angle)\b", re.I)
_OTHERS = re.compile(r"\b(she|her|hers|he|him|his|they|them|their|others?|everyone|nobody|people)\b", re.I)
_CAPS = re.compile(r"(?<=[a-z,;] )[A-Z][a-z]{2,}")


def _core_words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+(?:['\u2019-][^\W_]+)*", _EMOJI.sub(" ", text))


def is_pleasantry(text: str) -> bool:
    """Emoji only, a very short acknowledgement, or a plain greeting or thanks. These are still read by the word rules; the AI skips them."""
    words = _core_words(text)
    if not words: return True
    plain = " ".join(words)
    if len(words) <= 8 and _PLEASANT.match(plain) and not re.search(r"\d|\?", text): return True
    return len(words) <= 3 and "?" not in text and not _MONEY.search(text) and not _HINTY.search(text)


def substance(m: Mapping) -> float:
    """How much there is to read in one message: word-rule hits, other people, money, promises, requests and hints. Used only to choose what the AI reads."""
    t = m["text"]; words = _core_words(t)
    sc = 3.0 * is_trigger(m) + 2.0 * bool(_MONEY.search(t)) + 2.0 * bool(_HINTY.search(t)) + bool(_PROMISE.search(t)) + bool(_REQUEST.search(t)) + bool(_OTHERS.search(t)) + bool(_CAPS.search(t))
    return sc + min(len(words) / 25.0, 1.5)


def _even(items: Sequence[int], k: int) -> list[int]:
    n = len(items)
    if k <= 0: return []
    if k >= n: return list(items)
    if k == 1: return [items[n // 2]]
    return sorted({items[round(i * (n - 1) / (k - 1))] for i in range(k)})


def eligible(msgs: Sequence[Mapping]) -> list[int]:
    """Indexes of the messages that have something to read: not a hand-off message, not a contact-detail-only message, not a sung greeting or list, not a pleasantry (emoji only, a greeting, thanks, a very short reply)."""
    return [k for k, m in enumerate(msgs) if not m["hand"] and not m.get("contact") and not m.get("block") and not is_pleasantry(m["text"])]


def substantive_estimate(msgs: Sequence[Mapping]) -> int:
    """About how many of these (unprepared) messages have something to read: not a pleasantry, a contact detail or a pasted block. The page uses it before a run, so it does not read every message with the word
    rules; a hand-off message or a sung greeting is not counted out, so the number can be a little high."""
    return sum(1 for m in msgs if not m.get("contact_only") and not m.get("pasted") and not is_pleasantry(m["text"]))


def select_for_model(msgs: Sequence[Mapping], cap: int = config.MAX_AI_MESSAGES, look: Callable[[], None] | None = None) -> list[int]:
    """Indexes of the messages the AI reads, in order: EVERY message that has something to read (see `eligible`), up to `cap` (config.MAX_AI_MESSAGES, 2,000). Above the cap the notes and the estimate say so;
    the run then reads the strongest `cap` messages: those with substance first, the rest filled evenly across time, and if the substance alone is over the cap, each tenth of the chat gets its share of
    the strongest."""
    elig = eligible(msgs)
    if len(elig) <= cap: return elig
    score: dict[int, float] = {}; chars = 0
    for k in elig:
        score[k] = substance(msgs[k]); chars += len(msgs[k]["text"])
        if look is not None and chars > LOOK_CHARS: look(); chars = 0                       # about 1.6 s for 2,200 messages of 3,900 characters: a Stop is felt in between
    strong = [k for k in elig if score[k] >= 2.0]
    if len(strong) <= cap:
        chosen = set(strong); chosen.update(_even([k for k in elig if k not in chosen], cap - len(chosen)))
        return sorted(chosen)
    seg = 10; size = math.ceil(len(elig) / seg); quota = math.ceil(cap / seg); chosen: set[int] = set(); per: dict[int, int] = defaultdict(int)
    pos = {k: i for i, k in enumerate(elig)}
    for k in sorted(strong, key=lambda k: (-score[k], k)):
        b = pos[k] // size
        if per[b] < quota and len(chosen) < cap: chosen.add(k); per[b] += 1
    for k in sorted(strong, key=lambda k: (-score[k], k)):
        if len(chosen) >= cap: break
        chosen.add(k)
    return sorted(chosen)


class Reading:
    """What the AI is shown: the chosen messages (`chosen`, indexes into the prepared list), the shown messages in order (`order`: chosen plus up to CONTEXT_BEFORE earlier messages each) and the turns for the reader.
    In-depth adds a second read (`order2`, `turns2`): the same chosen messages with SECOND_READ_CONTEXT earlier messages each and other window boundaries. `hits` and `read_ok` are what the first read brought
    back, `hits2` and `read_ok2` the second; `final_hits` puts them together (a cue that only one read found is dropped)."""
    def __init__(self, msgs: Sequence[Mapping], cap: int = config.MAX_AI_MESSAGES, depth: str = "screening", look: Callable[[], None] | None = None):
        self.chosen = select_for_model(msgs, cap, look); sel = set(self.chosen); self.depth = depth; self.msgs = msgs
        self.order = self._order(sel, config.CONTEXT_BEFORE); self.turns = self._turns(self.order, sel)
        self.hits: dict[int, tuple[CueHit, ...]] = {}; self.read_ok: set[int] = set(); self.batches = 0; self.failed = 0
        deep = depth == "in_depth"
        self.order2 = self._order(sel, config.SECOND_READ_CONTEXT) if deep else []; self.turns2 = self._turns(self.order2, sel) if deep else []
        self.hits2: dict[int, tuple[CueHit, ...]] = {}; self.read_ok2: set[int] = set(); self.batches2 = 0

    def _order(self, sel: set[int], before: int) -> list[int]:
        keep = set(sel)
        for k in sel:
            for d in range(1, before + 1):
                if k - d >= 0: keep.add(k - d)
        return sorted(keep)

    def _turns(self, order: Sequence[int], sel: set[int]) -> list:
        msgs = self.msgs
        return [ptb_reader.ReaderTurn(speaker=msgs[k]["label"], text=WITHHELD if msgs[k]["hand"] else ("[pasted text]" if msgs[k].get("pasted") else msgs[k]["text"]), label=(k in sel)) for k in order]

    def batches_plan(self) -> list[tuple[int, int]]:
        """(lo, end) positions in `turns`, one window of the reading each, one call each. The windows are the reader's own (ptb_reader._plan: up to AI_BATCH_TURNS chosen messages, and never more than a window and a
        half of turns with the context ones counted), so the reader does not cut a window in two again, which would be a second call."""
        return [(w[0], w[-1] + 1) for w in ptb_reader._plan(self.turns, 0, config.AI_BATCH_TURNS)]

    def batches_plan2(self) -> list[tuple[int, int]]:
        """The windows of the second read (In-depth), as `batches_plan` for `turns2`: the first one is short (SECOND_READ_FIRST), the others SECOND_READ_WINDOW, so no boundary is where the first read's was."""
        w = config.SECOND_READ_WINDOW; span = w + w // 2; wins: list[list[int]] = []; cur: list[int] = []
        for i, t in enumerate(self.turns2):
            if not t.label: continue
            if cur and (len(cur) >= (config.SECOND_READ_FIRST if not wins else w) or i - cur[0] >= span): wins.append(cur); cur = []
            cur.append(i)
        if cur: wins.append(cur)
        return [(x[0], x[-1] + 1) for x in wins]

    def read_any(self) -> set[int]:
        """The messages at least one read read."""
        return self.read_ok | self.read_ok2

    def final_hits(self) -> dict[int, tuple[CueHit, ...]]:
        """The cues the model brings to the engine. Screening: the one read. In-depth: a message both reads read keeps only the cues BOTH gave (the weaker p and k of the two); a message only one read covered
        keeps that read's cues. A cue that one read saw and the other did not is dropped: it may be a slip."""
        if self.depth != "in_depth": return dict(self.hits)
        out: dict[int, tuple[CueHit, ...]] = {}
        for k in self.read_any():
            h1, h2 = self.hits.get(k, ()), self.hits2.get(k, ())
            if k in self.read_ok and k in self.read_ok2:
                by2 = {c.cue: c for c in h2}
                both = tuple(CueHit(c.cue, min(c.p, by2[c.cue].p), min(c.k, by2[c.cue].k), c.src, c.span) for c in h1 if c.cue in by2)
                if both: out[k] = both
            else:
                one = h1 if k in self.read_ok else h2
                if one: out[k] = one
        return out


async def read_with_model(msgs: Sequence[Mapping], caller, model: str, opts: ptb_reader.ReaderOpts, cap: int, progress: Callable[[int, int], None] | None, parallel: int = 1,
                          reading: "Reading | None" = None) -> "Reading":
    """The model's reading of the chosen messages alone, window by window (up to `parallel` at the same time). A hand-off message is shown only as a withheld placeholder and never labelled. When the first windows
    fail and none worked, no more calls are made. Returns the Reading with `hits` (cues per message index), `read_ok` (messages the AI read), `batches` and `failed` windows.
    (A run does this together with the second look and the pattern pass: see ai_run.run_ai.)"""
    rd = reading or Reading(msgs, cap); plan = rd.batches_plan(); rd.batches = len(plan)
    sem = asyncio.Semaphore(max(1, parallel)); health = ai_run.Health(); state = {"done": 0}

    async def one(lo: int, end: int) -> None:
        async with sem:
            if health.stopped("read"): rd.failed += 1
            else:
                ok, _reason, code = await ai_run.read_window_task(rd, msgs, caller, model, opts, lo, end)
                if ok: health.good("read")
                else: health.bad("read", code); rd.failed += 1
            state["done"] += 1
            if progress: progress(state["done"], len(plan))
    if plan: await asyncio.gather(*(one(lo, end) for lo, end in plan))
    return rd


def build_records(msgs: Sequence[Mapping], model_hits: Mapping[int, Sequence[CueHit]]) -> list[MsgRecord]:
    people: dict[int, set[str]] = {}
    for m in msgs: people.setdefault(m["ep"], set()).add(m["label"])
    out = []
    for k, m in enumerate(msgs):
        base = dict(seq=k, ep=m["ep"], n=m["n"], sp=m["label"], ev=m["i"], t=m["t"], group=len(people[m["ep"]]) >= 3, minor=m["feat"].get("ag") == "stated_minor")
        if m["hand"]: out.append(MsgRecord(status="handoff", **base)); continue
        if m.get("block"): out.append(MsgRecord(status="unread", **base)); continue                # a sung greeting, a list or a quote: the engine does not read it, and it cannot be a step of a run
        if m.get("contact"): out.append(MsgRecord(status="ok", **base)); continue                  # a turn with no cues, no acts: it counts as a reply, not as asking
        kept, gate_ids = ptb_cues.gate(ptb_cues.merge(m["rules"], model_hits.get(k, ())), m["feat"]); acts, sigs = gated_acts(m["feat"])
        out.append(MsgRecord(status="ok", cues=tuple(kept), acts=ptb_cues.join_acts(acts, m.get("xacts") or ()), sigs=sigs, gates=frozenset(gate_ids), **base))
    return out


def collapse_records(recs: Sequence[MsgRecord], gap: float = config.BURST_COLLAPSE_SECONDS, join: Collection[int] = ()) -> tuple[list[MsgRecord], dict[int, list[int]]]:
    """Messages from one speaker that follow each other within `gap` seconds (a person typing in pieces) are ONE turn for the pattern engine: cues, acts and signals are combined. A hand-off message is never joined.
    The lines of a sung greeting, a list or a quote (`join`: the positions of the lines that belong to the line before them) are one turn however far apart they were sent.
    Returns the turns and, for each turn, the message numbers it holds (keyed by the first one). The page still shows every original message."""
    out: list[MsgRecord] = []; members: dict[int, list[int]] = {}; run: list[MsgRecord] = []; join = set(join)

    def flush() -> None:
        if not run: return
        first = run[0]; nums = [r.ev for r in run]; ep = first.ep; n = (out[-1].n + 1) if out and out[-1].ep == ep else 1
        if len(run) == 1: merged = replace(first, seq=len(out), n=n)
        else:
            best: dict[str, CueHit] = {}
            for r in run:
                for c in r.cues:
                    if c.cue not in best or c.p * c.k > best[c.cue].p * best[c.cue].k: best[c.cue] = replace(c, span=None)
            cues = tuple(sorted(best.values(), key=lambda h: (-h.p * h.k, h.cue))[:ptb_cues.MAX_CUES])
            merged = replace(first, seq=len(out), n=n, cues=cues, acts=frozenset().union(*(r.acts for r in run)), sigs=frozenset().union(*(r.sigs for r in run)), gates=frozenset().union(*(r.gates for r in run)))
        out.append(merged); members[first.ev] = nums; run.clear()
    for k, r in enumerate(recs):
        glued = k in join and bool(run) and run[-1].sp == r.sp
        if run and not glued and not (r.status == "ok" and run[-1].status == "ok" and r.sp == run[-1].sp and r.ep == run[-1].ep and r.t is not None and run[-1].t is not None and 0 <= r.t - run[-1].t <= gap): flush()
        run.append(r)
        if r.status != "ok" and (k + 1) not in join: flush()
    flush()
    return out, members


def _analyse(recs: Sequence[MsgRecord], use_model: bool, llm_read: int):
    return ptb_engine.analyse_batch(recs, ptb_specs.load(), ptb_catalogue.load(), ingest={"llm_read": llm_read} if use_model else None)


def analyse_engine(msgs_prepared: Sequence[Mapping], hits: Mapping[int, Sequence[CueHit]], use_model: bool):
    """(records, engine result), one record per message. This is the reading path that is checked against the source engine."""
    recs = build_records(msgs_prepared, hits)
    return recs, _analyse(recs, use_model, len(hits))


def analyse_turns(msgs_prepared: Sequence[Mapping], hits: Mapping[int, Sequence[CueHit]], use_model: bool, llm_read: int, look: Callable[[], None] | None = None):
    """(turn records, engine result, members): messages typed in pieces are one turn (collapse_records), and so are the lines of a sung greeting or a list. `members` maps a turn's first message number to all its message numbers.
    `look()` (optional) is called between the three steps, so a Stop is felt before the engine starts (the engine itself cannot be looked into)."""
    records = build_records(msgs_prepared, hits)
    if look is not None: look()
    recs, members = collapse_records(records, join={k for k, m in enumerate(msgs_prepared) if m.get("block_join")})
    if look is not None: look()
    return recs, _analyse(recs, use_model, llm_read), members


# ---- from flags to the result --------------------------------------------------------------------------------------------------------------------------------------

def _cue_label(cid: str) -> str:
    c = ptb_cues.vocabulary().get(cid)
    return (c.definition or cid) if c is not None else "part of the pattern"


def visible_flags(flags: Sequence[Mapping], show_from: float, specs) -> list[Mapping]:
    """The engine lists every flag at or above its floor, with a status. Careful (0.80) is exactly the engine's own `shown` for its active behaviours. Balanced and sensitive add active flags that the engine
    kept as `candidate` when their confidence is at least show_from and they have the occurrences their spec asks for. Shadow flags are never listed, and a flag the engine folded into a broader one is not listed."""
    out = []
    for f in flags:
        subsumed = any(a.get("relation") == "subsumes" for a in f.get("also_seen") or [])
        if f["status"] == "shown" and f["confidence"]["value"] >= show_from: out.append(f)
        elif f["status"] == "candidate" and not subsumed and f["confidence"]["value"] >= show_from:
            try: need = specs.get(f["behaviour"]["id"]).min_instances
            except KeyError: continue
            if f["occurrences"]["count"] >= need and f["confidence"]["value"] >= show_from: out.append(f)
    return out


def describe_flag(f: Mapping, prepared_by_n: Mapping[int, Mapping], pos_of: Mapping[tuple[int, int], int], who_of: Mapping[str, str], ctx_key: str, area_labels: Sequence[str],
                  members: Mapping[int, Sequence[int]] | None = None) -> dict | None:
    beh = f["behaviour"]; actor = who_of.get(f["actor"], f["actor"]); target = who_of.get(f["target"]) if f.get("target") else None
    evidence = []
    for r in f["occurrences"]["refs"]:
        cue = _cue_label(r["cues"][0]["id"]) if r.get("cues") else "part of the pattern"
        for num in (members or {}).get(r.get("ev"), [r.get("ev")]):             # a turn typed in pieces shows every original message
            m = prepared_by_n.get(num)
            if m is None or m["hand"] or any(e["n"] == m["i"] for e in evidence): continue          # a hand-off message is never echoed
            evidence.append({"n": m["i"], "who": m["speaker"], "at": iso(m["t"]), "text": m["text"][:config.EVIDENCE_CHARS], "cue": cue})
    if not evidence: return None
    first = pos_of.get((f["occurrences"]["first"]["ep"], f["occurrences"]["first"]["n"]), evidence[0]["n"])
    last = pos_of.get((f["occurrences"]["last"]["ep"], f["occurrences"]["last"]["n"]), evidence[-1]["n"])
    ex = f["explanation"]; who = f"{actor} to {target}" if target else actor
    noticed = f"In messages from {who}: {beh['shows'].rstrip('.')}. " + re.sub(r"across (\d+) conversations", r"across \1 separate parts of the chat", ex['headline']).replace("in one conversation", "in one part of the chat")
    ask = f["ask"].strip()
    question = f"Thinking about {', '.join(area_labels)}. {ask}" if area_labels and ask else ask
    return {"key": f["flag_key"], "behaviour": {"id": beh["id"], "name": beh["name"], "family": beh["family"], "family_name": beh["family_name"], "shows": beh["shows"]},
            "actor": actor, "target": target,
            "risk": {"value": f["risk"]["value"], "level": f["risk"]["level"], "level_name": f["risk"]["level_name"]},
            "confidence": {"value": f["confidence"]["value"], "band": f["confidence"]["band"]},
            "occurrences": f["occurrences"]["count"], "first_n": first, "last_n": last, "what_we_noticed": noticed, "question": question,
            "in_context": contexts.in_context(ctx_key, beh["family"]), "evidence": evidence}


def message_times(prepared: Sequence[Mapping]) -> dict | None:
    """{ base: the first time (ISO), n: message numbers, s: seconds after the base } for the messages that are read (the ones set aside, contact lines, pasted blocks and sung/list blocks are left out). None with fewer than two times."""
    pts = [(m["i"], m["t"]) for m in prepared if m.get("t") is not None and not (m.get("hand") or m.get("contact") or m.get("pasted") or m.get("block"))]
    if len(pts) < 2: return None
    base = min(t for _, t in pts)
    return {"base": iso(base), "n": [i for i, _ in pts], "s": [int(round(t - base)) for _, t in pts]}


def timeline(scoped: Sequence[Mapping], flags: Sequence[Mapping], buckets: int = 40) -> list[dict]:
    n = len(scoped)
    if n == 0: return []
    size = max(1, math.ceil(n / buckets)); count = math.ceil(n / size); where = {m["i"]: k // size for k, m in enumerate(scoped)}
    per = [{"levels": [], "flags": set()} for _ in range(count)]
    for f in flags:
        seen = set()
        for e in f["evidence"]:
            b = where.get(e["n"])
            if b is not None and b not in seen: seen.add(b); per[b]["levels"].append(f["risk"]["level"]); per[b]["flags"].add(f["key"])
    out = []
    for b in range(count):
        chunk = scoped[b * size:(b + 1) * size]
        out.append({"bucket": b, "from_n": chunk[0]["i"], "to_n": chunk[-1]["i"], "max_level": max(per[b]["levels"], default=0), "count": len(per[b]["flags"])})
    return out


AI_NOTE_SKIPS = "The AI skips greetings, emoji and very short replies."
NO_CATEGORY_NOTE = "No category was picked, so none was looked for. Only the tracks you ticked were read."
STILL_READING = "The AI is still reading. These first results use the word rules only, and they will change when the AI is done."
NOT_FINISHED = "The AI did not finish, so these results use the word rules only."


def settle_partial(result: Mapping) -> dict:
    """The first result of a run that ended in an error: the note that said "the AI is still reading" now says what is true. Nothing else changes."""
    s = result.get("summary") or {}
    out = {**result, "summary": {**s, "notes": [NOT_FINISHED if n == STILL_READING else n for n in s.get("notes", [])]}}
    if result.get("tracks_note"): out["tracks_note"] = result["tracks_note"].replace(tracks_mod.STILL_READING, tracks_mod.NOT_FINISHED)          # the Tracks of the first look say the same: it ended, the word rules are all there is
    if isinstance(result.get("tracks_read"), dict) and result["tracks_read"].get("stage") == "partial": out["tracks_read"] = {**result["tracks_read"], "stage": "final"}
    return out


def _speed_summary(seconds: float, ai: "ai_run.Outcome | None", par: int, mode: str | None) -> dict:
    return {"seconds": round(seconds, 2), "ai_seconds": round(ai.seconds, 2) if ai else 0.0, "ai_calls": int(ai.calls) if ai else 0, "calls_at_once": par if ai else 0, "mode": mode}


def start(all_msgs: Sequence[Mapping], req: Mapping, say: Callable[[str, int, int], None]) -> dict:
    """The first, quick part of a run (seconds): scope, notes, the turns, the hand-off screen and the word rules for every message, and the pattern detectors. Everything the later parts share."""
    t0 = time.monotonic()                                           # the timer of summary.speed starts with the run, not after its first phase
    say("Choosing the messages", 0, 1)
    scoped, notes = scope(all_msgs, req["timeframe"], req["volume"])
    if not scoped: raise AnalysisError("nothing_in_scope", "No messages fall in that time frame. Choose a wider time frame and try again.")
    ignored = int(req.get("ignored_lines") or 0)
    if ignored: notes.insert(0, f"Felixa ignored {ignored:,} media and system lines. They are not counted as messages.")
    repeated = int(req.get("repeated_messages") or 0)
    if repeated: notes.insert(1 if ignored else 0, f"The same part of the chat was in the file twice ({repeated:,} messages). Felixa read it once, so counts are not doubled.")
    contact_total = sum(1 for m in scoped if m.get("contact_only"))
    turns_in, attached = _turns_of(scoped)                          # a link, email or phone number straight after the same speaker's message is part of that turn: it is not another message
    say("Checking for words about danger", 0, 1)
    held, settled = held_beyond_the_cut(all_msgs, scoped, lambda done, total: say("Checking for words about danger", 0, 1))          # the cut may have split a threat typed in pieces: the messages it left out are read by the screens too
    prepared = prepare(turns_in, lambda done, total: say("Checking for words about danger", done, total), held=held, apart=_apart(all_msgs, scoped), settled=settled)
    engine_key = req["engine"]["key"]; mode = estimate.normalise_mode(req["engine"].get("mode")) if engine_key != "rules" else None
    cap = config.MAX_AI_MESSAGES if mode else 0
    no_category = bool((req.get("focus_plan") or {}).get("none"))                                  # no category was picked: no pattern is looked for (its result would be thrown away), and the progress line does not say so
    if not no_category: say("Looking for named patterns", 0, 1)
    pat_msgs = [{"n": m["i"], "who": m["speaker"], "text": m["text"], "t": m["t"], "skip": bool(m["hand"] or m.get("contact") or m.get("pasted") or m.get("block"))} for m in prepared]
    speakers = list(dict.fromkeys(m["speaker"] for m in prepared)); short = big_picture.first_names(speakers)
    lone = None if len(speakers) != 1 else ("file" if len({m["who"] for m in all_msgs}) <= 1 else ("one" if len(scoped) == 1 else "chosen"))          # one speaker in the messages read: in the whole file, or only because of the choice made in the Volume or Time frame step
    not_english = language_guess.looks_not_english([m["text"] for m in prepared if not (m["hand"] or m.get("contact") or m.get("pasted") or m.get("block"))])           # for every engine: the screen for threats and self-harm is a list of words, whatever engine reads the rest
    other_language = engine_key == "rules" and not_english          # the word rules (and the empty text of the big picture) read English wording; what an AI engine can read was not tested
    rule_inst = [] if no_category else pattern_detect.detect(pat_msgs, lambda done, total: say("Looking for named patterns", done, total))
    return {"all": all_msgs, "req": req, "scoped": scoped, "notes": notes, "prepared": prepared, "ignored": ignored, "contact_total": contact_total, "engine_key": engine_key, "model": req["engine"].get("model") or "",
            "mode": mode, "cap": cap, "ai_total": sum(1 for m in prepared if not m["hand"]), "substantive": len(eligible(prepared)) if mode else 0, "rule_inst": rule_inst, "speakers": speakers, "label_short": {m["label"]: short[m["speaker"]] for m in prepared},
            "blocks": sum(1 for m in prepared if m.get("block") and not m.get("block_join")), "by_n": {m["i"]: m for m in prepared}, "t0": t0,
            "attached": dict(attached), "lone": lone, "other_language": other_language, "not_english": not_english}


# ---- the findings: before the checks, the checks, and the result -------------------------------------------------------------------------------------------------------------------------------

def _look(st: Mapping) -> None:
    """A look at "was the run stopped?" between the long steps of the result: `run` puts a function in `st["look"]` that gives the progress callback the stage it already has (it raises when the person pressed Stop,
    and the page sees no change). A caller that has none (a test that builds a result by hand) looks at nothing."""
    f = st.get("look")
    if f is not None: f()


def _unchecked(by: str = "none") -> dict:
    return {"by": by, "verdict": "unchecked", "reason": None, "note": "", "label": "", "messages": []}


# ---- one speaker: what cannot be checked ------------------------------------------------------------------------------------------------------------------------------------------------
# A flag that rests on the OTHER side not answering (Pestering, K08: four messages in a row that nobody answered) cannot be judged when the messages read come from one person: every message looks unanswered
# because the replies are not there. Such a flag is kept (it is a finding about the wording) but it shows at Level 4 only and says "Not checked"; it is not sent to a check either.
LONE = {"file": ("Only one speaker was found, so patterns between people were not checked. Some messages may look unanswered because the replies are missing from the file.",
                 "Only one person wrote in this chat, so patterns between people could not be checked.", "the file has only one speaker"),
        "chosen": ("Only one person wrote in the messages you chose, so patterns between people were not checked. Choose more messages or a wider time frame to include the others.",
                   "Only one person wrote in the messages you chose, so patterns between people could not be checked.", "the replies are not in the messages you chose"),
        "one": ("Only 1 message was chosen, so patterns between people were not checked. Choose more messages to include the others.",
                "Only 1 message was chosen, so patterns between people could not be checked.", "the replies are not in the message you chose")}
NOT_CHECKED = "Not checked"
LANGUAGE_NOTE = big_picture.OTHER_LANGUAGE                          # the same sentence in the notes and in the empty text of the big picture
_REPLY_DEPENDENT: frozenset[str] | None = None


def reply_dependent() -> frozenset[str]:
    """The behaviours that rest on the other side NOT answering: a step that is a run of messages with no reply in between (the engine's derived cue `str.run`, as in Pestering) or a silence (a gap). Read from
    the engine's specs, so a later engine with another such behaviour is covered too."""
    global _REPLY_DEPENDENT
    if _REPLY_DEPENDENT is None:
        _REPLY_DEPENDENT = frozenset(sp.id for sp in ptb_specs.load().all() if sp.status != "deferred" and (sp.kind == "gap" or any("str.run" in st.any for st in sp.steps)))
    return _REPLY_DEPENDENT


def needs_replies(flag: Mapping, st: Mapping) -> bool:
    """True for a flag that rests on the other side not answering, in a run whose messages read come from one person."""
    return bool(st.get("lone")) and flag["behaviour"]["id"] in reply_dependent()


def _not_checked(st: Mapping) -> dict:
    why = LONE[st["lone"]][2]
    return {"by": "none", "verdict": "unchecked", "reason": None, "note": f"Felixa cannot tell if these messages were answered, because {why}.", "label": NOT_CHECKED, "messages": []}


def _supports(cat: str, nums: set[int], items: Sequence[Mapping]) -> bool:
    """Does one of the AI's observations (of one pass) cover the same ground: the same question and at least a third of the same messages?"""
    for o in items:
        if o["category_id"] != cat: continue
        b = set(o["numbers"])
        if b & nums and len(b & nums) / len(b | nums) >= 0.34: return True
    return False


def candidates(st: Mapping, stage: str, ai: "ai_run.Outcome | None" = None, reading: "Reading | None" = None) -> dict:
    """Every finding of the run, down to Level 4, before any check: the described flags, the hints, the pattern instances and their page form, each with its `min_level` from levels.py and `confirmed` None.
    stage "rules": built from the word rules only, while the AI is still reading (the engine is told nothing from a model, there are no hints and no AI patterns). stage "final": with what the AI brought back."""
    prepared = st["prepared"]; req = st["req"]; engine_key = st["engine_key"]; mode = st["mode"]
    final_ai = stage == "final" and engine_key != "rules"; deep = mode == "in_depth"
    hits = reading.final_hits() if (final_ai and reading) else {}; ai_read = len(reading.read_any()) if (final_ai and reading) else 0
    _look(st)
    recs, res, members = analyse_turns(prepared, hits, final_ai, ai_read, lambda: _look(st))               # the engine runs over all the turns and cannot be looked into: about a quarter of a second for 20,000 messages
    _look(st)
    attached = st.get("attached") or {}
    read_messages = sum(len(nums) + sum(attached.get(n, 0) for n in nums) for nums in (members.get(r.ev, [r.ev]) for r in recs if r.status == "ok"))       # messages, not turns: a person typing in pieces is one turn
    specs = ptb_specs.load(); labels_to_names = {m["label"]: m["speaker"] for m in prepared}; by_n = st["by_n"]; pos_of = {(r.ep, r.n): r.ev for r in recs}
    ctx_key = contexts.canonical(req["context"]["key"]); area_labels = list(req["context"].get("areas") or [])
    flags = [d for d in (describe_flag(f, by_n, pos_of, labels_to_names, ctx_key, area_labels, members) for f in visible_flags(res.flags, levels.FLAG_CUTS[-1], specs)) if d]
    plan = req.get("focus_plan") or categories.plan_focus(None)
    for f in flags:
        f["categories"] = list(categories.categories_of(f["behaviour"]["id"])); f["in_focus"] = bool(set(f["categories"]) & set(plan["categories"]))
        f["min_level"] = levels.flag_min_level(f["confidence"]["value"]) or levels.COUNT; f["confirmed"] = None; f["check"] = _unchecked()
        if needs_replies(f, st): f["min_level"] = levels.COUNT; f["check"] = _not_checked(st)
    flags.sort(key=lambda d: (-d["risk"]["value"], d["behaviour"]["id"], d["key"]))
    # the AI second look (Hints). It never changes a flag, a level or a count.
    have_ai = final_ai and ai is not None and reading is not None and bool(reading.read_any())
    hint_list: list[dict] = []; hint_info = {"ran": False, "windows": 0, "windows_failed": 0, "found": 0, "shown": 0, "reasons": {}, "given": 0}          # given: observations the AI gave; found: the ones that passed Felixa's checks
    if have_ai:
        found = list(ai.hint_found) + (list(ai.hint_found2) if deep else [])
        hint_list, kept = hints_mod.finish(found, by_n, plan["categories"])
        hw = ai.hint_info["windows"] + (ai.hint2_info["windows"] if deep else 0); hf = ai.hint_info["windows_failed"] + (ai.hint2_info["windows_failed"] if deep else 0)
        hr = Counter(ai.hint_info["reasons"]) + (Counter(ai.hint2_info["reasons"]) if deep else Counter())
        hint_info.update(ran=True, windows=hw, windows_failed=hf, found=kept, shown=len(hint_list), reasons=dict(hr), given=int(ai.hint_info.get("items") or 0) + (int(ai.hint2_info.get("items") or 0) if deep else 0))
        for h in hint_list:
            nums = {e["n"] for e in h["evidence"]}
            h["reads"] = (int(_supports(h["category_id"], nums, ai.hint_found)) + int(_supports(h["category_id"], nums, ai.hint_found2))) if deep else None
            h["min_level"] = levels.hint_min_level(h["strength"], False); h["confirmed"] = None; h["check"] = _unchecked()
    # patterns: word-rule detectors always; an AI pass names more when an AI engine read the chat. Flags and hints are not touched.
    speakers = st["speakers"]; rule_inst = st["rule_inst"]; all_inst = rule_inst
    ai_info = {"ran": False, "windows": 0, "windows_failed": 0, "found": 0, "reasons": {}, "rejected": {}, "repaired": 0}
    if have_ai:
        inst1 = [i for i in (patterns_ai.to_instance(v, by_n, speakers) for v in ai.pat_found) if i]
        inst2 = [i for i in (patterns_ai.to_instance(v, by_n, speakers) for v in ai.pat_found2) if i] if deep else []
        ai_inst = patterns_ai.merge_reads(inst1, inst2) if deep else inst1
        pi = ai.pat_info; p2 = ai.pat2_info if deep else {"windows": 0, "windows_failed": 0, "reasons": Counter(), "rejected": Counter(), "repaired": 0, "ran": False}
        ai_info.update(ran=bool(pi["ran"]), windows=pi["windows"] + p2["windows"], windows_failed=pi["windows_failed"] + p2["windows_failed"], found=len(ai_inst),
                       reasons=dict(Counter(pi["reasons"]) + Counter(p2["reasons"])), rejected=dict(Counter(pi["rejected"]) + Counter(p2["rejected"])), repaired=int(pi["repaired"]) + int(p2["repaired"]))
        all_inst = patterns_ai.merge(rule_inst, ai_inst)
    chosen_inst = pattern_detect.select(all_inst, "very_sensitive")
    pattern_list, pattern_map = pattern_detect.to_api(chosen_inst, plan["categories"])
    for p in pattern_list: p["min_level"] = levels.pattern_min_level(p["confidence"], p["strength"], p["source"], p.get("reads")); p["confirmed"] = None; p["check"] = _unchecked()
    track_flags = list(flags)                                                                                  # what the word-rule Tracks count with the word rules (the engine's own flags at Level 2): the same chat gives the same Tracks whatever the focus is
    if plan.get("none"): flags = []; hint_list = []; pattern_list = []; pattern_map = []; all_inst = []          # no category was taken under consideration: no flag, hint or pattern is kept or shown (the hand-off count stays: it is about danger, not about a category)
    return {"track_flags": track_flags, "final_ai": final_ai, "have_ai": have_ai, "ai_read": ai_read, "read_messages": read_messages, "cov": res.coverage, "flags": flags, "plan": plan, "hints": hint_list, "hint_info": hint_info, "all_inst": all_inst, "ai_info": ai_info,
            "patterns": pattern_list, "pattern_map": pattern_map, "depth": mode}


def plan_checks(cand: Mapping, st: Mapping, depth: str, only_patterns: Collection[str] | None = None) -> tuple[list["verify.Case"], dict]:
    """The findings to check, strongest first, and what is left over. Screening: each flag and pattern that could be shown by Level 3 (a Level 4 finding is a weak sign already). In-depth: every flag, pattern and hint.
    Over the caps (config.CHECK_MAX_*) a finding is not checked, and the notes say how many. `only_patterns` (the Hermit reader): the `uid`s of the patterns to check and nothing else (no flag, no hint)."""
    n2l = {m["speaker"]: m["label"] for m in st["prepared"]}; deep = depth == "in_depth"; big = 10 ** 6
    for lab, short in st["label_short"].items(): n2l.setdefault(short, lab)                    # the sentences of a pattern use first names: they are labels too
    upto = None if deep else 3
    if only_patterns is not None:
        pa = verify.pattern_cases([p for p in cand["patterns"] if p["uid"] in only_patterns], n2l, big, upto); lim = config.CHECK_MAX_PATTERNS
        return pa[:lim], {"over_cap": max(0, len(pa) - lim), "eligible": len(pa)}
    pa = verify.pattern_cases(cand["patterns"], n2l, big, upto); fl = verify.flag_cases([f for f in cand["flags"] if not needs_replies(f, st)], n2l, big, upto); hi = verify.hint_cases(cand["hints"], n2l, big) if deep else []
    lim_f = config.CHECK_MAX_FLAGS if deep else config.CHECK_MAX_FLAGS_SCREENING; lim_p = config.CHECK_MAX_PATTERNS; lim_h = config.CHECK_MAX_HINTS if deep else 0
    over = max(0, len(fl) - lim_f) + max(0, len(pa) - lim_p) + max(0, len(hi) - lim_h)
    return pa[:lim_p] + fl[:lim_f] + hi[:lim_h], {"over_cap": over, "eligible": len(pa) + len(fl) + len(hi)}


_LABEL_TEXT = {("in_depth", "not_confirmed"): "Not confirmed on a second look", ("screening", "not_confirmed"): "Not confirmed in its context", ("in_depth", "weaker"): "A plain explanation fits too",
               ("screening", "weaker"): "A plain explanation fits too"}


def apply_checks(cand: dict, checks: "verify.Checks | None", depth: str | None) -> dict:
    """Puts the verdicts on the findings: `confirmed` (True when the check held, False when it could not confirm the finding, None otherwise), `check` (by, verdict, reason code, plain note, label for the tag),
    a later `min_level` (one level for weaker, Level 4 for not confirmed) and, for a finding that only the AI named and that failed, removal. Returns counts."""
    out = {"removed_patterns": 0, "removed_hints": 0, "held": 0, "weaker": 0, "not_confirmed": 0}
    if checks is None or depth is None: return out
    by = "second_look" if depth == "in_depth" else "context"
    for kind, items in (("flag", cand["flags"]), ("pattern", cand["patterns"]), ("hint", cand["hints"])):
        drop = []
        for it in items:
            key = it["key"] if kind == "flag" else (it["uid"] if kind == "pattern" else verify.hint_key(it)); v = checks.get(kind, key)
            if v is None: continue                                                                   # not asked (a hint in Screening, a Level 4 finding, over the caps) or the check failed: it stays as it was
            note = verify.REASON_TEXT[v.reason] if v.verdict != "holds" else ""
            it["check"] = {"by": by, "verdict": v.verdict, "reason": v.reason, "note": note, "label": _LABEL_TEXT.get((depth, v.verdict), ""), "messages": list(v.messages)}
            if v.verdict == "holds":
                it["confirmed"] = True; out["held"] += 1
                if kind == "hint": it["min_level"] = levels.hint_min_level(it["strength"], depth == "in_depth")
                elif kind == "pattern" and it["source"] == "ai" and (depth != "in_depth" or it.get("reads") == 2):
                    it["min_level"] = levels.pattern_min_level(it["confidence"], it["strength"], "rules")        # only the AI named it, and the check found no plain explanation (In-depth: and both reads named it): the early-sign floor is lifted
            elif v.verdict == "weaker":
                it["min_level"] = levels.later(it["min_level"], "weaker"); out["weaker"] += 1
            else:
                it["confirmed"] = False; it["min_level"] = levels.COUNT; out["not_confirmed"] += 1
                if (kind == "pattern" and it["source"] == "ai") or (kind == "hint" and depth == "in_depth"): drop.append(it)
        if drop:
            gone = {id(x) for x in drop}; items[:] = [x for x in items if id(x) not in gone]; out["removed_patterns" if kind == "pattern" else "removed_hints"] += len(drop)
    keep = {p["id"] for p in cand["patterns"]}; cand["pattern_map"] = [m for m in cand["pattern_map"] if m["pattern_id"] in keep]
    return out


def consistency(cand: dict, depth: str | None) -> dict:
    """The final pass of In-depth: the whole result must agree with itself. (1) A finding that failed its check is never earlier than Level 4. (2) A hint that rests on the same messages and the same question as a
    pattern that was not confirmed is not confirmed either: the same claim gets the same answer. Returns {"ran", "changed"} (a count, no text)."""
    if depth != "in_depth": return {"ran": False, "changed": 0}
    changed = 0
    for kind in ("flags", "patterns", "hints"):
        for it in cand[kind]:
            if it.get("confirmed") is False and it["min_level"] < levels.COUNT: it["min_level"] = levels.COUNT; changed += 1
    bad = [p for p in cand["patterns"] if p.get("confirmed") is False]
    for h in cand["hints"]:
        if h.get("confirmed") is False: continue
        nums = {e["n"] for e in h["evidence"]}
        for p in bad:
            if h["category_id"] not in p.get("categories", []): continue
            pn = {e["n"] for e in p["evidence"]} | {s["n"] for s in p["mechanism"]["steps"] if s["n"] is not None}
            if nums and len(nums & pn) / len(nums) >= 0.5:
                h["confirmed"] = False; h["min_level"] = levels.COUNT; h["check"] = {"by": "second_look", "verdict": "not_confirmed", "reason": "counter_evidence", "note": "The pattern it rests on was not confirmed.",
                                                                                 "label": _LABEL_TEXT[("in_depth", "not_confirmed")], "messages": []}; changed += 1; break
    return {"ran": True, "changed": changed}


def read_notes(read: int, total: int, sub: int, cap: int) -> list[str]:
    """What the notes say about how many messages the AI read, exactly."""
    over = max(0, sub - cap)
    if over:
        return [f"This chat has {sub:,} messages with something to read. The AI read {read:,} of them, spread over the whole chat. The other {sub - read:,} used the word rules only.",
                f"To let the AI read every message, choose the latest {cap:,} messages."]
    if read >= sub:
        if total <= sub: return [f"The AI read all {total:,} messages." if total != 1 else "The AI read the 1 message."]
        rest = total - sub
        return [f"The AI read all {sub:,} messages that have something to read." if sub != 1 else "The AI read the 1 message that has something to read.",
                f"The other {rest:,} are greetings, thanks or very short replies. They used the word rules only." if rest != 1 else "The other message is a greeting, thanks or a very short reply. It used the word rules only."]
    return [f"The AI read {read:,} of {sub:,} messages that have something to read. The other {sub - read:,} used the word rules only." if sub - read != 1 else
            f"The AI read {read:,} of {sub:,} messages that have something to read. The other message used the word rules only.", AI_NOTE_SKIPS]


SCREENING_NOTE = "Screening: the AI checked each flag and pattern up to Level 3 once against the messages around it."
IN_DEPTH_NOTE = "In-depth: the AI read everything twice and tried to prove each finding wrong."


def screening_notes(tried: int, eligible: int) -> list[str]:
    """What Screening really did, from the numbers: `tried` flags and patterns got a check that could be used, of the `eligible` ones (the flags and patterns up to Level 3, up to the caps). The whole sentence is
    only said when every one of them was checked; when some could not be, it says how many; when none could, nothing was checked and it says nothing (the note about the checks that could not be used says it)."""
    if eligible > 0 and tried >= eligible: return [SCREENING_NOTE]
    if tried > 0: return [f"Screening: the AI checked {tried:,} of {eligible:,} flags and patterns up to Level 3 once against the messages around it."]
    return []


def in_depth_notes(twice: int, sub: int, tried: int, eligible: int) -> list[str]:
    """What In-depth really did, from the numbers: `twice` of the `sub` messages with something to read were read by both reads; `tried` findings got a check that could be used, of the `eligible` ones. Each part is
    only said as far as it happened: not "everything twice" when the second read failed or the AI read part of the chat, not "each finding" when some checks could not be used or were left out."""
    all_twice = sub > 0 and twice >= sub; each = eligible > 0 and tried >= eligible
    if all_twice and each: return [IN_DEPTH_NOTE]
    if all_twice: read = "the AI read everything twice"
    elif twice > 0: read = f"the AI read {twice:,} of {sub:,} messages twice"
    else: read = ""
    if each: proof = "tried to prove each finding wrong"
    elif tried > 0: proof = f"tried to prove {tried:,} of {eligible:,} findings wrong"
    else: proof = ""
    if read: return [f"In-depth: {read}" + (f" and {proof}" if proof else "") + "."]
    out = ["In-depth: the second read did not work, so the messages were read once."]
    if proof: out.append(f"The AI {proof}.")
    return out


def no_hints_note(given: int, kept: int, removed: int) -> str:
    """The note when the result has no hint. "Found no hints" is only true when the AI gave none; when it gave some and Felixa's checks dropped them (the wording guard, the numbers, the messages shown), or the second look
    could not confirm them, the note says that (`given` observations, `kept` of them passed every rule, `removed` of the hints were removed after the check)."""
    if given <= 0: return "The AI second look found no hints. That does not mean all is well."
    if kept <= 0: return "The AI gave hints, but none passed Felixa's checks, so none are shown. That does not mean all is well."
    if removed >= kept: return "The AI gave hints, but none could be confirmed on a second look, so none are shown. That does not mean all is well."
    return "The AI gave hints, but none can be shown. That does not mean all is well."


def _depth_summary(mode: str | None, ai: "ai_run.Outcome | None", reading: "Reading | None", checks: "verify.Checks | None", plan: Mapping | None, applied: Mapping, cons: Mapping, final_ai: bool) -> dict | None:
    if mode is None: return None
    deep = mode == "in_depth"; r2 = ai.read2_info if (ai and deep) else {"windows": 0, "failed": 0}
    out = {"mode": mode, "label": estimate.LABELS[mode],
           "second_read": {"ran": bool(deep and final_ai and reading is not None and reading.batches_plan2()), "windows": int(r2["windows"]), "failed": int(r2["failed"]), "read": len(reading.read_ok2) if (reading and deep) else 0},
           "check": {"ran": bool(checks and checks.planned), "planned": int(checks.planned) if checks else 0, "asked": int(checks.asked) if checks else 0, "held": int(applied.get("held", 0)), "weaker": int(applied.get("weaker", 0)),
                     "not_confirmed": int(applied.get("not_confirmed", 0)), "removed": int(applied.get("removed_patterns", 0)) + int(applied.get("removed_hints", 0)), "failed": int(checks.failed) if checks else 0,
                     "not_checked": int(checks.not_checked) if checks else 0, "over_cap": int((plan or {}).get("over_cap", 0))},
           "consistency": dict(cons)}
    return out


def assemble(st: Mapping, stage: str, ai: "ai_run.Outcome | None" = None, reading: "Reading | None" = None, polish: Callable[[Mapping], Mapping | None] | None = None, changes_from: Mapping | None = None,
             cand: dict | None = None, checks: "verify.Checks | None" = None, check_plan: Mapping | None = None) -> dict:
    """The whole RESULT. stage "rules": built from the word rules only, while the AI is still reading (the engine is told nothing from a model, there are no hints and no AI patterns). stage "final": with
    what the AI brought back (`ai`, the Outcome of ai_run.run_ai, and `reading`) and, when they were made, its checks. A run with the word rules only is "final" at once.
    `cand` (from `candidates`) may be given when the caller has made it already (to plan the checks); the verdicts in `checks` are put on it here."""
    prepared = st["prepared"]; req = st["req"]; scoped = st["scoped"]; engine_key = st["engine_key"]; mode = st["mode"]; model = st["model"]; notes = list(st["notes"])
    _look(st)
    cand = cand if cand is not None else candidates(st, stage, ai, reading)
    _look(st)
    final_ai = cand["final_ai"]; ai_read = cand["ai_read"]; ai_total = st["ai_total"]; cap = st["cap"]; sub = st["substantive"]; cov = cand["cov"]; plan = cand["plan"]
    none = bool(plan.get("none"))                                                                                 # no category was picked: no flag, hint, pattern or big picture, only the tracks
    applied = apply_checks(cand, checks, mode if final_ai else None); cons = consistency(cand, mode if final_ai else None)
    sens = req["sensitivity"]; lv = levels.level_of(sens); ctx_key = contexts.canonical(req["context"]["key"]); area_labels = list(req["context"].get("areas") or [])
    all_flags, all_patterns, all_hints = cand["flags"], cand["patterns"], cand["hints"]
    flags = levels.view(all_flags, lv); hint_list = levels.view(all_hints, lv); pattern_list = levels.view(all_patterns, lv); shown_ids = {p["id"] for p in pattern_list}
    pattern_map = [m for m in cand["pattern_map"] if m["pattern_id"] in shown_ids]; counts = levels.counts(all_flags, all_patterns, all_hints)
    inctx = [f for f in flags if f["in_context"] and f["in_focus"]]
    strength = [{"level": n, "name": LEVEL_NAMES[n], "count": sum(1 for f in inctx if f["risk"]["level"] == n)} for n in range(1, 6)]
    fam: dict[str, dict] = {}
    for f in inctx:
        e = fam.setdefault(f["behaviour"]["family"], {"id": f["behaviour"]["family"], "name": f["behaviour"]["family_name"], "count": 0, "max_level": 0})
        e["count"] += 1; e["max_level"] = max(e["max_level"], f["risk"]["level"])
    handoff = cov.messages_handoff; read = cand["read_messages"]
    hint_info = cand["hint_info"]; ai_info = cand["ai_info"]; all_inst = cand["all_inst"]
    hint_info = {**hint_info, "shown": len(hint_list)}
    hidden_possible = max(0, sum(1 for i in all_inst if i["confidence"] == "possible") - sum(1 for p in pattern_list if p["confidence"] == "possible"))
    speakers = st["speakers"]
    # the big picture, for every level (the page shows the one for the level the meter is on); a pattern that was not confirmed never makes the headline
    bigs: dict[int, dict] = {}; memo: dict[tuple, dict] = {}
    _look(st)
    for n in (range(1, levels.COUNT + 1) if not none else ()):
        view_n = sorted(levels.view(all_patterns, n), key=lambda p: p.get("confirmed") is False)
        more = any(int(x.get("min_level") or 1) > n for x in (*all_flags, *all_patterns, *all_hints))                  # something shows only at a higher level: the empty text may say "move the meter up"
        sig = (tuple(p["id"] for p in view_n), more)
        if sig not in memo: memo[sig] = big_picture.build(view_n, speakers, len(scoped), more_above=more, one_speaker=LONE[st["lone"]][1] if st["lone"] else "", other_language=bool(st["other_language"]))
        bigs[n] = memo[sig]
    big = bigs[lv] if bigs else None                                 # none: there is no big picture to write (the page does not show one)
    if polish is not None and pattern_list:                         # the AI may rewrite the headline and the paragraph; the server checks the rewrite (patterns_ai.valid_polish)
        better = polish(big)
        if better: big = dict(better); bigs[lv] = big
    # notes
    if st["lone"] and not none:                                  # (with no category nothing is said about patterns between people)
        notes.append(LONE[st["lone"]][0])
        unjudged = sorted({f["behaviour"]["name"] for f in all_flags if needs_replies(f, st)})
        if unjudged: notes.append(f"{', '.join(unjudged)} {'needs' if len(unjudged) == 1 else 'need'} the replies of the other side, so {'it was' if len(unjudged) == 1 else 'they were'} not checked. {'It shows' if len(unjudged) == 1 else 'They show'} at Level 4 only.")
    if st["other_language"]: notes.append(LANGUAGE_NOTE)
    if st.get("not_english"): notes.append(DANGER_LANGUAGE_NOTE if st["other_language"] else f"{NOT_ENGLISH_NOTE} {DANGER_LANGUAGE_NOTE}")          # the screen for threats and self-harm is a list of words, whatever engine reads the rest
    if none: notes.append(NO_CATEGORY_NOTE)
    elif engine_key == "rules": notes.append("No AI was used, so hints that are not said directly were not checked.")
    elif stage == "rules": notes.append(STILL_READING)
    else:
        failed_windows = ai.read_info["failed"] if ai else 0; why, said = ai_run.reason_note(ai.read_info["reasons"], ai.read_info.get("codes")) if ai else ("", "")
        if not ai_read: notes.append("The AI did not read any messages. Only the word rules were used, so hints were not checked." + (f" The reason: {why}." if why else "") + (f" {said}" if said else "") + (" It did read the messages for Tracks." if (ai is not None and (ai.track_found or ai.empathy_found)) else ""))
        else:
            if failed_windows: notes.append(f"The AI could not read {failed_windows} of {reading.batches} parts of your chat" + (f" ({why})" if why else "") + "." + (f" {said}" if said else "") + " Those parts used the word rules only.")
            notes.extend(read_notes(ai_read, ai_total, sub, cap))
            t = checks.tally() if (checks is not None and checks.planned) else None; got = (t["held"] + t["weaker"] + t["not_confirmed"]) if t else 0; elig = int((check_plan or {}).get("eligible") or 0)
            if mode == "in_depth":
                r2 = ai.read2_info
                if r2["windows"] and r2["failed"]: notes.append(f"The second read could not read {r2['failed']} of {r2['windows']} parts. Those parts count once.")
                notes.extend(in_depth_notes(len(reading.read_ok & reading.read_ok2) if reading else 0, sub, got, elig))           # what In-depth really did, from the numbers
            else: notes.extend(screening_notes(got, elig))
            if t is not None:
                if got and t["held"] == got: notes.append("The 1 checked finding held." if got == 1 else f"All {got:,} checked findings held.")
                elif got:
                    bits = [x for x in (f"{t['held']} held" if t["held"] else "", f"{t['weaker']} got weaker" if t["weaker"] else "", f"{t['not_confirmed']} could not be confirmed" if t["not_confirmed"] else "") if x]
                    notes.append((", ".join(bits[:-1]) + " and " + bits[-1] if len(bits) > 1 else bits[0]) + ".")
                rm = applied["removed_patterns"] + applied["removed_hints"]
                if rm: notes.append(f"{_plural(rm, 'finding that only the AI named was', 'findings that only the AI named were')} removed.")
                if t["not_checked"]:                                                                  # an answer that cannot be used (a copy of the example, no message cited, not JSON, a timeout) checks nothing: the finding keeps its level
                    nc = t["not_checked"]; cwhy, csaid = ai_run.reason_note(checks.reasons, getattr(checks, "codes", None))
                    notes.append(f"The AI check could not be used for {_plural(nc, 'finding', 'findings')}" + (f" ({cwhy})" if cwhy else "") + ("." if csaid else "") + (f" {csaid}" if csaid else "") +
                                 (f" {'It keeps its' if nc == 1 else 'They keep their'} level." if csaid else f", so {'it keeps its' if nc == 1 else 'they keep their'} level."))
            if check_plan and check_plan.get("over_cap"): notes.append(f"{_plural(check_plan['over_cap'], 'weaker finding was', 'weaker findings were')} not checked, because there are many. {'It is' if check_plan['over_cap'] == 1 else 'They are'} shown as {'it was' if check_plan['over_cap'] == 1 else 'they were'}.")
            if cons["ran"] and cons["changed"]: notes.append(f"The last pass changed {_plural(cons['changed'], 'finding', 'findings')} to keep the result in agreement.")
            notes.append("These are hints from the AI. They are weaker than flags.")
            hw = int(hint_info.get("windows_failed") or 0); hn = int(hint_info.get("windows") or 0)                  # the first pass and, in In-depth, the second
            hcodes = Counter(ai.hint_info.get("codes") or ()) + (Counter(ai.hint2_info.get("codes") or ()) if mode == "in_depth" else Counter()) if ai else Counter()
            hwhy, hsaid = ai_run.reason_note(hint_info.get("reasons") or {}, hcodes)
            if hw and hw >= hn: notes.append("The AI second look did not work this time" + (f": {hwhy}" if hwhy else "") + "." + (f" {hsaid}" if hsaid else "") + " Your flags are not affected.")
            elif hw:
                if hsaid: notes.append(f"The AI second look could not read {hw} of {hn} parts. {hsaid} Some hints may be missing.")
                else: notes.append(f"The AI second look could not read {hw} of {hn} parts" + (f" ({hwhy})" if hwhy else "") + ", so some hints may be missing.")
            elif not all_hints: notes.append(no_hints_note(int(hint_info.get("given") or 0), int(hint_info.get("found") or 0), int(applied["removed_hints"])))
    if not none: notes.append("Patterns describe what the messages do in the exchange. They do not say what a person thinks or wants.")
    more = counts[-1]["all"] - counts[lv - 1]["all"]
    if more > 0: notes.append(f"{_plural(more, 'more item shows', 'more items show')} at a higher level. Move the meter to see {'it' if more == 1 else 'them'}.")
    pasted_n = sum(1 for m in prepared if m.get("pasted"))
    if pasted_n and not none: notes.append(f"{pasted_n} long pasted {'text was' if pasted_n == 1 else 'texts were'} kept as one message and {'was' if pasted_n == 1 else 'were'} not read for patterns.")
    blocks = st["blocks"]
    if blocks and not none: notes.append(f"{blocks} sung {'greeting or list' if blocks == 1 else 'greetings or lists'} of short lines {'was' if blocks == 1 else 'were'} set aside and not read for patterns.")
    if final_ai and ai_info["ran"]:
        pw, pn = ai_info["windows_failed"], ai_info["windows"]; pcodes = Counter(ai.pat_info.get("codes") or ()) + (Counter(ai.pat2_info.get("codes") or ()) if mode == "in_depth" else Counter())
        pwhy, psaid = ai_run.reason_note(ai_info["reasons"], pcodes)
        if pw and pw >= pn: notes.append("The AI pattern pass did not work this time" + (f": {pwhy}" if pwhy else "") + "." + (f" {psaid}" if psaid else "") + " The word rules found the patterns shown.")
        elif pw:
            if psaid: notes.append(f"The AI pattern pass could not read {pw} of {pn} parts. {psaid} Some patterns may be missing.")
            else: notes.append(f"The AI pattern pass could not read {pw} of {pn} parts" + (f" ({pwhy})" if pwhy else "") + ", so some patterns may be missing.")
        elif ai.pat_info["items"] and not ai.pat_found and not (mode == "in_depth" and ai.pat_found2): notes.append("The AI named patterns, but none passed Felixa's checks, so none were added.")
    if not any(m["t"] is not None for m in prepared) and not none: notes.append("This chat has no times, so patterns about timing (like long silences) were not checked.")
    if cov.insufficient_data: notes.append("There is not much to read here. Finding nothing does not mean there is nothing, and it does not mean all is well.")
    if handoff:
        aside = sum(1 for m in prepared if m["hand"]); own = sum(1 for m in prepared if m["hand"] and m.get("hand_own", True)); cut = sum(1 for m in prepared if m["hand"] and m.get("cut"))
        notes.append(handoff_note(handoff, own if aside == handoff else None, cut if aside == handoff else 0))           # up to three messages are set aside for one message with the words: the note says how many have them, and that the rest of a threat typed in pieces may be in messages the cut left out
    if any(not f["in_context"] for f in flags): notes.append("Some patterns are less usual for the context you chose. They are listed under Other patterns found.")
    if any(not f["in_focus"] for f in flags): notes.append("Some patterns are outside what you asked about. They are listed under Other patterns found.")
    if plan["unmatched"]: notes.append("We could not match your own question to one of the 12 questions, so all 12 were used.")
    if not none: notes.append(levels.note_for(sens))
    timed = [m["t"] for m in prepared if m["t"] is not None]
    period = {"from": iso(min(timed)), "to": iso(max(timed))} if timed else None
    ctx_label = contexts.BY_KEY[ctx_key]["label"]; banter = contexts.banter_of(ctx_key, req["context"].get("banter"))          # how much friendly teasing the reading of exchanges lets pass (Strict, Standard or Relaxed): it follows the context unless the person picked a level
    par = config.ai_parallel(engine_key) if engine_key != "rules" else 0
    engine_used = {"key": engine_key, "model": (model or None) if engine_key != "rules" else None, "llm_read": ai_read}
    if mode: engine_used["mode"] = mode
    summary = {"messages_total": len(st["all"]), "messages_in_scope": len(scoped), "messages_read": read, "messages_handoff": handoff,
               "participants": speakers, "period": period, "engine_used": engine_used,
               "ai_read": {"read": ai_read, "of": ai_total, "cap": cap, "substantive": sub, "short_skipped": max(0, ai_total - sub), "over_limit": max(0, sub - cap)} if (engine_key != "rules" and not none) else None,        # (no category: nothing was read for one, the numbers of the Tracks are in tracks_read)
               "ignored_lines": st["ignored"], "contact_only_messages": st["contact_total"], "hints": hint_info,
               "patterns": {"found": len(all_inst), "shown": len(pattern_list), "hidden_possible": hidden_possible, "shows": PATTERNS_SHOWN[sens], "ai": ai_info, "pasted_blocks": pasted_n},
               "sung_or_list_blocks": blocks, "context": {"key": ctx_key, "label": ctx_label, "areas": area_labels, "banter": banter, "banter_label": contexts.banter_label(banter)}, "sensitivity": levels.summary_of(sens),
               "depth": _depth_summary(mode, ai if final_ai else None, reading, checks, check_plan, applied, cons, final_ai),
               "notes": notes, "not_assessable": int(cov.turns_unrated or 0), "validated": False, "volume": dict(req["volume"]),
               "speed": _speed_summary(time.monotonic() - st["t0"], ai if final_ai else None, par, mode)}
    out = {"stage": stage, "summary": summary, "levels": strength, "flags": flags, "families": sorted(fam.values(), key=lambda e: e["id"]), "timeline": timeline(prepared, flags), "hints": hint_list,
           "patterns": pattern_list, "pattern_map": pattern_map, "big_picture": big,
           "level_counts": counts, "candidates": {"flags": all_flags, "patterns": all_patterns, "hints": all_hints, "pattern_map": cand["pattern_map"], "big_picture": {str(n): bigs[n] for n in bigs}},
           "focus": categories.build_focus(plan, flags, categories.run_assessable_map({b: ("x",) for b in cov.not_assessable})), "principles": [p for p in PRINCIPLES if not (none and re.search(r"\bflag|strength|pattern", p, re.I))]}
    if req.get("tracks"): out.update(tracks_result(prepared, req["tracks"], levels.view(cand.get("track_flags", all_flags), tracks_mod.ENGINE_LEVEL), ai if (final_ai and ai is not None) else None, engine_key, stage, req.get("tracks_min")))          # an add-on beside the engine: only when a track was ticked
    if "escalation" in (req.get("tracks") or ()):
        core_esc = escalation_adapter.run(prepared, all_flags, banter=banter); out["escalation"] = core_esc
        if config.escalation_engine() == "fem" and not req.get("fem"):          # step H (a FEM reading asked for in the FEM tab, with its own reader, is made below and applied by the endpoint): the app shows FEM's stages (in the Core's shape); the Core's own answer stays beside it as `escalation_core`, and the FEM tab can switch back
            fem_res = fem_adapter.with_profile(fem_adapter.run_safe, prepared, all_flags, req.get("context"), req.get("fem_profile"), banter, req.get("hermit_fem"), True)
            applied = fem_as_core.overlay(core_esc, fem_res)
            if applied is not None and applied.get("stage_source", {}).get("engine") == "felixa_fem": out["fem"] = fem_res; out["escalation"] = applied; out["escalation_core"] = core_esc
            elif fem_res.get("reader_failed"): out["fem"] = fem_res; out["escalation"] = {**core_esc, "episodes": [], "stage_source": {"engine": "none", "why": "the AI did not read this chat"}}; out["escalation_core"] = core_esc          # the words alone give no stage
        out["talk_flow"] = talk_flow.run_safe(prepared, out["escalation"], banter)
    if req.get("fem") and "escalation" in (req.get("tracks") or ()): out["fem"] = fem_adapter.with_profile(fem_adapter.run_safe, prepared, all_flags, req.get("context"), req.get("fem_profile"), banter, req.get("fem_reader") or req.get("hermit_fem"), bool(req.get("fem_order_fallback", True)))          # FEM (experimental, beside the Core, only when asked for through /api/jobs/{id}/fem): never replaces the Core's answer
    out.update(_safety(prepared))                                                                    # FELIXA Safety (FBSI): word rules only; every risk match is held for a person, none is an alert
    _add_tiers(out)                                                                                  # the `tier` of every pattern ("toxic" or "pre_toxic"): from the safety result just made (pattern_detect.tier_of)
    if req.get("tracks"): out["times"] = message_times(prepared)                                       # when each message was written, for the Escalation page (None when the chat has no times)
    if "fem" in out and dem_model.DEM_ON: out["dem"] = dem_model.read(out["fem"], (out.get("safety") or {}).get("tem"), None, {m["i"]: m["label"] for m in prepared})          # DEM describes the falls FEM and TEM already show (held, unvalidated); only when FEM was read; with DEM_ON off the result is as before
    if changes_from is not None: out["changes"] = compare_stages(changes_from, out)
    return out


def _add_tiers(out: dict) -> None:
    """Sets `tier` on every pattern in out["patterns"] and out["candidates"]["patterns"] from out["safety"] (pattern_detect.add_tiers). Never stops a run: a pattern keeps "pre_toxic" if this fails."""
    try:
        for lst in (out.get("patterns") or [], (out.get("candidates") or {}).get("patterns") or []): pattern_detect.add_tiers(lst, out.get("safety"))
    except Exception as e:                                                                                      # noqa: BLE001
        log.error("pattern tiers failed: %s", type(e).__name__)


def _safety(prepared: Sequence[Mapping]) -> dict:
    """The answers of the Safety module (result["safety"]) and the Conflict module (result["conflict"]). They never stop a run: if they fail the pages say they were not read, and the log holds the error type, never text."""
    try: return felixa_safety.analyze_all(prepared)
    except Exception as e:                                                                                      # noqa: BLE001
        log.error("safety module failed: %s", type(e).__name__); return {"safety": None, "conflict": None}


def tracks_result(prepared: Sequence[Mapping], wanted: Sequence[str], flags: Sequence[Mapping], ai: "ai_run.Outcome | None", engine_key: str, stage: str, minimums: Mapping | None = None) -> dict:
    """The result fields of the ticked tracks. Empathy has a reading pass of its own (empathy_ai) and its own row (empathy_result); the other tracks are read by `_tracks_result`."""
    if "empathy" in wanted: return empathy_result.tracks_result(prepared, wanted, flags, ai, engine_key, stage, minimums, _tracks_result)
    return _tracks_result(prepared, wanted, flags, ai, engine_key, stage, minimums)


def _tracks_result(prepared: Sequence[Mapping], wanted: Sequence[str], flags: Sequence[Mapping], ai: "ai_run.Outcome | None", engine_key: str, stage: str, minimums: Mapping | None = None) -> dict:
    """The result fields of the ticked tracks: `tracks` (tracks.build), `tracks_note` (what to keep in mind, in plain words) and `tracks_read` (how they were read, in numbers). With an AI engine and the final stage, the AI's marks
    decide (tracks_ai); a part of the chat it could not read is left out and said. Before that (the first look) and with the word rules, the word rules and the engine's own flags (Level 2) count. Numbers only."""
    info = ai.track_info if ai is not None else None; got = tracks_ai.put_together(ai.track_found, wanted) if (ai is not None and ai.track_found) else None
    by_ai = bool(got and got["read"]); ran = bool(info and info["ran"]); of = sum(1 for m in prepared if tracks_ai.readable(m))
    partial = engine_key != "rules" and stage == "rules"
    why, said = ai_run.reason_note(info["reasons"], info["codes"]) if (info and info["windows_failed"]) else ("", "")                  # codes and reasons only, never a word of the chat
    note = tracks_mod.note("ai" if by_ai else "rules", read=len(got["read"]) if by_ai else 0, of=of - (info["left_out"] if info else 0) if by_ai else 0, ran=ran and not by_ai, partial=partial, skipped=info["left_out"] if info else 0, local=engine_key == "ollama", why=why, said=said)
    read = {"by": "ai" if by_ai else "rules", "stage": "partial" if partial else "final", "read": len(got["read"]) if by_ai else of, "of": of, "windows": info["windows"] if info else 0, "windows_failed": info["windows_failed"] if info else 0, "left_out": info["left_out"] if info else 0}
    if by_ai and getattr(ai, "track_model", None): read.update(model=ai.track_model, model_label=config.model_label(engine_key, ai.track_model))                  # which model read them: the stronger model of the engine (callers.tracks_model)
    return {"tracks": tracks_mod.build(prepared, wanted, flags, ai=({**got, "conf": dict(ai.track_conf)} if got else None), min_hits=(minimums or {}).get("hits"), min_read=(minimums or {}).get("read")), "tracks_note": note, "tracks_read": read}


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def compare_stages(first: Mapping, final: Mapping) -> dict:
    """What the AI changed between the first (rules) result and the final one, in numbers and in one plain sentence. Patterns are matched by their `uid`, flags by their key.
    Both results hold the lists of the chosen level. A flag or pattern that is not in the final list but is still in the final `candidates` was not dropped: the check moved it to a later level and the meter
    shows it. Those are `flags_later` and `patterns_later`; `flags_removed` and `patterns_removed` are the ones that really went."""
    cand = final.get("candidates") or {}
    still_f = {f["key"] for f in cand.get("flags") or ()}; still_p = {p["uid"] for p in cand.get("patterns") or ()}
    fk = {f["key"] for f in first["flags"]}; lk = {f["key"] for f in final["flags"]}
    fu = {p["uid"]: p for p in first["patterns"]}; lu = {p["uid"]: p for p in final["patterns"]}
    added_p = [u for u in lu if u not in fu]; left_p = [u for u in fu if u not in lu]; left_f = fk - lk
    stronger = [u for u in lu if u in fu and (lu[u]["source"] != fu[u]["source"] or lu[u]["confidence"] != fu[u]["confidence"])]
    c = {"flags_added": len(lk - fk), "flags_removed": len(left_f - still_f), "flags_later": len(left_f & still_f), "hints_added": len(final["hints"]), "patterns_added": len(added_p),
         "patterns_removed": sum(1 for u in left_p if u not in still_p), "patterns_later": sum(1 for u in left_p if u in still_p), "patterns_changed": len(stronger)}
    parts = []
    if c["hints_added"]: parts.append(_plural(c["hints_added"], "new hint", "new hints"))
    if c["patterns_added"]: parts.append(_plural(c["patterns_added"], "pattern", "patterns"))
    if c["flags_added"]: parts.append(_plural(c["flags_added"], "flag", "flags"))
    text = ""
    if parts: text = " and ".join([", ".join(parts[:-1]), parts[-1]] if len(parts) > 2 else parts) + (" was" if (len(parts) == 1 and (c["hints_added"] == 1 or c["patterns_added"] == 1 or c["flags_added"] == 1)) else " were") + " added."
    extra = []
    if c["patterns_changed"]: extra.append(_plural(c["patterns_changed"], "pattern was", "patterns were") + " confirmed or updated")
    if c["flags_removed"]: extra.append(_plural(c["flags_removed"], "flag was", "flags were") + " removed")
    if c["patterns_removed"]: extra.append(_plural(c["patterns_removed"], "pattern was", "patterns were") + " dropped")
    if extra: text = (text + " " if text else "") + "; ".join(e[0].upper() + e[1:] if i == 0 else e for i, e in enumerate(extra)) + "."
    later = [_plural(n, one, many) for n, one, many in ((c["flags_later"], "flag", "flags"), (c["patterns_later"], "pattern", "patterns")) if n]
    if later: text = (text + " " if text else "") + " and ".join(later) + " moved to a higher level. Move the meter to see " + ("it." if c["flags_later"] + c["patterns_later"] == 1 else "them.")
    c["text"] = text or ("No category was read, so the AI changed no flag, hint or pattern." if (final.get("focus") or {}).get("none") else "The AI did not change the first results.")
    return c


HERMIT_NOTE = "The Hermit AI reader read every message. TEM was fed by the AI only (no word lists)."
TENSION_NOTE = "The AI also read tense signals (upset, irritated, sarcastic, dismissive, self-centred, confused) and used them to place T."
ACTION_NOTE = "Word rules also looked for cooling actions against each person's own usual messages (less effort, more distance, a limit or a no, a late reply) and used them to place T. Less warmth, withheld engagement and flat evaluation were not read."
HERMIT_LOOK_NONE = "The Hermit reader marked nothing for a second look, so the AI hints and the AI pattern pass did not run."


def hermit_second_look(st: dict, res, reading: "Reading", caller, say: Callable[[str, int, int], None], tell: Callable[[int, int | None], None]) -> tuple["ai_run.Outcome", dict]:
    """The hints and the AI pattern pass of a Hermit run. The Hermit reader never fills `Reading.chosen`, so the windows come from what it marked (hermit_look.weights): a Toxic or High Risk match, an escalation candidate,
    a cue, a message inside a pattern the word rules found. At most config.HERMIT_LOOK_MAX_WINDOWS windows (two calls each); a calm chat marks nothing and nothing is asked. What the AI answers goes through the same
    rules as in any run (hints.validate, patterns_ai.validate). Returns (Outcome, None, None, look) where `look` is the numbers of the pass: ran, marked, windows, left_out, calls, the estimate."""
    prepared = st["prepared"]; engine_key, model = st["engine_key"], st["model"]
    none = bool(((st["req"].get("focus_plan")) or {}).get("none"))                                                      # no category: no hint or pattern is kept, so none is asked for
    weight = {} if none else hermit_look.weights(res, prepared, st["rule_inst"])
    wins, plan = hermit_look.windows_of(weight, prepared, engine_key)
    look = {"ran": False, **plan, "calls": 0, "checks": 0, "estimate": hermit_look.estimate_of(plan, engine_key, model)}
    ai = ai_run.Outcome()
    if not wins: return ai, look
    reading.chosen = sorted({k for w in wins for k in w}); batches = reading.batches
    c0 = int(getattr(caller, "calls", 0) or 0)
    ai = asyncio.run(ai_run.run_ai(prepared, reading, caller, model, engine_key, st["label_short"], second_look=True, say=say, meter=lambda pct, left: tell(90 + pct * 6 // 100, left), depth="screening", meter_top=95, windows=wins))
    reading.batches = batches                                                                                           # run_ai counted the reading windows of the old route (none here)
    look.update(ran=True, calls=int(getattr(caller, "calls", 0) or 0) - c0, windows_failed=int(ai.hint_info["windows_failed"]) + int(ai.pat_info["windows_failed"]))
    return ai, look


def plan_hermit_checks(cand: Mapping, st: Mapping) -> tuple[list["verify.Case"], dict]:
    """The checks of a Hermit run, the same findings as the old route's Screening and in the same order: first the patterns (the ones the AI named, then the ones the word rules found, together at most
    config.CHECK_MAX_PATTERNS, strongest first inside each group), then the flags that could show by Level 3 (at most config.CHECK_MAX_FLAGS_SCREENING, strongest first). Deterministic: the same chat gives the same cases.
    Returns (cases, {"over_cap", "eligible", "patterns", "flags", "hints"}). Then the hints (at most config.CHECK_MAX_HINTS, strongest first)."""
    ai_uids = {p["uid"] for p in cand["patterns"] if p.get("source") != "rules"}
    rule_uids = {p["uid"] for p in cand["patterns"] if p.get("source") == "rules"}
    pa_ai, _ = plan_checks(cand, st, "screening", only_patterns=ai_uids) if ai_uids else ([], {})
    pa_rule, _ = plan_checks(cand, st, "screening", only_patterns=rule_uids) if rule_uids else ([], {})
    lim_p = config.CHECK_MAX_PATTERNS; pa = (pa_ai + pa_rule)
    pa_all = len(pa); pa = pa[:lim_p]
    n2l = {m["speaker"]: m["label"] for m in st["prepared"]}
    for lab, short in st["label_short"].items(): n2l.setdefault(short, lab)
    fl = verify.flag_cases([f for f in cand["flags"] if not needs_replies(f, st)], n2l, 10 ** 6, 3); lim_f = config.CHECK_MAX_FLAGS_SCREENING
    hi = verify.hint_cases(cand["hints"], n2l, 10 ** 6); lim_h = config.CHECK_MAX_HINTS
    return pa + fl[:lim_f] + hi[:lim_h], {"over_cap": max(0, pa_all - lim_p) + max(0, len(fl) - lim_f) + max(0, len(hi) - lim_h), "eligible": pa_all + len(fl) + len(hi), "patterns": len(pa), "flags": min(len(fl), lim_f), "hints": min(len(hi), lim_h)}


def hermit_checks(st: dict, cand: dict, ai: "ai_run.Outcome", checks, check_plan, look: dict, caller, say: Callable[[str, int, int], None], tell: Callable[[int, int | None], None]):
    """The final checks of a Hermit run (verify.py: one call each, the same caller, prompt and validation as the old route's Screening): each flag that could show by Level 3 (at most 80) and each pattern (the AI's and the word
    rules', at most 16 together) against the messages around the ones it rests on. `not_confirmed` moves the item to Level 4 (a pattern only the AI named is dropped, as before), `weaker` one level later; a check that fails
    or times out leaves the item as it was (unchecked). Flags, patterns and hints are touched (a hint that is not confirmed is only hidden): no High Risk, Toxic or TEM item. Runs whether or not the second look ran (a chat with flags and no mark has flags)."""
    cases, plan = plan_hermit_checks(cand, st)
    if not cases: return checks, plan, look
    engine_key, model = st["engine_key"], st["model"]; par = config.ai_parallel(engine_key)
    tokens = config.CHECK_THINKING_TOKENS.get("screening", 0); chk = caller.with_thinking(tokens) if (tokens and hasattr(caller, "with_thinking")) else caller
    c0 = int(getattr(chk, "calls", 0) or 0)
    checks = asyncio.run(ai_run.run_check_stage(cases, st["prepared"], chk, model, engine_key, "screening", say=say, meter=lambda pct, left: tell(96 + pct * 3 // 100, left), parallel=par, start_percent=0, end_percent=100, after_seconds=0.0))
    ai.calls = look["calls"] + int(getattr(chk, "calls", 0) or 0) - c0; ai.seconds += checks.seconds
    look = {**look, "checks": len(cases), "check_patterns": plan["patterns"], "check_flags": plan["flags"], "check_hints": plan["hints"], "calls": look["calls"] + len(cases),
            "estimate": hermit_look.estimate_of({k: look.get(k, 0) for k in ("windows", "shown", "chars")}, engine_key, model, len(cases))}
    return checks, plan, look


def hermit_look_notes(look: Mapping) -> list[str]:
    """What the second look of a Hermit run did, from the numbers (no text of the chat)."""
    if not look["ran"]: return [HERMIT_LOOK_NONE] if not look["marked"] else []
    part = lambda n: "part" if n == 1 else "parts"
    out = [f"The AI second look (hints and patterns) read {look['shown']:,} messages around what the Hermit reader marked, in {look['windows']} {part(look['windows'])}."]
    if look["left_out"]: out.append(f"The second look has a limit: {look['left_out']} {part(look['left_out'])} with fewer marked messages {'was' if look['left_out'] == 1 else 'were'} not read.")
    return out


def hermit_check_notes(look: Mapping) -> list[str]:
    """What the final checks of a Hermit run asked, from the numbers: how many flags and patterns got a check call (the verdicts and the ones that could not be used are in the notes of `assemble`)."""
    f, p, h = int(look.get("check_flags") or 0), int(look.get("check_patterns") or 0), int(look.get("check_hints") or 0)
    if not (f or p or h): return []
    nf = f"{f:,} flag{'' if f == 1 else 's'}"; npat = f"{p:,} pattern{'' if p == 1 else 's'}"; nh = f"{h:,} hint{'' if h == 1 else 's'}"
    return [f"The AI checked {' and '.join(x for x, n in ((nf, f), (npat, p), (nh, h)) if n)} (up to Level 3) once against the 3 messages before and after each message they rest on."]


def hermit_empathy(st: dict, req: Mapping, caller, ai: "ai_run.Outcome", say: Callable[[str, int, int], None], tell: Callable[[int, int | None], None]) -> None:
    """The Empathy pass (empathy_ai) of a Hermit run, when the track Empathy was ticked: every message is read again with the empathy codebook, by the model the Tracks read with (on the local engine the
    strongest installed one). What it found goes into `ai`, so `tracks_result` builds the Empathy row and its reading. Nothing else of the run changes: a window that fails leaves the word-count row."""
    engine_key, model = st["engine_key"], st["model"]
    by = (req.get("engine") or {}).get("tracks_model") or callers.tracks_model(engine_key, model)
    got = asyncio.run(ai_run.run_ai(st["prepared"], Reading([], st["cap"], "screening"), caller, model, engine_key, st["label_short"], second_look=False, say=say, meter=lambda pct, left: tell(97 + pct * 2 // 100, left),
                                    depth="screening", meter_top=99, empathy=True, tracks_model=by))
    ai.empathy_found, ai.empathy_info, ai.track_model = got.empathy_found, got.empathy_info, got.track_model
    if got.empathy_found:                                                            # the short explanation, by the same model, from the amounts alone
        all_ = empathy_ai.put_together(got.empathy_found)
        ai.empathy_words = asyncio.run(empathy_words.write(caller, by, empathy_read.build(st["prepared"], all_["tags"], all_["read"])))


def run_hermit(st: dict, req: Mapping, caller, say: Callable[[str, int, int], None], tell: Callable[[int, int | None], None], partial: Callable[[dict], None] | None) -> dict:
    """The run with the Hermit AI reader (hermit_reader) in place of the old AI reading: every message is read by the AI (no word-rule selection, no hand-off screen for the reader), for the cues, escalation and High Risk.
    The cues go to the engine through `Reading` exactly as the old reading's did; a message the AI did not read is not in `read_ok`, so it is never counted as calm. The word rules of `start` still run (the first result and the word-rule screen
    stay as they are); only their use as the AI's filter is gone. What Hermit read besides the cues is in result["hermit"] (escalation candidates and High Risk in the shape of safety_ai, `not_read`, `notice`). The engine key stays the
    real engine (claude_cli or ollama), so the timings, limits and labels work as before. The tick for a cloud engine was checked before the run (main.resolve_engine); hermit_reader checks it again."""
    engine_key, model = st["engine_key"], st["model"]; eng = req["engine"]; prepared = st["prepared"]
    reading = Reading([], st["cap"], "screening"); first = None
    if partial is not None:
        first = assemble(st, "rules", reading=reading); partial(first); tell(5, None)
    say("Reading with Hermit", 0, 1)

    def tick(done: int, total: int) -> None:
        say("Reading with Hermit", done, max(total, 1)); tell(5 + int(85 * done / max(total, 1)), None)
    tension_on = config.tension_layer(eng.get("tension_layer"))                                           # OFF by default: the layers, the calls and the result are then exactly as before
    esc_opts = tuple(o for o, on in (("banter_guard", config.banter_guard(eng.get("banter_guard"))), ("spam_not_attack", config.spam_not_attack(eng.get("spam_not_attack"))), ("who_presses", config.who_presses(eng.get("who_presses")))) if on)          # all OFF by default: the escalation prompt is then the default one, byte for byte
    v2_parts = config.model_v2_parts(eng.get("model_v2_parts")) if config.model_v2(eng.get("model_v2")) else ()                  # the finalised model (engine option model_v2, OFF by default): empty when OFF
    if v2_parts and "prompt" in v2_parts: esc_opts = (*esc_opts, "model_v2")
    res = asyncio.run(hermit_reader.read_chat(prepared, model=model, engine=engine_key, consent=bool(eng.get("consent")), caller=caller, progress=tick, escalation_options=esc_opts, tension_prompt=config.tension_prompt(eng.get("tension_prompt")), live_last=int(req.get("live_newest") or 0), **({"layers": tuple(l for l in (*hermit_reader.LAYERS, *(("tension",) if tension_on else ())) if not (req.get("light") and l == "high_risk") and (not (req.get("live_newest") or req.get("light")) or l in ("cues", "escalation", "tension")))} if (tension_on or req.get("light") or req.get("live_newest")) else {})))
    hits, ok = hermit_reader.reading_parts(res, prepared); reading.hits, reading.read_ok = hits, ok
    cues = res.coverage.get("cues", {}); reading.batches = cues.get("windows_ok", 0) + cues.get("windows_failed", 0); reading.failed = cues.get("windows_failed", 0)
    if not any("ok" in st_.values() for st_ in res.status.values()):                                    # nothing was read by any layer: the AI was asked and nothing came back
        codes = Counter(); [codes.update(c.get("reasons", {})) for c in res.coverage.values()]
        err = res.info.get("refused") or getattr(caller, "last_error", None) or (codes.most_common(1)[0][0] if codes else "call_failed")
        raise AnalysisError(err, plain(err))
    st = {**st, "req": {**st["req"], "hermit_fem": hermit_reader.fem_reader_info(res, model, who_presses="who_presses" in esc_opts, banter_guard="banter_guard" in esc_opts, model_v2_parts=v2_parts)}, "mode": "screening"}      # FEM reads the escalation candidates Hermit proposed (the checker still checks each one); the second look below is one read, so the run says Screening
    ai, look = hermit_second_look(st, res, reading, caller, say, tell); checks = check_plan = None
    cand = candidates(st, "final", ai, reading)
    checks, check_plan, look = hermit_checks(st, cand, ai, checks, check_plan, look, caller, say, tell)
    if "empathy" in (st["req"].get("tracks") or ()): hermit_empathy(st, req, caller, ai, say, tell)
    say("Writing the result", 0, 1)
    out = assemble(st, "final", ai=ai, reading=reading, changes_from=first, cand=cand, checks=checks, check_plan=check_plan)
    drop = ("Screening: the AI checked", "The AI read all ", "The other ")                                             # the old reading's notes (which messages it chose, what was checked): the Hermit reader reads every message and the notes below say what was done
    out["summary"]["notes"] = [*[n.replace("Felixa set them aside.", "The Hermit reader read them too, like every message.") for n in out["summary"].get("notes", []) if not n.startswith(drop)], HERMIT_NOTE, *hermit_look_notes(look), *hermit_check_notes(look), *([res.notice] if res.notice else [])]
    if tension_on:                                                                                      # the owner's new T: a fixed rule over the tense signals the AI proposed (felixa_fem/tension.py); only the T mark moves
        if isinstance(out.get("fem"), dict):
            fem_adapter.apply_tension(out["fem"], prepared, res.tension, [n for n, s_ in res.status.get("tension", {}).items() if s_ == "ok"], indicators=config.tension_indicators(eng.get("tension_indicators")), fixes=config.action_fixes(eng.get("action_fixes")), model_v2_parts=v2_parts)
            out["summary"]["notes"] = [*out["summary"].get("notes", []), TENSION_NOTE, ACTION_NOTE]
    if v2_parts and isinstance(out.get("fem"), dict): fem_adapter.apply_model_v2(out["fem"], prepared, v2_parts)                 # the finalised model: new fields under result["fem"]["model_v2"] only
    if isinstance(out.get("fem"), dict):
        say("Reading the silences", 0, 1)
        try: out["fem"]["quiet_forms"] = asyncio.run(quiet_ai.read(prepared, caller, callers.tracks_model(engine_key, model) or model))
        except Exception: out["fem"]["quiet_forms"] = {"status": "off", "findings": []}            # noqa: BLE001  a failed reading of the silences never costs the rest of the result
    out["hermit"] = {"reader_version": hermit_reader.READER_VERSION, "escalation": {**{k: sorted(v) if isinstance(v, set) else v for k, v in hermit_reader.escalation_pass(res).items()}},
                     "high_risk": hermit_reader.high_risk_result(res, prepared, model), "not_read": {l: list(v) for l, v in res.not_read.items()}, "status_counts": {l: {k: v for k, v in c.items() if k in ("ok", "missing", "unparsable", "skipped", "unavailable")} for l, c in res.coverage.items()},
                     "notice": res.notice, "second_look": look, **{k: v for k, v in hermit_tem.read(res, prepared, model, (req.get("context") or {}).get("game_setting")).items()},
                     **({"tension": {**hermit_reader.tension_pass(res), "layer": True, "applied": bool((out.get("fem") or {}).get("tension", {}).get("applied")), "t": (out.get("fem") or {}).get("tension", {}).get("t"), "actions": list((out.get("fem") or {}).get("tension", {}).get("actions") or []), "T_react": list((out.get("fem") or {}).get("tension", {}).get("t_react") or [])}} if tension_on else {})}
    if v2_parts and tension_on and isinstance(out["hermit"].get("tension"), dict): out["hermit"]["tension"]["model_v2"] = {k: (out.get("fem") or {}).get("model_v2", {}).get(k) for k in ("parts", "delay", "pursuit")}          # the T side of the finalised model, beside the other tension fields
    merged = hermit_tem.merge_into_safety(out.get("safety"), out["hermit"]["high_risk"], out["hermit"])                  # the AI's High Risk and Toxic matches join the Safety list; TEM there is the AI-fed one
    if merged is not None: out["safety"] = merged
    if merged is not None: _add_tiers(out)                                                                              # the AI's High Risk and Toxic matches may add to the tiers
    if dem_model.DEM_ON and "fem" in out: out["dem"] = dem_model.read(out["fem"], out["hermit"].get("tem"), list(res.dem) if "ok" in res.status.get("dem", {}).values() else None, {m["i"]: m["label"] for m in prepared})                 # DEM over FEM and the Hermit-fed TEM
    return out


def _run_hermit(all_msgs: Sequence[Mapping], req: Mapping, caller=None, progress: Callable[[str, int, int], None] | None = None, partial: Callable[[dict], None] | None = None,
        meter: Callable[[int, int | None], None] | None = None) -> dict:
    """The whole analysis. `req` is the validated request as plain values (timeframe, volume, sensitivity, engine {key, model, mode}, context {key, areas as labels}). Blocking; call it from a worker thread.
    The run is always made at the widest level; `req["sensitivity"]` only sets which findings are in the old lists. With an AI engine and a `partial` callback, the first result (stage "rules": the word rules,
    the flags, the patterns of the word rules and the big picture, in seconds) is handed to `partial` while the AI is still reading; the result returned is the final one (stage "final", with `changes`: what the
    AI added). `meter(percent, seconds_left)` reports the overall progress.
    The AI phase: the reading, the second look and the pattern pass together (In-depth: and the second independent read of all three), then the checks of the findings, then the big picture."""
    say0 = progress or (lambda stage, done, total: None); tell = meter or (lambda percent, left: None); last = [("Choosing the messages", 0, 1)]

    def say(stage: str, done: int, total: int) -> None:
        last[0] = (stage, done, total); say0(stage, done, total)
    st = start(all_msgs, req, say); st["look"] = lambda: say0(*last[0]); engine_key = st["engine_key"]
    if engine_key == "rules": return assemble(st, "final")
    if (req.get("engine") or {}).get("reader") == "hermit": return run_hermit(st, req, caller, say, tell, partial)
    mode = st["mode"]; model = st["model"]; first = None
    none = bool((req.get("focus_plan") or {}).get("none"))                                                  # no category is taken under consideration: the AI is given nothing to read for them, only the Tracks
    reading = Reading([] if none else st["prepared"], st["cap"], mode, look=st["look"])
    if partial is not None:
        if not none: say("Looking for patterns", 0, 1)                                                      # (with no category no pattern is looked for: the first pass the AI runs says what it does)
        first = assemble(st, "rules", reading=reading)
        partial(first); tell(5, None)
    windows = len(reading.batches_plan()); ai = ai_run.Outcome(); checks = None; plan = None; cand = None
    a_s, s_s, c_s, k_s = estimate.call_seconds(engine_key, model); par = config.ai_parallel(engine_key)
    after = 0.0 if none else estimate.check_calls(len(reading.chosen), mode) * (k_s + estimate.THINKING_SECONDS.get(mode, 0.0)) / par + c_s                 # no category: no checks and no big picture follow
    wanted = [t for t in (req.get("tracks") or ())]; track_windows = len(tracks_ai.make_windows(st["prepared"])) if wanted else 0              # the ticked tracks: the Tracks pass is queued with the others
    if windows or track_windows:
        ai = asyncio.run(ai_run.run_ai(st["prepared"], reading, caller, model, engine_key, st["label_short"], second_look=True, say=say, meter=tell, depth=mode, after_seconds=after, big_picture_planned=False, meter_top=80, tracks=[t for t in wanted if t != "empathy"], empathy="empathy" in wanted, tracks_model=((req.get("engine") or {}).get("tracks_model") or callers.tracks_model(engine_key, model)) if wanted else None))
        err = ai.fatal or getattr(caller, "last_error", None)
        if err and ((windows and not reading.read_any()) or (none and not (ai.track_found or ai.empathy_found))): raise AnalysisError(err, plain(err))             # the AI was asked and nothing came back (with no category the Tracks are the whole run)
        sink = getattr(caller, "teach", None)
        if isinstance(sink, dict) and (ai.track_found or ai.empathy_found):                                                       # only when the person ticked "keep what the AI read": the masked messages go into a slot beside the job (tracks_teach), never into the result
            from . import tracks_teach
            tracks_teach.keep(sink, st["prepared"], st["scoped"], ai, wanted, caller, engine_key, st["all"])
    have = bool(windows and reading.read_any())
    cand = candidates(st, "final", ai, reading)
    if have:
        cases, plan = plan_checks(cand, st, mode)
        if cases:
            tokens = config.CHECK_THINKING_TOKENS.get(mode, 0); chk = caller.with_thinking(tokens) if (tokens and hasattr(caller, "with_thinking")) else caller
            checks = asyncio.run(ai_run.run_check_stage(cases, st["prepared"], chk, model, engine_key, mode, say=say, meter=tell, parallel=par, start_percent=80, end_percent=96, after_seconds=c_s))
            ai.calls = int(getattr(caller, "calls", 0)) + (int(getattr(chk, "calls", 0)) if chk is not caller else 0); ai.seconds += checks.seconds
    polish = None
    if have and ai.pat_info["ran"]:
        def polish(template: Mapping) -> Mapping | None:
            say("Writing the big picture", 0, 1); got = asyncio.run(patterns_ai.polish(caller, model, template, st["label_short"])); say("Writing the big picture", 1, 1); return got
    say("Writing the result", 0, 1)
    return assemble(st, "final", ai=ai, reading=reading, polish=polish, changes_from=first, cand=cand, checks=checks, check_plan=plan)


def run(all_msgs: Sequence[Mapping], req: Mapping, caller=None, progress: Callable[[str, int, int], None] | None = None, partial: Callable[[dict], None] | None = None,
        meter: Callable[[int, int | None], None] | None = None) -> dict:
    """The whole analysis, by engine family (`req["engine"]["family"]`). "hermit", or no family at all, is `_run_hermit`: exactly the run that was here before the Phantom engine. "phantom" and "both" are
    phantom_family.run, which runs the same Hermit run for "both" and adds the Phantom engine's result under result["phantom"]."""
    family = (req.get("engine") or {}).get("family") or "hermit"
    if family == "hermit": return _run_hermit(all_msgs, req, caller, progress, partial, meter)
    from . import phantom_family
    return phantom_family.run(family, _run_hermit, all_msgs, req, caller, progress, partial, meter)
