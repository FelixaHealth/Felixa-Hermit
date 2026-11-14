"""Kinds of text file that the plain reader used to read WRONG, and sound files it did not recognise. Standard library only, in memory, and never a word of the file in a message or a log.

  JSON Lines   one JSON object per line ("NDJSON", a log of chat messages): `jsonl_rows`. Before, the plain reader made ONE speaker called `{"sender"` out of it.
  WebVTT, SRT  subtitles and meeting transcripts (Teams, Zoom, Meet): `subtitles_table`. Before, the timing line of the NEXT cue was glued onto each message. A file that names no speaker is not a
               conversation, and `filetypes.read` says so in plain words.
  MHTML        a page saved as ONE file by Chrome or Edge: `is_mhtml`, `mhtml_html`. Before, it was read as a mail, as one message from "Saved by Blink".
  .webarchive  a page saved by Safari (a binary property list): `is_webarchive`, `webarchive_html`.
  .emlx        one mail as Apple Mail keeps it (a line with the length, the mail, then a property list): `is_emlx`, `emlx_mail`.
  sound        `sound_frame`: MPEG audio with no tag, AAC (ADTS), Windows Media audio and MIDI, found by the start of the file.

Each reader here returns the text (or the rows) that the normal reader takes from there, the same way `convert.mail_table` does for mail.
"""
from __future__ import annotations
import csv, email, email.policy, io, json, plistlib, re
from collections import deque

from . import reading

_TIMING = re.compile(r"^\s*(?:\d{1,3}:)?\d{1,2}:\d{2}[.,]\d{3}\s*-->\s*(?:\d{1,3}:)?\d{1,2}:\d{2}[.,]\d{3}")
_VOICE = re.compile(r"^<v(?:\.[^\s>]*)?\s+([^>]{1,60})>(.*?)(?:</v>)?$", re.S)
_LEADING_NAME = re.compile(r"^([^\s:<>\d\[\]][^:<>\[\]]{0,39}?):\s+(.+)$", re.S)
_TAG = re.compile(r"</?[a-zA-Z][^>]{0,40}>")
JSONL_SHARE = 0.8                       # at least this share of the lines must be JSON objects
LINE_MAX = 1 << 20                      # a line longer than this is not a message of a log


# ---- JSON Lines -------------------------------------------------------------------------------------------------------------------------------------------------------------------

def jsonl_rows(lines: list[str], limit: int):
    """(first, last, n) of a JSON Lines file, or None when it is not one: every non-empty line is a JSON object (at least JSONL_SHARE of them parse), and there are two or more. `first` holds the first `limit` rows,
    `last` the last `limit` rows and `n` how many there were: the same three things that parsing._csv keeps, so parsing._window can choose, and a file of millions of lines is held in small pieces."""
    first: list[dict] = []; last: deque = deque(maxlen=limit); n = seen = 0; head = True
    for l in lines:
        if not l.strip(): continue
        seen += 1
        if head:
            head = False
            if not l.lstrip().startswith("{"): return None          # the first line decides at once: most chats are not JSON Lines and cost nothing here
        if not seen & 0x3FFF: reading.check()
        if len(l) > LINE_MAX: continue
        try: v = json.loads(l)
        except (ValueError, RecursionError): continue
        if isinstance(v, dict):
            n += 1
            if n <= limit: first.append(v)
            last.append(v)
    if n < 2 or n < JSONL_SHARE * seen: return None
    return first, last, n


# ---- subtitles --------------------------------------------------------------------------------------------------------------------------------------------------------------------

def is_subtitles(text: str) -> bool:
    """A WebVTT file (starts with WEBVTT), or an SRT file (a number, then a timing line with an arrow)."""
    s = text.lstrip("﻿")
    head = s[:2000].replace("\r\n", "\n").split("\n")
    if s.startswith("WEBVTT"): return any(_TIMING.match(l) for l in head[:30])          # (a chat that starts with the word is a chat: a file of this kind has a line with an arrow in its first lines)
    return len(head) > 2 and head[0].strip().isdigit() and bool(_TIMING.match(head[1]))


def subtitles_table(text: str, anonymous: bool = False) -> str | None:
    """A table of who said what from a WebVTT or SRT file, or None when no cue names who spoke (then it is subtitles, not a conversation). The speaker is the `<v Name>` tag, or a "Name: " that starts the words.
    The times are offsets from the start of a recording, not dates: they are left out, as for any chat with no date, and the notes say that no times can be used."""
    rows: list[tuple[str, str]] = []
    for k, block in enumerate(re.split(r"\n\s*\n", text.replace("\r\n", "\n").replace("\r", "\n").lstrip("﻿"))):
        if not k & 0x3FFF: reading.check()
        lines = block.split("\n")
        if lines[0].startswith(("WEBVTT", "NOTE", "STYLE", "REGION")): continue
        at = next((i for i, l in enumerate(lines[:3]) if _TIMING.match(l)), None)
        if at is None: continue
        body = " ".join(l.strip() for l in lines[at + 1:] if l.strip()); who = ""
        m = _VOICE.match(body)
        if m: who, body = m.group(1).strip(), m.group(2).strip()
        else:
            m = _LEADING_NAME.match(_TAG.sub("", body))
            if m: who, body = m.group(1).strip(), m.group(2)
        body = _TAG.sub("", body).strip()
        if body: rows.append((who, body))
    if not any(w for w, _ in rows):
        if not (anonymous and rows): return None
        rows = [("Speaker", b) for _, b in rows]                              # no cue says who spoke: every line is said by one "Speaker" (the note on the page says so)
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n"); w.writerow(["Speaker", "Text"])
    for r in rows: w.writerow(r)
    return buf.getvalue()


