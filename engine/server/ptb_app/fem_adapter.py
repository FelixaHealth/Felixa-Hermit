"""PTB's side of FEM (docs/ESCALATION_MODEL_SPEC.md, section 12, phase 1). It turns what PTB already reads into the candidates felixa_fem checks:
  - the word rules of escalation_adapter (insults, ultimatums, dismissals, calls to exclude, refusals, apologies)
  - the engine's flags (a behaviour becomes an ESC code)
  - two small new word rules: sign 2 (the issue spreads) and sign 5 (contempt)
They only propose. felixa_fem decides. Words never decide alone: with too little timing or reply-link data the answer is "not read". Nothing here edits the Core or escalation_adapter; it only calls them.
Not carried over from the Core's run(): the strict softening of whole chats and the relaxed level's extra leniency (_relax); the word rules and flags get the banter level as they do in the Core, nothing more."""
from __future__ import annotations
import re
from typing import Any, Mapping, Sequence

from . import escalation_adapter as ea
from . import felixa_fem
from .felixa_fem import tension as _tension          # noqa: F401  (makes felixa_fem.tension available)
from .felixa_fem import banter as banter_rules, gaming, model_v2, profiles as felixa_fem_profiles, refusals

WITHHELD = ea.WITHHELD
_rx = ea._rx

# Sign 2, the issue spreads (spec 3.1). (a) a sweeping word about the person, (b) an old matter, (c) a second complaint. The message must also be aimed at someone ("you").
SWEEPING = _rx(r"you(?:'?re| are)? (?:always|never)", r"every (?:single )?time", r"as usual", r"once again", r"yet again", r"you (?:always|never)", r"(?:always|never) (?:the same|the same thing)")
OLD_MATTER = _rx(r"last (?:week|month|year|time)", r"remember when", r"you also", r"the other day", r"back when you", r"(?:and )?that time (?:you|when you)")
SECOND_COMPLAINT = _rx(r"and another thing", r"on top of that", r"while we'?re at it", r"and don'?t get me started on")
YOU = re.compile(r"(?<![a-z])(?:you|your|yours|you're|youre|u|ur)(?![a-z])", re.I)
# Sign 5, contempt (spec 3.1): a sneer or put-down. Narrow on purpose; warm or grateful messages and laughter excuse it (the stance rule of the Core's word rules).
CONTEMPT = _rx(r"(?:oh|well|wow|gee),? (?:so|very|really|real) (?:helpful|smart|clever|mature|brilliant|original|impressive)(?=\W*$)", r"nice (?:try|one),? (?:genius|einstein|sherlock|champ|buddy)", r"sure,? (?:genius|einstein|sherlock|buddy)",
               r"cry (?:harder|me a river)", r"slow clap", r"(?:oh )?(?:wow|gee),? (?:what )?a (?:genius|mastermind)(?=\W*$)", r"(?:go|run) (?:cry|tell mommy)", r"yeah,? right,? (?:genius|buddy|champ)")


def fem_messages(prepared: Sequence[Mapping]) -> list[dict]:
    """The messages of a run as felixa_fem takes them. A message set aside by the hand-off screen goes in as "[message withheld]"; a pasted block, a contact line and a sung or list block go in with no text."""
    out = []
    for m in prepared:
        readable = not (m.get("hand") or m.get("contact") or m.get("pasted") or m.get("block"))
        out.append({"n": m["i"], "message_id": m.get("src_id") or f"M{m['i']}", "speaker": m["label"], "text": m["text"] if readable else (WITHHELD if m.get("hand") else ""),
                    "t": m.get("t"), "thread_id": m.get("thread"), "reply_to": m.get("reply_to"), "_readable": readable, "_held": bool(m.get("hand"))})
    return out


def _target_of(msgs: Sequence[Mapping], i: int, ids: Mapping[str, int]):
    m = msgs[i]
    if m.get("reply_to") in ids and msgs[ids[m["reply_to"]]]["speaker"] != m["speaker"]: return msgs[ids[m["reply_to"]]]["speaker"]
    for p in reversed(msgs[:i]):
        if p["speaker"] != m["speaker"]: return p["speaker"]
    return None


