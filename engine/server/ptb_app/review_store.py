"""The local review file: reviews of flags, hints and patterns, kept in one SQLite file on this computer.

Where: `<data dir>/ptb_reviews.db`. The data dir is `PTB_DATA_DIR` (default: the `data` folder of this app). The folder is made with mode 700 and the file with mode 600.
When: the file is made on the first SAVE (the first review or the person's consent), never before. Reading (status, stats, an empty session) never makes it.
Consent: nothing is saved before the person ticked "Keep my reviews on this computer ...". Without it a verdict lives only in the page.

What a review holds: which item (type, key, the item's own reference inside the run), the engine and versions that produced it, the level and confidence the engine gave, the verdict, up to 3 reasons from the
closed list, up to 3 MASKED short quotes, up to 2 masked messages before them, the labels of the roles (P1, P2 only) and a short one-way hash of the run (so the same chat is recognised, not stored).
What it is built never to hold: the chat, pasted blocks, free text, and it tries not to hold names, contact details or messages with words about danger (it hides what it can see and it can miss some: a name at the start of a
sentence, a plain user name, a threat in words the screens do not know). The store checks this again before it writes (speaker labels are P1, P2 ... only, quotes are
masked once more and cut, and the lines go through the hand-off screen once more, alone and read together: a quote that is held back is not written, a message before the quotes becomes "[message withheld]"),
whatever the caller passed.

One review per item per run and engine: reviewing the same item again changes the verdict and the last one counts.

A file written by an older version, or before the hand-off screens last changed, is screened again the first time it is opened (`_migrate`): every stored line goes through the current screens, a quote that is held
back is deleted, a message before the quotes that is held back becomes the marker of a withheld message, and a reviewer name that is held back becomes "Me". The file records which screens it was last checked with."""
from __future__ import annotations
import errno, functools, hashlib, hmac, json, logging, os, re, secrets, sqlite3, threading, time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from . import atrest, mask, review_vocab as V

