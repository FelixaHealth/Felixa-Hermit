"""Text out of RTF, HTML and mail files. Standard library only (`re`, `html.parser`, `email`), memory only, nothing kept, and never a word of the file in a message or a log.

What a file is comes from its content (filetypes.sniff). These three kinds hold a chat in a layout of their own, so they are turned into text first, and the normal reader (parsing.py) takes it from there:

  rtf    "{\\rtf1 ..." -> the words, with the line breaks (`rtf_text`). Control words, fonts, pictures and the other parts that are not text are left out; `\\'e9` and `\\u233?` give letters.
  html   a web page, or the HTML of a saved chat -> the words that are visible, one block after another (`html_text`): scripts, styles and the head are left out, a paragraph, a line break, a row or a list item
         start a new line. The HTML export of Telegram Desktop (messages with a name, a date and a text) is read as a table of who wrote what and when (`telegram_table`); other shapes are plain visible text.
  mail   one .eml file, or an .mbox file of many (`mail_table`) -> a table of who wrote what and when; the text is the plain part of each mail (or the words of its HTML part), without quoted replies.

Every loop is linear in the size of the file and looks at `reading.check()` now and then, so a person who stops a long reading is obeyed. A tag, a group or a header that never ends is read to the end of the file and no further.
"""
from __future__ import annotations
import csv, email, email.policy, email.utils, io, re
from datetime import datetime
from html.parser import HTMLParser

from . import reading

# ---- RTF ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

_RTF_TOKEN = re.compile(rb"\\'([0-9a-fA-F]{2})|\\([a-zA-Z]{1,32})(-?\d{1,10})?[ ]?|\\([^a-zA-Z])|([{}])|([^\\{}]+)")
_RTF_SKIP = frozenset(b.decode() for b in (b"fonttbl colortbl stylesheet info pict object header footer headerl headerr headerf footerl footerr footerf footnote annotation listtable listoverridetable rsidtbl "
                                           b"generator themedata colorschememapping latentstyles datastore xmlnstbl bkmkstart bkmkend fldinst blipuid pn pntext pnseclvl shpinst nonshppict falt panose "
                                           b"private1 revtbl userprops fchars lchars docvar mmathPr wgrffmtfilter template txfieldstart").split())
_RTF_NEWLINE = frozenset(("par", "line", "sect", "page", "row", "lbr", "column"))
_RTF_TAB = frozenset(("tab", "cell", "nestcell"))
_RTF_CHARS = {"emdash": "\u2014", "endash": "\u2013", "bullet": "\u2022", "lquote": "\u2018", "rquote": "\u2019", "ldblquote": "\u201c", "rdblquote": "\u201d", "emspace": " ", "enspace": " ", "qmspace": " "}
_RTF_SYMBOLS = {"~": " ", "_": "-", "-": "", ":": "", "|": "", "\\": "\\", "{": "{", "}": "}", "\n": "\n", "\r": "\n"}


def _codepage(head: bytes) -> str:
    m = re.search(rb"\\ansicpg(\d{3,5})", head[:4000])
    n = int(m.group(1)) if m else 1252
    name = {10000: "mac_roman"}.get(n, f"cp{n}")
    try: "".encode(name)
    except LookupError: return "cp1252"
    return name


