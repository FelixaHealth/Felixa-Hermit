"""Agreement statistics for the study. Pure Python, no chat text.

Part 1: plain statistics (Cohen, weighted, Fleiss, Krippendorff nominal / interval / MASI set-valued, PABAK, within-k).
Part 2: the study analysis. One rating row per chat and rater (see ratings.py). Every statistic is built from ADDITIVE per-chat counts for one rater pair,
so the bootstrap (resample chats, stratum by stratum when strata exist; weight each chat by 1 / inclusion probability when weights exist) is a sum of small dicts.
Rater classes: HH (human-human pairs), AH (AI-human pairs, all AI raters, and AH:<id> for one AI rater), AA (AI-AI pairs).
A class value is the mean of its pair values. The non-inferiority test compares AH with HH (difference AH - HH, bootstrap CI, one-sided p against -delta).
Undefined values (for example a kappa when nobody marks anything) are None and are left out of means."""
import itertools, math, random
from collections import Counter
from functools import lru_cache
from .library import Library
from . import ratings as R

PRES_MARKS = ("T", "I", "E", "B", "I_more", "E_more", "tox", "hr", "de")
POS_MARKS = ("T", "I", "E", "B")
MSG_MARKS = ("tox", "hr", "de")


# ---------------------------------------------------------------- part 1: plain statistics
def _div(a, b):
    return None if not b else a / b


def cohen_kappa(a: list, b: list):
    """Nominal Cohen kappa of two equally long label lists. None when chance agreement is 1 (no variation) or the lists are empty."""
    if len(a) != len(b):
        raise ValueError("lists differ in length")
    n = len(a)
    if not n:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[c] * cb[c] for c in set(ca) | set(cb)) / (n * n)
    return None if pe >= 1 - 1e-12 else (po - pe) / (1 - pe)


def weighted_kappa(a: list, b: list, categories: list | None = None, weights: str = "quadratic"):
    """Cohen weighted kappa for ordered categories. weights: 'quadratic' (default) or 'linear'. categories: the ordered list (default: sorted values seen)."""
    if len(a) != len(b):
        raise ValueError("lists differ in length")
    cats = list(categories) if categories is not None else sorted(set(a) | set(b))
    idx = {c: i for i, c in enumerate(cats)}
    k = len(cats)
    table = [[0] * k for _ in range(k)]
    for x, y in zip(a, b):
        table[idx[x]][idx[y]] += 1
    return weighted_kappa_table(table, weights)


def weighted_kappa_table(table: list, weights: str = "quadratic"):
    """From a k x k count table (rows = rater A, columns = rater B)."""
    k = len(table)
    n = sum(sum(r) for r in table)
    if not n or k < 2:
        return None
    pw = (lambda d: (d / (k - 1)) ** 2) if weights == "quadratic" else (lambda d: d / (k - 1))
    rows = [sum(r) / n for r in table]
    cols = [sum(table[i][j] for i in range(k)) / n for j in range(k)]
    do = sum(table[i][j] / n * pw(abs(i - j)) for i in range(k) for j in range(k))
    de = sum(rows[i] * cols[j] * pw(abs(i - j)) for i in range(k) for j in range(k))
    return None if de <= 1e-15 else 1 - do / de


def fleiss_kappa(table: list):
    """table[i][j] = number of raters who gave subject i category j. Every subject needs the same number of raters (at least 2)."""
    n_sub = len(table)
    if not n_sub:
        return None
    m = sum(table[0])
    if m < 2 or any(sum(r) != m for r in table):
        raise ValueError("Fleiss kappa needs the same number (at least 2) of raters for every subject")
    k = len(table[0])
    pj = [sum(r[j] for r in table) / (n_sub * m) for j in range(k)]
    pi = [(sum(x * x for x in r) - m) / (m * (m - 1)) for r in table]
    pbar, pe = sum(pi) / n_sub, sum(p * p for p in pj)
    return None if pe >= 1 - 1e-12 else (pbar - pe) / (1 - pe)


