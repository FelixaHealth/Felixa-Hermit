"""Policy matching and confirmation (server/ptb_app/offence_policy.py). Made-up policies and candidates; every expected value is worked out by hand."""
import pytest

from ptb_app import offence_policy as P, offence_record as OR
from ptb_app.felixa_fem import signs, timing, timing2

K = bytes(range(32))
PID = OR.parent_id("alex_77", K)
CHAT = "C-0a1b2c3d4e5f"


def cand(mark="ESC-06", hr=False, stage=3, day="2026-11-17"): return P.Candidate(PID, day, mark, stage, hr, CHAT)


def plist(*items, version="v3"): return P.PolicyList.make(version, items)


def test_every_mark_felixa_fem_can_raise_is_mapped_or_named_as_not_a_breach():
    marks = set(signs.CODES) | set(timing.PATTERNS) | set(timing2.PATTERNS2)
    assert marks <= (set(P.MARK_CATEGORY) | P.NO_CATEGORY), sorted(marks - set(P.MARK_CATEGORY) - P.NO_CATEGORY)       # a new mark must be put in one table, so none is silently ignored
    assert not (set(P.MARK_CATEGORY) & P.NO_CATEGORY) and set(P.MARK_CATEGORY.values()) <= set(P.CATEGORIES)


def test_the_built_in_high_risk_policy_is_always_there_and_last():
    pl = plist()
    assert [p.id for p in pl.policies] == [P.BUILTIN_ID] and pl.policies[0].builtin and pl.policies[0].enabled
    pl = plist({"id": "no-threats", "categories": ["threats"]})
    assert [p.id for p in pl.policies] == ["no-threats", P.BUILTIN_ID]


def test_an_admin_cannot_edit_switch_off_or_take_out_the_built_in_policy():
    for bad in ({"id": "HR-SAFETY", "categories": ["threats"]}, {"id": "hr-safety", "categories": ["threats"]},
                {"id": "mine", "categories": ["hr_safety"]}, {"id": "mine", "categories": ["threats", "hr_safety"]}):
        with pytest.raises(ValueError): plist(bad)
    assert [p.enabled for p in plist({"id": "a", "categories": ["threats"], "enabled": False}).policies] == [False, True]       # the admin's own can be off; the built-in cannot be


def test_a_policy_list_refuses_bad_codes_duplicates_and_unknown_categories():
    for bad in ({"id": "no threats", "categories": ["threats"]}, {"id": "", "categories": ["threats"]}, {"id": "a", "categories": ["swearing"]}, {"id": "a", "categories": []},
                {"id": "a", "categories": "threats"}, {"id": "a", "categories": ["threats"], "enabled": "yes"}):
        with pytest.raises(ValueError): plist(bad)
    with pytest.raises(ValueError): plist({"id": "a", "categories": ["threats"]}, {"id": "a", "categories": ["spam"]})
    with pytest.raises(ValueError): P.PolicyList.make("v 3", [])


def test_pressure_after_refusal_is_a_breach_of_a_pressure_policy_and_of_nothing_else():
    pl = plist({"id": "no-pressure", "categories": ["pressure"]}, {"id": "no-threats", "categories": ["threats"]})
    assert pl.broken("pressure", False) == ["no-pressure"] and pl.broken("ESC-04", False) == ["no-pressure"]          # the timing pattern and the repeated-pressure harm code share one category
    assert plist({"id": "no-threats", "categories": ["threats"]}).broken("pressure", False) == []


def test_a_high_risk_match_breaks_the_built_in_policy_even_when_the_community_has_no_rule_for_it():
    assert plist().broken("coercion_hr", True) == [P.BUILTIN_ID]
    assert plist({"id": "no-threats", "categories": ["threats"]}).broken("ESC-06", True) == [P.BUILTIN_ID]          # High Risk is matched as High Risk, whatever its mark


def test_a_mark_breaks_only_the_enabled_policies_that_list_its_category():
    pl = plist({"id": "no-threats", "categories": ["threats"]}, {"id": "no-spam", "categories": ["spam"], "enabled": False}, {"id": "respect", "categories": ["harassment", "threats"]})
    assert pl.broken("ESC-06", False) == ["no-threats", "respect"]
    assert pl.broken("flooding", False) == []                                    # the spam policy is off
    assert pl.broken("ESC-02", False) == ["respect"]


def test_describing_marks_and_unmapped_marks_break_nothing_and_tem_wording_is_toxic_wording():
    pl = plist({"id": "all", "categories": list(c for c in P.CATEGORIES if c != "hr_safety")})
    for m in ("ghosting", "warmth_drop", "ESC-14", "agitation", "never_heard_of_it", ""): assert pl.broken(m, False) == [], m
    assert pl.broken("GM-47", False) == ["all"] and P.category_of("GM-47", False) == "toxic_wording" and P.category_of("GM-14", True) == "hr_safety"


def test_nothing_is_stored_unless_a_person_confirmed_it():
    pl = plist({"id": "no-threats", "categories": ["threats"]}); cs = [cand(), cand("ESC-02"), cand("coercion_hr", True, None)]
    assert P.to_records(cs, [], pl) == []
    recs = P.to_records(cs, [0, 2], pl)
    assert [(r.policy_id, r.mark, r.confirmed) for r in recs] == [("no-threats", "ESC-06", True), (P.BUILTIN_ID, "coercion_hr", True)]
    assert all(r.policy_version == "v3" and r.parent_id == PID and r.chat_id == CHAT for r in recs)
    assert P.to_records(cs, [1], pl) == []                                       # ESC-02 breaks no policy of this community: confirmed, but nothing to store


def test_one_confirmed_candidate_gives_one_record_for_each_policy_it_breaks():
    pl = plist({"id": "a", "categories": ["threats"]}, {"id": "b", "categories": ["threats", "harassment"]})
    assert [r.policy_id for r in P.to_records([cand()], [0], pl)] == ["a", "b"]


def test_a_confirmation_that_points_at_nothing_is_an_error_not_a_silent_pass():
    pl = plist({"id": "a", "categories": ["threats"]})
    for bad in ([1], [-1], [True], ["0"], [0.0]):
        with pytest.raises(ValueError): P.to_records([cand()], bad, pl)


def test_records_made_here_are_valid_and_carry_no_text():
    pl = plist({"id": "a", "categories": ["threats"]})
    for r in P.to_records([cand(), cand("coercion_hr", True, None)], [0, 1], pl):
        assert OR.from_line(OR.to_line(r)) == r and set(OR.FIELDS) == set(r.__dataclass_fields__)