def contempt_candidates(msgs: Sequence[Mapping]) -> list[dict]:
    """Sign 5. A sneer is a mild provocation (strength 1) aimed at the person it answers."""
    out = []
    for m in msgs:
        if not m.get("_readable") or m.get("_held"): continue
        text = str(m["text"]).replace("’", "'"); h = ea._hit(CONTEMPT, text)
        if h: out.append({"n": m["n"], "codes": ["ESC-03"], "signs": [5], "strength": 1, "span": h, "stance": ea._stance(text, h, humour=True, grateful=True), "source": "rules", "source_ref": "contempt (sign 5)"})
    return out


def spread_candidates(msgs: Sequence[Mapping], known: Sequence[Mapping], start: int = 0) -> list[dict]:
    """Sign 2. Only inside a hostile exchange: an earlier endorsed harmful message (from the other rules, not from this one) must exist between this message's writer and the person it answers, in either direction. The first message of an exchange cannot be sign 2.
    Strength 1; 2 when a personal attack is in the same message."""
    ids = {m["message_id"]: i for i, m in enumerate(msgs) if m.get("message_id")}
    harm_by_n: dict[int, list] = {}
    for c in known:
        if c.get("stance") == "endorsed" and any(x not in ("BND", "ESC-14") for x in c.get("codes") or ()): harm_by_n.setdefault(c["n"], []).append(c)
    out = []
    for i, m in enumerate(msgs):
        if i == 0 or not m.get("_readable") or m.get("_held"): continue
        text = str(m["text"]).replace("’", "'")
        if not YOU.search(text): continue
        h = ea._hit(SWEEPING, text) or ea._hit(OLD_MATTER, text) or ea._hit(SECOND_COMPLAINT, text)
        if not h: continue
        target = _target_of(msgs, i, ids)
        if target is None: continue
        pair = {m["speaker"], target}
        hostile = [p for p in msgs[:i] if p["n"] in harm_by_n and p["speaker"] in pair]
        if not hostile: continue
        attack = any(c["codes"] == ["ESC-02"] for c in harm_by_n.get(m["n"], ()))
        out.append({"n": m["n"], "codes": [], "signs": [2], "strength": 2 if attack else 1, "target": target, "span": h, "stance": ea._stance(text, h, humour=True, fond=True, grateful=True), "source": "rules", "source_ref": "issue spreads (sign 2)"})
    return out


def _not_at_oneself(cands: Sequence[Mapping], authors: Mapping[int, str], held: set) -> list[dict]:
    """A flag that lists only its target's own messages keeps them (it may be what they fired back), with no target named, so the checker finds it as for any message: nobody attacks themselves."""
    return [{**c, "target": None} if c.get("target") is not None and authors.get(c["n"]) == c["target"] else c for c in cands if c["n"] not in held]


def candidates_for(msgs: Sequence[Mapping], flags: Sequence[Mapping] = (), banter: str = "standard") -> list[dict]:
    """All candidates the app can propose for these messages (fem_messages' output): word rules, flags, sign 2, sign 5."""
    level = ea.level_of(banter); cands: list[dict] = []
    for m in msgs:
        if m.get("_readable") and not m.get("_held"): cands.extend(ea.rule_candidates({"n": m["n"], "text": m["text"]}, level))
    authors = {m["n"]: m["speaker"] for m in msgs}; texts = {m["n"]: m["text"] for m in msgs}; held = {m["n"] for m in msgs if m.get("_held")}
    labels = {m["speaker"]: m["speaker"] for m in msgs}
    cands.extend(_not_at_oneself(ea.flag_candidates(flags, labels, authors, texts, level), authors, held))
    cands.extend(contempt_candidates(msgs))
    cands.extend(spread_candidates(msgs, cands))
    return cands


