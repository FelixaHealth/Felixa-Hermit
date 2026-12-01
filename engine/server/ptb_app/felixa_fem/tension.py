"""Where T goes when the tension layer is ON (owner decision 2026-12-01; docs/TENSION_SIGNALS.md). A fixed rule, no model call: same input, same output.

The AI only proposes tense signals (tension_ai.py: a message number, one of TS-01 to TS-06, a strength 1 to 3). This rule decides T:
  - T is the first message at stage 1 by the old rule (the T mark FEM already made), OR the trigger message of the first tense signal, whichever is earlier.
  - The trigger message: the first tense signal sits in a message by person B. If a message by a DIFFERENT person A comes within the 3 messages before it, T goes on A's latest message before B's signal that is not itself an attack (stage 0 or 1).
    If B's message is the first message of the chat, or no message by someone else is in those 3 messages, T goes on B's own message.
  - A visible signal is required: no signal, no new T. Nothing else changes: no stage, no I, E, B, no High Risk, no Toxic, no TEM. A threat still does not raise a stage.
  - T never shares a message with I or E and never comes after the first I (the order is T < I <= E < B). When the new place would break the order, the old T stays.
  - Banter: a sarcasm signal (TS-03) on a message that the caller's banter rule (`is_banter`, given in; fem_adapter.apply_tension passes the checker's stance rule: laughter or a fond word) calls friendly banter is not a signal.
The marks keep their shape ({"n", "mark": "T", "track": "loud", "stage": 1, "why"}); a T placed by this rule also says `source: "tension"` and the signals behind it. Pure standard library; it imports nothing from the app (tests/test_felixa_fem.py keeps that)."""
from __future__ import annotations
from typing import Any, Callable, Mapping, Sequence

from . import actions as actions_mod

WITHIN = 3                       # B's signal must come within this many messages after A's message
MIN_STRENGTH = 1                 # a proposal weaker than this is not a signal (the layer already gives 1 to 3)
CODES = ("TS-01", "TS-02", "TS-03", "TS-04", "TS-05", "TS-06")
WHY_NEW = "The first tense signal ({code}, {name}) came in message {sig}{who}; this is the message that set it off."
WHY_OWN = "The first tense signal ({code}, {name}) is in this message{who}; there is no earlier message by someone else within {within} messages to put it on."
NAMES = {"TS-01": "upset or anxious", "TS-02": "irritated", "TS-03": "passive-aggressive", "TS-04": "derailing or dismissive", "TS-05": "self-centred", "TS-06": "confused"}


def usable_signals(proposals: Sequence[Mapping], texts: Mapping[int, str] | None = None, is_banter: Callable[[str], bool] | None = None) -> list[dict]:
    """The proposals that count as tense signals, in message order: a known code, a whole strength of at least MIN_STRENGTH, and (for TS-03 only) not banter by `is_banter(text)`. A rule that raises is no banter rule: the signal stays."""
    out: list[dict] = []
    for p in proposals or ():
        if not isinstance(p, Mapping): continue
        n, code, k = p.get("n"), p.get("code"), p.get("strength")
        if isinstance(n, bool) or not isinstance(n, int) or code not in CODES or isinstance(k, bool) or not isinstance(k, int) or k < MIN_STRENGTH: continue
        if code == "TS-03" and is_banter is not None and texts is not None and isinstance(texts.get(n), str) and _banter(is_banter, texts[n]): continue
        out.append({"n": n, "code": code, "strength": min(3, k)})
    out.sort(key=lambda s: (s["n"], -s["strength"], s["code"]))
    return out


def _banter(rule: Callable[[str], bool], text: str) -> bool:
    try: return bool(rule(text))
    except Exception:                                                                                  # noqa: BLE001
        return False


KIND = {"TS-01": "upset", "TS-02": "irritated", "TS-03": "sarcasm", "TS-04": "dismissive", "TS-05": "self_centred", "TS-06": "confused"}


