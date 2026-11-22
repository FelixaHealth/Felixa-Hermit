"""The API for reading pictures: `POST /api/ocr` (pictures or one PDF -> a draft of the chat), `GET /api/ocr/{id}/status`, `POST /api/ocr/{id}/confirm` (the checked draft -> the normal upload answer) and `DELETE /api/ocr/{id}`.
Mounted with one line in main.py: `app.include_router(ocr_routes.make_router(register))`, where `register` is the upload reader of main.py (so a chat read from pictures goes through the same parser, the same duplicate and
pasted-text handling and the same hand-off screen as any other chat).

Pictures are read on this computer with Apple's Vision framework (see `ocr.py`) and are never kept: each file is read, its text boxes are laid out as a chat (`ocr_layout.py`) and the bytes are dropped. The draft
(text and boxes, no picture) is held in memory for 60 minutes, or until `DELETE /api/ocr/{id}`. No text is logged and none is put in an error."""
from __future__ import annotations
import csv, io, logging, math, re, secrets, threading
from datetime import date
from typing import Callable, Literal, Optional

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from . import config, file_messages as M, limits, ocr, ocr_layout, parsing, store as _store_module, transcribe

log = logging.getLogger("ptb")

# The form reader keeps an uploaded file in memory only up to 1 MB and then writes it to a (nameless) temporary file. A picture must not go to the disk, and nothing else the app is sent may either: limits.py
# switches the spooling to a file off for every upload of the app (`spool_max_size` 0). What a request may carry is counted by main.SizeLimit (limits.body_cap: the memory share of a picture, no count of files).
MAX_SESSIONS = 6
FILE_FIELDS = ("files", "files[]", "file")
_slots = threading.BoundedSemaphore(2)                              # at most two readings at the same time

M_NOT_FOUND = "That reading is gone. Please add the pictures again."
M_NOT_READY = "The pictures are still being read. Please wait a moment."
M_NAMES = "Write a short name for each person: letters, up to 40 characters, and no colon."
M_SAME = "The two names must be different."
M_NEED_NAMES = "Write who is on the left and who is on the right."
M_NEED_SIDES = "Some messages have no side yet. Choose left or right for each one, or delete it."
M_NOTHING = "No messages are left to read. Keep at least one."
M_BAD_BODY = "That did not work. Check your choices and try again."
NOTE_PICTURES = "Felixa read this chat from pictures on this computer. Some words may still be wrong."
NOTE_NO_DATES = "Felixa saw times in the pictures but no dates, so it cannot use the times."
M_PICTURE_NO_READER = "This is a picture, and pictures cannot be read on this computer. Save the chat as a text file, or copy and paste the text."


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class MessageEdit(Strict):
    n: int = Field(ge=1)                                              # (no most: a draft has as many messages as the pictures have)
    side: Optional[Literal["left", "right", "unknown"]] = None
    text: Optional[str] = Field(None, max_length=ocr_layout.MAX_MESSAGE_CHARS)
    who: Optional[str] = Field(None, max_length=60)
    delete: Optional[bool] = None


class ConfirmIn(Strict):
    left_name: Optional[str] = Field(None, max_length=80)
    right_name: Optional[str] = Field(None, max_length=80)
    messages: Optional[list[MessageEdit]] = None                      # every message of the draft comes back, however many there are
    swap: Optional[bool] = None


def _err(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"code": code, "message": message}, status_code=status)


def _ocr_err(e: ocr.OcrError) -> JSONResponse:
    return _err(e.status, e.code, e.message)


# ---- sessions: what is held between the reading and "Looks right, continue" ---------------------------------------------------------------------------------------------------------------

def _clock() -> float:
    """The clock of the store: it keeps counting while the computer sleeps (time.monotonic() does not on a Mac), so "forgotten after N minutes" is true for a picture session too."""
    return _store_module.now()


class Session:
    def __init__(self, sid: str, clock: Callable[[], float] | None = None):
        self.id = sid; self.clock = clock or _clock; self.created = self.clock(); self.touched = self.created; self.state = "running"; self.cancel = threading.Event()
        self.progress = {"stage": "reading", "message": ocr.READING_NOTE, "done": 0, "total": 1, "percent": 5, "first_time": False}
        self.result: dict | None = None; self.error: dict | None = None; self.files: list[dict] = []; self.draft: list[dict] = []; self.summary: dict = {}


