"""Pre-toxic behaviour (PTB) spec loader and validator: the closed grammar of design 4.2, one spec per behaviour, data only (design 2.5).

A spec says how ONE of the 131 behaviours is recognised from numbers already stored on messages (cues, acts, signals). It holds no code and no words of any conversation, and nothing in it is validated.
This module reads the spec files, checks every spec, and hands the engine a read-only SpecSet. It decides nothing about any conversation.

Files (backend/data/ptb_specs/): spec_a_d.json (families A to D, 43 specs), spec_e_h.json (E to H, 37), spec_i_l.json (I to L, 34), spec_m_n.json (M and N, 17), written by different builders. A file is a JSON list of
specs or {"version": "ptb-specs-1.0.0", "specs": [...]} ("description" is also allowed); a "version" that differs from ptb_config.SPEC_VERSION refuses the file, so a version bump and an edit travel together.
A spec in the wrong file, a repeated key, a repeated id, NaN and Infinity are refused. The keys of one spec are fixed by backend/data/ptb_spec_schema.json (checked here by a small interpreter of the few
JSON-schema keywords the file uses; a keyword it does not know stops the module, so nothing is silently unchecked).
  active / shadow   id status kind scope steps window counters reliability needs target_required subsumes see_also could_be ask cannot_say
                    (optional: tier, family, min_instances = 1, gap_minutes, reason)
  deferred          id status reason needs (a spec that is not run); every other key is optional and a missing one takes a placeholder that is never used (the spec is not run)
`tier` and `family`, when given, must equal the catalogue tier and the id letter; they are filled from them otherwise.

What validate() checks, beyond the shape (every problem is a short code, "[]" means valid; content never raises):
  the id is in the catalogue; every cue id is in the 90-cue vocabulary or is the derived `str.run`; `act:` ids are be_acts ids and never threat, exposure_threat or document_hold (Safety hand-off, design 4.10);
  `sig:` ids are org_signals ids; `*` only in a step's `any`; cnt.* cues (counter-evidence only) only in counters and in `none`; status follows 4.2 (tier A active; B and C shadow or deferred);
  kind and steps agree (single and recurrent have one step, a sequence two or more); for a numeric catalogue min_messages, len(steps) equals it for single and sequence and min_instances equals it for recurrent
  (nothing for gap or for the 28 timeline behaviours); the first step is the actor's, or the target's for a reply-type spec (design R2: the actor is the speaker of the first step, or of the step after a target's first step) and cannot be `ge_prev`; a gap has gap_minutes and needs `time`;
  the window can hold the steps and stays inside the engine's limits (40 messages in an episode, 400 in a run); a deferred spec has a reason and needs; an active spec has a counter or a could_be;
  ask is a question; kappa is above 0 and at most 0.95; tier and family agree with the catalogue; subsumes and see_also name catalogue ids, never the spec itself.
Across a whole set (load): no id twice, no `subsumes` cycle, and, when all four files exist, every one of the catalogue's ids exactly once. With fewer than four files the set is partial, `complete` is False and
`missing_files` names them (the same tolerance ptb_cues has for its group files); a partial set is for builders and tests, never for a release.

needs: the loader adds `reader` to the needs of an active or shadow spec when some step cannot be satisfied without the local model (no literal cue, act, signal, `*` or derived cue in it). That is a superset of the
design's wording ("no step has a literal cue, an act or a signal") and matches its status table ("reader-only cues inside an active spec make it not_assessable (reader) in a rules-only run"). A deferred spec keeps its own needs."""
from __future__ import annotations
import hashlib, json, math, re
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping, Sequence

from . import be_acts, org_signals, ptb_catalogue, ptb_config, ptb_cues
from .ptb_types import CounterRule, PtbError, Spec, Step

DATA_DIR = Path(__file__).resolve().parent / "data"
SPEC_DIR = DATA_DIR / "ptb_specs"
SCHEMA_FILE = DATA_DIR / "ptb_spec_schema.json"
SPEC_FILES = MappingProxyType({"spec_a_d.json": "ABCD", "spec_e_h.json": "EFGH", "spec_i_l.json": "IJKL", "spec_m_n.json": "MN"})      # file -> the family letters it holds (design 1.2)

