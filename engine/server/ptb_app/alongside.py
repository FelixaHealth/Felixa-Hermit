"""Ollama reads beside the Claude login (owner rule, 2026-12-22): the chosen reader's result is THE result. What only Ollama marked is listed apart, for a person to check;
nothing from it changes a level, a count or a flag. The second reading runs on its own thread, so a slow or failed Ollama never holds back or spoils the main result."""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Mapping

log = logging.getLogger("ptb")

SHOWN = 60                                  # most messages listed; the rest are counted
_state: dict[str, dict] = {}
_stop: dict[str, Callable[[], None]] = {}
_lock = threading.Lock()


def marks(result: Mapping) -> tuple[dict[int, list[str]], dict[int, tuple[str, str]]]:
    """({message number: [names of what it was marked for]}, {message number: (who, text)}) for every message a result marked."""
    names: dict[int, list[str]] = {}; said: dict[int, tuple[str, str]] = {}

    def add(n, name, who=None, text=None) -> None:
        if not isinstance(n, int): return
        got = names.setdefault(n, [])
        if name and name not in got: got.append(name)
        if text and n not in said: said[n] = (who or "", text)

    for f in result.get("flags") or []:
        for e in f.get("evidence") or []: add(e.get("n"), (f.get("behaviour") or {}).get("name"), e.get("who"), e.get("text"))
    for h in result.get("hints") or []:
        for e in h.get("evidence") or []: add(e.get("n"), h.get("name"), e.get("who"), e.get("text"))
    for p in result.get("patterns") or []:
        for s in (p.get("mechanism") or {}).get("steps") or []: add(s.get("n"), p.get("name"))
    safety = result.get("safety") or {}
    lines = safety.get("messages") or {}
    for m in safety.get("matches") or []:
        for n in m.get("messages") or []:
            line = lines.get(n) or lines.get(str(n)) or {}
            add(n, m.get("name"), line.get("speaker"), line.get("quote"))
    return names, said


def only_second(main: Mapping, second: Mapping) -> tuple[list[dict], int]:
    """The messages the second reader marked and the main reading did not mark at any level: (the first SHOWN of them, how many there are)."""
    seen, _ = marks(main)
    cand = main.get("candidates") or {}
    seen_low, _ = marks({"flags": cand.get("flags"), "patterns": cand.get("patterns"), "hints": cand.get("hints")})       # a finding the sensitivity level hides was still seen
    names, said = marks(second)
    new = sorted(n for n in names if n not in seen and n not in seen_low)
    return [{"n": n, "who": said.get(n, ("", ""))[0], "text": said.get(n, ("", ""))[1], "for": names[n]} for n in new[:SHOWN]], len(new)


def _set(jid: str, value: dict) -> None:
    with _lock:
        if jid in _state: _state[jid] = value


def start(jid: str, job: Callable[[str], Mapping | None], read: Callable[[], Mapping], cancel: Callable[[], None] | None = None, pause: float = 0.2) -> None:
    """Begins the second reading of job `jid`. `read` makes the second reader's whole result; `job` gives the main job's record (None once it was removed)."""
    with _lock:
        for old in [k for k in _state if job(k) is None]: _state.pop(old, None); _stop.pop(old, None)
        _state[jid] = {"state": "reading"}
        if cancel is not None: _stop[jid] = cancel

    def work() -> None:
        try:
            second = read()
            while True:                                      # the main reading decides, so it is waited for
                main = job(jid)
                if main is None or main["state"] != "running": break
                time.sleep(pause)
            if main is None or main["state"] != "done": _set(jid, {"state": "failed"}); return
            items, total = only_second(main["result"], second)
            _set(jid, {"state": "done", "items": items, "total": total})
        except Exception as e:                               # the type only: a message could hold text
            log.error("second reading failed: %s", type(e).__name__)
            _set(jid, {"state": "failed"})
        finally:
            with _lock: _stop.pop(jid, None)

    threading.Thread(target=work, daemon=True, name="ptb-second").start()


def unavailable(jid: str) -> None:
    """Ollama was asked for and is not there."""
    with _lock: _state[jid] = {"state": "unavailable"}


def get(jid: str) -> dict:
    with _lock: return dict(_state.get(jid) or {"state": "off"})


def stop(jid: str) -> None:
    with _lock: fn = _stop.pop(jid, None); _state.pop(jid, None)
    try:
        if fn: fn()
    except Exception as e: log.error("stop failed: %s", type(e).__name__)
