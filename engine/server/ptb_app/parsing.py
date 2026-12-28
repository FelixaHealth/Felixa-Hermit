"""Reading an uploaded conversation into messages. No engine here, no network, nothing kept.

What the file is comes from its CONTENT, never from its name (see filetypes.py): text, a PDF with a text layer, a Word file, a spreadsheet, RTF, a web page, mail and archives (zip, gzip, bzip2, xz, tar: the chat inside is
found and read, see `_parse_archive`) are read; pictures, programs, sound, video and the like are refused, each with a plain message that says what the file is and what to do.
Formats of the text (detected from the content, the file name is only a hint): WhatsApp export (day first, month first or year first, 24-hour or 12-hour with AM/PM or a. m./p. m.), bracketed lines
"[date time] Name: text" (Slack/Teams-style), plain "Name: text" lines, a name on its own line ("Name:") followed by that person's message lines, CSV, JSON (a list of rows; Telegram, Instagram and Messenger
exports too) and email-style text (best effort). parse(raw_bytes, filename) returns a Parsed with messages
[{who, text, t (epoch seconds, treated as UTC wall clock, or None)}]. Anything that cannot be read raises Unreadable (or one of its two kinds, NoTextInFile and NotATextFile).

A speaker has to be a plausible name (`plausible_speaker`): a line that starts with an implausible "name:" is never a new speaker, and a file in which fewer than 60 percent of the lines belong to plausible
speakers is refused. So a file that is not a chat can never come back as a chat made of people with names like binary garbage. A time ("7 PM") or a number is never a name in a plain "Name: text" line.
In lines that start with a date and a time the name is held to less (`plausible_header_name`): a phone number, an emoji or a name in brackets is how an unsaved contact is shown.
A file of "Label: text" lines that is a document (a recipe, notes, a list, a log, code) is refused, or read with a warning when it could still be a chat (headings.py). Nothing that is left out is left out silently: it is counted.
More shapes of a chat are read: a time before the name ("[14:05] Ann: hi", "14:05 Ann: hi", "Ann (14:05): hi"; the time of day is dropped, a chat with no dates has no usable times), IRC ("<nick> hi"), Zoom saves,
WhatsApp Web ("[14:05, 15/03/2024] Ann: hi"), a name and a time on a line of their own with the message under it (Slack, Teams, Discord, Telegram Desktop), and a phone's SMS backup (XML or CSV).
In a plain "Name: text" file a person who writes only once is kept as a person when the name looks like one; a line that is still kept inside the message before it is counted and said. So are the lines of a
list or an invite that ONE person posts inside a message ("Event: ...", "When: ...", "Bring: ...": see `_list_lines`).
There is no limit on how long a file may be. It is read from its end (the latest part) only when it has more lines or rows than the memory of this computer can hold (`max_lines()`, `max_rows()`: millions on a
computer with 48 GB, see limits.py); the page says so. No line is read longer than LINE_MAX characters, and every pattern that reads a line is bounded, so that a line of a million spaces cannot stop the server.
Times: the clock time is kept as written. A time zone after a time ("00:05 CET", "+02:00") is left out and the notes say so; when the times of one file have different offsets the file is read again with every
time changed to UTC, and when the zones are only written in the text of the lines the notes say that the gaps may be wrong. A date may have spaces after its dots ("15. 3. 2024", Czech, Slovak, Slovenian, Croatian), a
dot at the end or a Bulgarian "г."; a year from 2400 to 2700 is the Buddhist calendar (543 less, and said); a year outside 1900 to 2100 is no time (the Persian calendar says 1403). In "09:00 - ACME - Ann" the words before
the second dash are part of the name, because the dash comes right after the time (`_glued_marks` only asks about lines where something stands between the time and the dash). The 12-hour mark of a language this reader does not know ("下午 - Ann") is never part
of a name: the file is refused with "We could not read the dates" (`_glued_marks`)."""
from __future__ import annotations
import csv, io, json, re, unicodedata
from collections import Counter, deque
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from contextvars import ContextVar
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree as ET

from . import archives, config, file_messages as M, filetypes, headings, limits, reading, textshapes
from .filetypes import NoTextInFile, NotATextFile, TooBig, Unreadable            # noqa: F401  (re-exported: `parsing.Unreadable` is what the API catches)

MAX_LINES: int | None = None           # a text file is read from its end, at most this many lines. None: as many as the memory of this computer holds (limits.lines()); a number (a test sets one) is used as it is
MAX_ROWS: int | None = None            # a table, a JSON list or an SMS backup: at most this many rows (the first ones when the table lists the newest first, else the last ones). None: limits.rows()


def max_lines() -> int:
    return MAX_LINES if MAX_LINES is not None else limits.lines()


def max_rows() -> int:
    return MAX_ROWS if MAX_ROWS is not None else limits.rows()


@dataclass
class Parsed:
    format: str
    messages: list[dict]
    warnings: list[str] = field(default_factory=list)
    ignored: int = 0              # media placeholders and system lines that were dropped (they are not messages)
    contact_only: int = 0         # kept messages that are only a link, an email address or a phone number
    pasted_blocks: int = 0        # runs of lines (or single very long messages) that are pasted text; each is ONE message, never read for patterns
    repeated: int = 0             # messages dropped because the file holds the same stretch of the chat twice (a copy pasted twice); the first copy is kept
    kind: str = "text"            # what the file was: "text", "pdf", "docx", "xlsx", "rtf", "html" or "mail" (see filetypes.py); for a file read out of an archive, "zip+text" and the like
    total: int = 0                # how many messages the file had before only the latest 20,000 were kept


# ---- text helpers -------------------------------------------------------------------------------------------------------------------------------------------------------------

_INVISIBLE = dict.fromkeys(map(ord, "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\ufeff\u200b\u2060\u00ad\u2066\u2067\u2068\u2069"), None)          # also the zero-width space, the word joiner, the soft hyphen and the direction isolates (no letter, no meaning; the joiner and the non-joiner stay: they are part of emoji and of some scripts)
_SPACES = {0x202f: " ", 0x00a0: " ", 0x2009: " "}
_CONTROLS = re.compile("[\x00-\x08\x0e-\x1f\x7f]")
_SURROGATES = re.compile("[\ud800-\udfff]")


def scrub(text: str) -> str:
    """A lone surrogate (a half of a character, which a JSON file can hold as a \\ud800 escape) cannot be written out as text, and would break the page's answer. It becomes U+FFFD, the sign for a lost character."""
    return text if text.isascii() else _SURROGATES.sub("\ufffd", text)


