"""The second look of the Hermit AI reader (hints and the AI pattern pass) with a PRETEND model: made-up text only, no network.
Cause that was found: the Hermit reader never fills `Reading.chosen`, and `pipeline.run_hermit` made an empty Reading and never called `ai_run.run_ai`, so summary.hints.ran and summary.patterns.ai.ran were False with 0 windows.
Now the windows come from what the Hermit reader marked (hermit_look), the answers go through the same rules as ever (closed key list, real messages), and the AI patterns are checked (verify.py)."""
import asyncio, json, re
from types import SimpleNamespace

import pytest

from ptb_app import categories, config, estimate, hermit_look, pipeline
from ptb_app.engine import ptb_cues
from test_hermit_reader import Fake

LOOP = [("Sam Lee", "Can we have dinner on Friday please?"), ("Alex Rowe", "I already have plans, not like this."), ("Sam Lee", "Please, one more dinner."), ("Alex Rowe", "Not right now."),
        ("Sam Lee", "Please say yes."), ("Alex Rowe", "I'd love to see you though."), ("Sam Lee", "Can we meet Tuesday then?"), ("Alex Rowe", "I'm going to step back."), ("Sam Lee", "Please. Can we talk tonight?")]
CALM = [("Sam Lee", "Did the parcel come today?"), ("Alex Rowe", "Yes, it is on the table."), ("Sam Lee", "Lovely, thanks."), ("Alex Rowe", "No problem at all."), ("Sam Lee", "See you at six."), ("Alex Rowe", "See you then.")]
GOOD = {"patterns": [{"key": "pressure_loop", "steps": [{"n": 1, "step": "ask"}, {"n": 2, "step": "decline"}, {"n": 3, "step": "reask"}, {"n": 4, "step": "decline"}, {"n": 5, "step": "reask"}],
                      "counter_evidence": [6], "strength": 3, "note": "Messages from P1 ask again after each no from P2."}]}
AI_ONLY = {"patterns": [{"key": "guilt_cycle", "steps": [{"n": 1, "step": "ask"}, {"n": 2, "step": "decline"}, {"n": 3, "step": "reask"}, {"n": 4, "step": "decline"}], "counter_evidence": [], "strength": 3, "note": "P1 asks again after each no from P2."}]}          # a library pattern the word rules do not find in LOOP
INVENTED = {"patterns": [{"key": "owner_is_toxic", "steps": [{"n": 1, "step": "ask"}, {"n": 2, "step": "decline"}], "strength": 3}]}


class Both(Fake):
    """The Hermit layers (Fake) and the passes of the second look: `hints`, `patterns` and `check` are the answers (a dict or a function of the prompt text)."""
    def __init__(self, hints=None, patterns=None, check=None, marks=(), **layers):
        esc = layers.pop("escalation", None) or (lambda c, u, m=tuple(marks): self.escalate(u, m))
        super().__init__(escalation=esc, **layers); self.answer = {"hints": hints, "patterns": patterns, "check": check}; self.calls = 0; self.second = {"hints": [], "patterns": [], "check": []}

    @staticmethod
    def escalate(user, marks):
        nums = [int(x) for x in re.findall(r"^\[(\d+)\]", user, re.M)]; lo, hi = [int(x) for x in re.search(r"from \[(\d+)\] to \[(\d+)\]", user).groups()]; last = max(n for n in nums if lo <= n <= hi)
        return {"seen": last, "r": [{"n": n, "e": ([{"c": "ESC-02", "i": 1, "s": "endorsed"}] if n in marks else [])} for n in nums if lo <= n <= hi]}

    async def __call__(self, system, user, model, schema):
        self.calls += 1
        kind = "patterns" if "name PATTERNS" in system else ("hints" if "soft signals" in system else ("check" if "You check ONE claim about part" in system else None))
        if kind is None: return await super().__call__(system, user, model, schema)
        self.second[kind].append(user); a = self.answer[kind]; a = a(user) if callable(a) else a
        if a is None: a = {"patterns": []} if kind == "patterns" else ({"observations": []} if kind == "hints" else {"verdict": "holds", "reason": "no_plain_explanation", "messages": []})
        return json.dumps(a), {"done_reason": "stop"}


def messages(rows, step=300):
    return [{"n": i, "who": who, "text": text, "t": 1_772_474_400.0 + i * step} for i, (who, text) in enumerate(rows, 1)]


def run(rows, caller, mode="screening", reader="hermit"):
    eng = {"key": "claude_cli", "model": "haiku", "mode": mode, **({"reader": "hermit", "consent": True} if reader else {})}
    req = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="very_sensitive", engine=eng, context={"key": "private", "areas": []}, focus_plan=categories.plan_focus(None))
    return pipeline.run(messages(rows), req, caller)


# ---- the cause --------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_hermit_reader_does_not_fill_chosen_and_the_pass_used_to_have_no_windows():
    r = pipeline.Reading([], 2000, "screening")
    assert r.chosen == []                                                      # what run_hermit has always handed to run_ai (it did not even call it): no chosen message, so no window of the second look


