"""DEM version 2 (felixa_fem/dem.py): levels D0 to D4, the repair test (accepted, rejected, unanswered), rungs only on messages without hostile wording, credit, hold, relapse, High Risk never calmed, never calm on silence. Made-up stage lines only."""
from ptb_app.felixa_fem import dem


def fem(stages, reps=(), status="read", harm=()):
    """stages: the conflict line, one stage per message from message 1. harm: [(n, speaker, target)] hostile messages."""
    ns = list(range(1, len(stages) + 1))
    return {"status": status, "exchange_results": [{"exchange_id": 1, "ns": ns, "loud": {"by_message": [{"n": n, "stage": s} for n, s in zip(ns, stages)]}}], "marks": [{"n": n, "mark": "G", "exchange_id": 1} for n in reps],
            "events": [{"n": n, "kind": "harm", "speaker": a, "target": b, "exchange_id": 1} for n, a, b in harm]}


def lvl(stages, reps=(), **kw):
    return dem.read(fem(stages, reps), **kw)["exchanges"][0]


def test_no_behaviour_means_d0_and_a_fall_on_its_own_is_never_counted_as_calm():
    assert lvl([0, 1, 1, 0, 0])["level"] == 0
    e = lvl([0, 4, 4, 2, 2, 2]); assert e["level"] == 0 and e["fell_without_visible_behaviour"]


def test_a_repair_after_the_peak_without_a_fall_is_d1_and_a_credited_fall_of_one_is_d2():
    assert lvl([0, 2, 3, 3, 3], reps=[4])["level"] == 1
    assert lvl([0, 3, 3, 2, 2], reps=[3])["level"] == 2


def test_a_credited_fall_of_two_or_to_s1_that_held_is_d3_and_a_repair_too_far_before_the_fall_is_not_credited():
    assert lvl([0, 3, 3, 1, 0, 0], reps=[3])["level"] == 3
    b = lvl([0, 3, 3, 3, 3, 3, 3, 2], reps=[2]); assert b["level"] == 1 and b["fell_without_visible_behaviour"]


def test_a_rise_inside_the_hold_window_is_a_relapse_and_stops_the_calmed_level():
    r = lvl([0, 3, 3, 1, 1, 3, 3, 3, 3, 3, 3, 3], reps=[3]); assert r["held"] is False and r["relapse_at"] == 6 and r["level"] == 2
    assert lvl([0, 3, 3, 1, 1, 1], reps=[3])["held"] is None and lvl([0, 3, 3, 1] + [1] * 12, reps=[3])["held"] is True


def test_the_repair_test_is_judged_by_the_answer_of_the_person_it_was_aimed_at():
    who = {1: "A", 2: "B", 3: "A", 4: "B", 5: "A", 6: "B", 7: "A", 8: "B"}
    harm = [(2, "B", "A"), (3, "A", "B")]
    rungs = [{"n": 4, "rung": "R3", "to": "A"}]
    f = fem([0, 2, 3, 3, 2, 1, 1, 1], harm=harm)
    ok = dem.read(f, rungs=rungs, speakers=who)["exchanges"][0]; assert ok["repairs"] == {"tried": 1, "accepted": 1, "rejected": 0, "unanswered": 0} and ok["first_attempt_accepted"] is True
    f2 = fem([0, 2, 3, 3, 3, 3, 3, 3], harm=harm + [(5, "A", "B")])
    bad = dem.read(f2, rungs=rungs, speakers=who)["exchanges"][0]; assert bad["repairs"]["rejected"] == 1 and bad["level"] == 1
    none = dem.read(fem([0, 2, 3, 3], harm=harm), rungs=rungs, speakers={1: "A", 2: "B", 3: "A", 4: "B"})["exchanges"][0]; assert none["repairs"]["unanswered"] == 1


def test_a_third_person_is_judged_by_the_next_two_messages_from_either_side():
    who = {1: "A", 2: "B", 3: "A", 4: "C", 5: "A", 6: "B"}; harm = [(2, "B", "A"), (3, "A", "B")]; rungs = [{"n": 4, "rung": "R4", "to": None}]
    calm = dem.read(fem([0, 2, 3, 3, 2, 1], harm=harm), rungs=rungs, speakers=who)["exchanges"][0]; assert calm["repairs"]["accepted"] == 1
    heated = dem.read(fem([0, 2, 3, 3, 3, 3], harm=harm + [(5, "A", "B")]), rungs=rungs, speakers=who)["exchanges"][0]; assert heated["repairs"]["rejected"] == 1


