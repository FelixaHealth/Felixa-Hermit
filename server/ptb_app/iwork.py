"""Apple Pages, Numbers and Keynote files (.pages, .numbers, .key), read by Felixa itself: standard library only, in memory, no program. Never a word of the file in a message or a log.

A file of the modern kind is a zip. `Index/*.iwa` hold the document as protocol-buffer messages, packed in Apple's framing of Snappy blocks (a 0 byte, a 3-byte length, a Snappy block). Only the words are taken:
  TSWP storage (message type 2001)        the text of a body, a header, a text box, a slide (field 3, repeated)
  TST table string list (type 6005)       the text cells of a table in Numbers (field 3 of each entry in field 3)
A file of the old kind (iWork '09) is a zip with `index.xml` (or `index.xml.gz`): the text of its paragraphs is taken.
This was written from the published description of the format and checked on files built here, byte by byte: NOT on a real Pages, Numbers or Keynote file. A file that gives no words, or cannot be read, is refused
in plain words (IS_IWORK keeps the way out: export to Word, Excel or PDF). Every length is checked against the size of what is left.
"""
from __future__ import annotations

import gzip, io, zipfile
from xml.etree import ElementTree as ET

from . import file_messages as M, filetypes, reading

Extracted, Unreadable, NotATextFile = filetypes.Extracted, filetypes.Unreadable, filetypes.NotATextFile
TEXT_TYPES = {2001: (3,), 6005: (3, 3)}                 # message type -> the path of fields to the string
NOISE = ("￼", " ", " ", "\x00")


def snappy(block: bytes, limit: int) -> bytes:
    """One Snappy block (the raw format, no framing)."""
    i, n, size, shift = 0, len(block), 0, 0
    while True:
        b = block[i]; i += 1; size |= (b & 0x7F) << shift; shift += 7
        if not b & 0x80: break
    if size > limit: raise filetypes.TooBig(M.UNPACKS_TOO_BIG)
    out = bytearray()
    while i < n:
        tag = block[i]; i += 1; kind = tag & 3
        if kind == 0:
            ln = (tag >> 2) + 1
            if ln > 60: extra = ln - 60; ln = int.from_bytes(block[i:i + extra], "little") + 1; i += extra
            out += block[i:i + ln]; i += ln
        else:
            if kind == 1: ln = ((tag >> 2) & 7) + 4; off = ((tag >> 5) << 8) | block[i]; i += 1
            elif kind == 2: ln = (tag >> 2) + 1; off = int.from_bytes(block[i:i + 2], "little"); i += 2
            else: ln = (tag >> 2) + 1; off = int.from_bytes(block[i:i + 4], "little"); i += 4
            if off == 0 or off > len(out): raise Unreadable(M.IS_IWORK)
            for _ in range(ln): out.append(out[-off])
        if len(out) > size: raise Unreadable(M.IS_IWORK)
    if len(out) != size: raise Unreadable(M.IS_IWORK)
    return bytes(out)


def unframe(raw: bytes, limit: int) -> bytes:
    """The bytes of an .iwa file: its chunks (0, a 3-byte length, a Snappy block) one after the other."""
    out = bytearray(); i = 0
    while i + 4 <= len(raw):
        if raw[i] != 0: raise Unreadable(M.IS_IWORK)
        ln = int.from_bytes(raw[i + 1:i + 4], "little"); i += 4
        out += snappy(raw[i:i + ln], limit - len(out)); i += ln
        if len(out) > limit: raise filetypes.TooBig(M.UNPACKS_TOO_BIG)
    return bytes(out)


def varint(b: bytes, i: int) -> tuple[int, int]:
    x = shift = 0
    while True:
        c = b[i]; i += 1; x |= (c & 0x7F) << shift; shift += 7
        if not c & 0x80: return x, i
        if shift > 63: raise ValueError


def fields(b: bytes):
    """(number, wire type, value) of every field of a message (a length-delimited field gives its bytes)."""
    i, n = 0, len(b)
    while i < n:
        key, i = varint(b, i); num, wt = key >> 3, key & 7
        if wt == 0: v, i = varint(b, i)
        elif wt == 2: ln, i = varint(b, i); v = b[i:i + ln]; i += ln
        elif wt == 1: v = b[i:i + 8]; i += 8
        elif wt == 5: v = b[i:i + 4]; i += 4
        else: raise ValueError
        yield num, wt, v


