"""The early-warning question on CGA-WIKI: read each chat WITHOUT its last comment (in every attack chat the last comment is the attack) and ask whether FEM or the Core already shows something before it.
Agreement with crowd labels on one forecasting question; not accuracy. FEM = word rules + the saved AI reader proposals, always-read. Candidates for the cut message are dropped (the reader is read window by window, so earlier messages are only slightly affected; `--verify` file = a reader run on the cut chats).
Use:  python evals/fem_public/score_early.py CHATS.json READER.json OUT.json [--already-cut]
      (--already-cut: the chats file already has its last comment removed, as cga_wiki_cut838.json; without it the script removes the last comment itself)
Run with the app's venv. The data and the output stay outside the repo."""
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "server")); sys.path.insert(0, str(ROOT / "evals" / "fem_rater")); sys.path.insert(0, str(ROOT / "evals" / "fem_ai"))
import fem_eval as E
import ai_eval as A


def pct(x, n): return None if n == 0 else round(100 * x / n, 1)


def main(argv) -> int:
    if len(argv) < 3: print(__doc__); return 2
    already = "--already-cut" in argv
    chats = json.loads(Path(argv[0]).read_text())["exchanges"]; rd = json.loads(Path(argv[1]).read_text())["chats"]; rows = []
    for e in chats:
        msgs = e["messages"] if already else e["messages"][:-1]
        if len(msgs) < 2: continue
        last = (msgs[-1]["n"] + 1) if already else e["messages"][-1]["n"]; rc = rd.get(e["id"]); ok = bool(rc) and not (rc.get("windows") and rc.get("failed_windows") == rc.get("windows"))
        cands = [c for c in (rc["candidates"] if ok else []) if c.get("n") != last and (c.get("n") or 0) < last]
        f = E.fem_read(msgs, None, cands, order_fallback=True); c = A._core(msgs, cands)
        rows.append({"id": e["id"], "crowd": e["crowd"]["conversation_has_personal_attack"], "n": len(msgs), "fem_peak": f["loud"] if f["read"] else 0, "fem_W": f.get("W") if f["read"] else None, "fem_Y": f.get("Y") if f["read"] else None, "fem_R": f.get("R") if f["read"] else None, "core_peak": c["loud"]})
    out = {"is_a_score": False, "basis": "agreement with crowd labels, chat read without its last comment; not accuracy", "chats": len(rows), "already_cut": already, "attack_chats": sum(1 for r in rows if r["crowd"]), "signals": {}}
    sig = {"FEM early warning (W)": lambda r: r["fem_W"] is not None, "FEM start mark (Y)": lambda r: r["fem_Y"] is not None, "FEM stage 1 or higher": lambda r: r["fem_peak"] >= 1, "FEM stage 2 or higher": lambda r: r["fem_peak"] >= 2,
           "FEM W or stage 1+": lambda r: r["fem_W"] is not None or r["fem_peak"] >= 1, "Core stage 1 or higher": lambda r: r["core_peak"] >= 1, "Core stage 2 or higher": lambda r: r["core_peak"] >= 2}
    for name, fn in sig.items():
        a = [r for r in rows if r["crowd"]]; o = [r for r in rows if not r["crowd"]]
        ta, to = sum(1 for r in a if fn(r)), sum(1 for r in o if fn(r))
        out["signals"][name] = {"attack_chats_flagged_pct": pct(ta, len(a)), "other_chats_flagged_pct": pct(to, len(o)), "share_of_flags_that_were_attack_chats_pct": pct(ta, ta + to), "attack": ta, "other": to}
    Path(argv[2]).write_text(json.dumps({**out, "rows": rows}, indent=1)); print(json.dumps(out, indent=1)); return 0


if __name__ == "__main__": raise SystemExit(main(sys.argv[1:]))
