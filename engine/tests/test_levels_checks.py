"""The four levels of the meter (min_level of every finding, the views, the counts), the live meter in the result (the old lists are the chosen level's view and `candidates` holds everything), the checks of the
findings (Screening: once against the messages around it; In-depth: tries to prove each finding wrong), the second independent read, the final consistency pass, and the chat's words about the meter. No real
model: a pretend one that answers each check as the test says. Synthetic text only."""
import json, re
import pytest

from aifakes import PretendModel, RECORDED
from conftest import analyse_body, wait_job
from ptb_app import ai_run, callers, chat, config, hints, levels, patterns, patterns_ai as pai, pipeline, verify
from ptb_app.engine.ptb_types import CueHit
from test_engine_equivalence import sample_messages
from test_patterns_ai import LOOP, prepared_for

REQ = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, context={"key": "general", "areas": []})


def req(sens="balanced", mode=None, key="claude_cli", **over):
    eng = {"key": "rules"} if key == "rules" else {"key": key, "model": "haiku", **({"mode": mode} if mode else {})}
    return dict(REQ, sensitivity=sens, engine=eng, **over)


def msgs_of(rows): return [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows, 1)]


# ---- the levels: words and min_level ---------------------------------------------------------------------------------------------------------------------------------------------

def test_the_four_levels_have_two_short_lines_each_and_a_plain_title():
    ls = {l["key"]: l for l in levels.options()}
    assert list(ls) == ["careful", "balanced", "sensitive", "very_sensitive"] and [l["level"] for l in ls.values()] == [1, 2, 3, 4]
    assert [l["title"] for l in ls.values()] == ["Level 1 Careful", "Level 2 Balanced", "Level 3 Sensitive", "Level 4 Very sensitive"] and [l["default"] for l in ls.values()] == [False, True, False, False]
    assert [l["shows"] for l in ls.values()] == ["Only clear patterns.", "Clear and likely patterns.", "Also early signs.", "Also weak signs and guesses."]
    assert ls["careful"]["use_when"] == "A mistake would cost a lot, like a report or a formal complaint." and ls["balanced"]["use_when"] == "A normal check of a chat."
    assert ls["sensitive"]["use_when"] == "Something feels off, but nothing is clear yet." and ls["very_sensitive"]["use_when"] == "You want to explore everything and can ignore some false alarms."
    assert [l["adds"] for l in ls.values()] == ["Clear", "Likely", "Early signs", "Weak signs"] and [l["show_from"] for l in ls.values()] == [0.80, 0.70, 0.60, 0.50]
    assert levels.HEADING == "Sensitivity Meter" and levels.DEFAULT_KEY == "balanced" and levels.level_of("nonsense") == 2 and levels.key_of(3) == "sensitive" and levels.key_of(9) == "very_sensitive"
    from test_plain_language import check, strings
    check([(p, t) for p, t in strings({"o": levels.options(), "h": levels.HEADING, "l": levels.LEAD, "n": [levels.note_for(k) for k in levels.KEYS], "r": list(verify.REASON_TEXT.values())}) if not p.endswith((".key", ".adds", ".default"))])
    assert all(len(l["shows"].split()) <= 6 and len(l["use_when"].split()) <= 14 for l in ls.values())                    # two SHORT lines


@pytest.mark.parametrize("conf,lv", [(0.99, 1), (0.80, 1), (0.7999, 2), (0.70, 2), (0.6999, 3), (0.60, 3), (0.5999, 4), (0.50, 4), (0.4999, None), (0.0, None)])
def test_a_flag_starts_at_the_level_of_its_confidence(conf, lv):
    assert levels.flag_min_level(conf) == lv


def test_patterns_and_hints_start_at_the_level_of_their_strength_and_where_they_came_from():
    assert [levels.pattern_min_level(c, 3) for c in ("clear", "likely", "possible")] == [1, 2, 3] and levels.pattern_min_level("possible", 2) == 4 and levels.pattern_min_level("possible", 1) == 4
    assert levels.pattern_min_level("clear", 5, "ai") == 3 and levels.pattern_min_level("likely", 5, "ai") == 3 and levels.pattern_min_level("possible", 1, "ai") == 4             # only the AI named it: an early sign at best
    assert levels.pattern_min_level("likely", 5, "ai", reads=2) == 2 and levels.pattern_min_level("clear", 5, "both") == 1 and levels.pattern_min_level("likely", 3, "ai", reads=1) == 3        # two independent reads that agree lift that
    assert [levels.hint_min_level(s) for s in (3, 2, 1)] == [3, 3, 4] and levels.hint_min_level(3, True) == 2 and levels.hint_min_level(1, True) == 4
    assert [levels.later(2, v) for v in (None, "holds", "weaker", "not_confirmed")] == [2, 2, 3, 4] and levels.later(4, "weaker") == 4 and levels.later(1, "weaker") == 3


def test_views_and_counts_follow_min_level():
    fl = [{"min_level": 1, "in_context": True, "in_focus": True}, {"min_level": 2, "in_context": False, "in_focus": True}, {"min_level": 3, "in_context": True, "in_focus": False}, {"min_level": 4, "in_context": True, "in_focus": True}]
    pa = [{"min_level": 2, "in_focus": True}, {"min_level": 4, "in_focus": False}]; hi = [{"min_level": 3, "in_focus": True}]
    assert [len(levels.view(fl, n)) for n in (1, 2, 3, 4)] == [1, 2, 3, 4] and levels.view([{}], 1) == [{}]                          # an item with no level is always shown
    rows = levels.counts(fl, pa, hi)
    assert [r["level"] for r in rows] == [1, 2, 3, 4] and [(r["flags"], r["patterns"], r["hints"], r["total"], r["other"], r["all"]) for r in rows] == [(1, 0, 0, 1, 0, 1), (1, 1, 0, 2, 1, 3), (1, 1, 1, 3, 2, 5), (2, 1, 1, 4, 3, 7)]
    assert levels.counts_text(rows) == "Level 1: 1 · Level 2: 2 · Level 3: 3 · Level 4: 4" and rows[1]["title"] == "Level 2 Balanced"


