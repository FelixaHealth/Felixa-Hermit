"""The pattern library and the big picture: every text is short and plain, never labels a person, never says what a person thinks, wants or means."""
import re
import pytest

from ptb_app import big_picture, categories, hints, patterns, pattern_detect as pd

JARGON = re.compile(r"\b(cues?|specs?|specifications?|hand-?off|candidates?|tiers?|in context|shadow|bands?|heuristics?|dyad|attachment style|gaslight\w*|narciss\w*)\b", re.I)
MAX_WORDS = 25
REQUIRED = {"pressure_loop", "pursue_withdraw", "push_pull", "guilt_cycle", "love_bombing", "intermittent_reward", "future_faking", "moving_goalposts", "side_channel", "insinuation", "boundary_testing",
            "hot_cold", "deflect_clarity", "bargaining", "charm_then_ask", "blame_shifting", "silence_pressure", "isolation_nudging"}
NEW = {"tit_for_tat", "criticism_cascade", "failed_repair", "pile_on", "scapegoating", "ignored_in_group", "help_unanswered", "dissent_shut_down", "mood_spread", "us_vs_them", "ultimatum_ladder", "tilt_spiral"}          # added 2026-11-26
NEW2 = {"insult_after_missed_promise", "contempt_after_question", "conditional_threat", "pressure_to_hostility", "debt_then_attack"}          # the second batch, added 2026-11-26: Toxic-level, new, not validated
GROUP = {"pile_on": ("joining",), "scapegoating": ("joining",), "ignored_in_group": ("others",), "help_unanswered": ("group",), "dissent_shut_down": ("group",), "mood_spread": ("others",), "us_vs_them": ("group",)}


def texts(p):
    yield "name", p["name"]; yield "definition", p["definition"]; yield "function", p["function"]; yield "why", p["why_confusing"]
    for k in ("mechanism", "alternatives", "what_to_check"):
        for t in p[k]: yield k, t
    for s in p["step_defs"]: yield "step", s["text"].format(who="Sam", other="Alex"); yield "label", s["label"]
    for r in p["roles"]: yield "role", r["label"]


def test_the_library_has_the_required_patterns_with_everything_the_page_needs():
    assert REQUIRED <= set(patterns.KEYS) and NEW <= set(patterns.KEYS) and NEW2 <= set(patterns.KEYS) and len(patterns.KEYS) >= 18 and len(set(patterns.KEYS)) == len(patterns.KEYS)
    assert len(patterns.KEYS) == 39 and patterns.KEYS[:22] == tuple(k for k in patterns.KEYS if k not in NEW | NEW2) and set(patterns.KEYS[22:34]) == NEW and set(patterns.KEYS[34:]) == NEW2          # the 22 older entries first and unchanged, then the 12, then the 5
    for p in patterns.LIBRARY:
        assert 3 <= len(p["mechanism"]) <= 6, p["key"]
        assert 2 <= len(p["alternatives"]) <= 3 and 2 <= len(p["what_to_check"]) <= 3 and len(p["roles"]) >= 2 and p["step_defs"] and p["categories"]
        assert all(c in categories.IDS for c in p["categories"])
        roles = {r["key"] for r in p["roles"]}
        assert all(s["role"] in roles for s in p["step_defs"]) and len({s["key"] for s in p["step_defs"]}) == len(p["step_defs"])
        assert p["function"].strip() and p["why_confusing"].strip() and p["definition"].strip()


def test_library_wording_is_plain_and_never_judges_a_person():
    for p in patterns.LIBRARY:
        for where, t in texts(p):
            assert not JARGON.search(t), (p["key"], where, t)
            assert not hints._INTENT.search(t), (p["key"], where, t)                       # no intent, motive or diagnosis words
            assert not hints._PERSON_LABEL.search(t), (p["key"], where, t)
            for sent in re.split(r"(?<=[.!?])\s+", t):
                assert len(sent.split()) <= MAX_WORDS, (p["key"], where, sent)
    from ptb_app import chat
    for p in patterns.LIBRARY:
        for where, t in texts(p): assert not chat._LABEL_IN_REPLY.search(t) and not chat._JUDGE.search(t), (p["key"], where, t)


