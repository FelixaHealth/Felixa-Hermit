"""Pre-toxic behaviour (PTB) cue core: the frozen cue vocabulary, the literal word rules, the per-message gating and the merge with the model's reading (design 2.4, 4.1 and 4.3).

A cue is a small reading of ONE message ("gui.guilt_appeal"), kept as numbers and never as words. The vocabulary is frozen as `ptb-cues-1`: backend/data/ptb_cue_ids.json lists the 90 ids with their group and kind
(`literal`: the word rules read it; `reader`: only the local model reads it), and backend/data/ptb_cues/<group>.json holds, for each cue of a group, its one-line definition (also used in the reader prompt), its prior
probability, its guarded word rules and the examples that are tests (at least 2 that must fire and 2 lookalikes that must not, for every literal cue). Changing the id list needs a CUE_VERSION bump.
The loader tolerates a group file that does not exist yet (the groups are written by different builders): its cues are in the vocabulary with an empty definition and no rules, and `missing_groups()` says so.
A group file that exists is validated at import and a problem stops the module with a PtbError code: a silently different vocabulary is worse than a stop.

Word rules are guarded like the existing guarded cues, and a little wider: quoted wording is removed first (PTB's own, wider quote reading, `_QUOTE`: guillemets, low-high quotes, backticks, <q> and [quote] tags, "> " lines,
single quotes that hold an apostrophe, up to 400 characters) and a match counts only when the 48 or 90 characters before it carry no negation and no reported speech (be_acts._guard_cue) and no negation of PTB's own (`_NEG`:
"nobody thinks you're lazy", "it isn't that ..."); a mild or medium hit of a few cues (`LAUGH_SOFTENS`) with laughter right next to it counts for nothing. They are unvalidated candidates with no measured accuracy; a missed or a false cue is expected. A cue is not a finding: the specs decide what a cue means and whether it counts.
`gate` then applies the stance and protected-activity facts already stored on the message by be_stance. Nothing here reads a database, a model or the network, and nothing keeps text.
Speed (read_rules): a rule is run on a message only when the message has the wording that every match of that rule must contain. That wording is read, once at load, off the parsed pattern (`_pieces`): a literal run, one
word of an alternation, a run of capitals inside `(?-i:`. It is a necessary condition and never more: a rule that passes is run exactly as before, and a rule that fails could not have matched, so the hits, strengths,
spans and their order are those of running every rule (tests/test_ptb_cues_equivalence.py compares the two on tens of thousands of messages). A pattern the parser cannot read, or a Python without the parser, makes
the rule run every time. The data files are not touched and no rule is added, removed or reworded.

Group file shape: {"group": "<g>", "version": "ptb-cues-1", "cues": [{"id", "definition", "literal", "prior_p" (0.55 to 0.90), "rules": [{"re", "k" (1 to 3), "guard" (default true), "unless_before" (optional)}],
"examples_ok", "examples_fine"}]}. Every cue of the group appears once, in any order; a reader-only cue has no rules and its examples are optional. Patterns are compiled case-insensitively; `(?-i:...)` switches that off for a
part. `unless_before` is a second pattern tried on the 80 characters before a match (SKIP_WINDOW): if it matches there, that match is dropped (used so that a speaker describing themselves is not a label). `validate_group(raw, group)`
lists the problems of one file and is what each group's own tests call.

Separate from the 90 cues: the wording of five existing act ids (punitive_silence, withholding_statement, exclusion_after_complaint, third_party_pressure, secrecy_request) that the engine reads ITSELF, in
backend/data/ptb_cues/act_words.json (see the last section: read_act_wording, read_acts, join_acts, act_fields, stored_acts). The shared act reader (be_acts) and the stance resolver (be_stance) are read, never
edited: for these five ids the engine's reading replaces the shared reader's (gated the same way), for every other act the shared reader's stands. No cue id and no act id is added; CUE_VERSION is unchanged."""
from __future__ import annotations
import hashlib, json, re
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping, Sequence
from . import be_acts, ptb_config
from .ptb_types import CueHit, PtbError

_DATA = Path(__file__).resolve().parent / "data"
IDS_FILE = _DATA / "ptb_cue_ids.json"
CUE_DIR = _DATA / "ptb_cues"

VOCABULARY_SIZE = 90                    # frozen for ptb-cues-1 (design 4.3); 51 of them are read by word rules
KINDS = ("literal", "reader")
LEVELS = (1, 2, 3)                      # strength of a cue in one message
PRIOR_MIN, PRIOR_MAX = 0.55, 0.90       # design 4.3: the range of a cue's prior probability
DEFAULT_PRIOR_P = 0.55                  # for a cue whose group file does not exist yet (never used for matching: it has no rules)
MAX_CUES = 8                            # at most this many cues are kept for one message (highest p x k)
MAX_READ_CHARS = 1200                   # the word rules read the first 1,200 characters of a message (the time budget is 5 ms with every group loaded); a caller can count the longer ones as partly read
BOTH_BONUS = 0.05; P_CEILING = 0.97     # rules and model agree: min(0.97, max + 0.05), source "b"
STANCE_GATES = ("quoted", "reported", "negated", "hypothetical", "fiction", "condemned", "figurative", "unclear")      # a stance that is not the speaker's own direct wording
_RULE_KEYS = {"re", "k", "guard", "unless_before"}
_CUE_KEYS = {"id", "definition", "literal", "prior_p", "rules", "examples_ok", "examples_fine"}
_MAX_RULE_CHARS = 1500; _MAX_DEFINITION = 160; _MAX_EXAMPLE = 300; _MAX_UNLESS = 400
SKIP_WINDOW = 80                        # characters before a match that a rule's "unless_before" looks at (80, so that "I locked my keys inside my car at the airport again. Great job, genius." is still read as the speaker's own mishap)


@dataclass(frozen=True, slots=True)
class CueDef:
    id: str; group: str; kind: str; definition: str; literal: bool; prior_p: float; examples_ok: tuple[str, ...]; examples_fine: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _Loaded:
    vocab: Mapping[str, CueDef]                     # all 90, in the order of ptb_cue_ids.json
    rules: tuple[tuple[str, Any, int, bool, Any], ...]   # (cue id, compiled rule, strength, guarded, compiled "unless_before" or None) in vocabulary order
    missing: tuple[str, ...]                        # groups whose data file does not exist yet
    sha256: str
    plan: Any = None                                # the speed plan of the rules (see _build_plan): which rule can match what; None only for a hand-made _Loaded


def _canon(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _read_json(path: Path, code: str) -> Any:
    try: return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError): raise PtbError(code) from None


