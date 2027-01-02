"""The teaching dashboard (owner only): how each rater answers, how raters agree, how well the raters score on known-answer items, and how the model is learning.
Everything here is computed from the answers in teach.db and from the model records the Mac pipeline writes to models.json. Nothing is invented.
Rater IDs (RTR-001 ...) are used in every list; e-mail addresses appear only in the owner's rater list."""
from __future__ import annotations
import itertools, json, math, os
import config
import teach_store as T

LOW_N = 30                    # fewer shared items than this: the percentage is marked "low n"
FAR_GAP = 20                  # a rater is flagged when their agreement is this many points under the others'
MODELS_PATH = os.environ.get("HERMIT_MODELS") or os.path.join(config.DATA, "models.json")
MAX_MODELS = 200
SCORE_SUFFIX = ("_exact", "_precision", "_recall", "_f1", "_accuracy")     # shares: 0 to 1 is shown as percent. Counts and rates per 100 stay as they are.


def _tie_key(t: dict):
    return (t.get("T"), t.get("I"), t.get("E"), tuple(t.get("I_more") or ()), tuple(t.get("E_more") or ()))


def _react_key(t: dict):
    return tuple((r["n"], r["kind"]) for r in sorted(t.get("T_react") or [], key=lambda r: r["n"]))


def _danger_key(t: dict):
    return (bool(t.get("tox")), bool(t.get("hr")))


def _summary(block: str, t: dict) -> str:
    """A short plain line with message numbers from 1."""
    if block == "tie":
        parts = []
        for k in ("T", "I", "E", "B"):
            if t.get(k) is not None:
                more = t.get(k + "_more") or []
                parts.append(f"{k} {', '.join(str(x + 1) for x in [t[k], *more])}")
        if t.get("T_react"):
            parts.append("T\u2032 " + ", ".join(f"{r['n'] + 1} {r['kind']}" for r in sorted(t["T_react"], key=lambda r: r["n"])))
        return " · ".join(parts) or "no marks"
    nums = lambda k: ", ".join(str(x + 1) for x in t.get(k) or []) or "none"
    return f"Toxic {nums('tox')} · High Risk {nums('hr')}"


def _answers(c) -> dict:
    """{(item, block): {email: truth}} for answers that count (a rater who left the chat for someone else is left out), plus items and timing."""
    its = {r["id"]: T._row(r) for r in c.execute("SELECT * FROM items")}
    skip = {(r["item_id"], r["teacher"]) for r in c.execute("SELECT item_id, teacher FROM skips")}
    out: dict = {}
    for r in c.execute("SELECT item_id, block, teacher, choice, own FROM answers"):
        if (r["item_id"], r["teacher"]) in skip or r["item_id"] not in its:
            continue
        t = T.truth(its[r["item_id"]], r["block"], r["choice"], json.loads(r["own"]) if r["own"] else None)
        out.setdefault((r["item_id"], r["block"]), {})[r["teacher"]] = t
    return its, out


def _pair(shared: int, agree: int) -> dict:
    return {"shared": shared, "agree": agree, "pct": round(100 * agree / shared) if shared else None, "low_n": shared < LOW_N}


def gold_scores(c, its: dict, answers: dict, rid: dict) -> dict:
    """Per rater: how often their answer matches the owner's known answer. Marks: T, I and E all on the right message. Danger: the same Toxic and High Risk messages. Pattern: the owner's pattern is among theirs."""
    res: dict = {}
    pats = {(r["item_id"], r["teacher"]): json.loads(r["patterns"]) for r in c.execute("SELECT item_id, teacher, patterns FROM pattern_answers")}
    for iid, it in its.items():
        g = it["gold"]
        if not g:
            continue
        for email in {e for (i, _b), per in answers.items() if i == iid for e in per}:
            s = res.setdefault(rid.get(email, email), {"items": set(), "tie_n": 0, "tie_ok": 0, "danger_n": 0, "danger_ok": 0, "pattern_n": 0, "pattern_ok": 0})
            s["items"].add(iid)
            t = answers.get((iid, "tie"), {}).get(email)
            if t is not None:
                s["tie_n"] += 1
                s["tie_ok"] += _tie_key(t) == _tie_key(T.truth(it, "tie", "n", g["tie"]))
            d = answers.get((iid, "th"), {}).get(email)
            if d is not None:
                s["danger_n"] += 1
                gd = g["th"]
                s["danger_ok"] += sorted(d.get("tox") or []) == sorted(gd.get("tox") or []) and sorted(d.get("hr") or []) == sorted(gd.get("hr") or [])
            if "pattern" in g and (iid, email) in pats:
                s["pattern_n"] += 1
                mine, want = pats[(iid, email)], g["pattern"]
                s["pattern_ok"] += (mine == want) if want == "none" or mine == "none" else bool(set(want) & set(mine))
    for s in res.values():
        s["items"] = len(s["items"])
    return res


