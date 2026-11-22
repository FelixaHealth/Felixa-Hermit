"""Scores FEM on the CGA-WIKI chats against the crowd label "the conversation reaches a personal attack".
This is agreement with crowd labels on ONE narrow question (a Wikipedia talk page chat ends in a personal attack or does not). It is not a stage accuracy and not an accuracy claim for the app.
FEM reads every chat (always-read), with its word rules alone or with the saved AI reader proposals on top.
Use:  python evals/fem_public/score_cga.py CHATS.json [READER.json] [--out FILE]
Run with the app's venv (needs ptb_app). The data and the output stay outside the repo."""
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "server")); sys.path.insert(0, str(ROOT / "evals" / "fem_rater"))
import fem_eval as E


def rates(rows: list[dict], k: int) -> dict:
    tp = sum(1 for r in rows if r["crowd"] and r["peak"] >= k); fp = sum(1 for r in rows if not r["crowd"] and r["peak"] >= k)
    fn = sum(1 for r in rows if r["crowd"] and r["peak"] < k); tn = sum(1 for r in rows if not r["crowd"] and r["peak"] < k)
    f = lambda a, b: None if b == 0 else round(a / b, 3)
    return {"flag_at_stage": k, "attack_chats_flagged": f(tp, tp + fn), "calm_chats_flagged": f(fp, fp + tn), "flagged_that_were_attacks": f(tp, tp + fp), "tp": tp, "fp": fp, "fn": fn, "tn": tn}


def main(argv) -> int:
    args = [a for i, a in enumerate(argv) if not a.startswith("--") and not (i and argv[i - 1] == "--out")]
    if not args: print(__doc__); return 2
    chats = json.loads(Path(args[0]).read_text())["exchanges"]; rd = json.loads(Path(args[1]).read_text())["chats"] if len(args) > 1 else None
    rows, failed = [], 0
    for e in chats:
        cands = []
        if rd is not None:
            rc = rd.get(e["id"])
            if rc and not (rc.get("windows") and rc.get("failed_windows") == rc.get("windows")): cands = rc["candidates"]
            else: failed += 1
        f = E.fem_read(e["messages"], None, cands, order_fallback=True)
        if not f["read"]: rows.append({"id": e["id"], "crowd": e["crowd"]["conversation_has_personal_attack"], "peak": 0, "not_read": True}); continue
        last = len(e["messages"])
        rows.append({"id": e["id"], "crowd": e["crowd"]["conversation_has_personal_attack"], "peak": f["loud"], "mode": f.get("mode"), "last_msg_harm": f["stance"].get(last) is not None, "first_s2": f["first_s2"], "n": last})
    out = {"is_a_score": False, "basis": "agreement with crowd labels on one question (conversation reaches a personal attack); not accuracy; not stage accuracy", "chats": len(rows), "reader_failed_chats": failed if rd is not None else None,
           "not_read": sum(1 for r in rows if r.get("not_read")), "modes": {m: sum(1 for r in rows if r.get("mode") == m) for m in ("full", "order_only")},
           "attack_chats": sum(1 for r in rows if r["crowd"]), "by_stage": {s: sum(1 for r in rows if r["peak"] == s) for s in range(5)},
           "peak_by_label": {str(lab): {s: sum(1 for r in rows if r["crowd"] == lab and r["peak"] == s) for s in range(5)} for lab in (True, False)},
           "rates": [rates(rows, k) for k in (1, 2, 3)]}
    dest = Path(argv[argv.index("--out") + 1]) if "--out" in argv else None
    if dest: dest.write_text(json.dumps({**out, "rows": rows}, indent=1))
    print(json.dumps(out, indent=1)); return 0


if __name__ == "__main__": raise SystemExit(main(sys.argv[1:]))
