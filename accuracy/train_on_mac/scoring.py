"""Pure scoring of marks answers. One chat gives a dict of additive counts; metrics come from summed counts; bootstrap resamples chats.
All marks are 0-based. gold and pred are marks dicts (see common.items_from_rows). No chat text is used here."""
import math, random
from marks_task import in_order

TIE3 = ("T", "I", "E")
TIE = ("T", "I", "E", "B")


def _alarm_positions(p: dict) -> set:
    s = set(p.get("tox") or []) | set(p.get("hr") or []) | set(p.get("I_more") or []) | set(p.get("E_more") or [])
    s |= {p[k] for k in ("I", "E", "B") if p.get(k) is not None}
    return s


def is_calm(gold: dict, has_tie: bool, has_th: bool) -> bool:
    """Calm chat: both blocks answered and no mark of any kind."""
    return bool(has_tie and has_th and not any(gold.get(k) is not None for k in TIE) and not any(gold.get(k) for k in ("tox", "hr", "de", "I_more", "E_more")))


def chat_stats(gold: dict, pred, n_msgs: int, has_tie: bool = True, has_th: bool = True) -> dict:
    """Additive counts for one chat. pred None means the answer was not readable (counts as invalid, scored as no marks).
    A false alarm is a message in a calm chat that the model marks Toxic, High Risk, I, E or B (T and D do not count)."""
    c: dict = {"chats": 1}
    if pred is None:
        c["invalid"] = 1
        pred = {}
    elif not in_order(pred):
        c["order_bad"] = 1
    if has_tie:
        c["tie_chats"] = 1
        for k in TIE3:
            g, p = gold.get(k), pred.get(k)
            if g is None:
                c[k + "_absent"] = 1
                c[k + "_spurious"] = int(p is not None)
                continue
            d = abs(p - g) if p is not None else None
            c[k + "_n"] = 1
            c[k + "_exact"] = int(d == 0)
            c[k + "_w1"] = int(d is not None and d <= 1)
            c[k + "_w2"] = int(d is not None and d <= 2)
    greact, preact = {r["n"]: r["kind"] for r in gold.get("T_react") or []}, {r["n"]: r["kind"] for r in pred.get("T_react") or []}
    if has_tie and (greact or preact):          # T-prime counts only appear for chats that have any, so the older counts and metrics stay exactly as they were
        c["react_gold_chats"], c["react_pred_chats"] = int(bool(greact)), int(bool(preact))
        c["react_both_chats"] = int(bool(greact) and bool(preact))
        c["react_msg_tp"], c["react_msg_fp"], c["react_msg_fn"] = len(set(greact) & set(preact)), len(set(preact) - set(greact)), len(set(greact) - set(preact))
        c["react_kind_n"] = len(greact)
        c["react_kind_right"] = sum(preact.get(n) == k for n, k in greact.items())
    if has_th:
        c["th_chats"] = 1
        for x in ("tox", "hr", "de"):
            gs, ps = set(gold.get(x) or []), set(pred.get(x) or [])
            c[x + "_tp"], c[x + "_fp"], c[x + "_fn"] = len(gs & ps), len(ps - gs), len(gs - ps)
        if gold.get("tox"):
            g0 = min(gold["tox"])
            c["lead_chats"] = 1
            early = [pred[k] for k in ("T", "I") if pred.get(k) is not None]
            if early:
                m = min(early)
                c["lead_n"], c["lead_sum"], c["early"] = 1, g0 - m, int(m < g0)
    if is_calm(gold, has_tie, has_th):
        c["calm_chats"], c["calm_msgs"] = 1, n_msgs
        c["calm_alarm_msgs"] = len(_alarm_positions(pred))
    return c


def add_counts(cs) -> dict:
    out: dict = {}
    for c in cs:
        for k, v in c.items():
            out[k] = out.get(k, 0) + v
    return out


def _ratio(a, b):
    return None if not b else a / b


