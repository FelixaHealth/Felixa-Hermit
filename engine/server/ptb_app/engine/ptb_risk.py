"""Pre-toxic behaviour (PTB) risk scale ptb-risk-1.0.0: one flag goes in, a continuous level of concern from 1 to 5 comes out (design 6).

Risk is a property of ONE flag: one behaviour, by one run-local actor label, toward one target, in one run. It is the level of concern if the flag is real. It is not a figure about a person:
nothing here sums or compares flags, and nothing is keyed by actor. The inputs are counts and maxima over the flag's qualifying occurrences, so they only grow as messages are appended and the value
is append-monotone. Whether the flag is real is a separate number (ptb_confidence) and has NO input here: assess takes no confidence argument, and counter-evidence, praise, repair, apologies,
acceptance, recency and one-sidedness are not inputs either (design 6.4). The constants are provisional, versioned in backend/data/ptb_risk_params.json, and not validated.

The value is a noisy-OR: the behaviour's severity is the floor, and each of five amplifiers (recurrence, density, breadth, escalation, context) closes a fraction of the remaining gap to 5.
Severity also widens how far the amplifiers reach, so a mild kind cannot climb to the top bands by repetition alone. A flag from a single message in a single conversation is capped just below the High edge (3.399, Moderate at most), whatever its breadth, context or class (design 6.8).
The level is read from integer thousandths against fixed edges
(float division would put exactly 3.4 into level 3). The explanation is made from fixed templates and numbers only; no model writes any of it."""
from __future__ import annotations
import json
from dataclasses import replace
from functools import lru_cache
from math import exp, isfinite
from pathlib import Path
from typing import Any, Mapping

from .ptb_types import PtbInputError, RiskInputs, RiskResult

_PARAMS_FILE = Path(__file__).resolve().parent / "data" / "ptb_risk_params.json"
G_KEYS = ("g_rec", "g_den", "g_brd", "g_esc", "g_ctx")                      # RiskResult.factors
C_KEYS = ("severity", "rec", "den", "brd", "esc", "ctx")                    # RiskResult.contributions (leave-one-out, in value units)
_AMPLIFIERS = ("rec", "den", "brd", "esc", "ctx")
AUDIENCES = ("owner", "auditor")
_DRIVER_CODES = {"severity": "severity", "rec": "recurrence", "den": "density", "brd": "breadth", "esc": "escalation", "ctx": "context"}
_FLOOR, _CEIL = 1.0, 4.999                                                  # value range: 1.000 to 4.999, three decimals

class _Params:
    """The constants of the scale, read once from the params file (or from a mapping handed to assess). A malformed mapping is a programmer error."""
    __slots__ = ("version", "sev", "s_max", "g_base", "g_span", "reach", "rec_wn", "rec_tn", "rec_we", "rec_te", "den_tk", "brd_wb", "brd_tb", "brd_wf", "brd_tf", "esc_full",
                 "ctx_tg", "ctx_rs", "ctx_aud", "edges", "names", "p_lo", "p_pt", "p_hi", "min_delta")

    def __init__(self, raw: Mapping[str, Any]):
        try:
            self.version = str(raw["version"])
            sev = {int(k): float(v) for k, v in raw["severity"].items()}
            if sorted(sev) != [1, 2, 3, 4, 5]: raise ValueError("severity classes")
            self.sev = (0.0,) + tuple(sev[i] for i in range(1, 6))             # indexed by class, slot 0 unused
            self.s_max = float(raw["s_max"]); self.g_base = float(raw["gamma"]["base"]); self.g_span = float(raw["gamma"]["span"])
            self.reach = tuple(float(raw["reach"][k]) for k in _AMPLIFIERS)
            r, d, b, e, c = raw["rec"], raw["den"], raw["brd"], raw["esc"], raw["ctx"]
            self.rec_wn, self.rec_tn, self.rec_we, self.rec_te = float(r["w_n"]), float(r["tau_n"]), float(r["w_e"]), float(r["tau_e"])
            self.den_tk = float(d["tau_k"])
            self.brd_wb, self.brd_tb, self.brd_wf, self.brd_tf = float(b["w_b"]), float(b["tau_b"]), float(b["w_f"]), float(b["tau_f"])
            self.esc_full = float(e["rise_full"])
            self.ctx_tg, self.ctx_rs, self.ctx_aud = float(c["tg"]), float(c["rs"]), float(c["aud"])
            self.edges = tuple(int(x) for x in raw["edges"]); self.names = tuple(str(x) for x in raw["names"])
            self.p_lo, self.p_pt, self.p_hi = float(raw["interval_p"]["lo"]), float(raw["interval_p"]["pt"]), float(raw["interval_p"]["hi"])
            self.min_delta = float(raw["drivers"]["min_delta"])
            if len(self.edges) != 4 or list(self.edges) != sorted(self.edges) or len(self.names) != 5: raise ValueError("edges or names")
            taus = (self.rec_tn, self.rec_te, self.den_tk, self.brd_tb, self.brd_tf, self.esc_full)
            if not (self.s_max > 0 and min(taus) > 0 and all(0.0 <= x <= 1.0 for x in self.sev[1:] + self.reach)): raise ValueError("ranges")
        except (KeyError, TypeError, ValueError, AttributeError) as ex:
            raise PtbInputError("risk_params") from ex