STATUSES = ("active", "shadow", "deferred"); RUNNABLE = ("active", "shadow")
KINDS = ("single", "sequence", "recurrent", "gap"); SCOPES = ("episode", "run")
ROLES = ("actor", "target", "other", "any"); WHERES = ("after_last", "between", "any_in_window")
NEEDS = ("time", "reply_links", "other_channel", "roles", "audience", "recipients", "source_material", "cross_thread", "reader")
STATUS_POLICY = MappingProxyType({"A": ("active",), "B": ("shadow", "deferred"), "C": ("shadow", "deferred")})      # design 4.2: moving a behaviour up is an edit of this table and a SPEC_VERSION bump
FORBIDDEN_ACTS = frozenset({"threat", "exposure_threat", "document_hold"})      # Safety hand-off (design 4.10): never a step, a counter or a `none`
DERIVED_CUES = frozenset({"str.run"})      # the engine derives it (R12); it is not stored, not read and not in the 90
FIRST_STEP_ROLES = ("actor", "target")      # design R2: the actor is the speaker of the first step, or, when the first step is the target's ("target"), of the step that follows it
COUNTER_ONLY_GROUP = "cnt"
KAPPA_MAX = 0.95
DEFAULT_WITHIN = 8; DEFAULT_MIN_P = 0.5      # the defaults of ptb_types.Step
PLACEHOLDER_RELIABILITY = 0.5      # for a deferred spec that gives none; a deferred spec is never run
MAX_PROBLEMS = 50

SPEC_KEYS = ("id", "status", "tier", "family", "kind", "min_instances", "scope", "steps", "window", "counters", "reliability", "needs", "target_required", "gap_minutes", "subsumes", "see_also",
             "could_be", "ask", "cannot_say", "reason")
RUNNABLE_REQUIRED = ("id", "status", "kind", "scope", "steps", "window", "counters", "reliability", "needs", "target_required", "subsumes", "see_also", "could_be", "ask", "cannot_say")
DEFERRED_REQUIRED = ("id", "status", "reason", "needs")

_KEYWORDS = frozenset({"type", "enum", "required", "properties", "additionalProperties", "items", "minItems", "maxItems", "uniqueItems", "minimum", "maximum", "exclusiveMinimum", "minLength", "maxLength",
                       "pattern", "$ref"})
_ANNOTATIONS = frozenset({"$schema", "$id", "$defs", "title", "description"})
_CONTAINER_KEYS = {"version", "specs", "description"}


class SpecInvalid(PtbError):
    """A spec or a spec set that is not valid. The code is what the design names (`spec_invalid:<id>`, `spec_duplicate:<id>`, `spec_missing:<id>`, `spec_file:<file>:<why>`); `problems` lists the short codes of validate()."""
    def __init__(self, code: str, problems: Sequence[str] = ()):
        super().__init__(code); self.problems = tuple(problems)


# ---- reading JSON strictly ------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _pairs(pairs):
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out: raise ValueError("duplicate key")
        out[k] = v
    return out


def _constant(name):
    raise ValueError(name)      # NaN, Infinity


def _loads(text: str) -> Any:
    return json.loads(text, object_pairs_hook=_pairs, parse_constant=_constant)


