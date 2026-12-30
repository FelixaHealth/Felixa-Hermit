"""Same chat, same numbers: the Phantom engine in Hermit (through the bridge) gives the numbers Phantom's own code gives when it is run directly, side by side in a clean process.
Both read the same units with Phantom's keyword word rules, so the answer needs no model. A difference here would mean the bridge changed something."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

pytest.importorskip("reportlab"); pytest.importorskip("jinja2")                       # what the Phantom worker needs (engine/phantom/requirements.txt)

from test_phantom_bridge import units  # noqa: E402
from phantom_bridge import run_phantom  # noqa: E402

PHANTOM = Path(__file__).resolve().parent.parent / "phantom"

DIRECT = r'''
import json, os, sys
sys.dont_write_bytecode = True
os.chdir(sys.argv[1]); sys.path.insert(0, sys.argv[1])
import analysis, flags, measures, pipeline, rules, store
units = json.loads(sys.stdin.read())
store.init_db(); aid = store.create_analysis(); store.update_analysis(aid, vibe_sensitivity="medium"); store.add_units(aid, units, "PASTE")
jid = store.create_job(aid, "full"); status, message = pipeline.run_full(aid, jid, lambda m: None, rules.rules_call)
a = store.get_analysis(aid); metrics, vibe = analysis.metrics_for(aid), store.latest_vibe(aid)
cov = {"sampled": False, "total": 0, "scope": 0, "added_since": 0, "left_out": 0, "vibe_stale": False}
print(json.dumps({"status": status, "health": measures.build(aid, a, vibe, {**cov, "total": metrics[0]["n"], "scope": metrics[0]["n"]})["health"], "n": metrics[0]["n"] if metrics else 0}, default=str))
'''


def direct(us):
    with tempfile.TemporaryDirectory() as data:
        env = {"PATH": "/usr/bin:/bin", "FELIXA_DATA_DIR": data, "HOME": data, "PYTHONHASHSEED": "0", "FELIXA_NO_UPDATE": "1"}
        r = subprocess.run([sys.executable, "-I", "-B", "-c", DIRECT, str(PHANTOM)], input=json.dumps(us), capture_output=True, text=True, env=env, timeout=240)
    assert r.returncode == 0, r.stderr[-600:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_the_bridge_gives_the_numbers_phantom_gives_on_its_own():
    us = units()
    bridged = run_phantom(us, None, rules=True)
    alone = direct(us)
    assert bridged["status"] == alone["status"] == "complete"
    assert bridged["measures"]["health"] == json.loads(json.dumps(alone["health"], default=str))
    assert bridged["metrics"][0]["n"] == alone["n"] == len(us)