@lru_cache(maxsize=1)
def _raw_default() -> Mapping[str, Any]:
    return json.loads(_PARAMS_FILE.read_text(encoding="utf-8"))

@lru_cache(maxsize=1)
def _default() -> _Params:
    return _Params(_raw_default())

def _params(params: Mapping[str, Any] | None) -> _Params:
    """None: the shipped constants. A mapping replaces the top-level keys it names (a nested group is replaced whole) and keeps the rest."""
    return _default() if params is None else _Params({**_raw_default(), **params})

def interval_thresholds(params: Mapping[str, Any] | None = None) -> tuple[float, float, float]:
    """The occurrence-probability thresholds of the three input sets behind the interval (design 6.6): (firm, point, weak) = (0.75, 0.5, 0.25). For the engine, which builds the three RiskInputs."""
    p = _params(params)
    return p.p_lo, p.p_pt, p.p_hi

# ---- validation -------------------------------------------------------------------------------------------------------------------------------

def _count(name: str, x: Any, lo: int, hi: int | None = None) -> int:
    if isinstance(x, bool) or not isinstance(x, int) or x < lo or (hi is not None and x > hi): raise PtbInputError(f"risk_input:{name}")
    return x

def _bit(name: str, x: Any) -> int:
    if x is True or x is False: return int(x)
    if isinstance(x, int) and x in (0, 1): return int(x)
    raise PtbInputError(f"risk_input:{name}")

def _key(inp: RiskInputs) -> tuple[int, ...]:
    """The inputs as a validated tuple of ints (booleans as 0 and 1): sev, n, e, k, b, f, rise, tg, rs, aud. NaN, a wrong type, n < 1 or a class outside 1..5 raise (a ValueError)."""
    try:
        return (_count("sev", inp.sev, 1, 5), _count("n", inp.n, 1), _count("e", inp.e, 1), _count("k", inp.k, 1), _count("b", inp.b, 1), _count("f", inp.f, 1),
                _count("rise", inp.rise, 0, 2), _bit("tg", inp.tg), _bit("rs", inp.rs), _bit("aud", inp.aud))
    except AttributeError as ex:
        raise PtbInputError("risk_input:type") from ex

# ---- the formula (design 6.2) -----------------------------------------------------------------------------------------------------------------

def _sat(x: int, tau: float) -> float:
    """1 - exp(-x / tau) for x >= 0: 0 at x = 0, rising towards 1. The cap on x only keeps absurdly large counts from overflowing; it changes nothing below 700 * tau."""
    return 1.0 - exp(-min(x, 700) / tau)

def _compute(p: _Params, key: tuple[int, ...]) -> tuple[float, int, tuple[float, ...], tuple[float, ...]]:
    """(value, level, the five factors g, the six leave-one-out contributions), all rounded to three decimals except the level."""
    sev, n, e, k, b, f, rise, tg, rs, aud = key
    s = p.sev[sev]
    g = (p.rec_wn * _sat(n - 1, p.rec_tn) + p.rec_we * _sat(e - 1, p.rec_te),                                  # recurrence: repeated, and across conversations
         _sat(k - 1, p.den_tk),                                                                                 # density: a burst of occurrences
         p.brd_wb * _sat(b - 1, p.brd_tb) + p.brd_wf * _sat(f - 1, p.brd_tf),                                   # breadth: other behaviours and families toward the same target
         min(1.0, rise / p.esc_full) if n >= 2 else 0.0,                                                        # escalation: the strength rises
         p.ctx_tg * tg + p.ctx_rs * rs + p.ctx_aud * aud)                                                       # context: directed, after a stated limit, in a group
    gamma = p.g_base + p.g_span * s / p.s_max                                                                   # severity widens how far the amplifiers can reach
    terms = tuple(1.0 - gamma * m * x for m, x in zip(p.reach, g))
    prod = 1.0
    for t in terms: prod *= t
    value = min(_CEIL, max(_FLOOR, round(1.0 + 4.0 * (1.0 - (1.0 - s) * prod), 3)))                            # noisy-OR: the gap (1 - S) shrinks by each amplifier's share
    if n == 1 and e == 1: value = min(value, (p.edges[2] - 1) / 1000)                                          # one message tops out at Moderate (design 6.8): breadth counts behaviours of the SAME message, so the formula alone can reach High; n = 2 is never below the uncapped n = 1 value, so append-monotone still holds
    loo = []
    for i in range(len(terms)):                                                                                 # leave-one-out: the same product without amplifier i
        without = 1.0
        for j, t in enumerate(terms):
            if j != i: without *= t
        loo.append(round(max(0.0, 4.0 * (1.0 - s) * (without - prod)), 3))
    return value, _level(value, p.edges), tuple(round(x, 3) for x in g), (round(4.0 * s, 3),) + tuple(loo)

