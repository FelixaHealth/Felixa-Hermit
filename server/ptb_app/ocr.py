"""Reading the WORDS in pictures (chat screenshots, photos of chats, scanned pages) and in PDFs made of page pictures, on this Mac only.

How: a small program, `ocr/ptb_ocr.swift`, uses Apple's Vision framework (the same text reader that is built into macOS). This module compiles it once with `swiftc` into a private folder of the
person's account (`<data dir>/bin`, mode 700, one file per version of the source), and runs it once per file with a list of arguments (no shell). The picture goes to the program on its standard
input, so it never touches the disk, and it is never kept: what comes back is boxes of text (`{text, confidence, x, y, w, h}`, fractions of the page, origin at the top left).
Nothing leaves this computer: no network, no cloud, no model. No text is logged and none is put in an error.

Not on a Mac, or no developer tools (swiftc), or the program cannot be built: `status()` says so in plain words and `read_all` raises `Unavailable`; nothing else in the app depends on it.

There is no limit on the number of files, the number of pages, the size of a file or the time a reading takes. The only boundary is the memory of this computer (limits.py): a request, or a file in it, over the
memory share of a picture is refused with `file_too_big` and words that name the memory. A long reading shows how many pages are done and can be stopped (`cancel`); a time limit for one page is set only on purpose, with
PTB_OCR_PAGE_SECONDS (unset or 0: none). Errors are exceptions with a `code`, an HTTP `status` and a plain `message` that never holds a word of a picture:
`ocr_unavailable`, `ocr_no_text`, `ocr_timeout`, `file_too_big`, `too_many_pages` (only when a caller asks for a limit of pages), `not_a_picture`, `pdf_locked`, `ocr_cancelled`, `ocr_failed`.

Tests replace `reader` with a fake that returns recorded boxes (see `tests/test_ocr_api.py`); the real program is tried in `tests/test_ocr_real.py`.
"""
from __future__ import annotations
import hashlib, json, logging, os, queue, secrets, shutil, signal, struct, subprocess, sys, threading, time, zlib
from pathlib import Path
from typing import Callable

from . import filetypes, limits

log = logging.getLogger("ptb")

NO_PAGE_LIMIT = 1_000_000_000        # what the program is told as its most pages: it cannot say no to a file for its pages
COMPILE_SECONDS = 420.0              # a cold build can take a minute; this is the most it may take
DPI = 220                            # how large a PDF page is drawn before it is read
MIN_SIDE = 3                         # Apple's text reader stops on a picture with a side of fewer pixels than this (it does not say "no words"); such a picture has no words, so it is not given to the reader at all

# the languages the reader is asked for (Apple's names are in `ocr/ptb_ocr.swift`); only those this Mac supports are used
LANGUAGES = (("en", "English"), ("pl", "Polish"), ("es", "Spanish"), ("fr", "French"), ("de", "German"), ("ru", "Russian"), ("uk", "Ukrainian"), ("pt", "Portuguese"), ("it", "Italian"))

SOURCE = Path(__file__).resolve().parent / "ocr" / "ptb_ocr.swift"

# ---- words the page can show (plain, short; checked in tests/test_ocr_api.py) -----------------------------------------------------------------------------------------------------------

M_NOT_MAC = "Reading pictures works only on a Mac, because Felixa uses the text reader that comes with macOS. Use a text file, or copy and paste the text."
M_NO_TOOLS = "To read pictures, this Mac needs Apple's free developer tools. Open Terminal, type xcode-select --install and press Return. Then try again."
M_BUILD_FAILED = "Felixa could not get the text reader ready on this Mac. Nothing was changed. Try again, or copy and paste the text."
M_TOO_OLD = "This Mac is too old to read pictures. It needs macOS 13 or newer. Copy and paste the text instead."
M_NO_TEXT = "Felixa could not find any words in the pictures. Try a sharper picture, or one that shows only the chat."
M_TIMEOUT = "Reading the pictures took too long, so Felixa stopped. Try fewer pictures at once."
M_TOO_BIG = "This is too big for the memory of this computer. Pictures are read in memory and never kept. Read fewer or smaller pictures at a time."
M_TOO_MANY_PAGES = "That has more pages than the limit that was asked for. Read fewer pages at once."
M_NOT_A_PICTURE = "Only pictures and PDF files can be read here. Take out the other files."
M_LOCKED = "This PDF is locked with a password. Save an unlocked copy, or add pictures of the pages instead."
M_BROKEN = "Felixa could not open one of the pictures. Try saving it again as a PNG or JPG."
M_FAILED = "The text reader stopped. Nothing was saved. Please try again."
M_CANCELLED = "Reading was stopped."
M_NOTHING_SENT = "Choose at least one picture or PDF."
READY_NOTE = "Getting the text reader ready, first time only."
READING_NOTE = "Reading the pictures on this computer."
ARRANGING_NOTE = "Putting the messages in order."


