"""analyze(): messages and candidate findings in; events, episodes and findings out. No model, no file, no network. See __init__.py and docs/ESCALATION_CORE.md.

Messages: {message_id (made as "M<n>" when absent), n, speaker, text, t (seconds or None), thread_id, reply_to, channel}. Candidates: {n, codes, intensity, target, stance, span, source, source_ref, safety}.
Every field a person cannot know stays None. Confidence is never a number: `confidence_status` is "unassessed" until a calibration has been done (specification, section 15)."""
from __future__ import annotations
from typing import Mapping, Sequence

from . import CORE_VERSION, POLICY_VERSION
from . import episodes as eps, predicates as preds, verify
from .definitions import ESC, REPAIR_TAGS, STAGES, TOXIC_TAGS

STAGE_ORDER = ["S0", "S1", "S2", "S3", "S4"]
TRAJECTORY = {"intensity_rise", "pressure_after_refusal", "boundary_disregard", "reciprocal_hostility", "frequency_rise"}      # these make S3 when supported; collective targeting does when supported; polarization makes S4


def _normalize(messages: Sequence[Mapping]) -> list[dict]:
    out = []
    for m in messages:
        n = int(m["n"])
        out.append({"message_id": m.get("message_id") or m.get("src_id") or f"M{n}", "n": n, "speaker": m.get("speaker") or m.get("who") or "", "text": str(m.get("text") or ""), "t": m.get("t"),
                    "thread_id": m.get("thread_id") or m.get("thread"), "reply_to": m.get("reply_to"), "channel": m.get("channel")})
    return out


def _stage_at(events, predicates, upto_n, pos) -> str:
    seen = [e for e in events if pos[e["n"]] <= pos[upto_n] and e["kind"] == "harm" and e["evidence_status"] == "supported" and (e["intensity"] or 0) >= 1]
    st = 0 if not seen else (2 if max(e["intensity"] for e in seen) >= 2 else 1)
    for p in predicates:
        if p["status"] != "supported" or pos[p["at_n"]] > pos[upto_n]: continue
        if p["id"] in TRAJECTORY or p["id"] == "collective_targeting": st = max(st, 3)
        if p["id"] == "polarization": st = max(st, 4)
    return STAGE_ORDER[st]


def _deescalation(evs, pos) -> dict:
    """How an exchange cooled down, in marked messages only. The level after each marked message is the strength (1 to 3) of the latest hostile message, lowered by one for each repair message since it
    (a repair is an apology, taking it back, a promise to stop, showing that someone listened, a fresh start). A repair before any hostile message is not counted. "resolved": the exchange ends on a repair and the
    level is back to 0. "steps": the marked messages after the highest level, up to and including the one where it reached 0. "cooling": repairs came and the level ended lower than its peak. "attempted": repairs
    came but the level did not end lower. "none": no repair after a hostile message. The green flags are the repair messages. Nothing here says anything about a person."""
    level = last = since = peak = 0; seen = False; levels, greens = [], []
    for e in sorted(evs, key=lambda x: pos[x["n"]]):
        if e["kind"] == "harm" and e["evidence_status"] == "supported" and (e["intensity"] or 0) >= 1:
            seen = True; last = e["intensity"]; since = 0; level = last; before = level
        elif e["kind"] == "repair" and seen:
            before = level; since += 1; level = max(0, last - since)
            kinds = [t for t in e["tags"] if t in REPAIR_TAGS]
            greens.append({"n": e["n"], "message_id": e["message_id"], "t": e["t"], "speaker": e["speaker"], "target": e["target"], "episode_id": e["episode_id"], "tag": kinds[0] if kinds else "other", "level_before": before, "level_after": level})
        elif e["kind"] == "boundary" and seen: pass
        else: continue
        levels.append({"n": e["n"], "level": level, "kind": e["kind"]})
        peak = max(peak, level)
    final = levels[-1]["level"] if levels else 0
    state = "none" if not greens else "resolved" if peak > 0 and final == 0 and levels[-1]["kind"] == "repair" else "cooling" if final < peak else "attempted"
    steps = peak_n = resolved_n = None
    if peak > 0 and levels:
        i_peak = max(i for i, x in enumerate(levels) if x["level"] == peak); peak_n = levels[i_peak]["n"]
        if state == "resolved": steps = len(levels) - 1 - i_peak; resolved_n = levels[-1]["n"]
    return {"state": state, "resolved": state == "resolved", "steps": steps, "peak_level": peak, "peak_n": peak_n, "resolved_n": resolved_n, "levels": levels, "green_flags": greens}


