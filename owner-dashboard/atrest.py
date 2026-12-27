"""What Felixa keeps on a server's disk (chats, recordings, shared files) is encrypted with a key that is not on that disk: HERMIT_DATA_KEY. AES-256-GCM.

Off until that key is set: everything is written as before. From the first start with a key the disk is sealed, and a mark in the data folder (key.check) remembers it.
Without the right key nothing sealed can be read, and nothing is written in the clear: the calls raise Locked. A lost key cannot be recovered.

At the first start with a key, what is already there is encrypted. The unencrypted originals are copied to before-encryption/ first, and stay there until
HERMIT_DELETE_UNENCRYPTED_BACKUP=1 is set. Each new value is read back and compared before it replaces the old one.

This file exists twice, identically: owner-dashboard/atrest.py and engine/server/ptb_app/atrest.py (the two programs are installed separately). A test compares them."""
from __future__ import annotations

import base64, hashlib, json, logging, os, shutil, sqlite3

MAGIC = b"FXE1"              # first bytes of an encrypted file
TEXT = "fxe1:"               # start of an encrypted text
SHORTEST_KEY = 32
SPARE = 200 * 1024 * 1024    # room that stays free after a backup copy
log = logging.getLogger("felixa.atrest")


class Locked(RuntimeError):
    """The disk is sealed and the key is missing or wrong."""


def _secret() -> str:
    return os.environ.get("HERMIT_DATA_KEY", "").strip()


def _home() -> str:
    return (os.environ.get("HERMIT_DATA") or os.environ.get("PTB_DATA_DIR") or "").strip()


def _mark() -> str:
    return os.path.join(_home(), "key.check") if _home() else ""


def _cipher():
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    return AESGCM(hashlib.sha256(b"felixa-at-rest-1|" + _secret().encode("utf-8")).digest())


def _seal(data: bytes) -> bytes:
    nonce = os.urandom(12)
    return MAGIC + nonce + _cipher().encrypt(nonce, data, MAGIC)


def _open(blob: bytes) -> bytes:
    if not _secret(): raise Locked("no key")
    try: return _cipher().decrypt(blob[4:16], blob[16:], MAGIC)
    except Exception as e: raise Locked(type(e).__name__) from None


def state() -> str:
    """"off" (no key, never sealed), "on", "locked" (sealed, and the key is missing or wrong) or "short" (a key too short to use, never sealed)."""
    mark, secret = _mark(), _secret()
    sealed = bool(mark) and os.path.exists(mark)
    if not secret: return "locked" if sealed else "off"
    if len(secret) < SHORTEST_KEY: return "locked" if sealed else "short"
    try:
        _cipher()
        if sealed:
            with open(mark, "rb") as f: return "on" if _open(f.read()) == b"felixa" else "locked"
        if mark:
            os.makedirs(os.path.dirname(mark), exist_ok=True)
            _replace(mark, _seal(b"felixa"))
        return "on"
    except (Locked, OSError, ImportError):
        return "locked"


def enc_bytes(data: bytes) -> bytes:
    now = state()
    if now == "locked": raise Locked("the key is missing or wrong")
    return _seal(data) if now == "on" else data


def dec_bytes(blob: bytes) -> bytes:
    return _open(blob) if blob.startswith(MAGIC) else blob


def enc_text(text: str) -> str:
    out = enc_bytes(text.encode("utf-8"))
    return TEXT + base64.b64encode(out).decode("ascii") if out.startswith(MAGIC) else text


def dec_text(text: str) -> str:
    if not isinstance(text, str) or not text.startswith(TEXT): return text
    try: blob = base64.b64decode(text[len(TEXT):], validate=True)
    except ValueError: raise Locked("damaged") from None
    return _open(blob).decode("utf-8")


# ---- encrypting what was already there ------------------------------------------------------------------------------------------------------------------------

def backup_dir() -> str:
    return os.path.join(_home(), "before-encryption") if _home() else ""


def _replace(path: str, data: bytes) -> None:
    tmp = f"{path}.{os.getpid()}.sealing"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)