class Sessions:
    def __init__(self, clock: Callable[[], float] | None = None):
        self._lock = threading.RLock(); self._d: dict[str, Session] = {}; self._clock = clock or _clock

    def _purge(self) -> None:
        now = self._clock()
        for k in [k for k, s in self._d.items() if now - max(s.created, s.touched if s.state == "running" else 0.0) > config.EXPIRY_SECONDS]: self._d.pop(k).cancel.set()          # (a reading that is going on counts its hour from the last page it finished, so a long one is not dropped half way)

    def sweep(self) -> int:
        """Drops the sessions that have expired, now: what every `add` and `get` does first, done under the lock for the housekeeping timer (main._sweep_pictures), so that a draft nobody asks about again is not kept in memory
        for longer than the page says. Returns how many were dropped."""
        with self._lock:
            before = len(self._d); self._purge(); return before - len(self._d)

    def add(self, sid: str | None = None) -> Session | None:
        with self._lock:
            self._purge(); sid = sid or secrets.token_urlsafe(12)
            if sid in self._d: return None
            s = Session(sid, self._clock); self._d[sid] = s
            while len(self._d) > MAX_SESSIONS: self._d.pop(min(self._d, key=lambda k: self._d[k].created)).cancel.set()
            return s

    def get(self, sid: str) -> Session | None:
        with self._lock: self._purge(); return self._d.get(sid)

    def drop(self, sid: str) -> None:
        with self._lock:
            s = self._d.pop(sid, None)
            if s: s.cancel.set(); s.draft = []; s.result = None

    def counts(self) -> int:
        with self._lock: return len(self._d)


sessions = Sessions()


def _answer(s: Session) -> dict:
    """What the page gets for a finished reading (the POST answer, and `result` of the status)."""
    return s.result or {}


def _set_progress(s: Session, stage: str, message: str, done: int, total: int, first_time: bool = False) -> None:
    total = max(1, int(total)); done = max(0, min(int(done), total))
    pct = {"preparing": 2, "arranging": 94, "done": 100}.get(stage, int(5 + 88 * done / total))
    s.progress = {"stage": stage, "message": message, "done": done, "total": total, "percent": min(100, pct), "first_time": first_time}
    s.touched = s.clock()


def _work(s: Session, files: list[tuple[str, Callable[[], bytes]]]) -> dict:
    """Read the files, lay the text out as a chat, and keep the draft in the session. Raises `ocr.OcrError`."""
    first = {"time": False}

    def progress(stage, message, done, total):
        if stage == "preparing": first["time"] = True
        _set_progress(s, stage, message, done, total, first["time"] and stage == "preparing")
    with _slots:
        got = ocr.read_all(files, progress=progress, cancel=s.cancel)
    _set_progress(s, "arranging", ocr.ARRANGING_NOTE, 1, 1)
    built = ocr_layout.build(got["pages"], today=date.today())
    s.files = got["files"]; s.draft = built["messages"]; s.summary = built["summary"]
    s.result = {"ocr_id": s.id, "pages": len(got["pages"]), "files": got["files"], "draft": built["messages"], "summary": built["summary"], "suggested_names": built["suggested_names"]}
    _set_progress(s, "done", "Done.", 1, 1)
    log.info("ocr draft messages=%d to_check=%d overlaps=%d layout=%s", built["summary"]["messages"], built["summary"]["to_check"], built["summary"]["overlaps_removed"], built["summary"]["layout"])
    return s.result


# ---- the confirmed draft becomes the text of a chat --------------------------------------------------------------------------------------------------------------------------------------

def clean_name(v: str | None) -> str | None:
    """A name for a speaker: one to five words, at most 40 characters, no colon or brackets at the start. None when it is blank. Raises ValueError when it cannot be a name."""
    if v is None: return None
    n = " ".join(re.sub(r"[\x00-\x1f\x7f]", " ", v).split())
    if not n: return None
    if ":" in n or n[0] in "[<>" or not parsing.plausible_speaker(n): raise ValueError("name")
    return n