def _confidence(events_in, ep, kind, extra=None) -> dict:
    basis, limits = [], []
    if all(e["quote"] for e in events_in): basis.append("each message is quoted from the text")
    srcs = {s["source"] for e in events_in for s in e["sources"]}
    if len(srcs) > 1: basis.append(f"{len(srcs)} kinds of reading agree ({', '.join(sorted(srcs))})")
    elif srcs: basis.append(f"one kind of reading ({next(iter(srcs))})")
    if all(e["stance"] == "endorsed" for e in events_in if e["kind"] == "harm"): basis.append("the author's stance is endorsed")
    if ep["explicit"]: basis.append("the messages are linked by replies or threads")
    elif len(ep["ns"]) > 1: basis.append("the links come from time or order only"); limits.append(ep["limitations"][0] if ep["limitations"] else "")
    if any(e.get("target_basis") == "previous_speaker" for e in events_in): limits.append("A target was taken from the previous speaker. That is a guess."); basis.append("a target was guessed")
    if any(e.get("target") is None for e in events_in if e["kind"] == "harm"): limits.append("A message has no known target.")
    sufficient = "sufficient_for_claim" if (ep["explicit"] and kind in ("episode", "linked_exchange")) or kind == "message" else "limited"
    if kind in ("episode", "linked_exchange") and not ep["explicit"]: sufficient = "limited"
    if any(e.get("target_basis") == "previous_speaker" for e in events_in): sufficient = "limited"                  # a guessed target limits what can be said about who a message was aimed at
    return {"confidence_status": "unassessed", "confidence_value": None, "confidence_basis": basis, "evidence_sufficiency": sufficient, "limitations": [x for x in limits if x]}


def _toxic(events, episodes, out_eps, by_ep, pos) -> dict:
    """Every supported harmful message that is an insult, humiliation, threat, aggression or hostility about who someone is, with what LED UP to it in the same exchange: the earlier events in order (each with the stage after it), the first earlier incident (where the
    build-up started), the rules that were met before it, and how long it took. A toxic message with no earlier incident in its exchange is "sudden": nothing in the messages shows a build-up. Everything is about messages; the speakers are the pseudonyms of the run."""
    ep_by = {e["episode_id"]: e for e in out_eps}; out = []
    for ep in out_eps:
        evs = by_ep.get(ep["episode_id"], [])
        for e in evs:
            if not (e["kind"] == "harm" and e["evidence_status"] == "supported" and (e["intensity"] or 0) >= 1 and any(t.split(":")[0] in TOXIC_TAGS for t in e["tags"])): continue
            before = [x for x in evs if pos[x["n"]] < pos[e["n"]]]
            incidents = [x for x in before if x["kind"] == "harm" and x["evidence_status"] == "supported" and (x["intensity"] or 0) >= 1]
            start = incidents[0] if incidents else None
            steps = [{"n": x["n"], "message_id": x["message_id"], "t": x["t"], "speaker": x["speaker"], "target": x["target"], "kind": x["kind"], "codes": x["codes"], "intensity": x["intensity"], "tags": x["tags"], "stage": _stage_at(evs, ep["predicates"], x["n"], pos), "quote": x["quote"]} for x in before[-12:]]
            preds_before = [{"id": p["id"], "code": p["code"], "note": p["note"], "event_ns": p["event_ns"], "at_n": p["at_n"]} for p in ep["predicates"] if p["status"] == "supported" and pos[p["at_n"]] < pos[e["n"]]]
            span = (e["t"] - start["t"]) if (start and e["t"] is not None and start["t"] is not None) else None
            out.append({"n": e["n"], "message_id": e["message_id"], "episode_id": ep["episode_id"], "t": e["t"], "speaker": e["speaker"], "target": e["target"], "tags": e["tags"], "codes": e["codes"], "intensity": e["intensity"], "stage": _stage_at(evs, ep["predicates"], e["n"], pos),
                        "quote": e["quote"], "kind": "built_up" if incidents else "sudden", "start_n": start["n"] if start else e["n"], "start_message_id": start["message_id"] if start else e["message_id"], "start_t": start["t"] if start else e["t"],
                        "steps": steps, "predicates_before": preds_before, "span_s": span, "link_basis": ep["link_basis"], "claim_scope": ep["claim_scope"], "finding_status": "provisional" if incidents else "observed", "confidence_status": "unassessed", "review_status": "not_reviewed"})
    kinds: dict = {}
    for t in out:
        for g in t["tags"]:
            k = g.split(":")[0]
            if k in TOXIC_TAGS: kinds[k] = kinds.get(k, 0) + 1
    ident: dict = {}
    for t in out:
        for g in t["tags"]:
            if g.startswith("identity:"): ident[g[9:]] = ident.get(g[9:], 0) + 1
    return {"incidents": out, "summary": {"count": len(out), "built_up": sum(1 for t in out if t["kind"] == "built_up"), "sudden": sum(1 for t in out if t["kind"] == "sudden"), "by_tag": kinds, "identity": ident}}


