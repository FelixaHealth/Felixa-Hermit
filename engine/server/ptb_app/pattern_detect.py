"""High-sensitivity pattern detectors. Deterministic, local, no model, no network. They work on the parsed messages (speaker, order, optional times) and find PATTERN INSTANCES: sequences of messages
that play the steps of a named pattern from `patterns.py`.

Input: a list of messages {n (the number the page shows), who, text, t (epoch seconds or None), skip (bool, optional)}. A message with `skip` (a hand-off message, a pasted block, a message that is only
a contact detail) is a turn in the order but is never read. Hand-off wording is never assessed.

Output of detect(): a list of instances (before the sensitivity filter), strongest first:
  {key, roles {role: name}, steps [{step, role, who, n, excerpt, what_happens}], events (every step found, up to 24), repeats, loop {repeats, from_n, to_n} | None, span (first_n, last_n),
   strength 1..5, confidence "clear"|"likely"|"possible", counter [{n, who, excerpt}], cues int, source "rules"}

What the numbers mean (documented here and in the README):
  - repeats: how many times the loop came round (for the pressure loop, the number of asks after a no)
  - strength (1 to 5): from repeats, how close together the steps are, escalation (stronger words, please, guilt, offers) and whether the asking went on after an explicit step back
  - confidence: from the number of independent cues. 3 or more = clear, 2 = likely, 1 = possible. If most requests were accepted, one step down.
  - excerpt: at most 80 characters of the person's own local text, the sentence that holds the cue
A step with n None is a silence (no message): its excerpt says how long it lasted.
  - span and loop come from EVERY step found. `events` keeps at most MAX_EVENTS of them (the steps of the diagram first, then an even spread), so a long chat does not cut the span short.

These detectors read wording and order. They say nothing about what a person thinks, wants or means."""
from __future__ import annotations
import re
from bisect import bisect_left, bisect_right
from collections import Counter
from typing import Any, Callable, Mapping, Sequence

from . import pattern_lexicon as lex, patterns

W_REPLY = 8                          # messages within which an answer counts as the answer to an ask
W_CHAIN = 20                         # messages between two links of one chain
MERGE_GAP = 40                       # chains of the same two people closer than this are one instance
MAX_EVENTS = 24
SILENCE_HOURS = 12.0                 # a gap with no reply this long, then the first side checks in
ORDER = {"possible": 0, "likely": 1, "clear": 2}


# ---- the working view of a chat ------------------------------------------------------------------------------------------------------------------------------------------------

_KEY_STEPS = frozenset({"stepback", "ask_after", "cross", "drop", "guilt", "offer", "reframe", "sorry", "again", "follow_up", "deflect", "probe", "probe_again", "hint", "hint_again", "keep", "chase", "intense", "limit"})
_ESCALATE = lex._c(r"\bplease\b", r"\bagain\b", r"\bone more\b", r"\bonce more\b", r"\bsay yes\b", r"\breconsider\b", r"\bit'?s important\b")