def rtf_text(raw: bytes) -> str:
    """The words of an RTF document, with its line breaks (a paragraph, a line break and a table row end a line; a table cell ends with a tab)."""
    cp = _codepage(raw); out: list[str] = []; pending = bytearray(); stack: list[int] = []; uc_stack: list[int] = []; skip_from = -1; uc = 1; fallback = 0; start = True; n = 0
    def flush():
        nonlocal pending
        if pending:
            if skip_from < 0: out.append(bytes(pending).decode(cp, "replace"))
            pending = bytearray()
    for m in _RTF_TOKEN.finditer(raw):
        n += 1
        if not n & 0xFFFF: reading.check()
        hexa, word, param, sym, brace, text = m.groups()
        if hexa is not None:
            if fallback: fallback -= 1; continue
            if skip_from < 0: pending.append(int(hexa, 16))
            continue
        flush()
        if brace == b"{":
            stack.append(uc); start = True; continue
        if brace is not None:
            if stack: uc = stack.pop()
            if skip_from >= 0 and len(stack) < skip_from: skip_from = -1
            start = False; continue
        if word is not None:
            word = word.decode("ascii")
            if start and word in _RTF_SKIP and skip_from < 0: skip_from = len(stack)
            start = False
            if skip_from >= 0: continue
            if word in _RTF_NEWLINE: out.append("\n")
            elif word in _RTF_TAB: out.append("\t")
            elif word in _RTF_CHARS: out.append(_RTF_CHARS[word])
            elif word == "uc": uc = max(0, int(param or 1))
            elif word == "u" and param:
                cpt = int(param); cpt = cpt if cpt >= 0 else cpt + 65536
                if 0 <= cpt <= 0x10FFFF: out.append(chr(cpt))                        # (a number that is no character is no letter)
                fallback = uc
            elif word == "bin": pass                                           # (the bytes of a binary part are inside a skipped group in practice; they are read as text and dropped by the clean-up below)
            continue
        if sym is not None:
            s = sym.decode("latin-1")
            if s == "*" and start and skip_from < 0: skip_from = len(stack)              # {\*\something ...}: a part that a reader may ignore
            start = False
            if skip_from < 0 and s in _RTF_SYMBOLS: out.append(_RTF_SYMBOLS[s])
            continue
        if text is not None:
            if skip_from >= 0: start = False; continue
            t = text.decode("latin-1")
            if fallback:
                drop = min(fallback, len(t)); t = t[drop:]; fallback -= drop
            start = False
            out.append(t.replace("\r", "").replace("\n", ""))
    flush()
    s = "".join(out).encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace")          # \u-10179?\u-8704? is one emoji written as two halves
    s = "\n".join(l.rstrip(" \t") for l in s.split("\n"))                  # (a pattern for "blanks, then a line break" is quadratic on a long run of blanks; this is linear)
    return re.sub(r"\n{3,}", "\n\n", s).strip("\n")


# ---- HTML ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

_BLOCK = frozenset(("p div br hr li ul ol dl dt dd tr table thead tbody tfoot h1 h2 h3 h4 h5 h6 blockquote pre section article aside header footer nav main form fieldset figure figcaption address details summary "
                    "center").split())
_CELL = frozenset(("td", "th"))
_SKIP = frozenset(("script", "style", "title", "noscript", "template", "svg", "iframe", "object", "canvas", "audio", "video", "select", "option"))
_HTML_BLANKS = re.compile(r"[ \t\r\f\v]+")


