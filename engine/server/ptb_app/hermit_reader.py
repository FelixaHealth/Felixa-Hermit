"""The Hermit AI reader, first version. It reads a chat with an AI instead of word rules, in one pass of up to five layers, each with its OWN closed list of codes (one prompt cannot hold them all: see `prompt_sizes`):
  1. cues        the 90 behaviour cues of engine/ptb_catalogue.py (engine/ptb_prompt.py, ptb_reader.py: sparse answer, strength k 1-3, sureness p 1-4)
  2. escalation  ESC-01 to ESC-10, ESC-14 and the stop request BND (escalation_ai.py)
  3. toxic       17 of the 20 Toxic entries (toxic_ai.py; the three that need a count over many messages stay with the word rules and TEM's detectors)
  4. dem         the five rungs of calming behaviour (dem_ai.py), judged later by felixa_fem/dem.py
  5. high_risk   coercion acts (FBI-001 to FBI-012 are worked out from them; only a threat of harm is danger), violence acts V01-V08 (V08 self-harm intent), hate acts H01-H08 and grooming acts G01-G07 (danger to a person: V01-V04, V07, V08, H06, H07 and G01-G07; the rest read as Toxic S4) (felixa_safety/coercion.py, hate.py): two prompts (coercion, violence and hate) and, as in safety_ai.py, a second look for every hate act
An optional sixth layer, `tension` (tension_ai.py: six tense signals TS-01 to TS-06, proposed as a message number, a code and a strength 1 to 3), runs only when it is asked for by name (OPTIONAL_LAYERS; the setting is config.tension_layer, OFF by default), so the default set of five is unchanged. felixa_fem/tension.py decides T from it.
What stays the same as engine/ptb_reader.py: only closed codes; a message above `seen` is `missing`, never clean; one retry of an unusable window with its unread messages split in halves (a call that fails outright is not retried);
after `breaker` failed windows in a row the rest is `unavailable` (a fatal fault such as no login stops at once); nothing raises, a bad window gets a reason code and the other windows go on. Calls 2 and 3 keep the
dense shape their own validators already check (one entry for every message read, plus `seen`); only call 1 is sparse.
What the AI may and may not do: it only proposes codes. A made-up code is dropped. A message the AI gave no entry for is "not read", never counted as calm. It never says a stage, a trajectory or a sentence for the page. The code checks every
proposal (the words of a High Risk act must be in the message, and the author must mean it).
Replacement rule (owner, 2026-11-19): no word-rule screen is needed. A message the old hand-off screen would have set aside (`hand`) is read like any other. Everything is read (owner, 2026-11-19): a pasted block, a contact-only line and a list block too, so `skipped` does not happen for a message. High Risk says what it did not read: `not_read["high_risk"]`, `high_risk_complete` and `notice`.
Privacy: every prompt goes through callers._outgoing BEFORE the caller sees it (contact details hidden, names too when the caller hides them); the real callers do it again, which changes nothing. Nothing is stored or logged here. The result holds codes,
numbers and statuses; the High Risk acts also hold the few words (at most 160 characters) the proof needs, in memory only, so the page's wiring must not keep them; names of the owner's roster (HERMIT_NAME_ROSTER) are replaced in them.
Cloud consent (kept from main.py / safety_ai.py): the Claude login (claude_cli) sends text to Anthropic, so it is refused with reason `consent_required` unless `consent is True` (the tick whose words are main.CONSENT_TEXT["claude_cli"]).
The same holds for the OpenAI login (codex_cli) and for the paid API keys (anthropic, openai: owner decision 2026-12-23, licensed customers choose their engine and pay for what they use). The local Ollama needs no tick. Unvalidated: no accuracy of this reader has been measured."""
from __future__ import annotations
import asyncio, inspect, time
from collections import Counter
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Callable, Mapping, Sequence

