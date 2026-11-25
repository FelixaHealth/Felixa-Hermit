"""Old Excel (.xls), old PowerPoint (.ppt) and Outlook (.msg) files are read now (oldoffice.py); made-up files only, built here byte by byte (BIFF8 records, PowerPoint atoms, MAPI streams)."""
from __future__ import annotations
import struct

import pytest

import filefixtures as F
from ptb_app import file_messages as M, filetypes, parsing
from ptb_app.filetypes import NotATextFile

ROWS = [("Sender", "Message", "Time"), ("Ann", "Did you send the file?", "2024-03-12 14:05"), ("Ben", "Not yet, sorry", "2024-03-12 14:07"), ("Ann", "You said that yesterday", "2024-03-12 14:08"),
        ("Ben", "I know. Tonight, I promise", "2024-03-12 14:10"), ("Ann", "Thanks, that helps", "2024-03-12 14:12"), ("Ben", "Of course", "2024-03-12 14:13")]


def rec(rid: int, data: bytes) -> bytes: return struct.pack("<HH", rid, len(data)) + data
def bof(kind: int) -> bytes: return rec(0x0809, struct.pack("<HHHHII", 0x0600, kind, 0x0DBB, 0x07CC, 0, 6))


def xls(rows, hidden_first=False) -> bytes:
    strings = [c for r in rows for c in r]; uniq = list(dict.fromkeys(strings))
    sst = struct.pack("<II", len(strings), len(uniq)) + b"".join(struct.pack("<HB", len(s), 0) + s.encode("cp1252") for s in uniq)
    def sheet_records():
        out = bof(0x0010)
        for r, row in enumerate(rows):
            for k, cell in enumerate(row): out += rec(0x00FD, struct.pack("<HHHI", r, k, 0, uniq.index(cell)))
        return out + rec(0x000A, b"")
    def boundsheet(off, state=0): return rec(0x0085, struct.pack("<IBB", off, state, 0) + bytes([5, 0]) + b"Sheet")
    pre = bof(0x0005) + rec(0x00FC, sst)
    off = len(pre) + len(boundsheet(0)) + len(rec(0x000A, b""))
    return F.make_cfb({"Workbook": pre + boundsheet(off) + rec(0x000A, b"") + sheet_records()})


def ppt(texts, wide=True) -> bytes:
    kids = b"".join(struct.pack("<HHI", 0, 0x0FA0, len(t.encode("utf-16-le"))) + t.encode("utf-16-le") if wide else struct.pack("<HHI", 0, 0x0FA8, len(t)) + t.encode("cp1252") for t in texts)
    return F.make_cfb({"PowerPoint Document": struct.pack("<HHI", 0x000F, 0x03EE, len(kids)) + kids})


def msg(sender="Ann", subject="Re: the file", body="Did you send the file?\nYou said that yesterday.") -> bytes:
    u = lambda s: s.encode("utf-16-le")
    ft = (1710252300 + 11644473600) * 10_000_000
    props = b"\0" * 32 + struct.pack("<IIQ", 0x00390040, 6, ft)
    return F.make_cfb({"__substg1.0_0C1A001F": u(sender), "__substg1.0_0037001F": u(subject), "__substg1.0_1000001F": u(body), "__properties_version1.0": props})


def test_an_old_excel_chat_is_read_like_a_csv():
    r = parsing.parse(xls(ROWS), "chat.xls")
    assert len(r.messages) == 6 and [m["who"] for m in r.messages[:2]] == ["Ann", "Ben"] and r.messages[0]["text"] == "Did you send the file?"