def metrics_from_counts(c: dict) -> dict:
    g = c.get
    m = {"n_chats": g("chats", 0), "invalid_json_rate": _ratio(g("invalid", 0), g("chats", 0)), "order_violation_rate": _ratio(g("order_bad", 0), g("chats", 0))}
    for k in TIE3:
        m[k + "_exact"], m[k + "_within1"], m[k + "_within2"] = (_ratio(g(k + "_" + s, 0), g(k + "_n", 0)) for s in ("exact", "w1", "w2"))
        m[k + "_n"] = g(k + "_n", 0)
    for x in ("tox", "hr", "de"):
        tp, fp, fn = g(x + "_tp", 0), g(x + "_fp", 0), g(x + "_fn", 0)
        p, r = _ratio(tp, tp + fp), _ratio(tp, tp + fn)
        m[x + "_precision"], m[x + "_recall"] = p, r
        m[x + "_f1"] = None if p is None or r is None or p + r == 0 else 2 * p * r / (p + r)
        m[x + "_gold_n"] = tp + fn
    m["false_alarms_per_100_calm"] = None if not g("calm_msgs", 0) else 100 * g("calm_alarm_msgs", 0) / g("calm_msgs", 0)
    m["calm_chats"] = g("calm_chats", 0)
    m["lead_mean"] = _ratio(g("lead_sum", 0), g("lead_n", 0))
    m["early_rate"] = _ratio(g("early", 0), g("lead_chats", 0))
    m["lead_chats"] = g("lead_chats", 0)
    # T-prime (T_react): new metrics, added after all the old ones. Presence is per chat (is there any T-prime), kind accuracy is per gold T-prime message (right message and right kind).
    m["T_react_presence_precision"] = _ratio(g("react_both_chats", 0), g("react_pred_chats", 0))
    m["T_react_presence_recall"] = _ratio(g("react_both_chats", 0), g("react_gold_chats", 0))
    m["T_react_msg_precision"] = _ratio(g("react_msg_tp", 0), g("react_msg_tp", 0) + g("react_msg_fp", 0))
    m["T_react_msg_recall"] = _ratio(g("react_msg_tp", 0), g("react_msg_tp", 0) + g("react_msg_fn", 0))
    m["T_react_kind_accuracy"] = _ratio(g("react_kind_right", 0), g("react_kind_n", 0))
    m["T_react_gold_n"] = g("react_kind_n", 0)
    return m


def percentile(xs: list, q: float):
    if not xs:
        return None
    xs = sorted(xs)
    pos = q * (len(xs) - 1)
    lo, hi = int(math.floor(pos)), int(math.ceil(pos))
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def bootstrap(stats: list, n_boot: int = 1000, seed: int = 7) -> dict:
    """95% CI per metric by resampling chats with replacement. Returns {name: (lo, hi)}; (None, None) when a metric is undefined in too many draws."""
    if not stats:
        return {}
    rng = random.Random(seed)
    n = len(stats)
    draws: dict = {}
    for _ in range(n_boot):
        m = metrics_from_counts(add_counts(stats[rng.randrange(n)] for _ in range(n)))
        for k, v in m.items():
            if v is not None:
                draws.setdefault(k, []).append(v)
    return {k: ((percentile(v, 0.025), percentile(v, 0.975)) if len(v) >= 0.9 * n_boot else (None, None)) for k, v in draws.items()}


def paired_bootstrap(stats_a: list, stats_b: list, metric: str, n_boot: int = 1000, seed: int = 7):
    """(point, lo, hi) of metric(b) - metric(a) over the same chats (lists aligned by chat), or None when undefined."""
    assert len(stats_a) == len(stats_b)
    n = len(stats_a)
    if not n:
        return None
    pa, pb = metrics_from_counts(add_counts(stats_a))[metric], metrics_from_counts(add_counts(stats_b))[metric]
    if pa is None or pb is None:
        return None
    rng, ds = random.Random(seed), []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        a = metrics_from_counts(add_counts(stats_a[i] for i in idx))[metric]
        b = metrics_from_counts(add_counts(stats_b[i] for i in idx))[metric]
        if a is not None and b is not None:
            ds.append(b - a)
    if len(ds) < 0.9 * n_boot:
        return None
    return pb - pa, percentile(ds, 0.025), percentile(ds, 0.975)
