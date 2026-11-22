"""Two programs that come with every Mac and can read what Python cannot: `/usr/bin/bsdtar` (RAR archives, rar.py) and `/usr/bin/textutil` (old Word .doc files, olddoc.py). This module is the ONE place that starts them.

The owner asked for "all kinds of files", so they are started, but as carefully as a program can be started with a file somebody else made:
  - the file goes to the program on its standard input, in pieces by a thread of its own: it is NEVER written to disk, not even to a temporary file;
  - the program is started by `/usr/bin/sandbox-exec` with a profile that DENIES writing any file, DENIES the network and DENIES starting any other program (only the one program itself may be started). Apple calls
    sandbox-exec deprecated, but it is what every Mac has and it works (tried on this Mac: see tests/test_upload_archives7z_rar.py and tests/test_upload_office_more.py);
  - the program gets an EMPTY environment (no PATH: a zstd program that happens to be on PATH is never found and never started), and its working folder is `/`;
  - what it prints is counted: standard output as it is read (the caller sets the cap), standard error kept to 64 KB and the rest thrown away;
  - it is in a group of its own and is KILLED, with everything it started, when the person presses Stop (also while the program is stuck and says nothing), when the page is closed, when too much comes out, and
    after a time (`timeout` for a whole run, `idle` for a program that prints nothing for that long);
  - if `sandbox-exec` or the program is not there, or this is not a Mac, or `config.helper_programs()` is off (PTB_HELPER_PROGRAMS=0), `available()` is False and the caller keeps the plain refusal.
Nothing of the file is in a message, and nothing is logged but a count.
"""
from __future__ import annotations
import os, signal, subprocess, sys, threading, time

from . import config, reading

SANDBOX_EXEC = "/usr/bin/sandbox-exec"
BSDTAR = "/usr/bin/bsdtar"
TEXTUTIL = "/usr/bin/textutil"
FEED = 1 << 20                           # the file goes to the program in pieces of this size
STDERR_KEEP = 64 * 1024                  # the most of the program's own complaint that is kept (only looked at for a word or two, never shown)
LOOK = 0.05                              # seconds between two looks of the watchdog


def profile(program: str) -> str:
    """The sandbox profile for one program: everything is allowed that is not written, networked or started; only `program` itself may be started."""
    assert '"' not in program and "\\" not in program
    return f'(version 1)(allow default)(deny file-write*)(deny network*)(deny process-exec*)(allow process-exec (literal "{program}"))'


def available(program: str) -> bool:
    """Can this server start `program` under the sandbox? (A Mac, both programs there, and the switch on.)"""
    return config.helper_programs() and sys.platform == "darwin" and os.access(SANDBOX_EXEC, os.X_OK) and os.access(program, os.X_OK)


class Child:
    """One started program. `stdout` is a file-like with `read(n)`; `stderr_text()` is what it complained (lower case, 64 KB at most); `kill()` ends it; `close()` always ends it and the threads. Use as a context manager."""
    def __init__(self, program: str, args: list[str], data: bytes, timeout: float | None = None, idle: float | None = None, out_cap: int | None = None):
        self.proc = subprocess.Popen([SANDBOX_EXEC, "-p", profile(program), program, *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={}, cwd="/",
                                     close_fds=True, start_new_session=True)
        self.stdout = _Counted(self, self.proc.stdout, out_cap); self.killed_by: str | None = None; self.started = time.monotonic(); self.last = self.started; self._err = bytearray()
        self._reading = reading.current(); self._done = threading.Event(); self.timeout, self.idle = timeout, idle
        self._threads = [threading.Thread(target=self._feed, args=(data,), daemon=True), threading.Thread(target=self._drain, daemon=True), threading.Thread(target=self._watch, daemon=True)]
        for t in self._threads: t.start()

    def _feed(self, data: bytes) -> None:
        view = memoryview(data)
        try:
            for i in range(0, len(view), FEED):
                if self._done.is_set(): break
                self.proc.stdin.write(view[i:i + FEED])
            self.proc.stdin.close()
        except (BrokenPipeError, OSError, ValueError):
            pass                                                                 # the program ended or was killed before it had read everything: its exit code says what happened

    def _drain(self) -> None:
        try:
            while True:
                chunk = self.proc.stderr.read(4096)
                if not chunk: break
                if len(self._err) < STDERR_KEEP: self._err += chunk[:STDERR_KEEP - len(self._err)]
        except (OSError, ValueError): pass

    def _watch(self) -> None:
        """Ends the program on Stop, on a closed page (both are `cancel` of the reading), on the time limits, and when it has ended by itself."""
        while not self._done.wait(LOOK):
            if self._reading is not None and self._reading.cancel.is_set(): self.kill("stop"); return
            now = time.monotonic()
            if self.timeout is not None and now - self.started > self.timeout: self.kill("timeout"); return
            if self.idle is not None and now - self.last > self.idle: self.kill("idle"); return

    def kill(self, why: str = "killed") -> None:
        if self.killed_by is None: self.killed_by = why
        try: os.killpg(self.proc.pid, signal.SIGKILL)                           # the program and anything it started
        except (ProcessLookupError, PermissionError, OSError):
            try: self.proc.kill()
            except Exception: pass

    @property
    def returncode(self) -> int | None:
        return self.proc.poll()

    def wait(self, seconds: float = 10.0) -> int | None:
        try: return self.proc.wait(seconds)
        except subprocess.TimeoutExpired:
            self.kill("slow end"); return self.proc.wait(5)

    def stderr_text(self) -> str:
        return bytes(self._err).decode("utf-8", "replace").lower()

    def close(self) -> None:
        self._done.set()
        if self.proc.poll() is None: self.kill("closed")
        for pipe in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
            try: pipe.close()
            except Exception: pass
        try: self.proc.wait(5)
        except Exception: pass
        for t in self._threads: t.join(2)

    def __enter__(self): return self
    def __exit__(self, *exc): self.close()


class TooMuch(Exception):
    """The program printed more than it may."""


class _Counted:
    """The standard output of a child: every read is counted against the cap and looks at Stop. A program that was killed gives an end of file, so the reader above stops by itself."""
    def __init__(self, child: Child, f, cap: int | None): self.child, self.f, self.cap, self.total = child, f, cap, 0

    def read(self, n: int = -1) -> bytes:
        reading.check()
        data = self.f.read(n) if n is not None and n >= 0 else self.f.read()
        self.child.last = time.monotonic()
        self.total += len(data)
        if self.cap is not None and self.total > self.cap: self.child.kill("too much"); raise TooMuch()
        return data

    def close(self) -> None:
        try: self.f.close()
        except Exception: pass


def run_to_end(program: str, args: list[str], data: bytes, out_cap: int, timeout: float) -> tuple[int | None, bytes, str, str | None]:
    """Runs a program on `data` and gives (exit code, everything it printed, what it complained in lower case, why it was killed or None). Raises TooMuch when it prints more than `out_cap`, reading.Cancelled on Stop."""
    with Child(program, args, data, timeout=timeout, out_cap=out_cap) as c:
        out = bytearray()
        try:
            while True:
                chunk = c.stdout.read(1 << 16)
                if not chunk: break
                out += chunk
        except TooMuch: raise
        reading.check()                                                          # (a Stop that killed it ends here, as Cancelled)
        code = c.wait(10)
        return code, bytes(out), c.stderr_text(), c.killed_by