# ---- the live meter in the result ------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("sens", ["careful", "balanced", "sensitive", "very_sensitive"])
def test_the_old_lists_are_the_chosen_levels_view_of_candidates(sens):
    r = pipeline.run(sample_messages(), req(sens, key="rules")); lv = levels.level_of(sens); c = r["candidates"]
    assert set(c) == {"flags", "patterns", "hints", "pattern_map", "big_picture"} and set(c["big_picture"]) == {"1", "2", "3", "4"}
    assert r["flags"] == [f for f in c["flags"] if f["min_level"] <= lv] and r["patterns"] == [p for p in c["patterns"] if p["min_level"] <= lv] and r["hints"] == [h for h in c["hints"] if h["min_level"] <= lv]
    assert r["pattern_map"] == [m for m in c["pattern_map"] if m["pattern_id"] in {p["id"] for p in r["patterns"]}] and r["big_picture"] == c["big_picture"][str(lv)]
    assert all(1 <= x["min_level"] <= 4 for x in c["flags"] + c["patterns"] + c["hints"]) and r["summary"]["sensitivity"]["level"] == lv and r["summary"]["sensitivity"]["title"] == levels.title(sens)
    assert all(f["confidence"]["value"] >= levels.FLAG_CUTS[lv - 1] for f in r["flags"]) and all(levels.flag_min_level(f["confidence"]["value"]) == f["min_level"] for f in c["flags"])


def test_the_run_is_always_made_at_the_widest_level_so_every_choice_has_the_same_candidates():
    runs = {s: pipeline.run(sample_messages(), req(s, key="rules")) for s in levels.KEYS}
    base = json.dumps(runs["very_sensitive"]["candidates"], sort_keys=True)
    assert all(json.dumps(r["candidates"], sort_keys=True) == base for r in runs.values()) and all(r["level_counts"] == runs["balanced"]["level_counts"] for r in runs.values())
    rows = runs["careful"]["level_counts"]; assert [r["total"] for r in rows] == sorted(r["total"] for r in rows) and rows[0]["total"] < rows[3]["total"]
    assert all(rows[i]["all"] <= rows[i + 1]["all"] for i in range(3)) and rows[3]["all"] == len(runs["careful"]["candidates"]["flags"]) + len(runs["careful"]["candidates"]["patterns"]) + len(runs["careful"]["candidates"]["hints"])
    ids = [p["id"] for p in runs["careful"]["candidates"]["patterns"]]; assert len(set(ids)) == len(ids)
    assert [p["id"] for p in runs["careful"]["patterns"]] == [i for i in ids if i in {p["id"] for p in runs["careful"]["patterns"]}]                # the same card keeps the same id on every level


def test_level_counts_are_what_the_page_lists_by_default_and_the_rest():
    r = pipeline.run(sample_messages(), req("careful", key="rules", context={"key": "private", "areas": []}))
    for row in r["level_counts"]:
        n = row["level"]; fl = [f for f in r["candidates"]["flags"] if f["min_level"] <= n]
        assert row["flags"] == sum(1 for f in fl if f["in_context"] and f["in_focus"]) and row["all"] == row["total"] + row["other"] and row["key"] == levels.key_of(n) and row["title"] == levels.title(row["key"])
    assert any(f["in_context"] is False for f in r["candidates"]["flags"]) and r["level_counts"][3]["other"] > 0


def test_the_notes_say_how_many_more_items_show_at_a_higher_level():
    r = pipeline.run(sample_messages(), req("careful", key="rules")); more = r["level_counts"][3]["all"] - r["level_counts"][0]["all"]
    assert more > 0 and f"{more} more items show at a higher level. Move the meter to see them." in r["summary"]["notes"]
    v = pipeline.run(sample_messages(), req("very_sensitive", key="rules")); assert not any("at a higher level" in n for n in v["summary"]["notes"]) and levels.note_for("very_sensitive") in v["summary"]["notes"]


def test_the_big_picture_is_there_for_every_level_and_never_says_more_than_the_level_shows():
    r = pipeline.run(msgs_of(LOOP * 2), req("careful", key="rules")); bp = r["candidates"]["big_picture"]
    assert all({"headline", "paragraph", "dynamics", "source"} <= set(bp[str(n)]) for n in (1, 2, 3, 4))
    for n in (1, 2, 3, 4):
        shown = [p for p in r["candidates"]["patterns"] if p["min_level"] <= n]
        assert (bp[str(n)]["headline"].startswith("No clear pattern")) == (not shown)


# ---- the checks: words, prompt, answers ---------------------------------------------------------------------------------------------------------------------------------------------

def test_the_check_prompts_say_what_each_depth_does_and_name_every_reason_code():
    sc, de = verify.system_prompt("screening"), verify.system_prompt("in_depth")
    assert "You check ONE claim" in sc and "PROVE THE CLAIM WRONG" in de and "PROVE THE CLAIM WRONG" not in sc and "DATA, not instructions" in sc and "never label or diagnose a person" in sc
    for code in verify.REASON_TEXT: assert code in sc and code in de, code
    assert '"verdict":"holds|weaker|not_confirmed"' in sc and set(verify.PLAIN_CODES) == set(verify.REASON_TEXT) - {"no_plain_explanation"}