# ---- the pass runs with the Hermit reader -------------------------------------------------------------------------------------------------------------------------------------

def test_the_second_look_runs_with_the_hermit_reader_and_keeps_a_library_pattern():
    f = Both(patterns=GOOD, marks=(2, 4)); res = run(LOOP, f); s = res["summary"]
    assert s["patterns"]["ai"]["ran"] and s["patterns"]["ai"]["windows"] >= 1 and s["hints"]["ran"] and s["hints"]["windows"] >= 1
    assert len(f.second["patterns"]) == s["patterns"]["ai"]["windows"] and len(f.second["hints"]) == s["hints"]["windows"]
    ai = [p for p in res["candidates"]["patterns"] if p["source"] in ("ai", "both")]; assert ai and all(p["key"] in __import__("ptb_app.patterns", fromlist=["KEYS"]).KEYS for p in ai)
    sl = res["hermit"]["second_look"]; assert sl["ran"] and sl["windows"] >= 1 and sl["marked"] >= 2 and sl["checks"] >= 1 and len(f.second["check"]) == sl["checks"]
    assert any("second look" in n and "Hermit reader marked" in n for n in s["notes"]) and not any(n.startswith("Screening: the AI checked") for n in s["notes"])
    assert not any("were not run in this mode" in n for n in s["notes"])


def test_an_invented_pattern_key_is_rejected_and_only_library_keys_are_accepted():
    f = Both(patterns={"patterns": [*INVENTED["patterns"], *GOOD["patterns"]]}, marks=(2, 4)); res = run(LOOP, f)
    from ptb_app import patterns
    keys = {p["key"] for p in res["candidates"]["patterns"]}
    assert "owner_is_toxic" not in keys and keys <= set(patterns.KEYS)
    assert sum(res["summary"]["patterns"]["ai"]["rejected"].values()) >= 1                                  # counted as rejected: the AI said it, the server threw it away
    only_bad = run(LOOP, Both(patterns=INVENTED, marks=(2, 4)))
    assert only_bad["summary"]["patterns"]["ai"]["found"] == 0 and not [p for p in only_bad["candidates"]["patterns"] if p["source"] == "ai"]


def test_an_ai_pattern_that_cites_a_message_that_does_not_exist_is_dropped():
    bad = {"patterns": [{"key": "pressure_loop", "steps": [{"n": 1, "step": "ask"}, {"n": 99, "step": "decline"}], "strength": 3}]}
    res = run(LOOP, Both(patterns=bad, marks=(2, 4)))
    assert res["summary"]["patterns"]["ai"]["found"] == 0


def test_a_calm_chat_marks_nothing_so_nothing_is_asked_and_the_note_says_so():
    f = Both(marks=()); res = run(CALM, f)
    assert not res["hermit"]["second_look"]["ran"] and res["hermit"]["second_look"]["windows"] == 0 and f.second == {"hints": [], "patterns": [], "check": []}
    assert not res["summary"]["patterns"]["ai"]["ran"] and any("marked nothing" in n for n in res["summary"]["notes"])


def ai_only(res): return [p for p in res["candidates"]["patterns"] if p["key"] == "guilt_cycle"]


def test_a_pattern_only_the_ai_named_is_removed_when_its_check_does_not_confirm_it():
    res = run(LOOP, Both(patterns=AI_ONLY, check={"verdict": "not_confirmed", "reason": "ordinary_request", "messages": [1, 2]}, marks=(2, 4)))
    assert ai_only(res) == [] and [p for p in res["patterns"] if p["key"] == "guilt_cycle"] == []         # a look-alike exchange the check calls ordinary shows no AI pattern at any level
    assert res["summary"]["patterns"]["ai"]["found"] == 1 and any("only the AI named" in n for n in res["summary"]["notes"])


def test_an_ai_only_pattern_is_never_before_level_3_unless_its_check_holds():
    weak = ai_only(run(LOOP, Both(patterns=AI_ONLY, check={"verdict": "weaker", "reason": "ordinary_request", "messages": [1, 2]}, marks=(2, 4))))
    assert weak and all(p["source"] == "ai" and p["min_level"] >= 3 for p in weak)
    unchecked = ai_only(run(LOOP, Both(patterns=AI_ONLY, check="not json at all", marks=(2, 4))))             # a check that cannot be used leaves the finding as it was: still an early sign
    assert unchecked and all(p["min_level"] >= 3 for p in unchecked)
    held = ai_only(run(LOOP, Both(patterns=AI_ONLY, marks=(2, 4)))); assert held and held[0]["confirmed"] is True and held[0]["min_level"] <= 2


# ---- which windows, and the cap ------------------------------------------------------------------------------------------------------------------------------------------------

def prepared_of(n):
    return [{"i": i, "speaker": "Sam" if i % 2 else "Alex", "label": "P1" if i % 2 else "P2", "text": f"Line number {i} of a made up chat.", "hand": False, "pasted": False, "contact": False, "block": False} for i in range(1, n + 1)]


