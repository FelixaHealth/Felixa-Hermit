"""Old Excel (.xls), old PowerPoint (.ppt) and Outlook messages (.msg), read by Felixa itself (standard library only, in memory, no program started). Never a word of the file in a message or a log.

All three are "compound files" (compound.py). Only the text is taken:
  .xls  the first visible sheet as CSV text, like a .xlsx (shared strings, text cells, numbers, dates, true/false; a formula gives its last result)
  .ppt  every piece of slide text, in the order of the stream (the stock words of the slide master are left out)
  .msg  one mail (From, Date, Subject and the body in plain text), which the mail reader turns into a table
A damaged file, one with no text, or one in a format older than Excel 97 gets the plain words of its kind. Numbers in the files are checked against the size of the stream.
"""
from __future__ import annotations

import csv, io, struct
from datetime import datetime, timedelta, timezone

from . import compound, convert, file_messages as M, filetypes, reading

Extracted, NoTextInFile, Unreadable = filetypes.Extracted, filetypes.NoTextInFile, filetypes.Unreadable
MAX_STREAM = 1 << 30


def _looks_like_text(text: str) -> bool:
    """Letters in it, few odd characters (damaged bytes read as text come out as odd characters)."""
    return any(ch.isalpha() for ch in text) and filetypes.junk_share(text) <= filetypes.JUNK_MAX and filetypes.letter_share(text) >= 0.3


def _records(data: bytes):
    """(id, bytes) of every BIFF record; a CONTINUE record is given as its own record."""
    i, n = 0, len(data)
    while i + 4 <= n:
        rid, ln = struct.unpack_from("<HH", data, i); i += 4
        yield rid, data[i:i + ln]; i += ln
        if not i & 0xFFFF: reading.check()


class _Chunks:
    """The text of a shared-strings record that runs over CONTINUE records: a continued string starts again with a flag byte that says how wide its letters are."""
    def __init__(self, parts: list[bytes]): self.parts, self.k, self.i = parts, 0, 0

    def take(self, n: int) -> bytes:
        out = bytearray()
        while n > 0 and self.k < len(self.parts):
            part = self.parts[self.k]
            if self.i >= len(part): self.k += 1; self.i = 0; continue
            got = part[self.i:self.i + n]; out += got; self.i += len(got); n -= len(got)
        return bytes(out)

    def left_in_part(self) -> int: return len(self.parts[self.k]) - self.i if self.k < len(self.parts) else 0

    def next_part(self) -> None: self.k += 1; self.i = 0

    def done(self) -> bool:
        while self.k < len(self.parts) and self.i >= len(self.parts[self.k]): self.k += 1; self.i = 0
        return self.k >= len(self.parts)


def _unicode_string(ch: _Chunks, cch: int, flags: int) -> str:
    wide = flags & 1; chars: list[str] = []; remaining = cch
    while remaining > 0:
        if ch.left_in_part() == 0:
            if ch.done(): break
            flag = ch.take(1)                                                    # a new part of the record: its first byte is the width of the letters from here on
            wide = flag[0] & 1 if flag else 0; continue
        room = ch.left_in_part() // (2 if wide else 1)
        k = min(remaining, max(room, 1))
        raw = ch.take(k * (2 if wide else 1))
        chars.append(raw.decode("utf-16-le", "replace") if wide else raw.decode("cp1252", "replace")); remaining -= k
    return "".join(chars)


def _shared_strings(records: list[tuple[int, bytes]]) -> list[str]:
    out: list[str] = []
    for idx, (rid, data) in enumerate(records):
        if rid != 0x00FC: continue
        parts = [data[8:]]; j = idx + 1
        while j < len(records) and records[j][0] == 0x003C: parts.append(records[j][1]); j += 1
        ch = _Chunks(parts)
        unique = struct.unpack_from("<I", data, 4)[0]
        for _ in range(min(unique, 5_000_000)):
            head = ch.take(3)
            if len(head) < 3: break
            cch, flags = struct.unpack("<HB", head)
            runs = struct.unpack("<H", ch.take(2))[0] if flags & 8 else 0
            ext = struct.unpack("<I", ch.take(4))[0] if flags & 4 else 0
            out.append(_unicode_string(ch, cch, flags))
            ch.take(runs * 4 + ext)
            if not len(out) & 0xFFFF: reading.check()
        break
    return out


def _rk(v: int) -> float:
    x = struct.unpack("<d", struct.pack("<Q", (v & 0xFFFFFFFC) << 32))[0] if not v & 2 else float(struct.unpack("<i", struct.pack("<I", v))[0] >> 2)
    return x / 100 if v & 1 else x


def _num(x: float) -> str:
    return str(int(x)) if x == int(x) and abs(x) < 1e15 else repr(x)