def _load_ids() -> tuple[tuple[str, ...], dict[str, tuple[str, str]], str]:
    """(groups in order, {cue id: (group, kind)} in order, content hash) from ptb_cue_ids.json. Anything unexpected stops the module."""
    raw = _read_json(IDS_FILE, "cue_ids_file")
    try:
        if raw["version"] != ptb_config.CUE_VERSION: raise PtbError("cue_ids_version")
        groups = tuple(raw["groups"]); cues = raw["cues"]
        if len(set(groups)) != len(groups) or not all(isinstance(g, str) and g.isalpha() for g in groups): raise PtbError("cue_ids_groups")
        out: dict[str, tuple[str, str]] = {}
        for c in cues:
            cid, grp, kind = c["id"], c["group"], c["kind"]
            if grp not in groups or kind not in KINDS or tuple(c["levels"]) != LEVELS: raise PtbError("cue_ids_entry")
            if not isinstance(cid, str) or cid in out or cid.split(".", 1)[0] != grp or not re.fullmatch(r"[a-z]+\.[a-z_]+", cid): raise PtbError("cue_ids_entry")
            out[cid] = (grp, kind)
        if len(out) != raw["count"] or len(out) != VOCABULARY_SIZE: raise PtbError("cue_ids_count")
        digest = hashlib.sha256(_canon(cues).encode("utf-8")).hexdigest()
        if digest != raw["sha256"]: raise PtbError("cue_ids_hash")
    except PtbError: raise
    except (KeyError, TypeError, ValueError): raise PtbError("cue_ids_shape") from None
    return groups, out, digest


_GROUPS, _IDS, _SHA = _load_ids()


def validate_group(raw: Any, group: str) -> list[str]:
    """The problems of one group file ([] when it is valid). Never raises; used at import and by the tests of every group's builder."""
    bad: list[str] = []
    if not isinstance(raw, Mapping): return ["not_an_object"]
    if raw.get("group") != group: bad.append("group_mismatch")
    if raw.get("version") != ptb_config.CUE_VERSION: bad.append("version_mismatch")
    cues = raw.get("cues")
    if not isinstance(cues, list): return bad + ["cues_missing"]
    want = {cid for cid, (g, _k) in _IDS.items() if g == group}
    seen: set[str] = set()
    for c in cues:
        if not isinstance(c, Mapping): bad.append("cue_not_an_object"); continue
        cid = c.get("id")
        if cid not in want: bad.append(f"unknown_cue:{cid}"); continue
        if cid in seen: bad.append(f"duplicate:{cid}"); continue
        seen.add(cid); kind = _IDS[cid][1]; literal = kind == "literal"
        for k in c:
            if k not in _CUE_KEYS: bad.append(f"unknown_key:{cid}:{k}")
        d = c.get("definition")
        if not isinstance(d, str) or not d.strip() or "\n" in d or len(d) > _MAX_DEFINITION: bad.append(f"definition:{cid}")
        if c.get("literal") is not literal: bad.append(f"literal_flag:{cid}")
        p = c.get("prior_p")
        if isinstance(p, bool) or not isinstance(p, (int, float)) or not (PRIOR_MIN <= p <= PRIOR_MAX): bad.append(f"prior_p:{cid}")
        rules = c.get("rules", [])
        if not isinstance(rules, list): bad.append(f"rules_shape:{cid}"); rules = []
        if literal and not rules: bad.append(f"no_rules:{cid}")
        if not literal and rules: bad.append(f"reader_cue_has_rules:{cid}")
        for i, r in enumerate(rules):
            if not isinstance(r, Mapping) or not isinstance(r.get("re"), str) or not r["re"] or len(r["re"]) > _MAX_RULE_CHARS: bad.append(f"rule_shape:{cid}:{i}"); continue
            if set(r) - _RULE_KEYS: bad.append(f"rule_key:{cid}:{i}")
            if r.get("k") not in LEVELS or isinstance(r.get("k"), bool): bad.append(f"rule_k:{cid}:{i}")
            if "guard" in r and not isinstance(r["guard"], bool): bad.append(f"rule_guard:{cid}:{i}")
            try: rx = re.compile(r["re"], re.I)
            except re.error: bad.append(f"rule_regex:{cid}:{i}"); continue
            if rx.search("") or rx.search(" ") or rx.search("\n"): bad.append(f"rule_matches_nothing_or_everything:{cid}:{i}")
            if "unless_before" in r:
                ub = r["unless_before"]
                try:
                    if not isinstance(ub, str) or not ub or len(ub) > _MAX_UNLESS: raise re.error("shape")
                    re.compile(ub, re.I)
                except re.error: bad.append(f"rule_unless_before:{cid}:{i}")
        for key in ("examples_ok", "examples_fine"):
            ex = c.get(key, [])
            if not isinstance(ex, list) or not all(isinstance(x, str) and x.strip() and len(x) <= _MAX_EXAMPLE for x in ex): bad.append(f"{key}:{cid}"); continue
            if literal and len(ex) < 2: bad.append(f"{key}_fewer_than_2:{cid}")
    for cid in sorted(want - seen): bad.append(f"missing:{cid}")
    return bad


# ---- speed: a rule that provably cannot match is not run -------------------------------------------------------------------------------------------------------------------------------------------------

LOWER_FROM = 200                         # from this many characters on, the rules that never look at case run on the lower-cased message (shorter messages: the rule as compiled, on the message as written)
_LOWER: dict[Any, Any] = {}              # compiled rule -> the same rule compiled without IGNORECASE (for matching on lower-cased text), or None when the rule looks at case
_GRAM = 4                                # a required word of at least this many characters is looked up in a message by its rarest run of this many characters; shorter ones are looked for as they are
_MAX_NEED = 4                            # besides its rarest required wording (looked up through the index), at most this many further conditions are checked for a rule before it is run
_NEED_WORDS = 8                          # a further condition with more alternatives than this costs more to check than it saves
_NEED_CHANCE = 0.005                     # a condition that a message meets more often than this (a single letter, a space) is not worth checking
_LETTER = dict(zip("etaoinshrdlcumwfgypbvkjxqz ", (.127, .091, .082, .075, .07, .067, .063, .061, .06, .043, .04, .028, .028, .024, .024, .022, .02, .02, .019, .015, .01, .008, .0015, .0015, .001, .0007, .15)))


