"""The rater tool and the validation helpers (evals/fem_rater). Made-up data."""
import importlib.util, re
from pathlib import Path

import pytest

DIR = Path(__file__).resolve().parents[1] / "evals" / "fem_rater"
spec = importlib.util.spec_from_file_location("fem_eval", DIR / "fem_eval.py"); E = importlib.util.module_from_spec(spec); spec.loader.exec_module(E)


def test_weighted_kappa_hand_checked():
    assert E.weighted_kappa([0, 1, 2, 2], [0, 1, 2, 1], [0, 1, 2]) == pytest.approx(0.8)          # worked out by hand: 1 - 0.0625 / 0.3125
    assert E.weighted_kappa([0, 1, 2, 3], [0, 1, 2, 3], [0, 1, 2, 3]) == pytest.approx(1.0)
    assert E.weighted_kappa([0, 0, 4, 4], [4, 4, 0, 0], [0, 1, 2, 3, 4]) < 0
    assert E.weighted_kappa([], [], [0, 1]) is None and E.weighted_kappa([1, 1], [1, 1], [0, 1]) is None          # no variation: not defined


def test_krippendorff_alpha_known_values():
    assert E.krippendorff_alpha([[1, 1], [2, 2], [3, 3], [1, 1]], "interval") == pytest.approx(1.0)
    assert E.krippendorff_alpha([[1, 1], [2, 2], [3, 3]], "ordinal") == pytest.approx(1.0)
    a = E.krippendorff_alpha([[1, 2], [2, 1], [3, 3], [1, 2]], "interval"); assert a is not None and a < 0.5
    assert E.krippendorff_alpha([[1], [2]]) is None                                                    # items with one rating carry nothing
    assert E.krippendorff_alpha([[1, 1, None][:2], [2, 2]], "interval") == pytest.approx(1.0)          # missing values are simply left out


def lab(rater, loud, quiet=0, kind="human", **marks):
    return {"rater": rater, "kind": kind, "set": "dev", "labels": {f"e{i}": {"loud": l, "quiet": quiet, "marks": {"Y": None, "R": None, "Q": None, "G": [], "B": [], **marks}, "messages": {}, "done": True} for i, l in enumerate(loud, 1)}}


def test_agreement_and_the_gate():
    a = lab("r1", [0, 1, 2, 3, 4, 2]); b = lab("r2", [0, 1, 2, 3, 3, 2]); r = E.agreement(E.human_labels(a), E.human_labels(b))
    assert r["loud"]["exact"] == pytest.approx(5 / 6) and r["loud"]["within_one"] == 1 and r["gate"]["passed"] is True
    bad = lab("r2", [4, 3, 0, 1, 0, 4]); r = E.agreement(E.human_labels(a), E.human_labels(bad))
    assert r["gate"]["passed"] is False and "Rewrite the labelling guide" in r["gate"]["if_not"]


def test_labels_that_are_not_human_never_count():
    with pytest.raises(ValueError): E.human_labels(lab("claude", [0, 1], kind="model"))
    assert list(E.human_labels({"kind": "human", "labels": {"e1": {"done": False}, "e2": {"done": True}}})) == ["e2"]


def chats(setting="test"):
    rows = [("B", "I disagree."), ("A", "Wow, so helpful."), ("A", "Typical."), ("A", "You are clueless."), ("B", "You idiot."), ("A", "You are useless."), ("B", "ok")]
    calm = [("A", "Lunch?"), ("B", "Sure."), ("A", "Noon."), ("B", "Ok.")]
    mk = lambda rows: [{"n": i, "speaker": s, "text": t, "t": 1000.0 + 60 * i, "message_id": f"M{i}", **({"reply_to": f"M{i - 1}"} if i > 1 else {})} for i, (s, t) in enumerate(rows, 1)]
    return {"set": setting, "setting": "made up", "exchanges": [{"id": "e1", "messages": mk(rows)}, {"id": "e2", "messages": mk(calm)}, {"id": "e3", "messages": [{"n": 1, "speaker": "A", "text": "You are clueless."}, {"n": 2, "speaker": "B", "text": "x"}]}]}


def adjud(setting="test"):
    return {"rater": "adjudicated", "kind": "human", "set": setting, "labels": {
        "e1": {"loud": 3, "quiet": 0, "marks": {"Y": 2, "R": 5, "Q": None, "G": [], "B": []}, "messages": {"2": {"signs": ["5"], "strength": 1, "stance": "meant", "target": "B"}, "4": {"signs": ["3"], "strength": 2, "stance": "meant", "target": "B"}}, "done": True},
        "e2": {"loud": 0, "quiet": 0, "marks": {"Y": None, "R": None, "Q": None, "G": [], "B": []}, "messages": {}, "done": True},
        "e3": {"loud": 2, "quiet": 0, "marks": {"Y": 1, "R": None, "Q": None, "G": [], "B": []}, "messages": {}, "done": True}}}


