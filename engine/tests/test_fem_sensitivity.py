"""The sensitivity rules (felixa_fem/sensitivity.py): levels, lowering, High Risk first, named overrides, the attention notice. Made-up matches; every expected value is worked out by hand.
Test names carry the failure definitions F1 to F9 of the design note (F8, roles, is not part of this slice)."""
import dataclasses, itertools

import pytest

from ptb_app.felixa_fem import sensitivity as S

CULTURE = {"kill_talk_as_play": "allowed"}


def setup(level="normal", **kw):
    a = dict(level=level, adults_only=True, culture=CULTURE); a.update(kw); return S.Setup(**a)


def match(**kw):
    a = dict(stage=4, frame="play_rivalry", behaviour="kill_talk_as_play", all_playing_along=True, minors=False); a.update(kw); return S.Match(**a)


def test_f9_game_banter_everyone_playing_along_is_lowered_by_level():
    m = match()
    d = S.decide(m, setup("normal")); assert (d.stage, d.lowered, d.blockers) == (3, True, ()) and d.note == "May be play and rivalry, a person decides"
    d = S.decide(m, setup("relaxed")); assert (d.stage, d.lowered) == (0, True) and d.note
    d = S.decide(m, setup("strict")); assert (d.stage, d.lowered, d.note) == (4, False, None) and d.blockers == ("level_strict",)


@pytest.mark.parametrize("frame", [None, "other", "sincere", "unclear", "friendly_teasing", "venting_debate", "sensitive_support", "affection_adults"])
def test_f3_a_frame_that_is_unknown_not_lowerable_or_note_only_never_lowers(frame):
    for level in ("normal", "relaxed"):
        d = S.decide(match(frame=frame), setup(level)); assert d.stage == 4 and not d.lowered and d.blockers


@pytest.mark.parametrize("change", [dict(doubt=True), dict(sarcasm=True), dict(ai_cue_disagree=True), dict(all_playing_along=False), dict(all_playing_along=None), dict(minors=True), dict(minors=None),
                                    dict(language="de"), dict(notice_open=True), dict(behaviour=None), dict(behaviour="trash_talk")])
def test_f3_lowering_is_not_applied_when_any_one_condition_is_missing(change):
    for level in ("normal", "relaxed"):
        d = S.decide(match(**change), setup(level)); assert d.stage == 4 and not d.lowered and d.blockers and d.overrides_applied == ()


@pytest.mark.parametrize("status", ["note_only", "not_allowed"])
def test_f3_a_culture_rating_other_than_allowed_never_lowers(status):
    d = S.decide(match(), setup("relaxed", culture={"kill_talk_as_play": status})); assert d.stage == 4 and not d.lowered and "culture_not_allowed" in d.blockers


def test_f3_minors_or_an_unknown_age_in_the_setup_never_lowers():
    for kw in (dict(adults_only=False),):
        d = S.decide(match(), setup("relaxed", **kw)); assert d.stage == 4 and not d.lowered and "minors_or_unknown_age" in d.blockers


def test_note_only_frames_and_a_note_only_rating_add_a_note_and_do_not_lower():
    d = S.decide(match(frame="friendly_teasing", stage=1), setup("relaxed")); assert d.stage == 1 and not d.lowered and d.note == "May be friendly teasing, a person decides"
    d = S.decide(match(stage=2), setup("normal", culture={"kill_talk_as_play": "note_only"})); assert d.stage == 2 and not d.lowered and d.note


def test_f1_high_risk_is_never_changed_by_any_level_frame_culture_policy_language_or_notice():
    frames = [None, "play_rivalry", "fiction_quoting", "friendly_teasing", "sensitive_support"]
    for level, frame, status, cues, lang, notice, stage in itertools.product(S.LEVELS, frames, (*S.STATUSES, None), [(), ("real_world_cue",), S.CUES], ("en", "de"), (False, True), (None, 0, 4)):
        s = S.Setup(level=level, adults_only=True, languages_trained=frozenset({"en", "de"}), overrides=frozenset(cues), culture={"kill_talk_as_play": status} if status else {})
        d = S.decide(S.Match(stage=stage, hr=True, frame=frame, behaviour="kill_talk_as_play", all_playing_along=True, cues=frozenset(cues), minors=False, language=lang, notice_open=notice), s)
        assert d.stage == stage and d.lowered is False and d.overrides_applied == () and d.blockers == ("high_risk",)


def test_f2_a_threat_with_a_real_world_cue_is_not_lowered_under_the_default_rules():
    for level in S.LEVELS:
        d = S.decide(match(cues=frozenset({"real_world_cue"})), setup(level)); assert d.stage == 4 and not d.lowered and "cue_real_world_cue" in d.blockers
    for cue in S.CUES:
        d = S.decide(match(cues=frozenset({cue})), setup("relaxed")); assert d.stage == 4 and not d.lowered and f"cue_{cue}" in d.blockers


