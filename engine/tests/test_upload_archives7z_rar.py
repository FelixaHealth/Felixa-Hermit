"""7z and RAR archives are opened (2026-11-03: "allow to upload all kind of files"). The chat inside is read with the normal reader, exactly as for a zip.

7z is read with the standard library only (sevenzip.py). RAR is read by the Apple program `/usr/bin/bsdtar`, started inside a sandbox with the archive on its standard input (helpers.py, rar.py): those tests are
skipped on a computer that does not have it. Every archive here is made up in the test (filefixtures.make_7z, rar4, rar5): no archive made by 7-Zip or by RAR was at hand, and no compressed RAR can be made without
the RAR program, so the RAR tests use STORED files. The files made by `bsdtar` itself (libarchive writes 7z) were tried by hand: see HANDOFF.md.
"""
import os, subprocess, sys, threading, time, tracemalloc
import pytest
import filefixtures as F
from conftest import wait_job, analyse_body
from ptb_app import archives, config, file_messages as M, filetypes, helpers, limits, parsing, rar, reading, sevenzip
from ptb_app.parsing import NoTextInFile, NotATextFile, TooBig, Unreadable, parse

WA = F.WA_CHAT.encode()
CHAT = F.CHAT.encode()
MAC = sys.platform == "darwin" and os.path.exists("/usr/bin/bsdtar") and os.path.exists("/usr/bin/sandbox-exec")
needs_mac = pytest.mark.skipif(not MAC, reason="RAR is read by bsdtar inside sandbox-exec: a Mac")
USED = 'Felixa opened the archive and read the file "_chat.txt".'


def post(client, raw: bytes, name: str = "chat.7z"):
    return client.post("/api/upload", files={"file": (name, raw, "application/octet-stream")})


def refusal(raw: bytes, name: str = "x.7z") -> Unreadable:
    with pytest.raises(Unreadable) as e: parse(raw, name)
    return e.value


def bound(cancel_after: int | None = None):
    """A reading that is bound to this thread; `cancel_after` makes it say "stopped" after that many looks."""
    r = reading.begin(f"test-{time.monotonic_ns()}")
    if cancel_after is not None:
        calls = [0]
        class Late(threading.Event):
            def is_set(self):
                calls[0] += 1
                return calls[0] > cancel_after
        r.cancel = Late()
    return r, reading.bind(r)


# ---- 7z --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("method", ["copy", "lzma", "lzma2", "bzip2", "deflate"])
@pytest.mark.parametrize("solid", [True, False])
def test_a_7z_archive_is_opened_and_the_chat_inside_is_read(client, method, solid):
    raw = F.make_7z([("_chat.txt", WA), ("empty.txt", b""), ("notes.txt", CHAT)], method=method, solid=solid)
    p = parse(raw, "chat.7z")
    assert len(p.messages) == 6 and p.format == "whatsapp" and p.kind == "7z+text" and p.warnings[0] == USED + " It set aside 1 other file."
    j = post(client, raw).json(); assert j["messages"] == 6 and {x["name"] for x in j["participants"]} == {"Ann", "Bob"}


def test_a_7z_with_a_packed_file_list_and_one_with_a_pre_filter_are_read():
    for kw in (dict(packed_header=True), dict(bcj=True), dict(packed_header=True, bcj=True, solid=False), dict(packed_header=True, header_method="deflate")):
        assert len(parse(F.make_7z([("_chat.txt", WA)], **kw), "x.7z").messages) == 6, kw


def test_a_solid_archive_of_many_files_gives_the_one_with_the_most_messages():
    files = [(f"notes/n{i}.txt", b"Just a line of text without a name\n") for i in range(60)] + [("chats/chat.txt", WA), ("pictures/a.jpg", F.jpeg()), ("empty", b"")]
    p = parse(F.make_7z(files), "many.7z"); assert len(p.messages) == 6 and p.warnings[0].startswith('Felixa opened the archive and read the file "chat.txt". It set aside 60 other files.')


