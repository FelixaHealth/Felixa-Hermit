"""Felixa De-escalation Model (DEM), v0.1. Design: docs/DEM_DESIGN.md (draft 0.4, decisions of 2026-11-19). Held, unvalidated, never an alert.

DEM describes how a conflict comes down. It is a reader beside FEM and TEM, not a second stage line: it takes their stage line and the calming messages the readers found, and reports levels D0 to D4.
  D0 Quiet     no conflict (FEM stage S1 or lower) or no calming behaviour
  D1 Attempt   a calming message (rung 1 to 4) and no accepted answer yet, no fall
  D2 Easing    an attempt was accepted and the stage fell one
  D3 Calmed    the stage fell two or more, or to S1 or lower, and held HOLD messages
  D4 Resolved  the stage is S1 or lower, it fell, no High Risk message is held in the chat, and there was no more escalation (no hostile message, no rise) for at least RESOLVE_S seconds (5 minutes; owner decision 2026-11-19). Thanks or agreement do not close the case and are not needed (drawn as the mark R)
The five rungs (FBI Behavioral Change Stairway): 1 Listening, 2 Empathy, 3 Repair, 4 Influence, 5 Behaviour change. All five rungs come from the AI reader (dem_ai.py): DEM has no word rules (owner decision, 2026-11-20).
Without message times, D4 falls back to HOLD quiet messages after the fall (resolve_basis "messages").
A repair is judged by the answer of the person it was aimed at within ANSWER messages: accepted (no sign, on topic), rejected (a sign at the repairer) or waiting (no answer). A third person's calming message is judged by the next THIRD_ANSWER messages of either side, and reaches D3 only with HOLD quiet messages; D4 needs the hurt person.
A rise or a hostile message inside the hold is a relapse. A fall with no behaviour before it (FEM's cool-down alone) is flagged and leaves the level where it was. HR is left as it is: DEM shows "last held at n". A chat that ends at S2 or higher gets the end note "ended, still high".
Describes messages, never people: no score per person. No model is called. Output goes in its own key only: no FEM or TEM stage, mark or match is changed."""
from __future__ import annotations

from typing import Mapping, Sequence

DEM_ON = True          # the switch: with it off the pipeline makes no result["dem"]; every other key is identical either way
VERSION = "0.1.0-held-unvalidated"
ANSWER = 3
THIRD_ANSWER = 2
HOLD = 10
RESOLVE_S = 300      # resolved: no more escalation in the event for at least this many seconds (5 minutes)
NAMES = {0: "D0 Quiet", 1: "D1 Attempt", 2: "D2 Easing", 3: "D3 Calmed", 4: "D4 Resolved"}
RUNGS = {1: "Listening", 2: "Empathy", 3: "Repair", 4: "Influence", 5: "Behaviour change"}
END_NOTE = "ended, still high"


def _rungs(m: Mapping) -> set:
    return {int(r) for r in (m.get("rungs") or ()) if int(r) in RUNGS}


