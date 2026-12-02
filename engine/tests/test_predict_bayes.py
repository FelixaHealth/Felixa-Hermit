"""The page's predictive analytics model (hermit-app/index.html, renderPred) on made-up stage sequences. A chat that is calm in every stretch must not get a conflict or escalation risk
of any size; a chat with repeated conflict must. Needs node; skipped when it is missing."""
import json, shutil, subprocess, pathlib, pytest

CHECK = pathlib.Path(__file__).resolve().parents[2] / "hermit-app" / "checks" / "predict_check.js"


@pytest.fixture(scope="module")
def out():
    if not shutil.which("node"): pytest.skip("node is not installed")
    r = subprocess.run(["node", str(CHECK)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-500:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_a_calm_chat_has_a_low_risk_at_every_length(out):
    for k in ("calm6", "calm10", "calm20"):
        assert out[k]["conflict"] < 0.12 and out[k]["escalation"] < 0.12, (k, out[k])


def test_a_longer_calm_chat_is_not_riskier_than_a_shorter_one(out):
    assert out["calm20"]["conflict"] <= out["calm6"]["conflict"] and out["calm20"]["escalation"] <= out["calm6"]["escalation"]


def test_real_conflict_still_raises_the_numbers(out):
    assert out["conflict_half"]["conflict"] > 0.8 and out["ladder"]["escalation"] > 0.6 and out["ladder"]["conflict"] > 0.6
    assert out["incident_now"]["conflict"] > 3 * out["calm10"]["conflict"]


def test_healthy_talk_is_high_for_a_calm_chat_and_low_for_a_fight(out):
    assert out["calm10"]["healthy"] > 0.85 and out["conflict_half"]["healthy"] < 0.25
