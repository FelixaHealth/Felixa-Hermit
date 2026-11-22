"""Files are told apart by their CONTENT, never by their name. A PDF of page pictures, a picture, a program and random bytes are refused with a plain message (and never come back as a chat made of "people"
with names like binary garbage, which is what the old upload did); a PDF with text, a Word file and a spreadsheet are read; every kind goes through the parser and through the API. All files are made up here."""
import importlib.util, io, logging, re, sys, time, zipfile
import pytest
import filefixtures as F
from ptb_app import file_messages as M, filetypes
from ptb_app.parsing import NoTextInFile, NotATextFile, Unreadable, parse

SECRET = "zebrasecret"                                        # a word that sits inside the made-up files and must never come back in an answer or a log
HAS_PYPDF = importlib.util.find_spec("pypdf") is not None
needs_pypdf = pytest.mark.skipif(not HAS_PYPDF, reason="pypdf is not installed")
CHAT = F.CHAT.replace("Saturday", SECRET)
CHAT_LINES = [l.replace("Saturday", SECRET) for l in F.CHAT_LINES]
PDF_MIME, DOCX_MIME, XLSX_MIME = "application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def numbered(n: int) -> list[str]:
    """n different "Name: text" lines (no line repeats, so the copy-pasted-twice rule never applies)."""
    return [f"{('Sam', 'Alex')[i % 2]}: Message number {i} about our plan for the {i + 3}th of the month" for i in range(n)]


def post(client, raw: bytes, name: str = "chat.txt", mime: str = "text/plain"):
    return client.post("/api/upload", files={"file": (name, raw, mime)})


def speakers(j: dict) -> list[str]:
    return [p["name"] for p in j["participants"]]


# ---- what is it? -------------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("label,raw,kind", [
    ("picture pdf", F.picture_pdf(), "pdf"), ("text pdf", F.text_pdf(), "pdf"), ("pdf after a byte order mark", b"\xef\xbb\xbf" + F.text_pdf(), "pdf"),
    ("docx", F.docx_lines(CHAT_LINES), "docx"), ("xlsx", F.make_xlsx(F.CHAT_ROWS), "xlsx"), ("other zip", F.other_zip(), "pptx"), ("a zip that is cut off", F.docx_lines(CHAT_LINES)[:400], "zip"),
    ("old Word (OLE)", F.ole(), "ole"), ("rtf", F.rtf(), "rtf"), ("png", F.png(), "image"), ("jpeg", F.jpeg(), "image"), ("gif", b"GIF89a" + F.garbage(300), "image"), ("webp", b"RIFF\x24\x00\x00\x00WEBPVP8 " + F.garbage(300), "image"),
    ("gzip", F.gz(), "gzip"), ("7z", b"7z\xbc\xaf\x27\x1c\x00\x04" + F.garbage(300), "7z"), ("a program (ELF)", b"\x7fELF\x02\x01\x01" + F.garbage(300), "program"), ("a program (PE)", F.pe(), "program"),
    ("mp4", b"\x00\x00\x00\x18ftypmp42" + F.garbage(300), "video"),
    ("random bytes", F.garbage(4000), "binary"), ("random bytes, no colons", F.garbage(4000, seed=9, fragments=False), "binary"), ("a few bytes", b"\x00\x01\x02", "binary"), ("only NUL bytes", b"\x00" * 50, "binary"),
    ("text", CHAT.encode(), "text"), ("WhatsApp text", F.WA_CHAT.encode(), "text"), ("utf-8 with a mark", b"\xef\xbb\xbf" + CHAT.encode(), "text"), ("windows-1252", "Ann: café\nBob: ok\n".encode("cp1252"), "text"),
    ("utf-16 with a mark", F.utf16_chat(CHAT), "text"), ("utf-16 big endian with a mark", F.utf16_chat(CHAT, big=True), "text"), ("utf-16 without a mark", F.utf16_chat(CHAT, bom=False), "text"),
    ("utf-16 without a mark, big endian", F.utf16_chat(CHAT, bom=False, big=True), "text"), ("text with NUL padding at the end", CHAT.encode() + b"\x00" * 100, "text"), ("empty", b"", "text"),
])
def test_the_kind_comes_from_the_content(label, raw, kind):
    assert filetypes.sniff(raw) == kind, label


