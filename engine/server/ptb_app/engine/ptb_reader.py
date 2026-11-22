"""Pre-toxic behaviour (PTB) local-model reader: reads a conversation window by window into cues from the frozen vocabulary, and never raises (design 2.11, 4.4, 4.8).

It replaces, for PTB, the habits of the existing act reader (be_llm_acts) that cost an upload hours when Ollama was down or silently dropped the last turn of a window:
  - the answer is SPARSE and schema-constrained: only turns with a cue appear, each cue is an id from the 90, a strength k (1 to 3) and an ordinal sureness p (1 to 4; ptb_confidence.ORDINAL_P maps it to a probability)
  - the answer must carry `seen`, the highest labelled turn the model read. A turn above `seen` is `missing`, never silently clean; `done_reason` "length" or a bare array or truncated JSON is `unparsable`
  - an unusable window is retried ONCE with its unread turns split in halves (ReaderOpts.retry); a call that fails outright (Ollama down, a timeout, an error status) is not retried, because halving
    cannot help; after `breaker` consecutive failed windows every remaining window is `unavailable` without a call, and the run is rules-only (the word rules of ptb_cues stand on their own)
  - coercion is strict: a number must be a whole number in range (a boolean or a word is not one), "false" as a turn's cue list means no cues, an unknown cue id is dropped and COUNTED, a cue on a turn
    that was not labelled is dropped and counted; nothing a model says is taken on trust beyond the closed vocabulary
A window is `window` labelled turns (14) with `context` earlier turns (3) shown unmarked; a turn that is not labelled (a hand-off turn, a turn with no rating: `label` False) is context only and never read.
The caller decides WHICH windows are worth a model call (hybrid mode) and merges the cues with the word rules (ptb_cues.merge); this module only reads what it is given. Live streams label only the newest
turn: pass the recent turns and `lo` = its index. Turn numbers in a prompt start at 1 in every window, so a training bundle and a served window look alike (ptb_prompt).
The text of a turn is sent to the local Ollama only, and nothing is kept: the result holds cue ids and numbers. A missing or failed reading is a status, never a finding; the reader is an unvalidated candidate.
Unvalidated: no accuracy of the model has been measured; `estimate` is a guess until scripts/ptb_bench_reader.py has measured the model on this machine."""
from __future__ import annotations
import asyncio, inspect, json, math, os, time
from dataclasses import asdict, dataclass
from math import ceil
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Awaitable, Callable, Iterable, Mapping, Sequence
from . import ptb_confidence, ptb_config, ptb_cues, ptb_llm, ptb_prompt
from .ptb_types import CueHit

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

Caller = Callable[[str, str, str, dict | None], Awaitable[str]]     # (system, user, model, json_schema) -> raw answer text. A caller may return (text, {"done_reason", "prompt_tokens", "eval_tokens"}) instead.
STATUSES = ("ok", "missing", "unparsable", "skipped", "unavailable")
EST_LOW_S, EST_HIGH_S = 3.0, 8.0        # seconds per 14-turn window on a 7B model: the design's estimate, used until a measurement exists (design 4.4)
FALLBACK_MODEL = "qwen2.5:7b"
DIGEST_TTL = 300.0                      # seconds an Ollama digest is remembered (tags are immutable; the base tag could be pulled again)
_NO_CUES = ("", "false", "none", "null", "[]")
_COUNTERS = ("calls", "retries", "windows_ok", "windows_failed", "tokens_in", "tokens_out", "unknown_ids", "bad_entries")
_DIGESTS: dict[str, tuple[float, str]] = {}


@dataclass(frozen=True, slots=True)
class ReaderTurn:
    speaker: str
    text: str
    label: bool                 # False = context only: it is shown to the model and never labelled


@dataclass(frozen=True, slots=True)
class TurnRead:
    n: int                      # 1-based position of the turn in the list given to read_window
    status: str                 # ok | missing | unparsable | skipped | unavailable
    cues: tuple[CueHit, ...]    # only for status ok; source "l", p from the ordinal, no span


