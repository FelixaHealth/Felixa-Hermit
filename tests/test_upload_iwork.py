"""Apple Pages, Numbers and Keynote files are read now (iwork.py); the files are built here byte by byte, from the published description of the format (not from a real Pages file)."""
from __future__ import annotations
import gzip, io, zipfile

import pytest

import filefixtures as F
from ptb_app import file_messages as M, filetypes, iwork, parsing
from ptb_app.filetypes import NotATextFile


def var(n: int) -> bytes:
    out = bytearray()
    while True:
        b = n & 0x7F; n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n: return bytes(out)


def field(num: int, wt: int, v) -> bytes:
    return var(num << 3 | wt) + (var(v) if wt == 0 else var(len(v)) + v)


def literal_block(data: bytes) -> bytes:                       # a Snappy block made of one literal
    ln = len(data) - 1
    head = bytes([ln << 2]) if ln < 60 else bytes([60 << 2, ln]) if ln < 256 else bytes([61 << 2]) + ln.to_bytes(2, "little")
    return var(len(data)) + head + data


def message(typ: int, payload: bytes, ident: int = 1) -> bytes:
    info = field(1, 0, ident) + field(2, 2, field(1, 0, typ) + field(3, 0, len(payload)))
    return var(len(info)) + info + payload


def iwa(*messages: bytes) -> bytes:
    block = literal_block(b"".join(messages)); return b"\0" + len(block).to_bytes(3, "little") + block


def storage(*lines: str) -> bytes: return b"".join(field(3, 2, l.encode()) for l in lines)
def strings(*cells: str) -> bytes: return b"".join(field(3, 2, field(1, 0, i) + field(3, 2, c.encode())) for i, c in enumerate(cells))


def pages(lines) -> bytes:
    return F.zip_of([("Index/Document.iwa", iwa(message(2001, storage(*lines)))), ("Metadata/Properties.plist", b"x")])


def test_a_pages_file_gives_the_text_of_its_body():
    ex = filetypes.read(pages(["Ann: did you send it?", "Ben: not yet sorry", "Ann: ok"]))
    assert ex.kind == "iwork" and ex.text.splitlines() == ["Ann: did you send it?", "Ben: not yet sorry", "Ann: ok"]


def test_a_chat_in_a_pages_file_is_a_chat():
    p = parsing.parse(pages([f"{w}: {t}" for w, t in F.LINES]), "chat.pages")
    assert len(p.messages) == len(F.LINES) and {m["who"] for m in p.messages} >= {F.LINES[0][0]}


def test_a_numbers_file_gives_the_text_cells_of_its_tables_and_a_keynote_gives_its_text_boxes():
    raw = F.zip_of([("Index/Tables/DataList-1.iwa", iwa(message(6005, strings("Sender", "Message", "Ann", "hello there")))), ("Index/Slide.iwa", iwa(message(2001, storage("Ann: are you coming?"))))])
    t = filetypes.read(raw).text; assert "hello there" in t and "Sender" in t and "are you coming" in t


def test_snappy_copies_and_long_literals_are_followed():
    text = b"abcdefgh" * 3 + b"0123456789" * 20
    block = var(len(text)) + bytes([(8 - 1) << 2]) + b"abcdefgh" + bytes([((16 - 1) << 2) | 2]) + (8).to_bytes(2, "little") + bytes([61 << 2]) + (len(b"0123456789" * 20) - 1).to_bytes(2, "little") + b"0123456789" * 20
    assert iwork.snappy(block, 1 << 20) == text
    with pytest.raises(filetypes.Unreadable): iwork.snappy(var(10) + bytes([3 << 2 | 1, 0]), 1 << 20)            # a copy from before the start


def test_the_old_kind_of_file_is_read_through_its_index_xml():
    xml = b'<?xml version="1.0"?><sl:document xmlns:sl="s" xmlns:sf="f"><sf:p>Ann: hello <sf:span>there</sf:span></sf:p><sf:p>Ben: hi</sf:p></sl:document>'
    for name, data in (("index.xml", xml), ("index.xml.gz", gzip.compress(xml))):
        assert filetypes.read(F.zip_of([(name, data), ("QuickLook/Thumbnail.jpg", b"x")])).text == "Ann: hello there\nBen: hi"
    with pytest.raises(filetypes.Unreadable): filetypes.read(F.zip_of([("index.xml", b'<!DOCTYPE x [<!ENTITY a "aa">]><x><p>&a;</p></x>')]))


def test_the_files_of_2013_to_2016_keep_their_parts_in_index_zip():
    inner = F.zip_of([("Index/Document.iwa", iwa(message(2001, storage("Ann: from the inner zip"))))])
    ex = filetypes.read(F.zip_of([("Index.zip", inner), ("Metadata/Properties.plist", b"x")])); assert ex.text == "Ann: from the inner zip"


def test_damaged_or_wordless_files_keep_the_way_out():
    for raw in (F.zip_of([("Index/Document.iwa", b"\0\xff\xff\xffxx")]), F.zip_of([("Index/Document.iwa", iwa(message(2001, storage("12 34 56"))))]), F.zip_of([("Index.zip", F.garbage(300)), ("Metadata/Properties.plist", b"x")])):
        with pytest.raises(NotATextFile) as e: filetypes.read(raw)
        assert str(e.value) == M.IS_IWORK or filetypes.sniff(raw) != "iwork"