@pytest.mark.parametrize("first", ["BM", "MZ", "ID3", "PK", "GIF", "RIFF", "II", "MM", "OggS", "BZh", "ELF", "Rar", "7z", "fLaC", "wOFF", "bplist"])
def test_a_chat_whose_first_name_looks_like_the_start_of_a_picture_or_a_program_is_still_text(first):
    raw = (f"{first}: Can you send it? It is a long enough line\nSam: yes, I can send it today\n{first}: thanks, see you soon then\n").encode()
    assert filetypes.sniff(raw) == "text" and len(parse(raw, "chat.txt").messages) == 3


def test_pasted_text_is_never_another_kind_of_file():
    assert filetypes.sniff(b"%PDF-1.4 is the first line of a PDF file\nSam: hi\n", pasted=True) == "text"
    assert filetypes.sniff(F.garbage(500), pasted=True) == "binary"


def test_what_counts_as_binary():
    text = ("Sam: hello there\n" * 60).encode()
    assert not filetypes.looks_binary(text + b"\x01" * 5)                                    # a few control characters in a long text: still text
    assert filetypes.looks_binary(text + b"\x01" * 40)                                       # more than 2 percent: not text
    assert not filetypes.looks_binary(text + b"\xef\xbf\xbd" * 5) and filetypes.looks_binary(text + b"\xef\xbf\xbd" * 40)          # the same for U+FFFD
    assert filetypes.looks_binary(b"Sam: hi\x00\nAlex: yes\n")                               # a NUL byte inside the text
    assert filetypes.looks_binary(b"\xff\xfe" + F.garbage(600, fragments=False))             # bytes that only look like UTF-16 (a byte order mark and then noise)
    assert filetypes.looks_binary(("Sam: " + "¥§¦°" * 200).encode("utf-16"))      # UTF-16 that decodes to symbols, not letters


# ---- the parser ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

@needs_pypdf
def test_a_picture_only_pdf_has_no_text():
    for pages in (1, 2, 5):
        with pytest.raises(NoTextInFile) as e: parse(F.picture_pdf(pages), "chat.pdf")
        assert str(e.value) == M.NO_TEXT_PDF == "This PDF is made of pictures of pages, so there is no text for Felixa to read. Save the chat as a text file, or copy and paste the text." and e.value.code == "no_text_in_file"
        assert isinstance(e.value, Unreadable)                                                  # the old `except Unreadable` still catches it


@needs_pypdf
@pytest.mark.parametrize("name", ["Ewa and Ting.csv.pdf", "chat.csv", "chat.txt", "chat", "chat.json", "CHAT.PDF"])
def test_the_name_changes_nothing(name):
    with pytest.raises(NoTextInFile): parse(F.picture_pdf(), name)
    p = parse(F.text_pdf(numbered(8)), name)
    assert len(p.messages) == 8 and p.kind == "pdf"
    assert len(parse("\n".join(numbered(8)).encode(), name).messages) == 8


# (A gzip file and an RTF file used to be in this list: they are opened now, see tests/test_upload_kinds.py. The others are still refused, and each now says what it is: old Word, slides and a program have words of their own.)
@pytest.mark.parametrize("raw,message", [(F.ole(), M.OLD_OFFICE), (F.other_zip(), M.IS_SLIDES), (F.pe(), M.IS_PROGRAM), (F.garbage(4000), M.NOT_A_TEXT_FILE), (F.garbage(30000, seed=3), M.NOT_A_TEXT_FILE), (b"\x00\x01\x02", M.NOT_A_TEXT_FILE),
                                          (b"\x7fELF\x02\x01" + F.garbage(200), M.IS_PROGRAM)])
def test_other_files_are_not_text(raw, message):
    for name in ("chat.txt", "chat.csv", "chat.pdf", "chat"):
        with pytest.raises(NotATextFile) as e: parse(raw, name)
        assert str(e.value) == message and e.value.code == "not_a_text_file" and isinstance(e.value, Unreadable)


