"""The AI phase of a run. Every window of the reading (14 messages), of the second look (hints) and of the pattern pass (up to about 60 messages) is ONE call. All the windows of a run are queued together and run
side by side (`parallel` calls at a time, 3 for Claude), so there are no phases that wait for each other: the second look and the pattern pass need only the chosen messages, not the result of the reading.
(The old way read in batches of four windows one after the other, then did the second look, then the pattern pass: with each call taking one to two minutes that was 24 minutes for 350 messages.)

In-depth adds a SECOND INDEPENDENT READ to the same queue: the reading again over other windows (the first window is short, so every boundary moves) with wider context (6 earlier messages, not 3), and the
second look and the pattern pass again over other windows. A cue that only one of the two reads found is dropped (`pipeline.Reading.final_hits`); a hint or pattern that both passes found is marked as seen
twice (`pipeline.agreement`). The checks that try to prove each finding wrong come after, in `run_check_stage` (they need the findings, so they cannot be queued together with the reading).

What this module guarantees:
  - at most `parallel` calls at once for the run (`callers._CLI_SLOTS` caps the `claude` children of the whole server on top of that); a window waits for its turn BEFORE its time limit starts
  - a window that fails never stops the others. A fatal fault (no login, no such model, no key, no credit) stops new calls at once. When the first calls of a pass fail three times in a row and none worked,
    the rest of that pass is not tried (it is counted as skipped)
  - every failed window has a REASON CODE (timeout, unavailable, call_failed, empty, not_json, no_match, wrong_shape, skipped). Codes only: never a word of the chat. `REASON_WORDS` says them in plain English for the notes
  - the progress and a rough number of seconds left are reported after each window (`say`, `meter`); a callback that raises (the job was forgotten, the person pressed Stop) ends the run, and no window that was
    still waiting for its turn is started after that (not even for the moment it takes the run to wind up)
  - what the AI says is still only validated by the SAME rules as before (ptb_reader.parse_answer, hints.validate, patterns_ai.validate, verify.validate); nothing here trusts an answer
Nothing here keeps or logs any text."""
from __future__ import annotations
import asyncio, time
from collections import Counter
from typing import Any, Callable, Mapping, Sequence

from . import callers, config, empathy_ai, estimate, hints as hints_mod, patterns_ai, tracks_ai, verify
from .callers import FATAL
from .engine import ptb_reader

BREAKER = 3                                                    # this many windows of one pass failing in a row, with none worked yet, and the rest of the pass is not tried

# What the notes say, per reason code (one short phrase, no text of the chat)
REASON_WORDS = {
    "timeout": "took too long to answer",
    "unavailable": "could not be used",
    "call_failed": "could not be reached",
    "empty": "gave an empty answer",
    "no_match": "answered, but nothing in the answer matched the messages shown",
    "not_json": "answered in a form Felixa could not use",
    "wrong_shape": "answered in a form Felixa could not use",
    "skipped": "was not tried again after earlier failures",
}
STAGE_LABEL = (("read", "Reading with the AI"), ("read2", "Reading a second time"), ("hints", "Looking for hints"), ("patterns", "Naming patterns"),
               ("hints2", "Looking for hints again"), ("patterns2", "Naming patterns again"), ("empathy", "Reading for Empathy"), ("tracks", "Reading for Tracks"))
KINDS = tuple(k for k, _ in STAGE_LABEL)
CHECK_LABEL = "Checking each finding"


def plain_reason(reasons: Mapping[str, int]) -> str:
    """The most common reason in plain words, for a note: 'the AI answered in a form Felixa could not use'. Skipped windows are not a reason of their own: the reason that stopped the pass is."""
    real = {k: v for k, v in reasons.items() if k != "skipped" and v}
    top = max(real, key=lambda k: real[k]) if real else (next(iter(reasons)) if reasons else None)
    if top is None: return ""
    return {"timeout": "the AI took too long to answer", "unavailable": "the AI could not be used", "call_failed": "the AI could not be reached", "empty": "the AI gave an empty answer",
            "no_match": "the AI answered, but nothing in the answer matched the messages shown", "not_json": "the AI answered in a form Felixa could not use", "wrong_shape": "the AI answered in a form Felixa could not use", "skipped": "earlier parts had failed"}.get(top, "the AI could not be used")