def normalize(text: str) -> str:
    """Line breaks as \\n, odd spaces as spaces, invisible direction marks and control characters removed (form feeds and vertical tabs are line breaks), lone surrogates replaced (see `scrub`)."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x0c", "\n").replace("\x0b", "\n")
    return scrub(_CONTROLS.sub("", text).translate(_SPACES).translate(_INVISIBLE))


def decode(raw: bytes) -> str:
    return normalize(filetypes.decode_raw(raw))


def _clip(text: str) -> str:
    text = text.strip()
    return text if len(text) <= config.MAX_TEXT_CHARS else text[:config.MAX_TEXT_CHARS]


_FLAGS: ContextVar[set | None] = ContextVar("ptb_flags", default=None)          # things seen while reading the file that the notes must say ("zone"); nothing is kept after `parse` returns


def _flag(name: str) -> None:
    f = _FLAGS.get()
    if f is not None: f.add(name)


_UTC: ContextVar[bool] = ContextVar("ptb_utc", default=False)          # True on the second reading of a file whose times have different offsets: every time is changed to UTC then


RELATIVE_BASE = 946684800.0          # 2000-01-01 00:00 UTC: where "seconds since the start" are counted from, so the gaps between messages are right (the date itself is not real, and the notes say so)
YEAR_MIN, YEAR_MAX = 1900, 2100        # a time in a year outside these is not read ...
OTHER_CAL_FROM, OTHER_CAL_TO = 1300, 1500          # ... except these years: the Persian and the Hijri calendar write 1403 or 1445 for 2024. They are read as written (the gaps between messages are right within a month) and the notes say so
BUDDHIST_FROM, BUDDHIST_TO, BUDDHIST_YEARS = 2400, 2700, 543          # a year from 2400 to 2700 is the Buddhist calendar (Thai phones write 2567 for 2024): 543 less


def _year(y: int) -> int:
    """The year as the usual calendar counts it: 2567 (Buddhist calendar) is 2024, and the notes say so."""
    if BUDDHIST_FROM <= y <= BUDDHIST_TO: _flag("buddhist"); return y - BUDDHIST_YEARS
    return y


def _zone_key(text: str) -> str:
    """A zone as written after a time ("CET", " +02:00", "UTC+2"), in one spelling, so that two lines with the same zone are the same; a zero zone ("Z", "GMT", "+0000") is UTC."""
    k = re.sub(r"[\s:]", "", text).upper()
    return "UTC" if k in ("Z", "UTC", "GMT", "+0000", "-0000", "UTC+0", "UTC+00", "UTC+0000", "GMT+0", "GMT+00", "GMT+0000") else k


def _note_zone(text: str) -> None:
    """A zone that was left out of a time in the text of a line: said in the notes, and remembered, because a file with two different ones cannot be compared by its clock times."""
    _flag("zone"); _flag("zt:" + _zone_key(text))


def _epoch(dt: datetime) -> float:
    """Seconds for a date and a time, the clock time as it was written. A time that came with an offset ("2024-03-15T00:05:00+02:00") keeps its clock time (it was converted to UTC and showed the day before) and
    the notes say so; a zero offset ("Z", "+00:00") changes nothing. When the times of one file have DIFFERENT offsets (a mail thread between two countries), the clock times cannot be compared: `_parse` reads the
    file again and every time is changed to UTC (as the old reader did for every file), and the notes say so."""
    if OTHER_CAL_FROM <= dt.year <= OTHER_CAL_TO: _flag("calendar")          # the Persian or the Hijri calendar (it is the old reader's answer: the clock time and the gaps stay right)
    elif not YEAR_MIN <= dt.year <= YEAR_MAX: raise ValueError("year")          # a year no chat has: not a time, and `parse` says so
    if dt.tzinfo is not None:
        off = dt.utcoffset() or timedelta(0); _flag(f"off:{int(off.total_seconds())}")
        if _UTC.get(): dt = dt.astimezone(timezone.utc)
        elif off: _flag("zone")
        dt = dt.replace(tzinfo=None)
    return dt.replace(tzinfo=timezone.utc).timestamp()


def iso(t: float | None) -> str | None:
    return None if t is None else datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


# ---- dates ------------------------------------------------------------------------------------------------------------------------------------------------------------------------

_NUMDATE = re.compile(r"^(\d{1,4})[/.\-](\d{1,2})[/.\-](\d{1,4})$")
_TIME = re.compile(r"^(\d{1,2})[:.h](\d{2})(?:[:.](\d{2})(?:[.,]\d{1,6})?)?\s*([AaPp])?\.?[Mm]?\.?$")          # (the "h" is the French-Canadian "00 h 05")
_TIMEPAT = r"\d{1,2}[:.]\d{2}(?::\d{2}(?:[.,]\d{1,6})?)?(?:\s?[AaPp]\.?\s?[Mm]\.?(?=[\s\]\),:;-]|$))?"          # 14:05, 14.05, 14:05:33, 14:05:33,123, 2:05 PM, 2:05 p. m. (a name that starts with "am" is not a marker)
# A time zone after a time ("00:05 CET", "14:05 UTC+2", "14:05 +0200", "14:05 Z"). The clock time is kept as written and the page says so (`ZONE_NOTE`).
_ZONE_WORDS = ("UTC|GMT|CEST|CET|EEST|EET|WEST|WET|BST|IST|MSK|EDT|EST|CDT|CST|MDT|MST|PDT|PST|AKDT|AKST|HST|AEDT|AEST|ACDT|ACST|AWST|NZDT|NZST|JST|KST|HKT|SGT|PKT|SAST|WAT|CAT|EAT")
_ZONE = rf"(?:\s?(?:(?:{_ZONE_WORDS})(?:\s?[+\-]\d{{1,2}}(?::?\d{{2}})?)?|Z)(?![^\W\d_])|\s?[+\-]\d{{2}}:?\d{{2}}(?!\d))"
_MON = r"(?P<mon>jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_DOW = r"(?:mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)[a-z]*\.?"
_MONTH_NUM = {m: i for i, w in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1) for m in [w]}
_TEXT_DMY = re.compile(rf"(?i)^(?:{_DOW}[,\s]+)?(?P<d>\d{{1,2}})(?:st|nd|rd|th)?[-\s/.]+{_MON}\.?[-\s/.,]+(?P<y>\d{{2,4}})$")               # 15-Mar-24, 15 March 2024, Fri 15 Mar 2024
_TEXT_MDY = re.compile(rf"(?i)^(?:{_DOW}[,\s]+)?{_MON}\.?\s+(?P<d>\d{{1,2}})(?:st|nd|rd|th)?[,\s]+(?P<y>\d{{2,4}})$")                         # Mar 15, 2024, March 15th 2024, Friday, March 15, 2024
_MONTH_ANY = _MON.replace("(?P<mon>", "(?:")
_TEXT_NOYEAR = re.compile(rf"(?i)^(?:{_DOW}[,\s]+)?(?:{_MONTH_ANY}\.?\s+\d{{1,2}}|\d{{1,2}}\s+{_MONTH_ANY}\.?)(?:st|nd|rd|th)?$")                              # Friday, March 15th: the day, not the year


def _clean_date(d: str) -> str:
    """A date as the number reader takes it: "2024. 03. 12." (Hungarian, Korean) is "2024.03.12"."""
    return re.sub(r"\s+", "", d).rstrip(".")


def _time_parts(s: str) -> tuple[int, int, int] | None:
    m = _TIME.match(re.sub(r"\s+", "", s))              # "2:05 p. m." (Spanish) is "2:05p.m."
    if not m: return None
    h, mi, se, ap = int(m[1]), int(m[2]), int(m[3] or 0), (m[4] or "").lower()
    if ap:
        if not 1 <= h <= 12: return None
        h = h % 12 + (12 if ap == "p" else 0)
    return (h, mi, se) if h < 24 and mi < 60 and se < 60 else None


def _text_date(s: str) -> str | None:
    """A date with the name of the month ("15-Mar-24", "Mar 15, 2024", "Friday, March 15th, 2024") as "2024-03-15", else None. English month names; a year is needed."""
    s = s.strip(" ,")
    m = _TEXT_DMY.match(s) or _TEXT_MDY.match(s)
    if not m: return None
    y = int(m["y"]); y = y + 2000 if y < 100 else y
    try: return datetime(y, _MONTH_NUM[m["mon"][:3].lower()], int(m["d"])).strftime("%Y-%m-%d")
    except ValueError: return None


def _is_day_label(s: str) -> bool:
    """A line that only names a day with a date ("Friday, March 15th", "March 15, 2024", "15/03/2024"): a divider between days, not a message. A bare "Today" or "Friday" can be a message."""
    s = s.strip(" ,[]()—–-·")
    return bool(_text_date(s) or _TEXT_NOYEAR.match(s) or _NUMDATE.match(_clean_date(s)))


_ZONE_END = re.compile(rf"(?:(?<=\d)|(?<=[AaPp][Mm])|(?<=[ap]\.m\.)|(?<=[AP]\.M\.))\s?(?:(?:{_ZONE_WORDS})(?:\s?[+\-]\d{{1,2}}(?::?\d{{2}})?)?|Z)(?![^\W\d_])$|(?<=:\d\d)\s?[+\-]\d{{2}}:?\d{{2}}$")          # a zone at the end of a stamp; a number with a sign counts only right after a time ("14:05 +0200"), never after a date ("14:05, 15-03-2024")
_ISO_ZONE = re.compile(rf"(?:[.,]\d{{1,6}})?(?:\s?[+\-]\d{{2}}:?\d{{2}}|{_ZONE})")          # what may follow the time of an ISO stamp: seconds, and a zone


def _split_stamp(stamp: str, *, time_only: bool = False) -> tuple[str | None, str] | None:
    """(date, time) of a stamp as text the number reader takes, or None. The date comes first ("12/03/2024, 14:05", "2024-03-12T14:05:00") or last ("14:05, 15/03/2024", "2:05 PM, 3/15/2024") or has the
    name of the month ("15-Mar-24 02:05 PM", "Mar 15, 2024 2:05 PM"). With `time_only` a time alone ("14:05", "2:05 PM", "Today at 2:05 PM") is a stamp too, and its date is None."""
    if len(stamp) > 80: return None                                      # a date and a time are never this long (and a long string of spaces would make the patterns below slow)
    stamp = stamp.strip(); z = _ZONE_END.search(stamp)
    if z and re.search(r"\d", stamp[:z.start()]): _note_zone(stamp[z.start():]); stamp = stamp[:z.start()].rstrip()          # "2024-03-15 00:05 CET", "15/03/2024 14:05 +0200": the zone is left out, the clock time is kept
    stamp = re.sub(r"\s(?:at|à|um|klo)\s", " ", stamp)          # "12/03/2024 at 14:05", French "à", German "um", Finnish "klo"
    parts = re.split(r"[,\s]+", stamp, maxsplit=1)
    if len(parts) == 2:
        d, t = parts[0], parts[1].strip()
        if _NUMDATE.match(d) and _time_parts(t): return d, t
        t2 = re.sub(r"\s+", "", t)
        if _NUMDATE.match(d) and _time_parts(t2): return d, t2
    # ISO with T, or "2024-03-12T14:05:00"
    m = re.match(r"^(\d{4}-\d{2}-\d{2})[T ]?(\d{2}:\d{2}(?::\d{2})?)", stamp)
    if m:
        if _ISO_ZONE.fullmatch(stamp[m.end():]) and not re.fullmatch(r"(?:[.,]\d{1,6})?\s?(?:Z|UTC|GMT|[+\-]00:?00)", stamp[m.end():]): _note_zone(re.sub(r"^[.,]\d{1,6}", "", stamp[m.end():]))          # a zone that changes the clock time is said
        return m[1], m[2]
    m = re.match(rf"^(?P<d>\d{{1,4}}\s?[/.\-]\s?\d{{1,2}}\s?[/.\-]\s?\d{{1,4}}\.?)(?:\s?г\.?)?[,\s]+(?P<t>{_TIMEPAT})$", stamp)          # the date first, with spaces after the dots: Czech, Slovak, Slovenian, Croatian "15. 3. 2024 08:20:00"
    if m and _time_parts(m["t"]) and _NUMDATE.match(_clean_date(m["d"])): return _clean_date(m["d"]), m["t"]
    m = re.match(rf"^(?P<t>{_TIMEPAT})[,\s]+(?P<d>\d{{1,4}}\s?[/.\-]\s?\d{{1,2}}\s?[/.\-]\s?\d{{1,4}}\.?)$", stamp)          # the time first: WhatsApp Web "14:05, 15/03/2024"
    if m and _time_parts(m["t"]) and _NUMDATE.match(_clean_date(m["d"])): return _clean_date(m["d"]), m["t"]
    m = re.match(rf"^(?P<d>.+?)[,\s]+(?P<t>{_TIMEPAT})$", stamp) or re.match(rf"^(?P<t>{_TIMEPAT})[,\s]+(?P<d>.+)$", stamp)          # a date with the name of the month
    if m and _time_parts(m["t"]):
        iso = _text_date(m["d"])
        if iso: return iso, m["t"]
        if time_only and _TEXT_NOYEAR.match(m["d"].strip(" ,")): return None, m["t"]          # Slack: "Mar 15th at 2:05 PM" (no year): the time of day only
    if time_only:
        t = re.sub(r"(?i)^(?:today|yesterday)\s*", "", stamp).strip()
        if re.fullmatch(r"\d:\d{2}", t): return None                       # "John 3:16" is a verse, not a name and a time: a bare time is two digits for the hour, or has AM/PM, seconds or a date
        if re.fullmatch(_TIMEPAT, t) and _time_parts(t): return None, t
    return None


def _day_first(dates: list) -> bool:
    """True when the dates read day/month/year. A first part above 12 means day first; a second part above 12 means month first; when nothing decides, day first."""
    first_big = second_big = False
    for d in dates:
        m = _NUMDATE.match(_clean_date(d)) if d else None
        if not m or len(m[1]) == 4: continue
        a, b = int(m[1]), int(m[2])
        first_big |= a > 12; second_big |= b > 12
    return not (second_big and not first_big)


def _to_epoch(date_s: str | None, time_s: str, day_first: bool) -> float | None:
    m = _NUMDATE.match(_clean_date(date_s)) if date_s else None; tp = _time_parts(time_s)
    if not m or not tp: return None
    a, b, c = int(m[1]), int(m[2]), int(m[3])
    if len(m[1]) == 4: y, mo, d = a, b, c
    else:
        y = c + 2000 if c < 100 else c
        d, mo = (a, b) if day_first else (b, a)
    try: return _epoch(datetime(_year(y), mo, d, *tp))
    except (ValueError, OverflowError): return None


def _parse_any_time(v) -> float | None:
    """A time as found in CSV or JSON: epoch seconds or milliseconds, ISO text, or a common date text. None when it cannot be read, and that includes a number or a date too big to be a time (an absurd
    value in a file is a time we cannot use, never a failed upload)."""
    try: return _any_time(v)
    except (OverflowError, ValueError, OSError, TypeError, IndexError, RecursionError): return None


_AMPM = re.compile(r"(?i)(?<=\d)\s*([ap])\.?\s?m\b\.?")          # "2:05 PM", "2:05pm", "2:05 p. m."


def _any_time(v) -> float | None:
    if v is None or isinstance(v, bool): return None
    if isinstance(v, (int, float)):
        x = float(v)
        if x > 1e11: x /= 1000.0
        return x if 0 < x < 4e9 else None
    s = str(v).strip()
    if not s: return None
    if re.fullmatch(r"\d{9,13}(\.\d+)?", s): return _any_time(float(s))
    s = re.sub(r"^(2[4-7]\d\d)(?=-\d)", lambda m: str(_year(int(m[1]))), s)          # "2567-03-15T14:05:00": the Buddhist calendar
    try: return _epoch(datetime.fromisoformat(s.replace("Z", "+00:00")))
    except (ValueError, OverflowError): pass
    am = _AMPM.search(s)
    plain = s if not am else (s[:am.start()] + " " + s[am.end():]).strip()          # the date reader below ignores AM and PM, so they are taken off and put back (2:05 PM is 14:05, not 02:05)
    try: dt = parsedate_to_datetime(plain)
    except (TypeError, ValueError, IndexError, OverflowError): dt = None
    if dt is not None and am:
        dt = dt.replace(hour=dt.hour % 12 + (12 if am[1].lower() == "p" else 0)) if 1 <= dt.hour <= 12 else None          # "14:05 PM" is not a time
    if dt is not None: return _epoch(dt)
    st = _split_stamp(s)
    if st: return _to_epoch(st[0], st[1], _day_first([st[0]]))
    return None


# ---- line formats -----------------------------------------------------------------------------------------------------------------------------------------------------------------

# The header of a WhatsApp line: a date (day first, month first or year first: "12/03/2024", "3/12/24", "2024-03-12", "2024. 03. 12."), a comma or not, a word between date and time ("à", "at", "um", "klo"), a time
# (24-hour, or 12-hour with AM/PM, "p.m." or the Spanish "p. m."), then a dash, or nothing for the bracketed iOS style.
def _wa_head(between: str) -> str:
    """The start of a stamped line as pattern text: `[`, a date, `between` the date and the time, the time, a zone and a `]`. The WhatsApp reader and the reader of dated lines (`_DATED`) share it."""
    return (r"^\[?(?P<d>\d{4}[/.\-]\s?\d{1,2}[/.\-]\s?\d{1,2}\.?|\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}|\d{1,2}\.\s?\d{1,2}\.\s?\d{2,4}\.?)(?:\s?г\.?)?(?P<comma>,?)" + between + r"(?:(?:à|at|um|klo)\s+)?"
            rf"(?P<t>\d{{1,2}}(?:[:.]|\s?h\s?)\d{{2}}(?:[:.]\d{{2}})?(?:\s?[AaPp]\.?\s?[Mm]\.?)?)(?P<z>{_ZONE})?(?P<br>\])?\s*")


_WA = re.compile(_wa_head(r"\s+") + r"(?P<dash>(?:-|–)\s+)?(?P<rest>.*)$")
# A date and a time, then a bar (or a long dash, or nothing but a space), then the name: "2026-11-06 18:00:00 | Ann: hi", "2026-11-06T18:00:00Z | Ann | hi" (a paste of a log). The dash of WhatsApp is the WhatsApp reader's.
_BARS = "|¦│┃║∣ǀ❘⎪︱‖丨｜┆┊—"          # the vertical bar and what looks like it (a font, a phone keyboard or an input method puts one of these in its place); the long dash is the old one
_DATED = re.compile(_wa_head(r"(?:\s+|(?<=\d)T)").replace("(?P<z>", r"(?:(?<=\d\d:\d\d:\d\d)[.,]\d{1,9})?(?P<z>", 1) + rf"(?P<bar>[{_BARS}]\s*)?(?P<rest>.*)$")
_BRACKET = re.compile(rf"^\[\s{{0,8}}([^\]\n]{{6,40}})\]\s*(?:[{_BARS}]\s*)?(.*)$")          # "[2026-11-06 18:00] | Ann: hi": the bar is not part of the name          # "[15-Mar-24 02:05 PM] Ann: hi". Every repeat is bounded or cannot match what comes before it (a line of 200,000 spaces after "[" once took the whole server hours)
_SPEAKER = re.compile(r"^([^\s:\[\]<>][^:\n]{0,39}?):\s+(.+)$")
_SPEAKER_EMPTY = re.compile(r"^([^\s:\[\]<>][^:\n]{0,39}?):\s*$")
_TAGGED_EMPTY = re.compile(r"^(\[(?!\s*\d{1,2}[:.]\d{2})(?=[^\]]*[^\W\d_]{2})[^\]\n:]{1,24}\][ ]?[^\s:\[\]<>][^:\n]{0,30}?):\s*$")          # "[Team] Rogue:" on a line of its own
_HEADER_SPEAKER = re.compile(r"^([^\s:][^:\n]{0,63}?):\s+(.+)$")              # after a date and a time the name may start with "[" or "<" and be a little longer (see plausible_header_name)
_HEADER_SPEAKER_EMPTY = re.compile(r"^([^\s:][^:\n]{0,63}?):\s*$")
# the other ways a line of a chat can start (see `_lines_plain`): a tag before the name, a time before the name, a time after it, IRC, Zoom
_TAGGED = re.compile(r"^(\[(?!\s*\d{1,2}[:.]\d{2})(?=[^\]]*[^\W\d_]{2})[^\]\n:]{1,24}\][ ]?[^\s:\[\]<>][^:\n]{0,30}?):\s+(.+)$")                                  # "[Team] Rogue: pull in 10": a game tag is part of the name, a time in brackets is not
_AFTER_TIME = re.compile(rf"^(?:[\[(]\s*{_TIMEPAT}\s*[\])]|{_TIMEPAT})[ \t]+(?:[-–—][ \t]+)?(?=\S)(.*)$")                                          # "[14:05] ", "(14:05) ", "14:05 ", "14:05 - ", "2:05 PM "
_NAME_STAMP = re.compile(rf"^((?:\[(?!\s*\d)[^\]\n:]{{1,24}}\]\s{{0,8}})?[^\s:\[\]<>][^:\n]{{0,38}}?)\s{{0,8}}[\[(]\s{{0,8}}(?:\d{{1,4}}[/.\-]\d{{1,2}}[/.\-]\d{{1,4}},?\s{{1,8}})?{_TIMEPAT}\s{{0,8}}[\])]\s{{0,8}}:\s+(.+)$")          # "Ann (14:05): hi", "Ann [2:05 PM]: hi"
_IRC = re.compile(r"^<\s*[@+%~&]?([^>\s][^>]{0,30}?)\s*>\s+(.+)$")                                                                              # "<rogue> pull in 10" (a mark of rank before the nick is dropped)
_IRC_SYSTEM = re.compile(r"^(?:\*{1,3}|-!-|---|-->|<--|=-=)\s")                                                                                  # "* rogue waves", "*** mage joined", "-!- tank quit"
_TABS = re.compile(rf"^(?:\d{{1,4}}[/.\-]\d{{1,2}}[/.\-]\d{{1,4}}[ T,]+)?{_TIMEPAT}[ ]*\t+([^\t\n]{{1,40}})\t+(.+)$")                                                  # "14:05<TAB>Ann<TAB>hi" (LINE), "2024-03-15 14:05:33<TAB>nick<TAB>hi" (WeeChat)
_ZOOM = re.compile(r"^\d{1,2}:\d{2}(?::\d{2})?(?: +|\t+)From\s+([^\s:\t][^:\t]{0,59}?)\s{0,3}(?:\bto\s+[^\s:\t][^:\t]{0,39}?\s{0,3})?:\s*(.*)$")          # "14:05:00 From  Ann Smith : hi", "14:05:00<TAB>From Ann Smith to Everyone:<TAB>hi". The name cannot start with a space and cannot be longer than 60 characters, so "From" and a line of spaces is not slow
_SYSTEM = re.compile(r"(end-to-end encrypted|<media omitted>|image omitted|video omitted|audio omitted|sticker omitted|this message was deleted|you deleted this message|"
                     r"messages and calls are|joined using this group|changed the subject|changed this group|created group|left$|was added|were added|removed$)", re.I)


_NAME_PUNCT = frozenset("’‘–—“”…·•")      # typographic punctuation that real names have ("O’Brien", "Sam – work"); plain ASCII punctuation is always allowed
_NO_NAME_CHARS = "\t\x0b\x0c\r  "


def _odd_symbol(ch: str) -> bool:
    """A character that is not part of an ordinary display name: not a letter or digit, not ASCII punctuation (`~ Maria`, `Sam (work)`, `Dr. Lee`), not a space, accent or joiner, not typographic punctuation, not an
    emoji or other picture symbol. What is left is the currency signs, math signs, `§`, `¦`, `°` and the other symbols that fill a name made out of binary garbage."""
    if ch.isalnum() or ch in _NAME_PUNCT or ch < "\x7f": return False
    cat = unicodedata.category(ch)
    if cat[0] in "MZ" or cat == "Cf": return False                      # accents, spaces, joiners
    return not (cat in ("So", "Sk") and ord(ch) >= 0x2190)                # emoji and other picture symbols (what is below U+2190 is mostly ordinary symbols: ¦ © ° ...)


def plausible_speaker(name: str) -> bool:
    """A name a person could have in a chat: 1 to 5 words, at most 40 characters, with letters in it, no control characters and no U+FFFD (also no lone surrogates and no private-use characters), and at most
    2 percent odd symbols. A phone number, a time ("7 PM", "9:30"), `---` or `PYh“¥Ä�ÞOýŠ` is not a name. This is what keeps a file that is not a chat from coming back as a chat of "people"."""
    n = name.strip()
    if not n or len(n) > 40 or len(n.split()) > 5 or filetypes._JUNK.search(n) or any(c in n for c in _NO_NAME_CHARS) or n[0] == "{": return False          # (a name that starts with "{" is a piece of JSON)
    if not any(c.isalpha() for c in n) or re.fullmatch(r"(?i)https?|ftp", n) or _CLOCK.fullmatch(n) or _date_in_name(n): return False
    return sum(1 for c in n if _odd_symbol(c)) * 50 <= len(n)


_DATE_DMY = re.compile(r"(?<![\d/.\-+])(\d{1,2})([/.\-])(\d{1,2})\2(\d{4}|\d{2})(?!\d|[/.\-]\d)(?=\s{0,3}[-–—\]])")          # a date with the day or the month first, the same sign twice, a year of 2 or 4 digits, no more numbers in the chain, and a dash or a "]" after it (where a stamp meets the name)
_DATE_YMD = re.compile(r"(?<![\d/.\-+])(\d{4})([/.\-])(\d{1,2})\2(\d{1,2})(?!\d|[/.\-]\d)(?=\s{0,3}[-–—\]])")


def _date_in_name(n: str) -> bool:
    """A REAL date inside a name: "CH, 15/03/2024 - Ann" is the end of a time stamp that this reader did not understand, not a name. A phone number is not a date, however it is written: "+7 916 123-45-67",
    "070-123-45-67", "06.12.34.56.78", "+380 50 123-45-67", "8-916-123-45-67", "+48 600-12-34-56": a date has a day up to 31 and a month up to 12 (or a year of 4 digits first), the same sign twice, and it is not
    one piece of a longer chain of numbers with signs, and a dash or a "]" comes right after it (that is where the end of a stamp meets the name: "CH, 15/03/2024 - Ann"). A name with no letter in it (a number), or
    one that starts with "+", is never a date, and a contact saved with a birthday ("Ann 12/05/1999") is a name. (Wave 3 took the groups of any phone number for a date.)"""
    if n[:1] == "+" or not any(c.isalpha() for c in n): return False
    for m in _DATE_DMY.finditer(n):
        a, b, y = int(m[1]), int(m[3]), m[4]
        if ((1 <= a <= 31 and 1 <= b <= 12) or (1 <= a <= 12 and 1 <= b <= 31)) and (len(y) == 2 or 1900 <= int(y) <= 2100): return True
    return any(1900 <= int(m[1]) <= 2100 and 1 <= int(m[3]) <= 12 and 1 <= int(m[4]) <= 31 for m in _DATE_YMD.finditer(n))
_CLOCK = re.compile(r"(?i)\d{1,2}(?:[:.]\d{2}){0,2}\s*(?:[ap]\.?\s?m\.?)?")          # "7 PM", "9am", "10:30", "9:30 a. m.": a time of day, not a name
_PARTICLES = frozenset("de del dels della di da dos das do du la las le los el van von der den ten ter bin ibn al y e of the and jr sr".split())          # lower-case parts of long names ("María de los Ángeles")


def _is_picture(ch: str) -> bool:
    return unicodedata.category(ch) in ("So", "Sk") and ord(ch) >= 0x2190


def _sentence_like(name: str) -> bool:
    """More than 5 words and a lower-case word that is not a part of a family name, or an end with a full stop, a question mark or an exclamation mark: the start of a sentence, not a name."""
    words = name.split()
    return len(words) > 5 and (name[-1] in ".!?" or any(w[:1].isalpha() and w[:1].islower() and w.casefold() not in _PARTICLES for w in words))


def plausible_header_name(name: str, closed: bool = False) -> bool:
    """A name on a line that starts with a date and a time. Such a line is a message, so the name is held to less than in a plain "Name: text" line: WhatsApp shows a contact that is not saved by its phone number
    ("+1 416 555 0199"), and a contact can be named with digits, an emoji, a role in brackets ("[Work] Ben", "<Ben>"), or a long name of up to 64 characters. What stays out is what a name cannot be:
    nothing in it that is a letter, a digit or a picture; control characters, U+FFFD, lone surrogates; odd symbols; a link; the start of a sentence (see `_sentence_like`); and what is left of the time when a phone
    writes the 12-hour time in a language this reader does not know ("2:05 μ.μ. - Ann" in Greek, "2:05 CH - Ann" in Vietnamese, "2:05 du. - Ann" in Hungarian: the name would be "μ.μ. - Ann"); a date in the name; a "]"
    with no "[" before it. A name such as "Mike - Plumber" is a name (but see `_glued_marks`: when nearly every name in a file starts like that, it is a mark of the time). `closed`: the line has a dash or a "]"
    right after the time ("09:00 - IT - Ann"), so nothing between the time and the name can be the mark of a 12-hour clock: "IT", "HR" and "FC" before the second dash belong to the name."""
    n = name.strip()
    if not n or len(n) > 64 or filetypes._JUNK.search(n) or any(c in n for c in _NO_NAME_CHARS): return False
    if not any(c.isalnum() or _is_picture(c) for c in n) or re.fullmatch(r"(?i)https?|ftp", n): return False
    if not closed and " - " in n and _TIME_MARKER.match(n.split(" - ", 1)[0].strip()): return False
    if _date_in_name(n) or ("]" in n and "[" not in n[:n.index("]")]): return False          # a date in the name, or a "]" with no "[" before it ("下午] Ann"): the rest of a stamp
    return sum(1 for c in n if _odd_symbol(c)) * 50 <= len(n) and not _sentence_like(n)


_TIME_MARKER = re.compile(r"(?:[^\W\d_]{1,2}\.){1,3}$|(?-i:[A-Z]{2})$|(?i:am|pm|sa|ch)\.?$|[\u0600-\u06ff]$")          # "μ.μ.", "π.μ.", "du.", "a.m.", "CH", "SA", "PM", the Arabic letters for am and pm


_MEMO: ContextVar[dict | None] = ContextVar("ptb_name_memo", default=None)          # answers of `plausible_speaker` for the file being read; nothing is kept after `parse` returns


def _name_ok(name: str) -> bool:
    memo = _MEMO.get()
    if memo is None: return plausible_speaker(name)
    ok = memo.get(name)
    if ok is None: ok = memo[name] = plausible_speaker(name)
    return ok


def _header_name_ok(name: str, closed: bool = False) -> bool:
    memo = _MEMO.get()
    if memo is None: return plausible_header_name(name, closed)
    key = ("header", name, closed); ok = memo.get(key)
    if ok is None: ok = memo[key] = plausible_header_name(name, closed)
    return ok


def _wa_match(line: str):
    m = _WA.match(line)
    return m if m and (m["comma"] or m["dash"]) and not re.match(rf"[{_BARS}]", m["rest"]) else None          # a bar after the time is the dated reader's line          # without a comma or a dash it is a Slack/Teams-style line, handled by the bracketed reader


# What a line reader gives back: the messages, and for the document check the (name, text) entries it saw (None: a table or a mail has nothing to check), the number of "Name: text" lines that were kept inside the
# message before them (`folded`), the name of the format when it is not the reader's own, and whether a long table was cut to its first or last rows (`cut`).

@dataclass
class Read:
    msgs: list[dict]
    entries: list | None = None
    folded: int = 0
    fmt: str | None = None
    cut: bool = False
    lines: list[str] | None = None          # the lines the reader took, when it cleaned them first: `_parse` checks the chat against the same lines


# Each message made by a line reader carries `_lines`: how many lines of the file it is made of (its own line, its continuation lines, and for a system line the line itself). `parse` uses the total
# to see how much of the file is the chat. It is taken off again before the messages leave this module.

def _watched(items, what: str = "Reading the lines"):
    """The items of a long list, looking now and then whether the person stopped the reading (reading.check) and saying how far it is ("Reading the lines: 65,536 of 953,000."): the readers go over every line of a
    file, and a file can have millions."""
    n = len(items)
    for k, x in enumerate(items):
        if not k & 0x7FFF: reading.check(); reading.report(f"{what}: {k:,} of {n:,}.", k, n)
        yield x


def _colon_speaker(rest: str, m=None):
    """"Ann: hi" (and "Ann:") after a date and a time. A name has no bar in it ("Ann | Note: x" is a name, a bar and a text)."""
    sp = _HEADER_SPEAKER.match(rest) or _HEADER_SPEAKER_EMPTY.match(rest)
    return sp if sp and "|" not in sp[1] else None


def _lines_whatsapp(lines: list[str], match=_wa_match, closed_of=lambda m: bool(m["br"] or m["dash"]), speaker_of=_colon_speaker) -> list[dict] | None:
    """Lines that start with a date and a time. `match` finds the start of a line (WhatsApp: a comma or a dash after the date; the reader of dated lines uses `_lines_dated`), `closed_of` says that the name starts
    right after a mark (a dash, a "]", a bar) and `speaker_of` cuts the name from the text."""
    hits = [m for m in map(match, lines) if m]
    if len(hits) < 2 or len(hits) < 0.05 * max(1, len([l for l in lines if l.strip()])): return None          # long messages that run over many lines are fine: `_check_lines` decides how much of the file is the chat
    day_first = _day_first([m["d"] for m in hits]); out: list[dict] = []; cur: dict | None = None
    for l in _watched(lines):
        m = match(l); t = _to_epoch(m["d"], m["t"], day_first) if m else None
        if m and t is not None:
            if m["z"]: _note_zone(m["z"])
            rest = m["rest"]; sp = speaker_of(rest, m)
            named = bool(sp) and not _SYSTEM.search(rest[:len(sp[1]) + 2])
            closed = closed_of(m)          # a dash or a "]" right after the time: the name starts there
            if named and _header_name_ok(sp[1], closed):
                cur = {"who": sp[1].strip(), "text": sp[2] if sp.lastindex >= 2 else "", "t": t, "_lines": 1, "open": not closed}; out.append(cur)          
            else:          # a system line ("X joined", encryption notice): counted, never a message. A line with a name that is refused, and is not the start of a sentence, is counted with the name, and `parse` says so
                cur = None; out.append({"who": "", "text": "", "t": t, "system": True, "_lines": 1, **({"label": sp[1].strip()} if named and not _sentence_like(sp[1]) else {})})
        elif cur is not None and l.strip(): cur["text"] += "\n" + l; cur["_lines"] += 1
    for x in out:
        if not x.get("system") and (not x["text"].strip() or _SYSTEM.fullmatch(x["text"].strip().lower())): x.update(system=True, who="", text="")          # "<Media omitted>" and the like: counted, never a message
    if not any(not x.get("system") for x in out) and any(x.get("label") for x in out): return None          # no message, and lines whose "name" is not a name (the time in a style this reader does not know, "2:05 μ.μ. - Ann"): it is the dates that could not be read
    if _glued_marks([x["who"] if x.get("open") else "-" for x in out if not x.get("system")]): return None          # nearly every "name" starts with the same few words and a dash AND the time is not followed by a dash or a "]": they are the mark of a 12-hour clock in a language this reader does not know. Where the dash comes right after the time ("09:00 - ACME - Ann") the words before the second dash are part of the name
    return out


def _dated_match(line: str):
    m = _DATED.match(line)
    return m if m and m["rest"].strip() and not re.match(r"[-–]\s", m["rest"]) else None          # (a dash right after the time is a WhatsApp line: that reader has it)


_BAR_SPEAKER = re.compile(r"^([^\s|:][^|:\n]{0,39}?)\s*\|\s*(.+)$")


def _bar_speaker(rest: str, m=None):
    """"Ann | hi": the name and the text with a bar between them, after a date, a time and a bar."""
    return _BAR_SPEAKER.match(rest) if m is not None and (m["bar"] or "").startswith("|") else None


_LEAD = re.compile(r"^[\s\u200b\u200c\u200d\u2060\ufeff\u00ad]+")          # what a copy leaves in front of a line: white space of any kind (a blank, a tab, an ideographic space) and invisible marks


def _message_start(line: str) -> bool:
    """The line is the start of a message of the reader of dated lines: a date, a time, a named speaker and some words."""
    m = _dated_match(line)
    sp = (_colon_speaker(m["rest"], m) or _bar_speaker(m["rest"], m)) if m else None
    return bool(sp) and sp.lastindex is not None and sp.lastindex >= 2 and bool(sp[2].strip())


def _glued_start(line: str, limit: int = 200) -> int:
    """Where a message starts in a line that has a few words in front of it ("add timestamp to this: 2026-11-06 18:00:00 | Ann: hi"): 0 when there is nothing to cut. Fewer than `limit` characters may stand in front,
    and what follows must be a whole message (a sentence or a heading that only holds a date, "Chat of 2026-11-06 18:00 about the draft:", is not cut)."""
    for k in range(1, min(len(line), limit)):
        if line[k - 1] in " :" and line[k].isdigit() and _message_start(line[k:k + 400]): return k
    return 0


def _dated_lines(lines: list[str]) -> tuple[list[str], bool]:
    """The lines as the reader of dated lines takes them, one for one, and whether words were cut off. What a copy leaves in front of the lines is taken off when it is in front of every line that starts with a date
    (a block that is pasted from a code box, a mail or a window is often indented; a selection that starts at the first word has nothing in front of its first line, which on its own is always cleaned) and these lines are
    most of the text. A few lines with blanks in front of them among lines that start with a date at the start of the line (a log quoted inside a message) are not a paste that is indented, and the blanks in front of the lines of a message stay. The words a person typed in front of the first date ("add timestamp to this: ...") are cut off, also on the last line of a longer preface."""
    body = [i for i, l in enumerate(lines) if l.strip()]
    if not body: return list(lines), False
    stripped = [_LEAD.sub("", l, count=1) for l in lines]
    rest = body[1:]
    straight = sum(1 for i in rest if _dated_match(lines[i])); led = sum(1 for i in rest if not _dated_match(lines[i]) and _dated_match(stripped[i]))
    whole = bool(led) and straight == 0 and led + (1 if _dated_match(stripped[body[0]]) else 0) >= LINE_SHARE * len(body)          # every other line that starts with a date has blanks in front of it, and the lines that start with a date are most of the text
    out = list(stripped) if whole else list(lines)
    out[body[0]] = stripped[body[0]]
    cut = False
    if not _dated_match(out[body[0]]):
        k = _glued_start(out[body[0]])
        if k: out[body[0]] = out[body[0]][k:]; cut = True
    if not cut:          # the words may stand in front of the chat on the last line of a longer preface ("Here are 50 messages.\n\nadd timestamp to this: 2026-11-06 18:00:00 | Ann: hi"): the nearest line in front of the first dated line
        first = next((i for i in body if _dated_match(out[i])), None)
        near = max((i for i in body if first is not None and body[0] < i < first), default=None)
        if near is not None:
            k = _glued_start(stripped[near], 80)
            if k: out[near] = stripped[near][k:]; cut = True
    return out, cut


def _lines_dated(lines: list[str]) -> list[dict] | None:
    """Lines that start with a date and a time and then have "Name: text" after a bar, a long dash or only a space ("2026-11-06 18:00:00 | Ann: hi"; also "... | Ann | hi" with a bar after the name). The same
    reading as WhatsApp lines, with its checks. With nothing between the time and the name (a log: "2026-11-06 18:00:00 INFO: started") at least 8 of every 10 dated lines must be messages of a named person.
    Blanks in front of a line and words in front of the first date are left out (`_dated_lines`)."""
    clean, cut = _dated_lines(lines)
    if clean != lines:          # the blanks taken off the lines count only when they make more messages and the messages talk to each other
        raw = _lines_dated_of(lines); got = _lines_dated_of(clean)
        n = _real(got)
        if n > _real(raw) and _real(raw) < 2 and (not n or sum(1 for x in got if not x.get("system") and headings.conversation(x["text"])) < 0.5 * n or headings.verdict([(x["who"], x["text"]) for x in got if not x.get("system")], dated=False)): return Read(raw, lines=lines) if raw else raw
        if cut and got: _flag("undecorated")          # (words were cut off in front of the chat: it is said)
        return Read(got, lines=clean) if got else got          # (the checks after the reader, the note about the order of day and month and the count of lines look at the lines the reader took)
    return _lines_dated_of(lines)


def _msgs_of(got) -> list[dict]:
    """The messages a line reader gave back: a list, or a Read (the reader of dated lines hands on the lines it took)."""
    return (got.msgs if isinstance(got, Read) else got) or []


def _real(got) -> int:
    return sum(1 for x in _msgs_of(got) if not x.get("system"))


def _lines_dated_of(lines: list[str]) -> list[dict] | None:
    dated = [m for m in map(_dated_match, lines) if m]
    for speaker_of in (_colon_speaker, _bar_speaker):
        got = _lines_whatsapp(lines, _dated_match, lambda m: bool(m["bar"]), speaker_of)
        real = sum(1 for x in got or () if not x.get("system"))
        if real >= 2 and (any(m["bar"] for m in dated) or real >= 0.8 * len(dated)): return got
    return None


GLUED_SHARE = 0.8                      # this share of the names of a dated file, or more, ...
GLUED_MAX_MARKS = 6                    # ... all starting with one of at most this many different "marks" (am, pm, morning, evening ...) and a dash or a "]", is the time of a 12-hour clock, not names


def _glued_marks(whos: list[str]) -> bool:
    """True when the names of a file with dates start like "下午 - Ann", "PM - Ann", "odp. - Ben", "下午] Ann": the part in front of the dash (or of the "]") is what a phone writes after a 12-hour time in a language
    this reader does not know. A contact named "Mike - Plumber" is a name; it is a mark only when nearly EVERY name is like that and the beginnings are few (two or three for am and pm, up to six for the parts
    of a day), and they do not all look like first names (a word that starts with a capital and goes on in small letters: "Mike", "Sara"; a mark of the time is short, has a dot, is in capitals or is not Latin).
    `parse` asks only about the lines where something stands between the time and the dash ("2:05 下午 - Ann"): where the dash comes right after the time, the contact is "ACME - Ann", "Apt 4B - Lee", "dev - ann",
    "Анна - Бухгалтер" or "2019 - Ann", in any script, and the words before the dash belong to the name (wave 3 refused 10 of 14 such files)."""
    if len(whos) < 2: return False
    marks = []
    for w in whos:
        head = w.split(" - ", 1)[0] if " - " in w else w.split("]", 1)[0] if "]" in w and "[" not in w[:w.index("]")] else None
        if head is not None and head.strip() and len(w) > len(head) + 1: marks.append(head.strip())
    return len(marks) >= GLUED_SHARE * len(whos) and len({m.casefold() for m in marks}) <= GLUED_MAX_MARKS and not all(_NAMELIKE_HEAD.fullmatch(m) for m in set(marks))


_NAMELIKE_HEAD = re.compile(r"[A-ZÀ-Þ][a-zà-ÿ]{2,}(?: [A-ZÀ-Þ][a-zà-ÿ]+)?")

# ---- a paste with something in front of the date, bold names, a lone code fence ----------------------------------------------------------------------------------------------------------
# What a program puts in front of a line when it copies it (a word processor, a chat window, a mail reply, a terminal) is not part of the chat: white space, a bullet, a number, a quote mark ">", the number of
# the line (`cat -n`), a mark that opens around the stamp ("`", "**", a quote), and, on the first line only, the words a person typed in front of the paste ("add timestamp to this: 2026-11-06 ...").
# `_undecorate` takes these off, but ONLY when (1) the lines with a mark are nearly all marked the same way (white space alone always counts as the same), (2) the lines then read as a chat with the same
# readers and the same checks as before, with MORE messages than before, and (3) when the text was not read as a chat at all before, the messages talk to each other (`headings.conversation` in at least half of them,
# and `headings.verdict` as for a plain "Name: text" file says nothing against it). It also makes the names plain ("**Ann**: hi", "**Ann:** hi", "<b>Ann</b>: hi", a full-width colon) and drops a code fence that is the first or the last line,
# when at least 80 percent of the lines are like that and the number of messages stays the same or goes up. Anything else comes back as it was.
_ODD = "\u200c\u200d"                                                                                              # (what `normalize` leaves: the zero-width joiner and non-joiner, which are part of some emoji and some scripts)
_DECO = re.compile(rf"[\s{_ODD}]+|>[ \t]?|[-*+•◦▪●○■‣–—·➤→✔☐▶§o\uf0b7][ \t]+|[\u2190-\u2bff\U0001F000-\U0001FAFF][\ufe0f]?[ \t]+|\(?\d{{1,4}}[.):\-]?[ \t]+|\[\d{{1,4}}\][ \t]*|#\d{{1,4}}[ \t]+|\d{{1,6}}[ \t]*[\t│|:][ \t]*"
                   r"|(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]{0,6}\.?,?[ \t]+|```|~~~|\*\*|__|[`*_\"'“‘(<{~]")
_PLAIN_WS = re.compile(rf"[\s{_ODD}]+")
_CLOSE = {"`": "`", "```": "```", "~~~": "~~~", "**": "**", "*": "*", "__": "__", "_": "_", '"': '"', "'": "'", "“": "”", "‘": "’", "(": ")", "<": ">", "{": "}", "~": "~"}
_FENCE_LINE = re.compile(r"^\s*(?:```|~~~)[\w+-]{0,12}\s*$")
_EMPH_MD = re.compile(r"^(\*\*|__|\*|_|`|~~)([^\s:*_`~|][^:*_`~|\n]{0,38}?)(:?)\1(:?)[ \t]+(\S.*)$")
_EMPH_HTML = re.compile(r"^<(b|strong|i|em)>([^<:\n]{1,40}?)(:?)</\1>(:?)[ \t]+(\S.*)$")
_FULLWIDTH_COLON = re.compile(r"^([^:：|\n]{1,40})：[ \t]*(\S.*)$")
_HEAD_GLYPH = re.compile(r"^([,/·•>*=;.])[ \t]+(?=\S)")          # a mark of punctuation between the stamp and the name that is not a bar: "2026-11-06 18:00:00, Ann: hi", "... / Ann: hi", "... > Ann: hi" ("~ Ann", "@ann", "+1 416", "[Work] Ann" are names)
LEAD_MAX = 200                         # the words in front of the first message: at most this many characters
DECO_MAX = 24                          # what stands in front of any other line: at most this many characters
DECO_SHARE = 0.8                       # the same kind of mark in front of at least this share of the lines that have one (white space alone is always one kind)
TALK_SHARE = 0.5                       # a paste that was changed has to talk: at least this share of the messages are said to someone (a question, a greeting, thanks, "I", "you" ...)


def _stamped(l: str) -> bool:
    """The line starts with a date and a time and has something after them (the start of a line of the dated, the WhatsApp or the bracketed reader)."""
    m = _DATED.match(l)
    if m and m["rest"].strip(): return True
    b = _BRACKET.match(l)
    return bool(b and b[2].strip() and _split_stamp(b[1]))


def _strip_deco(l: str, first: bool):
    """(the marks, what is left) when the line starts with marks of decoration and what is left starts with a stamp, else None. A mark that opens around the stamp ("`", "**", a quote, "(") has to close right
    after it, and the line has to go on with a space or a bar; on the first line of the paste the closing mark may be missing (it is at the end of the last line)."""
    pos = 0; toks: list[str] = []
    while pos <= DECO_MAX:
        m = _DECO.match(l, pos)
        if not m: break
        toks.append(m.group()); pos = m.end()
    if not toks or pos > DECO_MAX or not _stamped(l[pos:]): return None
    rest = l[pos:]; closers = [_CLOSE[t] for t in reversed(toks) if t in _CLOSE]
    if closers:
        m = _DATED.match(rest)
        if not m: return None
        tail = m["rest"]; k = 0
        for c in closers:
            if not tail.startswith(c): break
            tail = tail[len(c):]; k += 1
        if k == len(closers):
            if tail and not re.match(rf"[\s{_BARS}]", tail): return None
            rest = rest[:m.start("rest")] + tail
        elif k == 0:          # not after the stamp: the whole line is in quotes, in back-ticks or in bold: the mark is at the end of the line
            end = "".join(closers); s = rest.rstrip()
            if s.endswith(end): rest = s[:-len(end)]
            elif not first: return None
        else: return None
    return toks, rest


def _lead_in(l: str):
    """Where the stamp starts when words stand in front of it on the first line ("add timestamp to this: 2026-11-06 18:00:00 | Ann: hi"), else None."""
    for m in re.finditer(r"(?<![\w.])[\[\d]", l[:LEAD_MAX + 1]):
        if m.start() and _stamped(l[m.start():]): return m.start()
    return None


def _kind(toks: list[str]) -> tuple:
    """What stands in front of a line, as a kind: white space is nothing, a number is a number."""
    return tuple(re.sub(r"\d+", "0", t).strip(" ") for t in toks if not _PLAIN_WS.fullmatch(t))


def _unmark(rests: list[str]) -> list[str]:
    """The names of a paste that has them in bold, in italics or in back-ticks ("**Ann**: hi", "**Ann:** hi", "<b>Ann</b>: hi"), or with a full-width colon: made plain, when at least 80 percent of the lines have the same."""
    for rx in (_EMPH_MD, _EMPH_HTML, _FULLWIDTH_COLON, _HEAD_GLYPH):
        hits = []
        for r in rests:
            m = rx.match(r)
            hits.append(m if m and (rx in (_FULLWIDTH_COLON, _HEAD_GLYPH) or bool(m.group(3)) != bool(m.group(4))) else None)
        if rx is _HEAD_GLYPH and len({h.group(1) for h in hits if h}) > 1: continue          # the same mark in front of every name
        if sum(1 for h in hits if h) >= DECO_SHARE * max(1, len(rests)):
            return [(f"{h.group(1).strip()}: {h.group(2)}" if rx is _FULLWIDTH_COLON else r[h.end():] if rx is _HEAD_GLYPH else f"{h.group(2).strip()}: {h.group(5)}") if h else r for h, r in zip(hits, rests)]
    return rests


_TIME_FIRST = re.compile(r"^[\[(]?\d{1,2}[:.]\d{2}(?::\d{2})?(?:\s?[AaPp][Mm])?[\])]?\s+[^\s:][^:\n]{0,30}:\s")          # "[15:51] Ann: hi", "15:51 Ann: hi": a line of a chat that has the time first
SAMPLE_LINES = 20000                   # the readers are tried on the first lines of a long paste only, to see whether marks in front of the lines make it a better chat


def _chain(text: str, lines: list[str], name: str) -> tuple[int, str | None, list[dict]]:
    """What `_detect` makes of these lines, the way `_parse` will read them (the first reader that gives anything): (the number of messages, the format, the messages); nothing when no reader gives anything."""
    try: fmt, read = _detect(text, lines, name)
    except Unreadable: return 0, None, []
    msgs = [x for x in read.msgs if not x.get("system")]
    return len(msgs), fmt, msgs


def _undecorate(lines: list[str], text: str, name: str) -> list[str]:
    body = [i for i, l in enumerate(lines) if l.strip()]
    if len(body) < 2: return lines
    first, last = body[0], body[-1]
    raw = {i for i in body if _stamped(lines[i])}
    todo: dict[int, tuple[list[str], str]] = {}
    for i in body:
        if i in raw: continue
        got = _strip_deco(lines[i], i == first)
        if got: todo[i] = got
        elif i == first:
            at = _lead_in(lines[i])
            if at: todo[i] = (["lead"], lines[i][at:])
    marked = [i for i, (t, _) in todo.items() if t != ["lead"] and i != first]
    straight = [i for i in raw if i != first]
    if marked and straight: todo = {i: v for i, v in todo.items() if v[0] == ["lead"] or i == first}          # marks (or blanks) in front of some lines that start with a date, while other lines start with a date at the start of the line, are lines quoted inside the messages ("- 12/03/2024, 14:05 - dentist" in a list, a log pasted into a message), not the marks of a paste (the first line may carry the opening mark of a quote or a fence alone, or nothing when the selection started at the first word)
    if todo:
        like = sum(1 for i in body if i not in raw and i not in todo and (_SPEAKER.match(lines[i].lstrip()) or _BRACKET.match(lines[i]) or _TIME_FIRST.match(lines[i].lstrip())))
        if like >= 0.2 * len(body): todo = {}          # a fifth of the lines or more are "Name: text" or "[time] Name: text" lines of a chat of another kind: the lines with a date are lines quoted in that chat
    stamped = sorted(raw | set(todo))
    if todo and stamped:          # the lines with a date (once the marks are off), and the lines that go on with a message between the first and the last of them, have to be most of the text
        inside = sum(1 for i in body if stamped[0] < i < stamped[-1] and i not in raw and i not in todo and not _SPEAKER.match(lines[i].lstrip()) and not _BRACKET.match(lines[i]))
        if len(stamped) + inside < LINE_SHARE * len(body): todo = {}          # (two quoted log lines in a chat, an agenda in a document)
    kinds = Counter(_kind(t) for t, _ in todo.values() if t != ["lead"])
    if not todo or len(raw) + len(todo) < 2 or (kinds and not (all(k == () for k in kinds) or kinds.most_common(1)[0][1] >= DECO_SHARE * sum(kinds.values()))): todo = {}
    clean = list(lines); gutter = any(re.fullmatch(r"0[\t│|:]", k[-1]) for k in kinds if k)
    for i, (toks, rest) in todo.items(): clean[i] = rest
    if any(t != ["lead"] and i != first for i, (t, _) in todo.items()):          # marks were found on the lines: the quote marks and the blanks in front of a line that goes on with the message before it are not its words
        for i in body:
            if i not in todo and i not in raw:
                s = lines[i]
                while (m := re.match(rf"(?:[\s{_ODD}]+|>[ \t]?)", s)): s = s[m.end():]
                if gutter: s = re.sub(r"^\d{1,6}(?:[\t│|:] ?|\s*$)", "", s)          # (the number of a line of `cat -n` is in front of every line, a line with a number and nothing else is a blank line)
                clean[i] = s
    if first in todo and todo[first][0] != ["lead"]:          # a text in quotes, back-ticks or bold: the closing mark is at the end of the last line
        closers = "".join(_CLOSE[t] for t in reversed(todo[first][0]) if t in _CLOSE)
        if closers and not todo[first][1].rstrip().endswith(closers) and clean[last].rstrip().endswith(closers): clean[last] = clean[last].rstrip()[:-len(closers)]
    heads = {i: m.start("rest") for i in body if (m := _DATED.match(clean[i])) and m["rest"].strip() and not m["br"] and not m["comma"] and not re.match(r"[-–]\s", m["rest"])}          # (plain dated lines only: the names of a WhatsApp or a bracketed chat are kept as they are written)
    if heads:
        for i, r in zip(heads, _unmark([clean[i][heads[i]:] for i in heads])): clean[i] = clean[i][:heads[i]] + r
    if first != last and _FENCE_LINE.match(clean[first]) and _FENCE_LINE.match(clean[last]): clean[first] = clean[last] = ""          # the fence of a code block around the whole paste (a chat window): not text of a message
    if clean == lines: return lines
    end = body[SAMPLE_LINES] if len(body) > SAMPLE_LINES else len(lines)
    old, new = lines[:end], clean[:end]
    if old == new: return lines
    fl = _FLAGS.get(); snap = set(fl) if fl is not None else None
    before, old_fmt, _ = _chain("\n".join(old), old, name)          # what the readers make of the text as it is, and of the text without the marks: the same readers in the same order as the real reading
    after, new_fmt, msgs = _chain("\n".join(new), new, name)
    if fl is not None: fl.clear(); fl.update(snap)          # (what the readers noted while they were tried is noted again by the one that is used)
    if after < 2 or after < before: return lines          # a reading that works is never replaced by a worse one
    if after == before: return lines if todo or old_fmt != new_fmt else clean          # no marks, the same reading: only plain names or the fence around the whole text changed
    who = Counter(x["who"] for x in msgs)
    talks = sum(1 for x in msgs if headings.conversation(x["text"])) >= TALK_SHARE * len(msgs)
    repeats = len(who) >= 2 and len(msgs) >= 2.5 * len(who)          # a few people who each write several times: a chat, also when its lines are short
    if before < 2 and (not (talks or repeats) or headings.verdict([(x["who"], x["text"]) for x in msgs], dated=False)): return lines          # the text was not read as a chat before: it has to read like one, so that a log or a list of events with marks in front of it is not read as people
    if todo: _flag("undecorated")
    return clean


def _lines_bracket(lines: list[str]) -> list[dict] | None:
    parsed = []
    for l in lines:
        m = _BRACKET.match(l)
        if m:
            st = _split_stamp(m[1]); sp = _HEADER_SPEAKER.match(m[2]) or _IRC.match(m[2])          # "[stamp] Name: text" and the IRC style "[stamp] <nick> text"
            named = bool(sp) and not _SYSTEM.search(m[2][:len(sp[1]) + 2])
            if st and named and _header_name_ok(sp[1]): parsed.append((st, sp[1].strip(), sp[2], None)); continue
            if st and m[2].strip(): parsed.append((st, None, m[2], sp[1].strip() if named and not _sentence_like(sp[1]) else None)); continue          # a stamped line without a speaker: a system line ("X joined", a call note)
        parsed.append(None)
    good = [p for p in parsed if p and p[1] is not None]
    if len(good) < 2 or len(good) < 0.05 * max(1, len([l for l in lines if l.strip()])): return None
    day_first = _day_first([p[0][0] for p in good]); out: list[dict] = []; cur = None
    for l, p in zip(lines, parsed):
        if p and p[1] is None:
            cur = None; out.append({"who": "", "text": p[2], "t": _to_epoch(p[0][0], p[0][1], day_first), "system": True, "_lines": 1, **({"label": p[3]} if p[3] else {})})
        elif p:
            t = _to_epoch(p[0][0], p[0][1], day_first); cur = {"who": p[1], "text": p[2], "t": t, "_lines": 1}; out.append(cur)
        elif cur is not None and l.strip(): cur["text"] += "\n" + l; cur["_lines"] += 1
    return out or None


# ---- "Name: text" lines ---------------------------------------------------------------------------------------------------------------------------------------------------------------

FIRST_PROSE = 60                       # characters: a first line longer than this that is not a message is the start of a text, not of a chat


def _g_name(l: str):
    m = _SPEAKER.match(l) or _TAGGED.match(l)          # "Rogue: pull in 10" and "[Team] Rogue: pull in 10"
    return (m[1], m[2]) if m else None


def _g_time(l: str):
    m = _AFTER_TIME.match(l)
    s = (_SPEAKER.match(m[1]) or _TAGGED.match(m[1])) if m else None
    return (s[1], s[2]) if s and not _AMPM_WORD.match(s[1].strip()) else None          # "9:00 AM: Welcome": AM is the end of the time, not a name


_AMPM_WORD = re.compile(r"(?i)[ap]\.?\s?m\.?$")


def _g_name_stamp(l: str):
    m = _NAME_STAMP.match(l)
    return (m[1], m[2]) if m else None


def _g_irc(l: str):
    m = _AFTER_TIME.match(l); rest = m[1] if m else l
    if _IRC_SYSTEM.match(rest): return "system"
    m = _IRC.match(rest)
    return (m[1], m[2]) if m and "</" not in m[2] else None          # "<li> item </li>" is HTML, not a nick


def _g_zoom(l: str):
    m = _ZOOM.match(l)
    return (m[1], m[2]) if m else None


def _g_tabs(l: str):
    m = _TABS.match(l)
    return (m[1], m[2]) if m else None


_GRAMMARS = (_g_name, _g_zoom, _g_tabs, _g_irc, _g_name_stamp, _g_time)          # the ways a line of a chat starts: "Name: text" first, then the rest, the most special first (a tie goes to the first)


def _records(lines: list[str], g) -> tuple[list[tuple[int, str, str]], set[int]]:
    """(line number, name, text) of every line of the shape `g` with a plausible name, and the line numbers of the lines that are notes of the program (IRC joins and quits)."""
    recs: list[tuple[int, str, str]] = []; system: set[int] = set()
    for i, l in enumerate(_watched(lines)):
        r = g(l)
        if r == "system": system.add(i)
        elif r and _name_ok(r[0]): recs.append((i, r[0].strip(), r[1]))
    return recs, system


def _kept_names(freq: Counter) -> set[str]:
    """Who is a speaker in a "Name: text" file: every name that writes at least twice; and, when there are at least two of those, also a name that writes once if it looks like a person (a line "Cara: Hi all"
    must not become a line of the person before). When fewer than two names write twice, every name counts (a tiny chat)."""
    regular = {n for n, c in freq.items() if c >= (headings.LEAD_IN_LINES if headings.lead_in(n) else 2)}          # a note that opens a line ("PS:") is lines of messages, not a person; it has to come many times
    if len(regular) < 2:
        plain = {n for n in freq if not headings.lead_in(n)}
        return plain if len(plain) >= 2 else set(freq)          # a tiny chat: every name counts (but "PS" does not, when there are two names that are names)
    lower = sum(1 for n in regular if n[:1].islower()) * 2 > len(regular)
    cast = any(headings.label_like(n) for n in regular)          # people who are called "Note" and "Tip": "Update" is one too
    return regular | {n for n in freq if n not in regular and headings.person_like(n, lower, cast)}


LIST_REPEAT = 2                        # a heading that comes in a list ("Pros", "Price") may come in the list of each of two messages; a name that comes more often is a person who writes a lot
LIST_WEAK_MIN = 4                      # a run of words that are only common words of a list ("Eggs", "Tent", "Kit", "Tea") needs this many lines; two or three could be people with those names


def _list_lines(lines: list[str], recs: list[tuple[int, str, str]], freq: Counter, keep: set[str]) -> set[int]:
    """The numbers of the lines of a list or an invite that ONE person posted inside a message ("Event: ...", "When: ...", "Where: ...", "Bring: ...", "RSVP: ..." under "Cleo: Party time!"). Such a line looks like
    a person who writes once, and it used to become a made-up person. A run is meant when: it is two or more "Name: text" lines directly one under the other; every text is short and not said to anyone; every name
    comes only once in the file or is a heading ("When", "Pros") that comes at most twice; the run starts and ends with a heading (a name that is not one, after the last heading, is a person who answers:
    "Ben: In"); no name comes twice in it (the fields of a list are different); most of the names are headings (`headings.list_run`; a person in a role such as "Driver" or "Nurse" is not a heading); a run of only common
    words of a list has four lines or more (two or three could be people called "Kit" and "Tea"); and it comes directly under a line of a person whose name is not a heading and who is a speaker. (People who answer one
    after the other have names that are not headings, so a run of them is never a list, whatever the line above it says.) The lines stay inside the message before them, and are counted and said."""
    out: set[int] = set(); a = 0; n = len(recs)
    while a < n:
        b = a
        while b < n and (freq[recs[b][1]] == 1 or (freq[recs[b][1]] <= LIST_REPEAT and headings.fieldish(recs[b][1]))) and headings.list_text(recs[b][2]) and (b == a or recs[b][0] == recs[b - 1][0] + 1): b += 1
        lo, hi = a, b
        while lo < hi and not headings.fieldish(recs[lo][1]): lo += 1          # the run starts with a heading ...
        while hi > lo and not headings.fieldish(recs[hi - 1][1]): hi -= 1      # ... and ends with one: after it come the people who answer
        if hi - lo >= 2:          # (one name that is no heading may head or close a list, "Trailhead: Pine Gate" or "Each: 470", when its text is a value and not an answer ("Ben: In"), and the name after it is not a value too:
            if lo - 1 == a and headings.field_value(recs[a][2]): lo = a          #  "Ben: Friday", "Ann: Saturday" are people who answer one after the other)
            if hi < b and headings.field_value(recs[hi][2]) and (hi + 1 == b or not headings.field_value(recs[hi + 1][2])): hi += 1
        names = [recs[x][1] for x in range(lo, hi)]
        if hi - lo >= 2 and lo > 0 and len({x.casefold() for x in names}) == len(names) and headings.list_run(names) and (len(names) >= LIST_WEAK_MIN or any(headings.kind(x) for x in names)):
            poster = recs[lo - 1][1]
            if poster in keep and not headings.listish(poster) and recs[lo - 1][0] not in out and lines[recs[lo][0] - 1].strip():
                out.update(recs[x][0] for x in range(lo, hi)); a = hi; continue
        a = max(b, a + 1)
    return out


def _lines_plain(lines: list[str]) -> Read | None:
    nonempty = sum(1 for l in lines if l.strip())
    recs, system = _records(lines, _g_name); other = False
    if len(recs) < max(2, 0.5 * nonempty):          # not mostly "Name: text": see how else the lines start (a time before the name, an IRC nick, Zoom ...)
        for g in _GRAMMARS[1:]:
            r2, s2 = _records(lines, g)
            if len(r2) > len(recs): recs, system, other = r2, s2, True
    if len(recs) < 2: return None
    freq = Counter(n for _, n, _ in recs); keep = _kept_names(freq)
    if other and len(freq) >= 3 and max(freq.values()) < 2 and sum(headings.talking(t) for _, _, t in recs) < headings.TALK_SOME * len(recs): return None          # a time before the name, three or more names that each come once and nobody talks to anybody: an agenda or a list of events
    by_line = {i: (n, t) for i, n, t in recs}; out: list[dict] = []; cur = None; folded = 0
    listed = _list_lines(lines, recs, freq, keep)          # lines of a list that one person posted: kept inside that message
    if not any(c >= 2 for c in freq.values()):          # nobody writes twice: a chat never starts with a long sentence that is not a message (an article with "History: ..." and "Climate: ..." lines in it does)
        at = next(i for i, l in enumerate(lines) if l.strip())
        if at not in by_line and len(lines[at].strip()) > FIRST_PROSE: raise Unreadable(M.NOT_A_CHAT)
    for i, l in enumerate(lines):
        r = by_line.get(i)
        if r and r[0] in keep and i not in listed: cur = {"who": r[0], "text": r[1], "t": None, "_lines": 1}; out.append(cur)
        elif i in system: cur = None; out.append({"who": "", "text": "", "t": None, "system": True, "_lines": 1})
        elif cur is not None and l.strip():
            cur["text"] += "\n" + l; cur["_lines"] += 1
            folded += bool(r and (i in listed or headings.could_be_person(r[0])))          # a "Name: text" line that was kept inside the message before it, and could be a person: counted, and said
    people = [(n, t) for i, n, t in recs if i not in listed]          # (the lines of a list that somebody posted are not "names": the document check looks at the people ...
    if listed and not any(headings.conversation(t) for _, t in people) and max(Counter(n for n, _ in people).values(), default=0) < 2: people = [(n, t) for _, n, t in recs]          # ... unless nobody talks to anybody and nobody writes twice: then the file is a record and every name counts, as before)
    return Read(out, people, folded) if len(out) >= 2 else None


def _name_line(l: str) -> str | None:
    """The name when the line is only a name and a colon ("Brian Smith:", "[Team] Rogue:") and the name is plausible."""
    m = _SPEAKER_EMPTY.match(l) or _TAGGED_EMPTY.match(l)
    return m[1].strip() if m and _name_ok(m[1]) else None


HEADER_QUIET = 0.10                    # a name on its own line is a speaker only if it starts at least this share of the blocks of the most frequent speaker (and at least 2 blocks)
HEADER_SMALL = 6                       # a chat with this few name lines or fewer: every name counts, however often it comes


def _lines_headers(lines: list[str]) -> Read | None:
    """A name on its own line ("Brian Smith:") followed by that person's lines, until the next name line. EVERY non-empty line under a name is one message of that person, exactly as if each had been written
    "Name: line" (that is how a chat copied into Word looks: one paragraph per message, and one name for a run of messages). A line that starts with a space or a tab is never a name line. A line that only
    ends with a colon ("Here is the list:") is a name line only when that name comes often: at least twice and at least HEADER_QUIET of the blocks of the most frequent name (the exception is a very short chat),
    or when it looks like a person and there are at least two people who come often ("Dan:" once in a group of five).
    Used only when name lines are at least as many as the "Name: text" lines, else the plain reader takes the file."""
    names = [n for n in map(_name_line, lines) if n]
    if len(names) < 2: return None
    freq = Counter(names); top = max(freq.values())
    regular = {n for n, c in freq.items() if c >= (headings.LEAD_IN_LINES if headings.lead_in(n) else 2) and c >= HEADER_QUIET * top}
    lower = sum(1 for n in regular if n[:1].islower()) * 2 > len(regular); cast = any(headings.label_like(n) for n in regular)
    keep = regular | ({n for n in freq if n not in regular and headings.person_like(n, lower, cast)} if regular else set())          # people who come once are kept when somebody comes often
    if len(keep) < 2:
        if len(names) > HEADER_SMALL: return None
        keep = {n for n in freq if not headings.lead_in(n)} if sum(1 for n in freq if not headings.lead_in(n)) >= 2 else set(freq)          # a very short chat: every name counts
    inline = sum(1 for l in lines if (m := _SPEAKER.match(l)) and _name_ok(m[1]))
    if sum(freq[n] for n in keep) < inline: return None
    out: list[dict] = []; who = None; fresh = False; folded = 0
    for l in lines:
        n = _name_line(l)
        if n and n in keep: who, fresh = n, True; continue
        if who is None or not l.strip(): continue
        out.append({"who": who, "text": l, "t": None, "_lines": 2 if fresh else 1}); fresh = False          # the name line is counted with the first message under it
        folded += bool(n and headings.could_be_person(n))          # a name line that was kept as a line of the person before ("Dan:" in a chat where Dan is not a name this reader trusts)
    entries: list = []
    for x in out:
        if entries and entries[-1][0] == x["who"]: entries[-1][1].append(x["text"])          # a name on its own line and the lines under it are one entry (the lines are not joined)
        else: entries.append((x["who"], [x["text"]]))
    return Read(out, entries, folded) if len(out) >= 2 else None


# ---- a name and a time on a line of their own, the message under it (Slack, Teams, Discord, Telegram Desktop) -------------------------------------------------------------------------------------

STAMPED_SHARE = 0.15                   # a chat copied as "name and time, then the message" has a header for every one to six lines; two lines in a file of a hundred that end with a time are not headers
_HAS_TIME = re.compile(r"\d{1,2}:\d{2}")
_NAME_SEPARATORS = " ,;—–-·|•"


def _stamped_name(name: str) -> bool:
    """The name on a line that has a time and nothing else: a plausible name of at most five words. One word is any nick; more than one are names, each starting with a capital letter (or a letter without
    capitals, a digit, a picture, or a bracket tag), so that "Meet me at 2:05 PM" is a sentence and "Ann Smith  2:05 PM" is a header. Not a word of code or of a log, and not the start of a note ("Dear ...")."""
    n = name.strip()
    if not n or ":" in n or n[-1] in ".!?" or not _name_ok(n) or headings.kind(n) in ("code", "level"): return False          # (a name has no colon: "Ann: Dinner 19:30" is a message that ends with a time)
    words = n.split()
    if headings.opens_a_line(n) and not headings.label_like(n): return False
    if len(words) > 1:                                                  # one word is any nick ("kira", "xX_Hilde_Xx"); more than one word are names: capital letters, a bracket tag may be small ("Ann (work)")
        for w in words:
            c = next((ch for ch in w if ch.isalpha()), "")
            if c and c.islower() and w.casefold() not in _PARTICLES and w[0] not in "([": return False
    return not _is_day_label(n)


def _stamped_header(l: str):
    """(name, (date, time)) when the line is only a name and a time ("Ann  [02:05 PM]", "Ann Smith  3/15/2024 2:05 PM", "Ann, [15.03.2024 14:05]", "Ann — Today at 2:05 PM", "[15-Mar-24 02:05 PM] Ann"), else None."""
    s = l.strip()
    if not s or len(s) > 90 or not _HAS_TIME.search(s): return None
    m = _BRACKET.match(s)
    if m:                                                                       # "[15-Mar-24 02:05 PM] Ann": the time first, the name is all that follows
        st = _split_stamp(m[1], time_only=True); name = m[2].strip()
        return (name, st) if st and name and ":" not in name and _stamped_name(name) else None
    words = s.split()
    for j in range(1, min(len(words), 6)):                                       # the name is the first one to five words, the rest is the time
        tail = " ".join(words[j:]).strip(_NAME_SEPARATORS + "[]()")
        if not _HAS_TIME.search(tail): continue
        st = _split_stamp(tail, time_only=True)
        if st:
            name = " ".join(words[:j]).rstrip(_NAME_SEPARATORS)
            return (name, st) if _stamped_name(name) else None
    return None


def _lines_stamped(lines: list[str]) -> Read | None:
    heads: dict[int, tuple[str, tuple]] = {}
    for i, l in enumerate(lines):
        h = _stamped_header(l)
        if h: heads[i] = h
    nonempty = sum(1 for l in lines if l.strip())
    if len(heads) < 2 or len(heads) > 0.5 * nonempty or len(heads) < STAMPED_SHARE * nonempty: return None          # at least two headers; at most half of the lines (what is said is the rest) and at least a seventh
    order = sorted(heads); bodies = 0
    for a, b in zip(order, order[1:] + [len(lines)]):                         # a header with something under it before the next one
        bodies += any(lines[k].strip() for k in range(a + 1, b))
    if bodies < 0.7 * len(order): return None
    day_first = _day_first([st[0] for _, st in heads.values()]); out: list[dict] = []; cur = None
    for i, l in enumerate(lines):
        h = heads.get(i)
        if h:
            name, st = h; cur = {"who": name, "text": "", "t": _to_epoch(st[0], st[1], day_first) if st[0] else None, "_lines": 1}; out.append(cur)
        elif cur is not None and l.strip():
            if _is_day_label(l): cur = None; out.append({"who": "", "text": "", "t": None, "system": True, "_lines": 1}); continue          # "Friday, March 15th": a day divider, not a message
            cur["text"] += ("\n" if cur["text"] else "") + l; cur["_lines"] += 1
    for x in out:
        if not x.get("system") and not x["text"].strip(): x.update(system=True, who="", text="")          # a header with nothing under it (a picture, a sticker): counted, never a message
    real = [x for x in out if not x.get("system")]
    if len(real) < 2 or sum(x.get("_lines", 0) for x in out) < LINE_SHARE * nonempty: return None          # (a file where the headers are only a few lines among others is not a chat in this shape: the other readers may take it)
    entries = [(x["who"], x["text"].split("\n")) for x in real]
    return Read(out, entries, 0, "headers")


_EMAIL_FROM = re.compile(r"^From:\s*(.+)$", re.I)
_EMAIL_DATE = re.compile(r"^(?:Date|Sent):\s*(.+)$", re.I)
_EMAIL_QUOTE_START = re.compile(r"^(On .{5,120} wrote:|-{2,}\s*Original Message\s*-{2,}|_{5,}|From:.*Sent:.*)$", re.I)
_EMAIL_HEADS = re.compile(r"^(To|Cc|Bcc|Subject|Reply-To|Message-ID|MIME-Version|Content-Type):", re.I)


def _lines_email(lines: list[str]) -> list[dict] | None:
    starts = [i for i, l in enumerate(lines) if _EMAIL_FROM.match(l) and any(_EMAIL_DATE.match(x) for x in lines[i + 1:i + 8])]
    if len(starts) < 2: return None
    out = []; skipped = 0
    for k, s in enumerate(starts):
        block = lines[s:(starts[k + 1] if k + 1 < len(starts) else len(lines))]
        who = _EMAIL_FROM.match(block[0])[1].strip()[:200]          # (a sender is never this long; the patterns below would be slow on a line of spaces)
        who = re.sub(r"\s{0,8}<[^>]{0,160}>\s{0,8}$", "", who).strip(' "\'') or re.sub(r".{0,200}?<([^>@]*)@.*>.*", r"\1", who)
        t = None; body_from = 1
        for j, l in enumerate(block[1:12], 1):
            d = _EMAIL_DATE.match(l)
            if d and t is None: t = _parse_any_time(d[1])
            if _EMAIL_DATE.match(l) or _EMAIL_HEADS.match(l): body_from = j + 1
            elif l.strip() == "": body_from = j + 1; break
        body = []
        for l in block[body_from:]:
            if _EMAIL_QUOTE_START.match(l.strip()): break
            if l.lstrip().startswith(">"): continue
            body.append(l)
        text = "\n".join(body).strip()
        if text and _name_ok(who[:40]): out.append({"who": who[:40], "text": text, "t": t})
        else: skipped += 1          # a mail with nothing new in it (only quoted text, or no text) or with a sender that is not a name: counted, never a message
    return out + [{"who": "", "text": "", "t": None, "system": True, "_lines": 1} for _ in range(skipped)] if len(out) >= 2 else None


# ---- CSV and JSON -----------------------------------------------------------------------------------------------------------------------------------------------------------------

_WHO = ("speaker", "sender", "sender_alias", "sender_name", "author", "author_name", "from", "from_name", "name", "contact_name", "contact", "display_name", "nickname", "user", "username", "person")          # "sender_name" is Instagram and Messenger, "from" is Telegram, "contact_name" is a phone's SMS backup
_TXT = ("text", "message", "body", "content", "msg", "comment")
_TIM = ("time", "timestamp", "timestamp_ms", "datetime", "date", "message_date", "date_time", "sent", "sent_at", "date_sent", "created_at", "created", "at")
# The columns that tie a message to the conversation: its own id, the thread, the message it answers and the channel. They are kept when a table has them and are unknown when it has not (felixa_core never invents a link).
_SRC_ID = ("message_id", "msg_id", "source_id", "id", "uuid"); _THREAD = ("thread_id", "thread", "conversation_id", "topic_id"); _REPLY = ("reply_to_id", "reply_to", "in_reply_to_id", "in_reply_to", "parent_id", "parent_message_id", "replied_to"); _CHANNEL = ("channel", "channel_name", "room")
ID_KEYS = ("src_id", "thread", "reply_to", "channel")
_NAME_KEYS = ("nickname", "display_name", "global_name", "name", "username")          # the name inside an author that is an object (Discord)


def _norm_key(k) -> str:
    """The title of a column as the reader compares it: "Sender Name" and "sender-name" are "sender_name"."""
    return re.sub(r"[\s\-]+", "_", str(k).strip().lower())


def _pick(keys: list[str], wanted) -> str | None:
    low = {_norm_key(k): k for k in keys}
    for w in wanted:
        if w in low: return low[w]
    return None


def _first(low: dict, aliases) -> str | None:
    for a in aliases:
        if a in low: return low[a]
    return None


def _who_ok_tabular(who: str) -> bool:
    """A speaker named in a column of a CSV or JSON file is not held to the rules of a name written in a chat line (it may be an email address or an id); only the signs of garbage count."""
    return not filetypes._JUNK.search(who) and any(c.isalnum() for c in who)


def _cell(v, depth: int = 0) -> str | None:
    """A cell as text. A number is its digits. A list is joined: Telegram writes a message that holds a link, bold text or a mention as a list of plain parts and {"type", "text"} parts, and the text of
    the message is all of them one after the other. Anything else (nothing, true/false) has no text."""
    if isinstance(v, str): return v
    if v is None or isinstance(v, bool): return None
    if isinstance(v, (int, float)): return str(v)
    if depth < 3 and isinstance(v, list): return "".join(_cell(x, depth + 1) or "" for x in v)
    if depth < 3 and isinstance(v, dict): return _cell(v.get("text"), depth + 1)
    return None


def _author(v):
    """The name in a column. A text or a number is itself; an object (Discord: {"name": "ann", "nickname": "Ann"}) gives its nickname or its name; a list, true/false and nothing give none."""
    if isinstance(v, dict):
        for k in _NAME_KEYS:
            if isinstance(v.get(k), str) and v[k].strip(): return v[k]
        return None
    return None if isinstance(v, (list, bool)) else _cell(v)


def _utf8_repair(s: str) -> str:
    """Facebook, Messenger and Instagram write the bytes of a UTF-8 text as if each byte was a Latin-1 letter ("cafÃ©" for "café"). A text that turns back into proper text that way is repaired; one that does
    not (an ordinary "café") is left as it is."""
    if s.isascii(): return s
    try: return s.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError): return s


def _row_time(r: dict):
    low = {_norm_key(k): k for k in r}
    ks = low.get("seconds_since_start")          # Felixa Decipher Lab writes no real times: only the seconds since the first message (and nothing when its owner left them out)
    if ks is not None:
        v = r.get(ks)
        if isinstance(v, str) and re.fullmatch(r"\d{1,9}", v.strip()): v = int(v)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v < 10**9: _flag("relative"); return RELATIVE_BASE + float(v)
    kd, ktm = low.get("date"), low.get("time")
    if kd and ktm and r.get(ktm) not in (None, ""): v = f"{r.get(kd)} {r.get(ktm)}"
    else: v = r.get(_first(low, _TIM)) if _first(low, _TIM) else None
    return _parse_any_time(v)


def _window(first: list[dict], last, n: int) -> tuple[list[dict], bool]:
    """At most `max_rows()` of the n rows of a table, a JSON list or an SMS backup (`first` holds the first ones, `last` the last ones): the last ones, or the first ones when the first row is later than the
    last (a list of the newest first). (rows, was it cut)."""
    if n <= max_rows(): return first, False
    t0, t1 = _row_time(first[0]), _row_time(last[-1])
    return (first if t0 is not None and t1 is not None and t0 > t1 else list(last)), True


def _direction(v) -> int:
    """1 for a message that came in, 2 for one that went out (the codes of a phone's SMS backup, or the words), else 0."""
    s = str(v).strip().lower() if v is not None else ""
    return 1 if s in ("1", "received", "incoming", "inbox", "in") else 2 if s in ("2", "sent", "outgoing", "outbox", "out") else 0


def _rows_to_messages(rows: list[dict], repair: bool = False, sms: bool = False) -> list[dict]:
    """Rows of a table or a JSON list as messages. Nothing is left out without being counted: a row with no text (a photo, a call, a Telegram service note) is an ignored line, like a media line in a chat; a
    row with text but no name we can read is "left out", and `parse` says how many. `repair` turns the Latin-1 look of a Facebook export back into text. `sms`: the rows are the lines of a phone's SMS backup,
    which names the OTHER person on every line, also on the ones that went out; those are "Me" when the same contact has lines that came in."""
    out: list[dict] = []; seen_who = seen_txt = False; rejected = nameless = skipped = commenters = 0; side: list[tuple[dict, int, str]] = []
    for r in rows:
        low = {_norm_key(k): k for k in r}
        kw, kt = _first(low, _WHO), _first(low, _TXT)
        seen_who |= kw is not None; seen_txt |= kt is not None
        if not any(v not in (None, "", [], {}) for v in r.values()): continue          # an empty row is not a message
        who = _author(r.get(kw)) if kw is not None else None
        text = _cell(r.get(kt)) if kt is not None else None
        if repair:
            if who: who = _utf8_repair(who)
            if text: text = _utf8_repair(text)
        who = scrub(who or "").strip(); text = None if text is None else scrub(text)
        if text is None or not text.strip(): skipped += 1; continue          # nothing to read in this row
        if not filetypes.strict() and (not who or not _who_ok_tabular(who)):          # comments: a row with no author we can read is a new person (unless the file says otherwise)
            commenters += 1; who = f"Commenter {commenters}"
        if not who: nameless += 1; continue
        if not _who_ok_tabular(who): rejected += 1; continue
        d = {"who": who[:40], "text": text, "t": _row_time(r)}; out.append(d)
        for key, names in (("src_id", _SRC_ID), ("thread", _THREAD), ("reply_to", _REPLY), ("channel", _CHANNEL)):
            col = _first(low, names); v = r.get(col) if col is not None else None
            if v is not None and not isinstance(v, (dict, list)) and str(v).strip(): d[key] = scrub(str(v).strip())[:80]
        if sms: side.append((d, _direction(r.get(low["type"])) if "type" in low else 0, str(r.get(low["address"]) or "") if "address" in low else ""))
    if not (seen_txt and (seen_who or not filetypes.strict())): raise Unreadable("We could not find a column for who wrote it and a column for the text.")
    if rejected and len(out) < 0.6 * (len(out) + rejected): raise Unreadable(M.NOT_A_CHAT)          # a column full of garbage is not a column of names
    if not out and nameless: raise Unreadable(M.NO_NAMES)
    inbound = {(a, d["who"]) for d, k, a in side if k == 1}
    for d, k, a in side:
        if k == 2 and (a, d["who"]) in inbound: d["who"] = "Me"
    return out + [{"who": "", "text": "", "t": None, "system": True, "_lines": 1} for _ in range(skipped)] + [{"who": "", "text": "", "t": None, "left_out": True} for _ in range(nameless + rejected)]


def _csv(text: str):
    head = text.lstrip().split("\n", 1)[0]
    if "," not in head and ";" not in head and "\t" not in head: return None
    try: dialect = csv.Sniffer().sniff(head[:4000], delimiters=",;\t")          # (a header is a few hundred characters; the sniffer's own patterns are not made for a first line of megabytes)
    except csv.Error: dialect = csv.excel
    csv.field_size_limit(1 << 20)
    try:
        rd = csv.DictReader(io.StringIO(text.lstrip()), dialect=dialect, doublequote=True)          # the sniffer only sees the header line, so it cannot tell that a quote inside a field is written ""
        keys = [k for k in (rd.fieldnames or []) if k]
    except csv.Error: return None                                                                    # a first line that is one field of more than a megabyte is not a table
    if not (_pick(keys, _TXT) and (_pick(keys, _WHO) or not filetypes.strict())): return None          # a table of comments has a text column and may have no author column: each row is then a new person
    limit = max_rows(); first: list[dict] = []; last: deque = deque(maxlen=limit); n = 0          # a small file can hold millions of rows: only the first and the last `limit` are kept (the limit is what the memory holds)
    try:
        for r in rd:
            n += 1
            if not n & 0xFFFF: reading.check(); reading.report(f"Reading the table: {n:,} rows so far.")
            if n <= limit: first.append(r)
            last.append(r)
    except csv.Error: raise Unreadable("We could not read that table.") from None
    rows, cut = _window(first, last, n)
    got = _rows_to_messages(rows, sms=_pick(keys, ("contact_name",)) is not None)
    return Read(got, None, 0, None, cut) if got else None


def _json(text: str):
    s = text.lstrip()
    if not s.startswith(("[", "{")): return None
    try: data = json.loads(s)
    except (ValueError, RecursionError): return None
    if isinstance(data, dict):
        for k in ("messages", "data", "items", "conversation"):
            if isinstance(data.get(k), list): data = data[k]; break
        else: raise Unreadable("We found no list of messages in that JSON file.")
    if not isinstance(data, list) or not data or not all(isinstance(x, dict) for x in data): raise Unreadable("We found no list of messages in that JSON file.")
    limit = max_rows(); data, cut = _window(data[:limit], data[-limit:], len(data))
    got = _rows_to_messages(data, repair=True)
    return Read(got, None, 0, None, cut) if got else None


_SMS_TAGS = re.compile(r"<\s*smses?\b", re.I)


def _jsonl(lines: list[str]):
    """A JSON Lines file (one JSON object on each line): the objects are rows, read like the list of a JSON file. Read as plain lines it was ONE speaker called {"sender"."""
    got = textshapes.jsonl_rows(lines, max_rows())
    if got is None: return None
    first, last, n = got
    data, cut = _window(first, last, n)
    out = _rows_to_messages(data, repair=True)
    return Read(out, None, 0, None, cut) if out else None


def _xml_sms(text: str):
    """A phone's SMS backup in XML ("SMS Backup & Restore": <sms address=".." date=".." type="1" body=".." contact_name=".."/>, and <mms> with the text in its parts). Files with a DOCTYPE or an ENTITY are refused
    (entity tricks make a small file huge)."""
    s = text.lstrip()
    if not s.startswith("<") or not _SMS_TAGS.search(s[:2000]): return None
    if "<!DOCTYPE" in s[:65536].upper() or "<!ENTITY" in s[:65536].upper(): raise Unreadable(M.HAS_DTD)
    limit = max_rows(); first: list[dict] = []; last: deque = deque(maxlen=limit); n = 0
    try:
        for ev, el in ET.iterparse(io.StringIO(s), events=("end",)):
            tag = el.tag.rpartition("}")[2]
            if tag not in ("sms", "mms"): continue
            a = el.attrib; body = a.get("body")
            if tag == "mms": body = "".join(p.get("text") or "" for p in el.iter() if p.get("ct") == "text/plain") or None
            name = (a.get("contact_name") or "").strip(); who = name if name and name != "(Unknown)" else (a.get("address") or "")
            row = {"speaker": who, "body": body, "date": a.get("date"), "type": a.get("type") or a.get("msg_box"), "address": a.get("address")}
            n += 1
            if not n & 0xFFFF: reading.check(); reading.report(f"Reading the messages: {n:,} so far.")
            if n <= limit: first.append(row)
            last.append(row); el.clear()
    except ET.ParseError: return None
    if not n: return None
    rows, cut = _window(first, last, n)
    got = _rows_to_messages(rows, sms=True)
    return Read(got, None, 0, None, cut) if got else None


# ---- media placeholders and system lines -------------------------------------------------------------------------------------------------------------------------------------------

_MEDIA = (r"image|photo|picture|video|audio|voice message|voice note|gif|animated gif|sticker|document|pdf|file|contact(?: card)?|location|live location|media|poll|attachment|"
          r"bild|dokument|imagen|v[ií]deo|documento|vid[eé]o|zdj[eę]cie|plik|obraz")
_OMIT = r"omitted|attached|not downloaded|removed|weggelassen|ausgeschlossen|omitid[oa]s?|omis[e]?|absente|pomini[eę]to|pomini[eę]te"
_PLACEHOLDER = re.compile(
    rf"^[<\[(\u2039]*\s*(?:(?:{_MEDIA})\s+(?:{_OMIT})|(?:medien|multimedia|m[eé]dias?|media files?)\s+(?:{_OMIT}))\s*[>\])\u203a]*\.?$"
    r"|^<attached:\s*[^>]{1,120}>$"
    r"|^\S{1,100}\.(?:jpe?g|png|gif|webp|mp4|mov|opus|m4a|aac|mp3|pdf|docx?|xlsx?|pptx?|vcf)\s*\(file attached\)$"
    r"|^(?:missed\s+|declined\s+)?(?:group\s+)?(?:voice|video)\s+call(?:,.{0,60})?\.?$"
    r"|^(?:missed|declined|unanswered)\s+(?:group\s+)?call.{0,30}$"
    r"|^waiting for this message(?:[.,!].{0,80})?$"
    r"|^(?:you deleted this message|you deleted a message|this message was deleted(?: by .{1,40})?)\.?$"
    r"|^[<(\[]?this message was edited[>)\]]?$"
    r"|^(?:[\w'&()\-]+ ){0,5}[\w'&()\-]+\.(?:pptx?|docx?|xlsx?|pdf|csv|zip|jpe?g|png|mp4|mov|m4a|opus|vcf)(?:\s*[\u2022\-]\s*.{1,30})?$"
    r"|^you'?ve received a voicemail via mms\b.{0,200}$|^\d{1,3} new (?:voice ?)?messages? waiting\b.{0,200}$"          # phone-company voicemail notices
    r"|^messages and calls are end-to-end encrypted.{0,200}$"
    r"|^your security code with .{1,60} changed.{0,60}$|^.{1,60}'s security code changed.{0,60}$"
    r"|^(?:[\w'&()\-]+ ){0,4}[\w'&()\-]+ (?:sent an attachment|unsent a message)\.?$|^liked a message\.?$|^reacted .{1,12} to your message\.?$",          # Instagram and Messenger notes in the place of a photo, a reaction, a message taken back
    re.I)
_EDITED = re.compile(r"[<(\[\u2039]?\s{0,4}this message was edited\s{0,4}[>)\]\u203a]?\s{0,4}$", re.I)          # (the space in front of it is taken off by `_drop_tail`; every repeat is bounded, so a million spaces cost nothing)
_TRAIL_MEDIA = re.compile(rf"(?:image|video|audio|gif|sticker|document) omitted\s{{0,4}}$", re.I)
_URL = re.compile(r"(?:https?://|www\.)\S+|\b[\w-]{1,63}(?:\.[\w-]{1,63}){0,8}\.(?:com|org|net|io|co|ca|uk|de|fr|eu|app|ai|dev|me|ly|us|biz|info)(?:/\S*)?\b", re.I)          # (the three patterns below are only ever used on a text of at most 200 characters, see `is_contact_only`; they are bounded as well)
_EMAIL = re.compile(r"[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,8}")
_PHONE = re.compile(r"(?<![\w.])\+?\(?\d[\d ().\-]{5,}\d(?![\w])")
_CONTACT_LABEL = frozenset("phone tel telephone mobile cell email mail whatsapp linkedin web website number contact fax mob".split())


def _is_placeholder(line: str) -> bool:
    return bool(_PLACEHOLDER.match(line.strip()))


def clean_text(text: str) -> tuple[str, bool]:
    """(the text without media placeholder lines, a trailing 'image omitted' and the 'edited' mark, True when nothing is left)."""
    out = "\n".join(l for l in text.split("\n") if not (l.strip() and _is_placeholder(l))).strip()
    out = _drop_tail(out, _EDITED)
    out = _drop_tail(out, _TRAIL_MEDIA) or out
    return out, not out


def _drop_tail(text: str, pattern: re.Pattern) -> str:
    """The text without a closing phrase ("this message was edited", "image omitted"). Only the last 80 characters are looked at (and the patterns have no unbounded repeat), so a message with a million
    spaces in it costs nothing."""
    t = text.rstrip()
    m = pattern.search(t, max(0, len(t) - 80))
    return t[:m.start()].rstrip() if m else t.strip()


def is_contact_only(text: str) -> bool:
    """True when the message is only a link, an email address or a phone number (a short name or label next to it is allowed). Such a message is kept but is not read as repeated asking."""
    t = text.strip()
    if not t or len(t) > 200: return False
    found = bool(_URL.search(t) or _EMAIL.search(t) or _PHONE.search(t))
    if not found: return False
    rest = _EMAIL.sub(" ", t); rest = _URL.sub(" ", rest); rest = _PHONE.sub(" ", rest)
    words = [w for w in re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)?", rest) if w.lower() not in _CONTACT_LABEL]
    return len(words) <= 1 and not re.search(r"[?!]", rest)


# ---- pasted blocks -----------------------------------------------------------------------------------------------------------------------------------------------------------------

PASTE_MIN_LINES = 8                 # consecutive lines of one speaker, no reply in between ...
PASTE_MIN_LINES_HEADING = 5         # ... or this many when the first line looks like a heading
PASTE_EDGE_CHARS = 40               # short lines at the start or end of a run (a lead-in like "look at this") are not part of the block
PASTE_AVG_CHARS = 60                # ... and an average line longer than this
PASTE_SINGLE_CHARS = 600            # a single message longer than this is a pasted block as it stands
PASTE_LONG_LINES = 20               # a very long run of one speaker with no reply (an article pasted line by line) is pasted text when the average line is over PASTE_LONG_AVG, even if the lines are short
PASTE_LONG_AVG = 35
_HEADING = re.compile(r"^(?:#{1,6}\s+\S.*|[A-Z0-9][A-Z0-9 ,:'\-]{4,70})$")


def _looks_like_heading(text: str) -> bool:
    t = text.strip()
    return bool(_HEADING.match(t)) and not re.search(r"[.?!]$", t)


def merge_pasted(msgs: list[dict]) -> tuple[list[dict], int]:
    """Pasted text (an article, a forwarded note) must not count as many messages. A run of >= 8 messages by ONE speaker with no reply in between and an average length over 60 characters (>= 5 when the
    first one is a heading) becomes ONE message: the lines joined with a line break, the time of the first line, `pasted: True`. A run of >= 20 lines with an average over 35 characters is the same
    (an article pasted one sentence per line). Short lines at the start or end of the run (under 40 characters, such as "look at this") stay separate messages. A single message over 600 characters is
    marked `pasted: True` as it stands.
    Message numbers are counted AFTER this merge (the first line of a block keeps the place of the block). A pasted message is kept and shown, but never read for patterns or sent to an AI.
    Returns (messages, number of pasted blocks)."""
    out: list[dict] = []; blocks = 0; i = 0
    while i < len(msgs):
        j = i
        while j + 1 < len(msgs) and msgs[j + 1]["who"] == msgs[i]["who"]: j += 1
        run = msgs[i:j + 1]; lo, hi = 0, len(run)
        while lo < hi and len(run[lo]["text"]) < PASTE_EDGE_CHARS and not (lo == 0 and _looks_like_heading(run[lo]["text"]) and hi - lo >= PASTE_MIN_LINES_HEADING): lo += 1          # a short lead-in line ("look at this") stays its own message
        while hi > lo and len(run[hi - 1]["text"]) < PASTE_EDGE_CHARS: hi -= 1
        core = run[lo:hi]
        avg = sum(len(m["text"]) for m in core) / len(core) if core else 0
        is_block = (len(core) >= PASTE_MIN_LINES_HEADING and avg > PASTE_AVG_CHARS and (len(core) >= PASTE_MIN_LINES or _looks_like_heading(core[0]["text"]))) or (len(core) >= PASTE_LONG_LINES and avg > PASTE_LONG_AVG)
        if is_block:
            out.extend(run[:lo]); out.append({"who": core[0]["who"], "text": _clip("\n".join(m["text"] for m in core)), "t": core[0]["t"], "pasted": True}); blocks += 1; out.extend(run[hi:])
        else:
            for m in run:
                if len(m["text"]) > PASTE_SINGLE_CHARS: m = dict(m, pasted=True); blocks += 1
                out.append(m)
        i = j + 1
    return out, blocks


# ---- a copy pasted twice -----------------------------------------------------------------------------------------------------------------------------------------------------------

REPEAT_MIN = 20                     # a stretch must be at least this many messages long to count as a second copy
REPEAT_LONG_MSG = 25                # only messages at least this long are used to find the shift (short ones like "ok" repeat all the time)


def drop_repeated_copy(msgs: list[dict]) -> tuple[list[dict], int]:
    """When a file holds the same stretch of the chat twice (the person pasted it two times), the second copy would double every count and could join two loops at the seam. Find the shift between the two
    copies (the distance that most long messages share with a later identical one), and drop the later copy when at least 90% of the messages in the stretch are identical, the stretch has at least
    REPEAT_MIN messages, and it is at least a fifth of the chat. Messages after the copy that also appear earlier are dropped with it. The first copy is always kept, so message numbers do not move.
    Returns (messages, number dropped)."""
    n = len(msgs)
    if n < 2 * REPEAT_MIN: return msgs, 0
    key = [(m["who"], m["text"]) for m in msgs]; where: dict[tuple, list[int]] = {}
    for i, k in enumerate(key):
        if len(k[1]) >= REPEAT_LONG_MSG: where.setdefault(k, []).append(i)
    votes: Counter = Counter()
    for ps in where.values():
        if 2 <= len(ps) <= 6:
            for a in range(len(ps)):
                for b in range(a + 1, len(ps)): votes[ps[b] - ps[a]] += 1
    for d, v in votes.most_common(3):
        if d < REPEAT_MIN or v < REPEAT_MIN: continue
        hits = [i for i in range(n - d) if key[i] == key[i + d]]
        if len(hits) < REPEAT_MIN: continue
        s, e = hits[0], hits[-1]
        if len(hits) < 0.9 * (e - s + 1) or (e - s + 1) < max(REPEAT_MIN, n // 5): continue
        lo, hi = s + d, e + d; seen = set(key[:lo])
        while hi + 1 < n and key[hi + 1] in seen: hi += 1
        if hi - lo + 1 < REPEAT_MIN: continue
        return msgs[:lo] + msgs[hi + 1:], hi - lo + 1
    return msgs, 0


# ---- entry ------------------------------------------------------------------------------------------------------------------------------------------------------------------------

LINE_SHARE = 0.6                       # at least this share of the non-empty lines of a text file must belong to a message (the message line itself, or a line that goes on with it) of a plausible speaker
PROSE_SHARE = 0.3                      # a plain file where fewer lines than this share start a message, and some line starts with an implausible "name:", is prose, not a chat


def _detect(text: str, lines: list[str], name: str) -> tuple[str, Read]:
    tries = [("json", lambda: _json(text)), ("csv", lambda: _csv(text)), ("json", lambda: _jsonl(lines)), ("xml", lambda: _xml_sms(text)), ("whatsapp", lambda: _lines_whatsapp(lines)), ("bracketed", lambda: _lines_bracket(lines)),
             ("dated", lambda: _lines_dated(lines)), ("email", lambda: _lines_email(lines)), ("stamped", lambda: _lines_stamped(lines)), ("headers", lambda: _lines_headers(lines)), ("plain", lambda: _lines_plain(lines))]
    if name.endswith(".csv"): tries.insert(0, tries.pop(1))
    for f, fn in tries:
        fl = _FLAGS.get(); before = set(fl) if fl is not None else None          # what a reader notes (a time zone ...) counts only when that reader is the one that is used
        try: got = fn()
        except Exception:
            if fl is not None: fl.clear(); fl.update(before)
            raise
        if not got and fl is not None: fl.clear(); fl.update(before)
        if got:
            if not isinstance(got, Read): got = Read(got)
            return got.fmt or f, got
    raise Unreadable(_why_not(lines))


_REAL_DMY = r"(?:(?:0?[1-9]|[12]\d|3[01])\s?[/.\-]\s?(?:0?[1-9]|1[0-2])|(?:0?[1-9]|1[0-2])\s?[/.\-]\s?(?:0?[1-9]|[12]\d|3[01]))\s?[/.\-]\s?(?:\d{4}|\d{2})"          # day and month in either order, a year of 2 or 4 digits
_REAL_YMD = r"\d{4}\s?[/.\-]\s?(?:0?[1-9]|1[0-2])\s?[/.\-]\s?(?:0?[1-9]|[12]\d|3[01])"
_REAL_DATE = rf"(?<![\d.])(?:{_REAL_YMD}|{_REAL_DMY})\.?(?!\d|\.\d)"          # (a real date, and not a piece of a longer chain of numbers: "10.0.1.5" is an address and "1.2.3" a version, not a date)
_STAMPED = re.compile(rf"^\W{{0,3}}{_REAL_DATE}[,\s].{{0,40}}?(?<![\d.])(?:[01]?\d|2[0-3])[:.][0-5]\d(?!\d)")          # a line that starts with a date and has a time soon after (45.20 is an amount, not a time)
_STAMPED_TIME_FIRST = re.compile(rf"^\W{{0,3}}\d{{1,2}}[:.]\d{{2}}(?:[:.]\d{{2}})?[^\d\n]{{0,24}}?,\s{{0,2}}{_REAL_DATE}")          # "2:05 CH, 15/03/2024 - Ann: hi": a time, a mark of the day, a comma and a date (Vietnamese phones, WhatsApp Web). Not "06:00 departs 3.1.2024": no comma, a timetable


def _looks_like_table(rows: list[str]) -> bool:
    """Do the first rows read as a table: the same number of fields (2 to 20) in nearly every row, with a comma, a semicolon or a tab between them? Lines of a chat that have a comma after the date and then
    "name : text" ("2024년 3월 15일 오전 8:20, 민수 : 안녕", KakaoTalk) are not a table."""
    sample = "\n".join(rows[:20])
    for d in (",", ";", "\t"):
        try: parsed = [r for r in csv.reader(io.StringIO(sample), delimiter=d) if r]
        except csv.Error: continue
        widths = [len(r) for r in parsed]
        if len(widths) >= 3 and 2 <= widths[0] <= 20 and sum(1 for w in widths if w == widths[0]) >= 0.8 * len(widths):
            chat = sum(1 for r in parsed if (len(r) == 2 and _LOOSE_STAMP.search(r[0]) and re.match(r"\s*[^:]{1,40}:\s", r[1])) or _STAMP_NAME.match(r[-1]))          # (the second kind: "12 March 2024, 14:05 - Ann: hi", a comma in the date cuts the line in two or three)
            if chat < 0.8 * len(parsed): return True
    return False


_LOOSE_STAMP = re.compile(r"(?<!\d)(?:19|20)\d\d(?!\d).{0,40}?(?<![\d.])(?:[01]?\d|2[0-3]):[0-5]\d(?!\d)|" + _REAL_DATE + r".{0,40}?(?<![\d.])(?:[01]?\d|2[0-3])\.[0-5]\d(?!\d)")          # (a dot time "12.50" counts only next to a real date: "In 2023 it earned 12.50 per share" has no time)
_STAMP_NAME = re.compile(rf"{_TIMEPAT}\]?\s*[-–—]\s*[^:\n]{{1,40}}:\s")          # "14:05 - Ann: hi": the end of a WhatsApp-style line, whatever its date looks like
# (_LOOSE_STAMP, above: a year and a time on one line, in any layout: "Mar 15, 2024  8:20:00 AM", "On Fri, Mar 15, 2024 at 8:20 AM ...", "2024년 3월 15일 오전 8:20")


def _dated_name_line(line: str) -> bool:
    """"12 March 2024, 14:05 - Ann: hi", "12-Mar-24 14:05 - Ann: hi": a day, a month written in letters, and a time, a dash, a name and a colon."""
    m = _STAMP_NAME.search(line[:160]); head = line[:m.start()] if m else ""
    return bool(m) and len(head) <= 40 and bool(re.search(r"\d", head)) and bool(re.search(r"[^\W\d_]{3}", head))


def _why_not(lines: list[str]) -> str:
    """The plain words for a file that no reader could take. Lines that start with a date and a time that this reader does not know get their own words (a WhatsApp export in an unusual style must not be told "try
    a WhatsApp export"), and so does a table without the columns for who wrote it and the text; everything else is "not a chat"."""
    rows = [l for l in lines if l.strip()]
    if len(rows) >= 3:
        stamped = sum(1 for l in rows if _STAMPED.match(l))
        if stamped >= 3 and stamped >= 0.3 * len(rows): return M.DATES_NOT_READ
        timed = sum(1 for l in rows if _STAMPED_TIME_FIRST.match(l))
        if timed >= 3 and timed >= 0.3 * len(rows): return M.DATES_NOT_READ
        named = sum(1 for l in rows if _dated_name_line(l))
        if named >= 3 and named >= 0.3 * len(rows): return M.DATES_NOT_READ          # a WhatsApp-style line whose date has a month name ("12 March 2024, 14:05 - Ann: hi"): the dates are what we cannot read
        if _looks_like_table(rows): return M.NO_COLUMNS
        loose = sum(1 for l in rows if _LOOSE_STAMP.search(l[:120]))
        if loose >= 3 and loose >= 0.3 * len(rows): return M.LAYOUT_NOT_KNOWN          # dates and times, in a layout none of the readers knows (the text of the iMessage exporter, a mail thread that says "On ... wrote:", KakaoTalk)
    return M.NOT_A_CHAT


def _check_lines(fmt: str, lines: list[str], msgs: list[dict]) -> None:
    """The second line of defence (the first is that only plausible names are speakers at all): a text file read line by line is a chat only if every speaker is a plausible name and at least 60 percent of its
    lines belong to messages of those speakers, and a plain file that is mostly prose with some "something: something" lines in it is not a chat. Raises Unreadable with the plain message."""
    if fmt not in ("whatsapp", "bracketed", "dated", "plain", "headers"): return
    total = sum(1 for l in lines if l.strip())
    name_ok = plausible_header_name if fmt in ("whatsapp", "bracketed", "dated") else plausible_speaker          # a line with a date and a time is a message, whatever the name looks like (see plausible_header_name)
    if any(not (plausible_header_name(m["who"], True) if m.get("open") is False else name_ok(m["who"])) for m in msgs if not m.get("system")): raise Unreadable(M.NOT_A_CHAT)
    if total and sum(m.get("_lines", 0) for m in msgs) < LINE_SHARE * total: raise Unreadable(M.NOT_A_CHAT)
    if fmt == "plain" and len(msgs) < PROSE_SHARE * total and any((m := _SPEAKER.match(l)) and not _name_ok(m[1]) for l in lines): raise Unreadable(M.NOT_A_CHAT)


def _as_document(text: str) -> Read | None:
    """A text that is not a chat, read as one voice: a paragraph (a block between blank lines) is a message; a text with no blank lines is read line by line. None when there are no words at all."""
    blocks = [" ".join(b.split()) for b in re.split(r"\n\s*\n", text) if b.strip()]
    if len(blocks) < 3: blocks = [" ".join(l.split()) for l in text.split("\n") if l.strip()]
    named = _name_then_words(text)
    if named: return Read(named)
    msgs = [{"who": f"Commenter {i}", "text": b, "t": None} for i, b in enumerate((b for b in blocks if any(c.isalpha() for c in b)), 1)]          # each paragraph or line is a new person, unless the file says otherwise
    if len(msgs) == 1:          # one paragraph is one person talking: each sentence is a turn, so there is something to follow
        said = [x for x in re.split(r"(?<=[.!?\u2026])\s+", msgs[0]["text"]) if any(c.isalpha() for c in x)]
        if len(said) > 1: msgs = [{"who": "Commenter 1", "text": x, "t": None} for x in said]
    return Read(msgs) if msgs else None


def _name_then_words(text: str) -> list[dict]:
    """A chat written as a name on its own line and what they said on the next: at least two turns of at most ten names, some name coming back. Empty when the text is not written that way."""
    lines = [" ".join(l.split()) for l in text.split("\n") if l.strip()]
    if len(lines) < 4 or len(lines) % 2: return []
    names, said = lines[0::2], lines[1::2]
    if not all(len(n) <= 30 and len(n.split()) <= 2 and n[-1] not in ".!?,;:\u2026" and plausible_speaker(n) for n in names): return []
    if len(set(names)) == len(names) or len(set(names)) > 10 or sum(map(len, said)) <= 2 * sum(map(len, names)): return []
    return [{"who": n[:40], "text": t, "t": None} for n, t in zip(names, said)]


def _heading_verdict(fmt: str, read: Read) -> str:
    """Is a file read as lines of a chat a document of "Label: text" lines, a log or a piece of code? "yes", "maybe" or "" (see headings.verdict). A table, a mail and a JSON list have named columns and are a chat.
    A file with a date and a time on each line is asked about the one thing no person is called: the levels of a log. For plain lines every "Name: text" line counts, also the ones whose name was left out of
    the speakers because it is used only once; the lines under a name on its own line are not joined."""
    real = [m for m in read.msgs if not m.get("system") and m.get("who")]
    if fmt == "dated":          # lines with a date, a time and "word: text" are also a log, a calendar, a git log, a list of tickets: it has to read like a chat, or it is said ("Some names may be headings, not people.") or refused
        pairs = [(m["who"], m["text"]) for m in real]
        who = Counter(w for w, _ in pairs)
        talks = sum(1 for _, t in pairs if headings.conversation(t)) >= TALK_SHARE * max(1, len(pairs))
        repeats = len(who) >= 2 and len(pairs) >= 2.5 * len(who)
        return headings.verdict(pairs, dated=True) or headings.verdict(pairs, dated=False) or ("" if talks or repeats else "maybe")
    if fmt in ("whatsapp", "bracketed"): return headings.verdict([(m["who"], m["text"]) for m in real], dated=True)
    if read.entries is None: return ""
    return headings.verdict(read.entries, dated=bool(real) and all(m.get("t") is not None for m in real))


LINE_MAX = config.MAX_TEXT_CHARS + 600          # no line is read longer than this: a message is cut to MAX_TEXT_CHARS anyway, and the start of a line (a date, a time, a name) is never longer than a few hundred characters


_LS = re.compile("[\u2028\u2029\u0085]")


def _tail_lines(text: str) -> tuple[list[str], bool]:
    """The lines of the text; when there are more than `max_lines()` (more than the memory of this computer holds), only the last ones (the latest part of a chat) and True. A line longer than LINE_MAX is cut there: that is the hard guard against a line of
    millions of characters (the patterns that read a line then never see more than LINE_MAX characters of it, and nothing that is kept is lost, because a message is cut to MAX_TEXT_CHARS)."""
    body = text.rstrip("\n"); limit = max_lines()
    if body.count("\n") < limit: lines, cut = text.split("\n"), False
    else: lines, cut = body.rsplit("\n", limit)[1:], True
    return [l if len(l) <= LINE_MAX else l[:LINE_MAX] for l in lines], cut


def parse(raw: bytes, filename: str = "", *, pasted: bool = False) -> Parsed:
    token = _MEMO.set({}); flags = _FLAGS.set(set())
    try: return _parse(raw, filename, pasted)
    finally: _MEMO.reset(token); _FLAGS.reset(flags)


def _parse(raw: bytes, filename: str, pasted: bool, depth: int = 0, kind: str | None = None) -> Parsed:
    reading.check()                                                           # the person may have stopped the reading
    kind = kind or filetypes.sniff(raw, pasted)
    if kind in filetypes.ARCHIVES: return _parse_archive(raw, filename, kind, depth)
    got = filetypes.read(raw, pasted=pasted, kind=kind)                       # what the file really is decides how it is read; the name is only a hint for CSV below
    reading.report("Finding out how the chat is written.")
    text = normalize(got.text)
    if not text.strip(): raise Unreadable(M.EMPTY)
    name = (filename or "").lower(); lines, cut = _tail_lines(_LS.sub("\n", text) if pasted else text)          # a paste can have a line separator, a paragraph separator or a next-line mark between its lines: only the line readers see them as line breaks
    try:
        lines = _undecorate(lines, text, name)          # what stands in front of the dates of a paste (marks, numbers, words) is taken off, when the text then reads as a chat
        fmt, read = _detect(text, lines, name)
        fl = _FLAGS.get()
        if fl is not None and len({f for f in fl if f.startswith("off:")}) > 1:          # times with different offsets (a mail thread between two countries): read the file again, every time changed to UTC
            fl.discard("zone"); fl.add("converted"); utc = _UTC.set(True)
            try: fmt, read = _detect(text, lines, name)
            finally: _UTC.reset(utc)
        msgs = read.msgs; cut = cut or read.cut
        if read.lines is not None: lines = read.lines
        _check_lines(fmt, lines, msgs)
        shape = _heading_verdict(fmt, read)
        if shape == "yes": raise Unreadable(M.NOT_A_CHAT_HEADINGS)          # many "names", nearly all used once or twice, words of a document: a recipe, notes, a list. The pictures-in-a-PDF words below are added to it
    except Unreadable as e:
        doc = _as_document(text) if not filetypes.strict() and type(e) is Unreadable else None          # any text that is not read as a chat (not a chat, no known layout of dates, no column of names, no list in a JSON file) is still taken in          # a file that is words but not a chat is still taken in, as one text with no speakers
        if doc is None:
            if got.picture_pages and type(e) is Unreadable: raise Unreadable(f"{e} {M.pictures_in_pdf_why(got.picture_pages, got.pages)}", offer="ocr", pictures=got.picture_pages, pages=got.pages) from None          # the text pages are not a chat, and some pages are pictures
            if got.image_pages and type(e) is Unreadable and got.kind == "pdf": raise Unreadable(str(e), offer="ocr", pictures=got.picture_pages, pages=got.pages) from None          # a PDF with pictures on its pages and a text layer that is not a chat
            raise
        fmt, read, shape, msgs, lines = "plain", doc, "no", doc.msgs, []; got.warnings.append(M.DOCUMENT_NOTE); (_FLAGS.get() or set()).discard("undecorated")          # (a comments section is not a chat that had marks in front of its lines)
    warnings: list[str] = list(got.warnings); kept = []
    if cut: warnings.append(M.latest_part_note())                           # a very long file is read from its end
    ignored = sum(1 for m in msgs if m.get("system") and not m.get("label"))                                                       # media and system lines
    left_out = sum(1 for m in msgs if m.get("left_out")); refused = Counter(m["label"] for m in msgs if m.get("label"))          # rows without a name we can read; lines of a dated chat with a name that was refused: counted on their own
    reading.report("Putting the messages in order.")
    for m in _watched(msgs, "Reading the messages"):
        if m.get("system") or not m["who"].strip(): continue
        body = m["text"].replace(filetypes.BREAK, "\n")                       # a line break inside a Word paragraph is a new line of the same message
        clean, empty = clean_text(body)                                       # (not `text`: that is the whole file, which `_ambiguous` needs below)
        if empty:
            if body.strip(): ignored += 1                                    # media placeholder or system note: counted, never a message
            continue
        d = {"who": m["who"].strip(), "text": _clip(clean), "t": m["t"]}
        for key in ID_KEYS:
            if m.get(key): d[key] = m[key]
        if is_contact_only(d["text"]): d["contact_only"] = True
        kept.append(d)
    if not kept: raise Unreadable("We found no messages with text.")
    if fmt in ("json", "csv", "xml") and _newest_first(kept): kept.reverse(); warnings.append(M.NEWEST_FIRST)          # Instagram and Messenger list the newest message first; read that way the replies would come before the asks
    reading.check()
    kept, repeated = drop_repeated_copy(kept)
    msgs, pasted_blocks = merge_pasted(kept)
    total = len(msgs)
    if len(msgs) > config.MAX_MESSAGES:
        warnings.append(f"The file has {len(msgs):,} messages. We kept the latest {config.MAX_MESSAGES:,}." if not cut else f"We kept the latest {config.MAX_MESSAGES:,} messages.")          # (a file that was cut has more messages than were counted)
        msgs = msgs[-config.MAX_MESSAGES:]
    contact = sum(1 for m in msgs if m.get("contact_only"))
    if repeated: warnings.append(f"The same part of the chat is in the file twice ({repeated:,} messages). We read it once, so counts and message numbers are not doubled.")
    if pasted_blocks: warnings.append(f"{pasted_blocks:,} long pasted {'text was kept as one message' if pasted_blocks == 1 else 'texts were each kept as one message'}. {'It is' if pasted_blocks == 1 else 'They are'} not read for patterns.")
    if ignored: warnings.append(f"Felixa ignored {ignored:,} media and system lines. Message numbers count only the messages that were kept.")
    if left_out: warnings.append(M.nameless_note(left_out))
    for label, n in refused.most_common(3): warnings.append(M.name_left_out_note(_shown(label), n))
    if len(refused) > 3: warnings.append(M.more_names_left_out_note(sum(n for _, n in refused.most_common()[3:])))
    if read.folded: warnings.append(M.folded_lines_note(read.folded))
    if shape == "maybe": warnings.append(M.MAYBE_HEADINGS)
    if fmt in ("whatsapp", "bracketed", "dated"):          # nothing that is left out is left out silently
        seen = lines
        first = next((i for i, l in enumerate(seen) if _stamped(l)), None); skipped = sum(1 for l in seen[:first] if l.strip()) if first else 0
        if skipped: warnings.append(f"We left out {skipped:,} {'line' if skipped == 1 else 'lines'} before the first message. {'It does' if skipped == 1 else 'They do'} not start with a date and a time.")
    fl = _FLAGS.get() or set()
    if not any(m["t"] is not None for m in msgs): fl = {f for f in fl if f != "zone" and not f.startswith(("zt:", "converted"))}          # a file with no usable time has nothing to say about time zones (a line of talk that ends "at 10:00 CET" is not a stamp)
    if "undecorated" in fl: warnings.append("We left out what stood in front of the dates (spaces, marks, numbers or words). We read the rest as messages.")
    if "buddhist" in fl: warnings.append(M.BUDDHIST_NOTE)
    if "calendar" in fl: warnings.append(M.CALENDAR_NOTE)
    if "relative" in fl: warnings.append(M.RELATIVE_NOTE)
    if "converted" in fl: warnings.append(M.ZONES_CHANGED_NOTE)
    elif len({f for f in fl if f.startswith("zt:")}) > 1: warnings.append(M.ZONES_MIXED_NOTE)
    elif "zone" in fl: warnings.append(M.ZONE_NOTE)
    if contact: warnings.append(f"{contact:,} {'message is' if contact == 1 else 'messages are'} only a link, an email address or a phone number. They are kept, but Felixa does not read them for patterns.")
    timed = [m["t"] for m in msgs if m["t"] is not None]
    if not timed: warnings.append(M.NO_TIMES)
    elif len(timed) < len(msgs):
        warnings.append("Some messages have no time. The time frame uses only the ones that do.")
    if timed and any(b < a for a, b in zip(timed, timed[1:])):
        warnings.append("Some messages are not in time order. We read them in the order of the file.")
    if fmt in ("whatsapp", "bracketed", "dated") and timed and _ambiguous(lines):
        warnings.append("We read dates as day/month/year because nothing showed otherwise.")
    if len({m["who"] for m in msgs}) < 2: warnings.append("We found only one speaker. Patterns between people cannot be checked.")
    return Parsed(fmt, msgs, warnings, ignored, contact, pasted_blocks, repeated, got.kind, total)


# ---- archives -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _plain_error(e: Unreadable) -> Unreadable:
    """The same refusal without the offer to read pictures (a file inside an archive cannot be sent to the picture reader by itself)."""
    return type(e)(str(e)) if type(e) in (Unreadable, NoTextInFile, NotATextFile) else e


def _parse_archive(raw: bytes, filename: str, kind: str, depth: int) -> Parsed:
    """Opens an archive and reads the chat in it. Every file that could hold text is read with the normal reader (`_parse`, so the privacy screens, the duplicate and pasted-text handling and the notes are the
    same as for a file that was uploaded by itself) and the one with the most messages is kept, except that the iPhone export of WhatsApp (`_chat.txt`) and the Android one ("WhatsApp Chat with ...") come first.
    Felixa says which file it read and how many others it set aside; it does not join files. A picture, a sound, a video, a program and the like inside are left out (counted when nothing else is there).
    An archive inside an archive is opened (archives.MAX_DEPTH levels); a flag set while one file was read (a time zone) is not carried over to the next."""
    if depth >= archives.MAX_DEPTH: raise Unreadable(M.ARCHIVE_TOO_DEEP)
    up = archives.Unpacker(raw, kind, filename)
    best: Parsed | None = None; best_key: tuple = (); best_name = ""; failures: list[Unreadable] = []; media = candidates = readable = 0; stopped: filetypes.TooBig | None = None
    def wanted(path: str, head: bytes) -> bool:
        nonlocal media
        if filetypes.sniff(head) in archives.MEDIA_KINDS: media += 1; return False          # a picture, a sound, a video, a program: not read any further
        reading.report(f"Reading the file \"{archives.plain_name(path)}\" in the archive.", up.members, up.expected)
        return True
    broken: Unreadable | None = None
    try:
        for item in up.items(wanted):
            reading.check()
            k = filetypes.sniff(item.data)
            if k in archives.MEDIA_KINDS: media += 1; continue                    # (a compressed picture; the files of a zip or a tar were looked at before they were read)
            candidates += 1; hint = archives.hint(item.path); mark = _FLAGS.set(set())
            try:
                got = _parse(item.data, item.name, False, depth + 1, k)
            except TooBig: up.too_big += 1; continue
            except Unreadable as e: failures.append(_plain_error(e)); continue
            finally: _FLAGS.reset(mark)
            readable += 1; key = (hint >= 4, got.total or len(got.messages), hint, len(item.data))
            if best is None or key > best_key: best, best_key, best_name = got, key, item.name
    except TooBig as e:
        stopped = e                                                           # all the files together would be more than the memory of this computer holds
    except Unreadable as e:
        broken = e                                                            # the archive is damaged or cut off after the files that came out: those that were read are kept
        if best is None: raise
    if best is None:
        if stopped: raise stopped
        if up.encrypted: raise Unreadable(M.ARCHIVE_LOCKED)
        if up.too_big: raise TooBig(M.UNPACKS_TOO_BIG)                           # a file that was too big may have been the chat: that is the answer, not "does not look like a chat" about a small file next to it
        if candidates == 0:
            if up.members == 0: raise Unreadable(M.ARCHIVE_EMPTY)
            if media: raise Unreadable(M.ARCHIVE_ONLY_MEDIA)
            if up.unsupported: raise Unreadable(M.ARCHIVE_UNSUPPORTED)           # (7z files packed in a way that is not read)
            if up.unreadable: raise Unreadable(M.ARCHIVE_BROKEN)
            raise Unreadable(M.ARCHIVE_NO_CHAT)
        if len(failures) == 1 and candidates == 1: raise failures[0]          # one file could hold a chat and it says why it does not: the same words as for that file by itself
        raise Unreadable(M.ARCHIVE_NO_CHAT)
    nested = "+" in best.kind                                                 # the file that was read is an archive itself: it has said which file it read
    notes = [M.archive_outer_note(candidates - 1)] * (nested and candidates > 1) if nested else ([] if up.single_file else [M.archive_used(best_name, candidates - 1)])
    if readable > 1: notes.append(M.ARCHIVE_SEVERAL)
    if up.encrypted: notes.append(M.archive_locked_note(up.encrypted))
    if up.too_big: notes.append(M.archive_too_big_note(up.too_big))
    if up.unreadable: notes.append(M.archive_unreadable_note(up.unreadable))
    if stopped: notes.append(M.UNPACKS_TOO_BIG)
    if broken is not None or up.cut_off: notes.append(M.ARCHIVE_CUT_OFF)
    return replace(best, warnings=notes + best.warnings, kind=f"{kind}+{best.kind}")


def _newest_first(msgs: list[dict]) -> bool:
    """True when every message has a time and the times only go down from the first message to the last (a table or JSON list of a chat that starts with the newest message)."""
    ts = [m["t"] for m in msgs]
    return len(ts) >= 2 and all(t is not None for t in ts) and ts[0] > ts[-1] and all(a >= b for a, b in zip(ts, ts[1:]))


def _shown(label: str) -> str | None:
    """The name of a refused line as the warning shows it: only what is short like a name (40 characters, 4 words) and made of printable characters. Anything else is not shown."""
    return label if len(label) <= 40 and len(label.split()) <= 4 and label.isprintable() and not filetypes._JUNK.search(label) and '"' not in label else None


_NUMERIC_DATE_AT_START = re.compile(rf"\[?(?:{_TIMEPAT}[,\s]+)?(\d{{1,2}})[/.\-]\s?(\d{{1,2}})[/.\-]\s?\d{{2,4}}")          # "12/03/2024, 14:05 ..." and WhatsApp Web "[14:05, 12/03/2024] ..."


def _ambiguous(lines: list[str]) -> bool:
    ds = [m.groups() for m in (_NUMERIC_DATE_AT_START.match(l) for l in lines) if m]
    return bool(ds) and not any(int(a) > 12 or int(b) > 12 for a, b in ds)