def fleiss_from_units(units: list):
    """units: list of lists of labels (one list per chat). Chats with a different number of ratings than the most common number are left out.
    Returns (kappa, n_used, n_dropped)."""
    units = [u for u in units if len(u) >= 2]
    if not units:
        return None, 0, 0
    m = Counter(len(u) for u in units).most_common(1)[0][0]
    keep = [u for u in units if len(u) == m]
    cats = sorted({x for u in keep for x in u}, key=str)
    table = [[Counter(u)[c] for c in cats] for u in keep]
    return fleiss_kappa(table), len(keep), len(units) - len(keep)


def jaccard(a, b) -> float:
    a, b = frozenset(a), frozenset(b)
    return 1.0 if not a and not b else len(a & b) / len(a | b)


@lru_cache(maxsize=None)
def masi_distance(a: frozenset, b: frozenset) -> float:
    """MASI distance of two label sets: 1 - Jaccard x M, with M = 1 (equal), 2/3 (one inside the other), 1/3 (overlap), 0 (disjoint). Two empty sets are equal (distance 0);
    an empty set and a non-empty set are disjoint (distance 1)."""
    if a == b:
        return 0.0
    if not a or not b:
        return 1.0
    inter = a & b
    if not inter:
        return 1.0
    m = 2 / 3 if (a <= b or b <= a) else 1 / 3
    return 1 - len(inter) / len(a | b) * m


def _nominal(a, b):
    return 0.0 if a == b else 1.0


def _dist(metric):
    if callable(metric):
        return metric
    return {"nominal": _nominal, "masi": masi_distance, "interval": lambda x, y: (x - y) ** 2}[metric]


def alpha_finish(do_sum: float, counts: dict, metric="nominal"):
    """Krippendorff alpha from the summed within-unit disagreement and the pooled value counts.
    do_sum = sum over units of (1 / (m_u - 1)) * sum over ordered pairs i != j of d(v_i, v_j), counts = {value: n} over the units with m_u >= 2."""
    n = sum(counts.values())
    if n < 2:
        return None
    if metric == "interval":                         # closed form: sum over ordered pairs of (x - y)^2
        s1 = sum(c * v for v, c in counts.items())
        s2 = sum(c * v * v for v, c in counts.items())
        de_num = 2 * n * s2 - 2 * s1 * s1
    else:
        d = _dist(metric)
        vals = list(counts.items())
        de_num = 2 * sum(vals[i][1] * vals[j][1] * d(vals[i][0], vals[j][0]) for i in range(len(vals)) for j in range(i + 1, len(vals)))
    de = de_num / (n * (n - 1))
    return None if de <= 1e-15 else 1 - (do_sum / n) / de


def krippendorff_alpha(units: list, metric="nominal"):
    """units: list of lists of values (the values the raters gave one unit; missing values simply left out). metric: 'nominal', 'interval', 'masi' (values are frozensets) or a function d(a, b).
    Units with fewer than two values are ignored. Returns None when undefined (all values equal, or fewer than two paired values)."""
    units = [u for u in units if len(u) >= 2]
    if not units:
        return None
    d = _dist(metric)
    do = sum(sum(d(x, y) for i, x in enumerate(u) for j, y in enumerate(u) if i != j) / (len(u) - 1) for u in units)
    return alpha_finish(do, Counter(v for u in units for v in u), metric)


def pabak(a: list, b: list, k: int = 2):
    """Prevalence-adjusted bias-adjusted kappa: (k * po - 1) / (k - 1). For two categories 2 * po - 1."""
    return pabak_from_po(sum(x == y for x, y in zip(a, b)) / len(a), k) if a else None


def pabak_from_po(po: float, k: int = 2) -> float:
    return (k * po - 1) / (k - 1)