# The codes whose own plain text (callers.plain) tells the person something to DO or what happened: not signed in, no credit, a rate limit, Anthropic busy or out of reach. The other codes (a call that failed, an
# answer that could not be read, a time limit) are told by the short reason words above.
SPECIFIC = (frozenset(FATAL) - {"cancelled"}) | {"anthropic_rate_limited", "anthropic_overloaded", "anthropic_unreachable", "claude_cli_slow"}


def reason_note(reasons: Mapping[str, int], codes: Mapping[str, int] | None = None) -> tuple[str, str]:
    """(phrase, sentence) for a note about calls that failed. When most of the failures came with a code that has a plain text of its own (SPECIFIC), the sentence is that text (callers.plain: "Anthropic is slowing
    requests down. Wait a minute and try again.") and the phrase is empty. Otherwise the phrase is `plain_reason(reasons)` and the sentence is empty. Codes and reasons only, never a word of the chat."""
    real = {k: v for k, v in (codes or {}).items() if v and k in SPECIFIC}
    counted = [v for k, v in reasons.items() if k != "skipped" and v]
    if real and max(real.values()) >= max(counted, default=0): return "", callers.plain(max(real, key=lambda k: (real[k], k)))
    return plain_reason(reasons), ""


class Recorder:
    """Wraps the caller for ONE window: remembers the error code of a call that raised (the reader swallows it and only says "missing"). An answer that only gives the instructions or the shape written in them back
    (callers.is_copy) is handed on as no text: the reader would take the shape ("seen 17, nothing found") for a window that was read. The three real callers do this already; this is for any other."""
    def __init__(self, inner): self.inner = inner; self.code: str | None = None; self.answers = 0; self.with_text = 0           # how many calls came back, and how many of them had some text (numbers only)

    async def __call__(self, system, user, model, schema):
        try: got = await self.inner(system, user, model, schema)
        except asyncio.CancelledError: raise
        except BaseException as e: self.code = getattr(e, "code", None) or ("timeout" if isinstance(e, asyncio.TimeoutError) else "call_failed"); raise
        text, meta = got if isinstance(got, tuple) and len(got) == 2 else (got, {})
        done = str(meta.get("done_reason") or "") if isinstance(meta, dict) else ""
        self.answers += 1; self.with_text += 1 if ((isinstance(text, str) and text.strip()) or done in ("copy", "length")) else 0          # a copy or a too long answer was something, not nothing
        if isinstance(text, str) and callers.is_copy(text, system, user): return "", {**(meta if isinstance(meta, dict) else {}), "done_reason": "copy"}
        return got


class _Tee:
    """Passes a call on and keeps how many observations the answer holds (a number, never the answer). The second look needs it to tell "the AI saw nothing" from "the AI gave hints and Felixa's checks dropped them"."""
    def __init__(self, inner): self.inner = inner; self.items = 0

    async def __call__(self, system, user, model, schema):
        got = await self.inner(system, user, model, schema)
        try:
            text = got[0] if isinstance(got, tuple) else got
            val, how = callers.loads_loose(text, system, user); items = hints_mod.items_of(val) if how == "ok" else None
            self.items = len(items) if isinstance(items, list) else 0
        except Exception:
            self.items = 0
        return got


class _Codes:
    """Passes a call on and counts the error codes of the calls that failed (codes only), so that the notes can say why the checks could not be used."""
    def __init__(self, inner): self.inner = inner; self.codes: Counter = Counter()

    async def __call__(self, system, user, model, schema):
        try: return await self.inner(system, user, model, schema)
        except asyncio.CancelledError: raise
        except BaseException as e:
            self.codes.update([getattr(e, "code", None) or ("timeout" if isinstance(e, asyncio.TimeoutError) else "call_failed")]); raise


class Health:
    def __init__(self): self.ok: Counter = Counter(); self.streak: Counter = Counter(); self.fatal: str | None = None

    def good(self, kind: str) -> None: self.ok[kind] += 1; self.streak[kind] = 0

    def bad(self, kind: str, code: str | None) -> None:
        self.streak[kind] += 1
        if code in FATAL: self.fatal = code

    def stopped(self, kind: str) -> bool:
        return self.fatal is not None or (self.streak[kind] >= BREAKER and not self.ok[kind])