def test_scoring_fem_against_labels():
    import sys; sys.path.insert(0, str(DIR.parents[1] / "server"))
    r = E.score(chats(), adjud())
    assert r["is_a_score"] is True and r["exchanges"] == 3 and r["not_read"] == 1                    # e3 has no times or links: not read, never counted as calm
    assert r["loud"]["n"] == 2 and r["loud"]["exact"] == 1.0 and r["mark_R"]["within_one"] == 1.0          # (Y is read as the first I mark since 2026-11-17, so its score is no longer compared with the earlier ones)
    assert r["false_R"]["flags"] == 1 and r["false_R"]["rate"] == 0.0
    assert r["signs"]["5"]["recall"] == 1.0 and "against_frozen_targets" in r


def test_a_development_set_is_never_called_a_score():
    import sys; sys.path.insert(0, str(DIR.parents[1] / "server"))
    r = E.score(chats("dev"), adjud("dev")); assert r["is_a_score"] is False and "not a score" in r["note"] and "against_frozen_targets" not in r


def test_the_rater_tool_is_one_offline_file_that_shows_no_model_output():
    h = (DIR / "rater.html").read_text()
    assert not re.search(r"(src|href)=[\"']https?://", h) and "fetch(" not in h and "XMLHttpRequest" not in h and "WebSocket" not in h and "sendBeacon" not in h
    assert "innerHTML" not in h and "kind:\"human\"" in h.replace(" ", "") and "localStorage" in h
    for need in ("Loud stage", "Quiet stage", "Save labels", "Load a chats file", "never runs a model"): assert need in h


def test_the_guide_and_the_tool_use_the_same_stances_and_signs():
    g = (DIR.parents[1] / "docs" / "FEM_LABELLING_GUIDE.md").read_text(); h = (DIR / "rater.html").read_text()
    for stance in ("meant", "joke", "quote", "story", "rejected", "negated"): assert stance in g and f'"{stance}"' in h
    assert "weighted kappa" in g and "0.60" in g and "Never see model output" in g


# ---------- training export ----------
spec2 = importlib.util.spec_from_file_location("export_training", DIR / "export_training.py"); X = importlib.util.module_from_spec(spec2); spec2.loader.exec_module(X)


def made_up(setting="made up", set_="dev"):
    c = chats(set_); c["setting"] = setting; c["real"] = False; return c


def test_export_builds_reader_examples_with_findings_only():
    lab = adjud("dev"); lab["labels"]["e1"]["messages"]["5"] = {"signs": ["3", "7", "stop"], "strength": 2, "stance": "meant", "target": "A"}
    lab["labels"]["e1"]["messages"]["6"] = {"signs": ["1"], "strength": 2, "stance": "meant", "target": "B"}          # a derived sign: removed from the target
    train, val = X.build(made_up(), lab); rows = train + val; assert len(rows) == 3
    e1 = next(r for r in rows if r["meta"]["exchange"] == "e1"); out = __import__("json").loads(e1["messages"][2]["content"])["findings"]
    assert [f["n"] for f in out] == [2, 4, 5] and out[0] == {"n": 2, "signs": ["5"], "strength": 1, "stance": "endorsed", "target": "B"} and out[2]["signs"] == ["3", "stop"]
    assert not re.search(r"\bstage", e1["messages"][2]["content"].lower()) and "#2 A (reply to #1): Wow, so helpful." in e1["messages"][1]["content"]
    calm = next(r for r in rows if r["meta"]["exchange"] == "e2"); assert __import__("json").loads(calm["messages"][2]["content"]) == {"findings": []}          # a calm chat teaches the empty answer
    assert all(r["meta"]["label_kind"] == "human" for r in rows)


def test_export_guards():
    with pytest.raises(ValueError, match="never trained on"): X.build(made_up(set_="test"), adjud("dev"))
    with pytest.raises(ValueError, match="never trained on"): X.build(made_up(), adjud("test"))
    c = made_up(); del c["real"]
    with pytest.raises(ValueError, match="made up|masked"): X.build(c, adjud("dev"))
    c["masked"] = True; X.build(c, adjud("dev"))
    with pytest.raises(ValueError, match="not exported"): X.build(made_up(), lab("claude", [1], kind="model"))
    m = adjud("dev"); m["kind"] = "model"
    with pytest.raises(ValueError, match="allow-model"): X.build(made_up(), m)
    train, val = X.build(made_up(), m, allow_model=True); assert {r["meta"]["label_kind"] for r in train + val} == {"model"}
    assert X.build(made_up("gaming"), adjud("dev"), holdout_setting="gaming") == ([], [])
    notdone = adjud("dev"); notdone["labels"]["e1"]["done"] = False; assert "e1" not in {r["meta"]["exchange"] for r in sum(X.build(made_up(), notdone), [])}


def test_export_split_is_stable():
    a = X.build(made_up(), adjud("dev"), val_percent=50); b = X.build(made_up(), adjud("dev"), val_percent=50); assert a == b