def edited_messages(draft: list[dict], body: ConfirmIn, left: str | None, right: str | None) -> tuple[list[dict] | None, str | None]:
    """(the final messages [{who, text, t}], None) or (None, the code of what is missing). Edits are keyed by the draft number `n`; a message that is not in `messages` stays as drafted; `swap` turns every side around."""
    by_n = {e.n: e for e in (body.messages or [])}; out = []; flip = {"left": "right", "right": "left", "unknown": "unknown"}
    for m in draft:
        e = by_n.get(m["n"])
        if e is not None and e.delete: continue
        side = (e.side if e is not None and e.side else m["side"])
        if body.swap: side = flip[side]
        text = e.text if e is not None and e.text is not None else m["text"]
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text.replace("\r\n", "\n").replace("\r", "\n")).strip()
        if not text: continue
        who = e.who if e is not None and e.who is not None else m["who"]
        try: who = clean_name(who) if who else None
        except ValueError: who = None
        name = who or (left if side == "left" else right if side == "right" else None)
        if who is None and side == "unknown": return None, "sides_needed"
        if not name: return None, "names_needed"
        out.append({"who": name, "text": text, "t": m["t"]})
    return (out, None) if out else (None, "nothing_left")


def to_csv(msgs: list[dict]) -> bytes:
    """The checked chat as a table the reader of CSV files takes as it is (who wrote it, the text, and the time when the date is known). A table, because a line "Name: text" cannot hold a text that has
    line breaks or colons without being misread."""
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n"); w.writerow(["Speaker", "Text", "Time"])
    for m in msgs:
        t = m["t"] if m["t"] and "T" in m["t"] else ""
        w.writerow([m["who"], m["text"], t.replace("T", " ")])
    return buf.getvalue().encode("utf-8")


def display_name(files: list[dict]) -> str:
    if len(files) == 1:
        base = files[0]["name"]
        for _ in range(2): base = re.sub(r"\.(csv|pdf|png|jpe?g|heic|heif|tiff?|gif|bmp|webp|txt)$", "", base, flags=re.I)
        return (base[:90] or "Pictures") + " (pictures).csv"
    return f"Pictures ({len(files)}).csv"


# ---- the router ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

_prepare = {"thread": None}