def read(messages: Sequence[Mapping], hr_last: int | None = None, hold: int = HOLD, answer: int = ANSWER, resolve_s: int = RESOLVE_S) -> dict | None:
    """messages: in order, each {"n", "speaker", "stage" (0 to 4, the higher of the FEM and TEM stage at that message), "hostile" (the message carries a sign at someone), "target" (optional), "rungs" (a set of 1 to 5), "t" (optional, seconds; with it D4 is counted in minutes, without it in HOLD messages)}.
    hr_last: the last message held for High Risk, or None. None in, None out when there are no messages."""
    ms = [dict(m) for m in messages or ()]
    if not ms: return None
    ms.sort(key=lambda m: m["n"])
    n_at = [m["n"] for m in ms]
    stage = [int(m.get("stage") or 0) for m in ms]
    hostile = [bool(m.get("hostile")) for m in ms]
    rungs = [_rungs(m) for m in ms]
    speaker = [str(m.get("speaker") or "") for m in ms]
    ts = [(float(m["t"]) if m.get("t") is not None else None) for m in ms]

    # who is in the conflict at each point: writers of hostile messages and their targets, up to that message
    parties_at: list[set] = []; parties: set = set()
    for i, m in enumerate(ms):
        if hostile[i]:
            parties.add(speaker[i])
            if m.get("target"): parties.add(str(m["target"]))
        parties_at.append(set(parties))

    attempts: list[dict] = []
    for i, m in enumerate(ms):
        r = rungs[i] & {1, 2, 3, 4}
        if not r or hostile[i] or max(stage[:i + 1]) < 2: continue          # a rung counts only without a sign, and only inside a conflict (S2 or higher)
        third = speaker[i] not in parties_at[i] and bool(parties_at[i])
        tgt = str(m.get("target")) if m.get("target") else None
        a = {"n": m["n"], "i": i, "speaker": speaker[i], "target": tgt, "rungs": sorted(r), "rung": max(r), "kind": "third" if third else "party", "outcome": "waiting", "strong": False, "res_n": None}
        if third:
            nxt = list(range(i + 1, min(i + 1 + THIRD_ANSWER, len(ms))))
            if len(nxt) >= 1:
                a["res_n"] = n_at[nxt[-1]]; a["outcome"] = "rejected" if any(hostile[j] for j in nxt) else "accepted"
        else:
            for j in range(i + 1, min(i + 1 + answer, len(ms))):
                if speaker[j] == speaker[i]: continue
                if tgt and speaker[j] != tgt: continue
                a["res_n"] = n_at[j]
                if hostile[j]: a["outcome"] = "rejected"
                else:
                    a["outcome"] = "accepted"; a["strong"] = bool(rungs[j] & {2, 3, 5})
                break
        attempts.append(a)

    order = [a["rung"] for a in attempts]; seen_listen = False; sbl = False
    for a in attempts:
        if a["rung"] == 4 and not seen_listen: sbl = True
        if a["rung"] in (1, 2, 3): seen_listen = True
    for i, r in enumerate(rungs):
        if 5 in r and not hostile[i] and any(a["i"] < i for a in attempts): order.append(5)

    timeline: list[dict] = []; falls: list[dict] = []; relapses: list[int] = []
    ep_peak = 0; fall_i: int | None = None; quiet = 0; lowest = 99; max_level = 0; resolved_at: int | None = None; first_accept_i: int | None = None; last_esc: int | None = None; timed = False
    for i in range(len(ms)):
        s = stage[i]; prev = stage[i - 1] if i else 0
        if hostile[i] or s > prev: last_esc = i
        if fall_i is not None and (hostile[i] or s > prev):          # a rise or a sign inside the hold: relapse, the episode starts again from here
            relapses.append(n_at[i]); fall_i = None; quiet = 0; ep_peak = s
        if fall_i is None: ep_peak = max(ep_peak, s)
        last_rel = relapses[-1] if relapses else -1
        done = [a for a in attempts if a["i"] <= i and a["n"] > last_rel]
        acc = [a for a in done if a["outcome"] == "accepted" and a["res_n"] is not None and a["res_n"] <= n_at[i]]
        party_acc = [a for a in acc if a["kind"] == "party"]
        if fall_i is None and s < ep_peak and s < prev:
            fall_i = i; quiet = 0
            kind = "cooldown_only" if not done else ("repair" if acc else "unaccepted")
            falls.append({"n": n_at[i], "from": prev, "to": s, "kind": kind})
        elif fall_i is not None and i > fall_i:
            if not hostile[i]: quiet += 1
        lowest = min(lowest, s)
        level = 0
        if ep_peak >= 2 and done: level = 1
        if fall_i is not None and acc and falls and falls[-1]["kind"] == "repair":
            drop = ep_peak - s
            if drop >= 1: level = 2
            if (drop >= 2 or s <= 1) and quiet >= hold: level = 3
            
        if fall_i is not None and ep_peak >= 2 and last_esc is not None and s <= 1 and hr_last is None:          # resolved needs the stage at S1 or lower now, and no High Risk message held anywhere in the chat (owner decision 2026-11-19)          # resolved: no more escalation for RESOLVE_S seconds (or HOLD messages when the chat has no times)
            if ts[i] is not None and ts[last_esc] is not None: ok = ts[i] - ts[last_esc] >= resolve_s; timed = True
            else: ok = quiet >= hold
            if ok: level = 4
        if level >= 2 and first_accept_i is None: first_accept_i = i
        if level == 4 and resolved_at is None: resolved_at = n_at[i]
        max_level = max(max_level, level)
        timeline.append({"n": n_at[i], "level": level, "stage": s})

    peak = max(stage); low = min(stage[stage.index(peak):]) if peak else 0
    ended_high = stage[-1] >= 2
    first_fall = falls[0]["n"] if falls else None
    first_att = next((a["n"] for a in attempts if a["outcome"] == "accepted"), None)
    return {
        "version": VERSION, "status": "read", "held": "held, unvalidated",
        "resolve_basis": "minutes" if timed else "messages", "resolve_seconds": resolve_s, "level": timeline[-1]["level"], "level_name": NAMES[timeline[-1]["level"]], "max_level": max_level, "max_level_name": NAMES[max_level],
        "timeline": timeline,
        "attempts": [{k: v for k, v in a.items() if k != "i"} for a in attempts],
        "counts": {"tried": len(attempts), "accepted": sum(a["outcome"] == "accepted" for a in attempts), "rejected": sum(a["outcome"] == "rejected" for a in attempts), "waiting": sum(a["outcome"] == "waiting" for a in attempts)},
        "falls": falls, "relapses": relapses, "resolved_at": resolved_at,
        "rungs_reached": sorted({r for a in attempts for r in a["rungs"]} | ({5} if 5 in order else set())),
        "peak": peak, "lowest_after_peak": low, "depth": peak - low,
        "speed": (first_fall - first_att) if (first_fall is not None and first_att is not None and first_fall >= first_att) else None,
        "first_try_accepted": bool(attempts) and attempts[0]["outcome"] == "accepted",
        "fall_without_behaviour": any(f["kind"] == "cooldown_only" for f in falls),
        "solution_before_listening": sbl,
        "end_note": END_NOTE if ended_high else None,
        "hr_last_held": hr_last,
    }