def test_generic_options_hold_no_personal_text():
    opts = patterns.options(); assert [o["key"] for o in opts] == list(patterns.KEYS)
    assert all(set(o) == {"key", "name", "definition", "roles", "mechanism", "function", "why_confusing", "alternatives", "what_to_check", "categories", "steps"} for o in opts)


def test_step_text_names_the_person_and_falls_back_safely():
    assert patterns.step_text("pressure_loop", "ask", "Sam") == "Sam asks for something"
    assert "Sam" in patterns.step_text("pressure_loop", "nonsense", "Sam") and patterns.role_label("pressure_loop", "asking") == "the one asking"


# ---- big picture -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------

LOOP = [("Sam", "Can we have dinner on Friday please?"), ("Alex", "I already have plans, not like this."), ("Sam", "Please, one more dinner."), ("Alex", "Not right now."),
        ("Sam", "Please say yes."), ("Alex", "I'd love to see you though."), ("Sam", "Can we meet Tuesday then?"), ("Alex", "I'm going to step back."), ("Sam", "Please. Can we talk tonight?")]


def api(rows, sens="balanced"):
    msgs = [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows, 1)]
    return pd.to_api(pd.select(pd.detect(msgs), sens), [])[0]


def test_big_picture_shape_names_and_counts():
    bp = big_picture.build(api(LOOP), ["Sam Lee", "Alex Rowe"], 9)
    assert set(bp) == {"headline", "paragraph", "dynamics", "other_explanations", "what_to_check", "source"} and bp["source"] == "template"
    assert bp["headline"] == "Sam keeps asking while Alex keeps setting limits"
    assert "9 messages" in bp["paragraph"] and "nothing here is proven" in bp["paragraph"] and 3 <= len(re.split(r"(?<=[.!?])\s+", bp["paragraph"])) <= 5
    assert 1 <= len(bp["dynamics"]) <= 4 and all(set(d) == {"label", "detail"} for d in bp["dynamics"])
    assert 2 <= len(bp["other_explanations"]) <= 3 and 2 <= len(bp["what_to_check"]) <= 3
    for t in [bp["headline"], bp["paragraph"], *bp["other_explanations"], *bp["what_to_check"], *[d["detail"] for d in bp["dynamics"]]]:
        assert not hints._INTENT.search(t) and not hints._PERSON_LABEL.search(t) and not JARGON.search(t), t
        for sent in re.split(r"(?<=[.!?])\s+", t): assert len(sent.split()) <= 32, sent


def test_big_picture_without_patterns_is_honest():
    bp = big_picture.build([], ["Sam", "Alex"], 40)
    assert "No clear pattern" in bp["headline"] and "does not mean all is well" in bp["paragraph"] and bp["dynamics"] == [] and len(bp["other_explanations"]) >= 2 and len(bp["what_to_check"]) >= 2


def test_big_picture_says_both_sides_when_both_send_mixed_signals():
    rows = []
    for k in range(4):
        rows += [("Sam", "I'd love to see you."), ("Alex", "Great!"), ("Sam", "I can't tonight, sorry."), ("Alex", "Ok."), ("Alex", "It was great talking."), ("Sam", "Same."), ("Alex", "I'm not ready for more."), ("Sam", "Ok.")]
    plist = [p for p in api(rows, "very_sensitive")]
    bp = big_picture.build(plist, ["Sam", "Alex"], len(rows))
    assert bp["headline"] and "mixed" in " ".join(d["label"].lower() for d in bp["dynamics"]) or "mixed" in bp["paragraph"].lower()


def test_first_names_only_when_clear():
    assert big_picture.first_names(["Sam Lee", "Alex Rowe"]) == {"Sam Lee": "Sam", "Alex Rowe": "Alex"}
    assert big_picture.first_names(["Sam Lee", "Sam Rowe"]) == {"Sam Lee": "Sam Lee", "Sam Rowe": "Sam Rowe"}
    assert big_picture.first_names(["Sam", "Alex"]) == {"Sam": "Sam", "Alex": "Alex"}


def test_new_library_patterns_apology_repeat_and_probing():
    for k in ("apology_repeat", "probing"):
        p = patterns.BY_KEY[k]
        assert 3 <= len(p["mechanism"]) <= 6 and p["step_defs"] and p["min_steps"] >= 2 and k in big_picture.HEADLINES and k in big_picture.LINE


