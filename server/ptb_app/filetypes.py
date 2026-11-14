"""What a file REALLY is, and the text inside the ones that hold text. No network, nothing kept, and never a word of the file in a message or a log.

Why this exists: the upload used to decode every file as text, whatever it was. A PDF made of page pictures became thousands of lines of binary garbage, and the chat reader took every
"something: something" fragment for a speaker, so the page said "8 messages" from "people" with names like `PYh“¥Ä�ÞOýŠ`. Now the CONTENT decides (the file name and the type the browser sent are
not used): `sniff` tells the kind, `read` gets the text out of the kinds that can hold a chat, and everything else is refused with a plain message that says what the file is and what to do.

  text   plain text in UTF-8, UTF-16 or Windows-1252 (the normal case); an old Windows or ISO code page (Polish, Russian ...) is found by its letters (`decode_old`); a text we cannot read -> refused
  pdf    %PDF                                                                       -> text with pypdf, page by page (if pypdf is installed); a PDF of page pictures has no text
  docx   zip with word/document.xml                                                 -> paragraphs and table rows, standard library only
  xlsx   zip with xl/workbook.xml                                                   -> the first sheet as CSV text, standard library only
  rtf    {\\rtf1 ...                                                                 -> the words (convert.rtf_text)
  html   a web page, or the HTML of a saved chat (Telegram Desktop)                 -> the visible words, or a table of who wrote what (convert.py)
  eml, mbox   mail                                                                  -> a table of who wrote what and when (convert.mail_table)
  emlx, mhtml, webarchive   one mail of Apple Mail, a page saved as one file by Chrome or Edge, a page saved by Safari   -> the mail table, or the words of the page (textshapes.py)
  odf, pptx   LibreOffice and PowerPoint files                                      -> the paragraphs, a sheet as CSV (odf.py)
  database    SQLite: Apple Messages, WhatsApp, Android SMS or any table of who/text/time   -> the conversation with the most messages, as a table (dbmessages.py)
  ole         old Word (.doc)                                                       -> its text through textutil, inside a sandbox (olddoc.py); old Excel, PowerPoint, Outlook and locked files get their own words
  zip, gzip, bzip2, xz, tar, 7z, rar   archives                                     -> opened, and the chat inside is read (archives.py, sevenzip.py, rar.py, parsing._parse_archive): `read` does not open them
  image  a picture                                                                  -> refused here with `offer: "ocr"`: the words in it can be read as pictures (ocr.py)
  other  zstd, sound, video, programs, books, Pages/Numbers/Keynote, or anything with NUL bytes, many control characters or many U+FFFD -> refused, each with its own plain message

Refusals are exceptions with a `code` the API sends: `no_text_in_file` (a file that can hold text but has none), `not_a_text_file` (everything else that is not text), `too_large` (more than the memory of this
computer can hold, see limits.py) and `unreadable`.
Word and Excel files are read with the standard library only (zipfile and xml), so they read the same whether or not python-docx or openpyxl is installed, and only the one part that holds the text is
opened. pypdf is the one optional library; without it a PDF is refused with a plain message and nothing is guessed.
There is no fixed size, page or time limit. A small file can still unpack into far more than it weighs, so what is unpacked is held to what this computer's memory can take (limits.py): the main part of a Word file
or a sheet to MAX_XML_BYTES, and a PDF page whose drawing instructions are bigger than MAX_PAGE_STREAM once unpacked is skipped, counted and said (a page of text needs a few KB). The text itself is cut to its last lines or
rows in parsing.py only when it is more than the memory can hold. A long read looks at `reading.check()` and says how far it is with `reading.report()`, so the person can see it and stop it."""
from __future__ import annotations
import os
import csv, io, logging, math, re, time, unicodedata, zipfile
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import NamedTuple
from xml.etree import ElementTree as ET

from . import convert, file_messages as M, limits, reading, textshapes

logging.getLogger("pypdf").setLevel(logging.ERROR)          # pypdf's own warnings are about the file's structure; this app logs counts only

# These three are None: the number comes from the memory of this computer (limits.py). A number here (a test sets one) is used as it is.
MAX_XML_BYTES: int | None = None      # the main part of a Word file or a sheet may not be bigger than this once unzipped (a "zip bomb" guard: a 0.4 MB file can unpack to 150 MB)
MAX_PAGE_STREAM: int | None = None    # a PDF page whose drawing instructions are bigger than this once unpacked is skipped (60 KB of PDF can unpack to 20 MB and 1 GB of memory); a page of text needs a few KB
MAX_TEXT_CHARS: int | None = None     # the text taken out of a PDF, Word file or sheet is cut here
JUNK_MAX = 0.02                       # more control characters or U+FFFD than this share of the text = not text
SAMPLE_HEAD, SAMPLE_TAIL = 400_000, 100_000      # how much of a long text is counted for the checks


def xml_cap() -> int:
    return MAX_XML_BYTES if MAX_XML_BYTES is not None else limits.text_budget()


def stream_cap() -> int:
    return MAX_PAGE_STREAM if MAX_PAGE_STREAM is not None else limits.page_stream()


def chars_cap() -> int:
    return MAX_TEXT_CHARS if MAX_TEXT_CHARS is not None else limits.text_chars()


class Unreadable(Exception):
    """The content is not a conversation this app can read. The message is plain language and never contains the content. `code` is what the API sends.
    `offer` is "ocr" when the words in the file can be read as pictures on this computer (a picture, a PDF of page pictures; see ocr.py), or "transcribe" for a sound or a video (the speech in it can be turned into
    text on this computer; see transcribe.py); `pictures` and `pages` say how many pages of a PDF are pictures."""
    code = "unreadable"

    def __init__(self, message: str = "", offer: str | None = None, pictures: int = 0, pages: int = 0):
        super().__init__(message); self.offer = offer; self.pictures = pictures; self.pages = pages


class NoTextInFile(Unreadable):
    """A kind of file that can hold text (a PDF, a Word file, a sheet) but this one has none, for example a PDF that is only pictures of pages."""
    code = "no_text_in_file"


class NotATextFile(Unreadable):
    """A program, an archive or any other file that is not text."""
    code = "not_a_text_file"


class TooBig(Unreadable):
    """More than the memory of this computer can hold (limits.py), as sent or once unpacked. The API answers 413."""
    code = "too_large"


class IsAPicture(Unreadable):
    """A picture (a screenshot of a chat, a photo of a chat). It holds no text, but the words in it can be read on a Mac (ocr.py): the answer carries `offer: "ocr"`."""
    code = "is_a_picture"


@dataclass
class Extracted:
    text: str
    kind: str                                   # "text", "pdf", "docx" or "xlsx"
    warnings: list[str] = field(default_factory=list)
    picture_pages: int = 0                      # PDF pages with no text (pictures)
    pages: int = 0                              # PDF pages read
    image_pages: int = 0                        # PDF pages that hold a picture (with or without a text layer)


# ---- what is it? ------------------------------------------------------------------------------------------------------------------------------------------------------------------------