from . import callers, dem_ai, escalation_ai, hints, namepseudo, tension_ai, toxic_ai, tracks_ai
from .engine import ptb_config, ptb_prompt, ptb_reader
from .felixa_safety import coercion as C, hate as H

READER_VERSION = "hermit-reader-0.1"
LAYERS = ("cues", "escalation", "toxic", "dem", "high_risk")
OPTIONAL_LAYERS = ("tension",)                  # layers that run only when asked for by name (never in the default set): the tension layer is behind a setting that is OFF by default (config.tension_layer)
ALL_LAYERS = LAYERS + OPTIONAL_LAYERS
ENGINES = ("claude_cli", "codex_cli", "ollama", "anthropic", "openai")     # every engine reads the same way; anthropic and openai are the paid API keys (owner decision 2026-12-23)
DEFAULT_ENGINE = "claude_cli"                   # owner decision 2026-11-19; its readings are the teacher examples (tracks_teach.py, empathy_teach.py); the tick is still needed
CLOUD = frozenset({"claude_cli", "codex_cli", "anthropic", "openai"})
BREAKER = 2                                     # failed windows in a row before the rest of a layer is `unavailable` (the engine's default)
RETRY = 1
CALL_FAILED = frozenset({"timeout", "unavailable", "call_failed"})          # a call that failed outright: not retried
UNUSABLE = {"empty": "unparsable", "not_json": "unparsable", "wrong_shape": "unparsable", "no_match": "unparsable"}
TRANSIENT = frozenset({"claude_cli_slow", "codex_cli_slow", "anthropic_rate_limited", "anthropic_overloaded", "anthropic_unreachable"})          # the service turned this call away: the next one may not be (callers.SPECIFIC minus FATAL)
WAITS = (2.0, 6.0)                              # seconds to wait before asking again; two more tries at most, then the call fails like any other
SLEEP = asyncio.sleep                           # replaced in tests
NOTICE = "High Risk could not read {n} of {total} messages. Nobody has checked them, so do not take silence as safe."


@dataclass(frozen=True, slots=True)
class HermitRead:
    messages: int
    status: Mapping[str, Mapping[int, str]]     # layer -> message number -> ok | missing | unparsable | skipped | unavailable (only the layers that were asked for)
    cues: Mapping[int, tuple]                   # message number -> CueHit tuple (cue id, p, k, "l"), only messages with a cue
    dem: tuple                                  # calming-behaviour candidates {"n", "rung", "to"} (dem_ai); felixa_fem/dem.py judges them
    toxic: tuple                                # Toxic candidates {"n", "entry"} (toxic_ai); hermit_tem turns them into matches
    escalation: tuple                           # candidates {"n", "codes", "intensity", "target", "stance", "source", "source_ref"} for felixa_core to check
    coercion_facts: tuple                       # High Risk acts that passed the proof (felixa_safety.coercion.verify)
    hate_facts: tuple                           # the same for violence and hate
    hate_confirmed: frozenset                   # (n, act) the second look said yes to
    not_read: Mapping[str, tuple]               # layer -> numbers of messages that FAILED to be read (not the skipped ones)
    high_risk_complete: bool
    notice: str | None                          # plain words when High Risk missed messages, else None
    coverage: Mapping[str, Any]                 # per layer: counts of each status, calls, retries, windows_ok, windows_failed, reasons (codes only)
    info: Mapping[str, Any]                     # reader_version engine model vocab_version prompt_hash refused
    tension: tuple = ()                         # tense-signal proposals {"n", "code", "strength"} (tension_ai); only when the tension layer was asked for. felixa_fem/tension.py decides where T goes


@dataclass(slots=True)
class _Try:
    read: set
    facts: list
    reason: str | None = None
    code: str | None = None


