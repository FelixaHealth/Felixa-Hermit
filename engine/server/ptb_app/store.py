"""In-memory store for uploads and jobs. Thread-safe. Everything expires after EXPIRY_SECONDS and is dropped; nothing is written to disk.
A run that is still going is never dropped to make room (finished results go first, oldest first) and its upload is kept while it reads from it; a run is not dropped for its age while it runs, and a finished
result is kept EXPIRY_SECONDS from the moment it was finished. (A run that is stuck for RUNNING_MAX_SECONDS is dropped like any other.)

"Forgotten after an hour" is an hour on the clock of the wall, also while the computer sleeps: the clock below keeps counting then. (Python's time.monotonic() does not on a Mac: it is mach_absolute_time(), which
stops in sleep. Measured on the owner's Mac: 13.3 hours of sleep since the last start were missing from it, and a chat in memory when the lid was closed would have lived on for that long.)
An hour is also true when nobody asks the server anything: every call drops what has expired, and a `Sweeper` (a timer, started with the server by main.py) does the same every SWEEP_SECONDS. Before it, a chat that
nobody touched again stayed in memory until the next request (an idle or closed tab: for as long as the server ran), although the page says it is forgotten after an hour. So the longest a chat lives is an hour and
SWEEP_SECONDS."""
from __future__ import annotations
import secrets, sys, threading, time
from typing import Any, Callable

from . import config


def _sleep_proof_clock() -> tuple[Callable[[], float], str]:
    """(a clock in seconds that keeps counting while the computer sleeps, its name). A Mac: CLOCK_MONOTONIC (mach_continuous_time; time.monotonic() is mach_absolute_time and stops in sleep). Linux: CLOCK_BOOTTIME
    (CLOCK_MONOTONIC stops while suspended there). Anything else, or a system where the call fails: time.monotonic."""
    try:
        want = getattr(time, "CLOCK_MONOTONIC", None) if sys.platform == "darwin" else getattr(time, "CLOCK_BOOTTIME", None)
        if want is not None:
            time.clock_gettime(want)
            return (lambda: time.clock_gettime(want)), ("CLOCK_MONOTONIC" if sys.platform == "darwin" else "CLOCK_BOOTTIME")
    except Exception:
        pass
    return time.monotonic, "monotonic"


now, CLOCK_NAME = _sleep_proof_clock()
SWEEP_SECONDS = 60.0                                           # how often the timer drops what has expired