@dataclass(frozen=True, slots=True)
class ReaderOpts:
    window: int = 14
    context: int = 3
    max_chars: int = ptb_prompt.MAX_CHARS
    num_ctx: int = 8192
    num_predict: int = 700
    connect_timeout: float = 3.0
    read_timeout: float = 120.0
    breaker: int = 2
    retry: int = 1
    seed: int = 7


@dataclass(frozen=True, slots=True)
class ReadResult:
    reads: tuple[TurnRead, ...]         # one per turn given, in order
    coverage: Mapping[str, int]         # turns ok missing unparsable skipped unavailable windows_ok windows_failed retries tokens_in tokens_out seconds (+ calls unknown_ids bad_entries)
    info: Mapping[str, Any]             # reader_version mode model_tag model_digest prompt_hash vocab_version options


@dataclass(frozen=True, slots=True)
class Parsed:
    seen: int                                   # the highest labelled turn the model says it read; 0 when the answer carried no usable `seen`
    reads: Mapping[int, tuple[CueHit, ...]]     # window turn number (from 1) -> cues, only turns with at least one valid cue
    unknown_ids: int                            # cue ids outside the vocabulary that were dropped
    bad_entries: int                            # entries that were not usable (wrong shape, a turn that was not labelled, a k or p out of range) and were dropped


# ---- the parser (also what the training tests use to check their targets) ----------------------------------------------------------------------------------------------------------------------------------------

def _whole(v: Any, lo: int, hi: int) -> int | None:
    """A whole number in lo..hi, or None. A boolean is not a number; "3" and 3.0 are; "three" and 3.5 are not."""
    if isinstance(v, bool): return None
    try:
        if isinstance(v, str): v = int(v.strip()) if v.strip().isdigit() else None
        elif isinstance(v, float): v = int(v) if v == int(v) else None
        elif not isinstance(v, int): v = None
    except (ValueError, OverflowError): return None
    return v if v is not None and lo <= v <= hi else None


def parse_answer(text: Any, labelled: Iterable[int] | None = None) -> Parsed | None:
    """The sparse answer {"seen": N, "r": [{"n": 3, "c": [{"id": ..., "k": 1..3, "p": 1..4}]}]} read strictly. None when it cannot be used at all: not JSON (truncated JSON included), not an object, or no list under "r".
    `labelled`: the turn numbers that were labelled in the window; an entry for any other number is dropped and counted. A turn whose "c" is false, "false", null or empty has no cues. A cue id outside the
    vocabulary is dropped and counted, so are a cue with a k or p outside range and an entry of the wrong shape. The same id twice in a turn keeps the stronger. At most 8 cues per turn (highest p x k)."""
    try:
        d = json.loads(text) if isinstance(text, str) else None
    except (ValueError, RecursionError):
        return None
    if not isinstance(d, dict) or not isinstance(d.get("r"), list): return None
    seen = _whole(d.get("seen"), 0, 10 ** 6) or 0
    allowed = None if labelled is None else set(labelled)
    voc = ptb_cues.vocabulary(); ordinal = ptb_confidence.ORDINAL_P
    per: dict[int, dict[str, tuple[int, int]]] = {}; unknown = bad = 0
    for item in d["r"]:
        n = _whole(item.get("n"), 1, 10 ** 6) if isinstance(item, dict) else None
        if n is None or (allowed is not None and n not in allowed): bad += 1; continue
        c = item.get("c")
        if c is None or c is False or (isinstance(c, str) and c.strip().lower() in _NO_CUES): c = []
        if not isinstance(c, list): bad += 1; continue
        slot = per.setdefault(n, {})
        for e in c:
            if not isinstance(e, dict): bad += 1; continue
            cid = e.get("id")
            if not isinstance(cid, str) or cid not in voc: unknown += 1; continue
            k, p = _whole(e.get("k"), 1, 3), _whole(e.get("p"), 1, 4)
            if k is None or p is None: bad += 1; continue
            if cid not in slot or (k, p) > slot[cid]: slot[cid] = (k, p)
    reads: dict[int, tuple[CueHit, ...]] = {}
    for n, slot in per.items():
        hits = sorted((CueHit(cid, ordinal[p], k, "l") for cid, (k, p) in slot.items()), key=lambda h: (-h.p * h.k, h.cue))
        if hits: reads[n] = tuple(hits[:ptb_cues.MAX_CUES])
    return Parsed(seen, MappingProxyType(reads), unknown, bad)