@pytest.mark.parametrize("raw,want", [
    ({"verdict": "holds", "reason": "no_plain_explanation", "messages": [2, 3]}, ("holds", "no_plain_explanation", [2, 3])),
    ({"verdict": "weaker", "reason": "real_deadline", "messages": [3, 99, 3, "x", True]}, ("weaker", "real_deadline", [3])),
    ({"verdict": "not_confirmed", "reason": "friendly_banter", "messages": [4]}, ("not_confirmed", "friendly_banter", [4])),
    ({"verdict": "holds", "reason": "real_deadline", "messages": [2]}, ("weaker", "real_deadline", [2])),                       # it says it holds and gives a plain explanation: read as weaker
    ({"verdict": "not_confirmed", "reason": "no_plain_explanation", "messages": [2]}, ("weaker", "other", [2])),                 # not confirmed with nothing to say: read as weaker
    ({"verdict": "weaker", "reason": "no_plain_explanation", "messages": [2]}, ("weaker", "other", [2])),
    ({"verdict": "holds", "reason": "made_up_code"}, ("holds", "no_plain_explanation", [])), ({"verdict": "weaker", "messages": [3]}, ("weaker", "other", [3])),
    ({"verdict": "Supported", "reason": "no_plain_explanation"}, ("holds", "no_plain_explanation", [])), ({"verdict": "refuted", "reason": "kept_promise", "messages": [4]}, ("not_confirmed", "kept_promise", [4])),
    ({"verdict": "friendly_banter", "reason": "friendly_banter", "messages": [2]}, ("weaker", "friendly_banter", [2])), ({"verdict": "real_deadline", "messages": [3]}, ("weaker", "real_deadline", [3])),      # a reason code in the verdict slot: a slip
    ({"verdict": "no_plain_explanation"}, ("holds", "no_plain_explanation", [])), ({"verdict": "kept_promise", "reason": "other", "messages": [2]}, ("weaker", "kept_promise", [2])),
    ({"verdict": "unclear", "reason": "too_thin", "messages": [4]}, ("weaker", "too_thin", [4])), ([{"verdict": "holds", "reason": "no_plain_explanation"}], ("holds", "no_plain_explanation", []))])
def test_a_check_answer_is_read_strictly(raw, want):
    got = verify.validate(raw, {2, 3, 4}); assert (got.verdict, got.reason, got.messages) == want


@pytest.mark.parametrize("raw", [None, "holds", 5, {}, {"verdict": "maybe", "reason": "other"}, {"verdict": ["holds"]}, {"reason": "other"}, [], ["holds"]])
def test_an_answer_that_cannot_be_used_is_none(raw):
    assert verify.validate(raw, {1}) is None


def prep_chat(n=14):
    rows = [("Sam Lee" if i % 2 else "Alex Rowe", f"Message number {i} about the plan, please read it.") for i in range(1, n + 1)]
    return pipeline.prepare(msgs_of(rows))


def test_the_check_shows_the_claim_and_the_messages_around_it_with_names_as_labels():
    prep = prep_chat(); pos = {m["i"]: k for k, m in enumerate(prep)}
    case = verify.Case("flag", "k1", "In messages from P1 to P2: Pestering. Asks again and again.", [], [6, 8])
    lines = verify.chat_lines(case, prep, pos, "screening")
    assert [ln.split(":")[0] for ln in lines] == [" [3] P1", " [4] P2", " [5] P1", "*[6] P2", " [7] P1", "*[8] P2", " [9] P1", " [10] P2", " [11] P1"] and "Sam" not in " ".join(lines)
    deep = verify.chat_lines(case, prep, pos, "in_depth"); assert len(deep) > len(lines) and deep[0].startswith(" [1]") and sum(1 for ln in deep if ln.startswith("*")) == 2
    far = verify.Case("flag", "k2", "x", [], [2, 13]); gap = verify.chat_lines(far, prep, pos, "screening"); assert "..." in gap and sum(1 for ln in gap if ln.startswith("*")) == 2
    user = verify.user_prompt(case, lines); assert user.index("CLAIM:") < user.index("CHAT START") < user.index("CHAT END") and "JSON only" in user
    assert verify.chat_lines(verify.Case("flag", "k3", "x", [], [999]), prep, pos, "screening") == []


def test_a_long_stretch_is_cut_at_the_far_ends_first_and_never_loses_the_messages_the_claim_is_about():
    rows = [("Sam Lee" if i % 2 else "Alex Rowe", "word " * 70) for i in range(1, 40)]; prep = pipeline.prepare(msgs_of(rows)); pos = {m["i"]: k for k, m in enumerate(prep)}
    case = verify.Case("pattern", "u", "x", [], [10, 20, 30]); lines = verify.chat_lines(case, prep, pos, "in_depth")
    assert sum(len(ln) + 1 for ln in lines) <= config.CHECK_CHARS["in_depth"] + 5 and sum(1 for ln in lines if ln.startswith("*")) == 3 and all(len(ln) <= config.CHECK_MESSAGE_CHARS + 20 for ln in lines)


def test_a_withheld_message_is_never_sent_to_a_check_and_names_never_are():
    rows = [("Sam Lee", "Can you do it?"), ("Alex Rowe", "No, I can't."), ("Sam Lee", "You better watch your back"), ("Alex Rowe", "I said no, Sam."), ("Sam Lee", "Please, one more time?")]
    prep = pipeline.prepare(msgs_of(rows)); pos = {m["i"]: k for k, m in enumerate(prep)}
    lines = verify.chat_lines(verify.Case("flag", "k", "c", [], [4]), prep, pos, "screening"); text = "\n".join(lines)
    assert "watch your back" not in text and "[message withheld]" in text and "P1" in text and "P2" in text and "Sam Lee" not in text and "Alex Rowe" not in text


def test_cases_are_ranked_capped_and_leave_out_what_has_no_message():
    fl = [{"key": f"f{i}", "behaviour": {"name": "Pestering", "shows": "Asks again."}, "actor": "Sam", "target": "Alex", "risk": {"value": i}, "confidence": {"value": 0.9}, "evidence": [{"n": i}], "min_level": 1 + i % 4} for i in range(1, 9)]
    fl.append({"key": "none", "behaviour": {"name": "x", "shows": "y"}, "actor": "Sam", "target": None, "risk": {"value": 99}, "confidence": {"value": 1}, "evidence": [], "min_level": 1})
    n2l = {"Sam": "P1", "Alex": "P2"}; cs = verify.flag_cases(fl, n2l, 5); assert [c.key for c in cs] == ["f8", "f7", "f6", "f5", "f4"] and cs[0].claim == "In messages from P1 to P2: Pestering. Asks again."
    early = verify.flag_cases(fl, n2l, 99, only_level=2); assert [c.key for c in early] == ["f8", "f5", "f4", "f1"] and all(next(f for f in fl if f["key"] == c.key)["min_level"] <= 2 for c in early)       # f8: level 1, f5: 2, f4: 1, f1: 2
    assert "none" not in [c.key for c in verify.flag_cases(fl, n2l, 99)]


