"""Pre-toxic behaviour (PTB) engine: confidence that a flag is real, and the calibration that keeps that number honest. Pure functions on numbers; no database, text or network.

Confidence is a separate number from the risk level and never feeds it. It is a discounted evidence sum read as a Bayes posterior (design 4.3, decision D-06):
  p'_j = occurrence probability after counter-evidence (apply_counters), occurrences sorted by p' descending, at most 5
  llr_j = clip(logit(p'_j) - logit(prior), -4, +6)         d_j = 1 / (1 + 0.5 (j - 1))        E = sum d_j * llr_j
  C_raw = min(sigmoid(logit(prior) + E), 0.95)             the cap is part of the stored raw number (it is what the calibration is fitted on and applied to)
  C     = isotonic map of C_raw when the tier has an active calibration (kept strictly inside 0.01 .. 0.99), else C_raw
One occurrence gives C = p' (inside the clip), so a cue probability that is calibrated is the flag's confidence. Counter-evidence lowers p' and so confidence; it never reaches the risk number.
Every constant lives in data/ptb_confidence_params.json, is a placeholder for the owner and is labelled "not validated". Values are rounded to 6 decimals so a probability of exactly 0.80 is not lost to float noise
at the 0.80 show threshold. Contract violations (NaN, a probability outside 0..1, an unknown tier) raise PtbInputError; a content problem never gets here as a number the engine has not checked."""
from __future__ import annotations
import json, math
from bisect import bisect_right
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping, Sequence
from . import ptb_config
from .ptb_types import ConfResult, PtbError, PtbInputError

_FILE = Path(__file__).resolve().parent / "data" / "ptb_confidence_params.json"
TIERS = ("A", "B", "C")
_ROUND = 6
_EPS = 1e-12            # logit(0) and logit(1) are infinite; the clip makes the exact value irrelevant
CALIBRATED_MIN, CALIBRATED_MAX = 0.01, 0.99      # a calibrated confidence never reads as certainty or as impossible: an isotonic block of 30 positives out of 30 maps to exactly 1.0, a block with none to 0.0 (which would drop the flag), and 100 audited pairs cannot show either

def _load() -> dict:
    """Read and check the parameter file once, at import. A bad file or a version that disagrees with ptb_config.CONF_VERSION stops the module: a silently different number is worse than a stop."""
    try: raw = json.loads(_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError): raise PtbError("conf_params") from None
    try:
        if raw["version"] != ptb_config.CONF_VERSION: raise PtbError("conf_version")
        def unit(x, lo=0.0, hi=1.0, closed_hi=False):
            v = float(x)
            if not (lo < v < hi or (closed_hi and v == hi)): raise ValueError
            return v
        p = {"prior": {t: unit(raw["prior"][t]) for t in TIERS}, "show": {t: unit(raw["show"][t]) for t in TIERS},
             "clip": (float(raw["clip"]["low"]), float(raw["clip"]["high"])), "step": float(raw["discount_step"]), "max_occ": int(raw["max_occurrences"]),
             "cap": unit(raw["cap_uncalibrated"], closed_hi=True), "floor": unit(raw["candidate_floor"]),
             "likely_from": unit(raw["bands"]["likely_from"]), "very_likely_above": unit(raw["bands"]["very_likely_above"]),
             "ordinal": {int(k): unit(v) for k, v in raw["ordinal_p"].items()},
             "min_pairs": int(raw["calibration"]["min_pairs"]), "min_each": int(raw["calibration"]["min_each_outcome"]), "ece_bins": int(raw["calibration"]["ece_bins"])}
        lo, hi = p["clip"]
        ok = (lo < hi and p["step"] >= 0 and p["max_occ"] >= 1 and p["floor"] < min(p["show"].values()) and p["likely_from"] < p["very_likely_above"]
              and sorted(p["ordinal"]) == [1, 2, 3, 4] and list(p["ordinal"].values()) == sorted(p["ordinal"].values())
              and p["min_pairs"] >= 2 * p["min_each"] >= 2 and p["ece_bins"] >= 1)
        if not ok: raise ValueError
    except PtbError: raise
    except (KeyError, TypeError, ValueError, AttributeError): raise PtbError("conf_params") from None
    return p

