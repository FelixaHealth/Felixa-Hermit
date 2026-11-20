"""The Hermit AI reader, first version. It reads a chat with an AI instead of word rules, in one pass of up to three layers, each with its OWN closed list of codes (one prompt cannot hold them all: see `prompt_sizes`):
  1. cues        the 90 behaviour cues of engine/ptb_catalogue.py (engine/ptb_prompt.py, ptb_reader.py: sparse answer, strength k 1-3, sureness p 1-4)
  2. escalation  ESC-01 to ESC-10, ESC-14 and the stop request BND (escalation_ai.py). The Toxic library (felixa_safety/toxic_library.py) is definitions only and names ESC-02, ESC-05 and ESC-10, so it has no prompt of its own
  3. high_risk   coercion acts (FBI-001 to FBI-012 are worked out from them), violence acts V01-V07 and hate acts H01-H08 (felixa_safety/coercion.py, hate.py): two prompts (coercion, violence and hate) and, as in safety_ai.py, a second look for every hate act
What stays the same as engine/ptb_reader.py: only closed codes; a message above `seen` is `missing`, never clean; one retry of an unusable window with its unread messages split in halves (a call that fails outright is not retried);
after `breaker` failed windows in a row the rest is `unavailable` (a fatal fault such as no login stops at once); nothing raises, a bad window gets a reason code and the other windows go on. Calls 2 and 3 keep the
dense shape their own validators already check (one entry for every message read, plus `seen`); only call 1 is sparse.
What the AI may and may not do: it only proposes codes. A made-up code is dropped. A message the AI gave no entry for is "not read", never counted as calm. It never says a stage, a trajectory or a sentence for the page. The code checks every
proposal (the words of a High Risk act must be in the message, and the author must mean it).
Replacement rule (owner, 2026-11-19): no word-rule screen is needed. A message the old hand-off screen would have set aside (`hand`) is read like any other. Everything is read (owner, 2026-11-19): a pasted block, a contact-only line and a list block too, so `skipped` does not happen for a message. High Risk says what it did not read: `not_read["high_risk"]`, `high_risk_complete` and `notice`.
Privacy: every prompt goes through callers._outgoing BEFORE the caller sees it (contact details hidden, names too when the caller hides them); the real callers do it again, which changes nothing. Nothing is stored or logged here. The result holds codes,
numbers and statuses; the High Risk acts also hold the few words (at most 160 characters) the proof needs, in memory only, so the page's wiring must not keep them.
Cloud consent (kept from main.py / safety_ai.py): the Claude login (claude_cli) sends text to Anthropic, so it is refused with reason `consent_required` unless `consent is True` (the tick whose words are main.CONSENT_TEXT["claude_cli"]).
No other cloud engine is allowed. The local Ollama needs no tick. Unvalidated: no accuracy of this reader has been measured."""
from __future__ import annotations
import asyncio, inspect, time
from collections import Counter
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Callable, Mapping, Sequence

from . import callers, escalation_ai, hints, tracks_ai
from .engine import ptb_config, ptb_prompt, ptb_reader
from .felixa_safety import coercion as C, hate as H

READER_VERSION = "hermit-reader-0.1"
LAYERS = ("cues", "escalation", "high_risk")
ENGINES = ("claude_cli", "ollama")              # the only two the Safety passes accept
DEFAULT_ENGINE = "claude_cli"                   # owner decision 2026-11-19; its readings are the teacher examples (tracks_teach.py, empathy_teach.py); the tick is still needed
CLOUD = frozenset({"claude_cli"})
BREAKER = 2                                     # failed windows in a row before the rest of a layer is `unavailable` (the engine's default)
RETRY = 1
CALL_FAILED = frozenset({"timeout", "unavailable", "call_failed"})          # a call that failed outright: not retried
UNUSABLE = {"empty": "unparsable", "not_json": "unparsable", "wrong_shape": "unparsable", "no_match": "unparsable"}
NOTICE = "High Risk could not read {n} of {total} messages. Nobody has checked them, so do not take silence as safe."


