"""RAR archives (RAR 4 and RAR 5). Python has no reader for them, so the Apple program `/usr/bin/bsdtar` (libarchive) does the unpacking, started by helpers.py: the archive goes to it on its standard input, in a
sandbox that may not write a file, reach the network or start another program, with an empty environment, never as a file on disk, and it is killed on Stop, on a closed page, when too much comes out and when it goes
quiet. What it prints is a TAR stream (`bsdtar -cf - --format pax @-` turns any archive on its input into one), and that is read by the same careful tar reader as a tar file (archives.Unpacker._tar), so the caps
on a file, on all the files together, the look at the first 64 KB and Stop all work as they do for a zip.

Before anything is started, a short reader of the headers (`scan`, standard library only) looks for locked files: a RAR that is locked says so in its headers, and bsdtar cannot decrypt (it would print the
locked bytes as if they were the file). A RAR with every file or every header locked is "locked" at once and nothing is started; locked files in an archive with others are named, and skipped when they come out.
If bsdtar or sandbox-exec is missing, or the switch is off (config.helper_programs), the RAR gets the plain refusal it always had. Only RAR files that were made up in code were tried here: see HANDOFF.md.
"""
from __future__ import annotations
import struct
from typing import Iterator

from . import archives, config, file_messages as M, filetypes, helpers, limits, reading

OUT_TIMES = 4                           # all that bsdtar may print: this many times what a picture file may weigh (a bomb of zeros is stopped, a big export of pictures is not)
IDLE = 300.0                            # seconds of silence before a program that prints nothing is ended
MAX_BLOCKS = 2_000_000                  # headers looked at for locked files


class Scan:
    """What the headers say: how many files, which are locked (their names), and whether the headers themselves are locked."""
    def __init__(self): self.files = 0; self.locked: set[str] = set(); self.locked_count = 0; self.headers_locked = False; self.cut = False          # cut: a header or the data of a file goes past the end of the archive


def _vint(b: bytes, i: int) -> tuple[int, int]:
    n = shift = 0
    while True:
        if i >= len(b) or shift > 63: raise ValueError()
        c = b[i]; i += 1; n |= (c & 0x7F) << shift; shift += 7
        if not c & 0x80: return n, i


def scan(raw: bytes) -> Scan:
    """Walks the headers of a RAR archive and reports locked files, and whether it is cut. Raises nothing: what cannot be read ends the walk, and counts as a cut."""
    s = Scan()
    try:
        if raw[:8] == b"Rar!\x1a\x07\x01\x00": _scan5(raw, s)
        elif raw[:7] == b"Rar!\x1a\x07\x00": _scan4(raw, s)
    except (ValueError, struct.error, IndexError, OverflowError): s.cut = True          # a header that cannot be read to its end: the archive is cut there (or damaged)
    return s


def _scan4(raw: bytes, s: Scan) -> None:
    pos = 7
    for _ in range(MAX_BLOCKS):
        if pos + 7 > len(raw): s.cut = True; return                           # (the end of the archive, or a header that is cut off)
        _crc, typ, flags, size = struct.unpack("<HBHH", raw[pos:pos + 7])
        if size < 7: return
        add = struct.unpack("<I", raw[pos + 7:pos + 11])[0] if flags & 0x8000 and pos + 11 <= len(raw) else 0
        if typ == 0x73 and flags & 0x0080: s.headers_locked = True; return                # the main header says that every header after it is locked
        if typ == 0x74:
            fixed = raw[pos + 7:pos + 32]
            if len(fixed) < 25: return
            name_size = struct.unpack("<H", fixed[23:25])[0]; off = pos + 32 + (8 if flags & 0x100 else 0)
            if flags & 0x100: add += struct.unpack("<I", raw[pos + 32:pos + 36])[0] << 32
            name = raw[off:off + name_size].split(b"\0")[0].decode("utf-8", "replace")
            if (flags & 0xE0) != 0xE0:                                                      # (a folder is not a file)
                s.files += 1
                if flags & 0x04: s.locked_count += 1; s.locked.add(name)
        if typ == 0x7B: return                                                              # end of archive
        pos += size + add
        if pos > len(raw): s.cut = True; return                                             # the data of this file goes past the end