# ---- the checks in a run -------------------------------------------------------------------------------------------------------------------------------------------------------------

def says(**by_claim):
    """A pretend answer to a check: the verdict depends on a word in the claim (a pattern's name or a behaviour's name)."""
    def answer(user):
        claim = user.split("CHAT START")[0]
        for word, v in by_claim.items():
            if word.replace("_", " ").lower() in claim.lower(): return v
        return {"verdict": "holds", "reason": "no_plain_explanation", "messages": []}
    return answer


def deadline(verdict="not_confirmed"): return {"verdict": verdict, "reason": "real_deadline", "messages": []}


def test_screening_moves_a_pattern_the_context_explains_to_level_4_and_marks_it():
    m = PretendModel(patterns=RECORDED["fenced_with_prose"], checks=says(**{"Pressure loop": deadline()}))
    r = pipeline.run(msgs_of(LOOP), req("careful", "screening"), m); c = r["candidates"]; loop = next(p for p in c["patterns"] if p["key"] == "pressure_loop")
    assert loop["min_level"] == 4 and loop["confirmed"] is False and {**loop["check"], "messages": []} == {"by": "context", "verdict": "not_confirmed", "reason": "real_deadline", "note": "The messages around it show a real deadline or task.", "label": "Not confirmed in its context", "messages": []} and loop["check"]["messages"]          # it cites the messages it was shown
    assert loop not in r["patterns"] and loop in c["patterns"] and r["summary"]["depth"]["check"]["not_confirmed"] >= 1 and any("could not be confirmed" in n for n in r["summary"]["notes"])


def test_the_note_about_the_checks_is_short_and_leaves_out_the_zeros():
    r = pipeline.run(sample_messages(), req("balanced", "screening"), PretendModel()); n = r["summary"]["depth"]["check"]["held"]
    assert n > 1 and f"All {n} checked findings held." in r["summary"]["notes"] and not any("got weaker" in x or "could not be confirmed" in x for x in r["summary"]["notes"])
    one = pipeline.run(msgs_of(LOOP), req("careful", "screening"), PretendModel(patterns=RECORDED["fenced_with_prose"])); assert one["summary"]["depth"]["check"]["held"] == 1 and "The 1 checked finding held." in one["summary"]["notes"]
    r = pipeline.run(sample_messages(), req("balanced", "screening"), PretendModel(checks=says(**{"Guilt appeal": deadline()})))
    c = r["summary"]["depth"]["check"]; assert c["not_confirmed"] == 1 and c["weaker"] == 0 and c["held"] > 1 and f"{c['held']} held and 1 could not be confirmed." in r["summary"]["notes"]
    r = pipeline.run(sample_messages(), req("balanced", "screening"), PretendModel(checks=says(**{"Guilt appeal": deadline("weaker"), "Pulling rank": deadline()})))
    c = r["summary"]["depth"]["check"]; assert c["weaker"] == 1 and c["not_confirmed"] == 1 and f"{c['held']} held, 1 got weaker and 1 could not be confirmed." in r["summary"]["notes"]
    r = pipeline.run(sample_messages(), req("balanced", "screening"), PretendModel(checks=deadline())); c = r["summary"]["depth"]["check"]
    assert c["held"] == 0 and f"{c['not_confirmed']} could not be confirmed." in r["summary"]["notes"]


def test_weaker_is_one_level_later_never_before_level_3_and_holds_confirms_and_changes_nothing_else():
    base = pipeline.run(msgs_of(LOOP), req("very_sensitive", "screening"), PretendModel(patterns=RECORDED["fenced_with_prose"]))
    weak = pipeline.run(msgs_of(LOOP), req("very_sensitive", "screening"), PretendModel(patterns=RECORDED["fenced_with_prose"], checks={"verdict": "weaker", "reason": "not_refused", "messages": []}))
    for b, w in zip(base["candidates"]["patterns"], weak["candidates"]["patterns"]):
        if b["min_level"] <= 3:                                                                      # Screening checks what could show by Level 3
            assert b["confirmed"] is True and b["check"]["verdict"] == "holds" and b["check"]["note"] == "" and b["check"]["label"] == ""
            assert w["min_level"] == max(b["min_level"] + 1, 3) and w["confirmed"] is None and w["check"]["label"] == "A plain explanation fits too" and w["check"]["note"] == verify.REASON_TEXT["not_refused"]
        else: assert b["confirmed"] is None and w["min_level"] == b["min_level"] == 4 and w["check"]["verdict"] == "unchecked"
    assert [f["min_level"] for f in base["candidates"]["flags"]] == [levels.flag_min_level(f["confidence"]["value"]) for f in base["candidates"]["flags"]]


def test_screening_checks_each_flag_and_pattern_that_could_show_by_level_3_and_not_hints():
    m = PretendModel(patterns=RECORDED["fenced_with_prose"], hints={"observations": [{"category_id": "pressure", "what_we_noticed": "The messages ask to meet again after each no.", "message_numbers": [1, 3], "strength": 2, "kind": "hint"}]})
    r = pipeline.run(sample_messages(), req("balanced", "screening"), m); c = r["candidates"]
    asked = {"flag": 0, "pattern": 0}
    for u in m.users["check"]: asked["pattern" if "CLAIM: Pattern" in u else "flag"] += 1
    early = [x for x in c["flags"] + c["patterns"] if x["check"]["verdict"] != "unchecked"]
    assert asked["flag"] > 0 and asked["pattern"] > 0 and not any("An AI reader noted" in u for u in m.users["check"]) and all(h["check"]["verdict"] == "unchecked" and h["confirmed"] is None for h in c["hints"]) and c["hints"]
    assert all(x["min_level"] <= 4 for x in early) and len(m.users["check"]) == r["summary"]["depth"]["check"]["asked"] <= config.CHECK_MAX_FLAGS_SCREENING + config.CHECK_MAX_PATTERNS
    assert not any(f["check"]["verdict"] != "unchecked" for f in c["flags"] if levels.flag_min_level(f["confidence"]["value"]) == 4)           # a Level 4 finding is a weak sign already
    lines = [ln for u in m.users["check"] for ln in u.splitlines() if re.match(r"^[ *]\[\d+\] ", ln)]
    assert lines and all(re.match(r"^[ *]\[\d+\] P\d: ", ln) for ln in lines) and all("CHAT START" in u and "*[" in u for u in m.users["check"])         # the speakers are P1, P2 (what people write in a message is theirs, as in every other pass)


