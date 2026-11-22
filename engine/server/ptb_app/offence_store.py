"""The offence store (plan step 4 of the privacy and offence plan, 2026-11-17). Nothing in the app calls this yet.
It keeps only offence records (offence_record.py): no text, no names. One encrypted file for each organization and each month, on Google Drive. The files are encrypted on this computer with a key that never leaves it, so Google keeps data it cannot read.
 - add: the record goes to the Drive file; if Drive cannot be reached it waits in a small local queue (also encrypted, offence records only) and flush sends it later. A record already there is not added twice.
 - expire: records past their day are removed (a file left empty is deleted); a line that cannot be read is removed too.
 - delete_person: every record of one Parent ID is removed.
 - lookup: an admin reads the records of one Parent ID; every lookup, delete and expiry is written to a lookup log first, and if the log cannot be written nothing is read (no lookup without a trace). Log lines are kept LOG_DAYS days (a guess).
Drive keeps old versions of a file that is changed and keeps a deleted file in the trash for a while. So a file is never changed in place: the new file is made, then the old one is deleted for good (the Drive delete call skips the trash), and its old versions go with it. Checked here only against a fake Drive; not yet run against Google.
The encryption needs the `cryptography` package (FernetCipher). It is not in requirements.txt yet. Nothing here falls back to a home-made scheme: with no cipher, nothing is written.
Limits, plainly: the key is the weak point (lost = records unreadable, leaked = readable); one server writing at a time (a lock inside this process, nothing across computers); the files are pseudonymous personal data, not anonymous data."""
from __future__ import annotations
import base64, json, os, re, threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterable, Optional, Protocol

from . import offence_record as OR

LOG_DAYS = 180                                    # how long lookup-log lines are kept (a guess: to confirm)
ROOT_FOLDER, STORE_FOLDER = "Felixa PTB", "Offence records"
_ORG = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
_NAME = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")
_ACTOR = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
_LOG_PREFIX = "lookups__"


class BackendError(Exception):
    """The place the files live could not be reached or did not accept the call. Nothing in the message is data."""


class CipherError(Exception):
    """A file could not be decrypted (wrong key or damaged)."""


class Backend(Protocol):
    def names(self) -> list[str]: ...
    def read(self, name: str) -> Optional[bytes]: ...
    def write(self, name: str, data: bytes) -> None: ...
    def delete(self, name: str) -> None: ...


class Cipher(Protocol):
    def encrypt(self, data: bytes) -> bytes: ...
    def decrypt(self, data: bytes) -> bytes: ...


class FernetCipher:
    """Authenticated encryption (Fernet: AES with a message check) from the `cryptography` package, with a 32-byte key (offence_record.load_key makes one). Raises ImportError when the package is not installed."""
    def __init__(self, key: bytes):
        from cryptography.fernet import Fernet                          # imported here so that the module loads without the package
        if len(key) != 32: raise ValueError("The key must be 32 bytes.")
        self._f = Fernet(base64.urlsafe_b64encode(key))

    def encrypt(self, data: bytes) -> bytes: return self._f.encrypt(data)

    def decrypt(self, data: bytes) -> bytes:
        try: return self._f.decrypt(data)
        except Exception as e: raise CipherError("decrypt") from None


def _check_name(name: str) -> str:
    if not isinstance(name, str) or not _NAME.match(name) or name.startswith("."): raise ValueError("Not a file name this store makes.")
    return name


class MemoryBackend:
    """Files in a dict: for tests."""
    def __init__(self): self.files: dict[str, bytes] = {}
    def names(self) -> list[str]: return sorted(self.files)
    def read(self, name: str) -> Optional[bytes]: return self.files.get(_check_name(name))
    def write(self, name: str, data: bytes) -> None: self.files[_check_name(name)] = bytes(data)
    def delete(self, name: str) -> None: self.files.pop(_check_name(name), None)


