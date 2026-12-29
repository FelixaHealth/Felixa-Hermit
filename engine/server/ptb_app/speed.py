"""How fast this server really reads. After each finished run the engine keeps one number: the seconds it took divided by the seconds it had promised. The next promise is multiplied by the middle of the last five numbers, so the time shown on the waiting screen follows the real speed of the AI reader on this computer.
Only seconds are kept: no chat text, no names. A reading with the word rules is not timed."""
from __future__ import annotations
import json, os, threading
from pathlib import Path

FILE_NAME = "speed.json"
KEEP = 5                                        # the last runs that count
LOW, HIGH = 0.4, 40.0                           # a factor outside this is a stuck or a cancelled run, not a speed
_lock = threading.Lock()
_ratios: dict[str, list[float]] = {}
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
            if isinstance(got, dict): _ratios.update({str(k): [float(x) for x in v][-KEEP:] for k, v in got.items() if isinstance(v, list)})
    except Exception:
        pass                                    # a missing or broken note never stops a run


def _save() -> None:
    f = _path()
    if not f: return
    try:
        f.parent.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps(_ratios), "utf-8")
    except Exception:
        pass


def key_of(engine_key: str, light: bool = False) -> str:
    return f"{engine_key}:{'light' if light else 'full'}"


def factor(engine_key: str, light: bool = False) -> float:
    """What to multiply the engine's own promise by: 1.0 until a run of this reader has been timed."""
    with _lock:
        _load(); r = sorted(_ratios.get(key_of(engine_key, light)) or [])
    return r[len(r) // 2] if r else 1.0


def record(engine_key: str, light: bool, promised_s: float, took_s: float) -> None:
    """One finished run: `promised_s` is what the run was told it would take before it started (without any earlier correction)."""
    if engine_key == "rules" or promised_s < 3 or took_s <= 0: return
    ratio = took_s / promised_s
    if not (LOW <= ratio <= HIGH): return
    with _lock:
        _load(); k = key_of(engine_key, light); _ratios[k] = (_ratios.get(k, []) + [round(ratio, 3)])[-KEEP:]; _save()


def clear() -> None:
    with _lock:
        _ratios.clear()
