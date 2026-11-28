"""Community policies matched against what an analysis found (2026-11-26, step 5 of the privacy and offence plan, now used by the app).
`block(result, policy_list)` returns the `policy` block of a result: which findings break which policy. It reads the finished result and nothing else: no model, no network, same result and same list give the same block, and nothing is stored.
FINDINGS are candidates, not offences. Every finding says `confirmed: false`. A person confirms later (offence_policy.to_records); until then nothing is kept.
WHERE THE FINDINGS COME FROM (a message that shows one kind of breach counts once, whatever number of sources saw it; the other sources are listed in `marks`):
  1. High Risk and toxic wording: safety.tem.matches (a High Risk match is hr_safety; every other counted match is toxic_wording)
  2. FEM events: fem.events with an ESC code of MARK_CATEGORY, counted and meant (stance endorsed)
  3. timing marks: fem.timing.markers whose kind is in MARK_CATEGORY (pressure, pestering, over_time, flooding, hr_repeat)
  4. flags: each flag whose behaviour is in FLAG_CATEGORY, one finding for each of the actor's own messages that the flag points to
  5. patterns: each pattern whose key is in PATTERN_CATEGORY, one finding at its first step
A mark that only describes how people talk (NO_CATEGORY, and every flag or pattern not in the tables below) is never a finding: it is counted as `describing` and never matched to a policy.
`strength` is the number the source gave: TEM stage (none for High Risk), FEM event strength, flag risk level, pattern strength. Sources do not share one scale, so compare only inside one source.
The mapping tables are the owner's to confirm (see docs/ENGINEERING_GUIDE.md, Policies)."""
from __future__ import annotations
from typing import Any, Mapping, Optional

from . import offence_policy as OP
from .escalation_adapter import FLAG_TO_ESC

# flag behaviour -> category. Behaviours with an ESC code (escalation_adapter.FLAG_TO_ESC) take the category of that code; the rest are listed here. A behaviour in neither table only describes talk: not a breach.
FLAG_CATEGORY_EXTRA = {
    "K08": "harassment", "B09": "harassment", "M09": "harassment",                                                      # pestering, challenging belonging, pile-on
    "F01": "pressure", "F07": "pressure", "F10": "pressure", "F11": "pressure", "F12": "pressure", "I01": "pressure", "K02": "pressure",
    "M01": "provocation", "M02": "provocation", "M04": "provocation", "M08": "provocation", "B12": "provocation",
    "J08": "retaliation", "D06": "retaliation",                                                                          # a clique used to punish, a hint of payback
    "L04": "threats",                                                                                                    # a threat to document someone as a punishment
}
# pattern key (patterns.KEYS) -> category. A key that is not here only describes how two people talk: not a breach. The test in tests/test_policy_match.py names every key as mapped or as describing only.
PATTERN_CATEGORY = {
    "pressure_loop": "pressure", "asking_after_stepback": "pressure", "guilt_cycle": "pressure", "boundary_testing": "pressure", "silence_pressure": "pressure", "reframe_no": "pressure", "ultimatum_ladder": "pressure", "pressure_to_hostility": "pressure",
    "blame_shifting": "provocation", "tit_for_tat": "provocation", "dissent_shut_down": "provocation", "us_vs_them": "provocation", "contempt_after_question": "provocation",
    "isolation_nudging": "harassment", "criticism_cascade": "harassment", "pile_on": "harassment", "scapegoating": "harassment", "insult_after_missed_promise": "harassment", "debt_then_attack": "harassment",
    "conditional_threat": "threats",
}
PATTERN_DESCRIBING = frozenset({
    "pursue_withdraw", "push_pull", "love_bombing", "intermittent_reward", "future_faking", "moving_goalposts", "side_channel", "insinuation", "hot_cold", "deflect_clarity", "bargaining", "charm_then_ask", "apology_repeat", "probing",
    "failed_repair", "ignored_in_group", "help_unanswered", "mood_spread", "tilt_spiral",
})
_SOURCES = ("tem", "fem", "timing", "flag", "pattern")                      # order of preference when one message has several sources


def flag_category(behaviour_id: str) -> Optional[str]:
    esc = FLAG_TO_ESC.get(behaviour_id)
    if esc is not None: return OP.category_of(esc, False)
    return FLAG_CATEGORY_EXTRA.get(behaviour_id)


def _list(x) -> list: return x if isinstance(x, list) else []
def _d(x) -> Mapping: return x if isinstance(x, Mapping) else {}
def _int(x) -> Optional[int]: return x if isinstance(x, int) and not isinstance(x, bool) else None


