"""Live Twitch chat: Felixa Hermit reads the public chat of one channel while it is live, as a guest. No key, no login, no bot to install.

  POST /api/sources/twitch   {"channel": "name"}   starts a reader and makes a live source (kind "twl"); the answer is the source, like GET /api/sources gives it
  DELETE /api/sources/{id}   (ingest.py) stops the reader

How it reads: Twitch offers every public chat as an IRC feed. This module opens a TLS connection to irc.chat.twitch.tv:6697 with a guest name (justinfan<number>), asks for the
message tags, joins one channel and reads. It sends nothing to the chat. It reconnects by itself when the line drops.
What is kept (the same rules as every live source, ingest.py): the text of a message lives only in memory, in a window of the last messages; a restart empties it and ends the reader.
People: the Twitch user id is turned into a keyed hash with a key made at start-up and never saved, then ingest.py names them P1, P2, P3. No name, no id and no platform field is stored.
Only public channels exist for a guest. Twitch can change or close this feed without notice (the same warning as the replay reader in scrape.py).
"""
from __future__ import annotations

import asyncio, hashlib, hmac, random, re, secrets, ssl, time
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, field_validator

from . import ingest

HOST, PORT = "irc.chat.twitch.tv", 6697
CHANNEL = re.compile(r"^[a-z0-9_]{3,25}$")
MAX_READERS = 5
LINE_MAX = 8192
IDLE_SECONDS = 600               # Twitch sends a PING about every five minutes; nothing for ten minutes means the line is dead

router = APIRouter()
_secret = secrets.token_bytes(32)          # anonymises the user ids; new at every start, never written anywhere
_readers: dict[str, "Reader"] = {}         # source id -> its reader


def anon(user_id: str) -> str:
    return "tw_" + hmac.new(_secret, user_id.encode("utf-8"), hashlib.sha256).hexdigest()[:24]


def unescape(v: str) -> str:
    return re.sub(r"\\(.)", lambda m: {"s": " ", ":": ";", "r": "", "n": "", "\\": "\\"}.get(m.group(1), m.group(1)), v)


def parse(line: str) -> Optional[dict]:
    """One IRC line -> {"kind": "ping", "arg"} | {"kind": "msg", "user": id, "text", "t"} | None (anything else: joins, notices, other tags)."""
    tags = {}
    if line.startswith("@"):
        raw, _, line = line.partition(" ")
        for kv in raw[1:].split(";"):
            k, _, v = kv.partition("=")
            tags[k] = unescape(v)
    if line.startswith("PING"): return {"kind": "ping", "arg": line[4:].strip() or ":tmi.twitch.tv"}
    parts = line.split(" ", 3)
    if len(parts) < 4 or parts[1] != "PRIVMSG": return None
    text = parts[3][1:] if parts[3].startswith(":") else parts[3]
    if text.startswith("\x01ACTION ") and text.endswith("\x01"): text = text[8:-1]
    user = tags.get("user-id") or parts[0].lstrip(":").split("!", 1)[0]
    try: t = int(tags.get("tmi-sent-ts", "")) / 1000.0
    except ValueError: t = time.time()
    return {"kind": "msg", "user": user, "text": text, "t": min(t, time.time())}


def _tls() -> ssl.SSLContext:
    """TLS with the CA list of certifi (httpx brings it), because a Python from python.org on a Mac may have no CA list of its own."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


class Reader:
    def __init__(self, sid: str, channel: str, host: str = HOST, port: int = PORT, use_tls: bool = True):
        self.sid, self.channel, self.host, self.port, self.use_tls = sid, channel, host, port, use_tls
        self.status = "connecting"; self.task: Optional[asyncio.Task] = None

    async def run(self) -> None:
        delay = 2
        while True:
            try:
                ctx = _tls() if self.use_tls else None
                r, w = await asyncio.wait_for(asyncio.open_connection(self.host, self.port, ssl=ctx, limit=LINE_MAX), 20)
                try:
                    w.write(f"CAP REQ :twitch.tv/tags\r\nNICK justinfan{random.randint(10000, 99999)}\r\nJOIN #{self.channel}\r\n".encode()); await w.drain()
                    self.status = "live"; delay = 2
                    while True:
                        raw = await asyncio.wait_for(r.readline(), IDLE_SECONDS)
                        if not raw: break
                        p = parse(raw.decode("utf-8", "replace").rstrip("\r\n"))
                        if p is None: continue
                        if p["kind"] == "ping": w.write(f"PONG {p['arg']}\r\n".encode()); await w.drain()
                        else: ingest.add_live(self.sid, anon(p["user"]), p["text"], p["t"], self.channel)
                finally:
                    w.close()
            except asyncio.CancelledError:
                self.status = "stopped"; raise
            except Exception:
                pass
            self.status = "reconnecting"
            await asyncio.sleep(delay); delay = min(delay * 2, 60)

    def start(self) -> None:
        self.task = asyncio.get_running_loop().create_task(self.run())

    def stop(self) -> None:
        if self.task and not self.task.done(): self.task.cancel()
        self.status = "stopped"


def stop(sid: str) -> None:
    rd = _readers.pop(sid, None)
    if rd: rd.stop()


ingest.REVOKE_HOOKS.append(stop)


def start_reader(channel: str, **kw) -> tuple[str, Reader]:
    """Makes the live source and starts its reader. Raises ValueError("bad_channel" | "too_many" | "already")."""
    channel = channel.strip().lstrip("#").lower()
    if not CHANNEL.match(channel): raise ValueError("bad_channel")
    if len(_readers) >= MAX_READERS: raise ValueError("too_many")
    if any(rd.channel == channel for rd in _readers.values()): raise ValueError("already")
    sid = ingest.make_ephemeral("Twitch live #" + channel, "twl")
    rd = Reader(sid, channel, **kw); _readers[sid] = rd; rd.start()
    return sid, rd


class ChannelIn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    channel: str = Field(min_length=1, max_length=40)


@router.post("/api/sources/twitch")
async def make_twitch(body: ChannelIn):
    try: sid, rd = start_reader(body.channel)
    except ValueError as e:
        code = str(e)
        msg = {"bad_channel": "That is not a Twitch channel name. Use the letters, numbers and underscores of the channel's address.",
               "too_many": "That is as many Twitch channels as Felixa Hermit reads at once. Stop one first.",
               "already": "That channel is already being read."}.get(code, "That did not work.")
        return ingest.err(409 if code in ("too_many", "already") else 422, code, msg)
    with ingest._lock:
        return {**ingest._public(sid), "reader": rd.status}
