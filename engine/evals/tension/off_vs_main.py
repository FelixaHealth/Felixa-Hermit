"""Proves that the tension layer OFF changes nothing: runs the Hermit pipeline on the fixtures of tests/test_hermit_look.py and tests/test_hermit_flag_checks.py (made-up text, a fake caller, no network) and prints one hash of each
result (clocks removed). Run it once in a checkout of main and once in the branch with the layer: the hashes must be the same.

    python engine/evals/tension/off_vs_main.py /path/to/checkout          # the folder that holds engine/
"""
import sys, os, json, hashlib
tree=sys.argv[1].rstrip("/")
sys.path.insert(0,tree+'/engine/server'); sys.path.insert(0,tree+'/engine/tests')
os.environ["PTB_ESCALATION_ENGINE"]="fem"; os.environ.setdefault("PTB_DATA_DIR", __import__("tempfile").mkdtemp())
os.environ.pop("PTB_TENSION_LAYER",None)
from ptb_app import categories, pipeline
import test_hermit_look as L, test_hermit_flag_checks as F
def strip(x):
    if isinstance(x,dict): return {k:strip(v) for k,v in x.items() if k not in ("seconds","speed","estimate","t0")}
    if isinstance(x,list): return [strip(v) for v in x]
    return x
out={}
sets={"loop":L.LOOP,"calm":L.CALM,"flagrows":F.ROWS}
for name,rows in sets.items():
    for tracks in ([],["escalation"]):
        eng={"key":"claude_cli","model":"haiku","mode":"screening","reader":"hermit","consent":True}
        req=dict(timeframe={"mode":"all"},volume={"mode":"all"},sensitivity="very_sensitive",engine=eng,context={"key":"private","areas":[]},focus_plan=categories.plan_focus(None),tracks=tracks)
        f=L.Both(marks=(2,4,6))
        res=pipeline.run(L.messages(rows),req,f)
        out[f"{name}-{len(tracks)}"]=hashlib.sha256(json.dumps(strip(res),sort_keys=True,default=str).encode()).hexdigest()[:16]
print(json.dumps(out,indent=0))