log = logging.getLogger("ptb")
APP_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_DATA_DIR = APP_ROOT / "data"
DB_NAME = "ptb_reviews.db"
EXPORTS_NAME = "exports"
SCHEMA_VERSION = 1
DEFAULT_REVIEWER = "Me"
CONSENT_TEXT = "Keep my reviews on this computer so Felixa can learn from them. Only short masked quotes are kept. You can delete everything any time."
MAX_EXCERPTS = 3
MAX_CONTEXT = 2
EXCERPT_CHARS = 240
RUN_HASH_CHARS = 16
_LABEL = re.compile(r"^P\d{1,3}$")
_NAME_OK = re.compile(r"^[\w .'’\-]{1,24}$")
_EXPORT_DIR = re.compile(r"^\d{8}-\d{6}(?:-\d+)?$")
EXPORT_DIR_RE = _EXPORT_DIR
EXPORT_FILES = ("train.jsonl", "valid.jsonl", "eval.jsonl", "manifest.json", "README.txt", "Modelfile.example")      # what an export folder holds (review_export, tracks_teach); these are the only files "delete all" removes there

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reviews (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  reviewer TEXT NOT NULL,
  item_type TEXT NOT NULL CHECK (item_type IN ('flag','hint','pattern')),
  item_key TEXT NOT NULL,
  item_ref TEXT NOT NULL,
  engine TEXT NOT NULL,
  engine_sig TEXT NOT NULL,
  versions TEXT NOT NULL,
  engine_level INTEGER,
  engine_confidence REAL,
  engine_band TEXT,
  verdict TEXT NOT NULL CHECK (verdict IN ('right','partly','wrong','not_sure')),
  reasons TEXT NOT NULL,
  excerpts TEXT NOT NULL,
  context_before TEXT NOT NULL,
  roles TEXT,
  run_hash TEXT NOT NULL,
  UNIQUE (run_hash, engine_sig, item_type, item_ref)
);
CREATE INDEX IF NOT EXISTS reviews_run ON reviews (run_hash);
"""


class NoConsent(Exception):
    """Saving was asked for before the person agreed to keep reviews on this computer."""


class BadReview(ValueError):
    """The review is not in the closed shape (this is a caller bug: the routes check first)."""


DAMAGED_TEXT = "The review file could not be used. You can remove it with Delete all my reviews."
UNWRITABLE_TEXT = "Felixa cannot write in the reviews folder, so nothing was kept. Check the folder and the free space on the disk."
BUSY_TEXT = "The review file is busy. Try again in a moment."


class StoreError(Exception):
    """The review file or its folder could not be used. `kind` says which of three it is: "damaged" (the file cannot be read: it may be damaged; "Delete all my reviews" removes it), "unwritable" (the folder cannot be
    written to, or the disk is full: nothing was kept) or "busy" (something else holds the file). `writing` is true when a write failed."""
    def __init__(self, kind: str = "damaged", writing: bool = False):
        super().__init__(kind); self.kind = kind if kind in ("damaged", "unwritable", "busy") else "damaged"; self.writing = bool(writing)

    @property
    def text(self) -> str:
        """The plain words for the person, true for this kind of problem."""
        if self.kind == "unwritable" and self.writing: return UNWRITABLE_TEXT
        if self.kind == "busy": return BUSY_TEXT
        return DAMAGED_TEXT


_NO_ROOM = ("readonly", "read-only", "read only", "unable to open", "cannot open", "disk is full", "disk i/o", "no space", "permission denied", "too large", "quota")


def _kind(e: BaseException) -> str:
    """Which kind of problem a database or file error is, from its type and (for the database) its words. Nothing of a value is kept."""
    if isinstance(e, sqlite3.Error):
        msg = str(e).lower()
        if isinstance(e, sqlite3.OperationalError):
            if "locked" in msg or "busy" in msg: return "busy"
            if any(k in msg for k in _NO_ROOM): return "unwritable"
        return "damaged"                                                          # "file is not a database", "malformed", and the rest
    if isinstance(e, OSError):
        return "unwritable" if e.errno in (errno.EACCES, errno.EPERM, errno.EROFS, errno.ENOSPC, errno.EDQUOT, errno.EFBIG, errno.ENOENT, errno.ENOTDIR, errno.EISDIR, errno.EEXIST) or e.errno is None else "damaged"
    return "damaged"


def _guarded(fn=None, *, write: bool = False):
    """Turns a database or file problem into StoreError. Only the kind of the problem is logged, never a value. `write=True` for a method that writes: a failure there means that nothing was kept."""
    def deco(f):
        @functools.wraps(f)
        def wrapper(*a, **k):
            try: return f(*a, **k)
            except (sqlite3.Error, OSError) as e:
                kind = _kind(e)
                log.error("review file problem: %s (%s)", type(e).__name__, kind)
                raise StoreError(kind, write) from None
        return wrapper
    return deco(fn) if fn is not None else deco


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---- where things are ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def enabled() -> bool:
    """PTB_REVIEW=0 switches the review feature off. Read on every call."""
    return (os.getenv("PTB_REVIEW") or "1").strip() != "0"


def data_dir() -> Path:
    p = (os.getenv("PTB_DATA_DIR") or "").strip()
    return Path(p).expanduser() if p else DEFAULT_DATA_DIR


def db_path() -> Path:
    return data_dir() / DB_NAME


def exports_dir() -> Path:
    return data_dir() / EXPORTS_NAME


_OURS = frozenset({"speed.json", DB_NAME, DB_NAME + "-journal", DB_NAME + "-wal", DB_NAME + "-shm", EXPORTS_NAME, ".gitignore"})


def _ours(p: Path) -> bool:
    """A folder that holds nothing, or only what this app makes, is ours to tighten."""
    try: return {c.name for c in p.iterdir()} <= _OURS
    except OSError: return False


def private_dir(p: Path) -> Path:
    """The folder, made if it is missing, with mode 700. A folder that was already there is tightened only when it is ours (empty, or holding only what this app makes) and owned by this user: any other
    folder keeps its rights. A new data folder gets a `.gitignore` that ignores everything in it, so that the reviews cannot be committed by accident."""
    existed = p.is_dir()
    p.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        mine = not hasattr(os, "getuid") or p.stat().st_uid == os.getuid()
        if mine and (not existed or _ours(p)): os.chmod(p, 0o700)
        if mine and p == data_dir() and not (p / ".gitignore").exists() and (not existed or _ours(p)): write_private(p / ".gitignore", b"*\n")
    except OSError:
        pass
    return p


def private_file(p: Path) -> None:
    try: os.chmod(p, 0o600)
    except OSError: pass


def write_private(p: Path, data: bytes) -> None:
    """A file with mode 600 from the start (never visible with looser rights). A symbolic link in its place is not followed."""
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as f: f.write(data)
    finally:
        private_file(p)


def storage_info() -> dict:
    p = db_path(); here = p.exists()
    try: kept = here and (store.count() > 0 or store.consent_given())
    except Exception: kept = here
    text = (f"Your reviews are kept in one file on this computer: {p}. Only short masked quotes are kept. The file is not sent anywhere." if kept else
            f"No review is saved. The file {p} only helps Felixa keep one chat out of both the training files and the test files. The file is not sent anywhere." if here else
            f"Nothing is saved yet. When you save a review, it goes into one file on this computer: {p}. The file is not sent anywhere.")
    n = store.exports_removed() if here else 0
    if n: text += f" Earlier teaching files ({n} {'folder' if n == 1 else 'folders'}) were taken away: the newer checks hold back more lines. Make them again."
    return {"folder": str(data_dir()), "file": DB_NAME, "path": str(p), "exists": here, "exports_folder": str(exports_dir()), "text": text}


# ---- what a person may type, and what a stored quote looks like ---------------------------------------------------------------------------------------------------------------

def _held_name(n: str) -> bool:
    """Whether the hand-off screens hold a name back ("kill myself", "I will hurt you" are not names). When the screens cannot run, no name is kept."""
    try:
        from . import pipeline, review_item as RI
        return bool(RI.held_alone(n) or pipeline.is_handoff(n))
    except Exception:
        return True


def clean_reviewer(name) -> str | None:
    """The short name a reviewer typed once: 1 to 24 letters, digits, spaces, dots, dashes or apostrophes (no @, no links), at most 4 digits. None if it is not that. A name that the hand-off screens hold back
    is not kept: it becomes "Me", as if no name had been given. It is the one free text this file keeps, so it is screened like every other text."""
    if not isinstance(name, str): return None
    n = " ".join(name.split())
    if not n or not _NAME_OK.match(n) or sum(c.isdigit() for c in n) > 4: return None
    return DEFAULT_REVIEWER if _held_name(n) else n


def _label(v) -> str | None:
    return v if isinstance(v, str) and _LABEL.match(v) else None


def _shaped(q) -> dict | None:
    """One line as the caller gave it, if it has the right shape: a P label and a text that says something. The text is NOT changed."""
    if not isinstance(q, Mapping): return None
    who = _label(q.get("who")); text = q.get("text")
    return {"who": who, "text": text} if who is not None and isinstance(text, str) and text.strip() else None


def _masked(q: dict, memo: dict | None = None) -> dict:
    """The line with its text masked once more (idempotent), on one line and at most 240 characters, so contact details cannot reach the file. `memo` shares the answers between calls."""
    if memo is not None and q["text"] in memo: text = memo[q["text"]]
    else:
        text = " ".join(mask.mask_text(q["text"]).split())
        if memo is not None: memo[q["text"]] = text
    if len(text) > EXCERPT_CHARS: text = text[:EXCERPT_CHARS - 1].rstrip() + "…"
    return {"who": q["who"], "text": text}


def _quote(q) -> dict | None:
    """One stored quote: a P label and a masked text of at most 240 characters. Anything else is dropped."""
    s = _shaped(q)
    return _masked(s) if s else None


def _quotes(qs, limit: int) -> list[dict]:
    out = [q for q in (_quote(x) for x in (qs if isinstance(qs, (list, tuple)) else [])) if q]
    return out[:limit]


def _lines(qs, limit: int) -> list[dict]:
    return [q for q in (_shaped(x) for x in (qs if isinstance(qs, (list, tuple)) else [])) if q][:limit]


def _screened(ctx: list[dict], ex: list[dict], **share) -> tuple[list[dict], list[dict]]:
    """The last check before a write, for a caller that did not screen (the routes do, with the whole upload): a line that the hand-off screen holds back, alone or read together with the others (a threat typed
    in pieces), is not written. A quote is left out; a message before the quotes becomes the marker of a withheld message."""
    from . import review_item as RI
    flags = RI.hold_lines([(q["who"], q["text"], None) for q in (*ctx, *ex)], lead_in=False, **share); k = len(ctx)
    return ([({"who": q["who"], "text": RI.WITHHELD} if f and q["text"] != RI.PASTED else q) for q, f in zip(ctx, flags[:k])], [q for q, f in zip(ex, flags[k:]) if not f])


def _screened_raw(ctx: list[dict], ex: list[dict], share: dict | None = None) -> tuple[list[dict], list[dict]]:
    """The lines as the caller gave them are screened FIRST, before their spaces are folded into one and their text is masked (a double space ends a word for the screens: "h e l l o  w o r l d"); then what is
    left is masked and screened again (`_screened`). A line held back at either step is not written: a quote is left out, a message before the quotes becomes the marker of a withheld message."""
    from . import review_item as RI
    share = share or {}; mm = share.get("masks"); hold = {k: v for k, v in share.items() if k in ("memo", "check")}
    flags = RI.hold_lines([(q["who"], q["text"], None) for q in (*ctx, *ex)], lead_in=False, **hold); k = len(ctx)
    ctx = [({"who": q["who"], "text": RI.WITHHELD} if f and q["text"] != RI.PASTED else q) for q, f in zip(ctx, flags[:k])]
    ex = [q for q, f in zip(ex, flags[k:]) if not f]
    return _screened([_masked(q, mm) for q in ctx], [_masked(q, mm) for q in ex], **hold)


def _roles(r) -> dict | None:
    if not isinstance(r, Mapping): return None
    out = {str(k)[:40]: _label(v) for k, v in r.items() if isinstance(k, str) and re.match(r"^[a-z_]{1,40}$", k)}
    return out or None


def engine_sig(engine: Mapping, versions: Mapping) -> str:
    """Which engine said it: key, model, mode and the engine, cue and risk versions. A review belongs to this signature."""
    return "|".join(str(x or "") for x in (engine.get("key"), engine.get("model"), engine.get("mode"), versions.get("engine"), versions.get("cues"), versions.get("risk")))


def _clean_record(rec: Mapping) -> dict:
    v = rec.get("verdict"); reasons = V.clean_reasons(v, rec.get("reasons") or []) if v in V.VERDICTS else None
    if rec.get("item_type") not in V.ITEM_TYPES or reasons is None: raise BadReview("closed lists")
    reviewer = clean_reviewer(rec.get("reviewer") or DEFAULT_REVIEWER)
    key = str(rec.get("item_key") or "")[:80]; ref = str(rec.get("item_ref") or key)[:80]
    if reviewer is None or not key or not ref: raise BadReview("shape")
    eng = rec.get("engine") or {}; ver = rec.get("versions") or {}
    engine = {"key": str(eng.get("key") or "")[:20], "model": (str(eng["model"])[:120] if eng.get("model") else None), "mode": (str(eng["mode"])[:20] if eng.get("mode") else None)}
    versions = {k: str(ver.get(k) or "")[:60] for k in ("app", "engine", "cues", "risk")}
    level = rec.get("engine_level"); conf = rec.get("engine_confidence"); band = rec.get("engine_band")
    before, quotes = _screened_raw(_lines(rec.get("context_before"), MAX_CONTEXT), _lines(rec.get("excerpts"), MAX_EXCERPTS))
    return {"reviewer": reviewer, "item_type": rec["item_type"], "item_key": key, "item_ref": ref, "engine": engine, "versions": versions, "verdict": v, "reasons": reasons,
            "engine_level": level if isinstance(level, int) and not isinstance(level, bool) and 0 <= level <= 9 else None,
            "engine_confidence": float(conf) if isinstance(conf, (int, float)) and not isinstance(conf, bool) and 0 <= conf <= 1 else None,
            "engine_band": str(band)[:20] if isinstance(band, str) else None,
            "excerpts": quotes, "context_before": before, "roles": _roles(rec.get("roles"))}


def _decode(r: sqlite3.Row) -> dict:
    j = lambda s, d: (json.loads(s) if s else d)
    return {"id": r["id"], "created_at": r["created_at"], "updated_at": r["updated_at"], "reviewer": r["reviewer"], "item_type": r["item_type"], "item_key": r["item_key"], "item_ref": r["item_ref"],
            "engine": j(r["engine"], {}), "engine_sig": r["engine_sig"], "versions": j(r["versions"], {}), "engine_level": r["engine_level"], "engine_confidence": r["engine_confidence"],
            "engine_band": r["engine_band"], "verdict": r["verdict"], "reasons": j(r["reasons"], []), "excerpts": j(atrest.dec_text(r["excerpts"]), []), "context_before": j(atrest.dec_text(r["context_before"]), []),
            "roles": j(r["roles"], None), "run_hash": r["run_hash"]}


def public(row: Mapping) -> dict:
    """A review as the page sees it. The run is only its first 8 characters."""
    keep = ("id", "created_at", "updated_at", "reviewer", "item_type", "item_key", "item_ref", "engine", "versions", "engine_level", "engine_confidence", "engine_band", "verdict", "reasons", "excerpts", "context_before")
    out = {k: row[k] for k in keep}; out["run"] = str(row.get("run_hash") or "")[:8]
    out["reviewer"] = clean_reviewer(row.get("reviewer")) or DEFAULT_REVIEWER                # a name written by an older version is screened when it is shown
    return out


# ---- a file that was written by older screens ---------------------------------------------------------------------------------------------------------------------------------------------

SCREEN_REV = "3"                  # raise it to have every file screened again, whatever the code of the screens says
_STAMP: str | None = None
# Every file whose text decides what is held back or masked (paths below the folder of this package). The masker (mask), the review masker and its word lists (review_item, review_words), the hand-off screens
# (pipeline, handoff_extra, danger_words, chat_danger and the vendored boundary with the files it reads) and the language guess that tells a German text. A file that is not in this list can change without a
# kept review being screened again: add a file here when a screen starts to read it (tests/test_audit4_mask.py edits each of them in a copy and looks at the stamp).
SCREEN_FILES = ("mask.py", "review_item.py", "review_words.py", "pipeline.py", "handoff_extra.py", "danger_words.py", "chat_danger.py", "language_guess.py",
                "engine/ptb_boundary.py", "engine/be_acts.py", "engine/be_stance.py", "engine/org_signals.py", "engine/ptb_cues.py", "engine/ptb_config.py")


def screen_stamp() -> str:
    """A short code for the hand-off screens and the masker in use: the text of every file in SCREEN_FILES. A file records the code of the screens it was last checked with; when the code is another one, every stored
    line is screened again the next time the file is opened."""
    global _STAMP
    if _STAMP is None:
        h = hashlib.sha256(SCREEN_REV.encode()); here = Path(__file__).resolve().parent
        for name in SCREEN_FILES:
            h.update(b"\x00" + name.encode() + b"\x00")
            try: h.update((here / name).read_bytes())
            except OSError: h.update(b"?")                                                      # a file that cannot be read still changes the stamp (and a file that comes back changes it again)
        _STAMP = h.hexdigest()[:16]
    return _STAMP


def _screens_work() -> bool:
    """Whether the screens can run at all: a harmless line must not come back held (when the screens fail, every line is held, which would wipe a file)."""
    from . import review_item as RI
    return RI.hold_lines([("P1", "See you at five.", None), ("P2", "Fine, thanks.", None)], lead_in=False) == [False, False]


def rescreen(con: sqlite3.Connection) -> int:
    """Runs every stored line through the current screens and the current masker, in one go (all rows or none). A quote that is held back is deleted, a message before the quotes that is held back becomes the marker
    of a withheld message, and a reviewer name that is held back becomes "Me". Returns how many rows changed."""
    from . import review_item as RI
    changed = 0; share = {"memo": {}, "check": RI._joined_check(), "masks": {}}                  # the same lines come back again and again: each is screened and masked once
    with con:
        for r in con.execute("SELECT id, reviewer, excerpts, context_before FROM reviews ORDER BY id").fetchall():
            was_ex, was_before = atrest.dec_text(r["excerpts"]), atrest.dec_text(r["context_before"])       # outside the try: a locked store must stop here, never read as empty
            try: before_old = json.loads(was_before or "[]"); ex_old = json.loads(was_ex or "[]")
            except ValueError: before_old, ex_old = [], []
            before, ex = _screened_raw(_lines(before_old, MAX_CONTEXT), _lines(ex_old, MAX_EXCERPTS), share)
            name = r["reviewer"] if r["reviewer"] and not _held_name(r["reviewer"]) else DEFAULT_REVIEWER
            new = (json.dumps(ex, ensure_ascii=False), json.dumps(before, ensure_ascii=False), name)
            if new != (was_ex, was_before, r["reviewer"]):
                con.execute("UPDATE reviews SET excerpts=?, context_before=?, reviewer=? WHERE id=?", (atrest.enc_text(new[0]), atrest.enc_text(new[1]), new[2], r["id"])); changed += 1
        m = con.execute("SELECT value FROM meta WHERE key='reviewer'").fetchone()
        if m is not None and _held_name(m["value"]): con.execute("UPDATE meta SET value=? WHERE key='reviewer'", (DEFAULT_REVIEWER,))
    return changed


# ---- the store ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

RETRY_AFTER = 300.0               # seconds before a screening that could not be written is tried again, when the file has not changed (size, time, write rights)
_FAILED: dict[str, tuple[float, tuple]] = {}


def _file_sig(p: Path) -> tuple:
    """Size, time of change and write rights of a file: what tells that something was done about a file that could not be written to."""
    try:
        st = p.stat(); return (st.st_size, st.st_mtime_ns, os.access(p, os.W_OK))
    except OSError: return (None,)


class ReviewStore:
    def __init__(self): self._lock = threading.RLock()

    def exists(self) -> bool:
        return db_path().is_file()

    def _open(self, create: bool = False, migrate: bool = True) -> sqlite3.Connection | None:
        p = db_path()
        if not p.is_file():
            if not create: return None
            private_dir(data_dir())
            fd = os.open(p, os.O_RDWR | os.O_CREAT, 0o600); os.close(fd)
        private_file(p)
        con = sqlite3.connect(str(p), timeout=10.0)
        try:
            con.row_factory = sqlite3.Row
            con.execute("PRAGMA secure_delete=ON")
            if con.execute("PRAGMA user_version").fetchone()[0] < SCHEMA_VERSION:             # a new file (or one that was not finished): tables, the key of the run hash, the version
                con.executescript(SCHEMA)
                with con:
                    con.execute("INSERT OR IGNORE INTO meta (key, value) VALUES ('salt', ?)", (secrets.token_hex(32),))
                    con.execute("INSERT OR IGNORE INTO meta (key, value) VALUES ('created_at', ?)", (_now(),))
                    if con.execute("SELECT 1 FROM reviews LIMIT 1").fetchone() is None: con.execute("INSERT OR IGNORE INTO meta (key, value) VALUES ('screened', ?)", (screen_stamp(),))       # a new file has nothing to screen
                con.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
        except BaseException:
            con.close(); raise                                                                 # a file that is not a database: no connection is left open
        private_file(p)
        if migrate: self._migrate(con)
        return con

    def _migrate(self, con: sqlite3.Connection) -> None:
        """The first time a file is opened by screens other than the ones it was last checked with (an older file has no record at all), every stored line is screened again (`rescreen`) and the file is rebuilt, so
        that a line that is held back is not left in it. If the screens cannot run, or the file cannot be written to, nothing is changed and it is tried again later (not at every call: see RETRY_AFTER); the
        lines are screened whenever they are shown or exported anyway. When lines were taken out, the teaching files made before are taken away too (`_after_change`)."""
        key = str(db_path()); sig = _file_sig(db_path())
        try:
            stamp = screen_stamp()
            if self._meta(con, "screened") == stamp: _FAILED.pop(key, None); return
            failed = _FAILED.get(key)
            if failed is not None and failed[1] == sig and time.monotonic() - failed[0] < RETRY_AFTER: return          # it failed a moment ago and nothing has changed: a big file is not screened again at every call
            if con.execute("SELECT 1 FROM reviews LIMIT 1").fetchone() is not None:
                if not _screens_work(): return
                changed = rescreen(con)
            else: changed = 0
            with con: self._set(con, "screened", stamp)
            _FAILED.pop(key, None)
            if changed:
                self._after_change(con)
                con.execute("VACUUM")
                log.info("review file screened again: %d of its reviews changed", changed)
        except (sqlite3.Error, OSError) as e:
            _FAILED[key] = (time.monotonic(), sig)
            log.error("review file could not be screened again: %s", type(e).__name__)

    def _after_change(self, con: sqlite3.Connection) -> None:
        """Lines were taken out of the file: the teaching files made before may still hold them, so they are taken away (only what this app wrote; the person makes them again with one press). The count is kept, and
        the Review page says it (`storage_info`) until new teaching files are made."""
        try:
            n = remove_exports()
            if n:
                with con: self._set(con, "exports_removed", str(n))
        except OSError as e:
            log.error("old teaching files could not be removed: %s", type(e).__name__)

    def exports_removed(self) -> int:
        """How many teaching-file folders were taken away after the lines of the file were screened again, until new teaching files are made. Reads the file as it is (no screening); 0 when there is none."""
        p = db_path()
        if not p.is_file(): return 0
        try:
            con = sqlite3.connect(Path(p).resolve().as_uri() + "?mode=ro", uri=True, timeout=2.0)       # as_uri quotes # ? and % in the folder name
            try:
                r = con.execute("SELECT value FROM meta WHERE key='exports_removed'").fetchone()
                return int(r[0]) if r and str(r[0]).isdigit() else 0
            finally: con.close()
        except (sqlite3.Error, OSError, ValueError): return 0

    def forget_exports_removed(self) -> None:
        """New teaching files were made: the note about the old ones is no longer needed."""
        p = db_path()
        if not p.is_file(): return
        try:
            con = sqlite3.connect(str(p), timeout=5.0)
            try:
                with con: con.execute("DELETE FROM meta WHERE key='exports_removed'")
            finally: con.close()
        except (sqlite3.Error, OSError): pass

    @staticmethod
    def _meta(con: sqlite3.Connection, key: str) -> str | None:
        r = con.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return None if r is None else r["value"]

    @staticmethod
    def _set(con: sqlite3.Connection, key: str, value: str) -> None:
        con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (key, value))

    def _hash(self, con: sqlite3.Connection, material: bytes) -> str:
        return hmac.new(bytes.fromhex(self._meta(con, "salt") or ""), material, hashlib.sha256).hexdigest()[:RUN_HASH_CHARS]

    # -- reading (never makes the file)
    @_guarded
    def consent_given(self) -> bool:
        with self._lock:
            con = self._open()
            if con is None: return False
            try: return self._meta(con, "consent_at") is not None
            finally: con.close()

    @_guarded
    def count(self) -> int:
        with self._lock:
            con = self._open()
            if con is None: return 0
            try: return int(con.execute("SELECT COUNT(*) FROM reviews").fetchone()[0])
            finally: con.close()

    @_guarded
    def reviewer(self) -> str:
        with self._lock:
            con = self._open()
            if con is None: return DEFAULT_REVIEWER
            try: name = self._meta(con, "reviewer") or DEFAULT_REVIEWER
            finally: con.close()
        return clean_reviewer(name) or DEFAULT_REVIEWER

    @_guarded
    def run_hash(self, material: bytes) -> str | None:
        """The one-way hash of a run, or None while there is no review file yet (so there are no reviews to find either)."""
        with self._lock:
            con = self._open()
            if con is None: return None
            try: return self._hash(con, material)
            finally: con.close()

    @_guarded(write=True)
    def chat_code(self, material: bytes, create: bool = False) -> str | None:
        """The one-way code of a chat for the Tracks teaching files (tracks_teach): the same key as the run hash. With `create` the review file is made when it is not there yet (the first teaching export), because the key lives in it."""
        with self._lock:
            con = self._open(create=create)
            if con is None: return None
            try: return self._hash(con, material)
            finally: con.close()

    @_guarded
    def rows(self) -> list[dict]:
        """Every review, oldest first, as plain dicts (with the full run hash)."""
        with self._lock:
            con = self._open()
            if con is None: return []
            try: return [_decode(r) for r in con.execute("SELECT * FROM reviews ORDER BY id")]
            finally: con.close()

    @_guarded
    def row(self, rid: int) -> dict | None:
        with self._lock:
            con = self._open()
            if con is None: return None
            try:
                r = con.execute("SELECT * FROM reviews WHERE id=?", (rid,)).fetchone()
                return None if r is None else _decode(r)
            finally: con.close()

    @_guarded
    def page(self, limit: int = 50, offset: int = 0) -> tuple[list[dict], int]:
        """A window of the reviews, the most recently changed first, and the total number of reviews."""
        with self._lock:
            con = self._open()
            if con is None: return [], 0
            try:
                total = int(con.execute("SELECT COUNT(*) FROM reviews").fetchone()[0])
                return [_decode(r) for r in con.execute("SELECT * FROM reviews ORDER BY updated_at DESC, id DESC LIMIT ? OFFSET ?", (int(limit), int(offset)))], total
            finally: con.close()

    @_guarded
    def session(self, material: bytes, sig: str) -> list[dict]:
        """The reviews already given for this run and engine (what the page marks as done)."""
        with self._lock:
            con = self._open()
            if con is None: return []
            try:
                h = self._hash(con, material)
                return [_decode(r) for r in con.execute("SELECT * FROM reviews WHERE run_hash=? AND engine_sig=? ORDER BY id", (h, sig))]
            finally: con.close()

    # -- writing
    @_guarded(write=True)
    def give_consent(self, reviewer: str | None = None) -> None:
        """The person ticked the box. Makes the file if it is not there yet."""
        name = clean_reviewer(reviewer) if reviewer else None
        with self._lock:
            con = self._open(create=True)
            try:
                with con:
                    if self._meta(con, "consent_at") is None: self._set(con, "consent_at", _now())
                    if name: self._set(con, "reviewer", name)
            finally: con.close()

    @_guarded(write=True)
    def save(self, rec: Mapping, material: bytes, *, consent: bool = False) -> tuple[dict, bool]:
        """Saves one review and returns (the review, created). The same item of the same run and engine is changed, not added again. Raises NoConsent before anything is written when the person has not agreed."""
        r = _clean_record(rec); now = _now()
        with self._lock:
            if not self.consent_given() and not consent: raise NoConsent()
            con = self._open(create=True)
            try:
                with con:
                    if self._meta(con, "consent_at") is None: self._set(con, "consent_at", now)
                    run = self._hash(con, material); sig = engine_sig(r["engine"], r["versions"])
                    old = con.execute("SELECT id FROM reviews WHERE run_hash=? AND engine_sig=? AND item_type=? AND item_ref=?", (run, sig, r["item_type"], r["item_ref"])).fetchone()
                    vals = (r["reviewer"], r["item_key"], json.dumps(r["engine"]), json.dumps(r["versions"]), r["engine_level"], r["engine_confidence"], r["engine_band"], r["verdict"],
                            json.dumps(r["reasons"]), atrest.enc_text(json.dumps(r["excerpts"], ensure_ascii=False)), atrest.enc_text(json.dumps(r["context_before"], ensure_ascii=False)), json.dumps(r["roles"]) if r["roles"] else None)
                    if old is None:
                        cur = con.execute("INSERT INTO reviews (created_at, updated_at, reviewer, item_type, item_key, item_ref, engine, engine_sig, versions, engine_level, engine_confidence, engine_band, "
                                          "verdict, reasons, excerpts, context_before, roles, run_hash) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                          (now, now, r["reviewer"], r["item_type"], r["item_key"], r["item_ref"], vals[2], sig, vals[3], *vals[4:], run))
                        rid = cur.lastrowid
                    else:
                        rid = old["id"]
                        con.execute("UPDATE reviews SET updated_at=?, reviewer=?, item_key=?, engine=?, versions=?, engine_level=?, engine_confidence=?, engine_band=?, verdict=?, reasons=?, excerpts=?, "
                                    "context_before=?, roles=? WHERE id=?", (now, *vals, rid))
                    self._set(con, "reviewer", r["reviewer"])
                saved = _decode(con.execute("SELECT * FROM reviews WHERE id=?", (rid,)).fetchone())
            finally: con.close()
        return saved, old is None

    @_guarded
    def delete(self, rid: int) -> bool:
        with self._lock:
            con = self._open()
            if con is None: return False
            try:
                with con: n = con.execute("DELETE FROM reviews WHERE id=?", (rid,)).rowcount
                return n > 0
            finally: con.close()

    def delete_all(self, keep_exports: bool = False) -> dict:
        """Everything this app keeps: the review file (rows are wiped before the file goes) and, unless asked otherwise, the teaching files made from the reviews. Returns what was removed."""
        with self._lock:
            n = 0; p = db_path()
            if p.exists():
                try:
                    con = self._open(migrate=False)                            # about to be deleted: not screened again first
                    if con is not None:
                        try:
                            n = int(con.execute("SELECT COUNT(*) FROM reviews").fetchone()[0])
                            with con:
                                con.execute("DELETE FROM reviews"); con.execute("DELETE FROM meta")
                            con.execute("VACUUM")
                        finally: con.close()
                except sqlite3.Error:
                    pass                                                       # a broken file is removed all the same
                for suffix in ("", "-journal", "-wal", "-shm"):
                    try: Path(str(p) + suffix).unlink()
                    except FileNotFoundError: pass
                    except OSError: log.error("review file could not be removed")
            folders = 0
            if not keep_exports: folders = remove_exports()
            return {"reviews": n, "exports": folders}


def remove_exports() -> int:
    """Removes the teaching files this app wrote (in folders named like 20261030-134501) and each folder that is empty afterwards, then the exports folder if it is empty. A file of your own that you put in
    one of those folders is never touched, and its folder stays. Returns how many folders went."""
    root = exports_dir(); n = 0
    if not root.is_dir() or root.is_symlink(): return 0
    for d in sorted(root.iterdir()):
        if d.is_dir() and not d.is_symlink() and _EXPORT_DIR.match(d.name):
            for name in EXPORT_FILES:
                f = d / name
                try:
                    if f.is_file() or f.is_symlink(): f.unlink()
                except OSError: log.error("export file could not be removed")
            try: d.rmdir(); n += 1
            except OSError: pass                                                       # something of the person's own is in it: the folder stays
    try: root.rmdir()
    except OSError: pass
    return n


store = ReviewStore()