class Store:
    def __init__(self, clock: Callable[[], float] | None = None):
        self._lock = threading.RLock(); self._clock = clock or now
        self._uploads: dict[str, dict[str, Any]] = {}; self._jobs: dict[str, dict[str, Any]] = {}

    # -- housekeeping
    def _busy(self) -> set[str]:
        """The uploads that a running job reads from. They are kept while it runs."""
        return {j["upload_id"] for j in self._jobs.values() if j["state"] == "running"}

    def _purge(self) -> None:
        now = self._clock()
        for k in [k for k, j in self._jobs.items() if now - j["since"] > (config.RUNNING_MAX_SECONDS if j["state"] == "running" else config.EXPIRY_SECONDS)]: del self._jobs[k]
        busy = self._busy()
        for k in [k for k, u in self._uploads.items() if now - u["created"] > config.EXPIRY_SECONDS and k not in busy]: del self._uploads[k]

    def _evict_uploads(self) -> None:
        busy = self._busy()
        while len(self._uploads) > config.MAX_STORED_UPLOADS:
            free = [k for k in self._uploads if k not in busy]
            if not free: return                                      # every upload is read by a running job: none is dropped
            del self._uploads[min(free, key=lambda k: self._uploads[k]["created"])]

    def _evict_jobs(self) -> None:
        while len(self._jobs) > config.MAX_STORED_JOBS:             # the finished ones go first, the oldest first; a running one only when every job is running
            del self._jobs[min(self._jobs, key=lambda k: (self._jobs[k]["state"] == "running", self._jobs[k]["created"]))]

    # -- uploads
    def add_upload(self, filename: str, fmt: str, messages: list[dict], ignored: int = 0, repeated: int = 0) -> str:
        with self._lock:
            self._purge(); uid = secrets.token_urlsafe(12)
            self._uploads[uid] = {"created": self._clock(), "filename": filename, "format": fmt, "messages": messages, "ignored": ignored, "repeated": repeated}
            self._evict_uploads(); return uid

    def upload(self, uid: str) -> dict | None:
        with self._lock:
            self._purge(); return self._uploads.get(uid)

    def forget_upload(self, uid: str) -> None:
        with self._lock: self._uploads.pop(uid, None)

    # -- jobs
    def new_job(self, upload_id: str) -> str:
        with self._lock:
            self._purge(); jid = secrets.token_urlsafe(12)
            now = self._clock()
            self._jobs[jid] = {"created": now, "since": now, "upload_id": upload_id, "state": "running", "progress": {"stage": "Waiting to start", "done": 0, "total": 1, "percent": 0, "eta_seconds": None},
                               "result": None, "partial": None, "error": None, "estimate": None}      # since: when the job started, then when it finished (the result is kept from then on)
            self._evict_jobs(); return jid

    def progress(self, jid: str, stage: str, done: int, total: int) -> None:
        with self._lock:
            j = self._jobs.get(jid)
            if j and j["state"] == "running": j["progress"] = {**j["progress"], "stage": stage, "done": int(done), "total": max(1, int(total))}

    def meter(self, jid: str, percent: int, eta_seconds: int | None) -> None:
        """The overall progress (0 to 100, never going back) and the seconds left, as far as they can be told."""
        with self._lock:
            j = self._jobs.get(jid)
            if j and j["state"] == "running":
                j["progress"] = {**j["progress"], "percent": max(int(j["progress"].get("percent") or 0), min(99, max(0, int(percent)))), "eta_seconds": None if eta_seconds is None else max(0, int(eta_seconds))}

    def set_reader(self, jid: str, key: str, model: str | None) -> None:
        with self._lock:
            j = self._jobs.get(jid)
            if j: j["reader"] = {"key": key, "model": model or None}

    def set_estimate(self, jid: str, seconds: int) -> None:
        with self._lock:
            j = self._jobs.get(jid)
            if j: j["estimate"] = max(0, int(seconds))

    def set_partial(self, jid: str, result: dict) -> None:
        """The first result (stage "rules"), shown while the AI is still reading. Replaced by the final result in `finish`."""
        with self._lock:
            j = self._jobs.get(jid)
            if j and j["state"] == "running": j["partial"] = result

    def finish(self, jid: str, result: dict) -> None:
        with self._lock:
            j = self._jobs.get(jid)
            if j: j.update(state="done", since=self._clock(), result=result, partial=None, progress={"stage": "Done", "done": 1, "total": 1, "percent": 100, "eta_seconds": 0})

    def fail(self, jid: str, code: str, message: str, settle: Callable[[dict], dict] | None = None) -> None:
        """The run ended in an error. The first result (if there is one) is kept; `settle` may change it, because it still says "the AI is still reading", which is no longer true."""
        with self._lock:
            j = self._jobs.get(jid)
            if j:
                j.update(state="error", since=self._clock(), error={"code": code, "message": message})
                if settle is not None and j["partial"] is not None: j["partial"] = settle(j["partial"])

    def job(self, jid: str) -> dict | None:
        with self._lock:
            self._purge(); j = self._jobs.get(jid)
            return None if j is None else {"state": j["state"], "progress": dict(j["progress"]), "error": j["error"], "result": j["result"], "partial": j["partial"], "estimate": j["estimate"], "reader": j.get("reader")}

    def job_upload(self, jid: str) -> dict | None:
        """The upload a job was made from, or None when the job or the upload is gone (the review feature reads the messages before a quote from it)."""
        with self._lock:
            self._purge(); j = self._jobs.get(jid)
            return None if j is None else self._uploads.get(j["upload_id"])

    def forget_job(self, jid: str) -> None:
        with self._lock: self._jobs.pop(jid, None)

    # -- the teaching slot (tracks_teach): the masked messages the AI read, kept beside the job in memory when the person ticked the box. It is never part of `job()`, goes with the job (forget_job, _purge) and is never written to disk.
    def set_teach(self, jid: str, slot: dict) -> None:
        with self._lock:
            j = self._jobs.get(jid)
            if j is not None and slot: j["teach"] = slot

    def teach(self, jid: str) -> dict | None:
        with self._lock:
            self._purge(); j = self._jobs.get(jid)
            return None if j is None else j.get("teach")

    # -- Phantom's own result pages (phantom_pages.py): kept beside the job in memory, never part of `job()`, gone with the job
    def set_pages(self, jid: str, pages: dict) -> None:
        with self._lock:
            j = self._jobs.get(jid)
            if j is not None and pages: j["phantom_pages"] = pages

    def pages(self, jid: str) -> dict | None:
        with self._lock:
            self._purge(); j = self._jobs.get(jid)
            return None if j is None else j.get("phantom_pages")

    def forget_teach(self, jid: str) -> bool:
        with self._lock:
            j = self._jobs.get(jid)
            return j is not None and j.pop("teach", None) is not None

    def counts(self) -> tuple[int, int]:
        with self._lock: return len(self._uploads), len(self._jobs)

    def sweep(self) -> tuple[int, int]:
        """Drops what has expired, as every other call does, and says what is left: (uploads, jobs). Called by the timer."""
        with self._lock:
            self._purge(); return len(self._uploads), len(self._jobs)


class Sweeper:
    """A thread that calls every function of `fns` each `every` seconds, until `stop()`. A daemon, so it never keeps the process alive. A function that raises is skipped (the others are still called, and so is it
    the next time): housekeeping never takes the server down. It knows nothing about what it sweeps and holds no text."""
    def __init__(self, fns, every: float = SWEEP_SECONDS):
        self._fns = list(fns); self._every = max(0.01, float(every)); self._stop = threading.Event(); self._thread: threading.Thread | None = None; self.rounds = 0

    def run_once(self) -> None:
        for fn in self._fns:
            try: fn()
            except Exception: pass
        self.rounds += 1

    def _loop(self) -> None:
        while not self._stop.wait(self._every): self.run_once()

    def start(self) -> "Sweeper":
        if self._thread is None or not self._thread.is_alive():
            self._stop.clear(); self._thread = threading.Thread(target=self._loop, name="ptb-sweeper", daemon=True); self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        t = self._thread
        if t is not None and t is not threading.current_thread(): t.join(timeout=2.0)
        self._thread = None


store = Store()