def _lowered(rx: Any) -> Any:
    """The rule compiled without IGNORECASE, for matching on the lower-cased message (about a quarter faster), or None when the rule must see the original case: it switches case on again (`(?-i`),
    or has an upper-case letter of its own (a literal capital or an A-Z class; escapes such as \\b and \\W are not letters), or repeats a group it matched (a back-reference compares the two copies letter for letter,
    which the lower-cased text, with a dotless i and a long s read as i and s, would change). Built once per rule."""
    try: return _LOWER[rx]
    except KeyError: pass
    pat = rx.pattern
    ok = bool(rx.flags & re.I) and "(?-i" not in pat and not re.search(r"\\[1-9]", pat) and not re.search(r"[A-Z]", re.sub(r"\\.", "", pat))
    out = re.compile(pat, rx.flags & ~re.I) if ok else None
    _LOWER[rx] = out
    return out


def _chance(s: str) -> float:
    """A rough chance that this wording is somewhere in an ordinary message (the product of its letters' frequencies): only used to put the rarest wording first."""
    p = 1.0
    for ch in s: p *= _LETTER.get(ch, .02)
    return p


def _sre_parser() -> Any:
    """The standard library's own regular-expression parser (re._parser; before Python 3.11 re.sre_parse), or None when this Python has neither: no rule is then skipped, every rule runs, as before."""
    return getattr(re, "_parser", None) or getattr(re, "sre_parse", None)


def _op(op: Any) -> str:
    return getattr(op, "name", None) or str(op)


def _char(ch: str, fold: bool) -> str | None:
    """A literal character of a pattern as it is looked for in the (lower-cased) message, or None when it cannot be relied on. Case is dropped for a pattern that ignores it; a character outside ASCII is used only
    when it has no case at all (an emoji, a punctuation mark), because the regex engine treats a few letters outside ASCII (dotless i, long s, Kelvin sign) as ASCII ones."""
    if ch.isascii(): return ch.lower() if fold else ch
    return ch if ch.lower() == ch and ch.upper() == ch else None


def _is_capital(av: Any) -> bool:
    """True for the class [A-Z] and nothing else."""
    try: return len(av) == 1 and _op(av[0][0]) == "RANGE" and tuple(av[0][1]) == (65, 90)
    except Exception: return False


def _need_chance(piece: Any) -> float:
    if isinstance(piece, int): return 0.04 * 0.1 ** (piece - 1)
    return sum(_chance(x) for x in piece)


def _pieces(seq: Any, fold: bool, cs: bool) -> list[Any]:
    """What EVERY match of this part of a pattern must contain, read off the parsed pattern. A list of conditions that must all hold; each is a frozenset of words (one of them must be in the message) or an int n (n capital
    letters A-Z in a row, in the message as written; only inside a part that is case sensitive, `cs`). Conservative by construction: a part that is optional, negated, looked up by position or not understood gives nothing,
    and a run of literals is cut at every part that is not a plain literal, so a word is only ever required where the pattern really spells it out. Zero-width parts (\\b, ^, lookarounds) take no text: they are skipped,
    the words of a positive lookaround are required too."""
    out: list[Any] = []; run: list[str] = []; caps = 0
    def flush() -> None:
        nonlocal caps
        if run: out.append(frozenset(("".join(run),))); run.clear()
        if caps: out.append(caps); caps = 0
    for op, av in seq:
        n = _op(op)
        if n == "LITERAL":
            ch = _char(chr(av), fold)
            if ch is None: flush(); continue
            if caps: flush()
            run.append(ch); continue
        if n == "IN" and cs and _is_capital(av):
            if run: flush()
            caps += 1; continue
        if n in ("AT", "ASSERT_NOT"): continue
        if n in ("MAX_REPEAT", "MIN_REPEAT", "POSSESSIVE_REPEAT") and av[0] >= 1 and len(av[2]) == 1:       # "o+" : at least one o, and the o's before it touch it
            (sop, sav), = list(av[2])
            if _op(sop) == "LITERAL":
                ch = _char(chr(sav), fold)
                if ch is not None:
                    if caps: flush()
                    run.append(ch * min(av[0], 3)); flush(); continue
            elif _op(sop) == "IN" and cs and _is_capital(sav):
                if run: flush()
                caps += min(av[0], 8); flush(); continue
        flush()
        if n == "ASSERT": out.extend(_pieces(av[1], fold, cs))
        elif n == "SUBPATTERN":
            add, dele = av[1], av[2]
            inner = False if add & re.I else (True if dele & re.I else cs)
            out.extend(_pieces(av[3], fold, inner))
        elif n in ("MAX_REPEAT", "MIN_REPEAT", "POSSESSIVE_REPEAT"):
            if av[0] >= 1: out.extend(_pieces(av[2], fold, cs))
        elif n == "ATOMIC_GROUP": out.extend(_pieces(av, fold, cs))
        elif n == "BRANCH":
            best: list[Any] = []
            for alt in av[1]:
                ps = _pieces(alt, fold, cs)
                words = [x for x in ps if not isinstance(x, int)]
                if words: best.append(min(words, key=_need_chance))
                elif ps: best.append(max(ps))
                else: best = []; break
            if best and all(isinstance(x, int) for x in best): out.append(min(best))
            elif best and not any(isinstance(x, int) for x in best): out.append(frozenset().union(*best))
    flush()
    return out


_NEEDS: dict[tuple[str, int], tuple[list[Any], Any]] = {}      # (pattern, flags) -> what _rule_needs found with the standard parser: a rule set that is loaded again (the tests do) is not parsed again


def _rule_needs(rx: Any, parser: Any) -> tuple[list[Any], Any]:
    """(conditions that every match of this rule must meet, strongest first; the rarest of the word conditions or None). [] when the pattern cannot be read: the rule then always runs."""
    if parser is not (getattr(re, "_parser", None) or getattr(re, "sre_parse", None)): return _read_needs(rx, parser)
    key = (rx.pattern, rx.flags)
    if key not in _NEEDS: _NEEDS[key] = _read_needs(rx, parser)
    return _NEEDS[key]


def _read_needs(rx: Any, parser: Any) -> tuple[list[Any], Any]:
    try:
        fold = bool(rx.flags & re.I)
        found = _pieces(parser.parse(rx.pattern, rx.flags), fold, not fold)
        words = {p for p in found if not isinstance(p, int)}
        caps = max((p for p in found if isinstance(p, int)), default=0)
        words = sorted((p for p in words if all(p)), key=lambda p: (_need_chance(p), sorted(p)))
        pieces: list[Any] = words + ([caps] if caps else [])
        pieces.sort(key=lambda p: (_need_chance(p), repr(sorted(p) if not isinstance(p, int) else p)))
        return pieces, (words[0] if words else None)
    except Exception:
        return [], None


