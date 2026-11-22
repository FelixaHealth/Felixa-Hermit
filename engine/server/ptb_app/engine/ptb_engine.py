"""Pre-toxic behaviour (PTB) engine, stage 2 of design 4.1: stored cue numbers go in, flags with a confidence and a 5-level risk level come out. Message by message, no text, no I/O, no clock, no randomness.

`StreamSession.push` takes one MsgRecord (ids, numbers and cue names only) and keeps a bounded state: the last RUN_EVENT_CAP messages that carry anything a spec looks at, a few small buffers of the current
episode, and per flag a handful of counters, samples and deques. `analyse_batch` IS a fold of push followed by finalize, so a stream and a batch cannot disagree (design 6.9 invariant 16); a snapshot taken
mid-stream and restored continues to the byte-identical result. Memory does not depend on the length of the stream.

The matching rules R1 to R12 of design 4.2 are cited at the code that implements them. In short: a spec completes on the message that satisfies its last step; the earlier steps are matched backwards, nearest
first, inside `within` and the window (R1, R3); the actor is the speaker of the first step, or of the step after it when the first step is the target's (a reply-type spec opens with the message it answers), and the
target follows from the episode (R2; a match made by the first speaker of an episode while nobody else has spoken waits until exactly one other person has, then its target is that person); one occurrence is (spec, actor, target, completing message) and at most
two behaviours per family survive per message (R4); the probability is reliability times the geometric mean of the step probabilities (R6); counter-evidence multiplies an occurrence's probability by
(1 - kappa) once per kind and so lowers CONFIDENCE only, never a risk input (R7); recurrent specs need min_instances occurrences close together (R8); a gap needs a later message after real silence and the end of a
stream is not a silence (R9); unread and hand-off messages match nothing and break nothing but count in distances (R10); a stated age under 18 restricts a flag (R11); `str.run` is derived here (R12).

Risk inputs (design 6.1) are counts and maxima over the flag's occurrences BEFORE counters, kept for three occurrence sets (firm, point, weak) so the interval of 6.6 is exact. Every input only grows as messages
are appended, which makes the risk value append-monotone. Nothing here keys, sums or sorts anything by person: a flag is one behaviour, by one run-local label, toward one target, in one run.

input_hash is a sha256 chain over the canonical JSON of each record (h = sha256(h + record)), not one hash of the whole list, because a sha256 state cannot be saved in a snapshot; it still depends on every
record and its order. Nothing here is validated."""
from __future__ import annotations
import hashlib, heapq, json
from collections import deque
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING, Any, Iterable, Mapping, Sequence

from . import ptb_config, ptb_confidence as cf, ptb_risk as rk
from .ptb_types import BatchResult, Coverage, FlagOut, MsgRecord, PtbInputError, RiskInputs, Spec, SpecSet, Step, StepResult

if TYPE_CHECKING:
    from .ptb_catalogue import Catalogue

__all__ = ["EngineConfig", "StreamSession", "analyse_batch", "input_hash", "canonical_json", "HANDOFF_ACTS", "SNAPSHOT_VERSION"]

SNAPSHOT_VERSION = "ptb-stream-1"; MAX_SNAPSHOT_BYTES = 2_000_000
LABEL = "Not validated. Describes this exchange only; it says nothing about a person."
ACT_P, SIG_P, RUN_P, COUNTER_P = 0.85, 0.80, 0.80, 0.50       # R6 step probabilities of an act and a signal; R12 str.run; the probability a counter message needs
HANDOFF_ACTS = frozenset({"threat", "exposure_threat", "document_hold"})      # Safety hand-off (4.10): never a token, whatever a spec says
LIMIT_ACTS = ("act:boundary_statement", "act:refusal")              # 6.1 `rs`: the target said no
RS_WINDOW = 10; BURST_CAP = 64; RECENT_CAP = 4                      # rs looks 10 messages back; burst deques hold at most 64 entries; the previous-speaker buffer is RECENT_CAP * w_max long
CUE_GROUPS = frozenset("dis ctm bla pas gui wdr pp rea exc alc ctl aut pro rep cnt".split())      # the 15 groups of design 4.3; `str.` is derived here and never taken from input
NEEDS_KNOWN = ("time", "reader")                                    # the only needs this engine can ever see met; any other need makes a spec not assessable
LO, PT, HI, ALL = 0, 1, 2, 3                                        # occurrence sets: firm, point, weak, everything admitted
BASIS_RANK = {"dyad": 0, "previous_speaker": 1, "unknown": 2}
STATUS_NAMES = ("shown", "candidate", "shadow")
INPUT_SEED = hashlib.sha256(b"ptb-input-1").digest()


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


@dataclass(frozen=True, slots=True)
class EngineConfig:
    max_flags: int = 500; max_refs: int = 12; w_max: int = 40; burst_messages: int = 10; burst_minutes: int = 1440
    count_p: float = 0.5; firm_p: float = 0.75; weak_p: float = 0.25; candidate_floor: float = 0.20

    def __post_init__(self):
        ints = (self.max_flags, self.max_refs, self.w_max, self.burst_messages, self.burst_minutes)
        ok = (all(isinstance(x, int) and not isinstance(x, bool) and x >= 1 for x in ints) and 0.0 < self.candidate_floor < 1.0
              and 0.0 < self.weak_p <= self.count_p <= self.firm_p <= 1.0 and self.candidate_floor <= self.weak_p)
        if not ok: raise PtbInputError("config")


def input_hash(records: Iterable[MsgRecord]) -> str:
    """The input hash of a record stream, without running the engine (what StreamSession computes as it goes)."""
    h = INPUT_SEED
    for r in records: h = _chain(h, r)
    return h.hex()