class _Guard:
    """The caller of ONE layer: masks the text of every prompt first (callers._outgoing), counts calls and error codes. Same interface as callers.py: async (system, user, model, schema) -> (text, meta)."""
    def __init__(self, caller: Any, count: Counter, codes: Counter, layer: str = "", teacher: list | None = None) -> None:
        self.caller, self.count, self.codes, self.layer, self.teacher = caller, count, codes, layer, teacher

    async def __call__(self, system: str, user: str, model: str, schema: dict | None) -> Any:
        system, user = callers._outgoing(self.caller, system), callers._outgoing(self.caller, user)
        for wait in (*WAITS, None):
            self.count["calls"] += 1
            try:
                r = self.caller(system, user, model, schema)
                r = await r if inspect.isawaitable(r) else r
                if self.teacher is not None: self._keep(system, user, r)
                return r
            except callers.LlmError as e:
                if e.code in TRANSIENT and wait is not None: self.count["waits"] += 1; await SLEEP(wait); continue          # a busy service: wait and ask the SAME question again (halving would not help)
                self.codes[e.code] += 1; raise
            except asyncio.CancelledError:
                raise
            except Exception:
                self.codes["call_failed"] += 1; raise


    def _keep(self, system: str, user: str, r: Any) -> None:
        """Teacher capture (opt-in, in memory only): exactly what was sent, already masked by _outgoing, and what came back. Never a name or a contact detail, never written here: whoever passed the list decides what happens to it."""
        try:
            text = r[0] if isinstance(r, tuple) else r
            if isinstance(text, str): self.teacher.append({"layer": self.layer, "system": system, "user": user, "answer": text})
        except Exception:
            pass


def consent_problem(engine: str, consent: Any) -> str | None:
    """None when the engine may be used, else a code: engine_not_allowed, or consent_required (a cloud engine without the tick that the text may go to Anthropic or OpenAI)."""
    if engine not in ENGINES: return "engine_not_allowed"
    if engine in CLOUD and consent is not True: return "consent_required"
    return None


def prompt_sizes() -> dict[str, dict[str, int]]:
    """What one call of each kind holds, in characters of the fixed part (system text, answer schema) and of a full window of 14 messages of 400 characters with 3 of context. `tokens` is chars / 4, a rough figure
    for English: a real count needs a model call. Measured, not guessed, so a later change of a prompt shows here."""
    import json
    user = 17 * (400 + 12)
    rows = {"cues": (ptb_prompt.system_prompt("base"), ptb_prompt.json_schema(14)), "cues_tuned": (ptb_prompt.system_prompt("tuned"), ptb_prompt.json_schema(14)), "escalation": (escalation_ai.system_prompt(), escalation_ai.SCHEMA), "toxic": (toxic_ai.system_prompt(), toxic_ai.SCHEMA), "dem": (dem_ai.system_prompt(), dem_ai.SCHEMA), "tension": (tension_ai.system_prompt(), tension_ai.SCHEMA),
            "coercion": (C.system_prompt(), C.SCHEMA), "hate": (H.system_prompt(), H.SCHEMA), "hate_confirm": (H.confirm_prompt(), {})}
    out = {k: {"system": len(s), "schema": len(json.dumps(sc)) if sc else 0} for k, (s, sc) in rows.items()}
    for k, v in out.items(): v["call"] = v["system"] + user if k != "hate_confirm" else v["system"] + 2000; v["tokens"] = v["call"] // 4
    out["merged"] = {"system": sum(out[k]["system"] for k in ("cues", "escalation", "coercion", "hate")), "schema": sum(out[k]["schema"] for k in ("cues", "escalation", "coercion", "hate"))}
    out["merged"]["call"] = out["merged"]["system"] + user; out["merged"]["tokens"] = out["merged"]["call"] // 4
    return out


def _open(prepared: Sequence[Mapping]) -> list[dict]:
    """Every message is read (owner, 2026-11-19): no hand-off screen, and a pasted block, a contact-only line or a list block is read too. Their text is masked like all text (callers._outgoing) and cut like all text (400 characters for the cues)."""
    return [{**m, "hand": False, "pasted": False, "contact": False, "block": False} for m in prepared]


LIVE_LEAD = 12                                                                         # earlier lines shown in front of the newest ones when listening live