class OcrError(Exception):
    """A picture could not be read. `message` is plain and never holds a word of a picture; `code` and `status` are what the API sends."""
    code, status, default = "ocr_failed", 500, M_FAILED

    def __init__(self, message: str | None = None, **extra):
        super().__init__(message or self.default); self.message = message or self.default; self.extra = extra


class Unavailable(OcrError): code, status, default = "ocr_unavailable", 503, M_NOT_MAC
class NoText(OcrError): code, status, default = "ocr_no_text", 422, M_NO_TEXT
class Timeout(OcrError): code, status, default = "ocr_timeout", 504, M_TIMEOUT
class TooBig(OcrError): code, status, default = "file_too_big", 413, M_TOO_BIG
class TooManyPages(OcrError): code, status, default = "too_many_pages", 422, M_TOO_MANY_PAGES
class NotAPicture(OcrError): code, status, default = "not_a_picture", 422, M_NOT_A_PICTURE
class Locked(OcrError): code, status, default = "pdf_locked", 422, M_LOCKED
class Broken(OcrError): code, status, default = "not_a_picture", 422, M_BROKEN
class Cancelled(OcrError): code, status, default = "ocr_cancelled", 409, M_CANCELLED


# ---- where things live --------------------------------------------------------------------------------------------------------------------------------------------------------------------

APP_ROOT = Path(__file__).resolve().parent.parent.parent


def data_dir() -> Path:
    """The app's own data folder, the same one the reviews use: `PTB_DATA_DIR`, else the `data` folder of this app. Only the built text reader lives here (`bin/`, mode 700); no picture, no text and no result is
    ever written."""
    env = (os.environ.get("PTB_DATA_DIR") or "").strip()
    return Path(env).expanduser() if env else APP_ROOT / "data"


def source_hash() -> str:
    return hashlib.sha256(SOURCE.read_bytes()).hexdigest()[:16]


def bin_dir() -> Path:
    return data_dir() / "bin"


def bin_path() -> Path:
    return bin_dir() / f"ptb_ocr-{source_hash()}"


def _private(path: Path, ours: bool = True, gitignore: bool = False) -> None:
    """The folder, made if it is missing, with mode 700. A data folder that is new also gets a `.gitignore` that ignores everything in it (as the review store does), so that nothing in it is committed by accident."""
    existed = path.is_dir()
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        if ours and (not existed or not hasattr(os, "getuid") or path.stat().st_uid == os.getuid()): os.chmod(path, 0o700)
        if gitignore and not existed and not (path / ".gitignore").exists():
            fd = os.open(path / ".gitignore", os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0), 0o600)
            with os.fdopen(fd, "wb") as f: f.write(b"*\n")
    except OSError: pass


