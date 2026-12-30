"""Parent IDs in use: the ID of each writer, made when a chat is added, and the records a person confirms.

A Parent ID is `offence_record.parent_id` of the name the messages were written under: the same person gets the same ID in every chat of one organization, and a
different organization gets another. The name is read once, where the chat is added (`ingest.add_upload` replaces it with Person A, B, C), and is never kept.
A writer the chat gives only as a label (Person A, Speaker 1, You) gets a one-chat ID, T-XXXXXXXXXXXX: made from the label and the chat's opening messages, so it
holds that person together inside one chat and never links two chats.

The key comes from HERMIT_DATA_KEY when storage is encrypted (nothing new to keep or to lose), else from the private key file of `offence_record.load_key`.
That file is made only when a chat is added as a source; reading an uploaded chat for analysis never writes anything.

A record is made only when a person confirms a "breaks policy" finding. The server seals it (AES-256-GCM, the storage key) and hands it back: it is kept on
that person's device, in their backup, and nowhere here. To show the records the device sends the sealed ones back and the server opens them for that
organization only. A record holds the Parent ID, the day, the policy code, the kind of behaviour and the day it was confirmed: no name and no words. It is gone
`offence_record.RETENTION_DAYS` days after it was confirmed.

Limits, plainly: this is pseudonymisation, not anonymisation. With the key a guessed name can be tested against an ID. A person who changes their name gets a new
ID, and two people who write under one name share it. Where the storage key is not set (a copy run for one person) a sealed record is not encrypted."""
from __future__ import annotations
import base64, contextvars, hashlib, hmac, json, os, re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from . import atrest, offence_record as OR

ORG: contextvars.ContextVar[str] = contextvars.ContextVar("hermit_org", default="")          # set from the gateway's X-Hermit-Org header for each request
PID = r"^[PT]-[A-Z2-7]{%d}$" % OR.ID_CHARS
# A label an app or an export puts in place of a name. It stands for a different person in every chat, so it never gets a Parent ID.
NOT_A_NAME = re.compile(r"^(?:p ?\d+|p [a-z]|person [a-z]+|speaker(?: ?\d+)?|zzspk\d+|you|me|unknown|unassigned|member|someone|deleted user|deleted account)$")
# The labels that mean one person throughout a chat. The others (unknown, member, a deleted account ...) may cover several people and get no ID at all.
ONE_PERSON = re.compile(r"^(?:p ?\d+|p [a-z]|person [a-z]+|speaker ?\d+|zzspk\d+|you|me)$")
OPENING = 5          # the messages that tell one chat from another; a chat that grows keeps them, and so keeps its IDs
router = APIRouter()


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _key(create: bool) -> bytes:
    if atrest.state() == "on": return hmac.new(os.environ["HERMIT_DATA_KEY"].strip().encode("utf-8"), b"parent-id\x1f" + ORG.get().encode("utf-8"), hashlib.sha256).digest()
    if atrest.state() == "locked": raise atrest.Locked("the key is missing or wrong")
    data = (os.environ.get("PTB_DATA_DIR") or "").strip()
    return OR.load_key(Path(data) / OR.KEY_NAME if data else None, create=create)


def _code(key: bytes, text: str) -> str:
    return base64.b32encode(hmac.new(key, text.encode("utf-8"), hashlib.sha256).digest()).decode("ascii").rstrip("=")[:OR.ID_CHARS]


def _chat_key(messages) -> bytes:
    opening = "\x1e".join("\x1f".join((str(m.get("t")), OR._norm(m.get("who")), OR._norm(m.get("text")))) for m in messages[:OPENING])
    return hashlib.sha256(b"one-chat\x1f" + ORG.get().encode("utf-8") + b"\x1f" + opening.encode("utf-8")).digest()


def maker(create: bool = True, chat: Optional[list] = None) -> Callable[[object], str]:
    """name -> 'P-XXXXXXXXXXXX'. With `chat` (its messages), a label that stands for one person there -> 'T-XXXXXXXXXXXX'. Anything else -> ''. The key is read once for a whole file."""
    try: key = _key(create)
    except (OSError, ValueError, atrest.Locked): key = None          # no key: the chat is still read, its named writers simply have no ID
    chat_key = _chat_key(chat) if chat else None

    def make(name) -> str:
        h = OR._norm(name).lstrip("@")
        if chat_key and ONE_PERSON.match(h): return "T-" + _code(chat_key, h)
        return "" if not h or not key or NOT_A_NAME.match(h) else OR.parent_id(h, key)

    return make