_JUNK = re.compile("[\x00-\x08\x0e-\x1f\x7f-\x9f�\ud800-\udfff-]")          # control characters (not tab, line breaks or form feed), U+FFFD, lone surrogates, private use
_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_ZIP = (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")
_PROGRAMS = (b"\x7fELF", b"\xca\xfe\xba\xbe", b"\xfe\xed\xfa\xce", b"\xfe\xed\xfa\xcf", b"\xce\xfa\xed\xfe", b"\xcf\xfa\xed\xfe")
_OTHER = (b"\x1a\x45\xdf\xa3",)                                                                                  # Matroska and WebM: a video (or a sound) container
_OTHER_ASCII = (b"wOFF", b"wOF2", b"OTTO", b"bplist00")                                                         # made of letters: a font or a list of settings only if a byte that is not text follows (else it could be a speaker called "OTTO")
_SOUND_ASCII = (b"OggS", b"fLaC")                                                                                 # a sound only if a byte that is not text follows (a speaker may be called "OggS")
_AUDIO_BRANDS = (b"M4A ", b"M4B ", b"M4P ", b"F4A ", b"F4B ")                                                    # the brand after "ftyp" of a sound in an MP4 container


def _is_pdf(raw: bytes) -> bool:
    return raw[:1024].lstrip(b"\xef\xbb\xbf\x00 \t\r\n\x0c").startswith(b"%PDF-")


def _is_rtf(raw: bytes) -> bool:
    return raw[:64].lstrip(b"\xef\xbb\xbf \t\r\n").startswith(b"{\\rtf")


def _is_image(raw: bytes) -> bool:
    h = raw[:16]
    if h.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF87a", b"GIF89a", b"II*\x00", b"MM\x00*", b"8BPS")): return True
    if h[:4] == b"RIFF" and raw[8:12] == b"WEBP": return True
    if raw[4:8] == b"ftyp" and raw[8:12] in (b"heic", b"heix", b"hevc", b"hevx", b"mif1", b"msf1", b"avif", b"avis"): return True
    if h[:4] == b"\x00\x00\x01\x00" and h[4:6] != b"\x00\x00" and len(raw) > 22: return True                        # .ico
    if h[:2] == b"BM" and len(raw) > 30 and raw[6:10] == b"\x00\x00\x00\x00" and int.from_bytes(raw[14:18], "little") in (12, 40, 52, 56, 64, 108, 124): return True      # .bmp (two letters alone could be a name)
    return False


def _is_tar(raw: bytes) -> bool:
    """A tar file starts with a 512-byte header whose check number (the sum of its bytes, the check field counted as spaces) is written in octal at 148. Nothing else looks like that by chance."""
    if len(raw) < 512 or raw[0] == 0: return False
    blk = raw[:512]
    try: stored = int(blk[148:156].split(b"\x00")[0].strip() or b"x", 8)
    except ValueError: return False
    return stored == sum(blk[:148]) + 8 * 32 + sum(blk[156:])


_AMR_HEADS = (b"#!AMR\n", b"#!AMR-WB\n", b"#!AMR_MC1.0\n", b"#!AMR-WB_MC1.0\n")


def _is_amr(raw: bytes) -> bool:
    """A sound in the AMR format (voice messages from some phones): a line of letters and then frames of bytes that are not text. A text that starts with "#!AMR" is not one unless it goes on in bytes that are not text."""
    for head in _AMR_HEADS:
        if raw.startswith(head): return any(c < 0x20 and c not in b"\t\n\r" or c >= 0x80 for c in raw[len(head):len(head) + 32])
    return False


def _binary_kind(raw: bytes) -> str | None:
    """The kind of a file that is made of bytes that are not text and is not a picture, a PDF or a zip: "gzip" is handled by the caller. One of "xz", "bzip2", "7z", "rar", "zstd", "tar" (archives), "audio", "video",
    "program", "database", "webarchive", "other"; None when the start tells nothing (the text checks decide then)."""
    h = raw[:16]
    if h.startswith(b"\xfd7zXZ\x00"): return "xz"
    if h[:3] == b"BZh" and h[3:4].isdigit() and raw[4:10] == b"1AY&SY": return "bzip2"
    if h.startswith(b"7z\xbc\xaf\x27\x1c"): return "7z"
    if h.startswith(b"Rar!\x1a\x07"): return "rar"
    if h.startswith(b"\x28\xb5\x2f\xfd"): return "zstd"
    if h.startswith(b"SQLite format 3\x00"): return "database"
    if h.startswith(_PROGRAMS): return "program"
    if h[:2] == b"MZ" and len(raw) > 0x44:                                                                           # a Windows program
        off = int.from_bytes(raw[0x3c:0x40], "little")
        if 0 < off < len(raw) - 4 and raw[off:off + 4] == b"PE\x00\x00": return "program"
    if raw[4:8] == b"ftyp": return "audio" if raw[8:12] in _AUDIO_BRANDS else "video"                                # mp4, mov, m4a
    if h[:4] == b"RIFF" and raw[8:12] == b"WAVE": return "audio"
    if h[:4] == b"RIFF" and raw[8:12] == b"AVI ": return "video"
    if len(h) > 4 and h[:3] == b"ID3" and h[3] in (2, 3, 4) and h[4] == 0: return "audio"                          # mp3 with a tag
    if h[:4] == b"FORM" and raw[8:12] in (b"AIFF", b"AIFC"): return "audio"
    if h[:4] == b"caff" and h[4:6] == b"\x00\x01" or h[:4] == b".snd" and h[4:5] == b"\x00" or _is_amr(raw): return "audio"           # (the header of each has a byte that is not text, or is followed by one: a chat that starts with "caffeine" or ".sndbox" is a chat)
    if h[:4] in (b"\x00\x00\x01\xba", b"\x00\x00\x01\xb3") or h[:4] == b"FLV\x01": return "video"
    if h.startswith(_OTHER): return "video"
    if textshapes.is_webarchive(raw): return "webarchive"                                                           # a page saved by Safari (a binary property list)
    for sig in _SOUND_ASCII + _OTHER_ASCII:
        if h.startswith(sig) and len(raw) > len(sig) and (raw[len(sig)] < 0x20 and raw[len(sig)] not in b"\t\n\r" or raw[len(sig)] >= 0x80): return "audio" if sig in _SOUND_ASCII else "other"
    if textshapes.sound_frame(raw): return "audio"                                                                  # MPEG audio with no tag, AAC, Windows Media, MIDI (the first frame is checked, and the next one)
    if _is_tar(raw): return "tar"
    return None


def _zip_kind(raw: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as zf: names = set(zf.namelist())
    except Exception:
        return "zip"
    if "word/document.xml" in names: return "docx"
    if "xl/workbook.xml" in names: return "xlsx"
    if "ppt/presentation.xml" in names: return "pptx"
    if "mimetype" in names:                                                                                      # an OpenDocument file (LibreOffice, OpenOffice) says what it is in its first file
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as zf: head = zf.read("mimetype")[:100]
        except Exception: head = b""
        if head.startswith(b"application/vnd.oasis.opendocument."): return "odf"
        if head.startswith(b"application/epub+zip"): return "epub"                                                  # a book
    if "Index.zip" in names or any(n.endswith(".iwa") for n in names) or (("index.xml" in names or "index.xml.gz" in names) and any(n.startswith("QuickLook/") or n.startswith("thumb") for n in names)): return "iwork"                            # Pages, Numbers and Keynote
    return "zip"


def decode_raw(raw: bytes) -> str:
    """The characters of a text file, before any clean-up: UTF-16 with a byte order mark, else UTF-8 (a mark is dropped), else an old single-byte code page (see `decode_old`)."""
    return decode_checked(raw)[0]


def decode_checked(raw: bytes) -> tuple[str, bool]:
    """(the characters of a text file, whether they can be trusted). Only a file in an old code page (not UTF-8, not UTF-16) can come back False: its letters are neither Windows-1252 nor any other code page we try."""
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        try: return raw.decode("utf-16"), True
        except UnicodeError: return raw[:len(raw) // 2 * 2].decode("utf-16", "replace"), True
    try: return raw.decode("utf-8-sig"), True
    except UnicodeDecodeError: return decode_old(raw)


# ---- old code pages ---------------------------------------------------------------------------------------------------------------------------------------------------------------------
# A chat saved by Notepad on a Windows computer is in the code page of the language ("ANSI"): Windows-1250 for Polish or Croatian, Windows-1251 for Russian. Read as Windows-1252 the Polish letters become
# symbols inside words ("Za¿ó³ciæ") and the Russian text becomes words of accented Latin letters only ("Îëåã"). WINDOWS-1252 IS THE ANSWER, as it always was, unless the letters show that the text is not
# Western (`_not_western`): most of the words have no plain letter at all (Russian, Greek, Hebrew, Arabic), or two or more symbols stand INSIDE words that another code page reads as letters ("Ma³gorzata").
# One or two symbols next to letters prove nothing: a Western text has "°C", "m²", "m³", "3º", "d´accord" and "col·legi" (measured on 960 made-up files, see tests/test_audit4_files.py). Only when the
# letters are clearly not Western, the first group of code pages (below) with one that gives letters of ONE script, in natural case, with almost no symbols inside words, wins. A text whose letters fit nothing
# is refused when they are clearly not Western, and read as Windows-1252 otherwise: a wrong name is worse than no chat, but a Western chat is never refused or changed for a symbol.

OLD_LATIN = (("cp1250", "iso8859_2"), ("cp1254", "iso8859_9"), ("cp1257", "iso8859_13"))          # Central European, Turkish, Baltic: the first group that fits wins (only tried when the text is clearly not Western)
OLD_OTHER = (("cp1253", "iso8859_7"), ("cp1255", "iso8859_8"), ("cp1256", "iso8859_6"), ("cp1251", "koi8_r", "cp866", "iso8859_5", "koi8_u"))          # Greek, Hebrew, Arabic, Cyrillic: exactly one group has to fit
OLD_GROUPS = OLD_LATIN + OLD_OTHER
OLD_SAMPLE = 120_000                  # the letters of this many bytes decide (the start and the end of the file)
_QUOTES = frozenset("“”„‘’‚–—…•‹›«»€™")          # typographic marks that stand next to letters in any text; every other symbol next to a letter counts as one inside a word (a Western text has few: "m²", "°C")
_WORDS = re.compile(r"[^\W\d_]{2,}")
_PLAIN_LETTER = re.compile(r"[A-Za-z]")
SYMBOLS_MAX = 0.01                    # symbols next to letters per letter that a text may have and still be in the right code page
ALL_HIGH_MAX = 0.3                    # share of the words of a Latin text that have no ASCII letter at all (a Western text has "à" and "é" alone now and then; Russian read as Windows-1252 has all of them)
SWAPS_MIN = 3                         # symbols inside words that another code page reads as letters: at least this many ...
SWAPS_RATE = 0.003                    # ... and at least this many per letter (Polish read as Windows-1252 has about 0.02; a Western text has none, also with "m³", "°C" or "d´accord")
EDGE_MIN = 3                          # or, next to a letter at the start or the end of a word ("učiteľ" read as "učite¾", Slovak): at least this many of these symbols, of at least 2 kinds, ...
EDGE_RATE = 0.01                      # ... and at least this many per letter


def _letter(ch: str) -> bool:
    return unicodedata.category(ch) in ("Lu", "Ll", "Lt", "Lo")          # (not the modifier letters: "ˇ" is a mark, and "·" must stay a symbol)


def _swap_chars(pages: tuple) -> frozenset:
    """The characters that Windows-1252 shows as a symbol (or not at all) where one of `pages` has a letter: "³" for "ł", "¿" for "ż", "¹" for "ą" in Polish. A Western text does not put these inside a word.
    "´" and "·" are not among them: they stand inside words in Western texts ("d´accord", "col·legi") and are the same mark in the other pages."""
    out = set()
    for b in range(0x80, 0x100):
        w = bytes([b]).decode("cp1252", "replace")
        if not _letter(w) and any(_letter(bytes([b]).decode(p, "replace")) for p in pages): out.add(w)
    return frozenset(out)


_SWAPS = _swap_chars(OLD_LATIN[0]) - _QUOTES          # (« and » are quotes in any Western text)
_EDGE = frozenset(c for c in _SWAPS if c not in "¿¡®©³¹")          # the ones that are also next to a letter in a Western text: "¿Qué", "m³", "Acme®", "word¹"


class Look(NamedTuple):
    sym: float          # symbols next to letters, per letter
    bad: int            # how many symbols next to letters (or U+FFFD, or C1 control characters)
    inside: int         # of those, how many have a letter on BOTH sides ("po³owa"): a Western text has "m²" and "°C", never this
    high: float         # share of the words that have no ASCII letter at all
    low: float          # share of the cased letters that are small
    top: str            # the script most letters are in
    share: float        # that script's share of the letters
    letters: int = 0    # how many letters that are not plain ASCII ones
    swaps: int = 0      # symbols inside words that another code page reads as letters ("Ma³gorzata"): see `_swap_chars`
    edge: int = 0       # symbols of that kind (`_EDGE`) next to a letter on one side or both
    kinds: int = 0      # how many different ones of those
    total: int = 0      # how many letters of all (plain ones too)


def _look(text: str) -> Look:
    """Count the non-ASCII characters of `text`. A word that mixes ASCII letters with letters of another script (Polish read as Windows-1251) counts as symbols. Every letter of the Latin-1 block is Latin
    (the name of "º" and "µ" says "ordinal indicator" and "micro sign", which once made a Spanish chat with "3º" look like a text in another script)."""
    letters = bad = inside = lower = upper = swaps = 0; scripts: Counter = Counter(); edge: Counter = Counter()
    for i, ch in enumerate(text):
        if ch < "\x80": continue
        cat = unicodedata.category(ch)
        if cat in ("Lu", "Ll", "Lt", "Lo"):
            letters += 1; lower += ch.islower(); upper += ch.isupper()
            if ch < "\u0250": scripts["LATIN"] += 1
            else:
                try: scripts[unicodedata.name(ch).split(" ", 1)[0]] += 1
                except ValueError: scripts["?"] += 1
            continue
        before, after = (text[i - 1:i].isalpha() if i else False), text[i + 1:i + 2].isalpha()
        if ch in _SWAPS and before and after: swaps += 1
        if ch in _EDGE and (before or after): edge[ch] += 1
        if ch == "\ufffd" or cat == "Cc": bad += 1; inside += 1          # (a control character from the C1 block is never part of a text)
        elif (cat[0] in "NSP" or cat == "Lm") and ch not in _QUOTES and not "\u0370" <= ch < "\u0700":          # (the commas, question marks and accents of Greek, Cyrillic, Hebrew and Arabic are not symbols)
            if before and after: bad += 1; inside += 1
            elif before or (after and ch not in "¿¡"): bad += 1          # (a Spanish "¿" starts a word)
    words = _WORDS.findall(text); allhigh = mixed = 0
    top, n = scripts.most_common(1)[0] if scripts else ("", 0)
    for w in words:
        if w.isascii(): continue
        if not any(c.isascii() for c in w): allhigh += 1
        elif top not in ("LATIN", "") and any(c.isascii() and c.isalpha() for c in w) and any(not c.isascii() for c in w): mixed += 1
    return Look((bad + mixed) / max(1, letters + bad), bad + mixed, inside + mixed, allhigh / max(1, len(words)), lower / max(1, lower + upper), top, n / max(1, letters), letters, swaps, sum(edge.values()), len(edge), letters + len(_PLAIN_LETTER.findall(text)))


def _not_western(look: Look) -> bool:
    """Do the letters of the Windows-1252 reading show that the text is NOT Western? Two signs, and only these: most of the words have no plain letter at all (the letters of another script, read as accented Latin
    ones), or at least SWAPS_MIN symbols stand inside words that another code page reads as letters, and they are at least SWAPS_RATE of the letters ("Ma³gorzata", "mo¿e", "po³udnie"), or a few of these symbols
    of at least two kinds stand at the start or the end of words ("učite¾", "¼ubomír"). One or two symbols next to letters ("°C", "m²", "3º", "d´accord") prove nothing: they are in any Western text."""
    return look.high > ALL_HIGH_MAX or (look.swaps >= SWAPS_MIN and look.swaps >= SWAPS_RATE * look.total) or (look.edge >= EDGE_MIN and look.kinds >= 2 and look.edge >= EDGE_RATE * look.total)


def _fits(look: Look) -> bool:
    """Do the letters look like a text in the code page they were read with (a page that is not Windows-1252)? They must be one script, in natural case, with almost no symbols next to them."""
    if look.bad and look.sym > SYMBOLS_MAX: return False          # (a text of fewer than 100 letters may have none)
    if look.share < 0.95: return False
    if look.top == "LATIN": return look.high <= ALL_HIGH_MAX
    return look.low >= 0.75 if look.top in ("CYRILLIC", "GREEK") else True          # natural case: mostly small letters (a code page that puts capitals where small letters are is the wrong one)


_SURROGATE_PAIR = rb"\xed([\xa0-\xaf])([\x80-\xbf])\xed([\xb0-\xbf])([\x80-\xbf])"          # CESU-8: an emoji written as two 3-byte halves (some Android and Java exports)
DAMAGED_MIN = 8                       # a damaged UTF-8 text has at least this many good non-ASCII characters ...
DAMAGED_MAX = 0.1                     # ... and fewer damaged bytes than this share of them (a text in an old code page has almost only damaged bytes)


def _surrogates_to_utf8(m: re.Match) -> bytes:
    hi = 0xD000 | ((m.group(1)[0] & 0x3F) << 6) | (m.group(2)[0] & 0x3F); lo = 0xD000 | ((m.group(3)[0] & 0x3F) << 6) | (m.group(4)[0] & 0x3F)
    return chr(0x10000 + ((hi - 0xD800) << 10) + (lo - 0xDC00)).encode("utf-8")


def _damaged_utf8(raw: bytes) -> str | None:
    """The text when `raw` is UTF-8 with a few bad bytes (a damaged byte, a last character cut in two, emoji as surrogate pairs): bad bytes become U+FFFD. None when it is not UTF-8: then (nearly) every non-ASCII byte is bad."""
    if raw.isascii(): return None
    text = re.sub(_SURROGATE_PAIR, _surrogates_to_utf8, raw).decode("utf-8", "replace")
    bad = text.count("\ufffd"); good = sum(1 for c in text if c >= "\x80" and c != "\ufffd")
    return text if good >= DAMAGED_MIN and bad <= DAMAGED_MAX * good else None


def decode_old(raw: bytes) -> tuple[str, bool]:
    """(the text, True) for a file that is not UTF-8: Windows-1252 (the answer unless the letters show that it is not Western, see `_not_western`), or the old code page whose letters fit best (see above).
    (the Windows-1252 text, False) when the letters look like nothing we know (a Greek or Hebrew text that fits two pages, a damaged one, or a Chinese, Japanese or Korean text whose characters are not clearly one language's): the
    upload is refused with plain words then."""
    damaged = _damaged_utf8(raw)
    if damaged is not None: return damaged, True          # a UTF-8 text with a damaged byte, a cut-off last character or emoji written as surrogate pairs: it is UTF-8, not an old code page
    cjk = east_asian_encoding(raw)
    if cjk: return raw.decode(cjk, "replace"), True       # a Chinese, Japanese or Korean text: read when it decodes end to end, in ONE of these code pages, with characters that language really uses (see `east_asian_encoding`)
    head = raw if len(raw) <= OLD_SAMPLE else raw[:OLD_SAMPLE * 2 // 3] + raw[-OLD_SAMPLE // 3:]
    base = _look(head.decode("cp1252", "replace"))
    if not _not_western(base): return raw.decode("cp1252", "replace"), True          # the normal case, and the answer whenever it is not clear: a Western text, with any "m²", "°C", "3º" or "d´accord"
    def best_of(group):
        best = None
        for order, page in enumerate(group):
            look = _look(head.decode(page, "replace"))
            if not _fits(look): continue
            score = (round(look.sym, 4), -look.low if look.top == "CYRILLIC" else 0, order)          # fewest symbols; then (Cyrillic only) the most small letters; then the page listed first
            if best is None or score < best[0]: best = (score, page)
        return best[1] if best else None
    for group in OLD_LATIN:
        page = best_of(group)
        if page: return raw.decode(page, "replace"), True
    found = [page for page in map(best_of, OLD_OTHER) if page]
    if len(found) == 1: return raw.decode(found[0], "replace"), True
    if found: return raw.decode("cp1252", "replace"), False          # two groups fit (Greek and Hebrew letters can both look like small Russian ones in a short text): a wrong name is worse than none
    return raw.decode("cp1252", "replace"), not (base.high > 0.5 or _east_asian(raw))          # clearly not Western (words of accented letters only; a Chinese, Japanese or Korean text): refused. Else as it was before


def _guess_utf16(body: bytes) -> str | None:
    """UTF-16 with no byte order mark: mostly letters from the first 256 characters, so every other byte is a NUL. Anything else with NUL bytes is not text."""
    n = len(body) // 2
    if n < 2: return None
    odd0, even0 = body[1::2].count(0), body[0::2].count(0)
    enc = "utf-16-le" if odd0 > 0.3 * n and even0 < 0.05 * n else "utf-16-be" if even0 > 0.3 * n and odd0 < 0.05 * n else None
    if enc is None: return None
    try: return body[:n * 2].decode(enc)
    except UnicodeError: return None


def junk_share(text: str) -> float:
    """The share of control characters (not tab or line breaks), U+FFFD, lone surrogates and private-use characters. Counted on the start and the end of a long text."""
    if not text: return 0.0
    sample = text if len(text) <= SAMPLE_HEAD + SAMPLE_TAIL else text[:SAMPLE_HEAD] + text[-SAMPLE_TAIL:]
    return len(_JUNK.findall(sample)) / len(sample)


def letter_share(text: str) -> float:
    """Letters among the characters that are not white space."""
    sample = text if len(text) <= SAMPLE_HEAD else text[:SAMPLE_HEAD]
    chars = [c for c in sample if not c.isspace()]
    return sum(1 for c in chars if c.isalpha()) / len(chars) if chars else 0.0


def _word_share(text: str) -> float:
    """Letters and digits among the characters that are not white space or the signs of a date and a time."""
    sample = text if len(text) <= SAMPLE_HEAD else text[:SAMPLE_HEAD]
    chars = [c for c in sample if not c.isspace()]
    return sum(1 for c in chars if c.isalnum()) / len(chars) if chars else 0.0


def looks_binary(raw: bytes) -> bool:
    """True when the bytes are not text: NUL bytes (except UTF-16 text), or after decoding more than 2 percent control characters or U+FFFD, or UTF-16 that decodes to mostly non-letters."""
    body = raw.rstrip(b"\x00")                                              # NULs that pad the end of a file are harmless
    if not body: return bool(raw)                                           # nothing but NULs is not text (an empty file is "empty", handled later)
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")): text, wide = decode_raw(raw), True
    elif b"\x00" in body:
        text = _guess_utf16(body)
        if text is None: return True
        wide = True
    else: text, wide = decode_raw(body), False
    if junk_share(text) > JUNK_MAX: return wide or _is_utf8(body) or not _east_asian(body)          # (U+FFFD in a text that is valid UTF-8 is damage; the same bytes in a Chinese code page are letters)
    return wide and _word_share(text) < 0.4                                # random bytes read as UTF-16 give symbols and rare characters, not the letters of a language (digits count: a chat of dates and times)


def _is_utf8(body: bytes) -> bool:
    try: body.decode("utf-8")
    except UnicodeDecodeError: return False
    return True


def _east_asian(body: bytes) -> bool:
    """True when the bytes are a text in a Chinese, Japanese or Korean code page: they read from end to end in one of them, and mostly as ideographs, kana or hangul. Such a file is text we cannot read (it is
    refused with `LETTERS_NOT_READ`), not a program."""
    sample = body[:200_000]
    for enc in ("gbk", "big5", "cp932", "cp949"):
        try: t = sample.decode(enc)
        except UnicodeDecodeError:
            try: t = sample[:-1].decode(enc)          # (the sample may end in the middle of a character)
            except UnicodeDecodeError: continue
        wide = [c for c in t if ord(c) > 0x2FFF and not 0xFF61 <= ord(c) <= 0xFF9F]          # (not the half-width katakana: cp932 reads the accented bytes of a Western text as these)
        if len(wide) >= 8 and len(wide) >= 0.5 * sum(1 for c in t if not c.isascii()): return True
    return False


# The characters a language uses most (about a hundred each): the test that tells which code page a Chinese, Japanese or Korean text is in. Every one of these code pages decodes the bytes of the others without an error
# (Shift-JIS read as GBK is valid GBK), so "it decodes" proves nothing: the characters have to be the ones the language uses. A text in the wrong code page gives rare characters, about 2 in 100 of them in these sets.
_ZH_SIMPLE = frozenset("的一是不了人我在有他这中大来上国个到说们为子和你地出道也时年得就那要下以生会自着去之过家学对可她里后小么心多天而能好都然没日于起还发成事只作当想看文无开手十用主行方又如前所本见经头面公同三已老从动两长知民样现分将外但身些与高意进把法此实回二理美点月明其种声全工话儿者向情部正名定女问力机给等几很业最间新什打便位因重被走电四第门相次东政海口使教西再平真听世气信北少关并内加化由却代军产入先山无吗吧呢啊嗯谢请吃饭晚今")
_ZH_TRAD = frozenset("的一是不了人我在有他這中大來上國個到說們為子和你地出道也時年得就那要下以生會自著去之過家學對可她裡後小麼心多天而能好都然沒日於起還發成事只作當想看文無開手十用主行方又如前所本見經頭面公同三已老從動兩長知民樣現分將外但身些與高意進把法此實回二理美點月明其種聲全工話兒者向情部正名定女問力機給等幾很業最間新什打便位因重被走電四第門相次東政海口使教西再平真聽世氣信北少關並內加化由卻代軍產入先山無嗎吧呢啊嗯謝請吃飯晚今")
_KO_COMMON = frozenset("이다는에의가을를은한하고지서로도있어아나요해그사대리기시인것말었습니까네야좋안뭐오우주수보내자제일부같된러전위정거면라과마구모동소비성게만너저들했건많디감합세잘신당점심날녕")
EAST_ASIAN_ENCODINGS = ("cp932", "euc_jp", "cp949", "gbk", "big5")          # (Korean EUC-KR is a part of cp949; GB2312 is a part of GBK; Shift-JIS is a part of cp932)
KANA_MIN, HANGUL_MIN, COMMON_MIN, IDEOGRAPHS_MIN = 0.25, 0.8, 0.15, 8


def east_asian_encoding(body: bytes) -> str | None:
    """The code page of a text in Chinese (GBK or Big5), Japanese (Shift-JIS or EUC-JP) or Korean (cp949, EUC-KR), or None. Only when ALL of these hold for one code page: the bytes decode from end to end with no error
    (the first 200,000 of them), most of the characters that are not ASCII are wide ones (ideographs, kana, hangul), and the characters are the ones the language uses: for Japanese a quarter of the wide characters
    are kana, for Korean four in five are hangul and at least 15 in 100 are among the common syllables, for Chinese at least 15 in 100 of the ideographs are among the common characters of the same set (GBK is simplified,
    Big5 traditional). A text that fits two languages equally, or none, is None: a wrong name is worse than none, so it is refused as it was."""
    sample = body[:200_000]
    if sample.isascii() or not any(b >= 0x80 for b in sample[:200_000]): return None
    found: dict[str, tuple[float, str]] = {}          # language -> (how well the characters fit, the code page)
    for enc in EAST_ASIAN_ENCODINGS:
        try: t = sample.decode(enc)
        except UnicodeDecodeError:
            try: t = sample[:-1].decode(enc)          # (the sample may end in the middle of a character)
            except UnicodeDecodeError: continue
        wide = [c for c in t if ord(c) > 0x2FFF and not 0xFF61 <= ord(c) <= 0xFF9F]
        if len(wide) < IDEOGRAPHS_MIN or len(wide) < 0.5 * sum(1 for c in t if not c.isascii()): continue
        if enc in ("cp932", "euc_jp"):
            lang, score, ok = "ja", sum(1 for c in wide if "\u3040" <= c <= "\u30ff") / len(wide), True
            ok = score >= KANA_MIN
        elif enc == "cp949":
            hangul = [c for c in wide if "\uac00" <= c <= "\ud7a3"]
            lang, score = "ko", sum(1 for c in hangul if c in _KO_COMMON) / max(1, len(hangul))
            ok = len(hangul) >= HANGUL_MIN * len(wide) and score >= COMMON_MIN
        else:
            ideo = [c for c in wide if "\u4e00" <= c <= "\u9fff"]
            lang, score = "zh", sum(1 for c in ideo if c in (_ZH_SIMPLE if enc == "gbk" else _ZH_TRAD)) / max(1, len(ideo))
            ok = len(ideo) >= IDEOGRAPHS_MIN and score >= COMMON_MIN
        if ok and (lang not in found or score > found[lang][0]): found[lang] = (score, enc)
    return next(iter(found.values()))[1] if len(found) == 1 else None


ARCHIVES = frozenset(("zip", "gzip", "bzip2", "xz", "tar", "7z", "rar"))     # the kinds that are opened (archives.py, parsing._parse_archive). A rar needs a started program: without it the answer is the plain refusal (rar.unpack)
_REFUSED = {"audio": M.IS_SOUND, "video": M.IS_VIDEO, "program": M.IS_PROGRAM, "zstd": M.kind_not_open("zstd")}          # the kinds that are named in their own plain words
# Every kind that `sniff` can return is either read by `read`, opened (ARCHIVES), in _REFUSED, or "image" / "binary" / "other": tests/test_upload_text_shapes.py goes through them all and checks it.
_READERS_FAIL = {"pdf": M.PDF_BROKEN, "docx": M.WORD_BROKEN, "xlsx": M.SHEET_BROKEN, "rtf": M.NO_TEXT_RTF, "html": M.NO_TEXT_HTML, "mbox": M.NO_TEXT_MAIL, "eml": M.NO_TEXT_MAIL, "odf": M.ODF_BROKEN,
                 "pptx": M.PPTX_BROKEN, "database": M.IS_DATABASE, "ole": M.WORD_BROKEN, "mhtml": M.NO_TEXT_HTML, "webarchive": M.NO_TEXT_WEBARCHIVE, "emlx": M.NO_TEXT_MAIL, "epub": M.NO_TEXT_BOOK, "iwork": M.IS_IWORK}          # what a reader that fails for another reason says


_HTML_START = re.compile(r"(?:<!doctype\s{1,20}html|<html[\s>]|<head[\s>]|<body[\s>]|<meta\s|<\?xml[^>]{0,200}\?>\s{0,50}(?:<!doctype\s{1,20}html|<html[\s>]))", re.I)          # (matched against the start of the text with its white space taken off, and every repeat is bounded)
_HTML_TAGS = re.compile(r"<(?:div|span|p|br|table|tr|td|li|ul|a|b|i|strong|em|h[1-6]|img)\b", re.I)
_HTML_CLOSE = re.compile(r"</(?:div|span|p|table|tr|td|li|ul|a|b|i|strong|em|h[1-6])>", re.I)
_HEADER = re.compile(r"([A-Za-z][A-Za-z0-9-]{1,40}):")
_MBOX_LINE = re.compile(r"From \S+[ \t]+(?:[A-Z][a-z]{2}[ \t]+)?[A-Z][a-z]{2}[ \t]+\d{1,2}[ \t]+\d\d:\d\d(?::\d\d)?[ \t]+(?:\S+[ \t]+)?\d{4}[ \t]*$")          # "From ann@example.com Mon Mar 11 10:00:00 2024": the line that starts each mail of an mbox file
_MACHINE_HEADERS = frozenset(("received", "return-path", "message-id", "mime-version", "delivered-to", "x-mailer", "content-type", "user-agent", "x-original-to", "dkim-signature", "authentication-results",
                              "x-received", "received-spf", "list-id", "in-reply-to", "references", "content-transfer-encoding"))
_MAIL_HEADERS = frozenset(("from", "date", "subject", "to", "cc", "reply-to"))


def _head_text(raw: bytes, n: int = 8192) -> str:
    """The first characters of a text file, as text (a byte order mark of UTF-16 is understood), for the checks of the layout."""
    head = raw[:n]
    if head[:2] in (b"\xff\xfe", b"\xfe\xff"): return head[:len(head) // 2 * 2].decode("utf-16", "replace").lstrip("\ufeff")
    return head.decode("utf-8", "replace").lstrip("\ufeff")


def _text_layout(raw: bytes) -> str | None:
    """"html", "mbox" or "eml" when a text file starts like a web page or a mail, else None (it is plain lines of a chat). Only the start is looked at. A page must start like one (a doctype, <html>, <head>, <body>
    or a few tags that close), and a mail must have the headers that a mail program writes (Received, Message-ID, MIME-Version ...): lines of a chat that start with "From:" and "Date:" are not a mail file."""
    head = _head_text(raw); s = head.lstrip()
    if _HTML_START.match(s) and s.count("<") >= 3: return "html"
    if s.startswith("<") and len(_HTML_TAGS.findall(s)) >= 3 and len(_HTML_CLOSE.findall(s)) >= 2: return "html"
    lines = _head_text(raw, 65536).replace("\r\n", "\n").split("\n")[:400]                                   # (the headers of a mail can be several KB long: the received-lines of every server it passed)
    if len(lines) > 1 and _MBOX_LINE.match(lines[0]) and _HEADER.match(lines[1]): return "mbox"
    names = []; ended = False
    for i, l in enumerate(lines):
        if not l.strip(): ended = i < len(lines) - 1; break                                                # a blank line that something follows (the empty piece after the last line break is not one)
        m = _HEADER.match(l)
        if m: names.append(m.group(1).lower())
        elif l[:1] not in " \t": return None                                                              # a line that is neither a header nor a folded one: not a mail
    if ended and len(names) >= 4 and set(names) & _MACHINE_HEADERS and set(names) & _MAIL_HEADERS: return "eml"          # the headers end with a blank line, as a mail program writes them: lines of a chat do not
    return None


def is_container(raw: bytes) -> bool:
    """Is this file one that holds other things (a zip, so also a Word or Excel file, a gzip, bzip2 or xz file, a tar file, a 7z or a rar archive, a message database) or a PDF? Only the start is looked at. Such a file may be as big as a picture may (limits.upload_cap):
    what is read out of it is held to the memory share of a chat file as it comes out."""
    return (raw[:4] in _ZIP or raw[:2] == b"\x1f\x8b" or raw[:3] == b"BZh" and raw[3:4].isdigit() or raw[:6] == b"\xfd7zXZ\x00" or _is_pdf(raw) or _is_tar(raw)
            or raw[:6] == b"7z\xbc\xaf\x27\x1c" or raw[:6] == b"Rar!\x1a\x07" or raw[:16] == b"SQLite format 3\x00")          # (7z, rar and a database too: most of what they hold is not read, or, for a database, is held to its own share, limits.database_budget)


def sniff(raw: bytes, pasted: bool = False) -> str:
    """The kind of file, from its content: "pdf", "docx", "xlsx", "pptx", "odf" (LibreOffice), "iwork" (Pages, Numbers, Keynote), "zip" (any other zip), "ole" (.doc, .xls, .ppt), "rtf", "image", "gzip", "bzip2", "xz", "tar", "7z", "rar", "zstd", "audio", "video", "program",
    "database", "epub", "webarchive", "other" (fonts, ...), "html", "mbox", "eml", "mhtml", "emlx", "binary" (anything else that is not text) or "text". Pasted text is never a file of another kind."""
    if not pasted:
        if _is_pdf(raw): return "pdf"
        if raw[:4] in _ZIP: return _zip_kind(raw)
        if raw[:8] == _OLE: return "ole"
        if _is_rtf(raw): return "rtf"
        if _is_image(raw): return "image"
        if raw[:2] == b"\x1f\x8b": return "gzip"
        kind = _binary_kind(raw)
        if kind: return kind
    if looks_binary(raw): return "binary"
    if pasted: return "text"
    layout = _text_layout(raw)
    if layout == "eml" and textshapes.is_mhtml(raw): return "mhtml"                                                     # a page saved as one file by Chrome or Edge looks like a mail
    if layout is None and textshapes.is_emlx(raw) and _text_layout(raw[raw.index(b"\n") + 1:raw.index(b"\n") + 70000]) == "eml": return "emlx"      # one mail of Apple Mail: a line with its length, then the mail
    return layout or "text"


# ---- the entry --------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def read(raw: bytes, pasted: bool = False, kind: str | None = None) -> Extracted:
    """The text of the file, whatever its name says (`kind` is `sniff(raw, pasted)` when the caller has it already). Raises Unreadable, NoTextInFile, NotATextFile or TooBig (never with a word of the file in the
    message). An archive is not opened here: parsing._parse_archive does that, because it has to read every file in it as a chat to know which one is the chat."""
    kind = kind or sniff(raw, pasted)
    if kind == "text":
        text, trusted = decode_checked(raw)
        if not trusted: raise Unreadable(M.LETTERS_NOT_READ)
        if not pasted and textshapes.is_subtitles(text):                                                             # WebVTT and SRT: a table of who said what, or "this is subtitles"
            table = textshapes.subtitles_table(text)
            if table is None:
                table = textshapes.subtitles_table(text, anonymous=True)                                              # no cue names a speaker: read as one voice, and say so
                if table is None: raise Unreadable(M.IS_SUBTITLES)
                return Extracted(table, "subtitles", [M.SUBTITLES_ONE_VOICE])
            return Extracted(table, "subtitles")
        return Extracted(text, "text")
    try:
        if kind == "pdf": return read_pdf(raw)
        if kind == "docx": return read_docx(raw)
        if kind == "xlsx": return read_xlsx(raw)
        if kind == "rtf": return read_rtf(raw)
        if kind == "html": return read_html(raw)
        if kind in ("mbox", "eml"): return read_mail(raw)
        if kind == "mhtml": return read_mhtml(raw)
        if kind == "webarchive": return read_webarchive(raw)
        if kind == "emlx": return read_mail(textshapes.emlx_mail(raw))
        if kind == "odf": from . import odf; return odf.read_odf(raw)
        if kind == "pptx": from . import odf; return odf.read_pptx(raw)
        if kind == "epub": return read_epub(raw)
        if kind == "iwork": from . import iwork; return iwork.read_iwork(raw)
        if kind == "database": from . import dbmessages; return dbmessages.read_database(raw)
        if kind == "ole": from . import olddoc; return olddoc.read_ole(raw)
    except Unreadable: raise
    except reading.Cancelled: raise
    except MemoryError: raise TooBig(M.OUT_OF_MEMORY) from None
    except Exception:                                                       # a damaged file can make a reader fail in many ways; the answer is always the same plain one
        raise Unreadable(_READERS_FAIL[kind]) from None
    if kind == "image": raise IsAPicture(M.IS_A_PICTURE, offer="ocr")
    if kind in ("audio", "video"): raise NotATextFile(_REFUSED[kind], offer="transcribe")                                 # (the route adds the offer when this computer can turn speech into text)
    if kind == "binary" and len(raw) >= LOCKED_MIN and _packed_like(raw): raise NotATextFile(M.LOOKS_LOCKED)
    words = "" if strict() else salvage(raw)                               # any other kind of file is taken in: the words that can be found in it are read as one text
    if words: return Extracted(words, "salvaged", [M.SALVAGED_NOTE])
    raise NotATextFile(_REFUSED.get(kind, M.NOT_A_TEXT_FILE) if strict() else M.NO_WORDS_FOUND)


def strict() -> bool:
    """PTB_STRICT_FILES=1 brings back the old answers (a file that is not a chat, or that no reader opens, is refused). Off by default: every file is taken in. The tests of the refusals run with it on."""
    return os.getenv("PTB_STRICT_FILES") == "1"


_RUN_ASCII = re.compile(rb"[\x20-\x7e\t]{5,}")
_RUN_UTF16 = re.compile(rb"(?:[\x20-\x7e]\x00){5,}")
SALVAGE_MIN_WORDS = 5


def salvage(raw: bytes) -> str:
    """The readable runs of a file that no reader knows (a program, a font, a data file): lines of at least 5 printable characters, in file order, and text stored as UTF-16. Empty when there are fewer than 5 words with
    letters in them. Only the words are taken; the file is never run or opened as anything else."""
    cap = chars_cap(); out: list[str] = []; size = 0
    runs = sorted([(m.start(), m.group().decode("ascii", "ignore")) for m in _RUN_ASCII.finditer(raw)] +
                  [(m.start(), m.group().decode("utf-16-le", "ignore")) for m in _RUN_UTF16.finditer(raw)])
    for _, t in runs:
        t = " ".join(t.split())
        if sum(c.isalpha() for c in t) < 4 or " " not in t: continue           # a lone symbol name is not a sentence: only runs of two or more words
        out.append(t); size += len(t) + 1
        if size > cap: break
    text = "\n".join(out)
    return text if sum(1 for w in text.split() if any(c.isalpha() for c in w)) >= SALVAGE_MIN_WORDS else ""


LOCKED_MIN = 1 << 20                  # a file that no program signature names, that is not text and looks like random bytes is "locked or packed" from this size up (a small one is just "not a chat file": a picture, a font)
LOCKED_ENTROPY = 7.5                  # bits for each byte (8 is random): locked backups (WhatsApp .crypt, Signal), SQLCipher databases and compressed streams are at 7.99; a program or a font is under 7


def _packed_like(raw: bytes) -> bool:
    """Do the first 64 KB look like random bytes (what encryption and compression leave)? Counted as the entropy of the byte values."""
    head = raw[:65536]; n = len(head)
    return -sum(c / n * math.log2(c / n) for c in Counter(head).values()) > LOCKED_ENTROPY


def read_rtf(raw: bytes) -> Extracted:
    text = convert.rtf_text(raw)
    if not any(c.isalpha() for c in text): raise NoTextInFile(M.NO_TEXT_RTF)
    return Extracted(text, "rtf")


def read_html(raw: bytes) -> Extracted:
    """The visible words of a web page; the HTML export of Telegram Desktop is read as a table of who wrote what and when."""
    return _html_extracted(convert.decode_html(raw))


def _html_extracted(html: str, empty: str = M.NO_TEXT_HTML) -> Extracted:
    table = convert.telegram_table(html) if convert.is_telegram(html) else None
    if table: return Extracted(table, "html")
    text = convert.html_text(html)
    if not any(c.isalpha() for c in text): raise NoTextInFile(empty)
    return Extracted(text, "html")


def read_mhtml(raw: bytes) -> Extracted:
    """A page saved as one file by Chrome or Edge: the words of its HTML part (it is NOT a mail, though its first lines look like one)."""
    html = textshapes.mhtml_html(raw)
    if html is None: raise NoTextInFile(M.NO_TEXT_HTML)
    return _html_extracted(html)


def read_webarchive(raw: bytes) -> Extracted:
    """A page saved by Safari: the words of the main page in its property list."""
    body = textshapes.webarchive_html(raw)
    if body is None: raise NoTextInFile(M.NO_TEXT_WEBARCHIVE)
    return _html_extracted(convert.decode_html(body), M.NO_TEXT_WEBARCHIVE)


def read_epub(raw: bytes) -> Extracted:
    """The words of an ebook, chapter by chapter in reading order. (A chapter is a web page: its DOCTYPE is normal there and is not refused, because the page reader never expands an entity.)"""
    out: list[str] = []; size = 0; cap = chars_cap(); cut = False
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        names = zf.namelist(); order: list[str] = []
        try:
            small = lambda b: b if b"<!ENTITY" not in b.upper() else (_ for _ in ()).throw(ValueError())          # an entity trick in the list of chapters: the list is not used
            root = ET.fromstring(small(zf.read("META-INF/container.xml")[:1 << 20])); opf = next(el.get("full-path") for el in root.iter() if _local(el.tag) == "rootfile")
            tree = ET.fromstring(small(zf.read(opf)[:1 << 24])); base = opf.rpartition("/")[0]
            items = {el.get("id"): el.get("href") for el in tree.iter() if _local(el.tag) == "item"}
            for el in tree.iter():
                if _local(el.tag) == "itemref" and items.get(el.get("idref")):
                    path = (base + "/" if base else "") + items[el.get("idref")].split("#")[0]
                    if path in names: order.append(path)
        except Exception: order = []                                                                                    # no readable list of chapters: every page of the book in the order of its names
        order = order or sorted(n for n in names if n.lower().endswith((".xhtml", ".html", ".htm")))
        for k, name in enumerate(order):
            reading.check(); reading.report(f"Reading chapter {k + 1:,} of the book.")
            info = zf.getinfo(name)
            if info.file_size > xml_cap(): raise TooBig(M.UNPACKS_TOO_BIG)
            with zf.open(info) as f: data = f.read(xml_cap() + 1)
            if len(data) > xml_cap(): raise TooBig(M.UNPACKS_TOO_BIG)
            text = convert.html_text(convert.decode_html(data)).strip()
            if text: out.append(text); size += len(text) + 2
            if size > cap: cut = True; break
    text = "\n\n".join(out)
    if not any(c.isalpha() for c in text): raise NoTextInFile(M.NO_TEXT_BOOK)
    return Extracted(text, "epub", [M.cut_note()] if cut else [])


def read_mail(raw: bytes) -> Extracted:
    table = convert.mail_table(raw)
    if table is None: raise NoTextInFile(M.NO_TEXT_MAIL)
    return Extracted(table, "mail")


# ---- PDF --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _has_image(page) -> bool:
    """True when the page lists a picture among the things it draws (a quick look, nothing is decoded)."""
    try:
        xo = page["/Resources"]["/XObject"]; xo = xo.get_object() if hasattr(xo, "get_object") else xo
        return any(xo[k].get_object().get("/Subtype") == "/Image" for k in xo)
    except Exception:
        return False


def _stream_bytes(obj, left: int) -> int:
    """How many bytes a stream of a PDF is once unpacked, counted up to `left` + 1 (the answer `left` + 1 means "more than that"). Nothing that is not needed is unpacked."""
    try:
        obj = obj.get_object() if hasattr(obj, "get_object") else obj
        return len(obj.get_data())
    except Exception:
        return left + 1                                                     # a stream that cannot be unpacked safely is "too big"


def _page_too_big(page) -> bool:
    """True when the page draws with more than `stream_cap()` bytes of instructions once unpacked (its content, and the forms it uses). Such a page is not read: the reader would build a list of every
    instruction first. A normal page, also a long page of small text, has a few KB."""
    try:
        left = stream_cap()
        c = page.get("/Contents")
        c = c.get_object() if hasattr(c, "get_object") else c
        for part in (c if isinstance(c, list) else [c] if c is not None else []):
            left -= _stream_bytes(part, left)
            if left < 0: return True
        res = page.get("/Resources"); res = res.get_object() if hasattr(res, "get_object") else res
        xo = res.get("/XObject") if res is not None else None; xo = xo.get_object() if hasattr(xo, "get_object") else xo
        for k in (xo or {}):
            f = xo[k].get_object()
            if f.get("/Subtype") == "/Form":
                left -= _stream_bytes(f, left)
                if left < 0: return True
        return False
    except Exception:
        return True


def _forget_streams(reader, page) -> None:
    """Lets go of what the reader kept of a page that has been read: its drawing instructions (and the forms it uses), packed and unpacked. The reader keeps every object it opens, and the unpacked copy of every stream,
    until it is dropped, and for a PDF of thousands of pages that is all of them at once (measured: 300 pages of 40 KB of instructions held 20 MB, and 3 MB with this). Nothing of a page is needed again once it is read."""
    try:
        cache = reader.resolved_objects; refs = []
        c = page.get("/Contents")
        if c is not None:
            refs.append(c)
            r = c.get_object() if hasattr(c, "get_object") else c
            if isinstance(r, list): refs.extend(r)
        res = page.get("/Resources"); res = res.get_object() if hasattr(res, "get_object") else res
        xo = res.get("/XObject") if res is not None else None; xo = xo.get_object() if hasattr(xo, "get_object") else xo
        for k in (xo or {}):
            if hasattr(xo[k], "idnum"): refs.append(xo[k])
        for ref in refs:
            if hasattr(ref, "idnum") and hasattr(ref, "generation"): cache.pop((ref.generation, ref.idnum), None)
    except Exception:
        pass                                                                    # (this only saves memory: a reader that is built differently keeps its objects, as before)


def read_pdf(raw: bytes) -> Extracted:
    """Text from a PDF with pypdf, page by page, with the line breaks kept. A page with no letters in its text is a picture page (a scan). A PDF with no text on any page is refused: no guessing, no OCR."""
    try: import pypdf
    except ImportError: raise Unreadable(M.NO_PDF_READER) from None
    try:
        reader = pypdf.PdfReader(io.BytesIO(raw), strict=False)
        if reader.is_encrypted:
            try: opened = reader.decrypt("")
            except Exception: opened = 0
            if not opened: raise Unreadable(M.PDF_LOCKED)
        total = len(reader.pages)
    except Unreadable: raise
    except Exception: raise Unreadable(M.PDF_BROKEN) from None
    if total == 0: raise Unreadable(M.EMPTY)
    parts: list[str] = []; pictures = done = size = images = big = 0; cap = chars_cap()
    for i in range(total):                                                  # every page: there is no page limit and no time limit (the person sees the page counter, and can stop)
        reading.check(); reading.report(f"Reading page {i + 1:,} of {total:,}.", i, total)
        page = reader.pages[i]
        done += 1
        try:
            if _page_too_big(page): big += 1; continue                      # a page of a few KB of PDF that unpacks into millions of instructions: skipped, counted, said
            try: t = page.extract_text() or ""
            except Exception: t = ""
            images += _has_image(page)
            if any(c.isalpha() for c in t): parts.append(t); size += len(t)
            else: pictures += 1
        finally: _forget_streams(reader, page)                              # (the memory of a page is let go of when it has been read, so a PDF of thousands of pages costs the memory of one page and its text)
        if size > cap: break                                                # more text than the memory of this computer can hold: the pages so far are used, and the page says so
    text = "\n".join(parts)
    if not text.strip() and big: raise Unreadable(M.TOO_COMPLEX)
    if not text.strip(): raise NoTextInFile(M.NO_TEXT_PDF, offer="ocr", pictures=pictures, pages=done)
    if junk_share(text) > JUNK_MAX or letter_share(text) < 0.3: raise NoTextInFile(M.NO_TEXT_PDF_GARBLED, offer="ocr", pictures=pictures, pages=done)          # a font the reader cannot map gives symbols instead of letters
    warns = []
    if done < total: warns.append(M.pdf_cut_note(done, total))
    if big: warns.append(M.pdf_big_pages_note(big))
    if pictures: warns.append(M.pictures_in_pdf_note(pictures, done))
    return Extracted(text, "pdf", warns, pictures, done, images)


# ---- Word (.docx) -----------------------------------------------------------------------------------------------------------------------------------------------------------------

_WHO_HEAD = frozenset("speaker sender author from name user username person who".split())
_TXT_HEAD = frozenset("text message body content msg comment said".split())
BREAK = " "                       # a line break INSIDE a paragraph (Shift+Enter): the paragraph is still one message. The parser turns it into a new line.


def _local(tag: str) -> str:
    return tag.rpartition("}")[2]


def _is_word(tag: str) -> bool:
    return "wordprocessingml" in tag.partition("}")[0]


def _no_dtd(data: bytes) -> bool:
    """Word and Excel files have no DTD. One with a DOCTYPE or ENTITY is refused (entity tricks can make a small file huge when read)."""
    return b"<!DOCTYPE" not in data[:4096].upper() and b"<!ENTITY" not in data[:65536].upper()


class _Guarded:
    """A file-like over a zip member that refuses to give more than `limit` bytes (the size in the zip header can lie), and checks the start for a DTD."""
    def __init__(self, f, limit: int): self.f, self.left, self.first = f, limit, True

    def read(self, n: int = -1) -> bytes:
        data = self.f.read(65536 if n is None or n < 0 else n)
        if self.first:
            self.first = False
            if not _no_dtd(data): raise Unreadable(M.HAS_DTD)
        self.left -= len(data)
        if self.left < 0: raise TooBig(M.UNPACKS_TOO_BIG)
        reading.check()
        return data


def _member(zf: zipfile.ZipFile, name: str) -> _Guarded:
    info = zf.getinfo(name)
    cap = xml_cap()
    if info.file_size > cap: raise TooBig(M.UNPACKS_TOO_BIG)
    return _Guarded(zf.open(info), cap)


def _table_lines(rows: list[list[str]]) -> list[str]:
    """A table in a Word file as lines. With a header row that names who wrote it and the text, it is CSV (the CSV reader takes it from there); with two columns it is `Name: text` lines; else the cells are
    joined with a tab."""
    rows = [[c.strip() for c in r] for r in rows]; rows = [r for r in rows if any(r)]
    if not rows: return []
    head = [c.lower() for c in rows[0]]
    if len(rows) >= 2 and any(c in _WHO_HEAD for c in head) and any(c in _TXT_HEAD for c in head):
        buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n"); width = max(len(r) for r in rows)
        for r in rows: w.writerow(r + [""] * (width - len(r)))
        return buf.getvalue().rstrip("\n").split("\n")
    if all(len(r) == 2 for r in rows): return [f"{a}: {b}" if a and b else (a or b) for a, b in rows]
    return ["\t".join(r) for r in rows]


def docx_lines(stream) -> tuple[list[str], bool]:
    """The paragraphs and table rows of word/document.xml, one string per paragraph, in order. Reads the file as a stream, so a big file does not fill the memory. Returns (lines, was_cut).
    Text is `w:t`; a run's `w:tab` is a tab and `w:br` or `w:cr` a line break inside the paragraph; tab stops (`w:tabs/w:tab`), deleted text, field codes, equations and the second copy of a text box that
    Word writes in `mc:Fallback` are skipped. Text boxes and table cells are read."""
    out: list[str] = []; stack: list[ET.Element] = []; paras: list[list[str]] = []; skip = tbl = size = events = 0; cap = chars_cap()
    rows: list[list[str]] = []; row: list[str] | None = None; cell: list[str] | None = None
    for ev, el in ET.iterparse(stream, events=("start", "end")):
        events += 1
        if not events & 0x7FFF: reading.check(); reading.report(f"Reading the Word file: {len(out):,} paragraphs so far.")
        name = _local(el.tag)
        if ev == "start":
            stack.append(el)
            if name == "Fallback": skip += 1
            elif skip or not _is_word(el.tag): pass
            elif name == "p": paras.append([])
            elif name == "tbl":
                tbl += 1
                if tbl == 1: rows = []
            elif name == "tr" and tbl == 1: row = []
            elif name == "tc" and tbl == 1: cell = []
            continue
        stack.pop(); parent = _local(stack[-1].tag) if stack else ""
        if skip:
            if name == "Fallback": skip -= 1
        elif not _is_word(el.tag): pass
        elif name == "t" and paras: paras[-1].append(el.text or "")
        elif paras and parent == "r" and name in ("tab", "ptab"): paras[-1].append("\t")                       # a run's tab; `w:tabs/w:tab` (a tab stop) has another parent
        elif paras and parent == "r" and name in ("cr", "br") and not any(_local(k) == "type" and v == "page" for k, v in el.attrib.items()): paras[-1].append(BREAK)
        elif paras and parent == "r" and name == "noBreakHyphen": paras[-1].append("-")
        elif name == "p" and paras:
            text = "".join(paras.pop())
            if cell is not None: cell.append(text)
            else: out.append(text); size += len(text) + 1
        elif name == "tc" and tbl == 1 and row is not None and cell is not None: row.append(" ".join(c.strip() for c in cell if c.strip())); cell = None
        elif name == "tr" and tbl == 1 and row is not None: rows.append(row); row = None
        elif name == "tbl" and tbl:
            tbl -= 1
            if tbl == 0:
                for l in _table_lines(rows): out.append(l); size += len(l) + 1
                rows = []
        if stack: stack[-1].remove(el)                                                                           # the tree is not kept: memory stays small for a big file
        if size > cap: return out, True
    return out, False


def read_docx(raw: bytes) -> Extracted:
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        pictures = sum(1 for n in zf.namelist() if n.startswith("word/media/") and not n.endswith("/"))
        try: lines, cut = docx_lines(_member(zf, "word/document.xml"))
        except ET.ParseError: raise Unreadable(M.WORD_BROKEN) from None
    text = "\n".join(lines)
    if not any(c.isalpha() for c in text): raise NoTextInFile(M.NO_TEXT_WORD)
    warns = [M.pictures_in_word_note(pictures)] if pictures else []
    if cut: warns.append(M.cut_note())
    return Extracted(text, "docx", warns)


# ---- Excel (.xlsx) ----------------------------------------------------------------------------------------------------------------------------------------------------------------

_DATE_IDS = set(range(14, 23)) | set(range(27, 37)) | {45, 46, 47} | set(range(50, 59))      # the built-in number formats that are dates or times
_FORMAT_NOISE = re.compile(r'\[[^\]]{0,80}\]|"[^"]{0,80}"|\\.|_.|\*.')          # (bounded: a number format with a million "[" in it is not slow)


def _is_date_format(fid: int, code: str | None) -> bool:
    if code is None: return fid in _DATE_IDS
    return bool(re.search(r"[dmhys]", _FORMAT_NOISE.sub("", code[:400]), re.I))


def _excel_time(x: float, date1904: bool) -> str:
    """An Excel date or time number as text the CSV reader understands. A wrong date is worse than none, so a number that cannot be a date is left as it is."""
    try: d = (datetime(1904, 1, 1) if date1904 else datetime(1899, 12, 30)) + timedelta(seconds=round(x * 86400))
    except (OverflowError, ValueError): return repr(x)
    if x < 1: return d.strftime("%H:%M:%S")
    return d.strftime("%Y-%m-%d") if abs(x - round(x)) < 1e-9 else d.strftime("%Y-%m-%d %H:%M:%S")


def _si_text(si: ET.Element | None) -> str:
    out: list[str] = []
    for child in (si if si is not None else []):
        n = _local(child.tag)
        if n == "t": out.append(child.text or "")
        elif n == "r": out.extend((t.text or "") for t in child if _local(t.tag) == "t")                       # rich text runs; `rPh` (phonetic hints) are left out
    return "".join(out)


_COL_LETTERS = 10                     # the last column of a sheet is XFD (3 letters): the caller drops a cell from column 16384 on, so only the first letters of a reference can matter


def _col(ref: str, fallback: int) -> int:
    """The 0-based column of a cell reference ("B7" is 1, "AB12" is 27); `fallback` when it does not start with a letter. Only the first _COL_LETTERS letters are read: a reference that goes on (a hostile file can have
    a reference of 235,000 letters, and building one big number from them took 8 seconds) is far past the last column either way, and the caller drops that cell."""
    m = re.match(r"[A-Za-z]{1,%d}" % _COL_LETTERS, ref[:_COL_LETTERS + 2] if isinstance(ref, str) else "")
    if not m: return fallback
    n = 0
    for ch in m[0].upper(): n = n * 26 + ord(ch) - 64
    return n - 1


def _small_xml(zf: zipfile.ZipFile, name: str) -> ET.Element | None:
    if name not in zf.namelist(): return None
    info = zf.getinfo(name)
    if info.file_size > xml_cap() // 16: raise TooBig(M.UNPACKS_TOO_BIG)          # (workbook, styles and the lists of links are read into a tree whole, which takes about ten times their size; a real one is a few KB to a few MB. A share of the memory, no fixed number)
    data = zf.read(info)
    if not _no_dtd(data): raise Unreadable(M.HAS_DTD)
    return ET.fromstring(data)


def read_xlsx(raw: bytes) -> Extracted:
    """The first sheet as CSV text (the first row is the header the CSV reader looks for). Shared strings, inline strings, numbers, true/false and dates are understood; formulas give their last result."""
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        names = set(zf.namelist())
        wb = _small_xml(zf, "xl/workbook.xml")
        if wb is None: raise Unreadable(M.SHEET_BROKEN)
        sheets = [(el.get("state"), next((v for k, v in el.attrib.items() if _local(k) == "id"), None)) for el in wb.iter() if _local(el.tag) == "sheet"]
        date1904 = any(_local(el.tag) == "workbookPr" and el.get("date1904") in ("1", "true") for el in wb.iter())
        rel_root = _small_xml(zf, "xl/_rels/workbook.xml.rels")
        rels = {el.get("Id"): el.get("Target") for el in (rel_root if rel_root is not None else []) if el.get("Id")}
        shown = [s for s in sheets if s[0] not in ("hidden", "veryHidden")] or sheets
        target = rels.get(shown[0][1]) if shown else None
        path = "xl/worksheets/sheet1.xml" if not target else target.lstrip("/") if target.startswith("/") else "xl/" + target
        if path not in names: path = "xl/worksheets/sheet1.xml"
        strings: list[str] = []
        if "xl/sharedStrings.xml" in names:
            for ev, el in ET.iterparse(_member(zf, "xl/sharedStrings.xml"), events=("end",)):
                if _local(el.tag) == "si": strings.append(_si_text(el)); el.clear()
        formats: dict[int, str] = {}; xf_dates: list[bool] = []
        styles = _small_xml(zf, "xl/styles.xml")
        if styles is not None:
            for el in styles.iter():
                if _local(el.tag) == "numFmt" and (el.get("numFmtId") or "").isdigit(): formats[int(el.get("numFmtId"))] = el.get("formatCode") or ""
            for cx in [el for el in styles.iter() if _local(el.tag) == "cellXfs"]:
                for xf in cx:
                    fid = int(xf.get("numFmtId")) if (xf.get("numFmtId") or "").isdigit() else 0
                    xf_dates.append(_is_date_format(fid, formats.get(fid)))
        rows: list[list[str]] = []; row: dict[int, str] = {}; width = chars = 0; cut = False; cap = chars_cap()
        for ev, el in ET.iterparse(_member(zf, path), events=("end",)):
            n = _local(el.tag)
            if n == "c":
                t = el.get("t") or "n"; v = el.find("{*}v"); v = None if v is None else (v.text or "")
                if t == "s": val = strings[int(v)] if v and v.isdigit() and int(v) < len(strings) else ""
                elif t == "inlineStr": val = _si_text(el.find("{*}is"))
                elif t == "b": val = "TRUE" if v == "1" else "FALSE"
                elif t == "e": val = ""
                elif t == "n" and v:
                    s = el.get("s")
                    try: isdate = bool(s and s.isdigit() and int(s) < len(xf_dates) and xf_dates[int(s)]) and float(v) >= 0
                    except ValueError: isdate = False
                    val = _excel_time(float(v), date1904) if isdate else v
                else: val = v or ""
                col = _col(el.get("r") or "", len(row))
                if val != "" and col < 16384: row[col] = val; width = max(width, col + 1)
            elif n == "row":
                cells = [row.get(i, "") for i in range(max(row) + 1)] if row else []
                rows.append(cells); chars += sum(len(c) + 1 for c in cells); row = {}
                if not len(rows) & 0x3FFF: reading.check(); reading.report(f"Reading the spreadsheet: {len(rows):,} rows so far.")
                if chars > cap: cut = True; break
            if n in ("c", "row"): el.clear()
    rows = [r for r in rows if any(r)]
    if not rows: raise NoTextInFile(M.NO_TEXT_SHEET)
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n")
    for r in rows: w.writerow(r + [""] * (width - len(r)))
    warns = [M.sheet_note(len(sheets))] if len(sheets) > 1 else []
    if cut: warns.append(M.cut_note())
    return Extracted(buf.getvalue(), "xlsx", warns)
