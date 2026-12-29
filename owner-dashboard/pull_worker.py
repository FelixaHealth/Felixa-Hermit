#!/usr/bin/env python3
"""The pull worker: reads the chats that people shared with the Hermit master, on the computer that has Ollama and the Hermit engine.

The master (owner-dashboard, for example on Railway) cannot reach this computer, so it never calls the engine. This program asks the master for a waiting chat, reads it here
(teach_ingest.process with a sink: the same reading the master's own worker does: local Ollama, and Claude too for a chat whose person agreed to it), and sends the windows back.
The master stores them.
Nothing is written to a local database. Standard library plus the modules of this folder.

    HERMIT_MASTER_URL=https://your-master.up.railway.app HERMIT_WORKER_KEY=... python3 pull_worker.py

Environment
    HERMIT_MASTER_URL   the master's address (https; plain http only for localhost). Required.
    HERMIT_WORKER_KEY   the worker key set on the master (HERMIT_WORKER_KEY there). It opens three routes and nothing else. Required. Kept in the environment, never on the command line.
    HERMIT_ENGINE_URL   the Hermit engine (default http://127.0.0.1:8797). Ollama must be running for it.
    HERMIT_PULL_EVERY   seconds between asks when nothing is waiting (default 60).
    HERMIT_DATA         where the lock file lives (default ~/.hermit-pull-worker). The folder also gets the small key files the project's settings module makes; no chat is kept in it.
    HERMIT_NAME_ROSTER  optional name roster applied while reading, as on the master (the master applies its own as well).

Options
    --once   work until nothing is waiting, then exit (0: all went through, 1: a chat failed or the master could not be reached).

One plain line per chat, counts only. No message text is ever printed or logged. Ctrl-C (or SIGTERM) stops cleanly: a chat being read is given back to the master.
One instance at a time (a lock file in HERMIT_DATA). A network problem is retried with a growing wait (5 seconds up to 5 minutes)."""
from __future__ import annotations
import argparse, json, os, random, signal, sys, threading, time, urllib.error, urllib.parse, urllib.request