@pytest.mark.parametrize("raw", [F.png(), F.jpeg(), b"GIF89a" + F.garbage(300), b"RIFF\x24\x00\x00\x00WEBPVP8 " + F.garbage(300)])
def test_a_picture_is_a_picture_and_can_be_offered_for_reading(raw):
    """A picture is no longer "a program or picture file": it has its own code, and says that the words in it can be read (see tests/test_ocr_api.py for what the page does with that)."""
    for name in ("chat.txt", "chat.csv", "chat.pdf", "photo.png"):
        with pytest.raises(filetypes.IsAPicture) as e: parse(raw, name)
        assert e.value.code == "is_a_picture" and e.value.offer == "ocr" and str(e.value) == M.IS_A_PICTURE and isinstance(e.value, Unreadable) and not isinstance(e.value, NotATextFile)


@needs_pypdf
def test_a_pdf_with_text_is_read_page_by_page_with_its_line_breaks():
    p = parse(F.text_pdf(numbered(96), per_page=40), "chat.pdf")                                # three pages
    assert p.format == "plain" and p.kind == "pdf" and len(p.messages) == 96 and {m["who"] for m in p.messages} == {"Sam", "Alex"} and any(w.startswith("We found no times") for w in p.warnings)
    assert p.messages[0]["text"] == "Message number 0 about our plan for the 3th of the month" and p.messages[95]["who"] == "Alex" and not any("page" in w for w in p.warnings)


@needs_pypdf
def test_a_whatsapp_chat_saved_as_a_pdf():
    p = parse(F.text_pdf(F.WA_LINES), "x.pdf")
    assert p.format == "whatsapp" and len(p.messages) == 6 and p.messages[1]["t"] - p.messages[0]["t"] == 60


@needs_pypdf
def test_pages_that_are_pictures_are_counted_and_said():
    p = parse(F.make_pdf([{"image": True}, {"lines": numbered(8)}, {"image": True}, {"image": True}]), "x.pdf")
    assert len(p.messages) == 8 and "3 of the 4 pages in this PDF are pictures. Felixa cannot read pictures, so messages on those pages are missing." in p.warnings
    one = parse(F.make_pdf([{"image": True}, {"lines": numbered(8)}]), "x.pdf")
    assert "1 of the 2 pages in this PDF is a picture. Felixa cannot read pictures, so messages on that page are missing." in one.warnings


@needs_pypdf
def test_text_pages_that_are_not_a_chat_say_so_and_name_the_pictures():
    prose = ["The committee met on a cold morning to talk about the new budget for the year.", "Several people asked how the money would be spent on the new library and the roads."] * 6
    with pytest.raises(Unreadable) as e: parse(F.make_pdf([{"image": True}, {"image": True}, {"lines": prose}]), "owner.pdf")
    assert e.value.code == "unreadable" and str(e.value).startswith(M.NOT_A_CHAT) and str(e.value).endswith("2 of the 3 pages in this PDF are pictures, and Felixa cannot read pictures.")
    with pytest.raises(Unreadable) as e: parse(F.make_pdf([{"lines": prose}]), "owner.pdf")      # no picture page: only the plain message
    assert str(e.value) == M.NOT_A_CHAT


@needs_pypdf
def test_a_pdf_is_read_to_its_last_page_and_only_text_beyond_the_memory_is_cut_and_said(monkeypatch):
    """There is no page limit and no time limit (the owner's request). What stays is the memory: text past what this computer can hold (`filetypes.chars_cap`, here a pretend share of one character) cuts the pages and says so."""
    monkeypatch.setattr(filetypes, "MAX_TEXT_CHARS", 1)
    p = parse(F.text_pdf(numbered(80), per_page=20), "x.pdf")
    assert p.warnings[0] == "This PDF is long. Felixa read the first 1 of its 4 pages." and len(p.messages) == 20
    monkeypatch.setattr(filetypes, "MAX_TEXT_CHARS", None)
    clock = iter(range(0, 10 ** 9, 100)); monkeypatch.setattr(time, "monotonic", lambda: next(clock))                    # every look at the clock is 100 seconds later: the old limit was 25 seconds in all
    p = parse(F.text_pdf(numbered(80), per_page=20), "x.pdf")
    assert len(p.messages) == 80 and not any("This PDF is long" in w for w in p.warnings)


