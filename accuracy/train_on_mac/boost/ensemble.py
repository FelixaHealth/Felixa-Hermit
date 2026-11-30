#!/usr/bin/env python3
"""Test-time self-consistency and ensemble voting for the marks task. Pure python; the models are injected as plain functions.

A "vote" is one answer from one member: {"name", "marks": parsed marks (0-based) or None when unreadable, "weight", "keys": the marks this member may vote on, or None for all}.
Members can be the base model, the tuned model (each asked n times with sampling), and the word rules (keys = {"tox", "hr"}).

vote()           per-mark majority and weighted-median position, confidence = agreement share (overall = weakest mark blended with the mean), an abstain flag, and High Risk as a UNION:
                 any member that flags a message keeps it flagged, so an ensemble never lowers a High Risk finding.
calibration      temperature scaling and isotonic regression (PAV) fitted on GOLD validation chats, so a confidence of 0.8 means about 80% right.
route()          turns a confidence into "answer" or "send_to_person".
Costs: n samples and m members multiply latency. Run them in parallel (fast_infer.run_batch) and keep n small."""
import math
from collections import defaultdict

try:
    from ._common import parse_answer, in_order, clean_marks, valid_marks, POS_KEYS
except ImportError:
    from _common import parse_answer, in_order, clean_marks, valid_marks, POS_KEYS

ALL_KEYS = frozenset(POS_KEYS) | {"tox", "hr", "de"}


def make_vote(name: str, marks: dict | None, weight: float = 1.0, keys=None) -> dict:
    return {"name": name, "marks": marks if (marks is None or in_order(marks)) else None, "weight": float(weight), "keys": None if keys is None else frozenset(keys)}


def _eligible(votes, key):
    return [v for v in votes if v["keys"] is None or key in v["keys"]]


def weighted_median(pairs: list[tuple[int, float]]) -> int:
    """Lower weighted median of (value, weight) pairs."""
    pairs = sorted(pairs)
    half = sum(w for _, w in pairs) / 2.0
    acc = 0.0
    for v, w in pairs:
        acc += w
        if acc >= half:
            return v
    return pairs[-1][0]


def _position(votes, key, tol):
    el = _eligible(votes, key)
    total = sum(v["weight"] for v in el)
    valid = [v for v in el if v["marks"] is not None]
    if not total or not valid:
        return None, 0.0
    pres = [(v["marks"][key], v["weight"]) for v in valid if v["marks"].get(key) is not None]
    present_w = sum(w for _, w in pres)
    none_w = sum(v["weight"] for v in valid) - present_w
    if present_w > none_w:
        val = weighted_median(pres)
        return val, sum(w for x, w in pres if abs(x - val) <= tol) / total
    return None, none_w / total


def _set(votes, key, mode):
    """mode "majority" (more than half) or "union". Returns (positions, confidence, valid share)."""
    el = _eligible(votes, key)
    total = sum(v["weight"] for v in el)
    valid = [v for v in el if v["marks"] is not None]
    if not total or not valid:
        return [], 0.0, 0.0
    vshare = sum(v["weight"] for v in valid) / total
    share = defaultdict(float)
    for v in valid:
        for p in set(v["marks"].get(key, [])):
            share[p] += v["weight"] / total
    if mode == "union":
        pos = sorted(share)
        union = frozenset(pos)
        same = sum(v["weight"] for v in valid if frozenset(v["marks"].get(key, [])) == union) / total
        return pos, same, vshare
    pos = sorted(p for p, s in share.items() if s > 0.5)
    if not share:
        return [], vshare, vshare
    return pos, sum(max(s, vshare - s) for s in share.values()) / len(share), vshare


def _distance(a: dict, b: dict) -> float:
    d = 0.0
    for k in POS_KEYS:
        x, y = a.get(k), b.get(k)
        d += 0 if x == y else (50 if x is None or y is None else abs(x - y))
    return d