def t_react(signals: Sequence[Mapping], t_n: int | None) -> list[dict]:
    """T-prime (stored as `T_react`): the per-message tense tags as [{"n", "kind"}], kind in upset, irritated, sarcasm, dismissive, self_centred, confused. Only messages strictly after the T that was placed; none when there is no T. A tag may share a message with I, E or D. One entry for each (message, kind)."""
    if t_n is None: return []
    seen: set = set(); out: list[dict] = []
    for s in signals:
        k = (s["n"], KIND[s["code"]])
        if s["n"] > t_n and k not in seen: seen.add(k); out.append({"n": s["n"], "kind": k[1]})
    return out


TA_NAMES = {"TA-1": "less effort than usual", "TA-3": "more distance", "TA-6": "a limit or a no", "TA-7": "a late reply", "TA-8": "a tense attribute on the sender", "TA-9": "flooding", "TA-10": "repetition", "TA-11": "check-in pings", "TA-12": "a mass mention",
            "TA-15": "a shift in punctuation or capitals", "TA-16": "an emoji or sticker in place of words", "TA-20": "a sign of withdrawal", "TA-23": "reduced reciprocity", "TA-24": "a drop in initiative"}
WHY_ACT = "Action indicator {code} ({name}) on this message, measured against the sender's own usual messages; this is the first message that cools the mood."


def place(speech: Sequence[Mapping], signals: Sequence[Mapping], old_t: int | None, first_i: int | None, stage_after: Mapping[int, int], first_e: int | None = None, first_b: int | None = None, actions: Sequence[Mapping] = ()) -> dict:
    """Decides T for ONE exchange. `speech`: its messages in order, each {"n", "speaker"}; `signals`: usable_signals of the chat (the reactions); `actions`: the action indicators that stand (actions.indicators and actions.stands; TA-8 is not given here: it is the
    sender's own tag and the reaction rule already covers it); `old_t`: the message of the old T mark (None when the exchange never reached stage 1); `first_i`, `first_e`, `first_b`: the messages of the I, E and B marks (None when absent);
    `stage_after`: the stage after each message. T is the earlier of the first clear action indicator and the trigger of the first reaction. Returns {"t": the message T goes on (the old one when nothing changes, None when there is none), "changed": bool,
    "source": "tension" | "old" | None, "via": "reaction" | "action" | None, "signal": the first tense signal or None, "action": the first action indicator or None, "why": plain words, "kept_old": why the old T was kept or None}."""
    keep = {"t": old_t, "changed": False, "source": "old" if old_t is not None else None, "via": None, "signal": None, "action": None, "why": None, "kept_old": None}
    order = [m["n"] for m in speech]; at = {n: k for k, n in enumerate(order)}; who = {m["n"]: m["speaker"] for m in speech}
    mine = [s for s in signals if s["n"] in at]; acts = sorted((a for a in actions if a["n"] in at), key=lambda a: (at[a["n"]], a["code"]))
    if not mine and not acts: return {**keep, "kept_old": "no tense signal and no action indicator in this exchange"}
    later = [x for x in (first_i, first_e, first_b) if x is not None and x in at]
    sig = act = None; cands: list[tuple] = []; why_no: list[str] = []

    def ok(n: int, what: str) -> bool:                                                                    # T never shares a message with I, E or B and comes before all of them
        if n in later: why_no.append(f"the place for T ({what}) is an I, E or B message: T never shares a message with them"); return False
        if any(at[n] >= at[x] for x in later): why_no.append(f"T ({what}) would not come before I, E and B"); return False
        return True
    if mine:
        first = min(mine, key=lambda s: (at[s["n"]], -s["strength"], s["code"])); k = at[first["n"]]; b = who[first["n"]]; sig = {"n": first["n"], "code": first["code"], "strength": first["strength"]}
        if first_i is not None and first_i in at and k > at[first_i]: why_no.append("the first tense signal comes after the first I: it answers an attack, not a build-up")
        else:
            trigger, own = first["n"], True
            for j in range(k - 1, max(-1, k - WITHIN - 1), -1):                                            # A's latest message before B's signal, within WITHIN messages, by a different person, not an attack
                a = order[j]
                if who[a] != b and stage_after.get(a, 0) <= 1 and a not in later: trigger, own = a, False; break
            if ok(trigger, "reaction"): cands.append((at[trigger], trigger, "reaction", (WHY_OWN if own else WHY_NEW).format(code=first["code"], name=NAMES[first["code"]], sig=first["n"], who=f" (by {b})" if b else "", within=WITHIN)))
    if acts:
        a0 = acts[0]; act = {"n": a0["n"], "code": a0["code"]}
        if stage_after.get(a0["n"], 0) <= 1 and ok(a0["n"], "action"): cands.append((at[a0["n"]], a0["n"], "action", WHY_ACT.format(code=a0["code"], name=TA_NAMES.get(a0["code"], a0["code"]))))
    base = {**keep, "signal": sig, "action": act}
    if not cands: return {**base, "kept_old": "; ".join(why_no) or "no place for T"}
    pos, n, via, why = min(cands)
    if old_t is not None and old_t in at and at[old_t] <= pos: return {**base, "kept_old": "the old T (first message at stage 1) is the same or earlier"}
    return {**base, "t": n, "changed": True, "source": "tension", "via": via, "why": why}