def _who_by_message(res: Mapping) -> dict[int, str]:
    """The label of the writer of each message, from the result alone (the engine's own labels first)."""
    who: dict[int, str] = {}
    for r in _list(_d(_d(res.get("fem")).get("behaviour")).get("per_message")):
        n = _int(_d(r).get("n"))
        if n is not None and isinstance(r.get("speaker"), str): who[n] = r["speaker"]
    for pack in ("safety", "conflict"):
        for k, v in _d(_d(res.get(pack)).get("messages")).items():
            try: n = int(k)
            except (TypeError, ValueError): continue
            if n not in who and isinstance(_d(v).get("speaker"), str): who[n] = v["speaker"]
    return who


def findings(res: Mapping) -> tuple[list[dict], int]:
    """(the findings, how many marks only describe). One finding for each message and category; sorted by message number, then category."""
    who = _who_by_message(res); raw: list[tuple[int, str, dict]] = []; describing = 0

    def add(source: str, n, mark: str, cat: Optional[str], person, strength, hr: bool = False):
        nonlocal describing
        n = _int(n)
        if n is None: return
        if cat is None: describing += 1; return
        raw.append((_SOURCES.index(source), cat, {"n": n, "person": person if isinstance(person, str) else who.get(n), "mark": str(mark), "category": cat, "strength": _int(strength), "source": source, "hr": hr}))

    for m in _list(_d(_d(res.get("safety")).get("tem")).get("matches")):
        m = _d(m)
        if m.get("counted") is False and not m.get("hr"): continue
        hr = bool(m.get("hr")); mark = str(m.get("id") or "")
        add("tem", m.get("n"), mark, OP.category_of(mark, hr), who.get(_int(m.get("n"))), None if hr else m.get("stage"), hr)
    for e in _list(_d(res.get("fem")).get("events")):
        e = _d(e)
        if not e.get("counts") or e.get("stance", "endorsed") != "endorsed": continue
        for code in _list(e.get("codes")):
            if isinstance(code, str) and code.startswith("ESC-"): add("fem", e.get("n"), code, OP.category_of(code, False), e.get("speaker") or who.get(_int(e.get("n"))), e.get("strength"))
    for m in _list(_d(_d(res.get("fem")).get("timing")).get("markers")):
        m = _d(m); kind = m.get("kind")
        if kind in OP.MARK_CATEGORY or kind in OP.NO_CATEGORY: add("timing", m.get("n"), kind, OP.category_of(kind, False), m.get("person"), None)
    for f in _list(res.get("flags")):
        f = _d(f); bid = _d(f.get("behaviour")).get("id"); cat = flag_category(bid) if isinstance(bid, str) else None
        actor = f.get("actor"); lvl = _d(f.get("risk")).get("level")
        ns = sorted({_int(_d(x).get("n")) for x in _list(f.get("evidence")) if _d(x).get("who") == actor and _int(_d(x).get("n")) is not None}) or ([_int(f.get("first_n"))] if _int(f.get("first_n")) is not None else [])
        if cat is None: describing += 1; continue
        for n in ns: add("flag", n, bid, cat, who.get(n) or actor, lvl)
    for p in _list(res.get("patterns")):
        p = _d(p); key = p.get("key")
        cat = PATTERN_CATEGORY.get(key)
        if cat is None: describing += 1; continue
        steps = [s for s in _list(_d(p.get("mechanism")).get("steps")) if _int(_d(s).get("n")) is not None]
        first = _d(min(steps, key=lambda s: s["n"])) if steps else {}
        n = _int(first.get("n")) if first else _int(_d(p.get("span")).get("from_n"))
        add("pattern", n, key, cat, who.get(n) or first.get("who"), p.get("strength"))
    raw.sort(key=lambda t: (t[2]["n"], t[1], t[0]))
    out: list[dict] = []; seen: dict[tuple[int, str], dict] = {}
    for _, cat, f in raw:
        k = (f["n"], cat)
        if k in seen:
            if f["mark"] not in seen[k]["marks"]: seen[k]["marks"].append(f["mark"])
            continue
        f = {"id": f"{f['n']}:{cat}", **f, "marks": [f["mark"]], "confirmed": False}; seen[k] = f; out.append(f)
    return out, describing


def block(res: Mapping, pl: Optional[OP.PolicyList] = None) -> dict:
    """The `policy` block of a result for one policy list (default: only the built-in HR-SAFETY). Pure."""
    pl = pl or OP.PolicyList.make("default", [])
    fs, describing = findings(res if isinstance(res, Mapping) else {})
    per = {p.id: [] for p in pl.policies}; matched = 0
    for f in fs:
        ids = pl.broken_by_category(f["category"]); matched += bool(ids)
        for i in ids: per[i].append(f)
    return {"version": pl.version,
            "policies": [{"id": p.id, "categories": sorted(p.categories), "enabled": p.enabled, "builtin": p.builtin, "count": len(per[p.id]), "findings": per[p.id]} for p in pl.policies],
            "findings": len(fs), "matched": matched, "unmatched": len(fs) - matched, "describing": describing,
            "confirmed": 0, "note": "These are candidates. No person has confirmed any of them and nothing is stored."}