def test_a_rung_does_not_count_on_a_message_with_hostile_wording():
    harm = [(2, "B", "A"), (3, "A", "B")]
    e = dem.read(fem([0, 2, 3, 3], harm=harm), rungs=[{"n": 3, "rung": "R3", "to": "B"}], speakers={1: "A", 2: "B", 3: "A", 4: "B"})["exchanges"][0]
    assert e["repairs"]["tried"] == 0 and e["rungs"] == []                                          # "sorry, but you are useless" is not a repair


def test_resolved_needs_r5_after_the_peak_and_is_not_read_when_the_ai_did_not_read_the_rungs():
    who = {n: "A" if n % 2 else "B" for n in range(1, 9)}; harm = [(2, "B", "A"), (3, "A", "B")]
    rungs = [{"n": 4, "rung": "R3", "to": "A"}, {"n": 5, "rung": "R5", "to": "B"}]; f = fem([0, 2, 3, 3, 1, 1, 1, 1], harm=harm)
    out = dem.read(f, rungs=rungs, speakers=who); e = out["exchanges"][0]
    assert e["level"] == 4 and e["resolved"] == "yes" and {"n": 5, "mark": "R", "exchange_id": 1} in out["marks"] and any(m["mark"] == "D" for m in out["marks"]) and any(m["mark"] == "G" for m in out["marks"])
    assert dem.read(f, rungs=[{"n": 4, "rung": "R3", "to": "A"}], speakers=who)["exchanges"][0]["level"] == 3
    assert dem.read(f, rungs=[{"n": 4, "rung": "R3", "to": "A"}, {"n": 6, "rung": "R5", "to": "A"}], speakers=who)["exchanges"][0]["level"] == 3          # the same writer as the repair: the OTHER side must change
    assert dem.read(f, rungs=None, speakers=who)["exchanges"][0]["resolved"] == "not_read" and dem.read(f, rungs=[], speakers=who)["exchanges"][0]["resolved"] == "no"


def test_empathy_is_an_e_mark_and_a_solution_before_listening_is_flagged_but_never_penalised():
    out = dem.read(fem([0, 3, 3, 3]), rungs=[{"n": 3, "rung": "R4", "to": None}, {"n": 4, "rung": "R2", "to": None}], speakers={1: "A", 2: "B", 3: "A", 4: "B"})
    assert out["exchanges"][0]["internal"]["solution_before_listening"] and {"n": 4, "mark": "E", "exchange_id": 1, "kind": "empathy"} in out["marks"] and out["exchanges"][0]["level"] == 1


def test_high_risk_is_never_calmed_and_the_wording_line_can_drive_the_fall():
    hr = dem.read(fem([0, 3, 3, 1, 1], reps=[3]), {"timeline": [{"n": n, "stage": s, "hr": n == 3} for n, s in zip(range(1, 6), [0, 3, 5, 3, 3])]})["exchanges"][0]
    assert hr["wording"]["high_risk"] and hr["wording"]["last_held_at"] == 3
    out = dem.read(fem([0, 2, 2, 2, 2], reps=[3]), {"timeline": [{"n": n, "stage": s, "hr": False} for n, s in zip(range(1, 6), [0, 4, 4, 2, 1])]})["exchanges"][0]
    assert out["driver"] == "wording" and out["wording"]["fall"] == 3


def test_not_read_stays_not_read():
    for bad in (None, {"status": "failed"}, fem([0, 3], status="not_read")): assert dem.read(bad)["status"] == "not_read"
    assert dem.read({"status": "read", "exchange_results": [{"bad": 1}]})["status"] == "not_read"
    old = dem.DEM_ON
    try:
        dem.DEM_ON = False; assert dem.read(fem([0, 3, 1]))["status"] == "off"
    finally: dem.DEM_ON = old


