"""Dumps the full FEM result for every chat of a chats file (with the saved AI reader proposals), so two versions of the code can be compared exactly.
Use:  python evals/fem_public/dump_results.py CHATS.json READER.json OUT.json
      python evals/fem_public/dump_results.py --compare BEFORE.json AFTER.json     (the same results once the new "pattern" key on marks is removed; prints every difference)
Run with the app's venv. Output stays outside the repo."""
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "server")); sys.path.insert(0, str(ROOT / "evals" / "fem_rater"))


STAGE_MARKS = {"T", "I", "E", "B"}          # added 2026-11-16: one mark per stage (loud track, carry "stage"); the High Risk mark "B" is now "HR"


def strip(x):
    if isinstance(x, dict): return {k: ("B" if (k == "mark" and v == "HR") else strip(v)) for k, v in x.items() if k != "pattern"}
    if isinstance(x, list): return [strip(v) for v in x if not (isinstance(v, dict) and v.get("mark") in STAGE_MARKS and v.get("track") == "loud" and "stage" in v)]
    return x


def main(argv) -> int:
    if argv[:1] == ["--compare"]:
        a = json.loads(Path(argv[1]).read_text()); b = json.loads(Path(argv[2]).read_text())
        diff = [i for i in sorted(set(a) | set(b)) if strip(a.get(i)) != strip(b.get(i))]
        added = sum(1 for r in b.values() for m in (r or {}).get("marks", []) if "pattern" in m); marks = sum(len((r or {}).get("marks", [])) for r in b.values())
        print(f"{len(a)} chats before, {len(b)} after; chats that differ without the pattern key: {len(diff)}; marks after: {marks}; marks with a pattern: {added}")
        for i in diff[:10]: print("DIFF", i)
        return 1 if diff or len(a) != len(b) else 0
    import fem_eval as E
    from ptb_app import fem_adapter
    chats = json.loads(Path(argv[0]).read_text())["exchanges"]; rd = json.loads(Path(argv[1]).read_text())["chats"]; out = {}
    for e in chats:
        rc = rd.get(e["id"]); ok = bool(rc) and not (rc.get("windows") and rc.get("failed_windows") == rc.get("windows"))
        out[e["id"]] = fem_adapter.run(E.prepared_from(e["messages"]), [], None, "standard", 2, rc["candidates"] if ok else [], order_fallback=True)
    Path(argv[2]).write_text(json.dumps(out, sort_keys=True, default=str)); print(len(out), "chats ->", argv[2]); return 0


if __name__ == "__main__": raise SystemExit(main(sys.argv[1:]))