def _read_info() -> dict: return {"windows": 0, "failed": 0, "reasons": Counter(), "codes": Counter()}
def _look_info() -> dict: return {"ran": False, "windows": 0, "windows_failed": 0, "reasons": Counter(), "codes": Counter(), "items": 0}          # items: observations the AI gave (the ones that passed every rule are in the Outcome)
def _pat_info() -> dict: return {"ran": False, "windows": 0, "windows_failed": 0, "reasons": Counter(), "codes": Counter(), "items": 0, "kept": 0, "repaired": 0, "rejected": Counter()}
def _track_info() -> dict: return {"ran": False, "windows": 0, "windows_failed": 0, "reasons": Counter(), "codes": Counter(), "items": 0, "kept": 0, "rejected": Counter(), "left_out": 0}          # left_out: messages not given to the AI (a chat over the cap)


class Outcome:
    """What the AI phase brought back (numbers, ids and validated structures; never text of its own). The `2` fields are the second independent read of In-depth."""
    def __init__(self):
        self.hint_found: list[dict] = []; self.pat_found: list[dict] = []; self.hint_found2: list[dict] = []; self.pat_found2: list[dict] = []
        self.track_found: list[dict] = []; self.track_info = _track_info()                          # the Tracks pass (tracks_ai): {"read", "marks"} of every window that worked
        self.read_info = _read_info(); self.read2_info = _read_info(); self.hint_info = _look_info(); self.hint2_info = _look_info(); self.pat_info = _pat_info(); self.pat2_info = _pat_info()
        self.seconds = 0.0; self.calls = 0; self.call_seconds: dict[str, float] = {}; self.fatal: str | None = None; self.depth = "screening"
        self.track_model: str | None = None                                                       # the model the Tracks pass read with (the stronger model of the engine); None when it did not run
        self.empathy_words: dict | None = None                                                    # empathy_words: the short explanation of the Empathy reading
        self.empathy_found: list[dict] = []; self.empathy_info = _track_info()                  # the Empathy pass (empathy_ai): {"read", "tags"} of every window that worked; `empathy_info` is counted like `track_info`
        self.track_conf: dict[tuple[str, int], int] = {}                                          # {(track, message number): how sure the AI was, 1 to 3} for the marks of the windows that worked: numbers only, for the clear/likely count of a row


def reading_options(engine_key: str, second: bool = False) -> ptb_reader.ReaderOpts:
    rt = 120.0 if engine_key in ("ollama", "claude_cli", "codex_cli") else 60.0
    return ptb_reader.ReaderOpts(read_timeout=rt, window=config.SECOND_READ_WINDOW, context=config.SECOND_READ_CONTEXT) if second else ptb_reader.ReaderOpts(read_timeout=rt)


async def read_window_task(reading, msgs: Sequence[Mapping], caller, model: str, opts: ptb_reader.ReaderOpts, lo: int, end: int, second: bool = False) -> tuple[bool, str | None, str | None]:
    """One reading window (labelled turns lo..end). Returns (it worked, reason code if not, error code). Fills `reading.hits` and `reading.read_ok` (the second read: `hits2` and `read_ok2`)."""
    turns, order = (reading.turns2, reading.order2) if second else (reading.turns, reading.order)
    hits, done = (reading.hits2, reading.read_ok2) if second else (reading.hits, reading.read_ok)
    rec = Recorder(caller)
    res = await ptb_reader.read_window(turns[:end], model=model, lo=lo, call=rec, opts=opts)
    ok = 0
    for r in res.reads:
        if r.status == "ok" and r.n - 1 >= lo and turns[r.n - 1].label and not msgs[order[r.n - 1]]["hand"]:
            k = order[r.n - 1]; done.add(k); ok += 1
            if r.cues: hits[k] = tuple(r.cues)
    if ok: return True, None, None
    if rec.code: return False, callers.reason_of(rec.code), rec.code
    return False, reading_reason(rec, res.coverage), None