def from_results(prepared: Sequence[Mapping], fem: Mapping | None, tem: Mapping | None = None) -> dict | None:
    """DEM from what the app already has: `prepared` (message i and label), result["fem"] and result["safety"]["tem"] (either may be None).
    The calming rungs come from the AI reader only (dem_ai.py, stored in fem["dem_rungs"] as {message number: [rungs]}); DEM has no word rules. Without them DEM says "not read" and never "calm".
    Stage per message is the higher of FEM's loud stage (carried forward between exchanges) and TEM's S2 to S4. A harm event that counts is a sign. FEM and TEM are read only: nothing in them changes."""
    if not DEM_ON or not prepared or not fem or fem.get("status") != "read": return None
    rungs_in = fem.get("dem_rungs")
    if rungs_in is None:
        why = (fem.get("dem_reader") or {}).get("reasons")
        return {"version": VERSION, "status": "not_read", "reason": "DEM reads calming behaviour with the AI reader only. " + ("The AI reader did not work for this chat (" + ", ".join(sorted(set(map(str, why)))) + ")." if why else "Read this chat with the AI reader to get a DEM reading."),
                "note": "This is not \"calm\": there is no DEM reading."}
    ev = {e["n"]: e for e in fem.get("events") or []}
    fem_stage: dict[int, int] = {}
    for x in fem.get("exchange_results") or []:
        for r in (x.get("loud") or {}).get("by_message") or []: fem_stage[int(r["n"])] = int(r["stage"])
    tem_stage = {int(t["n"]): int(t["stage"]) for t in (tem or {}).get("timeline") or []}
    msgs: list[dict] = []; cur = 0
    for p in prepared:
        n = int(p["i"]); e = ev.get(n)
        if n in fem_stage: cur = fem_stage[n]
        harm = bool(e and e["kind"] == "harm" and e["counts"])
        msgs.append({"n": n, "speaker": str(p.get("label") or ""), "stage": max(cur, tem_stage.get(n, 0) if tem_stage.get(n, 0) >= 2 else 0), "hostile": harm, "target": (e or {}).get("target"), "rungs": set(int(r) for r in rungs_in.get(n, rungs_in.get(str(n), ())))})
    out = read(msgs, hr_last=(tem or {}).get("last_hr"))
    if out is not None: out["status"] = "read"; out["reader"] = fem.get("dem_reader")
    return out