class LocalDirBackend:
    """Files in one private folder (mode 700, files mode 600, links not followed): the queue for records that could not go to Drive."""
    def __init__(self, folder: Path): self.dir = Path(folder)
    def _p(self, name: str) -> Path: return self.dir / _check_name(name)
    def names(self) -> list[str]:
        try: return sorted(p.name for p in self.dir.iterdir() if p.is_file() and _NAME.match(p.name) and not p.name.startswith("."))
        except FileNotFoundError: return []
    def read(self, name: str) -> Optional[bytes]:
        try: return self._p(name).read_bytes()
        except FileNotFoundError: return None
    def write(self, name: str, data: bytes) -> None:
        self.dir.mkdir(parents=True, exist_ok=True, mode=0o700); p = self._p(name); tmp = p.with_name(p.name + ".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "wb") as f: f.write(data)
        os.replace(tmp, p)
    def delete(self, name: str) -> None: self._p(name).unlink(missing_ok=True)


class DriveBackend:
    """The folder "Felixa PTB / Offence records" on the person's Google Drive, through the sign-in drive.py already has (scope drive.file: only files this app made). `d` is the drive module; tests pass a fake."""
    def __init__(self, d=None):
        if d is None: from . import drive as d
        self.d = d; self._parent: Optional[str] = None

    def _folder(self) -> str:
        if self._parent is None: self._parent = self.d.folder(STORE_FOLDER, self.d.folder(ROOT_FOLDER))
        return self._parent

    def _call(self, fn, *a, **kw):
        try: return fn(*a, **kw)
        except Exception: raise BackendError("drive") from None                    # DriveError or anything the network does: no detail is passed on

    def _list(self) -> list[dict]:
        out, token = [], None
        while True:
            params = {"q": f"'{self._call(self._folder)}' in parents and trashed=false", "fields": "nextPageToken,files(id,name)", "pageSize": 1000, "spaces": "drive"}
            if token: params["pageToken"] = token
            j = self._call(self.d._api, "GET", f"{self.d.API}/files", params=params)
            out += j.get("files") or []; token = j.get("nextPageToken")
            if not token: return out

    def names(self) -> list[str]: return sorted({f["name"] for f in self._list() if _NAME.match(f.get("name", ""))})

    def read(self, name: str) -> Optional[bytes]:
        _check_name(name); ids = [f["id"] for f in self._list() if f["name"] == name]
        if not ids: return None
        r = self._call(self.d._http, "GET", f"{self.d.API}/files/{ids[0]}", params={"alt": "media"}, headers={"Authorization": f"Bearer {self._call(self.d._access)}"})
        if r.status_code != 200: raise BackendError("drive")
        return bytes(r.content)

    def write(self, name: str, data: bytes) -> None:
        """The new file first, then the old ones are deleted for good: never changed in place (old versions would keep the old records)."""
        _check_name(name); old = [f["id"] for f in self._list() if f["name"] == name]
        self._call(self.d._upload, name, self._call(self._folder), "application/octet-stream", bytes(data))
        for fid in old: self._call(self.d._api, "DELETE", f"{self.d.API}/files/{fid}")

    def delete(self, name: str) -> None:
        _check_name(name)
        for f in self._list():
            if f["name"] == name: self._call(self.d._api, "DELETE", f"{self.d.API}/files/{f['id']}")


def _month(day: str) -> str: return day[:7]
def _fname(org: str, month: str) -> str: return f"{org}__{month}.enc"


class OffenceStore:
    def __init__(self, backend: Backend, cipher: Cipher, queue: Optional[Backend] = None, today: Callable[[], date] = date.today, now: Callable[[], datetime] = lambda: datetime.now(timezone.utc)):
        self.backend, self.cipher, self.queue, self._today, self._now = backend, cipher, queue, today, now; self._lock = threading.RLock()

    # -- files
    def _lines(self, backend: Backend, name: str) -> list[str]:
        raw = backend.read(name)
        if raw is None: return []
        try: lines = [ln for ln in self.cipher.decrypt(raw).decode("utf-8").split("\n") if ln]
        except UnicodeDecodeError: raise CipherError("decrypt") from None
        if lines and not any(_reads(ln) for ln in lines): raise CipherError("unreadable")      # nothing in it reads: a wrong key or a damaged file. Refuse, so that no job ever wipes a file it merely could not read
        return lines

    def _put(self, backend: Backend, name: str, lines: list[str]) -> None:
        if lines: backend.write(name, self.cipher.encrypt(("\n".join(lines) + "\n").encode("utf-8")))
        else: backend.delete(name)

    def _org(self, org: str) -> str:
        if not isinstance(org, str) or not _ORG.match(org) or "__" in org or org.startswith("lookups"): raise ValueError("An organization is a short code with no spaces and no double underscore.")
        return org

    # -- log
    def _log(self, actor: str, action: str, pid: Optional[str], n: int) -> None:
        if not isinstance(actor, str) or not _ACTOR.match(actor): raise ValueError("An actor is a short code with no spaces.")
        at = self._now().astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"); name = f"{_LOG_PREFIX}{at[:7]}.enc"
        line = json.dumps({"actor": actor, "action": action, "pid": pid, "n": int(n), "at": at}, separators=(",", ":"), sort_keys=True)
        try: self._put(self.backend, name, self._lines(self.backend, name) + [line])
        except (BackendError, CipherError): raise BackendError("log") from None

    # -- records
    def _append(self, backend: Backend, org: str, rec: OR.Offence) -> None:
        name = _fname(org, _month(rec.day)); line = OR.to_line(rec); have = self._lines(backend, name)
        if line not in have: self._put(backend, name, have + [line])

    def add(self, org: str, rec: OR.Offence) -> str:
        """"stored" (on Drive) or "queued" (kept locally until flush). Raises BackendError when it cannot even be queued."""
        org = self._org(org); OR.check(rec)
        with self._lock:
            try: self._append(self.backend, org, rec); return "stored"
            except BackendError:
                if self.queue is None: raise
            self._append(self.queue, org, rec); return "queued"

    def flush(self) -> int:
        """Moves what waits in the queue to Drive. Returns how many records were sent; stops at the first failure and leaves the rest queued."""
        sent = 0
        if self.queue is None: return 0
        with self._lock:
            for name in self.queue.names():
                try: lines = self._lines(self.queue, name)
                except CipherError: continue
                try:
                    have = self._lines(self.backend, name); new = [ln for ln in lines if ln not in have]
                    if new: self._put(self.backend, name, have + new)
                    self.queue.delete(name); sent += len(new)
                except BackendError: return sent
        return sent

    def _record_names(self) -> list[str]: return [n for n in self.backend.names() if n.endswith(".enc") and not n.startswith(_LOG_PREFIX) and "__" in n]

    def expire(self, actor: str = "system") -> dict:
        """Removes records past their day and log lines older than LOG_DAYS; deletes a file left empty. Counts only."""
        today = self._today(); removed = files_deleted = 0
        with self._lock:
            names = self._record_names(); self._log(actor, "expire", None, 0)
            for name in names:
                lines = self._lines(self.backend, name); keep = OR.keep_unexpired(lines, today)
                if len(keep) != len(lines):
                    removed += len(lines) - len(keep); self._put(self.backend, name, keep); files_deleted += 0 if keep else 1
            logs_removed = 0; cut = today - timedelta(days=LOG_DAYS)
            for name in [n for n in self.backend.names() if n.startswith(_LOG_PREFIX)]:
                lines = self._lines(self.backend, name); keep = [ln for ln in lines if _log_day(ln) is not None and _log_day(ln) > cut]
                if len(keep) != len(lines): logs_removed += len(lines) - len(keep); self._put(self.backend, name, keep)
        return {"records_removed": removed, "files_deleted": files_deleted, "log_lines_removed": logs_removed}

    def delete_person(self, pid: str, actor: str, org: Optional[str] = None) -> int:
        """Removes every record of one Parent ID (in one organization, or in all). Returns how many."""
        if not isinstance(pid, str) or not OR._PID.match(pid): raise ValueError("Not a Parent ID.")
        gone = 0
        with self._lock:
            names = [n for n in self._record_names() if org is None or n.startswith(self._org(org) + "__")]
            self._log(actor, "delete_person", pid, 0)
            for name in names:
                lines = self._lines(self.backend, name); keep = OR.without_person(lines, pid)
                if len(keep) != len(lines): gone += len(lines) - len(keep); self._put(self.backend, name, keep)
            queued = [n for n in (self.queue.names() if self.queue else []) if org is None or n.startswith(self._org(org) + "__")]
            for name in queued:
                lines = self._lines(self.queue, name); keep = OR.without_person(lines, pid)
                if len(keep) != len(lines): gone += len(lines) - len(keep); self._put(self.queue, name, keep)
        return gone

    def lookup(self, pid: str, actor: str, org: Optional[str] = None) -> list[OR.Offence]:
        """The records of one Parent ID, oldest first. The lookup is logged before anything is read."""
        if not isinstance(pid, str) or not OR._PID.match(pid): raise ValueError("Not a Parent ID.")
        with self._lock:
            names = [n for n in self._record_names() if org is None or n.startswith(self._org(org) + "__")]
            self._log(actor, "lookup", pid, 0)
            out = []
            for name in names:
                for ln in self._lines(self.backend, name):
                    try: r = OR.from_line(ln)
                    except (ValueError, TypeError): continue
                    if r.parent_id == pid: out.append(r)
        return sorted(out, key=lambda r: (r.day, r.mark))


def _reads(line: str) -> bool:
    """A line is a record or a lookup-log line."""
    try: OR.from_line(line); return True
    except (ValueError, TypeError): pass
    try: return isinstance(json.loads(line), dict) and "action" in json.loads(line)
    except ValueError: return False


def _log_day(line: str) -> Optional[date]:
    try: return date.fromisoformat(json.loads(line)["at"][:10])
    except Exception: return None