def test_the_hand_labelled_set_gives_the_answers_written_before_dem_ran():
    from dem_labelled_set import CASES
    for c in CASES:
        who = {i + 1: w for i, w in enumerate(c["writers"])}; f = fem(c["stages"], reps=c.get("g", ()), harm=c["harm"])
        tem = {"timeline": [{"n": i + 1, "stage": s, "hr": (i + 1) in c.get("tem_hr", ())} for i, s in enumerate(c["tem"])]} if c.get("tem") else None
        rungs = None if c["rungs"] is None else [{"n": n, "rung": r, "to": t} for n, r, t in c["rungs"]]
        out = dem.read(f, tem, rungs, who); e = out["exchanges"][0]
        assert (e["level"], e["outcome"]) == (c["level"], c["outcome"]), (c["id"], e["level"], e["outcome"])
        for k in ("repairs", "held", "relapse_at", "resolved", "first_attempt_accepted"):
            if k in c: assert e[k] == c[k], (c["id"], k, e[k])
        if c.get("internal_sbl"): assert e["internal"]["solution_before_listening"], c["id"]
        for m, n in c.get("marks", ()): assert {"n": n, "mark": m}.items() <= next((x for x in out["marks"] if x["mark"] == m and x["n"] == n), {}).items(), (c["id"], m, n)
        if "wording_hr_last" in c: assert e["wording"]["last_held_at"] == c["wording_hr_last"], c["id"]
        assert e["words"] and e["words"].startswith("Peak S"), c["id"]


def test_the_rung_set_can_be_scored_an_oracle_agrees_a_silent_model_misses_and_a_broken_one_is_not_read():
    import asyncio, json, re
    from dem_rung_set import CHATS
    from dem_rung_eval import run
    lab = {}                                                                                                   # the text of a message -> the labelled rungs
    for chat in CHATS.values():
        for _, t, r in chat: lab[t] = r

    class Oracle:
        async def __call__(self, system, user, model, schema):
            lines = re.findall(r"^\[(\d+)\] (P\d): (.*?)(?: \(answers \[\d+\]\))?$", user, re.M); lo, hi = [int(x) for x in re.search(r"from \[(\d+)\] to \[(\d+)\]", user).groups()]
            rr = [{"n": int(n), "d": [{"c": c, "s": "endorsed"} for c in lab.get(t, [])]} for n, p, t in lines if lo <= int(n) <= hi]
            return json.dumps({"seen": hi, "r": rr}), {"done_reason": "stop"}

    class Silent(Oracle):
        async def __call__(self, system, user, model, schema):
            text, meta = await super().__call__(system, user, model, schema); d = json.loads(text)
            for e in d["r"]: e["d"] = []
            return json.dumps(d), meta

    class Broken:
        async def __call__(self, *a): raise RuntimeError("x")
    o = asyncio.run(run(Oracle())); assert o["not_read"] == 0 and o["trap_false_alarms"] == 0 and all(v["missed"] == 0 and v["extra"] == 0 for v in o["rungs"].values()) and sum(v["agreed"] for v in o["rungs"].values()) == sum(len(r) for r in lab.values())
    s = asyncio.run(run(Silent())); assert s["not_read"] == 0 and sum(v["agreed"] for v in s["rungs"].values()) == 0 and sum(v["missed"] for v in s["rungs"].values()) == sum(len(r) for r in lab.values())
    assert asyncio.run(run(Broken()))["not_read"] == o["messages"]


