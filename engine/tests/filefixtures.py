"""Synthetic files for the file-type tests, all built here with the standard library (no real chat, no real file). Every builder returns bytes."""
import csv, gzip, io, random, struct, zipfile
from xml.sax.saxutils import escape

CHAT_LINES = ["Sam: Can you cover Saturday?", "Alex: No, sorry, I can't.", "Sam: Come on, after all I have done for you, you owe me this.", "Alex: I said no.",
              "Sam: If you really cared about this team you would do it.", "Alex: Please stop asking.", "Sam: Fine. I will ask again tomorrow.", "Alex: The answer will be the same."]
CHAT = "\n".join(CHAT_LINES) + "\n"
WA_LINES = ["12/03/2024, 14:05 - Ann: Hello there", "12/03/2024, 14:06 - Bob: Hi Ann", "12/03/2024, 14:09 - Ann: Can we meet on Friday?", "12/03/2024, 14:15 - Bob: Not this week, sorry",
            "12/03/2024, 14:16 - Ann: Please, it is important", "12/03/2024, 14:20 - Bob: I said not this week"]
WA_CHAT = "\n".join(WA_LINES) + "\n"


def garbage(n: int, seed: int = 1, fragments: bool = True) -> bytes:
    """n bytes that look like the inside of a picture or a compressed stream. With `fragments`, short "ab: cd" pieces are mixed in, because that is what real binary files hold by chance, and what the old
    reader turned into "speakers"."""
    rnd = random.Random(seed); out = bytearray(rnd.randbytes(n))
    if fragments:
        for i in range(0, n - 24, 160):
            frag = rnd.choice([b"\nPYh: \x93\xa5\xc4", b"\r\nXq: \xde\x4f\xfd", b"\nb\xe9t: \x8a\x01zz", b"\n\x1f\x8b: a\x00b"])
            out[i:i + len(frag)] = frag
    return bytes(out)


# ---- PDF ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _pdf_escape(s: str) -> bytes:
    return s.encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def make_pdf(pages: list[dict]) -> bytes:
    """A small PDF. Each page is {"lines": [text lines], "image": True|False}: lines are real text (Helvetica, WinAnsi), an image is an image XObject only (a picture of a page: no text at all)."""
    objs: dict[int, bytes] = {}
    objs[3] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    kids = []; nxt = 4
    for k, pg in enumerate(pages):
        page_no, content_no, image_no = nxt, nxt + 1, nxt + 2; nxt += 3; kids.append(page_no)
        ops = []
        if pg.get("lines"):
            ops.append(b"BT /F1 11 Tf 14 TL 50 800 Td")
            for line in pg["lines"]: ops.append(b"(" + _pdf_escape(line) + b") Tj T*")
            ops.append(b"ET")
        if pg.get("image"):
            ops.append(b"q 400 0 0 400 50 200 cm /Im0 Do Q")
            raw = garbage(256, seed=100 + k)
            objs[image_no] = (b"<< /Type /XObject /Subtype /Image /Width 16 /Height 16 /ColorSpace /DeviceGray /BitsPerComponent 8 /Length %d >>\nstream\n" % len(raw)) + raw + b"\nendstream"
        stream = b"\n".join(ops)
        objs[content_no] = (b"<< /Length %d >>\nstream\n" % len(stream)) + stream + b"\nendstream"
        res = b"/Font << /F1 3 0 R >>" + (b" /XObject << /Im0 %d 0 R >>" % image_no if pg.get("image") else b"")
        objs[page_no] = b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents %d 0 R /Resources << %s >> >>" % (content_no, res)
    objs[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objs[2] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (b" ".join(b"%d 0 R" % k for k in kids), len(kids))
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"); offsets = {}
    for no in sorted(objs):
        offsets[no] = len(out); out += b"%d 0 obj\n" % no + objs[no] + b"\nendobj\n"
    top = max(objs) + 1; xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % top
    for no in range(1, top): out += (b"%010d 00000 n \n" % offsets[no]) if no in offsets else b"0000000000 65535 f \n"
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (top, xref)
    return bytes(out)


def picture_pdf(pages: int = 2) -> bytes:
    """A PDF made only of page pictures: every page is one image and nothing else (no text layer)."""
    return make_pdf([{"image": True} for _ in range(pages)])


def text_pdf(lines: list[str] = None, per_page: int = 40) -> bytes:
    lines = lines or CHAT_LINES
    return make_pdf([{"lines": lines[i:i + per_page]} for i in range(0, len(lines), per_page)])


# ---- Word ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_CT = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
       '<Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
_RELS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" '
         'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')


def run(text: str = "", tab: bool = False, br_after: bool = False) -> str:
    return "<w:r>" + ("<w:tab/>" if tab else "") + (f'<w:t xml:space="preserve">{escape(text)}</w:t>' if text else "") + ("<w:br/>" if br_after else "") + "</w:r>"


def para(*runs: str, indent_tab: bool = False) -> str:
    """A paragraph. A plain string is one run; `indent_tab` starts it with a tab, like the lines under a name in a chat saved from a messenger."""
    body = "".join(r if r.startswith("<w:r>") else run(r, tab=(indent_tab and i == 0)) for i, r in enumerate(runs))
    return f"<w:p>{body}</w:p>"


def table(rows: list[list[str]]) -> str:
    return "<w:tbl>" + "".join("<w:tr>" + "".join(f"<w:tc>{para(c)}</w:tc>" for c in r) + "</w:tr>" for r in rows) + "</w:tbl>"


def document_xml(body_xml: str) -> str:
    return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="{W}"><w:body>{body_xml}<w:sectPr/></w:body></w:document>'


def make_docx(body_xml: str, media: int = 0) -> bytes:
    doc = document_xml(body_xml)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", _CT); z.writestr("_rels/.rels", _RELS); z.writestr("word/document.xml", doc)
        for i in range(media): z.writestr(f"word/media/image{i + 1}.png", b"\x89PNG\r\n\x1a\n" + garbage(64, seed=i, fragments=False))
    return buf.getvalue()


def docx_lines(lines: list[str]) -> bytes:
    """A Word file with one paragraph per line."""
    return make_docx("".join(para(l) for l in lines))


def docx_headers(blocks: list[tuple[str, list[str]]]) -> bytes:
    """A chat saved from a messenger into Word: a paragraph with a name and a colon, then one paragraph per message, each starting with a tab. No times."""
    return make_docx("".join(para(f"{who}:") + "".join(para(m, indent_tab=True) for m in msgs) + para("") for who, msgs in blocks))


HEADER_BLOCKS = [("Maya Stone", ["Can you send the draft by Wednesday?", "I need it for the meeting."]), ("Jonas Weber", ["I will see."]), ("Maya Stone", ["That is what you said last time.", "Please answer."]),
                 ("Jonas Weber", ["Stop pushing me.", "I said I will see."]), ("Maya Stone", ["After all I did for you?"]), ("Jonas Weber", ["Not now."])]


