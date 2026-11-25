"""The offence record and the Parent ID (plan step 2 of the privacy and offence plan, 2026-11-17). Nothing in the app calls this yet.
The app stores no chat. The only thing it may keep is an offence record, for at most RETENTION_DAYS days. A record holds no text, no name and no original ID: only codes, a day and an anonymous Parent ID.
Parent ID: one anonymous ID per person, the same in every chat. It is a keyed one-way hash (HMAC-SHA256) of the handle with a secret key kept on this computer (a private file, never in the repo). Nothing keeps a map back to the handle.
Limits, plainly: with the key, a person can be re-linked, so a record is personal data about behaviour; without it a short list of handles could be guessed. Losing the key makes old IDs unmatchable. A small group can be re-identified by who talks to whom.
Pure arithmetic apart from the key file: same key and same handle give the same ID."""
from __future__ import annotations
import base64, hashlib, hmac, json, os, re, secrets, unicodedata
from dataclasses import dataclass, fields, asdict
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable, Optional

RETENTION_DAYS = 180                      # a record is gone this many days after its day (the owner wrote "180- days": to confirm)
ID_CHARS = 12                             # base32 letters in a Parent ID: 60 bits
KEY_BYTES = 32
KEY_NAME = "parent_id.key"
_CODE = re.compile(r"^[A-Za-z0-9_.:-]{1,40}$")      # the only shape a code may have: no spaces, so no sentence can be stored in a code field
_PID = re.compile(r"^P-[A-Z2-7]{%d}$" % ID_CHARS)
_CHAT = re.compile(r"^C-[0-9a-f]{12}$")              # exactly what new_chat_id makes: a word or a name cannot sit in a chat ID
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def key_path(home: Optional[Path] = None) -> Path:
    return (home or Path(os.environ.get("PTB_HOME") or (Path.home() / "Library" / "Application Support" / "PTB"))) / KEY_NAME


def load_key(path: Optional[Path] = None, create: bool = True) -> bytes:
    """The secret key. Made once (32 random bytes, mode 600, never followed through a link) when it is missing and `create` is true; never printed or logged."""
    p = Path(path) if path else key_path()
    try:
        data = p.read_bytes()
        if len(data) == KEY_BYTES: return data
        raise ValueError("The Parent ID key file is damaged.")
    except FileNotFoundError:
        if not create: raise
    p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    data = secrets.token_bytes(KEY_BYTES)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as f: f.write(data)
    return data


def _norm(s: str) -> str: return unicodedata.normalize("NFKC", str(s or "")).casefold().strip()


def parent_id(handle: str, key: bytes, platform: str = "") -> str:
    """P-XXXXXXXXXXXX for one person. The same handle on the same platform gives the same ID; case, spacing and look-alike forms are folded first. An empty handle has no ID (ValueError)."""
    h = _norm(handle)
    if not h: raise ValueError("A Parent ID needs a handle.")
    if len(key) < KEY_BYTES: raise ValueError("The Parent ID key is too short.")
    mac = hmac.new(key, (_norm(platform) + "\x1f" + h).encode("utf-8"), hashlib.sha256).digest()
    return "P-" + base64.b32encode(mac).decode("ascii").rstrip("=")[:ID_CHARS]


def new_chat_id() -> str:
    """An anonymous ID for one run, random, tied to nothing in the chat."""
    return "C-" + secrets.token_hex(6)


@dataclass(frozen=True)
class Offence:
    """One stored offence. Every field is a code, a number, a day or a yes/no: there is no field for text."""
    parent_id: str
    day: str                    # YYYY-MM-DD of the offence (not the time)
    expires: str                # YYYY-MM-DD: from this day on the record must not exist
    policy_id: str              # the community policy it broke (or a built-in one)
    policy_version: str         # the version of the policy list that applied
    mark: str                   # the name or code of the mark or pattern
    stage: Optional[int]        # 0 to 4, or None (High Risk has no stage)
    hr: bool                    # a High Risk safety issue
    chat_id: str                # anonymous, see new_chat_id
    confirmed: bool             # a person confirmed it during the run


FIELDS = tuple(f.name for f in fields(Offence))


def _day(s: str) -> date:
    if not isinstance(s, str) or not _DAY.match(s): raise ValueError("A day is written YYYY-MM-DD.")
    return date.fromisoformat(s)


def make(pid: str, day: str, policy_id: str, policy_version: str, mark: str, stage: Optional[int], hr: bool, chat_id: str, confirmed: bool) -> Offence:
    """A checked record. Raises ValueError for anything that is not a code, a day, a stage 0 to 4 or a yes/no, so no sentence can be stored. `expires` is worked out here."""
    d = _day(day)
    rec = Offence(pid, d.isoformat(), (d + timedelta(days=RETENTION_DAYS)).isoformat(), policy_id, policy_version, mark, stage, bool(hr), chat_id, bool(confirmed))
    check(rec); return rec


def check(rec: Offence) -> None:
    if not isinstance(rec.parent_id, str) or not _PID.match(rec.parent_id): raise ValueError("Not a Parent ID.")
    d, e = _day(rec.day), _day(rec.expires)
    if e != d + timedelta(days=RETENTION_DAYS): raise ValueError("The expiry is not the retention period after the day.")
    for name in ("policy_id", "policy_version", "mark"):
        v = getattr(rec, name)
        if not isinstance(v, str) or not _CODE.match(v): raise ValueError(f"{name} must be a short code with no spaces.")       # the shape only: callers must pass codes from the fixed lists of policies and marks, never words taken from a chat
    if not isinstance(rec.chat_id, str) or not _CHAT.match(rec.chat_id): raise ValueError("Not a chat ID (see new_chat_id).")
    if rec.stage is not None and (isinstance(rec.stage, bool) or not isinstance(rec.stage, int) or not 0 <= rec.stage <= 4): raise ValueError("A stage is 0 to 4 or None.")
    if not isinstance(rec.hr, bool) or not isinstance(rec.confirmed, bool): raise ValueError("hr and confirmed are yes/no.")


def to_line(rec: Offence) -> str:
    check(rec); return json.dumps(asdict(rec), separators=(",", ":"), sort_keys=True)


def from_line(line: str) -> Offence:
    """Reads one line back. Extra or missing fields are refused, so a line with a field for text cannot come in."""
    obj = json.loads(line)
    if not isinstance(obj, dict) or set(obj) != set(FIELDS): raise ValueError("A record has exactly these fields: " + ", ".join(FIELDS))
    rec = Offence(**obj); check(rec); return rec


def expired(rec: Offence, today: date) -> bool:
    """True from the expiry day on: a record made on day D is gone by D + RETENTION_DAYS."""
    return today >= _day(rec.expires)


def keep_unexpired(lines: Iterable[str], today: date) -> list[str]:
    """The lines still allowed to exist. A line that cannot be read is dropped, not kept, so a damaged record never outlives its time."""
    out = []
    for ln in lines:
        try: rec = from_line(ln)
        except (ValueError, TypeError): continue
        if not expired(rec, today): out.append(ln)
    return out


def without_person(lines: Iterable[str], pid: str) -> list[str]:
    """Every line except those of one Parent ID (delete by Parent ID)."""
    out = []
    for ln in lines:
        try: rec = from_line(ln)
        except (ValueError, TypeError): continue
        if rec.parent_id != pid: out.append(ln)
    return out
