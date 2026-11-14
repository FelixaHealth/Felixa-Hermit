"""Pre-toxic behaviour (PTB) engine: the frozen dataclasses, the flag shape and the exceptions every ptb_* module shares.

The engine's only input is a MsgRecord, which holds numbers, ids and cue names and no message text. A flag (FlagOut) describes a behaviour inside an exchange by run-local labels (P1, P2...);
it never names a person and never carries a person-level figure. Content never raises: bad content comes back as a status. The exceptions here are for programmer error (PtbInputError)
and for storage and audit refusals, which carry a short code and never a message."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Literal, Mapping, Protocol, Sequence, TypedDict

class PtbError(Exception):
    def __init__(self, code: str): super().__init__(code); self.code = code
class PtbInputError(PtbError, ValueError): ...
class PtbStoreError(PtbError): ...
class ChainDetailError(PtbError, ValueError): ...
class AuditError(PtbError):
    HTTP = {"not_found": 404, "self_audit": 404, "no_consent": 404, "not_an_auditor": 404, "expired": 410, "excerpt_expired": 410,
            "lease_expired": 409, "wrong_state": 409, "already_final": 409, "stale": 409, "invalid": 422, "throttled": 429}
    @property
    def http(self) -> int: return self.HTTP.get(self.code, 400)

@dataclass(frozen=True, slots=True)
class CueHit:
    cue: str                      # "gui.guilt_appeal"; engine-derived cues start with "str."
    p: float                      # 0..1 instance probability (see 4.3 for how rules and the model are mapped)
    k: int                        # strength 1..3
    src: str                      # "r" rules, "l" model, "b" both
    span: tuple[int, int] | None = None     # offsets into the scrubbed text of at most 600 characters; numbers only

@dataclass(frozen=True, slots=True)
class MsgRecord:                  # the engine's only input. It contains no text.
    seq: int                      # 0-based, strictly increasing over the run
    ep: int                       # episode number (BeEpisode.seq); non-decreasing
    n: int                        # 1-based position inside the episode
    sp: str                       # "P1"
    status: str                   # "ok" | "unread" | "handoff"
    ev: int | None = None         # Evidence.id; None for a live stream
    t: float | None = None        # epoch seconds
    cues: tuple[CueHit, ...] = () # already gated (quoted, reported, hypothetical, fiction, protected activity removed)
    acts: frozenset[str] = frozenset()   # existing acts after be_stance.gate + be_acts.sanitize, with the five the engine reads itself (ptb_cues.ACT_IDS) taken from its own reading; never threat, exposure_threat, document_hold
    sigs: frozenset[str] = frozenset()   # existing signals after be_stance.gate (hostile_expression, boundary_pressure, insider_alliance, ...)
    gates: frozenset[str] = frozenset()  # ids of PTB gates that removed cues from this message
    group: bool = False           # the episode has 3 or more participants
    minor: bool = False           # a stated age under 18 appears in this message (be_stance "ag")

@dataclass(frozen=True, slots=True)
class Step:
    who: str                      # "actor" | "target" | "other" | "any"
    any: tuple[str, ...]          # cue ids, "act:<id>", "sig:<id>", or "*" (any message with status ok)
    none: tuple[str, ...] = ()    # none of these may be present in the same message
    min_p: float = 0.5
    within: int = 8               # at most this many messages after the previous step
    k: str = ""                   # "" or "ge_prev": strength must be >= the previous step's

@dataclass(frozen=True, slots=True)
class CounterRule:                # flag-specific counter-evidence: lowers confidence only (named CounterRule so it never clashes with collections.Counter)
    who: str
    any: tuple[str, ...]
    where: str                    # "after_last" | "between" | "any_in_window"
    within: int
    kappa: float                  # 0 < kappa <= 0.95; p_adj = p * (1 - kappa)
    kind: str                     # short id shown to the owner, e.g. "acceptance_after_refusal"

@dataclass(frozen=True, slots=True)
class Spec:
    id: str; status: str; tier: str; family: str
    kind: str                     # "single" | "sequence" | "recurrent" | "gap"
    min_instances: int            # qualifying occurrences needed before a flag exists (1 for single/sequence)
    steps: tuple[Step, ...]
    scope: str                    # "episode" | "run"
    window_messages: int
    window_minutes: int | None
    counters: tuple[CounterRule, ...]
    reliability: float            # 0..1 multiplier on the occurrence probability
    needs: tuple[str, ...]        # subset of: time reply_links other_channel roles audience recipients source_material cross_thread reader
    target_required: bool
    gap_minutes: int | None       # kind "gap" only
    subsumes: tuple[str, ...]
    see_also: tuple[str, ...]
    could_be: tuple[str, ...]; ask: str; cannot_say: tuple[str, ...]
    reason: str = ""              # why a deferred spec is deferred

class SpecSet(Protocol):
    version: str; sha256: str
    def get(self, behaviour_id: str) -> Spec: ...
    def runnable(self) -> tuple[Spec, ...]: ...           # status "active" or "shadow"
    def all(self) -> tuple[Spec, ...]: ...

@dataclass(frozen=True, slots=True)
class RiskInputs:
    sev: int          # 1..5 severity class
    n: int            # >= 1 qualifying occurrences
    e: int            # >= 1 episodes containing one
    k: int            # >= 1 burst (6.1)
    b: int            # >= 1 distinct behaviours by this actor toward this target, this one included
    f: int            # >= 1 distinct families among them
    rise: int         # 0..2
    tg: bool; rs: bool; aud: bool

@dataclass(frozen=True, slots=True)
class RiskResult:
    value: float                      # 1.000 .. 4.999, three decimals
    level: int                        # 1..5
    level_name: str                   # Low, Mild, Moderate, High, Very high
    factors: Mapping[str, float]      # g_rec g_den g_brd g_esc g_ctx, each 0..1
    contributions: Mapping[str, float]  # leave-one-out, in value units: severity rec den brd esc ctx
    scale: str                        # RISK_VERSION

@dataclass(frozen=True, slots=True)
class ConfResult:
    value: float                      # 0..1
    evidence: float                   # the accumulated log-odds evidence E
    band: str                         # "possible" | "likely" | "very_likely"
    calibrated: bool
    calibration: str                  # "prior-0" or the active calibration version

@dataclass(frozen=True, slots=True)
class Coverage:
    messages_total: int; messages_read: int; messages_unread: int; messages_handoff: int; llm_read: int
    episodes: int; participants: int
    specs_active: int; specs_shadow: int; specs_deferred: int
    not_assessable: tuple[str, ...]          # behaviour ids skipped because a need was missing (e.g. "time")
    turns_unrated: int | None; turns_truncated: int | None; turns_excluded: int | None   # from ingestion; None when unknown
    reader_modes: Mapping[str, int]          # {"r": n, "rl": n}
    models: tuple[str, ...]                  # model tags that read this run
    flags_truncated: int                     # flags dropped by the MAX_FLAGS cap
    insufficient_data: bool                  # True if messages_read < 0.8 * messages_total or messages_total < 10

@dataclass(frozen=True, slots=True)
class StepResult:
    seq: int
    new: tuple[str, ...]                     # flag_keys that reached "shown" at this message
    changed: tuple[tuple[str, int, int], ...]  # (flag_key, level_before, level_after)
    withdrawn: tuple[str, ...]               # flag_keys that fell below the candidate floor
    handoff: bool; unread: bool

@dataclass(frozen=True, slots=True)
class BatchResult:
    flags: tuple["FlagOut", ...]
    coverage: Coverage
    versions: Mapping[str, str]
    input_hash: str                          # sha256 of the canonical record stream
    versions_hash: str                       # sha256 of `versions` + config

class FlagOut(TypedDict, total=False):       # the JSON object of section 5.1, before the store decorates it (it adds excerpt_id to refs and fills audit)
    schema: str                              # "ptb.flag/1"
    flag_key: str                            # first 12 hex characters of sha256("behaviour_id|actor|target")
    be_run_id: int
    flag_set_id: int
    behaviour: dict[str, Any]                # id, name, family, family_name, tier, spec_status, shows
    actor: str                               # run-local label "P2"; never a name
    target: str | None                       # run-local label, or None for a group target
    target_basis: str                        # dyad | previous_speaker | unknown
    status: str                              # shown | candidate | shadow
    occurrences: dict[str, Any]              # count, episodes, first {ep, n}, last {ep, n}, refs [{ep, n, ev, step, role, cues, k, excerpt_id}], refs_truncated
    counter_evidence: dict[str, Any]         # effect "confidence_only", refs [{ep, n, ev, kind, kappa, applies_to_occurrence}]
    confidence: dict[str, Any]               # value, raw, capped, band, calibrated, calibration, evidence, show_threshold
    exchanges_to_flag: dict[str, Any]        # observed, minimum, raised_at {ep, n}
    risk: dict[str, Any]                     # scale, value, level, level_name, interval, interval_levels, factors, drivers, next_occurrence_delta
    descriptors: dict[str, Any]              # direction (never enters the risk number), last_seen, recently_active
    also_seen: list[dict[str, Any]]          # [{behaviour_id, flag_key}], with a relation where 5.3 names one (subsumed_by, mirror)
    explanation: dict[str, Any]              # headline, drivers, limits, would_change
    could_be: list[str]
    ask: str
    cannot_say: list[str]
    audit: dict[str, Any]                    # state, outcome, reviewed_level, stale, shared
    restricted: bool
    versions: dict[str, str]                 # engine catalogue specs cues reader risk conf model prompt
    validated: bool                          # always False
    label: str                               # "Not validated. Describes this exchange only; it says nothing about a person."