def test_big_picture_says_both_sides_when_one_side_pushes_and_pulls_and_the_other_sends_mixed_signals():
    def pat(key, roles): return {"key": key, "roles": roles, "repeats": 3, "span": {"from_n": 2, "to_n": 40}, "counter_evidence": []}
    bp = big_picture.build([pat("push_pull", {"mover": "Sam Lee", "other": "Alex Rowe"}), pat("hot_cold", {"sender": "Alex Rowe", "other": "Sam Lee"})], ["Sam Lee", "Alex Rowe"], 80)
    assert "Both sides send mixed signals" in bp["paragraph"]
    one_side = big_picture.build([pat("push_pull", {"mover": "Sam Lee", "other": "Alex Rowe"})], ["Sam Lee", "Alex Rowe"], 80)
    assert "Both sides" not in one_side["paragraph"]


# ---- what kind of move each step is (for the little pictures on the page) ---------------------------------------------------------------------------------------------------------

def test_every_step_has_a_kind_from_the_closed_list_and_every_pattern_is_covered():
    assert patterns.STEP_TYPE_NAMES == ("pull", "push", "ask", "limit", "guilt", "promise", "deflect", "other")
    assert set(patterns.STEP_TYPES) == set(patterns.KEYS)
    for p in patterns.LIBRARY:
        assert set(patterns.STEP_TYPES[p["key"]]) == {s["key"] for s in p["step_defs"]}, p["key"]                    # not one step is left out, not one is made up
        for s in p["step_defs"]: assert s["type"] in patterns.STEP_TYPE_NAMES and patterns.step_type(p["key"], s["key"]) == s["type"], (p["key"], s["key"])
    assert patterns.step_type("pressure_loop", "nonsense") == "other" and patterns.step_type("nonsense", "ask") == "other"


def test_the_kinds_say_what_the_step_does():
    t = patterns.step_type
    assert [t("pressure_loop", k) for k in ("ask", "decline", "reask", "stepback", "ask_after")] == ["ask", "limit", "ask", "limit", "ask"]
    assert [t("push_pull", k) for k in ("pull", "distance", "chase")] == ["pull", "push", "ask"] and [t("hot_cold", k) for k in ("warm", "cool", "warm_again")] == ["pull", "push", "pull"]
    assert t("guilt_cycle", "guilt") == "guilt" and t("future_faking", "promise") == "promise" and t("future_faking", "promise_again") == "promise" and t("bargaining", "offer") == "promise"
    assert t("deflect_clarity", "deflect") == "deflect" and t("reframe_no", "reframe") == "deflect" and t("blame_shifting", "blame") == "deflect"
    assert t("asking_after_stepback", "stepback") == "limit" and t("asking_after_stepback", "ask_after") == "ask" and t("boundary_testing", "limit") == "limit"
    kinds = {s["type"] for p in patterns.LIBRARY for s in p["step_defs"]}; assert kinds == set(patterns.STEP_TYPE_NAMES)        # every kind is used, so the legend has no empty entry


def test_options_and_results_carry_the_kind(client):
    o = client.get("/api/options").json()
    assert all(s["type"] in patterns.STEP_TYPE_NAMES for p in o["patterns"] for s in p["steps"]) and all(set(s) == {"key", "role", "label", "type"} for p in o["patterns"] for s in p["steps"])
    from ptb_app import pipeline
    rows = [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate([("Sam Lee", "Can we have dinner on Friday please?"), ("Alex Rowe", "I already have plans, not like this."), ("Sam Lee", "Please, one more dinner."),
                                                                                  ("Alex Rowe", "Not right now."), ("Sam Lee", "After everything I have done for you, this hurts."), ("Sam Lee", "Please say yes.")], 1)]
    r = pipeline.run(rows, dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="very_sensitive", engine={"key": "rules"}, context={"key": "general", "areas": []}))
    steps = [s for p in r["patterns"] for s in p["mechanism"]["steps"]]; assert steps and all(s["type"] == patterns.step_type(next(p["key"] for p in r["patterns"] if s in p["mechanism"]["steps"]), s["step"]) for s in steps)