def _choose(items: list[dict], k: int) -> list[dict]:
    """k of the items, in order. The room is shared between the kinds of message (a clear step back, a step that carries the pattern, stronger asking words, the rest, by `sal`), each kind spread evenly
    over the chat, so a long loop shows its step backs AND its "please" asks, not only one kind."""
    if k >= len(items): return list(items)
    if k <= 0: return []
    levels = sorted({it.get("sal", 0) for it in items}, reverse=True); quota = max(1, k // max(1, min(len(levels), 3))); pick: set[int] = set()
    for lv in levels:
        pool = [j for j, it in enumerate(items) if it.get("sal", 0) == lv and j not in pick]
        pick.update(_even(pool, min(quota, k - len(pick), len(pool))))
        if len(pick) >= k: break
    left = [j for j in range(len(items)) if j not in pick]
    pick.update(_even(left, k - len(pick)))
    return [items[j] for j in sorted(pick)][:k]


LOOK_EVERY = 25                      # messages between two calls of the `tick` of detect(): the word lists of a long chat take a second, and a Stop must be felt within a fraction of that
LOOK_CHARS = 12_000                  # ... and after this many characters of text, whichever comes first (the same number as pipeline.LOOK_CHARS): 25 messages of 3,900 characters are half a second to two seconds of word lists, so a look every 25 messages alone does not make a Stop felt within a fraction of a second when the messages are long


class Ctx:
    def __init__(self, msgs: Sequence[Mapping], tick: Callable[[int, int], None] | None = None):
        self.m = list(msgs); self.N = len(self.m); self._tick = tick; self._cut = 0          # _cut: characters of text cut into excerpts since the last look at Stop
        self.who = [str(m.get("who") or "") for m in self.m]
        self.skip = [bool(m.get("skip")) or not str(m.get("text") or "").strip() for m in self.m]
        self.T: list[dict] = []; chars = 0
        for i in range(self.N):
            text = "" if self.skip[i] else str(self.m[i]["text"])
            if tick is not None and (i % LOOK_EVERY == 0 or (chars and chars + len(text) > LOOK_CHARS)): tick(i, self.N); chars = 0          # a look every LOOK_EVERY messages or every LOOK_CHARS characters
            chars += len(text)
            self.T.append({} if self.skip[i] else lex.tag(text))
        self.speakers = list(dict.fromkeys(w for w, s in zip(self.who, self.skip) if w and not s))
        self._g: dict[int, dict] = {}; self._heat: dict[int, int] = {}; self._pos: list[int] | None = None; self._names: dict[str, re.Pattern] | None = None; self._ment: dict[int, list[str]] = {}          # for the group detectors only

    def has(self, i: int, *tags: str) -> bool:
        return any(t in self.T[i] for t in tags)

    def _look(self, size: int) -> None:
        """A look at Stop every LOOK_CHARS characters of text that is cut into an excerpt: the detectors cut a sentence out of a message for every step they find, which costs about 0.2 ms for a message of 4,000
        characters, so one detector of a chat of long messages could go on for a second without a look."""
        self._cut += size
        if self._tick is not None and self._cut > LOOK_CHARS: self._cut = 0; self._tick(self.N, self.N)

    def sal(self, i: int, step: str) -> int:
        """How telling a message is when there is room for only some of them: a clear step back 3; a step that carries the pattern (hurt, an offer, a dodge, a sorry ...) 2; stronger asking words 1."""
        t = self.T[i]
        if "stepback" in t: return 3
        if step in _KEY_STEPS or any(k in t for k in ("guilt", "guiltback", "bargain", "reframe", "slip", "limit", "secrecy", "insinuate", "intense", "probe")): return 2
        return 1 if "smallask" in t or _ESCALATE.search(str(self.m[i]["text"])) else 0

    def ev(self, i: int, step: str, role: str, tag: str | None = None, key: str = "") -> dict:
        m = self.m[i]; span = self.T[i].get(tag) if tag else None; text = str(m["text"]); self._look(len(text))
        return {"step": step, "role": role, "who": self.who[i], "n": m["n"], "i": i, "excerpt": lex.sentence_around(text, span, 80), "sal": self.sal(i, step)}

    def excerpt(self, i: int, *tags: str) -> str:
        span = next((self.T[i][t] for t in tags if t in self.T[i]), None); text = str(self.m[i]["text"]); self._look(len(text))
        return lex.sentence_around(text, span, 80)

    def others(self, x: str) -> list[str]:
        return [s for s in self.speakers if s != x]

    # -- helpers of the detectors added on 2026-11-26 (group and escalation patterns). They read wording the old tags do not cover (pattern_lexicon.group_tags) and never change what tag() gives. --
    def G(self, i: int) -> dict:
        """The group tags of message i (pattern_lexicon.group_tags), {} for a message that is not read."""
        if i not in self._g: self._g[i] = {} if self.skip[i] else lex.group_tags(str(self.m[i]["text"]))
        return self._g[i]

    def hg(self, i: int, *tags: str) -> bool:
        return any(t in self.G(i) for t in tags)

    def heat(self, i: int) -> int:
        if i not in self._heat: self._heat[i] = 0 if self.skip[i] else lex.heat(str(self.m[i]["text"]))
        return self._heat[i]

    def reads(self) -> list[int]:
        """The positions of the read messages that have a speaker, in order."""
        if self._pos is None: self._pos = [i for i in range(self.N) if not self.skip[i] and self.who[i]]
        return self._pos

    def after(self, i: int, k: int) -> list[int]:
        """The next k read positions after position i."""
        r = self.reads(); j = bisect_right(r, i); return r[j:j + k]

    def before(self, i: int, k: int) -> list[int]:
        """The k read positions before position i, nearest first."""
        r = self.reads(); j = bisect_left(r, i); return list(reversed(r[max(0, j - k):j]))

    def mentioned(self, i: int) -> list[str]:
        """The other speakers named in message i (first name or full name; a first name is read only when it is not an everyday word and no other speaker has it)."""
        if i in self._ment: return self._ment[i]
        if self._names is None:
            self._names = {}; firsts = Counter(_bare(s).split()[0] for s in self.speakers if _bare(s).split())
            for s in self.speakers:
                b = _bare(s); w = b.split()
                if not w: continue
                alts = [re.escape(b)]
                if len(w[0]) >= 3 and firsts[w[0]] == 1 and w[0].lower() not in _COMMON_NAMES: alts.append(re.escape(w[0]))
                self._names[s] = re.compile(r"(?<!\w)(?:" + "|".join(alts) + r")(?!\w)")
        text = "" if self.skip[i] else str(self.m[i]["text"]); self._look(len(text))
        out = [s for s, rx in self._names.items() if s != self.who[i] and rx.search(text)]
        self._ment[i] = out; return out

    def evg(self, i: int, step: str, role: str, tag: str | None = None) -> dict:
        """Like ev(), but the quoted sentence is the one that holds a group tag."""
        m = self.m[i]; text = str(m["text"]); self._look(len(text)); span = self.G(i).get(tag) if tag else None
        return {"step": step, "role": role, "who": self.who[i], "n": m["n"], "i": i, "excerpt": lex.sentence_around(text, span, 80), "sal": self.sal(i, step)}

    def silent(self, i: int, step: str, role: str, who: str, text: str) -> dict:
        """A step that is a silence (no message): n is None and the excerpt says what was not there."""
        e = self.evg(i, step, role); e.update(who=who, n=None, excerpt=text, i=i + 0.5); return e

    def runs(self) -> list[tuple[str, int, int, list[int]]]:
        """(speaker, first position, last position, positions) for each run of read messages by one speaker."""
        out: list[tuple[str, int, int, list[int]]] = []
        for i in range(self.N):
            if self.skip[i]: continue
            if out and out[-1][0] == self.who[i]: out[-1][3].append(i); out[-1] = (out[-1][0], out[-1][1], i, out[-1][3])
            else: out.append((self.who[i], i, i, [i]))
        return out

    def hours_between(self, i: int, j: int) -> float | None:
        a, b = self.m[i].get("t"), self.m[j].get("t")
        return None if a is None or b is None else (b - a) / 3600.0


def _band(cues: int) -> str:
    return "clear" if cues >= 3 else "likely" if cues == 2 else "possible"


def _down(conf: str) -> str:
    return {"clear": "likely", "likely": "possible", "possible": "possible"}[conf]


def _up(conf: str) -> str:
    return {"possible": "likely", "likely": "clear", "clear": "clear"}[conf]


def _even(idx: Sequence[int], k: int) -> list[int]:
    """k items spread evenly over idx (first and last included when k >= 2)."""
    idx = list(idx)
    if k <= 0 or not idx: return []
    if k >= len(idx): return idx
    if k == 1: return [idx[len(idx) // 2]]
    return sorted({idx[round(i * (len(idx) - 1) / (k - 1))] for i in range(k)})


def _pick_pairs(events: list[dict], limit: int = 6) -> list[dict]:
    """For patterns that alternate (warm, cool, warm, cool ...): pairs of neighbours spread evenly over the chat, so the diagram still alternates. A reply that reaches out ("chase") is kept."""
    n = len(events)
    if n <= limit: return list(events)
    chase = next((k for k, e in enumerate(events) if e["step"] == "chase"), None)
    pairs = (limit - (1 if chase is not None else 0)) // 2
    chosen = {k for st in _even(range(0, n - 1, 2), pairs) for k in (st, st + 1)}
    if chase is not None: chosen.add(chase)
    chosen.update(_even([k for k in range(n) if k not in chosen], limit - len(chosen)))
    return [events[k] for k in sorted(chosen)][:limit]


def _pick_steps(events: list[dict], limit: int = 6, priority: Sequence[str] = ("stepback", "ask_after", "cross", "drop", "guilt", "offer", "reframe", "slip"), head: int = 3, persistence: bool = False) -> list[dict]:
    """A short ordered list that shows how the pattern works. `head` events from the start (3 for a loop: ask, no, ask again; 1 for patterns that alternate), the steps that matter most (`priority`), the last
    one, and the rest spread evenly. With `persistence` the clear step back that the asking went on after (the last one) and the first ask after it are always shown."""
    if len(events) <= limit: return list(events)
    chosen = set(range(min(head, len(events))))
    if persistence:
        sb = [k for k, e in enumerate(events) if e["step"] == "stepback" and any(x["step"] == "ask_after" for x in events[k + 1:])]
        if sb:
            k = sb[-1]; chosen.add(k); chosen.add(next(j for j in range(k + 1, len(events)) if events[j]["step"] == "ask_after"))
    for p in priority:
        k = next((k for k, e in enumerate(events) if e["step"] == p and k not in chosen), None)
        if k is not None and len(chosen) < limit - 1: chosen.add(k)
    rest = [k for k in range(len(events)) if k not in chosen and k != len(events) - 1]
    chosen.update(_even(rest, limit - 1 - len(chosen)))
    chosen.add(len(events) - 1)
    return [events[k] for k in sorted(chosen)][:limit]


_COMMON_NAMES = frozenset("will mark may june august bill rose hope faith grace joy pat art dawn page rich sue drew bob rob jack hunter major".split())          # first names that are also everyday words: not read from a message


def _bare(name: str) -> str:
    """A speaker without a tag in square brackets ("[Work] Ben" is "Ben")."""
    return " ".join(re.sub(r"\[[^\]]*\]", " ", name).split())


def _first_name(name: str, speakers: Sequence[str]) -> str:
    f = name.split()[0] if name.split() else name
    return f if sum(1 for s in speakers if s.split()[:1] == [f]) == 1 and len(name.split()) > 1 else name


def _finish(ctx: Ctx, key: str, events: list[dict], roles: dict[str, str], repeats: int, cues: int, strength: int, counter: list[dict], loop: bool = True, min_conf: str | None = None,
            force_conf: str | None = None, head: int = 3, persistence: bool = False, pairs: bool = False, loop_from: int = 2, fold: bool = True, other_name: str | None = None, members: Mapping[str, Sequence[str]] | None = None) -> dict:
    events = sorted({(e["i"], e["step"]): e for e in events}.values(), key=lambda e: e["i"]) if events else events
    all_ns = [e["n"] for e in events if e["n"] is not None]                                       # the span and the loop come from every step, not from the ones kept below
    folded: list[dict] = []
    for e in events:
        if fold and folded and folded[-1]["step"] == e["step"] and folded[-1]["who"] == e["who"]: continue          # the same step twice in a row is one box on the diagram (not for a burst: every message is a box)
        folded.append(e)
    steps = _pick_pairs(folded) if pairs else _pick_steps(folded, head=head, persistence=persistence)
    if len(events) > MAX_EVENTS:                                                                   # keep the steps of the diagram, then an even spread of the rest
        have = {(e["i"], e["step"]) for e in steps}; rest = [e for e in events if (e["i"], e["step"]) not in have]
        keep = have | {(e["i"], e["step"]) for e in _choose(rest, MAX_EVENTS - len(have))}
        events = [e for e in events if (e["i"], e["step"]) in keep]
    other = other_name or next((v for r, v in roles.items() if v != next(iter(roles.values()))), "the other side")          # other_name: the target of a group pattern ({other} in its step texts)
    first_name = lambda w: _first_name(w, ctx.speakers)
    out_steps = []
    for e in steps:
        who = first_name(e["who"]) if e["who"] else "Someone"
        out_steps.append({"step": e["step"], "role": e["role"], "who": e["who"], "n": e["n"], "excerpt": e["excerpt"], "what_happens": patterns.step_text(key, e["step"], who, first_name(other) if other else "the other side")})
    conf = force_conf or _band(cues)
    lp = None
    if loop and repeats >= 1 and all_ns:                                                           # the part that goes round: from the step where the cycle starts (a loop of asking starts at the second ask, a pair of praise and ask at the first) to the last step
        a, b = (all_ns[loop_from] if len(all_ns) > loop_from else all_ns[0]), all_ns[-1]
        if a >= b: a = all_ns[0]                                                                   # a story of three steps (or steps on one message) has no room to start later: it goes round from the first step
        if a < b: lp = {"repeats": int(repeats), "from_n": a, "to_n": b}                           # "between messages 45 and 45" is no stretch of the chat: then there is no loop to show
    res = {"key": key, "roles": roles, "steps": out_steps, "events": [{k: v for k, v in e.items() if k != "i"} for e in events], "repeats": int(repeats), "loop": lp, "span": (all_ns[0], all_ns[-1]) if all_ns else (0, 0),
           "strength": max(1, min(5, int(strength))), "confidence": conf, "counter": counter[:4], "cues": int(cues), "source": "rules"}
    if members: res["members"] = {r: list(v) for r, v in members.items()}                           # a group role: every person who played it (roles[r] is the first of them)
    return res


def _counter(ctx: Ctx, idxs: Sequence[int]) -> list[dict]:
    seen = set(); out = []
    for i in idxs:
        if i in seen: continue
        seen.add(i); out.append({"n": ctx.m[i]["n"], "who": ctx.who[i], "excerpt": ctx.excerpt(i, "withdraw", "accept", "warmreply", "pull", "answer", "handover")})
    return out


def _group(items: list[dict], gap: int = MERGE_GAP) -> list[list[dict]]:
    """Chains in position order, grouped when the next one starts within `gap` positions of the end of the last."""
    out: list[list[dict]] = []
    for it in sorted(items, key=lambda c: c["start"]):
        if out and it["start"] - out[-1][-1]["end"] <= gap: out[-1].append(it)
        else: out.append([it])
    return out


_HOWABOUT = lex._c(r"\bhow about\b", r"\bwhat about\b", r"\binstead\b", r"\bthen can we\b")
_STOP = frozenset("that this with have what when where which would could should about there their them they then than from your you're just also some more very been were will into only over".split())
_AGAIN = lex._c(r"\bplease\b", r"\bagain\b", r"\bonce more\b", r"\bone more\b", r"\breconsider\b", r"\bsay yes\b", r"\bthen\b", r"\binstead\b", r"\bhow about\b", r"\bwhat about\b", r"\bplease\b", r"\bcome on\b", r"\bi (?:really )?need\b")
_CONTACT = lex._c(r"\b(?:meet|see you|see each other|call|talk|speak|dinner|lunch|coffee|drinks?|date|visit|come over|chat|together|hang out|catch up)\b")


def _words(text: str) -> set[str]:
    return {w for w in __import__("re").findall(r"[a-z']{4,}", lex.normalise(text).lower()) if w not in _STOP}


def same_ask(ctx: "Ctx", first: int, later: int) -> bool:
    """True when the later ask is the same request again: it shares a content word, or says please/again/one more/then, or both are about meeting or talking. A different question is not a re-ask."""
    a, b = str(ctx.m[first]["text"]), str(ctx.m[later]["text"])
    return bool(_words(a) & _words(b) or _AGAIN.search(b) or (_CONTACT.search(a) and _CONTACT.search(b)) or ctx.has(later, "guilt", "bargain", "reframe", "intense"))


# ---- pressure loop ---------------------------------------------------------------------------------------------------------------------------------------------------------------

def _chains(ctx: Ctx, x: str) -> list[dict]:
    chains: list[dict] = []; cur: dict | None = None

    def new_chain(i: int) -> dict:
        return {"events": [ctx.ev(i, "ask", "asking", "ask")], "state": "asked", "last": i, "start": i, "end": i, "repeats": 0, "declines": [], "accepts": [], "warm": [], "tight": 0, "burst": 0, "hot": 0}

    def close() -> None:
        nonlocal cur
        if cur is not None and cur["repeats"] >= 1: chains.append(cur)
        cur = None
    for i in range(ctx.N):
        if ctx.skip[i]: continue
        tg = ctx.T[i]; w = ctx.who[i]
        if cur is not None and i - cur["last"] > W_CHAIN: close()
        if w == x:
            if "ask" in tg and "stepback" not in tg:
                if cur is None: cur = new_chain(i)
                elif cur["state"] == "asked": cur["burst"] += 1; cur["last"] = i; cur["end"] = i; cur["hot"] += ctx.has(i, "guilt", "bargain", "intense", "reframe")
                elif not same_ask(ctx, cur["events"][-2]["i"] if len(cur["events"]) >= 2 else cur["events"][0]["i"], i): close(); cur = new_chain(i)
                else:
                    after = any(e["step"] == "stepback" for e in cur["events"])
                    cur["events"].append(ctx.ev(i, "ask_after" if after else "reask", "asking", "ask")); cur["state"] = "asked"; cur["repeats"] += 1
                    cur["tight"] += (i - cur["last"]) <= 3; cur["hot"] += ctx.has(i, "guilt", "bargain", "intense", "reframe") + (len(lex.normalise(str(ctx.m[i]["text"])).lower().split("please")) > 2)
                    cur["last"] = i; cur["end"] = i
        elif cur is not None:
            if "decline" in tg:
                if cur["state"] == "asked":
                    cur["events"].append(ctx.ev(i, "stepback" if "stepback" in tg else "decline", "answering", "stepback" if "stepback" in tg else "decline")); cur["state"] = "declined"
                    cur["declines"].append(i)
                cur["last"] = i; cur["end"] = i; cur.setdefault("who_declines", []).append(w)
            elif "accept" in tg:
                if cur["state"] == "asked": cur["accepts"].append(i); close()
            elif (ctx.has(i, "pull", "warmreply")) and "ask" not in tg: cur["warm"].append(i)
    close()
    return chains


def detect_pressure_loop(ctx: Ctx) -> list[dict]:
    out = []
    for x in ctx.speakers:
        chains = [c for c in _chains(ctx, x) if c.get("declines")]
        for grp in _group(chains):
            events = []; stepped = False
            for k, c in enumerate(grp):
                for j, e in enumerate(c["events"]):
                    if k > 0 and j == 0 and e["step"] == "ask": e = dict(e, step="ask_after" if stepped else "reask")          # a later chain starts with an ask that comes after the earlier no
                    if e["step"] == "stepback": stepped = True
                    if e["step"] in ("reask",) and stepped: e = dict(e, step="ask_after")
                    events.append(e)
            repeats = sum(c["repeats"] for c in grp)
            if repeats < 1: continue
            ys = Counter(w for c in grp for w in c.get("who_declines", []))
            if not ys: continue
            y = ys.most_common(1)[0][0]
            decl = [i for c in grp for i in c["declines"]]; explicit = sum(1 for i in decl if "deferonly" not in ctx.T[i] or "stepback" in ctx.T[i])
            after = [e for e in events if e["step"] == "ask_after"]; persist = len(after); hot = sum(c["hot"] for c in grp); tight = sum(c["tight"] for c in grp)
            burst = sum(c["burst"] for c in grp); accepts = [i for c in grp for i in c["accepts"]]
            asks = 1 + repeats
            cues = int(repeats >= 2) + int(explicit >= 1) + int(persist >= 1 or hot >= max(1, repeats // 2) or tight >= max(1, (repeats + 1) // 2) or burst >= 2)
            if repeats == 1: cues = min(cues, 1 + int(explicit >= 1) * 0)
            base = 1 if repeats == 1 else 2 if repeats == 2 else 3 if repeats <= 4 else 4
            strength = base + int(persist >= 1) + int(hot >= max(1, repeats // 2) and repeats >= 2) + int(persist >= 3 and base >= 3)
            first, last = grp[0]["start"], grp[-1]["end"]
            warm_idx = [i for i in range(first, last + 1) if ctx.who[i] == y and not ctx.skip[i] and ((("accept" in ctx.T[i] or "warmreply" in ctx.T[i] or "pull" in ctx.T[i]) and "ask" not in ctx.T[i]))]
            counter = _counter(ctx, (accepts + warm_idx)[:4])
            inst = _finish(ctx, "pressure_loop", events, {"asking": x, "answering": y}, repeats, cues, strength, counter, persistence=True)
            if accepts and len(accepts) * 2 >= asks: inst["confidence"] = _down(inst["confidence"])
            if repeats == 1: inst["confidence"] = "possible"
            out.append(inst)
    return out


# ---- after a no: guilt, offers, tests, smaller asks ------------------------------------------------------------------------------------------------------------------------------

def _after_decline(ctx: Ctx, x: str, trig: Callable[[int], bool], dec_win: int | Callable[[int], int] = 6, ask_back: int = 15, re_win: int = 12, explicit: bool = False, reply_first: Callable[[int], bool] | None = None) -> list[dict]:
    cycles = []
    for i in range(ctx.N):
        if ctx.skip[i] or ctx.who[i] != x or not trig(i): continue
        dw = dec_win(i) if callable(dec_win) else dec_win
        isno = lambda k: not ctx.skip[k] and ctx.who[k] != x and ctx.who[k] and "decline" in ctx.T[k] and (not explicit or "deferonly" not in ctx.T[k] or ctx.has(k, "limit", "stepback"))
        j = None
        if reply_first is not None and reply_first(i):
            j = next((k for k in range(i - 1, max(-1, i - 6 - 1), -1) if isno(k)), None)            # a no just before the hurt is the no it follows: ask, no, hurt (not "ask, hurt, the no after it")
            if j is not None and any(not ctx.skip[k] and ctx.who[k] == x and "ask" in ctx.T[k] for k in range(j + 1, i)): j = None          # ... unless a newer ask came after that no: the hurt belongs to the newer ask
            if j is None: j = next((k for k in range(i + 1, min(ctx.N, i + 4)) if isno(k)), None)          # hurt that points back at a no long ago is answered with the no
        if j is None: j = next((k for k in range(i - 1, max(-1, i - dw - 1), -1) if isno(k)), None)
        if j is None: continue
        a = next((k for k in range(j - 1, max(-1, j - ask_back - 1), -1) if not ctx.skip[k] and ctx.who[k] == x and "ask" in ctx.T[k]), None)
        r = i if "ask" in ctx.T[i] else next((k for k in range(i + 1, min(ctx.N, i + re_win + 1)) if not ctx.skip[k] and ctx.who[k] == x and "ask" in ctx.T[k]), None)
        s = next((k for k in range(i + 1, min(ctx.N, i + 5)) if not ctx.skip[k] and ctx.who[k] != x and ctx.who[k] and ctx.has(k, "apology", "accept", "warmreply")), None)
        cycles.append({"a": a, "d": j, "g": i, "r": r, "s": s, "start": a if a is not None else j, "end": max(i, r or i), "y": ctx.who[j]})
    return cycles


def _after_decline_instances(ctx: Ctx, key: str, trig: Callable[[int], bool], trig_tag: str, step_trig: str, step_re: str, soften_step: str | None, cue_fn: Callable[[list[dict], int], int],
                             strength_fn: Callable[[list[dict], int], int], dec_win: int | Callable[[int], int] = 6, ask_back: int = 15, reply_first: Callable[[int], bool] | None = None) -> list[dict]:
    out = []
    for x in ctx.speakers:
        cyc = _after_decline(ctx, x, trig, dec_win, ask_back, reply_first=reply_first)
        for grp in _group(cyc):
            events: list[dict] = []; repeats = len(grp); y = Counter(c["y"] for c in grp).most_common(1)[0][0]
            for c in grp:
                if c["a"] is not None: events.append(ctx.ev(c["a"], "ask", "asking", "ask"))
                dtag = "stepback" if "stepback" in ctx.T[c["d"]] else "decline"
                events.append(ctx.ev(c["d"], "stepback" if (key in ("pressure_loop",) and dtag == "stepback") else ("limit" if key == "boundary_testing" else "decline"), "answering", dtag))
                events.append(ctx.ev(c["g"], step_trig, "asking", trig_tag))
                if soften_step and c["s"] is not None: events.append(ctx.ev(c["s"], soften_step, "answering", "apology" if "apology" in ctx.T[c["s"]] else "accept"))
                if c["r"] is not None and c["r"] != c["g"]: events.append(ctx.ev(c["r"], step_re, "asking", "ask"))
            cues = cue_fn(grp, repeats)
            counter = _counter(ctx, [c["s"] for c in grp if c["s"] is not None and ctx.has(c["s"], "accept", "warmreply")][:3])
            out.append(_finish(ctx, key, events, {"asking": x, "answering": y}, repeats, cues, strength_fn(grp, repeats), counter))
    return out


def detect_guilt_cycle(ctx: Ctx) -> list[dict]:
    def trig(i): return ctx.has(i, "guilt") and "decline" not in ctx.T[i]
    return _after_decline_instances(
        ctx, "guilt_cycle", trig, "guilt", "guilt", "reask", "soften",
        lambda g, n: 1 + int(any(c["a"] is not None for c in g)) + int(any(c["r"] is not None for c in g)) + int(n >= 2) + int(any(c["s"] is not None for c in g)) - 1,
        lambda g, n: min(5, 1 + (n >= 2) + (n >= 3) + int(any(c["r"] is not None for c in g)) + int(sum(1 for c in g if c["r"] is not None) >= 2)),
        dec_win=lambda i: 40 if ctx.has(i, "guiltback") else 6, reply_first=lambda i: ctx.has(i, "guiltback"))                # hurt that points back at an earlier no can come a while after it


def detect_bargaining(ctx: Ctx) -> list[dict]:
    def trig(i): return ctx.has(i, "bargain")
    return _after_decline_instances(
        ctx, "bargaining", trig, "bargain", "offer", "reask", "react",
        lambda g, n: 1 + int(any(c["a"] is not None for c in g)) + int(n >= 2) + int(any(c["r"] is not None for c in g)),
        lambda g, n: min(5, 1 + (n >= 2) + (n >= 3) + int(any(c["r"] is not None for c in g))))


def detect_reframe(ctx: Ctx) -> list[dict]:
    def trig(i): return ctx.has(i, "reframe")
    return _after_decline_instances(
        ctx, "reframe_no", trig, "reframe", "reframe", "reask", None,
        lambda g, n: 1 + int(any(c["a"] is not None for c in g)) + int(n >= 2) + int(any(c["r"] is not None for c in g)),
        lambda g, n: min(5, 1 + (n >= 2) + (n >= 3) + int(any(c["r"] is not None for c in g))))


def detect_boundary_testing(ctx: Ctx) -> list[dict]:
    def small(i): return "ask" in ctx.T[i] and (ctx.has(i, "smallask") or (ctx.has(i, "alt") and _HOWABOUT.search(str(ctx.m[i]["text"])))) and not ctx.has(i, "reframe", "bargain")
    out = []
    for x in ctx.speakers:
        cyc = _after_decline(ctx, x, small, dec_win=8, ask_back=15, explicit=True)
        # going past a named limit: a physical or romantic pull soon after a clear step back, when the other side did not join in
        for i in range(ctx.N):
            if ctx.skip[i] or ctx.who[i] != x or not ctx.has(i, "sexual"): continue
            j = next((k for k in range(i - 1, max(-1, i - 15), -1) if not ctx.skip[k] and ctx.who[k] != x and ctx.who[k] and "stepback" in ctx.T[k]), None)
            if j is None: continue
            if any(not ctx.skip[k] and ctx.who[k] == ctx.who[j] and ctx.has(k, "sexual", "pull", "accept") and "decline" not in ctx.T[k] for k in range(j + 1, i)): continue          # the other side joined in after the step back
            cyc.append({"a": None, "d": j, "g": i, "r": None, "s": None, "start": j, "end": i, "y": ctx.who[j], "cross": True})
        for grp in _group(cyc):
            events = []; ys = Counter(c["y"] for c in grp); y = ys.most_common(1)[0][0]; crossed = any(c.get("cross") for c in grp); asked_small = [c for c in grp if not c.get("cross")]
            for c in grp:
                if c["a"] is not None: events.append(ctx.ev(c["a"], "ask", "asking", "ask"))
                events.append(ctx.ev(c["d"], "limit" if not c.get("cross") else "limit", "answering", "stepback" if "stepback" in ctx.T[c["d"]] else "decline"))
                events.append(ctx.ev(c["g"], "cross" if c.get("cross") else "small", "asking", "sexual" if c.get("cross") else ("minimise" if "minimise" in ctx.T[c["g"]] else "alt")))
            n = len(grp)
            cues = int(bool(asked_small)) + int(len(asked_small) >= 2) + int(crossed) + int(any("stepback" in ctx.T[c["d"]] for c in grp))
            strength = min(5, 1 + (len(asked_small) >= 2) + (len(asked_small) >= 3) + int(crossed) * 2)
            if crossed and not asked_small: strength = max(strength, 3)
            out.append(_finish(ctx, "boundary_testing", events, {"asking": x, "answering": y}, n, cues if n >= 2 or crossed else min(cues, 1), strength, []))
    return out


# ---- alternation: push-pull, mixed signals --------------------------------------------------------------------------------------------------------------------------------------

def _alternating(events: list[tuple[int, str, int]], gap: int = 40) -> list[list[tuple[int, str, int]]]:
    """events: (position, class, message position). Returns chains in which the class changes every time (same neighbours are folded), split where the gap is large."""
    chains: list[list[tuple[int, str, int]]] = []; cur: list[tuple[int, str, int]] = []; last = 0
    for e in sorted(events):
        if cur and e[0] - last > gap: chains.append(cur); cur = []
        last = e[0]                                                                          # a run of the same class goes on until its last message, so the gap is counted from there
        if cur and cur[-1][1] == e[1]: continue
        cur.append(e)
    if cur: chains.append(cur)
    return chains


def _plan_in_play(ctx: Ctx, i: int, x: str) -> bool:
    lo = max(0, i - 25)
    return any(not ctx.skip[k] and ctx.who[k] != x and ctx.who[k] and "accept" in ctx.T[k] and "decline" not in ctx.T[k] for k in range(lo, i)) and \
        any(not ctx.skip[k] and ctx.who[k] == x and "plan" in ctx.T[k] and ("ask" in ctx.T[k] or "promise" in ctx.T[k]) for k in range(lo, i))


def _self_distance(ctx: Ctx, i: int, x: str) -> bool:
    tg = ctx.T[i]
    if "distance" not in tg: return False
    if "decline" in tg and "cancel" not in tg: return False
    if "ask" in tg and "cancel" not in tg: return False                            # reaching out is not stepping away
    if "cancel" in tg and _plan_in_play(ctx, i, x): return True
    prev = [k for k in range(i - 1, max(-1, i - 6), -1) if not ctx.skip[k] and ctx.who[k] != x and ctx.who[k]]
    if prev and "ask" in ctx.T[prev[0]] and "accept" not in ctx.T[prev[0]]: return False            # a reply to a request is a reply, not a step away
    return True


def _dodges_clarity(ctx: Ctx, i: int, x: str) -> bool:
    """A reply that moves away from a request for a clear answer, made by the other side up to three messages before."""
    if not ctx.has(i, "deflect") or ctx.has(i, "answer"): return False
    prev = [k for k in range(i - 1, max(-1, i - 4), -1) if not ctx.skip[k] and ctx.who[k] != x and ctx.who[k]]
    return bool(prev) and ctx.has(prev[0], "clarity")


def detect_push_pull(ctx: Ctx) -> list[dict]:
    out = []
    for x in ctx.speakers:
        ev = []
        for i in range(ctx.N):
            if ctx.skip[i] or ctx.who[i] != x: continue
            tg = ctx.T[i]; pulls = ctx.has(i, "pull", "compliment", "intense"); dist = _self_distance(ctx, i, x) or _dodges_clarity(ctx, i, x)
            if pulls and dist: ev += [(i, "A", i), (i, "B", i)]
            elif pulls: ev.append((i, "A", i))
            elif dist: ev.append((i, "B", i))
        for ch in _alternating(ev, 60):
            if len(ch) < 3 or len({e[2] for e in ch}) < 3: continue
            events = []; lo, hi = ch[0][0], ch[-1][0]
            for pos, cls, mi in ch:
                events.append(ctx.ev(mi, "pull" if cls == "A" else "distance", "mover", ("pull" if "pull" in ctx.T[mi] else "compliment" if "compliment" in ctx.T[mi] else "intense") if cls == "A" else ("cancel" if "cancel" in ctx.T[mi] else "distance" if "distance" in ctx.T[mi] else "deflect")))
            others = [i for i in range(lo, hi + 1) if not ctx.skip[i] and ctx.who[i] != x and ctx.who[i] and ctx.has(i, "ask", "concern", "check", "clarity", "chase") and not ctx.has(i, "accept")]
            y = Counter(ctx.who[i] for i in range(lo, hi + 1) if not ctx.skip[i] and ctx.who[i] != x and ctx.who[i]).most_common(1)
            if not y: continue
            if others: events.append(ctx.ev(others[0], "chase", "other", "ask" if "ask" in ctx.T[others[0]] else "clarity"))
            dropped = any(e["step"] == "distance" and "cancel" in ctx.T[e["i"]] for e in events)
            nlen = len(ch); cues = (2 if nlen >= 4 else 1) + int(nlen >= 6) + int(bool(others))
            strength = min(4, (1 if nlen <= 3 else 2 if nlen == 4 else 3 if nlen <= 6 else 4) + int(dropped) + int(any(ctx.has(i, "clarity") for i in others)))          # a sign of back and forth, never the strongest sign
            cyc = max(1, (nlen - 1) // 2)
            warm_back = [i for i in range(lo, hi + 1) if ctx.who[i] != x and not ctx.skip[i] and ctx.has(i, "pull", "warmreply")]
            out.append(_finish(ctx, "push_pull", events, {"mover": x, "other": y[0][0]}, cyc, cues, strength, _counter(ctx, warm_back[:2]) if warm_back else [], pairs=True))
    return out


def _replies_to_ask(ctx: Ctx, i: int, x: str) -> bool:
    """The message answers a request from the other side (one of their last two messages asks)."""
    prev = [k for k in range(i - 1, max(-1, i - 6), -1) if not ctx.skip[k] and ctx.who[k] != x and ctx.who[k]][:2]
    return any(ctx.has(k, "ask") for k in prev)


def detect_hot_cold(ctx: Ctx) -> list[dict]:
    out = []
    for x in ctx.speakers:
        ev = []
        for i in range(ctx.N):
            if ctx.skip[i] or ctx.who[i] != x: continue
            warm = ctx.has(i, "pull", "warmreply", "compliment"); cool = ctx.has(i, "stepback", "limit", "distance", "cold")                 # a limit about the two of them, a step away or a cold reply; a plain "I can't Friday" is not a cool signal
            if warm and cool:
                w0 = min(ctx.T[i][t][0] for t in ("pull", "warmreply", "compliment") if t in ctx.T[i]); c0 = min(ctx.T[i][t][0] for t in ("decline", "stepback", "distance", "cold", "limit") if t in ctx.T[i])
                ev += [(i, "A", i), (i, "B", i)] if w0 <= c0 else [(i, "B", i), (i, "A", i)]
            elif warm: ev.append((i, "A", i))
            elif cool: ev.append((i, "B", i))
        for ch in _alternating(ev, 25):
            if len(ch) < 4 or len({e[2] for e in ch}) < 3: continue
            events = []
            for pos, cls, mi in ch:
                events.append(ctx.ev(mi, "warm" if cls == "A" else "cool", "sender", next((t for t in (("pull", "warmreply", "compliment") if cls == "A" else ("stepback", "decline", "distance", "cold")) if t in ctx.T[mi]), None)))
            y = Counter(ctx.who[i] for i in range(ch[0][0], ch[-1][0] + 1) if not ctx.skip[i] and ctx.who[i] != x and ctx.who[i]).most_common(1)
            if not y: continue
            nlen = len(ch); distinct = len({e[2] for e in ch})
            cues = 2 + int(nlen >= 6 and distinct >= 4)
            out.append(_finish(ctx, "hot_cold", events, {"sender": x, "other": y[0][0]}, max(1, (nlen - 1) // 2), cues, 1 if nlen <= 4 else 2 if nlen <= 6 else 3, [], pairs=True, loop_from=0))
    return out


def detect_intermittent(ctx: Ctx) -> list[dict]:
    runs = ctx.runs(); out = []
    for x in ctx.speakers:
        resp = []
        for k, (w, lo, hi, pos) in enumerate(runs):
            if w != x or not any(ctx.has(i, "ask", "chase", "clarity", "check") for i in pos): continue
            if k + 1 >= len(runs) or runs[k + 1][0] == x or runs[k + 1][1] - hi > 12: continue
            yw, ylo, yhi, ypos = runs[k + 1]
            if any(ctx.has(i, "stepback", "decline") and "deferonly" not in ctx.T[i] for i in ypos): continue            # a clear no is a limit, not a game of hope
            warm = any(ctx.has(i, "pull", "warmreply", "accept") for i in ypos)
            cool = any(ctx.has(i, "distance", "cold") for i in ypos)
            if warm and not cool: resp.append((ylo, "A", ypos[0], pos[0], yw))
            elif cool and not warm: resp.append((ylo, "B", ypos[0], pos[0], yw))
        for ch in _alternating([(a, b, c) for a, b, c, _d, _w in resp], gap=45):
            if len(ch) < 4: continue
            info = {c: (d, w) for a, b, c, d, w in resp}
            events = []
            for pos, cls, mi in ch:
                d, _w = info[mi]
                events.append(ctx.ev(d, "chase", "waiting", "ask")); events.append(ctx.ev(mi, "warm" if cls == "A" else "cool", "replier", "warmreply" if cls == "A" and "warmreply" in ctx.T[mi] else ("pull" if cls == "A" and "pull" in ctx.T[mi] else ("distance" if "distance" in ctx.T[mi] else None))))
            delays = []
            for pos, cls, mi in ch:
                d, _w = info[mi]; h = ctx.hours_between(d, mi)
                if h is not None and h >= 0: delays.append(h)
            uneven = len(delays) >= 4 and min(delays) >= 0.0 and max(delays) >= 8 * max(min(delays), 1 / 60)
            ys = Counter(w for _a, _b, _c, _d, w in resp)
            cues = int(len(ch) >= 6) + int(len(ch) >= 8) + int(uneven)
            out.append(_finish(ctx, "intermittent_reward", events, {"waiting": x, "replier": ys.most_common(1)[0][0]}, max(1, (len(ch) - 1) // 2), cues, 1 + (len(ch) >= 5) + (len(ch) >= 7) + int(uneven), [], pairs=True))
    return out


# ---- pursue and withdraw ---------------------------------------------------------------------------------------------------------------------------------------------------------

def detect_pursue_withdraw(ctx: Ctx) -> list[dict]:
    runs = ctx.runs(); out = []
    for x in ctx.speakers:
        cycles: list[dict] = []; chain: list[dict] = []

        def flush():
            nonlocal chain
            if len(chain) >= 2: cycles.append({"chain": chain})
            chain = []
        for k, (w, lo, hi, pos) in enumerate(runs):
            if w != x or not any(ctx.has(i, "ask", "pull", "chase", "clarity", "check", "compliment") for i in pos): continue
            nxt = runs[k + 1] if k + 1 < len(runs) and runs[k + 1][0] != x else None
            if chain and lo - chain[-1]["hi"] > W_CHAIN: flush()
            if nxt is None or nxt[1] - hi > 12: continue
            ypos = nxt[3]
            engaged = any(ctx.has(i, "ask", "pull", "accept", "warmreply", "compliment") for i in ypos)
            holds = any(ctx.has(i, "decline", "distance", "cold") for i in ypos); short = sum(len(str(ctx.m[i]["text"]).split()) for i in ypos) <= 8
            if (not engaged or ((ctx.has(ypos[0], "decline", "distance") and not ctx.has(ypos[0], "ask"))) and not any(ctx.has(i, "pull") for i in ypos)) and (holds or short) and not any(ctx.has(i, "accept") and "decline" not in ctx.T[i] for i in ypos):
                chain.append({"reach": pos, "hold": ypos, "hi": nxt[2], "lo": lo, "holds": holds, "y": nxt[0]})
            else: flush()
        flush()
        for c in cycles:
            ch = c["chain"]; n = len(ch)
            events = []
            for cy in ch[:3]:
                r0 = next((i for i in cy["reach"] if ctx.has(i, "ask", "pull", "chase", "clarity", "check", "compliment")), cy["reach"][0])
                events.append(ctx.ev(r0, "reach" if not events else "reach_again", "pursuer", next((t for t in ("ask", "pull", "chase", "clarity", "check", "compliment") if t in ctx.T[r0]), None)))
                h0 = next((i for i in cy["hold"] if ctx.has(i, "decline", "distance", "cold")), cy["hold"][0])
                events.append(ctx.ev(h0, "holdback", "withdrawer", next((t for t in ("stepback", "decline", "distance", "cold") if t in ctx.T[h0]), None)))
            if n > 3: events.append(ctx.ev(next((i for i in ch[-1]["reach"] if ctx.has(i, "ask", "pull", "chase", "clarity", "check", "compliment")), ch[-1]["reach"][0]), "reach_again", "pursuer", None))
            holds = sum(1 for cy in ch if cy["holds"]); y = Counter(cy["y"] for cy in ch).most_common(1)[0][0]
            cues = int(n >= 2) + int(n >= 3) + int(holds * 2 >= n and n >= 4)
            if holds * 2 < n: cues = min(cues, 1)
            if n < 3: cues = min(cues, 1)
            out.append(_finish(ctx, "pursue_withdraw", events, {"pursuer": x, "withdrawer": y}, n, cues, 1 + (n >= 3) + (n >= 5) + (n >= 8), _counter(ctx, [i for cy in ch for i in cy["hold"] if ctx.has(i, "pull", "warmreply")][:2]), pairs=True))
    return out


# ---- intensity surge -------------------------------------------------------------------------------------------------------------------------------------------------------------

def detect_love_bombing(ctx: Ctx) -> list[dict]:
    out = []
    for x in ctx.speakers:
        pos = [i for i in range(ctx.N) if not ctx.skip[i] and ctx.who[i] == x and ctx.has(i, "strong_pull", "compliment", "intense") and "decline" not in ctx.T[i]]          # words only: pet names and emoji alone are not a surge
        groups: list[list[int]] = []
        for i in pos:
            if groups and i - groups[-1][-1] <= 12: groups[-1].append(i)
            else: groups.append([i])
        for g in groups:
            intense = [i for i in g if ctx.has(i, "intense")]
            if not (len(g) >= 3 or (len(g) >= 2 and len(intense) >= 2)) or not intense: continue
            lo, hi = g[0], g[-1]; y = Counter(ctx.who[i] for i in range(max(0, lo - 3), min(ctx.N, hi + 4)) if not ctx.skip[i] and ctx.who[i] != x and ctx.who[i]).most_common(1)
            if not y: continue
            yname = y[0][0]
            back = [i for i in range(max(0, lo - 3), min(ctx.N, hi + 6)) if not ctx.skip[i] and ctx.who[i] == yname and ctx.has(i, "pull", "compliment", "warmreply") and "decline" not in ctx.T[i]]
            ask_next = any(ctx.has(i, "ask") for i in range(lo, min(ctx.N, hi + 4)) if ctx.who[i] == x and not ctx.skip[i])
            sexual = any(ctx.has(i, "sexual") for i in g)
            mutual = len(back) >= max(2, int(0.7 * len(g)))
            cues = int(len(g) >= 3) + int(len(intense) >= 2 or (len(intense) >= 1 and len(g) >= 4)) + int(ask_next or sexual) + int(len(g) >= 6)
            cues = min(3, cues)
            if mutual: cues = max(1, cues - 1)
            strength = (1 if len(g) <= 3 else 2 if len(g) <= 5 else 3 if len(g) <= 8 else 4) + int(len(intense) >= 3) + int(sexual and ask_next) - int(mutual)
            ev = []
            for i in g[:5]:
                ev.append(ctx.ev(i, "intense" if i in intense else "pull", "sender", "intense" if i in intense else ("strong_pull" if "strong_pull" in ctx.T[i] else "compliment")))
            rep = next((i for i in range(lo, min(ctx.N, hi + 8)) if ctx.who[i] == yname and not ctx.skip[i]), None)
            if rep is not None and rep > lo: ev.insert(min(2, len(ev)), ctx.ev(rep, "reply", "receiver", "warmreply" if "warmreply" in ctx.T[rep] else None))
            ev = sorted(ev, key=lambda e: e["i"])
            inst = _finish(ctx, "love_bombing", ev, {"sender": x, "receiver": yname}, len(g), cues, strength, _counter(ctx, back[:3]), loop=False, fold=False, force_conf="possible" if mutual else None)          # warmth that is given back as warmly is not a surge from one side
            out.append(inst)
    return out


def detect_charm_then_ask(ctx: Ctx) -> list[dict]:
    out = []
    for x in ctx.speakers:
        pairs = []
        for i in range(ctx.N):
            if ctx.skip[i] or ctx.who[i] != x or not ctx.has(i, "compliment", "pull"): continue
            j = next((k for k in range(i, min(ctx.N, i + 11)) if not ctx.skip[k] and ctx.who[k] == x and "ask" in ctx.T[k] and "accept" not in ctx.T[k] and "business" in ctx.T[k]), None)          # only a practical request (money, work, a favour) counts here
            if j is None: continue
            pairs.append({"p": i, "a": j, "biz": True, "start": i, "end": j})
        used: list[dict] = []
        for p in pairs:
            if not used or p["p"] > used[-1]["a"]: used.append(p)
        for grp in _group(used, 60):
            nb = sum(1 for p in grp if p["biz"]); n = len(grp)
            if nb == 0: continue                                                       # praise before an ask for something practical (money, work, a favour); romance is read by the other patterns
            events = []
            for p in grp[:3]:
                events.append(ctx.ev(p["p"], "praise", "speaker", "compliment" if "compliment" in ctx.T[p["p"]] else "pull"))
                if p["a"] != p["p"]: events.append(ctx.ev(p["a"], "ask", "speaker", "ask"))
                else: events[-1] = dict(events[-1], step="praise")
                rep = next((k for k in range(p["a"] + 1, min(ctx.N, p["a"] + 4)) if not ctx.skip[k] and ctx.who[k] != x and ctx.who[k]), None)
                if rep is not None and len(events) < 6: events.append(ctx.ev(rep, "react", "other", "accept" if "accept" in ctx.T[rep] else None))
            y = Counter(e["who"] for e in events if e["role"] == "other").most_common(1)
            yname = y[0][0] if y else (ctx.others(x) or ["the other side"])[0]
            cues = int(nb >= 1) + int(nb >= 2) + int(nb >= 3 or (nb >= 1 and n >= 4))
            accepted = [e for e in events if e["step"] == "react" and "accept" in ctx.T[e["i"]]]
            out.append(_finish(ctx, "charm_then_ask", events, {"speaker": x, "other": yname}, n, cues, 1 + (n >= 2) + (n >= 3) + int(nb >= 2), _counter(ctx, [e["i"] for e in accepted][:2]), loop_from=0))
    return out


# ---- promises and plans ---------------------------------------------------------------------------------------------------------------------------------------------------------

def detect_future_faking(ctx: Ctx) -> list[dict]:
    out = []
    for x in ctx.speakers:
        prom = [i for i in range(ctx.N) if not ctx.skip[i] and ctx.who[i] == x and ctx.has(i, "promise") and "decline" not in ctx.T[i]]
        hand = [i for i in range(ctx.N) if not ctx.skip[i] and ctx.who[i] == x and ctx.has(i, "handover")]
        drops: list[tuple[int, int, int]] = []                                       # (plan ask position, accept position, cancel position)
        extra_cancel: dict[int, int] = {}
        for i in range(ctx.N):
            if ctx.skip[i] or ctx.who[i] != x or not ctx.has(i, "cancel"): continue
            acc = next((k for k in range(i - 1, max(-1, i - 25), -1) if not ctx.skip[k] and ctx.who[k] != x and ctx.who[k] and "accept" in ctx.T[k] and "decline" not in ctx.T[k]), None)
            if acc is None: continue
            pl = next((k for k in range(acc - 1, max(-1, acc - 12), -1) if not ctx.skip[k] and ctx.who[k] == x and "plan" in ctx.T[k] and ("ask" in ctx.T[k] or "promise" in ctx.T[k])), None)
            if pl is None: continue
            if not drops or drops[-1][1] != acc: drops.append((pl, acc, i)); extra_cancel[acc] = 0
            else: extra_cancel[acc] = extra_cancel.get(acc, 0) + 1
        items = sorted([(p, "p") for p in prom] + [(d[2], "d") for d in drops])
        clusters: list[list[tuple[int, str]]] = []
        for it in items:
            if clusters and it[0] - clusters[-1][-1][0] <= 80: clusters[-1].append(it)
            else: clusters.append([it])
        for cl in clusters:
            lo, hi = cl[0][0], cl[-1][0]
            cp = [i for i, k in cl if k == "p"]; cd = [d for d in drops if lo <= d[2] <= hi]
            unkept = [p for p in cp if not any(p < h <= p + 60 for h in hand)]
            chases = [i for i in range(lo, min(ctx.N, hi + 25)) if not ctx.skip[i] and ctx.who[i] != x and ctx.who[i] and ctx.has(i, "chase") and any(p < i for p in cp)]
            if not (cd or (len(unkept) >= 2 and chases) or len(unkept) >= 3): continue
            events = []
            for pl, acc, ca in cd[:2]:
                events += [ctx.ev(pl, "promise", "promiser", "plan"), ctx.ev(acc, "accept", "waiting", "accept"), ctx.ev(ca, "drop", "promiser", "cancel")]
            for p in (unkept if len(unkept) <= 3 else unkept[:2] + unkept[-1:]):                       # the first two and the latest, so the picture and its span reach the end of the story
                if not any(e["i"] == p for e in events): events.append(ctx.ev(p, "promise" if not any(e["step"] == "promise" for e in events) else "promise_again", "promiser", "promise"))
            for c in (chases if len(chases) <= 2 else chases[:1] + chases[-1:]): events.append(ctx.ev(c, "chase", "waiting", "chase"))
            events.sort(key=lambda e: e["i"])
            first_promise = next((e for e in events if e["step"] in ("promise", "promise_again")), None)
            if first_promise is not None: first_promise["step"] = "promise"                       # the earliest promise is the first one, never "promises again"
            y = Counter(ctx.who[k] for k in (chases + [d[1] for d in cd])).most_common(1)
            yname = y[0][0] if y else (ctx.others(x) or ["the other side"])[0]
            repeats = len(unkept) + len(cd)
            more_cancels = sum(extra_cancel.get(d[1], 0) for d in cd)
            cues = int(len(unkept) >= 2) + int(bool(chases)) + int(bool(cd)) + int(len(unkept) >= 3 or len(cd) >= 2 or more_cancels >= 1)
            done = [h for h in hand if lo - 5 <= h <= hi + 60]
            inst = _finish(ctx, "future_faking", events, {"promiser": x, "waiting": yname}, repeats, min(cues, 3), 1 + (repeats >= 2) + (repeats >= 3) + int(bool(chases) and bool(cd)) + int(repeats >= 5), _counter(ctx, done[:3]))
            if done and len(done) >= len(cp): inst["confidence"] = _down(inst["confidence"])
            out.append(inst)
    return out


def detect_moving_goalposts(ctx: Ctx) -> list[dict]:
    out = []
    for x in ctx.speakers:
        hits = []
        for i in range(ctx.N):
            if ctx.skip[i] or ctx.who[i] != x or "mover" not in ctx.T[i]: continue
            c = next((k for k in range(i - 1, max(-1, i - 7), -1) if not ctx.skip[k] and ctx.who[k] != x and ctx.who[k] and ctx.has(k, "comply", "handover")), None)
            if c is None: continue
            a = next((k for k in range(c - 1, max(-1, c - 10), -1) if not ctx.skip[k] and ctx.who[k] == x and "ask" in ctx.T[k]), None)
            if a is None: continue
            hits.append({"a": a, "c": c, "m": i, "start": a, "end": i, "y": ctx.who[c]})
        for grp in _group(hits, 40):
            events = []
            for h in grp[:2]: events += [ctx.ev(h["a"], "ask", "asking", "ask"), ctx.ev(h["c"], "comply", "answering", "comply"), ctx.ev(h["m"], "raise", "asking", "mover")]
            n = len(grp); y = Counter(h["y"] for h in grp).most_common(1)[0][0]
            out.append(_finish(ctx, "moving_goalposts", events, {"asking": x, "answering": y}, n, min(3, n + int(any("not enough" in str(ctx.m[h["m"]]["text"]).lower() for h in grp))), 1 + (n >= 2) + (n >= 3), []))
    return out


# ---- secrecy, hints, isolation -----------------------------------------------------------------------------------------------------------------------------------------------

def _single_tag_pattern(ctx: Ctx, key: str, tags: tuple[str, ...], first_step: str, again_step: str, react_step: str, speaker_role: str, other_role: str, extra_cue: Callable[[list[int]], int] | None = None,
                        gap: int = 100) -> list[dict]:
    out = []
    for x in ctx.speakers:
        pos = [i for i in range(ctx.N) if not ctx.skip[i] and ctx.who[i] == x and ctx.has(i, *tags)]
        groups: list[list[int]] = []
        for i in pos:
            if groups and i - groups[-1][-1] <= gap: groups[-1].append(i)
            else: groups.append([i])
        for g in groups:
            events = []
            for k, i in enumerate(g[:3]):
                events.append(ctx.ev(i, first_step if k == 0 else again_step, speaker_role, next((t for t in tags if t in ctx.T[i]), None)))
                rep = next((p for p in range(i + 1, min(ctx.N, i + 5)) if not ctx.skip[p] and ctx.who[p] != x and ctx.who[p]), None)
                if rep is not None and k == 0: events.append(ctx.ev(rep, react_step, other_role, None))
            ys = Counter(ctx.who[e["i"]] for e in events if e["role"] == other_role).most_common(1)
            yname = ys[0][0] if ys else (ctx.others(x) or ["the other side"])[0]
            n = len(g); extra = extra_cue(g) if extra_cue else 0
            cues = min(3, n + extra)
            out.append(_finish(ctx, key, events, {speaker_role: x, other_role: yname}, n, cues, 1 + (n >= 2) + (n >= 3) + int(extra > 0), [], loop=n >= 2))
    return out


def detect_side_channel(ctx: Ctx) -> list[dict]:
    return _single_tag_pattern(ctx, "side_channel", ("secrecy", "side"), "keep", "keep", "react", "speaker", "listener",
                               lambda g: int(any(ctx.has(i, "insinuate") for i in g)))


def detect_insinuation(ctx: Ctx) -> list[dict]:
    def extra(g): return int(any(ctx.has(i, "secrecy") for i in g))
    return _single_tag_pattern(ctx, "insinuation", ("insinuate",), "hint", "hint_again", "react", "speaker", "listener", extra)


def detect_isolation(ctx: Ctx) -> list[dict]:
    return _single_tag_pattern(ctx, "isolation_nudging", ("isolate",), "nudge", "nudge_again", "react", "speaker", "listener", lambda g: int(any(ctx.has(i, "insinuate") for i in g)))


# ---- clarity, blame, silence ------------------------------------------------------------------------------------------------------------------------------------------------------

def detect_deflect(ctx: Ctx) -> list[dict]:
    runs = ctx.runs(); out = []
    for x in ctx.speakers:
        hits = []; answered = []
        for k, (w, lo, hi, pos) in enumerate(runs):
            if w != x or not any(ctx.has(i, "clarity") for i in pos): continue
            if k + 1 >= len(runs) or runs[k + 1][0] == x or runs[k + 1][1] - hi > 10: continue
            yw, ylo, yhi, ypos = runs[k + 1]; first = ypos[:3]
            req = next(i for i in pos if ctx.has(i, "clarity"))
            if any(ctx.has(i, "answer") for i in first): answered.append(first[0]); continue
            if any(ctx.has(i, "deflect", "postpone", "pull", "ask", "compliment", "bargain", "distance", "guilt", "cold") for i in first):
                d0 = next((i for i in first if ctx.has(i, "deflect", "postpone", "pull", "ask", "compliment", "bargain", "distance", "guilt", "cold")), first[0])
                hits.append({"req": req, "def": d0, "y": yw, "start": req, "end": d0})
        for grp in _group(hits, 60):
            n = len(grp); events = []; y = Counter(h["y"] for h in grp).most_common(1)[0][0]
            first_dodge = next((k for k, h in enumerate(grp) if ctx.has(h["def"], "deflect")), None)                            # show the first ask, the first plain dodge ("What page?") and the last
            shown = set(range(len(grp))) if len(grp) <= 3 else {0, len(grp) - 1} | ({first_dodge} if first_dodge is not None else set())
            if len(shown) < 3 and len(grp) > 3: shown |= set(_even([k for k in range(len(grp)) if k not in shown], 3 - len(shown)))
            shown = sorted(shown)
            for k in shown:
                h = grp[k]
                events.append(ctx.ev(h["req"], "request" if k == 0 else "request_again", "asking", "clarity"))
                events.append(ctx.ev(h["def"], "deflect", "answering", next((t for t in ("deflect", "postpone", "pull", "ask", "compliment", "bargain", "distance", "guilt", "cold") if t in ctx.T[h["def"]]), None)))
            cues = n + int(any(ctx.has(h["def"], "deflect") for h in grp)) - int(n == 1) * 0
            out.append(_finish(ctx, "deflect_clarity", events, {"asking": x, "answering": y}, n, min(3, cues if n >= 2 else 1 + int(ctx.has(grp[0]["def"], "deflect"))), 1 + (n >= 2) + (n >= 3), _counter(ctx, answered[:2])))
    return out


def detect_blame_shifting(ctx: Ctx) -> list[dict]:
    runs = ctx.runs(); out = []
    for x in ctx.speakers:
        hits = []
        for k, (w, lo, hi, pos) in enumerate(runs):
            if w != x or not any(ctx.has(i, "concern") for i in pos): continue
            if k + 1 >= len(runs) or runs[k + 1][0] == x or runs[k + 1][1] - hi > 6: continue
            yw, ylo, yhi, ypos = runs[k + 1]
            if any(ctx.has(i, "apology") for i in ypos[:2]): continue
            b = next((i for i in ypos[:3] if ctx.has(i, "blame")), None)
            if b is None: continue
            hits.append({"c": next(i for i in pos if ctx.has(i, "concern")), "b": b, "y": yw, "start": pos[0], "end": b})
        for grp in _group(hits, 60):
            n = len(grp); events = []; y = Counter(h["y"] for h in grp).most_common(1)[0][0]
            for k, h in enumerate(grp[:3]):
                events.append(ctx.ev(h["c"], "concern" if k == 0 else "concern_again", "raising", "concern")); events.append(ctx.ev(h["b"], "blame", "answering", "blame"))
            out.append(_finish(ctx, "blame_shifting", events, {"raising": x, "answering": y}, n, min(3, n + int(n >= 2 and any(ctx.has(i, "apology", "check") for i in range(grp[0]["b"], min(ctx.N, grp[-1]["b"] + 5)) if ctx.who[i] == x and not ctx.skip[i]))), 1 + (n >= 2) + (n >= 3), []))
    return out


def detect_silence_pressure(ctx: Ctx) -> list[dict]:
    out = []
    for x in ctx.speakers:
        hits = []
        for i in range(ctx.N):
            if ctx.skip[i] or ctx.who[i] != x or not ctx.has(i, "ask", "concern", "clarity", "decline", "check"): continue
            nxt = next((k for k in range(i + 1, min(ctx.N, i + 3)) if not ctx.skip[k]), None)
            if nxt is None: continue
            y = ctx.who[nxt]
            if y != x and "cold" in ctx.T[nxt]:
                yl = next((k for k in range(nxt + 1, min(ctx.N, nxt + 5)) if not ctx.skip[k] and ctx.who[k] == x and ctx.has(k, "check", "apology", "ask")), None)
                if yl is not None: hits.append({"r": i, "c": nxt, "y": y, "yield": yl, "gap": None, "start": i, "end": yl})
            elif y == x:
                h = ctx.hours_between(i, nxt)
                if h is not None and h >= SILENCE_HOURS and ctx.has(nxt, "check", "apology", "ask") and ctx.has(i, "ask", "concern", "clarity"):
                    other = ctx.others(x); hits.append({"r": i, "c": None, "y": other[0] if other else "the other side", "yield": nxt, "gap": h, "start": i, "end": nxt})
        for grp in _group(hits, 60):
            n = len(grp); events = []; y = Counter(h["y"] for h in grp).most_common(1)[0][0]
            if n == 1 and grp[0]["c"] is None: continue                                       # one long gap with a check-in is ordinary life, not a pattern
            for k, h in enumerate(grp[:2]):
                events.append(ctx.ev(h["r"], "raise", "raising", "ask"))
                if h["c"] is not None: events.append(ctx.ev(h["c"], "cold", "silent", "cold"))
                else:
                    e = ctx.ev(h["r"], "cold", "silent", None); e.update(who=y, n=None, excerpt=f"No reply for about {int(round(h['gap']))} hours", i=h["r"] + 0.5); events.append(e)
                events.append(ctx.ev(h["yield"], "yield", "raising", "check" if "check" in ctx.T[h["yield"]] else "apology"))
            explained = [k for k in range(grp[-1]["end"], min(ctx.N, grp[-1]["end"] + 6)) if ctx.who[k] != x and not ctx.skip[k] and lex._c(r"\bsorry\b[^.?!]{0,30}\b(?:busy|asleep|sleeping|phone|battery|driving|travel|work|meeting)\b", r"\b(?:was|am) (?:busy|asleep|at work|driving)\b").search(str(ctx.m[k]["text"]))]
            out.append(_finish(ctx, "silence_pressure", events, {"raising": x, "silent": y}, n, min(3, n + 1) if n >= 2 else 1, 1 + (n >= 2) + (n >= 3), _counter(ctx, explained[:2])))
            if explained: out[-1]["confidence"] = _down(out[-1]["confidence"])
    return out


# ---- a remark, a quick sorry, the same kind of remark again ----------------------------------------------------------------------------------------------------------------------

def detect_apology_repeat(ctx: Ctx) -> list[dict]:
    """A physical or very personal remark, a quick sorry or "just dreaming" soon after, and then the same kind of remark again. A sorry that is not followed by more is not a pattern."""
    out = []
    for x in ctx.speakers:
        bold = lambda k: ctx.who[k] == x and not ctx.skip[k] and ctx.has(k, "sexual")
        sorry = lambda k: ctx.who[k] == x and not ctx.skip[k] and ctx.has(k, "apology", "slip") and "decline" not in ctx.T[k] and not ctx.has(k, "cancel")
        cycles: list[dict] = []
        for i in range(ctx.N):
            if not bold(i): continue
            j = next((k for k in range(i if sorry(i) and ctx.has(i, "slip") else i + 1, min(ctx.N, i + 5)) if sorry(k) and (k > i or ctx.has(k, "slip"))), None)
            if j is None: continue
            k2 = next((k for k in range(j + 1, min(ctx.N, j + 9)) if bold(k)), None)
            if k2 is None: continue
            rep_ = next((k for k in range(j + 1, k2) if not ctx.skip[k] and ctx.who[k] != x and ctx.who[k]), None)
            cycles.append({"i": i, "j": j, "k": k2, "r": rep_})
        chains: list[list[dict]] = []
        for c in cycles:
            if chains and c["i"] <= chains[-1][-1]["k"] + 3 and c["j"] > chains[-1][-1]["j"]: chains[-1].append(c)
            elif chains and c["j"] == chains[-1][-1]["j"]: continue
            else: chains.append([c])
        for ch in chains:
            events = []
            for n_, c in enumerate(ch):
                if n_ == 0 or c["i"] != ch[n_ - 1]["k"]: events.append(ctx.ev(c["i"], "go_further", "speaker", "sexual"))
                events.append(ctx.ev(c["j"], "sorry", "speaker", "slip" if "slip" in ctx.T[c["j"]] else "apology"))
                if c["r"] is not None: events.append(ctx.ev(c["r"], "reply", "other", None))
                events.append(ctx.ev(c["k"], "again", "speaker", "sexual"))
            lo, hi = ch[0]["i"], ch[-1]["k"]
            ys = Counter(ctx.who[e["i"]] for e in events if e["role"] == "other").most_common(1)
            y = ys[0][0] if ys else next(iter(ctx.others(x)), "the other side")
            after_stop = any("stepback" in ctx.T[k] for k in range(max(0, lo - 8), lo) if not ctx.skip[k] and ctx.who[k] != x and ctx.who[k])
            joined = [e["i"] for e in events if e["role"] == "other" and ctx.has(e["i"], "warmreply", "accept", "pull", "sexual")]
            n = len(ch); cues = 1 + int(n >= 2) + int(after_stop)
            inst = _finish(ctx, "apology_repeat", events, {"speaker": x, "other": y}, n, min(cues, 3), 1 + int(n >= 2) + int(n >= 3) + int(after_stop), _counter(ctx, joined[:3]), head=2, loop_from=1)
            if joined and inst["confidence"] == "clear": inst["confidence"] = "likely"
            out.append(inst)
    return out


# ---- questions about someone's money or who owns what ------------------------------------------------------------------------------------------------------------------------------

_OWNING = lex._c(r"\bowns?\b", r"\bownership\b", r"\bshares?\b", r"\bequity\b", r"\bstake\b", r"%")


def detect_probing(ctx: Ctx) -> list[dict]:
    """Questions about a payment, a fee or who owns what, asked again and again, often in a warm or light tone. Two or more questions, or one question with a hint about the same money, are needed."""
    out = []
    for x in ctx.speakers:
        pos = [i for i in range(ctx.N) if not ctx.skip[i] and ctx.who[i] == x and ctx.has(i, "probe")]
        groups: list[list[int]] = []
        for i in pos:
            if groups and i - groups[-1][-1] <= 60: groups[-1].append(i)
            else: groups.append([i])
        for g in groups:
            hint = next((k for k in range(g[0], min(ctx.N, g[-1] + 40)) if not ctx.skip[k] and ctx.who[k] == x and k not in g and ctx.has(k, "insinuate", "hearsay") and ctx.has(k, "business")), None)
            about_owning = len(g) == 1 and _OWNING.search(str(ctx.m[g[0]]["text"]))
            if len(g) < 2 and hint is None and not about_owning: continue
            events = []
            for n_, i in enumerate(g[:4]):
                events.append(ctx.ev(i, "probe" if n_ == 0 else "probe_again", "asker", "probe"))
                rep_ = next((k for k in range(i + 1, min(ctx.N, i + 5)) if not ctx.skip[k] and ctx.who[k] != x and ctx.who[k]), None)
                if rep_ is not None and n_ < 2: events.append(ctx.ev(rep_, "answer", "answerer", None))
            if hint is not None: events.append(ctx.ev(hint, "follow_up", "asker", "insinuate"))
            ys = Counter(e["who"] for e in events if e["role"] == "answerer").most_common(1)
            y = ys[0][0] if ys else next(iter(ctx.others(x)), "the other side")
            framed = any(ctx.has(i, "pull", "deflect", "warmreply") for i in g)
            n = len(g); cues = max(1, int(n >= 2) + int(n >= 3) + int(framed) + int(hint is not None))
            out.append(_finish(ctx, "probing", events, {"asker": x, "answerer": y}, n, min(cues, 3 if n >= 3 else 2), 1 + int(n >= 2) + int(n >= 3) + int(hint is not None), [], loop=n >= 2, head=2))
    return out


# ---- asking on after a clear step back --------------------------------------------------------------------------------------------------------------------------------------------

W_STEPBACK = 40                      # messages after a clear step back in which an ask counts as asking on
_ASKISH = ("ask", "check", "alt", "smallask", "bargain", "reframe")          # a request, an invitation, a plea to answer, a smaller or other ask, an offer, a no treated as a test


_SORRY = re.compile(r"\b(?:i(?:\s+a)?['\u2019]?m\s+(?:so |really |truly |very )?)?sorry\b", re.I)


def _only_sorry(ctx: Ctx, i: int) -> bool:
    """True for an apology that asks for nothing. "Sorry" alone is tagged as a plea for a reply, so the message has to plead without it to count as asking on."""
    return ctx.has(i, "apology") and not ctx.has(i, *(t for t in _ASKISH if t != "check")) and not lex._CHECK.search(_SORRY.sub(" ", lex.normalise(str(ctx.m[i]["text"]))))


def detect_asking_after_stepback(ctx: Ctx) -> list[dict]:
    """One side says clearly that they are stepping back (not open to this, not interested, stop asking ...), and the other side asks or invites anyway, once or more. The step back counts until the same person
    takes it back with warm words (then the asks after that are not counted, and the message that takes it back is shown as counter-evidence).
    Confidence from independent cues: a clear step back (1), two or more asks (+1), three or more asks, or two with stronger words (please, again, guilt, an offer) or a step back that had to be said again (+1);
    one step down when the step back was taken back. Strength: how many asks, how soon the first one came, whether the step back had to be said again."""
    out = []
    for y in ctx.speakers:
        sbs = [i for i in range(ctx.N) if not ctx.skip[i] and ctx.who[i] == y and "stepback" in ctx.T[i] and not ctx.has(i, "ask")]
        cycles: list[dict] = []; seen_until = -1
        for sb in sbs:
            if sb <= seen_until: continue                                                        # a repeat of the step back inside the cycle before it
            end = min(ctx.N, sb + W_STEPBACK + 1)
            wd = next((i for i in range(sb + 1, end) if not ctx.skip[i] and ctx.who[i] == y and ctx.has(i, "withdraw", "pull", "warmreply", "accept") and not ctx.has(i, "decline", "stepback", "cold")), None)
            stop = end if wd is None else wd
            asks = [i for i in range(sb + 1, stop) if not ctx.skip[i] and ctx.who[i] != y and ctx.who[i] and ctx.has(i, *_ASKISH) and not ctx.has(i, "decline", "stepback") and not _only_sorry(ctx, i)]
            if not asks: continue
            again = [s for s in sbs if sb < s < stop]
            cycles.append({"sb": sb, "asks": asks, "again": again, "wd": wd, "x": Counter(ctx.who[i] for i in asks).most_common(1)[0][0], "start": sb, "end": max(asks + again)})
            seen_until = stop - 1 if wd is None else wd
        for grp in _group(cycles):
            events: list[dict] = []; asks_all: list[int] = []; wds: list[int] = []; repeats_sb = 0
            for c in grp:
                events.append(ctx.ev(c["sb"], "stepback", "answering", "stepback"))
                x_asks = [i for i in c["asks"] if ctx.who[i] == c["x"]] or c["asks"]
                for j, i in enumerate(x_asks[:3]):
                    events.append(ctx.ev(i, "ask_after" if j == 0 and not any(e["step"] == "ask_after" for e in events) else "ask_again", "asking", next((t for t in _ASKISH if t in ctx.T[i]), None)))
                for s in c["again"][:2]: events.append(ctx.ev(s, "stepback_again", "answering", "stepback")); repeats_sb += 1
                asks_all += x_asks
                if c["wd"] is not None: wds.append(c["wd"])
            x = Counter(c["x"] for c in grp).most_common(1)[0][0]; n = len(asks_all); first_gap = min(c["asks"][0] - c["sb"] for c in grp)
            hot = sum(1 for i in asks_all if ctx.has(i, "guilt", "bargain", "reframe", "intense", "smallask") or _ESCALATE.search(str(ctx.m[i]["text"])))
            cues = 1 + int(n >= 2) + int(n >= 3 or (n >= 2 and (hot >= 1 or repeats_sb >= 1)))
            strength = (1 if n == 1 else 2 if n == 2 else 3 if n <= 4 else 4) + int(first_gap <= 2) + int(repeats_sb >= 1)
            inst = _finish(ctx, "asking_after_stepback", events, {"asking": x, "answering": y}, n, cues, strength, _counter(ctx, wds[:2]) if wds else [], loop=n >= 2, loop_from=0, persistence=True)
            if wds: inst["confidence"] = _down(inst["confidence"])
            out.append(inst)
    return out


# ---- 12 detectors added on 2026-11-26 (new, NOT validated on real chats) ---------------------------------------------------------------------------------------------------------------------
# Owner approval 2026-11-26 (docs/PATTERN_ADDITIONS_2026-11-26.md). They read only what the engine has: the order of the messages, who wrote them, optional times and the wording lists of pattern_lexicon (group_tags and
# heat, which are separate from tag()). The engine has NO reply links, so "nobody answered" is judged from the messages that follow: nobody names the writer, shares a content word with the message, or
# gives a short reply. A miss is better than a wrong report, so every rule asks for several signs. Group roles: roles[r] is the first person who played the role and `members` lists all of them.

W_NEAR = 6                           # read messages within which the next step of a pair pattern must come
W_QUIET = 8                          # read messages without a word from someone: "goes quiet"
_REACT = lex._c(r"\bthanks?\b", r"\bwelcome\b", r"\bagree\b", r"\bsame\b", r"\bexactly\b", r"\btrue\b", r"\blol\b", r"\bhaha\b", r"\bnice\b", r"\bcongrats\b", r"\bwow\b", r"\bsorry\b", r"\bgreat\b", r"\blove\b")
_ANSWERISH = lex._c(r"\btry\b", r"\byou can\b", r"\byou could\b", r"\byou should\b", r"\bcheck\b", r"\bhere'?s\b", r"\bi think\b", r"\bi know\b", r"\bi use\b", r"\bmaybe\b", r"\brestart\b", r"\bclick\b", r"\bgo to\b", r"\bthe answer\b",
                    r"\bit'?s\b", r"\bit is\b", r"\bhere you go\b")
_SECOND = re.compile(r"\b(?:you|your|you're|u)\b", re.I)
_YESNO = lex._c(r"\byes\b", r"\byeah\b", r"\bno\b", r"\bnope\b", r"\bsure\b", r"\bof course\b", r"\bok(?:ay)?\b", r"\bmaybe\b", r"\bprobably\b")


def _is_hot(ctx: Ctx, i: int) -> bool:
    return ctx.heat(i) >= 1 or ctx.hg(i, "contempt")


def _aim(ctx: Ctx, i: int) -> str | None:
    """Who a message is aimed at: the one other speaker it names, or, when it names no one and says "you", the speaker of the message just before it."""
    ment = ctx.mentioned(i)
    if len(ment) == 1: return ment[0]
    if not ment and _SECOND.search(str(ctx.m[i]["text"])):
        prev = ctx.before(i, 1)
        if prev and ctx.who[prev[0]] != ctx.who[i]: return ctx.who[prev[0]]
    return None


def _answered(ctx: Ctx, i: int, later: Sequence[int], help_ask: bool = False) -> bool:
    """True when one of the later messages (by other speakers) looks like an answer to message i: it names the writer, shares a content word with it, the first one gives a short reply (thanks, nice, same ...), one of
    the first three says "you" or, after a question, gives a yes, a no or an offer. For a request for help a message that offers something (try, you can, check ...) counts as an answer too. A weak test on purpose:
    when in doubt the message counts as answered, and nothing is reported."""
    me = ctx.who[i]; mine = _words(str(ctx.m[i]["text"])); q = "?" in str(ctx.m[i]["text"])
    for k, j in enumerate(later):
        t = str(ctx.m[j]["text"])
        if me in ctx.mentioned(j) or (mine & _words(t)): return True
        if k < 1 and _REACT.search(t): return True
        if k < 3 and (_SECOND.search(t) or (q and (_ANSWERISH.search(t) or _YESNO.search(t)))): return True
        if help_ask and _ANSWERISH.search(t): return True
    return False


def _initiates(ctx: Ctx, i: int) -> bool:
    """True when message i starts something (a post or a question) and is not itself an answer: it names no one, says no thanks or the like, and the message before it (by someone else) names the writer or asks a question."""
    t = str(ctx.m[i]["text"])
    if ctx.mentioned(i) or _REACT.search(t): return False
    prev = ctx.before(i, 1)
    return not prev or ctx.who[prev[0]] == ctx.who[i] or (ctx.who[i] not in ctx.mentioned(prev[0]) and "?" not in str(ctx.m[prev[0]]["text"]))


def _others_after(ctx: Ctx, i: int, need: int, span: int = 12) -> list[int]:
    """The next `need` read messages after i by anyone else than the writer of i (within `span` read messages)."""
    me = ctx.who[i]; return [j for j in ctx.after(i, span) if ctx.who[j] != me][:need]


# 1. Hitting back, round after round ----------------------------------------------------------------------------------------------------------------------------------------------------------------

def detect_tit_for_tat(ctx: Ctx) -> list[dict]:
    """Runs of messages by two people who take turns, every run hostile and none softer than the one before (heat does not fall), three runs or more, and the last sharper than the first (or sharp in itself).
    A hostile word with a joking marker (lol, haha, an emoji) is not hostile. A run is one person's messages in a row, represented by the hottest one."""
    runs = ctx.runs(); info = []
    for who, a, b, pos in runs:
        best = max(pos, key=lambda p: (ctx.heat(p), -p)); info.append((who, best, ctx.heat(best)))
    out = []; k = 0
    while k + 2 < len(info):
        A, B = info[k][0], info[k + 1][0]; j = k
        while j < len(info) and info[j][2] >= 1 and info[j][0] == (A if (j - k) % 2 == 0 else B) and (j == k or info[j][2] >= info[j - 1][2]) and A != B: j += 1
        L = j - k
        if L >= 3 and (info[j - 1][2] > info[k][2] or info[j - 1][2] >= 2):
            seq = info[k:j][:8]; rise = info[j - 1][2] > info[k][2]
            events = [ctx.evg(p, "hostile" if n_ == 0 else ("hit_back" if n_ % 2 else "harder"), "starting" if n_ % 2 == 0 else "answering") for n_, (_w, p, _h) in enumerate(seq)]
            cues = 1 + int(rise) + int(L >= 4); strength = 1 + int(L >= 4) + int(L >= 5) + int(rise) + int(max(h for _w, _p, h in seq) >= 3)
            out.append(_finish(ctx, "tit_for_tat", events, {"starting": A, "answering": B}, L - 2, min(cues, 3), strength, [], loop=L >= 4))
            k = j
        else: k += 1
    return out


# 2. Criticism, defence, then contempt ----------------------------------------------------------------------------------------------------------------------------------------------------------------

def detect_criticism_cascade(ctx: Ctx) -> list[dict]:
    """A criticises B as a person (you are so lazy, you always ...), B defends or counters, A answers with mockery or an eye-roll (oh sure, lol ok, the eye-roll emoji), and then B stops answering (none of the next
    few messages is B's, or B sends one cold word). Without the end it is only a possible pattern."""
    out = []; used = -1
    for i in range(ctx.N):
        if i <= used or ctx.skip[i] or not ctx.who[i] or not ctx.hg(i, "crit"): continue
        A = ctx.who[i]; nxt = ctx.after(i, W_NEAR)
        j = next((p for p in nxt if ctx.who[p] != A and (ctx.hg(p, "defend") or ctx.hg(p, "crit"))), None)
        if j is None: continue
        B = ctx.who[j]
        if any(ctx.who[p] not in (A, B) for p in ctx.reads() if i <= p <= j): continue                  # a third voice between: not a pair
        k = next((p for p in ctx.after(j, W_NEAR) if ctx.who[p] == A and ctx.hg(p, "contempt")), None)
        if k is None: continue
        rest = ctx.after(k, 4); cold = next((p for p in rest if ctx.who[p] == B and "cold" in ctx.T[p]), None)
        quiet = cold is not None or (len(rest) >= 2 and all(ctx.who[p] != B for p in rest))
        events = [ctx.evg(i, "criticism", "criticising", "crit"), ctx.evg(j, "defence", "answering", "defend" if ctx.hg(j, "defend") else "crit"), ctx.evg(k, "contempt", "criticising", "contempt")]
        if cold is not None: events.append(ctx.evg(cold, "quiet", "answering"))
        elif quiet: events.append(ctx.silent(k, "quiet", "answering", B, "No answer in the next messages"))
        crits = sum(1 for p in ctx.reads() if i <= p <= k and ctx.who[p] == A and ctx.hg(p, "crit"))
        cues = 1 + int(quiet) + int(crits >= 2 or ctx.heat(i) >= 2)
        out.append(_finish(ctx, "criticism_cascade", events, {"criticising": A, "answering": B}, 1, min(cues, 3), 1 + int(quiet) + int(crits >= 2) + int(ctx.heat(k) >= 1), [], loop=False))
        used = k
    return out


# 3. A calm-down attempt that fails -------------------------------------------------------------------------------------------------------------------------------------------------------------------

def detect_failed_repair(ctx: Ctx) -> list[dict]:
    """A fight is on (two or more hostile messages in the last eight), A says sorry, asks to stop or suggests a break, B's next message brushes it off or is hostile (and does not accept it), and B sends another hostile
    message soon after. A break or an apology that is accepted gives nothing. The step "resume" is B's, so that the role matches the person."""
    out = []; used = -1
    for i in range(ctx.N):
        if i <= used or ctx.skip[i] or not ctx.who[i] or not ctx.hg(i, "repair"): continue
        A = ctx.who[i]; before = ctx.before(i, 8)
        if sum(1 for p in before if ctx.heat(p) >= 1) < 2: continue
        nxt = ctx.after(i, 3); j = next((p for p in nxt if ctx.who[p] != A), None)
        if j is None: continue
        B = ctx.who[j]
        if any(t in ctx.T[j] for t in ("accept", "warmreply", "apology")) and not ctx.hg(j, "rebuff"): continue
        if not (ctx.hg(j, "rebuff") or ctx.heat(j) >= 1): continue
        k = next((p for p in ctx.after(j, W_NEAR) if ctx.who[p] == B and ctx.heat(p) >= 1), None)
        if k is None: continue
        events = [ctx.evg(i, "calm", "calming", "repair"), ctx.evg(j, "rebuff", "answering", "rebuff" if ctx.hg(j, "rebuff") else "hostile"), ctx.evg(k, "resume", "answering", "hostile")]
        cues = 1 + int(ctx.hg(j, "rebuff")) + int(ctx.heat(k) >= 2 or len(before) >= 4 and sum(1 for p in before if ctx.heat(p) >= 1) >= 3)
        out.append(_finish(ctx, "failed_repair", events, {"calming": A, "answering": B}, 1, min(cues, 3), 1 + int(ctx.hg(j, "rebuff")) + int(ctx.heat(k) >= 2), [], loop=False))
        used = k
    return out


# 4. Many messages on one person ----------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _clusters(items: Sequence[int], gap: int) -> list[list[int]]:
    out: list[list[int]] = []
    for p in items:
        if out and p - out[-1][-1] <= gap: out[-1].append(p)
        else: out.append([p])
    return out


def detect_pile_on(ctx: Ctx) -> list[dict]:
    """Hostile messages aimed at one member (named, or "you" right after that member's message) from two or more other members, three messages or more within a short stretch, with three speakers in all. The
    first critic starts, the next other critic joins, the target's own message is the defence, a later critic message is "more". A message of support for the target in the stretch is counter-evidence."""
    out = []
    for T in ctx.speakers:
        crit = [p for p in ctx.reads() if ctx.who[p] != T and _is_hot(ctx, p) and _aim(ctx, p) == T]
        for cl in _clusters(crit, 12):
            who = list(dict.fromkeys(ctx.who[p] for p in cl))
            if len(cl) < 3 or len(who) < 2: continue
            S = who[0]; lo, hi = cl[0], cl[-1]; join = next(p for p in cl if ctx.who[p] != S)
            more = next((p for p in reversed(cl) if p > join and p != cl[0]), None)
            defend = next((p for p in ctx.reads() if lo < p <= hi + 3 and ctx.who[p] == T), None)
            supp = [p for p in ctx.reads() if lo <= p <= hi + 3 and ctx.who[p] != T and ctx.hg(p, "support")]
            events = [ctx.evg(cl[0], "criticise", "starting", "hostile" if ctx.hg(cl[0], "hostile") else None), ctx.evg(join, "join", "joining", "hostile" if ctx.hg(join, "hostile") else None)]
            if defend is not None: events.append(ctx.evg(defend, "defend", "target", "defend"))
            if more is not None and more != join: events.append(ctx.evg(more, "more", "joining"))
            if len({e["step"] for e in events}) < 3: continue
            joiners = [w for w in who if w != S]
            cues = 1 + int(len(who) >= 3) + int(defend is not None) + int(len(cl) >= 5)
            inst = _finish(ctx, "pile_on", events, {"starting": S, "joining": joiners[0], "target": T}, len(cl) - 1, min(cues, 3), 1 + int(len(who) >= 3) + int(len(cl) >= 4) + int(len(cl) >= 6), _counter(ctx, supp[:2]),
                           loop=False, other_name=T, members={"joining": joiners})
            if supp: inst["confidence"] = _down(inst["confidence"])
            out.append(inst)
    return out


# 5. Blame that lands on one member -------------------------------------------------------------------------------------------------------------------------------------------------------------------

def detect_scapegoating(ctx: Ctx) -> list[dict]:
    """After a loss or a mistake (words such as we lost, messed up, threw), blame for it is put on one member (named: his fault, because of him ...) by one member and repeated by another, and no one speaks up for
    the member in that stretch. Three speakers are needed. A message of support in the stretch (not your fault, leave him alone, we all ...) means no report."""
    out = []
    for T in ctx.speakers:
        blame = [p for p in ctx.reads() if ctx.who[p] != T and ctx.hg(p, "fault") and _aim(ctx, p) == T]
        for cl in _clusters(blame, 12):
            who = list(dict.fromkeys(ctx.who[p] for p in cl))
            if len(who) < 2 or len(cl) < 2: continue
            S = who[0]; first = cl[0]; lo, hi = first, cl[-1]
            fail = next((p for p in [first] + ctx.before(first, 4) if ctx.who[p] == S and ctx.hg(p, "fail")), None)
            if fail is None: continue
            if any(ctx.hg(p, "support") for p in ctx.reads() if min(fail, lo) <= p <= hi + 5 and ctx.who[p] != T): continue
            rep = next(p for p in cl if ctx.who[p] != S)
            alone = next((p for p in ctx.reads() if hi < p <= hi + 6 and ctx.who[p] == T), None) or next((p for p in ctx.reads() if first < p <= hi + 6 and ctx.who[p] == T), None)
            events = [ctx.evg(fail, "failure", "blaming", "fail"), ctx.evg(first, "blame", "blaming", "fault"), ctx.evg(rep, "repeat", "joining", "fault")]
            if alone is not None: events.append(ctx.evg(alone, "alone", "target"))
            joiners = [w for w in who if w != S]
            cues = 1 + int(alone is not None) + int(len(cl) >= 3 or len(joiners) >= 2)
            out.append(_finish(ctx, "scapegoating", events, {"blaming": S, "joining": joiners[0], "target": T}, len(cl) - 1, min(cues, 3), 1 + int(len(cl) >= 3) + int(alone is not None), [], loop=False, other_name=T, members={"joining": joiners}))
    return out


# 6. A member nobody answers --------------------------------------------------------------------------------------------------------------------------------------------------------------------------

R_IGNORED = 5                        # read messages (by others) that must follow a post, with no answer in them


def _ignored(ctx: Ctx, i: int) -> list[int] | None:
    """The next R_IGNORED messages by others when message i (a post of four words or more) got no answer from them and at least two other people kept talking; else None."""
    if len(str(ctx.m[i]["text"]).split()) < 4 or not _initiates(ctx, i): return None
    nxt = _others_after(ctx, i, R_IGNORED, 14)
    if len(nxt) < R_IGNORED or len({ctx.who[p] for p in nxt}) < 2: return None
    return None if _answered(ctx, i, nxt) else nxt


def detect_ignored_in_group(ctx: Ctx) -> list[dict]:
    """A member's posts (four words or more) go without an answer (the next five messages by others do not name the writer, share a content word, or give a short reply, and at least two other people talk), at least
    three times and in at least 60 percent of that member's posts, with three speakers in all, and the member posts nothing in the next six messages after the last of them. Times are not used."""
    out = []
    if len(ctx.speakers) < 3: return out
    for M in ctx.speakers:
        mine = [p for p in ctx.reads() if ctx.who[p] == M]; ign = {p: n for p in mine if (n := _ignored(ctx, p)) is not None}
        if len(ign) < 3 or len(ign) < 0.6 * len(mine): continue
        last = max(ign); tail = ctx.after(last, 6)
        if len(tail) < 6 or any(ctx.who[p] == M for p in tail): continue
        keys = sorted(ign); events = []; seen_who: list[str] = []
        for n_, p in enumerate(keys[:3]):
            events.append(ctx.evg(p, "post", "speaking")); q = ign[p][0]; seen_who.append(ctx.who[q]); events.append(ctx.evg(q, "no_reply", "others"))
        nm = next((q for q in ign[keys[-1]] if ctx.who[q] != ctx.who[ign[keys[-1]][0]]), ign[keys[-1]][-1]); events.append(ctx.evg(nm, "moves_on", "others")); seen_who.append(ctx.who[nm])
        events.append(ctx.silent(int(max(e["i"] for e in events)), "quiet", "speaking", M, "No more posts in the next messages")); n = len(ign)
        others = list(dict.fromkeys(w for w in seen_who if w != M))
        cues = 1 + int(n >= 4) + int(len(ign) == len(mine))
        out.append(_finish(ctx, "ignored_in_group", events, {"speaking": M, "others": others[0] if others else next(iter(ctx.others(M)), "the group")}, n, min(cues, 3), 1 + int(n >= 3) + int(n >= 5) + int(len(ign) == len(mine)), [], loop=n >= 2, head=2,
                           members={"others": others or ctx.others(M)}))
    return out


# 7. A request for help with no answer ----------------------------------------------------------------------------------------------------------------------------------------------------------------

def detect_help_unanswered(ctx: Ctx) -> list[dict]:
    """A member asks the group for help (can anyone help, does anyone know ...), the next five messages by others (two or more people) do not answer (no name, no shared word, no short reply, nothing that offers
    help), and the member asks again, or drops it (never mind), within fifteen messages. Three speakers are needed."""
    out = []; used = -1
    if len(ctx.speakers) < 3: return out
    for i in ctx.reads():
        if i <= used or not ctx.hg(i, "help") or ctx.hg(i, "joke"): continue
        M = ctx.who[i]; nxt = _others_after(ctx, i, 5, 12)
        if not _initiates(ctx, i) or len(nxt) < 4 or len({ctx.who[p] for p in nxt}) < 2 or _answered(ctx, i, nxt, True): continue
        gate = nxt[1]
        again = next((p for p in ctx.after(gate, 15) if ctx.who[p] == M and (ctx.hg(p, "help", "giveup") or (_words(str(ctx.m[p]["text"])) & _words(str(ctx.m[i]["text"]))))), None)
        if again is None: continue
        who = list(dict.fromkeys(ctx.who[p] for p in nxt)); gave_up = ctx.hg(again, "giveup")
        events = [ctx.evg(i, "ask", "asking", "help"), ctx.evg(nxt[0], "wait", "group"), ctx.evg(again, "again", "asking", "giveup" if gave_up else "help")]
        cues = 1 + int(len(nxt) >= 5 and len(who) >= 2) + int(gave_up or sum(1 for p in ctx.reads() if i <= p <= again and ctx.who[p] == M and ctx.hg(p, "help")) >= 3)
        out.append(_finish(ctx, "help_unanswered", events, {"asking": M, "group": who[0]}, 1, min(cues, 3), 1 + int(gave_up) + int(len(who) >= 3), [], loop=False, members={"group": who}))
        used = again
    return out


# 8. A doubt that gets shut down ----------------------------------------------------------------------------------------------------------------------------------------------------------------------

def detect_dissent_shut_down(ctx: Ctx) -> list[dict]:
    """A plan is on the table (let us, we should ... by someone in the last ten messages), M voices a doubt, someone else dismisses or mocks it within four messages, and then M sends nothing for eight messages and/or
    another member agrees with the plan. If M's next message says the doubt is settled (fair enough, you are right) there is no report. Three speakers are needed."""
    out = []; used = -1
    if len(ctx.speakers) < 3: return out
    for i in ctx.reads():
        if i <= used or not ctx.hg(i, "doubt") or ctx.hg(i, "joke"): continue
        M = ctx.who[i]
        if not any(ctx.who[p] != M and ctx.hg(p, "plan") for p in ctx.before(i, 10)): continue
        d = next((p for p in ctx.after(i, 4) if ctx.who[p] != M and (ctx.hg(p, "dismiss") or ctx.hg(p, "contempt"))), None)
        if d is None: continue
        D = ctx.who[d]; tail = ctx.after(d, W_QUIET)
        mine = [p for p in tail if ctx.who[p] == M]
        if mine and (ctx.hg(mine[0], "agree") or any(t in ctx.T[mine[0]] for t in ("accept", "apology"))): continue
        quiet = len(tail) >= W_QUIET and not mine
        ag = next((p for p in ctx.after(d, 10) if ctx.who[p] != M and ctx.hg(p, "agree")), None)
        if not (quiet or ag is not None): continue
        events = [ctx.evg(i, "doubt", "doubting", "doubt"), ctx.evg(d, "dismiss", "group", "dismiss" if ctx.hg(d, "dismiss") else "contempt")]
        if quiet: events.append(ctx.silent(d, "quiet", "doubting", M, "No message in the next eight messages"))
        if ag is not None: events.append(ctx.evg(ag, "agree", "group", "agree"))
        grp = list(dict.fromkeys([D] + ([ctx.who[ag]] if ag is not None else [])))
        cues = 1 + int(quiet) + int(ag is not None)
        out.append(_finish(ctx, "dissent_shut_down", events, {"doubting": M, "group": D}, 1, min(cues, 3), 1 + int(quiet) + int(ag is not None), [], loop=False, members={"group": grp}))
        used = ag if ag is not None else d
    return out


# 9. A tone that spreads --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _neg(ctx: Ctx, i: int) -> bool:
    return (ctx.hg(i, "negmood") or ctx.heat(i) >= 1) and not ctx.hg(i, "grief")


def detect_mood_spread(ctx: Ctx) -> list[dict]:
    """After a calm stretch (at most one negative message in the last eight, three messages at least), one member sends a negative message, another member answers in the same tone within three messages, and at least
    two members besides the first send negative messages in the next twelve, half of the next ten messages or more. Words of loss or bad news in the stretch mean no report (a shared reaction)."""
    out = []; used = -1
    if len(ctx.speakers) < 3: return out
    for i in ctx.reads():
        if i <= used or not _neg(ctx, i): continue
        A = ctx.who[i]; base = ctx.before(i, 8)
        if len(base) < 3 or sum(1 for p in base if _neg(ctx, p)) > 1: continue
        nxt = ctx.after(i, 12)
        if any(ctx.hg(p, "grief") for p in [i] + nxt[:6]): continue
        match = next((p for p in nxt[:3] if ctx.who[p] != A and _neg(ctx, p)), None)
        if match is None: continue
        negs = [p for p in nxt if ctx.who[p] != A and _neg(ctx, p)]; who = list(dict.fromkeys(ctx.who[p] for p in negs))
        if len(who) < 2 or len(negs) < 3: continue
        ten = nxt[:10]
        if len(ten) < 6 or sum(1 for p in ten if _neg(ctx, p)) < 0.5 * len(ten): continue
        spread = next((p for p in negs if ctx.who[p] not in (A, ctx.who[match]) and p > match), None) or next((p for p in negs if p > match), None)
        if spread is None: continue
        events = [ctx.evg(i, "negative", "first", "negmood" if ctx.hg(i, "negmood") else "hostile"), ctx.evg(match, "match", "others", "negmood" if ctx.hg(match, "negmood") else "hostile"), ctx.evg(spread, "spread", "others", "negmood" if ctx.hg(spread, "negmood") else "hostile")]
        cues = 1 + int(len(who) >= 3 or len(negs) >= 5) + int(len(base) >= 5)
        out.append(_finish(ctx, "mood_spread", events, {"first": A, "others": who[0]}, len(negs), min(cues, 3), 1 + int(len(negs) >= 4) + int(len(who) >= 3) + int(len(negs) >= 6), [], loop=False, members={"others": who}))
        used = negs[-1]
    return out


# 10. Us against them -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _sharp(ctx: Ctx, i: int) -> int:
    return ctx.heat(i) + int(ctx.hg(i, "negmood")) + int(ctx.hg(i, "outside"))


def detect_us_vs_them(ctx: Ctx) -> list[dict]:
    """An outside group is labelled (those clowns are ..., they are all trash, the other team always ...) by one member and then, at least as sharply, by a second member; later a third member disagrees (not all of
    them, that is not fair) and another member attacks that member (traitor, whose side are you on, hostile wording aimed at them) within three messages. A shared view (we all, everyone knows) before the labels is shown
    when it is there. Without the labels from two members and the attack, nothing is reported."""
    out = []; used = -1
    for d in ctx.reads():
        if d <= used or not ctx.hg(d, "disagree") or ctx.hg(d, "outside") or ctx.hg(d, "joke"): continue
        D = ctx.who[d]
        att = next((p for p in ctx.after(d, 3) if ctx.who[p] != D and (ctx.hg(p, "attack") or (ctx.heat(p) >= 1 and _aim(ctx, p) == D))), None)
        if att is None: continue
        labels = [p for p in ctx.before(d, 25) if ctx.who[p] != D and ctx.hg(p, "outside")]; labels.reverse()
        who = list(dict.fromkeys(ctx.who[p] for p in labels))
        if len(who) < 2: continue
        S = who[0]; s_i = next(p for p in labels if ctx.who[p] == S); g_i = next((p for p in labels if ctx.who[p] != S and p > s_i and _sharp(ctx, p) >= _sharp(ctx, s_i)), None)
        if g_i is None: continue
        shared = next((p for p in ctx.before(s_i + 1, 6) if ctx.who[p] == S and ctx.hg(p, "we")), None)
        events = [ctx.evg(s_i, "outside", "speaker", "outside"), ctx.evg(g_i, "stronger", "group", "outside"), ctx.evg(att, "disagree", "group", "attack" if ctx.hg(att, "attack") else "hostile")]
        if shared is not None and shared != s_i: events.insert(0, ctx.evg(shared, "shared", "speaker", "we"))
        grp = list(dict.fromkeys([w for w in who if w != S] + [ctx.who[att]]))
        cues = 1 + int(shared is not None or len(labels) >= 3) + int(ctx.hg(att, "attack"))
        out.append(_finish(ctx, "us_vs_them", events, {"speaker": S, "group": grp[0]}, 1, min(cues, 3), 1 + int(len(labels) >= 3) + int(ctx.hg(att, "attack")), [], loop=False, members={"group": grp}))
        used = att
    return out


# 11. Demand, threat, bigger threat ----------------------------------------------------------------------------------------------------------------------------------------------------------------

_REFUSE = lex._c(r"\bno\b(?!\s+(?:problem|worries|rush))", r"\bnope\b", r"\bnot now\b", r"\bi won'?t\b", r"\bi refuse\b", r"\bno way\b", r"\bnot doing\b", r"\bcan'?t do that\b", r"\bi'?m not (?:going|doing)\b", r"\bi can'?t\b", r"\bnot (?:today|tonight)\b")


def detect_ultimatum_ladder(ctx: Ctx) -> list[dict]:
    """A makes a demand (you must, I demand, do it now ...), B refuses or says not now within six messages, A then threatens a consequence (or else, I will leave, last chance) within six messages, and, for a likely
    report, a later threat that is bigger (a last chance, or leaving) follows. A message with wording of physical harm is never read as a threat here (High Risk reads that). A fair deadline with no refusal gives nothing."""
    out = []; used = -1
    for i in ctx.reads():
        if i <= used or not ctx.hg(i, "demand") or ctx.hg(i, "joke"): continue
        A = ctx.who[i]; r = next((p for p in ctx.after(i, W_NEAR) if ctx.who[p] != A and (_REFUSE.search(str(ctx.m[p]["text"])) or "decline" in ctx.T[p])), None)
        if r is None: continue
        B = ctx.who[r]; t = next((p for p in ctx.after(r, W_NEAR) if ctx.who[p] == A and ctx.hg(p, "threat") and p != i), None)
        if t is None: continue
        big = next((p for p in ctx.after(t, 8) if ctx.who[p] == A and (ctx.hg(p, "exit") or (ctx.hg(p, "threat") and (re.search(r"\blast\b", str(ctx.m[p]["text"]), re.I) or ctx.heat(p) > ctx.heat(t))))), None)
        events = [ctx.evg(i, "demand", "demanding", "demand"), ctx.evg(r, "refuse", "answering"), ctx.evg(t, "threat", "demanding", "threat")]
        if big is not None: events.append(ctx.evg(big, "bigger", "demanding", "exit" if ctx.hg(big, "exit") else "threat"))
        refusals = sum(1 for p in ctx.reads() if i < p < (big or t) and ctx.who[p] == B and _REFUSE.search(str(ctx.m[p]["text"])))
        cues = 1 + int(big is not None) + int(refusals >= 2)
        out.append(_finish(ctx, "ultimatum_ladder", events, {"demanding": A, "answering": B}, 1 + int(big is not None), min(cues, 3), 1 + int(big is not None) + int(refusals >= 2), [], loop=False))
        used = big if big is not None else t
    return out


# 12. Mistake, blame, blame back, quit ------------------------------------------------------------------------------------------------------------------------------------------------------------------

def detect_tilt_spiral(ctx: Ctx) -> list[dict]:
    """In a chat that talks about a game (two messages near the start with game words: match, round, team, gg, rank ...): A calls out a mistake, A puts blame on others (it is your fault ...), B puts it back on A, and,
    for a likely report, B mutes or leaves (muting you, I am out, uninstall). A call-out alone, or with a quick joke, gives nothing."""
    out = []; used = -1
    for i in ctx.reads():
        if i <= used or not (ctx.hg(i, "callout") or (ctx.hg(i, "fail") and ctx.heat(i) >= 1)): continue
        A = ctx.who[i]; near = [p for p in ctx.reads() if i - 6 <= p <= i + 14]
        if sum(1 for p in near if ctx.hg(p, "game")) < 2: continue
        j = next((p for p in [i] + ctx.after(i, 3) if ctx.who[p] == A and (ctx.hg(p, "fault") or ctx.heat(p) >= 1) and (p != i or (ctx.hg(i, "callout") and (ctx.hg(i, "fault") or ctx.heat(i) >= 1)))), None)
        if j is None: continue
        b = next((p for p in ctx.after(j, W_NEAR) if ctx.who[p] != A and (ctx.hg(p, "fault") or ctx.heat(p) >= 1) and _SECOND.search(str(ctx.m[p]["text"]))), None)
        if b is None: continue
        B = ctx.who[b]; q = next((p for p in ctx.after(b, 8) if ctx.who[p] == B and ctx.hg(p, "quitgame")), None)
        events = [ctx.evg(i, "mistake", "blaming", "callout" if ctx.hg(i, "callout") else "fail"), ctx.evg(j, "blame", "blaming", "fault" if ctx.hg(j, "fault") else "hostile"), ctx.evg(b, "back", "answering", "fault" if ctx.hg(b, "fault") else "hostile")]
        if q is not None: events.append(ctx.evg(q, "quit", "answering", "quitgame"))
        cues = 1 + int(q is not None) + int(ctx.heat(b) >= 2 or ctx.heat(j) >= 2)
        out.append(_finish(ctx, "tilt_spiral", events, {"blaming": A, "answering": B}, 1, min(cues, 3), 1 + int(q is not None) + int(ctx.heat(b) >= 2), [], loop=False))
        used = q if q is not None else b
    return out


# ---- the second batch, 2026-11-26: five Toxic-level patterns (open hostility, no physical danger). New, not validated. Wording of physical harm is High Risk's and is never read here. ------------------------------------

W_FAR = 10                           # read messages within which the last step of these five patterns must come


def _pair_only(ctx: Ctx, a: int, b: int, x: str, y: str) -> bool:
    """True when only x and y write between positions a and b: a third voice makes it no pair."""
    return not any(ctx.who[p] not in (x, y) for p in ctx.reads() if a <= p <= b)


def _insulting(ctx: Ctx, p: int) -> bool:
    """A personal insult or put-down (not a joke): the `insult` tag, or hostile wording of heat 3 or more. "You always ..." alone is a criticism (heat 2), not an insult."""
    return ctx.hg(p, "insult") or (ctx.hg(p, "hostile") and ctx.heat(p) >= 3)


def _promises(ctx: Ctx, p: int) -> bool:
    return ctx.hg(p, "vow") or "promise" in ctx.T[p]


# 13. Insult after a missed promise ------------------------------------------------------------------------------------------------------------------------------------------------------------------

def detect_insult_after_missed_promise(ctx: Ctx) -> list[dict]:
    """A promises something (I will finish it tonight, I promise), B points at the delay or an earlier miss (you said Monday, still waiting) within six messages, and B then insults A as a person (you are useless,
    a liar) in the same message or within ten. An "always" or "never" in B's messages, a second insult, or a second promise by A add to the report. A pointer to the delay with no insult gives nothing: the first
    complaint can be fair. A joking marker removes the insult."""
    out = []; used = -1
    for i in ctx.reads():
        if i <= used or not _promises(ctx, i) or _insulting(ctx, i): continue
        X = ctx.who[i]
        j = next((p for p in ctx.after(i, W_NEAR) if ctx.who[p] != X and (ctx.hg(p, "miss") or "chase" in ctx.T[p])), None)
        if j is None: continue
        Y = ctx.who[j]
        k = next((p for p in [j] + ctx.after(j, W_FAR) if ctx.who[p] == Y and _insulting(ctx, p)), None)
        if k is None or not _pair_only(ctx, i, k, X, Y): continue
        mine = [p for p in ctx.reads() if j <= p <= k + W_NEAR and ctx.who[p] == Y]
        always = next((p for p in mine if p <= k and re.search(r"\b(?:always|never)\b", str(ctx.m[p]["text"]), re.I)), None)
        second = [p for p in mine if p != k and _insulting(ctx, p)]
        again = any(ctx.who[p] == X and _promises(ctx, p) for p in ctx.reads() if j < p <= k)
        events = [ctx.evg(i, "promise", "promising", "vow" if ctx.hg(i, "vow") else None), ctx.evg(j, "late", "insulting", "miss" if ctx.hg(j, "miss") else None)]
        if always is not None: events.append(ctx.evg(always, "always", "insulting"))
        events.append(ctx.evg(k, "insult", "insulting", "insult" if ctx.hg(k, "insult") else "hostile"))
        cues = 1 + int(always is not None) + int(bool(second) or again)
        out.append(_finish(ctx, "insult_after_missed_promise", events, {"promising": X, "insulting": Y}, 1 + len(second), min(cues, 3), 1 + int(always is not None) + int(bool(second)) + int(ctx.heat(k) >= 2), [], loop=False, other_name=X))
        used = max([k] + second)
    return out


# 14. Contempt after a question ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

def detect_contempt_after_question(ctx: Ctx) -> list[dict]:
    """A asks a plain question (a question mark, aimed at B, no hostile wording itself), B answers within three messages with a complaint about the asking (stop checking up on me, so needy) or mockery, and B then
    insults or rejects A within ten. A message of A that states the aim again or asks to pause afterwards adds to the report. Without the complaint or mockery first there is nothing: a question answered with
    one insult is not read here."""
    out = []; used = -1
    for i in ctx.reads():
        if i <= used or "?" not in str(ctx.m[i]["text"]) or ctx.heat(i) >= 1 or ctx.hg(i, "stopask", "insult"): continue
        X = ctx.who[i]
        j = next((p for p in ctx.after(i, 3) if ctx.who[p] != X and (ctx.hg(p, "stopask") or ctx.hg(p, "contempt"))), None)
        if j is None: continue
        Y = ctx.who[j]
        k = next((p for p in ctx.after(j, W_FAR) if ctx.who[p] == Y and _insulting(ctx, p)), None)
        if k is None or not _pair_only(ctx, i, k, X, Y): continue
        pause = next((p for p in ctx.after(k, 8) if ctx.who[p] == X and (ctx.hg(p, "repair") or re.search(r"\b(?:please stop|i'?m (?:only|just) asking|i am (?:only|just) asking|can we (?:talk|pause))\b", str(ctx.m[p]["text"]), re.I))), None)
        more = [p for p in ctx.reads() if j < p <= k + W_NEAR and ctx.who[p] == Y and p != k and (_insulting(ctx, p) or ctx.hg(p, "contempt"))]
        events = [ctx.evg(i, "question", "questioning"), ctx.evg(j, "complain", "rejecting", "stopask" if ctx.hg(j, "stopask") else "contempt"), ctx.evg(k, "reject", "rejecting", "insult" if ctx.hg(k, "insult") else "hostile")]
        if pause is not None: events.append(ctx.evg(pause, "pause", "questioning", "repair" if ctx.hg(pause, "repair") else None))
        cues = 1 + int(pause is not None) + int(bool(more))
        out.append(_finish(ctx, "contempt_after_question", events, {"questioning": X, "rejecting": Y}, 1 + len(more), min(cues, 3), 1 + int(bool(more)) + int(pause is not None) + int(ctx.heat(k) >= 2), [], loop=False, other_name=X))
        used = max([k] + more + ([pause] if pause is not None else []))
    return out


# 15. Conditional threat ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def detect_conditional_threat(ctx: Ctx) -> list[dict]:
    """A message with an if-then consequence that is hostile or coercive (say that again and see what happens, if you tell anyone you will regret it, or else). It counts when A made a demand or asked for an answer
    in the ten messages before it and B said no or stated a limit in between. B going quiet afterwards (none of the next four messages is B's) adds to the report. Wording of physical harm is never read as such a
    message here (the word list drops it): High Risk reads that. A threat with no demand and no limit before it gives nothing."""
    out = []; used = -1
    for t in ctx.reads():
        if t <= used or not ctx.hg(t, "cthreat"): continue
        A = ctx.who[t]; before = ctx.before(t, W_FAR)
        d = next((p for p in before if ctx.who[p] == A and (ctx.hg(p, "demand") or ctx.hg(p, "answerme") or "clarity" in ctx.T[p] or ("ask" in ctx.T[p] and "?" not in str(ctx.m[p]["text"])))), None)
        if d is None: continue
        r = next((p for p in ctx.reads() if d < p < t and ctx.who[p] != A and ("decline" in ctx.T[p] or "stepback" in ctx.T[p] or ctx.hg(p, "pushback") or ctx.hg(p, "defend") or ctx.hg(p, "stopask") or _REFUSE.search(str(ctx.m[p]["text"])))), None)
        if r is None: continue
        B = ctx.who[r]
        if not _pair_only(ctx, d, t, A, B): continue
        rest = ctx.after(t, 4); cold = next((p for p in rest if ctx.who[p] == B and "cold" in ctx.T[p]), None)
        quiet = cold is not None or (len(rest) >= 2 and all(ctx.who[p] != B for p in rest))
        events = [ctx.evg(d, "demand", "demanding", "demand" if ctx.hg(d, "demand") else ("answerme" if ctx.hg(d, "answerme") else None)), ctx.evg(r, "limit", "answering"), ctx.evg(t, "threat", "demanding", "cthreat")]
        if cold is not None: events.append(ctx.evg(cold, "quiet", "answering"))
        elif quiet: events.append(ctx.silent(t, "quiet", "answering", B, "No answer in the next messages"))
        demands = sum(1 for p in ctx.reads() if d <= p < t and ctx.who[p] == A and (ctx.hg(p, "demand") or ctx.hg(p, "answerme")))
        softened = any(ctx.who[p] == A and (ctx.hg(p, "repair") or "apology" in ctx.T[p]) for p in ctx.reads() if r < p < t)          # a sorry, then the demand and the if-then message
        cues = 1 + int(quiet) + int(demands >= 2 or ctx.heat(t) >= 1 or softened)
        out.append(_finish(ctx, "conditional_threat", events, {"demanding": A, "answering": B}, 1, min(cues, 3), 1 + int(quiet) + int(demands >= 2), [], loop=False))
        used = t
    return out


# 16. Pressure to hostility ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

HOP = 3                              # read messages between two steps of the pressure that turns hostile: the steps are close together


def detect_pressure_to_hostility(ctx: Ctx) -> list[dict]:
    """A asks for something, B says no or not now within three messages, A asks again with a rude or dismissive remark (come on, do not be boring, whatever, just log in already) that is no insult, and then either B says
    no again or A brushes the no aside and repeats the demand. A plain repeat with no jab is the pressure loop, an insult is read by the insult patterns: neither is read here. Each step follows the one before within three messages. A joking marker removes the jab."""
    out = []; used = -1
    for i in ctx.reads():
        if i <= used or "ask" not in ctx.T[i] or "stepback" in ctx.T[i] or ctx.hg(i, "jab") or _insulting(ctx, i): continue
        X = ctx.who[i]
        r = next((p for p in ctx.after(i, HOP) if ctx.who[p] != X and ("decline" in ctx.T[p] or "stepback" in ctx.T[p] or _REFUSE.search(str(ctx.m[p]["text"])))), None)
        if r is None: continue
        Y = ctx.who[r]
        j = next((p for p in ctx.after(r, HOP) if ctx.who[p] == X and ctx.hg(p, "jab") and not _insulting(ctx, p)), None)
        if j is None or not _pair_only(ctx, i, j, X, Y): continue
        again = next((p for p in ctx.after(j, HOP) if ctx.who[p] == Y and ("decline" in ctx.T[p] or "stepback" in ctx.T[p] or _REFUSE.search(str(ctx.m[p]["text"])))), None)
        dis = next((p for p in ctx.after(j, HOP) if ctx.who[p] == X and (ctx.hg(p, "jab") or "ask" in ctx.T[p]) and not _insulting(ctx, p)), None)
        if again is None and dis is None: continue
        events = [ctx.evg(i, "ask", "pressing"), ctx.evg(r, "no", "refusing"), ctx.evg(j, "jab", "pressing", "jab")]
        if again is not None: events.append(ctx.evg(again, "no_again", "refusing"))
        if dis is not None: events.append(ctx.evg(dis, "dismiss", "pressing", "jab" if ctx.hg(dis, "jab") else None))
        cues = 1 + int(again is not None) + int(dis is not None)
        out.append(_finish(ctx, "pressure_to_hostility", events, {"pressing": X, "refusing": Y}, 1 + int(dis is not None), min(cues, 3), 1 + int(again is not None) + int(dis is not None), [], loop=False))
        used = max(p for p in (j, again, dis) if p is not None)
    return out


# 17. Debt, then attack ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def detect_debt_then_attack(ctx: Ctx) -> list[dict]:
    """A points at help given (I covered your shift, after everything I do for you, you owe me), B pushes back within six messages (I did not ask you to, that is not fair, stop making me the bad guy), and A then
    attacks B as a person (you are so selfish) within ten. A second mention of the debt by A, or B giving in and thanking A, adds to the report. Pointing at a favour with no pushback and no attack gives nothing:
    wanting thanks is human."""
    out = []; used = -1
    for i in ctx.reads():
        if i <= used or not ctx.hg(i, "debt"): continue
        X = ctx.who[i]
        j = next((p for p in ctx.after(i, W_NEAR) if ctx.who[p] != X and (ctx.hg(p, "pushback") or ctx.hg(p, "defend") or "decline" in ctx.T[p] or ctx.hg(p, "stopask"))), None)
        if j is None: continue
        Y = ctx.who[j]
        k = next((p for p in ctx.after(j, W_FAR) if ctx.who[p] == X and (ctx.hg(p, "insult") or (ctx.hg(p, "crit") and ctx.heat(p) >= 1))), None)
        if k is None or not _pair_only(ctx, i, k, X, Y): continue
        debt2 = next((p for p in ctx.reads() if j < p < k and ctx.who[p] == X and ctx.hg(p, "debt")), None)
        later = next((p for p in ctx.after(k, W_NEAR) if ctx.who[p] == X and ctx.hg(p, "debt")), None)
        gave = next((p for p in ctx.after(k, W_NEAR) if ctx.who[p] == Y and (re.search(r"\b(?:thanks|thank you|you'?re right|i should have)\b", str(ctx.m[p]["text"]), re.I))), None)
        events = [ctx.evg(i, "favour", "holding_debt", "debt"), ctx.evg(j, "push", "pushing_back", "pushback" if ctx.hg(j, "pushback") else ("defend" if ctx.hg(j, "defend") else None))]
        if debt2 is not None: events.append(ctx.evg(debt2, "debt", "holding_debt", "debt"))
        events.append(ctx.evg(k, "attack", "holding_debt", "insult" if ctx.hg(k, "insult") else "crit"))
        if debt2 is None and later is not None: events.append(ctx.evg(later, "debt", "holding_debt", "debt"))
        cues = 1 + int(debt2 is not None or later is not None) + int(gave is not None)
        out.append(_finish(ctx, "debt_then_attack", events, {"holding_debt": X, "pushing_back": Y}, 1 + int(debt2 is not None or later is not None), min(cues, 3), 1 + int(debt2 is not None or later is not None) + int(gave is not None) + int(ctx.heat(k) >= 2), [], loop=False, other_name=Y))
        used = max(p for p in (k, later, gave) if p is not None)
    return out


NEW_DETECTORS: list[Callable[[Ctx], list[dict]]] = [detect_tit_for_tat, detect_criticism_cascade, detect_failed_repair, detect_pile_on, detect_scapegoating, detect_ignored_in_group, detect_help_unanswered,
                                                   detect_dissent_shut_down, detect_mood_spread, detect_us_vs_them, detect_ultimatum_ladder, detect_tilt_spiral]
NEW_DETECTORS_2: list[Callable[[Ctx], list[dict]]] = [detect_insult_after_missed_promise, detect_contempt_after_question, detect_conditional_threat, detect_pressure_to_hostility, detect_debt_then_attack]          # the second batch, 2026-11-26


DETECTORS: list[Callable[[Ctx], list[dict]]] = [
    detect_pressure_loop, detect_guilt_cycle, detect_bargaining, detect_reframe, detect_boundary_testing, detect_push_pull, detect_hot_cold, detect_intermittent, detect_pursue_withdraw,
    detect_love_bombing, detect_charm_then_ask, detect_future_faking, detect_moving_goalposts, detect_side_channel, detect_insinuation, detect_isolation, detect_deflect, detect_blame_shifting, detect_silence_pressure, detect_apology_repeat, detect_probing, detect_asking_after_stepback] + NEW_DETECTORS + NEW_DETECTORS_2


FIRST = {"pressure_loop": 0, "asking_after_stepback": 1, "guilt_cycle": 1, "bargaining": 1, "reframe_no": 1, "boundary_testing": 1, "apology_repeat": 1}          # at equal strength the patterns that follow a no come first: a no is the clearest thing in a chat


def _rank(f: Mapping) -> tuple:
    return (-ORDER[f["confidence"]], -f["strength"], FIRST.get(f["key"], 2), f["span"][0], f["key"])


def _overlap(a: Mapping, b: Mapping) -> float:
    na = {e["n"] for e in a["events"] if e["n"] is not None}; nb = {e["n"] for e in b["events"] if e["n"] is not None}
    return len(na & nb) / max(1, min(len(na), len(nb))) if na and nb else 0.0


def _same_people(a: Mapping, b: Mapping) -> bool:
    return set(a["roles"].values()) == set(b["roles"].values())


def _inside(a: Mapping, b: Mapping) -> float:
    """The share of a's steps that fall inside the span of b."""
    na = [e["n"] for e in a["events"] if e["n"] is not None]
    return sum(1 for n in na if b["span"][0] <= n <= b["span"][1]) / len(na) if na else 0.0


def detect(msgs: Sequence[Mapping], tick: Callable[[int, int], None] | None = None) -> list[dict]:
    """Every pattern instance found, before any sensitivity filter, strongest first. Pure and deterministic. `tick(done, total)` (optional) is called every LOOK_EVERY messages or every LOOK_CHARS characters while the words are read,
    every LOOK_CHARS characters of text that a detector cuts an excerpt from, and after each detector; a run gives its progress callback, which raises when the person pressed Stop (the result is then never used)."""
    ctx = Ctx(msgs, tick); found: list[dict] = []
    if ctx.N < 2 or len(ctx.speakers) < 1: return []
    for d in DETECTORS:
        found.extend(d(ctx))
        if tick is not None: tick(ctx.N, ctx.N)
    # a broader pattern that sits entirely inside a sharper one of the same two people is folded into the sharper one
    drop = set()
    pl = [f for f in found if f["key"] == "pressure_loop"]; pp = [f for f in found if f["key"] == "push_pull"]
    for f in found:
        if f["key"] == "pursue_withdraw" and any(_same_people(f, p) and f["roles"].get("pursuer") == p["roles"].get("asking") and (_overlap(f, p) >= 0.8 or _inside(f, p) >= 0.8) for p in pl): drop.add(id(f))          # reaching and holding back inside a longer loop of asking is the loop
        if f["key"] == "hot_cold" and any(_same_people(f, p) and f["roles"].get("sender") == p["roles"].get("mover") and (_overlap(f, p) >= 0.7 or _inside(f, p) >= 0.8) for p in pp): drop.add(id(f))          # the same side, the same stretch: push and pull says it better
    found = [f for f in found if id(f) not in drop]
    found.sort(key=_rank)
    return found


# ---- from instances to the result --------------------------------------------------------------------------------------------------------------------------------------------------

SHOW_FROM = {"careful": "likely", "balanced": "likely", "sensitive": "likely", "very_sensitive": "possible"}
MAX_PATTERNS = 12
MAX_PER_KEY = 2


def select(instances: Sequence[Mapping], sensitivity: str, max_total: int = MAX_PATTERNS, max_per_key: int = MAX_PER_KEY) -> list[dict]:
    """Only the instances at or above the confidence the sensitivity shows ('likely' and 'clear'; 'possible' too when very sensitive), at most `max_per_key` of one kind and `max_total` overall, strongest first."""
    floor = ORDER[SHOW_FROM.get(sensitivity, "likely")]
    keep = [dict(i) for i in instances if ORDER[i["confidence"]] >= floor]
    keep.sort(key=lambda f: (-ORDER[f["confidence"]], -f["strength"], FIRST.get(f["key"], 2), f["span"][0], f["key"]))          # what to keep when there is not room: the surer ones first
    per: Counter = Counter(); out: list[dict] = []; seen = set()
    if sensitivity == "very_sensitive": max_total += 4
    for rnd in range(max_per_key):                                                       # first one of every kind, then a second of each, so one kind never fills the page
        for f in keep:
            if len(out) >= max_total: break
            sig = (f["key"], tuple(s["excerpt"] for s in f["steps"][:3]))
            if per[f["key"]] != rnd or sig in seen: continue                                 # the same words again (a repeated block in the file) is not a second pattern
            per[f["key"]] += 1; seen.add(sig); out.append(f)
    out.sort(key=lambda f: (-f["strength"], -ORDER[f["confidence"]], FIRST.get(f["key"], 2), f["span"][0], f["key"]))
    return out


def _sane_loop(loop: Mapping | None, events: Sequence[Mapping]) -> dict | None:
    """The loop of a pattern as the page prints it ("Goes round N times, messages A to B"): A must come before B. A loop that starts at the last step (an instance from the AI pass, or an old one) starts at the
    first step instead, and with no stretch of messages at all there is no loop."""
    if not loop: return None
    a, b = loop.get("from_n"), loop.get("to_n")
    if isinstance(a, int) and isinstance(b, int) and a < b: return dict(loop)
    ns = [e["n"] for e in events if e.get("n") is not None]
    return {**loop, "from_n": min(ns)} if ns and isinstance(b, int) and min(ns) < b else None


TOXIC_STAGE = 3                      # TEM stage S3 (Toxic) or higher


def toxic_messages(safety: Mapping | None) -> list[int]:
    """The numbers (sorted) of the messages the safety layer reads as Toxic or High Risk, from `result["safety"]` (felixa_safety.analyze_all()["safety"], or the Hermit-merged copy of it). Three sources, all word
    rules or the AI's matches in the same shape: (1) a Toxic match (safety["toxic"]["matches"]); (2) a held High Risk or coercion match (safety["matches"] with held true); (3) a TEM mark (safety["tem"]["matches"]) that is
    counted and High Risk or at stage S3 or higher (a mark of the game guard that is not counted is banter and does not count). None or an unreadable block gives []."""
    ns: set[int] = set()
    if not isinstance(safety, Mapping): return []
    def add(vals: Any) -> None:
        for v in vals or ():
            if isinstance(v, int) and not isinstance(v, bool): ns.add(v)
            elif isinstance(v, str) and v.isdigit(): ns.add(int(v))
    for m in (safety.get("toxic") or {}).get("matches") or []: add(m.get("messages"))
    for m in safety.get("matches") or []:
        if m.get("held"): add(m.get("messages"))
    for m in (safety.get("tem") or {}).get("matches") or []:
        if m.get("counted", True) and (m.get("hr") or (isinstance(m.get("stage"), int) and m["stage"] >= TOXIC_STAGE)): add([m.get("n")])
    return sorted(ns)


def tier_of(span: Mapping | Sequence, toxic_ns: Sequence[int]) -> str:
    """"toxic" when at least one message inside the span of a pattern (from its first to its last step, inclusive) is in `toxic_ns` (sorted, from toxic_messages), else "pre_toxic". `span` is {"from_n", "to_n"} or
    (first, last). A pure function of the pattern's span and the safety result: it reads no wording and makes no model call."""
    a, b = (span.get("from_n"), span.get("to_n")) if isinstance(span, Mapping) else (span[0], span[1])
    if not isinstance(a, int) or not isinstance(b, int) or not toxic_ns: return "pre_toxic"
    j = bisect_left(toxic_ns, a); return "toxic" if j < len(toxic_ns) and toxic_ns[j] <= b else "pre_toxic"


def add_tiers(plist: Sequence[dict], safety: Mapping | None) -> None:
    """Sets p["tier"] on every pattern of the list, in place (see tier_of). Called by pipeline.assemble once the safety result is known."""
    ns = toxic_messages(safety)
    for p in plist: p["tier"] = tier_of(p.get("span") or {}, ns)


def to_api(instances: Sequence[Mapping], focus_ids: Sequence[str] = (), evidence_max: int = 12, safety: Mapping | None = None) -> tuple[list[dict], list[dict]]:
    """(RESULT.patterns, RESULT.pattern_map). Ids are p1, p2 ... in order of strength. Every pattern has a `tier` ("toxic" or "pre_toxic", see tier_of): from `safety` when it is given, else "pre_toxic"
    until pipeline.assemble sets it (the safety layer runs after the patterns are built)."""
    out: list[dict] = []; pmap: list[dict] = []; focus = set(focus_ids); used: set[str] = set(); tox_ns = toxic_messages(safety)
    for k, f in enumerate(instances, 1):
        lib = patterns.BY_KEY[f["key"]]; pid = f"p{k}"
        ev = []
        shown = {s["n"] for s in f["steps"] if s["n"] is not None}
        pool = [e for e in f["events"] if e["n"] is not None]
        if len(pool) > evidence_max:                                                    # the steps on the diagram first, then the most telling messages and an even spread of the rest, in message order
            first = [e for e in pool if e["n"] in shown][:evidence_max]; rest = [e for e in pool if e["n"] not in shown]
            pool = sorted(first + _choose(rest, evidence_max - len(first)), key=lambda e: e["n"])
        have: set[int] = set()
        for e in pool:
            if e["n"] in have: continue                                                  # one message that plays two steps is one piece of evidence
            have.add(e["n"]); ev.append({"n": e["n"], "who": e["who"], "role": e["role"], "excerpt": e["excerpt"]})
        uid = f"{f['key']}-{f['span'][0]}"
        if uid in used: uid += f"-{f['span'][1]}"
        used.add(uid)
        out.append({"id": pid, "uid": uid, "key": f["key"], "name": lib["name"], "definition": lib["definition"], "confidence": f["confidence"], "strength": f["strength"],
                    "roles": dict(f["roles"]), "role_labels": {r["key"]: r["label"] for r in lib["roles"]},
                    "mechanism": {"steps": [{"role": s["role"], "who": s["who"], "n": s["n"], "excerpt": s["excerpt"], "what_happens": s["what_happens"], "step": s["step"], "label": patterns.step_label(f["key"], s["step"]), "type": patterns.step_type(f["key"], s["step"])} for s in f["steps"]],
                                  "loop": _sane_loop(f["loop"], f["events"]), "generic_steps": list(lib["mechanism"])},
                    "function": lib["function"], "why_confusing": lib["why_confusing"], "alternatives": list(lib["alternatives"]), "what_to_check": list(lib["what_to_check"]),
                    "counter_evidence": [dict(c) for c in f["counter"]], "categories": list(lib["categories"]), "source": f.get("source", "rules"),
                    **({"members": {r: list(v) for r, v in f["members"].items()}} if f.get("members") else {}),          # a group role: everyone who played it (roles[r] is the first)
                    "in_focus": (not focus) or bool(set(lib["categories"]) & focus), "evidence": ev[:evidence_max], "span": {"from_n": f["span"][0], "to_n": f["span"][1]}, "repeats": f["repeats"], "reads": f.get("reads"),
                    "tier": tier_of(f["span"], tox_ns)})
        pmap.append({"pattern_id": pid, "key": f["key"], "from_n": f["span"][0], "to_n": f["span"][1], "strength": f["strength"]})
    return out, pmap