def _backup_to(path: str) -> str:
    """Where the unencrypted copy of `path` goes, or "" when it is there already. Raises when there is no room for it."""
    home, root = _home(), backup_dir()
    if not root: raise OSError("no data folder for the backup")
    inside = os.path.relpath(os.path.abspath(path), os.path.abspath(home))
    dest = os.path.join(root, os.path.basename(path) if inside.startswith("..") else inside)
    if os.path.exists(dest): return ""
    if shutil.disk_usage(home).free - os.path.getsize(path) < SPARE: raise OSError("no room for the backup")
    os.makedirs(os.path.dirname(dest), mode=0o700, exist_ok=True)
    return dest


def seal_file(path: str, text: bool = False) -> bool:
    """Encrypts one file in place. False when it was encrypted already."""
    with open(path, "rb") as f: data = f.read()
    if data.startswith(TEXT.encode() if text else MAGIC): return False
    dest = _backup_to(path)
    if dest: _replace(dest, data)
    new = enc_text(data.decode("utf-8")).encode("ascii") if text else enc_bytes(data)
    if (dec_text(new.decode("ascii")).encode("utf-8") if text else dec_bytes(new)) != data: raise RuntimeError("the encrypted copy does not match")
    _replace(path, new)
    return True


def seal_rows(path: str, table: str, key: str, columns: tuple) -> int:
    """Encrypts text columns of one table (names are the program's own, never a visitor's). Returns how many rows changed."""
    if not os.path.isfile(path): return 0
    con = sqlite3.connect(path, timeout=30)
    try:
        if not con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone(): return 0
        todo = []
        for row in con.execute(f"SELECT {key}, {', '.join(columns)} FROM {table}").fetchall():
            new = {c: v for c, v in zip(columns, row[1:]) if isinstance(v, str) and v not in ("", "[]") and not v.startswith(TEXT)}
            if new: todo.append((row[0], new))
        if todo:
            dest = _backup_to(path)
            if dest:
                copy = sqlite3.connect(dest)
                try: con.backup(copy)
                finally: copy.close()
                os.chmod(dest, 0o600)
            con.execute("PRAGMA secure_delete=ON")
            with con:
                for ident, values in todo:
                    for column, value in values.items():
                        sealed = enc_text(value)
                        if dec_text(sealed) != value: raise RuntimeError("the encrypted copy does not match")
                        con.execute(f"UPDATE {table} SET {column}=? WHERE {key}=?", (sealed, ident))
        con.execute("VACUUM")                                    # what was deleted or replaced earlier must not stay readable in the file's free pages
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        return len(todo)
    finally:
        con.close()


def seal_all(name: str, jobs: list) -> None:
    """Runs the program's conversion jobs at start, when sealing is on. A job that fails leaves its item as it was, is logged and is counted; it never stops the start."""
    now = state()
    if now != "off": log.warning("storage encryption: %s", {"on": "on", "locked": "LOCKED, the key is missing or wrong", "short": "off, the key is too short"}[now])
    if now != "on": return
    done = failed = 0
    for job in jobs:
        try: done += int(job() or 0)
        except Exception as e:
            failed += 1
            log.error("not encrypted: %s", type(e).__name__)
    log.warning("storage encryption (%s): %d encrypted now, %d could not be", name, done, failed)
    try: _replace(os.path.join(_home(), f"sealed-{name}.json"), json.dumps({"failed": failed}).encode())
    except OSError: pass


def report() -> dict:
    """For the health check: nothing while sealing is off."""
    now = state()
    if now == "off": return {}
    out = {"storage": {"on": "encrypted", "locked": "locked", "short": "key too short"}[now]}
    left = 0
    for name in ("master", "engine"):
        try:
            with open(os.path.join(_home(), f"sealed-{name}.json"), "rb") as f: left += int(json.load(f).get("failed", 0))
        except (OSError, ValueError, AttributeError): pass
    if left: out["not_encrypted"] = left
    return out


def drop_backup() -> None:
    """Removes the unencrypted copies, only when asked for by name and only while sealing is on."""
    if os.environ.get("HERMIT_DELETE_UNENCRYPTED_BACKUP", "").strip() == "1" and state() == "on" and backup_dir() and os.path.isdir(backup_dir()):
        shutil.rmtree(backup_dir())
        log.warning("the unencrypted backup copies were deleted, as asked")