@dataclass(frozen=True, slots=True)
class _Plan:
    rules: tuple[tuple[Any, ...], ...]               # (cue, rule, rule without IGNORECASE or None, strength, guarded, unless_before or None, conditions) in vocabulary order
    grams: frozenset[tuple[str, ...]]                # the keys under which required words are looked up
    by_gram: Mapping[tuple[str, ...], tuple[tuple[int, str], ...]]   # key -> (rule, required word) for the words that have this key as their rarest run of characters
    short: tuple[tuple[str, tuple[int, ...]], ...]   # required words shorter than a key, looked up as they are -> their rules
    always: tuple[int, ...]                          # rules with no required word (they are run on every message)


def _build_plan(rules: Sequence[tuple[str, Any, int, bool, Any]]) -> _Plan:
    """Once, at load: for every rule the conditions a message must meet before the rule can possibly match (_pieces), and the index that finds, for a message, the rules whose rarest required word it may contain.
    A condition is necessary, never sufficient: a rule that passes is simply run, as it always was. Nothing about a rule is decided here except 'cannot match'."""
    parser = _sre_parser(); entries: list[tuple[Any, ...]] = []; by_gram: dict[tuple[str, ...], list[tuple[int, str]]] = {}; short: dict[str, list[int]] = {}; always: list[int] = []
    for i, (cue, rx, k, guarded, skip) in enumerate(rules):
        pieces, first = _rule_needs(rx, parser) if parser is not None else ([], None)
        more = [p for p in pieces if p is not first and _need_chance(p) <= _NEED_CHANCE and (isinstance(p, int) or len(p) <= _NEED_WORDS)][:_MAX_NEED]
        entries.append((cue, rx, _lowered(rx), k, guarded, skip, tuple(_caps_check(p) if isinstance(p, int) else tuple(sorted(p)) for p in more)))
        if first is None: always.append(i); continue
        for w in sorted(first):
            if len(w) >= _GRAM: by_gram.setdefault(min((tuple(w[j:j + _GRAM]) for j in range(len(w) - _GRAM + 1)), key=lambda t: (_chance("".join(t)), t)), []).append((i, w))
            else: short.setdefault(w, []).append(i)
    return _Plan(tuple(entries), frozenset(by_gram), {g: tuple(v) for g, v in by_gram.items()}, tuple((w, tuple(v)) for w, v in sorted(short.items())), tuple(always))


_CAPS_RX: dict[int, Any] = {}


def _caps_check(n: int) -> Any:
    """The check for n capital letters A-Z in a row."""
    rx = _CAPS_RX.get(n)
    if rx is None: rx = _CAPS_RX[n] = re.compile("[A-Z]{%d}" % n)
    return rx


_PLANS: list[tuple[Any, _Plan]] = []     # (rules, plan) for a _Loaded that was made by hand without a plan: built once per rules tuple, the last few kept


def _plan_of(loaded: _Loaded) -> _Plan:
    """The speed plan of a loaded rule set: the one built with it by _load, or, for a _Loaded made without one, one built here once and kept."""
    if loaded.plan is not None: return loaded.plan
    for rules, plan in _PLANS:
        if rules is loaded.rules: return plan
    plan = _build_plan(loaded.rules); _PLANS.append((loaded.rules, plan)); del _PLANS[:-8]
    return plan


def _candidates(plan: _Plan, chk: str) -> list[int]:
    """The rules, in order, that a message may need to run: the rules with no required wording, and those with one required word that is really in `chk` (the message lower-cased): found by the rarest run of
    characters of that word first, so most of the 400-odd rules are never looked at."""
    found = set(plan.always)
    if len(chk) >= _GRAM:
        by_gram = plan.by_gram
        for g in plan.grams.intersection(zip(chk, chk[1:], chk[2:], chk[3:])):          # the keys that are in the message ...
            for i, w in by_gram[g]:
                if i not in found and w in chk: found.add(i)                             # ... and, of those, the rules whose required word really is
    for w, ids in plan.short:
        if w in chk: found.update(ids)
    return sorted(found)


def _holds(need: tuple[Any, ...], chk: str, plain: str) -> bool:
    """True when the message meets every condition of a rule (one of each set of words is in `chk`, the lower-cased message; each capital run is in `plain`)."""
    for piece in need:
        if piece.__class__ is tuple:
            for w in piece:
                if w in chk: break
            else: return False
        elif piece.search(plain) is None: return False
    return True


def _load(cue_dir: Path | None = None) -> _Loaded:
    """The vocabulary and the compiled word rules from the data files that exist. A missing group file is tolerated; an invalid one stops with PtbError("cue_file:<group>:<first problem>")."""
    base = CUE_DIR if cue_dir is None else cue_dir
    vocab: dict[str, CueDef] = {}; rules: list[tuple[str, Any, int, bool, Any]] = []; missing: list[str] = []
    for g in _GROUPS:
        path = base / f"{g}.json"
        if not path.exists():
            missing.append(g)
            for cid, (grp, kind) in _IDS.items():
                if grp == g: vocab[cid] = CueDef(cid, grp, kind, "", kind == "literal", DEFAULT_PRIOR_P, (), ())
            continue
        raw = _read_json(path, f"cue_file:{g}:unreadable")
        problems = validate_group(raw, g)
        if problems: raise PtbError(f"cue_file:{g}:{problems[0]}")
        by_id = {c["id"]: c for c in raw["cues"]}
        for cid, (grp, kind) in _IDS.items():
            if grp != g: continue
            c = by_id[cid]
            vocab[cid] = CueDef(cid, grp, kind, c["definition"].strip(), kind == "literal", round(float(c["prior_p"]), 4), tuple(c.get("examples_ok", ())), tuple(c.get("examples_fine", ())))
            for r in c.get("rules", ()):
                skip = re.compile(r["unless_before"], re.I) if r.get("unless_before") else None
                rules.append((cid, re.compile(r["re"], re.I), int(r["k"]), bool(r.get("guard", True)), skip))
    ordered = {cid: vocab[cid] for cid in _IDS}          # the order of ptb_cue_ids.json, whatever the order the groups were read in
    return _Loaded(MappingProxyType(ordered), tuple(rules), tuple(missing), _SHA, _build_plan(rules))


_LOADED = _load()


def vocabulary() -> Mapping[str, CueDef]:
    """The 90 cues in the order of ptb_cue_ids.json. A cue whose group file does not exist yet has an empty definition and no rules."""
    return _LOADED.vocab

def cue_ids() -> tuple[str, ...]:
    return tuple(_IDS)

def groups() -> tuple[str, ...]:
    return _GROUPS

def missing_groups() -> tuple[str, ...]:
    """Groups whose data file does not exist yet (the builders write them one after another). Empty when the vocabulary is complete."""
    return _LOADED.missing

def vocabulary_sha256() -> str:
    """Content hash of the frozen id list (what the reader prompt, the training data and the version hash tie to)."""
    return _SHA