# ---- Excel ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def make_xlsx(rows: list[list], sheets: int = 1, date_cols: tuple = (), inline: bool = False) -> bytes:
    """A workbook with one or more sheets. `rows` is the first sheet. Strings go through the shared string table (or inline when `inline`), numbers are numbers, and a column in `date_cols` holds
    Excel date numbers with a date style."""
    def col(i: int) -> str:
        s = ""; i += 1
        while i: i, r = divmod(i - 1, 26); s = chr(65 + r) + s
        return s
    shared: list[str] = []; sheet_rows = []
    for ri, r in enumerate(rows, 1):
        cells = []
        for ci, v in enumerate(r):
            ref = f"{col(ci)}{ri}"
            if v is None or v == "": continue
            if isinstance(v, bool): cells.append(f'<c r="{ref}" t="b"><v>{int(v)}</v></c>')
            elif isinstance(v, (int, float)):
                style = ' s="1"' if ci in date_cols and ri > 1 else ""
                cells.append(f'<c r="{ref}"{style}><v>{v}</v></c>')
            elif inline: cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{escape(v)}</t></is></c>')
            else:
                if v not in shared: shared.append(v)
                cells.append(f'<c r="{ref}" t="s"><v>{shared.index(v)}</v></c>')
        sheet_rows.append(f'<row r="{ri}">{"".join(cells)}</row>')
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    sheet = f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="{ns}"><sheetData>{"".join(sheet_rows)}</sheetData></worksheet>'
    other = f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="{ns}"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>other sheet</t></is></c></row></sheetData></worksheet>'
    wb = (f'<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="{ns}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
          + "".join(f'<sheet name="Sheet{i + 1}" sheetId="{i + 1}" r:id="rId{i + 1}"/>' for i in range(sheets)) + "</sheets></workbook>")
    rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(f'<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i + 1}.xml"/>' for i in range(sheets)) + "</Relationships>")
    sst = f'<?xml version="1.0" encoding="UTF-8"?><sst xmlns="{ns}" count="{len(shared)}" uniqueCount="{len(shared)}">' + "".join(f"<si><t>{escape(s)}</t></si>" for s in shared) + "</sst>"
    styles = (f'<?xml version="1.0" encoding="UTF-8"?><styleSheet xmlns="{ns}"><numFmts count="0"/><cellXfs count="2"><xf numFmtId="0"/><xf numFmtId="22" applyNumberFormat="1"/></cellXfs></styleSheet>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="xml" ContentType="application/xml"/></Types>')
        z.writestr("_rels/.rels", '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/workbook.xml", wb); z.writestr("xl/_rels/workbook.xml.rels", rels); z.writestr("xl/worksheets/sheet1.xml", sheet)
        for i in range(2, sheets + 1): z.writestr(f"xl/worksheets/sheet{i}.xml", other)
        if not inline: z.writestr("xl/sharedStrings.xml", sst)
        z.writestr("xl/styles.xml", styles)
    return buf.getvalue()


CHAT_ROWS = [["Sender", "Message", "Time"], ["Ann", "Can we meet on Friday?", 45000.5], ["Bob", "Not this week, sorry", 45000.5208333333], ["Ann", "Please, it is important", 45000.5416666667], ["Bob", "I said not this week", 45000.5625]]


# ---- other files --------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def png() -> bytes:
    return b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x01\x00\x00\x00\x01\x00\x08\x06\x00\x00\x00" + garbage(900, seed=5)


def jpeg() -> bytes:
    return b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00" + garbage(900, seed=6)


def gz(text: str = CHAT) -> bytes:
    return gzip.compress(text.encode())


def pe() -> bytes:
    """The start of a Windows program: MZ, a pointer at 0x3c to a PE header, and the PE signature."""
    head = bytearray(b"MZ" + b"\x00" * 0x7e); head[0x3c:0x40] = (0x80).to_bytes(4, "little")
    return bytes(head) + b"PE\x00\x00" + garbage(300, seed=8, fragments=False)


def ole() -> bytes:
    return b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 24 + garbage(1200, seed=7, fragments=False)


def rtf() -> bytes:
    return rb"{\rtf1\ansi\deff0 Sam: Can you cover Saturday?\par Alex: No, sorry.\par Sam: Come on.\par Alex: No.\par}"


def other_zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("ppt/presentation.xml", "<p/>"); z.writestr("notes.txt", CHAT)
    return buf.getvalue()


def utf16_chat(text: str = CHAT, bom: bool = True, big: bool = False) -> bytes:
    data = text.encode("utf-16-be" if big else "utf-16-le")
    return ((b"\xfe\xff" if big else b"\xff\xfe") + data) if bom else data


def csv_chat() -> bytes:
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n"); w.writerow(["Sender", "Message", "Time"])
    for who, msg, t in [("Ann", "Can we meet on Friday?", "2024-03-12 14:05:00"), ("Bob", "Not this week, sorry", "2024-03-12 14:09:00"), ("Ann", "Please, it is important", "2024-03-12 14:15:00")]: w.writerow([who, msg, t])
    return buf.getvalue().encode()


# ---- small files that unpack into far more than they weigh (second wave) --------------------------------------------------------------------------------------------------------------------

def pdf_content_bomb(unpacked_mb: float = 20.0) -> bytes:
    """A PDF of one page whose drawing instructions are a few KB packed and `unpacked_mb` MB unpacked (every instruction is a short piece of text on the page)."""
    import zlib
    unit = b"BT /F1 12 Tf 50 700 Td (Ann: hello there my friend) Tj ET\n"
    comp = zlib.compress(unit * int(unpacked_mb * 1024 * 1024 // len(unit)), 9)
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(comp) + comp + b"\nendstream", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out = bytearray(b"%PDF-1.4\n"); offs = []
    for i, o in enumerate(objs, 1): offs.append(len(out)); out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    x = len(out); out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for o in offs: out += b"%010d 00000 n \n" % o
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)
    return bytes(out)


def docx_bomb(paragraphs: int = 3_600_000) -> bytes:
    """A Word file of a few hundred KB whose document.xml is about 40 bytes for each of `paragraphs` paragraphs once unpacked."""
    buf = io.BytesIO()
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="%s"><w:body>' % W
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("[Content_Types].xml", _CT); z.writestr("_rels/.rels", _RELS)
        z.writestr("word/document.xml", head + "<w:p><w:r><w:t>Ann: hi</w:t></w:r></w:p>" * paragraphs + "</w:body></w:document>")
    return buf.getvalue()


# ---- archives, RTF, web pages and mail (the kinds that were refused before the upload limits were taken away) ---------------------------------------------------------------------------------

import bz2, lzma, tarfile
from email.message import EmailMessage
from email.utils import format_datetime
from datetime import datetime, timezone


def zip_of(files: list[tuple[str, bytes]], level: int = 6) -> bytes:
    """A zip with these files, in this order. A name may hold folders (and ".." or a drive letter: the names are only ever shown, never used as paths)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=level) as z:
        for name, data in files: z.writestr(name, data)
    return buf.getvalue()


def tar_of(files: list[tuple[str, bytes]], mode: str = "w") -> bytes:
    """A tar file (mode "w"), or a tar.gz ("w:gz"), tar.bz2 ("w:bz2") or tar.xz ("w:xz")."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode=mode) as t:
        for name, data in files:
            info = tarfile.TarInfo(name); info.size = len(data); t.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def bz(text: str = CHAT) -> bytes:
    return bz2.compress(text.encode())


def xz(text: str = CHAT) -> bytes:
    return lzma.compress(text.encode())


def nested_zip(depth: int, inner: bytes | None = None) -> bytes:
    """A zip inside a zip ... `depth` levels deep, with a chat at the bottom."""
    data = inner if inner is not None else CHAT.encode()
    for i in range(depth): data = zip_of([(f"level{depth - i}.zip" if i else "_chat.txt", data)])
    return data


def zero_zip(megabytes: int, name: str = "chat.txt") -> bytes:
    """A zip of a few KB whose one file is `megabytes` MB of text once unpacked (a "zip bomb" when it is far more than the memory can take)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        with z.open(name, "w", force_zip64=True) as f:
            line = b"Ann: hello there my friend, how are you today?\n"
            block = (line * ((1 << 20) // len(line) + 1))[:1 << 20]
            for _ in range(megabytes): f.write(block)
    return buf.getvalue()


def rtf_chat(lines: list[str] | None = None, codepage: int = 1252) -> bytes:
    """A chat saved as RTF (Word, WordPad, TextEdit): a header with a font table and a colour table, then one paragraph per line. Letters outside ASCII are written the way the programs do (\\'e9 or \\u233?)."""
    def esc(t: str) -> str:
        out = []
        for ch in t:
            if ch in "\\{}": out.append("\\" + ch)
            elif ord(ch) < 128: out.append(ch)
            else:
                try: out.append("\\'%02x" % ch.encode(f"cp{codepage}")[0])
                except (UnicodeEncodeError, LookupError):
                    units = ch.encode("utf-16-le"); out.append("".join("\\u%d?" % (lambda u: u - 65536 if u > 32767 else u)(int.from_bytes(units[i:i + 2], "little")) for i in range(0, len(units), 2)))          # a letter outside the first 65,536 (an emoji) is written as two halves
        return "".join(out)
    body = "".join("\\pard\\sa200\\sl276\\slmult1\\f0\\fs22 " + esc(l) + "\\par\n" for l in (lines or CHAT_LINES))
    return ("{\\rtf1\\ansi\\ansicpg%d\\deff0\\nouicompat{\\fonttbl{\\f0\\fnil\\fcharset0 Calibri;}}\n{\\colortbl ;\\red0\\green0\\blue255;}\n{\\*\\generator Riched20 10.0.19041}\\viewkind4\\uc1\n" % codepage + body + "}").encode("ascii")


def html_page(body: str, head: str = "") -> bytes:
    return f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><title>Saved chat</title><style>.m {{ color: red }}</style>{head}<script>var x = "Ann: not a message";</script></head>\n<body>{body}</body></html>\n'.encode()


def html_chat(lines: list[str] | None = None) -> bytes:
    """A chat saved as a web page: one <p> per line, a style sheet and a script in the head (which are not words of the chat)."""
    return html_page("".join(f'<p class="m">{escape(l)}</p>\n' for l in (lines or CHAT_LINES)))


def telegram_html(messages: list[tuple[str, str, str]], service: list[str] | None = None) -> bytes:
    """The HTML export of Telegram Desktop (messages.html), written from what that layout is: a page_wrap, a history, <div class="message default clearfix"> with a userpic, a body, the date in the `title` of the
    <div class="pull_right date details"> (day.month.year hour:minute:second UTC+zone), <div class="from_name"> and <div class="text">. A message of the same person right after another is "joined" and has no from_name.
    `messages` is [(who, text, "2024-03-12 14:05:03")]; a text may hold "\\n" (a <br>) and markup characters."""
    out = ['<!DOCTYPE html>\n<html>\n\n<head>\n <meta charset="utf-8"/>\n <title>Exported Data</title>\n <meta content="width=device-width, initial-scale=1.0" name="viewport"/>\n <link href="css/style.css" rel="stylesheet"/>\n <script src="js/script.js" type="text/javascript"></script>\n\n</head>\n\n<body onload="CheckLocation();">\n\n <div class="page_wrap">\n\n  <div class="page_header">\n   <div class="content">\n    <div class="text bold">\n Ann and Bob\n    </div>\n   </div>\n  </div>\n\n  <div class="page_body chat_page">\n   <div class="history">\n\n']
    out.append('    <div class="message service" id="message-1">\n\n     <div class="body details">\n      12 March 2024\n     </div>\n\n    </div>\n\n')
    last = None; n = 0
    for who, text, when in messages:
        n += 1; dt = datetime.strptime(when, "%Y-%m-%d %H:%M:%S"); joined = who == last; last = who
        title = dt.strftime("%d.%m.%Y %H:%M:%S") + " UTC+01:00"
        body = escape(text).replace("\n", "<br>")
        out.append(f'    <div class="message default clearfix{" joined" if joined else ""}" id="message{n}">\n\n' + ('' if joined else f'     <div class="pull_left userpic_wrap">\n\n      <div class="userpic userpic1" style="width: 42px; height: 42px">\n\n       <div class="initials" style="line-height: 42px">\n{escape(who[:1])}\n       </div>\n\n      </div>\n\n     </div>\n\n') +
                   f'     <div class="body">\n\n      <div class="pull_right date details" title="{title}">\n{dt.strftime("%H:%M")}\n      </div>\n\n' + ('' if joined else f'      <div class="from_name">\n{escape(who)}\n      </div>\n\n') +
                   f'      <div class="text">\n{body}\n      </div>\n\n     </div>\n\n    </div>\n\n')
    for note in service or []:
        out.append(f'    <div class="message service" id="message-{n + 1}">\n\n     <div class="body details">\n{escape(note)}\n     </div>\n\n    </div>\n\n')
    out.append('   </div>\n\n  </div>\n\n </div>\n\n</body>\n\n</html>\n')
    return "".join(out).encode()


TELEGRAM_MESSAGES = [("Ann", "Can we meet on Friday?", "2024-03-12 14:05:03"), ("Bob", "Not this week, sorry", "2024-03-12 14:09:10"), ("Ann", "Please, it is important", "2024-03-12 14:15:00"),
                     ("Ann", "I need an answer today\nplease reply", "2024-03-12 14:16:30"), ("Bob", "I said not this week & that is final", "2024-03-12 14:20:41")]


def eml(sender: str = "Ann Lee <ann@example.com>", text: str = "Can we meet on Friday?", when: datetime | None = None, subject: str = "Friday", html: str | None = None, quoted: str = "") -> bytes:
    """One mail as a mail program saves it (.eml): the headers a program writes (Received, Message-ID, MIME-Version ...), a plain part and, when `html` is given, an HTML part too."""
    m = EmailMessage()
    m["Received"] = "from mail.example.com by mx.example.org; Tue, 12 Mar 2024 14:05:00 +0100"; m["Message-ID"] = "<%d@example.com>" % abs(hash((sender, text)) % 10 ** 8)
    m["From"] = sender; m["To"] = "Bob Roe <bob@example.org>"; m["Subject"] = subject; m["Date"] = format_datetime(when or datetime(2024, 3, 12, 14, 5, tzinfo=timezone.utc))
    m.set_content(text + ("\n\n" + quoted if quoted else ""))
    if html: m.add_alternative(html, subtype="html")
    return m.as_bytes()


def mbox(mails: list[bytes]) -> bytes:
    """An mbox file: every mail starts with a "From " line."""
    out = bytearray()
    for i, mail in enumerate(mails):
        out += b"From MAILER-DAEMON Tue Mar 12 14:%02d:00 2024\n" % (i % 60) + mail.replace(b"\r\n", b"\n") + b"\n"
    return bytes(out)


def lock_zip(raw: bytes, names: list[str] | None = None) -> bytes:
    """The same zip with the "locked with a password" bit set on these entries (all of them when `names` is None), in the local header and in the central directory. The data are not really encrypted: a reader
    that did not look at the bit would read them, so this shows that the bit is looked at. (Python's zipfile cannot write a locked file.)"""
    b = bytearray(raw); eocd = raw.rfind(b"PK\x05\x06")
    entries, _size, offset = struct.unpack("<HII", raw[eocd + 10:eocd + 20]); pos = offset
    for _ in range(entries):
        flag = struct.unpack("<H", raw[pos + 8:pos + 10])[0]; name_len, extra_len, comment_len = struct.unpack("<HHH", raw[pos + 28:pos + 34])
        local = struct.unpack("<I", raw[pos + 42:pos + 46])[0]; name = raw[pos + 46:pos + 46 + name_len].decode("utf-8", "replace")
        if names is None or name in names:
            b[pos + 8:pos + 10] = struct.pack("<H", flag | 1); b[local + 6:local + 8] = struct.pack("<H", flag | 1)
        pos += 46 + name_len + extra_len + comment_len
    return bytes(b)


def odf_zip(kind: str = "text", text: bool = True) -> bytes:
    """An OpenDocument file (LibreOffice, OpenOffice): a zip whose first file, `mimetype`, says what it is, then its content. `text=False` is one with no words in it (only a picture, say): the reader says so."""
    buf = io.BytesIO()
    body = "<text:p>Sam: Can you cover Saturday?</text:p>" if text else "<text:p/>"
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mimetype", "application/vnd.oasis.opendocument." + kind, compress_type=zipfile.ZIP_STORED)
        z.writestr("content.xml", '<?xml version="1.0"?><office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"><office:body><office:text>' + body + '</office:text></office:body></office:document-content>')
        z.writestr("META-INF/manifest.xml", "<manifest/>")
    return buf.getvalue()


# ---- databases, 7z, rar, compound files, OpenDocument, PowerPoint, subtitles, saved pages (the kinds that were refused or read wrong until 2026-11-03). Every one is made up here, in memory, with the standard library only. ----------

import json, plistlib, sqlite3, zlib

LINES = [("Ann", "Can we meet on Friday?"), ("Bob", "Not this week, sorry"), ("Ann", "Please, it is important"), ("Bob", "I said not this week"), ("Ann", "You always say that"), ("Bob", "That is not fair")]
APPLE_EPOCH = 978307200
T0 = 1710252300                                  # 2024-03-12 14:05:00 UTC, as the seconds since 1970 that a database holds; the made-up messages are a minute apart


def db_bytes(setup) -> bytes:
    """A SQLite database as bytes, made in memory (never a file): `setup(con)` fills an empty one."""
    con = sqlite3.connect(":memory:"); setup(con); con.commit(); raw = con.serialize(); con.close()
    return raw


def as_wal(raw: bytes) -> bytes:
    """The same database with the two bytes of its header that say "written in WAL mode" (an Apple chat.db always is: its newest rows are in a second file that is not part of this one)."""
    return raw[:18] + b"\x02\x02" + raw[20:]


def apple_chat_db(chats=None, handles=("+48600111222", "ann@example.com"), attributed=False, seconds=False, extras=False) -> bytes:
    """The tables of Apple Messages (chat.db, sms.db) that matter: message, handle, chat, chat_message_join. `chats` is a list of conversations, each a list of (who, text, unix seconds); who is "Me" for a message that
    was sent. Default: one conversation of the six LINES (Bob wrote as "Me"). `attributed`: the words are in `attributedBody` only (what newer systems write). `seconds`: the date is in seconds, not nanoseconds.
    `extras` adds a reaction, a group change and a picture with no words to the first conversation."""
    chats = chats or [[("Me" if w == "Bob" else "them", t, T0 + i * 60) for i, (w, t) in enumerate(LINES)]]
    def setup(con):
        con.executescript("""CREATE TABLE handle (ROWID INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT, service TEXT);
        CREATE TABLE chat (ROWID INTEGER PRIMARY KEY AUTOINCREMENT, guid TEXT, chat_identifier TEXT, display_name TEXT, service_name TEXT);
        CREATE TABLE message (ROWID INTEGER PRIMARY KEY AUTOINCREMENT, guid TEXT, text TEXT, attributedBody BLOB, handle_id INTEGER, date INTEGER, is_from_me INTEGER, service TEXT, cache_has_attachments INTEGER DEFAULT 0, associated_message_type INTEGER DEFAULT 0, item_type INTEGER DEFAULT 0);
        CREATE TABLE chat_message_join (chat_id INTEGER, message_id INTEGER);""")
        for h in handles: con.execute("INSERT INTO handle(id, service) VALUES (?, 'iMessage')", (h,))
        for ci, rows in enumerate(chats, 1):
            con.execute("INSERT INTO chat(guid, chat_identifier, display_name, service_name) VALUES (?, ?, '', 'iMessage')", (f"iMessage;-;{ci}", handles[(ci - 1) % len(handles)]))
            for who, text, ts in rows:
                mine = 1 if who == "Me" else 0; d = (ts - APPLE_EPOCH) * (1 if seconds else 1_000_000_000); body = None
                if attributed:
                    n = len(text.encode()); length = bytes([n]) if n < 0x80 else b"\x81" + n.to_bytes(2, "little")
                    body = (b"\x04\x0bstreamtyped\x81\xe8\x03\x84\x01@\x84\x84\x84\x12NSAttributedString\x00\x84\x84\x08NSObject\x00\x85\x92\x84\x84\x84\x08NSString\x01\x94\x84\x01+" + length + text.encode()
                            + b"\x86\x84\x02iI\x01\x0b\x92\x84\x84\x84\x0cNSDictionary\x00\x94\x84\x01i\x01\x92\x84\x96\x96\x1d__kIMMessagePartAttributeName\x86\x86\x86")
                cur = con.execute("INSERT INTO message(guid, text, attributedBody, handle_id, date, is_from_me, service) VALUES (?,?,?,?,?,?, 'iMessage')", (f"G{ci}-{ts}", None if attributed else text, body, 0 if mine else ((ci - 1) % len(handles)) + 1, d, mine))
                con.execute("INSERT INTO chat_message_join VALUES (?, ?)", (ci, cur.lastrowid))
        if extras:
            last = chats[0][-1][2]
            for kind, assoc, item, text, att in (("reaction", 2000, 0, "Loved \u201cCan we meet on Friday?\u201d", 0), ("group", 0, 1, None, 0), ("picture", 0, 0, "\ufffc", 1)):
                cur = con.execute("INSERT INTO message(guid, text, handle_id, date, is_from_me, service, associated_message_type, item_type, cache_has_attachments) VALUES (?,?,1,?,0,'iMessage',?,?,?)", (f"X-{kind}", text, (last + 30 - APPLE_EPOCH) * 1_000_000_000, assoc, item, att))
                con.execute("INSERT INTO chat_message_join VALUES (1, ?)", (cur.lastrowid,))
    return db_bytes(setup)


def whatsapp_android_db(chats=None, old: bool = False) -> bytes:
    """WhatsApp for Android (msgstore.db): message, jid, chat. `chats` is a list of conversations, each a list of (who, text, unix seconds), who "Me" for a message that was sent. `old`: the older layout, one table
    called `messages` with key_remote_jid, key_from_me and data."""
    chats = chats or [[("Me" if w == "Ann" else "other", t, T0 + i * 60) for i, (w, t) in enumerate(LINES)]]
    def setup(con):
        if old:
            con.execute("CREATE TABLE messages (_id INTEGER PRIMARY KEY AUTOINCREMENT, key_remote_jid TEXT, key_from_me INTEGER, key_id TEXT, data TEXT, timestamp INTEGER, remote_resource TEXT, media_wa_type INTEGER)")
            for ci, rows in enumerate(chats, 1):
                for i, (who, text, ts) in enumerate(rows): con.execute("INSERT INTO messages(key_remote_jid, key_from_me, key_id, data, timestamp, remote_resource, media_wa_type) VALUES (?,?,?,?,?,?,0)", (f"4860011122{ci}@s.whatsapp.net", 1 if who == "Me" else 0, f"K{ci}-{i}", text, ts * 1000, None))
            return
        con.executescript("""CREATE TABLE jid (_id INTEGER PRIMARY KEY AUTOINCREMENT, user TEXT, server TEXT, raw_string TEXT);
        CREATE TABLE chat (_id INTEGER PRIMARY KEY AUTOINCREMENT, jid_row_id INTEGER, subject TEXT);
        CREATE TABLE message (_id INTEGER PRIMARY KEY AUTOINCREMENT, chat_row_id INTEGER, from_me INTEGER, key_id TEXT, sender_jid_row_id INTEGER, timestamp INTEGER, message_type INTEGER, text_data TEXT);""")
        for ci, rows in enumerate(chats, 1):
            con.execute("INSERT INTO jid(user, server, raw_string) VALUES (?, 's.whatsapp.net', ?)", (f"4860011122{ci}", f"4860011122{ci}@s.whatsapp.net"))
            con.execute("INSERT INTO chat(jid_row_id, subject) VALUES (?, NULL)", (ci,))
            for i, (who, text, ts) in enumerate(rows): con.execute("INSERT INTO message(chat_row_id, from_me, key_id, sender_jid_row_id, timestamp, message_type, text_data) VALUES (?,?,?,0,?,?,?)", (ci, 1 if who == "Me" else 0, f"K{ci}-{i}", ts * 1000, 0 if text else 7, text))
    return db_bytes(setup)


def whatsapp_ios_db(chats=None) -> bytes:
    """WhatsApp for iPhone and Mac (ChatStorage.sqlite): ZWAMESSAGE, ZWACHATSESSION, ZWAGROUPMEMBER, with dates in seconds since 2001."""
    chats = chats or [[("Me" if w == "Ann" else "Bob", t, T0 + i * 60) for i, (w, t) in enumerate(LINES)]]
    def setup(con):
        con.executescript("""CREATE TABLE ZWACHATSESSION (Z_PK INTEGER PRIMARY KEY, ZCONTACTJID TEXT, ZPARTNERNAME TEXT);
        CREATE TABLE ZWAGROUPMEMBER (Z_PK INTEGER PRIMARY KEY, ZMEMBERJID TEXT, ZCONTACTNAME TEXT);
        CREATE TABLE ZWAMESSAGE (Z_PK INTEGER PRIMARY KEY, ZCHATSESSION INTEGER, ZISFROMME INTEGER, ZTEXT TEXT, ZMESSAGEDATE REAL, ZFROMJID TEXT, ZMESSAGETYPE INTEGER, ZGROUPMEMBER INTEGER);""")
        for ci, rows in enumerate(chats, 1):
            con.execute("INSERT INTO ZWACHATSESSION VALUES (?, ?, ?)", (ci, f"4860011122{ci}@s.whatsapp.net", "Bob" if ci == 1 else f"Friend {ci}"))
            for i, (who, text, ts) in enumerate(rows): con.execute("INSERT INTO ZWAMESSAGE(ZCHATSESSION, ZISFROMME, ZTEXT, ZMESSAGEDATE, ZFROMJID, ZMESSAGETYPE) VALUES (?,?,?,?,?,0)", (ci, 1 if who == "Me" else 0, text, ts - APPLE_EPOCH, f"4860011122{ci}@s.whatsapp.net"))
    return db_bytes(setup)


def android_sms_db(threads=None) -> bytes:
    """The SMS database of an Android phone: one table `sms` (address, body, date in milliseconds, type 1 came in, 2 went out, thread_id). `threads` is a list of conversations of (address, text, unix seconds, type)."""
    threads = threads or [[("+48600111222", t, T0 + i * 60, 2 if w == "Bob" else 1) for i, (w, t) in enumerate(LINES)]]
    def setup(con):
        con.execute("CREATE TABLE sms (_id INTEGER PRIMARY KEY AUTOINCREMENT, thread_id INTEGER, address TEXT, date INTEGER, body TEXT, type INTEGER, read INTEGER)")
        for ti, rows in enumerate(threads, 1):
            for addr, text, ts, kind in rows: con.execute("INSERT INTO sms(thread_id, address, date, body, type, read) VALUES (?,?,?,?,?,1)", (ti, addr, ts * 1000, text, kind))
    return db_bytes(setup)


def generic_db(table: str = "log", columns=("sender", "message", "sent_at"), epoch: bool = False) -> bytes:
    """A database with one table of who wrote what and when (any names the CSV reader knows). `epoch`: the time is a number of seconds since 1970."""
    def setup(con):
        con.execute(f'CREATE TABLE "{table}" (id INTEGER PRIMARY KEY, "{columns[0]}" TEXT, "{columns[1]}" TEXT, "{columns[2]}" {"INTEGER" if epoch else "TEXT"})')
        for i, (w, t) in enumerate(LINES): con.execute(f'INSERT INTO "{table}"("{columns[0]}", "{columns[1]}", "{columns[2]}") VALUES (?,?,?)', (w, t, T0 + i * 60 if epoch else f"2024-03-12 14:{5 + i:02d}:00"))
    return db_bytes(setup)


# 7z. A solid archive is one folder for all the files; `solid=False` makes one folder for each.

def _num(n: int) -> bytes:
    """A number as 7z writes it: the first byte says how many bytes follow."""
    if n < 0x80: return bytes([n])
    for i in range(1, 9):
        if n < (1 << (7 * (i + 1))): return bytes([(0xFF << (8 - i)) & 0xFF | (n >> (8 * i))]) + (n & ((1 << (8 * i)) - 1)).to_bytes(i, "little")
    return b"\xff" + n.to_bytes(8, "little")


def _7z_pack(data: bytes, method: str) -> tuple[bytes, bytes]:
    """(the packed bytes, the coder record) of one folder. "aes" and "ppmd" are only labels on random bytes: they stand for methods that are not read."""
    import os
    if method == "copy": return data, b"\x01\x00"
    if method == "lzma2": return lzma.compress(data, format=lzma.FORMAT_RAW, filters=[{"id": lzma.FILTER_LZMA2, "dict_size": 2 << 20}]), bytes([0x21]) + b"\x21" + _num(1) + bytes([18])
    if method == "lzma": return (lzma.compress(data, format=lzma.FORMAT_RAW, filters=[{"id": lzma.FILTER_LZMA1, "dict_size": 1 << 20, "lc": 3, "lp": 0, "pb": 2}]), bytes([0x23]) + b"\x03\x01\x01" + _num(5) + bytes([3 + 9 * 2 * 5]) + struct.pack("<I", 1 << 20))
    if method == "bzip2": return bz2.compress(data), bytes([0x03]) + b"\x04\x02\x02"
    if method == "deflate":
        c = zlib.compressobj(9, zlib.DEFLATED, -15); return c.compress(data) + c.flush(), bytes([0x03]) + b"\x04\x01\x08"
    if method == "aes": return os.urandom(max(len(data), 32)), bytes([0x24]) + b"\x06\xf1\x07\x01" + _num(2) + b"\x00\x00"
    if method == "ppmd": return os.urandom(max(len(data), 32)), bytes([0x23]) + b"\x03\x04\x01" + _num(5) + b"\x06\x00\x00\x00\x01"
    raise ValueError(method)


def make_7z(files: list[tuple[str, bytes]], method: str = "lzma2", solid: bool = True, crc: bool = True, packed_header: bool = False, header_method: str = "lzma", bcj: bool = False,
            declare: int | None = None) -> bytes:
    """A 7z archive made in code (standard library only). `files` is [(name, bytes)]; an empty file is an empty file. `method`: copy, lzma2, lzma, bzip2, deflate, aes (locked) or ppmd (not read), or a list of them, one for each folder (with solid=False). `bcj`: the x86
    pre-filter in front of lzma2. `packed_header`: the file list is itself packed (7-Zip does this; `header_method` "aes" makes it a locked one). `declare` says a folder is this big once unpacked, whatever it is
    (for tests of a header that lies)."""
    full = [(n, d) for n, d in files if d]
    groups = [full] if solid and full else [[f] for f in full]
    packed = b""; fold = bytearray(); sizes_all = []; methods = method if isinstance(method, list) else [method] * len(groups)          # (a list: one method for each folder, with solid=False)
    for gi, g in enumerate(groups):
        data = b"".join(d for _n, d in g); method = methods[gi]
        if bcj:
            raw_p = lzma.compress(data, format=lzma.FORMAT_RAW, filters=[{"id": lzma.FILTER_X86}, {"id": lzma.FILTER_LZMA2, "dict_size": 2 << 20}])
            fold += _num(2) + bytes([0x01]) + b"\x04" + bytes([0x21]) + b"\x21" + _num(1) + bytes([18]) + _num(1) + _num(0)             # two coders (x86, lzma2); bind pair: the input of coder 0 comes from the output of coder 1
            unp = [len(data) if declare is None else declare, len(data) if declare is None else declare]
            packed += raw_p; psize = len(raw_p); folder_unpack = unp
        else:
            p, coder = _7z_pack(data, method)
            fold += _num(1) + coder; packed += p; psize = len(p); folder_unpack = [len(data) if declare is None else declare]
        sizes_all.append((psize, folder_unpack, [len(d) for _n, d in g], [zlib.crc32(d) for _n, d in g]))
    h = bytearray(b"\x01")
    if full:
        h += b"\x04"
        h += b"\x06" + _num(0) + _num(len(groups)) + b"\x09" + b"".join(_num(x[0]) for x in sizes_all) + b"\x00"
        h += b"\x07\x0b" + _num(len(groups)) + b"\x00" + bytes(fold) + b"\x0c" + b"".join(_num(n) for x in sizes_all for n in x[1]) + b"\x00"
        h += b"\x08\x0d" + b"".join(_num(len(x[2])) for x in sizes_all)
        if any(len(x[2]) > 1 for x in sizes_all): h += b"\x09" + b"".join(_num(s) for x in sizes_all for s in x[2][:-1])
        if crc: h += b"\x0a\x01" + b"".join(struct.pack("<I", c) for x in sizes_all for c in x[3])
        h += b"\x00\x00"
    h += b"\x05" + _num(len(files))
    empties = [not d for _n, d in files]
    if any(empties):
        bits = bytearray((len(files) + 7) // 8)
        for i, e in enumerate(empties):
            if e: bits[i // 8] |= 0x80 >> (i % 8)
        h += b"\x0e" + _num(len(bits)) + bytes(bits)
        ef = bytearray((sum(empties) + 7) // 8)
        for i in range(sum(empties)): ef[i // 8] |= 0x80 >> (i % 8)
        h += b"\x0f" + _num(len(ef)) + bytes(ef)
    names = b"".join(n.encode("utf-16-le") + b"\0\0" for n, _d in files)
    h += b"\x11" + _num(len(names) + 1) + b"\x00" + names + b"\x00\x00"
    header = bytes(h)
    if packed_header:
        hp, coder = _7z_pack(header, header_method)
        enc = (b"\x17\x06" + _num(len(packed)) + _num(1) + b"\x09" + _num(len(hp)) + b"\x00" + b"\x07\x0b" + _num(1) + b"\x00" + _num(1) + coder + b"\x0c" + _num(len(header)) + b"\x0a\x01" + struct.pack("<I", zlib.crc32(header)) + b"\x00\x00")
        packed += hp; header = enc
    start = struct.pack("<QQI", len(packed), len(header), zlib.crc32(header))
    return b"7z\xbc\xaf\x27\x1c\x00\x04" + struct.pack("<I", zlib.crc32(start)) + start + packed + header


# RAR. Files are STORED (not compressed); no RAR program is needed to make them. `locked` marks the files as locked with a password (the bytes are NOT encrypted: the reader that looks at the mark says "locked").

def rar4(files: list[tuple[str, bytes]], locked: bool = False, header_locked: bool = False) -> bytes:
    out = bytearray(b"Rar!\x1a\x07\x00")
    body = struct.pack("<BHH", 0x73, 0x0080 if header_locked else 0x0000, 13) + b"\x00" * 6
    out += struct.pack("<H", zlib.crc32(body) & 0xFFFF) + body
    if header_locked: out += garbage(200, seed=21, fragments=False); return bytes(out)
    for name, data in files:
        nm = name.encode(); flags = 0x8000 | (0x04 if locked else 0)
        fixed = struct.pack("<BHH", 0x74, flags, 32 + len(nm)) + struct.pack("<IIBIIBBHI", len(data), len(data), 3, zlib.crc32(data) & 0xFFFFFFFF, 0x58000000, 20, 0x30, len(nm), 0o100644) + nm
        out += struct.pack("<H", zlib.crc32(fixed) & 0xFFFF) + fixed + data
    end = struct.pack("<BHH", 0x7B, 0x4000, 7)
    out += struct.pack("<H", zlib.crc32(end) & 0xFFFF) + end
    return bytes(out)


def _vint(n: int) -> bytes:
    o = bytearray()
    while True:
        b = n & 0x7F; n >>= 7; o.append(b | (0x80 if n else 0))
        if not n: return bytes(o)


def rar5(files: list[tuple[str, bytes]], locked: bool = False, locked_names: tuple = (), header_locked: bool = False) -> bytes:
    """A RAR 5 archive. `locked`: every file carries the "file encryption" record (a real one has AES-256 data; here the bytes are plain); `locked_names`: only those files do; `header_locked`: an archive
    encryption header comes first, so nothing after it can be read."""
    out = bytearray(b"Rar!\x1a\x07\x01\x00")
    def block(htype, hflags, fields=b"", data=b"", extra=b""):
        head = _vint(htype) + _vint(hflags) + (_vint(len(extra)) if hflags & 0x01 else b"") + (_vint(len(data)) if hflags & 0x02 else b"") + fields + extra
        hdr = _vint(len(head)) + head
        return struct.pack("<I", zlib.crc32(hdr) & 0xFFFFFFFF) + hdr + data
    out += block(1, 0, _vint(0))
    if header_locked: out += block(4, 0, _vint(0) + _vint(0) + b"\x0f" + b"\x01" * 16 + b"\x02" * 16) + garbage(200, seed=22, fragments=False); return bytes(out)
    for name, data in files:
        nm = name.encode()
        f = _vint(0x04) + _vint(len(data)) + _vint(0o100644) + struct.pack("<I", zlib.crc32(data) & 0xFFFFFFFF) + _vint(0) + _vint(1) + _vint(len(nm)) + nm
        if locked or name in locked_names:
            crypt = _vint(0) + _vint(0) + b"\x0f" + b"\x01" * 16 + b"\x02" * 16
            out += block(2, 0x03, f, data, _vint(1 + len(crypt)) + _vint(0x01) + crypt)
        else: out += block(2, 0x02, f, data)
    out += block(5, 0, _vint(0))
    return bytes(out)


# Compound files (old Word, Excel, PowerPoint, Outlook, locked Office): only the parts' names matter to the reader.

def make_cfb(streams: dict[str, bytes]) -> bytes:
    """A compound file with these streams (name -> bytes). Every stream is kept in whole 512-byte sectors and is at least 4096 bytes long (padded with zeros), so no small-stream area is needed. One FAT sector:
    at most 127 sectors in all."""
    ssz = 512; names = list(streams); NO = 0xFFFFFFFF; END = 0xFFFFFFFE
    dir_secs = (1 + len(names) + 3) // 4
    layout = []; nxt = 1 + dir_secs
    for n in names:
        data = streams[n].ljust(4096, b"\0"); data = data.ljust(-(-len(data) // ssz) * ssz, b"\0"); k = len(data) // ssz
        layout.append((n, data, nxt, k)); nxt += k
    assert nxt <= 128, "fixture too large"
    fat = [NO] * 128; fat[0] = 0xFFFFFFFD
    for i in range(dir_secs): fat[1 + i] = 2 + i if i + 1 < dir_secs else END
    for _n, _d, start, k in layout:
        for j in range(k): fat[start + j] = start + j + 1 if j + 1 < k else END
    def entry(name, typ, left, right, child, start, size):
        nm = name.encode("utf-16-le") + b"\0\0" if name else b""
        return nm.ljust(64, b"\0") + struct.pack("<HBB", len(nm), typ, 1) + struct.pack("<III", left, right, child) + b"\0" * 36 + struct.pack("<IQ", start, size)
    dirs = [entry("Root Entry", 5, NO, NO, 1 if names else NO, END, 0)]
    for i, (n, data, start, k) in enumerate(layout): dirs.append(entry(n, 2, NO, i + 2 if i + 1 < len(names) else NO, NO, start, len(data)))
    while len(dirs) % 4: dirs.append(entry("", 0, NO, NO, NO, 0, 0))
    hdr = bytearray(512); hdr[0:8] = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"; hdr[24:34] = struct.pack("<HHHHH", 0x3E, 3, 0xFFFE, 9, 6)
    hdr[44:76] = struct.pack("<IIIIIIII", 1, 1, 0, 4096, END, 0, END, 0); hdr[76:80] = struct.pack("<I", 0); hdr[80:512] = b"\xff" * 432
    return bytes(hdr) + struct.pack("<128I", *fat) + b"".join(dirs) + b"".join(d for _n, d, _s, _k in layout)


def word_97_like(locked: bool = False) -> bytes:
    """The compound file of an old Word document with nothing readable in it (a program that reads text from it would fail): WordDocument and 1Table streams. `locked` sets the "encrypted" flag of its header."""
    head = bytearray(512); head[0:2] = b"\xec\xa5"; struct.pack_into("<H", head, 10, 0x0100 if locked else 0)
    return make_cfb({"WordDocument": bytes(head), "1Table": garbage(300, seed=31, fragments=False)})


def excel_97_like() -> bytes: return make_cfb({"Workbook": garbage(600, seed=32, fragments=False), "SummaryInformation": garbage(200, seed=33, fragments=False)})
def powerpoint_97_like() -> bytes: return make_cfb({"PowerPoint Document": garbage(600, seed=34, fragments=False), "Current User": garbage(100, seed=35, fragments=False)})
def locked_office_like() -> bytes: return make_cfb({"EncryptionInfo": garbage(200, seed=36, fragments=False), "EncryptedPackage": garbage(900, seed=37, fragments=False)})


def outlook_msg_like() -> bytes:
    return make_cfb({"__properties_version1.0": b"\0" * 32, "__substg1.0_0037001F": "Meet on Friday".encode("utf-16-le"), "__substg1.0_0C1A001F": "Ann Lee".encode("utf-16-le"), "__substg1.0_1000001F": "Can we meet on Friday?".encode("utf-16-le")})


# OpenDocument and PowerPoint

_ODF_NS = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
           'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"')


def _odf(mime: str, body: str, manifest: str = "<manifest/>", doctype: str = "") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mimetype", "application/vnd.oasis.opendocument." + mime, compress_type=zipfile.ZIP_STORED)
        z.writestr("content.xml", f'<?xml version="1.0"?>{doctype}<office:document-content {_ODF_NS}><office:body>{body}</office:body></office:document-content>')
        z.writestr("META-INF/manifest.xml", manifest)
    return buf.getvalue()


def odt(lines=None, raw_body: str | None = None, **kw) -> bytes:
    """A LibreOffice text document: one paragraph for each "Name: text" line, the text in a span (a run of styled words), as LibreOffice writes it. `raw_body` is the XML of the body instead."""
    lines = lines or [f"{w}: {t}" for w, t in LINES]
    body = raw_body if raw_body is not None else "<office:text>" + "".join(f"<text:p>{escape(l.split(': ', 1)[0])}: <text:span>{escape(l.split(': ', 1)[1])}</text:span></text:p>" for l in lines) + "</office:text>"
    return _odf("text", body, **kw)


def ods(rows=None, raw_body: str | None = None, **kw) -> bytes:
    rows = rows or [("Sender", "Message", "Time")] + [(w, t, f"2024-03-12T14:{5 + i:02d}:00") for i, (w, t) in enumerate(LINES)]
    cells = lambda r: "".join(f'<table:table-cell office:value-type="string"><text:p>{escape(str(c))}</text:p></table:table-cell>' for c in r)
    body = raw_body if raw_body is not None else '<office:spreadsheet><table:table table:name="Chat">' + "".join(f"<table:table-row>{cells(r)}</table:table-row>" for r in rows) + "</table:table></office:spreadsheet>"
    return _odf("spreadsheet", body, **kw)


def odp(lines=None, **kw) -> bytes:
    lines = lines or [f"{w}: {t}" for w, t in LINES]
    pages = "".join(f'<draw:page draw:name="p{i}"><draw:frame><draw:text-box><text:p>{escape(l)}</text:p></draw:text-box></draw:frame></draw:page>' for i, l in enumerate(lines))
    return _odf("presentation", f"<office:presentation>{pages}</office:presentation>", **kw)


def pptx(lines=None, order: list[int] | None = None) -> bytes:
    """A PowerPoint file: one slide for each line (the words in a text box). `order` lists the slide numbers in the order of the presentation (default: 1, 2, 3 ...)."""
    lines = lines or [f"{w}: {t}" for w, t in LINES]
    ns = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    order = order or list(range(1, len(lines) + 1))
    pres = f'<?xml version="1.0"?><p:presentation {ns}><p:sldIdLst>' + "".join(f'<p:sldId id="{256 + k}" r:id="rId{k}"/>' for k in order) + "</p:sldIdLst></p:presentation>"
    rels = '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(f'<Relationship Id="rId{k}" Type="x/slide" Target="slides/slide{k}.xml"/>' for k in order) + "</Relationships>"
    files = [("[Content_Types].xml", "<Types/>"), ("ppt/presentation.xml", pres), ("ppt/_rels/presentation.xml.rels", rels)]
    for i, l in enumerate(lines, 1):
        files.append((f"ppt/slides/slide{i}.xml", f'<?xml version="1.0"?><p:sld {ns}><p:cSld><p:spTree><p:sp><p:txBody><a:p><a:r><a:t>{escape(l)}</a:t></a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld></p:sld>'))
    return zip_of(files)


def epub() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", "<container/>")
        z.writestr("OEBPS/chapter1.xhtml", "<html xmlns='http://www.w3.org/1999/xhtml'><body>" + "".join(f"<p>{w}: {t}</p>" for w, t in LINES) + "</body></html>")
    return buf.getvalue()


# JSON Lines, subtitles, saved web pages, one mail of Apple Mail, and sound with no tag in front

def ndjson(lines=None) -> bytes:
    return ("\n".join(json.dumps({"sender": w, "text": t, "timestamp": f"2024-03-12T14:{5 + i:02d}:00Z"}) for i, (w, t) in enumerate(lines or LINES)) + "\n").encode()


def vtt(lines=None) -> bytes:
    """WebVTT with a <v Name> tag in every cue (Teams, Zoom)."""
    out = ["WEBVTT", ""]
    for i, (w, t) in enumerate(lines or LINES): out += [str(i + 1), f"00:{i:02d}:01.000 --> 00:{i:02d}:04.000", f"<v {w}>{t}</v>", ""]
    return "\n".join(out).encode()


def vtt_colon(lines=None) -> bytes:
    out = ["WEBVTT", ""]
    for i, (w, t) in enumerate(lines or LINES): out += [f"00:{i:02d}:01.000 --> 00:{i:02d}:04.000", f"{w}: {t}", ""]
    return "\n".join(out).encode()


def vtt_no_names() -> bytes:
    out = ["WEBVTT", ""]
    for i, (_w, t) in enumerate(LINES): out += [f"00:{i:02d}:01.000 --> 00:{i:02d}:04.000", t, ""]
    return "\n".join(out).encode()


def srt(names: bool = False) -> bytes:
    out = []
    for i, (w, t) in enumerate(LINES): out += [str(i + 1), f"00:{i:02d}:01,000 --> 00:{i:02d}:04,000", f"{w}: {t}" if names else t, ""]
    return "\n".join(out).encode()


def mhtml(lines=None) -> bytes:
    """A page saved as one file by Chrome or Edge: mail-like headers ("From: <Saved by Blink>") and one HTML part."""
    page = "<html><head><title>Chat</title></head><body>" + "".join(f"<p>{escape(l)}</p>" for l in (lines or CHAT_LINES)) + "</body></html>"
    return (f'From: <Saved by Blink>\r\nSnapshot-Content-Location: https://example.com/chat\r\nSubject: Chat\r\nDate: Tue, 12 Mar 2024 14:05:00 -0000\r\nMIME-Version: 1.0\r\n'
            f'Content-Type: multipart/related; type="text/html"; boundary="----MultipartBoundary--abc----"\r\n\r\n------MultipartBoundary--abc----\r\nContent-Type: text/html\r\n'
            f'Content-ID: <frame-1@mhtml.blink>\r\nContent-Transfer-Encoding: 8bit\r\nContent-Location: https://example.com/chat\r\n\r\n{page}\r\n------MultipartBoundary--abc------\r\n').encode()


def webarchive(lines=None) -> bytes:
    """A page saved by Safari: a binary property list with the HTML as the data of WebMainResource."""
    page = ("<html><head><title>Chat</title></head><body>" + "".join(f"<p>{escape(l)}</p>" for l in (lines or CHAT_LINES)) + "</body></html>").encode()
    return plistlib.dumps({"WebMainResource": {"WebResourceData": page, "WebResourceMIMEType": "text/html", "WebResourceTextEncodingName": "UTF-8", "WebResourceURL": "https://example.com/chat"}, "WebSubresources": []}, fmt=plistlib.FMT_BINARY)


def emlx(text: str = "Can we meet on Friday?") -> bytes:
    """One mail as Apple Mail keeps it: a line with the length of the mail, the mail, and a property list of flags."""
    mail = eml(text=text)
    return str(len(mail)).encode() + b"\n" + mail + b'<?xml version="1.0" encoding="UTF-8"?>\n<plist version="1.0"><dict><key>flags</key><integer>8590195713</integer></dict></plist>\n'


def mp3_no_tag(frames: int = 3) -> bytes:
    """MPEG audio (layer III, 128 kbit/s, 44.1 kHz: frames of 417 bytes) with no ID3 tag in front."""
    return b"".join(b"\xff\xfb\x90\x64" + b"\x00" * 413 for _ in range(frames))


def aac_adts(frames: int = 3) -> bytes:
    """AAC in ADTS frames of 200 bytes."""
    return b"".join(bytes([0xFF, 0xF1, 0x50, 0x80, 25, 0x1F, 0xFC]) + b"\x00" * 193 for _ in range(frames))


def wma() -> bytes: return bytes.fromhex("3026B2758E66CF11A6D900AA0062CE6C") + garbage(600, seed=4, fragments=False)
def midi() -> bytes: return b"MThd\x00\x00\x00\x06\x00\x01\x00\x02\x01\xe0" + garbage(200, seed=4, fragments=False)
