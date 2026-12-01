"""Score engine runs against the frozen expected marks. Usage: python score_set.py <casedir> <rundir> <tag> [<tag> ...]  (files <rundir>/<id>_<tag>.json written by run_set.py)
Counts per tag: T exact, T within 1, I exact, I within 1, stage exact, T present or absent right, false T on chats with no expected T, T-prime found (only for chats that list T_prime), and the lists of chats behind each count."""
import json, pathlib, sys


def extract(path):
    r = json.load(open(path))
    if r.get("state") != "done": return {"error": str(r.get("error") or r)[:200]}
    res = r["result"]; f = res["fem"]; marks = {}
    for m in f["marks"]:
        if m["mark"] != "G": marks.setdefault(m["mark"], m["n"])
    tn = f.get("tension") or {}
    return {"T": marks.get("T"), "I": marks.get("I"), "E": marks.get("E"), "B": marks.get("B"), "stage": max([e["loud"]["peak"] for e in f["exchange_results"]] or [0]), "Tp": sorted({(x["n"], x["kind"]) for x in (tn.get("t_react") or [])}),
            "via": next((m.get("via") for m in f["marks"] if m["mark"] == "T"), None)}


def within(a, b, k):
    return (a is None and b is None) or (a is not None and b is not None and abs(a - b) <= k)


def score(casedir, rundir, tag):
    rows = []; err = []
    for p in sorted(pathlib.Path(casedir).glob("[CU][0-9]*.json")):
        c = json.load(open(p)); f = pathlib.Path(rundir) / f"{c['id']}_{tag}.json"
        if not f.exists(): continue
        g = extract(f)
        if "error" in g: err.append(c["id"]); continue
        e = c["expected"]; tp = {tuple(x) for x in e.get("T_prime", [])}; got = {tuple(x) for x in g["Tp"]}
        rows.append({"id": c["id"], "exp": {k: e.get(k) for k in ("T", "I", "stage")}, "got": {k: g[k] for k in ("T", "I", "E", "B", "stage")}, "T0": g["T"] == e["T"], "T1": within(g["T"], e["T"], 1), "I0": g["I"] == e["I"], "I1": within(g["I"], e["I"], 1), "S0": g["stage"] == e["stage"],
                     "Tpresent": (g["T"] is None) == (e["T"] is None), "falseT": e["T"] is None and g["T"] is not None, "noT": e["T"] is None, "Tp_kind": len(tp & got), "Tp_exp": len(tp), "Tp_extra": len({n for n, _ in got} - {n for n, _ in tp})})
    s = {"chats": len(rows), "errors": err, **{k: sum(r[k] for r in rows) for k in ("T0", "T1", "I0", "I1", "S0", "Tpresent", "falseT", "noT", "Tp_kind", "Tp_exp", "Tp_extra")}}
    s["false_T_ids"] = [r["id"] for r in rows if r["falseT"]]; s["rows"] = rows; return s


if __name__ == "__main__":
    casedir, rundir, tags = sys.argv[1], sys.argv[2], sys.argv[3:]
    print(f"{'tag':14} n  Texact Twithin1 Iexact Iwithin1 stage Tpresent falseT/noT  Tprime(found/exp, extra)")
    out = {}
    for t in tags:
        s = score(casedir, rundir, t); out[t] = s
        print(f"{t:14} {s['chats']:<2} {s['T0']:<6} {s['T1']:<8} {s['I0']:<6} {s['I1']:<8} {s['S0']:<5} {s['Tpresent']:<8} {s['falseT']}/{s['noT']:<7} {s['Tp_kind']}/{s['Tp_exp']}, extra {s['Tp_extra']}  errors {s['errors']}  falseT {s['false_T_ids']}")
    json.dump(out, open(pathlib.Path(rundir) / "scores.json", "w"), indent=1)