def _canon(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


# ---- the schema and its small interpreter -----------------------------------------------------------------------------------------------------------------------------------------------

def _audit_schema(node: Any, refs: Mapping[str, Any]) -> None:
    """Every keyword the schema file uses must be one the interpreter implements; a $ref must point into $defs."""
    if not isinstance(node, dict): raise PtbError("spec_schema")
    for k, v in node.items():
        if k not in _KEYWORDS and k not in _ANNOTATIONS: raise PtbError("spec_schema:" + k)
        if k in ("properties", "$defs"):
            if not isinstance(v, dict): raise PtbError("spec_schema")
            for sub in v.values(): _audit_schema(sub, refs)
        elif k == "items" or (k == "additionalProperties" and isinstance(v, dict)): _audit_schema(v, refs)
        elif k == "$ref" and (not isinstance(v, str) or not v.startswith("#/$defs/") or v[8:] not in refs): raise PtbError("spec_schema")


@lru_cache(maxsize=1)
def schema() -> Mapping[str, Any]:
    """The JSON schema of one spec (backend/data/ptb_spec_schema.json), read once. Treat it as read-only. PtbError("spec_schema...") if it is missing, malformed or uses a keyword this module cannot check."""
    try: doc = _loads(SCHEMA_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError): raise PtbError("spec_schema") from None
    _audit_schema(doc, doc.get("$defs", {}) if isinstance(doc, dict) else {})
    return doc


def _json_type(v: Any) -> str:
    if v is None: return "null"
    if isinstance(v, bool): return "boolean"
    if isinstance(v, int): return "integer"
    if isinstance(v, float): return "number" if math.isfinite(v) else "nonfinite"
    if isinstance(v, str): return "string"
    if isinstance(v, (list, tuple)): return "array"
    if isinstance(v, Mapping): return "object"
    return "other"


def _is_type(v: Any, t: str) -> bool:
    jt = _json_type(v)
    return jt == t or (t == "number" and jt == "integer")


def _walk(v: Any, sch: Mapping[str, Any], defs: Mapping[str, Any], path: str, out: list[str]) -> None:
    if len(out) >= MAX_PROBLEMS: return
    if "$ref" in sch: sch = defs[sch["$ref"][8:]]
    t = sch.get("type")
    if t is not None and not any(_is_type(v, x) for x in ((t,) if isinstance(t, str) else t)): out.append(f"schema:{path}:type"); return
    if "enum" in sch and not any(type(v) is type(e) and v == e for e in sch["enum"]): out.append(f"schema:{path}:enum"); return
    jt = _json_type(v)
    if jt in ("integer", "number"):
        if "minimum" in sch and v < sch["minimum"]: out.append(f"schema:{path}:minimum")
        if "maximum" in sch and v > sch["maximum"]: out.append(f"schema:{path}:maximum")
        if "exclusiveMinimum" in sch and v <= sch["exclusiveMinimum"]: out.append(f"schema:{path}:exclusiveMinimum")
    elif jt == "string":
        if "minLength" in sch and len(v) < sch["minLength"]: out.append(f"schema:{path}:minLength")
        if "maxLength" in sch and len(v) > sch["maxLength"]: out.append(f"schema:{path}:maxLength")
        if "pattern" in sch and re.search(sch["pattern"], v) is None: out.append(f"schema:{path}:pattern")
    elif jt == "array":
        if "minItems" in sch and len(v) < sch["minItems"]: out.append(f"schema:{path}:minItems")
        if "maxItems" in sch and len(v) > sch["maxItems"]: out.append(f"schema:{path}:maxItems")
        if sch.get("uniqueItems") and len({_canon(x) for x in v}) != len(v): out.append(f"schema:{path}:uniqueItems")
        if "items" in sch:
            for i, x in enumerate(v): _walk(x, sch["items"], defs, f"{path}[{i}]", out)
    elif jt == "object":
        for k in sch.get("required", ()):
            if k not in v: out.append(f"schema:{path}:missing:{k}")
        props = sch.get("properties", {})
        for k, x in v.items():
            if k in props: _walk(x, props[k], defs, f"{path}.{k}", out)
            elif sch.get("additionalProperties") is False: out.append(f"schema:{path}:unknown_key:{k}")


def _schema_problems(raw: Any) -> list[str]:
    sch = schema(); out: list[str] = []
    _walk(raw, sch, sch.get("$defs", {}), "$", out)
    return out[:MAX_PROBLEMS]


# ---- validation ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _token_problem(tok: str, loc: str, cue_ids: Any, star: bool, counter_cue: bool) -> str | None:
    """One cue id, act:<id>, sig:<id> or `*` against its list. `star`: `*` is allowed here. `counter_cue`: a cnt.* cue is allowed here."""
    if tok == "*": return None if star else f"star_not_allowed:{loc}"
    if tok.startswith("act:"):
        a = tok[4:]
        if a in FORBIDDEN_ACTS: return f"forbidden_act:{loc}:{tok}"
        return None if a in be_acts.BY_ID else f"unknown_act:{loc}:{tok}"
    if tok.startswith("sig:"): return None if tok[4:] in org_signals.BY_ID else f"unknown_signal:{loc}:{tok}"
    if tok not in cue_ids and tok not in DERIVED_CUES: return f"unknown_cue:{loc}:{tok}"
    if not counter_cue and tok.startswith(COUNTER_ONLY_GROUP + "."): return f"counter_cue_in_step:{loc}:{tok}"
    return None


def validate(raw: Mapping[str, Any], cat: "ptb_catalogue.Catalogue", cue_ids: set[str]) -> list[str]:
    """The problems of one raw spec as short codes, [] when it is valid (see the module docstring for the rules). The shape is checked first against backend/data/ptb_spec_schema.json; the rules that need
    the catalogue, the cue list, the acts and the signals follow only when the shape is sound. Pure, never raises on content."""
    bad = _schema_problems(raw)
    if bad: return bad
    sid, status = raw["id"], raw["status"]
    beh = cat.behaviours.get(sid)
    if beh is None: return [f"unknown_behaviour:{sid}"]
    out: list[str] = []
    if "tier" in raw and raw["tier"] != beh.tier: out.append(f"tier_mismatch:{raw['tier']}!={beh.tier}")
    if "family" in raw and raw["family"] != sid[0]: out.append(f"family_mismatch:{raw['family']}!={sid[0]}")
    if status not in STATUS_POLICY.get(beh.tier, ()): out.append(f"status_policy:{beh.tier}:{status}")
    deferred = status == "deferred"
    out += [f"missing_key:{k}" for k in (DEFERRED_REQUIRED if deferred else RUNNABLE_REQUIRED) if k not in raw]
    if deferred and "needs" in raw and not raw["needs"]: out.append("deferred_needs_empty")
    steps = raw.get("steps", []); n = len(steps); kind = raw.get("kind", "single"); scope = raw.get("scope", "episode"); mi = raw.get("min_instances", 1)
    shaped = not deferred or n > 0      # a deferred spec with no cue yet has nothing to shape-check
    if not deferred and n == 0 and "steps" in raw: out.append("steps_required")
    if shaped and n:
        if kind in ("single", "recurrent") and n != 1: out.append(f"kind_steps:{kind}:{n}")
        if kind == "sequence" and n < 2: out.append(f"kind_steps:sequence:{n}")
        mm = beh.min_messages
        if mm is not None:
            if kind in ("single", "sequence") and n != mm: out.append(f"min_messages_steps:{n}!={mm}")
            if kind == "recurrent" and mi != mm: out.append(f"min_messages_instances:{mi}!={mm}")
    for i, st in enumerate(steps):
        loc = f"steps[{i}]"
        if i == 0 and st["who"] not in FIRST_STEP_ROLES: out.append(f"first_step_role:{st['who']}")
        if i == 0 and st.get("k") == "ge_prev": out.append("first_step_ge_prev")
        out += [p for t in st["any"] if (p := _token_problem(t, loc + ".any", cue_ids, True, False))]
        out += [p for t in st.get("none", ()) if (p := _token_problem(t, loc + ".none", cue_ids, False, True))]
        if set(st["any"]) & set(st.get("none", ())): out.append(f"any_none_overlap:{loc}")
    for j, c in enumerate(raw.get("counters", ())):
        out += [p for t in c["any"] if (p := _token_problem(t, f"counters[{j}].any", cue_ids, False, True))]
    gm = raw.get("gap_minutes"); w = raw.get("window")
    if kind != "gap":
        if gm is not None: out.append("gap_minutes_not_gap")
    elif shaped:
        if gm is None: out.append("gap_minutes_required")
        if "time" not in raw.get("needs", ()): out.append("gap_needs_time")
        if w is not None and gm is not None and w["minutes"] is not None and w["minutes"] < gm: out.append(f"gap_window_minutes:{w['minutes']}<{gm}")
    if w is not None and shaped and n:
        need = max(n, mi if kind == "recurrent" else 1); cap = ptb_config.W_MAX_MESSAGES if scope == "episode" else ptb_config.RUN_EVENT_CAP
        if w["messages"] < need: out.append(f"window_too_small:{w['messages']}<{need}")
        if w["messages"] > cap: out.append(f"window_over_cap:{scope}:{w['messages']}>{cap}")
    if status == "active" and "counters" in raw and "could_be" in raw and not raw["counters"] and not raw["could_be"]: out.append("active_needs_counter_or_could_be")
    if not deferred and "ask" in raw and not raw["ask"].strip().endswith("?"): out.append("ask_not_a_question")
    for key in ("subsumes", "see_also"):
        for x in raw.get(key, ()):
            if x == sid: out.append(f"{key}_self:{x}")
            elif x not in cat.behaviours: out.append(f"{key}_unknown:{x}")
    return out


def subsumes_cycles(edges: Mapping[str, Sequence[str]]) -> list[tuple[str, ...]]:
    """The cycles in a `subsumes` graph (id -> the ids it subsumes), one per cycle found, each as the ids in order with the first id repeated at the end. Empty when the graph has none. Ids are visited in order."""
    done: set[str] = set(); found: list[tuple[str, ...]] = []
    def visit(node: str, path: list[str], on_path: set[str]) -> None:
        on_path.add(node); path.append(node)
        for nxt in edges.get(node, ()):
            if nxt in on_path: found.append(tuple(path[path.index(nxt):]) + (nxt,))
            elif nxt not in done: visit(nxt, path, on_path)
        path.pop(); on_path.discard(node); done.add(node)
    for start in sorted(edges):
        if start not in done: visit(start, [], set())
    return found


# ---- building the Spec ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _literal_cues() -> frozenset[str]:
    return frozenset(c for c, d in ptb_cues.vocabulary().items() if d.literal)


def _needs_reader(steps: Sequence[Mapping[str, Any]], literal: frozenset[str]) -> bool:
    """Some step has no way to be satisfied without the local model: no literal cue, act, signal, `*` or derived cue in it."""
    return any(not any(t == "*" or t.startswith(("act:", "sig:")) or t in DERIVED_CUES or t in literal for t in st["any"]) for st in steps)


def _build(raw: Mapping[str, Any], beh: "ptb_catalogue.Behaviour", literal: frozenset[str]) -> Spec:
    """A valid raw spec as a Spec, with the defaults filled in. Call it only on what validate() passed."""
    status = raw["status"]; raw_steps = raw.get("steps", [])
    steps = tuple(Step(who=s["who"], any=tuple(s["any"]), none=tuple(s.get("none", ())), min_p=float(s.get("min_p", DEFAULT_MIN_P)), within=int(s.get("within", DEFAULT_WITHIN)), k=s.get("k", "")) for s in raw_steps)
    counters = tuple(CounterRule(who=c["who"], any=tuple(c["any"]), where=c["where"], within=int(c["within"]), kappa=float(c["kappa"]), kind=c["kind"]) for c in raw.get("counters", ()))
    win = raw.get("window") or {"messages": max(1, len(steps)), "minutes": None}
    declared = set(raw.get("needs", ())); auto = status in RUNNABLE and _needs_reader(raw_steps, literal)
    return Spec(id=raw["id"], status=status, tier=beh.tier, family=raw["id"][0], kind=raw.get("kind", "single"), min_instances=int(raw.get("min_instances", 1)), steps=steps, scope=raw.get("scope", "episode"),
                window_messages=int(win["messages"]), window_minutes=None if win["minutes"] is None else int(win["minutes"]), counters=counters,
                reliability=float(raw.get("reliability", PLACEHOLDER_RELIABILITY)), needs=tuple(n for n in NEEDS if n in declared or (n == "reader" and auto)), target_required=bool(raw.get("target_required", True)),
                gap_minutes=raw.get("gap_minutes"), subsumes=tuple(raw.get("subsumes", ())), see_also=tuple(raw.get("see_also", ())), could_be=tuple(raw.get("could_be", ())), ask=raw.get("ask", ""),
                cannot_say=tuple(raw.get("cannot_say", ())), reason=raw.get("reason", ""))


def build_spec(raw: Mapping[str, Any], cat: "ptb_catalogue.Catalogue | None" = None, cue_ids: set[str] | None = None) -> Spec:
    """Validates one raw spec and returns it as a Spec. Raises SpecInvalid("spec_invalid:<id>") with the problems if it is not valid."""
    cat = cat if cat is not None else ptb_catalogue.load()
    ids = cue_ids if cue_ids is not None else set(ptb_cues.cue_ids())
    problems = validate(raw, cat, ids)
    if problems: raise SpecInvalid("spec_invalid:" + str(raw.get("id") if isinstance(raw, Mapping) else None), problems)
    return _build(raw, cat.behaviours[raw["id"]], _literal_cues())


# ---- the set ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

class LoadedSpecs:
    """The specs that were read, read-only. Implements ptb_types.SpecSet (version, sha256, get, runnable, all) and adds `files` (the files read), `missing_files`, `complete` (all four files read and every
    catalogue id present once) and `counts()`. `sha256` covers the version and the content of every spec by id (not the file names, order or spacing)."""
    __slots__ = ("version", "sha256", "files", "missing_files", "complete", "_by_id", "_all", "_runnable")

    def __init__(self, version: str, sha256: str, specs: Sequence[Spec], files: Sequence[str], missing_files: Sequence[str], complete: bool):
        self.version = version; self.sha256 = sha256; self.files = tuple(files); self.missing_files = tuple(missing_files); self.complete = bool(complete)
        self._all = tuple(sorted(specs, key=lambda s: s.id)); self._by_id = MappingProxyType({s.id: s for s in self._all}); self._runnable = tuple(s for s in self._all if s.status in RUNNABLE)

    def get(self, behaviour_id: str) -> Spec:
        """The spec of a behaviour. KeyError if there is none."""
        return self._by_id[behaviour_id]

    def runnable(self) -> tuple[Spec, ...]:
        """Specs with status active or shadow, in id order."""
        return self._runnable

    def all(self) -> tuple[Spec, ...]:
        """Every spec, deferred ones included, in id order."""
        return self._all

    def counts(self) -> dict[str, int]:
        return {s: sum(1 for x in self._all if x.status == s) for s in STATUSES}

    def __len__(self) -> int: return len(self._all)
    def __contains__(self, behaviour_id: object) -> bool: return behaviour_id in self._by_id


def read_file(path: Path) -> list[Any]:
    """The raw items of one spec file (a list, or the "specs" of {"version", "specs"}). SpecInvalid("spec_file:<file>:<why>"): unreadable (missing, not UTF-8, not JSON, repeated key, NaN), shape, version."""
    name = Path(path).name
    try: doc = _loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError): raise SpecInvalid(f"spec_file:{name}:unreadable") from None
    if isinstance(doc, list): return doc
    if isinstance(doc, dict) and set(doc) <= _CONTAINER_KEYS and isinstance(doc.get("specs"), list):
        if "version" in doc and doc["version"] != ptb_config.SPEC_VERSION: raise SpecInvalid(f"spec_file:{name}:version")
        return doc["specs"]
    raise SpecInvalid(f"spec_file:{name}:shape")