# ---- one reading run ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _flag(v: Any) -> bool:
    if isinstance(v, bool): return v
    if isinstance(v, str): return v.strip().lower() in ("true", "1", "yes")
    return isinstance(v, int) and v == 1


def _turns(turns: Any) -> list[ReaderTurn]:
    """The turns as clean ReaderTurn objects: a speaker that is a string, a text that is a string (anything else is empty), a label that is a real boolean ("false" is false). Not a sequence: no turns."""
    try: items = list(turns)
    except TypeError: return []
    out = []
    for t in items:
        text = getattr(t, "text", "")
        out.append(ReaderTurn(str(getattr(t, "speaker", "") or ""), text if isinstance(text, str) else "", _flag(getattr(t, "label", False))))
    return out


def _plan(turns: Sequence[ReaderTurn], lo: int, window: int) -> list[list[int]]:
    """Windows of up to `window` labelled turns from index lo on (lists of turn indexes). A window never spans more than SPAN x window turns (context-only turns in between count), so a run of hand-off or
    unrated turns cannot push a prompt past num_ctx: Ollama then drops the START of the prompt, which is the system text."""
    wins: list[list[int]] = []; cur: list[int] = []; span = window + window // 2
    for i in range(lo, len(turns)):
        if not turns[i].label: continue
        if cur and (len(cur) >= window or i - cur[0] >= span): wins.append(cur); cur = []
        cur.append(i)
    if cur: wins.append(cur)
    return wins


def _count(v: Any) -> int:
    return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else 0


class _Run:
    def __init__(self, turns: list[ReaderTurn], model: str, call: Caller | None, opts: ReaderOpts) -> None:
        self.turns = turns; self.model = model; self.call = call; self.opts = opts
        self.window = max(1, int(opts.window)); self.context = max(0, int(opts.context)); self.retry = max(0, int(opts.retry)); self.breaker = max(1, int(opts.breaker))
        self.guard = max(0.001, float(opts.connect_timeout) + float(opts.read_timeout))      # a hung caller is cut off at the budget the HTTP client would have used
        self.profile = ptb_prompt.profile_for(model); self.system = ptb_prompt.system_prompt(self.profile); self.schema = ptb_prompt.json_schema(self.window)
        self.status = ["skipped"] * len(turns); self.cues: list[tuple[CueHit, ...]] = [()] * len(turns)
        self.c = dict.fromkeys(_COUNTERS, 0); self.dead = False

    async def ask(self, user: str) -> tuple[str, Mapping[str, Any]]:
        async def go() -> Any:
            if self.call is None: return await ptb_llm.chat_json(self.system, user, self.model, self.schema, self.opts)
            r = self.call(self.system, user, self.model, self.schema)
            return await r if inspect.isawaitable(r) else r
        r = await asyncio.wait_for(go(), self.guard)
        text, meta = r if isinstance(r, tuple) and len(r) == 2 else (r, {})
        return (text if isinstance(text, str) else ""), (meta if isinstance(meta, Mapping) else {})

    def fail(self, idx: Iterable[int], kind: str) -> None:
        for i in idx: self.status[i] = kind; self.cues[i] = ()

    async def read(self, idx: list[int], depth: int) -> None:
        """One call for the labelled turns idx (ascending turn indexes). Turns the answer covers are `ok`; the rest are retried in halves once, then fail with the kind of the last failure."""
        lo, hi = idx[0], idx[-1] + 1
        first, _ = ptb_prompt.window_span(lo, hi, self.context, len(self.turns))
        want = {i - first + 1: i for i in idx}                     # prompt turn number -> turn index
        self.c["calls"] += 1
        try:
            text, meta = await self.ask(ptb_prompt.user_prompt(self.turns, lo, hi, self.context, self.opts.max_chars))
        except Exception:                                          # Ollama down, a timeout, an error status, a caller that raised: nothing to halve, and no more calls for this window
            self.dead = True; self.fail(idx, "missing"); return
        self.c["tokens_in"] += _count(meta.get("prompt_tokens")); self.c["tokens_out"] += _count(meta.get("eval_tokens"))
        parsed = None if meta.get("done_reason") == "length" else parse_answer(text, want)
        left: list[int] = []; kind = "unparsable"
        if parsed is None: left = list(idx)
        else:
            kind = "missing"; self.c["unknown_ids"] += parsed.unknown_ids; self.c["bad_entries"] += parsed.bad_entries
            for n, i in want.items():
                if n <= parsed.seen: self.status[i] = "ok"; self.cues[i] = parsed.reads.get(n, ())
                else: left.append(i)
        if not left: return
        if depth >= self.retry or (len(left) == 1 and len(idx) == 1): self.fail(left, kind); return      # a lone turn asked again would get the same answer (temperature 0, fixed seed)
        self.c["retries"] += 1; mid = (len(left) + 1) // 2
        for half in (left[:mid], left[mid:]):
            if not half: continue
            if self.dead: self.fail(half, "missing")
            else: await self.read(half, depth + 1)

    async def go(self, lo: int, progress: Callable[[int, int], Any] | None) -> None:
        wins = _plan(self.turns, lo, self.window); consec = 0
        for done, w in enumerate(wins, 1):
            if consec >= self.breaker:
                for i in w: self.status[i] = "unavailable"
            else:
                for i in w: self.status[i] = "pending"
                self.dead = False; await self.read(w, 0)
                ok = all(self.status[i] == "ok" for i in w)
                self.c["windows_ok" if ok else "windows_failed"] += 1; consec = 0 if ok else consec + 1
            if progress is not None:
                try:
                    r = progress(done, len(wins))
                    if inspect.isawaitable(r): await r
                except Exception: pass                              # a broken progress callback never stops a reading


