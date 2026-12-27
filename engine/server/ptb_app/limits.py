"""What this computer can hold. The only size boundary of the upload that is left.

The owner asked for no limit on what can be uploaded: no size, count, page or time limit. So no fixed number decides any more. Two things remain, and both are about memory, because Felixa reads a file in memory
only (nothing of a chat is written to disk):

  1. the memory of this computer (`os.sysconf("SC_PHYS_PAGES")` times the page size). A share of it is the most that ONE file may take, as sent or once unpacked (`text_budget`, `media_budget`);
  2. an optional cap that the person who runs Felixa sets on purpose with PTB_MAX_UPLOAD_MB (unset, empty, 0 or not a number means none). It applies to the chat file or the pasted text of `POST /api/upload`.

The shares were measured, not guessed (made-up chats; 30 and 100 MB of text; Python 3.12 on a Mac): reading a chat takes about 7 times the size of the file in memory for JSON, 15 times for CSV and plain
lines, and up to 17 times for lines in the WhatsApp shape, at the peak. So a chat file (and an archive member, once unpacked) may take 1/64 of the memory: the peak is then about a third of it. A
picture or a voice file is only held and handed on (about 2 to 3 times its size at the peak), so it may take 1/8. On a computer with 48 GB that is 768 MB for a chat file and 6 GB for a picture or a
voice file; on one with 8 GB it is 128 MB and 1 GB.

When a file is bigger than that, the answer is 413 with plain words that name the memory. No megabyte figure is ever invented: a figure is named only when the owner set it (PTB_MAX_UPLOAD_MB). A computer
that cannot tell its memory (no `sysconf`) is taken to have FALLBACK_MEMORY, and `MemoryError` is answered in the same plain way.

Nothing here reads a file. Every function is cheap and is looked up again at each use, so that a test (or a change of PTB_MAX_UPLOAD_MB) takes effect at once.
"""
from __future__ import annotations
import os

from starlette import formparsers

TEXT_SHARE = 64                      # one chat file, as sent or once unpacked, may take 1/64 of the memory (reading it takes up to about 20 times its size at the peak)
MEDIA_SHARE = 8                      # one picture or voice file (and the whole request of several pictures) may take 1/8 of the memory (about 2 to 3 times its size at the peak)
UNPACK_TIMES = 4                     # all the files taken out of one archive, in all, may take this many times `text_budget` (each is read and let go of in turn; this only stops an archive of thousands of huge files)
STREAM_SHARE = 8192                  # a page of a PDF whose drawing instructions are more than 1/8192 of the memory once unpacked (6 MB on a computer with 48 GB) is skipped (see MIN_PAGE_STREAM); reading such a page takes about 50 times its size in memory and 1.7 s for each MB
MIN_PAGE_STREAM = 3 * 1024 * 1024    # ... but never less than this: a page of text needs a few KB, and a page full of drawing a few MB
MIN_BUDGET = 64 * 1024 * 1024        # a small or unknown computer still reads a file of this size
MIN_LINES = 100_000                  # ... and at least this many lines or rows of it
LINE_COST = 5400                     # memory per line that may be read: 1/5400 of the memory is about 9.5 million lines on a computer with 48 GB
ROW_COST = 6000                      # the same for a row of a table, a JSON list or an SMS backup
FALLBACK_MEMORY = 4 * 1024 ** 3      # taken for the memory of a computer that cannot say
OVERHEAD = 1_000_000                 # a request is a little bigger than the file in it (boundary lines and field headers)

# A file that arrives is kept in memory by the form reader, never in a temporary file on disk: `spool_max_size` 0 means "never roll over to a file". (It was once raised to 26 MB for pictures; a voice file of 50 MB
# was still written to disk.) The size of what arrives is counted and refused by main.SizeLimit.
formparsers.MultiPartParser.spool_max_size = 0


def physical_memory() -> int | None:
    """The memory of this computer in bytes, or None when it cannot be asked."""
    try:
        n = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except (AttributeError, ValueError, OSError):
        return None
    return n if n > 0 else None


def known_memory() -> int:
    return physical_memory() or FALLBACK_MEMORY