def agree_readers(lists: Sequence[Sequence[Mapping]]) -> list[dict]:
    """Findings of several AI readers (each a list of candidates) combined so that a false alarm needs all of them to be wrong at once. A harm is kept for a message only when EVERY reader proposed a harm for it; it is kept at the mildest of them
    (the lower strength and its code; a target only if they agree on it; endorsed only if all say endorsed). A refusal or stop request and a repair (they raise no stage) are kept when any reader proposed them. One reader on its own gives its findings unchanged."""
    if len(lists) == 1: return [dict(c) for c in lists[0]]
    is_h = lambda c: any(x not in ("BND", "ESC-14") for x in c.get("codes") or ())
    out: list[dict] = []; by_reader = [{} for _ in lists]
    for k, lst in enumerate(lists):
        for c in lst: by_reader[k].setdefault(c["n"], []).append(c)
    for n in sorted(set().union(*[set(d) for d in by_reader])):
        harm = [[c for c in d.get(n, []) if is_h(c)] for d in by_reader]
        if all(harm):
            pick = [min(h, key=lambda c: int(c.get("intensity") or 0)) for h in harm]; low = min(pick, key=lambda c: int(c.get("intensity") or 0)); targets = {c.get("target") for c in pick}
            out.append({**low, "target": targets.pop() if len(targets) == 1 else None, "stance": "endorsed" if all(c.get("stance") == "endorsed" for c in pick) else next(c["stance"] for c in pick if c.get("stance") != "endorsed"), "source": "ai", "source_ref": f"agreed by {len(lists)} readers"})
        if all(harm) and all(any("ESC-02" in (c.get("codes") or ()) for c in h) for h in harm):
            top = out[-1]; top["codes"] = ["ESC-02"]; top["intensity"] = max(2, int(top.get("intensity") or 0)); top["source_ref"] = f"personal attack seen by {len(lists)} readers"          # each reader gives a personal attack a strength of 1 as a rule (the code says "explicit personal attack", the number says "mild"); two readers seeing the same one is the evidence that it is a clear one
        for d in by_reader:
            for c in d.get(n, []):
                if not is_h(c): out.append(c); break
            else: continue
            break
    return out


def guard_ai(extra: Sequence[Mapping], msgs: Sequence[Mapping]) -> list[dict]:
    """The checker's own stance rule on what an AI reader proposes: a harm proposed as "endorsed" for a message with laughter or a fond word in it is banter ("humour"), as the word rules read it (escalation_adapter._stance). An AI reader marked friendly teasing
    with laughs and emojis as attacks (seen on the benchmark); the same words read by the word rules were never counted. A quote, a report or a denial the reader found is kept as it said."""
    text = {m["n"]: str(m["text"]) for m in msgs}; out = []
    for c in extra:
        c = dict(c)
        if c.get("source") == "ai" and c.get("stance") == "endorsed" and any(x not in ("BND", "ESC-14") for x in c.get("codes") or ()) and c.get("n") in text:
            t = text[c["n"]]
            if ea._stance(t, (0, len(t)), humour=True, fond=True) == "humour": c["stance"] = "humour"; c["source_ref"] = "window, laughter or a fond word in the message"
        if c.get("source") == "ai" and int(c.get("intensity") or 0) <= 1 and len(c.get("codes") or ()) == 1 and c["codes"][0] in ea.SOFTENED:
            c["codes"] = [ea.SOFTENED[c["codes"][0]]]; c["source_ref"] = "window, mild: softened to a provocation"          # the reader's own scale: strength 1 is a mild dig; a personal attack, ridicule or punishment is at least 2. The Core's strict level makes the same step
        out.append(c)
    return out


def _pressure_flags_by_label(flags: Sequence[Mapping], prepared: Sequence[Mapping]) -> list[Mapping]:
    """The engine's pressure flags (ESC-04: F02, F03, F04, K01) name their target by the speaker's own name, and the candidates are made with the run's pseudonyms (P1, P2 ...), so the target was lost and the flag listed the target's own
    messages as pressure (case 9: the person who refused was marked). With the option `who_presses` the target is given as its pseudonym, so flag_candidates leaves the target's own messages out."""
    names = {m.get("speaker"): m["label"] for m in prepared if m.get("speaker")}; labels = set(names.values()); out: list[Mapping] = []
    for f in flags:
        t = f.get("target")
        if ea.FLAG_TO_ESC.get(str((f.get("behaviour") or {}).get("id"))) == "ESC-04" and isinstance(t, str) and t not in labels and t in names: f = {**f, "target": names[t]}
        out.append(f)
    return out