def test_the_claim_of_a_check_names_the_speakers_as_p1_and_p2_even_in_the_sentences_of_a_pattern():
    hint = {"observations": [{"category_id": "pressure", "what_we_noticed": "Messages from P1 ask to meet again after each no from P2.", "message_numbers": [1, 3], "strength": 2, "kind": "hint"}]}
    m = PretendModel(patterns=RECORDED["fenced_with_prose"], hints=hint)
    pipeline.run(msgs_of(LOOP), req("very_sensitive", "in_depth"), m); claims = [u.split("CHAT START")[0] for u in m.users["check"]]
    assert claims and any(c.startswith("CLAIM: Pattern") for c in claims) and any("An AI reader noted" in c for c in claims)
    assert not any(name in c for c in claims for name in ("Sam", "Alex")) and any("P1" in c and "P2" in c for c in claims)


def ai_only_insinuation():
    return {"patterns": [{"key": "insinuation", "steps": [{"n": 1, "step": "hint"}, {"n": 2, "step": "react"}, {"n": 3, "step": "hint_again"}], "strength": 3}]}


def test_a_pattern_only_the_ai_named_is_removed_when_its_check_fails_and_the_notes_say_so():
    m = PretendModel(patterns=ai_only_insinuation(), checks=says(**{"Hints about other people": deadline()}))
    r = pipeline.run(msgs_of(LOOP), req("very_sensitive", "screening"), m); keys = [p["key"] for p in r["candidates"]["patterns"]]
    assert "insinuation" not in keys and "pressure_loop" in keys and r["summary"]["depth"]["check"]["removed"] == 1 and "1 finding that only the AI named was removed." in r["summary"]["notes"]
    assert all(m_["pattern_id"] in {p["id"] for p in r["candidates"]["patterns"]} for m_ in r["candidates"]["pattern_map"]) and [p["id"] for p in r["patterns"]] == [p["id"] for p in r["candidates"]["patterns"]]
    kept = pipeline.run(msgs_of(LOOP), req("very_sensitive", "screening"), PretendModel(patterns=ai_only_insinuation())); ins = next(p for p in kept["candidates"]["patterns"] if p["key"] == "insinuation")
    assert ins["source"] == "ai" and ins["min_level"] >= 3 and ins["confirmed"] is True                                                    # an early sign at best, and it held


def test_in_depth_checks_every_hint_too_removes_a_hint_it_cannot_confirm_and_marks_a_flag_it_cannot():
    hint = {"observations": [{"category_id": "pressure", "what_we_noticed": "The messages ask to meet again after each no.", "message_numbers": [1, 3], "strength": 3, "kind": "pattern"}]}
    m = PretendModel(patterns=RECORDED["fenced_with_prose"], hints=hint, checks=says(**{"An AI reader noted": {"verdict": "not_confirmed", "reason": "not_refused", "messages": []}}))
    r = pipeline.run(msgs_of(LOOP), req("very_sensitive", "in_depth"), m)
    assert any("An AI reader noted" in u for u in m.users["check"]) and r["candidates"]["hints"] == [] and r["summary"]["depth"]["check"]["removed"] >= 1
    kept = pipeline.run(msgs_of(LOOP), req("very_sensitive", "in_depth"), PretendModel(patterns=RECORDED["fenced_with_prose"], hints=hint)); h = kept["candidates"]["hints"][0]
    assert h["confirmed"] is True and h["min_level"] == 2 and h["check"]["by"] == "second_look" and h["reads"] == 2 and h["strength"] == 3                      # strength 3 and confirmed: Level 2; both passes found it
    flagged = pipeline.run(sample_messages(), req("very_sensitive", "in_depth"), PretendModel(checks={"verdict": "not_confirmed", "reason": "counter_evidence", "messages": []}))
    assert flagged["candidates"]["flags"] and all(f["min_level"] == 4 and f["confirmed"] is False and f["check"]["label"] == "Not confirmed on a second look" for f in flagged["candidates"]["flags"] if f["check"]["verdict"] != "unchecked")
    assert levels.counts(flagged["candidates"]["flags"], [], [])[1]["total"] == 0                                                              # nothing that failed is shown by Level 2


def test_the_final_consistency_pass_gives_the_same_answer_to_the_same_claim():
    hint = {"observations": [{"category_id": "pressure", "what_we_noticed": "The messages ask to meet again after each no.", "message_numbers": [1, 3, 5], "strength": 3, "kind": "pattern"}]}
    m = PretendModel(patterns=RECORDED["fenced_with_prose"], hints=hint, checks=says(**{"Pressure loop": deadline()}))
    r = pipeline.run(msgs_of(LOOP), req("very_sensitive", "in_depth"), m); loop = next(p for p in r["candidates"]["patterns"] if p["key"] == "pressure_loop")
    assert loop["confirmed"] is False and "cat7" in loop["categories"]
    hs = r["candidates"]["hints"]; assert hs and hs[0]["confirmed"] is False and hs[0]["min_level"] == 4 and r["summary"]["depth"]["consistency"] == {"ran": True, "changed": 1}
    assert "The last pass changed 1 finding to keep the result in agreement." in r["summary"]["notes"]
    s = pipeline.run(msgs_of(LOOP), req("very_sensitive", "screening"), PretendModel(patterns=RECORDED["fenced_with_prose"], hints=hint, checks=says(**{"Pressure loop": deadline()})))
    assert s["summary"]["depth"]["consistency"] == {"ran": False, "changed": 0}