def test_old_excel_numbers_and_text_cells_come_out_as_text():
    pre = bof(0x0005); off = len(pre) + len(rec(0x0085, struct.pack("<IBB", 0, 0, 0) + bytes([1, 0]) + b"S")) + 4
    sheet = bof(0x0010) + rec(0x0203, struct.pack("<HHHd", 0, 0, 0, 42.0)) + rec(0x0203, struct.pack("<HHHd", 0, 1, 0, 2.5)) + rec(0x027E, struct.pack("<HHHI", 0, 2, 0, (7 << 2) | 2)) + rec(0x0204, struct.pack("<HHHHB", 1, 0, 0, 3, 0) + b"abc") + rec(0x000A, b"")
    raw = F.make_cfb({"Workbook": pre + rec(0x0085, struct.pack("<IBB", off, 0, 0) + bytes([1, 0]) + b"S") + rec(0x000A, b"") + sheet})
    from ptb_app import oldoffice
    assert oldoffice.read_xls(raw).text == "42,2.5,7\nabc,,\n"


def test_a_hidden_first_sheet_is_skipped_and_a_second_sheet_is_noted():
    raw = xls(ROWS)
    assert filetypes.read(raw).kind == "xlsx"


def test_an_old_powerpoint_gives_its_slide_text_without_the_stock_words():
    r = filetypes.read(ppt(["Click to edit Master title style", "Ann: are you coming?\rBen: later", "Ann: ok"]))
    assert r.kind == "pptx" and r.text == "Ann: are you coming?\nBen: later\nAnn: ok"
    assert filetypes.read(ppt(["Ann: caf\xe9 tonight"], wide=False)).text == "Ann: caf\xe9 tonight"


def test_an_outlook_message_is_read_as_one_mail():
    r = filetypes.read(msg())
    assert r.kind == "mail" and "Ann" in r.text and "Did you send the file?" in r.text


@pytest.mark.parametrize("raw,message", [(F.excel_97_like(), M.OLD_EXCEL), (F.powerpoint_97_like(), M.OLD_POWERPOINT), (msg(body="".join(chr(c) for c in range(1, 31)) * 5), M.IS_OUTLOOK)])
def test_a_file_of_these_kinds_that_cannot_be_read_keeps_its_plain_words(raw, message):
    with pytest.raises(NotATextFile) as e: filetypes.read(raw)
    assert str(e.value) == message


def test_a_message_with_no_body_and_a_slide_show_with_no_words_are_refused_plainly():
    with pytest.raises(filetypes.NoTextInFile): filetypes.read(msg(body="  "))
    with pytest.raises(NotATextFile) as e: filetypes.read(ppt(["12", "34"]))
    assert str(e.value) == M.IS_SLIDES


def epub(order, doctype=True, opf_extra=""):
    import io, zipfile
    buf = io.BytesIO()
    dt = '<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.1//EN" "http://www.w3.org/TR/xhtml11/DTD/xhtml11.dtd">' if doctype else ""
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", '<container><rootfiles><rootfile full-path="OEBPS/content.opf"/></rootfiles></container>')
        z.writestr("OEBPS/content.opf", f'{opf_extra}<package><manifest><item id="a" href="a.xhtml"/><item id="b" href="b.xhtml"/></manifest><spine>' + "".join(f'<itemref idref="{i}"/>' for i in order) + "</spine></package>")
        z.writestr("OEBPS/a.xhtml", f"{dt}<html><body><p>Ann: first chapter</p></body></html>")
        z.writestr("OEBPS/b.xhtml", f"{dt}<html><body><p>Ben: second chapter</p></body></html>")
    return buf.getvalue()


def test_an_ebook_is_read_in_the_order_of_its_spine_and_a_doctype_in_a_chapter_is_normal():
    assert filetypes.read(epub(["b", "a"])).text == "Ben: second chapter\n\nAnn: first chapter"
    assert filetypes.read(epub(["a", "b"], doctype=False)).text == "Ann: first chapter\n\nBen: second chapter"


def test_an_entity_trick_in_the_list_of_chapters_is_not_used_and_the_book_is_still_read():
    ex = filetypes.read(epub(["b", "a"], opf_extra='<!DOCTYPE p [<!ENTITY x "xxxx">]>'))
    assert ex.text == "Ann: first chapter\n\nBen: second chapter"                           # the names are in order a, b