def load_from(directory: Path, *, catalogue: "ptb_catalogue.Catalogue | None" = None, cue_ids: Sequence[str] | None = None, require_complete: bool | None = None) -> LoadedSpecs:
    """Reads the spec files that exist in `directory`, validates every spec and returns the set. Not cached; load() is.
    `require_complete`: None checks that every catalogue id is present exactly once when all four files exist (the design's rule) and skips the check before that; True always checks; False never does.
    SpecInvalid codes: spec_file:<file>:<unreadable|shape|version|item|family:<id>>, spec_invalid:<id> (`problems` has the codes of validate(), or `subsumes_cycle:...`), spec_duplicate:<id>, spec_missing:<id>."""
    directory = Path(directory)
    cat = catalogue if catalogue is not None else ptb_catalogue.load()
    ids = set(cue_ids) if cue_ids is not None else set(ptb_cues.cue_ids())
    literal = _literal_cues()
    read: list[str] = []; missing: list[str] = []; raws: dict[str, Mapping[str, Any]] = {}; specs: list[Spec] = []
    for name, fams in SPEC_FILES.items():
        path = directory / name
        if not path.is_file(): missing.append(name); continue
        read.append(name)
        for i, raw in enumerate(read_file(path)):
            if not isinstance(raw, dict): raise SpecInvalid(f"spec_file:{name}:item")
            problems = validate(raw, cat, ids)
            if problems: raise SpecInvalid("spec_invalid:" + (raw["id"] if isinstance(raw.get("id"), str) else f"{name}#{i}"), problems)
            sid = raw["id"]
            if sid[0] not in fams: raise SpecInvalid(f"spec_file:{name}:family:{sid}")
            if sid in raws: raise SpecInvalid("spec_duplicate:" + sid)
            raws[sid] = raw; specs.append(_build(raw, cat.behaviours[sid], literal))
    for cyc in subsumes_cycles({sid: r.get("subsumes", ()) for sid, r in raws.items()})[:1]:
        raise SpecInvalid("spec_invalid:" + cyc[0], ["subsumes_cycle:" + ">".join(cyc)])
    absent = sorted(set(cat.behaviours) - set(raws))
    if absent and (require_complete is True or (require_complete is None and not missing)): raise SpecInvalid("spec_missing:" + absent[0], [f"spec_missing:{x}" for x in absent])
    digest = hashlib.sha256(_canon({"version": ptb_config.SPEC_VERSION, "specs": [raws[k] for k in sorted(raws)]}).encode("utf-8")).hexdigest()
    return LoadedSpecs(ptb_config.SPEC_VERSION, digest, specs, read, missing, not missing and not absent)


@lru_cache(maxsize=1)
def load() -> LoadedSpecs:
    """The spec set, read once per process from backend/data/ptb_specs/*.json. Raises SpecInvalid (a PtbError) with code `spec_invalid:<id>` on the first invalid spec. When all four files exist every catalogue id
    must be present exactly once (`spec_missing:<id>`, `spec_duplicate:<id>`); before that the set is partial (`complete` is False, `missing_files` lists what is not there yet)."""
    return load_from(SPEC_DIR)