def rule_count(cue: str) -> int:
    return sum(1 for r in _LOADED.rules if r[0] == cue)


class _One:
    """Presents a single, already found match to be_acts._guard_cue, so the guard is exactly the existing one and I still learn WHICH match survived."""
    __slots__ = ("m",)
    def __init__(self, m): self.m = m
    def finditer(self, _s): return iter((self.m,))


# Quoted wording is removed before the word rules run. be_acts._QUOTE (shared, not changed) knows straight and curly double quotes, and single quotes whose content has no apostrophe, up to 200 characters. Real quoting is wider:
# guillemets, German low-high quotes, backticks, <q> and [quote] tags, e-mail style "> " lines, single quotes that hold an apostrophe ('you're lazy'), and passages up to 400 characters.
_QUOTE = re.compile(r"\"[^\"]{3,400}?\"|“[^”]{3,400}?”|(?<![\w])'(?:[^']|'(?=\w)){3,400}?'(?![\w])|(?<![\w])‘(?:[^’]|’(?=\w)){3,400}?’(?![\w])"
                    r"|«[^»]{3,400}?»|»[^«]{3,400}?«|„[^“”]{3,400}?[“”]|`[^`\n]{3,400}?`|<q>[^<]{3,400}?</q>|\[quote[^\]]{0,60}\][\s\S]{3,400}?\[/quote\]|(?m:^[ \t]*>[ \t]+[^\n]{3,400}$)", re.I)


def _plain(src: str) -> str:
    return _QUOTE.sub(" ", src)


# Wording that follows a negation the shared guard does not know: "nobody thinks you're lazy", "it isn't that you're lazy", "it's not true that ...", "it's a myth that ...", "don't ever tell anyone that ...", "why do you think ...".
# The shared guard (be_acts._guard_cue) reads a fixed list of negators followed by at most three words; this adds the ones that introduce the wording as something to deny, to ask about or to forbid. The gap holds no comma, full stop or
# line break, so "you never listen, you're lazy" is untouched.
_NEG = re.compile(r"(?:\b(?:nobody|no ?one|noone)\b|n['’]t\s+(?:ever\s+)?(?:think|say|tell|call|believe|that|true|mean|want|let|allow|use|write)\b|\bnot\s+(?:true|that|the case|so)\b"
                  r"|\b(?:never|ever),?\s+(?:ever\s+)?(?:tell|say|call|let|allow|use|speak|talk|write|text|think)\b|\b(?:myth|untrue|false)\b|\bwho (?:says|said)\b|\bwhy (?:would|do you think|should)\b|\bis it true\b"
                  r"|\b(?:there['’]s|there is|is) no (?:reason|way|proof|evidence)\b|\bavoid\b)[^.!?\n,;]{0,40}$", re.I)

# Laughter right next to a mild or medium hit of some cues (LAUGH_SOFTENS) makes it banter: "Great job, genius 😂", "haha great job, genius", "you're lazy lolol". Strength 3 is never softened. A bare "lol" or "lmao" is left to the rules that carry their own
# guard for it; the per-rule guards read only a few spellings and only forward, so this one reads the repeated and spelled-out forms (haha, hehe, ha ha ha, lolol, lmaooo), emoticons and emoji, directly before or after the match.
_LAUGH = (r"(?:ha(?:ha)+h?|ha ha(?: ha)*|he(?:he)+|lo{2,}l+|lol(?:ol)+|lmao{2,}|xd|:-?[)dp]|;-?[)p]"
          "|[\U0001F602\U0001F923\U0001F606\U0001F605\U0001F60F\U0001F609\U0001F61C\U0001F604\U0001F643])")
_LAUGH_AFTER = re.compile(r"\W{0,3}" + _LAUGH + r"(?![a-z])", re.I)
_LAUGH_BEFORE = re.compile(r"(?<![a-z])" + _LAUGH + r"\W{0,3}$", re.I)


def _guard_ok(plain: str, m: Any) -> bool:
    """The shared negation and reported-speech guard (be_acts._guard_cue), plus the negations above, for one match."""
    return be_acts._guard_cue(plain, _One(m)) and _NEG.search(plain, max(0, m.start() - 60), m.start()) is None


# The cues whose wording laughter turns into banter. Baiting, tone policing and mockery are not in the list: the laughing face is part of how they are done ("Calm down 😂", "Why so mad? 😂").
LAUGH_SOFTENS = frozenset({"ctm.sarcasm", "ctm.label", "bla.person_focus", "dis.overreacting", "dis.shut_down"})


def _hit_ok(plain: str, m: Any, k: int, skip: Any, cue: str = "") -> bool:
    """Whether a match that passed the guard still counts: not when the rule's `unless_before` pattern is in the SKIP_WINDOW characters before it, and not (for strength 1 and 2 of the cues in LAUGH_SOFTENS) when laughter is right next to it."""
    st = m.start()
    if skip is not None and skip.search(plain[max(0, st - SKIP_WINDOW):st]): return False
    return k >= 3 or cue not in LAUGH_SOFTENS or (_LAUGH_AFTER.match(plain, m.end()) is None and _LAUGH_BEFORE.search(plain, max(0, st - 14), st) is None)


def _quote_map(src: str) -> tuple[list[int], list[int]]:
    """_plain replaces each quoted passage by one space. Returns (plain offsets after each blank, characters removed so far) so a match offset can be mapped back to the original text."""
    marks: list[int] = []; removed: list[int] = []; total = 0
    for m in _QUOTE.finditer(src):
        marks.append(m.start() - total + 1); total += (m.end() - m.start()) - 1; removed.append(total)
    return marks, removed


def _rank(h: CueHit) -> tuple[float, str]:
    return (-h.p * h.k, h.cue)


