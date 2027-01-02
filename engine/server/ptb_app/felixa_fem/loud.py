"""Predicates and the loud track S0 to S4 for ONE exchange (spec sections 5, 6 and the cool-down of 8). Pure rules, no points, so a person can redo every stage by hand.
It works on the checked events (dicts of Event.to_dict) in message order, one message at a time, and keeps a list of "items": one per sign instance (direct signs 2, 3, 5, 6 from the events; derived signs 1, 4, 7, 8 and Faster from the rules below).
Only events that count (meant, supported, with a known target) are used. A refusal or stop request is context. The stage only goes up, except through the cool-down.
Decisions of phase 2 where the spec is silent are in docs/FEM_BUILD_LOG.md."""
from __future__ import annotations
from typing import Sequence

from .profiles import Profile
from .signs import SIGNS

COOL_DOWN = 3                 # messages with no sign after a repair before the stage drops one step (spec 8, provisional)
FREQ_MIN = 3                  # Faster: harmful messages in the last W (spec 5)
FREQ_RISE = 2                 # ... at least this many more than in the W before
MUTUAL_MIN = 2                # Mutual: one side at this strength or more
CAMP_WRITERS = 3              # "several people target one person": this many writers, including the first
SWEAR_REF = "swearing at you"
GROUP_OF = {k: v["group"] for k, v in SIGNS.items() if v["group"]}


def _bnd(e: dict) -> bool: return "BND" in e["codes"]


def _usable(e: dict, profile: Profile, repeat_ns: set, objected) -> str | None:
    """None if the event may be used by the loud track, else why not (profile rules, spec 2)."""
    refs = {s.get("ref") for s in e["sources"]}
    if profile.swearing.startswith("alone") and refs == {SWEAR_REF}: return "swearing alone does not count in this profile"
    if "objects or it repeats" in profile.mild_digs:
        if e["strength"] == 1 and not (objected(e) or e["n"] in repeat_ns or e.get("repeat_of") in repeat_ns): return "a mild dig counts in this profile only if the other objects or it repeats"
    return None


def _stage_of(evs: list, items: list, profile: Profile, objection_or_repeat: bool) -> int:
    if not evs: return 0
    st = 1
    if any(e["strength"] >= 2 and set(e["signs"]) & {3, 5, 6} for e in evs): st = 2
    if st < 2: return st          # S3 builds on S2: it needs a clear attack (strength 2 or more). Mild digs from several people or both ways are friction and a pile of small jabs (S1), as the Core reads two mild taunts both ways and as the labelling guide says (S3 needs a clear attack on at least one side). Found on the held-out chats: five S2 chats read S3 from "more join in" with mild digs only.
    if sum(1 for e in evs if e["strength"] >= 2) < 2: return st          # ... and on a clear attack that is repeated: one clear attack and a few digs is an incident that could have ended there (S2); a second clear attack is what makes it "feed itself". Found on the 100 tuning chats (S3 needs two clear attacks: escalation point 69% to 77%, false alarms 35% to 23% with the stricter reader prompt)
    if len({e["speaker"] for e in evs if e["strength"] >= 2}) < 2: return st          # ... by two different writers: S3 is a conflict that feeds itself, so a clear attack from only one writer, however often repeated, stays S2 (2026-11-22: fewer false S3 and E marks on 244 made-up chats, no loss on the held-out half; accuracy/results_fem_s3_two_writers_2026-11-22.md)
    groups = {it["group"] for it in items}; writers: dict = {}
    for it in items: writers.setdefault(it["key"], set()).update(it["writers"])
    if len(groups) < 2 or not ("two-way" in groups or any(len(w) >= 2 for w in writers.values())): return st
    if "objection or a repeat" in profile.s3_needs and not objection_or_repeat: return st
    st = 3
    by_target: dict = {}
    for e in evs: by_target.setdefault(e["target"], set()).add(e["speaker"])
    camps = any(len(w) >= CAMP_WRITERS for w in by_target.values()) and any("ESC-10" in e["codes"] for e in evs)
    threats = {(e["speaker"], e["target"]) for e in evs if "ESC-06" in e["codes"] or "threat" in e["tags"]}
    both_threats = any((b, a) in threats for a, b in threats)
    pairs7 = {it["pair"] for it in items if it["key"] == 7}; pairs8 = {it["pair"] for it in items if it["key"] == 8}
    if camps or both_threats or (pairs7 & pairs8): st = 4
    return st