def vote(votes: list[dict], tol: int = 0, abstain_below: float = 0.6, min_valid: int = 1, abstain_on_hr_dispute: bool = True, hr_floor=(), n_msgs: int | None = None) -> dict:
    """Combine votes into one answer. hr_floor: message positions a rule layer already flagged; they are always kept in high_risk."""
    marks: dict = {}
    conf: dict = {}
    for k in POS_KEYS:
        v, c = _position(votes, k, tol)
        if v is not None:
            marks[k] = v
        conf[k] = c
    repaired = False
    if not in_order(marks):
        cands = [v["marks"] for v in votes if v["marks"] is not None and in_order(v["marks"])]
        if cands:
            medoid = min(cands, key=lambda m: _distance(m, marks))
            marks = {k: medoid[k] for k in POS_KEYS if medoid.get(k) is not None}
            repaired = True
        else:
            marks = {}
    for k in ("I", "E"):                                                          # repeats: a message wins when more than half of the weight marks it, after the first mark
        extra = _set([{**v, "marks": None if v["marks"] is None else {k + "_more": v["marks"].get(k + "_more", [])}} for v in votes
                      if v["keys"] is None or k in v["keys"]], k + "_more", "majority")[0]
        extra = [p for p in extra if marks.get(k) is not None and p > marks[k]]
        if extra:
            marks[k + "_more"] = extra
    marks["tox"], conf["tox"], _ = _set(votes, "tox", "majority")
    marks["de"], conf["de"], _ = _set(votes, "de", "majority")
    hr, conf["hr"], _ = _set(votes, "hr", "union")
    floor = sorted(set(hr_floor) - set(hr))
    hr_sorted = sorted(set(hr) | set(hr_floor))
    marks["hr"] = hr_sorted
    members_valid = [v for v in _eligible(votes, "hr") if v["marks"] is not None]
    disputed = bool(hr_sorted) and (bool(floor) or any(frozenset(v["marks"].get("hr", [])) != frozenset(hr_sorted) for v in members_valid))
    if floor:
        conf["hr"] = min(conf["hr"], 0.5)
    n_valid = sum(v["marks"] is not None for v in votes)
    comps = [conf[k] for k in (*POS_KEYS, "tox", "hr")]
    conf["overall"] = (min(comps) + sum(comps) / len(comps)) / 2 if n_valid else 0.0      # weakest link blended with the mean: one shaky mark is not hidden by many easy ones
    reasons = []
    if n_valid < min_valid:
        reasons.append("too_few_readable_answers")
    if conf["overall"] < abstain_below:
        reasons.append("low_agreement")
    if disputed and abstain_on_hr_dispute:
        reasons.append("high_risk_disputed")
    marks = clean_marks(marks)
    if n_msgs is not None and not valid_marks(marks, n_msgs):
        reasons.append("invalid_positions")
    return {"marks": marks, "confidence": {k: round(c, 4) for k, c in conf.items()}, "n_votes": len(votes), "n_valid": n_valid,
            "hr_disputed": disputed, "repaired": repaired, "abstain": bool(reasons), "reasons": reasons}


# ---- collecting votes -------------------------------------------------------------------------------------------------
def collect_votes(members: list[dict], messages: list[dict]) -> list[dict]:
    """members: {"name", "ask": f(messages, sample_idx) -> answer text or marks dict, "n": samples, "weight": total weight of this member, "keys": optional}.
    Each sample gets weight/n, so a member that is asked 5 times does not outvote one that is asked once."""
    votes = []
    for m in members:
        n = max(1, int(m.get("n", 1)))
        for i in range(n):
            try:
                out = m["ask"](messages, i)
                marks = out if isinstance(out, dict) else parse_answer(out, len(messages))
            except Exception:
                marks = None
            votes.append(make_vote(m["name"], marks, m.get("weight", 1.0) / n, m.get("keys")))
    return votes


def ensemble_answer(members, messages, **kw) -> dict:
    return vote(collect_votes(members, messages), n_msgs=len(messages), **kw)


# ---- calibration ------------------------------------------------------------------------------------------------------
def _clip(p: float) -> float:
    return min(1 - 1e-4, max(1e-4, p))


def _logit(p: float) -> float:
    p = _clip(p)
    return math.log(p / (1 - p))


def apply_temperature(p: float, t: float) -> float:
    return 1 / (1 + math.exp(-_logit(p) / t))


def nll(conf: list[float], correct: list[int], t: float = 1.0) -> float:
    tot = 0.0
    for p, y in zip(conf, correct):
        q = _clip(apply_temperature(p, t))
        tot -= math.log(q if y else 1 - q)
    return tot / max(1, len(conf))