_P = _load()
PRIOR: Mapping[str, float] = MappingProxyType(_P["prior"])         # prior odds per tier, as a probability: the base rate of a real flag before any evidence
SHOW: Mapping[str, float] = MappingProxyType(_P["show"])           # confidence at which a flag of that tier is shown to the owner
ORDINAL_P: Mapping[int, float] = MappingProxyType(_P["ordinal"])   # the reader's 1..4 answer -> cue probability (design 4.3, "Cue probability")
CLIP: tuple[float, float] = _P["clip"]
DISCOUNT_STEP: float = _P["step"]
MAX_OCCURRENCES: int = _P["max_occ"]
CAP_UNCALIBRATED: float = _P["cap"]
CANDIDATE_FLOOR = _P["floor"]                                       # 0.20: below it a flag is dropped (and counted)
MIN_PAIRS: int = _P["min_pairs"]; MIN_EACH_OUTCOME: int = _P["min_each"]
ECE_BINS: int = _P["ece_bins"]
_DISCOUNT = tuple(1.0 / (1.0 + DISCOUNT_STEP * j) for j in range(MAX_OCCURRENCES))      # d_1 .. d_5: 1, .667, .5, .4, .333

# ---- checks and small helpers ----------------------------------------------------------------------------------------------------------------

def _num(x: Any) -> float:
    try: v = float(x)
    except (TypeError, ValueError): raise PtbInputError("value") from None
    if not math.isfinite(v): raise PtbInputError("value")
    return v

def _prob(x: Any) -> float:
    v = _num(x)
    if not 0.0 <= v <= 1.0: raise PtbInputError("probability")
    return v

def _y(x: Any) -> int:
    v = _num(x)
    if v not in (0.0, 1.0): raise PtbInputError("outcome")
    return int(v)

def _tier(t: Any) -> str:
    if not isinstance(t, str) or t not in PRIOR: raise PtbInputError("tier")
    return t

def _logit(p: float) -> float:
    p = min(max(p, _EPS), 1.0 - _EPS)
    return math.log(p / (1.0 - p))

def _sigmoid(x: float) -> float:
    if x >= 0: return 1.0 / (1.0 + math.exp(-x))
    e = math.exp(x)
    return e / (1.0 + e)

def show_threshold(tier: str) -> float:
    """0.80 for tier A, 0.85 for B, 0.90 for C. Placeholders for the owner."""
    return SHOW[_tier(tier)]

def show_bound(tier: str) -> float:
    """The sequential-test bound behind the show threshold: logit(C_show) - logit(prior). About 4.33 for tier A. Evidence E reaching it is what makes a flag appear."""
    t = _tier(tier)
    return round(_logit(SHOW[t]) - _logit(PRIOR[t]), _ROUND)

def band_of(value: float) -> str:
    """possible below 0.60, likely from 0.60 to 0.85, very_likely above 0.85. A band describes the number; it is not a verdict."""
    v = _prob(value)
    return "possible" if v < _P["likely_from"] else "likely" if v <= _P["very_likely_above"] else "very_likely"

def ordinal_p(level: int) -> float:
    """The reader's ordinal answer 1..4 as a cue probability (0.35, 0.55, 0.75, 0.90). A 7B model cannot give calibrated numbers, so it is not asked to. PtbInputError for any other level."""
    if isinstance(level, bool) or not isinstance(level, int) or level not in ORDINAL_P: raise PtbInputError("ordinal")
    return ORDINAL_P[level]

# ---- occurrence and flag confidence ----------------------------------------------------------------------------------------------------------

def occurrence_probability(step_ps: Sequence[float], reliability: float) -> float:
    """R6: reliability x the geometric mean of the step probabilities. One step, or steps that agree, give the number itself (no float noise); a step with probability 0 gives 0."""
    ps = [_prob(p) for p in step_ps]
    if not ps: raise PtbInputError("steps")
    r = _prob(reliability)
    if min(ps) == max(ps): g = ps[0]
    elif min(ps) == 0.0: g = 0.0
    else: g = math.exp(math.fsum(math.log(p) for p in ps) / len(ps))
    return min(1.0, r * g)

def apply_counters(p: float, kappas: Sequence[float]) -> float:
    """R7: p x prod(1 - kappa), once per counter kind (the caller passes one kappa per kind). The spec validator limits kappa to (0, 0.95]; this function accepts 0..1."""
    v = _prob(p); fs = []
    for k in kappas:
        k = _prob(k); fs.append(1.0 - k)
    return v * math.prod(sorted(fs)) if fs else v

def raw_confidence(ps: Sequence[float], tier: str) -> tuple[float, float, bool]:
    """(C_raw, E, capped) for the occurrence probabilities `ps` (already after counters) of one flag. C_raw is the posterior capped at 0.95; `capped` says whether the cap bit.
    The occurrences are sorted here, so the order the caller passes them in does not matter; only the 5 strongest count. No occurrence means no evidence: C_raw is the prior."""
    t = _tier(tier); lo, hi = CLIP; lp = _logit(PRIOR[t])
    top = sorted((_prob(p) for p in ps), reverse=True)[:MAX_OCCURRENCES]
    ev = math.fsum(d * min(max(_logit(p) - lp, lo), hi) for d, p in zip(_DISCOUNT, top))
    c = round(_sigmoid(lp + ev), _ROUND)
    return min(c, CAP_UNCALIBRATED), round(ev, _ROUND), c > CAP_UNCALIBRATED