@needs_pypdf
def test_a_broken_pdf_is_refused_in_plain_words():
    for raw in (b"%PDF-1.4\n" + F.garbage(500), F.text_pdf()[:300]):
        with pytest.raises(Unreadable) as e: parse(raw, "x.pdf")
        assert str(e.value) in (M.PDF_BROKEN, M.NO_TEXT_PDF, M.EMPTY) and SECRET not in str(e.value)


def test_without_pypdf_a_pdf_is_refused_and_nothing_is_guessed(monkeypatch):
    monkeypatch.setitem(sys.modules, "pypdf", None)                                             # as if it was not installed
    for raw in (F.text_pdf(), F.picture_pdf()):
        with pytest.raises(Unreadable) as e: parse(raw, "x.pdf")
        assert e.value.code == "unreadable" and str(e.value) == M.NO_PDF_READER == "Reading PDF files needs the pypdf package. Install it with: pip install pypdf"
    assert len(parse(CHAT.encode(), "x.txt").messages) == 8                                     # nothing else needs it


@needs_pypdf
def test_a_locked_pdf_is_refused():
    import pypdf
    w = pypdf.PdfWriter(); w.append(pypdf.PdfReader(io.BytesIO(F.text_pdf())))
    try: w.encrypt("secretpassword", algorithm="RC4-128")
    except Exception: pytest.skip("this pypdf cannot make a locked file without another library")
    buf = io.BytesIO(); w.write(buf)
    with pytest.raises(Unreadable) as e: parse(buf.getvalue(), "locked.pdf")
    assert str(e.value) in (M.PDF_LOCKED, M.PDF_BROKEN)


# ---- Word ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_word_file_with_one_paragraph_per_line():
    p = parse(F.docx_lines(CHAT_LINES), "chat.docx")
    assert p.format == "plain" and p.kind == "docx" and len(p.messages) == 8 and [m["who"] for m in p.messages[:3]] == ["Sam", "Alex", "Sam"] and p.messages[0]["text"] == f"Can you cover {SECRET}?"


def test_names_on_their_own_lines_with_a_message_on_each_line_below():
    p = parse(F.docx_headers(F.HEADER_BLOCKS), "brian.docx")
    assert p.format == "headers" and len(p.messages) == 9 and {m["who"] for m in p.messages} == {"Maya Stone", "Jonas Weber"}
    assert [m["who"] for m in p.messages] == ["Maya Stone"] * 2 + ["Jonas Weber"] + ["Maya Stone"] * 2 + ["Jonas Weber"] * 2 + ["Maya Stone", "Jonas Weber"]
    assert p.messages[0]["text"] == "Can you send the draft by Wednesday?" and p.messages[1]["text"] == "I need it for the meeting." and all(not m["text"].startswith(("\t", " ")) for m in p.messages)
    same = "".join(f"{w}: {t}\n" for w, ms in F.HEADER_BLOCKS for t in ms)                       # the same chat written as "Name: text" lines gives the same messages
    q = parse(same.encode(), "x.txt")
    assert [(m["who"], m["text"]) for m in q.messages] == [(m["who"], m["text"]) for m in p.messages]


def test_a_line_break_inside_a_paragraph_stays_in_one_message():
    body = F.para("Maya:") + F.para(F.run("first line", tab=True, br_after=True), F.run("second line")) + F.para("Jonas:") + F.para("Fine.", indent_tab=True) + F.para("Maya:") + F.para("Ok.", indent_tab=True)
    p = parse(F.make_docx(body), "x.docx")
    assert [(m["who"], m["text"]) for m in p.messages] == [("Maya", "first line\nsecond line"), ("Jonas", "Fine."), ("Maya", "Ok.")]
    q = parse(F.make_docx(F.para(F.run("Sam: first line", br_after=True), F.run("second line")) + F.para("Alex: Fine.")), "x.docx")     # and as a "Name: text" line
    assert [(m["who"], m["text"]) for m in q.messages] == [("Sam", "first line\nsecond line"), ("Alex", "Fine.")]


