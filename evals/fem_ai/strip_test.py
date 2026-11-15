"""The strip test for the order-only fallback (AI-only; agreement with the AI consensus, never accuracy).
The same chats are read four ways and each is compared with the AI consensus labels:
  full        the chats as they are (times and reply links, as in the third fresh set)
  no_times    times removed, reply links kept
  no_links    reply links removed, times kept
  stripped    both removed, read with the order-only fallback (loud track from words and order; quiet track off)
Each is run with the word rules alone and, where a reader file for that variant exists, with the AI reader on top.
Use:  python evals/fem_ai/strip_test.py            (writes strip_fresh3.json)
The numbers are for deciding whether the fallback may be switched on. They say how much is lost without times, not how accurate FEM is."""
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "server")); sys.path.insert(0, str(ROOT / "evals" / "fem_rater")); sys.path.insert(0, str(HERE))
import fem_eval as E
import ai_eval as A

VARIANTS = {  # name: (chats file, reader file or None, order_fallback)
    "full": ("chats_fresh3.json", "reader4_fem2_qwen32b.json", True),
    "no_times": ("chats_fresh3_notimes.json", "reader4_fem2_qwen32b.json", True),
    "no_links": ("chats_fresh3_nolinks.json", None, True),
    "stripped": ("chats_fresh3_stripped.json", "reader_fresh3_stripped_qwen32b.json", True),
}


def row(msgs, cands, fallback):
    f = E.fem_read(msgs, None, cands, order_fallback=fallback)
    return {"read": f["read"], "mode": f.get("mode"), **({"loud": f["loud"], "R": f["R"], "Y": f["Y"], "quiet": f["quiet"], "Q": f["Q"]} if f["read"] else {})}


def main() -> int:
    cons = json.loads((HERE / "consensus_fresh3.json").read_text()); lab = cons["labels"]
    orig = {e["id"]: e for e in json.loads((HERE / "chats_fresh3.json").read_text())["exchanges"]}
    untimed = {i for i, e in orig.items() if not any(m.get("t") is not None or m.get("reply_to") for m in e["messages"])}
    out: dict = {"is_a_score": False, "human_validated": False, "basis": A.DISCLAIMER, "originally_without_times_or_links": sorted(untimed), "variants": {}}
    for name, (cf, rf, fb) in VARIANTS.items():
        ex = {e["id"]: e for e in json.loads((HERE / cf).read_text())["exchanges"]}; ids = sorted(set(lab) & set(ex))
        rd = json.loads((HERE / rf).read_text())["chats"] if rf and (HERE / rf).exists() else None
        for kind in ("words_only", "with_reader"):
            if kind == "with_reader" and rd is None: continue
            rows = {}
            for i in ids:
                if kind == "words_only": rows[i] = row(ex[i]["messages"], [], fb)
                else:
                    rc = rd.get(i); ok = bool(rc) and not (rc.get("windows") and rc.get("failed_windows") == rc.get("windows"))
                    rows[i] = row(ex[i]["messages"], rc["candidates"], fb) if ok else {"read": False}
            out["variants"].setdefault(name, {})[kind] = {"all": A._score(rows, lab, ids, "fem"), "originally_timed": A._score(rows, lab, [i for i in ids if i not in untimed], "fem"),
                                                           "originally_untimed": A._score(rows, lab, [i for i in ids if i in untimed], "fem"), "modes": {m: sum(1 for r in rows.values() if r.get("mode") == m) for m in ("full", "order_only")}}
    (HERE / "strip_fresh3.json").write_text(json.dumps(out, indent=1))
    keys = ("chats", "read", "not_read", "loud_exact", "loud_within_one", "R_within_one", "R_labelled", "false_R_flags", "false_R_rate")
    for name, v in out["variants"].items():
        for kind, d in v.items():
            for part in ("all", "originally_timed", "originally_untimed"):
                print(name, kind, part, {k: d[part][k] for k in keys}, d["modes"] if part == "all" else "")
    return 0


if __name__ == "__main__": raise SystemExit(main())
