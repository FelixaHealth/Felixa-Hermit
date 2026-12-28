"""Live Source: a chat program (the Vibecheck bot for Discord, an app, a game server) pushes each message to Radar as it is written. See docs/SOURCE_LIVE_DISCORD.md.

  POST   /api/sources            make a live source; the key is in the answer ONCE (only its SHA-256 is kept)            (the owner's page; behind the access code)
  GET    /api/sources            the live sources: label, channels, counts, people. Never a message.                       (the owner's page)
  DELETE /api/sources/{id}       revoke the key and drop the window                                                       (the owner's page)
  POST   /api/sources/upload     a chat file or a voice file read into a source (main.py reads it; this module keeps the messages, see below)
  GET    /api/sources/{id}/segments, PUT /api/sources/{id}/speakers   the lines of a voice file, and who spoke each (Person A, B, C)
  POST   /api/ingest             one message or a batch, with  Authorization: Bearer <key>                                (the sender; it has no cookie, so the key is its lock)

What is kept, and where:
  - The text of a LIVE message lives ONLY in this program's memory, in a window per source (the last `max_messages`, and nothing older than `max_hours`). A restart empties every window on purpose.
    Nothing of a live message is written to disk and nothing of a message is ever logged.
  - A file a person added (upload, paste, link, voice text) is HELD in memory only, for as long as it is in use (HELD_SECONDS), and nothing new is written to disk. The person's own device keeps the
    copy (GET /api/sources/{id}/copy) and sends it again when it is needed (POST /api/sources/restore). What is held is what is shown: people as Person A, B, C, never the file itself. A file an earlier
    version saved in `<data dir>/added/` is still read, so the device can take its copy, until the person removes it. PTB_KEEP_UPLOADS=1 writes new ones there again.
  - On disk (`<data dir>/live_sources.json`, mode 600) is only the setup of each source: id, label, the SHA-256 of its key, the window size, the time it was made.
  - A sender sends a `person` that it has already made anonymous (a keyed hash). Radar never sees a name or a platform id; it turns each distinct value into Person A, B, C in order of first appearance.
Every body is strict (an unknown field is a 422), every size is capped, a key that is wrong or revoked is 401 with no hint about which, and a sender that is too fast is 429.
"""
from __future__ import annotations

import hashlib, hmac, json, os, re, secrets, threading, time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from . import atrest, parents

FILE_NAME = "live_sources.json"
KEY_PREFIX = "rk_live_"
TEXT_MAX = 2000                  # characters of one message
BATCH_MAX = 100                  # messages in one request
BODY_MAX = 400_000               # bytes of one request
MAX_SOURCES = 50
MAX_UPLOADS = 50
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
MAX_WINDOW = 5000
DEFAULT_WINDOW = 1000
DEFAULT_HOURS = 24
MAX_HOURS = 24 * 7
RATE = 600                       # messages per minute per source
CHANNEL_MAX = 40                 # channels per source
PERSON_MAX = 500                 # people per source window

router = APIRouter()
_lock = threading.RLock()
_sources: dict[str, dict] = {}   # id -> setup (what is on disk)
_windows: dict[str, "Window"] = {}   # id -> messages (memory only)
_loaded_from: Optional[Path] = None
_uploads: dict[str, dict] = {}   # id -> an uploaded source: its messages and what it is (kept on disk too when keeping() says so)
KEPT_MOST = 1000                 # added files kept on the server, all organizations together (the gateway counts each organization's own)
KEPT_ROOM = 200_000_000          # and their bytes: the volume is shared with other records, and they are all read into memory
# A file that is not written to disk is HELD: in memory only, for as long as it is being used. The person's own device keeps the copy and sends it again (POST /api/sources/restore).
HELD_SECONDS = 3600          # dropped this long after it was last used
HELD_MOST = 300                  # held at once, all organizations together: past it the longest unused goes first
HELD_ROOM = 60_000_000           # and the characters of their text
_held: dict[str, float] = {}     # id of a held upload -> when it was last used


def err(status: int, code: str, message: str, **extra) -> JSONResponse:
    return JSONResponse({"code": code, "message": message, **extra}, status_code=status, headers={"Cache-Control": "no-store"})


# ---- setup on disk ---------------------------------------------------------------------------------------------------------------------------------------------------------

def data_dir() -> Path:
    p = (os.getenv("PTB_DATA_DIR") or "").strip()
    return Path(p).expanduser() if p else Path(__file__).resolve().parent.parent.parent / "data"


def _path() -> Path:
    return data_dir() / FILE_NAME


