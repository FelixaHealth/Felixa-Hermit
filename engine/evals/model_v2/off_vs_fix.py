"""Proves that the option `model_v2` OFF changes nothing: runs the Hermit pipeline on the fixtures of tests/test_hermit_look.py and tests/test_hermit_flag_checks.py and on the heat fixture of tests/test_tension_layer.py (made-up text, a fake caller, no network), with the tension layer and the four fix options OFF and ON,
and prints one hash of each result (clocks removed). Run it once in a checkout of the fix branch tip (the code before model_v2) and once in the branch with model_v2: every hash must be the same. In the branch it also runs with `model_v2` False in the request: the same hashes again.

    python engine/evals/model_v2/off_vs_fix.py /path/to/checkout [--explicit-false]          # the folder that holds engine/
"""
import sys, os, json, hashlib
tree = sys.argv[1].rstrip("/"); explicit = "--explicit-false" in sys.argv
sys.path.insert(0, tree + '/engine/server'); sys.path.insert(0, tree + '/engine/tests')
os.environ["PTB_ESCALATION_ENGINE"] = "fem"; os.environ.setdefault("PTB_DATA_DIR", __import__("tempfile").mkdtemp())
for k in ("PTB_TENSION_LAYER", "PTB_MODEL_V2", "PTB_MODEL_V2_PARTS", "PTB_BANTER_GUARD", "PTB_SPAM_NOT_ATTACK", "PTB_WHO_PRESSES", "PTB_ACTION_FIXES"): os.environ.pop(k, None)
from ptb_app import categories, pipeline
import test_hermit_look as L, test_hermit_flag_checks as F, test_tension_layer as TL


def strip(x):
    if isinstance(x, dict): return {k: strip(v) for k, v in x.items() if k not in ("seconds", "speed", "estimate", "t0")}
    if isinstance(x, list): return [strip(v) for v in x]
    return x


out = {}; FIX = {"tension_layer": True, "banter_guard": True, "spam_not_attack": True, "who_presses": True, "action_fixes": True}
for name, rows in {"loop": L.LOOP, "calm": L.CALM, "flagrows": F.ROWS}.items():
    for opts_name, opts in (("default", {}), ("fixes", FIX)):
        for tracks in ([], ["escalation"]):
            eng = {"key": "claude_cli", "model": "haiku", "mode": "screening", "reader": "hermit", "consent": True, **opts, **({"model_v2": False} if explicit else {})}
            req = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="very_sensitive", engine=eng, context={"key": "private", "areas": []}, focus_plan=categories.plan_focus(None), tracks=tracks)
            res = pipeline.run(L.messages(rows), req, L.Both(marks=(2, 4, 6)))
            out[f"{name}-{opts_name}-{len(tracks)}"] = hashlib.sha256(json.dumps(strip(res), sort_keys=True, default=str).encode()).hexdigest()[:16]
msgs = [{"n": i, "who": who, "text": text, "t": 1_772_474_400.0 + i * 300} for i, (who, text) in enumerate(TL.ROWS, 1)]
for opts_name, opts in (("default", {}), ("fixes", FIX)):
    eng = {"key": "claude_cli", "model": "haiku", "mode": "screening", "reader": "hermit", "consent": True, **opts, **({"model_v2": False} if explicit else {})}
    req = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="very_sensitive", engine=eng, context={"key": "private", "areas": []}, focus_plan=categories.plan_focus(None), tracks=["escalation"])
    out[f"heat-{opts_name}"] = hashlib.sha256(json.dumps(strip(pipeline.run(msgs, req, TL.Pipe(signals={2: [("TS-02", 2)], 5: [("TS-01", 1)]}))), sort_keys=True, default=str).encode()).hexdigest()[:16]
print(json.dumps(out, indent=0, sort_keys=True))