def _shown(prepared: Sequence[Mapping], idx: Sequence[int], lead: int) -> list[int]:
    return list(range(max(0, idx[0] - lead), idx[-1] + 1))


# ---- layer 1: cues ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

async def _cues(prep: list[dict], guard: _Guard, model: str, opts: ptb_reader.ReaderOpts, tick: Callable[[str, int, int], None]) -> tuple[dict[int, str], dict[int, tuple], Counter, Counter]:
    turns = [ptb_reader.ReaderTurn(m["label"], hints.shown_line(m), tracks_ai.readable(m)) for m in prep]
    res = await ptb_reader.read_window(turns, model=model, call=guard, opts=opts, progress=lambda d, t: tick("cues", d, t))
    status = {prep[r.n - 1]["i"]: r.status for r in res.reads}
    cues = {prep[r.n - 1]["i"]: r.cues for r in res.reads if r.status == "ok" and r.cues}
    cov = Counter({k: int(v) for k, v in res.coverage.items() if k in ("windows_ok", "windows_failed", "retries", "unknown_ids", "bad_entries")})
    return status, cues, cov, Counter()


# ---- layers 2 and 3: the dense passes, one runner --------------------------------------------------------------------------------------------------------------------------------------------------------

async def _dense(prep: Sequence[Mapping], wins: list[dict], attempt: Callable[[list[int]], Any], tick: Callable[[str, int, int], None], key: str) -> tuple[dict[int, str], list, Counter, Counter]:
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

    consec = 0; tick(key, 0, len(wins))
    for done, w in enumerate(wins, 1):
        idx = list(w["read"])
        if stop or consec >= BREAKER: mark(idx, "unavailable"); tick(key, done, len(wins)); continue
        mark(idx, "pending"); win = {"dead": False}; await read(idx, 0, win)
        ok = all(status[prep[k]["i"]] == "ok" for k in idx)
        cov["windows_ok" if ok else "windows_failed"] += 1; consec = 0 if ok else consec + 1; tick(key, done, len(wins))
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


def _toxic_attempt(prep: Sequence[Mapping], guard: _Guard, model: str, system: str, lead: int, stats: Counter):
    async def attempt(idx: list[int]) -> _Try:
        win = {"read": idx, "shown": _shown(prep, idx, lead)}
        got, reason, code, st = await toxic_ai.ask_window(prep, win, guard, model, system); stats.update(st)
        if got is None: return _Try(set(), [], reason or "no_match", code)
        return _Try(set(got["read"]), got["candidates"])
    return attempt


def _dem_attempt(prep: Sequence[Mapping], guard: _Guard, model: str, system: str, lead: int, stats: Counter):
    async def attempt(idx: list[int]) -> _Try:
        win = {"read": idx, "shown": _shown(prep, idx, lead)}
        got, reason, code, st = await dem_ai.ask_window(prep, win, guard, model, system); stats.update(st)
        if got is None: return _Try(set(), [], reason or "no_match", code)
        return _Try(set(got["read"]), got["candidates"])
    return attempt


def _tension_attempt(prep: Sequence[Mapping], guard: _Guard, model: str, system: str, lead: int, stats: Counter):
    async def attempt(idx: list[int]) -> _Try:
        win = {"read": idx, "shown": _shown(prep, idx, lead)}
        got, reason, code, st = await tension_ai.ask_window(prep, win, guard, model, system); stats.update(st)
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


async def _high_risk(prep: list[dict], guard: _Guard, model: str, engine: str, tick: Callable[[str, int, int], None]) -> tuple[dict[int, str], list, list, frozenset, Counter, Counter]:
    from . import safety_ai
    wins = safety_ai.windows(prep); stats: Counter = Counter()
    (s_c, f_c, c_c, r_c), (s_h, f_h, c_h, r_h) = await asyncio.gather(_dense(prep, wins, _high_risk_attempt(prep, guard, model, C, safety_ai.LEAD, stats), tick, "coercion"), _dense(prep, wins, _high_risk_attempt(prep, guard, model, H, safety_ai.LEAD, stats), tick, "hate"))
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
    st = {l: {n: kind for n in nums} for l in ALL_LAYERS if l in layers}
    return _build(len(nums), st, {}, (), (), (), [], [], frozenset(), {l: Counter() for l in st}, {l: Counter() for l in st}, engine, model, refused)


