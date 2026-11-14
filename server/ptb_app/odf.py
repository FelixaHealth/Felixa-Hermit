"""The words of an OpenDocument file (LibreOffice and OpenOffice: .odt text, .ods sheet, .odp slides) and of a PowerPoint file (.pptx). Standard library only (zipfile and xml), in memory, with the same guards as the Word
and Excel readers in filetypes.py (`_member`: the part is held to `xml_cap()`, a DOCTYPE or ENTITY is refused, every read looks at Stop), and never a word of the file in a message or a log.

  .odt, .odp   the paragraphs (text:p and text:h) in order, as lines; a tab, a line break and runs of spaces are kept; footnotes, comments and tracked changes are left out; a table is read like a table in a Word file
  .ods         the FIRST sheet as CSV (the first row is the header the CSV reader looks for); dates are written as the file has them, a time as HH:MM:SS; LibreOffice ends every sheet with a million empty rows that say
               "repeated": empty repeats are ignored and the others are counted against the memory share, so they cost nothing
  .pptx        the paragraphs of every slide, in the order of the slides (not the notes)

A file whose manifest says it is locked is refused with its own words. The file name is never used.
"""
from __future__ import annotations
import csv, io, re, zipfile
from xml.etree import ElementTree as ET

from . import file_messages as M, filetypes, limits, reading
from .filetypes import Extracted, NoTextInFile, NotATextFile, TooBig, Unreadable, _local, _member, _small_xml, _table_lines, chars_cap

BREAK = filetypes.BREAK
OFFICE = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
TEXT = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
TABLE = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
MAX_WIDTH = 16384                                                             # the most columns of a sheet (as in Excel)
SKIP = frozenset(("note", "annotation", "annotation-end", "tracked-changes"))          # footnotes, comments and deleted text: not part of the words
INLINE = frozenset(("span", "a", "ruby", "ruby-base", "meta", "meta-field", "date", "time", "title", "subject", "author-name", "bookmark-ref", "reference-ref", "sequence", "variable-set", "variable-get",
                    "user-field-get", "text-input", "expression"))            # elements inside a paragraph whose text is part of it


def is_locked(zf: zipfile.ZipFile) -> bool:
    """Does the manifest list encrypted parts? (Only its first 2 MB are looked at.)"""
    try: info = zf.getinfo("META-INF/manifest.xml")
    except KeyError: return False
    with zf.open(info) as f: return b"encryption-data" in f.read(2_000_000)


def _p_text(el: ET.Element) -> str:
    """The text of a paragraph: the words, `text:s` as spaces, `text:tab` as a tab, `text:line-break` as BREAK. Elements that hold a text box or a note are left out (a text box is read as paragraphs of its own)."""
    parts = [el.text or ""]
    for ch in el:
        n = _local(ch.tag)
        if n == "s":
            try: parts.append(" " * min(int(ch.get(TEXT + "c", "1")), 1000))
            except ValueError: parts.append(" ")
        elif n == "tab": parts.append("\t")
        elif n == "line-break": parts.append(BREAK)
        elif n in INLINE: parts.append(_p_text(ch))
        parts.append(ch.tail or "")
    return "".join(parts)


def _time_value(v: str) -> str:
    """office:time-value "PT14H05M00S" as 14:05:00."""
    m = re.fullmatch(r"P?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?", v or "")
    if not m or not any(m.groups()): return v or ""
    return f"{int(m[1] or 0):02d}:{int(m[2] or 0):02d}:{int(float(m[3] or 0)):02d}"


def _cell_value(el: ET.Element, paras: list[str]) -> str:
    vt = el.get(OFFICE + "value-type")
    if vt in ("float", "percentage", "currency") and el.get(OFFICE + "value") is not None: return el.get(OFFICE + "value") or ""
    if vt == "date" and el.get(OFFICE + "date-value"): return el.get(OFFICE + "date-value") or ""
    if vt == "time" and el.get(OFFICE + "time-value"): return _time_value(el.get(OFFICE + "time-value") or "")
    if vt == "boolean" and el.get(OFFICE + "boolean-value"): return "TRUE" if el.get(OFFICE + "boolean-value") == "true" else "FALSE"
    text = "\n".join(p.strip() for p in paras if p.strip())
    return text or el.get(OFFICE + "string-value") or ""