def dashboard() -> dict:
    with T.db() as c:
        rid = {r["email"]: r["rid"] for r in c.execute("SELECT email, rid FROM raters")}
        its, answers = _answers(c)
        by: dict = {}
        for r in c.execute("SELECT item_id, teacher, choice, ms FROM answers"):
            if r["item_id"] not in its:
                continue
            s = by.setdefault(r["teacher"], {"answers": 0, "items": set(), "ms": [], "choices": {"a": 0, "b": 0, "n": 0, "z": 0}})
            s["answers"] += 1; s["items"].add(r["item_id"]); s["choices"][r["choice"]] += 1
            if r["ms"] > 0:
                s["ms"].append(r["ms"])
        gold = gold_scores(c, its, answers, rid)
        left = {}
        for r in c.execute("SELECT teacher, COUNT(*) n FROM skips GROUP BY teacher"):
            left[r["teacher"]] = r["n"]
        pattern_n = {r["teacher"]: r["n"] for r in c.execute("SELECT teacher, COUNT(*) n FROM pattern_answers GROUP BY teacher")}

    # agreement between every two raters, on the chats both answered
    pair_tot: dict = {}
    dis: list = []
    react_tot: dict = {}              # T-prime (T_react) agreement, kept apart so the numbers above do not move. Counted only on chats where at least one of the two marked a T-prime.
    react_dis: list = []
    for (iid, block), per in sorted(answers.items()):
        key = _tie_key if block == "tie" else _danger_key
        for e1, e2 in itertools.combinations(sorted(per, key=lambda e: rid.get(e, e)), 2):
            ok = key(per[e1]) == key(per[e2])
            p = pair_tot.setdefault((rid.get(e1, e1), rid.get(e2, e2)), {"tie": [0, 0], "danger": [0, 0]})["tie" if block == "tie" else "danger"]
            p[0] += 1; p[1] += ok
        if block == "tie":
            for e1, e2 in itertools.combinations(sorted(per, key=lambda e: rid.get(e, e)), 2):
                if per[e1].get("T_react") or per[e2].get("T_react"):
                    p = react_tot.setdefault((rid.get(e1, e1), rid.get(e2, e2)), [0, 0])
                    p[0] += 1; p[1] += _react_key(per[e1]) == _react_key(per[e2])
            if len({_react_key(t) for t in per.values()}) > 1:
                react_dis.append({"item": iid, "held_out": its[iid]["held_out"], "gold": bool(its[iid]["gold"]),
                                  "picks": sorted(({"rater_id": rid.get(e, e), "says": ", ".join(f"{r['n'] + 1} {r['kind']}" for r in sorted(t.get("T_react") or [], key=lambda r: r["n"])) or "none"} for e, t in per.items()), key=lambda x: x["rater_id"])})
        if len(per) >= 2 and len({key(t) for t in per.values()}) > 1:
            dis.append({"item": iid, "block": block, "held_out": its[iid]["held_out"], "gold": bool(its[iid]["gold"]),
                        "picks": sorted(({"rater_id": rid.get(e, e), "says": _summary(block, t)} for e, t in per.items()), key=lambda x: x["rater_id"])})
    pairs = [{"a": a, "b": b, "tie": _pair(*v["tie"]), "danger": _pair(*v["danger"])} for (a, b), v in sorted(pair_tot.items())]

    # each rater against all the others
    overall: dict = {}
    for p in pairs:
        for me, other in ((p["a"], p["b"]), (p["b"], p["a"])):
            o = overall.setdefault(me, [0, 0])
            for k in ("tie", "danger"):
                o[0] += p[k]["shared"]; o[1] += p[k]["agree"]
    raters = []
    for email, rd in sorted(rid.items(), key=lambda x: x[1]):
        s = by.get(email)
        if not s and email not in left:
            continue
        s = s or {"answers": 0, "items": set(), "ms": [], "choices": {"a": 0, "b": 0, "n": 0, "z": 0}}
        n = s["answers"] or 1
        sh, ag = overall.get(rd, [0, 0])
        g = gold.get(rd)
        raters.append({"rater_id": rd, "answers": s["answers"], "chats": len(s["items"]), "left_for_others": left.get(email, 0), "patterns": pattern_n.get(email, 0),
                       "share": {k: round(v / n, 3) for k, v in s["choices"].items()},
                       "avg_seconds": round(sum(s["ms"]) / len(s["ms"]) / 1000, 1) if s["ms"] else None,
                       "agree_shared": sh, "agree_pct": round(100 * ag / sh) if sh else None, "gold": g, "flag": None})
    # a flag for a rater who sits far from the rest: only when there are at least three raters to compare and enough shared items
    for r in raters:
        others = [o for o in raters if o["rater_id"] != r["rater_id"] and o["agree_pct"] is not None and o["agree_shared"] >= LOW_N]
        if r["agree_shared"] >= LOW_N and r["agree_pct"] is not None and len(others) >= 2:
            avg = sum(o["agree_pct"] for o in others) / len(others)
            if avg - r["agree_pct"] >= FAR_GAP:
                r["flag"] = f"Agrees with the others {round(avg - r['agree_pct'])} points less than they agree with each other. Check how this rater understands the marks."
        g = r["gold"]
        if not r["flag"] and g and g["tie_n"] >= 3 and g["tie_ok"] / g["tie_n"] < 0.5:
            r["flag"] = "Gets fewer than half of the known-answer chats right. Check how this rater understands the marks."
    return {"raters": raters, "pairs": pairs, "disagreements": dis[:300], "disagreement_count": len(dis), "low_n": LOW_N, "gold_items": gold_count(),
            "react_pairs": [{"a": a, "b": b, "react": _pair(*v)} for (a, b), v in sorted(react_tot.items())], "react_disagreements": react_dis[:300], "react_disagreement_count": len(react_dis)}