def test_word_details_tabs_deleted_text_boxes_links_and_tables():
    tabs = '<w:pPr><w:tabs><w:tab w:val="left" w:pos="720"/></w:tabs></w:pPr>'                    # a tab STOP is not a tab
    deleted = '<w:del w:id="1"><w:r><w:delText>gone</w:delText></w:r></w:del>'
    inserted = '<w:ins w:id="2"><w:r><w:t>added</w:t></w:r></w:ins>'
    link = '<w:hyperlink><w:r><w:t>a link</w:t></w:r></w:hyperlink>'
    field = '<w:r><w:instrText> HYPERLINK "x" </w:instrText></w:r>'
    both = ('<mc:AlternateContent xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"><mc:Choice><w:r><w:txbxContent><w:p><w:r><w:t>box</w:t></w:r></w:p></w:txbxContent></w:r></mc:Choice>'
            '<mc:Fallback><w:r><w:txbxContent><w:p><w:r><w:t>box</w:t></w:r></w:p></w:txbxContent></w:r></mc:Fallback></mc:AlternateContent>')       # Word writes a text box twice
    body = f"<w:p>{tabs}<w:r><w:t>one</w:t></w:r><w:r><w:tab/><w:t>two</w:t></w:r></w:p><w:p>{deleted}{inserted}{link}{field}<w:r><w:noBreakHyphen/><w:t>x</w:t></w:r></w:p><w:p>{both}</w:p>" + F.table([["a", "b"], ["c", "d"]])
    lines, cut = filetypes.docx_lines(io.BytesIO(F.document_xml(body).encode()))
    assert [l for l in lines if l] == ["one\ttwo", "addeda link-x", "box", "a: b", "c: d"] and not cut


def test_a_table_with_who_and_text_columns_is_a_csv_chat():
    body = F.table([["Sender", "Message", "Time"], ["Ann", "Can we meet on Friday?", "2024-03-12 14:05"], ["Bob", "Not this week, sorry", "2024-03-12 14:09"], ["Ann", "Please, it is important", "2024-03-12 14:15"]])
    p = parse(F.make_docx(body), "x.docx")
    assert p.format == "csv" and [(m["who"], m["text"]) for m in p.messages][1] == ("Bob", "Not this week, sorry") and p.messages[1]["t"] - p.messages[0]["t"] == 240


def test_word_files_with_pictures_and_without_text():
    with pytest.raises(NoTextInFile) as e: parse(F.make_docx(F.para("") + F.para("   "), media=4), "x.docx")
    assert str(e.value) == M.NO_TEXT_WORD and e.value.code == "no_text_in_file"
    body = "".join(F.para(l) for l in CHAT_LINES)
    assert "This Word file has 3 pictures. Felixa cannot read pictures, so anything that is only in a picture is missing." in parse(F.make_docx(body, media=3), "x.docx").warnings
    assert parse(F.make_docx(body, media=1), "x.docx").warnings[0].startswith("This Word file has 1 picture. Felixa")


def test_a_word_file_is_refused_when_it_is_damaged_or_too_big_or_has_a_dtd(monkeypatch):
    def with_xml(xml: str) -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z: z.writestr("word/document.xml", xml)
        return buf.getvalue()
    with pytest.raises(Unreadable) as e: parse(with_xml("<w:document xmlns:w='x'><w:body><w:p>"), "x.docx")               # cut off: not well formed
    assert str(e.value) == M.WORD_BROKEN
    bomb = ('<?xml version="1.0"?><!DOCTYPE d [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;&a;">]><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:body><w:p><w:r><w:t>&b;</w:t></w:r></w:p></w:body></w:document>')
    with pytest.raises(Unreadable) as e: parse(with_xml(bomb), "x.docx")
    assert str(e.value) == M.HAS_DTD
    monkeypatch.setattr(filetypes, "MAX_XML_BYTES", 500)                                                          # a pretend memory share of 500 bytes
    with pytest.raises(Unreadable) as e: parse(F.docx_lines(CHAT_LINES), "x.docx")
    assert str(e.value) == M.UNPACKS_TOO_BIG and isinstance(e.value, filetypes.TooBig) and e.value.code == "too_large"          # (the words name the memory; the sentence about a DTD above is HAS_DTD)