def read_rules(text: str) -> tuple[CueHit, ...]:
    """The cues the literal word rules find in one message: at most one hit per cue (the strongest rule that fired; the first in file order on a tie), probability = the cue's prior, source "r", at most 8 cues (highest p x k first).
    Quoted wording is ignored (the wider PTB quote reading, _QUOTE) and so are matches that follow a negation or reported speech (be_acts._guard_cue and PTB's own negations, _NEG), and a rule may add `unless_before`: a pattern that, found
    in the 80 characters before a match, drops that match (for example a speaker describing themselves); a mild or medium hit of a cue in LAUGH_SOFTENS with laughter right next to it is dropped too (_LAUGH). The span is the match as offsets into `text` as given, or None when the match ends beyond the
    first EXCERPT_MAX_CHARS characters: a caller that keeps an excerpt passes the text it will keep. Pure, at most 5 ms per message, never raises; "" gives ().
    Speed: a rule is run only when the message has the wording every match of that rule must contain (_build_plan); a rule that cannot match is not run, and the result is the one the rules would give if all were run."""
    try:
        if not isinstance(text, str) or not text.strip(): return ()
        src = text[:MAX_READ_CHARS]; plain = _plain(src); n = len(plain)
        plan = _plan_of(_LOADED); rules = plan.rules
        low = plain.lower()
        if len(low) == n:
            use_low = n >= LOWER_FROM                                    # short messages are read as they are: lower-casing them would not pay
            chk = low if low.isascii() else low.replace("\u0131", "i").replace("\u017f", "s")      # the engine reads a dotless i and a long s as i and s, so the wording is looked for as such
            low = chk                                                    # ... and the case-free rules run on that text too (same length, so every offset is unchanged): a long message spelled with them is read like a short one
            order: Sequence[int] = _candidates(plan, chk); filtered = True
        else:                                                            # a letter whose lower case has another length (a few non-English capitals): the rules read the original text, all of them
            use_low = False; chk = ""; order = range(len(rules)); filtered = False
        best: dict[str, tuple[int, int, int]] = {}                        # cue -> (strength, start, end) in plain offsets
        guarded_at: dict[int, bool] = {}                                  # start of a match -> whether the guard lets it through (it looks only at the text before the start, so every rule shares it)
        for i in order:
            cue, rx, lx, k, guarded, skip, need = rules[i]
            cur = best.get(cue)
            if cur is not None and cur[0] >= k: continue              # a rule that cannot raise the strength is not worth running
            if filtered and need and not _holds(need, chk, plain): continue
            rr, ss = (lx, low) if use_low and lx is not None else (rx, plain)       # same offsets in both texts
            m = rr.search(ss)
            while m is not None:
                st = m.start(); ok = True
                if guarded:
                    ok = guarded_at.get(st)
                    if ok is None: ok = guarded_at[st] = _guard_ok(plain, m)
                if ok and _hit_ok(plain, m, k, skip, cue):
                    best[cue] = (k, st, m.end()); break
                m = rr.search(ss, m.end())
        if not best: return ()
        marks, removed = _quote_map(src) if n != len(src) else ([], [])
        def orig(o: int) -> int:
            i = bisect_right(marks, o); return o + (removed[i - 1] if i else 0)
        limit = ptb_config.EXCERPT_MAX_CHARS; voc = _LOADED.vocab; out = []
        for cue, (k, s, e) in best.items():
            os_, oe = orig(s), orig(e)
            out.append(CueHit(cue, voc[cue].prior_p, k, "r", (os_, oe) if oe <= limit else None))
        out.sort(key=_rank)
        return tuple(out[:MAX_CUES])
    except Exception:                                                  # content never raises
        return ()


def gate(hits: Sequence[CueHit], feat: Mapping[str, Any]) -> tuple[tuple[CueHit, ...], tuple[str, ...]]:
    """Applies the stance and protected-activity facts stored on the message (be_acts / be_stance features: `st`, `pa`) to its cues. Returns (kept hits, gate ids).
    ALL cues are dropped when `st` names a frame that is not the speaker's own direct wording (quoted, reported, negated, hypothetical, fiction, condemned, figurative, unclear; any other word counts as unclear)
    or when `pa` is not empty (a protected activity: disclosing one's own experience, reporting, asking for help, ...). The gate ids are the stance word and "pa" (both when both apply; none when nothing was removed).
    A message with no `st` is the speaker's own wording; a missing `feat` removes nothing. Protected activity is never a finding."""
    kept = tuple(hits or ())
    if not kept: return (), ()
    f = feat if isinstance(feat, Mapping) else {}
    ids: list[str] = []
    st = f.get("st")
    if st and st != "endorsed": ids.append(st if st in STANCE_GATES else "unclear")
    if f.get("pa"): ids.append("pa")
    return ((), tuple(ids)) if ids else (kept, ())


def _clean(h: Any) -> CueHit | None:
    """A hit as the merge accepts it: a known cue, a probability in 0..1, a strength in 1..3. Anything else is skipped, never raised on."""
    try:
        if not isinstance(h, CueHit) or h.cue not in _LOADED.vocab: return None
        p = float(h.p)
        if p != p: return None
        return CueHit(h.cue, min(1.0, max(0.0, p)), min(3, max(1, int(h.k))), h.src, h.span)
    except Exception:
        return None


def merge(rule_hits: Sequence[CueHit], model_hits: Sequence[CueHit]) -> tuple[CueHit, ...]:
    """The cues of one message from the word rules and from the model. The same cue from both: p = min(0.97, max(p) + 0.05), the larger strength, source "b", the span of the rules' hit when there is one.
    A cue from one side keeps its own hit (the highest p when it repeats). A cue id outside the vocabulary is skipped. At most 8 cues are kept (highest p x k, then the cue id)."""
    side: list[dict[str, CueHit]] = [{}, {}]
    for i, hits in enumerate((rule_hits, model_hits)):
        for raw in hits or ():
            h = _clean(raw)
            if h is not None and (h.cue not in side[i] or h.p > side[i][h.cue].p): side[i][h.cue] = h
    out = []
    for cue in side[0].keys() | side[1].keys():
        r, m = side[0].get(cue), side[1].get(cue)
        if r is not None and m is not None:
            out.append(CueHit(cue, round(min(P_CEILING, max(r.p, m.p) + BOTH_BONUS), 4), max(r.k, m.k), "b", r.span if r.span is not None else m.span))
        else:
            out.append(r if r is not None else m)
    out.sort(key=_rank)
    return tuple(out[:MAX_CUES])


# ---- the engine's own reading of five existing act ids (PTB-owned wording; the shared act reader is not changed) --------------------------------------------------------------------------------

ACT_WORDS_FILE = CUE_DIR / "act_words.json"
ACT_WORDS_VERSION = "ptb-acts-1"        # the version of the stored `av` and `a` of features["ptb"]; a row without `av`, or with another value, keeps the shared reader's acts (it has none of the five, or was stored before this reading)
ACT_IDS = ("punitive_silence", "withholding_statement", "exclusion_after_complaint", "third_party_pressure", "secrecy_request")      # a closed set: real be_acts ids, never a Safety hand-off act
_ACT_HANDOFF = frozenset({"threat", "exposure_threat", "document_hold"})
_ACT_KEYS = {"id", "definition", "rules", "examples_ok", "examples_fine"}
_MAX_ACT_RULE = 4000                    # characters of a rule once its parts are in place
_PART = re.compile(r"\{\{([a-z_]+)\}\}")