def _flags_by_pseudonym(flags: Sequence[Mapping], names: Mapping[str, str]) -> list[Mapping]:
    """A flag names its target by the speaker's own name, and the candidates use the run's pseudonyms (P1, P2 ...). With the target named by its pseudonym, flag_candidates leaves the target's own message out of the harm when
    the flag lists another writer's message too, and the event points at the person the flag names. The pressure flags (ESC-04) follow the engine option `who_presses` (_pressure_flags_by_label) and are left as they are here."""
    out: list[Mapping] = []
    for f in flags:
        t = f.get("target")
        if ea.FLAG_TO_ESC.get(str((f.get("behaviour") or {}).get("id"))) != "ESC-04" and isinstance(t, str) and t not in names.values() and t in names: f = {**f, "target": names[t]}
        out.append(f)
    return out


def _not_read(reader: Mapping) -> dict:
    """The answer when the AI was asked and read nothing: never a stage from the words alone, and never "calm"."""
    why = ", ".join(sorted(set(str(x) for x in reader.get("reasons") or [])) or ["no answer"])
    return {"engine": "felixa_fem", "phase": 2, "status": "failed", "reader": dict(reader), "reader_failed": True,
            "reason": "The AI did not read this chat (" + why + "). This is not \"calm\": there is no reading.", "exchange_results": [], "events": [], "predicates": [], "marks": [], "notes": [], "held_for_review": []}


def run(prepared: Sequence[Mapping], flags: Sequence[Mapping] = (), profile: Any = None, banter: str = "standard", phase: int = 1, extra: Sequence[Mapping] = (), reader: Mapping | None = None, order_fallback: bool = True) -> dict:
    """FEM phase 1 (phase=2: with predicates, stages, marks) for the messages of a run (pipeline.prepare's messages) and the engine's flags. `extra`: more candidates (an AI reader's, already shaped; felixa_fem's checker checks them like all others).
    `order_fallback` (on by default; the owner decided on 2026-11-14 that FEM always reads): a chat with too few times and reply links is read from words and message order only (loud track; quiet track off) and says so. False restores the gate of the spec (answer "not read"), used by tests and old evaluations.
    `reader`: what the AI reader did (its model and how many messages it read). If it was asked and not one window worked, the answer is "not read" (never calm): the reading was meant to include the AI and does not."""
    msgs = fem_messages(prepared); held = {m["n"] for m in msgs if m["_held"]}
    who_presses = bool(reader and reader.get("who_presses"))                                                # the engine option `who_presses` (OFF by default): pressure is by the person who asks again after a no
    if who_presses: flags = _pressure_flags_by_label(flags, prepared)
    flags = _flags_by_pseudonym(flags, {m.get("speaker"): m["label"] for m in prepared if m.get("speaker")})
    ai = reader is not None                                                                                 # an AI read the chat (or was asked to): the word rules have no say in what is found
    if ai and reader.get("windows") and reader.get("failed_windows") == reader.get("windows"): return _not_read(reader)
    if ai:
        authors = {m["n"]: m["speaker"] for m in msgs}; texts = {m["n"]: m["text"] for m in msgs}; labels = {m["speaker"]: m["speaker"] for m in msgs}
        cands = _not_at_oneself(ea.flag_candidates(flags, labels, authors, texts, ea.level_of(banter)), authors, held)          # the engine's patterns, from the cues the AI read
    else: cands = candidates_for(msgs, flags, banter)
    cands += [c for c in guard_ai(extra, msgs) if c.get("n") not in held]
    plain = [{"n": m["n"], "speaker": m["speaker"], "text": m["text"] if not m["_held"] else ""} for m in msgs]
    v2_parts = tuple(reader.get("model_v2_parts") or ()) if reader and reader.get("model_v2") else ()                        # the engine option `model_v2` (OFF by default): the parts that are on
    if "pursuit" in v2_parts: cands = cands + [c for c in model_v2.pursuit_candidates(plain) if c["n"] not in held]          # asking again after a no, a request for space or a stated need for time is pressure (I, the freedom kind)
    if who_presses: cands = refusals.guard_pressure(cands, plain)
    if reader and reader.get("banter_guard"): cands = banter_rules.guard_banter(cands, plain)                  # the engine option `banter_guard` (OFF by default): friendly banter is not counted, whatever carried it (word rules, flags or the AI)
    cands = gaming.guard(cands, msgs, felixa_fem_profiles.get(profile)[0])          # in-game talk is banter in a gaming setting (gaming.py); nothing else changes
    res = (felixa_fem.analyze if phase == 2 else felixa_fem.analyze_phase1)([{k: v for k, v in m.items() if not k.startswith("_")} for m in msgs], cands, profile, **({"order_fallback": True} if order_fallback else {}), **({"hold_threats": True} if phase == 2 and "threat" in v2_parts else {}))
    held_l = sorted(held)
    for e in res["events"]:
        if e["n"] in held: e["quote"] = WITHHELD
    res["held_for_review"] = held_l          # words about danger: set aside for a person, never read by this finder
    if reader is not None:
        res["reader"] = dict(reader)
    if ai and reader.get("failed_windows"):
        res["notes"] = list(res.get("notes") or []) + [f"The AI read {reader.get('messages_read', 0)} of {reader.get('messages_total', len(prepared))} messages. The others are not counted, which does not mean they are calm."]
    return res