def flag_confidence(ps: Sequence[float], tier: str, calibrator: "Calibrator | None" = None) -> ConfResult:
    """The confidence of one flag. With an active calibration for this tier the value is the isotonic map of C_raw (the 0.95 cap is then the calibration's to lift: the map is fitted on the capped raw number
    and can return more, but never 1.0 or 0.0: the map is kept inside CALIBRATED_MIN .. CALIBRATED_MAX); otherwise it is C_raw, `calibrated` is False and `calibration` is "prior-0". `evidence` is E before any calibration."""
    raw, ev, _capped = raw_confidence(ps, tier)
    if calibrator is not None and calibrator.has(tier):
        val = min(CALIBRATED_MAX, max(CALIBRATED_MIN, round(calibrator(tier, raw), _ROUND)))
        return ConfResult(value=val, evidence=ev, band=band_of(val), calibrated=True, calibration=calibrator.version)
    return ConfResult(value=raw, evidence=ev, band=band_of(raw), calibrated=False, calibration="prior-0")

# ---- isotonic calibration (pure Python) ------------------------------------------------------------------------------------------------------

def fit_isotonic(pairs: Sequence[tuple[float, int]]) -> list[tuple[float, float]]:
    """Pool-adjacent-violators on (raw confidence, 0 or 1) pairs. Returns the knots (x, y) of a non-decreasing, piecewise-linear map: x strictly increasing, y in 0..1 non-decreasing, two knots per
    pooled block that spans more than one x (so the map is flat across it) and one knot otherwise. Equal x are pooled first. Empty input gives []. Exact integer arithmetic decides every merge."""
    groups: dict[float, list[int]] = {}
    for x, y in pairs:
        g = groups.setdefault(_prob(x), [0, 0]); g[0] += 1; g[1] += _y(y)
    stack: list[list] = []                                      # blocks [x_lo, x_hi, count, positives]
    for x in sorted(groups):
        w, s = groups[x]; blk = [x, x, w, s]
        while stack and stack[-1][3] * blk[2] >= blk[3] * stack[-1][2]:       # previous mean >= this mean: a violation (or a tie): pool
            prev = stack.pop(); blk = [prev[0], blk[1], prev[2] + blk[2], prev[3] + blk[3]]
        stack.append(blk)
    out: list[tuple[float, float]] = []
    for lo, hi, w, s in stack:
        out.append((lo, s / w))
        if hi > lo: out.append((hi, s / w))
    return out

def can_calibrate(n: int, positives: int) -> bool:
    """A tier is calibrated only with at least 100 audited pairs and at least 20 of each outcome (design 9.12); otherwise the prior stays."""
    return n >= MIN_PAIRS and positives >= MIN_EACH_OUTCOME and n - positives >= MIN_EACH_OUTCOME

