"""Counting reviews: how often the engine and the reviewer agree, for all items, per kind of item and per behaviour, pattern or hint category, the reasons given when the engine was wrong, and where the engine
is weakest. Pure functions over review rows (as `review_store.ReviewStore.rows` gives them): no database, no files, no network.

How agreement is counted, in plain words (it is also sent to the page as `how`):
  - a review that says Right counts as 1, Partly right as a half, Wrong as 0. Not sure is left out: it says nothing about the engine. Only the reviews that are not "not sure" (`decided`) are counted.
  - agreement = (right + half of the partly right) divided by decided. `strict_rate` counts only Right.
  - with fewer than MIN_TO_TRUST reviews the number carries a caution ("only 6 reviews: too few to trust").
This says how often the reviewer agreed with the engine. It does not say that the reviewer, or the engine, is right."""
from __future__ import annotations
import functools
from collections import Counter
from typing import Iterable, Mapping, Sequence

from . import review_vocab as V

MIN_TO_TRUST = 10
MIN_FOR_WEAKEST = 5
WEAKEST_SHOWN = 5
TYPE_LABEL = {"flag": "Flags", "pattern": "Patterns", "hint": "Hints"}
TYPE_ORDER = ("flag", "pattern", "hint")
HOW = ("Right counts as 1, Partly right as a half and Wrong as 0. Not sure is left out. Agreement is that sum divided by the number of reviews that are not Not sure. "
       "It shows how often you agreed with the engine. It does not show that you or the engine are right.")


def caution(n: int) -> str | None:
    """The plain warning for a small number of reviews, or None when there are enough."""
    if n >= MIN_TO_TRUST: return None
    return "no reviews yet" if n == 0 else f"only {n} review{'' if n == 1 else 's'}: too few to trust"


def counts(rows: Iterable[Mapping]) -> dict:
    c = Counter(r["verdict"] for r in rows)
    out = {v: c.get(v, 0) for v in V.VERDICTS}; out["reviews"] = sum(out.values()); out["decided"] = out["right"] + out["partly"] + out["wrong"]
    return out


ONLY_NOT_SURE = "only Not sure answers so far: nothing to compare yet"


def rates(c: Mapping) -> dict:
    d = c["decided"]
    note = ONLY_NOT_SURE if (d == 0 and c.get("reviews")) else caution(d)         # reviews that all say Not sure are not "no reviews": they just say nothing about the engine
    return {"rate": round((c["right"] + 0.5 * c["partly"]) / d, 3) if d else None, "strict_rate": round(c["right"] / d, 3) if d else None, "decided": d, "caution": note}


def pct(rate) -> str:
    return "no rate yet" if rate is None else f"{round(rate * 100)} percent"


@functools.lru_cache(maxsize=1024)
def name_of(item_type: str, key: str) -> str:
    """The plain name of a behaviour, a pattern or a hint category (the key itself when it is not in the library any more)."""
    try:
        if item_type == "flag":
            from .engine import ptb_catalogue
            return ptb_catalogue.load().get(key).name
        if item_type == "pattern":
            from . import patterns
            return patterns.BY_KEY[key]["name"]
        if item_type == "hint":
            from . import categories
            return categories.category_name(categories.ID_OF[key])
    except Exception:
        pass
    return key


def reason_counts(rows: Sequence[Mapping], limit: int | None = None) -> list[dict]:
    c: Counter = Counter(code for r in rows for code in r.get("reasons") or [] if code in V.REASON_LABEL)
    out = sorted(c.items(), key=lambda kv: (-kv[1], V.REASON_ORDER.get(kv[0], 99)))
    if limit: out = out[:limit]
    return [{"code": k, "label": V.REASON_LABEL[k], "count": n, "share": round(n / len(rows), 3) if rows else 0.0} for k, n in out]


def select(rows: Iterable[Mapping], engine: str | None = None, model: str | None = None, version: str | None = None, item_type: str | None = None) -> list[Mapping]:
    """The rows of one engine (key, and optionally model), of one engine version and of one kind of item. A filter that is None does not filter."""
    out = []
    for r in rows:
        e = r.get("engine") or {}; v = r.get("versions") or {}
        if engine and e.get("key") != engine: continue
        if model and e.get("model") != model: continue
        if version and v.get("engine") != version: continue
        if item_type and r.get("item_type") != item_type: continue
        out.append(r)
    return out