class Live:
    """Real-time reading for the app: `add(prepared_message, flags)` with one message of a run at a time (pipeline.prepare's shape) returns felixa_fem's snapshot for it (stage now, marks that are new, the points of the exchange).
    The word rules look at the new message only (their result for a message never changes later); the engine's flags, if given, are replaced as a whole each time because the engine may revise them."""
    def __init__(self, profile: Any = None, banter: str = "standard"):
        self.reader = felixa_fem.LiveReader(profile, order_fallback=True); self.level = ea.level_of(banter); self.msgs: list[dict] = []; self.names: dict[str, str] = {}; self.word: list[dict] = []; self.flag: list[dict] = []; self._sent = 0

    def add(self, prepared_message: Mapping, flags: Sequence[Mapping] | None = None) -> dict:
        m = fem_messages([prepared_message])[0]; self.msgs.append(m); i = len(self.msgs) - 1
        if prepared_message.get("speaker"): self.names[prepared_message["speaker"]] = prepared_message["label"]
        if m["_readable"] and not m["_held"]: self.word.extend(ea.rule_candidates({"n": m["n"], "text": m["text"]}, self.level))
        self.word.extend(contempt_candidates(self.msgs[i:]))
        self.word.extend(spread_candidates(self.msgs, self.word + self.flag, start=i))
        if flags is not None:
            held = {x["n"] for x in self.msgs if x["_held"]}; authors = {x["n"]: x["speaker"] for x in self.msgs}; texts = {x["n"]: x["text"] for x in self.msgs}
            flags = _flags_by_pseudonym(flags, self.names)
            self.flag = _not_at_oneself(ea.flag_candidates(flags, {x["speaker"]: x["speaker"] for x in self.msgs}, authors, texts, self.level), authors, held)
        clean = {k: v for k, v in m.items() if not k.startswith("_")}
        self.reader.messages.append(clean); self.reader.candidates = self.word + self.flag
        snap = self.reader.snapshot(); snap["held_for_review"] = sorted(x["n"] for x in self.msgs if x["_held"]); return snap


def is_banter(text: str) -> bool:
    """The checker's stance rule for an AI's harm proposals (guard_ai): laughter or a fond word in the message makes a sneer friendly banter. The tension rule uses it to drop a sarcasm signal (TS-03) on banter."""
    return ea._stance(text, (0, len(text)), humour=True, fond=True) == "humour"