@dataclass(frozen=True, slots=True)
class HermitRead:
    messages: int
    status: Mapping[str, Mapping[int, str]]     # layer -> message number -> ok | missing | unparsable | skipped | unavailable (only the layers that were asked for)
    cues: Mapping[int, tuple]                   # message number -> CueHit tuple (cue id, p, k, "l"), only messages with a cue
    escalation: tuple                           # candidates {"n", "codes", "intensity", "target", "stance", "source", "source_ref"} for felixa_core to check
    coercion_facts: tuple                       # High Risk acts that passed the proof (felixa_safety.coercion.verify)
    hate_facts: tuple                           # the same for violence and hate
    hate_confirmed: frozenset                   # (n, act) the second look said yes to
    not_read: Mapping[str, tuple]               # layer -> numbers of messages that FAILED to be read (not the skipped ones)
    high_risk_complete: bool
    notice: str | None                          # plain words when High Risk missed messages, else None
    coverage: Mapping[str, Any]                 # per layer: counts of each status, calls, retries, windows_ok, windows_failed, reasons (codes only)
    info: Mapping[str, Any]                     # reader_version engine model vocab_version prompt_hash refused


@dataclass(slots=True)
class _Try:
    read: set
    facts: list
    reason: str | None = None
    code: str | None = None


class _Guard:
    """The caller of ONE layer: masks the text of every prompt first (callers._outgoing), counts calls and error codes. Same interface as callers.py: async (system, user, model, schema) -> (text, meta)."""
    def __init__(self, caller: Any, count: Counter, codes: Counter) -> None:
        self.caller, self.count, self.codes = caller, count, codes

    async def __call__(self, system: str, user: str, model: str, schema: dict | None) -> Any:
        system, user = callers._outgoing(self.caller, system), callers._outgoing(self.caller, user)
        self.count["calls"] += 1
        try:
            r = self.caller(system, user, model, schema)
            return await r if inspect.isawaitable(r) else r
        except callers.LlmError as e:
            self.codes[e.code] += 1; raise
        except asyncio.CancelledError:
            raise
        except Exception:
            self.codes["call_failed"] += 1; raise


def consent_problem(engine: str, consent: Any) -> str | None:
    """None when the engine may be used, else a code: engine_not_allowed, or consent_required (the Claude login without the tick that the text may go to Anthropic)."""
    if engine not in ENGINES: return "engine_not_allowed"
    if engine in CLOUD and consent is not True: return "consent_required"
    return None


def prompt_sizes() -> dict[str, dict[str, int]]:
    """What one call of each kind holds, in characters of the fixed part (system text, answer schema) and of a full window of 14 messages of 400 characters with 3 of context. `tokens` is chars / 4, a rough figure
    for English: a real count needs a model call. Measured, not guessed, so a later change of a prompt shows here."""
    import json
    user = 17 * (400 + 12)
    rows = {"cues": (ptb_prompt.system_prompt("base"), ptb_prompt.json_schema(14)), "cues_tuned": (ptb_prompt.system_prompt("tuned"), ptb_prompt.json_schema(14)), "escalation": (escalation_ai.system_prompt(), escalation_ai.SCHEMA),
            "coercion": (C.system_prompt(), C.SCHEMA), "hate": (H.system_prompt(), H.SCHEMA), "hate_confirm": (H.confirm_prompt(), {})}
    out = {k: {"system": len(s), "schema": len(json.dumps(sc)) if sc else 0} for k, (s, sc) in rows.items()}
    for k, v in out.items(): v["call"] = v["system"] + user if k != "hate_confirm" else v["system"] + 2000; v["tokens"] = v["call"] // 4
    out["merged"] = {"system": sum(out[k]["system"] for k in ("cues", "escalation", "coercion", "hate")), "schema": sum(out[k]["schema"] for k in ("cues", "escalation", "coercion", "hate"))}
    out["merged"]["call"] = out["merged"]["system"] + user; out["merged"]["tokens"] = out["merged"]["call"] // 4
    return out


def _open(prepared: Sequence[Mapping]) -> list[dict]:
    """Every message is read (owner, 2026-11-19): no hand-off screen, and a pasted block, a contact-only line or a list block is read too. Their text is masked like all text (callers._outgoing) and cut like all text (400 characters for the cues)."""
    return [{**m, "hand": False, "pasted": False, "contact": False, "block": False} for m in prepared]