def apply(fem: dict, messages: Sequence[Mapping], proposals: Sequence[Mapping], read: Sequence[int] | None = None, is_banter: Callable[[str], bool] | None = None, use_actions: bool = True, options: Sequence[str] | None = None, fixes: bool = False, carry_open: bool = False) -> dict:
    """Puts T where the rule says in a FEM result (felixa_fem.analyze output), in place, and writes `fem["tension"]` (what was done, in plain fields: `placed` for each exchange, `signals`, `actions` (the indicators found: {"n", "code", "kind"?, "stands"}), `t`, `t_react`).
    `messages`: the run's messages as FEM takes them (each {"n", "speaker", "text", "t"}), `proposals`: the tension layer's candidates, `read`: the numbers of the messages the layer read (a message not in it was not read, never calm), `is_banter`: see usable_signals.
    `use_actions` False: the reaction rule only (the first version). `options`: the action indicators switched on (actions.normalise_options; None: the five of spec section 3). `fixes`: the engine option `action_fixes` (OFF by default; see actions.indicators). `carry_open` (engine option `model_v2`, part `delay`; OFF by default): an I, E or B message counts as tension for the delay rule, and once tension is present the exchange stays open until someone answers or the chat ends (actions.indicators). Never raises; a FEM result that was not read is left alone."""
    info: dict = {"on": True, "applied": False, "placed": [], "signals": 0, "read": len(read) if read is not None else None, "t": None, "t_react": [], "actions": [], "actions_not_read": list(actions_mod.NOT_READ), "indicators_on": list(actions_mod.normalise_options(options)), "pressure_after_refusal": []}
    try:
        fem["tension"] = info
        if fem.get("status") != "read" or not fem.get("exchange_results"): info["reason"] = "FEM did not read this chat"; return fem
        texts = {m["n"]: m.get("text") for m in messages}; who = {m["n"]: m.get("speaker") for m in messages}
        sig = usable_signals(proposals, texts, is_banter); info["signals"] = len(sig); done: list = []
        stage = {int(x["n"]): int(x["stage"]) for e in fem["exchange_results"] for x in (e.get("loud") or {}).get("by_message") or []}
        firsts = {name: {m["n"] for m in fem.get("marks", []) if m.get("mark") == name and m.get("track") == "loud"} for name in ("I", "E", "B")}
        late = set().union(*firsts.values()); first_i = min(firsts["I"], default=None)
        attack_ns = {n for n, st in stage.items() if st >= 2} | late | ({n for n in stage if first_i is not None and n >= first_i} if first_i is not None else set())
        tags = {}
        for sg in sig: tags.setdefault(sg["n"], []).append(KIND[sg["code"]])
        bnd = [e["n"] for e in fem.get("events") or [] if e.get("kind") == "boundary" and e.get("evidence", "supported") == "supported"]          # a checked limit (a boundary event never "counts" toward a stage, so counts was always False here and TA-6 could never fire)
        old_ts = [m["n"] for m in fem.get("marks", []) if m.get("mark") == "T" and m.get("track") == "loud"]                  # the T the old rule placed counts as tension present for the delay rule
        found = actions_mod.indicators(list(messages), bnd, tags, attack_ns, is_banter, options, old_ts + (sorted(attack_ns) if carry_open else []), fixes, carry_open, ({e["n"] for e in fem.get("events") or [] if e.get("kind") == "harm" and e.get("counts")} | late) if carry_open else None) if use_actions else []
        if carry_open: info["delay_rule"] = {"carry_open": True}
        if use_actions: info["pressure_after_refusal"] = actions_mod.pressure_after_refusal(list(messages), bnd, attack_ns, is_banter) if set(actions_mod.normalise_options(options)) & {"TA-9", "TA-10", "TA-11", "TA-12"} else []
        stand = [a for a in found if a["code"] != "TA-8" and actions_mod.stands(a, list(messages), None, is_banter, fixes)]
        stand_ids = {(a["n"], a["code"]) for a in stand}
        info["actions"] = [{"n": a["n"], "code": a["code"], "stands": a["code"] == "TA-8" or (a["n"], a["code"]) in stand_ids, **({"kind": tags[a["n"]][0]} if a["code"] == "TA-8" else {})} for a in found]
        for ex in fem["exchange_results"]:
            speech = [{"n": n, "speaker": who.get(n)} for n in ex["ns"] if n in who]
            if not speech: continue
            marks = ex.get("marks") or []; first = lambda name: next((m["n"] for m in marks if m.get("mark") == name and m.get("track") == "loud"), None)
            old_t = first("T"); after = {int(x["n"]): int(x["stage"]) for x in (ex.get("loud") or {}).get("by_message") or []}
            r = place(speech, sig, old_t, first("I"), after, first("E"), first("B"), stand)
            info["placed"].append({"exchange_id": ex["exchange_id"], "old_t": old_t, "t": r["t"], "changed": r["changed"], "via": r["via"], "signal": r["signal"], "action": r["action"], "kept_old": r["kept_old"]})
            if r["changed"]: done.append((ex, r))
        for ex, r in done:                                                                             # the marks are changed after every exchange was decided
            new = {"n": r["t"], "mark": "T", "track": "loud", "stage": 1, "why": r["why"], "source": "tension", "via": r["via"], "signal": r["signal"], "action": r["action"]}
            _swap(ex["marks"], new); _swap(fem.setdefault("marks", []), {**new, "exchange_id": ex["exchange_id"]}, ex["exchange_id"]); info["applied"] = True
        tn = [m["n"] for m in fem.get("marks", []) if m.get("mark") == "T" and m.get("track") == "loud"]; info["t"] = min(tn) if tn else None; info["t_react"] = t_react(sig, info["t"])
        order = {e["exchange_id"]: k for k, e in enumerate(fem["exchange_results"])}
        if info["applied"]: fem["marks"].sort(key=lambda m: (order.get(m.get("exchange_id"), 99), m["n"], _ORDER.index(m["mark"]) if m.get("mark") in _ORDER else 99))
        return fem
    except Exception:                                                                                  # noqa: BLE001
        info["applied"] = False; info["reason"] = "the tension rule failed; the old T may stay"; return fem


_ORDER = ["T", "I", "E", "B", "Q", "G", "HR"]


def _swap(marks: list, new: dict, exchange_id: Any = None) -> None:
    """Takes the old loud T mark (of this exchange, when the list holds several) out and puts the new one in, then puts the marks of the exchange in the order FEM keeps them (by message, then T I E B Q G HR)."""
    marks[:] = [m for m in marks if not (m.get("mark") == "T" and m.get("track") == "loud" and (exchange_id is None or m.get("exchange_id") == exchange_id))]
    marks.append(new)
    if exchange_id is None: marks.sort(key=lambda m: (m["n"], _ORDER.index(m["mark"]) if m.get("mark") in _ORDER else 99))