class _TextParser(HTMLParser):
    """The visible text of a page, one block after another."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []; self.skip = 0; self.head = False; self.pre = 0; self.count = 0

    def _tick(self):
        self.count += 1
        if not self.count & 0x3FFF: reading.check()

    def handle_starttag(self, tag, attrs):
        self._tick()
        if tag == "head": self.head = True; return
        if tag == "body": self.head = False; self.skip = 0; return
        if tag in _SKIP:
            self.skip += 1; return
        if self.skip or self.head: return
        if tag == "pre": self.pre += 1
        if tag in _BLOCK: self.out.append("\n")
        elif tag in _CELL: self.out.append("\t")

    def handle_startendtag(self, tag, attrs):
        if tag in _SKIP: return
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        self._tick()
        if tag == "head": self.head = False; return
        if tag in _SKIP:
            self.skip = max(0, self.skip - 1); return
        if self.skip or self.head: return
        if tag == "pre": self.pre = max(0, self.pre - 1)
        if tag in _BLOCK: self.out.append("\n")

    def handle_data(self, data):
        self._tick()
        if self.skip or self.head: return
        self.out.append(data if self.pre else _HTML_BLANKS.sub(" ", data.replace("\n", " ")))


def decode_html(raw: bytes) -> str:
    """The characters of an HTML file: its byte order mark, else UTF-8, else the character set the page names, else the old code pages the text reader knows."""
    from . import filetypes
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff") or raw[:3] == b"\xef\xbb\xbf": return filetypes.decode_raw(raw)
    try: return raw.decode("utf-8")
    except UnicodeDecodeError: pass
    m = re.search(rb"<meta[^>]{0,300}?charset\s{0,3}=\s{0,3}[\"']?\s{0,3}([A-Za-z0-9_.:-]{1,40})", raw[:8192], re.I)
    if m:
        try: return raw.decode(m.group(1).decode("ascii"), "replace")
        except (LookupError, ValueError): pass
    return filetypes.decode_old(raw)[0]


def _tidy(text: str) -> str:
    lines = [l.strip(" \t") for l in text.replace("\xa0", " ").split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip("\n")


def html_text(html: str) -> str:
    """The visible words of an HTML page. A tag that never ends does not matter: the parser reads to the end of the text."""
    p = _TextParser()
    try:
        p.feed(html); p.close()
    except reading.Cancelled: raise                                                # (the person pressed Stop)
    except Exception:                                                              # a page the parser cannot take: its tags are cut out instead
        return _tidy(re.sub(r"<[^>]{0,2000}>", "\n", html))
    return _tidy("".join(p.out))


# Telegram Desktop's HTML export (messages.html): <div class="message default clearfix"> with <div class="from_name">, <div class="pull_right date details" title="12.03.2024 14:05:03 UTC+01:00"> and <div class="text">;
# a message of the same person right after another has the class "joined" and no from_name. A date separator and a "joined the group" note are <div class="message service">.
_TG_DATE = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})\s+(\d{2}):(\d{2})(?::(\d{2}))?")


def is_telegram(html: str) -> bool:
    return bool(re.search(r"class=\"[^\"]{0,80}\bfrom_name\b", html[:200_000])) and bool(re.search(r"class=\"message [^\"]{0,80}\"", html[:200_000])) and bool(re.search(r"class=\"[^\"]{0,80}\btext\b", html[:400_000]))


class _TelegramParser(HTMLParser):
    """Reads the messages of a Telegram Desktop export. `stack` holds the open tags (tag, classes, which block of a forwarded or replied message it opens); `fwd` and `rep` count the open blocks of a forwarded message and of
    a reply's quote, so that a tag costs the same however deep the page is. The text of a forwarded message is the text of the message (the original author is not its writer); the quote of a reply is not."""
    LOOK_BACK = 64                  # an end tag that closes something is looked for among the last 64 open tags (a page that is nested deeper than that, and unmatched, is not a page of messages)

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows: list[list[str]] = []; self.stack: list[tuple[str, frozenset, str]] = []; self.cur: dict | None = None; self.last = ""; self.field: str | None = None; self.field_depth = -1
        self.buf: list[str] = []; self.count = 0; self.fwd = 0; self.rep = 0

    def _classes(self, attrs) -> frozenset:
        return frozenset(" ".join(v or "" for k, v in attrs if k == "class").split())

    def handle_starttag(self, tag, attrs):
        self.count += 1
        if not self.count & 0x3FFF: reading.check()
        if tag in ("br",):
            if self.field is not None: self.buf.append("\n")
            return
        if tag in ("img", "meta", "link", "hr", "input"): return
        cls = self._classes(attrs); block = "fwd" if "forwarded" in cls else "rep" if "reply_to" in cls else ""
        self.stack.append((tag, cls, block))
        if tag == "div" and "message" in cls and self.cur is None:
            self.cur = {"service": "service" in cls, "joined": "joined" in cls, "who": "", "when": "", "text": "", "fwd": "", "depth": len(self.stack)}; self.fwd = self.rep = 0
            return
        if self.cur is None: return
        if block == "fwd": self.fwd += 1
        elif block == "rep": self.rep += 1
        if self.field is not None: return
        inside_forward, inside_reply = self.fwd - (block == "fwd") > 0, self.rep - (block == "rep") > 0               # (the tag itself is not inside itself)
        if tag == "div" and "from_name" in cls and not inside_forward and not inside_reply: self.field = "who"; self.field_depth = len(self.stack); self.buf = []
        elif tag == "div" and "date" in cls and "details" in cls:
            title = next((v for k, v in attrs if k == "title"), "") or ""; m = _TG_DATE.search(title)
            if m and not self.cur["when"]: d, mo, y, h, mi, s = m.groups(); self.cur["when"] = f"{y}-{mo}-{d} {h}:{mi}:{s or '00'}"
        elif tag == "div" and "text" in cls and not inside_reply:
            self.field = "fwd" if inside_forward else "text"; self.field_depth = len(self.stack); self.buf = []

    def _close(self, depth_before: int):
        """One element was closed (it was at the top of the stack): what it ends."""
        if self.field is not None and depth_before <= self.field_depth:
            value = re.sub(r"[ \t]+", " ", "".join(self.buf)).strip(); value = re.sub(r" ?\n ?", "\n", value)
            if self.cur is not None and not (self.field == "fwd" and self.cur["fwd"]): self.cur[self.field] = value
            self.field = None; self.buf = []
        if self.cur is not None and len(self.stack) < self.cur["depth"]:
            c = self.cur; self.cur = None
            if c["service"]: self.rows.append(["(note)", "", c["when"]]); return              # a date separator or a note: counted by the reader as a line that is not a message
            who = c["who"] or ("" if not c["joined"] else self.last)
            if who: self.last = who
            self.rows.append([who, "\n".join(x for x in (c["text"], c["fwd"]) if x), c["when"]])

    def handle_endtag(self, tag):
        if tag in ("br", "img", "meta", "link", "hr", "input"): return
        depth = len(self.stack)
        low = max(0, depth - self.LOOK_BACK)
        at = next((i for i in range(depth - 1, low - 1, -1) if self.stack[i][0] == tag), None)
        if at is None: return                                              # an end tag that closes nothing
        while len(self.stack) > at:
            _t, _c, block = self.stack.pop()
            if block == "fwd": self.fwd = max(0, self.fwd - 1)
            elif block == "rep": self.rep = max(0, self.rep - 1)
        self._close(depth)

    def handle_data(self, data):
        if self.field is not None: self.buf.append(re.sub(r"\s+", " ", data))