def within_k(pos_a: list, pos_b: list, k: int = 1) -> dict:
    """Position agreement of two raters over chats. A position is a message number or None (not marked).
    n_either: chats where at least one rater marked. rate_strict: share of those where both marked and are within k messages (a miss counts against agreement).
    n_both / rate_both: the same among chats where both marked."""
    either = both = hit = 0
    for x, y in zip(pos_a, pos_b):
        if x is None and y is None:
            continue
        either += 1
        if x is not None and y is not None:
            both += 1
            hit += abs(x - y) <= k
    return {"k": k, "n_either": either, "n_both": both, "hits": hit, "rate_strict": _div(hit, either), "rate_both": _div(hit, both)}


def cell_stats(n11: float, n10: float, n01: float, n00: float) -> dict:
    """Two raters, a yes/no call per unit: Cohen kappa, PABAK, observed agreement, prevalence (mean of the two raters' yes rates), n_pos (units where either said yes)."""
    n = n11 + n10 + n01 + n00
    if n <= 0:
        return {"kappa": None, "pabak": None, "po": None, "prevalence": None, "n": 0, "n_pos": 0}
    po = (n11 + n00) / n
    pa, pb = (n11 + n10) / n, (n11 + n01) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return {"kappa": None if pe >= 1 - 1e-12 else (po - pe) / (1 - pe), "pabak": 2 * po - 1, "po": po, "prevalence": (pa + pb) / 2, "n": n, "n_pos": n11 + n10 + n01}


def stage_wkappa(cells: dict, k: int = 5):
    """Quadratic weighted kappa of the running stage per message. cells[(i, j)] = messages with stage i from rater A and j from rater B."""
    table = [[cells.get((i, j), 0) for j in range(k)] for i in range(k)]
    return weighted_kappa_table(table, "quadratic")


def percentile(xs: list, q: float):
    if not xs:
        return None
    xs = sorted(xs)
    pos = q * (len(xs) - 1)
    lo, hi = int(math.floor(pos)), int(math.ceil(pos))
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def holm(pvals: dict) -> dict:
    """Holm step-down adjusted p-values. pvals: {name: p or None}. None stays None."""
    items = sorted(((p, k) for k, p in pvals.items() if p is not None))
    m, out, run = len(items), {}, 0.0
    for i, (p, k) in enumerate(items):
        run = max(run, min(1.0, (m - i) * p))
        out[k] = run
    return {k: out.get(k) for k in pvals}


# ---------------------------------------------------------------- part 2: per-chat additive stats for one rater pair
def pair_stat(a: dict, b: dict, library: Library, levels: tuple) -> dict:
    """Additive counts for one chat and the rater pair (a, b). Keys are tuples; values numbers. Sparse: a calm chat adds almost nothing."""
    out: dict = {}
    n = a.get("n_messages") or b.get("n_messages") or 0
    ma, mb = a.get("marks"), b.get("marks")
    if ma is not None and mb is not None:
        out["Nm"] = 1
        for m in PRES_MARKS:
            pa = ma[m] is not None if m in POS_MARKS else bool(ma[m])
            pb = mb[m] is not None if m in POS_MARKS else bool(mb[m])
            if pa or pb:
                out[("pm", m, "11" if pa and pb else "10" if pa else "01")] = 1
        for m in POS_MARKS:
            x, y = ma[m], mb[m]
            if x is None and y is None:
                continue
            out[("pos", m, "either")] = 1
            if x is not None and y is not None:
                d = abs(x - y)
                out[("pos", m, "both")] = 1
                for kk in (0, 1, 2):
                    if d <= kk:
                        out[("pos", m, f"w{kk}")] = 1
                out[("pos", m, "do")] = 2.0 * d * d
                out[("pos", m, "n")] = 2
                out[("pos", m, "s1")] = x + y
                out[("pos", m, "s2")] = x * x + y * y
        if n:
            sa, sb = R.stage_sequence(ma, n), R.stage_sequence(mb, n)
            for i, j in zip(sa, sb):
                out[("st", i, j)] = out.get(("st", i, j), 0) + 1
            out[("msg", "N")] = n
            for m in MSG_MARKS:
                A, B = set(ma[m]), set(mb[m])
                for key, c in (("11", len(A & B)), ("10", len(A - B)), ("01", len(B - A))):
                    if c:
                        out[("msg", m, key)] = c
    pa_, pb_ = a.get("patterns"), b.get("patterns")
    if pa_ is not None and pb_ is not None:
        out["Np"] = 1
        for lv in levels:
            A, B = library.collapse(pa_, lv), library.collapse(pb_, lv)
            for k in A & B:
                out[("pat", lv, k, "11")] = 1
            for k in A - B:
                out[("pat", lv, k, "10")] = 1
            for k in B - A:
                out[("pat", lv, k, "01")] = 1
            out[("pat", lv, "exact")] = int(A == B)
            out[("pat", lv, "jac")] = jaccard(A, B)
            out[("pat", lv, "mdo")] = 2.0 * masi_distance(A, B)
            out[("pat", lv, "mu")] = 1
            for v in (A, B):
                out[("pat", lv, "mv", v)] = out.get(("pat", lv, "mv", v), 0) + 1
    return out


