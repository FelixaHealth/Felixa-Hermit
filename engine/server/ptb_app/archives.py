"""Archives: zip, gzip, bzip2, xz and tar files (also .tar.gz, .tar.bz2 and .tar.xz) are opened, and so are 7z (sevenzip.py, standard library) and rar (rar.py, the system's bsdtar in a sandbox), and the files inside are handed on one at a time. Standard library only (`zipfile`, `gzip`, `bz2`,
`lzma`, `tarfile`). Everything happens in memory: nothing is written to disk, and a name inside an archive is never used as a path (it is shown, at most, as a plain file name).

The iPhone export of WhatsApp is a zip with `_chat.txt` and the pictures and sounds of the chat; an Android export can be a zip too; a Telegram or Facebook download is a zip of folders. Which file in an archive is
the chat is decided by parsing._parse_archive: it reads each file that could hold text with the normal reader and keeps the one with the most messages. This module only opens the archive and hands the files on.

What it guards against (a "zip bomb" is a small archive that unpacks into more than any memory holds, or one that holds archives inside archives, again and again):
  - a file that unpacks to more than `limits.text_budget()` is not read (counted, and said);
  - all the files of one archive together may add up to `limits.unpack_total()`; when they would, the archive is stopped (`filetypes.TooBig`, and the plain words name the memory);
  - an archive inside an archive is opened `MAX_DEPTH` levels deep, no more (parsing._parse_archive counts the depth);
  - the size in the header of a member is not believed: the bytes that come out are counted as they come, a megabyte at a time, and the reading looks at `reading.check()` each time, so the person can stop it.
A file that is locked with a password, uses a compression that the standard library does not know, or is damaged is counted and set aside. Nothing is guessed.
"""
from __future__ import annotations
import bz2, gzip, io, lzma, re, tarfile, zipfile, zlib
from pathlib import PurePosixPath
from typing import Iterator, NamedTuple

from . import file_messages as M, filetypes, limits, reading

MAX_DEPTH = 4                           # an archive inside an archive: this many levels are opened (parsing._parse_archive)
CHUNK = 1 << 20                         # bytes taken out at a time; the reading looks at "stopped?" between two
HEAD = 64 * 1024                        # the start of a file that is looked at first, to see whether it is worth reading at all (a picture is not)
SINGLE = {"gzip": ".gz", "bzip2": ".bz2", "xz": ".xz"}
_JUNK_NAME = re.compile(r"(^|/)(__MACOSX/|\.DS_Store$|Thumbs\.db$|desktop\.ini$|\._)", re.I)          # the files that macOS and Windows add to an archive; they hold no chat and are not counted


class Item(NamedTuple):
    name: str          # a plain file name: no folder, no control character, at most 80 characters
    path: str          # the name as the archive has it (folders and all). Only used to rank files, never opened
    data: bytes


def plain_name(path: str) -> str:
    """The last part of a name in an archive, made fit to show: no folder (either kind of slash), no control character, at most 80 characters, never empty."""
    last = str(path).replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
    last = "".join(c if c.isprintable() else " " for c in last).strip()
    last = " ".join(last.split())
    return (last[:77] + "...") if len(last) > 80 else (last or "file")


class _Broken(Exception):
    """The archive (or the file inside it) cannot be opened."""


class _Watched(io.BytesIO):
    """The bytes of an archive, read so that a Stop is noticed also while a tar or compressed stream is read through (a file that is left out is read past, a block at a time, and never held)."""
    def read(self, size=-1):
        reading.check()
        return super().read(size)


class _Checked:
    """A stream that looks whether the person pressed Stop before each read (the tar reader reads ten kilobytes at a time, so a file that is only read past, however big once unpacked, can be stopped within a moment)."""
    def __init__(self, f): self.f = f
    def read(self, size=-1):
        reading.check()
        return self.f.read(size)
    def close(self):
        try: self.f.close()
        except Exception: pass