def _scan5(raw: bytes, s: Scan) -> None:
    pos = 8
    for _ in range(MAX_BLOCKS):
        if pos + 5 > len(raw): s.cut = True; return                                         # no end block: a RAR 5 archive always has one, so it is cut
        i = pos + 4; hsize, i = _vint(raw, i); end = i + hsize
        typ, i = _vint(raw, i); flags, i = _vint(raw, i)
        extra = data = 0
        if flags & 1: extra, i = _vint(raw, i)
        if flags & 2: data, i = _vint(raw, i)
        if typ == 4: s.headers_locked = True; return                                       # the archive encryption header: every header after it is locked
        if typ == 2:
            fflags, i = _vint(raw, i); _unp, i = _vint(raw, i); _attr, i = _vint(raw, i)
            if fflags & 2: i += 4
            if fflags & 4: i += 4
            _comp, i = _vint(raw, i); _host, i = _vint(raw, i); nlen, i = _vint(raw, i)
            name = raw[i:i + nlen].decode("utf-8", "replace"); locked = False
            if extra and not fflags & 1:                                                    # (the records at the end of the header: size, type, data; type 1 is "file encryption")
                j = end - extra
                while j < end:
                    rsize, j2 = _vint(raw, j); rtype, _ = _vint(raw, j2)
                    if rtype == 1: locked = True; break
                    j = j2 + rsize
            if not fflags & 1:
                s.files += 1
                if locked: s.locked_count += 1; s.locked.add(name)
        if typ == 5: return
        pos = end + data
        if pos > len(raw): s.cut = True; return


def usable() -> bool:
    return helpers.available(helpers.BSDTAR)


def unpack(up: "archives.Unpacker", wanted) -> Iterator["archives.Item"]:
    """The files of a RAR archive, one at a time (the same job as Unpacker._zip). Counters of the Unpacker say what was set aside."""
    if not usable(): raise filetypes.NotATextFile(M.kind_not_open("rar"))
    s = scan(up.raw)
    if s.headers_locked or (s.files and s.locked_count == s.files):
        up.members = max(1, s.files); up.encrypted = max(1, s.files); return                # locked: nothing is started
    up.expected = s.files - s.locked_count; up.encrypted += s.locked_count; up.members += s.locked_count
    cap = limits.media_budget() * OUT_TIMES
    try:
        child = helpers.Child(helpers.BSDTAR, ["-cf", "-", "--format", "pax", "@-"], up.raw, idle=IDLE, out_cap=cap)
    except OSError: raise filetypes.NotATextFile(M.kind_not_open("rar")) from None
    try:
        try:
            for item in up._tar(wanted, archives._Checked(child.stdout), skip=s.locked):
                yield item
        except helpers.TooMuch: raise filetypes.TooBig(M.UNPACKS_TOO_BIG) from None
        except archives._Broken:
            reading.check()                                                                   # (a Stop that killed the program ends here, as Cancelled)
            child.wait(5)
            if "ncrypt" in child.stderr_text(): up.members = max(up.members, 1); up.encrypted = max(up.encrypted, 1); return       # "RAR encryption support unavailable": a locked header
            raise
        reading.check()
        code = child.wait(10)
        if code not in (0, None) and child.killed_by is None:                                  # the program stopped with an error after a tar stream that looked whole
            if "ncrypt" in child.stderr_text(): up.encrypted = max(up.encrypted, 1); up.members = max(up.members, 1)
            elif up.members: up.cut_off = True
            else: raise archives._Broken()
        elif child.killed_by in ("idle", "timeout"): up.cut_off = True
        if s.cut and not up.cut_off:                                                           # (the headers say that the archive stops before its end: bsdtar calls that "an empty archive" or a clean end)
            if up.members <= up.encrypted: raise archives._Broken()
            up.cut_off = True
    finally: child.close()