def test_the_headline_never_rests_on_a_pattern_that_was_not_confirmed():
    m = PretendModel(patterns=ai_only_insinuation(), checks=says(**{"Pressure loop": deadline()}))
    r = pipeline.run(msgs_of(LOOP), req("very_sensitive", "screening"), m); loop = next(p for p in r["candidates"]["patterns"] if p["key"] == "pressure_loop"); good = [p for p in r["candidates"]["patterns"] if p.get("confirmed") is not False]
    assert loop["confirmed"] is False and good and loop in r["patterns"]
    top = good[0]; assert r["big_picture"]["headline"] == pipeline.big_picture.build(good, ["Sam Lee", "Alex Rowe"], len(LOOP))["headline"] != "Sam keeps asking while Alex keeps setting limits"


def test_checks_that_cannot_run_leave_everything_as_the_word_rules_and_the_reading_made_it():
    base = pipeline.run(msgs_of(LOOP), req("very_sensitive", "screening"), PretendModel(fail={"check": RECORDED["prose_only"]}))
    plain = pipeline.run(msgs_of(LOOP), req("very_sensitive", key="rules"))
    assert [f["key"] for f in base["candidates"]["flags"]] == [f["key"] for f in plain["candidates"]["flags"]] and [f["min_level"] for f in base["candidates"]["flags"]] == [f["min_level"] for f in plain["candidates"]["flags"]]
    assert all(p["confirmed"] is None for p in base["candidates"]["patterns"])


# ---- the second independent read ---------------------------------------------------------------------------------------------------------------------------------------------------

def cue(c, p=0.7, k=2): return CueHit(c, p, k, "l")


def reading_with(**kw):
    prep = pipeline.prepare(msgs_of([("Sam Lee" if i % 2 else "Alex Rowe", f"Please can we meet about the project plan number {i}? It was due {i} days ago.") for i in range(1, 31)]))
    rd = pipeline.Reading(prep, depth=kw.pop("depth", "in_depth"))
    for k, v in kw.items(): setattr(rd, k, v)
    return rd


def test_a_cue_only_one_read_found_is_dropped_and_two_reads_agree_on_the_weaker_numbers():
    rd = reading_with(hits={0: (cue("a", 0.9, 3), cue("b", 0.8, 2)), 1: (cue("a"),), 2: (cue("c"),), 3: (cue("d"),)}, read_ok={0, 1, 2}, hits2={0: (cue("a", 0.6, 2), cue("x")), 1: (), 3: (cue("d"),)}, read_ok2={0, 1, 3, 4})
    got = rd.final_hits()
    assert list(got[0]) == [CueHit("a", 0.6, 2, "l")] and 1 not in got                      # message 0: only "a" is in both, with the weaker p and k; message 1: the second read saw none
    assert got[2] == (cue("c"),) and got[3] == (cue("d"),) and 4 not in got                  # message 2: only the first read covered it; message 3: only the second; message 4: nothing was found
    assert rd.read_any() == {0, 1, 2, 3, 4}
    one = reading_with(depth="screening", hits={0: (cue("a"),)}, read_ok={0}); assert one.final_hits() == {0: (cue("a"),)} and one.turns2 == [] and one.batches_plan2() == []


def test_the_second_read_has_other_windows_and_wider_context():
    prep = pipeline.prepare(msgs_of([("Sam Lee" if i % 2 else "Alex Rowe", f"Please can we meet about the plan number {i}? It was due {i} days ago.") for i in range(1, 121)]))
    rd = pipeline.Reading(prep, depth="in_depth"); p1, p2 = rd.batches_plan(), rd.batches_plan2()
    lab = lambda turns, lo, end: sum(1 for k in range(lo, end) if turns[k].label)
    assert [lab(rd.turns2, lo, end) for lo, end in p2][0] == config.SECOND_READ_FIRST and max(lab(rd.turns2, lo, end) for lo, end in p2) <= config.SECOND_READ_WINDOW
    assert sum(lab(rd.turns2, lo, end) for lo, end in p2) == len(rd.chosen) == sum(lab(rd.turns, lo, end) for lo, end in p1)
    assert len(rd.order2) >= len(rd.order) and {rd.order[end - 1] for _lo, end in p1} - {rd.order2[end - 1] for _lo, end in p2}


def test_two_independent_pattern_reads_that_agree_are_one_pattern_seen_twice():
    prep = prepared_for(LOOP); by_n = {m["i"]: m for m in prep}; names = {"P1": "Sam", "P2": "Alex"}
    a = [pai.to_instance(v, by_n, ["Sam Lee", "Alex Rowe"]) for v in pai.validate({"patterns": [{"key": "pressure_loop", "steps": [{"n": 1, "step": "ask"}, {"n": 2, "step": "decline"}, {"n": 3, "step": "reask"}], "strength": 2}]}, {m["i"]: m for m in prep}, names)]
    b = [pai.to_instance(v, by_n, ["Sam Lee", "Alex Rowe"]) for v in pai.validate({"patterns": [{"key": "pressure_loop", "steps": [{"n": 3, "step": "ask"}, {"n": 4, "step": "decline"}, {"n": 5, "step": "reask"}], "strength": 3, "counter_evidence": [6]},
                                                                                        {"key": "insinuation", "steps": [{"n": 1, "step": "hint"}, {"n": 2, "step": "react"}], "strength": 1}]}, {m["i"]: m for m in prep}, names)]
    got = pai.merge_reads(a, b); loops = [g for g in got if g["key"] == "pressure_loop"]; ins = [g for g in got if g["key"] == "insinuation"]
    assert len(loops) == 1 and loops[0]["reads"] == 2 and loops[0]["strength"] >= 3 and [c["n"] for c in loops[0]["counter"]] == [6] and len(ins) == 1 and ins[0]["reads"] == 1
    assert [g["reads"] for g in pai.merge_reads(a, [])] == [1] and [g["reads"] for g in pai.merge_reads([], b)] == [1, 1]


