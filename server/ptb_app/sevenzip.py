"""7z archives, read with the standard library only (struct, zlib, bz2, lzma), in memory, and never a word of the archive in a message or a log. Nothing is written to disk and no program is started.

The format: a 32-byte start header (a signature, its own check number, and where the file list is), the packed data, and at the end the header (the file list, sizes and methods), often itself packed. Files are
packed in "folders" (a solid archive has one folder for many files, so a file can only be reached by unpacking what comes before it in its folder).

What is read: the methods Copy, LZMA, LZMA2, BZip2 and Deflate, also behind the pre-filters x86, PowerPC, IA-64, ARM, ARM-Thumb, SPARC and Delta (7-Zip puts one in front of LZMA for programs). Not read, said in plain words
and never guessed: a locked file (AES), PPMd, Deflate64, BCJ2 and the rest.

What it guards against (a small 7z can unpack into more than any memory holds):
  - the check number of the start header, of the header and of every file is looked at; a damaged archive is "broken", and what came out before the damage is kept;
  - every number in the header is held to what the header can hold before anything is made from it (a header that says it has a billion files is broken);
  - a folder whose size, as the header says, is more than a picture file may be (`limits.media_budget()`) is not unpacked, and its files are counted as too big; the size in a header is not believed either: what comes out
    is counted, and more than the header said is "broken";
  - a folder is unpacked a piece at a time (1 MB), and each file is cut out of the stream as it comes, so a solid archive of gigabytes costs the memory of one piece and the one file that is kept; a picture or video
    is looked at by its first 64 KB (archives.Unpacker._file asks `wanted`) and then passed over;
  - `reading.check()` is asked for every piece, so Stop works while an archive is unpacked, and `reading.report` says which file is being read.
"""
from __future__ import annotations
import bz2, lzma, struct, zlib
from typing import Iterator

from . import archives, file_messages as M, filetypes, limits, reading

SIG = b"7z\xbc\xaf\x27\x1c"
K_END, K_HEADER, K_ARCH_PROPS, K_ADD_STREAMS, K_MAIN_STREAMS, K_FILES, K_PACK, K_UNPACK, K_SUBSTREAMS, K_SIZE, K_CRC, K_FOLDER, K_CODERS_UNPACK, K_NUM_UNPACK, K_EMPTY_STREAM, K_EMPTY_FILE, K_ANTI, K_NAMES = (
    0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x11)
K_ENCODED = 0x17
COPY, LZMA1, LZMA2, BZIP2, DEFLATE, AES = b"\x00", b"\x03\x01\x01", b"\x21", b"\x04\x02\x02", b"\x04\x01\x08", b"\x06\xf1\x07\x01"
FILTERS = {b"\x04": lzma.FILTER_X86, b"\x03\x03\x01\x03": lzma.FILTER_X86, b"\x03\x03\x02\x05": lzma.FILTER_POWERPC, b"\x03\x03\x04\x01": lzma.FILTER_IA64, b"\x03\x03\x05\x01": lzma.FILTER_ARM,
           b"\x03\x03\x07\x01": lzma.FILTER_ARMTHUMB, b"\x03\x03\x08\x05": lzma.FILTER_SPARC, b"\x03": lzma.FILTER_DELTA}
HEADER_CAP = 64 << 20                   # the packed file list, once unpacked, may be this big (a list of 100,000 files is a few MB)
PIECE = archives.CHUNK                  # unpacked and handed on this many bytes at a time


class Unsupported(Exception):
    """A method that is not read (PPMd ...)."""


class Locked(Exception):
    """A method that is a password (AES)."""


class Broken(Exception):
    """Damaged, or cut off, or a header that cannot be true."""


class Header:
    """The file list: folders (coders, bind pairs, sizes, check numbers) and files (name, size, check number, which folder)."""
    def __init__(self):
        self.pack_pos = 0; self.pack_sizes: list[int] = []; self.folders: list[tuple] = []; self.unpack: list[list[int]] = []; self.folder_crc: list[int | None] = []
        self.counts: list[int] = []; self.sizes: list[list[int]] = []; self.crcs: list[list[int | None]] = []; self.names: list[str] = []; self.empty_stream: list[bool] = []; self.nfiles = 0