def keeping() -> bool:
    """True when the server is told to keep added files (PTB_KEEP_UPLOADS=1). The hosted server is not: it holds them while they are in use."""
    return os.getenv("PTB_KEEP_UPLOADS") == "1"


def _added() -> Path:
    return data_dir() / "added"


def _keep(uid: str) -> None:
    if not keeping() and not (_added() / (uid + ".json")).exists(): return          # nothing new is written; a file saved before stays right until it is removed
    d = _added(); d.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = d / (uid + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f: f.write(atrest.enc_text(json.dumps(_uploads[uid], ensure_ascii=False)))
    os.replace(tmp, d / (uid + ".json"))


def _read_kept() -> None:
    """Also when nothing new is kept: what was saved before is read, so each person's device can take its copy, and can remove it."""
    got = []
    for p in _added().glob("up_*.json"):
        try:
            u = json.loads(atrest.dec_text(p.read_text("utf-8")))
            if isinstance(u["messages"], list) and isinstance(u["label"], str): got.append((u["created_at"], p.stem, u))
        except (OSError, ValueError, KeyError, TypeError, atrest.Locked): continue          # one damaged file does not take the others with it
    for _, uid, u in sorted(got, key=lambda x: x[:2]): _uploads[uid] = u


def seal_jobs() -> list:
    """Shared files that were saved before storage was encrypted."""
    return [lambda p=p: atrest.seal_file(str(p), text=True) for p in sorted(_added().glob("up_*.json"))]


def _load() -> None:
    """Reads the setup of the sources again when the data folder changed (a test makes a new one)."""
    global _loaded_from
    p = _path()
    if _loaded_from == p: return
    _loaded_from = p; _sources.clear(); _windows.clear(); _uploads.clear(); _held.clear()
    _read_kept()
    try: raw = json.loads(p.read_text("utf-8"))
    except (OSError, ValueError): return
    for s in raw.get("sources", []) if isinstance(raw, dict) else []:
        if isinstance(s, dict) and isinstance(s.get("id"), str) and isinstance(s.get("key_sha256"), str): _sources[s["id"]] = s


def _save() -> None:
    p = _path(); p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = p.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f: json.dump({"sources": list(_sources.values())}, f)
    os.replace(tmp, p)


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def _drop(uid: str) -> None:
    _uploads.pop(uid, None); _held.pop(uid, None)


def _touch(uid: str) -> None:
    if uid in _held: _held[uid] = time.monotonic()


def _trim(new: Optional[str] = None) -> None:
    """Drops held files that are past their time, then the longest unused until they fit. `new` (the one just added) always stays."""
    now = time.monotonic()
    for uid, used in list(_held.items()):
        if uid != new and now - used > HELD_SECONDS: _drop(uid)
    size = {uid: sum(len(m["text"]) for m in _uploads[uid]["messages"]) for uid in _held}
    total = sum(size.values())
    for uid in sorted(_held, key=_held.get):
        if len(_held) <= HELD_MOST and total <= HELD_ROOM: break
        if uid != new: total -= size[uid]; _drop(uid)


def sweep_held() -> None:
    with _lock: _trim()


# ---- the window (memory only) ----------------------------------------------------------------------------------------------------------------------------------------------

def label_of(n: int) -> str:
    """Person A, B, ... Z, AA, AB ... (the same names the rest of Radar uses)."""
    s = ""; n += 1
    while n: n, r = divmod(n - 1, 26); s = chr(65 + r) + s
    return "Person " + s


class Window:
    def __init__(self, max_messages: int, max_hours: int):
        self.max_messages, self.max_hours = max_messages, max_hours
        self.msgs: deque = deque(); self.people: dict[str, str] = {}; self.channels: set[str] = set()
        self.total = 0; self.last_at: Optional[float] = None; self.sent: deque = deque()          # `sent`: arrival times of the last minute (the rate limit)

    def fast(self, n: int, now: float) -> bool:
        while self.sent and now - self.sent[0] > 60: self.sent.popleft()
        return len(self.sent) + n > RATE

    def add(self, who: str, text: str, t: float, channel: str, reply_to: Optional[str], now: float) -> bool:
        if who not in self.people:
            if len(self.people) >= PERSON_MAX: return False
            self.people[who] = label_of(len(self.people))
        if channel not in self.channels and len(self.channels) >= CHANNEL_MAX: return False
        if t < now - self.max_hours * 3600: return False                      # older than the window: not kept
        self.channels.add(channel)
        self.msgs.append({"who": self.people[who], "text": text, "t": t, "channel": channel, "reply_to": reply_to})
        while len(self.msgs) > self.max_messages: self.msgs.popleft()
        self.total += 1; self.last_at = now; self.sent.append(now)
        return True

    def prune(self, now: float) -> None:
        cut = now - self.max_hours * 3600
        if any(m["t"] < cut for m in self.msgs): self.msgs = deque(m for m in self.msgs if m["t"] >= cut)          # (messages arrive in any order, so the whole window is looked at)


def snapshot(source_id: str, channel: Optional[str] = None) -> list[dict]:
    """The messages of a window as the analysis reads them ({who, text, t}, plus channel and reply_to), oldest first. For the code that analyses a live source; never sent out of the program by this module."""
    with _lock:
        _load()
        u = _uploads.get(source_id)
        if u is not None:
            _touch(source_id)
            if u["status"] != "Ready": return []
            ms = [dict(m) for m in u["messages"] if channel is None or m.get("channel") == channel]
            return sorted(ms, key=lambda m: m["t"]) if all(m["t"] is not None for m in ms) else ms
        w = _windows.get(source_id)
        if w is None: return []
        w.prune(time.time())
        return [dict(m) for m in sorted(w.msgs, key=lambda m: m["t"]) if channel is None or m["channel"] == channel]


def exists(source_id: str) -> bool:
    with _lock:
        _load(); return source_id in _sources or source_id in _uploads


def clear() -> None:
    """Forgets everything in memory (a test, or the end of the program)."""
    with _lock: _sources.clear(); _windows.clear(); _uploads.clear(); _held.clear()
    global _loaded_from
    _loaded_from = None


# ---- bodies ----------------------------------------------------------------------------------------------------------------------------------------------------------------

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class SourceIn(Strict):
    label: str = Field(min_length=1, max_length=60)
    max_messages: int = Field(DEFAULT_WINDOW, ge=10, le=MAX_WINDOW)
    max_hours: int = Field(DEFAULT_HOURS, ge=1, le=MAX_HOURS)
    kind: Literal["api", "discord"] = "api"

    @field_validator("label")
    @classmethod
    def _label(cls, v):
        v = v.strip()
        if not v: raise ValueError("label")
        return v


_CHANNEL = re.compile(r"^[A-Za-z0-9_\- ]{1,40}$")


class MessageIn(Strict):
    channel: str = Field(max_length=40)
    person: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=TEXT_MAX)
    sent_at: str = Field(max_length=40)
    reply_to: Optional[str] = Field(None, max_length=64)

    @field_validator("channel")
    @classmethod
    def _channel(cls, v):
        if not _CHANNEL.match(v): raise ValueError("channel")
        return v

    @field_validator("text")
    @classmethod
    def _text(cls, v):
        if not v.strip(): raise ValueError("text")
        return v