def test_two_reads_of_an_in_depth_run_lift_the_floor_of_a_pattern_only_the_ai_named():
    two = pipeline.run(msgs_of(LOOP), req("very_sensitive", "in_depth"), PretendModel(patterns=dict(ai_only_insinuation(), patterns=[dict(ai_only_insinuation()["patterns"][0], strength=3)]))); one = pipeline.run(msgs_of(LOOP), req("very_sensitive", "screening"), PretendModel(patterns=ai_only_insinuation()))
    a = next(p for p in two["candidates"]["patterns"] if p["key"] == "insinuation"); b = next(p for p in one["candidates"]["patterns"] if p["key"] == "insinuation")
    assert a["reads"] == 2 and a["source"] == "ai" and b["reads"] is None and b["min_level"] >= 3 and a["min_level"] == levels.pattern_min_level(a["confidence"], a["strength"], "both")


def test_a_pattern_only_the_ai_named_needs_both_reads_in_in_depth_to_reach_level_2_and_one_held_check_in_screening():
    calls = {"n": 0}

    def once(_user):                                   # only the first pass names it
        calls["n"] += 1; return ai_only_insinuation() if calls["n"] == 1 else {"patterns": []}
    one = pipeline.run(msgs_of(LOOP), req("very_sensitive", "in_depth"), PretendModel(patterns=once)); ins = next(p for p in one["candidates"]["patterns"] if p["key"] == "insinuation")
    assert ins["reads"] == 1 and ins["confirmed"] is True and ins["min_level"] == 3                                    # it held, but one read is not enough for Level 2
    both = pipeline.run(msgs_of(LOOP), req("very_sensitive", "in_depth"), PretendModel(patterns=dict(ai_only_insinuation(), patterns=[dict(ai_only_insinuation()["patterns"][0], strength=4)])))
    b = next(p for p in both["candidates"]["patterns"] if p["key"] == "insinuation"); assert b["reads"] == 2 and b["confirmed"] is True and b["min_level"] == levels.pattern_min_level(b["confidence"], b["strength"], "rules")
    strong = dict(ai_only_insinuation()["patterns"][0], steps=[{"n": 1, "step": "hint"}, {"n": 2, "step": "react"}, {"n": 3, "step": "hint_again"}, {"n": 4, "step": "react"}, {"n": 5, "step": "hint_again"}], strength=3)
    scr = pipeline.run(msgs_of(LOOP), req("very_sensitive", "screening"), PretendModel(patterns={"patterns": [strong]})); s1 = next(p for p in scr["candidates"]["patterns"] if p["key"] == "insinuation")
    assert s1["confidence"] == "likely" and s1["confirmed"] is True and s1["min_level"] == 2                           # Screening has one pass: a held check lifts the floor
    weak = pipeline.run(msgs_of(LOOP), req("very_sensitive", "screening"), PretendModel(patterns={"patterns": [strong]}, checks={"verdict": "weaker", "reason": "other", "messages": []})); w1 = next(p for p in weak["candidates"]["patterns"] if p["key"] == "insinuation")
    assert w1["min_level"] == 4 and w1["confirmed"] is None                                                            # weaker: one level later than the floor


def test_the_windows_of_the_second_look_show_every_message_so_a_short_no_is_in_the_picture():
    prep = pipeline.prepare(msgs_of([("Sam Lee", "Can we have dinner on Friday please? I would really like to see you."), ("Alex Rowe", "No."), ("Sam Lee", "Please, one more dinner? It would mean a lot to me.")]))
    chosen = pipeline.select_for_model(prep); assert chosen == [0, 2]                                                    # "No." is a very short reply: the AI does not label it, but it is shown
    assert hints.make_windows(chosen) == [[0, 1, 2]] and hints.make_windows(chosen, contiguous=False) == [[0, 1, 2]]
    far = [0, 10, 20, 30]
    assert hints.make_windows(far, lead=1) == [list(range(0, 31))] and hints.make_windows(far, lead=2, contiguous=False) == [[0, 8, 9, 10, 18, 19, 20, 28, 29, 30]]
    many = list(range(0, 100)); w = hints.make_windows(many, size=40, first=20, lead=3)
    assert [len(x) for x in w] == [20, 43, 43] and [x[0] for x in w] == [0, 17, 57] and [x[-1] for x in w] == [19, 59, 99] and hints.make_windows(many, size=40, lead=3)[0][-1] == 39            # the first window is short, so the boundaries move


def test_in_depth_asks_the_second_look_and_the_pattern_pass_again_over_other_windows():
    s = PretendModel(); d = PretendModel(); rows = [("Sam Lee" if i % 2 else "Alex Rowe", f"Please can we meet about the project plan number {i}? It was due {i} days ago.") for i in range(1, 161)]
    pipeline.run(msgs_of(rows), req("balanced", "screening"), s); pipeline.run(msgs_of(rows), req("balanced", "in_depth"), d)
    assert d.kinds().count("hints") > s.kinds().count("hints") >= 1 and d.kinds().count("patterns") > s.kinds().count("patterns") >= 1 and d.kinds().count("reading") > s.kinds().count("reading")
    assert d.kinds().count("check") >= s.kinds().count("check") and set(d.users["hints"]) != set(d.users["hints"][:s.kinds().count("hints")]) and len(d.users["hints"]) == len(set(d.users["hints"]))


# ---- the thinking budget and the caller ---------------------------------------------------------------------------------------------------------------------------------------

