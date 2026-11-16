"""The pattern reference (felixa_fem/reference.py): it only LABELS marks. It never changes a stage, a mark or its place, and a missing file or code gives no label, never an error."""
import json

from ptb_app import fem_adapter
from ptb_app.felixa_fem import analyze, reference

ROWS = [("A", "I think the plan works."), ("B", "Nice try, genius."), ("A", "You are an idiot and everyone knows it."), ("B", "Wow, you are pathetic."), ("A", "Sorry, I went too far."), ("B", "Fine.")]


def prepared():
    return [{"i": i, "speaker": s, "label": f"P{1 if s == 'A' else 2}", "text": t, "src_id": f"M{i}", "t": 1000.0 + 60 * i, "hand": False, "contact": False, "pasted": False, "block": False, **({"reply_to": f"M{i - 1}"} if i > 1 else {})} for i, (s, t) in enumerate(ROWS, 1)]


CANDS = [{"n": 2, "codes": ["ESC-03"], "intensity": 1, "target": "P1", "stance": "endorsed", "source": "ai"}, {"n": 3, "codes": ["ESC-02"], "intensity": 2, "target": "P2", "stance": "endorsed", "source": "ai"},
         {"n": 4, "codes": ["ESC-02"], "intensity": 2, "target": "P1", "stance": "endorsed", "source": "ai"}, {"n": 5, "codes": ["ESC-14"], "intensity": 0, "target": "P2", "stance": "endorsed", "source": "ai"}]


def strip(x):
    if isinstance(x, dict): return {k: strip(v) for k, v in x.items() if k != "pattern"}
    if isinstance(x, list): return [strip(v) for v in x]
    return x


def test_marks_carry_a_name_and_family_and_nothing_else_changes():
    with_ref = fem_adapter.run(prepared(), [], None, "standard", 2, CANDS)
    reference._by_code.cache_clear(); real = reference._by_code
    try:
        reference._by_code = lambda: {}                       # the same run with no catalogue
        without = fem_adapter.run(prepared(), [], None, "standard", 2, CANDS)
    finally: reference._by_code = real
    assert strip(with_ref) == strip(without) == without                                  # identical apart from the new key
    named = [m for m in with_ref["marks"] if "pattern" in m]
    assert named and all(set(p) == {"id", "name", "family"} for m in named for p in m["pattern"])
    assert {m["mark"] for m in named} <= {"T", "I", "E", "B", "Y", "W", "R", "G"}
    assert any(p["name"] == "Personal attack" and p["family"] == "toxic" for m in named for p in m["pattern"])
    assert [m["pattern"][0]["name"] for m in with_ref["marks"] if m["mark"] == "G"] == ["De-escalation / repair"]


def test_only_these_marks_are_labelled_and_never_a_danger_row():
    marks = [{"n": 1, "mark": m, "track": t} for m, t in (("Y", "loud"), ("Q", "quiet"), ("HR", "high_risk"), ("B", "high_risk"))]
    ev = [{"n": 1, "kind": "harm", "strength": 2, "codes": ["ESC-02", "D01"]}]
    reference.annotate(marks, ev)
    assert "pattern" in marks[0] and "pattern" not in marks[1] and "pattern" not in marks[2] and "pattern" not in marks[3]
    assert [p["id"] for p in marks[0]["pattern"]] == ["P02"]                              # D01 is a danger row: never a label


def test_an_unknown_code_or_an_event_without_strength_gives_no_label(monkeypatch):
    marks = [{"n": 1, "mark": "Y", "track": "loud"}]
    reference.annotate(marks, [{"n": 1, "kind": "harm", "strength": None, "codes": ["ESC-02"]}, {"n": 1, "kind": "harm", "strength": 2, "codes": ["NOPE"]}])
    assert marks == [{"n": 1, "mark": "Y", "track": "loud"}]
    monkeypatch.setattr(reference, "CATALOGUE", reference.CATALOGUE.with_name("missing.json")); reference._by_code.cache_clear()
    try: assert reference.label(["ESC-02"]) == []
    finally: monkeypatch.undo(); reference._by_code.cache_clear()


def test_the_copy_is_the_frozen_catalogue():
    doc = json.loads(reference.CATALOGUE.read_text())
    assert len(doc["patterns"]) == 154 and doc["version"].startswith("fpe-catalogue-0.3.1")