def _shown(prepared: Sequence[Mapping], idx: Sequence[int], lead: int) -> list[int]:
    return list(range(max(0, idx[0] - lead), idx[-1] + 1))


# ---- layer 1: cues ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

async def _cues(prep: list[dict], guard: _Guard, model: str, opts: ptb_reader.ReaderOpts) -> tuple[dict[int, str], dict[int, tuple], Counter, Counter]:
    turns = [ptb_reader.ReaderTurn(m["label"], hints.shown_line(m), tracks_ai.readable(m)) for m in prep]
    res = await ptb_reader.read_window(turns, model=model, call=guard, opts=opts)
    status = {prep[r.n - 1]["i"]: r.status for r in res.reads}
    cues = {prep[r.n - 1]["i"]: r.cues for r in res.reads if r.status == "ok" and r.cues}
    cov = Counter({k: int(v) for k, v in res.coverage.items() if k in ("windows_ok", "windows_failed", "retries", "unknown_ids", "bad_entries")})
    return status, cues, cov, Counter()


# ---- layers 2 and 3: the dense passes, one runner --------------------------------------------------------------------------------------------------------------------------------------------------------

async def _dense(prep: Sequence[Mapping], wins: list[dict], attempt: Callable[[list[int]], Any]) -> tuple[dict[int, str], list, Counter, Counter]:
    """Runs the windows one after the other. `attempt(indexes)` makes ONE call for those messages and returns a _Try. An unusable window is retried ONCE with its unread messages in halves; a failed call is not retried."""
    status = {m["i"]: ("pending" if tracks_ai.readable(m) else "skipped") for m in prep}; facts: list = []; reasons: Counter = Counter(); cov: Counter = Counter(); stop = False

    def mark(idx: Sequence[int], kind: str) -> None:
        for k in idx: status[prep[k]["i"]] = kind

    async def read(idx: list[int], depth: int, win: dict[str, bool]) -> None:
        nonlocal stop
        a: _Try = await attempt(idx)
        if a.reason in CALL_FAILED:
            reasons[a.code or a.reason] += 1; win["dead"] = True; stop = stop or a.code in callers.FATAL; mark(idx, "missing"); return
        facts.extend(a.facts); left = []
        for k in idx:
            if prep[k]["i"] in a.read: status[prep[k]["i"]] = "ok"
            else: left.append(k)
        if a.reason: reasons[a.reason] += 1
        if not left: return
        kind = UNUSABLE.get(a.reason or "", "unparsable") if a.reason else "missing"
        if depth >= RETRY or (len(left) == 1 and len(idx) == 1): mark(left, kind); return
        cov["retries"] += 1; mid = (len(left) + 1) // 2
        for half in (left[:mid], left[mid:]):
            if not half: continue
            if win["dead"] or stop: mark(half, "missing")
            else: await read(half, depth + 1, win)

    consec = 0
    for w in wins:
        idx = list(w["read"])
        if stop or consec >= BREAKER: mark(idx, "unavailable"); continue
        mark(idx, "pending"); win = {"dead": False}; await read(idx, 0, win)
        ok = all(status[prep[k]["i"]] == "ok" for k in idx)
        cov["windows_ok" if ok else "windows_failed"] += 1; consec = 0 if ok else consec + 1
    for n, s in status.items():
        if s == "pending": status[n] = "missing"
    return status, facts, cov, reasons


def _escalation_attempt(prep: Sequence[Mapping], guard: _Guard, model: str, system: str, lead: int, stats: Counter):
    async def attempt(idx: list[int]) -> _Try:
        win = {"read": idx, "shown": _shown(prep, idx, lead)}
        got, reason, code, st = await escalation_ai.ask_window(prep, win, guard, model, system); stats.update(st)
        if got is None: return _Try(set(), [], reason or "no_match", code)
        return _Try(set(got["read"]), got["candidates"])
    return attempt