def available(rows: Iterable[Mapping]) -> dict:
    """What the page can filter by: every engine (and model) and every set of versions that has reviews, with how many."""
    eng: Counter = Counter(); mod: Counter = Counter(); ver: Counter = Counter()
    for r in rows:
        e = r.get("engine") or {}; v = r.get("versions") or {}
        eng[e.get("key") or ""] += 1; mod[(e.get("key") or "", e.get("model"))] += 1; ver[(v.get("engine") or "", v.get("cues") or "", v.get("risk") or "")] += 1
    return {"engines": [{"key": k, "count": n} for k, n in sorted(eng.items())],
            "models": [{"engine": k, "model": m, "count": n} for (k, m), n in sorted(mod.items(), key=lambda kv: (kv[0][0], kv[0][1] or "")) if m],
            "versions": [{"engine": a, "cues": b, "risk": c, "count": n} for (a, b, c), n in sorted(ver.items())]}


def _bar(c: Mapping) -> list[dict]:
    total = c["reviews"]
    return [{"verdict": v, "label": V.VERDICT_LABEL[v], "count": c[v], "share": round(c[v] / total, 3) if total else 0.0} for v in V.VERDICTS]


def describe(name: str, c: Mapping, r: Mapping) -> str:
    """One plain line for a bar: the counts in words, the agreement and the caution. Read out by a screen reader instead of the picture."""
    s = f"{name}: {c['right']} right, {c['partly']} partly right, {c['wrong']} wrong, {c['not_sure']} not sure."
    if r["rate"] is not None: s += f" You and the engine agree {pct(r['rate'])} of the time."
    if r["caution"]: s += f" ({r['caution']})"
    return s


def by_key(rows: Sequence[Mapping]) -> list[dict]:
    groups: dict[tuple[str, str], list[Mapping]] = {}
    for r in rows: groups.setdefault((r["item_type"], r["item_key"]), []).append(r)
    out = []
    for (t, k), g in groups.items():
        c = counts(g); a = rates(c); nm = name_of(t, k)
        out.append({"item_type": t, "key": k, "name": nm, **c, **a, "bar": _bar(c), "top_reasons": reason_counts([x for x in g if x["verdict"] in ("wrong", "partly")], 2), "text": describe(nm, c, a)})
    out.sort(key=lambda e: (-e["reviews"], TYPE_ORDER.index(e["item_type"]) if e["item_type"] in TYPE_ORDER else 9, e["key"]))
    return out


def weakest(keyed: Sequence[Mapping]) -> list[dict]:
    """The items where the engine agrees least with the reviewer, among those with at least MIN_FOR_WEAKEST reviews (not counting Not sure) and at least one that was not a plain Right."""
    rows = [e for e in keyed if e["decided"] >= MIN_FOR_WEAKEST and e["rate"] is not None and e["rate"] < 1.0]
    rows.sort(key=lambda e: (e["rate"], -e["decided"], e["item_type"], e["key"]))
    return [{"item_type": e["item_type"], "key": e["key"], "name": e["name"], "decided": e["decided"], "rate": e["rate"], "caution": e["caution"], "top_reasons": e["top_reasons"],
             "text": f"{e['name']}: you agreed {pct(e['rate'])} of the time ({e['decided']} reviews)."} for e in rows[:WEAKEST_SHOWN]]


def compute(rows: Sequence[Mapping], engine: str | None = None, model: str | None = None, version: str | None = None, item_type: str | None = None) -> dict:
    """Everything the stats page shows, for the rows that pass the filters. `available` always describes ALL rows, so every choice stays on offer."""
    sel = select(rows, engine, model, version, item_type); c = counts(sel); keyed = by_key(sel)
    totals = {**c, "runs": len({r.get("run_hash") for r in sel}), "keys": len(keyed)}
    types = []
    for t in TYPE_ORDER:
        g = [r for r in sel if r["item_type"] == t]; tc = counts(g); ta = rates(tc)
        types.append({"item_type": t, "label": TYPE_LABEL[t], **tc, **ta, "bar": _bar(tc), "text": describe(TYPE_LABEL[t], tc, ta)})
    wrong = [r for r in sel if r["verdict"] == "wrong"]; partly = [r for r in sel if r["verdict"] == "partly"]
    return {"filter": {"engine": engine, "model": model, "version": version, "item_type": item_type}, "available": available(rows), "totals": totals, "agreement": rates(c),
            "by_type": types, "by_key": keyed, "wrong_reasons": reason_counts(wrong), "partly_reasons": reason_counts(partly), "weakest": weakest(keyed),
            "thresholds": {"trust": MIN_TO_TRUST, "weakest": MIN_FOR_WEAKEST}, "how": HOW}