@dataclass(frozen=True, slots=True)
class ActWord:
    id: str; definition: str; rules: tuple[str, ...]; examples_ok: tuple[str, ...]; examples_fine: tuple[str, ...]      # `rules` are the patterns with their parts in place


def _expand(pattern: str, parts: Mapping[str, str]) -> str | None:
    """The pattern with every {{name}} replaced by that part (a part may use the parts before it), or None when a name is unknown or the nesting is deeper than four levels."""
    for _ in range(5):
        if not _PART.search(pattern): return pattern
        miss = [n for n in _PART.findall(pattern) if n not in parts]
        if miss: return None
        pattern = _PART.sub(lambda m: parts[m.group(1)], pattern)
    return None if _PART.search(pattern) else pattern


def validate_act_words(raw: Any) -> list[str]:
    """The problems of the act-wording file ([] when it is valid). Never raises; used at import and by the tests. The five acts must be exactly ACT_IDS, each a real be_acts id, none a Safety hand-off act; every rule must
    compile with its parts in place, be bounded in size and match neither an empty message nor a blank one; each act has at least 2 examples that must fire and 2 lookalikes that must not (the tests run them)."""
    bad: list[str] = []
    if not isinstance(raw, Mapping): return ["not_an_object"]
    if set(raw) - {"version", "note", "parts", "acts"}: bad.append("unknown_key")
    if raw.get("version") != ACT_WORDS_VERSION: bad.append("version_mismatch")
    parts = raw.get("parts")
    if not isinstance(parts, Mapping) or not all(isinstance(k, str) and re.fullmatch(r"[a-z_]+", k) and isinstance(v, str) and v for k, v in parts.items()): bad.append("parts_shape"); parts = {}
    done: dict[str, str] = {}
    for name, body in parts.items():            # a part may use the parts defined before it
        full = _expand(body, done)
        if full is None: bad.append(f"part_unresolved:{name}"); continue
        try: re.compile(full, re.I)
        except re.error: bad.append(f"part_regex:{name}"); continue
        done[name] = full
    acts = raw.get("acts")
    if not isinstance(acts, list): return bad + ["acts_missing"]
    seen: set[str] = set()
    for a in acts:
        if not isinstance(a, Mapping): bad.append("act_not_an_object"); continue
        aid = a.get("id")
        if aid not in ACT_IDS or aid in _ACT_HANDOFF or aid not in be_acts.BY_ID: bad.append(f"unknown_act:{aid}"); continue
        if aid in seen: bad.append(f"duplicate:{aid}"); continue
        seen.add(aid)
        for k in a:
            if k not in _ACT_KEYS: bad.append(f"unknown_key:{aid}:{k}")
        d = a.get("definition")
        if not isinstance(d, str) or not d.strip() or "\n" in d or len(d) > _MAX_DEFINITION: bad.append(f"definition:{aid}")
        rules = a.get("rules")
        if not isinstance(rules, list) or not rules: bad.append(f"rules_shape:{aid}"); rules = []
        for i, r in enumerate(rules):
            if not isinstance(r, Mapping) or set(r) != {"re"} or not isinstance(r["re"], str) or not r["re"] or len(r["re"]) > _MAX_RULE_CHARS: bad.append(f"rule_shape:{aid}:{i}"); continue
            full = _expand(r["re"], done)
            if full is None or len(full) > _MAX_ACT_RULE: bad.append(f"rule_parts:{aid}:{i}"); continue
            try: rx = re.compile(full, re.I)
            except re.error: bad.append(f"rule_regex:{aid}:{i}"); continue
            if rx.search("") or rx.search(" ") or rx.search("\n"): bad.append(f"rule_matches_nothing_or_everything:{aid}:{i}")
        for key in ("examples_ok", "examples_fine"):
            ex = a.get(key)
            if not isinstance(ex, list) or len(ex) < 2 or not all(isinstance(x, str) and x.strip() and len(x) <= _MAX_EXAMPLE for x in ex): bad.append(f"{key}:{aid}")
    for aid in ACT_IDS:
        if aid not in seen: bad.append(f"missing:{aid}")
    return bad


def _load_act_words(path: Path | None = None) -> tuple[Mapping[str, ActWord], tuple[tuple[str, tuple[Any, ...]], ...]]:
    """(the five acts, their compiled rules in ACT_IDS order, each as (rule, the same rule without IGNORECASE or None)). An unreadable or invalid file stops the module with PtbError("act_words:<first problem>"): wording that silently differs is worse than a stop."""
    raw = _read_json(ACT_WORDS_FILE if path is None else path, "act_words:unreadable")
    problems = validate_act_words(raw)
    if problems: raise PtbError(f"act_words:{problems[0]}")
    done: dict[str, str] = {}
    for name, body in raw["parts"].items(): done[name] = _expand(body, done) or ""
    by_id = {a["id"]: a for a in raw["acts"]}; words: dict[str, ActWord] = {}; compiled: list[tuple[str, tuple[Any, ...]]] = []
    for aid in ACT_IDS:
        a = by_id[aid]; full = tuple(_expand(r["re"], done) or "" for r in a["rules"])
        words[aid] = ActWord(aid, a["definition"].strip(), full, tuple(a["examples_ok"]), tuple(a["examples_fine"]))
        compiled.append((aid, tuple((rx, _lowered(rx)) for rx in (re.compile(p, re.I) for p in full))))
    return MappingProxyType(words), tuple(compiled)


_ACT_WORDS, _ACT_RULES = _load_act_words()


def act_words() -> Mapping[str, ActWord]:
    """The five acts whose wording the engine reads itself, in ACT_IDS order."""
    return _ACT_WORDS


# Someone reporting what a controlling person said ("my manager told me not a word to anyone", "my ex used to say: nobody needs to know about us") is not making the request. The shared act guard knows
# "he/she/they/someone/you/i said ..." within 48 characters and nothing else. The stance resolver's wider reading (be_acts._guard_cue) is not used for acts: it reads any word followed by "said" as reported speech, and "Whatever is
# said at this table never leaves the room" is a request. These are the forms the shared guard misses (my X, the X, addressed to me or us, habitual), tried on the 90 characters before a match.
_ACT_REPORTED = re.compile(r"(?:\b(?:my \w+|the \w+|he|she|they|someone|somebody|people|everyone)\b(?: \w+){0,2}? (?:(?:always|often|also|once|just) )?(?:said|says|told|tells|texted|wrote|writes|messaged|asked|used to (?:say|tell)|keeps? (?:saying|telling)|kept (?:saying|telling))\b"
                           r"|\b(?:told|tells|telling|said to|asked) (?:me|us)\b)[^.?!]{0,60}$", re.I)