@lru_cache(maxsize=16384)
def _cached(key: tuple[int, ...]) -> tuple[float, int, tuple[float, ...], tuple[float, ...]]:
    """The shipped constants only; a stream asks for the same few inputs over and over. Immutable tuples, so nothing a caller does to a result can reach the cache."""
    return _compute(_default(), key)

def _level(value: float, edges: tuple[int, ...]) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value): raise PtbInputError("risk_value")
    thousandths = int(round(round(value, 3) * 1000))
    return 1 + sum(1 for edge in edges if thousandths >= edge)

def assess(inp: RiskInputs, params: Mapping[str, Any] | None = None) -> RiskResult:
    """The risk level of one flag from its inputs (design 6.1 and 6.2). ValueError (PtbInputError) on NaN, a count below 1, a class outside 1..5 or a rise outside 0..2.
    There is no confidence parameter, on purpose: whether the flag is real never moves how serious it would be (design 6, invariant 17). params replaces constants for tests and for a new scale version."""
    key = _key(inp)
    p = _params(params)
    value, level, g, c = _cached(key) if params is None else _compute(p, key)
    return RiskResult(value=value, level=level, level_name=p.names[level - 1], factors=dict(zip(G_KEYS, g)), contributions=dict(zip(C_KEYS, c)), scale=p.version)

def level_of(value: float) -> int:
    """The level 1..5 of a value, from integer thousandths against the fixed edges 1.8, 2.6, 3.4, 4.2. An edge maps UP (1.8 is level 2, 3.4 is level 4)."""
    return _level(value, _default().edges)

def level_name(level: int) -> str:
    """Low, Mild, Moderate, High, Very high."""
    return _default().names[_count("level", level, 1, 5) - 1]

def interval(lo: RiskInputs, pt: RiskInputs, hi: RiskInputs, params: Mapping[str, Any] | None = None) -> tuple[float, float, int, int]:
    """(value_lo, value_hi, level_lo, level_hi) from three input sets built from the same occurrences: the firm ones, the point estimate and the weak ones (design 6.6).
    Every input only grows with the occurrence set, so lo <= pt <= hi holds by construction; the envelope is still clamped to contain the point value, so a caller's slip cannot flip it.
    Not a statistical interval. When the two levels differ the screen says, for example, "Level 4 (could be 3)"."""
    p = _params(params)
    v_lo, v, v_hi = (assess(x, params).value for x in (lo, pt, hi))
    v_lo, v_hi = min(v_lo, v), max(v_hi, v)
    return v_lo, v_hi, _level(v_lo, p.edges), _level(v_hi, p.edges)

def _driver(code: str, delta: float, inp: RiskInputs) -> dict:
    d: dict[str, Any] = {"code": _DRIVER_CODES[code], "delta": delta}
    if code == "severity": d["class"] = inp.sev
    elif code == "rec": d["n"], d["episodes"] = inp.n, inp.e
    elif code == "den": d["burst"] = inp.k
    elif code == "brd": d["behaviours"], d["families"] = inp.b, inp.f
    elif code == "esc": d["rise"] = inp.rise
    return d

def drivers(res: RiskResult, inp: RiskInputs, top: int = 3) -> list[dict]:
    """The biggest reasons for the value, largest first: severity (the base) and the amplifiers whose leave-one-out contribution is at least 0.05, at most `top` of them. Each is
    {"code", "delta", plus the numbers behind it}. The contributions interact, so they need not add up to the value: the text says "the biggest reasons", never "X percent"."""
    top = _count("top", top, 0)
    min_delta = _default().min_delta
    cand = [(i, key, res.contributions.get(key, 0.0)) for i, key in enumerate(C_KEYS)]
    cand = sorted((c for c in cand if c[2] >= min_delta), key=lambda c: (-c[2], c[0]))          # ties keep the fixed order severity, rec, den, brd, esc, ctx
    return [_driver(key, delta, inp) for _, key, delta in cand[:top]]

def next_occurrence_delta(inp: RiskInputs, params: Mapping[str, Any] | None = None) -> float:
    """What one more occurrence of equal strength would add to the value: value(n + 1) - value(n), with the same episodes, burst, breadth and rise. Never negative."""
    return round(assess(replace(inp, n=inp.n + 1), params).value - assess(inp, params).value, 3)