class IngestIn(Strict):
    messages: list[MessageIn] = Field(min_length=1, max_length=BATCH_MAX)


def _epoch(s: str) -> Optional[float]:
    try: d = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
    except ValueError: return None
    if d.tzinfo is None: d = d.replace(tzinfo=timezone.utc)
    return d.timestamp()


def _bearer(request: Request) -> Optional[str]:
    h = request.headers.get("authorization", "")
    return h[7:].strip() if h[:7].lower() == "bearer " else None


def _source_of(key: Optional[str]) -> Optional[str]:
    """The id of the source whose key this is. Every stored hash is compared, in constant time, so the time taken does not tell which keys exist."""
    if not key or not key.startswith(KEY_PREFIX) or len(key) > 200: return None
    h = _hash(key); found = None
    for sid, s in _sources.items():
        if hmac.compare_digest(s["key_sha256"], h): found = sid
    return found


# ---- the owner's routes ----------------------------------------------------------------------------------------------------------------------------------------------------

def _public(sid: str) -> dict:
    s = _sources[sid]; w = _windows.get(sid)
    return {"id": sid, "kind": "live", "k": s.get("k", "api"), "label": s["label"], "max_messages": s["max_messages"], "max_hours": s["max_hours"], "created_at": s["created_at"],
            "messages_in_window": len(w.msgs) if w else 0, "people": len(w.people) if w else 0, "channels": sorted(w.channels) if w else [],
            "total_received": w.total if w else 0, "last_message_at": datetime.fromtimestamp(w.last_at, timezone.utc).isoformat() if w and w.last_at else None}