def finish(s: dict, library: Library, levels: tuple) -> dict:
    """Summed pair stats -> {metric name: value or None}. Names: mark.<m>.kappa|pabak|prev, pos.<m>.exact|within1|within2|alpha, pos.TIE.exact|within1, stage.wkappa,
    msg.<m>.kappa, <level>.alpha_masi|micro_kappa|micro_pabak|macro_kappa|set_exact|mean_jaccard, <level>.<label>.kappa|pabak|prev|n_pos, n.marks, n.patterns."""
    g = s.get
    out: dict = {"n.marks": g("Nm", 0), "n.patterns": g("Np", 0)}
    nm = g("Nm", 0)
    for m in PRES_MARKS:
        c = cell_stats(g(("pm", m, "11"), 0), g(("pm", m, "10"), 0), g(("pm", m, "01"), 0), nm - g(("pm", m, "11"), 0) - g(("pm", m, "10"), 0) - g(("pm", m, "01"), 0))
        out[f"mark.{m}.kappa"], out[f"mark.{m}.pabak"], out[f"mark.{m}.prev"] = c["kappa"], c["pabak"], c["prevalence"]
    for m in POS_MARKS:
        either = g(("pos", m, "either"), 0)
        out[f"pos.{m}.exact"], out[f"pos.{m}.within1"], out[f"pos.{m}.within2"] = (_div(g(("pos", m, f"w{k}"), 0), either) for k in (0, 1, 2))
        n = g(("pos", m, "n"), 0)
        out[f"pos.{m}.alpha"] = None
        if n >= 2:
            s1, s2 = g(("pos", m, "s1"), 0), g(("pos", m, "s2"), 0)
            de_num = 2 * n * s2 - 2 * s1 * s1
            out[f"pos.{m}.alpha"] = None if de_num <= 1e-12 else 1 - (g(("pos", m, "do"), 0) / n) / (de_num / (n * (n - 1)))
    for kk, name in ((0, "exact"), (1, "within1")):
        out[f"pos.TIE.{name}"] = _div(sum(g(("pos", m, f"w{kk}"), 0) for m in "TIE"), sum(g(("pos", m, "either"), 0) for m in "TIE"))
    out["stage.wkappa"] = stage_wkappa({(i, j): g(("st", i, j), 0) for i in range(5) for j in range(5)}) if any(k[0] == "st" for k in s if isinstance(k, tuple)) else None
    nmsg = g(("msg", "N"), 0)
    for m in MSG_MARKS:
        n11, n10, n01 = g(("msg", m, "11"), 0), g(("msg", m, "10"), 0), g(("msg", m, "01"), 0)
        out[f"msg.{m}.kappa"] = cell_stats(n11, n10, n01, nmsg - n11 - n10 - n01)["kappa"] if nmsg else None
    npat = g("Np", 0)
    for lv in levels:
        labels = library.labels(lv)
        tot = [0.0, 0.0, 0.0]
        kappas = []
        for k in labels:
            n11, n10, n01 = g(("pat", lv, k, "11"), 0), g(("pat", lv, k, "10"), 0), g(("pat", lv, k, "01"), 0)
            c = cell_stats(n11, n10, n01, npat - n11 - n10 - n01)
            out[f"{lv}.{k}.kappa"], out[f"{lv}.{k}.pabak"], out[f"{lv}.{k}.prev"], out[f"{lv}.{k}.n_pos"] = c["kappa"], c["pabak"], c["prevalence"], c["n_pos"]
            out[f"{lv}.{k}.n_both"] = n11
            tot[0] += n11; tot[1] += n10; tot[2] += n01
            if c["kappa"] is not None and c["n_pos"] > 0:
                kappas.append(c["kappa"])
        cells = cell_stats(tot[0], tot[1], tot[2], npat * len(labels) - sum(tot)) if npat else None
        out[f"{lv}.micro_kappa"] = cells["kappa"] if cells else None
        out[f"{lv}.micro_pabak"] = cells["pabak"] if cells else None
        out[f"{lv}.macro_kappa"] = sum(kappas) / len(kappas) if kappas else None
        out[f"{lv}.set_exact"] = _div(g(("pat", lv, "exact"), 0), npat)
        out[f"{lv}.mean_jaccard"] = _div(g(("pat", lv, "jac"), 0), npat)
        counts = {k[3]: v for k, v in s.items() if isinstance(k, tuple) and k[:3] == ("pat", lv, "mv")}
        out[f"{lv}.alpha_masi"] = alpha_finish(g(("pat", lv, "mdo"), 0), counts, "masi") if npat else None
    return out