def _build(total: int, status: Mapping, cues: Mapping, esc: Sequence, tox: Sequence, dem: Sequence, coer: Sequence, hate: Sequence, confirmed: frozenset, counts: Mapping, reasons: Mapping, engine: str, model: str, refused: str | None, tension: Sequence = ()) -> HermitRead:
    not_read = {l: tuple(sorted(n for n, s in st.items() if s not in ("ok", "skipped"))) for l, st in status.items()}
    hr_complete = "high_risk" in status and not not_read["high_risk"]
    notice = NOTICE.format(n=len(not_read["high_risk"]), total=total) if "high_risk" in status and not_read["high_risk"] else None
    cov = {}
    for l, st in status.items():
        c = Counter(st.values()); cov[l] = {**{s: c.get(s, 0) for s in ("ok", "missing", "unparsable", "skipped", "unavailable")}, **{k: (round(v, 1) if isinstance(v, float) else int(v)) for k, v in counts.get(l, {}).items()}, "reasons": dict(reasons.get(l, {}))}
    info = {"reader_version": READER_VERSION, "engine": engine, "model": model, "vocab_version": ptb_config.CUE_VERSION, "prompt_hash": ptb_prompt.prompt_hash("tuned" if ptb_prompt.profile_for(model) == "tuned" else "base"), "refused": refused}
    return HermitRead(total, MappingProxyType({l: MappingProxyType(dict(s)) for l, s in status.items()}), MappingProxyType(dict(cues)), tuple(dem), tuple(tox), tuple(esc), tuple(coer), tuple(hate), confirmed,
                      MappingProxyType(not_read), hr_complete, notice, MappingProxyType(cov), MappingProxyType(info), tuple(tension))


