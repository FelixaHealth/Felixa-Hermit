"""A file that is being read: how far it is, and a way to stop it.

There is no time limit on reading a file. A very long PDF, an archive of many files or a recording of hours can take minutes, so the person must see that Felixa is still working and must be able to stop it.
This is the same idea as the picture reader (`ocr_routes.Session`: the page picks an id, asks how far the reading is, and stops it), made small and shared by the chat upload and Transcribe.

- The route makes a `Reading` (`begin`), puts it where the code that reads can find it (`bind`: a context variable, which `run_in_threadpool` carries into the thread), and ends it when the request ends (`end`).
- The code that reads says how far it is (`report`) and looks now and then whether it was stopped (`check`, which raises `Cancelled`). Both do nothing when no reading is bound, so a reader that is called on its own
  (a test, a script) is not changed.
- The page asks `GET /api/reading/{id}` and stops it with `DELETE /api/reading/{id}`. Closing the page, or a Stop that closes the request, stops it too (main.watch_disconnect).

Only a message, two numbers and a flag are held, never a word of the file. The message is made by the code of this app (a count and a plain file name at most).
"""
from __future__ import annotations
import contextvars, re, secrets, threading, time

ID_RE = re.compile(r"[A-Za-z0-9_-]{8,64}")


class Cancelled(Exception):
    """The person stopped the reading (or closed the page). Nothing was kept."""


class Reading:
    def __init__(self, rid: str):
        self.id = rid; self.cancel = threading.Event(); self.created = time.monotonic()
        self.progress = {"state": "running", "message": "Reading the file.", "done": 0, "total": 0, "percent": None}

    def say(self, message: str, done: int | None = None, total: int | None = None) -> None:
        p = dict(self.progress); p["message"] = message[:200]
        if total is not None: p["total"] = max(0, int(total))
        if done is not None: p["done"] = max(0, int(done))
        p["percent"] = min(100, int(100 * p["done"] / p["total"])) if p["total"] > 0 else None
        self.progress = p                                           # one assignment: a poll always sees a whole answer


_lock = threading.Lock()
_readings: dict[str, Reading] = {}
_current: contextvars.ContextVar[Reading | None] = contextvars.ContextVar("ptb_reading", default=None)


def new_id() -> str:
    return secrets.token_urlsafe(12)


def begin(rid: str | None = None) -> Reading | None:
    """A new reading under `rid` (a safe id the page chose) or under a new id. None when that id is already in use."""
    rid = rid if isinstance(rid, str) and ID_RE.fullmatch(rid) else new_id()
    with _lock:
        if rid in _readings: return None
        r = _readings[rid] = Reading(rid)
    return r


def end(r: Reading | None) -> None:
    if r is None: return
    with _lock:
        if _readings.get(r.id) is r: del _readings[r.id]


def get(rid: str) -> Reading | None:
    with _lock: return _readings.get(rid)


def counts() -> int:
    with _lock: return len(_readings)


def stop(rid: str) -> bool:
    """Stops a reading that is going on. True when there was one."""
    r = get(rid)
    if r is None: return False
    r.cancel.set(); return True


def bind(r: Reading | None):
    """Makes `r` the reading of the code that runs from here on (and of the threads it starts through `run_in_threadpool`). Returns the token for `unbind`."""
    return _current.set(r)


def unbind(token) -> None:
    _current.reset(token)


def current() -> Reading | None:
    return _current.get()


def report(message: str, done: int | None = None, total: int | None = None) -> None:
    """Says where the reading is, in a plain sentence (a count and a plain file name at most, never a line of the file)."""
    r = _current.get()
    if r is not None: r.say(message, done, total)


def check() -> None:
    """Raises Cancelled when the person stopped this reading."""
    r = _current.get()
    if r is not None and r.cancel.is_set(): raise Cancelled()