def _dig(payload: bytes, path: tuple[int, ...]) -> list[str]:
    if len(path) == 1: return [v.decode("utf-8", "replace") for k, wt, v in fields(payload) if k == path[0] and wt == 2]
    out: list[str] = []
    for k, wt, v in fields(payload):
        if k == path[0] and wt == 2: out += _dig(v, path[1:])
    return out


def texts_of(data: bytes, out: list[str]) -> None:
    """Walks the messages of a decompressed .iwa file and collects the strings of the types that hold words."""
    i, n = 0, len(data)
    while i < n:
        reading.check()
        ln, i = varint(data, i); info = data[i:i + ln]; i += ln
        sizes: list[tuple[int, int]] = []
        for k, wt, v in fields(info):
            if k == 2 and wt == 2:
                typ = length = 0
                for k2, wt2, v2 in fields(v):
                    if k2 == 1 and wt2 == 0: typ = v2
                    elif k2 == 3 and wt2 == 0: length = v2
                sizes.append((typ, length))
        for typ, length in sizes:
            payload = data[i:i + length]; i += length
            if typ in TEXT_TYPES:
                try: out += _dig(payload, TEXT_TYPES[typ])
                except (ValueError, IndexError): continue


def _old_xml(zf: zipfile.ZipFile, limit: int) -> str:
    name = "index.xml.gz" if "index.xml.gz" in zf.namelist() else "index.xml"
    raw = zf.read(name) if name == "index.xml" else gzip.decompress(zf.read(name))
    if len(raw) > limit or b"<!ENTITY" in raw.upper(): raise filetypes.TooBig(M.UNPACKS_TOO_BIG)
    lines: list[str] = []
    for ev, el in ET.iterparse(io.BytesIO(raw), events=("end",)):
        if el.tag.rpartition("}")[2] == "p":
            t = "".join(el.itertext()).strip()
            if t: lines.append(t)
            el.clear()
    return "\n".join(lines)


def _stripped(inner: bytes) -> bytes:
    """The inner zip of Index.zip, as a package of its own (its parts are already called Index/...)."""
    return inner


def read_iwork(raw: bytes) -> Extracted:
    """The words of the file; a file that cannot be read or has no words is refused with the words that every Pages, Numbers and Keynote file had before (export to Word, Excel or PDF)."""
    try: return _read(raw)
    except (filetypes.TooBig, reading.Cancelled): raise
    except Exception: raise NotATextFile(M.IS_IWORK) from None


def _read(raw: bytes) -> Extracted:
    cap = filetypes.chars_cap(); limit = filetypes.xml_cap()
    pieces: list[str] = []
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        if "Index.zip" in zf.namelist():                                                                         # the files of 2013 to 2016 keep their parts in a zip inside the zip
            if zf.getinfo("Index.zip").file_size > limit: raise filetypes.TooBig(M.UNPACKS_TOO_BIG)
            return _read(_stripped(zf.read("Index.zip")))
        names = zf.namelist()
        iwas = sorted(n for n in names if n.lower().endswith(".iwa") and n.startswith("Index/"))
        for k, name in enumerate(iwas):
            info = zf.getinfo(name)
            if info.file_size > limit: raise filetypes.TooBig(M.UNPACKS_TOO_BIG)
            reading.report(f"Reading part {k + 1:,} of the file."); texts_of(unframe(zf.read(info), limit), pieces)
            if sum(map(len, pieces)) > cap: break
        text = "\n".join(p for p in pieces)
        if not iwas and any(n in names for n in ("index.xml", "index.xml.gz")): text = _old_xml(zf, limit)
    for bad in NOISE: text = text.replace(bad, " " if bad in (" ", " ") else "")
    lines = [l.strip() for l in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    text = "\n".join(l for l in lines if l)
    if not any(c.isalpha() for c in text) or filetypes.junk_share(text) > filetypes.JUNK_MAX: raise NotATextFile(M.IS_IWORK)
    cut = len(text) > cap
    return Extracted(text[:cap], "iwork", [M.cut_note()] if cut else [])