class _R:
    def __init__(self, b: bytes): self.b, self.i = b, 0

    def byte(self) -> int:
        if self.i >= len(self.b): raise Broken()
        v = self.b[self.i]; self.i += 1; return v

    def take(self, n: int) -> bytes:
        if n < 0 or self.i + n > len(self.b): raise Broken()
        v = self.b[self.i:self.i + n]; self.i += n; return v

    def num(self) -> int:
        first = self.byte(); mask = 0x80; value = 0
        for k in range(8):
            if not first & mask: return value | ((first & (mask - 1)) << (8 * k))
            value |= self.byte() << (8 * k); mask >>= 1
        return value

    def count(self, what_each: int = 1) -> int:
        """A number that says how many things follow: it cannot be more than the bytes that are left (each thing takes at least `what_each` of them)."""
        n = self.num()
        if n * what_each > len(self.b) - self.i + 8: raise Broken()
        return n

    def bits(self, n: int) -> list[bool]:
        out = []; b = 0
        for k in range(n):
            if k % 8 == 0: b = self.byte()
            out.append(bool(b & (0x80 >> (k % 8))))
        return out

    def digests(self, n: int) -> list[int | None]:
        everyone = self.byte()
        if (n * 4 if everyone else (n + 7) // 8) > len(self.b) - self.i: raise Broken()          # n digests need 4 bytes each (or n bits that say which ones): a header that says more than the bytes that are left lies, and no list of n is made for it
        defined = [True] * n if everyone else self.bits(n)
        return [struct.unpack("<I", self.take(4))[0] if d else None for d in defined]


def _final(folder: tuple, sizes: list[int]) -> int:
    """The size of what a folder unpacks to: the output that no coder passes on."""
    _coders, bind, _packed, nout = folder
    bound = {o for _i, o in bind}
    return sizes[next(o for o in range(nout) if o not in bound)]


def _streams(r: _R, h: Header) -> None:
    """A StreamsInfo block: where the packed data is, the folders, and how the files are cut out of them."""
    while True:
        t = r.num()
        if t == K_END: break
        if t == K_PACK:
            h.pack_pos = r.num(); n = r.count()
            while True:
                p = r.num()
                if p == K_END: break
                if p == K_SIZE: h.pack_sizes = [r.num() for _ in range(n)]
                elif p == K_CRC: r.digests(n)
                else: raise Broken()
        elif t == K_UNPACK:
            if r.num() != K_FOLDER: raise Broken()
            nf = r.count(2)
            if r.byte(): raise Unsupported()                             # the folders are kept in another place: nobody writes that
            for _ in range(nf):
                coders = []; nin_total = nout_total = 0
                for _c in range(r.count(2)):
                    mb = r.byte(); cid = r.take(mb & 0x0F)
                    if mb & 0x80: raise Unsupported()                    # "alternative methods": not used
                    nin, nout = (r.num(), r.num()) if mb & 0x10 else (1, 1)
                    props = r.take(r.num()) if mb & 0x20 else b""
                    coders.append((cid, nin, nout, props)); nin_total += nin; nout_total += nout
                if not coders or nin_total > 64 or nout_total > 64 or nout_total < 1: raise Broken()
                bind = [(r.num(), r.num()) for _ in range(nout_total - 1)]
                npacked = nin_total - len(bind)
                if npacked < 1: raise Broken()
                if npacked == 1: bound = {i for i, _o in bind}; packed = [next(i for i in range(nin_total) if i not in bound)]
                else: packed = [r.num() for _ in range(npacked)]
                h.folders.append((coders, bind, packed, nout_total))
            if r.num() != K_CODERS_UNPACK: raise Broken()
            h.unpack = [[r.num() for _ in range(f[3])] for f in h.folders]
            h.folder_crc = [None] * nf
            while True:
                p = r.num()
                if p == K_END: break
                if p == K_CRC: h.folder_crc = r.digests(nf)
                else: raise Broken()
        elif t == K_SUBSTREAMS:
            h.counts = [1] * len(h.folders); sized = False; read_crcs = None
            while True:
                p = r.num()
                if p == K_END: break
                if p == K_NUM_UNPACK: h.counts = [r.count() for _ in h.folders]
                elif p == K_SIZE:
                    h.sizes = []
                    for fi, c in enumerate(h.counts):
                        if c == 0: h.sizes.append([]); continue
                        total = _final(h.folders[fi], h.unpack[fi]); got = [r.num() for _ in range(c - 1)]
                        if sum(got) > total: raise Broken()
                        h.sizes.append(got + [total - sum(got)])
                    sized = True
                elif p == K_CRC:
                    need = sum(c for fi, c in enumerate(h.counts) if not (c == 1 and h.folder_crc[fi] is not None)); read_crcs = r.digests(need)
                else: raise Broken()
            if not sized:
                if any(c > 1 for c in h.counts): raise Broken()
                h.sizes = [[_final(f, u)] if c == 1 else [] for f, u, c in zip(h.folders, h.unpack, h.counts)]
            it = iter(read_crcs or [])
            h.crcs = [[h.folder_crc[fi]] if c == 1 and h.folder_crc[fi] is not None else [next(it, None) for _ in range(c)] for fi, c in enumerate(h.counts)]
        else: raise Broken()
    if not h.counts:
        h.counts = [1] * len(h.folders); h.sizes = [[_final(f, u)] for f, u in zip(h.folders, h.unpack)]; h.crcs = [[c] for c in (h.folder_crc or [None] * len(h.folders))]


def _plain_decoder(coders: list[tuple]):
    """A function that makes the decoder of a folder from its coders: (method, filters) -> an object with `decompress(data, max_length)`, `needs_input`, `eof`; or raises Locked or Unsupported. Only a coder alone, or one
    pre-filter in front of LZMA or LZMA2, is read."""
    ids = [c[0] for c in coders]
    if any(i == AES for i in ids): raise Locked()
    if len(coders) == 1 and ids[0] == COPY: return None
    main = coders[-1]; cid, props = main[0], main[3]
    chain = []
    if len(coders) == 2:
        if coders[0][0] not in FILTERS or cid not in (LZMA1, LZMA2): raise Unsupported()
        fid = FILTERS[coders[0][0]]
        chain.append({"id": fid, "dist": coders[0][3][0] + 1} if fid == lzma.FILTER_DELTA and coders[0][3] else {"id": fid})
    elif len(coders) != 1: raise Unsupported()
    if cid == LZMA2:
        if len(props) != 1 or props[0] > 40: raise Broken()
        p = props[0]; dict_size = 0xFFFFFFFF if p == 40 else (2 | (p & 1)) << (p // 2 + 11)
        if dict_size > max(limits.known_memory() // 4, 1 << 24): raise filetypes.TooBig(M.UNPACKS_TOO_BIG)
        return lambda: lzma.LZMADecompressor(format=lzma.FORMAT_RAW, filters=chain + [{"id": lzma.FILTER_LZMA2, "dict_size": dict_size}])
    if cid == LZMA1:
        if len(props) != 5: raise Broken()
        d = props[0]
        if d >= 9 * 5 * 5: raise Broken()
        lc, d = d % 9, d // 9; lp, pb = d % 5, d // 5; dict_size = max(struct.unpack("<I", props[1:5])[0], 4096)
        if dict_size > max(limits.known_memory() // 4, 1 << 24): raise filetypes.TooBig(M.UNPACKS_TOO_BIG)
        return lambda: lzma.LZMADecompressor(format=lzma.FORMAT_RAW, filters=chain + [{"id": lzma.FILTER_LZMA1, "dict_size": dict_size, "lc": lc, "lp": lp, "pb": pb}])
    if len(coders) != 1: raise Unsupported()
    if cid == BZIP2: return bz2.BZ2Decompressor
    if cid == DEFLATE: return _Deflate
    raise Unsupported()


class _Deflate:
    """zlib's raw deflate decoder with the same calls as the others (decompress, needs_input, eof)."""
    def __init__(self): self.d = zlib.decompressobj(-15)
    def decompress(self, data: bytes, max_length: int) -> bytes: return self.d.decompress(self.d.unconsumed_tail + data, max_length)
    @property
    def needs_input(self) -> bool: return not self.d.unconsumed_tail
    @property
    def eof(self) -> bool: return self.d.eof


class FolderStream:
    """The unpacked bytes of one folder, a piece at a time: `read(n)` gives up to n bytes (b"" at the end). More or fewer bytes than the header said, or a decoder that fails, is `Broken`. Looks at Stop for each piece."""
    def __init__(self, raw: bytes, start: int, packed: int, make, total: int):
        self.view = memoryview(raw)[start:start + packed]; self.at = 0; self.total = total; self.out = 0; self.buf = b""; self.make = make; self.dec = make() if make else None; self.done = False

    def _more(self) -> bytes:
        reading.check()
        if self.out >= self.total: self.done = True; return b""
        want = min(PIECE, self.total - self.out)
        if self.dec is None:                                                  # Copy
            piece = bytes(self.view[self.at:self.at + want]); self.at += len(piece)
            if len(piece) < want: raise Broken()
            self.out += len(piece); return piece
        try:
            if self.dec.needs_input:
                if self.at >= len(self.view) or getattr(self.dec, "eof", False): raise Broken()
                data = bytes(self.view[self.at:self.at + PIECE]); self.at += len(data)
            else: data = b""
            piece = self.dec.decompress(data, want)
        except (lzma.LZMAError, zlib.error, OSError, EOFError, ValueError): raise Broken() from None
        self.out += len(piece)
        if self.out > self.total: raise Broken()
        if not piece and self.dec.eof and self.out < self.total: raise Broken()
        return piece

    def read(self, n: int = -1) -> bytes:
        while (n < 0 or len(self.buf) < n) and not self.done:
            piece = self._more()
            if piece: self.buf += piece
        if n < 0: n = len(self.buf)
        out, self.buf = self.buf[:n], self.buf[n:]
        return out


class _Member:
    """One file cut out of a folder stream: `read` stops at the end of the file, and the check number of what was read is kept."""
    def __init__(self, folder: FolderStream, size: int): self.folder = folder; self.left = size; self.crc = 0

    def read(self, n: int = -1) -> bytes:
        n = self.left if n is None or n < 0 else min(n, self.left)
        data = self.folder.read(n) if n else b""
        if len(data) < n: raise Broken()
        self.left -= len(data); self.crc = zlib.crc32(data, self.crc)
        return data

    def drain(self) -> None:
        while self.left: self.read(min(self.left, PIECE))


# ---- the header -------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _decode_whole(raw: bytes, base: int, h: Header, fi: int, cap: int) -> bytes:
    """A packed header: the one folder of `h`, unpacked whole (it is held to `cap`)."""
    folder = h.folders[fi]; total = _final(folder, h.unpack[fi])
    if total > cap: raise Broken()
    make = _plain_decoder(folder[0])
    first = base + h.pack_pos + sum(h.pack_sizes[:sum(len(f[2]) for f in h.folders[:fi])])
    packed = h.pack_sizes[sum(len(f[2]) for f in h.folders[:fi])] if h.pack_sizes else 0
    if first < 0 or first + packed > len(raw): raise Broken()
    st = FolderStream(raw, first, packed, make, total); out = st.read(total)
    if len(out) != total: raise Broken()
    if h.folder_crc and h.folder_crc[fi] is not None and zlib.crc32(out) != h.folder_crc[fi]: raise Broken()
    return out


def read_header(raw: bytes) -> Header | None:
    """The file list of an archive held in memory (None for an archive with no files). Raises Broken, Locked or Unsupported."""
    if raw[:6] != SIG or len(raw) < 32: raise Broken()
    if zlib.crc32(raw[12:32]) != struct.unpack("<I", raw[8:12])[0]: raise Broken()            # the start header checks itself
    off, size, crc = struct.unpack("<QQI", raw[12:32])
    if size == 0: return None
    if off + size > len(raw) - 32: raise Broken()                                              # the header is at the end: a file that was cut off does not have it
    hdr = raw[32 + off:32 + off + size]
    if zlib.crc32(hdr) != crc: raise Broken()
    for _depth in range(4):                                                                    # a header that is itself packed (kEncodedHeader): at most a few levels
        r = _R(hdr); t = r.num()
        if t == K_HEADER: break
        if t != K_ENCODED: raise Broken()
        h = Header(); _streams(r, h)
        if not h.folders: raise Broken()
        hdr = _decode_whole(raw, 32, h, 0, HEADER_CAP)
    else: raise Broken()
    h = Header()
    while True:
        t = r.num()
        if t == K_END: break
        if t == K_MAIN_STREAMS: _streams(r, h)
        elif t == K_FILES:
            h.nfiles = r.count(1)
            while True:
                p = r.num()
                if p == K_END: break
                body = _R(r.take(r.num()))
                if p == K_EMPTY_STREAM: h.empty_stream = body.bits(h.nfiles)
                elif p == K_NAMES:
                    if body.byte(): raise Unsupported()
                    h.names = body.b[body.i:].decode("utf-16-le", "replace").split("\0")[:h.nfiles]
        elif t in (K_ARCH_PROPS, K_ADD_STREAMS): raise Unsupported()
        else: raise Broken()
    if not h.empty_stream: h.empty_stream = [False] * h.nfiles
    return h


def locations(h: Header) -> list[tuple[int, int, int]]:
    """For each folder: (where its packed data starts in the archive, how long it is, the first pack stream). Checked against the file by the caller."""
    out = []; pos = 32 + h.pack_pos; k = 0
    for f in h.folders:
        n = len(f[2]); out.append((pos, sum(h.pack_sizes[k:k + n]), k)); pos += out[-1][1]; k += n
    return out


# ---- the files --------------------------------------------------------------------------------------------------------------------------------------------------------------------

def unpack(up: "archives.Unpacker", wanted) -> Iterator["archives.Item"]:
    """The files of a 7z archive, one at a time, in the order of the archive (the same job as Unpacker._zip). Counters of the Unpacker say what was set aside."""
    try: h = read_header(up.raw)
    except Locked: up.members = 1; up.encrypted = 1; return                                    # a locked file list: nothing is known of the archive
    except Unsupported: up.members = 1; up.unsupported += 1; up.unreadable += 1; return
    except filetypes.TooBig: raise
    except (Broken, struct.error, UnicodeError, OverflowError, MemoryError, StopIteration, IndexError, ValueError): raise archives._Broken() from None
    if h is None: return
    try:
        if len(h.pack_sizes) < sum(len(f[2]) for f in h.folders): raise Broken()
        places = locations(h)
        if any(a < 32 or a + n > len(up.raw) for a, n, _k in places): raise Broken()
    except (Broken, ValueError, IndexError): raise archives._Broken() from None
    with_data = [k for k in range(h.nfiles) if not h.empty_stream[k]]
    up.expected = len(with_data)
    if len(with_data) != sum(h.counts): raise archives._Broken()
    cap = limits.media_budget()
    k_file = 0                                                                                 # which of the files with data comes next
    for fi, folder in enumerate(h.folders):
        n = h.counts[fi]; members = with_data[k_file:k_file + n]; k_file += n
        if n == 0: continue
        up.members += n; reading.check()
        total = _final(folder, h.unpack[fi])
        try: make = _plain_decoder(folder[0])
        except Locked: up.encrypted += n; continue
        except Unsupported: up.unsupported += n; up.unreadable += n; continue
        except Broken: raise archives._Broken() from None
        except filetypes.TooBig: up.too_big += n; continue
        if total > cap: up.too_big += n; continue                                              # more than may be unpacked: said before anything is unpacked
        start, packed, _k = places[fi]
        stream = FolderStream(up.raw, start, packed, make, total)
        try:
            for j, idx in enumerate(members):
                name = h.names[idx] if idx < len(h.names) else f"file{idx}"
                size = h.sizes[fi][j]; want = h.crcs[fi][j]
                mem = _Member(stream, size)
                data = up._file(name, mem, wanted, size)
                mem.drain()                                                                    # (what a file that is not read leaves is passed over, a piece at a time)
                if data is not None:
                    if want is not None and mem.crc != want: up.unreadable += 1; continue     # damaged inside: not used
                    yield archives.Item(archives.plain_name(name), name, data)
        except Broken: raise archives._Broken() from None