def _chain(h: bytes, rec: MsgRecord) -> bytes:
    item = [rec.seq, rec.ep, rec.n, rec.sp, rec.ev, rec.t, rec.status, sorted([c.cue, round(c.p * 100), c.k] for c in rec.cues), sorted(rec.acts), sorted(rec.sigs), sorted(rec.gates),
            bool(rec.group), bool(rec.minor)]
    return hashlib.sha256(h + json.dumps(item, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).digest()


def _known_cue(c: Any) -> bool:
    """A stored cue id has the shape group.name with one of the 15 groups of design 4.3. Anything else (an id from a newer vocabulary, a derived `str.` id, junk) is skipped and counted, never matched."""
    if not isinstance(c, str): return False
    g, dot, tail = c.partition(".")
    return bool(dot) and g in CUE_GROUPS and bool(tail)


# ---- compiled specs ---------------------------------------------------------------------------------------------------------------------------

class _St:
    __slots__ = ("who", "toks", "star", "none", "min_p", "within", "ge")
    def __init__(self, s: Step, sid: str):
        if s.who not in ("actor", "target", "other", "any") or not s.any and not s.none or not 0.0 <= s.min_p <= 1.0 or s.within < 1: raise PtbInputError("spec:" + sid)
        self.who = s.who; self.star = "*" in s.any; self.toks = tuple(x for x in s.any if x != "*"); self.none = tuple(s.none)
        self.min_p = float(s.min_p); self.within = int(s.within); self.ge = s.k == "ge_prev"


class _Ct:
    __slots__ = ("who", "toks", "where", "within", "kappa", "kind", "fwd")
    def __init__(self, c, sid: str):
        if c.who not in ("actor", "target", "other", "any") or c.where not in ("after_last", "between", "any_in_window") or not 0.0 < c.kappa <= 1.0 or c.within < 1 or not c.any: raise PtbInputError("spec:" + sid)
        self.who = c.who; self.toks = tuple(c.any); self.where = c.where; self.within = int(c.within); self.kappa = float(c.kappa); self.kind = str(c.kind); self.fwd = c.where != "between"


class _C:
    """One runnable spec, compiled once: steps, counters, the effective windows and the facts coverage needs."""
    __slots__ = ("i", "spec", "id", "fam", "tier", "kind", "steps", "L", "min_inst", "episode", "win", "cwin", "secs", "cin", "rel", "need_time", "dead", "tgt_req", "gap", "status", "minimum", "fwd", "show", "sev")
    def __init__(self, i: int, spec: Spec, cat: "Catalogue", cfg: EngineConfig):
        sid = spec.id
        try: beh = cat.get(sid)
        except KeyError: raise PtbInputError("spec_unknown:" + sid) from None
        self.i = i; self.spec = spec; self.id = sid; self.fam = spec.family; self.tier = spec.tier; self.kind = spec.kind; self.status = spec.status
        self.steps = tuple(_St(s, sid) for s in spec.steps); self.L = len(self.steps) - 1
        if self.L < 0 or spec.kind not in ("single", "sequence", "recurrent", "gap") or spec.scope not in ("episode", "run") or not 0.0 <= spec.reliability <= 1.0: raise PtbInputError("spec:" + sid)
        self.min_inst = max(1, int(spec.min_instances)); self.episode = spec.scope != "run"
        self.cwin = max(1, int(spec.window_messages)); self.win = min(self.cwin, cfg.w_max) if self.episode else self.cwin       # look-back is bounded by w_max inside an episode (state bound)
        self.secs = float(spec.window_minutes) * 60.0 if spec.window_minutes else None
        self.cin = tuple(_Ct(c, sid) for c in spec.counters); self.rel = float(spec.reliability)
        self.need_time = "time" in spec.needs; self.dead = any(n not in NEEDS_KNOWN for n in spec.needs); self.tgt_req = bool(spec.target_required)
        self.gap = float(spec.gap_minutes) * 60.0 if spec.kind == "gap" and spec.gap_minutes else None
        if spec.kind == "gap" and self.gap is None: raise PtbInputError("spec:" + sid)
        self.minimum = beh.min_messages; self.sev = beh.severity_class
        self.fwd = max((c.within for c in self.cin if c.fwd), default=0); self.show = cf.show_threshold(spec.tier)


def _tm(st: _St, e: "_E") -> tuple[float, int, str] | None:
    """(p, strength, token) of the best token of message `e` that satisfies step `st`, or None. A `none` token at or above the step's min_p vetoes the step."""
    tk = e.toks
    for x in st.none:
        t = tk.get(x)
        if t is not None and t[0] >= st.min_p: return None
    best = None
    for x in st.toks:
        t = tk.get(x)
        if t is not None and t[0] >= st.min_p and (best is None or (t[0], t[1]) > (best[0], best[1])): best = (t[0], t[1], x)       # ties keep the first alternative the spec lists
    if best is None and st.star: return (1.0, 0, "*")
    return best


def _role(who: str, s: str, x: str, t: str | None) -> bool:
    if who == "actor": return s == x
    if who == "target": return t is not None and s == t
    if who == "other": return s != x
    return True


# ---- state objects ----------------------------------------------------------------------------------------------------------------------------

class _E:
    """One stored message: position, who, when and the tokens (cue ids, act:..., sig:...) that some spec looks at, each as (p, strength)."""
    __slots__ = ("pos", "ep", "n", "sp", "ev", "t", "toks", "grp", "minor", "used", "tg")
    def __init__(self, rec: MsgRecord, toks: dict, grp: bool, tg: tuple | None = None):
        self.pos = rec.seq; self.ep = rec.ep; self.n = rec.n; self.sp = rec.sp; self.ev = rec.ev; self.t = rec.t; self.toks = toks; self.grp = grp; self.minor = bool(rec.minor); self.used = None; self.tg = tg

    def dump(self) -> list:
        return [self.pos, self.ep, self.n, self.sp, self.ev, self.t, [[k, v[0], v[1]] for k, v in self.toks.items()], self.grp, self.minor, sorted(self.used) if self.used else [], self.tg]

    @classmethod
    def load(cls, d: list) -> "_E":
        e = cls.__new__(cls)
        e.pos, e.ep, e.n, e.sp, e.ev, e.t = d[0], d[1], d[2], d[3], d[4], d[5]; e.toks = {k: (p, s) for k, p, s in d[6]}; e.grp = d[7]; e.minor = d[8]; e.used = set(d[9]) if d[9] else None; e.tg = tuple(d[10]) if d[10] is not None else None
        return e


class _O:
    """One occurrence: (spec, actor, target, completing message) with its probability before and after counters, its steps and the facts the risk inputs need."""
    __slots__ = ("id", "si", "actor", "target", "basis", "c", "ep", "n", "ev", "t", "p0", "pa", "k", "kinds", "lu", "fro", "adm", "ord", "steps", "crefs", "first", "fepn", "minor", "rs", "aud", "am")
    FIELDS = ("id", "actor", "target", "basis", "c", "ep", "n", "ev", "t", "p0", "pa", "k", "kinds", "lu", "fro", "adm", "ord", "steps", "crefs", "first", "fepn", "minor", "rs", "aud", "am")

    def dump(self) -> list:
        return [getattr(self, f) for f in self.FIELDS]

    @classmethod
    def load(cls, d: list, si: int) -> "_O":
        o = cls.__new__(cls); o.si = si
        for f, v in zip(cls.FIELDS, d): setattr(o, f, v)
        o.crefs = [tuple(x) for x in o.crefs]
        return o


class _Agg:
    """Counts and maxima over the admitted occurrences whose probability before counters is at least `thr` (design 6.1). Every figure only grows."""
    __slots__ = ("thr", "n", "e", "lep", "km", "kt", "mdq", "mep", "tdq", "mn", "rise", "rs", "aud", "fpos", "fepn", "lpos", "lepn", "lt")
    def __init__(self, thr: float):
        self.thr = thr; self.n = self.e = self.km = self.kt = self.rise = 0; self.lep = self.mep = self.mn = self.fpos = self.fepn = self.lpos = self.lepn = self.lt = None
        self.mdq: deque = deque(maxlen=BURST_CAP); self.tdq: deque = deque(maxlen=BURST_CAP); self.rs = self.aud = False

    def add(self, o: _O, burst_m: int, burst_s: float) -> None:
        self.n += 1
        if o.ep != self.lep: self.e += 1; self.lep = o.ep                                   # episodes only ever advance
        if o.ep != self.mep: self.mdq.clear(); self.mep = o.ep                              # k_msg: inside one episode, 10 consecutive messages of the actor
        d = self.mdq; d.append(o.am)
        while d[0] <= o.am - burst_m: d.popleft()
        if len(d) > self.km: self.km = len(d)
        if o.t is not None:                                                                 # k_time: inside 24 hours, only occurrences with a time
            d = self.tdq; d.append(o.t)
            while o.t - d[0] > burst_s: d.popleft()
            if len(d) > self.kt: self.kt = len(d)
        if self.mn is not None and o.k - self.mn > self.rise: self.rise = o.k - self.mn     # rise: max over i < j of strength_j - strength_i
        if self.mn is None or o.k < self.mn: self.mn = o.k
        self.rs = self.rs or o.rs; self.aud = self.aud or o.aud
        if self.fpos is None or o.first < self.fpos: self.fpos, self.fepn = o.first, o.fepn
        self.lpos, self.lepn, self.lt = o.c, (o.ep, o.n), o.t

    def dump(self) -> dict:
        return {"thr": self.thr, "n": self.n, "e": self.e, "lep": self.lep, "km": self.km, "kt": self.kt, "mdq": list(self.mdq), "mep": self.mep, "tdq": list(self.tdq), "mn": self.mn, "rise": self.rise,
                "rs": self.rs, "aud": self.aud, "fpos": self.fpos, "fepn": self.fepn, "lpos": self.lpos, "lepn": self.lepn, "lt": self.lt}

    @classmethod
    def load(cls, d: dict) -> "_Agg":
        a = cls(d["thr"])
        for k in ("n", "e", "lep", "km", "kt", "mep", "mn", "rise", "rs", "aud", "fpos", "fepn", "lpos", "lepn", "lt"): setattr(a, k, d[k])
        a.mdq.extend(d["mdq"]); a.tdq.extend(d["tdq"])
        return a


class _Pair:
    """What one (actor, target) pair has shown in this run, per occurrence set: the behaviours and families (breadth), and the flags to refresh when that grows."""
    __slots__ = ("b", "f", "fl")
    def __init__(self): self.b = [set(), set(), set()]; self.f = [set(), set(), set()]; self.fl: list = []


class _F:
    """One flag's running state: bounded whatever the length of the stream."""
    __slots__ = ("id", "si", "actor", "target", "basis", "key", "est", "recent", "nord", "fro", "live", "aggs", "ear", "lat", "top", "best", "crefs", "raised", "restricted", "rev", "mt", "shared", "st", "lvl", "cr")


class _Cand:
    __slots__ = ("cs", "x", "t", "basis", "steps", "p0", "k", "first", "fepn", "minor", "rs", "aud", "am")
    def __init__(self, cs, x, t, basis, steps, p0, k, first, fepn, minor, rs=None, aud=None, am=None):
        self.cs = cs; self.x = x; self.t = t; self.basis = basis; self.steps = steps; self.p0 = p0; self.k = k; self.first = first; self.fepn = fepn; self.minor = minor
        self.rs = rs; self.aud = aud; self.am = am


def _flag_key(bid: str, actor: str, target: str | None) -> str:
    return hashlib.sha256(f"{bid}|{actor}|{target if target is not None else 'GRP'}".encode("utf-8")).hexdigest()[:12]


def _step_rec(i: int, e: _E, m: tuple[float, int, str]) -> tuple:
    return (i, e.pos, e.ep, e.n, e.ev, m[1], None if m[2] == "*" else m[2], round(m[0], 3))


# ---- the session ------------------------------------------------------------------------------------------------------------------------------

class StreamSession:
    """One run, one conversation or one live stream, pushed message by message. Public: push, flags, coverage, finalize, snapshot/restore, plus the read-only helpers last_seq, last_ep, input_hash, stats,
    revision, missing_needs and versions_hash. It holds no text, does no I/O and keeps a state whose size does not depend on how many messages went through."""
    def __init__(self, specs: SpecSet, catalogue: "Catalogue", cfg: EngineConfig | None = None, calibrator: "cf.Calibrator | None" = None):
        self._specs = specs; self._cat = catalogue; self._cfg = cfg or EngineConfig(); self._cal = calibrator
        c = self._cfg; self._thr = (c.firm_p, c.count_p, c.weak_p, 0.0); self._burst_s = c.burst_minutes * 60.0
        self._cs = tuple(_C(i, s, catalogue, c) for i, s in enumerate(sorted(specs.runnable(), key=lambda s: s.id)))
        self._ix = {cs.id: cs.i for cs in self._cs}
        if len(self._ix) != len(self._cs): raise PtbInputError("spec_duplicate")
        self._index()
        # stream state
        self._ep: int | None = None; self._eps = 0; self._last_seq: int | None = None; self._pos = 0; self._count = self._ok = self._unread = self._hand = self._llm = self._okt = self._unk = self._trunc = 0
        self._people: set[str] = set(); self._last_t: float | None = None; self._ih = INPUT_SEED
        self._spk: dict[str, int] = {}; self._am: dict[str, int] = {}; self._grp = False; self._recent: deque = deque(maxlen=RECENT_CAP * c.w_max); self._run_sp: str | None = None; self._run_n = 0
        self._evs: deque = deque(); self._epos: dict[int, _E] = {}; self._pend: dict[int, list[int]] = {}
        self._oid = 0; self._nf = 0; self._flags: dict[tuple, _F] = {}; self._fl: dict[int, _F] = {}; self._kf: dict[str, _F] = {}; self._pairs: dict[tuple, _Pair] = {}
        self._live: dict[int, _O] = {}; self._lbs: dict[int, dict[int, _O]] = {}; self._heap: list = []; self._gaps: dict[tuple, dict] = {}; self._dirty: set[int] = set(); self._kc: dict[Any, bool] = {}

    # -- setup ---------------------------------------------------------------------------------------------------------------------------------

    def _index(self) -> None:
        """Which tokens matter, which spec a token can complete, which counters a token can be, and which specs subsume which."""
        rel: set[str] = set(LIMIT_ACTS); self._last: dict[str, list[int]] = {}; self._stars: list[int] = []; self._cidx: dict[str, list[tuple[int, int]]] = {}
        for cs in self._cs:
            for st in cs.steps: rel.update(st.toks); rel.update(st.none)
            for ct in cs.cin: rel.update(ct.toks)
            if cs.dead: continue
            last = cs.steps[cs.L]
            for t in last.toks: self._last.setdefault(t, []).append(cs.i)
            if last.star: self._stars.append(cs.i)
            for ci, ct in enumerate(cs.cin):
                if ct.fwd:
                    for t in ct.toks: self._cidx.setdefault(t, []).append((cs.i, ci))
        self._rel = rel
        self._ra = {t[4:]: t for t in rel if t.startswith("act:") and t[4:] not in HANDOFF_ACTS}; self._rg = {t[4:]: t for t in rel if t.startswith("sig:")}
        self._has_run = any(not cs.episode for cs in self._cs if not cs.dead)
        self._runsrc = "str.run" in rel; self._star = bool(self._stars) or any(st.star for cs in self._cs if not cs.dead for st in cs.steps)
        self._sub_of: dict[int, list[int]] = {}
        for cs in self._cs:
            for y in cs.spec.subsumes:
                j = self._ix.get(y)
                if j is not None and j != cs.i: self._sub_of.setdefault(j, []).append(cs.i)
        self._sub_by: dict[int, list[int]] = {}
        for j, xs in self._sub_of.items():
            for x in xs: self._sub_by.setdefault(x, []).append(j)
        self._sub_on = set(self._sub_of) | set(self._sub_by)

    def _versions(self) -> dict[str, str]:
        return {"engine": ptb_config.ENGINE_VERSION, "catalogue": self._cat.version, "specs": self._specs.version, "cues": ptb_config.CUE_VERSION, "risk": ptb_config.RISK_VERSION, "conf": ptb_config.CONF_VERSION,
                "calibration": self._cal.version if self._cal is not None else "prior-0"}

    def versions_hash(self, extra: Mapping[str, str] | None = None) -> str:
        """sha256 of the engine's versions, the pins of the spec set and the catalogue, the configuration, and `extra` (the store adds reader versions, model tags and the prompt hash seen in the rows)."""
        body = {"versions": self._versions(), "specs_sha256": self._specs.sha256, "catalogue_sha256": self._cat.sha256, "config": asdict(self._cfg), "extra": dict(extra or {})}
        return hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()

    # -- properties for callers that continue a stream ------------------------------------------------------------------------------------------

    @property
    def last_seq(self) -> int | None: return self._last_seq
    @property
    def last_ep(self) -> int | None: return self._ep
    @property
    def input_hash(self) -> str: return self._ih.hex()

    def stats(self) -> dict[str, int]:
        """Engine counters that Coverage has no field for: cue ids skipped as unknown, flags currently below the candidate floor, occurrences found."""
        return {"unknown_cues": self._unk, "below_floor": sum(1 for f in self._flags.values() if f.est and f.st is None), "occurrences": self._oid}

    def revision(self, flag_key: str) -> int:
        """How many times a flag has changed (an occurrence joined or a counter applied) since the session began; 0 for an unknown key. A flag keeps its key for the life of the session (design 5.3 rule 8)."""
        f = self._kf.get(flag_key)
        return f.rev if f is not None else 0

    # -- push ----------------------------------------------------------------------------------------------------------------------------------

    def _check(self, rec: Any) -> None:
        if not isinstance(rec, MsgRecord): raise PtbInputError("record")
        for name, v, lo in (("seq", rec.seq, 0), ("ep", rec.ep, 0), ("n", rec.n, 1)):
            if isinstance(v, bool) or not isinstance(v, int) or v < lo: raise PtbInputError(name)
        if self._last_seq is not None and rec.seq <= self._last_seq: raise PtbInputError("seq")
        if self._ep is not None and rec.ep < self._ep: raise PtbInputError("episode")
        if not isinstance(rec.sp, str) or not rec.sp: raise PtbInputError("speaker")
        if rec.status not in ("ok", "unread", "handoff"): raise PtbInputError("status")
        t = rec.t
        if t is not None and (isinstance(t, bool) or not isinstance(t, (int, float)) or t != t or t in (float("inf"), float("-inf"))): raise PtbInputError("time")
        for h in rec.cues:
            try: good = isinstance(h.cue, str) and 0.0 <= h.p <= 1.0 and h.k in (1, 2, 3)
            except (AttributeError, TypeError): good = False
            if not good: raise PtbInputError("cue")

    def _episode(self, ep: int) -> None:
        if self._ep is not None:                                    # a new episode: episode-scoped windows reset, aggregates persist (design 2.8)
            for o in [o for o in self._live.values() if self._cs[o.si].episode]: self._freeze(o)
            for k in [k for k in self._gaps if self._cs[k[0]].episode]: del self._gaps[k]
        self._ep = ep; self._eps += 1; self._spk = {}; self._am = {}; self._grp = False; self._recent.clear(); self._run_sp = None; self._run_n = 0; self._pend = {}

    def _tokens(self, rec: MsgRecord) -> tuple[dict, bool]:
        toks: dict[str, tuple[float, int]] = {}; llm = False; kc = self._kc
        for h in rec.cues:
            c = h.cue; ok = kc.get(c)
            if ok is None:
                if len(kc) > 4096: kc.clear()
                ok = kc[c] = _known_cue(c)
            if not ok: self._unk += 1; continue                     # an unknown cue id is skipped and counted
            if h.src != "r": llm = True
            if c in self._rel:
                old = toks.get(c)
                if old is None or (h.p, h.k) > old: toks[c] = (h.p, h.k)
        for a in rec.acts:
            t = self._ra.get(a)
            if t is not None: toks[t] = (ACT_P, 2)                  # R6: an act step is 0.85; R5: an act counts as strength 2
        for s in rec.sigs:
            t = self._rg.get(s)
            if t is not None: toks[t] = (SIG_P, 2)
        return toks, llm

    def push(self, rec: MsgRecord) -> StepResult:
        self._check(rec)
        pos, sp = rec.seq, rec.sp
        if self._ep is None or rec.ep != self._ep: self._episode(rec.ep)
        self._ih = _chain(self._ih, rec)
        self._last_seq = self._pos = pos; self._count += 1; self._people.add(sp)
        if rec.t is not None: self._last_t = rec.t
        self._spk[sp] = pos
        if rec.group or len(self._spk) >= 3: self._grp = True
        self._am[sp] = self._am.get(sp, 0) + 1; self._recent.append((pos, sp))
        if sp == self._run_sp: self._run_n += 1
        else: self._run_sp, self._run_n = sp, 1
        h = self._heap
        while h and h[0][0] < pos:                                  # a counter window that has closed: the occurrence is final
            _lu, oid = heapq.heappop(h); o = self._live.get(oid)
            if o is not None: self._freeze(o)
        if rec.status != "ok":                                      # R10: unread and hand-off messages match nothing and break no chain, but they count in distances and in who spoke
            if rec.status == "unread": self._unread += 1
            else: self._hand += 1
            if self._gaps: self._gap_cancel(sp)
            return StepResult(seq=pos, new=(), changed=(), withdrawn=(), handoff=rec.status == "handoff", unread=rec.status == "unread")
        self._ok += 1
        if rec.t is not None: self._okt += 1
        toks, llm = self._tokens(rec)
        if llm: self._llm += 1
        if self._runsrc and self._run_n >= 3: toks["str.run"] = (RUN_P, 1 if self._run_n < 5 else 2 if self._run_n < 8 else 3)       # R12
        e = _E(rec, toks, self._grp, self._tg_here(sp) if self._has_run and (toks or self._star) else None)
        if toks: self._forward(e)
        if toks or self._star:
            evs = self._evs; evs.append(e); self._epos[pos] = e
            if len(evs) > ptb_config.RUN_EVENT_CAP: self._pend.pop(evs[0].pos, None); del self._epos[evs.popleft().pos]
        if self._pend and (self._grp or len(self._spk) == 2): self._resolve_pending()
        cands: list[_Cand] = []; anchors: list[_Cand] = []
        if self._gaps: self._gap_done(e, cands)
        if self._gaps: self._gap_cancel(sp)
        hit: set[int] = set(self._stars)
        for t in toks: hit.update(self._last.get(t, ()))
        for si in sorted(hit):
            cs = self._cs[si]
            self._match_spec(cs, e, anchors if cs.kind == "gap" else cands)
        for a in anchors: self._gap_arm(a, e)
        for c in self._select(cands): self._admit(self._make(c, e), e)
        return self._settle(e)

    def _tg_here(self, sp: str) -> tuple[str | None, str]:
        """R2 as it stands at the message just pushed, were its speaker to start a behaviour here. Kept on stored messages so that a run-scoped match that began in an earlier episode can still name its target."""
        if self._grp:
            for pos, s in reversed(self._recent):
                if pos < self._pos and s != sp: return s, "previous_speaker"
            return None, "unknown"
        if sp in self._spk and len(self._spk) == 2: return next(s for s in self._spk if s != sp), "dyad"
        return None, "unknown"

    # -- matching: R1 to R3 --------------------------------------------------------------------------------------------------------------------

    def _match_spec(self, cs: _C, m: _E, out: list) -> None:
        steps, L = cs.steps, cs.L
        tl = _tm(steps[L], m)
        if tl is None: return
        if L == 0 or steps[L].who == "actor": cands: tuple = (m.sp,)
        else:                                                       # R1: the last step is not the actor's: try each speaker present in the window as the actor
            lim = m.pos - cs.win; seen: dict[str, None] = {}; w = steps[L].who
            for e in reversed(self._evs):
                if e.pos >= m.pos: continue
                if e.pos < lim or (cs.episode and e.ep != m.ep): break
                if e.sp != m.sp or w == "any": seen.setdefault(e.sp)
            if w == "any": seen.setdefault(m.sp)
            cands = tuple(seen)
        for x in cands:
            c = self._match(cs, m, tl, x)
            if c is not None: out.append(c)

    def _match(self, cs: _C, m: _E, tl: tuple, x: str) -> _Cand | None:
        steps, L = cs.steps, cs.L; sel: list = [None] * (L + 1); sel[L] = (m, tl); tgt = None
        if L > 0:
            w = steps[L].who
            if w == "actor" and m.sp != x or w in ("target", "other") and m.sp == x: return None
            if w == "target": tgt = m.sp
        prev = m; lim = m.pos - cs.win
        for i in range(L - 1, -1, -1):                              # R1: nearest preceding message that fits, inside `within` of the next step and inside the window (R3)
            st, nxt = steps[i], steps[i + 1]; who = st.who; lo = max(prev.pos - nxt.within, lim); found = None
            for e in reversed(self._evs):
                if e.pos >= prev.pos: continue
                if e.pos < lo or (cs.episode and e.ep != m.ep): break
                s = e.sp
                if who == "actor":
                    if s != x: continue
                elif who == "target":
                    if s == x or (tgt is not None and s != tgt): continue
                elif who == "other" and s == x: continue
                r = _tm(st, e)
                if r is None or (nxt.ge and r[1] > sel[i + 1][1][1]): continue          # k "ge_prev": the later step is at least as strong
                if cs.secs is not None and e.t is not None and m.t is not None and m.t - e.t > cs.secs: continue
                found = (e, r); break
            if found is None: return None
            sel[i] = found
            if who == "target" and tgt is None: tgt = found[0].sp
            prev = found[0]
        if cs.need_time and any(e.t is None for e, _r in sel): return None
        first = sel[0][0]
        if steps[0].who == "target" and tgt is not None: t, basis = tgt, ("previous_speaker" if self._grp else "dyad")      # the first step is the answered message of the target: the target is its speaker
        else: t, basis = self._target(x, first, m, tgt)
        if basis is None or (t is None and cs.tgt_req):
            if basis == "unknown" and t is None and cs.kind != "gap" and not self._grp and len(self._spk) == 1 and m.pos == self._pos: self._pend.setdefault(m.pos, []).append(cs.i)      # R2: only the actor has spoken so far, so the target is not known yet
            return None
        p0 = round(cf.occurrence_probability([r[0] for _e, r in sel], cs.rel), 6)
        if p0 < self._cfg.candidate_floor: return None
        steps_rec = tuple(_step_rec(i, e, r) for i, (e, r) in enumerate(sel))
        return _Cand(cs, x, t, basis, steps_rec, p0, max(1, max(r[1] for _e, r in sel)), first.pos, (first.ep, first.n), any(e.minor for e, _r in sel))

    def _resolve_pending(self) -> None:
        """R2 for the first messages of an episode. A message by the first speaker could not name its target while nobody else had spoken, so its matches were set aside; once exactly one other person has
        spoken (a dyad) they are matched again, in message order, with the target now known. In a group the first message keeps no target, as R2 says, and the set-aside matches are dropped."""
        pend, self._pend = self._pend, {}
        if self._grp: return
        for pos in sorted(pend):
            e0 = self._epos.get(pos)
            if e0 is None or e0.ep != self._ep: continue
            cands: list[_Cand] = []
            for si in sorted(set(pend[pos])): self._match_spec(self._cs[si], e0, cands)
            for c in self._select(cands):
                o = self._make(c, e0); self._admit(o, e0); cs = self._cs[o.si]
                for ct in cs.cin:                                   # R7, the forward counters of messages that arrived between the occurrence and now
                    if not ct.fwd: continue
                    for e in self._evs:
                        if e.pos <= o.c: continue
                        if e.pos - o.c > ct.within or (cs.episode and e.ep != o.ep): break
                        if self._ctr_hit(ct, e, o): self._counter(o, ct, e)

    def _target(self, x: str, first: _E, m: _E, bound: str | None) -> tuple[str | None, str | None]:
        """R2. (target, basis), or (None, None) when the steps and the episode disagree about who the target is."""
        if first.ep != m.ep and first.tg is not None:               # a run-scoped match that began in an earlier episode: the target as it was at its first step
            t, basis = first.tg
            if bound is not None and t is not None and bound != t: return None, None
            return (t, basis) if t is not None or bound is None else (bound, "dyad")
        if self._grp:                                               # a group: the speaker of the nearest message before the first step that is not the actor
            prev = None
            if first.ep == m.ep:
                for pos, s in reversed(self._recent):
                    if pos < first.pos and s != x: prev = s; break
            if bound is not None and bound != prev: return None, None
            return (prev, "previous_speaker") if prev is not None else (None, "unknown")
        if x in self._spk and len(self._spk) == 2:                  # a two-person episode: the other speaker
            other = next(s for s in self._spk if s != x)
            return (other, "dyad") if bound is None or bound == other else (None, None)
        if bound is not None: return bound, "dyad"
        return None, "unknown"

    # -- R4, R5 to R7: occurrences, counters -------------------------------------------------------------------------------------------------

    def _select(self, cands: list[_Cand]) -> list[_Cand]:
        """R4: per message at most the top two behaviours per family by probability keep their occurrences."""
        if len(cands) < 3: return cands
        by: dict[str, dict[str, list[_Cand]]] = {}
        for c in cands: by.setdefault(c.cs.fam, {}).setdefault(c.cs.id, []).append(c)
        keep: set[str] = set()
        for beh in by.values():
            keep.update(sorted(beh, key=lambda b: (-max(c.p0 for c in beh[b]), b))[:2])
        return [c for c in cands if c.cs.id in keep]

    def _make(self, c: _Cand, m: _E) -> _O:
        cs = c.cs
        if c.rs is None:                                            # 6.1 rs: the target's boundary or refusal within 10 messages before this occurrence, same episode
            rs = False
            if c.t is not None:
                lo = m.pos - RS_WINDOW
                for e in reversed(self._evs):
                    if e.pos >= m.pos: continue
                    if e.pos < lo or e.ep != m.ep: break
                    if e.sp == c.t and ("act:boundary_statement" in e.toks or "act:refusal" in e.toks): rs = True; break
            c.rs = rs; c.aud = bool(self._grp and c.t is not None); c.am = self._am.get(c.x, 0)
        o = _O(); o.id = self._oid; self._oid += 1; o.si = cs.i; o.actor = c.x; o.target = c.t; o.basis = c.basis; o.c = m.pos; o.ep = m.ep; o.n = m.n; o.ev = m.ev; o.t = m.t
        o.p0 = o.pa = c.p0; o.k = c.k; o.kinds = {}; o.lu = 0; o.fro = True; o.adm = False; o.ord = 0; o.steps = c.steps; o.crefs = []; o.first = c.first; o.fepn = c.fepn; o.minor = c.minor
        o.rs = c.rs; o.aud = c.aud; o.am = c.am
        for ct in cs.cin:                                           # R7, the parts of a counter that look back: "between" the steps, and the earlier half of "any_in_window"
            if ct.where == "after_last": continue
            lo = o.first if ct.where == "between" else o.c - ct.within
            for e in reversed(self._evs):
                if e.pos > o.c: continue
                if e.pos < lo or (cs.episode and e.ep != o.ep): break
                if self._ctr_hit(ct, e, o): self._counter(o, ct, e); break
        if cs.fwd:                                                  # the forward part of a counter keeps the occurrence open until its window closes
            o.lu = o.c + cs.fwd; o.fro = False; self._live[o.id] = o; self._lbs.setdefault(cs.i, {})[o.id] = o; heapq.heappush(self._heap, (o.lu, o.id))
        return o

    @staticmethod
    def _ctr_hit(ct: _Ct, e: _E, o: _O) -> bool:
        if not _role(ct.who, e.sp, o.actor, o.target): return False
        for x in ct.toks:
            t = e.toks.get(x)
            if t is not None and t[0] >= COUNTER_P: return True
        return False

    def _counter(self, o: _O, ct: _Ct, e: _E) -> None:
        """R7: once per counter kind the occurrence's probability is multiplied by (1 - kappa); a repeat of the kind with a smaller or equal kappa changes nothing."""
        old = o.kinds.get(ct.kind)
        if old is not None and old >= ct.kappa: return
        o.kinds[ct.kind] = ct.kappa; o.pa = round(cf.apply_counters(o.p0, list(o.kinds.values())), 6)
        ref = (e.ep, e.n, e.ev, ct.kind, ct.kappa)
        if o.adm:
            f = self._flags[(o.si, o.actor, o.target)]; f.crefs.append(ref + (o.ord,)); f.rev += 1; self._dirty.add(f.id)
        else: o.crefs.append(ref)

    def _forward(self, e: _E) -> None:
        """R7, the parts of a counter that look forward: a later message that fits `after_last` or the later half of `any_in_window` lowers the confidence of the open occurrences it applies to."""
        keys: set[tuple[int, int]] = set()
        for t in e.toks: keys.update(self._cidx.get(t, ()))
        for si, ci in sorted(keys):
            cs = self._cs[si]; ct = cs.cin[ci]; live = self._lbs.get(si)
            if not live: continue
            for o in list(live.values()):
                if e.pos <= o.c or e.pos - o.c > ct.within or (cs.episode and e.ep != o.ep): continue
                if self._ctr_hit(ct, e, o): self._counter(o, ct, e)

    def _freeze(self, o: _O) -> None:
        if o.fro: return
        o.fro = True; self._live.pop(o.id, None); d = self._lbs.get(o.si)
        if d is not None: d.pop(o.id, None)
        if o.adm:
            f = self._flags[(o.si, o.actor, o.target)]; f.live.remove(o); f.fro.append(o.pa); f.fro.sort(reverse=True); del f.fro[5:]       # only the five strongest can ever count (4.3)

    def _drop(self, o: _O) -> None:
        """A pending occurrence that was pushed out of the cluster buffer: it can never join a flag, so nothing needs to watch it any more."""
        o.fro = True; self._live.pop(o.id, None); d = self._lbs.get(o.si)
        if d is not None: d.pop(o.id, None)

    # -- flags -----------------------------------------------------------------------------------------------------------------------------------

    def _new_flag(self, fk: tuple, cs: _C) -> _F:
        f = _F(); f.id = self._nf; self._nf += 1; f.si = cs.i; f.actor = fk[1]; f.target = fk[2]; f.basis = "unknown"; f.key = _flag_key(cs.id, fk[1], fk[2]); f.est = False
        f.recent = deque(maxlen=cs.min_inst); f.nord = 0; f.fro = []; f.live = []; f.aggs = [_Agg(x) for x in self._thr]; f.ear = []; f.lat = deque(maxlen=3); f.top = []; f.best = None
        f.crefs = deque(maxlen=self._cfg.max_refs); f.raised = None; f.restricted = False; f.rev = 0; f.mt = 0; f.shared = {}; f.st = None; f.lvl = 0; f.cr = None
        self._flags[fk] = f; self._fl[f.id] = f; self._kf[f.key] = f
        pr = self._pairs.get((f.actor, f.target))
        if pr is None: pr = self._pairs[(f.actor, f.target)] = _Pair()
        pr.fl.append(f)
        return f

    def _admit(self, o: _O, m: _E) -> None:
        cs = self._cs[o.si]; fk = (o.si, o.actor, o.target); f = self._flags.get(fk)
        if f is None: f = self._new_flag(fk, cs)
        if f.est or cs.min_inst <= 1: f.est = True; self._join(f, o); return
        r = f.recent                                                # R8: the flag exists once min_instances occurrences fall inside the window of each other; later ones join it
        if len(r) == r.maxlen: self._drop(r[0])
        r.append(o)
        if len(r) >= cs.min_inst:
            a, b = r[0], r[-1]
            if b.c - a.c <= cs.cwin and (cs.secs is None or a.t is None or b.t is None or b.t - a.t <= cs.secs):
                f.est = True
                for p in list(r): self._join(f, p)
                r.clear()

    def _join(self, f: _F, o: _O) -> None:
        cs = self._cs[o.si]; o.adm = True; f.nord += 1; o.ord = f.nord; f.rev += 1; self._dirty.add(f.id)
        for ref in o.crefs: f.crefs.append(ref + (o.ord,))
        o.crefs = []
        if o.fro: f.fro.append(o.pa); f.fro.sort(reverse=True); del f.fro[5:]
        else: f.live.append(o)
        bm = self._cfg.burst_messages
        for a in f.aggs:
            if o.p0 >= a.thr: a.add(o, bm, self._burst_s)
        pr = self._pairs[(f.actor, f.target)]; grew = False
        for i in (LO, PT, HI):
            if o.p0 >= self._thr[i]:
                if cs.id not in pr.b[i]: pr.b[i].add(cs.id); grew = True
                if cs.fam not in pr.f[i]: pr.f[i].add(cs.fam); grew = True
        if grew:
            for g in pr.fl: self._dirty.add(g.id)                   # breadth is shared by every flag of the pair
        if BASIS_RANK[o.basis] < BASIS_RANK[f.basis]: f.basis = o.basis
        if o.minor: f.restricted = True
        rec = (o.ord, o.p0, o.k, o.steps)
        if o.p0 >= self._thr[PT]:                                   # samples for the refs of 5.2: the earliest 3, the strongest 3 and the latest 3 qualifying occurrences
            if len(f.ear) < 3: f.ear.append(rec)
            f.lat.append(rec); f.top.append(((-o.p0, -o.k, o.ord), rec)); f.top.sort(key=lambda x: x[0]); del f.top[3:]
        key = (-o.p0, -o.k, o.ord)
        if f.best is None or key < f.best[0]: f.best = (key, rec)
        if cs.i in self._sub_on: self._share(f, o, cs)

    def _share(self, f: _F, o: _O, cs: _C) -> None:
        """Subsumption bookkeeping (5.3 rule 2): for each message of this occurrence that this flag has not used before, count it, and count it as shared with the flag that subsumes (or is subsumed by) this one."""
        xs = self._sub_of.get(cs.i, ()); ys = self._sub_by.get(cs.i, ())
        for s in o.steps:
            e = self._epos.get(s[1])
            if e is None: continue
            if e.used is None: e.used = set()
            if f.id in e.used: continue
            e.used.add(f.id); f.mt += 1
            for xi in xs:
                fx = self._flags.get((xi, f.actor, f.target))
                if fx is not None and fx.id in e.used: f.shared[fx.id] = f.shared.get(fx.id, 0) + 1
            for yi in ys:
                fy = self._flags.get((yi, f.actor, f.target))
                if fy is not None and fy.id in e.used: fy.shared[f.id] = fy.shared.get(f.id, 0) + 1

    # -- status and step result ----------------------------------------------------------------------------------------------------------------

    def _eval(self, f: _F, m: _E) -> None:
        cs = self._cs[f.si]; fl = self._cfg.candidate_floor
        cr = f.cr = cf.flag_confidence(f.fro + [o.pa for o in f.live], cs.tier, self._cal)
        shown = cr.value >= cs.show and f.aggs[PT].n >= cs.min_inst         # 4.3: shown needs confidence at the threshold and min_instances qualifying occurrences
        if shown and f.raised is None: f.raised = (m.pos, m.ep, m.n)         # the first message at which the flag would be shown: exchanges-to-flag counts to here
        if cs.status == "active": f.st = "shown" if shown else "candidate" if cr.value >= fl else None
        else: f.st = "shadow" if cr.value >= fl else None

    def _settle(self, m: _E) -> StepResult:
        if not self._dirty: return StepResult(seq=m.pos, new=(), changed=(), withdrawn=(), handoff=False, unread=False)
        new, chg, wd = [], [], []
        for fid in sorted(self._dirty):
            f = self._fl[fid]
            if not f.est: continue
            prev, plv = f.st, f.lvl
            self._eval(f, m)
            if f.st == "shown":
                f.lvl = rk.assess(self._inp(f, PT)).level
                if prev != "shown": new.append(f.key)
                elif f.lvl != plv: chg.append((f.key, plv, f.lvl))
            elif prev is not None and f.st is None: wd.append(f.key)
        self._dirty.clear()
        return StepResult(seq=m.pos, new=tuple(new), changed=tuple(chg), withdrawn=tuple(wd), handoff=False, unread=False)

    def _inp(self, f: _F, idx: int) -> RiskInputs:
        """The risk inputs of design 6.1 for one occurrence set. A flag with no occurrence in the set uses the smallest valid inputs (one occurrence, no context), which every non-empty set is at least as large as."""
        a = f.aggs[idx]; cs = self._cs[f.si]; pr = self._pairs[(f.actor, f.target)]; bs, fs = pr.b[idx], pr.f[idx]
        if a.n: n, e, k, rise, rs, aud, b, ff = a.n, a.e, max(a.km, a.kt), min(2, max(0, a.rise)), a.rs, a.aud, len(bs), len(fs)
        else: n = e = k = 1; rise = 0; rs = aud = False; b = len(bs) + (cs.id not in bs); ff = len(fs) + (cs.fam not in fs)
        return RiskInputs(sev=cs.sev, n=n, e=e, k=k, b=b, f=ff, rise=rise, tg=f.target is not None, rs=rs, aud=aud)

    # -- gaps: R9 ---------------------------------------------------------------------------------------------------------------------------------

    def _gap_cancel(self, sp: str) -> None:
        """The actor spoke: there was no silence."""
        for k in [k for k in self._gaps if k[1] == sp]: del self._gaps[k]

    def _gap_arm(self, c: _Cand, m: _E) -> None:
        if m.t is None: return                                      # a gap needs times
        c.rs = False if c.t is None else self._limit_before(c.t, m); c.aud = bool(self._grp and c.t is not None); c.am = self._am.get(c.x, 0)
        self._gaps[(c.cs.i, c.x)] = {"t": c.t, "b": c.basis, "st": [list(s) for s in c.steps], "p": c.p0, "k": c.k, "f": c.first, "fe": list(c.fepn), "mi": c.minor, "rs": c.rs, "au": c.aud, "am": c.am,
                                     "at": m.t, "ep": m.ep}

    def _limit_before(self, t: str, m: _E) -> bool:
        lo = m.pos - RS_WINDOW
        for e in reversed(self._evs):
            if e.pos >= m.pos: continue
            if e.pos < lo or e.ep != m.ep: break
            if e.sp == t and ("act:boundary_statement" in e.toks or "act:refusal" in e.toks): return True
        return False

    def _gap_done(self, m: _E, out: list) -> None:
        """R9: the first later message of anyone whose time is at least gap_minutes after the anchor, with no message by the actor in between (a message by the actor cancels the anchor before this)."""
        if m.t is None: return
        for key in list(self._gaps):
            a = self._gaps[key]; cs = self._cs[key[0]]
            if m.t - a["at"] < cs.gap or (cs.episode and a["ep"] != m.ep): continue
            del self._gaps[key]
            steps = tuple(tuple(s) for s in a["st"]) + ((len(a["st"]), m.pos, m.ep, m.n, m.ev, 0, None, 0.0),)
            out.append(_Cand(cs, key[1], a["t"], a["b"], steps, a["p"], a["k"], a["f"], tuple(a["fe"]), a["mi"], a["rs"], a["au"], self._am.get(key[1], 0)))

    # -- reading the result -----------------------------------------------------------------------------------------------------------------------

    def _llm_read(self, ing: Mapping[str, int | None]) -> int:
        return min(self._ok, ing["llm_read"]) if ing.get("llm_read") is not None else self._llm

    def missing_needs(self, ingest: Mapping[str, int | None] | None = None) -> dict[str, tuple[str, ...]]:
        """Behaviour id -> the needs this stream cannot meet (design 4.2): `time` when no read message has a time, `reader` when the local model read nothing, and any other need always. Runnable and deferred specs."""
        llm = self._llm_read(_ingest(ingest)); out: dict[str, tuple[str, ...]] = {}
        for s in self._specs.all():
            miss = tuple(n for n in s.needs if (n == "time" and self._okt == 0) or (n == "reader" and llm == 0) or n not in NEEDS_KNOWN)
            if miss: out[s.id] = miss
        return out

    def coverage(self, ingest: Mapping[str, int | None] | None = None) -> Coverage:
        ing = _ingest(ingest); llm = self._llm_read(ing)
        sa = self._specs.all()
        return Coverage(messages_total=self._count, messages_read=self._ok, messages_unread=self._unread, messages_handoff=self._hand, llm_read=llm, episodes=self._eps, participants=len(self._people),
                        specs_active=sum(1 for s in sa if s.status == "active"), specs_shadow=sum(1 for s in sa if s.status == "shadow"), specs_deferred=sum(1 for s in sa if s.status == "deferred"),
                        not_assessable=tuple(sorted(self.missing_needs(ing))), turns_unrated=ing.get("unrated"), turns_truncated=ing.get("truncated"), turns_excluded=ing.get("excluded"),
                        reader_modes={"r": self._ok - llm, "rl": llm}, models=(), flags_truncated=self._trunc,
                        insufficient_data=self._ok < 0.8 * self._count or self._count < 10)

    def flags(self, statuses: Sequence[str] = ("shown",)) -> list[FlagOut]:
        """The flags with one of `statuses`, as the JSON of design 5.1 (before the store adds excerpt ids and audit state), most serious first: risk value descending, behaviour id, flag key.
        A flag that is subsumed by another (5.3 rule 2) is listed as `candidate`, never as `shown`."""
        return self._out(set(statuses), False)[0]

    def finalize(self, ingest: Mapping[str, int | None] | None = None) -> BatchResult:
        """Dedupe, subsumption and the MAX_FLAGS cap over every flag above the candidate floor. A gap is never completed here: the end of a stream is not a silence."""
        out, trunc = self._out(set(STATUS_NAMES), True); self._trunc = trunc
        return BatchResult(flags=tuple(out), coverage=self.coverage(ingest), versions=self._versions(), input_hash=self._ih.hex(), versions_hash=self.versions_hash())

    def _subsumed(self, vis: list[_F]) -> dict[int, _F]:
        out: dict[int, _F] = {}
        for f in vis:
            if not f.mt: continue
            for xi in self._sub_of.get(f.si, ()):
                fx = self._flags.get((xi, f.actor, f.target))
                if fx is None or not fx.est or fx.st is None or f.shared.get(fx.id, 0) * 5 < 4 * f.mt: continue
                if fx.st == "shown" or fx.st == f.st: out[f.id] = fx; break
        return out

    def _out(self, want: set[str], cap: bool) -> tuple[list[FlagOut], int]:
        vis = [f for f in self._fl.values() if f.est and f.st is not None]
        sub = self._subsumed(vis)
        st_of = {f.id: ("candidate" if f.st == "shown" and f.id in sub else f.st) for f in vis}
        sel = [f for f in vis if st_of[f.id] in want]; trunc = 0
        if cap and len(sel) > self._cfg.max_flags:                  # 5.3 rule 6: drop the lowest risk value x confidence, and say how many
            order = {f.id: (-rk.assess(self._inp(f, PT)).value * f.cr.value, f.si, f.key) for f in sel}
            sel.sort(key=lambda f: order[f.id]); trunc = len(sel) - self._cfg.max_flags; sel = sel[:self._cfg.max_flags]
        cov = {"messages_read": self._ok, "messages_total": self._count}; kept = {f.id: f for f in sel}
        outs = [(f, self._build(f, st_of[f.id], cov)) for f in sel]
        self._link(outs, kept, sub)
        outs.sort(key=lambda p: (-p[1]["risk"]["value"], p[1]["behaviour"]["id"], p[1]["flag_key"]))
        return [o for _f, o in outs], trunc

    def _link(self, outs: list, kept: dict, sub: dict) -> None:
        """also_seen (5.3): subsumed flags under their subsumer (relation subsumed_by, and subsumes on the other side), siblings through see_also, and the mirror flag with actor and target swapped."""
        by_pair: dict[tuple, list[_F]] = {}
        for f, _o in outs: by_pair.setdefault((f.actor, f.target), []).append(f)
        rows: dict[int, dict[str, dict]] = {f.id: {} for f, _o in outs}
        def put(a: _F, b: _F, relation: str | None) -> None:
            ent = {"behaviour_id": self._cs[b.si].id, "flag_key": b.key}
            if relation: ent["relation"] = relation
            rows[a.id].setdefault(b.key, ent)
        for f, _o in outs:
            cs = self._cs[f.si]
            if f.id in sub and sub[f.id].id in kept: put(f, sub[f.id], "subsumes"); put(sub[f.id], f, "subsumed_by")
            for g in by_pair[(f.actor, f.target)]:
                if g.id == f.id: continue
                cg = self._cs[g.si]
                if (cg.id in cs.spec.see_also or cs.id in cg.spec.see_also) and g.id not in sub and f.id not in sub: put(f, g, None)
            if f.target is not None and f.target != f.actor:
                for g in by_pair.get((f.target, f.actor), ()):
                    if g.si == f.si: put(f, g, "mirror")
        for f, o in outs: o["also_seen"] = sorted(rows[f.id].values(), key=lambda d: (d["behaviour_id"], d["flag_key"]))

    def _refs(self, f: _F, count: int) -> tuple[list[dict], bool]:
        order: list = []; seen: set[int] = set()
        for rec in list(f.ear) + [r for _k, r in f.top] + list(f.lat) + ([f.best[1]] if f.best is not None and not f.top else []):
            if rec[0] not in seen: seen.add(rec[0]); order.append(rec)
        used: set[int] = set(); refs: list[tuple] = []; included = 0
        for rec in order:                                           # whole occurrences while they fit in MAX_REFS_PER_FLAG messages
            new = [s for s in rec[3] if s[1] not in used]
            if len(refs) + len(new) > self._cfg.max_refs: continue
            for s in new: used.add(s[1]); refs.append(s)
            included += 1
        refs.sort(key=lambda s: (s[1], s[0]))
        return [{"ep": s[2], "n": s[3], "ev": s[4], "step": s[0], "role": "evidence", "cues": [{"id": s[6], "p": s[7]}] if s[6] else [], "k": s[5]} for s in refs], included < count

    def _build(self, f: _F, status: str, cov: Mapping[str, int]) -> FlagOut:
        cs = self._cs[f.si]; spec = cs.spec; beh = self._cat.get(cs.id); a = f.aggs[PT] if f.aggs[PT].n else f.aggs[ALL]
        ps = f.fro + [o.pa for o in f.live]; raw, ev, capped = cf.raw_confidence(ps, cs.tier); cr = f.cr
        lo_i, pt_i, hi_i = self._inp(f, LO), self._inp(f, PT), self._inp(f, HI)
        res = rk.assess(pt_i); vlo, vhi, llo, lhi = rk.interval(lo_i, pt_i, hi_i)
        refs, trunc = self._refs(f, a.n)
        pr = self._pairs.get((f.target, f.actor)) if f.target is not None else None
        direction = "unknown" if f.target is None else "mutual" if pr is not None and cs.fam in pr.f[PT] else "one_directional"
        recent = self._pos - a.lpos <= self._cfg.w_max or (a.lt is not None and self._last_t is not None and self._last_t - a.lt <= self._burst_s)
        q = f.aggs[PT]
        obs = (f.raised[0] - q.fpos + 1) if f.raised is not None and q.fpos is not None else None
        out: FlagOut = {
            "schema": "ptb.flag/1", "flag_key": f.key,
            "behaviour": {"id": beh.id, "name": beh.name, "family": beh.family, "family_name": beh.family_name, "tier": cs.tier, "spec_status": cs.status, "shows": beh.shows},
            "actor": f.actor, "target": f.target, "target_basis": f.basis, "status": status,
            "occurrences": {"count": a.n, "episodes": a.e, "first": {"ep": a.fepn[0], "n": a.fepn[1]}, "last": {"ep": a.lepn[0], "n": a.lepn[1]}, "refs": refs, "refs_truncated": trunc},
            "counter_evidence": {"effect": "confidence_only", "refs": [{"ep": r[0], "n": r[1], "ev": r[2], "kind": r[3], "kappa": r[4], "applies_to_occurrence": r[5]} for r in sorted(f.crefs, key=lambda r: (r[0], r[1], r[3]))]},
            "confidence": {"value": cr.value, "raw": raw, "capped": capped, "band": cr.band, "calibrated": cr.calibrated, "calibration": cr.calibration, "evidence": ev, "show_threshold": cs.show},
            "exchanges_to_flag": {"observed": obs, "minimum": cs.minimum, "raised_at": {"ep": f.raised[1], "n": f.raised[2]} if f.raised is not None else None},
            "risk": {"scale": res.scale, "value": res.value, "level": res.level, "level_name": res.level_name, "interval": [vlo, vhi], "interval_levels": [llo, lhi], "factors": rk.factor_detail(res, pt_i),
                     "drivers": rk.drivers(res, pt_i), "next_occurrence_delta": rk.next_occurrence_delta(pt_i)},
            "descriptors": {"direction": direction, "last_seen": {"ep": a.lepn[0], "n": a.lepn[1]}, "recently_active": bool(recent)},
            "also_seen": [], "could_be": list(spec.could_be), "ask": spec.ask, "cannot_say": list(spec.cannot_say), "restricted": f.restricted, "versions": self._versions(), "validated": False, "label": LABEL,
        }
        out["explanation"] = rk.explain(out, "owner", cov)
        return out

    # -- snapshot --------------------------------------------------------------------------------------------------------------------------------

    def snapshot(self) -> bytes:
        """The whole state as canonical JSON (at most 2 MB): enough to restore a session that continues to the byte-identical result. It holds numbers and ids, never text."""
        occs: dict[int, _O] = {}
        for f in self._fl.values():
            for o in list(f.recent) + f.live: occs[o.id] = o
        st = {"v": SNAPSHOT_VERSION, "ver": self._versions(), "specs_sha": self._specs.sha256, "cat_sha": self._cat.sha256, "cfg": asdict(self._cfg),
              "s": {"ep": self._ep, "eps": self._eps, "ls": self._last_seq, "pos": self._pos, "n": [self._count, self._ok, self._unread, self._hand, self._llm, self._okt, self._unk, self._trunc],
                    "ppl": sorted(self._people), "lt": self._last_t, "ih": self._ih.hex(), "spk": list(self._spk.items()), "am": list(self._am.items()), "grp": self._grp, "rec": [list(x) for x in self._recent],
                    "run": [self._run_sp, self._run_n], "oid": self._oid, "nf": self._nf},
              "evs": [e.dump() for e in self._evs], "pd": [[p, v] for p, v in sorted(self._pend.items())], "flags": [self._dump_flag(f) for f in self._fl.values()],
              "occ": [[self._cs[o.si].id] + o.dump() for o in sorted(occs.values(), key=lambda o: o.id)],
              "pairs": [[a, t, [sorted(x) for x in p.b], [sorted(x) for x in p.f]] for (a, t), p in self._pairs.items()], "gaps": [[k[0], k[1], v] for k, v in self._gaps.items()]}
        blob = canonical_json(st).encode("utf-8")
        if len(blob) > MAX_SNAPSHOT_BYTES: raise PtbInputError("snapshot_size")
        return blob

    def _dump_flag(self, f: _F) -> dict:
        return {"id": f.id, "si": self._cs[f.si].id, "a": f.actor, "t": f.target, "bs": f.basis, "est": f.est, "recent": [o.id for o in f.recent], "nord": f.nord, "fro": f.fro, "live": [o.id for o in f.live],
                "aggs": [a.dump() for a in f.aggs], "ear": [list(r) for r in f.ear], "lat": [list(r) for r in f.lat], "top": [list(r) for _k, r in f.top], "best": list(f.best[1]) if f.best else None,
                "crefs": [list(r) for r in f.crefs], "raised": f.raised, "rs": f.restricted, "rev": f.rev, "mt": f.mt, "sh": [[k, v] for k, v in f.shared.items()], "st": f.st, "lvl": f.lvl}

    @classmethod
    def restore(cls, blob: bytes, specs: SpecSet, catalogue: "Catalogue", cfg: EngineConfig | None = None, calibrator: "cf.Calibrator | None" = None) -> "StreamSession":
        """A session that continues exactly where `snapshot` left off. PtbInputError("version") when the snapshot was taken under other versions, specs, catalogue, configuration or calibration."""
        try: d = json.loads(blob.decode("utf-8") if isinstance(blob, (bytes, bytearray)) else blob)
        except (ValueError, AttributeError): raise PtbInputError("snapshot") from None
        s = cls(specs, catalogue, cfg, calibrator)
        if not isinstance(d, dict) or d.get("v") != SNAPSHOT_VERSION or d.get("ver") != s._versions() or d.get("specs_sha") != specs.sha256 or d.get("cat_sha") != catalogue.sha256 or d.get("cfg") != asdict(s._cfg):
            raise PtbInputError("version")
        try: s._load(d)
        except (KeyError, IndexError, TypeError, ValueError): raise PtbInputError("snapshot") from None
        return s

    def _load(self, d: dict) -> None:
        x = d["s"]; self._ep, self._eps, self._last_seq, self._pos = x["ep"], x["eps"], x["ls"], x["pos"]
        (self._count, self._ok, self._unread, self._hand, self._llm, self._okt, self._unk, self._trunc) = x["n"]
        self._people = set(x["ppl"]); self._last_t = x["lt"]; self._ih = bytes.fromhex(x["ih"]); self._spk = {k: v for k, v in x["spk"]}; self._am = {k: v for k, v in x["am"]}; self._grp = x["grp"]
        self._recent.extend(tuple(r) for r in x["rec"]); self._run_sp, self._run_n = x["run"]; self._oid, self._nf = x["oid"], x["nf"]
        for r in d["evs"]:
            e = _E.load(r); self._evs.append(e); self._epos[e.pos] = e
        self._pend = {int(p): [int(i) for i in v] for p, v in d.get("pd", [])}
        occs = {r[1]: _O.load(r[1:], self._ix[r[0]]) for r in d["occ"]}      # r[0] is the id of the occurrence's spec
        for a, t, b, f in d["pairs"]:
            p = self._pairs[(a, t)] = _Pair()
            for i in range(3): p.b[i].update(b[i]); p.f[i].update(f[i])
        for fd in d["flags"]:
            si = self._ix[fd["si"]]; cs = self._cs[si]; f = _F(); f.id = fd["id"]; f.si = si; f.actor = fd["a"]; f.target = fd["t"]; f.basis = fd["bs"]; f.key = _flag_key(cs.id, f.actor, f.target); f.est = fd["est"]
            f.recent = deque((occs[i] for i in fd["recent"]), maxlen=cs.min_inst); f.nord = fd["nord"]; f.fro = list(fd["fro"]); f.live = [occs[i] for i in fd["live"]]; f.aggs = [_Agg.load(a) for a in fd["aggs"]]
            f.ear = [tuple(r) for r in fd["ear"]]; f.lat = deque((tuple(r) for r in fd["lat"]), maxlen=3)
            f.top = sorted((((-r[1], -r[2], r[0]), tuple(r)) for r in fd["top"]), key=lambda z: z[0]); f.best = ((-fd["best"][1], -fd["best"][2], fd["best"][0]), tuple(fd["best"])) if fd["best"] else None
            f.crefs = deque((tuple(r) for r in fd["crefs"]), maxlen=self._cfg.max_refs); f.raised = tuple(fd["raised"]) if fd["raised"] else None; f.restricted = fd["rs"]; f.rev = fd["rev"]; f.mt = fd["mt"]
            f.shared = {k: v for k, v in fd["sh"]}; f.st = fd["st"]; f.lvl = fd["lvl"]; f.cr = None
            fk = (si, f.actor, f.target); self._flags[fk] = f; self._fl[f.id] = f; self._kf[f.key] = f; self._pairs.setdefault((f.actor, f.target), _Pair()).fl.append(f)
            if f.est: self._eval_quiet(f)
        for o in occs.values():
            if not o.fro: self._live[o.id] = o; self._lbs.setdefault(o.si, {})[o.id] = o; heapq.heappush(self._heap, (o.lu, o.id))
        for k, v in ((tuple(g[:2]), g[2]) for g in d["gaps"]): self._gaps[(k[0], k[1])] = v

    def _eval_quiet(self, f: _F) -> None:
        f.cr = cf.flag_confidence(f.fro + [o.pa for o in f.live], self._cs[f.si].tier, self._cal)


def analyse_batch(records: Sequence[MsgRecord], specs: SpecSet, catalogue: "Catalogue", cfg: EngineConfig | None = None, calibrator: "cf.Calibrator | None" = None,
                  ingest: Mapping[str, int | None] | None = None) -> BatchResult:
    """A fold of StreamSession.push over the records of ONE run, then finalize. The records must be in run order (seq strictly increasing); the result is deterministic. `ingest` carries the counts the
    ingestion step knows and the engine cannot (see _ingest)."""
    s = StreamSession(specs, catalogue, cfg, calibrator)
    for r in records: s.push(r)
    return s.finalize(ingest)


def _ingest(ing: Mapping[str, int | None] | None) -> dict[str, int | None]:
    """Keys (with or without a `turns_` prefix): unrated, truncated, excluded (turns the ingestion could not hand over), and llm_read (messages the local model read, when the caller knows more than the cues say).
    Each is an int >= 0 or None; anything else is a contract violation."""
    out: dict[str, int | None] = {}
    for k, v in (ing or {}).items():
        k = k[6:] if k.startswith("turns_") else k
        if k not in ("unrated", "truncated", "excluded", "llm_read") or (v is not None and (isinstance(v, bool) or not isinstance(v, int) or v < 0)): raise PtbInputError("ingest")
        out[k] = v
    return out