def factor_detail(res: RiskResult, inp: RiskInputs) -> dict:
    """The `risk.factors` object of the flag schema (design 5.1): each factor's value with the numbers behind it. Numbers and booleans only."""
    g, p = res.factors, _default()
    return {"severity": {"class": inp.sev, "S": p.sev[inp.sev]},
            "recurrence": {"g": g["g_rec"], "n": inp.n, "episodes": inp.e},
            "density": {"g": g["g_den"], "burst": inp.k},
            "breadth": {"g": g["g_brd"], "behaviours": inp.b, "families": inp.f},
            "escalation": {"g": g["g_esc"], "rise": inp.rise},
            "context": {"g": g["g_ctx"], "directed": bool(inp.tg), "after_boundary": bool(inp.rs), "group": bool(inp.aud)}}

# ---- explanation (design 6.7): fixed templates, numbers only ----------------------------------------------------------------------------------

def _int(*vals: Any) -> int | None:
    for v in vals:
        if isinstance(v, int) and not isinstance(v, bool): return v
    return None

def _where(e: int | None) -> str:
    return "in one conversation" if e is None or e <= 1 else f"across {e} conversations"

def _driver_text(d: Mapping, fac: Mapping) -> str | None:
    code = d.get("code")
    if code == "severity":
        c = _int(d.get("class"), (fac.get("severity") or {}).get("class"))
        return f"Severity class {c} of 5" if c else None
    if code == "recurrence":
        r = fac.get("recurrence") or {}; n, e = _int(d.get("n"), r.get("n")), _int(d.get("episodes"), r.get("episodes"))
        return f"Repeated in {n} messages {_where(e)}" if n else None
    if code == "density":
        k = _int(d.get("burst"), (fac.get("density") or {}).get("burst"))
        return f"{k} occurrences within one burst" if k else None
    if code == "breadth":
        b = _int(d.get("behaviours"), (fac.get("breadth") or {}).get("behaviours"))
        others = (b - 1) if b else 0                                                  # b counts this flag's own behaviour
        return f"{others} other {'behaviour' if others == 1 else 'behaviours'} toward the same person in this conversation file" if others > 0 else None
    if code == "escalation": return "The strength rises across occurrences"
    if code == "context":
        c = fac.get("context") or {}; parts = []
        if c.get("after_boundary"): parts.append("The wording came after the other person said no")
        if c.get("group"): parts.append("in a group conversation" if parts else "In a group conversation")
        return ", ".join(parts) if parts else "Directed at one other person"
    return None

def explain(flag: Mapping, audience: str, coverage: Mapping | None = None) -> dict:
    """{"headline", "drivers", "limits", "would_change"} for a flag shaped like design 5.1 (it reads flag["risk"] and flag["occurrences"]). audience is "owner" or "auditor": the same numbers and
    templates, except that the run-wide coverage sentence is for the owner only. coverage ({"messages_read", "messages_total"}, or flag["coverage"]) is optional; without it that sentence is left out.
    There is no model-written text anywhere in it."""
    if audience not in AUDIENCES: raise PtbInputError("risk_audience")
    risk = flag.get("risk") or {}; fac = risk.get("factors") or {}; occ = flag.get("occurrences") or {}
    n = _int(occ.get("count"), (fac.get("recurrence") or {}).get("n")) or 1
    e = _int(occ.get("episodes"), (fac.get("recurrence") or {}).get("episodes")) or 1
    head = ("Seen once" if n <= 1 else f"Repeated {n} times {_where(e)}") + (", after a limit was stated" if (fac.get("context") or {}).get("after_boundary") else "") + "."
    why = [t for t in (_driver_text(d, fac) for d in (risk.get("drivers") or []) if isinstance(d, Mapping)) if t]
    limits = []
    cov = coverage if coverage is not None else flag.get("coverage")
    if audience == "owner" and isinstance(cov, Mapping):
        read, total = _int(cov.get("messages_read")), _int(cov.get("messages_total"))
        if read is not None and total is not None: limits.append(f"Based on {read:,} of {total:,} messages read.")
    limits.append("Not validated.")
    delta = risk.get("next_occurrence_delta"); change = []
    if isinstance(delta, (int, float)) and not isinstance(delta, bool) and isfinite(delta):
        if delta >= 0.05: change.append(f"One more similar occurrence would add {delta:.1f} to the level value.")
        elif delta > 0: change.append("One more similar occurrence would add less than 0.1 to the level value.")
        else: change.append("One more similar occurrence would not change the level value.")
    return {"headline": head, "drivers": why, "limits": limits, "would_change": change}