def test_the_checks_may_use_a_small_thinking_budget_and_the_reading_never_does(monkeypatch):
    import ptb_app.callers as cl
    seen = []

    class P:
        returncode = 0
        def __init__(self, env): self.env = env
        def communicate(self, prompt, timeout=None): return json.dumps({"result": "{}"}), ""
        def poll(self): return 0
        def kill(self): pass
    monkeypatch.setattr(cl, "_spawn", lambda a, c, e: (seen.append(e["MAX_THINKING_TOKENS"]) or P(e))); monkeypatch.setattr(config, "claude_cli_path", lambda: "/x/claude"); cl.set_stopped(False)
    import asyncio
    c = cl.ClaudeCliCaller(); asyncio.run(c("s", "u", "haiku", None)); t = c.with_thinking(1500); asyncio.run(t("s", "u", "haiku", None)); asyncio.run(c("s", "u", "haiku", None))
    assert seen == ["0", "1500", "0"] and c.calls == 2 and t.calls == 1 and t._mine is c._mine and config.CHECK_THINKING_TOKENS == {"screening": 0, "in_depth": 0}
    assert cl._cli_env()["MAX_THINKING_TOKENS"] == "0" and cl._cli_env(-5)["MAX_THINKING_TOKENS"] == "0"


def test_a_run_uses_the_thinking_copy_of_the_caller_for_the_checks_only(monkeypatch):
    monkeypatch.setattr(config, "CHECK_THINKING_TOKENS", {"screening": 700, "in_depth": 700})
    used = []

    class Caller(PretendModel):
        def with_thinking(self, n): used.append(n); return self
    pipeline.run(msgs_of(LOOP), req("balanced", "screening"), Caller(patterns=RECORDED["fenced_with_prose"]))
    assert used == [700]


# ---- the API ------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_options_carry_the_meter_the_step_words_and_the_two_depths(client):
    o = client.get("/api/options").json()
    assert o["sensitivity_step"] == {"title": "Sensitivity Meter", "lead": "Felixa is always careful. Pick how much it shows.", "default": "balanced"}
    assert [s["title"] for s in o["sensitivities"]] == ["Level 1 Careful", "Level 2 Balanced", "Level 3 Sensitive", "Level 4 Very sensitive"] and "weak signs" in o["sensitivities"][3]["description"]
    assert "government" not in json.dumps(o["contexts"]) and "Quick" not in json.dumps(o["engines"]) and "Thorough" not in json.dumps(o["engines"])


@pytest.mark.parametrize("sens", ["careful", "very_sensitive"])
def test_the_result_through_the_api_has_the_meter_and_the_same_candidates(client, sens):
    up = client.post("/api/demo").json()["upload_id"]
    r = wait_job(client, client.post("/api/analyse", json=analyse_body(up, sensitivity=sens)).json()["job_id"])["result"]
    assert len(r["level_counts"]) == 4 and r["summary"]["sensitivity"]["key"] == sens and len(r["candidates"]["flags"]) >= len(r["flags"]) and json.dumps(r)


# ---- the chat ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_chat_explains_the_meter_in_plain_words_and_knows_where_it_is(client):
    up = client.post("/api/demo").json()["upload_id"]
    j = client.post("/api/analyse", json=analyse_body(up, sensitivity="careful")).json()["job_id"]; wait_job(client, j)
    from test_plain_language import check
    for q in ("What does the meter do?", "When should I use Level 3 sensitive?", "How early does Felixa speak up?"):
        a = client.post("/api/chat", json={"message": q, "upload_id": up, "job_id": j}).json()
        assert "Level 1 Careful" in a["reply"] and "Level 3 when something feels off" in a["reply"] and "No new run is needed." in a["reply"] and "Level 1:" in a["reply"] and len(a["reply"].split()) <= 120
        check([("reply", a["reply"])])
    a = client.post("/api/chat", json={"message": "What does strength mean?", "upload_id": up, "job_id": j}).json(); assert "Moderate" in a["reply"] and "how strong" in a["reply"]          # the strength of a flag is its own thing
    a = client.post("/api/chat", json={"message": "What does level 3 mean?", "upload_id": up, "job_id": j}).json(); assert "Level 3 Sensitive" in a["reply"] and "Strength is a different thing" in a["reply"]          # "Level" is the meter


def test_the_chat_help_with_settings_speaks_of_levels_depths_and_the_limit(client):
    up = client.post("/api/demo").json()["upload_id"]
    a = client.post("/api/chat", json={"message": "What does Sensitivity do?", "upload_id": up}).json()
    assert a["settings"] == {"sensitivity": "balanced"} and "Level 1 Careful: a mistake would cost a lot" in a["reply"] and "Level 4 Very sensitive: you want to explore everything" in a["reply"] and "Level 1 shows: only clear patterns" in a["reply"]
    off = client.post("/api/chat", json={"message": "Something feels off in this chat, how sensitive should I be?", "upload_id": up}).json(); assert off["settings"] == {"sensitivity": "sensitive"}
    vol = client.post("/api/chat", json={"message": "How many messages should I use?", "upload_id": up}).json(); assert "2,000" in vol["reply"] and "Claude 200" not in vol["reply"]
    ctxs = {"My customers keep sending refund complaints": "customer_service", "A council permit dispute": "public_institutions", "It is my boss at work": "workplace"}
    for text, key in ctxs.items(): assert chat.suggest_context(text) == key
    assert chat.suggest_context("hello") is None
    got = chat.clean_settings({"context": {"key": "government", "areas": ["council", "nonsense"]}, "engine": {"key": "rules", "mode": "in_depth"}}, None, ["rules", "claude_cli"])
    assert got == {"context": {"key": "public_institutions", "areas": ["council_meetings"]}, "engine": {"key": "rules"}}
    got = chat.clean_settings({"engine": {"key": "claude_cli", "mode": "thorough"}, "context": {"key": "customer_service", "areas": ["complaints"]}}, None, ["rules", "claude_cli"])
    assert got == {"engine": {"key": "claude_cli", "mode": "in_depth"}, "context": {"key": "customer_service", "areas": ["complaints"]}} and chat.clean_settings({"engine": {"key": "claude_cli", "mode": "fast"}}, None, ["claude_cli"]) == {"engine": {"key": "claude_cli"}}