def text_budget() -> int:
    """The most one chat file may take, as sent or once unpacked (bytes)."""
    return max(MIN_BUDGET, known_memory() // TEXT_SHARE)


def media_budget() -> int:
    """The most one picture or voice file may take, and the most one request of pictures may carry (bytes)."""
    return max(MIN_BUDGET, known_memory() // MEDIA_SHARE)


DATABASE_SHARE = 16                  # one message database (SQLite) may take 1/16 of the memory as sent: opened from memory it takes about three times its size at the peak (measured with 64 MB and 400,000 messages)


def database_budget() -> int:
    """The most one message database may weigh as sent (bytes): 3 GB on a computer with 48 GB. A bigger one is answered like any file that is too big for the memory (dbmessages.py)."""
    return max(MIN_BUDGET, known_memory() // DATABASE_SHARE)


def unpack_total() -> int:
    """The most that all the files taken out of one archive may add up to (bytes)."""
    return text_budget() * UNPACK_TIMES


def page_stream() -> int:
    """The most a page of a PDF may draw with, once unpacked (bytes); a page with more is skipped, counted and said."""
    return max(MIN_PAGE_STREAM, known_memory() // STREAM_SHARE)


def text_chars() -> int:
    """The most text that may be taken out of a PDF, a Word file or a sheet (characters; one character takes 1 to 4 bytes)."""
    return text_budget() // 2


def lines() -> int:
    """The most lines of a text file that are read (from its end). A line takes about 1.8 KB at the peak (measured: 953,000 lines took 1.75 GB), so 1/5400 of the memory is about a third of it at the peak."""
    return max(MIN_LINES, known_memory() // LINE_COST)


def rows() -> int:
    """The most rows of a table, a JSON list or an SMS backup that are read (the first ones when the newest come first, else the last ones). A row takes 0.75 to 1.2 KB at the peak (measured)."""
    return max(MIN_LINES, known_memory() // ROW_COST)


def explicit_mb() -> float | None:
    """The cap that PTB_MAX_UPLOAD_MB sets on a chat file, in megabytes, as it was typed; None when it is unset, empty, 0, negative or not a number."""
    raw = (os.environ.get("PTB_MAX_UPLOAD_MB") or "").strip()
    try:
        mb = float(raw)
    except ValueError:
        return None
    return mb if mb > 0 and mb == mb and mb != float("inf") else None


def explicit_cap() -> int | None:
    """The same cap in bytes, or None."""
    mb = explicit_mb()
    return None if mb is None else int(mb * 1024 * 1024)


def upload_cap(container: bool = False) -> int:
    """The most `POST /api/upload` accepts, as sent: for a chat that is read as text (a text file, a web page, RTF, mail, a pasted text) the memory share of a chat file; for a container (an archive, a Word or Excel
    file, a PDF) the memory share of a picture, because most of what an archive holds is never read (the pictures and videos of a WhatsApp export are looked at by their first 64 KB). In both cases the cap that was set
    on purpose (PTB_MAX_UPLOAD_MB) is the smaller one when it is smaller. What is read out of a container is held to `text_budget` and `unpack_total` as it comes out (archives.py, filetypes.py)."""
    cap = explicit_cap(); base = media_budget() if container else text_budget()
    return min(cap, base) if cap is not None else base


def too_big_message_is_the_set_cap(container: bool = False) -> bool:
    """True when the cap that was set on purpose (and not the memory) is what limits an upload of this kind: then the words name its figure."""
    cap = explicit_cap()
    return cap is not None and cap <= (media_budget() if container else text_budget())


def body_cap(path: str) -> int | None:
    """The most a request body to `path` may carry (bytes), or None for the paths that have their own small cap (the JSON routes). The check of the text read from pictures sends back every message of the draft,
    so its body is as big as the text: it has the cap of a chat file, not the small one of the other JSON routes (a draft of a few hundred messages was more than that). The guard cannot tell a container from a
    text file before it reads the body, so for the upload it lets through what a container may be; the route then holds a text file to the smaller cap (main.upload)."""
    if path == "/api/upload": return upload_cap(True) + OVERHEAD
    if path == "/api/sources/upload": return max(upload_cap(True), media_budget()) + OVERHEAD          # a chat file or a voice file; the route holds each kind to its own cap
    if path == "/api/sources/restore": return text_budget() + OVERHEAD          # the device sends back what was read from an added file
    if path in ("/api/ocr", "/api/transcribe"): return media_budget() + OVERHEAD
    if path.startswith("/api/ocr/") and path.endswith("/confirm"): return text_budget() + OVERHEAD
    return None


def mb_text(mb: float) -> str:
    return f"{mb:g}"