def read_xls(raw: bytes) -> Extracted:
    c = compound.Container(raw)
    data = compound.stream(c, "Workbook", MAX_STREAM) or compound.stream(c, "Book", MAX_STREAM)
    if not data or len(data) < 8 or struct.unpack_from("<H", data, 0)[0] != 0x0809 or struct.unpack_from("<H", data, 4)[0] < 0x0600:
        raise Unreadable(M.SHEET_BROKEN)                                         # an Excel older than 97: its strings are not made the same way
    records = list(_records(data))
    if any(rid == 0x002F for rid, _ in records[:40]): raise filetypes.NotATextFile(M.OFFICE_LOCKED)          # FILEPASS: the sheet is locked
    strings = _shared_strings(records)
    date1904 = any(rid == 0x0022 and d[:2] == b"\x01\x00" for rid, d in records[:60])
    formats: dict[int, str] = {}; xf_dates: list[bool] = []
    for rid, d in records:
        if rid == 0x041E and len(d) >= 5:
            cch = struct.unpack_from("<H", d, 2)[0]; flags = d[4]
            formats[struct.unpack_from("<H", d, 0)[0]] = d[5:5 + cch * 2].decode("utf-16-le", "replace") if flags & 1 else d[5:5 + cch].decode("cp1252", "replace")
        elif rid == 0x00E0 and len(d) >= 4:
            fid = struct.unpack_from("<H", d, 2)[0]; xf_dates.append(filetypes._is_date_format(fid, formats.get(fid)))
    sheets = [(struct.unpack_from("<I", d, 0)[0], d[4], d[5]) for rid, d in records if rid == 0x0085 and len(d) >= 8]
    shown = [s for s in sheets if s[1] == 0 and s[2] == 0] or sheets
    if not shown: raise Unreadable(M.SHEET_BROKEN)
    start = shown[0][0]
    pos = 0; offset = 0
    for rid, d in records:                                                       # the first record of the chosen sheet is found by its place in the stream
        if offset >= start: break
        offset += 4 + len(d); pos += 1
    cells: dict[tuple[int, int], str] = {}; last_formula: tuple[int, int] | None = None; cap = filetypes.chars_cap(); chars = 0; cut = False

    def put(r: int, k: int, val: str, xf: int | None = None, number: float | None = None):
        nonlocal chars
        if number is not None:
            isdate = xf is not None and xf < len(xf_dates) and xf_dates[xf] and number >= 0
            val = filetypes._excel_time(number, date1904) if isdate else _num(number)
        if val != "" and k < 16384: cells[(r, k)] = val; chars += len(val) + 1

    depth = 0
    for rid, d in records[pos:]:
        if rid == 0x0809: depth += 1; continue
        if rid == 0x000A:
            break
        if rid == 0x00FD and len(d) >= 10:
            r, k, xf, i = struct.unpack_from("<HHHI", d, 0); put(r, k, strings[i] if i < len(strings) else "")
        elif rid == 0x0204 and len(d) >= 9:
            r, k, xf, cch = struct.unpack_from("<HHHH", d, 0); fl = d[8]
            put(r, k, d[9:9 + cch * 2].decode("utf-16-le", "replace") if fl & 1 else d[9:9 + cch].decode("cp1252", "replace"))
        elif rid == 0x0203 and len(d) >= 14:
            r, k, xf = struct.unpack_from("<HHH", d, 0); put(r, k, "", xf, struct.unpack_from("<d", d, 6)[0])
        elif rid == 0x027E and len(d) >= 10:
            r, k, xf, v = struct.unpack_from("<HHHI", d, 0); put(r, k, "", xf, _rk(v))
        elif rid == 0x00BD and len(d) >= 6:
            r, k0 = struct.unpack_from("<HH", d, 0); k1 = struct.unpack_from("<H", d, len(d) - 2)[0]
            for n, k in enumerate(range(k0, k1 + 1)):
                if 4 + n * 6 + 6 <= len(d) - 2: xf, v = struct.unpack_from("<HI", d, 4 + n * 6); put(r, k, "", xf, _rk(v))
        elif rid == 0x0205 and len(d) >= 8:
            r, k, xf, v, err = struct.unpack_from("<HHHBB", d, 0)
            if not err: put(r, k, "TRUE" if v else "FALSE")
        elif rid == 0x0006 and len(d) >= 14:
            r, k, xf = struct.unpack_from("<HHH", d, 0)
            if d[12:14] == b"\xff\xff" and d[6] == 0: last_formula = (r, k)    # the result is a string, in the next record
            else: last_formula = None; put(r, k, "", xf, struct.unpack_from("<d", d, 6)[0])
        elif rid == 0x0207 and last_formula and len(d) >= 3:
            cch = struct.unpack_from("<H", d, 0)[0]; fl = d[2]
            put(*last_formula, d[3:3 + cch * 2].decode("utf-16-le", "replace") if fl & 1 else d[3:3 + cch].decode("cp1252", "replace")); last_formula = None
        if chars > cap: cut = True; break
        if len(cells) & 0x3FFF == 0: reading.check()
    if not cells: raise NoTextInFile(M.NO_TEXT_SHEET)
    rows = sorted({r for r, _ in cells}); width = max(k for _, k in cells) + 1
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n")
    for r in rows: w.writerow([cells.get((r, k), "") for k in range(width)])
    warns = [M.sheet_note(len(shown))] if len(shown) > 1 else []
    if cut: warns.append(M.cut_note())
    return Extracted(buf.getvalue(), "xlsx", warns)