class _SafeTarInfo(tarfile.TarInfo):
    """A tar file can hold a long name, a long link name or a block of attributes as a record of its own, and the standard library reads such a record whole into memory, however big its header says it is (a few hundred bytes
    of tar.bz2 can say 120 MB and then take 2 GB). Real ones are a few hundred bytes; one over 1 MB is refused."""
    MAX_RECORD = 1 << 20

    @classmethod
    def fromtarfile(cls, tf):
        buf = tf.fileobj.read(tarfile.BLOCKSIZE)
        obj = cls.frombuf(buf, tf.encoding, tf.errors)
        obj.offset = tf.fileobj.tell() - tarfile.BLOCKSIZE
        if obj.type in (tarfile.GNUTYPE_LONGNAME, tarfile.GNUTYPE_LONGLINK, tarfile.XHDTYPE, tarfile.XGLTYPE, tarfile.SOLARIS_XHDTYPE) and obj.size > cls.MAX_RECORD:
            raise tarfile.ReadError("a header record that is far too big")
        return obj._proc_member(tf)


class _TooBigMember(Exception):
    """One file in an archive unpacks to more than may be held."""


def read_capped(f, cap: int) -> bytes:
    """All of a file-like, a megabyte at a time, as long as it stays under `cap` bytes (the bytes that come out are counted: the size in an archive header can lie). _TooBigMember beyond that."""
    buf = bytearray()
    while True:
        chunk = f.read(CHUNK)
        if not chunk: break
        buf += chunk
        if len(buf) > cap: raise _TooBigMember()
        reading.check()
    return bytes(buf)


def _read_member(zf: zipfile.ZipFile, info: zipfile.ZipInfo, cap: int) -> bytes:
    with zf.open(info) as f: return read_capped(f, cap)


def _opened(raw: bytes, kind: str):
    """The unpacked view of a gzip, bzip2 or xz file held in memory (every read checks whether the person pressed Stop)."""
    if kind == "gzip": return gzip.GzipFile(fileobj=_Watched(raw))
    return (bz2.BZ2File if kind == "bzip2" else lzma.LZMAFile)(_Watched(raw))


def decompress(raw: bytes, kind: str, cap: int) -> tuple[bytes, bool]:
    """(what a gzip, bzip2 or xz file holds, whether all of it came out). One stream, or several joined, as long as it stays under `cap` bytes. A file that is cut off, or has junk after its end, gives what came out
    before the damage and False; nothing at all (so not even the start is good) is damaged. (It is unpacked in pieces with `read1`: one big `read` would read on to the end of the file in the same call, and a damaged
    end would take the good start with it.)"""
    buf = bytearray()
    try:
        with _opened(raw, kind) as f:
            while True:
                chunk = f.read1(CHUNK)
                if not chunk: break
                buf += chunk
                if len(buf) > cap: raise _TooBigMember()
                reading.check()
    except (OSError, EOFError, lzma.LZMAError, zlib.error, ValueError):
        if not buf: raise _Broken() from None
        return bytes(buf), False
    return bytes(buf), True


def peek(raw: bytes, kind: str, n: int) -> bytes:
    """The first `n` bytes of what a gzip, bzip2 or xz file holds (fewer when the file holds fewer, or is cut off after them; none at all is damaged)."""
    got = bytearray()
    try:
        with _opened(raw, kind) as f:
            while len(got) < n:
                chunk = f.read1(n - len(got))
                if not chunk: break
                got += chunk
    except (OSError, EOFError, lzma.LZMAError, zlib.error, ValueError):
        if not got: raise _Broken() from None
    return bytes(got)