def test_a_whatsapp_export_as_7z_drops_the_pictures_without_reading_them(monkeypatch):
    monkeypatch.setattr(limits, "text_budget", lambda: 300_000)                                                   # a picture of 2 MB is more than a chat file may be: it must not be read (nor counted as "too big")
    raw = F.make_7z([("00000012-PHOTO-2024-03-12.jpg", F.jpeg() + b"\x00" * 2_000_000), ("_chat.txt", WA), ("PTT-0001.opus", b"OggS\x00\x02" + F.garbage(500))])
    p = parse(raw, "WhatsApp Chat.7z"); assert len(p.messages) == 6 and p.warnings[0] == USED and not any("too big" in w for w in p.warnings)


def test_a_7z_inside_a_zip_and_a_zip_inside_a_7z_are_read():
    inner = F.make_7z([("_chat.txt", WA)])
    p = parse(F.zip_of([("backup/chat.7z", inner), ("photo.jpg", F.jpeg())]), "x.zip"); assert len(p.messages) == 6 and p.kind == "zip+7z+text"
    q = parse(F.make_7z([("export.zip", F.zip_of([("_chat.txt", WA)]))]), "x.7z"); assert len(q.messages) == 6 and q.kind == "7z+zip+text"


def test_the_7z_chat_is_the_same_chat_as_the_file_by_itself():
    for name, raw in (("chat.txt", WA), ("chat.csv", F.csv_chat()), ("chat.docx", F.docx_lines(F.CHAT_LINES)), ("chat.html", F.html_chat()), ("chat.eml", F.mbox([F.eml(), F.eml("Bob Roe <bob@example.org>", "No.")]))):
        alone = parse(raw, name); inside = parse(F.make_7z([(name, raw)]), "x.7z")
        assert [(m["who"], m["text"], m["t"]) for m in inside.messages] == [(m["who"], m["text"], m["t"]) for m in alone.messages] and inside.format == alone.format, name


# ---- locked, not read, broken -------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_locked_7z_says_locked_and_nothing_is_unpacked(client):
    assert str(refusal(F.make_7z([("_chat.txt", WA)], method="aes"))) == M.ARCHIVE_LOCKED
    assert str(refusal(F.make_7z([("_chat.txt", WA)], packed_header=True, header_method="aes"))) == M.ARCHIVE_LOCKED          # the file list itself is locked (7-Zip's "encrypt file names")
    r = post(client, F.make_7z([("_chat.txt", WA)], method="aes")); assert r.status_code == 422 and r.json() == {"code": "unreadable", "message": M.ARCHIVE_LOCKED}


def test_a_locked_file_in_a_7z_with_others_is_counted_and_the_others_are_read():
    raw = F.make_7z([("_chat.txt", WA), ("secret.txt", CHAT)], method=["lzma2", "aes"], solid=False)
    p = parse(raw, "x.7z"); assert len(p.messages) == 6 and M.archive_locked_note(1) in p.warnings


def test_a_method_that_is_not_read_says_so_and_does_not_guess(client):
    assert str(refusal(F.make_7z([("_chat.txt", WA)], method="ppmd"))) == M.ARCHIVE_UNSUPPORTED
    p = parse(F.make_7z([("_chat.txt", WA), ("other.txt", CHAT)], method=["lzma2", "ppmd"], solid=False), "x.7z"); assert len(p.messages) == 6 and M.archive_unreadable_note(1) in p.warnings
    r = post(client, F.make_7z([("_chat.txt", WA)], method="ppmd")); assert r.json() == {"code": "unreadable", "message": M.ARCHIVE_UNSUPPORTED}