def _env() -> dict[str, str]:
    """What a child process gets: a short PATH and the home folder, nothing else (no keys, no tokens)."""
    return {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": str(Path.home()), "LANG": "en_US.UTF-8", "TMPDIR": os.environ.get("TMPDIR", "/tmp")}


# ---- is it possible here? ------------------------------------------------------------------------------------------------------------------------------------------------------------------

_tools_lock = threading.Lock()
_tools: dict = {"at": 0.0, "ok": None, "reason": None, "swiftc": None}


def _find_tools() -> tuple[str | None, str | None]:
    """(path of swiftc, None) or (None, the plain reason it cannot be used). `xcode-select -p` is asked first because running the swiftc shim without the developer tools makes macOS open an install window."""
    if sys.platform != "darwin": return None, M_NOT_MAC
    try:
        r = subprocess.run(["/usr/bin/xcode-select", "-p"], capture_output=True, timeout=10, env=_env())
        base = r.stdout.decode("utf-8", "replace").strip()
    except Exception:
        return None, M_NO_TOOLS
    if r.returncode != 0 or not base: return None, M_NO_TOOLS
    for cand in ("/usr/bin/swiftc", os.path.join(base, "usr", "bin", "swiftc")):                 # the first one finds the macOS SDK by itself; the second one only if the first is missing
        if os.path.isfile(cand) and os.access(cand, os.X_OK): return cand, None
    return None, M_NO_TOOLS


def toolchain() -> tuple[str | None, str | None]:
    """The result of `_find_tools`, remembered: a yes for the life of the process, a no for 20 seconds (so that installing the tools needs no restart)."""
    with _tools_lock:
        now = time.monotonic()
        if _tools["ok"] is None or (not _tools["ok"] and now - _tools["at"] > 20.0):
            path, reason = _find_tools(); _tools.update(at=now, ok=path is not None, reason=reason, swiftc=path)
        return _tools["swiftc"], _tools["reason"]


def forget_toolchain() -> None:
    with _tools_lock: _tools.update(at=0.0, ok=None, reason=None, swiftc=None)


# ---- building the reader ------------------------------------------------------------------------------------------------------------------------------------------------------------------

_build_lock = threading.Lock()
_checked: dict = {"path": None, "info": None}


def build(note: Callable[[str], None] | None = None) -> Path:
    """The path of the built reader, building it first if this version of the source has not been built yet (a cold build takes up to a minute; later runs find it at once). Raises `Unavailable`.
    Two processes asking at the same moment build once (a lock file in the folder); the result is put in place in one step, so a half-built file is never run."""
    target = bin_path()
    if target.is_file() and os.access(target, os.X_OK): return target
    swiftc, reason = toolchain()
    if swiftc is None: raise Unavailable(reason or M_NOT_MAC)
    if note: note(READY_NOTE)
    with _build_lock:
        if target.is_file() and os.access(target, os.X_OK): return target
        d = bin_dir()
        try:
            existed = data_dir().is_dir(); _private(data_dir(), ours=not existed, gitignore=True); _private(d)
            import fcntl
            with os.fdopen(os.open(d / ".build.lock", os.O_RDWR | os.O_CREAT, 0o600), "a+") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                if target.is_file() and os.access(target, os.X_OK): return target
                tmp = d / f".build-{os.getpid()}-{secrets.token_hex(4)}"
                last = ""
                for extra in ([], ["-module-cache-path", str(d / "modules")]):          # the system's own cache first; our own folder if that one cannot be written
                    cmd = [swiftc, "-O", "-swift-version", "5", *extra, str(SOURCE), "-o", str(tmp)]
                    t0 = time.monotonic()
                    try: r = subprocess.run(cmd, capture_output=True, timeout=COMPILE_SECONDS, env=_env())
                    except subprocess.TimeoutExpired: tmp.unlink(missing_ok=True); log.error("ocr build timed out"); raise Unavailable(M_BUILD_FAILED) from None
                    if r.returncode == 0 and tmp.is_file():
                        os.chmod(tmp, 0o700); os.replace(tmp, target); _prune(d, target)
                        log.info("ocr reader built in %.1f s", time.monotonic() - t0); return target
                    last = r.stderr.decode("utf-8", "replace")[-600:]
                tmp.unlink(missing_ok=True)
                log.error("ocr build failed: %s", " | ".join(l.strip() for l in last.splitlines()[-3:]))           # compiler messages about the program, never a picture
                raise Unavailable(M_BUILD_FAILED)
        except Unavailable: raise
        except Exception as e:
            log.error("ocr build failed: %s", type(e).__name__); raise Unavailable(M_BUILD_FAILED) from None


def _prune(d: Path, keep: Path) -> None:
    """Older builds of the reader and leftovers of a build that was stopped are removed."""
    try:
        for p in d.iterdir():
            if p == keep or p.name in (".build.lock", "modules"): continue
            if p.name.startswith("ptb_ocr-") or (p.name.startswith(".build-") and time.time() - p.stat().st_mtime > 3600): p.unlink(missing_ok=True)
    except OSError: pass


def check(binary: Path) -> dict:
    """What this Mac's text reader can do: {"ok": bool, "revision": int, "languages": [...Apple names...], "wanted": [...the ones PTB asks for that are supported]}."""
    key = str(binary)
    if _checked["path"] == key and _checked["info"] is not None: return _checked["info"]
    info = {"ok": False}
    try:
        r = subprocess.run([key, "--check"], capture_output=True, timeout=30, env=_env())
        for line in r.stdout.decode("utf-8", "replace").splitlines():
            try: o = json.loads(line)
            except ValueError: continue
            if isinstance(o, dict) and o.get("t") == "check": info = o
    except Exception: pass
    _checked.update(path=key, info=info)
    return info


# ---- running it ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _clean_page(o: dict, number: int) -> dict:
    """What the program printed, checked and made plain: numbers inside 0..1, white space made single. No line is left out and none is cut: a page has as many lines as the picture has."""
    def num(v, lo=0.0, hi=1.0, default=0.0):
        try: f = float(v)
        except (TypeError, ValueError): return default
        return default if f != f else min(hi, max(lo, f))
    lines = []
    for l in (o.get("lines") or []):
        if not isinstance(l, dict) or not isinstance(l.get("text"), str): continue
        text = " ".join(l["text"].split())
        if not text: continue
        lines.append({"text": text, "confidence": num(l.get("confidence"), default=1.0), "x": num(l.get("x")), "y": num(l.get("y")), "w": num(l.get("w")), "h": num(l.get("h"))})
    return {"page": number, "width": int(num(o.get("width"), 1, 100000, 1000)), "height": int(num(o.get("height"), 1, 100000, 1000)), "lines": lines}


def _kill(proc: subprocess.Popen) -> None:
    try: proc.kill()
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: pass


def page_seconds_set() -> float | None:
    """The time one page may take, when someone set one on purpose with PTB_OCR_PAGE_SECONDS; None (unset, 0 or not a number): no time limit."""
    try: v = float(os.environ.get("PTB_OCR_PAGE_SECONDS") or 0)
    except ValueError: return None
    return v if v > 0 else None


def run_program(binary: Path, raw: bytes, *, max_pages: int | None = None, on_start: Callable[[int], None] | None = None, on_page: Callable[[int, int], None] | None = None,
                cancel: threading.Event | None = None, page_seconds: float | None = None) -> list[dict]:
    """Run the built reader on one file (its bytes go in on standard input) and collect its pages. The program prints one JSON line per event. There is no limit on the pages and no time limit, unless the caller asks
    for one: `max_pages` (the program then refuses a file with more pages: `TooManyPages`) and `page_seconds` (a wait that long with no line stops it: `Timeout`; PTB_OCR_PAGE_SECONDS sets it for the app).
    `cancel` (an Event) stops it at once (`Cancelled`). Raises an `OcrError` with a plain message; returns [{page, width, height, lines: [{text, confidence, x, y, w, h}]}]."""
    limit = page_seconds if page_seconds is not None else page_seconds_set()
    try:
        proc = subprocess.Popen([str(binary), "--stdin", "--max-pages", str(max_pages if max_pages is not None else NO_PAGE_LIMIT), "--dpi", str(DPI)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=_env(), close_fds=True, start_new_session=True)
    except OSError:
        raise Unavailable(M_BUILD_FAILED) from None
    q: queue.Queue = queue.Queue()

    def feed():
        try: proc.stdin.write(raw)
        except (BrokenPipeError, OSError, ValueError): pass
        finally:
            try: proc.stdin.close()
            except Exception: pass

    def drain():
        try:
            for line in iter(proc.stdout.readline, b""): q.put(line)
        except Exception: pass
        finally: q.put(None)
    threading.Thread(target=feed, daemon=True, name="ptb-ocr-in").start(); threading.Thread(target=drain, daemon=True, name="ptb-ocr-out").start()
    pages: list[dict] = []; deadline = time.monotonic() + limit if limit else None; finished = False; failure: dict | None = None; total = 0
    try:
        while True:
            if cancel is not None and cancel.is_set(): _kill(proc); raise Cancelled()
            try: item = q.get(timeout=0.2)
            except queue.Empty:
                if deadline is not None and time.monotonic() > deadline: _kill(proc); raise Timeout() from None
                continue
            if item is None: break
            if limit: deadline = time.monotonic() + limit
            try: o = json.loads(item)
            except ValueError: continue
            if not isinstance(o, dict): continue
            t = o.get("t")
            if t == "start":
                try: total = int(o.get("pages") or 0)
                except (TypeError, ValueError): total = 0
                if on_start: on_start(total)
            elif t == "page":
                pages.append(_clean_page(o, len(pages) + 1))
                if on_page: on_page(len(pages), total)
            elif t == "done": finished = True
            elif t == "error": failure = o
        try: rc = proc.wait(timeout=10)
        except subprocess.TimeoutExpired: _kill(proc); rc = -9
    except OcrError: raise
    except Exception as e:
        _kill(proc); log.error("ocr run failed: %s", type(e).__name__); raise OcrError() from None
    finally:
        if proc.poll() is None: _kill(proc)
    if failure is not None: raise _from_program_error(failure)
    if not finished or rc != 0:
        log.error("ocr program ended rc=%s done=%s pages=%d", rc, finished, len(pages)); raise OcrError()
    return pages


def _from_program_error(o: dict) -> OcrError:
    code = str(o.get("error") or "")
    if code == "too_many_pages":
        try: n = int(o.get("pages") or 0)
        except (TypeError, ValueError): n = 0
        return TooManyPages(pages=n)
    if code == "pdf_locked": return Locked()
    if code in ("bad_input", "no_pages"): return Broken()
    if code == "no_vision": return Unavailable(M_TOO_OLD)
    return OcrError()


# ---- the reader that PTB uses (tests put a fake here) ------------------------------------------------------------------------------------------------------------------------------

class ProgramReader:
    """Reads files with the built program. A fake reader has the same three methods: `status()`, `prepare(note)` and `read(raw, max_pages, on_start, on_page, cancel)`. PTB never asks for a most of pages (`max_pages` is None):
    the argument is there for a caller that wants a limit on purpose."""

    def status(self) -> dict:
        """{"available": bool, "reason": str | None, "ready": bool, "languages": [names]}: cheap, never builds or runs anything but a short `xcode-select -p`."""
        swiftc, reason = toolchain()
        target = bin_path() if SOURCE.is_file() else None
        ready = bool(target and target.is_file() and os.access(target, os.X_OK))
        if swiftc is None and not ready: return {"available": False, "reason": reason, "ready": False, "languages": [n for _c, n in LANGUAGES]}
        names = [n for _c, n in LANGUAGES]
        if ready and _checked["info"] and _checked["path"] == str(target):
            wanted = set(_checked["info"].get("wanted") or [])
            if wanted: names = [n for c, n in LANGUAGES if any(w.lower().startswith(c) for w in wanted)]
        return {"available": True, "reason": None, "ready": ready, "languages": names}

    def prepare(self, note: Callable[[str], None] | None = None) -> bool:
        """Build the reader if needed (and look at what it can do). Returns True. Raises `Unavailable`."""
        binary = build(note)
        info = check(binary)
        if not info.get("ok"):
            if info.get("error") == "no_vision": raise Unavailable(M_TOO_OLD)
            try: binary.unlink()                                                    # a build that does not run here is thrown away and built again next time
            except OSError: pass
            _checked.update(path=None, info=None); raise Unavailable(M_BUILD_FAILED)
        return True

    def read(self, raw: bytes, max_pages: int | None = None, on_start=None, on_page=None, cancel=None) -> list[dict]:
        binary = bin_path()
        if not (binary.is_file() and os.access(binary, os.X_OK)): binary = build()
        return run_program(binary, raw, max_pages=max_pages, on_start=on_start, on_page=on_page, cancel=cancel)


reader = ProgramReader()                       # tests replace this


def status() -> dict:
    return reader.status()


def options_block() -> dict:
    """What `GET /api/options` says about reading pictures."""
    s = reader.status()
    out = {"available": bool(s["available"]), "ready": bool(s.get("ready")), "languages": list(s.get("languages") or [n for _c, n in LANGUAGES]), "language_codes": [c for c, _n in LANGUAGES]}          # no max_files, max_pages or max_file_mb: there is no limit
    if not s["available"]: out["reason"] = s.get("reason") or M_NOT_MAC
    return out


def available() -> bool:
    return bool(reader.status()["available"])


def prepare(note: Callable[[str], None] | None = None) -> bool:
    s = reader.status()
    if not s["available"]: raise Unavailable(s.get("reason") or M_NOT_MAC)
    return reader.prepare(note)


# ---- how big is a picture (only its header is looked at) -------------------------------------------------------------------------------------------------------------------------------

def image_size(raw: bytes) -> tuple[int, int] | None:
    """(width, height) in pixels of a PNG, JPEG, GIF, BMP or WebP picture, read from its header; None for anything else, or when the header is not what it should be (then the reader decides). Nothing is decoded."""
    try:
        if raw[:8] == b"\x89PNG\r\n\x1a\n" and raw[12:16] == b"IHDR": return struct.unpack(">II", raw[16:24])
        if raw[:6] in (b"GIF87a", b"GIF89a"): return struct.unpack("<HH", raw[6:10])
        if raw[:2] == b"BM" and len(raw) >= 26:
            if struct.unpack("<I", raw[14:18])[0] == 12: return struct.unpack("<HH", raw[18:22])
            w, h = struct.unpack("<ii", raw[18:26]); return abs(w), abs(h)
        if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
            kind = raw[12:16]
            if kind == b"VP8 " and raw[23:26] == b"\x9d\x01\x2a": return struct.unpack("<HH", raw[26:30])[0] & 0x3FFF, struct.unpack("<HH", raw[26:30])[1] & 0x3FFF
            if kind == b"VP8L" and raw[20] == 0x2F:
                bits = struct.unpack("<I", raw[21:25])[0]; return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
            if kind == b"VP8X": return int.from_bytes(raw[24:27], "little") + 1, int.from_bytes(raw[27:30], "little") + 1
            return None
        if raw[:2] == b"\xff\xd8":                                                                       # JPEG: the first frame header (the small picture inside the EXIF block is skipped with its block)
            i = 2
            while i + 4 <= len(raw):
                if raw[i] != 0xFF: i += 1; continue
                m = raw[i + 1]
                if m == 0xFF: i += 1; continue
                if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7: i += 2; continue
                n = struct.unpack(">H", raw[i + 2:i + 4])[0]
                if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC): h, w = struct.unpack(">HH", raw[i + 5:i + 9]); return w, h
                if m == 0xDA: return None
                i += 2 + n
    except (struct.error, IndexError, ValueError): return None
    return None


def picture_whole(raw: bytes) -> bool:
    """False when a picture is damaged in a way that shows without decoding it: a PNG whose chunks are cut, whose check numbers are wrong or that has no data or no end; a JPEG with no scan or no end; a GIF with no
    trailer. True for everything else, and for kinds that are not looked at. A header that says "2 by 2" is believed only for a picture that is whole (C-07): the header of a damaged file may say anything, and
    "Felixa could not open one of the pictures" is the true answer for it, not "no words found, try a sharper picture"."""
    try:
        if raw[:8] == b"\x89PNG\r\n\x1a\n":
            i = 8; seen: list[bytes] = []
            while i + 12 <= len(raw):
                n = struct.unpack(">I", raw[i:i + 4])[0]; kind = raw[i + 4:i + 8]
                if i + 12 + n > len(raw): return False
                if zlib.crc32(raw[i + 4:i + 8 + n]) & 0xFFFFFFFF != struct.unpack(">I", raw[i + 8 + n:i + 12 + n])[0]: return False
                seen.append(kind); i += 12 + n
                if kind == b"IEND": break
            return bool(seen) and seen[0] == b"IHDR" and b"IDAT" in seen and seen[-1] == b"IEND"
        if raw[:2] == b"\xff\xd8": return b"\xff\xda" in raw and raw.rstrip(b"\x00")[-2:] == b"\xff\xd9"
        if raw[:6] in (b"GIF87a", b"GIF89a"): return raw.rstrip(b"\x00")[-1:] == b";"
    except (struct.error, IndexError, ValueError): return False
    return True


# ---- many files in one go ---------------------------------------------------------------------------------------------------------------------------------------------------------------

def kind_of(raw: bytes) -> str:
    """"image", "pdf" or something else, from the content (never from the name)."""
    k = filetypes.sniff(raw)
    return k if k in ("image", "pdf") else "other"


def read_all(files: list[tuple[str, Callable[[], bytes]]], *, progress: Callable[[str, str, int, int], None] | None = None, cancel: threading.Event | None = None) -> dict:
    """Read the files (pictures and PDFs) in the order given, however many and however long. `files` is [(name, a function that gives the bytes)]; the bytes of one file are held only while that file is read.
    `progress(stage, message, done_pages, total_pages)` is called as the work goes (stage "preparing" while the reader is built, then "reading").
    Returns {"files": [{"name", "pages"}], "pages": [{"file", "page", "n", "width", "height", "lines", "pdf"}]}, `n` being the page number across all files and `pdf` True for the page of a PDF (the notes say "page" for it).
    Raises an `OcrError`. A file that holds no readable words is not an error by itself; `NoText` is raised only when nothing at all was found. A file over the memory share of a picture (limits.media_budget) is `TooBig`."""
    def tell(stage, msg, done, total):
        if progress: progress(stage, msg, done, total)
    if not files: raise NotAPicture(M_NOTHING_SENT)
    s = reader.status()
    if not s["available"]: raise Unavailable(s.get("reason") or M_NOT_MAC)
    if not s.get("ready"):
        tell("preparing", READY_NOTE, 0, 1)
        prepare(lambda m: tell("preparing", m, 0, 1))
    out_files: list[dict] = []; out_pages: list[dict] = []; used = 0; known = 0; t0 = time.monotonic(); lines_total = 0
    for fi, (name, get) in enumerate(files):
        if cancel is not None and cancel.is_set(): raise Cancelled()
        raw = get()
        if len(raw) > limits.media_budget(): raise TooBig()
        kind = kind_of(raw)
        if kind == "other": raise NotAPicture()
        base = len(out_pages)
        size = image_size(raw) if kind == "image" else None
        if size and 0 < min(size) < MIN_SIDE and picture_whole(raw):                                      # a picture of one or two pixels across has no words: an empty page, and the reader never sees it. A side of 0, or a header of a picture that is cut or damaged, is not believed: the reader says what it is
            used += 1; out_pages.append({"file": fi, "page": 1, "n": used, "width": max(1, size[0]), "height": max(1, size[1]), "lines": [], "pdf": False}); out_files.append({"name": name, "pages": 1}); del raw
            tell("reading", READING_NOTE, base + 1, max(known, base + 1)); continue

        def on_start(n, base=base, fi=fi):
            nonlocal known
            known = base + n + (len(files) - fi - 1)
            tell("reading", READING_NOTE, base, max(known, 1))

        def on_page(i, n, base=base):
            tell("reading", READING_NOTE, base + i, max(known, base + i))
        tell("reading", READING_NOTE, base, max(known, base + 1))
        pages = reader.read(raw, None, on_start, on_page, cancel); del raw
        for p in pages:
            used += 1; lines_total += len(p["lines"])
            out_pages.append({"file": fi, "page": p["page"], "n": used, "width": p["width"], "height": p["height"], "lines": p["lines"], "pdf": kind == "pdf"})
        out_files.append({"name": name, "pages": len(pages)})
    if lines_total == 0: raise NoText()
    log.info("ocr files=%d pages=%d lines=%d seconds=%.1f", len(out_files), len(out_pages), lines_total, time.monotonic() - t0)
    return {"files": out_files, "pages": out_pages}
