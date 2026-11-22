"""The upload has no limit on size, count, pages or time (the owner's request of 2026-11-02: "I do not want any limitations related to the upload").

What is checked here, all with made-up files (nothing real, no real model, no network):
  - no fixed number is left that refuses or cuts a file for being big, many, long or slow: the only boundaries are the memory of this computer (`limits.py`) and a cap that the owner sets on purpose (PTB_MAX_UPLOAD_MB);
  - a 30 MB chat, a PDF of more than 3,000 pages, more than 20 pictures, more than 60 pages of pictures, a picture over 25 MB and a voice file over 100 MB are all taken;
  - a file that is too big for the memory is refused with 413 and words that name the memory (never a figure the owner did not choose), also when the request is cut short by the guard of the server;
  - a long reading says how far it is (GET /api/reading/{id}), can be stopped (DELETE) and ends when the page goes away;
  - nothing is written to disk, however big the file is;
  - the guards against hostile files are still there, scaled to the memory.
What the kinds of files do is in tests/test_upload_kinds.py."""
import asyncio, contextvars, http.client, io, json, os, re, socket, subprocess, sys, tempfile, textwrap, threading, time
from pathlib import Path
import pytest
import filefixtures as F
import ocrfakes
from conftest import analyse_body, wait_job
from handoff_fixtures import POSITIVES
from test_ocr_api import PDF, PNG, err as ocr_err, pages_of, pictures, use
from ptb_app import config, file_messages as M, filetypes, limits, main, ocr, ocr_routes, parsing, reading, store, transcribe

MB, GB = 1024 ** 2, 1024 ** 3
PDF_MIME = "application/pdf"
WA = F.WA_CHAT.encode()


def post(client, raw: bytes, name: str = "chat.txt", mime: str = "text/plain", **data):
    return client.post("/api/upload", files={"file": (name, raw, mime)}, data=data)


def lines_of(n: int, who=("Ann", "Ben", "Cy")) -> list[str]:
    """n different WhatsApp-style lines of about 100 characters (no line repeats, so the rule for a copy pasted twice never applies)."""
    return [f"15/03/2024, 14:{i % 60:02d} - {who[i % len(who)]}: message number {i} about the plan for the month, and then some more words" for i in range(n)]


def big_chat(megabytes: float) -> bytes:
    """A WhatsApp-style chat of about this many megabytes (a line is about 101 characters)."""
    return ("\n".join(lines_of(int(megabytes * MB / 100))) + "\n").encode()


def no_digits(text: str) -> bool:
    return not re.search(r"\d", text)


# ---- the memory of this computer is the one boundary ------------------------------------------------------------------------------------------------------------------------------------