def _high_risk_attempt(prep: Sequence[Mapping], guard: _Guard, model: str, mod: Any, lead: int, stats: Counter):
    from . import safety_ai
    text_of = {m["i"]: safety_ai._text(m) for m in prep}; speaker_of = {m["i"]: m["label"] for m in prep}; system = mod.system_prompt()

    async def attempt(idx: list[int]) -> _Try:
        nums = [prep[k]["i"] for k in idx]; win = {"read": idx, "shown": _shown(prep, idx, lead)}
        a = await callers.ask_json(guard, model, system, tracks_ai.user_prompt(safety_ai._lines(prep, win), min(nums), max(nums)), mod.SCHEMA, safety_ai.CALL_GUARD)
        if not a.ok: return _Try(set(), [], a.reason, a.code)
        v = a.value; seen = escalation_ai._num(v.get("seen")) if isinstance(v, dict) else None
        if not isinstance(v, dict) or not isinstance(v.get("items"), list) or seen is None: return _Try(set(), [], "wrong_shape")          # no `seen`: nothing is known to be read
        return _Try({n for n in nums if n <= seen}, mod.verify(v, nums, text_of, speaker_of, stats))
    return attempt


async def _high_risk(prep: list[dict], guard: _Guard, model: str, engine: str) -> tuple[dict[int, str], list, list, frozenset, Counter, Counter]:
    from . import safety_ai
    wins = safety_ai.windows(prep); stats: Counter = Counter()
    (s_c, f_c, c_c, r_c), (s_h, f_h, c_h, r_h) = await asyncio.gather(_dense(prep, wins, _high_risk_attempt(prep, guard, model, C, safety_ai.LEAD, stats)), _dense(prep, wins, _high_risk_attempt(prep, guard, model, H, safety_ai.LEAD, stats)))
    hate: list = []; seen: set = set()
    for f in f_h:
        if (f["n"], f["act"]) not in seen: seen.add((f["n"], f["act"])); hate.append(f)
    coer: list = []; seen = set()
    for f in f_c:
        if (f["n"], f["act"]) not in seen: seen.add((f["n"], f["act"])); coer.append(f)
    confirmed: set = set()
    for f in hate:                                                                                  # the second look: a black flag needs the proof AND this "yes"
        a = await callers.ask_json(guard, model, H.confirm_prompt(), H.confirm_user(safety_ai._context(prep, f["n"]), f), None, safety_ai.CALL_GUARD)
        if a.ok and H.confirmed(a.value): confirmed.add((f["n"], f["act"]))
        else: stats["not_confirmed"] += 1
    status = {n: ("ok" if s_c[n] == "ok" and s_h[n] == "ok" else s_c[n] if s_c[n] != "ok" else s_h[n]) for n in s_c}
    return status, coer, hate, frozenset(confirmed), c_c + c_h + stats, r_c + r_h


# ---- the whole pass ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _empty(prepared: Any, layers: Sequence[str], engine: str, model: str, refused: str | None, kind: str) -> HermitRead:
    try: nums = [m["i"] for m in prepared]
    except Exception: nums = []
    st = {l: {n: kind for n in nums} for l in LAYERS if l in layers}
    return _build(len(nums), st, {}, (), [], [], frozenset(), {l: Counter() for l in st}, {l: Counter() for l in st}, engine, model, refused)


def _build(total: int, status: Mapping, cues: Mapping, esc: Sequence, coer: Sequence, hate: Sequence, confirmed: frozenset, counts: Mapping, reasons: Mapping, engine: str, model: str, refused: str | None) -> HermitRead:
    not_read = {l: tuple(sorted(n for n, s in st.items() if s not in ("ok", "skipped"))) for l, st in status.items()}
    hr_complete = "high_risk" in status and not not_read["high_risk"]
    notice = NOTICE.format(n=len(not_read["high_risk"]), total=total) if "high_risk" in status and not_read["high_risk"] else None
    cov = {}
    for l, st in status.items():
        c = Counter(st.values()); cov[l] = {**{s: c.get(s, 0) for s in ("ok", "missing", "unparsable", "skipped", "unavailable")}, **{k: (round(v, 1) if isinstance(v, float) else int(v)) for k, v in counts.get(l, {}).items()}, "reasons": dict(reasons.get(l, {}))}
    info = {"reader_version": READER_VERSION, "engine": engine, "model": model, "vocab_version": ptb_config.CUE_VERSION, "prompt_hash": ptb_prompt.prompt_hash("tuned" if ptb_prompt.profile_for(model) == "tuned" else "base"), "refused": refused}
    return HermitRead(total, MappingProxyType({l: MappingProxyType(dict(s)) for l, s in status.items()}), MappingProxyType(dict(cues)), tuple(esc), tuple(coer), tuple(hate), confirmed,
                      MappingProxyType(not_read), hr_complete, notice, MappingProxyType(cov), MappingProxyType(info))


