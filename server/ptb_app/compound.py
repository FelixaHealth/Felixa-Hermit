"""What is inside a "compound file" (the container that old Word, Excel and PowerPoint files, Outlook .msg files and password-locked Office files all use). Standard library only, in memory, and never a word of the
file in a message or a log.

Only the NAMES of the parts are read (the directory of the container), never the parts themselves, except the first bytes of Word's main part to see whether it is locked. From the names:
  EncryptedPackage / EncryptionInfo     a Word, Excel or PowerPoint file (the new kind, .docx and the like) that is locked with a password
  WordDocument                          old Word (.doc)               (its first bytes say whether it is locked)
  Workbook or Book                      old Excel (.xls)
  PowerPoint Document                   old PowerPoint (.ppt)
  __substg1.0_...                       an Outlook message (.msg)
Anything else, or a container that cannot be read, is None: the caller keeps its general words. Every number is checked against the size of the file (a hostile container can say anything), the chains are counted, and the
directory is held to 200,000 entries.
"""
from __future__ import annotations
import struct

SIG = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
END, FREE, FATSECT, DIFSECT = 0xFFFFFFFE, 0xFFFFFFFF, 0xFFFFFFFD, 0xFFFFFFFC
MAX_ENTRIES = 200_000


class Bad(Exception):
    """Not a container that can be read."""


class Container:
    def __init__(self, raw: bytes):
        if raw[:8] != SIG or len(raw) < 512: raise Bad()
        self.raw = raw
        _minor, major, bom, shift, mshift = struct.unpack("<HHHHH", raw[24:34])
        if bom != 0xFFFE or major not in (3, 4) or shift not in (9, 12) or mshift != 6: raise Bad()
        self.ssz, self.mssz = 1 << shift, 1 << mshift
        self.nsec = max(0, (len(raw) - self.ssz) // self.ssz)                     # how many sectors the file can hold
        nfat, dir0, _txn, self.cutoff, minifat0, nminifat, difat0, ndifat = struct.unpack("<IIIIIIII", raw[44:76])
        if nfat > self.nsec or ndifat > self.nsec: raise Bad()
        difat = list(struct.unpack("<109I", raw[76:512])); s = difat0
        for _ in range(ndifat):
            if s >= DIFSECT or s >= self.nsec: break
            vals = struct.unpack("<%dI" % (self.ssz // 4), self._sector(s)); difat += vals[:-1]; s = vals[-1]
        self.fat: list[int] = []
        for x in [d for d in difat if d < DIFSECT][:nfat]:
            if x >= self.nsec: raise Bad()
            self.fat += struct.unpack("<%dI" % (self.ssz // 4), self._sector(x))
        data = self._chain(dir0, MAX_ENTRIES * 128)
        self.entries = []
        for i in range(0, len(data) - 127, 128):
            e = data[i:i + 128]; nlen = struct.unpack("<H", e[64:66])[0]
            self.entries.append({"name": e[:max(0, min(nlen, 64) - 2)].decode("utf-16-le", "replace"), "type": e[66], "start": struct.unpack("<I", e[116:120])[0], "size": struct.unpack("<Q", e[120:128])[0] & (0xFFFFFFFF if major == 3 else 0xFFFFFFFFFFFFFFFF)})
        self.minifat: list[int] = []; self.mini = b""
        if nminifat and minifat0 < DIFSECT and nminifat <= self.nsec:
            m = self._chain(minifat0, nminifat * self.ssz); self.minifat = list(struct.unpack("<%dI" % (len(m) // 4), m[:len(m) // 4 * 4]))
        self._mini_start = self.entries[0]["start"] if self.entries else END

    def _sector(self, n: int) -> bytes:
        off = (n + 1) * self.ssz
        return self.raw[off:off + self.ssz].ljust(self.ssz, b"\0")

    def _chain(self, start: int, limit: int) -> bytes:
        out = bytearray(); seen = 0; s = start
        while s < DIFSECT and s < self.nsec and len(out) < limit and seen <= self.nsec:
            seen += 1; out += self._sector(s); s = self.fat[s] if s < len(self.fat) else END
        return bytes(out[:limit])

    def names(self) -> list[str]:
        return [e["name"] for e in self.entries[1:] if e["type"] in (1, 2)]

    def head(self, name: str, n: int = 64) -> bytes | None:
        """The first `n` bytes of a stream, or None."""
        for e in self.entries[1:]:
            if e["type"] == 2 and e["name"] == name:
                if e["size"] >= self.cutoff or not self.minifat:
                    return self._chain(e["start"], self.ssz)[:min(n, e["size"])]
                if not self.mini: self.mini = self._chain(self._mini_start, 1 << 24)           # the small streams share one big one (read once, at most 16 MB)
                out = bytearray(); s = e["start"]; seen = 0
                while s < DIFSECT and len(out) < n and seen < 100_000:
                    seen += 1; out += self.mini[s * self.mssz:(s + 1) * self.mssz]; s = self.minifat[s] if s < len(self.minifat) else END
                return bytes(out[:min(n, e["size"])])
        return None


def stream(c: "Container", name: str, limit: int) -> bytes | None:
    """The whole stream called `name` (at most `limit` bytes), or None. (`Container.head` only gives the first bytes.)"""
    for e in c.entries[1:]:
        if e["type"] == 2 and e["name"] == name:
            size = min(e["size"], limit)
            if e["size"] >= c.cutoff or not c.minifat: return c._chain(e["start"], size)[:size]
            if not c.mini: c.mini = c._chain(c._mini_start, 1 << 26)
            out = bytearray(); s = e["start"]; seen = 0
            while s < DIFSECT and len(out) < size and seen < 1_000_000:
                seen += 1; out += c.mini[s * c.mssz:(s + 1) * c.mssz]; s = c.minifat[s] if s < len(c.minifat) else END
            return bytes(out[:size])
    return None


def classify(raw: bytes) -> str | None:
    """"locked", "word", "word_locked", "excel", "powerpoint" or "outlook"; None when the names say nothing or the container cannot be read."""
    try:
        c = Container(raw); names = set(c.names())
        if "EncryptedPackage" in names or "EncryptionInfo" in names: return "locked"
        if "WordDocument" in names:
            h = c.head("WordDocument", 16)
            return "word_locked" if h and len(h) >= 12 and struct.unpack("<H", h[10:12])[0] & 0x0100 else "word"          # the flag "encrypted" of Word's file header
        if "Workbook" in names or "Book" in names: return "excel"
        if "PowerPoint Document" in names: return "powerpoint"
        if any(n.startswith("__substg1.0_") for n in names) or "__properties_version1.0" in names: return "outlook"
    except (Bad, struct.error, IndexError, ValueError, OverflowError, MemoryError, TypeError): return None
    return None
