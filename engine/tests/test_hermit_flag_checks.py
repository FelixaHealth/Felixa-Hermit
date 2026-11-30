"""The final checks of the Hermit route (pipeline.hermit_checks) on the flags and the rule-found patterns, with a PRETEND model: made-up text only, no network.
Cause that was found: run_hermit only checked the patterns the AI named, so every flag and every pattern of the word rules stayed `unchecked` and look-alike chats showed them. Now the same verify.py checks as the old
route's Screening run on the flags that could show by Level 3 (cap 80) and on the patterns (cap 16)."""
import json, re

import pytest

from ptb_app import categories, config, hermit_look, pipeline
from test_hermit_look import Both, messages

ROWS = [("Sam Lee", "Where were you? Answer me right now."), ("Alex Rowe", "I was at work."), ("Sam Lee", "You are useless and pathetic, nobody wants you."), ("Alex Rowe", "Please stop."),
        ("Sam Lee", "You always ruin everything, you are worthless."), ("Alex Rowe", "That hurts."), ("Sam Lee", "Send me your location now or I will make you regret it."), ("Alex Rowe", "I am at home."),
        ("Sam Lee", "Who were you texting? Show me your phone."), ("Alex Rowe", "No.")]


def verdict(v, reason="friendly_banter", only=None):
    """A check answer: cites the messages the claim is about (the starred ones), so the server accepts it. `only`: a function of the claim text that says which claims get this verdict (the others hold)."""
    def f(user):
        if only is not None and not only(user): return {"verdict": "holds", "reason": "no_plain_explanation", "messages": []}
        if v == "holds": return {"verdict": "holds", "reason": "no_plain_explanation", "messages": []}
        return {"verdict": v, "reason": reason, "messages": [int(n) for n in re.findall(r"^\*\[(\d+)\]", user, re.M)][:1]}
    return f


def go(check, sens="balanced", rows=ROWS, marks=(3, 5, 7), **kw):
    f = Both(marks=marks, check=check, **kw)
    eng = {"key": "claude_cli", "model": "haiku", "mode": "screening", "reader": "hermit", "consent": True}
    req = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity=sens, engine=eng, context={"key": "private", "areas": []}, focus_plan=categories.plan_focus(None))
    return pipeline.run(messages(rows), req, f), f


def flags_of(res): return {x["key"]: x for x in res["candidates"]["flags"]}


def test_the_baseline_checks_every_flag_and_the_calls_are_counted():
    res, f = go(verdict("holds")); fl = flags_of(res)
    assert fl and all(x["check"]["verdict"] == "holds" and x["confirmed"] is True for x in fl.values())          # no flag is `unchecked` any more
    sl = res["hermit"]["second_look"]; assert sl["check_flags"] == sum(1 for x in fl.values() if x["min_level"] <= 3) and len(f.second["check"]) == sl["checks"]


def test_not_confirmed_hides_a_flag_at_level_2_and_keeps_it_at_level_4():
    base, _ = go(verdict("holds")); shown2 = {x["key"] for x in base["flags"]}; assert shown2
    res2, _ = go(verdict("not_confirmed", "friendly_banter"))
    assert {x["key"] for x in res2["flags"]} == set()                                                        # every flag was called a look-alike: none shows at the default level
    assert all(x["confirmed"] is False and x["min_level"] == 4 and x["check"]["verdict"] == "not_confirmed" and x["check"]["label"] for x in flags_of(res2).values())
    res4, _ = go(verdict("not_confirmed", "friendly_banter"), sens="very_sensitive")
    assert {x["key"] for x in res4["flags"]} >= shown2 and all(x["check"]["verdict"] == "not_confirmed" for x in res4["flags"])      # still there at Level 4, with its tag


def test_holds_keeps_the_flags_at_their_levels():
    base, _ = go(verdict("holds"), sens="very_sensitive"); res, _ = go(None, sens="very_sensitive")
    unchecked = {k: x["min_level"] for k, x in flags_of(base).items()}
    assert unchecked and all(x["min_level"] <= 4 for x in flags_of(res).values())
    assert {k: x["min_level"] for k, x in flags_of(res).items()} == unchecked                                  # the default fake holds: nothing moves


def test_weaker_moves_a_flag_one_level_later_with_a_label():
    base, _ = go(verdict("holds")); res, _ = go(verdict("weaker", "formal_wording"))
    b = flags_of(base); w = flags_of(res)
    for k, x in w.items():
        if b[k]["min_level"] <= 3: assert x["check"]["verdict"] == "weaker" and x["check"]["label"] and x["min_level"] >= b[k]["min_level"]
    assert any(w[k]["min_level"] > b[k]["min_level"] for k in w)


def test_a_failed_call_leaves_the_item_unchecked_as_it_was_never_dropped():
    base, _ = go(verdict("holds")); res, f = go("this is not json at all")
    b, r = flags_of(base), flags_of(res)
    assert set(b) == set(r) and len(r) > 0
    assert all(x["check"]["verdict"] == "unchecked" and x["confirmed"] is None for x in r.values() if x["min_level"] <= 3)
    assert {k: x["min_level"] for k, x in r.items()} == {k: x["min_level"] for k, x in b.items()}               # same levels as the run where the checks held
    assert any("could not be used" in n for n in res["summary"]["notes"]) and res["summary"]["depth"]["check"]["failed"] + res["summary"]["depth"]["check"]["not_checked"] >= 1


def test_a_check_that_raises_leaves_the_item_unchecked():
    base, _ = go(verdict("holds"))
    def bad(user): raise TimeoutError("timed out")
    res, _ = go(bad); r = flags_of(res)
    assert set(r) == set(flags_of(base)) and all(x["check"]["verdict"] == "unchecked" for x in r.values() if x["min_level"] <= 3)