# ---- the 12 patterns added on 2026-11-26 ---------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_new_patterns_have_three_steps_at_least_and_the_group_ones_say_who_can_play_which_role():
    for k in NEW:
        p = patterns.BY_KEY[k]; assert p["min_steps"] == 3 and len(p["step_defs"]) >= 3 and len(p["roles"]) >= 2 and p["short"], k
        assert set(p["multi_roles"]) == set(GROUP.get(k, ())) and set(p["multi_roles"]) <= set(p["role_keys"]), k
        if p["other_role"]: assert p["other_role"] in p["role_keys"]
        assert all(s["role"] in p["role_keys"] for s in p["step_defs"]) and all(any(s["role"] == r for s in p["step_defs"]) for r in p["role_keys"]), k          # no role without a step (the outside group of us_vs_them is not a speaker)
    assert {k for k in NEW if patterns.BY_KEY[k]["min_people"] == 3} == {"pile_on", "scapegoating", "ignored_in_group", "help_unanswered", "dissent_shut_down", "mood_spread"}
    assert patterns.BY_KEY["pile_on"]["other_role"] == "target" and patterns.BY_KEY["scapegoating"]["other_role"] == "target"
    assert all(not patterns.BY_KEY[k]["multi_roles"] and patterns.BY_KEY[k]["min_people"] == 2 and not patterns.BY_KEY[k]["other_role"] for k in patterns.KEYS if k not in NEW)          # the older entries use the defaults


def test_the_second_batch_is_toxic_level_pair_patterns_and_says_that_a_threat_of_harm_is_also_high_risk():
    for k in NEW2:
        p = patterns.BY_KEY[k]; assert p["min_steps"] == 3 and len(p["step_defs"]) >= 4 and len(p["roles"]) == 2 and p["short"] and not p["multi_roles"] and p["min_people"] == 2 and not p["other_role"], k
        assert all(any(s["role"] == r for s in p["step_defs"]) for r in p["role_keys"]), k
    text = " ".join(patterns.BY_KEY["conditional_threat"]["what_to_check"])
    assert "physical harm" in text and "High Risk" in text and "also" in text          # the shape is described here; a threat of physical harm stays High Risk and is read there
    assert not any(re.search(r"\b(?:kill|hurt|beat|stab|shoot|punch)\w*", t, re.I) for _w, t in texts(patterns.BY_KEY["conditional_threat"])), "the library text names the shape, never wording of harm"
    assert patterns.BY_KEY["conditional_threat"]["categories"] == [categories.ID_OF["pressure"], categories.ID_OF["provocation"]]


def test_the_new_patterns_are_in_the_page_options_and_have_a_headline_and_a_line():
    assert NEW | NEW2 <= {o["key"] for o in patterns.options()} and all(k in big_picture.HEADLINES and k in big_picture.LINE for k in patterns.KEYS)
    for k in NEW | NEW2:
        p = patterns.BY_KEY[k]; assert set(patterns.STEP_TYPES[k]) == {s["key"] for s in p["step_defs"]}


def test_big_picture_for_a_group_pattern_names_the_target_and_reads_plain():
    def pat(key, roles): return {"key": key, "roles": roles, "repeats": 3, "span": {"from_n": 2, "to_n": 40}, "counter_evidence": []}
    bp = big_picture.build([pat("pile_on", {"starting": "Sam Lee", "joining": "Alex Rowe", "target": "Jo Park"})], ["Sam Lee", "Alex Rowe", "Jo Park"], 80)
    assert bp["headline"] == "Several members add to the criticism of Jo" and "Jo" in bp["paragraph"] and "nothing here is proven" in bp["paragraph"]
    for k in NEW | NEW2:
        roles = {r: n for r, n in zip(patterns.BY_KEY[k]["role_keys"], ("Sam Lee", "Alex Rowe", "Jo Park"))}
        b = big_picture.build([pat(k, roles)], ["Sam Lee", "Alex Rowe", "Jo Park"], 50)
        for t in [b["headline"], b["paragraph"], *[d["detail"] for d in b["dynamics"]]]:
            assert not hints._INTENT.search(t) and not hints._PERSON_LABEL.search(t) and not JARGON.search(t), (k, t)
            for sent in re.split(r"(?<=[.!?])\s+", t): assert len(sent.split()) <= 32, (k, sent)