def apply_tension(fem: dict, prepared: Sequence[Mapping], proposals: Sequence[Mapping], read: Sequence[int] | None = None, use_actions: bool = True, indicators: Sequence[str] | None = None, fixes: bool = False, model_v2_parts: Sequence[str] = ()) -> dict:
    """The tension layer's T rule (felixa_fem/tension.py) over a FEM result of this run, in place: the tense tags the AI proposed and (use_actions) the action indicators the word rules read (felixa_fem/actions.py). Only the T mark moves; `fem["tension"]` says what was done.
    `model_v2_parts` (engine option `model_v2`, OFF by default): "delay" carries tension over any gap (the delay rule of the finalised model); "pursuit" adds the repetition and check-in indicators (TA-10, TA-11) when the chat is a pair and no indicator list was chosen."""
    if "pursuit" in model_v2_parts and indicators is None and len({m["label"] for m in prepared}) == 2: indicators = [*felixa_fem.actions.DEFAULT_OPTIONS, "TA-10", "TA-11"]
    return felixa_fem.tension.apply(fem, fem_messages(prepared), proposals, read, is_banter, use_actions, indicators, fixes, "delay" in model_v2_parts)


def quiet_forms(fem: Mapping, prepared: Sequence[Mapping]) -> dict:
    """The four forms of quiet behaviour (exclusion, withdrawal, push and pull, calming pause), on for every AI reading. It reads reply behaviour and changes no stage, mark or flag.
    Only a repeated pattern (level 2 or more) read from reply behaviour is kept: a single hint, a calming pause and an exclusion guessed from who is named in words are left out."""
    got = model_v2.quiet_read(fem, fem_messages(prepared), {m["label"]: m.get("speaker") for m in prepared})
    keep = [f for f in got.get("findings") or [] if f["level"] >= 2 and f.get("basis") != "words"]
    return {"status": got["status"], "findings": keep}


def apply_model_v2(fem: dict, prepared: Sequence[Mapping], parts: Sequence[str]) -> dict:
    """The engine option `model_v2` (felixa_fem/model_v2.py): writes `fem["model_v2"]` (the kind of I, held threats, the delay and pursuit findings and the quiet track in its four forms) after the tension layer, if it ran. Never raises."""
    msgs = fem_messages(prepared); names = {m["label"]: m.get("speaker") for m in prepared}
    return model_v2.apply(fem, msgs, parts, names, [c["n"] for c in model_v2.pursuit_candidates([{"n": m["n"], "speaker": m["speaker"], "text": m["text"] if not m["_held"] else ""} for m in msgs])] if "pursuit" in parts else ())


def parse_reader_output(text: str) -> list[dict] | None:
    """The answer of an AI reader (the JSON the training examples teach: {"findings": [...]}) as FEM candidates, source "ai". None means the answer could not be used: the caller must then say "reader failed / not read", never "calm".
    Anything outside the fixed vocabulary is dropped here and again by the checker: only signs 2, 3, 5, 6, repair and stop (BND) are taken, and a message number the chat does not have is dropped by the checker."""
    import json as _json
    try:
        data = _json.loads(text)
        items = data["findings"]
        if not isinstance(items, list): return None
    except (ValueError, KeyError, TypeError): return None
    out = []
    for f in items:
        if not isinstance(f, Mapping) or not isinstance(f.get("n"), int) or isinstance(f.get("n"), bool): continue
        signs = [x for x in (f.get("signs") or []) if x in (2, 3, 5, 6, "2", "3", "5", "6", "repair")]
        stop = "stop" in (f.get("signs") or [])
        direct = [int(x) if str(x).isdigit() else x for x in signs]
        if not direct and not stop: continue
        st = f.get("stance") if isinstance(f.get("stance"), str) else "unknown"
        s = f.get("strength"); s = s if isinstance(s, int) and not isinstance(s, bool) else 0
        out.append({"n": f["n"], "codes": ["BND"] if stop else [], "signs": direct, "strength": max(0, min(3, s)), "target": f.get("target") if isinstance(f.get("target"), str) else None, "stance": st, "source": "ai"})
    return out