def test_word_and_excel_files_are_read_without_python_docx_or_openpyxl(monkeypatch):
    monkeypatch.setitem(sys.modules, "docx", None); monkeypatch.setitem(sys.modules, "openpyxl", None)
    assert len(parse(F.docx_lines(CHAT_LINES), "x.docx").messages) == 8 and len(parse(F.make_xlsx(F.CHAT_ROWS), "x.xlsx").messages) == 4


@pytest.mark.skipif(importlib.util.find_spec("docx") is None, reason="python-docx is not installed")
def test_the_word_reader_agrees_with_python_docx():
    import docx
    raw = F.docx_headers(F.HEADER_BLOCKS)
    theirs = [p.text for p in docx.Document(io.BytesIO(raw)).paragraphs if p.text.strip()]
    ours = [l for l in filetypes.read(raw).text.split("\n") if l.strip()]
    assert theirs == ours


# ---- Excel ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_spreadsheet_is_its_first_sheet_as_csv():
    from datetime import datetime, timezone
    p = parse(F.make_xlsx(F.CHAT_ROWS, date_cols=(2,)), "chat.xlsx")
    assert p.format == "csv" and p.kind == "xlsx" and [(m["who"], m["text"]) for m in p.messages][:2] == [("Ann", "Can we meet on Friday?"), ("Bob", "Not this week, sorry")] and not [w for w in p.warnings if "sheet" in w]
    assert [datetime.fromtimestamp(m["t"], timezone.utc).strftime("%Y-%m-%d %H:%M:%S") for m in p.messages] == ["2023-03-15 12:00:00", "2023-03-15 12:30:00", "2023-03-15 13:00:00", "2023-03-15 13:30:00"]


def test_spreadsheet_details_strings_inline_text_booleans_sparse_cells_and_more_sheets():
    rows = [["Sender", "Message", "Note"], ["Ann", "Hello, \"you\"", True], ["Bob", "", 12.5], [None, "no sender", None], ["Cy", "line one\nline two", None]]
    p = parse(F.make_xlsx(rows, sheets=3, inline=True), "x.xlsx")
    assert [(m["who"], m["text"]) for m in p.messages] == [("Ann", 'Hello, "you"'), ("Cy", "line one\nline two")] and "This spreadsheet has 3 sheets. Felixa read only the first one." in p.warnings
    assert filetypes.read(F.make_xlsx([["a", None, "c"], [1, None, 2.5]])).text == "a,,c\n1,,2.5\n"


def test_a_spreadsheet_with_no_cells_has_no_text():
    with pytest.raises(NoTextInFile) as e: parse(F.make_xlsx([[None, None]]), "x.xlsx")
    assert str(e.value) == M.NO_TEXT_SHEET and e.value.code == "no_text_in_file"


# ---- the API --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

@needs_pypdf
@pytest.mark.parametrize("name", ["Ewa and Ting.csv.pdf", "chat.csv", "chat.txt", "chat", "chat.json"])
def test_the_owners_failure_cannot_happen_a_picture_pdf_is_never_a_chat(client, name):
    """The old upload said 200 with 8 messages from "people" with names like `PYh“¥Ä�ÞOýŠ` for a PDF that is only page pictures, under any of these names."""
    for raw in (F.picture_pdf(), F.picture_pdf(8)):
        r = post(client, raw, name, PDF_MIME)
        assert r.status_code == 422 and r.json() == {"code": "no_text_in_file", "message": "This PDF is made of pictures of pages. Felixa can read the words in them on this computer.", "offer": "ocr"}
        assert "participants" not in r.json() and "upload_id" not in r.json()