def test_the_layer_scorer_gives_an_oracle_full_marks_and_measures_agreement_with_itself():
    import asyncio, json, re
    from hermit_eval import run_once, score
    from hermit_eval_sets import CHATS
    lab = {m["text"]: m for c in CHATS.values() for m in c}

    class Oracle:                                                                                          # answers each layer from the labels
        async def __call__(self, system, user, model, schema):
            rows = re.findall(r"^[>\s]*\[?(\d+)[\].]\s*(?:P\d|[A-Z]):?\s*(.*?)(?: \(answers \[\d+\]\))?$", user, re.M)
            if "check one claim" in system: return json.dumps({"answer": "yes"}), {}
            lo_hi = re.search(r"from \[(\d+)\] to \[(\d+)\]", user); lo, hi = (int(lo_hi.group(1)), int(lo_hi.group(2))) if lo_hi else (0, 10 ** 6)
            marked = [(int(n), t) for n, t in rows if lo <= int(n) <= hi and t in lab]
            if "cue ids" in system:
                marked = [(int(n), t) for n, t in re.findall(r"^>>(\d+)\. [A-Z]: (.*)$", user, re.M)]
                return json.dumps({"seen": max(n for n, _ in marked), "r": [{"n": n, "c": [{"id": c, "k": 2, "p": 3} for c in lab[t].get("cues", [])]} for n, t in marked if lab.get(t, {}).get("cues")]}), {}
            seen = max(n for n, _ in marked)
            if "signs of escalation" in system: return json.dumps({"seen": seen, "r": [{"n": n, "e": [{"c": c, "i": 1, "s": "endorsed"} for c in lab[t].get("esc", [])]} for n, t in marked]}), {}
            if "open toxic wording" in system: return json.dumps({"seen": seen, "r": [{"n": n, "t": [{"c": c, "s": "endorsed"} for c in lab[t].get("toxic", [])]} for n, t in marked]}), {}
            if "calming behaviour" in system: return json.dumps({"seen": seen, "r": [{"n": n, "d": [{"c": c, "s": "endorsed"} for c in lab[t].get("dem", [])]} for n, t in marked]}), {}
            acts = [(n, a, t) for n, t in marked for a in lab[t].get("hr", []) if (a in ("demand", "refusal", "exposure_threat")) == ("harm_threat" in system or "refusal" in system.split("Definitions")[0])]
            return json.dumps({"seen": seen, "items": [{"n": n, "act": a, "characteristic": "race_origin" if a == "dehumanisation" else None, "target": None, "tied_to": None, "stance": "endorsed", "quote": t[:30]} for n, a, t in acts]}), {}
    res = asyncio.run(run_once(Oracle(), "m", "ollama", False, CHATS)); sc = score([res, res])
    assert sc["layers"]["cues"]["missed"] == 0 and sc["layers"]["escalation"]["missed"] == 0 and sc["layers"]["toxic"]["missed"] == 0 and sc["layers"]["dem"]["missed"] == 0 and sc["consistency"]["share"] == 1.0
    assert all(v["not_read"] == 0 for v in sc["layers"].values()) and sc["layers"]["cues"]["found"] > 10


def test_a_thank_you_to_an_apology_is_its_acceptance_and_not_a_new_repair():
    who = {1: "A", 2: "B", 3: "A", 4: "B", 5: "A", 6: "B", 7: "A", 8: "B"}; harm = [(2, "B", "A"), (3, "A", "B")]
    f = fem([0, 2, 3, 3, 2, 1, 1, 1], reps=(4, 5), harm=harm)                    # FEM marks 4 (A... B's apology) and 5 (the thank-you) as repair messages: 5 answers 4
    e = dem.read(f, speakers=who)["exchanges"][0]; assert e["repairs"] == {"tried": 1, "accepted": 1, "rejected": 0, "unanswered": 0}


def test_a_separate_apology_from_the_other_side_still_counts_as_its_own_repair():
    who = {1: "A", 2: "B", 3: "A", 4: "B", 5: "A", 6: "B", 7: "A", 8: "B", 9: "A", 10: "B"}; harm = [(2, "B", "A"), (3, "A", "B")]
    f = fem([0, 2, 3, 3, 2, 2, 1, 1, 1, 1], reps=(4, 5, 9), harm=harm)           # 4 apology, 5 its thank-you (consumed); 9 is A's own apology, far from 4's answer window: counts
    e = dem.read(f, speakers=who)["exchanges"][0]; assert e["repairs"]["tried"] == 2 and e["repairs"]["accepted"] == 2


def test_a_reply_that_is_more_than_a_thank_you_is_still_a_repair_of_its_own():
    who = {1: "A", 2: "B", 3: "A", 4: "B", 5: "A", 6: "B"}; harm = [(2, "B", "A"), (3, "A", "B")]
    rungs = [{"n": 4, "rung": "R3", "to": "A"}, {"n": 5, "rung": "R3", "to": "B"}, {"n": 5, "rung": "R4", "to": "B"}]           # 5 thanks AND proposes a next step
    e = dem.read(fem([0, 2, 3, 3, 2, 1], reps=(4, 5), harm=harm), rungs=rungs, speakers=who)["exchanges"][0]; assert e["repairs"]["tried"] >= 2 and 5 in [b["n"] for b in e["behaviours"]]          # (a message with two rungs counts once per rung: older behaviour, not changed here)


def test_a_thank_you_in_an_exchange_without_hostile_wording_is_also_an_answer_not_a_repair():
    who = {1: "A", 2: "B", 3: "A", 4: "B", 5: "C", 6: "D", 7: "A"}          # nobody is in conflict here (no harm events): the third-person rule, the first reply from someone else is the answer
    e = dem.read(fem([0, 2, 3, 3, 3, 2, 1], reps=(3, 4, 5, 6), harm=[]), speakers=who)["exchanges"][0]
    assert e["repairs"]["tried"] == 2 and e["repairs"]["accepted"] == 2
