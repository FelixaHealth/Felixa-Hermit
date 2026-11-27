#!/usr/bin/env python3
"""The acceptance rule: may the tuned model replace the baseline?

  python3 gate.py reports/base/report.json reports/tuned/report.json [--min-chats 30]
Exit code 0 only for PASS. FAIL and INCONCLUSIVE both exit 1; the printed verdict tells them apart.

All numbers come from the same held-out chats (the ids both reports share), model column, temperature-0 answers.
  T, I, E exact   paired bootstrap of (tuned - baseline) over chats. Each mark must be equal within its 95% interval or better, and its point difference must not be below 0.
                  At least one of the three must improve with the interval above 0, or there is no reason to switch.
  High Risk recall   not lower than the baseline. Hard rule: no interval, no slack.
  Toxic precision    not lower.   False alarms per 100 calm messages: not higher.   Invalid JSON rate: not higher.
Fewer than --min-chats shared chats: prints "low n" and the verdict is INCONCLUSIVE, never PASS. A rule whose metric cannot be computed (for example no High Risk
message in the held-out file) also makes the verdict INCONCLUSIVE."""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scoring as S


def _stats(report: dict, ids: list) -> list:
    pc = report["columns"]["model"]["per_chat"]
    return [pc[k] for k in ids]


def evaluate(base: dict, tuned: dict, min_chats: int = 30, n_boot: int = 1000, seed: int = 7) -> dict:
    pb, pt = base["columns"]["model"]["per_chat"], tuned["columns"]["model"]["per_chat"]
    ids = sorted(set(pb) & set(pt))
    rows = []
    res = {"n_shared": len(ids), "n_base": len(pb), "n_tuned": len(pt), "rows": rows}
    if len(ids) < min_chats:
        res["verdict"] = "inconclusive"
        res["reason"] = f"low n: {len(ids)} shared chats, need {min_chats}"
        return res
    sb, st = _stats(base, ids), _stats(tuned, ids)
    mb, mt = S.metrics_from_counts(S.add_counts(sb)), S.metrics_from_counts(S.add_counts(st))
    improved = 0
    for k in ("T", "I", "E"):
        name = k + "_exact"
        d = S.paired_bootstrap(sb, st, name, n_boot, seed)
        if d is None:
            rows.append({"rule": name, "base": mb[name], "tuned": mt[name], "status": "inconclusive", "note": "not defined on these chats"})
            continue
        point, lo, hi = d
        if hi < 0:
            status, note = "fail", "worse, interval below 0"
        elif point < 0:
            status, note = "fail", "point difference below 0"
        elif lo > 0:
            status, note = "pass", "better, interval above 0"; improved += 1
        else:
            status, note = "pass", "equal within the interval"
        rows.append({"rule": name, "base": mb[name], "tuned": mt[name], "diff": point, "ci": [lo, hi], "status": status, "note": note})

    def hard(name, ok_fn, why):
        b, t = mb[name], mt[name]
        if b is None or t is None:
            rows.append({"rule": name, "base": b, "tuned": t, "status": "inconclusive", "note": "not defined on these chats"})
        else:
            ok = ok_fn(t, b)
            rows.append({"rule": name, "base": b, "tuned": t, "status": "pass" if ok else "fail", "note": why if not ok else "ok"})
    hard("hr_recall", lambda t, b: t >= b, "High Risk recall fell (hard rule)")
    hard("tox_precision", lambda t, b: t >= b, "Toxic precision fell")
    hard("false_alarms_per_100_calm", lambda t, b: t <= b, "more false alarms on calm chats")
    hard("invalid_json_rate", lambda t, b: t <= b, "more invalid answers")
    st_ = [r["status"] for r in rows]
    if "fail" in st_:
        res["verdict"] = "fail"
    elif "inconclusive" in st_:
        res["verdict"] = "inconclusive"
    elif improved == 0:
        res["verdict"] = "fail"
        res["reason"] = "no mark improved with the interval above 0"
    else:
        res["verdict"] = "pass"
    return res


def table(res: dict) -> str:
    f = lambda v: "  n/a " if v is None else f"{v:6.3f}"
    L = [f"shared held-out chats: {res['n_shared']} (baseline {res['n_base']}, tuned {res['n_tuned']})"]
    if res.get("reason") and not res["rows"]:
        L.append(res["reason"].upper() if res["reason"].startswith("low n") else res["reason"])
    for r in res["rows"]:
        ci = f" CI [{r['ci'][0]:+.3f}, {r['ci'][1]:+.3f}]" if r.get("ci") else ""
        L.append(f"{r['rule']:<28} base {f(r['base'])}  tuned {f(r['tuned'])}{ci}  {r['status'].upper():<12} {r['note']}")
    L.append("VERDICT: " + res["verdict"].upper() + (f" ({res['reason']})" if res.get("reason") else ""))
    return "\n".join(L)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("baseline_report"); ap.add_argument("tuned_report"); ap.add_argument("--min-chats", type=int, default=30)
    ap.add_argument("--n-boot", type=int, default=1000); ap.add_argument("--seed", type=int, default=7); ap.add_argument("--json")
    o = ap.parse_args()
    r = evaluate(json.load(open(o.baseline_report)), json.load(open(o.tuned_report)), o.min_chats, o.n_boot, o.seed)
    print(table(r))
    if o.json:
        json.dump(r, open(o.json, "w"), indent=1)
    sys.exit(0 if r["verdict"] == "pass" else 1)