@needs_pypdf
def test_without_a_picture_reader_the_old_plain_message_stays_and_there_is_no_offer(client, monkeypatch):
    import ocrfakes
    from ptb_app import ocr
    monkeypatch.setattr(ocr, "reader", ocrfakes.FakeReader(available=False))                   # not a Mac, no developer tools
    r = post(client, F.picture_pdf(), "chat.pdf", PDF_MIME)
    assert r.status_code == 422 and r.json() == {"code": "no_text_in_file", "message": "This PDF is made of pictures of pages, so there is no text for Felixa to read. Save the chat as a text file, or copy and paste the text."}
    r = post(client, F.png(), "shot.png", "image/png")
    assert r.status_code == 422 and r.json()["code"] == "is_a_picture" and "offer" not in r.json() and "cannot be read on this computer" in r.json()["message"]


# (A gzip file and an RTF file used to be here: they are opened now. Old Word, slides and a program have their own plain words; tests/test_upload_kinds.py has every kind.)
@pytest.mark.parametrize("label,raw,message", [("old Word", F.ole(), M.OLD_OFFICE), ("slides", F.other_zip(), M.IS_SLIDES), ("random", F.garbage(4000), M.NOT_A_TEXT_FILE), ("random, long", F.garbage(200000, seed=4), M.NOT_A_TEXT_FILE),
                                               ("nothing but NULs", b"\x00" * 300, M.NOT_A_TEXT_FILE), ("a program", F.pe(), M.IS_PROGRAM)])
def test_other_files_get_a_plain_422(client, label, raw, message):
    assert message.startswith(("This is", "This looks like a program or picture file, not a chat. Use a text, WhatsApp export, CSV, JSON, Word or PDF file with text."))
    for name in ("chat.txt", "chat.csv", "chat.pdf", "photo.png"):
        r = post(client, raw, name, "application/octet-stream")
        assert r.status_code == 422 and r.json() == {"code": "not_a_text_file", "message": message}, label


@pytest.mark.parametrize("label,raw,name", [("png", F.png(), "shot.png"), ("jpeg", F.jpeg(), "photo.jpg"), ("png called a text file", F.png(), "chat.txt"), ("jpeg called a csv", F.jpeg(), "chat.csv")])
def test_a_picture_gets_a_plain_422_with_the_offer_to_read_it(client, label, raw, name):
    """Never garbage: a picture is not read as text. It answers 422 `is_a_picture` and, because this computer can read pictures, `offer: "ocr"`. The page then sends it to POST /api/ocr."""
    r = post(client, raw, name, "application/octet-stream")
    assert r.status_code == 422 and r.json() == {"code": "is_a_picture", "message": M.IS_A_PICTURE, "offer": "ocr"}, label
    assert "participants" not in r.json() and "upload_id" not in r.json()