def analyze(messages: Sequence[Mapping], candidates: Sequence[Mapping], config: Mapping | None = None) -> dict:
    msgs = _normalize(messages); pos = {m["n"]: i for i, m in enumerate(msgs)}
    safety_ns = {int(n) for n in ((config or {}).get("safety_ns") or ()) if int(n) in pos}               # messages the application set aside for the safety process: ids only, never words
    mild_ns = {int(n) for n in ((config or {}).get("mild_ns") or ()) if int(n) in pos}                   # messages the application marks only for a mild reading (said in fun): they count for the first stage, never for a trajectory
    episodes = eps.build(msgs); events, notes = verify.events_of(msgs, episodes, candidates)
    by_ep: dict = {}
    for e in events: by_ep.setdefault(e["episode_id"], []).append(e)
    out_eps, findings, safety = [], [], []
    for ep in episodes:
        evs = by_ep.get(ep["episode_id"], []); preds_ = preds.evaluate(evs, ep["ns"], pos, mild_ns)
        harm = [e for e in evs if e["kind"] == "harm" and e["evidence_status"] == "supported" and (e["intensity"] or 0) >= 1]
        stage = max((_stage_at(evs, preds_, e["n"], pos) for e in evs), default="S0", key=STAGE_ORDER.index) if evs else "S0"
        timeline = [{"n": e["n"], "stage": _stage_at(evs, preds_, e["n"], pos)} for e in evs]
        # roles are about this transcript only (the specification, section 6): who was FIRST SEEN, never who started it
        first = harm[0]["speaker"] if harm else None
        sup = [p for p in preds_ if p["status"] == "supported"]
        roles = {"first_observed": first, "first_observed_note": "First observed in this transcript. The transcript may start in the middle of the exchange.",
                 "intensifying": sorted({p["speaker"] for p in sup if p["id"] in ("intensity_rise", "pressure_after_refusal", "boundary_disregard") and p["speaker"]}),
                 "responding": sorted({p["target"] for p in sup if p["id"] == "reciprocal_hostility" and p["target"]}),
                 "additional": sorted({s for p in preds_ if p["id"] == "collective_targeting" for s in p.get("additional_speakers", [])}),
                 "de_escalating": sorted({e["speaker"] for e in evs if e["kind"] == "repair"})}
        repairs = [e for e in evs if e["kind"] == "repair" and harm and pos[e["n"]] > pos[harm[0]["n"]]]
        resolution = "repair_attempted" if repairs else "unresolved"
        scope = "episode" if (ep["explicit"] and len(evs) >= 2) else "linked_exchange" if len(evs) >= 2 else "message"
        conf = _confidence(evs, ep, scope)
        max_i = max([e["intensity"] or 0 for e in harm], default=0)
        urgency = "priority_safety_review" if any(e["safety"] for e in evs) or max_i >= 3 or any(n in safety_ns for n in ep["ns"]) else "review" if stage in ("S3", "S4") else "routine"
        for e in evs: e["urgency"] = "priority_safety_review" if e["safety"] or (e["intensity"] or 0) >= 3 else "review" if stage in ("S3", "S4") and e["kind"] == "harm" else "routine"
        trajectory = bool(sup) and len(evs) >= 2
        deesc = _deescalation(evs, pos)
        out_eps.append({"episode_id": ep["episode_id"], "message_ids": ep["message_ids"], "ns": ep["ns"], "link_basis": ep["link_basis"], "stage": stage, "stage_name": STAGES[stage], "stage_timeline": timeline,
                        "predicates": preds_, "trajectory_supported": trajectory, "roles": roles, "resolution": resolution, "deescalation": deesc, "max_intensity": max_i, "urgency": urgency, "claim_scope": scope,
                        "finding_status": "provisional" if trajectory else ("observed" if harm else "observed"), "review_status": "not_reviewed", **conf,
                        "limitations": ep["limitations"] + conf["limitations"] + ([] if evs else ["Nothing in this exchange was marked."])})
        for p in preds_:
            ev_in = [e for e in evs if e["n"] in p["event_ns"]]; c = _confidence(ev_in, ep, scope)
            findings.append({"finding_id": f"F{len(findings) + 1:03d}", "type": "trajectory", "episode_id": ep["episode_id"], "predicate": p["id"], "code": p["code"], "predicate_status": p["status"],
                             "finding_status": "provisional" if p["status"] == "supported" else "needs_clarification", "claim_scope": scope, "event_ns": p["event_ns"], "at_n": p["at_n"], "speaker": p["speaker"], "target": p["target"],
                             "note": p["note"], "review_status": "not_reviewed", **c, **({"first_observed": p["first_observed"], "response_possibly_defensive": p["response_possibly_defensive"]} if "first_observed" in p else {})})
        in_traj = {n for p in preds_ if p["status"] == "supported" for n in p["event_ns"]}
        for e in harm:
            if e["n"] in in_traj: continue
            if e["intensity"] >= 2:
                c = _confidence([e], ep, "message")
                findings.append({"finding_id": f"F{len(findings) + 1:03d}", "type": "incident", "episode_id": ep["episode_id"], "code": e["codes"][0], "finding_status": "observed", "claim_scope": "message", "event_ns": [e["n"]], "at_n": e["n"],
                                 "speaker": e["speaker"], "target": e["target"], "note": "A single hostile message is an incident, not an escalating trajectory.", "review_status": "not_reviewed", "predicate": None, "predicate_status": None, **c})
    for e in events:
        if e.get("safety") or (e["intensity"] or 0) >= 3: safety.append({"message_id": e["message_id"], "n": e["n"], "episode_id": e["episode_id"]})            # ids only: the text goes through the hand-off screen of the application, never through this list
    queued = {s["n"] for s in safety}
    for m in msgs:
        if m["n"] in safety_ns and m["n"] not in queued:
            ep_id = next((e["episode_id"] for e in episodes if m["n"] in e["ns"]), None)
            safety.append({"message_id": m["message_id"], "n": m["n"], "episode_id": ep_id})
    toxic = _toxic(events, episodes, out_eps, by_ep, pos)
    for ep in out_eps:                                              # where the escalation started in each exchange that reached a hostile incident: its first supported incident
        inc = [e for e in by_ep.get(ep["episode_id"], []) if e["kind"] == "harm" and e["evidence_status"] == "supported" and (e["intensity"] or 0) >= 1]
        ep["escalation_start"] = ({"n": inc[0]["n"], "message_id": inc[0]["message_id"], "t": inc[0]["t"], "why": "the first message with targeted wording in this exchange"} if inc and ep["stage"] in ("S2", "S3", "S4") else None)
    starts = [dict(ep["escalation_start"], episode_id=ep["episode_id"], stage=ep["stage"]) for ep in out_eps if ep["escalation_start"]]
    harmful = [e for e in events if e["kind"] == "harm" and e["evidence_status"] == "supported" and (e["intensity"] or 0) >= 1]
    greens = [g for ep in out_eps for g in ep["deescalation"]["green_flags"]]
    summary = {"messages": len(msgs), "events": len(events), "incidents": len(harmful), "episodes": len(out_eps), "episodes_with_trajectory": sum(1 for e in out_eps if e["trajectory_supported"]),
               "highest_stage": max((e["stage"] for e in out_eps), default="S0", key=STAGE_ORDER.index), "uncertain": sum(1 for e in events if e["evidence_status"] == "uncertain"),
               "resolved": sum(1 for e in out_eps if e["deescalation"]["state"] == "resolved"), "cooling": sum(1 for e in out_eps if e["deescalation"]["state"] == "cooling"), "green_flags": len(greens)}
    if not any(m.get("reply_to") or m.get("thread_id") for m in msgs) and len(msgs) > 1: notes.append("This chat has no reply or thread links, so exchanges are grouped by time and order only. Conclusions about trajectories are limited.")
    if not any(m.get("t") is not None for m in msgs) and len(msgs) > 1: notes.append("This chat has no times, so the order of the file is used as the order of events.")
    return {"core_version": CORE_VERSION, "policy_version": POLICY_VERSION, "events": events, "episodes": out_eps, "findings": findings, "toxic": toxic, "escalation_starts": starts, "green_flags": greens, "safety_queue": safety, "summary": summary, "notes": notes,
            "claim_limits": ["Stages describe observed exchanges. They are not diagnoses, risk levels or predictions.", "Nothing here is proven. Confidence is unassessed until it has been calibrated on annotated data."]}