async def _digest_of(model: str) -> str:
    """The Ollama digest (hex, no "sha256:" prefix) of an installed tag, or "" when it cannot be found. Remembered for DIGEST_TTL seconds. Never raises."""
    hit = _DIGESTS.get(model)
    if hit is not None and time.monotonic() - hit[0] < DIGEST_TTL: return hit[1]
    try:
        for m in await ptb_llm.list_models():
            if model in (m.get("name"), m.get("model")) or (":" not in model and f"{model}:latest" in (m.get("name"), m.get("model"))):
                d = str(m.get("digest") or "").removeprefix("sha256:").strip().lower()
                if d: _DIGESTS[model] = (time.monotonic(), d); return d
    except Exception:
        pass
    return ""


def _result(run: _Run | None, turns: list[ReaderTurn], model: str, opts: ReaderOpts, seconds: float, digest: str) -> ReadResult:
    status = run.status if run is not None else ["missing" if t.label else "skipped" for t in turns]
    status = ["missing" if s == "pending" else s for s in status]
    reads = tuple(TurnRead(i + 1, s, run.cues[i] if run is not None and s == "ok" else ()) for i, s in enumerate(status))
    cov: dict[str, Any] = {"turns": len(turns), **{s: status.count(s) for s in STATUSES}}
    c = run.c if run is not None else dict.fromkeys(_COUNTERS, 0)
    cov.update({k: c[k] for k in ("windows_ok", "windows_failed", "retries", "tokens_in", "tokens_out", "calls", "unknown_ids", "bad_entries")}); cov["seconds"] = round(seconds, 3)
    profile = ptb_prompt.profile_for(model)
    info = {"reader_version": ptb_config.READER_VERSION, "mode": ptb_config.reader_mode(), "model_tag": model, "model_digest": digest, "prompt_hash": ptb_prompt.prompt_hash(profile),
            "vocab_version": ptb_config.CUE_VERSION, "options": asdict(opts)}
    return ReadResult(reads, MappingProxyType(cov), MappingProxyType(info))


