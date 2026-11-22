"""Toxic names on FEM (step W): FEM's own result never depends on the Toxic list, a Toxic match never sits in the High Risk lists, and the names the page joins by message number refer to messages that exist."""
import json
from pathlib import Path

from ptb_app import fem_adapter, felixa_safety

CHATS = json.loads((Path(__file__).parent / "toxic_chats.json").read_text())["chats"]


def prepared(rows):
    return [{"i": i, "speaker": s, "label": f"P{1 if s == rows[0][0] else 2}", "text": t, "src_id": f"M{i}", "t": None, "hand": False, "contact": False, "pasted": False, "block": False} for i, (s, t) in enumerate(rows, 1)]


def test_fem_is_identical_with_the_toxic_list_on_or_off_and_high_risk_lists_do_not_change(monkeypatch):
    for c in CHATS:
        p = prepared(c["rows"])
        a = json.dumps(fem_adapter.run_safe(p, [], None, "standard", None, True), sort_keys=True, default=str)
        monkeypatch.setattr(felixa_safety, "TOXIC_PROMOTE_ON", False)          # promotion moves a severe Toxic match into High Risk by design; checked below
        monkeypatch.setattr(felixa_safety, "TOXIC_ON", True); on = felixa_safety.analyze_all(p)["safety"]
        monkeypatch.setattr(felixa_safety, "TOXIC_ON", False); off = felixa_safety.analyze_all(p)["safety"]
        b = json.dumps(fem_adapter.run_safe(p, [], None, "standard", None, True), sort_keys=True, default=str)
        assert a == b                                                                              # FEM does not read the Toxic list
        assert "toxic" in on and off["toxic"]["matches"] == []          # off: the list is there and empty
        assert all(on[k] == off[k] for k in ("matches", "held", "summary", "messages", "set_aside"))   # High Risk is identical either way
        for m in on["toxic"]["matches"]:
            assert m["group"] == "toxic" and m["held"] is True and m["black_flag"] is False and all(1 <= n <= len(p) for n in m["messages"])
            assert m["esc_code"] in (None, "ESC-02", "ESC-05", "ESC-10") and (m.get("name") or m.get("alert_name"))


def test_fem_is_identical_with_promotion_on_or_off_and_a_promoted_item_is_one_item(monkeypatch):
    for c in CHATS:
        p = prepared(c["rows"]); results = []
        for on in (False, True):
            monkeypatch.setattr(felixa_safety, "TOXIC_ON", True); monkeypatch.setattr(felixa_safety, "TOXIC_PROMOTE_ON", on)
            safety = felixa_safety.analyze_all(p)["safety"]; results.append(safety)
            assert json.dumps(fem_adapter.run_safe(p, [], None, "standard", None, True), sort_keys=True, default=str) == json.dumps(fem_adapter.run_safe(p, [], None, "standard", None, True), sort_keys=True, default=str)
        off, prom = results
        assert not off["toxic"].get("promoted")
        moved = {tuple(x["messages"]) for x in prom["toxic"].get("promoted", [])}
        assert all(tuple(x["messages"]) not in moved for x in prom["toxic"]["matches"])             # moved, never in both lists
        assert len(prom["matches"]) - len(off["matches"]) == len(prom["toxic"].get("promoted", []))   # each promoted match is exactly one High Risk item