async def read_chat(prepared: Sequence[Mapping], *, model: str, engine: str = DEFAULT_ENGINE, consent: bool = False, caller: Any = None, layers: Sequence[str] = LAYERS, progress: Callable[[int, int], Any] | None = None, teacher: list | None = None,
                    escalation_options: Sequence[str] = (), tension_prompt: str = "v2", live_last: int = 0) -> HermitRead:
    """Reads `prepared` (the app's message dicts: i, label, text, and optionally hand, pasted, contact, block, src_id, reply_to) with the AI. NEVER raises, except asyncio.CancelledError.
    `escalation_options`: which variants of the escalation prompt to read with (escalation_ai.system_prompt: "banter_guard", "spam_not_attack", "who_presses", "model_v2"); none (the default) is the default prompt, byte for byte. `tension_prompt`: "v1" or "v2", the instructions of the tension layer (read only when that layer runs).
    `progress(done_windows, total_windows)` is called after each window of any layer (a callback that raises never stops the reading). `caller`: replaces the real one (tests); None makes the engine's own (callers.make_caller). Without the tick for a cloud engine, or with an engine that is not allowed, nothing is sent and every message is `unavailable`."""
    layers = tuple(l for l in ALL_LAYERS if l in set(layers)) or LAYERS; model = str(model or ""); t0 = time.monotonic()
    try:
        problem = consent_problem(engine, consent)
        if problem: return _empty(prepared, layers, engine, model, problem, "unavailable")
        prep = _open(prepared)
        if not prep: return _empty(prepared, layers, engine, model, None, "missing")
        if live_last > 0:                                                                  # live listening: only the newest lines are read for marks; everything said before stays in front of them as context
            for k in [k for k, m in enumerate(prep) if tracks_ai.readable(m)][:-live_last]: prep[k] = {**prep[k], "ctx": True}
        real = caller if caller is not None else callers.make_caller(engine)
        if real is None: return _empty(prepared, layers, engine, model, "engine_not_allowed", "unavailable")
        counts = {l: Counter() for l in layers}; codes = {l: Counter() for l in layers}; guards = {l: _Guard(real, counts[l], codes[l], l, teacher) for l in layers}
        esc_stats: Counter = Counter(); tox_stats: Counter = Counter(); dem_stats: Counter = Counter(); ten_stats: Counter = Counter(); lead = escalation_ai.LEAD if live_last <= 0 else LIVE_LEAD
        budget = tracks_ai.CHARS.get(engine, tracks_ai.CHARS["ollama"])
        opts = ptb_reader.ReaderOpts(read_timeout=170.0, breaker=BREAKER, retry=RETRY); part: dict[str, tuple[int, int]] = {}

        def tick(key: str, done: int, total: int) -> None:
            part[key] = (done, total)
            if progress is not None:
                try: progress(sum(d for d, _ in part.values()), sum(t for _, t in part.values()))
                except Exception: pass                                                        # a broken progress callback never stops a reading

        async def one(layer: str) -> Any:
            if layer == "cues": return await _cues(prep, guards[layer], model, opts, tick)
            if layer == "escalation":
                wins = escalation_ai.make_windows(prep, size=escalation_ai.WINDOW, lead=lead, budget=budget)
                return await _dense(prep, wins, _escalation_attempt(prep, guards[layer], model, escalation_ai.system_prompt(**{o: True for o in escalation_options if o in ("banter_guard", "spam_not_attack", "who_presses", "model_v2")}), lead, esc_stats), tick, "escalation")
            if layer == "dem":
                wins = escalation_ai.make_windows(prep, size=escalation_ai.WINDOW, lead=lead, budget=budget)
                return await _dense(prep, wins, _dem_attempt(prep, guards[layer], model, dem_ai.system_prompt(), lead, dem_stats), tick, "dem")
            if layer == "tension":
                wins = escalation_ai.make_windows(prep, size=tension_ai.WINDOW, lead=tension_ai.LEAD, budget=budget)
                return await _dense(prep, wins, _tension_attempt(prep, guards[layer], model, tension_ai.system_prompt("v1" if tension_prompt == "v1" else "v2"), tension_ai.LEAD, ten_stats), tick, "tension")
            if layer == "toxic":
                wins = escalation_ai.make_windows(prep, size=escalation_ai.WINDOW, lead=lead, budget=budget)
                return await _dense(prep, wins, _toxic_attempt(prep, guards[layer], model, toxic_ai.system_prompt(), lead, tox_stats), tick, "toxic")
            return await _high_risk(prep, guards[layer], model, engine, tick)
        outs = await asyncio.gather(*(one(l) for l in layers), return_exceptions=True)
        status: dict[str, dict[int, str]] = {}; cues: dict = {}; esc: list = []; tox: list = []; dm: list = []; coer: list = []; hate: list = []; confirmed: frozenset = frozenset(); reasons: dict[str, Counter] = {}; ten: list = []
        for l, o in zip(layers, outs):
            if isinstance(o, asyncio.CancelledError): raise o
            if isinstance(o, BaseException): status[l] = {m["i"]: ("missing" if tracks_ai.readable(m) else "skipped") for m in prep}; reasons[l] = Counter({"call_failed": 1}); continue          # a layer that broke: its messages are not read
            if l == "cues": status[l], cues, cov, rs = o; counts[l].update(cov); reasons[l] = codes[l] + rs
            elif l == "escalation": status[l], esc, cov, rs = o; counts[l].update(cov); counts[l].update({"unknown_codes": esc_stats.get("rejected_unknown_code", 0)}); reasons[l] = rs
            elif l == "dem": status[l], dm, cov, rs = o; counts[l].update(cov); reasons[l] = rs
            elif l == "toxic": status[l], tox, cov, rs = o; counts[l].update(cov); reasons[l] = rs
            elif l == "tension": status[l], ten, cov, rs = o; counts[l].update(cov); counts[l].update({"unknown_codes": ten_stats.get("rejected_unknown_code", 0)}); reasons[l] = rs
            else: status[l], coer, hate, confirmed, cov, rs = o; counts[l].update(cov); reasons[l] = rs
        for l in layers: counts[l]["seconds"] = round(time.monotonic() - t0, 1)
        return _build(len(prep), status, cues, esc, tox, dm, coer, hate, confirmed, counts, reasons, engine, model, None, ten)
    except asyncio.CancelledError:
        raise
    except Exception:
        return _empty(prepared, layers, engine, model, None, "missing")


