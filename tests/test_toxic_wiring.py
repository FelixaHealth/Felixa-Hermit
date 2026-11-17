"""Toxic names in the safety result: R.safety.toxic = {version, matches, summary}. Everything else in the result (matches, held, summary, messages, set_aside ...) is IDENTICAL with the switch on or off (FEM's contract). Made-up chats only."""
from __future__ import annotations

import copy
from pathlib import Path

import pytest

from ptb_app import felixa_safety as S

SRC = Path(__file__).resolve().parents[1] / "server" / "ptb_app"


def chat(rows, gap=60):
    return [{"i": i + 1, "label": s, "text": t, "t": 1000.0 + gap * i} for i, (s, t) in enumerate(rows)]


MIXED = chat([("A", "Morning all, the plan is in the doc."), ("B", "You are such an idiot."), ("A", "Please stop."), ("B", "Fuck off."), ("C", "Those immigrants are vermin."), ("A", "If you tell anyone, I'll post your private photos."),
              ("B", "I will hurt you."), ("C", "Thanks, see you at six."), ("A", "Nobody wants you here."), ("B", "you are a waste of space")])


def strip(res):
    r = copy.deepcopy(res); r.pop("toxic", None); r.pop("tem", None); return r          # TEM reads the Toxic matches, so it differs with Toxic off; it has its own tests


def test_toxic_names_appear_in_their_own_list_and_nowhere_else():
    r = S.analyze(MIXED)
    t = r["toxic"]
    assert t["summary"]["matches"] == len(t["matches"]) and t["matches"], t
    assert all(m["group"] == "toxic" and m["held"] and m["black_flag"] is False and m["messages"] for m in t["matches"])
    assert not any(m.get("group") == "toxic" for m in r["matches"]) and not any(h.get("detector") == "TOXIC" for h in r["held"])


def test_everything_else_in_the_result_is_identical_with_toxic_off(monkeypatch):
    monkeypatch.setattr(S, "TOXIC_PROMOTE_ON", False)          # promotion has its own tests (test_toxic_promote.py); here only the names
    on = S.analyze_all(MIXED)
    with monkeypatch.context() as mp:
        mp.setattr(S, "TOXIC_ON", False); off = S.analyze_all(MIXED)
    assert off["safety"]["toxic"]["matches"] == [] and on["safety"]["toxic"]["matches"]
    assert strip(on["safety"]) == strip(off["safety"]) and on["conflict"] == off["conflict"]


def test_high_risk_wins_a_held_message_gets_no_toxic_name():
    r = S.analyze(MIXED); held_ns = {n for m in r["matches"] for n in m["messages"]}
    assert held_ns and not held_ns & {n for m in r["toxic"]["matches"] for n in m["messages"]}
    assert 7 in set(r["set_aside"]) | held_ns                      # "I will hurt you." is High Risk's, not Toxic's


def test_the_message_names_that_are_read():
    r = S.analyze(MIXED); ns = {m["messages"][0]: m["alert_id"] for m in r["toxic"]["matches"]}
    ns.update({m["messages"][0]: m["toxic_id"] for m in r["matches"] if m.get("toxic_id")})          # a severe name is moved to High Risk (test_toxic_promote.py)
    assert ns[2] == "TX-A01" and ns[4] == "TX-A02" and ns[5] == "TX-C03" and ns[9] == "TX-A05" and ns[10] == "TX-A08" and 6 not in ns and 7 not in ns


def test_a_chat_with_no_toxic_wording_has_an_empty_list():
    r = S.analyze(chat([("A", "See you at six."), ("B", "Okay, bringing the cake.")]))
    assert r["toxic"]["matches"] == [] and r["toxic"]["summary"] == {"matches": 0, "promoted": 0}


def test_the_conflict_result_has_no_toxic_key():
    assert "toxic" not in S.analyze(MIXED, "conflict")


@pytest.mark.parametrize("name", ["demo_black_flags_chat.txt", "demo_gaming_chat.txt", "demo_hate_chat.txt", "sample_chat.txt"])
def test_the_demos_are_identical_with_toxic_off(name, monkeypatch):
    lines = [x for x in (SRC / name).read_text(encoding="utf-8").splitlines() if x.strip()]
    msgs = [{"i": i + 1, "label": f"P{i % 3}", "text": ln[:600], "t": 1000.0 + 60 * i} for i, ln in enumerate(lines[:400])]
    on = S.analyze_all(msgs)
    with monkeypatch.context() as mp:
        mp.setattr(S, "TOXIC_ON", False); off = S.analyze_all(msgs)
    assert strip(on["safety"]) == strip(off["safety"]) and on["conflict"] == off["conflict"]


def test_the_engine_files_are_untouched():
    import subprocess
    files = [f"server/ptb_app/felixa_safety/{f}" for f in ("be_acts.py", "be_stance.py", "be_detectors.py", "be_catalogue.py", "be_ledger.py", "be_release.py", "be_safeguarding.py", "be_safety55.py", "org_signals.py")]
    r = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", *files], cwd=SRC.parents[1])
    assert r.returncode == 0, "an engine file differs from the last commit"


def test_the_made_up_chats_for_fem_give_the_expected_names():
    import json
    d = json.loads((Path(__file__).parent / "toxic_chats.json").read_text(encoding="utf-8"))
    assert len(d["chats"]) >= 5
    for c in d["chats"]:
        r = S.analyze(chat([(s, t) for s, t in c["rows"]]))
        moved = sorted([m["messages"][0], m["toxic_id"]] for m in r["matches"] if m.get("toxic_id"))
        assert sorted([[m["messages"][0], m["alert_id"]] for m in r["toxic"]["matches"]] + moved) == sorted(c["expected_toxic"]) and moved == c.get("expected_promoted", []), c["name"]          # severity 3 names are moved to High Risk
        assert sorted({n for m in r["matches"] if not m.get("toxic_id") for n in m["messages"]}) == c["high_risk_messages"] and r["set_aside"] == c["set_aside"], c["name"]