def of_messages(messages) -> dict:
    """{message number: [ID, day or '', reference]} for the messages whose writer has one. `m["pid"]` (made when the chat was added) wins over the name."""
    make, key, out = None, None, {}
    for m in messages:
        pid = m.get("pid")
        if not pid:
            make = make or maker(create=False, chat=messages); pid = make(m.get("who"))
        if not pid: continue
        t = m.get("t")
        try: day = datetime.fromtimestamp(t, timezone.utc).date().isoformat() if t is not None and t > 86400 * 366 else ""          # a time counted from the start of a file is not a date
        except (OverflowError, OSError, ValueError): day = ""
        try: key = key or _key(create=False)
        except (OSError, ValueError, atrest.Locked):
            if not pid.startswith("T-"): continue
        out[m["n"]] = [pid, day, _code(key or pid.encode("utf-8"), "\x1f".join((pid, day, OR._norm(m.get("text")))))]
    return out


def writers(messages, read, people: dict) -> dict:
    """For the pages that count by person (result["writers"]). `read`: which messages this run read, as runs of their numbers, so a run of part of a chat counts only
    that part. `ids`: {writer's label: Parent ID}; a label whose messages carry two IDs gets none, so a record is never shown under the wrong person."""
    runs: list[list[int]] = []
    for n in sorted(m["n"] for m in read):
        if runs and n == runs[-1][1] + 1: runs[-1][1] = n
        else: runs.append([n, n])
    ids: dict[str, set] = {}
    for m in messages:
        got = people.get(m.get("n"))
        if got: ids.setdefault(m["who"], set()).add(got[0])
    return {"read": runs, "ids": {who: next(iter(s)) for who, s in ids.items() if len(s) == 1}}


def mark(result: dict, people: dict) -> None:
    """Puts each writer's ID on the findings of the result's `policy` block."""
    for p in (result.get("policy") or {}).get("policies", []):
        for f in p.get("findings", []):
            got = people.get(f.get("n"))
            if got: f["pid"], f["day"], f["ref"] = got


class RecordIn(Strict):
    pid: str = Field(pattern=PID)
    day: str = Field("", pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    policy: str = Field(pattern=r"^[A-Za-z0-9_.:-]{1,40}$")
    kind: str = Field(pattern=r"^[A-Za-z0-9_.:-]{1,40}$")
    ref: str = Field(pattern=r"^[A-Z2-7]{%d}$" % OR.ID_CHARS)


class ReadIn(Strict):
    sealed: list[str] = Field(max_length=5000)


def _today() -> date:
    return datetime.now(timezone.utc).date()


@router.post("/api/parents/record")
def record(body: RecordIn):
    """Seals one confirmed record for the device to keep. Nothing is stored here."""
    made = _today().isoformat()
    rec = {**body.model_dump(), "day": body.day or made, "made": made, "org": ORG.get()}
    try: sealed = atrest.enc_text(json.dumps(rec, sort_keys=True))
    except atrest.Locked: return JSONResponse({"code": "locked", "message": "Records cannot be saved right now."}, status_code=503)
    rec.pop("org")
    return JSONResponse({"sealed": sealed, "record": rec}, headers={"Cache-Control": "no-store"})


@router.post("/api/parents/read")
def read(body: ReadIn):
    """Opens the records a device kept. `i` is the place in the list sent; one that is damaged or another organization's is left out, one past its time says so."""
    out = []
    for i, s in enumerate(body.sealed):
        try:
            rec = json.loads(atrest.dec_text(s))
            if rec.get("org") != ORG.get(): continue
            old = date.fromisoformat(rec["made"]) + timedelta(days=OR.RETENTION_DAYS) <= _today()
        except (ValueError, KeyError, TypeError, AttributeError, atrest.Locked): continue
        out.append({"i": i, "expired": True} if old else {"i": i, **{k: rec.get(k, "") for k in ("pid", "day", "policy", "kind", "ref", "made")}})
    return JSONResponse({"records": out}, headers={"Cache-Control": "no-store"})