def make_router(register: Callable) -> APIRouter:
    router = APIRouter()

    @router.post("/api/ocr/prepare")
    def prepare():
        """Get the text reader ready in the background (the first time takes up to a minute), so that it is ready when the person presses the button. Safe to call again and again."""
        s = ocr.status()
        if not s["available"]: return {"available": False, "ready": False, "preparing": False, "reason": s.get("reason")}
        t = _prepare["thread"]
        if not s.get("ready") and not (t and t.is_alive()):
            def go():
                try: ocr.prepare()
                except ocr.OcrError: pass
                except Exception as e: log.error("ocr prepare failed: %s", type(e).__name__)
            _prepare["thread"] = t = threading.Thread(target=go, daemon=True, name="ptb-ocr-prepare"); t.start()
        s = ocr.status()
        return {"available": True, "ready": bool(s.get("ready")), "preparing": bool(t and t.is_alive() and not s.get("ready"))}

    @router.get("/api/ocr/prepare")
    def prepare_state():
        s = ocr.status(); t = _prepare["thread"]
        out = {"available": bool(s["available"]), "ready": bool(s.get("ready")), "preparing": bool(t and t.is_alive() and not s.get("ready"))}
        if not s["available"]: out["reason"] = s.get("reason")
        return out

    @router.post("/api/ocr")
    async def read_pictures(request: Request):
        st = ocr.status()
        if not st["available"]: return _ocr_err(ocr.Unavailable(st.get("reason") or ocr.M_NOT_MAC))
        try:
            form = await request.form(max_files=math.inf, max_fields=6, max_part_size=4096)          # no limit on the number of files
        except Exception:
            return _err(422, "invalid_request", M_BAD_BODY)
        items = [v for k, v in form.multi_items() if k in FILE_FIELDS and hasattr(v, "read")]
        sid = form.get("ocr_id"); sid = sid if isinstance(sid, str) and re.fullmatch(r"[A-Za-z0-9_-]{8,64}", sid) else None
        if not items: return _ocr_err(ocr.NotAPicture(ocr.M_NOTHING_SENT))
        names = []; getters: list[tuple[str, Callable[[], bytes]]] = []
        for f in items:
            size = getattr(f, "size", None)
            if size is not None and size > limits.media_budget(): return _ocr_err(ocr.TooBig())
            head = await f.read(8192); await f.seek(0)
            if ocr.kind_of(head) == "other": return _ocr_err(ocr.NotAPicture())
            name = (getattr(f, "filename", "") or "picture").replace("\\", "/").split("/")[-1][:120]; names.append(name)
            getters.append((name, (lambda fh=f.file: (fh.seek(0), fh.read())[1])))
        s = sessions.add(sid)
        if s is None: return _err(409, "ocr_id_in_use", M_BAD_BODY)
        try:
            result = await run_in_threadpool(_work, s, getters)
        except ocr.Cancelled:
            sessions.drop(s.id); return _ocr_err(ocr.Cancelled())
        except ocr.OcrError as e:
            s.state = "error"; s.error = {"code": e.code, "message": e.message}; log.info("ocr refused code=%s", e.code); return _ocr_err(e)
        except Exception as e:
            s.state = "error"; s.error = {"code": "ocr_failed", "message": ocr.M_FAILED}; log.error("ocr failed: %s", type(e).__name__); return _ocr_err(ocr.OcrError())
        s.state = "done"
        return result

    @router.get("/api/ocr/{ocr_id}/status")
    def status(ocr_id: str):
        s = sessions.get(ocr_id)
        if s is None: return _err(404, "ocr_not_found", M_NOT_FOUND)
        out = {"ocr_id": s.id, "state": s.state, "progress": dict(s.progress)}
        if s.state == "error": out["error"] = s.error
        if s.state == "done": out["result"] = _answer(s)
        return out

    @router.delete("/api/ocr/{ocr_id}")
    def forget(ocr_id: str):
        sessions.drop(ocr_id); return {"ok": True}

    @router.post("/api/ocr/{ocr_id}/confirm")
    async def confirm(ocr_id: str, body: ConfirmIn):
        s = sessions.get(ocr_id)
        if s is None: return _err(404, "ocr_not_found", M_NOT_FOUND)
        if s.state != "done": return _err(409, "ocr_not_ready", M_NOT_READY)
        try: left, right = clean_name(body.left_name), clean_name(body.right_name)
        except ValueError: return _err(422, "invalid_names", M_NAMES)
        if left and right and left.casefold() == right.casefold(): return _err(422, "same_names", M_SAME)
        msgs, missing = edited_messages(s.draft, body, left, right)
        if msgs is None:
            return {"names_needed": _err(422, "names_needed", M_NEED_NAMES), "sides_needed": _err(422, "sides_needed", M_NEED_SIDES), "nothing_left": _err(422, "nothing_left", M_NOTHING)}[missing]
        raw = to_csv(msgs); name = display_name(s.files)
        done = await run_in_threadpool(register, name, raw, False)
        if isinstance(done, dict):
            notes = [NOTE_PICTURES]
            if s.summary.get("times") in ("time_of_day", "mixed") and not any(m["t"] and "T" in m["t"] for m in msgs): notes.append(NOTE_NO_DATES)
            said_it = NOTE_NO_DATES in notes                                                  # "saw times but no dates" says it better than the parser's "found no times": say it once
            done["warnings"] = notes + [w for w in done.get("warnings", []) if w not in notes and not (said_it and w == M.NO_TIMES)]
            log.info("ocr confirmed messages=%d", len(msgs))
        return done

    return router


# ---- what main.py asks for -------------------------------------------------------------------------------------------------------------------------------------------------------------------

def options_block() -> dict:
    return ocr.options_block()


def refusal(e: parsing.Unreadable, raw: bytes, pasted: bool) -> JSONResponse:
    """The 422 for an upload that cannot be read as text: {code, message}. A picture, and a PDF made of pictures, carry `offer: "ocr"` when this computer can read them, so the page can offer "Read the pictures on this
    computer" (and the message says that, not the old "Felixa cannot read pictures"). When this computer cannot, there is no offer and the message says what to do instead."""
    msg = str(e); body = {"code": e.code, "message": msg}
    if getattr(e, "offer", None) == "ocr":
        if ocr.available():
            body["offer"] = "ocr"
            if msg == M.NO_TEXT_PDF: body["message"] = M.OFFER_PDF
            elif msg == M.NO_TEXT_PDF_GARBLED: body["message"] = M.OFFER_PDF_GARBLED
            elif e.code == "unreadable" and e.pictures: body["message"] = f"{M.NOT_A_CHAT} {M.pictures_in_pdf_offer(e.pictures, e.pages)}"
        elif e.code == "is_a_picture": body["message"] = M_PICTURE_NO_READER
    elif getattr(e, "offer", None) == "transcribe" and transcribe.status()["available"]: body["offer"] = "transcribe"          # a sound or a video that reached the server: the page offers "Turn the speech into text"
    return JSONResponse(body, status_code=422)