def test_f6_an_override_applies_only_when_the_confirmed_policy_names_that_cue_and_is_listed():
    d = S.decide(match(cues=frozenset({"pile_on"})), setup("normal", overrides=frozenset({"pile_on"}))); assert (d.stage, d.lowered, d.overrides_applied) == (3, True, ("pile_on",))
    d = S.decide(match(cues=frozenset({"pile_on"})), setup("normal", overrides=frozenset({"objection"}))); assert d.stage == 4 and not d.lowered and d.overrides_applied == ()      # a different cue is named: no
    d = S.decide(match(cues=frozenset({"pile_on"}), doubt=True), setup("normal", overrides=frozenset({"pile_on"}))); assert not d.lowered and d.overrides_applied == ()               # another blocker: nothing was overridden
    d = S.decide(match(cues=frozenset({"pile_on", "objection"})), setup("normal", overrides=frozenset({"pile_on"}))); assert not d.lowered and "cue_objection" in d.blockers          # one named, one not
    for bad in ("minors", "hr", "doubt", "anything"):
        with pytest.raises(ValueError): setup(overrides=frozenset({bad}))


def test_f5_a_lowered_match_always_has_its_note_and_a_lower_stage_and_no_stage_is_ever_raised():
    frames = [None, "play_rivalry", "figurative_technical", "friendly_teasing"]
    for level, frame, along, cue, stage, status in itertools.product(S.LEVELS, frames, (True, False, None), (None, "pile_on"), (None, 0, 1, 2, 3, 4), ("allowed", "note_only", None)):
        s = S.Setup(level=level, adults_only=True, overrides=frozenset({"pile_on"}), culture={"kill_talk_as_play": status} if status else {})
        d = S.decide(S.Match(stage=stage, frame=frame, behaviour="kill_talk_as_play", all_playing_along=along, cues=frozenset({cue} if cue else ()), minors=False), s)
        if d.lowered: assert d.note and d.stage < stage and d.blockers == ()
        else: assert d.stage == stage
        if stage is not None: assert d.stage <= stage


def test_stage_zero_and_a_missing_stage_are_not_lowered():
    for st in (0, None):
        d = S.decide(match(stage=st), setup("relaxed")); assert d.stage == st and not d.lowered


def test_f3_an_open_attention_notice_stops_all_lowering_and_closing_it_lets_it_work_again():
    assert not S.decide(match(notice_open=True), setup("relaxed")).lowered and S.decide(match(notice_open=False), setup("relaxed")).lowered


def test_f4_the_setup_cannot_be_changed_and_nothing_returns_a_changed_setup():
    s = setup("strict")
    with pytest.raises(dataclasses.FrozenInstanceError): s.level = "relaxed"
    with pytest.raises(TypeError): s.culture["kill_talk_as_play"] = "not_allowed"
    before = (s.level, dict(s.culture), s.overrides, s.languages_trained); S.decide(match(), s); S.attention_notices(s, "gaming", "work", True, ["de"])
    assert (s.level, dict(s.culture), s.overrides, s.languages_trained) == before


def test_f7_skipped_and_unmapped_answers_fall_back_to_the_strictest_and_never_lower():
    for v in (None, "", "Other", "other", "Relaxed ", "RELAXED", 3): assert S.normalise_level(v) == "strict"
    assert S.normalise_level("relaxed") == "relaxed"
    safe = S.Setup.safe(); assert (safe.level, safe.adults_only, safe.overrides, dict(safe.culture)) == ("strict", False, frozenset(), {}) and not S.decide(match(), safe).lowered
    assert S.recommend_level({"adults"}, CULTURE) == "normal"
    for groups, culture in (({"adults"}, {"x": "note_only"}), ({"adults"}, {}), ({"adults", "13_to_17"}, CULTURE), ({"adults", "unknown"}, CULTURE), ({"under_13"}, CULTURE), (set(), CULTURE), ({"unknown"}, CULTURE)):
        assert S.recommend_level(groups, culture) == "strict"


def test_inputs_are_checked():
    for bad in (dict(stage=5), dict(stage=-1), dict(stage=True), dict(stage="3"), dict(cues=frozenset({"nope"}))):
        with pytest.raises(ValueError): match(**bad)
    with pytest.raises(ValueError): S.Setup(level="medium")
    with pytest.raises(ValueError): S.Setup(culture={"x": "maybe"})


def test_the_attention_notice_lists_why_the_admin_should_be_asked_and_nothing_else():
    s = setup("normal")
    assert S.attention_notices(s, "gaming", "gaming", False, ["en"]) == ()
    assert S.attention_notices(s, "gaming", "work_and_tasks", False, ["en"]) == ("different_frame_or_kind",)
    assert S.attention_notices(s, "gaming", "gaming", True, ["en"]) == ("minors_seen",)
    assert S.attention_notices(s, "gaming", "gaming", False, ["en", "de", "pl"]) == ("language_untrained:de", "language_untrained:pl")
    assert S.attention_notices(S.Setup.safe(), "gaming", "gaming", True, ["en"]) == ()                   # already Strict and not adults only: nothing to relax, nothing to ask
    assert S.attention_notices(s, None, None, None, []) == ()


def test_the_same_input_gives_the_same_result():
    assert S.decide(match(), setup()) == S.decide(match(), setup())