if __name__ == "__main__":                                   # before the project's settings are read; an importing test sets its own
    os.environ.setdefault("HERMIT_ENGINE_URL", "http://127.0.0.1:8797")
    os.environ.setdefault("HERMIT_DATA", os.path.join(os.path.expanduser("~"), ".hermit-pull-worker"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine_connector as EC
import teach_ingest as I

try:
    import fcntl
except ImportError:                                          # not on macOS or Linux: no lock
    fcntl = None

BACKOFF_FIRST, BACKOFF_MAX = 5.0, 300.0
COMPLETE_TRIES = 5                                           # a finished reading is worth a few tries before the master's lease runs out
UA = "hermit-pull-worker/1"


class Net(Exception):
    """The master could not be reached, or answered 429 or 5xx. .code is a short word or number, never text from the master."""
    def __init__(self, code: str): super().__init__(code); self.code = code


class Refused(Exception):
    """The master answered with another 4xx (wrong key, no such route, a rejected body)."""
    def __init__(self, status: int): super().__init__(str(status)); self.status = status


class Gone(Exception):
    """410: the chat is not waiting any more (its person stopped sharing, or the lease went to another run)."""


class Stopped(Exception):
    pass


class Master:
    """The three worker routes of the master."""
    def __init__(self, base: str, key: str, timeout: float = 60):
        self.base, self.key, self.timeout = base.rstrip("/"), key, timeout

    def _call(self, method: str, path: str, body: dict | None = None, timeout: float | None = None) -> dict:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"X-Hermit-Worker-Key": self.key, "Content-Type": "application/json", "Accept": "application/json", "User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try: e.read()
            except Exception: pass
            if e.code == 410: raise Gone()
            if e.code == 429 or e.code >= 500: raise Net(f"http {e.code}")
            raise Refused(e.code)
        except (urllib.error.URLError, OSError, ValueError) as e:                 # no text of the answer, only the kind of error
            raise Net(type(e).__name__)

    def pending(self, n: int = 1, both: bool = False) -> list[dict]:
        d = self._call("GET", f"/api/contribute/inbox/pending?limit={int(n)}" + ("&claude=1" if both else ""))          # both: this computer reads with Hermit and Claude
        chats = d.get("chats") if isinstance(d, dict) else None
        if not isinstance(chats, list): raise Net("bad_answer")
        return chats

    def complete(self, chat_id: str, items: list[dict], stats: dict) -> dict:
        return self._call("POST", "/api/contribute/inbox/complete", {"chat_id": chat_id, "items": items, "stats": stats}, timeout=300)

    def fail(self, chat_id: str, reason: str) -> dict:
        return self._call("POST", "/api/contribute/inbox/fail", {"chat_id": chat_id, "reason": reason}, timeout=30)


# ---- reading
class _Job(dict):
    """The job dict teach_ingest.process fills. It reads as cancelled when the worker is told to stop."""
    def __init__(self, cancel):
        super().__init__(state="queued", step="file", error=None, claude=False, source="pull")
        self._cancel = cancel

    def get(self, k, d=None):
        return bool(self._cancel()) if k == "cancel" else super().get(k, d)


def read_chat(messages: list[dict], cancel, claude: bool = False) -> tuple[list[dict], dict]:
    """Reads one chat: Ollama, and Claude when the chat is marked for it (then every window is kept). Returns (items, stats): the items the queue would keep and counts only."""
    items: list[dict] = []
    job = _Job(cancel)
    I.process(job, [{"who": m["who"], "text": m["text"], "at": m.get("at")} for m in messages], claude, 1.0 if claude else 0.10, id_prefix="app-", sink=items.append)
    stats = {k: v for k, v in job.items() if isinstance(v, int) and not isinstance(v, bool) and k not in ("a_done", "b_done")}
    return items, stats


def engine_ready() -> None:
    """Raises when the engine or its AI reader is not there, before a chat is taken (so an engine that is down does not use up the chat's tries)."""
    I.choose_readers(False)


def reason_of(e: BaseException) -> str:
    """A short code for the master's log. Never text from the chat or from an error message."""
    if isinstance(e, I.Cancelled): return "stopped"
    if isinstance(e, urllib.error.HTTPError): return "engine_error"
    if isinstance(e, (urllib.error.URLError, OSError)): return "engine_unreachable"
    m = str(e)
    if isinstance(e, RuntimeError):
        if m.startswith("No chat in the file has") or m.startswith("The file has no messages"): return "no_windows"
        if m.startswith("No reader is available"): return "no_reader"
        if "took too long" in m: return "engine_timeout"
        if "could not read a window" in m: return "engine_failed"
    return "error"


# ---- the loop
def _stamp() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


class Worker:
    def __init__(self, master, reader=read_chat, ready=engine_ready, every: float = 60, wait=None, out=None, stop: threading.Event | None = None, jitter: bool = True):
        self.master, self.reader, self.ready, self.every = master, reader, ready, every
        self.stop = stop or threading.Event()
        self.wait = wait or self.stop.wait                    # tests pass a function that records the wait instead of sleeping
        self.out = out or (lambda s: print(s, flush=True))
        self.jitter = jitter
        self.bad = 0                                          # problems in a row: the backoff grows with it

    def say(self, s: str) -> None:
        self.out(f"{_stamp()} {s}")

    def backoff(self) -> float:
        d = min(BACKOFF_MAX, BACKOFF_FIRST * (2 ** max(0, self.bad - 1)))
        return d + (random.uniform(0, d / 5) if self.jitter else 0)

    def _send_complete(self, cid: str, items: list[dict], stats: dict):
        """The result of a reading is not thrown away on a network error: a few tries with the same growing wait."""
        for k in range(COMPLETE_TRIES):
            try:
                return self.master.complete(cid, items, stats)
            except Net as e:
                self.say(f"chat {cid[:6]}: master not reachable ({e.code}), result kept, try {k + 1} of {COMPLETE_TRIES}")
                if k == COMPLETE_TRIES - 1 or self.stop.is_set(): raise
                self.bad += 1; self.wait(self.backoff())

    def both(self) -> bool:
        import contribute
        return contribute.claude_here()

    def step(self) -> str:
        """One round. Returns worked, gone, idle, failed, net or notready."""
        try:
            self.ready()
        except Exception as e:
            self.bad += 1; self.say(f"engine not ready ({reason_of(e)}), waiting"); return "notready"
        try:
            chats = self.master.pending(1, self.both())
        except (Net, Refused) as e:
            self.bad += 1
            self.say("master not reachable (%s), waiting" % (e.code if isinstance(e, Net) else f"refused {e.status}: check HERMIT_MASTER_URL and HERMIT_WORKER_KEY"))
            return "net"
        except Gone:
            return "idle"
        if not chats:
            self.bad = 0; return "idle"
        chat = chats[0]
        cid = str(chat.get("chat_id", ""))
        try:
            if not cid or not isinstance(chat.get("messages"), list): raise ValueError("bad chat")
            items, stats = self.reader(chat["messages"], self.stop.is_set, *([True] if chat.get("claude") is True else []))
        except Exception as e:
            reason = reason_of(e) if not isinstance(e, ValueError) else "error"
            self.bad += 1
            self.say(f"chat {cid[:6]}: could not be read ({reason}), given back")
            try: self.master.fail(cid, reason)
            except Gone: pass
            except (Net, Refused) as e2: self.say(f"chat {cid[:6]}: master did not take the fail note ({e2.code if isinstance(e2, Net) else e2.status})")
            return "failed"
        try:
            res = self._send_complete(cid, items, stats)
        except Gone:
            self.say(f"chat {cid[:6]}: the person stopped sharing while it was read, nothing was sent")
            return "gone"
        except Net:
            return "net"
        except Refused as e:
            self.bad += 1
            self.say(f"chat {cid[:6]}: master refused the result ({e.status}), given back")
            try: self.master.fail(cid, "rejected")
            except (Net, Refused, Gone): pass
            return "failed"
        self.bad = 0
        self.say(f"chat {cid[:6]}: {stats.get('messages', 0)} messages, {stats.get('windows', 0)} windows, {len(items)} sent "
                 f"({stats.get('differ', 0)} differ), {res.get('added', 0)} new, {res.get('skipped', 0)} already there")
        return "worked"

    def run(self, once: bool = False) -> int:
        code = 0
        while not self.stop.is_set():
            r = self.step()
            if self.stop.is_set():
                break
            if r in ("worked", "gone"):
                continue
            if r == "idle":
                if once: break
                self.wait(self.every)
            else:
                code = 1
                if once: break
                self.wait(max(self.backoff(), self.every if r == "failed" else 0))
        return code if once else 0


# ---- start
def acquire_lock(path: str):
    """The open lock file, or None when another instance holds it."""
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    f = open(path, "a+")
    if fcntl is not None:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            f.close(); return None
    f.seek(0); f.truncate(); f.write(str(os.getpid())); f.flush()
    return f


def check_master_url(u: str) -> str | None:
    """An error text, or None. The key is sent in a header, so a plain http address is accepted only for this computer."""
    p = urllib.parse.urlsplit(u)
    if p.scheme not in ("http", "https") or not p.hostname:
        return "HERMIT_MASTER_URL must be an address like https://your-master.up.railway.app"
    if p.scheme == "http" and p.hostname not in ("127.0.0.1", "localhost", "::1"):
        return "HERMIT_MASTER_URL must start with https:// (the key is sent with every call)"
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Reads chats shared with the Hermit master, here, with Ollama, and sends the results back.")
    ap.add_argument("--once", action="store_true", help="work until nothing is waiting, then exit")
    args = ap.parse_args(argv)
    url, key = os.environ.get("HERMIT_MASTER_URL", "").strip(), os.environ.get("HERMIT_WORKER_KEY", "").strip()
    if not url or not key:
        print("Set HERMIT_MASTER_URL and HERMIT_WORKER_KEY (see the top of this file).", file=sys.stderr); return 2
    bad = check_master_url(url)
    if bad:
        print(bad, file=sys.stderr); return 2
    try:
        every = float(os.environ.get("HERMIT_PULL_EVERY") or 60)
        if every < 1: raise ValueError
    except ValueError:
        print("HERMIT_PULL_EVERY is a number of seconds, 1 or more.", file=sys.stderr); return 2
    EC.BASE = os.environ.get("HERMIT_ENGINE_URL", "http://127.0.0.1:8797").strip().rstrip("/")
    lock = acquire_lock(os.path.join(os.environ.get("HERMIT_DATA") or os.path.join(os.path.expanduser("~"), ".hermit-pull-worker"), "pull_worker.lock"))
    if lock is None:
        print("Another pull worker is already running on this computer.", file=sys.stderr); return 3
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    w = Worker(Master(url, key), every=every, stop=stop)
    w.say(f"pull worker started: master {urllib.parse.urlsplit(url).netloc}, engine {EC.BASE}, every {every:g} s" + (", once" if args.once else ""))
    code = w.run(once=args.once)
    w.say("pull worker stopped")
    return code


if __name__ == "__main__":
    sys.exit(main())
