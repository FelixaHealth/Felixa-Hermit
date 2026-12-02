"""Scores engine runs (run_set.py, code_only.py) against the frozen expected values of frozen_set.json. Usage: python score_set.py <rundir> <tag> [<tag> ...]  (files <rundir>/<id>_<tag>.json)
Per item: exact hits, misses (something expected, nothing or another place found) and false alarms (nothing expected, something found), for T, I, E, B, the stage, the kind of I, the quiet level, the quiet form and the held threat. Prints one line per chat and a count per item.
No accuracy claim: 24 made-up chats written by one writer. It shows whether each rule does what it says."""
import json, pathlib, sys

FROZEN = json.load(open(pathlib.Path(__file__).with_name("frozen_set.json")))["chats"]


def labels(case):
    lab = {}
    for m in case["messages"]: lab.setdefault(m["who"], f"P{len(lab) + 1}")
    return lab


def got_of(case, path):
    r = json.load(open(path))
    if r.get("state") != "done": return {"error": str(r.get("error") or r)[:160]}
    f = (r["result"] or {}).get("fem") or {}
    if f.get("status") != "read": return {"error": "FEM not read"}
    marks = {}
    for m in f["marks"]:
        if m["mark"] in ("T", "I", "E", "B") and m.get("track") == "loud": marks.setdefault(m["mark"], m["n"])
    tn = f.get("tension") or {}; v2 = f.get("model_v2") or {}; q = (v2.get("quiet") or {}).get("top") or {}
    name = {v: k for k, v in labels(case).items()}
    if v2.get("quiet"): person, level, form = name.get(q.get("person")), q.get("level", 0), q.get("form")
    else:                                                                                           # option OFF: the old quiet track (group exclusion only, no form name)
        best = max([x for e in f["exchange_results"] for x in e["quiet"]] or [{"stage": 0, "person": None}], key=lambda x: x["stage"])
        person, level, form = name.get(best["person"]) if best["stage"] else None, best["stage"], None
    ik = ((v2.get("i_kind") or {}).get("first") or {}).get("kind")
    return {"T": marks.get("T"), "I": marks.get("I"), "E": marks.get("E"), "B": marks.get("B"), "stage": max([e["loud"]["peak"] for e in f["exchange_results"]] or [0]), "I_kind": ik,
            "Q": {"person": person, "level": level, "form": form}, "Tp": sorted({(x["n"], x["kind"]) for x in (tn.get("t_react") or [])}),
            "TA7": next((a["n"] for a in (tn.get("actions") or []) if a["code"] == "TA-7"), None), "held": [h["n"] for h in (v2.get("held_threats") or []) if h.get("released_at") is None], "review": sorted(f.get("held_for_review") or [])}


TA7_TESTED = ("V11_night_silence_no_tension", "V12_unanswered_tension_long_gap")


def judge(cid, exp, got):
    row = {}
    for k in ("T", "I", "E", "B"):
        e, g = exp[k], got[k]
        row[k] = "hit" if e == g else "false_alarm" if e is None else "miss" if g is None else "wrong_place"
    row["stage"] = "hit" if exp["stage"] == got["stage"] else "over" if got["stage"] > exp["stage"] else "under"
    row["I_kind"] = None if exp["I_kind"] is None and got["I_kind"] is None else "hit" if exp["I_kind"] == got["I_kind"] else "miss" if got["I_kind"] is None else "wrong"
    eq, gq = exp["Q"], got["Q"]
    row["Q_level"] = "hit" if eq["level"] == gq["level"] else "false_alarm" if eq["level"] == 0 else "miss" if gq["level"] < eq["level"] else "over"
    row["Q_form"] = "hit" if eq["form"] == gq["form"] and (eq["person"] in (None, gq["person"])) else "miss" if gq["form"] is None else "false_alarm" if eq["form"] is None else "wrong"
    ta, tg = exp.get("TA7"), got["TA7"]
    row["TA7"] = None if cid not in TA7_TESTED else "hit" if ta == tg else "false_alarm" if ta is None else "miss"          # only the two chats whose reason names the late-reply indicator
    tp = {tuple(x) for x in exp.get("T_prime", [])}; gp = {tuple(x) for x in got["Tp"]}
    row["Tprime"] = None if not tp and not gp else f"{len(tp & gp)}/{len(tp)} +{len({n for n, _ in gp} - {n for n, _ in tp})}"
    he = exp.get("held_threat"); row["held"] = None if he is None and not got["held"] else "hit" if he == got["held"] else "hit_via_hand_off_screen" if he and he == got["review"] else "miss" if he else "false_alarm"          # the engine's hand-off screen sets explicit threats aside for a person before FEM reads them
    return row


def score(rundir, tag):
    rows = []; err = []
    for c in FROZEN:
        p = pathlib.Path(rundir) / f"{c['id']}_{tag}.json"
        if not p.exists(): continue
        g = got_of(c, p)
        if "error" in g: err.append(c["id"]); continue
        rows.append({"id": c["id"], "exp": c["expected"], "got": g, "judge": judge(c["id"], c["expected"], g)})
    return rows, err


def tally(rows):
    out = {}
    for k in ("T", "I", "E", "B", "stage", "I_kind", "Q_level", "Q_form", "TA7", "Tprime", "held"):
        vals = [r["judge"][k] for r in rows if r["judge"][k] is not None]
        if k == "Tprime": out[k] = {"found": sum(int(v.split("/")[0]) for v in vals), "expected": sum(int(v.split("/")[1].split()[0]) for v in vals), "extra": sum(int(v.split("+")[1]) for v in vals)}; continue
        out[k] = {x: vals.count(x) for x in sorted(set(vals))}
    return out


if __name__ == "__main__":
    rundir, tags = sys.argv[1], sys.argv[2:]
    allout = {}
    for t in tags:
        rows, err = score(rundir, t); allout[t] = {"tally": tally(rows), "errors": err, "rows": rows}
        print(f"== {t}: {len(rows)} chats scored, errors {err}")
        for r in rows:
            e, g, j = r["exp"], r["got"], r["judge"]
            print(f"{r['id']:38} exp T{e['T']} I{e['I']} E{e['E']} B{e['B']} S{e['stage']} {e['I_kind'] or '-':7} Q{e['Q']['level']}:{e['Q']['form'] or '-'}:{e['Q']['person'] or '-'}  |  got T{g['T']} I{g['I']} E{g['E']} B{g['B']} S{g['stage']} {g['I_kind'] or '-':7} Q{g['Q']['level']}:{g['Q']['form'] or '-'}:{g['Q']['person'] or '-'} TA7={g['TA7']} held={g['held']} review={g['review']} Tp={g['Tp']}")
        for k, v in allout[t]["tally"].items(): print(f"   {k:8} {v}")
    json.dump(allout, open(pathlib.Path(rundir) / "scores.json", "w"), indent=1, default=str)
