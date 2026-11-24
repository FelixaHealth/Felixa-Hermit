#!/usr/bin/env python3
"""Makes data/teach_sample.jsonl: teaching examples in the engine's own format (layer, system, user, answer) from MADE-UP chats and the cached Claude answers of reader_prompt_eval.py.
Only for trying the review screen (teach_screen.html). Real teaching files come from the engine (POST /api/jobs/{id}/hermit/teach). Run with the engine's Python:
  python3 make_teach_sample.py ../engine 20"""
import hashlib, json, os, sys
root = sys.argv[1]; n_chats = int(sys.argv[2]) if len(sys.argv) > 2 else 20
sys.path.insert(0, f"{root}/server"); sys.path.insert(0, f"{root}/evals/fem_ai"); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.argv = ["x", root]
import reader_prompt_eval as R, ai_eval as A
from ptb_app import escalation_ai as EA
S = R.sample(); out = []
for key, e, _ in (S["held"] + S["tune"]):
    f = os.path.join(R.CACHE, f"calibrated_{hashlib.sha256(('calibrated' + key).encode()).hexdigest()[:16]}.json")
    if not os.path.exists(f): continue
    c = json.load(open(f)); prepared = A.E.prepared_from(e["messages"])
    for win in EA.make_windows(prepared, size=EA.WINDOW, lead=EA.LEAD)[:1]:
        lines = EA._label_lines(prepared, win); nums = [prepared[k]["i"] for k in win["read"]]
        by = {}
        for cd in c["candidates"]:
            if cd["n"] in nums: by.setdefault(cd["n"], []).append({"c": cd["codes"][0], "i": int(cd.get("intensity") or 0), "to": cd.get("target") or "", "s": cd.get("stance") or "unknown"})
        ans = {"seen": max(nums), "r": [{"n": n, "e": [{k: v for k, v in x.items() if not (k == "to" and not v)} for x in by.get(n, [])]} for n in nums]}
        out.append({"layer": "escalation", "system": EA.system_prompt(), "user": EA.user_prompt(lines, min(nums), max(nums)), "answer": json.dumps(ans, ensure_ascii=False)})
    if len(out) >= n_chats: break
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "teach_sample.jsonl"), "w", encoding="utf-8") as fh:
    fh.write("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out))
print("teach_sample.jsonl:", len(out), "examples")
