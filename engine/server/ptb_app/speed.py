"""How fast this server really reads. After each finished run the engine keeps one number: the seconds it took divided by the seconds it had promised. The next promise is multiplied by the middle of the last five numbers, so the time shown on the waiting screen follows the real speed of the AI reader on this computer.
Only seconds are kept: no chat text, no names. A reading with the word rules is not timed."""
from __future__ import annotations
import json, os, threading, time
from pathlib import Path

FILE_NAME = "speed.json"
KEEP = 5                                        # the last runs that count
LOW, HIGH = 0.4, 40.0                           # a factor outside this is a stuck or a cancelled run, not a speed
_lock = threading.Lock()
_ratios: dict[str, list[float]] = {}
_runs: list[dict] = []                         # the last timed runs, newest last: seconds and counts only (RUNS_KEEP)
RUNS_KEEP = 20
_loaded = False


def _path() -> Path | None:
    p = (os.getenv("PTB_DATA_DIR") or "").strip()
    if not p: return None
    return Path(p).expanduser() / FILE_NAME


def _load() -> None:
    global _loaded
    if _loaded: return
    _loaded = True
    f = _path()
    try:
        if f and f.is_file():
            got = json.loads(f.read_text("utf-8"))
            if isinstance(got, dict):
                _ratios.update({str(k): [float(x) for x in v][-KEEP:] for k, v in got.items() if isinstance(v, list) and k != "_runs"})
                _runs[:] = [r for r in (got.get("_runs") or []) if isinstance(r, dict)][-RUNS_KEEP:]
    except Exception:
        pass                                    # a missing or broken note never stops a run


def _save() -> None:
    f = _path()
    if not f: return
    try:
        f.parent.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps({**_ratios, "_runs": _runs}), "utf-8")
    except Exception:
        pass


def tag(engine_key: str, model: str | None = None) -> str:
    """A reader and, for the logins, its model: Haiku and Sonnet have their own speed."""
    return f"{engine_key}@{model}" if model and engine_key in ("claude_cli", "codex_cli") else engine_key


def key_of(engine_key: str, light: bool = False) -> str:
    return f"{engine_key}:{'light' if light else 'full'}"


def factor(engine_key: str, light: bool = False) -> float:
    """What to multiply the engine's own promise by: 1.0 until a run of this reader has been timed."""
    with _lock:
        _load(); r = sorted(_ratios.get(key_of(engine_key, light)) or [])
    return r[len(r) // 2] if r else 1.0


def record(engine_key: str, light: bool, promised_s: float, took_s: float, messages: int = 0, told_s: float | None = None) -> None:
    """One finished run: `promised_s` is what the run was told it would take before it started (without any earlier correction)."""
    engine_key, _, model = engine_key.partition("@")
    if engine_key == "rules" or promised_s < 3 or took_s <= 0: return
    ratio = took_s / promised_s; engine_key = tag(engine_key, model) if model else engine_key
    if not (LOW <= ratio <= HIGH): return
    with _lock:
        _load(); k = key_of(engine_key, light); _ratios[k] = (_ratios.get(k, []) + [round(ratio, 3)])[-KEEP:]
        _runs.append({"at": int(time.time()), "engine": engine_key.partition("@")[0], "model": engine_key.partition("@")[2], "light": bool(light), "messages": int(messages), "told": round(told_s if told_s is not None else promised_s), "took": round(took_s)}); del _runs[:-RUNS_KEEP]
        _save()


def report() -> dict:
    """What Master shows: the last timed runs (newest first) and their middle speed. Seconds and counts only."""
    with _lock:
        _load(); runs = list(reversed(_runs))
    per = sorted(r["took"] / r["messages"] for r in runs if r.get("messages", 0) >= 5 and r.get("took", 0) > 0)
    took = sorted(r["took"] for r in runs if r.get("took", 0) > 0)
    mid = lambda v: v[len(v) // 2] if v else None
    return {"runs": runs[:10], "count": len(runs), "seconds_per_message": round(mid(per), 2) if per else None, "typical_seconds": mid(took)}


def clear() -> None:
    with _lock:
        _ratios.clear(); _runs.clear()
