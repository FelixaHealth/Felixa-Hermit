"""AI-only evaluation (evals/fem_ai): consensus, agreement, benchmark and the Ollama labeller's clean-up. Made-up data. Nothing here is accuracy."""
import importlib.util
from pathlib import Path

import pytest

DIR = Path(__file__).resolve().parents[1] / "evals" / "fem_ai"


def load(name):
    spec = importlib.util.spec_from_file_location(name, DIR / f"{name}.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


A = load("ai_eval"); L = load("ai_label"); S = load("assemble")


def doc(who, rows, kind="ai"):
    """rows: {id: (loud, quiet, R)}"""
    return {"labeller": who, "kind": kind, "set": "dev", "labels": {i: {"loud": l, "quiet": q, "marks": {"Y": None, "R": r, "Q": None, "G": [], "B": []}, "messages": {}, "done": True} for i, (l, q, r) in rows.items()}}


def test_only_ai_labels_and_at_least_two_labellers():
    with pytest.raises(ValueError, match="at least two|At least two"): A.consensus([doc("a", {"e1": (1, 0, None)})])
    with pytest.raises(ValueError, match="kind"): A.consensus([doc("a", {"e1": (1, 0, None)}), doc("h", {"e1": (1, 0, None)}, kind="human")])
    with pytest.raises(ValueError, match="kind"): A.consensus([doc("a", {"e1": (1, 0, None)}), doc("m", {"e1": (1, 0, None)}, kind="model")])


def test_consensus_needs_a_majority_and_contested_fields_are_left_out():
    two = A.consensus([doc("a", {"e1": (3, 0, 5), "e2": (1, 0, None)}), doc("b", {"e1": (3, 1, 6), "e2": (2, 0, None)})])["labels"]
    assert two["e1"]["loud"] == 3 and two["e1"]["quiet"] is None and "quiet" in two["e1"]["contested"]          # two labellers must agree exactly on a stage
    assert two["e1"]["marks"]["R"] == 5 and "mark_R" not in two["e1"]["contested"]                             # marks within one message agree
    assert two["e2"]["loud"] is None and "loud" in two["e2"]["contested"] and two["e2"]["marks"]["R"] is None and "mark_R" not in two["e2"]["contested"]          # both "no R": agreed, nothing there
    three = A.consensus([doc("a", {"e1": (3, 0, 5)}), doc("b", {"e1": (2, 0, 5)}), doc("c", {"e1": (3, 0, 9)})])["labels"]["e1"]
    assert three["loud"] == 3 and three["marks"]["R"] == 5 and "mark_R" not in three["contested"]                 # 5, 5, 9: two of three agree on 5 -> consensus


def test_a_mark_that_one_labeller_sees_and_another_does_not_is_contested():
    c = A.consensus([doc("a", {"e1": (3, 0, 5)}), doc("b", {"e1": (3, 0, None)})])["labels"]["e1"]
    assert "mark_R" in c["contested"] and c["marks"]["R"] is None


def test_message_signs_need_more_than_half_of_the_labellers():
    a = doc("a", {"e1": (2, 0, None)}); b = doc("b", {"e1": (2, 0, None)}); c = doc("c", {"e1": (2, 0, None)})
    a["labels"]["e1"]["messages"] = {"2": {"signs": ["5", "3"], "stance": "meant"}}; b["labels"]["e1"]["messages"] = {"2": {"signs": ["5"], "stance": "meant"}}; c["labels"]["e1"]["messages"] = {"2": {"signs": [], "stance": "joke"}}
    m = A.consensus([a, b, c])["labels"]["e1"]["messages"]["2"]
    assert m["signs"] == ["5"] and m["stance"] == "meant"


def test_labeller_agreement_says_when_not_to_trust_the_numbers():
    ok = A.labeller_agreement([doc("a", {f"e{i}": (i % 5, i % 4, None) for i in range(10)}), doc("b", {f"e{i}": (i % 5, i % 4, None) for i in range(10)})])
    assert ok["trusted"] is True and ok["trusted_quiet"] is True and ok["loud_kappa_lowest_pair"] == pytest.approx(1.0)
    bad = A.labeller_agreement([doc("a", {f"e{i}": (i % 5, 0, None) for i in range(10)}), doc("b", {f"e{i}": ((i + 2) % 5, 0, None) for i in range(10)})])
    assert bad["trusted"] is False and "Below it" in bad["note"]


def chats():
    mk = lambda rows: [{"n": i, "speaker": s, "text": t, "t": 1000.0 + 60 * i, "message_id": f"M{i}", **({"reply_to": f"M{i - 1}"} if i > 1 else {})} for i, (s, t) in enumerate(rows, 1)]
    return {"set": "dev", "exchanges": [
        {"id": "e1", "setting": "x", "messages": mk([("B", "I disagree."), ("A", "You are clueless."), ("B", "You idiot."), ("A", "You are useless."), ("B", "ok")])},
        {"id": "e2", "setting": "y", "messages": mk([("A", "Lunch?"), ("B", "Sure."), ("A", "Noon."), ("B", "Ok.")])},
        {"id": "e3", "setting": "y", "messages": [{"n": 1, "speaker": "A", "text": "You are clueless."}, {"n": 2, "speaker": "B", "text": "hm"}]}]}


def test_benchmark_is_never_a_score_and_says_what_it_is():
    cons = A.consensus([doc("a", {"e1": (3, 0, 3), "e2": (0, 0, None), "e3": (2, 0, None)}), doc("b", {"e1": (3, 0, 3), "e2": (0, 0, None), "e3": (2, 0, None)})])
    r = A.benchmark(chats(), cons)
    assert r["is_a_score"] is False and r["human_validated"] is False and "Not human labels" in r["basis"] and r["chats"] == 3
    assert r["overall"]["fem"]["not_read"] == 1 and r["overall"]["core"]["not_read"] == 0                          # e3 has no times or links: FEM does not read it, the Core does
    assert r["overall"]["core"]["loud_n"] == 3 and r["overall"]["fem"]["loud_n"] == 2
    assert set(r["per_setting"]["fem"]) == {"x", "y"} and "core" in r["worst_setting_loud_within_one"]
    with pytest.raises(ValueError): A.benchmark(chats(), {"kind": "human", "labels": {}})


def test_contested_fields_are_left_out_of_the_benchmark():
    cons = A.consensus([doc("a", {"e1": (3, 0, None), "e2": (0, 0, None), "e3": (2, 0, None)}), doc("b", {"e1": (1, 0, None), "e2": (0, 0, None), "e3": (2, 0, None)})])
    r = A.benchmark(chats(), cons); assert r["contested"]["loud"] == 1 and r["overall"]["core"]["loud_n"] == 2


def test_the_ollama_labeller_keeps_only_what_fits_and_a_bad_answer_is_left_out_never_calm():
    good = {"loud": 2, "quiet": 0, "marks": {"Y": 2, "R": 99, "Q": None, "G": [4, 99], "B": [1]}, "messages": {"2": {"signs": ["3", "zzz"], "strength": 2, "stance": "meant", "target": "B"}, "50": {"signs": ["3"]}, "x": {}}}
    c = L.clean(good, 5)
    assert c["loud"] == 2 and c["marks"] == {"Y": 2, "R": None, "Q": None, "G": [4], "B": []} and list(c["messages"]) == ["2"] and c["messages"]["2"]["signs"] == ["3"]          # an impossible message number is dropped; the model cannot label B
    for bad in ({}, {"loud": 9, "quiet": 0}, {"loud": "x", "quiet": 0}, {"quiet": 1}, {"loud": 1}): assert L.clean(bad, 5) is None
    t = L.transcript({"messages": [{"n": 1, "speaker": "A", "text": "hi", "t": 10.0, "message_id": "M1"}, {"n": 2, "speaker": "B", "text": "yo", "t": 70.0, "message_id": "M2", "reply_to": "M1"}]})
    assert "#2 B [t+60s] (reply to #1): yo" in t


def test_assemble_builds_times_links_and_untimed_chats():
    raw = {"setting": "gaming community", "chats": [{"id": "g1", "kind": "calm", "timed": True, "messages": [{"speaker": "A", "text": "hi", "gap_seconds": 0, "reply_to_n": None}, {"speaker": "B", "text": "yo", "gap_seconds": 30, "reply_to_n": 1}]},
                                                      {"id": "g2", "kind": "other", "timed": False, "messages": [{"speaker": "A", "text": "x", "gap_seconds": None, "reply_to_n": None}, {"speaker": "B", "text": "y", "gap_seconds": None, "reply_to_n": 1}]}]}
    d = S.assemble([raw]); a, b = d["exchanges"]
    assert d["set"] == "dev" and d["real"] is False and a["id"] == "gaming-g1" and a["messages"][1]["reply_to"] == "M1" and a["messages"][1]["t"] - a["messages"][0]["t"] == 30
    assert "t" not in b["messages"][0] and "reply_to" not in b["messages"][1]