# ---- the results in the shapes the rest of the app already uses ---------------------------------------------------------------------------------------------------------------------------------------------

def escalation_pass(res: HermitRead) -> dict:
    """The escalation layer as escalation_ai.put_together gives it: {"read": numbers read, "candidates": [...]}. A message that was not read is not in `read` (never counted as calm)."""
    st = res.status.get("escalation", {})
    return {"read": {n for n, s in st.items() if s == "ok"}, "candidates": list(res.escalation)}


def tension_pass(res: HermitRead) -> dict:
    """The tension layer as tension_ai gives it: {"read": numbers read, "candidates": [{"n", "code", "strength"}]}. A message that was not read is not in `read` (never counted as calm). Codes and numbers only."""
    st = res.status.get("tension", {})
    return {"read": sorted(n for n, s in st.items() if s == "ok"), "candidates": [dict(c) for c in res.tension]}


def fem_reader_info(res: HermitRead, model: str, who_presses: bool = False, banter_guard: bool = False, model_v2_parts: Sequence[str] = ()) -> dict:
    """The escalation layer as FEM's AI reader hands it over (what fem_reader.read returns): the same keys, so fem_adapter.run_safe takes the candidates as they are and says "the AI reader did not work" when no window worked.
    felixa_fem's checker still checks every candidate against the message; a message the AI did not read is not in `messages_read`."""
    cov = res.coverage.get("escalation", {}); st = res.status.get("escalation", {})
    return {"model": model, "windows": cov.get("windows_ok", 0) + cov.get("windows_failed", 0), "failed_windows": cov.get("windows_failed", 0), "reasons": sorted(cov.get("reasons", {})), "messages_total": len(st),
            "messages_read": sum(1 for s in st.values() if s == "ok"), "candidates": list(res.escalation), "reader": "hermit", **({"who_presses": True} if who_presses else {}), **({"banter_guard": True} if banter_guard else {}), **({"model_v2": True, "model_v2_parts": list(model_v2_parts)} if model_v2_parts else {})}


def reading_parts(res: HermitRead, prepared: Sequence[Mapping]) -> tuple[dict[int, tuple], set[int]]:
    """The cue layer in the shape of pipeline.Reading: (hits by message INDEX in `prepared`, the indexes read). Put them in `Reading.hits` and `Reading.read_ok` and the engine takes them like the cues of the old reading; an index
    that was not read is not in `read_ok`, so it is never counted as calm. `prepared` must be the same list that was read."""
    st = res.status.get("cues", {}); hits: dict[int, tuple] = {}; ok: set[int] = set()
    for k, m in enumerate(prepared):
        if st.get(m["i"]) == "ok":
            ok.add(k)
            if m["i"] in res.cues: hits[k] = tuple(res.cues[m["i"]])
    return hits, ok