def threat_only(e: dict) -> bool:
    """A message whose only act sign comes from a threat of consequence (ESC-06) and nothing else that makes a person the target (no aims-at-the-person, contempt, pressure code or a call to exclude). Used by `hold_threats` (engine option `model_v2`, part `threat`)."""
    codes = set(e.get("codes") or ()) - {"BND", "ESC-14"}
    return codes == {"ESC-06"} and not (set(e.get("signs") or ()) - {6})


def _releases(held: dict, e: dict) -> bool:
    """A threat is no longer alone when a later sign of the later groups shows up with it: the person threatened hits back, another writer joins against the same person, or the writer goes on with another act (an insult, pressure): any counted harm that involves the pair or the same target."""
    return (e["speaker"] == held["target"] and e["target"] == held["speaker"]) or e["target"] == held["target"] or e["speaker"] == held["speaker"]


def run_exchange(ns: Sequence[int], events: Sequence[dict], pos: dict, profile: Profile, repeat_ns: set = frozenset(), hold_threats: bool = False) -> dict:
    """`hold_threats` (engine option `model_v2`, part `threat`; OFF by default and then nothing below differs from before): a threat of consequence (ESC-06) that is the first sign of the exchange does not raise the stage on its own (docs/FEM_THEORETICAL_MODEL.md, section 10).
    It is held and counts, from its own message, as soon as a later sign shows up with it: a hit back, another writer against the same person, another act by the writer, or a threat from the other side."""
    ev = {e["n"]: e for e in events if e["n"] in set(ns)}
    ns = list(ns); nset = set(ns); W = profile.window
    bnd_events = [e for e in ev.values() if _bnd(e) and e["speaker"]]
    def objected(e): return any(b["speaker"] == e["target"] and pos[b["n"]] > pos[e["n"]] for b in bnd_events)
    items: list = []; preds: list = []; excluded: list = []; cooldowns: list = []; marks: list = []
    last_s: dict = {}; attackers: dict = {}; pair_max: dict = {}; mutual_done: set = set(); harm_count: dict = {}; bnds: list = []; harm_flags: list = []
    cur = peak = 0; reset = -1; repaired = False; clean = 0; faster_done = False; entered: set = set()
    series: list = []; signs_at: dict = {}; active_ev: list = []; first_harm = None; repairs: list = []; held: list = []; held_log: list = []

    def add(key, k, n, writers, strength, pair=None):
        items.append({"key": key, "group": GROUP_OF.get(key, "growth") if key != "faster" else "growth", "pos": k, "n": n, "writers": set(writers), "strength": strength, "pair": pair}); signs_at.setdefault(n, []).append(key)
    def pred(pid, sign, n, event_ns, speaker=None, target=None, note=""):
        evs = [ev[x] for x in event_ns if x in ev]
        q = "explicit" if all(x.get("target_basis") in ("named", "reply", None) for x in evs) else "limited"
        preds.append({"id": pid, "sign": sign, "status": "supported", "at_n": n, "event_ns": list(event_ns), "speaker": speaker, "target": target, "target_quality": q, "note": note})

    def count(k, n, e):
        """One counted harm message: its signs, its rise, the writers against one person, hit back, a stop ignored (the body of the loop, unchanged; a held threat is counted later from its own place)."""
        nonlocal first_harm
        x, y, s = e["speaker"], e["target"], e["strength"]
        if first_harm is None: first_harm = n
        active_ev.append((k, e))
        for sg in e["signs"]: add(sg, k, n, {x}, s)
        prev = last_s.get((x, y))
        if prev is not None and s > prev[0]:
            add(1, k, n, {x}, s); pred("rising", 1, n, [prev[1], n], x, y, "A later message of the same speaker at the same target is stronger.")
        if prev is None or s > prev[0]: last_s[(x, y)] = (s, n)
        att = attackers.setdefault(y, {}); fresh = x not in att; att.setdefault(x, n)
        if fresh and len(att) >= 2:
            add(4, k, n, set(att), s); pred("widening", 4, n, list(att.values()), x, y, "Another writer attacks the same person.")
        pair_max[(x, y)] = max(pair_max.get((x, y), 0), s); pr = frozenset((x, y))
        if (y, x) in pair_max and pr not in mutual_done and max(pair_max[(x, y)], pair_max[(y, x)]) >= MUTUAL_MIN:
            mutual_done.add(pr); add(7, k, n, {x, y}, s, pr); pred("mutual", 7, n, [n], x, y, "Both sides attack, one clearly.")
        asked = [b for b in bnds if b[1] == y and b[2] == x]          # stop requests or refusals by the person this message is aimed at, aimed at the writer
        if asked:
            last = asked[-1]
            if any(b[3] > 0 for b in asked): add(8, k, n, {x}, s, pr); pred("boundary", 8, n, [last[0], n], x, y, "Harm goes on after a stop request (the writer had already been hostile to this person).")
            if "ESC-04" in e["codes"]: pred("pressure_loop", 6, n, [last[0], n], x, y, "A demand comes back after a refusal.")
        harm_count[(x, y)] = harm_count.get((x, y), 0) + 1

    for k, n in enumerate(ns):
        e = ev.get(n); added = False; sign_msg = False; released_now = []
        if e and e["kind"] == "repair" and e["counts"]:
            repaired = True; clean = 0; repairs.append(n); marks.append({"n": n, "mark": "G", "track": "loud", "why": "A repair message."})
        elif e and e["kind"] == "harm" and e["counts"]:
            why = _usable(e, profile, set(repeat_ns), objected)
            if why: excluded.append({"n": n, "why": why})
            else:
                sign_msg = added = True
                if hold_threats and threat_only(e) and not items and not active_ev and not any(h["speaker"] == e["target"] and h["target"] == e["speaker"] for h in held):
                    held.append({"k": k, "n": n, "e": e, "speaker": e["speaker"], "target": e["target"]}); held_log.append({"n": n, "speaker": e["speaker"], "target": e["target"], "released_at": None}); sign_msg = added = False
                else:
                    for h in [h for h in held if _releases(h, e)]:                                           # a later sign shows up with a held threat (a hit back, another writer, another act, a threat from the other side): it counts, from its own message
                        held.remove(h); count(h["k"], h["n"], h["e"]); released_now.append(h)
                        for lg in held_log:
                            if lg["n"] == h["n"]: lg["released_at"] = n
                    count(k, n, e)
        if e and _bnd(e) and e["target"]: bnds.append((n, e["speaker"], e["target"], harm_count.get((e["target"], e["speaker"]), 0)))          # (snapshot: harm by the person asked, at the person who asked, before the request)
        harm_flags.append(1 if sign_msg else 0)
        if not faster_done and k + 1 >= 2 * W:
            cnt = sum(harm_flags[k + 1 - W:k + 1]); before = sum(harm_flags[k + 1 - 2 * W:k + 1 - W])
            if cnt >= FREQ_MIN and cnt - before >= FREQ_RISE:
                faster_done = True; add("faster", k, n, set(), 0); pred("faster", None, n, [m for m in ns[k + 1 - W:k + 1] if m in ev and ev[m]["counts"]], note=f"{cnt} harmful messages in {W}, after {before} in the {W} before.")
        if added or items:
            act_items = [i for i in items if i["pos"] > reset]; act_ev = [x for (kk, x) in active_ev if kk > reset]
            orr = any(b["n"] in nset and reset < pos[b["n"]] <= pos[n] for b in bnd_events) or any(r in nset and reset < pos[r] <= pos[n] for r in repeat_ns if r in pos)
            cur = max(cur, _stage_of(act_ev, act_items, profile, orr))
        if not sign_msg and not (e and e["kind"] == "repair" and e["counts"]) and repaired:
            clean += 1
            if clean >= COOL_DOWN and cur > 0:
                cooldowns.append({"n": n, "from": cur, "to": cur - 1, "why": f"{COOL_DOWN} messages with no sign after a repair"}); cur -= 1; reset = k; clean = 0
        elif sign_msg: clean = 0; repaired = False
        peak = max(peak, cur)
        if released_now:                                                                                   # the held threat counts from its own message: the stage of the messages since then is at least what it gave alone (S2)
            first_held = min(h["k"] for h in released_now)
            for x_ in series[first_held:]: x_["stage"] = max(x_["stage"], min(cur, 2))
        for s_, c_ in ((1, "T"), (2, "I"), (3, "E"), (4, "B")):          # one mark per stage: the first message that reaches it (Tension, Incident, Escalation, Breakdown)
            if cur >= s_ and s_ not in entered:
                entered.add(s_); at = min(h["n"] for h in released_now) if (released_now and s_ <= 2) else n          # a stage reached through a held threat starts at the threat
                marks.append({"n": at, "mark": c_, "track": "loud", "stage": s_, "why": f"First message at S{s_} or higher." + (" A threat held until a later sign counted it." if at != n else "")})
        series.append({"n": n, "stage": cur})
    sg = {n: sorted(set(v), key=str) for n, v in signs_at.items()}
    return {"stage": cur, "peak": peak, "stage_by_message": series, "signs_by_message": sg, "predicates": preds, "marks": marks, "excluded": excluded, "cool_downs": cooldowns, "repairs": repairs, **({"held_threats": held_log} if hold_threats else {})}