# ---------------------------------------------------------------- the analysis
class Analysis:
    """rows: validated ratings rows. library: the Library (levels: pattern, group, and family when mapped). weights: {chat_id: weight} (1 / inclusion probability); strata: {chat_id: stratum}.
    Chats a pair did not both rate are left out of that pair's numbers."""

    def __init__(self, rows: list, library: Library, weights: dict | None = None, strata: dict | None = None):
        self.library = library
        self.levels = tuple(library.levels())
        self.kind = R.rater_kinds(rows)
        self.by_chat = R.by_chat(rows)
        self.weights, self.strata = dict(weights or {}), dict(strata or {})
        self.humans = sorted(r for r, k in self.kind.items() if k == "human")
        self.ais = sorted(r for r, k in self.kind.items() if k == "ai")
        self.pairs = {"HH": list(itertools.combinations(self.humans, 2)), "AA": list(itertools.combinations(self.ais, 2)),
                      "AH": [(a, h) for a in self.ais for h in self.humans]}
        for ai in self.ais:
            self.pairs[f"AH:{ai}"] = [(ai, h) for h in self.humans]
        self._pair_stats: dict = {}
        self.chats = sorted(self.by_chat)

    # -- pair level
    def stats_of(self, ra: str, rb: str) -> dict:
        """{chat_id: stat dict} for the chats both raters rated."""
        key = (ra, rb)
        if key not in self._pair_stats:
            d = {}
            for c, rs in self.by_chat.items():
                if ra in rs and rb in rs:
                    d[c] = pair_stat(rs[ra], rs[rb], self.library, self.levels)
            self._pair_stats[key] = d
        return self._pair_stats[key]

    def _sum(self, stats: dict, mult: dict | None = None) -> dict:
        tot: dict = {}
        get, wt = tot.get, self.weights
        for c, st in stats.items():
            m = 1 if mult is None else mult.get(c, 0)
            if not m:
                continue
            w = wt.get(c, 1.0) * m if wt else m
            if w == 1:
                for k, v in st.items():
                    tot[k] = get(k, 0) + v
            else:
                for k, v in st.items():
                    tot[k] = get(k, 0) + v * w
        return tot

    def pair_value(self, ra: str, rb: str, mult: dict | None = None) -> dict:
        return finish(self._sum(self.stats_of(ra, rb), mult), self.library, self.levels)

    def n_chats(self, ra: str, rb: str) -> int:
        return len(self.stats_of(ra, rb))

    # -- class level
    def class_values(self, mult: dict | None = None) -> dict:
        """{class: {metric: mean over the class's pairs that have a value}}"""
        cache: dict = {}
        out: dict = {}
        for cls, prs in self.pairs.items():
            if not prs:
                continue
            vals = []
            for p in prs:
                if p not in cache:
                    cache[p] = self.pair_value(p[0], p[1], mult)
                vals.append(cache[p])
            out[cls] = {k: _mean([v[k] for v in vals if v.get(k) is not None]) if not k.startswith("n.") else sum(v[k] for v in vals) / len(vals) for k in vals[0]}
        return out

    def _draw(self, rng: random.Random) -> dict:
        """One bootstrap draw of chats: {chat_id: multiplicity}. Within strata when strata are known."""
        groups: dict = {}
        for c in self.chats:
            groups.setdefault(self.strata.get(c, "_"), []).append(c)
        mult: Counter = Counter()
        for cs in groups.values():
            for _ in cs:
                mult[cs[rng.randrange(len(cs))]] += 1
        return dict(mult)

    def _boot_loop(self, n_boot: int, seed: int, ni_metrics: dict | None, classes: list) -> tuple:
        """One pass over the bootstrap draws: class values (for the CIs) and AI-minus-human differences (for the non-inferiority test)."""
        point = self.class_values()
        rng = random.Random(seed)
        draws: dict = {c: {} for c in point}
        diffs: dict = {(c, m): [] for c in classes for m in (ni_metrics or {})}
        for _ in range(n_boot):
            vals = self.class_values(self._draw(rng))
            for cls, ms in vals.items():
                for k, v in ms.items():
                    if v is not None and not k.startswith("n."):
                        draws[cls].setdefault(k, []).append(v)
            hh = vals.get("HH", {})
            for c in classes:
                for m in (ni_metrics or {}):
                    x, h = vals.get(c, {}).get(m), hh.get(m)
                    if x is not None and h is not None:
                        diffs[(c, m)].append(x - h)
        return point, draws, diffs

    def _classes(self, ai_classes):
        return ai_classes or ([f"AH:{a}" for a in self.ais] + (["AH"] if len(self.ais) > 1 else []))

    def analyze(self, n_boot: int = 1000, seed: int = 7, ni_metrics: dict | None = None, ai_classes: list | None = None) -> dict:
        """The bootstrap and the non-inferiority test in one pass (same draws). Returns {"point", "ci", "ni", "n_boot"}; see bootstrap() and noninferiority()."""
        classes = self._classes(ai_classes)
        point, draws, diffs = self._boot_loop(n_boot, seed, ni_metrics, classes)
        ci = {cls: {k: ([percentile(v, 0.025), percentile(v, 0.975)] if len(v) >= 0.9 * n_boot else None) for k, v in ms.items()} for cls, ms in draws.items()}
        return {"point": point, "ci": ci, "ni": self._ni_table(point, diffs, ni_metrics or {}, classes, n_boot), "n_boot": n_boot}

    def bootstrap(self, n_boot: int = 1000, seed: int = 7) -> dict:
        """Returns {"point": class values, "ci": {class: {metric: [lo, hi] or None}}, "n_boot": n}. 95% percentile intervals over chats."""
        r = self.analyze(n_boot, seed)
        return {k: r[k] for k in ("point", "ci", "n_boot")}

    # -- non-inferiority
    def noninferiority(self, metrics: dict, n_boot: int = 1000, seed: int = 7, ai_classes: list | None = None, exclude_raters: tuple = ()) -> dict:
        """metrics: {metric name: delta}. For each AI class (AH:<id> and AH) the difference value(AH) - value(HH) with a 95% bootstrap CI over chats.
        Non-inferior when the lower limit is above -delta. p: one-sided bootstrap p-value for H0 'difference <= -delta' (pivot method, with +1 smoothing).
        Returns {class: {metric: {diff, lo, hi, delta, p, ni, ah, hh, n_boot_ok}}}. exclude_raters leaves raters out (leave-one-out sensitivity)."""
        if exclude_raters:
            sub = Analysis([r for c in self.by_chat.values() for rid, r in c.items() if rid not in exclude_raters], self.library, self.weights, self.strata)
            return sub.noninferiority(metrics, n_boot, seed, ai_classes)
        return self.analyze(n_boot, seed, metrics, ai_classes)["ni"]

    @staticmethod
    def _ni_table(point: dict, diffs: dict, metrics: dict, classes: list, n_boot: int) -> dict:
        out: dict = {}
        for c in classes:
            for m, delta in metrics.items():
                a, h = point.get(c, {}).get(m), point.get("HH", {}).get(m)
                ds = diffs[(c, m)]
                rec = {"delta": delta, "ah": a, "hh": h, "diff": None if a is None or h is None else a - h, "lo": None, "hi": None, "p": None, "ni": None, "n_boot_ok": len(ds)}
                if rec["diff"] is not None and n_boot and len(ds) >= 0.9 * n_boot:
                    rec["lo"], rec["hi"] = percentile(ds, 0.025), percentile(ds, 0.975)
                    d = rec["diff"]
                    rec["p"] = (1 + sum(1 for x in ds if (x - d) >= d + delta)) / (len(ds) + 1)
                    rec["ni"] = rec["lo"] > -delta
                out.setdefault(c, {})[m] = rec
        return out

    # -- matrices
    def pairwise_matrix(self, metric: str) -> dict:
        """{rater_a: {rater_b: value}} for every pair of raters (symmetric)."""
        raters = self.humans + self.ais
        out: dict = {a: {} for a in raters}
        for a, b in itertools.combinations(raters, 2):
            out[a][b] = out[b][a] = self.pair_value(a, b).get(metric)
        return out

    def pattern_confusion(self, cls: str = "HH", level: str = "pattern") -> dict:
        """How often one rater names label a where the other names label b (a != b, each unmatched label of one rater paired with each unmatched label of the other).
        'none' stands for an empty set. Returns {(a, b): count} summed over the pairs of the class; a is from the first rater of the pair. Counts only, no text."""
        out: Counter = Counter()
        for ra, rb in self.pairs.get(cls, []):
            for c, rs in self.by_chat.items():
                if ra in rs and rb in rs and rs[ra].get("patterns") is not None and rs[rb].get("patterns") is not None:
                    A, B = self.library.collapse(rs[ra]["patterns"], level), self.library.collapse(rs[rb]["patterns"], level)
                    xa, xb = sorted(A - B) or ["none"], sorted(B - A) or ["none"]
                    if A == B or (not A - B and not B - A):
                        continue
                    for a in xa:
                        for b in xb:
                            out[(a, b)] += 1
        return dict(out)

    # -- all-rater statistics (descriptive and ceiling)
    def multi_rater(self, raters: list, chats: list | None = None) -> dict:
        """Fleiss kappa (presence of T, I, E, B), Krippendorff alpha (interval, positions of T, I, E, B) and MASI alpha (patterns, groups) over all the listed raters."""
        cs = chats if chats is not None else self.chats
        out: dict = {}
        for m in POS_MARKS:
            units = [[1 if self.by_chat[c][r]["marks"][m] is not None else 0 for r in raters if r in self.by_chat[c] and self.by_chat[c][r].get("marks") is not None] for c in cs]
            out[f"fleiss.{m}"] = fleiss_from_units(units)[0]
            pos = [[self.by_chat[c][r]["marks"][m] for r in raters if r in self.by_chat[c] and (self.by_chat[c][r].get("marks") or {}).get(m) is not None] for c in cs]
            out[f"alpha_interval.{m}"] = krippendorff_alpha(pos, "interval")
        for lv in self.levels:
            units = [[self.library.collapse(self.by_chat[c][r]["patterns"], lv) for r in raters if r in self.by_chat[c] and self.by_chat[c][r].get("patterns") is not None] for c in cs]
            out[f"alpha_masi.{lv}"] = krippendorff_alpha(units, "masi")
        return out


def _mean(xs: list):
    return sum(xs) / len(xs) if xs else None