async def read_window(turns: Sequence[ReaderTurn], *, model: str, lo: int = 0, call: Caller | None = None, opts: ReaderOpts = ReaderOpts(), progress: Callable[[int, int], Any] | None = None) -> ReadResult:
    """Reads the labelled turns of `turns` from index `lo` on, window by window, one call at a time, and returns one TurnRead per turn. NEVER raises, except asyncio.CancelledError.
    Turns before `lo` and turns with label False are `skipped` (context only). `call` replaces the Ollama call (tests, caching): (system, user, model, schema) -> answer text, or (text, {"done_reason", ...}).
    `progress(done_windows, total_windows)` is called after each window, sync or async. The profile of the prompt follows the model tag (ptb_prompt.profile_for). See the module text for the failure rules."""
    t0 = time.monotonic(); model = str(model or ""); opts = opts if isinstance(opts, ReaderOpts) else ReaderOpts(); seq = _turns(turns); run: _Run | None = None; digest = ""
    try:
        run = _Run(seq, model, call, opts)
        try: start = min(max(0, int(lo)), len(seq))
        except (TypeError, ValueError): start = 0
        await run.go(start, progress)
        if call is None and "ok" in run.status: digest = await _digest_of(model)
    except Exception:
        pass                                                        # content never raises: whatever is still unread below is `missing`
    try:
        return _result(run, seq, model, opts, time.monotonic() - t0, digest)
    except Exception:
        return ReadResult(tuple(TurnRead(i + 1, "missing", ()) for i in range(len(seq))), MappingProxyType({"turns": len(seq), "missing": len(seq)}), MappingProxyType({"model_tag": model}))


# ---- which model, and how long ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def resolve_model(db: "Session | None", explicit: str | None = None) -> str:
    """The model tag the PTB reader uses. Order: explicit, the live tuned model of the registry (ptb_registry.active_reader_model), FELIXA_PTB_MODEL, the base model of the app's own rating step
    (community_health.felixa_model). A tuned tag is never put into FELIXA_MODEL or FELIXA_ENGINE_MODEL (design 4.4). Never raises: a registry that is missing or fails is skipped."""
    if isinstance(explicit, str) and explicit.strip(): return explicit.strip()
    if db is not None:
        try:
            from . import ptb_registry
            tag = ptb_registry.active_reader_model(db)
            if isinstance(tag, str) and tag.strip(): return tag.strip()
        except Exception:
            pass
    env = (os.getenv("FELIXA_PTB_MODEL") or "").strip()
    if env: return env
    try:
        from . import community_health
        return str(community_health.felixa_model()).strip() or FALLBACK_MODEL
    except Exception:
        return FALLBACK_MODEL


def bench_file() -> Path:
    """Where scripts/ptb_bench_reader.py writes its measurements: FELIXA_PTB_BENCH_FILE, else ptb_bench.json in the app's data folder (FELIXA_DATA_DIR as database.py reads it, else data/ at the repo root)."""
    explicit = (os.getenv("FELIXA_PTB_BENCH_FILE") or "").strip()
    if explicit: return Path(explicit)
    return Path((os.getenv("FELIXA_DATA_DIR") or "").strip() or Path(__file__).resolve().parent.parent / "data") / "ptb_bench.json"


def estimate(n_messages: int, model: str) -> dict:
    """How long a full reading of n_messages by `model` could take: {"low_s", "high_s", "basis"}. basis "measured" when data/ptb_bench.json holds a measurement for this tag (median and 90th percentile
    seconds per window, times the number of windows), else "estimate" (3 to 8 seconds per window of 14 messages). It is an upper bound for `hybrid`, which reads only some windows. Never raises."""
    try: n = max(0, int(n_messages))
    except (TypeError, ValueError): n = 0
    windows = ceil(n / ReaderOpts().window); low, high, basis = EST_LOW_S, EST_HIGH_S, "estimate"
    try:
        m = json.loads(bench_file().read_text(encoding="utf-8"))["models"][model]
        p50, p90 = float(m["p50_s"]), float(m["p90_s"])
        if math.isfinite(p50) and math.isfinite(p90) and 0 < p50 <= p90: low, high, basis = p50, p90, "measured"
    except Exception:
        pass
    return {"low_s": round(windows * low, 1), "high_s": round(windows * high, 1), "basis": basis}