def fit_temperature(conf: list[float], correct: list[int]) -> float:
    """Temperature T > 0 that minimises log loss of sigmoid(logit(p) / T) on gold validation chats (grid, then a finer grid)."""
    if not conf:
        return 1.0
    best = min((nll(conf, correct, t / 20), t / 20) for t in range(3, 201))[1]
    return min((nll(conf, correct, best + d / 200), best + d / 200) for d in range(-10, 11) if best + d / 200 > 0.05)[1]


class Isotonic:
    """Isotonic regression by pool-adjacent-violators: a monotone map from confidence to the share of chats that were right.
    Inside a pooled block the value is the block's hit rate; between two blocks it moves in a straight line."""
    def __init__(self):
        self.blocks: list[tuple[float, float, float]] = []          # (x_min, x_max, y)

    def fit(self, conf: list[float], correct: list[int]) -> "Isotonic":
        blocks = []                                                 # [x_min, x_max, sum_y, count]
        for x, y in sorted(zip(conf, correct)):
            blocks.append([x, x, float(y), 1])
            while len(blocks) > 1 and blocks[-2][2] / blocks[-2][3] > blocks[-1][2] / blocks[-1][3]:
                b = blocks.pop()
                blocks[-1] = [blocks[-1][0], b[1], blocks[-1][2] + b[2], blocks[-1][3] + b[3]]
        self.blocks = [(b[0], b[1], b[2] / b[3]) for b in blocks]
        return self

    def predict(self, p: float) -> float:
        bs = self.blocks
        if not bs:
            return p
        if p <= bs[0][1]:
            return bs[0][2]
        for i in range(1, len(bs)):
            lo, hi, y = bs[i]
            if p <= hi:
                if p >= lo:
                    return y
                x0, y0 = bs[i - 1][1], bs[i - 1][2]
                return y0 + (y - y0) * (p - x0) / (lo - x0)
        return bs[-1][2]


def ece(conf: list[float], correct: list[int], bins: int = 10) -> float:
    """Expected calibration error: weighted gap between confidence and accuracy per bin."""
    if not conf:
        return 0.0
    tot = 0.0
    for b in range(bins):
        idx = [i for i, p in enumerate(conf) if (min(int(p * bins), bins - 1) == b)]
        if idx:
            tot += len(idx) / len(conf) * abs(sum(conf[i] for i in idx) / len(idx) - sum(correct[i] for i in idx) / len(idx))
    return tot


def chat_correct(pred: dict | None, gold: dict) -> int:
    """1 when T, I, E, B and the toxic and high-risk sets all match the gold marks of the chat."""
    if pred is None:
        return 0
    return int(all(pred.get(k) == gold.get(k) for k in POS_KEYS) and sorted(pred.get("tox", [])) == sorted(gold.get("tox", [])) and sorted(pred.get("hr", [])) == sorted(gold.get("hr", [])))


def choose_threshold(conf: list[float], correct: list[int], target_accuracy: float = 0.95) -> dict:
    """Lowest confidence cut-off at which the answered chats reach `target_accuracy` on gold validation. Reports coverage (share answered).
    threshold None means no cut-off reaches the target: send everything to a person."""
    best = None
    for t in sorted(set(conf)):
        kept = [y for p, y in zip(conf, correct) if p >= t]
        if kept and sum(kept) / len(kept) >= target_accuracy:
            best = {"threshold": t, "coverage": len(kept) / len(conf), "accuracy_answered": sum(kept) / len(kept), "n_answered": len(kept)}
            break
    return best or {"threshold": None, "coverage": 0.0, "accuracy_answered": None, "n_answered": 0}


def route(result: dict, threshold: float, calibrator=None, review_any_high_risk: bool = False) -> dict:
    """Confidence -> "send to a person". calibrator: a function p -> calibrated p (apply_temperature or Isotonic.predict).
    A chat goes to a person when the ensemble abstained, the (calibrated) confidence is below the threshold, High Risk is disputed between members,
    or (optional policy) any High Risk is flagged at all."""
    p = result["confidence"]["overall"]
    if calibrator is not None:
        p = calibrator(p)
    reasons = list(result["reasons"])
    if p < threshold and "low_agreement" not in reasons:
        reasons.append("below_threshold")
    if review_any_high_risk and result["marks"].get("hr"):
        reasons.append("high_risk_review_policy")
    return {"decision": "send_to_person" if reasons else "answer", "confidence": round(p, 4), "reasons": reasons}
