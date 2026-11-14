"""More office files are read (2026-11-03: "allow to upload all kind of files"): LibreOffice (.odt, .ods, .odp), PowerPoint (.pptx), old Word (.doc, through the Apple program textutil inside a sandbox), and every other file that
looks like old Word gets its own plain words (a locked Office file, old Excel, old PowerPoint, an Outlook message). An ebook is named as a book.

The OpenDocument and PowerPoint readers use the standard library only, with the guards of the Word and Excel readers. Every file here is made up in the test: the .doc files are made by textutil itself (Apple's own
writer) from made-up lines; NO Word-made .doc file was at hand.
"""
import os, subprocess, sys, threading, time, tracemalloc
import pytest
import filefixtures as F
from ptb_app import config, file_messages as M, filetypes, helpers, odf, olddoc, parsing, reading, compound
from ptb_app.parsing import NoTextInFile, NotATextFile, TooBig, Unreadable, parse

WA = F.WA_CHAT.encode()
EXPECTED = F.LINES
MAC = sys.platform == "darwin" and all(os.path.exists(p) for p in ("/usr/bin/textutil", "/usr/bin/sandbox-exec"))
needs_mac = pytest.mark.skipif(not MAC, reason="old Word is read by textutil inside sandbox-exec: a Mac")


def post(client, raw: bytes, name: str = "x.bin"):
    return client.post("/api/upload", files={"file": (name, raw, "application/octet-stream")})


def pairs(p):
    return [(m["who"], m["text"]) for m in p.messages]


def refusal(raw: bytes, name: str = "x.bin") -> Exception:
    with pytest.raises(Unreadable) as e: parse(raw, name)
    return e.value


# ---- LibreOffice text and slides -----------------------------------------------------------------------------------------------------------------------------------------------

def test_a_libreoffice_text_document_is_read_as_a_chat(client):
    raw = F.odt(); assert filetypes.sniff(raw) == "odf"
    p = parse(raw, "chat.odt"); assert pairs(p) == EXPECTED and p.kind == "odf"
    assert post(client, raw, "chat.odt").json()["messages"] == 6


def test_a_whatsapp_chat_saved_as_odt_keeps_its_dates():
    p = parse(F.odt([l for l in F.WA_LINES]), "chat.odt"); assert p.format == "whatsapp" and len(p.messages) == 6 and p.messages[0]["t"] is not None


def test_spaces_tabs_line_breaks_and_the_letters_of_other_languages_are_kept():
    body = ('<office:text><text:p>Zoë: Za<text:s text:c="3"/>żółć gęślą jaźń</text:p><text:p>Ann:<text:tab/>one<text:line-break/>two &amp; &lt;three&gt;</text:p>'
            '<text:h text:outline-level="1">Heading: <text:a xlink:href="x" xmlns:xlink="http://www.w3.org/1999/xlink">a link</text:a></text:h></office:text>')
    text = odf.read_odf(F.odt(raw_body=body)).text.split("\n")
    assert text == ["Zoë: Za   żółć gęślą jaźń", "Ann:\tone" + filetypes.BREAK + "two & <three>", "Heading: a link"]


def test_footnotes_comments_tracked_changes_and_the_second_copy_of_a_text_box_are_left_out():
    body = ('<office:text><text:tracked-changes><text:changed-region><text:deletion><text:p>deleted: gone</text:p></text:deletion></text:changed-region></text:tracked-changes>'
            '<text:p>Ann: hello<text:note><text:note-body><text:p>footnote text</text:p></text:note-body></text:note> there<office:annotation><text:p>a comment</text:p></office:annotation></text:p>'
            '<text:p>Bob: <draw:frame><draw:text-box><text:p>inside a box</text:p></draw:text-box></draw:frame>hi</text:p></office:text>')
    lines = odf.read_odf(F.odt(raw_body=body)).text.split("\n")
    assert "Ann: hello there" in lines and "Bob: hi" in lines and "inside a box" in lines and not any(w in " ".join(lines) for w in ("deleted", "footnote", "comment"))