REPEAT_ROWS = 10_000                              # one row of words is taken at most this many times in a row (the latest 20,000 messages are analysed)


def _rep(el: ET.Element, attr: str) -> int:
    try: return max(1, int(el.get(TABLE + attr, "1") or 1))
    except ValueError: return 1


def odf_content(zf: zipfile.ZipFile, kind: str):
    """(lines, rows, sheets, cut): the paragraphs of a text or slides (a table in them is read like a table in a Word file); for a sheet the rows of its FIRST table and how many tables it has; and whether it was
    cut because it is more than the memory holds. The tree is not kept (each paragraph and row is let go of when it is read), so a big file costs little memory."""
    out: list[str] = []; rows: list[list[str]] = []; stack: list[ET.Element] = []; skip = tables = events = size = sheets = 0; cap = chars_cap(); cut = False; sheet = kind == "spreadsheet"
    row: list[str] | None = None; cell: list[str] | None = None; gap = 0; tab_rows: list[list[str]] = []; first_done = False
    try:
        for ev, el in ET.iterparse(_member(zf, "content.xml"), events=("start", "end")):
            events += 1
            if not events & 0x7FFF: reading.check(); reading.report(f"Reading the LibreOffice file: {len(out) + len(rows):,} lines so far.")
            n = _local(el.tag); mine = el.tag.startswith((TEXT, TABLE, OFFICE))
            if ev == "start":
                stack.append(el)
                if first_done:
                    if n == "table" and el.tag.startswith(TABLE) and len(stack) > 1 and _local(stack[-2].tag) == "spreadsheet": sheets += 1          # (the sheets after the first are only counted)
                elif n in SKIP and mine: skip += 1
                elif skip: pass
                elif n == "table" and el.tag.startswith(TABLE):
                    tables += 1
                    if tables == 1: tab_rows = []; sheets = 1
                elif tables == 1 and el.tag.startswith(TABLE) and n == "table-row": row = []; gap = 0
                elif tables == 1 and el.tag.startswith(TABLE) and n in ("table-cell", "covered-table-cell"): cell = []
                continue
            stack.pop()
            if first_done: el.clear(); continue
            if skip:
                if n in SKIP and mine:
                    skip -= 1; el.text = None; del el[:]                                              # (not `clear`: that would drop the words after the note, which are its tail)
                continue
            if n in ("p", "h") and el.tag.startswith(TEXT):
                text = _p_text(el)
                if cell is not None: cell.append(text)
                elif tables == 0: out.append(text); size += len(text) + 1
            elif tables == 1 and row is not None and el.tag.startswith(TABLE) and n in ("table-cell", "covered-table-cell") and cell is not None:
                val = _cell_value(el, cell) if n == "table-cell" else ""; cell = None; rep = _rep(el, "number-columns-repeated")
                if val and len(row) + gap < MAX_WIDTH:
                    row.extend([""] * gap); gap = 0; row.extend([val] * min(rep, MAX_WIDTH - len(row)))
                elif not val: gap += rep                                                          # empty cells are counted, and added only when a cell with words follows (every row ends in "16383 empty cells")
                el.clear()
            elif tables == 1 and row is not None and el.tag.startswith(TABLE) and n == "table-row":
                if row:
                    rep = min(_rep(el, "number-rows-repeated"), REPEAT_ROWS, max(1, limits.rows() - len(tab_rows))); each = sum(len(c) + 1 for c in row) or 1          # (a few bytes can say "this row, a hundred million times": identical rows beyond what is analysed add nothing)
                    if size + each * rep > cap: rep = max(1, (cap - size) // each + 1); cut = True               # (a row that says "repeated a hundred million times" is taken as often as the memory allows, not made)
                    size += each * rep; tab_rows.extend([row] * rep)
                row = None; el.clear()
            elif n == "table" and el.tag.startswith(TABLE) and tables:
                tables -= 1
                if tables == 0:
                    if sheet: rows = tab_rows; first_done = True
                    else:
                        for l in _table_lines(tab_rows): out.append(l); size += len(l) + 1
                    tab_rows = []
            if n in ("p", "h") and mine and stack and stack[-1] is not None: stack[-1].remove(el)          # (the tree is not kept: memory stays small for a big file)
            if size > cap: cut = True; break
    except (TooBig, ET.ParseError):
        if not first_done: raise                                                                  # (what comes after the first sheet of a sheet does not matter: it was read whole)
    if sheet and not first_done and tab_rows: rows = tab_rows
    return out, rows, sheets, cut


def read_odf(raw: bytes) -> Extracted:
    """The words of an OpenDocument file. Raises Unreadable (broken, locked) or NoTextInFile."""
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        if is_locked(zf): raise Unreadable(M.ODF_LOCKED)
        try: mime = zf.read("mimetype")[:100].decode("ascii", "replace")
        except KeyError: raise Unreadable(M.ODF_BROKEN) from None
        kind = mime.rpartition(".")[2].strip()
        if "content.xml" not in zf.namelist(): raise Unreadable(M.ODF_BROKEN)
        try: lines, rows, tables, cut = odf_content(zf, "spreadsheet" if kind.startswith("spreadsheet") else "text")
        except ET.ParseError: raise Unreadable(M.ODF_BROKEN) from None
    warns = []
    if kind.startswith("spreadsheet"):
        rows = [r for r in rows if any(r)]
        if not rows: raise NoTextInFile(M.NO_TEXT_OPEN_DOC)
        width = max(len(r) for r in rows); buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n")
        for r in rows: w.writerow(r + [""] * (width - len(r)))
        if tables > 1: warns.append(M.sheet_note(tables))
        if cut: warns.append(M.cut_note())
        return Extracted(buf.getvalue(), "odf", warns)
    text = "\n".join(lines)
    if not any(c.isalpha() for c in text): raise NoTextInFile(M.NO_TEXT_OPEN_DOC)
    if cut: warns.append(M.cut_note())
    return Extracted(text, "odf", warns)


# ---- PowerPoint -----------------------------------------------------------------------------------------------------------------------------------------------------------------

def _slide_names(zf: zipfile.ZipFile) -> list[str]:
    """The slides in the order of the presentation (its list of slides and their relations); the numbers in the file names when that cannot be read."""
    names = [n for n in zf.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]
    try:
        pres = _small_xml(zf, "ppt/presentation.xml"); rels = _small_xml(zf, "ppt/_rels/presentation.xml.rels")
        if pres is not None and rels is not None:
            target = {el.get("Id"): el.get("Target") for el in rels if el.get("Id")}; order = []
            for el in pres.iter():
                if _local(el.tag) == "sldId":
                    t = target.get(next((v for k, v in el.attrib.items() if k.endswith("}id")), None))          # (r:id, not the plain id)
                    if t:
                        p = t.lstrip("/") if t.startswith("/") else "ppt/" + t
                        if p in names and p not in order: order.append(p)
            if order: return order + sorted((n for n in names if n not in order), key=lambda n: int(re.sub(r"\D", "", n)))
    except (ET.ParseError, TooBig, Unreadable): raise
    except Exception: pass
    return sorted(names, key=lambda n: int(re.sub(r"\D", "", n)))


def read_pptx(raw: bytes) -> Extracted:
    """The paragraphs (a:p made of a:t runs) of every slide, in the order of the slides. A presentation with no words is refused as slides always were."""
    out: list[str] = []; size = events = 0; cap = chars_cap(); cut = False
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        for sno, name in enumerate(_slide_names(zf)):
            reading.check(); reading.report(f"Reading slide {sno + 1:,}.")
            para: list[str] = []
            for ev, el in ET.iterparse(_member(zf, name), events=("end",)):
                events += 1
                if not events & 0x7FFF: reading.check()
                n = _local(el.tag)
                if n == "t": para.append(el.text or "")
                elif n == "br": para.append(BREAK)
                elif n == "tab": para.append("\t")
                elif n == "p":
                    text = "".join(para); para = []
                    if text.strip(): out.append(text); size += len(text) + 1
                if n in ("p", "r", "t", "br"): el.clear()
                if size > cap: cut = True; break
            if cut: break
    text = "\n".join(out)
    if not any(c.isalpha() for c in text): raise NotATextFile(M.IS_SLIDES)
    return Extracted(text, "pptx", [M.cut_note()] if cut else [])