class Calibrator:
    """Isotonic maps from raw confidence to calibrated confidence, one per tier. A tier without a map (too few pairs, or never fitted) passes the raw value through and reports calibrated False via has().
    Immutable once built. to_json/from_json round-trip exactly; the per-tier part of to_json is what ptb_calibrations.params stores. A tier whose counts do not pass can_calibrate() keeps no points however it was
    built (fit(), from_json(), the constructor), so has() is False for it and its flags say calibrated False."""
    __slots__ = ("version", "_tiers")
    METHOD = "isotonic"

    def __init__(self, version: str, tiers: Mapping[str, Mapping[str, Any]] | None = None):
        if not isinstance(version, str) or not 0 < len(version) <= 24: raise PtbInputError("version")           # ptb_calibrations.version is String(24)
        built: dict[str, tuple[int, int, tuple[float, ...], tuple[float, ...]]] = {}
        for t, info in (tiers or {}).items():
            _tier(t)
            try:
                n, pos = int(info.get("n", 0)), int(info.get("positives", 0)); pts = [(float(a), float(b)) for a, b in info.get("points", ())]
            except (AttributeError, TypeError, ValueError): raise PtbInputError("calibration") from None
            xs, ys = tuple(a for a, _ in pts), tuple(b for _, b in pts)
            if not 0 <= pos <= n or not all(0.0 <= v <= 1.0 for v in xs + ys) or any(b <= a for a, b in zip(xs, xs[1:])) or any(b < a for a, b in zip(ys, ys[1:])):
                raise PtbInputError("calibration")        # points must have x strictly increasing and y non-decreasing, all inside 0..1
            if not can_calibrate(n, pos): xs, ys = (), ()      # the gate lives here too, not only in fit(): a stored, restored or hand-edited map for a tier without 100 pairs and 20 of each outcome is not a calibration
            built[t] = (n, pos, xs, ys)
        object.__setattr__(self, "version", version); object.__setattr__(self, "_tiers", built)

    def __setattr__(self, name, value): raise AttributeError("Calibrator is immutable")

    def has(self, tier: str) -> bool:
        """True when this tier has an active map."""
        rec = self._tiers.get(_tier(tier))
        return bool(rec and rec[2])

    def __call__(self, tier: str, raw: float) -> float:
        r = _prob(raw)
        rec = self._tiers.get(_tier(tier))
        if not rec or not rec[2]: return r
        xs, ys = rec[2], rec[3]
        if r <= xs[0]: return ys[0]
        if r >= xs[-1]: return ys[-1]
        i = bisect_right(xs, r) - 1                                    # xs[i] <= r < xs[i + 1]
        return ys[i] + (ys[i + 1] - ys[i]) * (r - xs[i]) / (xs[i + 1] - xs[i])

    def summary(self) -> dict[str, dict[str, Any]]:
        """{tier: {n, positives, calibrated}} for every tier that was offered to fit(): what the admin report shows."""
        return {t: {"n": n, "positives": pos, "calibrated": bool(xs)} for t, (n, pos, xs, _ys) in sorted(self._tiers.items())}

    def to_json(self) -> dict:
        return {"version": self.version, "method": self.METHOD,
                "tiers": {t: {"n": n, "positives": pos, "calibrated": bool(xs), "points": [[a, b] for a, b in zip(xs, ys)]} for t, (n, pos, xs, ys) in sorted(self._tiers.items())}}

    @classmethod
    def from_json(cls, d: Mapping) -> "Calibrator":
        try:
            if d["method"] != cls.METHOD: raise PtbInputError("calibration")
            return cls(d["version"], dict(d["tiers"]))
        except PtbInputError: raise
        except (KeyError, TypeError, ValueError): raise PtbInputError("calibration") from None

def fit(by_tier: Mapping[str, Sequence[tuple[float, int]]], version: str) -> Calibrator:
    """Fit one isotonic map per tier from (raw confidence at analysis, 1 for confirmed or relabelled and 0 for rejected). A tier gets a map only when can_calibrate(); otherwise it is recorded
    with its counts and no map, so the prior stays and its flags say calibrated False."""
    tiers: dict[str, dict[str, Any]] = {}
    for t, pairs in by_tier.items():
        _tier(t); pairs = [(_prob(x), _y(y)) for x, y in pairs]
        n, pos = len(pairs), sum(y for _x, y in pairs)
        tiers[t] = {"n": n, "positives": pos, "points": fit_isotonic(pairs) if can_calibrate(n, pos) else []}
    return Calibrator(version, tiers)

# ---- calibration metrics ---------------------------------------------------------------------------------------------------------------------

def _paired(ps: Sequence[float], ys: Sequence[int]) -> tuple[list[float], list[int]]:
    p = [_prob(x) for x in ps]; y = [_y(v) for v in ys]
    if len(p) != len(y) or not p: raise PtbInputError("pairs")
    return p, y

def ece(ps: Sequence[float], ys: Sequence[int], bins: int = ECE_BINS) -> float:
    """Expected calibration error with equal-mass bins (design 9.8 G6 and 12.3): sort by predicted probability, cut into `bins` groups of about equal size, and add up the share of items in each group times
    |observed rate - mean prediction|. Items with the same prediction always share a bin, so the result does not depend on the order of the input. 0 for a perfectly calibrated set; empty input raises."""
    p, y = _paired(ps, ys); n = len(p)
    if isinstance(bins, bool) or not isinstance(bins, int) or bins < 1: raise PtbInputError("bins")
    order = sorted(range(n), key=p.__getitem__); acc: dict[int, list] = {}
    i = 0
    while i < n:
        j = i
        while j < n and p[order[j]] == p[order[i]]: j += 1
        slot = acc.setdefault(min(bins - 1, int(bins * (i + j) / (2 * n))), [[], 0])        # the middle position of a run of equal predictions picks its bin
        for k in order[i:j]: slot[0].append(p[k]); slot[1] += y[k]
        i = j
    return round(math.fsum(abs(sy - math.fsum(sp)) for sp, sy in acc.values()) / n, _ROUND)

def brier(ps: Sequence[float], ys: Sequence[int]) -> float:
    """Mean squared difference between the predicted probability and the 0/1 result. 0 is perfect, 0.25 is a constant 0.5. Empty input raises."""
    p, y = _paired(ps, ys)
    return round(math.fsum((a - b) ** 2 for a, b in zip(p, y)) / len(p), _ROUND)
