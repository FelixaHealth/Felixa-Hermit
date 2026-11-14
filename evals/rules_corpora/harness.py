"""Run one version of ptb_app (old or new) over a list of messages and dump readings as JSON.
usage: python -I harness.py <root dir containing ptb_app> <messages.json> <out.json> [pipe]
"""
import sys, json, logging
root, inp, outp = sys.argv[1], sys.argv[2], sys.argv[3]
do_pipe = len(sys.argv) > 4 and sys.argv[4] == "pipe"
sys.path.insert(0, root)
logging.disable(logging.CRITICAL)
from ptb_app import escalation_adapter as A, talk_flow as T
import ptb_app
assert ptb_app.__file__.startswith(root), ptb_app.__file__

msgs = json.load(open(inp, encoding="utf-8"))
out = []
LEAD = "Did you have a look at it yet?"
TAIL = "I see."
for text in msgs:
    rec = {"t": text}
    try:
        rw = T.read_words(text, None, True)
        rec["rw"] = {"band": rw["band"], "what": rw["what"], "stance": rw["stance"], "moves": rw["moves"]}
        rc = []
        for c in A.rule_candidates({"n": 1, "text": text}):
            sp = c.get("span")
            rc.append({"codes": c["codes"], "int": c["intensity"], "stance": c["stance"], "ref": c.get("source_ref"), "tags": c.get("tags", []), "hit": text[sp[0]:sp[1]] if sp else None})
        rec["rc"] = rc
        if do_pipe:
            pr = [{"i": 1, "speaker": "Ann", "label": "P1", "text": LEAD, "t": 1060},
                  {"i": 2, "speaker": "Ben", "label": "P2", "text": text, "t": 1120},
                  {"i": 3, "speaker": "Ann", "label": "P1", "text": TAIL, "t": 1180}]
            esc = A.run(pr, [])
            tf = T.run(pr, esc)
            if tf and tf["exchanges"]:
                m = {x["n"]: x for x in tf["exchanges"][0]["messages"]}[2]
                rec["pipe"] = {"band": m["band"], "what": m["what"], "stance": m["stance"], "codes": m["codes"], "frame": m["frame"], "stage": m["stage"]}
            else:
                rec["pipe"] = None
    except Exception as e:
        rec["err"] = f"{type(e).__name__}: {e}"
    out.append(rec)
json.dump(out, open(outp, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("done", len(out))
