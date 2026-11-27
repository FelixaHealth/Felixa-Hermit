#!/usr/bin/env python3
"""Runs the SAME held-out file through several model tags and prints accuracy against speed per tag. Use it to pick a quantisation
(Q4_K_M, Q5_K_M, Q8_0, an mlx-converted build served some other way) or to compare base, tuned and student models.

  python3 quant_compare.py teach_heldout.jsonl --tags hermit-marks:q4_K_M hermit-marks:q5_K_M hermit-marks:q8_0 --workers 4

The client is injected in tests: client(tag, request_dict) -> Ollama response dict. Prints one row per tag and picks the fastest tag
whose accuracy is within `--tolerance` points of the best on exact T, I, E and with High Risk recall no lower than the best (no slack).
Plan: see docs/FINETUNE_SPEED_AND_ACCURACY.md, "Quantisation experiment". Nothing here has run against real models yet."""
import argparse, json
from collections import OrderedDict

try:
    from ._common import POS_KEYS
    from .fast_infer import benchmark, ollama_client
except ImportError:
    from _common import POS_KEYS
    from fast_infer import benchmark, ollama_client
from eval_marks import items_from, score                                  # the existing scorer (accuracy/train_on_mac/eval_marks.py)


def _pct(a, b):
    return None if not b else round(100.0 * a / b, 1)


def summarise(tag: str, items: dict, bench: dict) -> dict:
    """One row: accuracy numbers from the existing scorer plus the speed numbers from benchmark()."""
    ids = list(items)
    answers = {k: r["marks"] for k, r in zip(ids, bench["rows"])}
    s = score(items, answers)
    return {"tag": tag, "chats": s["n"], "tie_exact_pct": _pct(s["tie_exact"], s["tie_n"]),
            **{f"{x}_pct": _pct(s[f"{x}_right"], s[f"{x}_n"]) for x in "TIE"},
            "hr_recall_pct": _pct(s["hr_tp"], s["hr_tp"] + s["hr_fn"]), "tox_precision_pct": _pct(s["tox_tp"], s["tox_tp"] + s["tox_fp"]),
            "bad_format": s["bad_format"], "bad_order": s["bad_order"],
            "tokens_per_s": bench["tokens_per_s"], "chats_per_min": bench["chats_per_min"], "latency_p95_s": bench["latency_p95_s"]}


def compare(rows_or_items, tags: list[str], client, workers: int = 4, **kw) -> list[dict]:
    """rows_or_items: the held-out jsonl rows (list of dicts) or the dict returned by items_from. client(tag, request) -> response."""
    items = rows_or_items if isinstance(rows_or_items, dict) else items_from(rows_or_items)
    chats = [it["messages"] for it in items.values()]
    out = []
    for tag in tags:
        bench = benchmark(lambda req, tag=tag: client(tag, req), chats, tag, workers, **kw)
        out.append(summarise(tag, items, bench))
    return out


def pick(rows: list[dict], tolerance: float = 1.0) -> dict | None:
    """Fastest tag (chats per minute) whose tie_exact is within `tolerance` points of the best and whose High Risk recall is not below the best."""
    ok = [r for r in rows if r["tie_exact_pct"] is not None]
    if not ok:
        return None
    best_tie = max(r["tie_exact_pct"] for r in ok)
    best_hr = max((r["hr_recall_pct"] or 0) for r in ok)
    fit = [r for r in ok if r["tie_exact_pct"] >= best_tie - tolerance and (r["hr_recall_pct"] or 0) >= best_hr]
    return max(fit, key=lambda r: r["chats_per_min"]) if fit else None


def table(rows: list[dict]) -> str:
    cols = OrderedDict([("tag", "tag"), ("tie_exact_pct", "TIE%"), ("T_pct", "T%"), ("I_pct", "I%"), ("E_pct", "E%"), ("hr_recall_pct", "HRrec%"), ("tox_precision_pct", "TOXprec%"),
                        ("bad_format", "badfmt"), ("tokens_per_s", "tok/s"), ("chats_per_min", "chats/min"), ("latency_p95_s", "p95 s")])
    lines = ["  ".join(f"{v:>10}" for v in cols.values())]
    for r in rows:
        lines.append("  ".join(f"{str(r.get(k, '')):>10}" for k in cols))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("heldout_jsonl"); ap.add_argument("--tags", nargs="+", required=True); ap.add_argument("--url", default="http://127.0.0.1:11434")
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--tolerance", type=float, default=1.0)
    o = ap.parse_args(argv)
    base = ollama_client(o.url)
    with open(o.heldout_jsonl) as f:
        held = [json.loads(x) for x in f if x.strip()]
    rows = compare(held, o.tags, lambda tag, req: base(req), o.workers)
    print(table(rows))
    best = pick(rows, o.tolerance)
    print("\nchoice:", best["tag"] if best else "none (no tag is within tolerance)")


if __name__ == "__main__":
    main()