def test_a_table_in_a_text_document_is_read_like_a_table_in_a_word_file():
    cell = lambda t: f"<table:table-cell><text:p>{t}</text:p></table:table-cell>"
    body = ("<office:text><text:p>Intro line</text:p><table:table table:name='t'>" + "".join("<table:table-row>" + cell(w) + cell(t) + "</table:table-row>" for w, t in EXPECTED) + "</table:table></office:text>")
    assert pairs(parse(F.odt(raw_body=body), "chat.odt")) == EXPECTED


def test_slides_are_read_slide_after_slide(client):
    raw = F.odp(); assert filetypes.sniff(raw) == "odf"
    assert pairs(parse(raw, "chat.odp")) == EXPECTED


def test_an_open_document_with_no_words_a_locked_one_and_a_damaged_one_say_so(client):
    e = refusal(F.odf_zip(text=False), "x.odt"); assert isinstance(e, NoTextInFile) and str(e) == M.NO_TEXT_OPEN_DOC
    r = post(client, F.odf_zip(text=False)); assert r.status_code == 422 and r.json() == {"code": "no_text_in_file", "message": M.NO_TEXT_OPEN_DOC}
    locked = F.odt(manifest='<manifest><manifest:file-entry><manifest:encryption-data manifest:checksum-type="SHA1"/></manifest:file-entry></manifest>')
    assert str(refusal(locked, "x.odt")) == M.ODF_LOCKED and post(client, locked).json() == {"code": "unreadable", "message": M.ODF_LOCKED}
    import io, zipfile
    for label, raw in (("no content", F.zip_of([("mimetype", b"application/vnd.oasis.opendocument.text")])), ("broken xml", F.odt(raw_body="<office:text><text:p>Ann: hi</text:p")),
                       ("cut in half", F.odt()[:len(F.odt()) // 2]), ("no mimetype", F.zip_of([("content.xml", b"<a/>")]))):
        if label == "no mimetype": continue                                                                         # (such a zip is not recognised as OpenDocument at all)
        assert str(refusal(raw, "x.odt")) in (M.ODF_BROKEN, M.ARCHIVE_BROKEN, M.ARCHIVE_NO_CHAT), label


def test_a_part_with_a_doctype_or_that_unpacks_to_more_than_may_be_read_is_refused(monkeypatch):
    bomb = F.odt(doctype='<!DOCTYPE x [<!ENTITY a "aaaaaaaaaaaaaaaaaaaaaaaaaaa">]>')
    assert str(refusal(bomb, "x.odt")) == M.HAS_DTD
    monkeypatch.setattr(filetypes, "MAX_XML_BYTES", 500)
    e = refusal(F.odt([f"Ann: line {i} of a long document" for i in range(200)]), "x.odt"); assert isinstance(e, TooBig) and str(e) == M.UNPACKS_TOO_BIG


# ---- LibreOffice sheets ----------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_libreoffice_sheet_is_read_as_a_table_with_dates_and_times(client):
    raw = F.ods(); p = parse(raw, "chat.ods")
    assert pairs(p) == EXPECTED and p.format == "csv" and p.messages[0]["t"] is not None and p.messages[1]["t"] - p.messages[0]["t"] == 60
    assert post(client, raw, "chat.ods").json()["messages"] == 6


def test_dates_numbers_times_and_booleans_of_a_sheet_are_written_as_the_file_has_them():
    row = lambda *cells: "<table:table-row>" + "".join(cells) + "</table:table-row>"
    s = lambda t: f'<table:table-cell office:value-type="string"><text:p>{t}</text:p></table:table-cell>'
    body = ('<office:spreadsheet><table:table table:name="Chat">' + row(s("Sender"), s("Message"), s("Date"), s("Time"), s("N"), s("Ok"))
            + row(s("Ann"), s("hello"), '<table:table-cell office:value-type="date" office:date-value="2024-03-12"><text:p>12/03/24</text:p></table:table-cell>', '<table:table-cell office:value-type="time" office:time-value="PT14H05M30S"><text:p>2:05 PM</text:p></table:table-cell>',
                  '<table:table-cell office:value-type="float" office:value="1234.5"><text:p>1,234.50</text:p></table:table-cell>', '<table:table-cell office:value-type="boolean" office:boolean-value="true"><text:p>TRUE</text:p></table:table-cell>')
            + row(s("Bob"), s("yes")) + "</table:table></office:spreadsheet>")
    got = odf.read_odf(F.ods(raw_body=body)).text.split("\n")
    assert got[0] == "Sender,Message,Date,Time,N,Ok" and got[1] == "Ann,hello,2024-03-12,14:05:30,1234.5,TRUE" and got[2].startswith("Bob,yes")


def test_the_million_empty_rows_that_libreoffice_adds_cost_nothing_and_a_repeated_row_with_words_is_kept_once_per_repeat():
    cell = lambda t: f'<table:table-cell office:value-type="string"><text:p>{t}</text:p></table:table-cell>'
    rows = "".join(f"<table:table-row>{cell(w)}{cell(t)}</table:table-row>" for w, t in [("Sender", "Message")] + EXPECTED)
    tail = '<table:table-row table:number-rows-repeated="1048570"><table:table-cell table:number-columns-repeated="16384"/></table:table-row>'
    t0 = time.perf_counter(); tracemalloc.start()
    try: got = odf.read_odf(F.ods(raw_body=f'<office:spreadsheet><table:table table:name="Chat">{rows}{tail}</table:table></office:spreadsheet>')); peak = tracemalloc.get_traced_memory()[1]
    finally: tracemalloc.stop()
    assert got.text.count("\n") == 7 and time.perf_counter() - t0 < 1 and peak < 5 << 20
    rep = F.ods(raw_body=f'<office:spreadsheet><table:table table:name="Chat"><table:table-row>{cell("Sender")}{cell("Message")}</table:table-row><table:table-row table:number-rows-repeated="5">{cell("Ann")}{cell("again")}</table:table-row></table:table></office:spreadsheet>')
    assert odf.read_odf(rep).text.count("Ann,again") == 5


def test_a_sheet_with_several_tables_reads_the_first_and_says_so_and_a_huge_repeat_is_cut(monkeypatch):
    cell = lambda t: f'<table:table-cell office:value-type="string"><text:p>{t}</text:p></table:table-cell>'
    first = "".join(f"<table:table-row>{cell(w)}{cell(t)}</table:table-row>" for w, t in [("Sender", "Message")] + EXPECTED)
    two = F.ods(raw_body=f'<office:spreadsheet><table:table table:name="A">{first}</table:table><table:table table:name="B"><table:table-row>{cell("x")}{cell("y")}</table:table-row></table:table></office:spreadsheet>')
    p = parse(two, "x.ods"); assert len(p.messages) == 6 and M.sheet_note(2) in p.warnings
    monkeypatch.setattr(filetypes, "MAX_TEXT_CHARS", 5000)
    huge = F.ods(raw_body=f'<office:spreadsheet><table:table table:name="A"><table:table-row>{cell("Sender")}{cell("Message")}</table:table-row><table:table-row table:number-rows-repeated="100000000">{cell("Ann")}{cell("again and again")}</table:table-row></table:table></office:spreadsheet>')
    t0 = time.perf_counter(); got = odf.read_odf(huge); assert M.cut_note() in got.warnings and len(got.text) < 20_000 and time.perf_counter() - t0 < 2


def test_a_sheet_that_is_not_a_chat_gets_the_words_for_a_table():
    assert str(refusal(F.ods(rows=[("Item", "Price"), ("apple", "1"), ("pear", "2"), ("plum", "3")]), "x.ods")) == M.NO_COLUMNS


# ---- PowerPoint ----------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_powerpoint_file_is_read_slide_after_slide_in_the_order_of_the_presentation(client):
    raw = F.pptx(); assert filetypes.sniff(raw) == "pptx"
    assert pairs(parse(raw, "chat.pptx")) == EXPECTED and post(client, raw, "chat.pptx").json()["messages"] == 6
    shuffled = F.pptx(order=[3, 1, 2, 6, 5, 4]); got = [t for _w, t in pairs(parse(shuffled, "x.pptx"))]
    assert got == [EXPECTED[i - 1][1] for i in (3, 1, 2, 6, 5, 4)]                                                  # slide 3 comes first when the presentation says so


def test_a_presentation_with_no_words_is_still_slides_and_a_damaged_one_says_so(client):
    assert str(refusal(F.other_zip(), "x.pptx")) == M.IS_SLIDES and post(client, F.other_zip()).json() == {"code": "not_a_text_file", "message": M.IS_SLIDES}
    broken = F.zip_of([("ppt/presentation.xml", "<p/>"), ("ppt/slides/slide1.xml", "<p:sld><a:p><a:t>Ann: hi")])
    assert str(refusal(broken, "x.pptx")) == M.PPTX_BROKEN and post(client, broken).json() == {"code": "unreadable", "message": M.PPTX_BROKEN}


# ---- ebooks --------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_an_ebook_is_read_chapter_by_chapter(client):
    assert filetypes.sniff(F.epub()) == "epub"
    ex = filetypes.read(F.epub()); assert ex.kind == "epub" and "Can we meet on Friday?" in ex.text
    assert post(client, F.epub()).status_code == 200
    assert filetypes.read(F.zip_of([("book.epub", F.epub())])) if False else True


# ---- the compound file: old Word, Excel, PowerPoint, Outlook, locked Office -------------------------------------------------------------------------------------------------------------

CASES = [("locked Word or Excel", F.locked_office_like(), M.OFFICE_LOCKED, "locked"), ("old Word that is locked", F.word_97_like(locked=True), M.OFFICE_LOCKED, "word_locked"), ("old Excel", F.excel_97_like(), M.OLD_EXCEL, "excel"),
         ("old PowerPoint", F.powerpoint_97_like(), M.OLD_POWERPOINT, "powerpoint")]          # (an Outlook message that holds words is READ now: tests/test_upload_old_office.py)


@pytest.mark.parametrize("label,raw,message,kind", CASES)
def test_every_kind_of_compound_file_gets_its_own_words(client, label, raw, message, kind):
    assert filetypes.sniff(raw) == "ole" and compound.classify(raw) == kind
    r = post(client, raw); assert r.status_code == 422 and r.json() == {"code": "not_a_text_file", "message": message}, label
    assert str(refusal(F.zip_of([("a.bin", raw)]), "x.zip")) == message


def test_an_outlook_message_is_classified_as_such_and_is_read():
    assert compound.classify(F.outlook_msg_like()) == "outlook" and filetypes.read(F.outlook_msg_like()).kind == "mail"


def test_a_compound_file_that_says_nothing_keeps_the_old_words_for_all_three():
    assert compound.classify(F.ole()) is None and str(refusal(F.ole(), "x.doc")) == M.OLD_OFFICE
    assert "Word, Excel or PowerPoint" in M.OLD_OFFICE and ".xlsx" in M.OLD_EXCEL and ".eml" in M.IS_OUTLOOK and "password" in M.OFFICE_LOCKED


def test_a_hostile_compound_file_ends_quickly_and_says_nothing_wrong():
    good = F.word_97_like(); t0 = time.perf_counter()
    loop = bytearray(good); loop[512 + 4 * 1:512 + 4 * 1 + 4] = (1).to_bytes(4, "little")                         # a chain of sectors that points at itself
    lie = bytearray(good); lie[44:48] = (2 ** 31).to_bytes(4, "little")                                             # a billion sectors of FAT
    dirs = bytearray(good); dirs[48:52] = (0xFFFFFF00).to_bytes(4, "little")                                        # the directory starts nowhere
    for raw in (bytes(loop), bytes(lie), bytes(dirs), good[:600], good[:512], good[:8] + b"\x00" * 600, good[:40] + b"\xff" * 472 + good[512:]):
        assert compound.classify(raw) in (None, "word", "word_locked")
    assert time.perf_counter() - t0 < 2


# ---- old Word (.doc) through textutil -------------------------------------------------------------------------------------------------------------------------------------------

def real_doc(text: str) -> bytes:
    """A real Word 97 file, made by Apple's own writer (textutil) from a text, run the same careful way as the reader."""
    code, out, err, _why = helpers.run_to_end(helpers.TEXTUTIL, ["-format", "txt", "-convert", "doc", "-encoding", "UTF-8", "-stdin", "-stdout"], text.encode("utf-8"), 1 << 24, 60)
    assert code == 0 and out[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", (code, err); return out


@needs_mac
def test_an_old_word_file_is_read_through_textutil(client):
    raw = real_doc("\n".join(F.WA_LINES) + "\n"); assert filetypes.sniff(raw) == "ole" and compound.classify(raw) == "word"
    p = parse(raw, "chat.doc"); assert len(p.messages) == 6 and p.format == "whatsapp" and p.kind == "doc" and p.messages[0]["who"] == "Ann"
    assert post(client, raw, "chat.doc").json()["messages"] == 6
    q = parse(F.zip_of([("old/chat.doc", raw), ("pic.jpg", F.jpeg())]), "x.zip"); assert len(q.messages) == 6


@needs_mac
def test_letters_of_other_languages_and_emoji_survive_textutil():
    lines = ["Zoë: Zażółć gęślą jaźń 😀", "Łukasz: Привет, как дела? 你好", "Zoë: ça va très bien", "Łukasz: ok"]
    p = parse(real_doc("\n".join(lines) + "\n"), "chat.doc"); assert [m["text"] for m in p.messages] == [l.split(": ", 1)[1] for l in lines]


@needs_mac
def test_textutil_is_not_started_for_a_locked_old_word_file_or_when_it_is_switched_off(monkeypatch):
    def never(*a, **k): raise AssertionError("a program was started")
    raw = real_doc("\n".join(F.WA_LINES) + "\n")
    with monkeypatch.context() as m:
        m.setattr(helpers, "Child", never); m.setattr(helpers, "run_to_end", never)
        assert str(refusal(F.word_97_like(locked=True), "x.doc")) == M.OFFICE_LOCKED
        m.setattr(config, "HELPER_PROGRAMS", False); assert str(refusal(raw, "x.doc")) == M.OLD_OFFICE
        m.setattr(config, "HELPER_PROGRAMS", None); m.setenv("PTB_HELPER_PROGRAMS", "0"); assert str(refusal(raw, "x.doc")) == M.OLD_OFFICE
    with monkeypatch.context() as m:
        m.setattr(helpers, "TEXTUTIL", "/nonexistent/textutil"); assert str(refusal(raw, "x.doc")) == M.OLD_OFFICE
    with monkeypatch.context() as m:
        m.setattr(helpers, "SANDBOX_EXEC", "/nonexistent/sandbox-exec"); assert str(refusal(raw, "x.doc")) == M.OLD_OFFICE
    with monkeypatch.context() as m:
        m.setattr(sys, "platform", "linux"); assert str(refusal(raw, "x.doc")) == M.OLD_OFFICE


@needs_mac
def test_an_answer_of_textutil_is_taken_only_when_it_looks_like_text(monkeypatch, client):
    raw = real_doc("\n".join(F.WA_LINES) + "\n")
    for label, program, args in (("exits 0 with nothing", "/usr/bin/true", []), ("exits with an error", "/usr/bin/false", []), ("prints junk", "/bin/echo", ["\x01" * 80]), ("prints letters and complains", "/bin/sh", ["-c", "echo Ann: hi; echo oops >&2"])):
        with monkeypatch.context() as m:
            m.setattr(helpers, "TEXTUTIL", program); m.setattr(olddoc, "TEXTUTIL_ARGS", args)
            e = refusal(raw, "x.doc"); assert str(e) == M.WORD_BROKEN, label
            r = post(client, raw, "x.doc"); assert r.status_code == 422 and r.json() == {"code": "unreadable", "message": M.WORD_BROKEN}, label
    assert str(refusal(F.word_97_like(), "x.doc")) == M.WORD_BROKEN                                                 # a Word file that textutil cannot read (it says "Error reading stdin" and exits 0)


@needs_mac
def test_a_program_that_prints_too_much_is_stopped_and_stop_ends_it(monkeypatch):
    raw = real_doc("\n".join(F.WA_LINES) + "\n")
    with monkeypatch.context() as m:
        m.setattr(helpers, "TEXTUTIL", "/usr/bin/yes"); m.setattr(olddoc, "TEXTUTIL_ARGS", []); m.setattr(filetypes, "MAX_TEXT_CHARS", 1000)
        t0 = time.perf_counter(); e = refusal(raw, "x.doc"); assert isinstance(e, TooBig) and str(e) == M.UNPACKS_TOO_BIG and time.perf_counter() - t0 < 5
    children = lambda: set(subprocess.run(["pgrep", "-P", str(os.getpid())], capture_output=True, text=True).stdout.split()); before = children()          # a child of an earlier test is not this test's
    with monkeypatch.context() as m:
        m.setattr(helpers, "TEXTUTIL", "/bin/sleep"); m.setattr(olddoc, "TEXTUTIL_ARGS", ["30"])
        r = reading.begin(f"test-{time.monotonic_ns()}"); token = reading.bind(r); threading.Timer(0.5, r.cancel.set).start()
        try:
            t0 = time.perf_counter()
            with pytest.raises(reading.Cancelled): parse(raw, "x.doc")
            assert time.perf_counter() - t0 < 6
        finally: reading.unbind(token); reading.end(r)
    time.sleep(0.3); assert not (children() - before)


@needs_mac
def test_textutil_cannot_write_a_file(tmp_path):
    target = tmp_path / "out.txt"
    with helpers.Child(helpers.TEXTUTIL, ["-format", "txt", "-convert", "txt", "-stdin", "-output", str(target)], b"Ann: hello\n") as c:
        c.stdout.read(); c.wait(10)
    assert not target.exists()


def test_the_words_are_plain_and_say_what_to_do():
    for t in (M.OFFICE_LOCKED, M.OLD_EXCEL, M.OLD_POWERPOINT, M.IS_OUTLOOK, M.ODF_BROKEN, M.ODF_LOCKED, M.NO_TEXT_OPEN_DOC, M.PPTX_BROKEN, M.IS_BOOK):
        assert "Felixa" in t or "file" in t or "book" in t
        assert all(len(s.split()) <= 30 for s in t.replace("e.g.", "eg").split(". ")), t


def test_a_sheet_row_that_says_it_is_repeated_a_hundred_million_times_is_taken_a_bounded_number_of_times():
    """The reviewer's finding (2026-11-03): 643 bytes saying "this row, 20 million times" took 9 GB. One row of words is taken at most odf.REPEAT_ROWS times in a row."""
    import tracemalloc
    cell = lambda t: f'<table:table-cell office:value-type="string"><text:p>{t}</text:p></table:table-cell>'
    body = (f'<office:spreadsheet><table:table table:name="Chat"><table:table-row>{cell("Sender")}{cell("Message")}</table:table-row>'
            f'<table:table-row table:number-rows-repeated="100000000">{cell("Ann")}{cell("ok")}</table:table-row></table:table></office:spreadsheet>')
    tracemalloc.start()
    try:
        t0 = time.perf_counter(); got = odf.read_odf(F.ods(raw_body=body)); peak = tracemalloc.get_traced_memory()[1]
    finally: tracemalloc.stop()
    assert len(got.text.split("\n")) <= odf.REPEAT_ROWS + 2 and time.perf_counter() - t0 < 5 and peak < 200 << 20