def telegram_table(html: str) -> str | None:
    """The messages of a Telegram Desktop HTML export as a table (Speaker, Text, Time), or None when the page holds no message of that shape."""
    p = _TelegramParser()
    try:
        p.feed(html); p.close()
    except reading.Cancelled: raise
    except Exception:
        return None
    if not any(r[0] and r[1] for r in p.rows): return None
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n"); w.writerow(["Speaker", "Text", "Time"])
    for r in p.rows: w.writerow(r)
    return buf.getvalue()


# ---- mail ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

_ATTRIBUTION = re.compile(r"^On .{5,200} wrote:$", re.I)                                    # Gmail and others: the line before the quoted mail
_THREAD_MARK = re.compile(r"^(?:-{2,}\s*(?:Original Message|Forwarded message)\s*-{2,}|From:.{0,200}\bSent:.{0,200})$", re.I)          # Outlook: from here the older mail follows, not marked with ">"
_NEXT_HEADERS = re.compile(r"^(?:Sent|Date|To|Subject):", re.I)
_MBOX_FROM = re.compile(rb"^From \S+[ \t]+(?:[A-Z][a-z]{2}[ \t]+)?[A-Z][a-z]{2}[ \t]+\d{1,2}[ \t]+\d\d:\d\d(?::\d\d)?[ \t]+(?:\S+[ \t]+)?\d{4}[ \t]*\r?\n(?=[A-Za-z][A-Za-z0-9-]*:)", re.M)          # the line that starts each mail of an mbox file


def _mail_body(msg) -> str:
    """The new words of a mail: its plain part (the words of its HTML part when there is no plain one), without the lines of the mail it quotes (those that start with ">", and the line that says who wrote it) and without
    the older mail that Outlook puts under a line "-----Original Message-----" or "From: ... Sent: ...". Words that come after a quote (a reply written under the question, or between its lines) are kept, and so is a signature:
    a sentence is never dropped for what stands above it."""
    try: part = msg.get_body(preferencelist=("plain", "html"))
    except Exception: part = None
    if part is None: return ""
    try: text = part.get_content()
    except Exception: return ""
    if part.get_content_type() == "text/html": text = html_text(text)
    rows = str(text).replace("\r\n", "\n").replace("\r", "\n").split("\n"); lines: list[str] = []
    for i, l in enumerate(rows):
        t = l.strip()[:300]
        if _THREAD_MARK.match(t) or (t[:5].lower() == "from:" and any(_NEXT_HEADERS.match(x.strip()[:40]) for x in rows[i + 1:i + 5])): break
        if _ATTRIBUTION.match(t) or l.lstrip().startswith(">"): continue
        lines.append(l)
    while lines and (not lines[-1].strip() or set(lines[-1].strip()) <= set("_-=")): lines.pop()      # the line of underscores that Outlook draws above the older mail
    return "\n".join(lines).strip()


def mail_table(raw: bytes) -> str | None:
    """A table (Speaker, Text, Time) of the mails in an .eml file (one) or an .mbox file (many, each starting with a "From " line), or None when none holds text."""
    starts = [m.start() for m in _MBOX_FROM.finditer(raw)] if raw.startswith(b"From ") else []
    chunks = [raw[a:b] for a, b in zip(starts, starts[1:] + [len(raw)])] if starts else [raw]
    rows = []
    for k, chunk in enumerate(chunks):
        if not k & 0xFF: reading.check()
        if starts: chunk = chunk.split(b"\n", 1)[1] if b"\n" in chunk else b""
        try:
            msg = email.message_from_bytes(chunk, policy=email.policy.default)
            name, addr = email.utils.parseaddr(str(msg.get("From", "") or ""))
            who = (name or addr.split("@")[0]).strip().strip("\"'")[:40]
            try: when = email.utils.parsedate_to_datetime(str(msg.get("Date", "")))
            except Exception: when = None
            stamp = when.strftime("%Y-%m-%d %H:%M:%S") if isinstance(when, datetime) else ""          # the clock time as written; the zone is left out, as everywhere else
            rows.append([who, _mail_body(msg), stamp])
        except reading.Cancelled: raise
        except Exception:
            continue                                                               # a mail the library cannot take is left out (the reader counts nothing for it)
    if not any(r[0] and r[1] for r in rows): return None
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n"); w.writerow(["Speaker", "Text", "Time"])
    for r in rows: w.writerow(r)
    return buf.getvalue()
