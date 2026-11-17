"""Metric 7 of the spec (report only): for each outlook level, the share of messages after which a HIGHER stage followed within 10 messages. Same chats and AI reader proposals as dump_results.py.
Use:  python evals/fem_public/score_outlook.py CHATS.json READER.json [AHEAD]
Counts only; no text is printed. A level is useful only if the shares rise from low to high. The outlook has not been shown to be right: there are no human labels."""
from __future__ import annotations
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "server")); sys.path.insert(0, str(ROOT / "evals" / "fem_rater"))


def main(argv) -> int:
    import fem_eval as E
    from ptb_app import fem_adapter
    chats = json.loads(Path(argv[0]).read_text())["exchanges"]; rd = json.loads(Path(argv[1]).read_text())["chats"]; ahead = int(argv[2]) if len(argv) > 2 else 10
    seen, higher, trend = Counter(), Counter(), Counter(); by_stage = Counter(); n_chats = 0
    for e in chats:
        rc = rd.get(e["id"]); ok = bool(rc) and not (rc.get("windows") and rc.get("failed_windows") == rc.get("windows"))
        r = fem_adapter.run(E.prepared_from(e["messages"]), [], None, "standard", 2, rc["candidates"] if ok else [], order_fallback=True)
        if r.get("status") != "read": continue
        n_chats += 1
        for x in r["exchange_results"]:
            stage = [s["stage"] for s in x["loud"]["by_message"]]; ou = x["outlook"]["by_message"]
            for k, o in enumerate(ou):
                if o["level"] == "top stage": continue          # nothing can be higher
                seen[o["level"]] += 1; later = stage[k + 1:k + 1 + ahead]
                if later and max(later) > stage[k]: higher[o["level"]] += 1
                by_stage[(stage[k], o["level"], "seen")] += 1; by_stage[(stage[k], o["level"], "higher")] += 1 if later and max(later) > stage[k] else 0
                if o["trend"] == "rising": trend["rising_seen"] += 1; trend["rising_higher"] += 1 if later and max(later) > stage[k] else 0
    print(f"{n_chats} chats read; within {ahead} messages a higher stage followed after:")
    for lv in ("low", "medium", "high"): print(f"  {lv:7s} {higher[lv]:6d} of {seen[lv]:6d} messages  {('%.3f' % (higher[lv] / seen[lv])) if seen[lv] else 'n/a'}")
    print("  by the stage the chat was in at that message (a chat already high has little room to go higher):")
    for st in range(4):
        row = []
        for lv in ("low", "medium", "high"):
            a, b = by_stage[(st, lv, "higher")], by_stage[(st, lv, "seen")]; row.append(f"{lv} {a}/{b}" + (f" ({a / b:.2f})" if b else ""))
        print(f"    S{st}: " + "   ".join(row))
    print(f"  rising trend: {trend['rising_higher']} of {trend['rising_seen']}")
    return 0


if __name__ == "__main__": raise SystemExit(main(sys.argv[1:]))
