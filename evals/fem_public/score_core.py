"""The Core against FEM on the CGA-WIKI chats, on the one crowd-labelled question: does the conversation reach a personal attack?
Both read the same chats; FEM from `score_cga.py` (saved rows), the Core here, with the word rules alone and with the AI reader's proposals on top (the Core is given no engine flags: the app's pattern engine is not run).
Agreement with crowd labels on one question; not accuracy and not stage accuracy.
Use:  python evals/fem_public/score_core.py CHATS.json READER.json FEM_ROWS.json OUT.json
Run with the app's venv. The data and the output stay outside the repo."""
from __future__ import annotations
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "server")); sys.path.insert(0, str(ROOT / "evals" / "fem_rater")); sys.path.insert(0, str(ROOT / "evals" / "fem_ai"))
import ai_eval as A


def rate(rows: list, k: int, lab: bool, key: str = "peak"):
    sel = [r for r in rows if r["crowd"] == lab]
    if not sel: return float("nan")
    return sum(1 for r in sel if r[key] >= k) / len(sel)


def paired(a: dict, b: dict, k: int, lab: bool) -> dict:
    ids = [i for i in a if a[i]["crowd"] == lab]; n = len(ids)
    if not n: return {"n": 0}
    up = sum(1 for i in ids if a[i]["peak"] < k <= b[i]["peak"]); dn = sum(1 for i in ids if b[i]["peak"] < k <= a[i]["peak"])
    d = (up - dn) / n; se = math.sqrt(max(up + dn - (up - dn) ** 2 / n, 0)) / n
    return {"n": n, "only_second_flags": up, "only_first_flags": dn, "difference": round(d, 3), "plus_minus": round(1.96 * se, 3)}


def main(argv) -> int:
    if len(argv) < 4: print(__doc__); return 2
    chats = json.loads(Path(argv[0]).read_text())["exchanges"]; rd = json.loads(Path(argv[1]).read_text())["chats"]
    fem = {r["id"]: r for r in json.loads(Path(argv[2]).read_text())["rows"]}
    words, ai = {}, {}
    for e in chats:
        crowd = e["crowd"]["conversation_has_personal_attack"]; rc = rd.get(e["id"]); ok = bool(rc) and not (rc.get("windows") and rc.get("failed_windows") == rc.get("windows"))
        words[e["id"]] = {"crowd": crowd, "peak": A._core(e["messages"], [])["loud"]}
        ai[e["id"]] = {"crowd": crowd, "peak": A._core(e["messages"], rc["candidates"] if ok else [])["loud"]}
    femw = {i: {"crowd": r["crowd"], "peak": r["peak"]} for i, r in fem.items()}
    out = {"is_a_score": False, "basis": "agreement with crowd labels on one question; not accuracy; the Core got no engine flags", "chats": len(chats), "rates": {}, "paired_fem_minus_core_with_reader": {}}
    for name, rows in (("core_words", words), ("core_with_reader", ai), ("fem_with_reader", femw)):
        lst = list(rows.values()); out["rates"][name] = {f"stage_{k}_or_higher": {"attack_chats": round(rate(lst, k, True), 3), "other_chats": round(rate(lst, k, False), 3)} for k in (1, 2, 3)}
    for k in (1, 2, 3): out["paired_fem_minus_core_with_reader"][f"stage_{k}"] = {"attack": paired(ai, femw, k, True), "other": paired(ai, femw, k, False)}
    Path(argv[3]).write_text(json.dumps({**out, "core_words": words, "core_ai": ai}, indent=1)); print(json.dumps(out, indent=1)); return 0


if __name__ == "__main__": raise SystemExit(main(sys.argv[1:]))
