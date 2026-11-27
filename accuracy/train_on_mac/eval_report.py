#!/usr/bin/env python3
"""Research-grade report for a marks model on the held-out file (extends eval_marks.py, which keeps working).

  python3 eval_report.py teach_heldout.jsonl --model hermit-marks --out reports/tuned            # greedy answer, temperature 0
  python3 eval_report.py teach_heldout.jsonl --model qwen2.5:7b --samples 5 --out reports/base  # plus 5 answers at temperature 0.7 (self-consistency, vote column)
      [--preds engine_preds.json]   the engine's own readings (run_engine.py output) as a comparison column
      [--ceiling agg/ceiling.json]  the human ceiling from aggregate.py: adds a ceiling-normalised score

Writes report.json and report.md. Every number comes with a 95% bootstrap interval resampled over CHATS (not messages).
Results are split by stratum: source, group size, language (when the rows have it), calm vs marked. Strata under 30 chats say "low n".
Metrics: T, I, E exact / within 1 / within 2 messages; invalid JSON rate; order violations; Toxic, High Risk, De-escalation precision, recall, F1 per message;
false alarms per 100 messages of calm chats (a calm chat has no mark in the gold answer; a false alarm is a message the model marks Toxic, High Risk, I, E or B);
early-warning lead time (messages between the model's first T or I and the first gold Toxic message, over chats that have a gold Toxic message; negative = late).
The model client is injectable: a function (messages, temperature) -> answer text. Nothing here prints or stores chat text."""
import argparse, json, os, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C, scoring as S, aggregate as A
from marks_task import SYSTEM, format_chat, parse_answer

LOW_N = 30
SHOW = ["T_exact", "T_within1", "T_within2", "I_exact", "I_within1", "I_within2", "E_exact", "E_within1", "E_within2", "invalid_json_rate", "order_violation_rate",
        "tox_precision", "tox_recall", "tox_f1", "hr_precision", "hr_recall", "hr_f1", "de_precision", "de_recall", "de_f1",
        "false_alarms_per_100_calm", "lead_mean", "early_rate"]
STRATUM_SHOW = ["T_exact", "I_exact", "E_exact", "tox_f1", "hr_recall", "false_alarms_per_100_calm", "invalid_json_rate"]
NORMALISED = ["T_exact", "I_exact", "E_exact", "T_within1", "I_within1", "E_within1", "tox_f1", "hr_f1", "de_f1"]


# ---- model clients
def ollama_client(url: str = "http://127.0.0.1:11434", model: str = "", timeout: int = 300):
    """Default client: Ollama's chat API on this machine. Temperature 0 for the headline answer."""
    def ask(messages: list, temperature: float) -> str:
        body = {"model": model, "stream": False, "options": {"temperature": temperature}, "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": format_chat(messages)}]}
        req = urllib.request.Request(url.rstrip("/") + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())["message"]["content"]
    return ask


def _parse(client, messages, temperature):
    try:
        return parse_answer(client(messages, temperature), len(messages))
    except Exception:                       # a failed call is an unreadable answer; the error text is never kept (it may echo chat text)
        return None


def run_model(items: dict, client, samples: int = 0, sample_temp: float = 0.7) -> dict:
    """{id: {"greedy": marks|None, "samples": [marks|None, ...]}}"""
    out = {}
    for k in sorted(items):
        msgs = items[k]["messages"]
        out[k] = {"greedy": _parse(client, msgs, 0), "samples": [_parse(client, msgs, sample_temp) for _ in range(samples)]}
    return out


def vote(samples: list, n: int):
    """Majority over the readable samples (same rule as aggregate.py); None when none is readable."""
    ok = [s for s in samples if s is not None]
    if not ok:
        return None
    tie, _ = A.majority_consensus(ok, n, "tie")
    th, _ = A.majority_consensus(ok, n, "th")
    return {**tie, **th}


def consistency(samples: list, greedy) -> float | None:
    key = lambda m: None if m is None else (tuple(m.get(k) for k in "TIE"), tuple(m.get("tox", [])), tuple(m.get("hr", [])))
    if not samples or greedy is None:
        return None
    return sum(key(s) == key(greedy) for s in samples) / len(samples)