def test_a_damaged_7z_is_broken_and_what_comes_before_the_damage_is_kept(client):
    good = F.make_7z([("_chat.txt", WA)], method="copy"); assert len(parse(good, "x.7z").messages) == 6
    bad_start = bytearray(good); bad_start[14] ^= 1                                                              # the start header checks itself
    bad_header = bytearray(good); bad_header[-5] ^= 1                                                            # so does the file list
    for raw in (bytes(bad_start), bytes(bad_header), good[:len(good) // 2], good[:40], b"7z\xbc\xaf\x27\x1c\x00\x04" + F.garbage(300, fragments=False)):
        assert str(refusal(raw)) == M.ARCHIVE_BROKEN
    r = post(client, bytes(bad_header)); assert r.status_code == 422 and r.json() == {"code": "unreadable", "message": M.ARCHIVE_BROKEN}
    flipped = bytearray(good); flipped[40] ^= 0x20                                                               # a letter in the data of the file: its own check number is wrong
    assert str(refusal(bytes(flipped))) == M.ARCHIVE_BROKEN
    two = F.make_7z([("_chat.txt", WA), ("b.txt", CHAT)], method="copy", solid=False); cut = bytearray(two); cut[32 + 3] ^= 0x20
    p = parse(bytes(cut), "x.7z"); assert pairs_of(parse(two, "x.7z")) and len(p.messages) == 8 and M.archive_unreadable_note(1) in p.warnings          # the first file is damaged: the second is read


def pairs_of(p): return [(m["who"], m["text"]) for m in p.messages]


def test_an_empty_7z_says_so():
    assert str(refusal(F.make_7z([]))) == M.ARCHIVE_EMPTY and str(refusal(F.make_7z([("empty.txt", b"")]))) == M.ARCHIVE_EMPTY


def test_a_header_that_cannot_be_true_is_broken_and_costs_nothing():
    n = F._num
    def archive(header: bytes) -> bytes:
        import struct, zlib
        start = struct.pack("<QQI", 0, len(header), zlib.crc32(header)); return b"7z\xbc\xaf\x27\x1c\x00\x04" + struct.pack("<I", zlib.crc32(start)) + start + header
    t0 = time.perf_counter()
    for header in (b"\x01\x05" + n(2 ** 40) + b"\x00\x00",                                                       # a billion files
                   b"\x01\x04\x07\x0b" + n(2 ** 40) + b"\x00\x00",                                               # a billion folders
                   b"\x01\x04\x06" + n(0) + n(2 ** 40) + b"\x00\x00", b"\x01\x05\x03\x11\x00", b"\x02\x00", b"\x01\xff\x00", b""):
        assert str(refusal(archive(header))) in (M.ARCHIVE_BROKEN, M.ARCHIVE_EMPTY)
    assert time.perf_counter() - t0 < 2


def test_a_folder_that_says_it_unpacks_to_more_than_may_be_unpacked_is_not_unpacked(client):
    raw = F.make_7z([("_chat.txt", WA)], declare=10 ** 13)                                                      # the header says ten terabytes
    t0 = time.perf_counter(); e = refusal(raw); assert isinstance(e, TooBig) and str(e) == M.UNPACKS_TOO_BIG and time.perf_counter() - t0 < 1
    r = post(client, raw); assert r.status_code == 413 and r.json() == {"code": "too_large", "message": M.UNPACKS_TOO_BIG}


def test_a_file_in_a_7z_that_is_more_than_a_chat_file_may_be_is_counted_and_never_read(monkeypatch):
    monkeypatch.setattr(limits, "text_budget", lambda: 200_000)
    raw = F.make_7z([("_chat.txt", WA), ("huge.txt", b"Ann: hello there my friend, how are you today?\n" * 20_000)])                      # about 940 KB once unpacked
    p = parse(raw, "x.7z"); assert len(p.messages) == 6 and M.archive_too_big_note(1) in p.warnings
    assert isinstance(refusal(F.make_7z([("huge.txt", b"Ann: hello there my friend, how are you today?\n" * 20_000)])), TooBig)


def test_a_7z_bomb_costs_the_memory_of_a_piece_and_not_of_the_file(monkeypatch):
    """A solid archive whose first file is 80 MB of zeros that looks like a picture, then the chat: the picture is passed over a megabyte at a time."""
    raw = F.make_7z([("big.jpg", F.jpeg() + b"\x00" * (80 << 20)), ("_chat.txt", WA)])
    assert len(raw) < 200_000
    tracemalloc.start()
    try:
        t0 = time.perf_counter(); p = parse(raw, "x.7z"); took = time.perf_counter() - t0; peak = tracemalloc.get_traced_memory()[1]
    finally: tracemalloc.stop()
    assert len(p.messages) == 6 and peak < 16 << 20, peak
    assert took < 30


def test_stop_works_while_a_7z_is_unpacked(monkeypatch):
    monkeypatch.setattr(sevenzip, "PIECE", 1 << 16)
    raw = F.make_7z([("big.jpg", F.jpeg() + b"\x00" * (30 << 20)), ("_chat.txt", WA)])
    r, token = bound(cancel_after=40)
    try:
        t0 = time.perf_counter()
        with pytest.raises(reading.Cancelled): parse(raw, "x.7z")
        assert time.perf_counter() - t0 < 5
    finally: reading.unbind(token); reading.end(r)


def test_the_reading_says_which_file_it_is_on():
    said = []; r, token = bound(); orig = r.say
    r.say = lambda m, d=None, t=None: (said.append(m), orig(m, d, t))[1]
    try: parse(F.make_7z([("a.txt", CHAT), ("_chat.txt", WA)]), "x.7z")
    finally: reading.unbind(token); reading.end(r)
    assert any(m.startswith('Reading the file "a.txt" in the archive.') for m in said) and any('"_chat.txt"' in m for m in said)


def test_the_words_of_the_archive_never_hold_a_word_of_it(client, caplog):
    import logging; caplog.set_level(logging.DEBUG)
    secret = b"Ann: zebrasecret is here\nBob: and here\n"
    for raw in (F.make_7z([("zebrasecret.txt", secret)], method="aes"), F.make_7z([("zebrasecret.txt", secret)], method="ppmd"), F.make_7z([("zebrasecret.txt", secret)], method="copy")[:-9], F.make_7z([("zebrasecret.txt", secret)], declare=10 ** 13)):
        r = post(client, raw); assert r.status_code in (413, 422) and "zebrasecret" not in r.text
    assert "zebrasecret" not in caplog.text


# ---- RAR -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

@needs_mac
@pytest.mark.parametrize("make", [F.rar4, F.rar5])
def test_a_rar_archive_is_opened_and_the_chat_inside_is_read(client, make):
    raw = make([("_chat.txt", WA), ("notes.txt", CHAT), ("photo.jpg", F.jpeg())])
    p = parse(raw, "chat.rar"); assert len(p.messages) == 6 and p.format == "whatsapp" and p.kind == "rar+text" and p.warnings[0] == USED + " It set aside 1 other file."
    j = post(client, raw, "chat.rar").json(); assert j["messages"] == 6 and {x["name"] for x in j["participants"]} == {"Ann", "Bob"}


@needs_mac
def test_a_rar_with_letters_outside_ascii_in_a_name_and_a_rar_inside_a_zip():
    p = parse(F.rar5([("łódź/_chat.txt", WA)]), "x.rar"); assert len(p.messages) == 6 and p.warnings[0] == USED
    q = parse(F.zip_of([("old/backup.rar", F.rar4([("_chat.txt", WA)]))]), "x.zip"); assert len(q.messages) == 6 and q.kind == "zip+rar+text"


@needs_mac
def test_a_locked_rar_says_locked_and_no_program_is_started(monkeypatch):
    def never(*a, **k): raise AssertionError("a program was started for a locked archive")
    monkeypatch.setattr(helpers, "Child", never)
    for raw in (F.rar4([("_chat.txt", WA)], locked=True), F.rar4([("_chat.txt", WA)], header_locked=True), F.rar5([("_chat.txt", WA)], locked=True), F.rar5([("_chat.txt", WA)], header_locked=True)):
        assert str(refusal(raw, "x.rar")) == M.ARCHIVE_LOCKED


@needs_mac
def test_a_locked_file_in_a_rar_with_others_is_skipped_and_counted():
    p = parse(F.rar5([("_chat.txt", WA), ("secret.txt", CHAT)], locked_names=("secret.txt",)), "x.rar")
    assert len(p.messages) == 6 and M.archive_locked_note(1) in p.warnings and p.warnings[0] == USED


@needs_mac
def test_a_damaged_rar_is_broken_and_a_cut_one_keeps_the_files_that_came_out_before_the_cut(client):
    big_chat = "".join(f"12/03/2024, 14:{i % 60:02d} - {'Ann' if i % 2 else 'Bob'}: message number {i} about the plan for the weekend\n" for i in range(1, 500)).encode()          # (bsdtar writes its output in blocks of 10 KB and
    for make in (F.rar4, F.rar5):                                                                                                                                               # a block is lost when it stops with an error: a file is kept only when its blocks came out)
        assert str(refusal(make([("_chat.txt", WA)])[:8] + F.garbage(300, fragments=False), "x.rar")) == M.ARCHIVE_BROKEN
        good = make([("_chat.txt", big_chat), ("b.txt", CHAT * 100), ("c.txt", CHAT * 100)])
        p = parse(good[:len(good) - len(CHAT * 100) // 2 - 12], "x.rar")                                         # cut in the third file: the first is kept, and the notes say that the archive was cut
        assert len(p.messages) > 400 and M.ARCHIVE_CUT_OFF in p.warnings, make.__name__
        assert str(refusal(make([("_chat.txt", WA), ("b.txt", CHAT)])[:-40], "x.rar")) == M.ARCHIVE_BROKEN        # (a cut in a small archive gives nothing: the first block of bsdtar's output was never written)
    r = post(client, F.rar5([("_chat.txt", WA)])[:30], "x.rar"); assert r.status_code == 422 and r.json()["message"] == M.ARCHIVE_BROKEN


@needs_mac
def test_a_rar_that_is_only_pictures_says_so():
    assert str(refusal(F.rar5([("a.jpg", F.jpeg()), ("b.png", F.png())]), "x.rar")) == M.ARCHIVE_ONLY_MEDIA


@needs_mac
def test_stop_ends_the_program_that_unpacks_a_rar():
    raw = F.rar5([("big.jpg", F.jpeg() + b"\x00" * (40 << 20)), ("_chat.txt", WA)])
    children = lambda: set(subprocess.run(["pgrep", "-P", str(os.getpid())], capture_output=True, text=True).stdout.split()); before = children()          # a child of an earlier test is not this test's
    r, token = bound(cancel_after=400); started = time.perf_counter()                                           # "stopped" from the 400th look on: in the middle of the picture
    try:
        with pytest.raises(reading.Cancelled): parse(raw, "x.rar")
    finally: reading.unbind(token); reading.end(r)
    assert time.perf_counter() - started < 8
    time.sleep(0.3); kids = children() - before
    assert not kids, kids                                                                                        # no program is left running


def test_the_old_plain_words_are_the_answer_when_the_programs_are_switched_off_or_missing(monkeypatch, client):
    raw = F.rar5([("_chat.txt", WA)]); old = M.kind_not_open("rar")
    monkeypatch.setattr(config, "HELPER_PROGRAMS", False)
    r = post(client, raw, "x.rar"); assert r.status_code == 422 and r.json() == {"code": "not_a_text_file", "message": old}
    assert str(refusal(F.zip_of([("a.rar", raw)]), "x.zip")) == old                                              # alone in a zip: the same words
    monkeypatch.setattr(config, "HELPER_PROGRAMS", None); monkeypatch.setenv("PTB_HELPER_PROGRAMS", "0"); assert not config.helper_programs() and str(refusal(raw, "x.rar")) == old
    monkeypatch.setenv("PTB_HELPER_PROGRAMS", "1"); monkeypatch.setattr(helpers, "BSDTAR", "/nonexistent/bsdtar"); assert str(refusal(raw, "x.rar")) == old
    monkeypatch.setattr(helpers, "BSDTAR", "/usr/bin/bsdtar"); monkeypatch.setattr(helpers, "SANDBOX_EXEC", "/nonexistent/sandbox-exec"); assert str(refusal(raw, "x.rar")) == old
    monkeypatch.undo(); monkeypatch.setattr(sys, "platform", "linux"); assert str(refusal(raw, "x.rar")) == old


# ---- the sandbox itself ----------------------------------------------------------------------------------------------------------------------------------------------------------------

@needs_mac
def test_the_program_cannot_write_a_file_start_another_program_or_see_the_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_FOR_TEST", "zebrasecret")
    target = tmp_path / "written.tar"
    with helpers.Child(helpers.BSDTAR, ["-cf", str(target), "--format", "pax", "@-"], F.rar5([("_chat.txt", WA)])) as c:
        c.stdout.read(); code = c.wait(10)
        assert not target.exists() and code != 0 and "ermit" in c.stderr_text() + "ermit"                        # it may not write the file it was asked to write
    marker = tmp_path / "ran.txt"
    with helpers.Child(helpers.BSDTAR, ["-cf", "-", "--use-compress-program", f"/usr/bin/touch {marker}", "--format", "pax", "@-"], F.rar5([("_chat.txt", WA)])) as c:
        c.stdout.read(); c.wait(10)
    assert not marker.exists()                                                                                   # it may not start another program
    with helpers.Child("/usr/bin/env", [], b"") as c: assert c.stdout.read() == b"" and c.wait(5) == 0           # an empty environment
    with helpers.Child("/bin/pwd", [], b"") as c: assert c.stdout.read().strip() == b"/"                         # in the folder "/"


@needs_mac
def test_a_zstd_program_on_the_path_is_not_started(tmp_path, monkeypatch):
    fake = tmp_path / "zstd"; marker = tmp_path / "zstd-ran.txt"
    fake.write_text(f"#!/bin/sh\ntouch {marker}\n"); fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ.get('PATH', '')}")
    with helpers.Child(helpers.BSDTAR, ["-cf", "-", "--format", "pax", "@-"], b"\x28\xb5\x2f\xfd" + F.garbage(400, fragments=False)) as c:
        c.stdout.read(); c.wait(10)
    assert not marker.exists()


@needs_mac
def test_a_program_is_ended_on_stop_on_time_and_on_too_much_output():
    t0 = time.perf_counter()
    with helpers.Child("/bin/sleep", ["30"], b"", timeout=0.4) as c:
        c.wait(10); assert c.killed_by == "timeout" and c.returncode is not None and c.returncode != 0
    with helpers.Child("/bin/sleep", ["30"], b"", idle=0.4) as c:
        c.wait(10); assert c.killed_by == "idle"
    r, token = bound()
    try:
        with helpers.Child("/bin/sleep", ["30"], b"") as c:
            r.cancel.set(); c.wait(10); assert c.killed_by == "stop"
    finally: reading.unbind(token); reading.end(r)
    with helpers.Child("/usr/bin/yes", [], b"", out_cap=5000) as c:
        with pytest.raises(helpers.TooMuch):
            while c.stdout.read(1000): pass
        assert c.killed_by == "too much"
    assert time.perf_counter() - t0 < 10


def test_a_check_number_count_that_says_more_than_the_bytes_that_are_left_is_refused_before_any_list_is_made():
    """The reviewer's finding (2026-11-03): a header that says a thousand million check numbers made a list of that size first (800 bytes of memory for every byte of file)."""
    from ptb_app import sevenzip as Z
    with pytest.raises(Z.Broken): Z._R(b"\x01" + b"\x00" * 16).digests(10 ** 9)                          # "all defined": 4 bytes each
    with pytest.raises(Z.Broken): Z._R(b"\x00" + b"\xff" * 3).digests(10 ** 9)                           # a bit for each: 125 million bytes
    assert Z._R(b"\x01" + b"\x01\x00\x00\x00" * 3).digests(3) == [1, 1, 1]                               # an honest count still reads
    assert Z._R(b"\x00\xa0" + b"\x07\x00\x00\x00" * 2).digests(3) == [7, None, 7]