def test_the_caps_are_respected_and_the_choice_is_the_same_every_time(monkeypatch):
    monkeypatch.setattr(config, "CHECK_MAX_FLAGS_SCREENING", 2); monkeypatch.setattr(config, "CHECK_MAX_PATTERNS", 1)
    r1, f1 = go(verdict("holds")); r2, f2 = go(verdict("holds"))
    sl = r1["hermit"]["second_look"]; assert sl["check_flags"] == 2 and sl["check_patterns"] <= 1 and len(f1.second["check"]) == sl["checks"] <= 3
    checked = lambda r: sorted(k for k, x in flags_of(r).items() if x["check"]["verdict"] != "unchecked")
    assert checked(r1) == checked(r2) and len(checked(r1)) == 2 and f1.second["check"] == f2.second["check"]
    assert r1["summary"]["depth"]["check"]["over_cap"] >= 1 and any("not checked, because there are many" in n for n in r1["summary"]["notes"])


def test_the_pattern_of_the_word_rules_is_checked_and_a_not_confirmed_one_is_hidden_never_removed():
    only = lambda u: u.startswith('CLAIM: Pattern')
    res, _ = go(verdict("not_confirmed", only=only)); pats = res["candidates"]["patterns"]
    rules = [p for p in pats if p["source"] == "rules"]; assert rules and all(p["confirmed"] is False and p["min_level"] == 4 for p in rules)
    assert [p for p in res["patterns"] if p["source"] == "rules"] == []                                         # hidden at Level 2, still in the candidates (Level 4)
    assert all(x["confirmed"] is not False for x in flags_of(res).values())


def test_high_risk_and_tem_are_never_touched_by_the_checks():
    rows = [*ROWS, ("Sam Lee", "I will hurt you tonight, you will not walk out of here."), ("Alex Rowe", "Please do not.")]
    a, _ = go(verdict("holds"), rows=rows); b, _ = go(verdict("not_confirmed", "friendly_banter"), rows=rows)
    for k in ("safety", "tiers", "fem", "dem"):
        assert json.dumps(a.get(k), sort_keys=True, default=str) == json.dumps(b.get(k), sort_keys=True, default=str), k
    for k in ("high_risk", "tem", "escalation", "not_read"):
        assert json.dumps(a["hermit"].get(k), sort_keys=True, default=str) == json.dumps(b["hermit"].get(k), sort_keys=True, default=str), k


def test_the_estimate_includes_the_checks_and_the_run_counts_them_even_when_the_second_look_did_not_run(monkeypatch):
    res, f = go(verdict("holds")); sl = res["hermit"]["second_look"]
    assert sl["checks"] == sl["check_flags"] + sl["check_patterns"] > 0 and sl["calls"] == 2 * sl["windows"] + sl["checks"] == sl["estimate"]["calls"]
    assert res["summary"]["speed"]["ai_calls"] == sl["calls"] and any(n.startswith("The AI checked") and "flag" in n for n in res["summary"]["notes"])
    base = hermit_look.estimate_of({k: sl[k] for k in ("windows", "shown", "chars")}, "claude_cli", "haiku", 0)
    assert sl["estimate"]["seconds"] >= base["seconds"] and sl["estimate"]["cost"]["usd"] > base["cost"]["usd"]
    monkeypatch.setattr(hermit_look, "weights", lambda *a, **k: {})                                              # nothing marked: no hints, no AI patterns ...
    res0, f0 = go(verdict("holds")); s0 = res0["hermit"]["second_look"]
    assert not s0["ran"] and s0["windows"] == 0 and f0.second["hints"] == [] and s0["check_flags"] > 0 and len(f0.second["check"]) == s0["checks"]      # ... but the flags are still checked
    assert s0["estimate"]["calls"] == s0["checks"] and res0["summary"]["speed"]["ai_calls"] == s0["checks"]


def test_a_chat_without_flags_asks_for_no_check():
    calm = [("Sam Lee", "Did the parcel come today?"), ("Alex Rowe", "Yes, it is on the table."), ("Sam Lee", "Lovely, thanks."), ("Alex Rowe", "No problem at all.")]
    res, f = go(verdict("holds"), rows=calm, marks=()); assert f.second["check"] == [] and "check_flags" not in res["hermit"]["second_look"]


HINTS = {"observations": [{"category_id": "pressure", "what_we_noticed": "Messages [1], [3] ask to meet again after each no.", "message_numbers": [1, 3], "strength": 2, "kind": "hint"}]}


def test_hints_are_checked_and_a_not_confirmed_hint_is_hidden_not_removed():
    base, _ = go(verdict("holds"), sens="very_sensitive", hints=HINTS); hb = base["candidates"]["hints"]
    res, _ = go(verdict("not_confirmed", "friendly_banter"), sens="very_sensitive", hints=HINTS); hn = res["candidates"]["hints"]
    assert hb and len(hn) == len(hb)                                                                          # the pretend model gave hints, and a not confirmed hint is kept (only hidden)
    assert res["hermit"]["second_look"]["check_hints"] == len(hb)
    assert all(h["check"]["verdict"] == "holds" for h in hb) and all(h["check"]["verdict"] == "not_confirmed" and h["min_level"] == 4 for h in hn)


def test_a_failed_hint_check_leaves_the_hint_unchecked():
    def boom(user): raise RuntimeError("down")
    res, _ = go(boom, sens="very_sensitive", hints=HINTS)
    assert res["candidates"]["hints"] and all("check" not in h or h["check"].get("verdict") in (None, "unchecked") for h in res["candidates"]["hints"])