def high_risk_result(res: HermitRead, prepared: Sequence[Mapping], model: str) -> dict:
    """The High Risk layer as safety_ai.read gives it (matches, held, messages, ...), plus `not_read` (numbers of messages nobody checked), `complete` and `notice`. A message the old hand-off screen set aside is quoted only as
    safety_ai.WITHHELD, as before; the proof still uses its words. Nothing here is kept: the page holds it for a person like every Safety match."""
    from . import safety_ai
    op = _open(prepared); text_of = {m["i"]: safety_ai._text(m) for m in op}; speaker_of = {m["i"]: m["label"] for m in op}; hand = {m["i"] for m in prepared if m.get("hand")}
    matches = C.findings(list(res.coercion_facts), text_of, speaker_of, res.info["model"]) + H.findings(list(res.hate_facts), set(res.hate_confirmed), text_of, speaker_of, res.info["model"])
    meta = {m["i"]: {"speaker": m["label"], "t": m.get("t")} for m in op}; used = sorted({n for x in matches for n in x["messages"]})
    roster = namepseudo.build([], namepseudo.load_roster())                  # the owner's roster (HERMIT_NAME_ROSTER) is applied to the quotes; no roster: the quotes are as they were
    messages = {str(n): {"speaker": meta[n]["speaker"], "t": meta[n]["t"], "quote": safety_ai.WITHHELD if n in hand else roster.replace(text_of.get(n, ""))[:safety_ai.QUOTE_CHARS]} for n in used if n in meta}
    held = [{"n": x["messages"][-1], "match": x["id"], "detector": "AI", "status": x["status"], "t": meta[x["messages"][-1]]["t"], "kind": x.get("kind", "coercion")} for x in matches
            if (x.get("alert_id") in ("FBI-001",) and x["status"] in ("urgent_human_review", "concerning_pattern")) or x.get("black")]
    cov = res.coverage.get("high_risk", {})
    return {"matches": matches, "held": held, "messages": messages, "windows": cov.get("windows_ok", 0) + cov.get("windows_failed", 0), "failed": cov.get("windows_failed", 0), "seconds": cov.get("seconds", 0), "model": model,
            "passes": ["coercion", "hate"], "stats": dict(cov.get("reasons", {})), "not_read": list(res.not_read.get("high_risk", ())), "complete": res.high_risk_complete, "notice": res.notice}


def to_json(res: HermitRead, prepared: Sequence[Mapping], model: str) -> dict:
    """Everything a page needs, as plain JSON (codes, numbers, statuses; the High Risk quotes of safety_ai)."""
    esc = escalation_pass(res)
    return {"reader_version": READER_VERSION, "messages": res.messages, "cues": {str(n): [{"cue": h.cue, "k": h.k, "p": h.p} for h in hits] for n, hits in res.cues.items()},
            "escalation": {"read": sorted(esc["read"]), "candidates": esc["candidates"]}, "high_risk": high_risk_result(res, prepared, model), "status_counts": {l: {k: v for k, v in c.items() if k in ("ok", "missing", "unparsable", "skipped", "unavailable")} for l, c in res.coverage.items()},
            "not_read": {l: list(v) for l, v in res.not_read.items()}, "info": dict(res.info), "coverage": {l: dict(c) for l, c in res.coverage.items()},
            **({"tension": tension_pass(res)} if "tension" in res.status else {})}


def write_teacher(examples: Sequence[Mapping], folder: Any = None) -> dict:
    """Writes captured teacher examples (read_chat(teacher=...)) as one JSONL file in a new private folder (folder mode 700, file 600, like tracks_teach.write). One line per call: layer, system, user, answer. Only masked text is ever in the list.
    Local only: nothing is sent anywhere. Returns {folder, name, file, count}."""
    import json
    from . import review_export as RX, review_store as RS
    from pathlib import Path
    folder = RX.new_folder(RS.exports_dir()) if folder is None else RS.private_dir(Path(folder))
    data = "".join(json.dumps({k: e.get(k) for k in ("layer", "system", "user", "answer")}, ensure_ascii=False) + "\n" for e in examples)
    RS.write_private(folder / "hermit_teacher.jsonl", data.encode("utf-8"))
    return {"folder": str(folder), "name": folder.name, "file": "hermit_teacher.jsonl", "count": len(examples)}
