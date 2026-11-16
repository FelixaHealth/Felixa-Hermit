"""The Toxic library (definitions only, version 0.1.0): 20 entries, the codes FEM agreed, no black flag, nothing wired in. Made-up text only."""
from __future__ import annotations

from ptb_app import felixa_safety as S
from ptb_app.felixa_safety import toxic_library as T

AGREED_CODES = {"TX-A01": "ESC-02", "TX-A02": "ESC-02", "TX-A03": None, "TX-A04": "ESC-02", "TX-A05": "ESC-02", "TX-A06": "ESC-05", "TX-A07": "ESC-05", "TX-A08": "ESC-02",
                "TX-B01": None, "TX-B02": None, "TX-B03": None, "TX-B04": None, "TX-B05": "ESC-05", "TX-B06": "ESC-10",
                "TX-C01": "ESC-02", "TX-C02": "ESC-05", "TX-C03": "ESC-05", "TX-C04": "ESC-02", "TX-C05": "ESC-05", "TX-C06": "ESC-02"}
FEM_CODES = {"ESC-01", "ESC-02", "ESC-03", "ESC-04", "ESC-05", "ESC-06", "ESC-07", "ESC-10", "ESC-14"}
IDENTITY = {"TX-C01", "TX-C02", "TX-C03", "TX-C04", "TX-C05", "TX-C06"}


def test_twenty_entries_in_three_groups_eight_six_six():
    assert len(T.entries()) == 20 and T.integrity()["by_group"] == {"A": 8, "B": 6, "C": 6} and T.integrity()["ok"], T.integrity()


def test_the_codes_are_exactly_the_ones_fem_agreed():
    assert {e["id"]: e["esc_code"] for e in T.entries()} == AGREED_CODES


def test_no_entry_uses_a_code_fem_does_not_count():
    assert {e["esc_code"] for e in T.entries() if e["esc_code"]} <= FEM_CODES


def test_the_identity_tag_is_on_the_entries_fem_named():
    assert {e["id"] for e in T.entries() if e["identity_tag"]} == IDENTITY


def test_no_black_flag_always_held_never_validated_never_a_detector():
    for e in T.entries():
        assert e["black_flag"] is False and e["held"] is True and e["validated"] is False and e["confidence"] == "unassessed" and e["detector"] is None and e["state"] == "definition_only", e["id"]


def test_every_entry_has_its_look_alikes_and_a_question():
    for e in T.entries():
        assert e["not_it"] and e["questions"] and e["needs"] and e["what"], e["id"]


def test_the_threat_goes_to_high_risk_note_is_there():
    assert "High Risk" in T.HIGH_RISK_RULE and all("threat" in e["goes_to_high_risk_if"] for e in T.entries())


def test_the_integrity_check_catches_a_bad_code_and_a_black_flag(monkeypatch):
    bad = dict(T.ENTRIES[0], esc_code="ESC-13")
    monkeypatch.setattr(T, "ENTRIES", [bad] + T.ENTRIES[1:])
    assert not T.integrity()["ok"] and any("ESC-13" in p for p in T.integrity()["problems"])
    flag = dict(T.ENTRIES[1], black_flag=True)
    monkeypatch.setattr(T, "ENTRIES", [T.ENTRIES[0], flag] + T.ENTRIES[2:])
    assert any("TX-A02" in p for p in T.integrity()["problems"])


def test_entries_are_copies_so_outside_code_cannot_change_the_data():
    es = T.entries(); es[0]["title"] = "x"; es[0]["questions"].append("y")
    assert T.entries()[0]["title"] == "Name-calling" and "y" not in T.entries()[0]["questions"]


def test_the_library_alone_adds_no_match_to_the_high_risk_list():
    out = S.analyze([{"i": 1, "label": "A", "text": "You are an idiot.", "t": 1000.0}, {"i": 2, "label": "B", "text": "Okay.", "t": 1060.0}])
    assert all(m.get("source") != "toxic" and m.get("group") != "toxic" and not str(m.get("id", "")).startswith("TX") for m in out["matches"])


def test_no_real_slur_is_spelled_in_the_data():
    text = " ".join(str(v) for e in T.entries() for v in e.values()).lower()
    for word in ("retard", "faggot", "nigg", "chink", "spic", "kike", "tranny"):
        assert word not in text


def test_every_entry_has_a_severity_with_a_reason_and_only_severe_wording_is_three():
    from ptb_app.felixa_safety import toxic_library as L
    es = L.entries()
    assert all(e["severity"] in (1, 2, 3) and len(e["severity_reason"]) > 20 for e in es)
    assert {e["id"] for e in es if e["severity"] == 3} == {"TX-B04", "TX-C01", "TX-C03"}      # frozen: a change of a level is a decision, not an accident
    assert L.integrity()["ok"]
    bad = L.entries(); bad[0]["severity"] = 4
    assert L.ENTRIES[0]["severity"] == 1                                                      # the copy is a copy
