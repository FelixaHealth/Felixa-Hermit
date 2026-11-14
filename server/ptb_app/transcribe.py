"""Transcribe: turns a voice file into text ON THIS COMPUTER, with the faster-whisper program and speech models that are already on the Mac. Nothing is sent anywhere, nothing is downloaded, and the sound
is read from memory: no copy of it is written to disk. The text goes into the box where a chat is pasted, so the person can check it and add who spoke before anything is analysed. The analysis itself is not touched.

There is no limit on the size of a voice file, on how long the recording is, or on how long the text may be, and no time limit: the only boundary is the memory of this computer (limits.py). A long recording takes a while, so the
page asks how far it is (`reading.report`: "Heard 12:30 of 2:05:00.") and can stop it (`reading.check`).

Models: the first folder that holds one. PTB_SPEECH_DIR, then <data folder>/speech_models, then the folder the owner's other app uses. An English model ("small.en") is better for English; a small model that
knows many languages ("tiny") is used first to hear the language and for every other language: its text is rougher, and the page says so.
"""
from __future__ import annotations

import io
import os
import threading
import time
from pathlib import Path

from . import reading

_LOCK = threading.Lock()
_models: dict[str, object] = {}


def _dirs() -> list[Path]:
    out = []
    env = (os.environ.get("PTB_SPEECH_DIR") or "").strip()
    if env: out.append(Path(env))
    data = (os.environ.get("PTB_DATA_DIR") or "").strip()
    if data: out.append(Path(data) / "speech_models")
    out.append(Path.home() / "Library" / "Application Support" / "PTB" / "speech_models")
    out.append(Path("/Users/felixa/VitoApp/data/speech_models"))
    return out


def _find(size: str) -> Path | None:
    for d in _dirs():
        if (d / f"models--Systran--faster-whisper-{size}").is_dir(): return d
    return None


_seen: tuple[float, dict] | None = None


def status() -> dict:
    """{available, reason, english, other}: whether this computer can transcribe, and which kinds of speech. Looked up at most every 30 seconds."""
    global _seen
    if _seen and time.monotonic() - _seen[0] < 30: return _seen[1]
    got = _status(); _seen = (time.monotonic(), got); return got


def _status() -> dict:
    try:
        import faster_whisper  # noqa: F401
    except Exception:
        return {"available": False, "reason": "The speech program (faster-whisper) is not installed on this computer.", "english": False, "other": False}
    en, multi = _find("small.en") is not None, _find("tiny") is not None
    if not (en or multi): return {"available": False, "reason": "No speech model was found on this computer. Nothing is downloaded for you.", "english": False, "other": False}
    return {"available": True, "reason": None, "english": en, "other": multi}


def _model(size: str):
    if size not in _models:
        from faster_whisper import WhisperModel
        _models[size] = WhisperModel(size, device="cpu", compute_type="int8", download_root=str(_find(size)), local_files_only=True)
    return _models[size]


class Unavailable(Exception): pass


def clock(seconds: float) -> str:
    """12:30 or 2:05:00."""
    s = max(0, int(seconds)); h, rest = divmod(s, 3600); m, sec = divmod(rest, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def _wait_for_turn() -> None:
    """One voice file at a time (a model uses all the processor). A file that has to wait says so, and can be stopped while it waits."""
    reading.check(); waited = False
    while not _LOCK.acquire(timeout=0.25):
        if not waited: reading.report("Another voice file is being read first. Felixa starts this one when that is done."); waited = True
        reading.check()
    try: reading.check()
    except BaseException: _LOCK.release(); raise
    if waited: reading.report("Getting the speech model ready.")


def transcribe(raw: bytes) -> dict:
    """{text, language, seconds, rough}: one line per spoken phrase. Raises Unavailable (no program or model), ValueError (not a sound file), reading.Cancelled (the person stopped it) or MemoryError (this computer
    has no room for it: the route says so in plain words)."""
    st = status()
    if not st["available"]: raise Unavailable(st["reason"])
    t0 = time.monotonic()
    reading.report("Getting the speech model ready.")
    _wait_for_turn()
    try:
        first = "tiny" if st["other"] else "small.en"
        try:
            segs, info = _model(first).transcribe(io.BytesIO(raw), beam_size=1, vad_filter=True)
            lang = info.language or "en"; rough = first == "tiny" and lang != "en"
            if lang == "en" and st["english"] and first != "small.en":
                segs, info = _model("small.en").transcribe(io.BytesIO(raw), beam_size=1, vad_filter=True); rough = False
            lines, whole = [], int(getattr(info, "duration", 0) or 0)
            for s in segs:
                reading.check()
                end = float(getattr(s, "end", 0) or 0)
                reading.report(f"Heard {clock(end)} of {clock(whole)}." if whole else f"Heard {clock(end)}.", int(end), whole)
                t = " ".join((s.text or "").split())
                if t: lines.append(t)
        except (reading.Cancelled, MemoryError): raise                           # (not "that is not a sound": a stop is a stop, and no room is no room)
        except Exception as e:
            if isinstance(e, (Unavailable,)): raise
            raise ValueError("not_sound") from None
    finally: _LOCK.release()
    return {"text": "\n".join(lines), "language": lang, "seconds": round(time.monotonic() - t0, 1), "rough": rough}