def reading_reason(rec: "Recorder", coverage: Mapping[str, int]) -> str:
    """Why a reading window gave nothing, when no call raised: `skipped` when no call was made, `empty` when every answer was blank, `not_json` when an answer could not be read (or only gave the question back or was
    too long), and `no_match` for an answer that was read but whose numbers fit none of the messages shown (a `seen` below the first message, an id that is in no message). The last used to be called `empty`, which was
    not true: the answer was not empty."""
    if not rec.answers: return "skipped"
    if not rec.with_text: return "empty"
    if coverage.get("unparsable", 0): return "not_json"
    return "no_match"


async def run_ai(prepared: Sequence[Mapping], reading, caller, model: str, engine_key: str, names: Mapping[str, str], second_look: bool = True,
                 say: Callable[[str, int, int], None] | None = None, meter: Callable[[int, int | None], None] | None = None, parallel: int | None = None, big_picture_planned: bool = False,
                 depth: str = "screening", after_seconds: float = 0.0, meter_top: int = 95, tracks: Sequence[str] = (), tracks_model: str | None = None, empathy: bool = False, windows: Sequence[Sequence[int]] | None = None) -> Outcome:
    """Runs the reading, the second look and the pattern pass together (In-depth: and the second independent read of all three). `second_look` False runs the reading only. `after_seconds` is the time the
    later steps (the checks, the big picture) are expected to take, for the seconds left; `meter_top` is the percent this phase ends at. `tracks`: the tracks the person ticked; when there are some, the Tracks pass
    (tracks_ai) is queued with the others, after them: one call per window of 30 messages. With none, nothing is added and nothing changes. `tracks_model`: the model the Tracks pass reads with (the stronger model of the engine,
    callers.tracks_model); the model the person chose reads everything else, and also the Tracks when none is given. `empathy`: the Empathy pass (empathy_ai) is queued too, one call per window of 30 messages,
    read by the same model as the Tracks (`tracks_model`); `tracks` then does not list "empathy". `windows`: windows of the second look made by the caller (lists of indexes into `prepared`); with them the second look and the pattern pass run over exactly those windows, once (Screening), and `reading.chosen` is not used. Returns the Outcome."""
    par = max(1, parallel or config.ai_parallel(engine_key)); sem = asyncio.Semaphore(par); health = Health(); out = Outcome(); out.depth = depth; say = say or (lambda *a: None); meter = meter or (lambda *a: None)
    deep = depth == "in_depth"; track_model = tracks_model or model
    opts = reading_options(engine_key); opts2 = reading_options(engine_key, True); a_s, s_s, c_s, _k_s = estimate.call_seconds(engine_key, model)
    plan = reading.batches_plan(); reading.batches = len(plan); plan2 = reading.batches_plan2() if deep else []
    budget = config.SECOND_LOOK_CHARS.get(engine_key, 14000)
    wins = [list(w) for w in windows] if (windows is not None and second_look) else (hints_mod.make_windows(reading.chosen, prepared=prepared, budget=budget) if second_look and reading.chosen else [])          # `windows`: the Hermit reader's own (hermit_look); it never fills reading.chosen
    wins2 = hints_mod.make_windows(reading.chosen, size=config.SECOND_LOOK_WINDOW_2, prepared=prepared, budget=int(budget * 0.8), lead=config.SECOND_LOOK_CONTEXT_2, first=config.SECOND_LOOK_FIRST_2) if (deep and wins) else []
    hint_sys = hints_mod.system_prompt() if wins else ""; pat_sys = patterns_ai.system_prompt() if wins else ""
    tws, left_out = tracks_ai.limit(tracks_ai.make_windows(prepared, budget=tracks_ai.CHARS.get(engine_key, 14000))) if tracks else ([], 0); track_sys = tracks_ai.system_prompt(tracks) if tws else ""
    ews, e_left = empathy_ai.limit(empathy_ai.make_windows(prepared, budget=empathy_ai.CHARS.get(engine_key, 14000))) if empathy else ([], 0); emp_sys = empathy_ai.system_prompt() if ews else ""
    out.track_model = track_model if (tws or ews) else None
    total = {"read": len(plan), "read2": len(plan2), "hints": len(wins), "patterns": len(wins), "hints2": len(wins2), "patterns2": len(wins2), "empathy": len(ews), "tracks": len(tws)}; done = Counter()
    durations: dict[str, list[float]] = {k: [] for k in KINDS}
    prior = {"read": a_s, "read2": a_s * 1.15, "hints": s_s * config.HINT_WINDOW / 2, "patterns": s_s * config.HINT_WINDOW / 2, "hints2": s_s * config.SECOND_LOOK_WINDOW_2 / 2, "patterns2": s_s * config.SECOND_LOOK_WINDOW_2 / 2,
             "empathy": estimate.track_call_seconds(engine_key, model, track_model), "tracks": estimate.track_call_seconds(engine_key, model, track_model)}
    infos = {"read": out.read_info, "read2": out.read2_info, "hints": out.hint_info, "hints2": out.hint2_info, "patterns": out.pat_info, "patterns2": out.pat2_info, "empathy": out.empathy_info, "tracks": out.track_info}
    out.read_info["windows"] = total["read"]; out.read2_info["windows"] = total["read2"]
    for k in ("hints", "hints2", "patterns", "patterns2", "empathy", "tracks"): infos[k].update(ran=bool(total[k]), windows=total[k])
    out.track_info["left_out"] = left_out; out.empathy_info["left_out"] = e_left
    t_start = time.monotonic()

    def avg(kind: str) -> float:
        d = durations[kind]; return sum(d) / len(d) if d else prior[kind]

    label_of = dict(STAGE_LABEL); announced: set[str] = set(); last: list = [None]; ended = {"yes": False}            # ended: a callback raised, so the run is over and no further window may start

    def emit(kind: str) -> None:
        ev = (label_of[kind], done[kind], total[kind])
        if ev != last[0]: last[0] = ev; say(*ev)

    def report(kind: str) -> None:
        """A pass that has just finished says so once (done = total); then the earliest pass that is not finished reports. So the label never flips back and the counts only go up."""
        if total[kind] and done[kind] >= total[kind] and kind not in announced: announced.add(kind); emit(kind)
        nxt = next((k for k in KINDS if done[k] < total[k]), None)
        if nxt: emit(nxt)
        work = sum(total[k] * avg(k) for k in total) or 1.0; left = sum((total[k] - done[k]) * avg(k) for k in total)
        meter(int(5 + (meter_top - 5) * (1.0 - left / work)), int(left / par + after_seconds + (c_s if big_picture_planned else 0.0)))

    async def unit(kind: str, make) -> None:
        async with sem:
            if ended["yes"]: return                                                                      # the run was ended while this window waited: no new call
            if health.stopped(kind): res = (False, "skipped", health.fatal); dur = None                      # the code that ended the run (no login, a usage limit ...), so that the note can say it; None when the pass gave up after three failures in a row
            else:
                t0 = time.monotonic()
                try: res = await make()
                except Exception: res = (False, "call_failed", None)                                  # one window that breaks in an unexpected way never takes the others with it
                dur = time.monotonic() - t0
            if dur is not None: durations[kind].append(dur)
            info = infos[kind]
            ok, reason, code = res[0], res[1], res[2]
            if ok: health.good(kind)
            else:
                health.bad(kind, code); (info["reasons"]).update([reason or "call_failed"]); info["failed" if kind.startswith("read") else "windows_failed"] += 1
                if code: info["codes"].update([code])
            done[kind] += 1
            try: report(kind)
            except BaseException: ended["yes"] = True; raise                                             # before the place is given up: the windows that wait never get it for a call

    def make_read(lo: int, end: int, second: bool):
        async def go(): return await read_window_task(reading, prepared, caller, model, opts2 if second else opts, lo, end, second)
        return go

    def make_hints(idx: Sequence[int], second: bool):
        async def go():
            tee = _Tee(caller); res = await hints_mod.ask_window(prepared, idx, tee, model, names, hint_sys); got, reason, code = res[0], res[1], res[2]
            if reason is None:
                (out.hint_found2 if second else out.hint_found).extend(got); (out.hint2_info if second else out.hint_info)["items"] += tee.items          # given, and kept: "found no hints" is only true when none were given
            return reason is None, reason, code
        return go

    def make_patterns(idx: Sequence[int], second: bool):
        async def go():
            got, reason, code, stats = await patterns_ai.ask_window(prepared, idx, caller, model, names, pat_sys)
            if reason is None:
                pi = out.pat2_info if second else out.pat_info
                (out.pat_found2 if second else out.pat_found).extend(got); pi["items"] += stats["items"]; pi["kept"] += stats["kept"]; pi["repaired"] += stats["repaired"]; pi["rejected"].update(stats["rejected"])
            return reason is None, reason, code
        return go

    def make_tracks(win: Mapping):
        async def go():
            conf: dict = {}
            got, reason, code, stats = await tracks_ai.ask_window(prepared, win, caller, track_model, tracks, track_sys, conf)
            ti = out.track_info; ti["items"] += stats["items"]; ti["kept"] += stats["kept"]; ti["rejected"].update({k: v for k, v in stats.items() if k.startswith("rejected")})
            if reason is None: out.track_found.append(got); out.track_conf.update(conf)                  # only the windows that worked: their numbers sit beside their marks
            return reason is None, reason, code
        return go

    def make_empathy(win: Mapping):
        async def go():
            got, reason, code, stats = await empathy_ai.ask_window(prepared, win, caller, track_model, emp_sys)
            ei = out.empathy_info; ei["items"] += stats["items"]; ei["kept"] += stats["kept"]; ei["rejected"].update({k: v for k, v in stats.items() if k.startswith("rejected")})
            if reason is None: out.empathy_found.append(got)                                            # only the windows that worked: their numbers sit beside their tags
            return reason is None, reason, code
        return go

    tasks = [unit("read", make_read(lo, end, False)) for lo, end in plan]
    for idx in wins: tasks.append(unit("hints", make_hints(idx, False))); tasks.append(unit("patterns", make_patterns(idx, False)))
    tasks += [unit("read2", make_read(lo, end, True)) for lo, end in plan2]
    for idx in wins2: tasks.append(unit("hints2", make_hints(idx, True))); tasks.append(unit("patterns2", make_patterns(idx, True)))
    tasks += [unit("empathy", make_empathy(w)) for w in ews]                                            # the Empathy pass, then the Tracks pass: the findings of the engine wait for neither
    tasks += [unit("tracks", make_tracks(w)) for w in tws]                                              # last: the findings of the engine do not wait for the Tracks
    try:
        first = next((k for k in KINDS if total[k]), None)                                              # the first pass that has windows: with no category that is the Tracks, and "Reading with the AI" would be false
        if first: emit(first); meter(5, int(sum(total[k] * prior[k] for k in total) / par + after_seconds))
    except BaseException:
        for t in tasks: t.close()                                                                      # the run was ended before the first window: none of them is started
        raise
    if tasks: await asyncio.gather(*tasks)
    out.seconds = time.monotonic() - t_start; out.fatal = health.fatal; out.calls = getattr(caller, "calls", 0)
    out.call_seconds = {k: (sum(v) / len(v) if v else 0.0) for k, v in durations.items()}
    return out