def gold_count() -> int:
    with T.db() as c:
        return c.execute("SELECT COUNT(*) FROM items WHERE gold IS NOT NULL").fetchone()[0]


# ---- how the model is learning: records written by the Mac pipeline
def _num(x):
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None


def models(path: str | None = None) -> dict:
    """The learning curve. Source of truth: the model registry (models_registry, filled by the Mac through POST /api/models). The old models.json file is read only
    when the registry is empty and a path is configured, so older setups keep working. Each row says where it came from ("source")."""
    if path is None:
        try:
            import models_registry
            reg = models_registry.list_models()
        except Exception:
            reg = {"models": []}
        rows = []
        for e in reg.get("models") or []:
            rep = {}
            for k, v in (e.get("report") or {}).items():
                v = _num(v)
                if v is None:
                    continue
                rep[str(k)[:40]] = round(v * 100, 1) if (0 <= v <= 1 and str(k).endswith(SCORE_SUFFIX)) else round(v, 2)
            rows.append({"version": str(e.get("version", ""))[:60], "date": str(e.get("date", ""))[:20], "n_train_chats": int(_num(e.get("n_train_chats")) or 0),
                         "report": rep, "gate": e.get("gate"), "task": e.get("task", "marks"), "data_rights": e.get("data_rights", "unverified"),
                         "live": bool(e.get("live")), "source": "registry", "parts": e.get("parts") or {}})
        if rows:
            rows.sort(key=lambda m: (m["n_train_chats"], m["date"]))
            return {"found": True, "models": rows, "source": "registry"}
    return _models_file(path)


def _models_file(path: str | None = None) -> dict:
    """Reads models.json: a list of {version, date, n_train_chats, report: {T_exact, I_exact, E_exact, toxic_precision, toxic_recall, high_risk_recall, false_alarms_per_100, ...}, gate}.
    Returns {found, models}. A missing or broken file is "no results yet". Shares (names ending _exact, _precision, _recall ...) between 0 and 1 become percent; larger numbers are taken as percent already."""
    path = path or MODELS_PATH
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return {"found": False, "models": []}
    if isinstance(raw, dict):
        raw = raw.get("models") or []
    out = []
    for m in raw[:MAX_MODELS] if isinstance(raw, list) else []:
        if not isinstance(m, dict) or not isinstance(m.get("report"), dict):
            continue
        rep = {}
        for k, v in m["report"].items():
            v = _num(v)
            if v is None:
                continue
            rep[str(k)[:40]] = round(v * 100, 1) if (0 <= v <= 1 and str(k).endswith(SCORE_SUFFIX)) else round(v, 2)
        out.append({"version": str(m.get("version", ""))[:60], "date": str(m.get("date", ""))[:20], "n_train_chats": int(_num(m.get("n_train_chats")) or 0),
                    "report": rep, "gate": m.get("gate") if isinstance(m.get("gate"), (bool, str, dict)) else None})
    out.sort(key=lambda m: (m["n_train_chats"], m["date"]))
    return {"found": bool(out), "models": out}