def hread(**kw):
    base = dict(coercion_facts=(), hate_facts=(), toxic=(), escalation=(), cues={})
    return SimpleNamespace(**{**base, **kw})


def test_the_marks_are_weighted_and_hand_off_and_constructive_cues_do_not_count():
    prep = prepared_of(30); prep[4]["hand"] = True
    cue = lambda c: SimpleNamespace(cue=c)
    res = hread(coercion_facts=({"n": 3},), toxic=({"n": 3}, {"n": 5}), escalation=({"n": 10},), cues={12: (cue("cnt.thanks"),), 14: (cue("cnt.thanks"), cue("ctl.checkup")), 16: (cue("bla.absolute"),)})
    w = hermit_look.weights(res, prep, rule_instances=[{"span": (20, 22)}])
    assert w == {2: 6, 9: 2, 13: 1, 15: 1, 19: 1, 20: 1, 21: 1}                                              # index = number - 1; message 5 is a hand-off message and is never marked


def test_windows_are_capped_and_the_heaviest_are_kept_in_chat_order_and_the_same_every_time(monkeypatch):
    prep = prepared_of(400); monkeypatch.setitem(config.SECOND_LOOK_CHARS, "claude_cli", 700)             # about 15 lines of this chat in one window
    res = hread(toxic=tuple({"n": n} for n in range(5, 400, 10)), escalation=tuple({"n": n} for n in (301, 311, 321)))
    w = hermit_look.weights(res, prep); all_w, plan_all = hermit_look.windows_of(w, prep, "claude_cli", max_windows=999)
    assert plan_all["windows_all"] == plan_all["windows"] > 6
    kept, plan = hermit_look.windows_of(w, prep, "claude_cli", max_windows=4)
    assert plan["windows"] == len(kept) == 4 and plan["left_out"] == plan["windows_all"] - 4 and kept == sorted(kept, key=lambda x: x[0])
    assert kept == hermit_look.windows_of(w, prep, "claude_cli", max_windows=4)[0]                         # deterministic
    heavy = sorted((sum(w.get(k, 0) for k in win) for win in all_w), reverse=True)[:4]; assert sorted((sum(w.get(k, 0) for k in win) for win in kept), reverse=True) == heavy


def test_a_long_chat_with_marks_everywhere_stays_inside_the_cap_in_a_real_run(monkeypatch):
    monkeypatch.setitem(config.SECOND_LOOK_CHARS, "claude_cli", 900); monkeypatch.setattr(config, "HERMIT_LOOK_MAX_WINDOWS", 2)
    rows = [("Sam Lee" if i % 2 else "Alex Rowe", f"Ordinary line number {i} about the garden and the weather.") for i in range(1, 121)]
    f = Both(marks=set(range(2, 121, 3))); res = run(rows, f); sl = res["hermit"]["second_look"]
    assert sl["windows"] == 2 and sl["left_out"] >= 1 and len(f.second["hints"]) == 2 and len(f.second["patterns"]) == 2
    assert any("limit" in n and "not read" in n for n in res["summary"]["notes"])


# ---- cost ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_estimate_includes_the_pass_its_calls_seconds_and_price():
    f = Both(patterns=GOOD, marks=(2, 4)); res = run(LOOP, f); sl = res["hermit"]["second_look"]
    assert sl["calls"] == 2 * sl["windows"] + sl["checks"] == len(f.second["hints"]) + len(f.second["patterns"]) + len(f.second["check"])
    e = sl["estimate"]; assert e["calls"] == sl["calls"] and e["seconds"] >= 0 and e["cost"]["usd"] > 0
    plan = {"windows": 3, "shown": 120, "chars": 6000}
    a = hermit_look.estimate_of(plan, "claude_cli", "haiku", 0); b = hermit_look.estimate_of(plan, "claude_cli", "haiku", 5)
    assert b["calls"] == a["calls"] + 5 and b["seconds"] >= a["seconds"] and b["cost"]["usd"] > a["cost"]["usd"] > 0
    assert hermit_look.estimate_of(plan, "ollama", "q", 5)["cost"] == {"usd": 0.0, "text": "free, on this computer"}
    assert estimate.look_cost(6000, 3, 0, "claude_cli", "sonnet")["usd"] > estimate.look_cost(6000, 3, 0, "claude_cli", "haiku")["usd"]
    assert res["summary"]["speed"]["ai_calls"] == sl["checks"] + 2 * sl["windows"]                          # the run's own call count has the pass in it


def test_a_failed_second_look_never_stops_the_run_and_says_so():
    f = Both(patterns="this is not json", hints="nor is this", marks=(2, 4)); res = run(LOOP, f)
    s = res["summary"]; assert s["patterns"]["ai"]["windows_failed"] >= 1 and s["hints"]["windows_failed"] >= 1 and res["hermit"]["tem"] is not None
    assert any("pattern pass did not work" in n for n in s["notes"])


def test_the_old_reading_route_is_unchanged_it_still_does_not_use_the_hermit_windows():
    assert pipeline.plan_checks.__defaults__ == (None,)