async def run_check_stage(cases: Sequence[verify.Case], prepared: Sequence[Mapping], caller, model: str, engine_key: str, depth: str, say: Callable[[str, int, int], None] | None = None,
                          meter: Callable[[int, int | None], None] | None = None, parallel: int | None = None, start_percent: int = 80, end_percent: int = 96, after_seconds: float = 0.0) -> verify.Checks:
    """The checks: one call per finding (see verify.py), up to `parallel` at once. Reports its progress between `start_percent` and `end_percent`."""
    par = max(1, parallel or config.ai_parallel(engine_key)); say = say or (lambda *a: None); meter = meter or (lambda *a: None); _a, _s, _c, k_s = estimate.call_seconds(engine_key, model)
    n = len(cases)
    if n: say(CHECK_LABEL, 0, n); meter(start_percent, int(n * k_s / par + after_seconds))

    def tick(done: int, total: int) -> None:
        say(CHECK_LABEL, done, total); meter(int(start_percent + (end_percent - start_percent) * done / max(1, total)), int((total - done) * k_s / par + after_seconds))
    tap = _Codes(caller); checks = await verify.run_checks(cases, prepared, tap, model, depth, par, tick)
    try: checks.codes = tap.codes                                              # error codes of the checks that failed (verify.Checks has `reasons`; the codes are kept here)
    except Exception: pass
    return checks