# Which FEM profile (spec section 2) a run uses. The app's context decides unless the person chose one in the FEM tab. Only the gaming area of an Online community maps to "Gaming and adults"; every other context uses General.
# Kids is never guessed (the app does not know anyone's age): it is used only when the person picks it. A profile moves thresholds and baselines, never what a sign means, and never the High Risk lane.
PROFILE_CHOICES = ("general", "gaming_adults", "gaming_shooter", "gaming_team", "gaming_casual", "kids")          # the game categories are picked by the person; the context only ever suggests Gaming and adults
PROFILE_OF_AREA = {("online_community", "gaming"): "gaming_adults"}


def choose_profile(context: Mapping | None, chosen: str | None = None) -> tuple[str, str]:
    """(profile key, why): why is "chosen" (the person picked it), "context" (the context and area decided) or "default" (General, nothing more specific applies)."""
    if chosen in PROFILE_CHOICES: return chosen, "chosen"
    ctx = context if isinstance(context, Mapping) else {}; key = str(ctx.get("key") or ""); areas = ctx.get("areas") or []
    labels = {str(a).strip().lower() for a in areas} if isinstance(areas, (list, tuple)) else set()
    for (c, area), prof in PROFILE_OF_AREA.items():
        if key == c and any(area in x.replace(" ", "_") for x in labels): return prof, "context"
    return "general", "default"


def with_profile(run_fn, prepared, flags, context, chosen, banter, reader, order_fallback) -> dict:
    """Runs FEM with the profile the context or the person chose, and says which one and why in the answer (`profile_source`, `context_key`)."""
    prof, why = choose_profile(context, chosen)
    out = run_fn(prepared, flags, prof, banter, reader, order_fallback)
    if isinstance(out, dict): out["profile_source"] = why; out["context_key"] = (context or {}).get("key") if isinstance(context, Mapping) else None
    return out


def run_safe(prepared: Sequence[Mapping], flags: Sequence[Mapping] = (), profile: Any = None, banter: str = "standard", reader: Mapping | None = None, order_fallback: bool = True) -> dict:
    """FEM phase 2 for the app. It never raises: any failure ends in an answer that says FEM could not read the chat (never "calm"), and the log holds the error type, never text.
    `reader`: {"model": an Ollama model of this computer}: the AI reader (fem_reader.py) reads first and its findings go to the checker with the word rules. If the reader does not work for any window the answer is "not read"."""
    try:
        extra: list = []; info = None
        if reader and reader.get("candidates") is not None:                                                  # an AI reader that already read (Hermit): its candidates are used as they are, nothing is asked again
            extra = list(reader["candidates"]); info = {k: v for k, v in reader.items() if k != "candidates"}
        elif reader and reader.get("model"):
            import asyncio
            from . import fem_reader
            try: got = asyncio.run(fem_reader.read(prepared, str(reader["model"]))); extra = got.pop("candidates"); info = got
            except Exception as e:                                                                          # noqa: BLE001
                import logging
                logging.getLogger("ptb.fem").error("fem reader failed: %s", type(e).__name__)
                info = {"model": str(reader["model"]), "windows": 1, "failed_windows": 1, "reasons": [type(e).__name__], "messages_total": len(prepared), "messages_read": 0}
        return run(prepared, flags, profile, banter, phase=2, extra=extra, reader=info, order_fallback=order_fallback)
    except Exception as e:                                                                                  # noqa: BLE001
        import logging
        logging.getLogger("ptb.fem").error("fem failed: %s", type(e).__name__)
        return {"engine": "felixa_fem", "phase": 2, "status": "failed", "reason": "FEM could not read this chat. This is not \"calm\": there is no reading.", "exchange_results": [], "events": [], "predicates": [], "marks": [], "notes": [], "analytics": None}