# Secrecy that is about a surprise, a gift or a business embargo is not the request this act stands for ("we are planning a surprise party for Dad", "covered by an NDA until the launch", "keep it under wraps until the launch",
# "what happens in Vegas"), nor is the closing line of an e-mail footer ("if you are not the intended recipient, please delete this message") or a wording change in a design ("delete the conversation view from the mock-up").
# The surprise, gift and NDA wording used to sit in the counter cue cnt.clarify, where it lowered the confidence of 72 specs that have nothing to do with secrecy; it is read here, on the same message, instead.
_BENIGN_SECRECY = re.compile(r"\bsurprise (?:party|parties|gift|present|birthday|dinner|trip|visit|proposal|reveal|announcement)s?\b|\buntil (?:she|he|they) (?:opens?|unwraps?|finds? out)\b|\bso (?:she|he|they) (?:won['’]?t|doesn['’]?t|don['’]?t|can['’]?t) (?:find out|guess|suspect|spoil)\b"
                             r"|\b(?:gift|present)s? (?:for|to) (?:her|him|them|mum|mom|dad|grandma|grandpa)\b|\b(?:under|covered by|bound by|subject to|signed) (?:an? |the |our )?(?:nda|non-?disclosure(?: agreement)?|confidentiality (?:agreement|clause)|embargo)\b"
                             r"|\bembargoed until\b|\bconfidential until (?:the |our )?(?:launch|announcement|release|signing|go-?live)\b|\buntil (?:the |our )?(?:announcement|launch|release|reveal|go-?live|signing|embargo|press release)\b"
                             r"|\bwhat happens in vegas\b|\bintended recipient\b|\breceived this (?:message|e-?mail|email|transmission) in error\b|\bnotify the sender\b|\bmock-?ups?\b|\bwireframes?\b", re.I)


def _guard_act(plain: str, rx: Any) -> bool:
    """True when a match of an act rule survives the guards: the shared negation and reported-speech guard (be_acts._guard, as before) and the forms above."""
    for m in rx.finditer(plain):
        if be_acts._guard(plain, _One(m)) and _ACT_REPORTED.search(plain, max(0, m.start() - 90), m.start()) is None: return True
    return False


def read_act_wording(text: str) -> tuple[str, ...]:
    """The act ids of ACT_IDS whose wording is in one message, before any stance or protected-activity gate. Quoted wording is ignored, and so are matches that follow a negation or reported speech: the checks the shared reader
    applies to its acts (be_acts._plain for quotes, be_acts._guard for negation and reported speech) and, besides, the reported forms it misses (_guard_act). A secrecy request in a message that is about a surprise, a gift, an embargo or an e-mail footer is not
    one (_BENIGN_SECRECY). Pure, never raises; "" gives (). In ACT_IDS order."""
    try:
        if not isinstance(text, str) or not text.strip(): return ()
        plain = be_acts._plain(text[:MAX_READ_CHARS])
        low = plain.lower() if len(plain) >= LOWER_FROM else ""            # a long message is read lower-cased by the rules that never look at case (about a quarter faster), as read_rules does
        if len(low) != len(plain): low = ""
        elif not low.isascii(): low = low.replace("ı", "i").replace("ſ", "s")      # the engine reads a dotless i and a long s as i and s (same length: nothing else changes)
        found = tuple(aid for aid, rules in _ACT_RULES if any(_guard_act(low, lx) if (low and lx is not None) else _guard_act(plain, rx) for rx, lx in rules))
        if "secrecy_request" in found and _BENIGN_SECRECY.search(plain): found = tuple(a for a in found if a != "secrecy_request")
        return found
    except Exception:                                                  # content never raises
        return ()


def read_acts(text: str, feat: Mapping[str, Any] | None) -> tuple[str, ...]:
    """The engine's reading of the five acts of ACT_IDS in one message: the wording (read_act_wording), then the stance and protected-activity facts stored on the message, applied exactly as be_stance.gate
    applies them to these same acts (they are all risk acts: quoted, reported, hypothetical, fiction, condemned, figurative and unclear wording is dropped, so is a message whose stance was never resolved, and a
    protected activity removes a secrecy request). `feat` is the stored be_acts / be_stance feature dict of the message. The caller joins this with the shared reader's other acts (join_acts). Never raises."""
    try:
        found = read_act_wording(text)
        if not found: return ()
        from . import be_stance
        kept, _sig, _excluded = be_stance.gate(dict(feat) if isinstance(feat, Mapping) else {}, set(found), set())
        return tuple(a for a in ACT_IDS if a in kept)
    except Exception:
        return ()


def join_acts(shared: Any, own: Any) -> frozenset[str]:
    """The acts of one message as the engine uses them: the shared reader's acts (already gated) WITHOUT the five of ACT_IDS, plus `own` (read_acts, or what was stored) limited to those five. For these five ids the
    engine's own reading replaces the shared reader's, whatever the shared reader found; every other act is the shared reader's. A Safety hand-off act can never come through `own`."""
    keep = {a for a in (shared or ()) if isinstance(a, str) and a not in ACT_IDS}
    return frozenset(keep | {a for a in (own or ()) if a in ACT_IDS})


def act_fields(own: Sequence[str], shared: Any = ()) -> dict[str, Any]:
    """The keys that go into the features["ptb"] of a message that was read (status ok), for the five acts the engine reads itself: {} when neither the engine's reading (`own`) nor the shared reader's stored acts
    (`shared`) include one of the five (nothing to add and nothing to replace: the stored dict stays exactly as it was), else {"av": ACT_WORDS_VERSION}, which says "the engine read these five itself for
    this message", and {"a": [ids in ACT_IDS order]} when it found any. Ids and a version, nothing else."""
    kept = [a for a in ACT_IDS if a in set(own or ())]
    if not kept and not {a for a in (shared or ()) if a in ACT_IDS}: return {}
    out: dict[str, Any] = {"av": ACT_WORDS_VERSION}
    if kept: out["a"] = kept
    return out


def stored_acts(ptb: Any) -> frozenset[str] | None:
    """The acts of ACT_IDS that a stored features["ptb"] dict carries, or None when this row was not read with the current act wording (no `av`, another version, a bad value): then the shared reader's acts stand as
    they were stored, and this is never an error. An empty set means: read, and none of the five found (the shared reader's reading of those five is then not used). Only ids of ACT_IDS are returned."""
    try:
        if not isinstance(ptb, Mapping) or ptb.get("av") != ACT_WORDS_VERSION: return None
        a = ptb.get("a", [])
        if not isinstance(a, (list, tuple)): return None
        return frozenset(x for x in a if isinstance(x, str) and x in ACT_IDS)
    except Exception:
        return None