# ---- a web page saved as one file --------------------------------------------------------------------------------------------------------------------------------------------------

def is_mhtml(raw: bytes) -> bool:
    """A page saved as one file by Chrome or Edge (.mhtml, .mht): its headers have a Snapshot-Content-Location, or the sender is "<Saved by ...>". A real mail has neither."""
    head = raw[:4096].decode("utf-8", "replace")
    return bool(re.search(r"(?im)^Snapshot-Content-Location:", head) or re.search(r"(?im)^From:\s*[\"']?<?Saved by ", head))


def mhtml_html(raw: bytes) -> str | None:
    """The HTML of a page saved as one file, as text, or None when the file has no HTML part."""
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    part = msg.get_body(preferencelist=("html",))
    return str(part.get_content()) if part is not None else None


def is_webarchive(raw: bytes) -> bool:
    """A page saved by Safari: a binary property list whose main part is called WebMainResource."""
    return raw[:8] == b"bplist00" and b"WebMainResource" in raw


def webarchive_html(raw: bytes) -> bytes | None:
    """The HTML of the main page of a Safari web archive (bytes, for convert.decode_html), or None when it has none."""
    try: data = plistlib.loads(raw)
    except (plistlib.InvalidFileException, ValueError, OverflowError, RecursionError, TypeError, KeyError, IndexError): return None
    main = data.get("WebMainResource") if isinstance(data, dict) else None
    body = main.get("WebResourceData") if isinstance(main, dict) else None
    return bytes(body) if isinstance(body, (bytes, bytearray)) else None


# ---- Apple Mail ------------------------------------------------------------------------------------------------------------------------------------------------------------------

_EMLX_FIRST = re.compile(rb"\d{1,9}[ \t]*\r?\n")


def is_emlx(raw: bytes) -> bool:
    """One mail as Apple Mail keeps it: a first line with only the length of the mail. (What follows must be a mail: `filetypes.sniff` checks that.)"""
    return bool(_EMLX_FIRST.match(raw[:16]))


def emlx_mail(raw: bytes) -> bytes:
    """The mail inside an .emlx file: the first line is how long it is, and a property list (flags) follows it."""
    m = _EMLX_FIRST.match(raw[:16])
    n = int(raw[:m.end()].strip()); body = raw[m.end():]
    return body[:n] if 0 < n <= len(body) else body


# ---- sound ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------

_MPEG_BITRATES = {  # (version family, layer) -> kbit/s by index 1..14
    (1, 3): (32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320), (1, 2): (32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384),
    (2, 3): (8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160), (2, 2): (8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)}
_MPEG_RATES = {3: (44100, 48000, 32000), 2: (22050, 24000, 16000), 0: (11025, 12000, 8000)}          # by the version bits: 3 = MPEG 1, 2 = MPEG 2, 0 = MPEG 2.5
_ASF = bytes.fromhex("3026B2758E66CF11A6D900AA0062CE6C")


def _mpeg_frame(h: bytes) -> int | None:
    """The length of an MPEG audio frame (layer II or III) whose 4-byte header is `h`, or None when `h` is not a header. Layer I is left out: 0xFF 0xFE is also how a UTF-16 text starts, and nobody has layer I files."""
    if len(h) < 4 or h[0] != 0xFF or h[1] & 0xE0 != 0xE0: return None
    ver, layer = (h[1] >> 3) & 3, (h[1] >> 1) & 3
    if ver == 1 or layer not in (1, 2): return None                       # reserved version, or layer III (01) / II (10) only
    br, sr = h[2] >> 4, (h[2] >> 2) & 3
    if br in (0, 15) or sr == 3: return None
    kbps = _MPEG_BITRATES[(1 if ver == 3 else 2, 4 - layer)][br - 1] * 1000; rate = _MPEG_RATES[ver][sr]; pad = (h[2] >> 1) & 1
    return (72 if layer == 1 and ver != 3 else 144) * kbps // rate + pad          # a frame of layer III of MPEG 2 or 2.5 holds half as many samples as the others


def _adts_frame(h: bytes) -> int | None:
    """The length of an AAC frame in an ADTS stream whose header starts `h`, or None."""
    if len(h) < 7 or h[0] != 0xFF or h[1] & 0xF6 != 0xF0: return None     # sync, layer 00
    if (h[2] >> 2) & 0xF > 12: return None                                 # a sampling rate that does not exist
    n = ((h[3] & 3) << 11) | (h[4] << 3) | (h[5] >> 5)
    return n if n >= 7 else None


def sound_frame(raw: bytes) -> bool:
    """True when the start of the file is a sound with no tag in front: MPEG audio (mp3, mp2), AAC in ADTS frames, Windows Media (ASF) audio, or MIDI. A frame header is checked, and the next one too when the file is
    long enough to hold it, so a file of random bytes that happens to start with 0xFF is not a sound. (A UTF-16 text starts with 0xFF 0xFE, which is not in these.)"""
    if raw[:16] == _ASF or raw[:4] == b"MThd" and raw[4:8] == b"\x00\x00\x00\x06": return True
    if raw[:1] != b"\xff": return False
    n = _mpeg_frame(raw[:4])
    if n is not None: return len(raw) < n + 4 or _mpeg_frame(raw[n:n + 4]) is not None
    n = _adts_frame(raw[:7])
    return n is not None and (len(raw) < n + 7 or _adts_frame(raw[n:n + 7]) is not None)