@router.post("/api/sources")
def make_source(body: SourceIn):
    with _lock:
        _load()
        if len(_sources) >= MAX_SOURCES: return err(409, "too_many", "That is as many live sources as Radar keeps. Remove one first.")
        sid = "src_" + secrets.token_hex(6); key = KEY_PREFIX + secrets.token_urlsafe(32)
        _sources[sid] = {"id": sid, "label": body.label, "key_sha256": _hash(key), "max_messages": body.max_messages, "max_hours": body.max_hours,
                         "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "k": body.kind}
        _save()
        return {**_public(sid), "key": key, "key_note": "Shown once. Radar keeps only a fingerprint of it."}


@router.get("/api/sources")
def list_sources():
    with _lock:
        _load(); return {"sources": [_public(sid) for sid in _sources] + [_public_upload(uid) for uid in _uploads]}


@router.delete("/api/sources/{sid}")
def revoke_source(sid: str):
    with _lock:
        _load()
        if sid in _uploads:
            (_added() / (sid + ".json")).unlink(missing_ok=True)          # off the disk first: if that fails, the person is not told it is gone
            _drop(sid); return {"ok": True}
        if sid not in _sources: return err(404, "not_found", "There is no such source.")
        _sources.pop(sid); _windows.pop(sid, None); _save()
        return {"ok": True}


# ---- uploaded sources (a file read once; the file itself is not kept) ------------------------------------------------------------------------------------------------------

def _public_upload(uid: str) -> dict:
    u = _uploads[uid]
    return {"id": uid, "kind": "upload", "k": u["k"], "label": u["label"], "format": u["format"], "messages": len(u["messages"]), "people": len({m["who"] for m in u["messages"]}),
            "first_at": u["first_at"], "last_at": u["last_at"], "relative_times": u["relative"], "incomplete": u["incomplete"], "partial": u["partial"], "status": u["status"], "created_at": u["created_at"]}


def add_upload(label: str, k: str, fmt: str, messages: list[dict], *, relative: bool = False, incomplete: int = 0, partial: bool = False, needs_speakers: bool = False) -> Optional[dict]:
    """Keeps an uploaded chat as a source. People become Person A, B, C in order of first appearance (a name from the file is not kept); a voice file has no speakers yet (`needs_speakers`): its lines wait for
    PUT /api/sources/{id}/speakers. None when there is no room for one more."""
    with _lock:
        _load()
        if keeping() and len(_uploads) >= KEPT_MOST: return None
        names: dict[str, str] = {}; out = []; pid_of = parents.maker(chat=messages); pids: dict[str, str] = {}
        for m in messages:
            if m["who"] not in pids: pids[m["who"]] = "" if needs_speakers else pid_of(m["who"])
            pid = pids[m["who"]]
            who = "Unassigned" if needs_speakers else names.setdefault(m["who"], label_of(len(names)))
            out.append({"who": who, "text": m["text"], "t": m.get("t"), **({"channel": m["channel"]} if m.get("channel") else {}), **({"pid": pid} if pid else {})})
        ts = [m["t"] for m in out if m["t"] is not None]
        iso = lambda t: datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="seconds")
        uid = "up_" + secrets.token_hex(6)
        u = {"k": k, "label": label, "format": fmt, "messages": out, "relative": relative, "incomplete": incomplete, "partial": partial, "status": "Add who spoke" if needs_speakers else "Ready",
                         "first_at": iso(min(ts)) if ts else None, "last_at": iso(max(ts)) if ts else None, "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        if keeping() and sum(p.stat().st_size for p in _added().glob("up_*.json")) + len(json.dumps(u, ensure_ascii=False).encode("utf-8")) > KEPT_ROOM: return None
        _uploads[uid] = u
        try: _keep(uid)
        except OSError: _uploads.pop(uid, None); return None
        except atrest.Locked: _uploads.pop(uid, None); raise          # storage is locked: not shown as added when it was not saved
        if not keeping(): _held[uid] = time.monotonic(); _trim(uid)
        return _public_upload(uid)


class KeptMessage(Strict):
    who: str = Field(max_length=200)
    text: str = Field(max_length=2_000_000)
    t: Optional[float] = None
    channel: Optional[str] = Field(None, max_length=200)
    pid: Optional[str] = Field(None, pattern=parents.PID)          # the writer's Parent ID (parents.py); never the name


class KeptIn(Strict):
    """An added file as the server read it, sent back by the device that kept it."""
    id: str = Field(pattern=r"^up_[0-9a-f]{12}$")
    k: str = Field(max_length=20)
    label: str = Field(max_length=200)
    format: str = Field(max_length=200)
    messages: list[KeptMessage] = Field(min_length=1, max_length=200_000)
    relative: bool = False
    incomplete: int = Field(0, ge=0)
    partial: bool = False
    status: Literal["Ready", "Add who spoke"]
    first_at: Optional[str] = Field(None, max_length=40)
    last_at: Optional[str] = Field(None, max_length=40)
    created_at: str = Field(max_length=40)


@router.get("/api/sources/{sid}/copy")
def copy_upload(sid: str):
    """What was read from an added file, for the person's own device to keep."""
    with _lock:
        _load(); u = _uploads.get(sid)
        if u is None: return err(404, "not_found", "There is no such source.")
        _touch(sid)
        return {**u, "id": sid}


@router.post("/api/sources/restore")
def restore_upload(body: KeptIn):
    """A file the server no longer holds, sent again by the device that kept it. Held in memory only; one that is still here is not replaced."""
    with _lock:
        _load()
        if body.id not in _uploads:
            u = body.model_dump(exclude={"id"})
            for m in u["messages"]:
                if m["channel"] is None: del m["channel"]
                if m["pid"] is None: del m["pid"]
            _uploads[body.id] = u; _held[body.id] = time.monotonic(); _trim(body.id)
        else: _touch(body.id)
        return _public_upload(body.id)


@router.get("/api/sources/{sid}/segments")
def segments(sid: str):
    with _lock:
        _load(); u = _uploads.get(sid)
        if u is None or u["status"] != "Add who spoke": return err(404, "not_found", "There is nothing to mark in that source.")
        _touch(sid)
        return {"segments": [{"n": i + 1, "text": m["text"]} for i, m in enumerate(u["messages"])]}


class SpeakersIn(Strict):
    persons: list[str] = Field(min_length=1, max_length=20000)

    @field_validator("persons")
    @classmethod
    def _letters(cls, v):
        if any(len(x) != 1 or x not in LETTERS for x in v): raise ValueError("persons")
        return v


@router.put("/api/sources/{sid}/speakers")
def speakers(sid: str, body: SpeakersIn):
    with _lock:
        _load(); u = _uploads.get(sid)
        if u is None or u["status"] != "Add who spoke": return err(404, "not_found", "There is nothing to mark in that source.")
        if len(body.persons) != len(u["messages"]): return err(422, "invalid_request", "That did not work. Mark every part.")
        for m, x in zip(u["messages"], body.persons): m["who"] = "Person " + x
        pid_of = parents.maker(create=False, chat=u["messages"])
        for m in u["messages"]: m["pid"] = pid_of(m["who"])
        u["status"] = "Ready"
        _keep(sid); _touch(sid)
        return _public_upload(sid)


# ---- the sender's route ----------------------------------------------------------------------------------------------------------------------------------------------------

@router.post("/api/ingest")
async def ingest(request: Request):
    """One message or a batch. The only lock is the key; nothing from the body is logged or echoed back."""
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > BODY_MAX: return err(413, "too_large", "That is too big.")
    raw = await request.body()
    if len(raw) > BODY_MAX: return err(413, "too_large", "That is too big.")
    with _lock:
        _load(); sid = _source_of(_bearer(request))
    if sid is None: return err(401, "unauthorised", "That key does not work.")
    try:
        data = json.loads(raw)
        body = IngestIn.model_validate(data if isinstance(data, dict) and "messages" in data else {"messages": [data]}) if isinstance(data, dict) else None
    except Exception:
        body = None
    if body is None: return err(422, "invalid_request", "That did not work. Check the message and try again.")
    now = time.time(); stamps = []
    for m in body.messages:
        t = _epoch(m.sent_at)
        if t is None or t > now + 300: return err(422, "invalid_request", "That did not work. Check the message and try again.")
        stamps.append(t)
    with _lock:
        if sid not in _sources: return err(401, "unauthorised", "That key does not work.")              # revoked while this request was read
        s = _sources[sid]; w = _windows.get(sid)
        if w is None: w = _windows[sid] = Window(s["max_messages"], s["max_hours"])
        if w.fast(len(body.messages), now): return err(429, "slow_down", "Too many messages at once. Wait a moment.", retry_after_seconds=10)
        accepted = sum(1 for m, t in zip(body.messages, stamps) if w.add(m.person, m.text, t, m.channel, m.reply_to, now))
        w.prune(now)
        return {"accepted": accepted, "rejected": len(body.messages) - accepted, "messages_in_window": len(w.msgs), "people": len(w.people)}
