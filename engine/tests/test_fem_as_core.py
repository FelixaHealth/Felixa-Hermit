"""FEM's stages in the Core's shape (step H, first version): the pages keep reading the Core's fields, the stages come from FEM, everything else stays the Core's, and nothing changes unless it is asked for."""
import json

from test_core_contract import EPISODE, EVENT, SUMMARY, TOP, ROWS, result
from test_job_tracks import finished

from ptb_app import fem_adapter, fem_as_core


def prepared():
    return [{"i": i, "speaker": s, "label": f"P{1 if s == 'A' else 2}", "text": t, "src_id": f"M{i}", "t": 1000.0 + 60 * i, "hand": False, "contact": False, "pasted": False, "block": False, **({"reply_to": f"M{i - 1}"} if i > 1 else {})} for i, (s, t) in enumerate(ROWS, 1)]


CANDS = [{"n": 3, "codes": ["ESC-03"], "intensity": 1, "target": "P2", "stance": "endorsed", "source": "ai"}, {"n": 7, "codes": ["ESC-02"], "intensity": 2, "target": "P2", "stance": "endorsed", "source": "ai"}]


def both():
    core = result(); fem = fem_adapter.run(prepared(), [], "general", "standard", 2, CANDS); return core, fem


def test_the_stages_come_from_fem_and_the_core_fields_all_stay():
    core, fem = both(); out = fem_as_core.overlay(core, fem)
    assert set(out) >= TOP and set(out["summary"]) >= SUMMARY and all(set(e) >= EPISODE for e in out["episodes"]) and all(set(e) >= EVENT for e in out["events"])          # the contract holds
    peak = max(x["loud"]["peak"] for x in fem["exchange_results"])
    assert out["summary"]["highest_stage"] == f"S{peak}" and out["stage_source"]["engine"] == "felixa_fem" and out["stage_source"]["episodes_from_fem"] == len(out["episodes"])
    assert all(e["stage_name"] for e in out["episodes"]) and all(t["stage"].startswith("S") for e in out["episodes"] for t in e["stage_timeline"])
    for k in ("events", "findings", "safety_queue", "claim_limits"): assert out[k] == core[k]                                            # not changed
    stage_at = {x["n"]: x["stage"] for e in fem["exchange_results"] for x in e["loud"]["by_message"]}
    for inc in out["toxic"]["incidents"]: assert inc["stage"] == f"S{stage_at[inc['n']]}" and all(st["stage"] == f"S{stage_at[st['n']]}" for st in inc["steps"])
    assert [(g["n"], g["tag"]) for g in out["green_flags"]] == [(g["n"], g["tag"]) for g in core["green_flags"]] and all(g["level_after"] == stage_at[g["n"]] for g in out["green_flags"])          # the same repair messages, FEM's stage
    for e in out["episodes"]: assert e["deescalation"]["peak_level"] == max(lv["level"] for lv in e["deescalation"]["levels"]) and e["resolution"] == next(c["resolution"] for c in core["episodes"] if c["episode_id"] == e["episode_id"])
    assert [e["n"] for e in out["escalation_starts"]] == [e["escalation_start"]["n"] for e in out["episodes"] if e["escalation_start"]]


def test_the_input_is_not_changed_and_fem_not_read_gives_the_core_back():
    core, fem = both(); before = json.dumps(core, sort_keys=True, default=str); fem_as_core.overlay(core, fem); assert json.dumps(core, sort_keys=True, default=str) == before
    out = fem_as_core.overlay(core, {"status": "failed", "exchange_results": []})
    assert out["stage_source"]["engine"] == "core" and {k: v for k, v in out.items() if k != "stage_source"} == core
    assert fem_as_core.overlay(None, fem) is None and fem_as_core.overlay(core, None)["stage_source"]["engine"] == "core"


def test_an_episode_with_no_matching_fem_exchange_keeps_the_cores_values():
    core, fem = both(); fem["exchange_results"][0]["ns"] = [99, 100]
    out = fem_as_core.overlay(core, fem); assert out["stage_source"]["episodes_from_fem"] == 0 and out["episodes"] == core["episodes"]


def test_the_endpoint_applies_fem_only_when_asked(client):
    jid = finished(client)
    plain = client.post(f"/api/jobs/{jid}/fem", json={}).json(); applied = client.post(f"/api/jobs/{jid}/fem", json={"apply": True}).json()
    assert "stage_source" not in plain["escalation"] and applied["escalation"]["stage_source"]["engine"] in ("felixa_fem", "core")
    assert applied["escalation"]["summary"]["messages"] == plain["escalation"]["summary"]["messages"]
    assert client.post(f"/api/jobs/{jid}/fem", json={"apply": "maybe"}).status_code == 422


def test_the_stages_switch_uses_the_last_reading_and_does_not_read_again(client, monkeypatch):
    jid = finished(client)
    assert client.post(f"/api/jobs/{jid}/fem/stages", json={"apply": True}).status_code == 409          # nothing read yet
    plain = client.post(f"/api/jobs/{jid}/fem", json={}).json()
    from ptb_app import fem_adapter as FA
    monkeypatch.setattr(FA, "run_safe", lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not read again")))
    on = client.post(f"/api/jobs/{jid}/fem/stages", json={"apply": True}).json()["escalation"]; off = client.post(f"/api/jobs/{jid}/fem/stages", json={"apply": False}).json()["escalation"]
    assert on["stage_source"]["engine"] in ("felixa_fem", "core") and "stage_source" not in off and off == plain["escalation"]
    assert client.post(f"/api/jobs/{jid}/fem/stages", json={"apply": "x"}).status_code == 422 and client.post("/api/jobs/nope/fem/stages", json={"apply": True}).status_code == 404


def test_the_app_shows_fems_stages_by_default_and_keeps_the_cores_answer_beside_it(client, monkeypatch):
    jid = finished(client)
    monkeypatch.setenv("PTB_ESCALATION_ENGINE", "core"); core = client.post(f"/api/jobs/{jid}/tracks", json={"tracks": ["escalation"]}).json()
    assert "stage_source" not in core["escalation"] and "escalation_core" not in core
    monkeypatch.setenv("PTB_ESCALATION_ENGINE", "fem"); fem = client.post(f"/api/jobs/{jid}/tracks", json={"tracks": ["escalation"]}).json()
    assert fem["escalation"]["stage_source"]["engine"] in ("felixa_fem", "core") and fem["fem"]["engine"] == "felixa_fem"
    if fem["escalation"]["stage_source"]["engine"] == "felixa_fem": assert fem["escalation_core"] == core["escalation"]          # the Core's own answer is kept, unchanged
    assert fem["escalation"]["summary"]["messages"] == core["escalation"]["summary"]["messages"]


def test_the_default_engine_is_fem_and_the_core_stays_available(monkeypatch):
    from ptb_app import config
    monkeypatch.delenv("PTB_ESCALATION_ENGINE", raising=False); assert config.escalation_engine() == "fem"
    monkeypatch.setenv("PTB_ESCALATION_ENGINE", "core"); assert config.escalation_engine() == "core"
    monkeypatch.setenv("PTB_ESCALATION_ENGINE", "nonsense"); assert config.escalation_engine() == "fem"