async def read_chat(prepared: Sequence[Mapping], *, model: str, engine: str = DEFAULT_ENGINE, consent: bool = False, caller: Any = None, layers: Sequence[str] = LAYERS) -> HermitRead:
    """Reads `prepared` (the app's message dicts: i, label, text, and optionally hand, pasted, contact, block, src_id, reply_to) with the AI. NEVER raises, except asyncio.CancelledError.
    `caller`: replaces the real one (tests); None makes the engine's own (callers.make_caller). Without the tick for a cloud engine, or with an engine that is not allowed, nothing is sent and every message is `unavailable`."""
    layers = tuple(l for l in LAYERS if l in set(layers)) or LAYERS; model = str(model or ""); t0 = time.monotonic()
    try:
        problem = consent_problem(engine, consent)
        if problem: return _empty(prepared, layers, engine, model, problem, "unavailable")
        prep = _open(prepared)
        if not prep: return _empty(prepared, layers, engine, model, None, "missing")
        real = caller if caller is not None else callers.make_caller(engine)
        if real is None: return _empty(prepared, layers, engine, model, "engine_not_allowed", "unavailable")
        counts = {l: Counter() for l in layers}; codes = {l: Counter() for l in layers}; guards = {l: _Guard(real, counts[l], codes[l]) for l in layers}
        esc_stats: Counter = Counter(); lead = escalation_ai.LEAD
        budget = tracks_ai.CHARS.get(engine, tracks_ai.CHARS["ollama"])
        opts = ptb_reader.ReaderOpts(read_timeout=170.0, breaker=BREAKER, retry=RETRY)

        async def one(layer: str) -> Any:
            if layer == "cues": return await _cues(prep, guards[layer], model, opts)
            if layer == "escalation":
                wins = escalation_ai.make_windows(prep, size=escalation_ai.WINDOW, lead=lead, budget=budget)
                return await _dense(prep, wins, _escalation_attempt(prep, guards[layer], model, escalation_ai.system_prompt(), lead, esc_stats))
            return await _high_risk(prep, guards[layer], model, engine)
        outs = await asyncio.gather(*(one(l) for l in layers), return_exceptions=True)
        status: dict[str, dict[int, str]] = {}; cues: dict = {}; esc: list = []; coer: list = []; hate: list = []; confirmed: frozenset = frozenset(); reasons: dict[str, Counter] = {}
        for l, o in zip(layers, outs):
            if isinstance(o, asyncio.CancelledError): raise o
            if isinstance(o, BaseException): status[l] = {m["i"]: ("missing" if tracks_ai.readable(m) else "skipped") for m in prep}; reasons[l] = Counter({"call_failed": 1}); continue          # a layer that broke: its messages are not read
            if l == "cues": status[l], cues, cov, rs = o; counts[l].update(cov); reasons[l] = codes[l] + rs
            elif l == "escalation": status[l], esc, cov, rs = o; counts[l].update(cov); counts[l].update({"unknown_codes": esc_stats.get("rejected_unknown_code", 0)}); reasons[l] = rs
            else: status[l], coer, hate, confirmed, cov, rs = o; counts[l].update(cov); reasons[l] = rs
        for l in layers: counts[l]["seconds"] = round(time.monotonic() - t0, 1)
        return _build(len(prep), status, cues, esc, coer, hate, confirmed, counts, reasons, engine, model, None)
    except asyncio.CancelledError:
        raise
    except Exception:
        return _empty(prepared, layers, engine, model, None, "missing")