STOCK = ("click to edit", "click to add", "second level", "third level", "fourth level", "fifth level")


def _ppt_walk(data: bytes, out: list[str], budget: list[int], depth: int = 0) -> None:
    i, n = 0, len(data)
    while i + 8 <= n and budget[0] > 0:
        ver_inst, typ, ln = struct.unpack_from("<HHI", data, i); i += 8
        body = data[i:i + ln]; i += ln
        if ver_inst & 0xF == 0xF:
            if depth < 12: _ppt_walk(body, out, budget, depth + 1)
        elif typ == 0x0FA0: out.append(body[:len(body) // 2 * 2].decode("utf-16-le", "replace"))
        elif typ == 0x0FA8: out.append(body.decode("cp1252", "replace"))
        else: continue
        budget[0] -= len(out[-1]) + 1
        if not len(out) & 0x3FF: reading.check()


def read_ppt(raw: bytes) -> Extracted:
    c = compound.Container(raw)
    data = compound.stream(c, "PowerPoint Document", MAX_STREAM)
    if not data: raise Unreadable(M.PPTX_BROKEN)
    pieces: list[str] = []; cap = filetypes.chars_cap(); budget = [cap]
    _ppt_walk(data, pieces, budget)
    if not pieces: raise Unreadable(M.PPTX_BROKEN)
    lines: list[str] = []
    for piece in pieces:
        for line in piece.replace("\r\n", "\n").replace("\r", "\n").replace("\x0b", " ").split("\n"):
            line = line.strip()
            if line and not line.lower().startswith(STOCK): lines.append(line)
    text = "\n".join(lines)
    if not _looks_like_text(text): raise filetypes.NotATextFile(M.IS_SLIDES) if lines else Unreadable(M.PPTX_BROKEN)
    return Extracted(text, "pptx", [M.cut_note()] if budget[0] <= 0 else [])


def _msg_text(c: compound.Container, prop: int) -> str:
    for suffix, dec in (("001F", "utf-16-le"), ("001E", "cp1252")):
        raw = compound.stream(c, "__substg1.0_%04X%s" % (prop, suffix), 1 << 28)
        if raw:
            if dec == "utf-16-le": raw = raw[:len(raw) // 2 * 2]
            return raw.decode(dec, "replace").replace("\x00", "")
    return ""


def _msg_time(props: bytes | None) -> str | None:
    if not props or len(props) < 48: return None
    for pid in (0x0039, 0x0E06):                                                 # the time it was sent, else the time it was delivered
        for i in range(32, len(props) - 15, 16):
            tag = struct.unpack_from("<I", props, i)[0]
            if tag == (pid << 16 | 0x0040):
                ft = struct.unpack_from("<Q", props, i + 8)[0]
                try: return (datetime(1601, 1, 1, tzinfo=timezone.utc) + timedelta(microseconds=ft // 10)).strftime("%a, %d %b %Y %H:%M:%S +0000")
                except (OverflowError, ValueError): return None
    return None


def read_msg(raw: bytes) -> Extracted:
    c = compound.Container(raw)
    sender = _msg_text(c, 0x0C1A) or _msg_text(c, 0x0042) or _msg_text(c, 0x0C1F) or "Unknown"
    subject = _msg_text(c, 0x0037).replace("\n", " ")
    body = _msg_text(c, 0x1000)
    if not body.strip():
        html = compound.stream(c, "__substg1.0_10130102", 1 << 28)
        if html: body = filetypes.read_html(html).text if filetypes.sniff(html) == "html" else ""
    if not body.strip(): raise NoTextInFile(M.NO_TEXT_MAIL)
    if not _looks_like_text(body): raise Unreadable(M.IS_OUTLOOK)
    when = _msg_time(compound.stream(c, "__properties_version1.0", 1 << 24))
    head = f"From: {sender.replace(chr(10), ' ')}\r\n" + (f"Date: {when}\r\n" if when else "") + f"Subject: {subject}\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n"
    table = convert.mail_table((head + body.replace("\r\n", "\n")).encode("utf-8"))
    if table is None: raise NoTextInFile(M.NO_TEXT_MAIL)
    return Extracted(table, "mail")