class Unpacker:
    """Opens one archive. `items(wanted)` gives its files one at a time (each is read when it is asked for and let go of by the caller). `wanted(path, head)` is asked first, with the first 64 KB of a file: a picture, a
    sound or a video is not read any further (a WhatsApp export of 3 GB of pictures and videos opens at once). After the loop, the counters say what was set aside."""

    def __init__(self, raw: bytes, kind: str, filename: str = ""):
        self.raw = raw; self.kind = kind; self.filename = filename
        self.members = 0            # files seen (folders, empty files and the files macOS adds are not counted)
        self.expected = 0           # how many files the archive has, when it says (a zip does; a tar or a compressed file is read as it comes)
        self.encrypted = 0          # locked with a password
        self.too_big = 0            # unpack to more than may be held
        self.unreadable = 0         # a damaged file, or a compression the standard library does not know
        self.unsupported = 0        # (also counted in `unreadable`) files packed in a way that is not read at all (a 7z method such as PPMd)
        self.total = 0              # bytes taken out so far (only the files that were read, not the ones left out by `wanted`)
        self.single_file = False    # a gzip, bzip2 or xz file that holds one file (not a tar file)
        self.cut_off = False        # the archive is damaged or cut off after the files that came out
        self.budget = limits.unpack_total()

    # ---- the files ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------
    def items(self, wanted=None) -> Iterator[Item]:
        try:
            if self.kind == "zip": yield from self._zip(wanted)
            elif self.kind == "7z": yield from self._sevenzip(wanted)
            elif self.kind == "rar": yield from self._rar(wanted)
            elif self.kind == "tar" or (self.kind in SINGLE and self._compressed_tar()): yield from self._tar(wanted)
            else: yield from self._single()
        except _Broken:
            self.cut_off = True
            raise filetypes.Unreadable(M.ARCHIVE_BROKEN) from None

    def _file(self, path: str, stream, wanted, size: int = 0) -> bytes | None:
        """The bytes of one file of the archive, or None when `wanted` does not want it or it cannot be read (counted). `size` is what the archive says the file is once unpacked. A file that is not wanted (a picture,
        a video) is not read past its start and is never "too big", however big it is; a file that is wanted and is over the memory share of a chat file is not read and is counted. Stops the whole archive when all its
        files together would be more than may be held."""
        cap = min(limits.text_budget(), self.budget - self.total)
        if cap <= 0: raise filetypes.TooBig(M.UNPACKS_TOO_BIG)
        try:
            head = stream.read(HEAD)
            if wanted is not None and not wanted(path, head): return None
            if size > limits.text_budget(): self.too_big += 1; return None                       # (the header says so; a header that lies is caught while the file is read)
            if len(head) > cap: raise _TooBigMember()
            data = head + read_capped(stream, cap - len(head)) if len(head) == HEAD else head
        except _TooBigMember:
            if self.budget - self.total < limits.text_budget(): raise filetypes.TooBig(M.UNPACKS_TOO_BIG) from None          # the archive as a whole is what ran out
            self.too_big += 1; return None
        except reading.Cancelled: raise
        except MemoryError: raise filetypes.TooBig(M.OUT_OF_MEMORY) from None
        except (OSError, EOFError, lzma.LZMAError, zlib.error, zipfile.BadZipFile, NotImplementedError, RuntimeError, ValueError, tarfile.TarError):
            self.unreadable += 1; return None
        self.total += len(data)
        return data

    def _zip(self, wanted) -> Iterator[Item]:
        try: zf = zipfile.ZipFile(io.BytesIO(self.raw))
        except (zipfile.BadZipFile, OSError, EOFError, ValueError, NotImplementedError): raise _Broken() from None
        with zf:
            try: infos = zf.infolist()
            except Exception: raise _Broken() from None
            self.expected = sum(1 for i in infos if not i.is_dir() and i.file_size)
            for info in infos:
                if info.is_dir() or not info.file_size or _JUNK_NAME.search(info.filename.replace("\\", "/")): continue
                self.members += 1; reading.check()
                if info.flag_bits & 0x1: self.encrypted += 1; continue
                try: f = zf.open(info)
                except (OSError, EOFError, zipfile.BadZipFile, NotImplementedError, RuntimeError, ValueError, zlib.error, lzma.LZMAError): self.unreadable += 1; continue
                with f: data = self._file(info.filename, f, wanted, info.file_size)
                if data is not None: yield Item(plain_name(info.filename), info.filename, data)

    def _sevenzip(self, wanted) -> Iterator[Item]:
        """The files of a 7z archive (sevenzip.py: standard library only, in memory, a piece at a time)."""
        from . import sevenzip
        yield from sevenzip.unpack(self, wanted)

    def _rar(self, wanted) -> Iterator[Item]:
        """The files of a RAR archive (rar.py: the system's own bsdtar, started with the bytes on its standard input, inside a sandbox with nothing it may write)."""
        from . import rar
        yield from rar.unpack(self, wanted)

    def _compressed_tar(self) -> bool:
        """Does a gzip, bzip2 or xz file hold a tar file? (Its first 512 bytes, once unpacked, say.)"""
        return filetypes._is_tar(peek(self.raw, self.kind, 512))

    def _tar(self, wanted, stream=None, skip=()) -> Iterator[Item]:
        """The files of a tar file, also a compressed one, in the order they come: read as a stream, so what is left out costs no memory. A compressed tar file is unpacked by `_opened` (a piece at a time, whatever
        the compression makes of it) and handed to the tar reader as a plain stream; the tar reader's own "r|*" unpacks the whole of whatever a block of input makes, and a few hundred bytes of bzip2 can make gigabytes.
        `stream` is another source of the same kind of stream (rar.py gives the tar stream that a started program makes of a RAR archive); `skip` names files that are set aside because they are locked."""
        inner = stream if stream is not None else _Checked(_opened(self.raw, self.kind) if self.kind in SINGLE else _Watched(self.raw))
        try:
            try: tf = tarfile.open(fileobj=inner, mode="r|", tarinfo=_SafeTarInfo)
            except (tarfile.TarError, OSError, EOFError, ValueError, lzma.LZMAError, zlib.error): raise _Broken() from None
            with tf:
                while True:
                    try: m = tf.next()
                    except (tarfile.TarError, OSError, EOFError, ValueError, lzma.LZMAError, zlib.error): raise _Broken() from None
                    if m is None: break
                    if not m.isreg() or not m.size or _JUNK_NAME.search(m.name.replace("\\", "/")) or m.name in skip: continue            # a folder, a link or a device is never followed
                    self.members += 1; reading.check()
                    f = tf.extractfile(m)
                    if f is None: self.unreadable += 1; continue
                    data = self._file(m.name, f, wanted, m.size)
                    if data is not None: yield Item(plain_name(m.name), m.name, data)
        finally: inner.close()

    def _single(self) -> Iterator[Item]:
        """A gzip, bzip2 or xz file that holds one file."""
        cap = min(limits.text_budget(), self.budget)
        try:
            data, whole = decompress(self.raw, self.kind, cap)
        except _TooBigMember: raise filetypes.TooBig(M.UNPACKS_TOO_BIG) from None
        self.members += 1; self.total += len(data); self.single_file = True; self.cut_off = not whole                  # one compressed file, not a folder of files: nothing to say about "which file"
        base = plain_name(self.filename)
        ext = SINGLE[self.kind]
        yield Item(base[:-len(ext)] if base.lower().endswith(ext) and len(base) > len(ext) else base, base, data)


# A file inside an archive that is not worth reading as a chat: a picture, a sound, a video, a program, a database, a font. (These are counted; a file Felixa cannot sort is "binary" and goes here too.) A Word, slides or
# LibreOffice file, a 7z archive and the like are not here: they are tried, and when nothing else in the archive is a chat their plain words are the answer ("This is a presentation with slides ...").
MEDIA_KINDS = frozenset(("image", "audio", "video", "program", "other", "binary"))          # (a database is not here: a chat.db inside an archive is read, see dbmessages.py)


def hint(path: str) -> int:
    """How much the name of a file in an archive says "this is the chat" (it only ranks files that are all read as chats; the content decides what is a chat): the iPhone export of WhatsApp, `_chat.txt`, and the
    Android one, "WhatsApp Chat with ...", count most."""
    base = PurePosixPath(str(path).replace("\\", "/")).name.lower()
    score = 0
    if base == "_chat.txt" or ("whatsapp" in base and "chat" in base): score += 4
    elif base in ("result.json", "messages.html", "conversation.json", "chat.txt", "chat.db", "sms.db", "msgstore.db", "chatstorage.sqlite"): score += 2
    elif any(w in base for w in ("chat", "message", "conversation")): score += 1
    return score