@needs_pypdf
def test_a_pdf_with_text_goes_through_the_api(client):
    r = post(client, F.text_pdf(CHAT_LINES), "chat.pdf", PDF_MIME); assert r.status_code == 200
    j = r.json(); assert j["format"] == "plain" and j["messages"] == 8 and j["participants"] == [{"name": "Sam", "messages": 4}, {"name": "Alex", "messages": 4}]
    assert j["preview"][0]["text"] == f"Can you cover {SECRET}?"
    j2 = post(client, F.make_pdf([{"image": True}, {"lines": CHAT_LINES}]), "chat.pdf", PDF_MIME).json()
    assert j2["messages"] == 8 and any("1 of the 2 pages in this PDF is a picture" in w for w in j2["warnings"])
    j3 = client.post("/api/analyse", json={"upload_id": j["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced", "engine": {"key": "rules"}, "context": {"key": "general", "areas": []}})
    assert j3.status_code == 200                                                                 # an upload read from a PDF is analysed like any other


def test_word_and_excel_files_go_through_the_api(client):
    j = post(client, F.docx_headers(F.HEADER_BLOCKS), "chat.docx", DOCX_MIME).json()
    assert j["format"] == "headers" and j["messages"] == 9 and sorted(speakers(j)) == ["Jonas Weber", "Maya Stone"] and j["has_times"] is False
    j = post(client, F.make_xlsx(F.CHAT_ROWS, date_cols=(2,)), "chat.xlsx", XLSX_MIME).json()
    assert j["format"] == "csv" and j["messages"] == 4 and j["has_times"] is True and j["first_at"] == "2023-03-15T12:00:00" and j["last_at"] == "2023-03-15T13:30:00"
    r = post(client, F.make_docx(F.para("") + F.para(""), media=2), "shots.docx", DOCX_MIME)
    assert r.status_code == 422 and r.json() == {"code": "no_text_in_file", "message": M.NO_TEXT_WORD}


@pytest.mark.parametrize("label,raw", [("utf-16 with a mark", F.utf16_chat(CHAT)), ("utf-16 big endian", F.utf16_chat(CHAT, big=True)), ("utf-16 without a mark", F.utf16_chat(CHAT, bom=False)),
                                       ("windows-1252", CHAT.replace("Sam", "Sám").encode("cp1252")), ("plain text", CHAT.encode()), ("with NUL padding", CHAT.encode() + b"\x00" * 50)])
def test_normal_chats_still_read(client, label, raw):
    r = post(client, raw, "chat.txt"); assert r.status_code == 200, label
    j = r.json(); assert j["messages"] == 8 and len(j["participants"]) == 2 and j["preview"][0]["text"] == f"Can you cover {SECRET}?"


def test_errors_never_hold_the_file_and_the_log_never_holds_a_byte(client, caplog):
    caplog.set_level(logging.DEBUG)
    for name, raw in [("old Word", F.ole() + SECRET.encode()), ("zip", F.other_zip()), ("docx no text", F.make_docx(F.para(""))), ("png", F.png()), ("random", F.garbage(3000))] + ([("picture pdf", F.picture_pdf())] if HAS_PYPDF else []):
        r = post(client, raw, f"{name}.txt")
        assert r.status_code == 422 and SECRET not in r.text and set(r.json()) <= {"code", "message", "offer"} and {"code", "message"} <= set(r.json())
    assert post(client, CHAT.encode()).status_code == 200 and client.post("/api/upload", data={"text": CHAT}).status_code == 200
    assert post(client, F.docx_lines(CHAT_LINES), "c.docx").status_code == 200
    text = caplog.text
    assert SECRET not in text and "\\x" not in text and "PYh" not in text
    assert "upload refused code=is_a_picture kind=image" in text and "upload refused code=no_text_in_file kind=docx" in text and "upload kind=docx format=plain messages=8" in text


def test_pasted_text_is_read_as_text(client):
    r = client.post("/api/upload", data={"text": CHAT}); assert r.status_code == 200 and r.json()["messages"] == 8
    r = client.post("/api/upload", data={"text": "%PDF-1.4 is how a PDF starts\nSam: hi\nAlex: hello\n"}); assert r.status_code == 200 and r.json()["messages"] == 2


@pytest.mark.parametrize("raw", [b"", b"   \n \n", b"\xef\xbb\xbf"])
def test_an_empty_file_is_said_to_be_empty(client, raw):
    r = post(client, raw, "chat.txt")
    assert r.status_code == 422 and r.json() == {"code": "unreadable", "message": "The file is empty."}


def test_the_words_the_page_can_show_are_plain_and_short():
    jargon = re.compile(r"\b(parse[dr]?|binary|ocr|mime|codec|encoding|unicode|text layer|xml|zip|bytes?|utf|cues?|specs?|hand-?off|candidates?|tiers?|bands?|threshold)\b", re.I)
    msgs = [v for k, v in vars(M).items() if k.isupper() and isinstance(v, str)] + [M.pictures_in_pdf_note(1, 4), M.pictures_in_pdf_note(3, 4), M.pictures_in_pdf_why(1, 4), M.pictures_in_pdf_why(2, 4), M.pictures_in_word_note(1),
                                                                                       M.pictures_in_word_note(5), M.pdf_cut_note(2, 9), M.sheet_note(3), M.cut_note(), M.pictures_in_pdf_offer(1, 4), M.pictures_in_pdf_offer(3, 4)]
    assert len(msgs) >= 22
    for m in msgs:
        assert not jargon.search(m), m
        assert all(len(s.split()) <= 30 for s in re.split(r"(?<=[.!?])\s+", m)), m