# ---- scoring and strata
def strata_of(it: dict) -> dict:
    who = len({m.get("who") for m in it["messages"]})
    out = {"source": it.get("source") or "unknown", "group_size": "2" if who <= 2 else "3" if who == 3 else "4+",
           "kind": "calm" if S.is_calm(it["gold"], it["has_tie"], it["has_th"]) else "marked"}
    if it.get("lang"):
        out["language"] = it["lang"]
    return out


def score_column(items: dict, preds: dict, n_boot: int, seed: int) -> dict:
    """preds: {id: marks|None}. Ids missing from preds are left out of this column."""
    ids = [k for k in sorted(items) if k in preds]
    per = {k: S.chat_stats(items[k]["gold"], preds[k], len(items[k]["messages"]), items[k]["has_tie"], items[k]["has_th"]) for k in ids}
    stats = [per[k] for k in ids]
    metrics = _with_ci(stats, n_boot, seed)
    groups: dict = {}
    for k in ids:
        for dim, val in strata_of(items[k]).items():
            groups.setdefault(f"{dim}={val}", []).append(per[k])
    strata = {}
    for name, st in sorted(groups.items()):
        m = _with_ci(st, max(100, n_boot // 5), seed, STRATUM_SHOW)
        m["low_n"] = len(st) < LOW_N
        strata[name] = m
    return {"n_chats": len(ids), "metrics": metrics, "strata": strata, "per_chat": per}


def _with_ci(stats: list, n_boot: int, seed: int, only=None) -> dict:
    m = S.metrics_from_counts(S.add_counts(stats))
    ci = S.bootstrap(stats, n_boot, seed) if stats else {}
    names = only if only else m.keys()
    return {k: {"value": m[k], "lo": ci.get(k, (None, None))[0], "hi": ci.get(k, (None, None))[1]} for k in list(names) + ["n_chats"]}


def engine_marks(preds: dict) -> dict:
    return {k: C.marks_from_stages(v.get("fem") or [], v.get("tox") or [], v.get("hr") or []) for k, v in preds.items() if v}


def normalised(metrics: dict, ceiling: dict | None) -> dict:
    """model value / human ceiling value, for metrics both have. The ceiling is each rater against the others' consensus; the model is scored against one teacher's answer, so a ratio can pass 1."""
    if not ceiling:
        return {}
    out = {}
    for k in NORMALISED:
        c = (ceiling.get("metrics") or {}).get(k, {}).get("value")
        v = metrics.get(k, {}).get("value")
        if c and v is not None:
            out[k] = {"model": v, "ceiling": c, "ratio": v / c}
    return out


def build_report(items: dict, results: dict, meta: dict, engine: dict | None = None, ceiling: dict | None = None, n_boot: int = 1000, seed: int = 7) -> dict:
    greedy = {k: r["greedy"] for k, r in results.items()}
    cols = {"model": score_column(items, greedy, n_boot, seed)}
    if any(r["samples"] for r in results.values()):
        votes = {k: vote(r["samples"], len(items[k]["messages"])) for k, r in results.items()}
        cols["vote"] = score_column(items, votes, n_boot, seed)
        cs = [consistency(r["samples"], r["greedy"]) for r in results.values()]
        cs = [c for c in cs if c is not None]
        meta = {**meta, "self_consistency": sum(cs) / len(cs) if cs else None}
    if engine is not None:
        cols["engine"] = score_column(items, engine_marks(engine), n_boot, seed)
    rep = {"meta": meta, "columns": cols, "ceiling": ceiling or None, "ceiling_normalised": normalised(cols["model"]["metrics"], ceiling)}
    return rep


# ---- output
def _f(m, k):
    v = (m or {}).get(k)
    if not v or v["value"] is None:
        return "n/a"
    s = f"{v['value']:.0f}" if k.endswith(("_n", "chats")) else f"{v['value']:.3f}"
    if v.get("lo") is not None:
        s += f" [{v['lo']:.3f}, {v['hi']:.3f}]"
    return s


def render_md(rep: dict) -> str:
    cols, meta = rep["columns"], rep["meta"]
    names = list(cols)
    L = [f"# Marks report: {meta.get('model', '?')}", "",
         f"Held-out file sha256 `{str(meta.get('heldout_sha256', ''))[:16]}`, {cols['model']['n_chats']} chats, {meta.get('n_boot')} bootstrap draws over chats, seed {meta.get('seed')}.",
         "Intervals are 95%. The gold answer is one teacher's answer, not a consensus, unless the held-out file was built from consensus rows."]
    if cols["model"]["n_chats"] < LOW_N:
        L.append(f"**Low n: under {LOW_N} chats. Treat every number as a sketch.**")
    if meta.get("self_consistency") is not None:
        L.append(f"Self-consistency: {meta['self_consistency']:.2f} of the {meta.get('samples')} sampled answers per chat equal the temperature-0 answer.")
    L += ["", "| Metric | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    for k in SHOW:
        L.append(f"| {k} | " + " | ".join(_f(cols[c]["metrics"], k) for c in names) + " |")
    if rep["ceiling_normalised"]:
        L += ["", "## Ceiling-normalised score", "Model value divided by the human ceiling (raters scored against the consensus of the others). Above 1 means the model matches one teacher better than teachers match their peers; read with care.", "",
              "| Metric | model | human ceiling | ratio |", "|---|---|---|---|"]
        L += [f"| {k} | {v['model']:.3f} | {v['ceiling']:.3f} | {v['ratio']:.2f} |" for k, v in rep["ceiling_normalised"].items()]
    L += ["", "## By stratum (model column)", "", "| Stratum | chats | " + " | ".join(STRATUM_SHOW) + " |", "|---|---|" + "---|" * len(STRATUM_SHOW)]
    for s, m in cols["model"]["strata"].items():
        n = int(m["n_chats"]["value"])
        L.append(f"| {s}{' (low n)' if m['low_n'] else ''} | {n} | " + " | ".join(_f(m, k) for k in STRATUM_SHOW) + " |")
    return "\n".join(L) + "\n"


def run(heldout_rows: list, client, out_dir: str, model: str = "?", samples: int = 0, engine: dict | None = None, ceiling: dict | None = None,
        n_boot: int = 1000, seed: int = 7, heldout_sha: str = "", allow_train_rows: bool = False) -> dict:
    if not allow_train_rows and any(not r.get("held_out") for r in heldout_rows):
        raise SystemExit("This file has rows that are not held out. Score on the held-out export only (/api/teach/export/heldout).")
    items = C.items_from_rows(heldout_rows)
    if not items:
        raise SystemExit("No items to score.")
    results = run_model(items, client, samples)
    meta = {"model": model, "samples": samples, "n_boot": n_boot, "seed": seed, "heldout_sha256": heldout_sha, "n_items": len(items),
            "prompt_sha256": C.sha256_bytes(SYSTEM.encode())}
    rep = build_report(items, results, meta, engine, ceiling, n_boot, seed)
    C.write_json(os.path.join(out_dir, "report.json"), rep)
    with open(os.path.join(out_dir, "report.md"), "w", encoding="utf-8") as f:
        f.write(render_md(rep))
    return rep


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("heldout_jsonl"); ap.add_argument("--model", required=True); ap.add_argument("--url", default="http://127.0.0.1:11434")
    ap.add_argument("--samples", type=int, default=0); ap.add_argument("--preds"); ap.add_argument("--ceiling"); ap.add_argument("--out", default="report")
    ap.add_argument("--n-boot", type=int, default=1000); ap.add_argument("--seed", type=int, default=7)
    o = ap.parse_args()
    rep = run(C.read_jsonl(o.heldout_jsonl), ollama_client(o.url, o.model), o.out, o.model, o.samples, json.load(open(o.preds)) if o.preds else None,
              json.load(open(o.ceiling)) if o.ceiling else None, o.n_boot, o.seed, C.sha256_file(o.heldout_jsonl))
    print(render_md(rep))