def test_the_budgets_are_shares_of_the_memory(monkeypatch):
    if hasattr(os, "sysconf"):
        try: assert limits.physical_memory() == os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
        except ValueError: pass
    for mem, text, media in ((8 * GB, 128 * MB, 1 * GB), (48 * GB, 768 * MB, 6 * GB), (512 * GB, 8 * GB, 64 * GB)):
        monkeypatch.setattr(limits, "physical_memory", lambda mem=mem: mem)
        assert limits.text_budget() == text and limits.media_budget() == media and limits.unpack_total() == 4 * text
        assert limits.page_stream() == max(3 * MB, mem // 8192) and limits.text_chars() == text // 2
        assert limits.lines() == max(limits.MIN_LINES, mem // limits.LINE_COST) and limits.rows() == max(limits.MIN_LINES, mem // limits.ROW_COST)
    assert limits.page_stream() == 512 * GB // 8192 and limits.lines() > 90_000_000                         # the bigger the memory, the more is read (the last computer above: 512 GB)


def test_a_small_or_unknown_computer_still_reads_a_normal_file(monkeypatch):
    monkeypatch.setattr(limits, "physical_memory", lambda: 256 * MB)
    assert limits.text_budget() == limits.MIN_BUDGET == 64 * MB and limits.lines() == limits.MIN_LINES == limits.rows() == 100_000 and limits.page_stream() == limits.MIN_PAGE_STREAM
    def cannot(_name): raise ValueError("unrecognized configuration name")
    monkeypatch.undo(); monkeypatch.setattr(os, "sysconf", cannot)
    assert limits.physical_memory() is None and limits.known_memory() == limits.FALLBACK_MEMORY and limits.text_budget() == max(limits.MIN_BUDGET, limits.FALLBACK_MEMORY // limits.TEXT_SHARE)


@pytest.mark.parametrize("value,expected", [(None, None), ("", None), ("  ", None), ("0", None), ("-5", None), ("abc", None), ("nan", None), ("inf", None), ("10", 10 * MB), ("0.5", MB // 2), (" 4 ", 4 * MB)])
def test_the_only_size_cap_is_the_one_that_is_set_on_purpose(monkeypatch, value, expected):
    monkeypatch.delenv("PTB_MAX_UPLOAD_MB", raising=False)
    if value is not None: monkeypatch.setenv("PTB_MAX_UPLOAD_MB", value)
    assert limits.explicit_cap() == expected
    assert limits.upload_cap() == (min(expected, limits.text_budget()) if expected else limits.text_budget())
    assert (limits.explicit_mb() is None) == (expected is None)


def test_a_cap_bigger_than_the_memory_share_is_not_more_than_the_memory_share(monkeypatch):
    monkeypatch.setattr(limits, "physical_memory", lambda: 8 * GB); monkeypatch.setenv("PTB_MAX_UPLOAD_MB", "100000")
    assert limits.explicit_cap() == 100000 * MB and limits.upload_cap() == 128 * MB
    assert main.too_big_text("/api/upload") == M.TOO_BIG_MEMORY                                         # the memory is what limits here, so the words name the memory, not the figure


def test_no_fixed_number_is_left_that_refuses_a_file_for_its_size_count_pages_or_time():
    assert not hasattr(config, "MAX_UPLOAD_MB") and not hasattr(config, "max_upload_bytes")
    for name in ("MAX_FILES", "MAX_PAGES", "MAX_FILE_BYTES", "MAX_LINES_PER_PAGE", "MAX_LINE_CHARS", "PAGE_SECONDS", "FILE_SECONDS", "TooManyFiles", "M_TOO_MANY_FILES"): assert not hasattr(ocr, name), name
    assert not hasattr(ocr_routes, "BODY_CAP")
    for name in ("MAX_MB", "MAX_SECONDS", "MAX_CHARS", "TooLong"): assert not hasattr(transcribe, name), name
    for name in ("MAX_PDF_PAGES", "PDF_SECONDS", "MAX_SHEET_ROWS"): assert not hasattr(filetypes, name), name
    assert parsing.MAX_LINES is None and parsing.MAX_ROWS is None and filetypes.MAX_XML_BYTES is None and filetypes.MAX_PAGE_STREAM is None and filetypes.MAX_TEXT_CHARS is None
    assert ocr.page_seconds_set() is None


def test_the_options_say_there_is_no_fixed_size_limit(client, monkeypatch):
    monkeypatch.delenv("PTB_MAX_UPLOAD_MB", raising=False)
    o = client.get("/api/options").json()
    assert o["limits"] == {"max_upload_mb": None, "max_messages": 20000, "min_messages": 1, "max_ai_messages": 2000}
    assert o["ocr"] == {"available": True, "ready": True, "languages": ["English", "Polish"], "language_codes": ["en", "pl", "es", "fr", "de", "ru", "uk", "pt", "it"]}          # no max_files, max_pages or max_file_mb
    monkeypatch.setenv("PTB_MAX_UPLOAD_MB", "4"); assert client.get("/api/options").json()["limits"]["max_upload_mb"] == 4
    monkeypatch.setenv("PTB_MAX_UPLOAD_MB", "0.5"); assert client.get("/api/options").json()["limits"]["max_upload_mb"] == 0.5
    monkeypatch.setenv("PTB_MAX_UPLOAD_MB", "0"); assert client.get("/api/options").json()["limits"]["max_upload_mb"] is None


def test_the_answer_about_the_size_of_a_file_says_the_same(monkeypatch):
    from ptb_app import chat_topics
    monkeypatch.delenv("PTB_MAX_UPLOAD_MB", raising=False)
    text = chat_topics.capacity_text()
    assert "There is no fixed limit on the size of a file. Only the memory of this computer decides." in text and "10 MB" not in text and "20,000" in text and "2,000" in text
    monkeypatch.setenv("PTB_MAX_UPLOAD_MB", "4"); assert "A file can be up to 4 MB." in chat_topics.capacity_text()


# ---- a big chat is read in full -----------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_30_megabyte_chat_is_taken_read_in_full_and_the_page_is_told_how_many_messages_it_has(client, monkeypatch):
    def no_file(*a, **k): raise AssertionError("a temporary file was made")
    monkeypatch.setattr(tempfile, "TemporaryFile", no_file); monkeypatch.setattr(tempfile, "NamedTemporaryFile", no_file); monkeypatch.setattr(tempfile.SpooledTemporaryFile, "rollover", no_file)
    raw = big_chat(30); assert len(raw) > 30 * MB
    n = raw.count(b"\n")
    r = post(client, raw); assert r.status_code == 200, r.text[:200]
    j = r.json()
    assert j["messages"] == 20000 and sorted(p["name"] for p in j["participants"]) == ["Ann", "Ben", "Cy"] and j["has_times"] is True
    assert f"The file has {n:,} messages. We kept the latest 20,000." in j["warnings"]
    assert not any("latest part" in w for w in j["warnings"])                                                      # nothing was left unread: the file was read to its first line
    assert j["preview"][0]["n"] == 1 and "message number" in j["preview"][0]["text"]


def test_a_chat_with_more_lines_than_the_old_cap_keeps_its_first_messages_in_the_count(client):
    raw = ("\n".join(lines_of(150_000)) + "\n").encode()                                                         # 150,000 lines: the old cap was 100,000
    j = post(client, raw).json()
    assert j["messages"] == 20000 and "The file has 150,000 messages. We kept the latest 20,000." in j["warnings"]
    up = store.store.upload(j["upload_id"]); assert up["messages"][-1]["text"].startswith("message number 149999")


def test_a_table_and_a_json_list_with_more_rows_than_the_old_cap_are_read_in_full(client):
    rows = [("Ann" if i % 2 else "Ben", f"message {i}", f"2024-03-12 14:{i % 60:02d}:00") for i in range(120_000)]
    table = "Sender,Message,Time\n" + "".join(f"{a},{b},{c}\n" for a, b, c in rows)
    j = post(client, table.encode(), "x.csv").json(); assert j["messages"] == 20000 and "The file has 120,000 messages. We kept the latest 20,000." in j["warnings"] and not any("latest part" in w for w in j["warnings"])
    js = json.dumps([{"sender": a, "text": b, "time": c} for a, b, c in rows])
    j = post(client, js.encode(), "x.json").json(); assert j["messages"] == 20000 and "The file has 120,000 messages. We kept the latest 20,000." in j["warnings"]


def test_the_cut_of_a_file_with_more_lines_than_the_memory_holds_is_still_there_and_is_said(monkeypatch):
    """The memory is the one boundary: on a small computer the same file is read from its end, and the page says so."""
    monkeypatch.setattr(limits, "physical_memory", lambda: 256 * MB)
    p = parsing.parse(("\n".join(lines_of(150_000)) + "\n").encode(), "c.txt")
    assert len(p.messages) == 20000 and M.latest_part_note() in p.warnings and p.messages[-1]["text"].startswith("message number 149999")
    up = "Sender,Message,Time\n" + "".join(f"{('Ann', 'Ben')[i % 2]},message {i},2024-03-12 14:{i % 60:02d}:00\n" for i in range(130_000))
    q = parsing.parse(up.encode(), "x.csv"); assert len(q.messages) == 20000 and q.messages[-1]["text"] == "message 129999" and M.latest_part_note() in q.warnings


def test_a_pdf_with_more_pages_than_the_old_cap_is_read_to_its_last_page_with_no_time_limit(monkeypatch):
    pytest.importorskip("pypdf")
    clock = iter(range(0, 10 ** 9, 100)); monkeypatch.setattr(time, "monotonic", lambda: next(clock))              # every look at the clock is 100 seconds later: the old limit was 25 seconds
    lines = [f"{('Sam', 'Alex')[i % 2]}: message number {i} about our plan for the {i + 3}th of the month" for i in range(3100)]
    r = reading.begin("pdf-pages-0001"); token = reading.bind(r); said = []; orig = r.say
    def keep(message, done=None, total=None): said.append((message, total)); orig(message, done, total)
    r.say = keep
    try: p = parsing.parse(F.text_pdf(lines, per_page=1), "chat.pdf")                                              # 3,100 pages: the old cap was 3,000
    finally: reading.unbind(token); reading.end(r)
    assert len(p.messages) == 3100 and p.messages[-1]["text"].startswith("message number 3099") and not any("This PDF is long" in w for w in p.warnings)
    assert ("Reading page 1 of 3,100.", 3100) in said and ("Reading page 3,100 of 3,100.", 3100) in said


def test_a_pdf_page_that_has_been_read_is_let_go_of_so_thousands_of_pages_cost_the_memory_of_one(monkeypatch):
    """The PDF reader keeps every object it opens, and the unpacked copy of every stream, until it is dropped: for a PDF of thousands of pages that is all of them at once (measured on 300 pages of 40 KB of drawing
    instructions each: 20 MB held while reading, 5 MB with this). Here: after the last page, no stream of a page is left in the reader (and the control: with the letting-go turned off, they are)."""
    pypdf = pytest.importorskip("pypdf"); made = []
    class Recording(pypdf.PdfReader):
        def __init__(self, *a, **k): super().__init__(*a, **k); made.append(self)
    monkeypatch.setattr(pypdf, "PdfReader", Recording)
    lines = [f"{('Sam', 'Alex')[i % 2]}: message number {i} about our plan for the {i + 3}th of the month" for i in range(120)]
    raw = F.text_pdf(lines, per_page=2)                                                                            # 60 pages
    def streams(reader): return [o for o in reader.resolved_objects.values() if isinstance(o, pypdf.generic.StreamObject)]
    p = parsing.parse(raw, "chat.pdf"); assert len(p.messages) == 120 and not streams(made[-1])
    monkeypatch.setattr(filetypes, "_forget_streams", lambda reader, page: None)
    parsing.parse(raw, "chat.pdf"); assert len(streams(made[-1])) >= 60


def test_a_word_file_with_a_main_part_over_the_old_40_megabytes_is_read():
    raw = F.docx_bomb(1_060_000)                                                                                   # 1,060,000 paragraphs: about 42 MB of XML once unpacked
    p = parsing.parse(raw, "a.docx"); assert len(p.messages) == 20000 and "The file has 1,060,000 messages. We kept the latest 20,000." in p.warnings


def test_a_spreadsheet_with_more_rows_than_the_old_cap_is_read():
    rows = [["Sender", "Message", "Time"]] + [["Ann" if i % 2 else "Ben", f"message {i}", "2024-03-12 14:05:00"] for i in range(410_000)]               # the old cap was 400,000 rows
    p = parsing.parse(F.make_xlsx(rows, inline=True), "a.xlsx"); assert len(p.messages) == 20000 and "The file has 410,000 messages. We kept the latest 20,000." in p.warnings and not any("very long" in w for w in p.warnings)


def test_the_style_list_of_a_workbook_is_held_whole_only_as_far_as_the_memory_allows(monkeypatch):
    """The workbook, the styles and the links of a sheet are read into a tree whole (about ten times their size in memory), so their cap is a share of the cap of a text file, with no fixed number under it."""
    import zipfile
    src = F.make_xlsx(F.CHAT_ROWS); out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(src)) as zin, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            data = zin.read(info)
            if info.filename == "xl/styles.xml": data = data.replace(b"</styleSheet>", b"<!--" + b"x" * 6_000_000 + b"--></styleSheet>")          # 6 MB of styles
            zout.writestr(info.filename, data)
    big = out.getvalue()
    monkeypatch.setattr(limits, "physical_memory", lambda: 256 * MB)                                              # a small computer: a text file may be 64 MB, so styles may be 4 MB
    with pytest.raises(parsing.TooBig) as e: parsing.parse(big, "a.xlsx")
    assert str(e.value) == M.UNPACKS_TOO_BIG and "memory" in M.UNPACKS_TOO_BIG
    monkeypatch.setattr(limits, "physical_memory", lambda: 48 * GB)                                               # this one: 768 MB, so 48 MB of styles is fine
    assert len(parsing.parse(big, "a.xlsx").messages) == 4


# ---- too big for the memory: 413, in words that name the memory ----------------------------------------------------------------------------------------------------------------------------

def test_a_file_over_the_memory_share_is_refused_in_words_that_name_the_memory_and_no_figure(client, monkeypatch):
    monkeypatch.setattr(limits, "text_budget", lambda: 200_000); monkeypatch.setattr(limits, "media_budget", lambda: 1_000_000)
    for size in (250_000, 900_000):                                                                               # past the cap of a text file but inside the body the guard of the server lets through (a container may be as big as a picture): the route says no
        r = post(client, b"Ann: " + b"x" * size + b"\nBen: y\n"); assert r.status_code == 413 and r.json() == {"code": "too_large", "message": M.TOO_BIG_MEMORY}
    r = post(client, b"Ann: " + b"x" * 3_000_000); assert r.status_code == 413 and r.json() == {"code": "too_large", "message": M.TOO_BIG_MEMORY}          # the guard of the server says no before the body is read
    assert no_digits(M.TOO_BIG_MEMORY) and "memory" in M.TOO_BIG_MEMORY
    r = client.post("/api/upload", data={"text": "Ann: " + "x" * 300_000}); assert r.status_code == 413 and r.json()["message"] == M.TOO_BIG_MEMORY         # a pasted text too
    assert client.post("/api/upload", files={"file": ("a.txt", b"Ann: hi\nBen: yes\n", "text/plain")}).status_code == 200


def test_a_body_that_is_refused_is_read_to_its_end_and_dropped_before_the_413_is_sent(monkeypatch):
    """A browser that is still sending when the answer comes shows "the server did not answer" (the connection is closed under it). So the rest of a refused body is read and dropped (never kept), and then the 413 is sent."""
    monkeypatch.setattr(limits, "text_budget", lambda: 100_000); monkeypatch.setattr(limits, "media_budget", lambda: 100_000)          # the guard lets through 100,000 and a little more (1,000,000 of boundary lines and headers)
    async def run(headers, chunks=40):
        taken = []; answers = []
        async def inner(scope, receive, send):
            while True:
                m = await receive()
                if m["type"] != "http.request" or not m.get("more_body"): break
            await send({"type": "http.response.start", "status": 200, "headers": []}); await send({"type": "http.response.body", "body": b"ok"})
        async def receive():
            taken.append(1)
            if len(taken) > chunks: return {"type": "http.disconnect"}
            return {"type": "http.request", "body": b"x" * 50_000, "more_body": len(taken) < chunks}
        async def send(m): answers.append((m["type"], m.get("status"), m.get("body"), len(taken)))
        await main.SizeLimit(inner)({"type": "http", "path": "/api/upload", "method": "POST", "headers": headers}, receive, send)
        return taken, answers
    taken, answers = asyncio.run(run([(b"content-type", b"multipart/form-data; boundary=x")]))                   # no Content-Length: counted as it comes (2,000,000 bytes)
    assert len(taken) == 40 and answers[0][:2] == ("http.response.start", 413) and json.loads(answers[1][2]) == {"code": "too_large", "message": M.TOO_BIG_MEMORY} and answers[0][3] == 40
    taken, answers = asyncio.run(run([(b"content-length", b"2000000")]))                                           # a Content-Length over the cap: the whole body is still read before the answer
    assert len(taken) == 40 and answers[0][:2] == ("http.response.start", 413) and answers[0][3] == 40
    taken, answers = asyncio.run(run([(b"content-length", b"500000")], chunks=10))                                 # inside the cap: passed on, answered by the app
    assert answers[0][:2] == ("http.response.start", 200)


def test_an_archive_or_a_word_file_or_a_pdf_may_be_as_big_as_a_picture_as_sent_because_what_it_holds_is_mostly_never_read(client, monkeypatch):
    """A WhatsApp export with its pictures and videos can be gigabytes; the chat in it is a few hundred KB. Only what is read out of it is held to the memory share of a chat file (here pretended: 200,000 bytes)."""
    monkeypatch.setattr(limits, "text_budget", lambda: 200_000); monkeypatch.setattr(limits, "media_budget", lambda: 5_000_000)
    video = b"\x00\x00\x00\x18ftypmp42" + F.garbage(2_999_000, seed=3, fragments=False)                            # 3 MB, far past the share of a chat file
    j = post(client, F.zip_of([("_chat.txt", WA), ("VID-1.mp4", video)], level=0), "export.zip"); assert j.status_code == 200 and j.json()["messages"] == 6
    assert j.json()["warnings"][0] == 'Felixa opened the archive and read the file "_chat.txt".'
    tar = post(client, F.tar_of([("a/_chat.txt", WA), ("a/VID-1.mp4", video)], "w:gz"), "export.tgz"); assert tar.status_code == 200 and tar.json()["messages"] == 6
    big_docx = F.docx_lines(F.CHAT_LINES); import io as _io, zipfile as _zf
    buf = _io.BytesIO()
    with _zf.ZipFile(_io.BytesIO(big_docx)) as src, _zf.ZipFile(buf, "w", _zf.ZIP_STORED) as dst:
        for n in src.namelist(): dst.writestr(n, src.read(n))
        dst.writestr("word/media/photo.png", F.garbage(300_000, fragments=False))
    assert len(buf.getvalue()) > 200_000 and post(client, buf.getvalue(), "chat.docx").json()["messages"] == 8             # a Word file with a big picture in it
    r = post(client, F.zip_of([("_chat.txt", WA), ("VID-1.mp4", b"\x00\x00\x00\x18ftypmp42" + F.garbage(5_200_000, seed=4, fragments=False))], level=0), "export.zip")
    assert r.status_code == 413 and r.json() == {"code": "too_large", "message": M.TOO_BIG_MEMORY}                      # past what a picture may be: the memory is the boundary
    assert post(client, b"Ann: " + b"x" * 250_000 + b"\nBen: y\n").status_code == 413                                  # and a text file is held to the share of a chat file


def test_a_big_video_is_media_not_a_file_that_is_too_big_and_a_chat_that_is_too_big_is_not_called_not_a_chat(monkeypatch):
    monkeypatch.setattr(limits, "text_budget", lambda: 200_000)
    video = b"\x00\x00\x00\x18ftypmp42" + F.garbage(500_000, seed=5, fragments=False)
    with pytest.raises(parsing.Unreadable) as e: parsing.parse(F.zip_of([("VID-1.mp4", video)], level=0), "x.zip")
    assert str(e.value) == M.ARCHIVE_ONLY_MEDIA                                                                   # (it used to be "unpacks into more than the memory")
    p = parsing.parse(F.zip_of([("VID-1.mp4", video), ("_chat.txt", WA)], level=0), "x.zip"); assert len(p.messages) == 6 and not any("too big" in w for w in p.warnings)
    chat = b"".join(b"%s: message number %d about our plan for the month\n" % (b"Sam" if i % 2 else b"Alex", i) for i in range(6000))          # 300 KB of chat, past the pretended share
    with pytest.raises(parsing.Unreadable) as e: parsing.parse(F.zip_of([("big chat.txt", chat), ("card.vcf", b"BEGIN:VCARD\nVERSION:3.0\nFN:Ann\nEND:VCARD\n")]), "x.zip")
    assert str(e.value) == M.UNPACKS_TOO_BIG and isinstance(e.value, filetypes.TooBig)                             # the small card is not the reason


def test_the_cap_that_is_set_on_purpose_names_its_own_figure(client, monkeypatch):
    monkeypatch.setenv("PTB_MAX_UPLOAD_MB", "0.1")
    r = post(client, b"Ann: " + b"x" * 130_000 + b"\nBen: y\n"); assert r.status_code == 413 and r.json() == {"code": "too_large", "message": M.over_set_limit(0.1)} and "0.1 MB" in r.json()["message"]
    r = post(client, b"Ann: " + b"x" * 2_000_000); assert r.status_code == 413 and r.json()["message"] == M.over_set_limit(0.1)
    assert post(client, b"Ann: hi\nBen: yes\n").status_code == 200
    monkeypatch.setenv("PTB_MAX_UPLOAD_MB", "20"); assert post(client, big_chat(12)).status_code == 200            # a bigger cap lets the same kind of file in


def test_running_out_of_memory_while_reading_is_a_413_in_plain_words(client, monkeypatch):
    def boom(*a, **k): raise MemoryError()
    monkeypatch.setattr(parsing, "parse", boom)
    r = post(client, b"Ann: hi\nBen: yes\n"); assert r.status_code == 413 and r.json() == {"code": "too_large", "message": M.OUT_OF_MEMORY} and no_digits(M.OUT_OF_MEMORY)


def test_the_words_about_memory_are_plain_and_short():
    jargon = re.compile(r"\b(parse[dr]?|binary|ocr|mime|codec|encoding|unicode|text layer|xml|zip|bytes?|utf|cues?|specs?|hand-?off|candidates?|tiers?|bands?|threshold)\b", re.I)
    for m in (M.TOO_BIG_MEMORY, M.UNPACKS_TOO_BIG, M.OUT_OF_MEMORY, M.READING_STOPPED, M.over_set_limit(10), ocr.M_TOO_BIG, ocr.M_TOO_MANY_PAGES):
        assert not jargon.search(m) and all(len(s.split()) <= 30 for s in re.split(r"(?<=[.!?])\s+", m)), m


# ---- pictures: any number, any pages, any size ----------------------------------------------------------------------------------------------------------------------------------------------

def test_any_number_of_pictures_any_number_of_pages_and_a_picture_over_25_megabytes_are_read(client, monkeypatch):
    use(monkeypatch, pages_of("imessage"))
    j = pictures(client, [(f"p{i}.png", PNG) for i in range(25)]).json(); assert j["pages"] == 25 and len(j["files"]) == 25                 # the old limit was 20 files
    pg = pages_of("imessage")[0]; use(monkeypatch, [pg] * 40, [pg] * 40)
    assert pictures(client, [("a.pdf", PDF), ("b.pdf", PDF)]).json()["pages"] == 80                                                       # the old limit was 60 pages
    use(monkeypatch, pages_of("imessage"))
    r = pictures(client, [("big.png", PNG + b"\x00" * 30_000_000)]); assert r.status_code == 200 and r.json()["pages"] == 1               # the old limit was 25 MB a file


def test_a_picture_over_the_memory_share_is_refused_in_words_that_name_the_memory(client, monkeypatch):
    r = use(monkeypatch, pages_of("imessage"))
    monkeypatch.setattr(limits, "media_budget", lambda: 5000)
    assert ocr_err(pictures(client, [("big.png", PNG + b"\x00" * 6000)]), 413, "file_too_big") == ocr.M_TOO_BIG and r.calls == 0 and no_digits(ocr.M_TOO_BIG)               # refused before anything is read
    monkeypatch.setattr(limits, "media_budget", lambda: 3000)
    j = pictures(client, [("big.png", PNG + b"\x00" * (1_000_000 + 4000))]); assert j.status_code == 413 and j.json() == {"code": "too_large", "message": M.TOO_BIG_MEMORY}      # the guard of the server


def test_the_picture_reader_has_no_time_limit_unless_one_is_set_on_purpose(monkeypatch):
    monkeypatch.delenv("PTB_OCR_PAGE_SECONDS", raising=False); assert ocr.page_seconds_set() is None
    for value, expected in (("", None), ("0", None), ("abc", None), ("-3", None), ("45", 45.0), ("0.5", 0.5)):
        monkeypatch.setenv("PTB_OCR_PAGE_SECONDS", value); assert ocr.page_seconds_set() == expected, value


class SlowProc:
    """A stand-in for the picture program: it prints a start line, and a page, a little after each other."""
    def __init__(self, pages: int = 2, pause: float = 0.4):
        lines = [b'{"t":"start","pages":%d}\n' % pages] + [b'{"t":"page","page":%d,"width":10,"height":10,"lines":[{"text":"hi","confidence":1,"x":0,"y":0,"w":1,"h":1}]}\n' % i for i in range(1, pages + 1)] + [b'{"t":"done"}\n']
        outer = self
        class Out:
            def readline(self_inner):
                if not lines: return b""
                time.sleep(pause); return lines.pop(0)
        class In:
            def write(self_inner, b): return len(b)
            def close(self_inner): pass
        self.stdin = In(); self.stdout = Out(); self.returncode = 0; self.killed = False
    def poll(self): return 0
    def wait(self, timeout=None): return 0
    def kill(self): self.killed = True


def test_reading_pictures_has_no_time_cap_per_page_or_per_file(monkeypatch):
    """The old program stopped a page after 60 seconds with no line and a file after 600 seconds in all. A clock that jumps 1,000 seconds at every look would have stopped both."""
    monkeypatch.delenv("PTB_OCR_PAGE_SECONDS", raising=False)
    procs = []; monkeypatch.setattr(ocr.subprocess, "Popen", lambda *a, **k: procs.append(SlowProc(1)) or procs[-1])
    clock = iter(range(0, 10 ** 9, 1000)); real = time.monotonic; monkeypatch.setattr(ocr.time, "monotonic", lambda: next(clock))
    pages = ocr.run_program(ocr.Path("/nowhere/ptb_ocr"), b"x" * 10)
    assert len(pages) == 1 and not procs[0].killed
    monkeypatch.setattr(ocr.time, "monotonic", real); monkeypatch.setenv("PTB_OCR_PAGE_SECONDS", "0.1")           # a limit that is set on purpose still works
    with pytest.raises(ocr.Timeout): ocr.run_program(ocr.Path("/nowhere/ptb_ocr"), b"x" * 10)


def test_the_program_is_told_there_is_no_page_limit(monkeypatch):
    seen = []; monkeypatch.setattr(ocr.subprocess, "Popen", lambda cmd, **k: seen.append(cmd) or SlowProc(1, 0.0))
    ocr.run_program(ocr.Path("/nowhere/ptb_ocr"), b"x"); ocr.run_program(ocr.Path("/nowhere/ptb_ocr"), b"x", max_pages=7)
    assert seen[0][seen[0].index("--max-pages") + 1] == str(ocr.NO_PAGE_LIMIT) == "1000000000" and seen[1][seen[1].index("--max-pages") + 1] == "7"


def test_a_picture_reading_that_is_going_on_is_not_dropped_after_an_hour_while_it_makes_progress():
    now = [1000.0]; s = ocr_routes.Sessions(clock=lambda: now[0]); a = s.add("aaaaaaaa")
    for _ in range(5):                                                                                           # five hours, a page every half hour
        now[0] += 1800; ocr_routes._set_progress(a, "reading", "Reading", 1, 10); assert s.sweep() == 0 and s.counts() == 1 and not a.cancel.is_set()
    now[0] += config.EXPIRY_SECONDS + 1; assert s.sweep() == 1 and a.cancel.is_set()                                # no page for an hour: it is dropped
    b = s.add("bbbbbbbb"); b.state = "done"; now[0] += config.EXPIRY_SECONDS + 1; ocr_routes._set_progress(b, "done", "Done", 1, 1)
    assert s.sweep() == 1                                                                                        # a finished reading keeps its hour from the start, as before


# ---- a voice file: any size, any length ---------------------------------------------------------------------------------------------------------------------------------------------------

def speech(monkeypatch, segments, duration, language="en"):
    class Seg:
        def __init__(self, text, end): self.text = text; self.end = end
    class Info:
        pass
    info = Info(); info.duration = duration; info.language = language
    class Model:
        def transcribe(self, f, **kw): return (Seg(t, e) for t, e in segments), info
    monkeypatch.setattr(transcribe, "status", lambda: {"available": True, "reason": None, "english": True, "other": False}); monkeypatch.setattr(transcribe, "_model", lambda size: Model())


def test_a_voice_file_over_100_megabytes_is_taken(client, monkeypatch):
    seen = []; monkeypatch.setattr(transcribe, "status", lambda: {"available": True, "reason": None, "english": True, "other": False})
    monkeypatch.setattr(transcribe, "transcribe", lambda raw: seen.append(len(raw)) or {"text": "hello there", "language": "en", "seconds": 1.0, "rough": False})
    def no_file(*a, **k): raise AssertionError("a temporary file was made")
    monkeypatch.setattr(tempfile, "TemporaryFile", no_file); monkeypatch.setattr(tempfile.SpooledTemporaryFile, "rollover", no_file)                    # the sound is never written to disk, however big
    r = client.post("/api/transcribe", files={"file": ("long.wav", b"\x00" * (101 * MB), "audio/wav")}); assert r.status_code == 200 and r.json()["text"] == "hello there" and seen == [101 * MB]


def test_a_recording_of_many_hours_and_a_very_long_text_is_not_cut(monkeypatch):
    segs = [(f"phrase number {i} of a very long talk", float(i * 2)) for i in range(11_000)]                       # 6 hours: the old limit was 2 hours; 440,000 characters: the old limit was 200,000
    speech(monkeypatch, segs, 6 * 3600)
    out = transcribe.transcribe(b"sound")
    assert out["text"].count("\n") == 10_999 and len(out["text"]) > 400_000 and out["text"].endswith("phrase number 10999 of a very long talk")


def test_a_voice_reading_says_how_far_it_is_and_can_be_stopped(monkeypatch):
    speech(monkeypatch, [(f"phrase {i}", 30.0 * i) for i in range(1, 400)], 3 * 3600)
    r = reading.begin("voice-0000001"); token = reading.bind(r)
    try:
        seen = []
        orig = r.say
        def watch(message, done=None, total=None):
            orig(message, done, total); seen.append(message)
            if len(seen) == 60: r.cancel.set()
        r.say = watch
        with pytest.raises(reading.Cancelled): transcribe.transcribe(b"sound")
    finally: reading.unbind(token); reading.end(r)
    assert any(m == "Heard 0:30 of 3:00:00." for m in seen) and seen[-1].startswith("Heard ") and len(seen) < 70
    assert transcribe.clock(0) == "0:00" and transcribe.clock(754) == "12:34" and transcribe.clock(7500) == "2:05:00"


def test_running_out_of_memory_while_hearing_a_voice_file_is_not_called_not_a_voice_file(client, monkeypatch):
    class Model:
        def transcribe(self, f, **kw): raise MemoryError()
    monkeypatch.setattr(transcribe, "status", lambda: {"available": True, "reason": None, "english": True, "other": False}); monkeypatch.setattr(transcribe, "_model", lambda size: Model())
    with pytest.raises(MemoryError): transcribe.transcribe(b"sound")
    assert not transcribe._LOCK.locked()                                                                         # the turn is given back
    r = client.post("/api/transcribe", files={"file": ("a.wav", b"123", "audio/wav")})
    assert r.status_code == 413 and r.json() == {"code": "too_large", "message": M.OUT_OF_MEMORY}
    class Broken:
        def transcribe(self, f, **kw): raise RuntimeError("not a sound")
    monkeypatch.setattr(transcribe, "_model", lambda size: Broken())
    assert client.post("/api/transcribe", files={"file": ("a.wav", b"123", "audio/wav")}).status_code == 422 and not transcribe._LOCK.locked()


def test_a_voice_file_that_waits_for_the_one_before_says_so_and_can_be_stopped(monkeypatch):
    speech(monkeypatch, [("hello", 1.0)], 5)
    transcribe._LOCK.acquire()                                                                                   # another voice file is being read
    try:
        r = reading.begin("voice-wait-0001"); token = reading.bind(r); out = {}
        def work():
            try: transcribe.transcribe(b"sound")
            except BaseException as e: out["e"] = e
        ctx = contextvars.copy_context(); t = threading.Thread(target=lambda: ctx.run(work)); t.start()                # (what run_in_threadpool does: the thread sees the reading of the request)
        for _ in range(100):
            if "Another voice file" in r.progress["message"]: break
            time.sleep(0.02)
        assert r.progress["message"].startswith("Another voice file is being read first") and t.is_alive()
        r.cancel.set(); t.join(5)
        assert not t.is_alive() and isinstance(out.get("e"), reading.Cancelled)
    finally: reading.unbind(token); reading.end(r); transcribe._LOCK.release()
    assert transcribe.transcribe(b"sound")["text"] == "hello" and not transcribe._LOCK.locked()                  # and the next one goes through


def test_the_voice_route_can_be_stopped(client, monkeypatch):
    started = threading.Event(); out = {}
    monkeypatch.setattr(transcribe, "status", lambda: {"available": True, "reason": None, "english": True, "other": False})
    def slow(raw):
        started.set()
        for _ in range(200): reading.check(); time.sleep(0.02)
        return {"text": "x", "language": "en", "seconds": 1.0, "rough": False}
    monkeypatch.setattr(transcribe, "transcribe", slow)
    t = threading.Thread(target=lambda: out.update(r=client.post("/api/transcribe", files={"file": ("a.wav", b"123", "audio/wav")}, data={"read_id": "voice-stop-0001"}))); t.start()
    started.wait(5); assert client.delete("/api/reading/voice-stop-0001").json() == {"ok": True}; t.join(10)
    assert out["r"].status_code == 409 and out["r"].json() == {"code": "cancelled", "message": M.READING_STOPPED}


# ---- a long reading says how far it is, and can be stopped ------------------------------------------------------------------------------------------------------------------------------------

def test_a_reading_has_a_message_two_numbers_and_a_stop():
    other = reading.begin("short"); assert other is not None and other.id != "short" and reading.new_id() != reading.new_id(); reading.end(other)          # an id that is not 8 to 64 safe characters gets another one
    r = reading.begin("reading-test-0001"); assert reading.begin("reading-test-0001") is None and reading.get("reading-test-0001") is r
    reading.check()                                                                                              # nothing is bound: nothing happens
    reading.report("Reading page 5 of 10.", 5, 10)
    token = reading.bind(r)
    try:
        reading.report("Reading page 5 of 10.", 5, 10); assert r.progress == {"state": "running", "message": "Reading page 5 of 10.", "done": 5, "total": 10, "percent": 50}
        reading.report("A long message " + "x" * 500); assert len(r.progress["message"]) == 200
        reading.check()
        assert reading.stop("reading-test-0001") is True and r.cancel.is_set()
        with pytest.raises(reading.Cancelled): reading.check()
    finally: reading.unbind(token); reading.end(r)
    assert reading.get("reading-test-0001") is None and reading.stop("reading-test-0001") is False and reading.current() is None


def test_while_a_file_is_read_the_page_can_ask_how_far_it_is_and_stop_it(client, monkeypatch):
    started = threading.Event(); out = {}
    def slow(raw, filename="", *, pasted=False):
        reading.report("Reading page 120 of 3,000.", 120, 3000); started.set()
        for _ in range(400): reading.check(); time.sleep(0.01)
        raise AssertionError("it was not stopped")
    monkeypatch.setattr(parsing, "parse", slow)
    t = threading.Thread(target=lambda: out.update(r=post(client, b"Ann: hi\nBen: yes\n", read_id="upload-stop-0001"))); t.start()
    started.wait(5)
    j = client.get("/api/reading/upload-stop-0001").json()
    assert j == {"state": "running", "progress": {"state": "running", "message": "Reading page 120 of 3,000.", "done": 120, "total": 3000, "percent": 4}}
    assert client.get("/api/reading/nope-nope-nope").status_code == 404 and client.get("/api/reading/nope-nope-nope").json()["code"] == "reading_not_found"
    assert client.delete("/api/reading/upload-stop-0001").json() == {"ok": True}; t.join(10)
    assert out["r"].status_code == 409 and out["r"].json() == {"code": "cancelled", "message": "Reading was stopped."} and "upload_id" not in out["r"].text
    assert client.get("/api/reading/upload-stop-0001").status_code == 404 and reading.counts() == 0              # the reading is let go of when the request ends
    assert client.delete("/api/reading/upload-stop-0001").json() == {"ok": True}                                 # stopping what is not there is harmless


@pytest.mark.parametrize("when", ["before the chat is kept", "after the chat is kept"])
def test_a_stop_that_comes_in_the_last_moment_keeps_nothing(client, monkeypatch, when):
    """The person presses Stop just as the last lines are read (or just as the chat is stored): the answer is "stopped" and no chat is left in the memory of the server."""
    real_parse, real_add = parsing.parse, store.Store.add_upload
    if when == "before the chat is kept":
        def parse_then_stop(raw, filename="", *, pasted=False):
            out = real_parse(raw, filename, pasted=pasted); reading.stop("late-stop-0001"); return out
        monkeypatch.setattr(parsing, "parse", parse_then_stop)
    else:
        def add_then_stop(self, *a, **k):
            uid = real_add(self, *a, **k); reading.stop("late-stop-0001"); return uid
        monkeypatch.setattr(store.Store, "add_upload", add_then_stop)
    seen = []; real_forget = store.Store.forget_upload; before = set(store.store._uploads)                                  # (the store is shared with the tests that ran before)
    monkeypatch.setattr(store.Store, "forget_upload", lambda self, uid: (seen.append(uid), real_forget(self, uid))[1])
    r = post(client, WA, read_id="late-stop-0001")
    assert r.status_code == 409 and r.json() == {"code": "cancelled", "message": "Reading was stopped."} and "upload_id" not in r.text
    if when == "after the chat is kept": assert len(seen) == 1 and store.store.upload(seen[0]) is None                      # it was kept for a moment and is let go of now
    assert set(store.store._uploads) <= before and reading.counts() == 0                                                  # (nothing new is left; an old one may have made room when the new one came in)


def test_a_pasted_text_is_a_reading_too_and_an_id_that_is_not_safe_is_not_used(client, monkeypatch):
    seen = []
    def peek(raw, filename="", *, pasted=False):
        seen.append(sorted(reading._readings)); return parsing.Parsed("plain", [{"who": "Ann", "text": "hi", "t": None}, {"who": "Ben", "text": "yes", "t": None}])
    monkeypatch.setattr(parsing, "parse", peek)
    assert client.post("/api/upload", data={"text": "Ann: hi\nBen: yes\n", "read_id": "text-read-0001"}).status_code == 200
    assert client.post("/api/upload", data={"text": "Ann: hi\nBen: yes\n", "read_id": "bad id!"}).status_code == 200
    assert seen[0] == ["text-read-0001"] and len(seen[1]) == 1 and seen[1] != ["bad id!"] and reading.counts() == 0


def test_a_page_that_goes_away_stops_the_reading_it_started():
    # (Changed: the page used to be asked `is_disconnected()` every half second. On a real server that never saw a closed connection behind the header middleware (see the real-server test below), so the watcher
    # now waits on the server's `receive`, which gives "http.disconnect" when the connection ends.)
    r = reading.Reading("watch-me-00001"); calls = []
    class Gone:
        async def receive(self):
            calls.append(1)
            return {"type": "http.request", "body": b"", "more_body": False} if len(calls) < 3 else {"type": "http.disconnect"}
    asyncio.run(asyncio.wait_for(main.watch_disconnect(Gone(), r, pause=0.01), 5)); assert r.cancel.is_set() and len(calls) == 3
    r2 = reading.Reading("watch-me-00002")
    class Here:
        async def receive(self): await asyncio.sleep(3600)                                                  # a page that is still there: nothing comes
    async def go():
        task = asyncio.create_task(main.watch_disconnect(Here(), r2)); await asyncio.sleep(0.7); task.cancel()
        try: await task
        except asyncio.CancelledError: pass
    asyncio.run(go()); assert not r2.cancel.is_set()


_SLOW_SERVER = textwrap.dedent("""
    import os, sys, time
    sys.path.insert(0, os.environ["SERVER_DIR"])
    import uvicorn
    from ptb_app import parsing, reading
    from ptb_app.main import create_app

    def slow(raw, filename="", *, pasted=False):                     # a reading that takes a minute, and looks for a Stop every hundredth of a second
        reading.report("Reading page 5 of 3,000.", 5, 3000)
        open(os.environ["MARK"], "w").write("started")
        try:
            for _ in range(6000): reading.check(); time.sleep(0.01)
        except reading.Cancelled:
            open(os.environ["MARK"], "w").write("cancelled"); raise
        open(os.environ["MARK"], "w").write("ran to the end"); raise AssertionError

    parsing.parse = slow
    uvicorn.run(create_app(), host="127.0.0.1", port=int(os.environ["PORT"]), log_level="warning")
""")


def _free_port() -> int:
    for port in range(8960, 8980):                                                                                # the ports this work may use: 8960 to 8979
        with socket.socket() as s:
            try: s.bind(("127.0.0.1", port)); return port
            except OSError: continue
    pytest.skip("no free port between 8960 and 8979")


def _get(port: int, path: str):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try: c.request("GET", path); r = c.getresponse(); return r.status, r.read()
    finally: c.close()


@pytest.mark.parametrize("how", ["closes", "drops the line"])
def test_a_page_that_goes_away_stops_the_reading_on_a_real_server(tmp_path, how):
    """With a real server and a real connection (no test client): the page sends a file, the reading begins, the page closes the connection (or drops it), and the reading is stopped within a moment, and let go of."""
    pytest.importorskip("uvicorn")
    port, mark = _free_port(), tmp_path / "mark.txt"
    env = dict(os.environ, PORT=str(port), MARK=str(mark), SERVER_DIR=str(Path(__file__).resolve().parent.parent / "server"), PYTHONDONTWRITEBYTECODE="1", PTB_DATA_DIR=str(tmp_path / "data"))
    proc = subprocess.Popen([sys.executable, "-B", "-c", _SLOW_SERVER], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(150):                                                                                      # the server comes up
            try:
                if _get(port, "/api/options")[0] == 200: break
            except OSError: pass
            time.sleep(0.1)
        else: raise AssertionError("the test server did not start")
        body = (b'--XB\r\nContent-Disposition: form-data; name="read_id"\r\n\r\ndisconnect-0001\r\n--XB\r\nContent-Disposition: form-data; name="file"; filename="chat.txt"\r\nContent-Type: text/plain\r\n\r\n'
                + b"Ann: hi\nBen: yes\n" + b"\r\n--XB--\r\n")
        head = f"POST /api/upload HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nContent-Type: multipart/form-data; boundary=XB\r\nContent-Length: {len(body)}\r\n\r\n".encode()
        sock = socket.create_connection(("127.0.0.1", port), timeout=5); sock.sendall(head + body)
        for _ in range(100):                                                                                      # the reading is going on, and says where it is
            status, data = _get(port, "/api/reading/disconnect-0001")
            if status == 200 and json.loads(data)["progress"]["message"] == "Reading page 5 of 3,000.": break
            time.sleep(0.05)
        assert status == 200 and json.loads(data)["progress"]["message"] == "Reading page 5 of 3,000." and mark.read_text() == "started"
        if how == "drops the line": sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, b"\x01\x00\x00\x00\x00\x00\x00\x00")        # a reset, not a polite goodbye
        t0 = time.time(); sock.close()
        while time.time() - t0 < 5 and _get(port, "/api/reading/disconnect-0001")[0] != 404: time.sleep(0.05)
        assert _get(port, "/api/reading/disconnect-0001")[0] == 404 and mark.read_text() == "cancelled" and time.time() - t0 < 3, (mark.read_text(), time.time() - t0)
    finally:
        proc.terminate()
        try: proc.wait(10)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait(5)
    assert proc.poll() is not None


def test_the_page_can_ask_for_a_reading_that_is_not_there_without_trouble(client):
    assert client.get("/api/reading/short").status_code == 404 and client.delete("/api/reading/short").json() == {"ok": True}


# ---- nothing is written to disk -----------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_nothing_is_written_to_disk_for_a_big_archive_or_a_big_picture(client, monkeypatch, tmp_path):
    def no_file(*a, **k): raise AssertionError("a file was made")
    monkeypatch.setattr(tempfile, "TemporaryFile", no_file); monkeypatch.setattr(tempfile, "NamedTemporaryFile", no_file); monkeypatch.setattr(tempfile, "mkstemp", no_file); monkeypatch.setattr(tempfile, "mkdtemp", no_file)
    monkeypatch.setattr(tempfile.SpooledTemporaryFile, "rollover", no_file); monkeypatch.chdir(tmp_path)
    before = sorted(os.listdir(tempfile.gettempdir())); data = os.environ["PTB_DATA_DIR"]; had = os.path.isdir(data)
    chat = big_chat(3)
    assert post(client, F.zip_of([("_chat.txt", chat), ("IMG-0001.jpg", F.jpeg() + b"\x00" * 3_000_000)]), "x.zip").status_code == 200
    assert post(client, F.tar_of([("a/_chat.txt", chat)], "w:gz"), "x.tgz").status_code == 200
    assert post(client, F.zip_of([("../../etc/_chat.txt", chat)]), "x.zip").status_code == 200
    use(monkeypatch, pages_of("imessage")); assert pictures(client, [("big.png", PNG + b"\x00" * 3_000_000)]).status_code == 200
    assert list(tmp_path.iterdir()) == [] and sorted(os.listdir(tempfile.gettempdir())) == before and os.path.isdir(data) == had


# ---- the guards against hostile files are still there, scaled to the memory ---------------------------------------------------------------------------------------------------------------------

def test_a_small_word_file_that_unpacks_to_more_than_the_memory_share_is_refused_at_once(client, monkeypatch):
    monkeypatch.setattr(limits, "text_budget", lambda: 1_000_000)
    raw = F.docx_bomb(100_000)                                                                                   # 4 MB of XML once unpacked, a few KB packed
    t0 = time.time(); r = post(client, raw, "a.docx"); assert time.time() - t0 < 5
    assert r.status_code == 413 and r.json() == {"code": "too_large", "message": M.UNPACKS_TOO_BIG} and no_digits(M.UNPACKS_TOO_BIG)
    monkeypatch.setattr(limits, "text_budget", lambda: 100 * MB); assert post(client, raw, "a.docx").status_code == 200       # with the memory for it, the same file is read


def test_a_pdf_page_with_far_more_instructions_than_a_page_needs_is_still_skipped_and_said(monkeypatch):
    pytest.importorskip("pypdf")
    monkeypatch.setattr(limits, "physical_memory", lambda: 48 * GB)
    assert filetypes.stream_cap() == 6 * MB
    with pytest.raises(parsing.Unreadable) as e: parsing.parse(F.pdf_content_bomb(20), "a.pdf")                      # one page of 20 MB of instructions: skipped, and it was the only page
    assert str(e.value) == M.TOO_COMPLEX
    monkeypatch.setattr(limits, "physical_memory", lambda: 8000 * GB); assert filetypes.stream_cap() == 8000 * GB // 8192


def test_the_form_reader_never_spools_a_file_to_disk():
    from starlette import formparsers
    assert formparsers.MultiPartParser.spool_max_size == 0                                                       # 0 means "never roll over to a file"


def test_the_privacy_screens_run_on_what_comes_out_of_an_archive(client):
    rows = [("Ann", "Morning, are we still on for the budget review?"), ("Ben", POSITIVES[0]), ("Ann", "Yes, ten o'clock works for me."), ("Ben", "Great, I will bring the numbers.")]
    chat = "\n".join(f"{w}: {t}" for w, t in rows).encode() + b"\n"
    j = post(client, F.zip_of([("_chat.txt", chat), ("IMG-1.jpg", F.jpeg())]), "export.zip").json()
    assert [p["text"] for p in j["preview"]][1] == "[message withheld]" and POSITIVES[0] not in json.dumps(j)
    run = client.post("/api/analyse", json=analyse_body(j["upload_id"])).json()
    res = wait_job(client, run["job_id"])["result"]; assert res["summary"]["messages_handoff"] >= 1
