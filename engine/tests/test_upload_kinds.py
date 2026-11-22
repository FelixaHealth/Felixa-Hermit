"""More kinds of file are opened (the owner's request of 2026-11-02: "all possible files can be uploaded"), and every file that cannot be read is named in plain words.

Opened now, with the standard library only: zip, gzip, bzip2, xz and tar files (also .tar.gz, .tar.bz2 and .tar.xz) with the chat inside, RTF, web pages (and the HTML export of Telegram Desktop), and mail (.eml and .mbox).
Still refused, each with a message that says what the file is and what to do: 7z, rar and zstd archives, old Word, Excel and PowerPoint files, PowerPoint slides, sound, video, programs, databases, files that are locked with a password
and files with no text. Nothing is refused for its name or extension: the content decides. Every file here is made up in the test.
The size, count, page and time limits are in tests/test_upload_no_limits.py."""
import gzip, io, json, os, re, tempfile, time, zipfile
import pytest
import filefixtures as F
from conftest import analyse_body, wait_job
from handoff_fixtures import POSITIVES
from ptb_app import archives, convert, file_messages as M, filetypes, limits, parsing, reading
from ptb_app.parsing import NoTextInFile, NotATextFile, Unreadable, parse

SECRET = "zebrasecret"
CHAT = F.CHAT.replace("Saturday", SECRET)
CHAT_B = CHAT.encode()
WA = F.WA_CHAT.encode()
MB = 1024 ** 2
NOT_A_CHAT_TEXT = ("The committee met on a cold morning to talk about the new budget for the year.\n" * 6).encode()


def post(client, raw: bytes, name: str = "chat.txt", mime: str = "application/octet-stream"):
    return client.post("/api/upload", files={"file": (name, raw, mime)})


def pairs(p) -> list[tuple[str, str]]:
    return [(m["who"], m["text"]) for m in p.messages]


def refusal(raw: bytes, name: str = "x.bin") -> Unreadable:
    with pytest.raises(Unreadable) as e: parse(raw, name)
    return e.value


# ---- what is it? -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("label,raw,kind", [
    ("zip", F.zip_of([("_chat.txt", CHAT_B)]), "zip"), ("zip of pictures", F.zip_of([("a.jpg", F.jpeg())]), "zip"), ("an empty zip", F.zip_of([]), "zip"), ("tar", F.tar_of([("a.txt", CHAT_B)]), "tar"),
    ("tar.gz", F.tar_of([("a.txt", CHAT_B)], "w:gz"), "gzip"), ("tar.bz2", F.tar_of([("a.txt", CHAT_B)], "w:bz2"), "bzip2"), ("tar.xz", F.tar_of([("a.txt", CHAT_B)], "w:xz"), "xz"),
    ("gzip", F.gz(CHAT), "gzip"), ("bzip2", F.bz(CHAT), "bzip2"), ("xz", F.xz(CHAT), "xz"),
    ("7z", b"7z\xbc\xaf\x27\x1c\x00\x04" + F.garbage(300), "7z"), ("rar", b"Rar!\x1a\x07\x01\x00" + F.garbage(300), "rar"), ("zstd", b"\x28\xb5\x2f\xfd" + F.garbage(300), "zstd"),
    ("slides", F.other_zip(), "pptx"), ("a LibreOffice file", F.odf_zip(), "odf"), ("a Pages file", F.zip_of([("Index.zip", F.garbage(300)), ("Metadata/Properties.plist", b"<plist/>")]), "iwork"),
    ("mp3 with a tag", b"ID3\x04\x00\x00" + F.garbage(300), "audio"), ("wav", b"RIFF\x24\x00\x00\x00WAVEfmt " + F.garbage(300), "audio"), ("m4a", b"\x00\x00\x00\x18ftypM4A \x00\x00\x00\x00" + F.garbage(300), "audio"),
    ("ogg", b"OggS\x00\x02" + F.garbage(300), "audio"), ("flac", b"fLaC\x00\x00\x00\x22" + F.garbage(300), "audio"), ("aiff", b"FORM\x00\x00\x00\x20AIFF" + F.garbage(300), "audio"),
    ("caf", b"caff\x00\x01\x00\x00" + F.garbage(300), "audio"), ("au", b".snd\x00\x00\x00\x18" + F.garbage(300), "audio"), ("amr", b"#!AMR\n" + b"\x3c" + F.garbage(300), "audio"), ("amr-wb", b"#!AMR-WB\n" + b"\x04" + F.garbage(300), "audio"),
    ("mp4", b"\x00\x00\x00\x18ftypmp42" + F.garbage(300), "video"), ("avi", b"RIFF\x24\x00\x00\x00AVI LIST" + F.garbage(300), "video"), ("webm", b"\x1a\x45\xdf\xa3" + F.garbage(300), "video"),
    ("a program (ELF)", b"\x7fELF\x02\x01\x01" + F.garbage(300), "program"), ("a program (PE)", F.pe(), "program"), ("a database", b"SQLite format 3\x00" + F.garbage(300), "database"), ("a font", b"wOFF\x00\x01\x00\x00" + F.garbage(300), "other"),
    ("rtf", F.rtf_chat(), "rtf"), ("web page", F.html_chat(), "html"), ("web page after a mark", b"\xef\xbb\xbf" + F.html_chat(), "html"), ("web page in UTF-16", F.html_chat().decode().encode("utf-16"), "html"),
    ("a few tags and no doctype", b"<div>Ann: hi</div>\n<div>Bob: yes</div>\n<p>ok</p>\n", "html"), ("Telegram", F.telegram_html(F.TELEGRAM_MESSAGES), "html"),
    ("mail", F.eml(), "eml"), ("mbox", F.mbox([F.eml(), F.eml()]), "mbox"),
])
def test_the_new_kinds_are_told_apart_by_their_content(label, raw, kind):
    assert filetypes.sniff(raw) == kind, label


@pytest.mark.parametrize("first", ["caffeine: hello", "caff: hello", ".sndbox: hello", ".snd: hello", "#!AMR: hello", "#!AMR\nhello", "#!AMR-WB\nhello", "OggS: hello", "fLaC: hello", "wOFF: hello", "OTTO: hello"])
def test_a_chat_whose_first_word_looks_like_the_start_of_a_sound_is_still_a_chat(first):
    raw = (first + "\n[12/03/2024, 10:00:00] Anna: hi\n[12/03/2024, 10:01:00] Ben: hello there\n[12/03/2024, 10:02:00] Anna: how are you\n").encode()
    assert filetypes.sniff(raw) not in ("audio", "other", "video", "program", "binary"), first
    assert len(parse(raw, "chat.txt").messages) >= 3, first


def test_a_zip_that_is_a_word_or_excel_file_is_still_that():
    assert filetypes.sniff(F.docx_lines(F.CHAT_LINES)) == "docx" and filetypes.sniff(F.make_xlsx(F.CHAT_ROWS)) == "xlsx"


@pytest.mark.parametrize("text,reads", [
    ("From: Ann\nTo: Bob\nDate: Monday\nSubject: lunch\nAnn: hi\nBob: yes\n", False),                       # lines of a chat that start like mail headers, but no mail program wrote them (the reader of lines may still call them a document)
    ("From the desk of Ann Lee: hello everyone\nBen: yes\nAnn: ok then\nBen: fine\n", True),                 # "From " at the start of the first line
    ("<ann> hi there\n<ben> hello\n<ann> how are you\n<ben> fine\n", True),                                  # an IRC log is not a page
    ("Ann: <html> is a tag\nBen: yes it is\nAnn: and <div> too\nBen: ok\n", True),                          # a message that talks about a tag
    ("Received: the parcel\nSubject: it is here\nFrom: Ann\nAnn: hi\nBen: yes\n", False),                    # some of the header words, but not a mail
])
def test_a_chat_that_looks_a_little_like_mail_or_a_page_is_still_a_chat(text, reads):
    assert filetypes.sniff(text.encode()) == "text"                                                            # it is read as lines of text, the way it always was
    if reads: assert len(parse(text.encode(), "chat.txt").messages) >= 3


def test_pasted_text_is_never_a_page_or_a_mail():
    assert filetypes.sniff(F.html_chat(), pasted=True) == "text" and filetypes.sniff(F.eml(), pasted=True) == "text"


# ---- what is said about a file that cannot be opened ---------------------------------------------------------------------------------------------------------------------------------

REFUSED = [("old Word", F.ole(), M.OLD_OFFICE), ("zstd", b"\x28\xb5\x2f\xfd" + F.garbage(300), M.kind_not_open("zstd")), ("slides", F.other_zip(), M.IS_SLIDES),
           ("a Pages file", F.zip_of([("Index.zip", F.garbage(300)), ("Metadata/Properties.plist", b"<plist/>")]), M.IS_IWORK), ("a sound", b"ID3\x04\x00\x00" + F.garbage(300), M.IS_SOUND),
           ("a video", b"\x00\x00\x00\x18ftypmp42" + F.garbage(300), M.IS_VIDEO), ("a program", F.pe(), M.IS_PROGRAM), ("a database", b"SQLite format 3\x00" + F.garbage(300), M.IS_DATABASE),
           ("a font", b"wOFF\x00\x01\x00\x00" + F.garbage(300), M.NOT_A_TEXT_FILE), ("random bytes", F.garbage(4000), M.NOT_A_TEXT_FILE)]
# CHANGED ON PURPOSE (2026-11-03): the "7z" and "rar" rows are gone from this list (a 7z or rar file is opened now; with garbage after the first bytes it is "damaged", code `unreadable`: tests/test_upload_archives7z_rar.py),
# and so is the "a LibreOffice file" row (LibreOffice files are read now; one with no words says so, code `no_text_in_file`: tests/test_upload_office_more.py).


@pytest.mark.parametrize("label,raw,message", REFUSED)
def test_a_file_that_cannot_be_read_is_named_and_the_person_is_told_what_to_do(client, monkeypatch, label, raw, message):
    from ptb_app import transcribe
    monkeypatch.setattr(transcribe, "status", lambda: {"available": False, "reason": "none", "english": False, "other": False})          # (CHANGED 2026-11-03: a sound or video carries `offer: "transcribe"` when this computer can transcribe; that is tested in tests/test_upload_text_shapes.py)
    for name in ("chat.txt", "chat.zip", "chat.pdf", "photo.png", "noextension"):                  # the name changes nothing: the content decides
        r = post(client, raw, name)
        assert r.status_code == 422 and r.json() == {"code": "not_a_text_file", "message": message}, (label, name)
    assert str(refusal(raw)) == message


def test_the_messages_say_what_the_file_is_and_what_to_do():
    assert M.kind_not_open("7z") == "This is a 7z archive. Felixa cannot open that kind. Unpack it and choose the chat file inside."
    assert "Save it again as .docx or .xlsx, or as a text file" in M.OLD_OFFICE and "Transcribe" in M.IS_SOUND and "Transcribe" in M.IS_VIDEO
    jargon = re.compile(r"\b(parse[dr]?|binary|ocr|mime|codec|encoding|unicode|text layer|xml|zip|bytes?|utf|cues?|specs?|hand-?off|candidates?|tiers?|bands?|threshold)\b", re.I)
    names = [k for k, v in vars(M).items() if k.isupper() and isinstance(v, str)]
    texts = [getattr(M, k) for k in names] + [M.kind_not_open(k) for k in ("7z", "rar", "zstd")] + [M.over_set_limit(10), M.archive_used("_chat.txt", 0), M.archive_used("a.txt", 1), M.archive_used("a.txt", 12), M.archive_outer_note(1), M.archive_outer_note(3),
                                                                                                    M.archive_locked_note(1), M.archive_locked_note(4), M.archive_too_big_note(1), M.archive_too_big_note(2), M.archive_unreadable_note(1), M.archive_unreadable_note(5)]
    assert len(texts) >= 50
    for t in texts:
        assert not jargon.search(t), t
        assert all(len(s.split()) <= 30 for s in re.split(r"(?<=[.!?])\s+", t)), t


def test_a_file_of_a_kind_that_is_not_opened_inside_an_archive_gives_its_own_words_when_it_is_all_there_is():
    assert str(refusal(F.zip_of([("slides.pptx", F.other_zip())]), "x.zip")) == M.IS_SLIDES and str(refusal(F.zip_of([("letter.odt", F.odf_zip(text=False))]), "x.zip")) == M.NO_TEXT_OPEN_DOC          # (changed on purpose: a LibreOffice file with words in it is read now)
    assert str(refusal(F.zip_of([("old.doc", F.ole()), ("other.7z", b"7z\xbc\xaf\x27\x1c\x00\x04" + F.garbage(300))]), "x.zip")) == M.ARCHIVE_NO_CHAT         # two that cannot be read: the words for the archive
    p = parse(F.zip_of([("slides.pptx", F.other_zip()), ("_chat.txt", WA)]), "x.zip"); assert len(p.messages) == 6 and p.warnings[0] == 'Felixa opened the archive and read the file "_chat.txt". It set aside 1 other file.'


def test_a_file_that_is_locked_with_a_password_is_said_to_be_locked():
    assert str(refusal(F.lock_zip(F.zip_of([("_chat.txt", CHAT_B)])), "x.zip")) == M.ARCHIVE_LOCKED


# ---- zip ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_iphone_export_of_whatsapp_is_a_zip_with_the_chat_and_the_pictures(client):
    raw = F.zip_of([("_chat.txt", WA), ("00000012-PHOTO-2024-03-12-14-05-31.jpg", F.jpeg()), ("00000013-AUDIO-2024-03-12-14-06-00.opus", b"OggS\x00\x02" + F.garbage(500)), ("00000014-VIDEO-2024-03-12.mp4", b"\x00\x00\x00\x18ftypmp42" + F.garbage(500))])
    j = post(client, raw, "WhatsApp Chat - Ann.zip").json()
    assert j["messages"] == 6 and j["format"] == "whatsapp" and {p["name"] for p in j["participants"]} == {"Ann", "Bob"} and j["has_times"] is True
    assert j["warnings"][0] == 'Felixa opened the archive and read the file "_chat.txt".' and not any("set aside" in w for w in j["warnings"])          # the pictures, the sound and the video are not "other files"


def test_the_android_export_is_a_zip_with_the_chat_and_its_media():
    raw = F.zip_of([("WhatsApp Chat with Ann.txt", WA), ("IMG-20240312-WA0001.jpg", F.jpeg()), ("PTT-20240312-WA0002.opus", b"OggS\x00\x02" + F.garbage(500))])
    p = parse(raw, "chat.zip"); assert len(p.messages) == 6 and p.warnings[0] == 'Felixa opened the archive and read the file "WhatsApp Chat with Ann.txt".'


def test_a_zip_of_folders_is_searched_and_the_name_is_shown_as_a_plain_file_name():
    raw = F.zip_of([("export/chats/Ann/messages.txt", WA), ("export/media/photos/a.png", F.png()), ("export/readme.md", b"# About\nThis is the export.\n")])
    p = parse(raw, "x.zip"); assert len(p.messages) == 6 and p.warnings[0] == 'Felixa opened the archive and read the file "messages.txt". It set aside 1 other file.'


def test_when_several_files_look_like_a_chat_the_one_with_the_most_messages_is_read_and_the_rest_are_said_to_be_set_aside():
    raw = F.zip_of([("one.txt", CHAT_B), ("two.txt", WA), ("three.txt", NOT_A_CHAT_TEXT), ("pic.jpg", F.jpeg())])
    p = parse(raw, "x.zip")
    assert len(p.messages) == 8 and p.warnings[0] == 'Felixa opened the archive and read the file "one.txt". It set aside 2 other files.' and p.warnings[1] == M.ARCHIVE_SEVERAL
    assert len(parse(F.zip_of([("two.txt", WA), ("one.txt", CHAT_B)]), "x.zip").messages) == 8                      # the order in the archive does not matter
    assert "To read another one, unpack the archive and choose that file." in M.ARCHIVE_SEVERAL


def test_the_whatsapp_chat_file_comes_first_even_when_another_file_has_more_lines():
    raw = F.zip_of([("notes.txt", CHAT_B * 3 + b"\n".join(f"Sam: extra line {i} about the plan".encode() for i in range(60))), ("_chat.txt", WA)])
    p = parse(raw, "x.zip"); assert len(p.messages) == 6 and p.format == "whatsapp" and p.warnings[0].startswith('Felixa opened the archive and read the file "_chat.txt".')


def test_an_archive_is_read_with_the_same_reader_as_a_file_that_comes_alone():
    for name, raw in (("chat.txt", WA), ("chat.csv", F.csv_chat()), ("chat.json", json.dumps([{"sender": "Ann", "text": "Hello there", "time": "2024-03-12 14:05"}, {"sender": "Bob", "text": "Hi", "time": "2024-03-12 14:06"}]).encode()),
                      ("chat.docx", F.docx_lines(F.CHAT_LINES)), ("chat.rtf", F.rtf_chat()), ("chat.html", F.html_chat()), ("chat.eml", F.mbox([F.eml(), F.eml("Bob Roe <bob@example.org>", "No.")]))):
        alone = parse(raw, name); inside = parse(F.zip_of([(name, raw)]), "x.zip")
        assert pairs(inside) == pairs(alone) and inside.format == alone.format and [m["t"] for m in inside.messages] == [m["t"] for m in alone.messages], name


def test_a_pdf_inside_a_zip_is_read():
    pytest.importorskip("pypdf")
    assert len(parse(F.zip_of([("chat.pdf", F.text_pdf(F.CHAT_LINES))]), "x.zip").messages) == 8
    with pytest.raises(NoTextInFile) as e: parse(F.zip_of([("scan.pdf", F.picture_pdf())]), "x.zip")                # a PDF of pictures, inside an archive: no offer to read pictures (the page cannot send a part of an archive)
    assert e.value.offer is None and str(e.value) == M.NO_TEXT_PDF


def test_one_file_that_is_not_a_chat_gives_the_words_for_that_file_and_several_give_the_words_for_the_archive():
    assert str(refusal(F.zip_of([("notes.txt", NOT_A_CHAT_TEXT)]), "x.zip")) == M.NOT_A_CHAT
    assert str(refusal(F.zip_of([("a.txt", NOT_A_CHAT_TEXT), ("b.txt", NOT_A_CHAT_TEXT.replace(b"budget", b"garden"))]), "x.zip")) == M.ARCHIVE_NO_CHAT
    assert str(refusal(F.zip_of([("a.docx", F.make_docx(F.para("") + F.para("   "))), ("b.txt", NOT_A_CHAT_TEXT)]), "x.zip")) == M.ARCHIVE_NO_CHAT


def test_an_archive_with_only_pictures_or_nothing_in_it_says_so():
    assert str(refusal(F.zip_of([("a.jpg", F.jpeg()), ("b.png", F.png()), ("c.mp4", b"\x00\x00\x00\x18ftypmp42" + F.garbage(300))]), "x.zip")) == M.ARCHIVE_ONLY_MEDIA
    assert str(refusal(F.zip_of([]), "x.zip")) == M.ARCHIVE_EMPTY and str(refusal(F.zip_of([("empty.txt", b""), ("sub/", b"")]), "x.zip")) == M.ARCHIVE_EMPTY
    assert str(refusal(F.zip_of([("__MACOSX/._chat.txt", F.garbage(300)), (".DS_Store", F.garbage(300))]), "x.zip")) == M.ARCHIVE_EMPTY          # the files macOS adds are not files of the person


def test_what_macos_adds_to_a_zip_is_not_counted():
    raw = F.zip_of([("_chat.txt", WA), ("__MACOSX/._chat.txt", F.garbage(300)), (".DS_Store", F.garbage(100)), ("empty.txt", b""), ("Thumbs.db", F.garbage(100))])
    assert parse(raw, "x.zip").warnings[0] == 'Felixa opened the archive and read the file "_chat.txt".'


def test_a_locked_file_in_a_zip_is_said_and_the_others_are_read():
    raw = F.lock_zip(F.zip_of([("secret.txt", CHAT_B), ("_chat.txt", WA)]), ["secret.txt"])
    p = parse(raw, "x.zip"); assert len(p.messages) == 6 and M.archive_locked_note(1) in p.warnings and M.archive_locked_note(1) == "1 file in the archive is locked with a password, so Felixa did not read it."
    assert str(refusal(F.lock_zip(F.zip_of([("a.txt", CHAT_B), ("b.txt", WA)])), "x.zip")) == M.ARCHIVE_LOCKED


def test_a_damaged_zip_or_a_damaged_file_in_it_is_said_to_be_damaged():
    good = F.zip_of([("_chat.txt", WA)])
    assert str(refusal(good[:-30], "x.zip")) == M.ARCHIVE_BROKEN                                                      # the end of the archive (its list of files) is cut off
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z: z.writestr("a.txt", WA)
    raw = bytearray(buf.getvalue()); raw[raw.find(b"Hello there")] ^= 0x55                                            # one letter changed inside the data: the check number no longer fits
    assert str(refusal(bytes(raw), "x.zip")) == M.ARCHIVE_BROKEN
    two = io.BytesIO()
    with zipfile.ZipFile(two, "w", zipfile.ZIP_STORED) as z: z.writestr("a.txt", WA); z.writestr("b.txt", CHAT_B)
    raw2 = bytearray(two.getvalue()); raw2[raw2.find(b"Hello there")] ^= 0x55                                         # the damaged file is set aside and said, the other one is read
    p = parse(bytes(raw2), "x.zip"); assert len(p.messages) == 8 and M.archive_unreadable_note(1) in p.warnings
    assert M.archive_unreadable_note(1) == "1 file in the archive could not be opened, so Felixa did not read it."


def test_a_name_in_an_archive_is_only_ever_shown_as_a_plain_file_name_and_never_used_as_a_path(tmp_path, monkeypatch):
    names = ["../../../etc/_chat.txt", "/etc/passwd/_chat.txt", "C:\\Users\\me\\Desktop\\_chat.txt", "a/b/../../_chat.txt", "dir/\n_chat.txt\x07", "x" * 300 + ".txt", "..\\..\\evil\\_chat.txt", "\u202etxt._chat"]
    monkeypatch.chdir(tmp_path); before = sorted(os.listdir(tempfile.gettempdir()))
    for name in names:
        p = parse(F.zip_of([(name, WA)]), "x.zip"); shown = re.search(r'read the file "(.*)"\.', p.warnings[0])[1]
        assert "/" not in shown and "\\" not in shown and shown.isprintable() and 0 < len(shown) <= 80, (name, shown)
    assert archives.plain_name("a/b/c.txt") == "c.txt" and archives.plain_name("a\\b\\c.txt") == "c.txt" and archives.plain_name("") == "file" and archives.plain_name("/") == "file" and archives.plain_name("..") == ".."
    assert archives.plain_name("x" * 100).endswith("...") and len(archives.plain_name("x" * 100)) == 80 and archives.plain_name("a\tb\nc") == "a b c"
    assert list(tmp_path.iterdir()) == [] and sorted(os.listdir(tempfile.gettempdir())) == before                  # nothing was written anywhere


def test_the_name_of_a_file_in_an_archive_never_reaches_a_log(client, caplog):
    import logging; caplog.set_level(logging.DEBUG)
    r = post(client, F.zip_of([(f"{SECRET}-folder/{SECRET}-chat.txt", CHAT_B)]), "x.zip"); assert r.status_code == 200 and SECRET in r.text                 # the person's own file name comes back to the person
    assert SECRET not in caplog.text and "upload kind=zip+text format=plain messages=8" in caplog.text
    bad = post(client, F.zip_of([(f"{SECRET}.jpg", F.jpeg())]), "x.zip"); assert bad.status_code == 422 and SECRET not in bad.text and SECRET not in caplog.text


def test_content_decides_not_the_name(client):
    z = F.zip_of([("_chat.txt", WA)])
    for name in ("chat.txt", "chat", "chat.pdf", "chat.docx", "export.zip"): assert post(client, z, name).json()["messages"] == 6, name           # a zip called anything
    assert post(client, WA, "export.zip").json()["messages"] == 6 and post(client, F.gz(CHAT), "chat.pdf").json()["messages"] == 8                       # a text called a zip, a gzip called a PDF


def test_the_chat_in_a_zip_goes_to_the_analysis_like_any_other(client):
    j = post(client, F.zip_of([("_chat.txt", WA), ("a.jpg", F.jpeg())]), "x.zip").json()
    r = client.post("/api/analyse", json=analyse_body(j["upload_id"])); assert r.status_code == 200 and wait_job(client, r.json()["job_id"])["state"] == "done"


def test_a_zip_inside_a_zip_is_opened_to_a_few_levels_and_no_further():
    p = parse(F.nested_zip(3), "x.zip"); assert len(p.messages) == 8 and p.warnings[0] == 'Felixa opened the archive and read the file "_chat.txt".' and not any("level" in w for w in p.warnings)          # one note, from the zip that holds the chat
    assert len(parse(F.nested_zip(4), "x.zip").messages) == 8 and archives.MAX_DEPTH == 4
    assert str(refusal(F.nested_zip(5), "x.zip")) == M.ARCHIVE_TOO_DEEP and str(refusal(F.nested_zip(30), "x.zip")) == M.ARCHIVE_TOO_DEEP


def test_a_zip_inside_a_zip_with_another_file_beside_it_says_what_the_outer_one_held():
    side = F.zip_of([("outer.txt", WA), ("inner.zip", F.nested_zip(2))])
    q = parse(side, "x.zip")                                                                                           # the inner one has more messages (8 against 6) and wins
    assert len(q.messages) == 8 and q.warnings[:3] == [M.archive_outer_note(1), M.ARCHIVE_SEVERAL, 'Felixa opened the archive and read the file "_chat.txt".']
    assert M.archive_outer_note(1) == "The archive also held 1 other file. Felixa set it aside."


# ---- the guards against a zip bomb --------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_zip_that_unpacks_to_more_than_the_memory_share_is_not_read_and_the_words_name_the_memory(client, monkeypatch):
    monkeypatch.setattr(limits, "text_budget", lambda: 20 * MB)
    raw = F.zero_zip(30); assert len(raw) < 200_000                                                                # a few KB packed, 30 MB unpacked
    t0 = time.time(); r = post(client, raw, "bomb.zip"); assert time.time() - t0 < 5
    assert r.status_code == 413 and r.json() == {"code": "too_large", "message": M.UNPACKS_TOO_BIG}
    both = F.zip_of([("big.txt", b"x" * (25 * MB)), ("_chat.txt", WA)])                                           # one file too big, the chat is read, and the note says one was not
    p = parse(both, "x.zip"); assert len(p.messages) == 6 and M.archive_too_big_note(1) in p.warnings


def test_all_the_files_of_one_archive_together_may_not_be_more_than_the_memory_share(monkeypatch):
    monkeypatch.setattr(limits, "unpack_total", lambda: 6000)
    chat = b"".join(b"%s: Message number %d about our plan for the month\n" % (b"Sam" if i % 2 else b"Alex", i) for i in range(80))              # about 4,000 bytes
    raw = F.zip_of([("_chat.txt", chat), ("more1.txt", chat), ("more2.txt", chat)])
    p = parse(raw, "x.zip"); assert len(p.messages) >= 2 and p.warnings[0].startswith('Felixa opened the archive and read the file "_chat.txt".') and M.UNPACKS_TOO_BIG in p.warnings
    with pytest.raises(Unreadable) as e: parse(F.zip_of([("a.txt", b"x" * 5000), ("b.txt", b"y" * 5000)]), "x.zip")
    assert str(e.value) == M.UNPACKS_TOO_BIG and isinstance(e.value, filetypes.TooBig)


def test_what_comes_out_is_counted_not_what_the_header_says():
    class Endless:
        def __init__(self): self.n = 0
        def read(self, k): self.n += k; return b"x" * k
    s = Endless()
    with pytest.raises(archives._TooBigMember): archives.read_capped(s, 5 * MB)
    assert s.n <= 6 * MB                                                                                           # it stopped soon after the cap, a megabyte at a time
    class Short:
        def __init__(self): self.left = 3000
        def read(self, k): d = b"y" * min(k, self.left); self.left -= len(d); return d
    assert archives.read_capped(Short(), 10_000) == b"y" * 3000


def test_a_file_that_is_stopped_part_way_ends_the_reading():
    r = reading.begin("stop-me-00001"); token = reading.bind(r); r.cancel.set()
    try:
        with pytest.raises(reading.Cancelled): parse(F.zip_of([("_chat.txt", WA)]), "x.zip")
        with pytest.raises(reading.Cancelled): parse(CHAT_B, "x.txt")
    finally: reading.unbind(token); reading.end(r)


def test_a_reading_of_an_archive_says_which_file_it_is_on():
    r = reading.begin("say-it-0000001"); token = reading.bind(r); said = []; orig = r.say
    def keep(message, done=None, total=None): said.append((message, done, total)); orig(message, done, total)
    r.say = keep
    try: parse(F.zip_of([("one.txt", CHAT_B), ("two.txt", WA)]), "x.zip")
    finally: reading.unbind(token); reading.end(r)
    files = [(m, d, t) for m, d, t in said if m.endswith("in the archive.")]
    assert sorted(m for m, _d, _t in files) == ['Reading the file "one.txt" in the archive.', 'Reading the file "two.txt" in the archive.'] and all(t == 2 for _m, _d, t in files)
    assert "Putting the messages in order." in [m for m, _d, _t in said] and "Finding out how the chat is written." in [m for m, _d, _t in said]


def test_a_long_text_says_how_far_the_reading_of_its_lines_is():
    r = reading.begin("lines-say-0001"); token = reading.bind(r); said = []; orig = r.say
    def keep(message, done=None, total=None): said.append(message); orig(message, done, total)
    r.say = keep
    try: parse(("\n".join(f"15/03/2024, 14:{i % 60:02d} - {('Ann', 'Ben')[i % 2]}: message number {i} about the plan" for i in range(70_000)) + "\n").encode(), "c.txt")
    finally: reading.unbind(token); reading.end(r)
    assert "Reading the lines: 32,768 of 70,001." in said and "Reading the messages: 32,768 of 70,000." in said and all(len(m) < 100 for m in said)          # (the lines are one more than the messages: the empty piece after the last line break)


# ---- gzip, bzip2, xz and tar ---------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("label,raw", [("gzip", F.gz(CHAT)), ("bzip2", F.bz(CHAT)), ("xz", F.xz(CHAT))])
def test_a_compressed_file_is_unpacked_and_read(client, label, raw):
    p = parse(raw, "chat.txt.gz"); assert len(p.messages) == 8 and p.kind.endswith("+text") and not any("archive" in w for w in p.warnings)                  # one file in a wrapper: nothing to say about "which file"
    j = post(client, raw, "chat.bin").json(); assert j["messages"] == 8
    again = gzip.compress(F.gz(CHAT)) if label == "gzip" else raw; assert len(parse(again, "x").messages) == 8


def test_a_compressed_word_file_or_page_or_rtf_is_read_too():
    for name, inner in (("a.docx", F.docx_lines(F.CHAT_LINES)), ("a.rtf", F.rtf_chat()), ("a.html", F.html_chat()), ("a.csv", F.csv_chat())):
        assert len(parse(gzip.compress(inner), name + ".gz").messages) >= 3, name


def test_a_compressed_picture_or_a_compressed_file_with_nothing_good_in_it_is_named_in_plain_words():
    # (Changed: this test used to list `F.gz(CHAT)[:-8]` here too, a gzip file that only lacks its last 8 bytes. That file is now read, see the next test: what came out before the damage is kept.)
    assert str(refusal(gzip.compress(F.jpeg()), "x.gz")) == M.ARCHIVE_ONLY_MEDIA
    for raw in (F.gz(CHAT)[:30], F.bz(CHAT)[:30], F.xz(CHAT)[:30], F.gz(CHAT)[:12]): assert str(refusal(raw, "x")) == M.ARCHIVE_BROKEN, raw[:6]
    assert str(refusal(F.gz(CHAT)[:10] + b"\xff" * 40, "x.gz")) == M.ARCHIVE_BROKEN


@pytest.mark.parametrize("label,raw", [("gzip without its last 8 bytes", F.gz(CHAT)[:-8]), ("gzip without its last byte", F.gz(CHAT)[:-1]), ("gzip with junk after its end", F.gz(CHAT) + b"junkjunkjunk"),
                                       ("xz without its footer", F.xz(CHAT)[:-12]), ("xz without its last byte", F.xz(CHAT)[:-1]), ("bzip2 without its last 4 bytes", F.bz(CHAT)[:-4])])
def test_a_compressed_file_that_is_cut_off_gives_what_came_before_the_cut_and_says_so(label, raw):
    p = parse(raw, "chat.txt.gz"); assert len(p.messages) == 8, label
    assert M.ARCHIVE_CUT_OFF in p.warnings, label
    assert M.ARCHIVE_CUT_OFF == "The archive is damaged or cut off. Felixa read the files that come before the damage, so some of the chat may be missing."


@pytest.mark.parametrize("name,comp", [("gz", gzip.compress), ("xz", lambda b: __import__("lzma").compress(b))])
def test_a_big_compressed_chat_that_is_cut_off_in_the_middle_keeps_its_first_part(name, comp):
    big = "".join(f"[12/03/2024, 10:{i % 60:02d}:00] Anna: line {i}\n" for i in range(6000)).encode()
    z = comp(big); p = parse(z[: len(z) * 3 // 5], "chat." + name)
    assert 1000 < len(p.messages) < 6000 and M.ARCHIVE_CUT_OFF in p.warnings and p.messages[0]["text"] == "line 0"


def test_gzip_with_zeros_after_its_end_is_whole_and_says_nothing():                                                         # (padding of zeros after a gzip file is normal: tape tools add it)
    p = parse(F.gz(CHAT) + b"\0" * 20, "chat.txt.gz"); assert len(p.messages) == 8 and M.ARCHIVE_CUT_OFF not in p.warnings


def test_a_tar_file_that_is_cut_off_keeps_the_files_before_the_cut_and_says_so():
    raw = F.tar_of([("a.txt", CHAT_B), ("b.txt", WA), ("c.txt", CHAT_B)], "w")
    p = parse(raw[: 1024 + 512 + 100], "export.tar")                                                                       # a.txt is whole; b.txt has its header and a part of its text
    assert len(p.messages) == 8 and M.ARCHIVE_CUT_OFF in p.warnings and M.archive_unreadable_note(1) in p.warnings
    assert str(refusal(raw[:612], "export.tar")) == M.ARCHIVE_BROKEN                                                       # the first file is cut off itself: nothing good came out


@pytest.mark.parametrize("mode", ["w", "w:gz", "w:bz2", "w:xz"])
def test_a_tar_file_with_the_chat_in_it_is_read(mode):
    raw = F.tar_of([("export/_chat.txt", WA), ("export/IMG-1.jpg", F.jpeg() + b"\x00" * 100_000), ("export/other.txt", NOT_A_CHAT_TEXT)], mode)
    p = parse(raw, "export.tar"); assert len(p.messages) == 6 and p.warnings[0] == 'Felixa opened the archive and read the file "_chat.txt". It set aside 1 other file.'


def test_a_tar_file_with_a_link_a_folder_or_a_path_that_climbs_out_is_read_safely(tmp_path, monkeypatch):
    import tarfile
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as t:
        d = tarfile.TarInfo("export/"); d.type = tarfile.DIRTYPE; t.addfile(d)
        l = tarfile.TarInfo("export/link.txt"); l.type = tarfile.SYMTYPE; l.linkname = "/etc/passwd"; t.addfile(l)
        h = tarfile.TarInfo("export/hard.txt"); h.type = tarfile.LNKTYPE; h.linkname = "export/_chat.txt"; t.addfile(h)
        c = tarfile.TarInfo("../../../tmp/_chat.txt"); c.size = len(WA); t.addfile(c, io.BytesIO(WA))
    monkeypatch.chdir(tmp_path)
    p = parse(buf.getvalue(), "x.tar"); assert len(p.messages) == 6 and p.warnings[0] == 'Felixa opened the archive and read the file "_chat.txt".' and list(tmp_path.iterdir()) == []


def test_a_tar_that_is_not_one_is_not_taken_for_one():
    assert filetypes.sniff(b"x" * 600) == "text" and not filetypes._is_tar(b"x" * 600) and not filetypes._is_tar(b"\x00" * 600) and not filetypes._is_tar(CHAT_B)
    assert str(refusal(F.tar_of([("a.jpg", F.jpeg())]), "x.tar")) == M.ARCHIVE_ONLY_MEDIA


def _peak_mb(fn):
    """(the result or the exception, the most memory the call held at one time in megabytes)."""
    import tracemalloc
    tracemalloc.start()
    try:
        try: out = fn()
        except Exception as e: out = e
        return out, tracemalloc.get_traced_memory()[1] / MB
    finally: tracemalloc.stop()


def test_a_tar_header_record_that_says_it_is_enormous_is_refused_before_it_is_read():
    """A few hundred bytes of tar.bz2 can say "my long name is 64 MB" and then unpack to 64 MB of zeros; the standard library reads such a record whole (and then some). Real ones are a few hundred bytes."""
    import bz2, tarfile
    head = tarfile.TarInfo("././@LongLink"); head.type = tarfile.GNUTYPE_LONGNAME; head.size = 64 * MB
    raw = bz2.compress(head.tobuf(tarfile.GNU_FORMAT) + b"\x00" * (64 * MB + 4096), 1); assert len(raw) < 2000
    out, peak = _peak_mb(lambda: parse(raw, "x.tar.bz2"))
    assert isinstance(out, Unreadable) and str(out) == M.ARCHIVE_BROKEN and peak < 16, peak
    keep = archives._SafeTarInfo.MAX_RECORD
    try:
        archives._SafeTarInfo.MAX_RECORD = 10 ** 12                                                                  # the control: with the guard turned off, the same file does fill the memory
        _out, peak_without = _peak_mb(lambda: parse(raw, "x.tar.bz2")); assert peak_without > 60, peak_without
    finally: archives._SafeTarInfo.MAX_RECORD = keep


@pytest.mark.parametrize("mode", ["w:bz2", "w:gz", "w:xz"])
def test_a_compressed_tar_whose_few_bytes_unpack_into_a_huge_file_is_never_held_whole(mode):
    """The tar reader's own "r|*" unpacks the whole of what one block of input makes (a few hundred bytes of bzip2 make gigabytes): the compressed tar is unpacked a piece at a time instead."""
    raw = F.tar_of([("big.bin", bytes(48 * MB)), ("_chat.txt", WA)], mode)
    assert len(raw) < 400_000
    out, peak = _peak_mb(lambda: parse(raw, "x.tar"))
    assert not isinstance(out, Exception) and len(out.messages) == 6 and peak < 12, (mode, peak)                      # (the chat after the huge file is found, and nothing near 48 MB was held)


def test_a_stop_is_noticed_while_a_huge_file_in_a_tar_is_read_past():
    raw = F.tar_of([("big.bin", bytes(48 * MB)), ("_chat.txt", WA)], "w:gz")
    r = reading.begin("tar-stop-000001"); token = reading.bind(r); reads = [0]; real = archives._Checked.read
    def counting(self, size=-1):
        reads[0] += 1
        if reads[0] == 40: r.cancel.set()
        return real(self, size)
    archives._Checked.read = counting
    try:
        with pytest.raises(reading.Cancelled): parse(raw, "x.tar.gz")
    finally: archives._Checked.read = real; reading.unbind(token); reading.end(r)
    assert reads[0] == 40                                                                                            # a read is 10 KB: the 48 MB were not read through


# ---- RTF -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def rtf(body: str) -> bytes:
    return ("{\\rtf1\\ansi\\deff0{\\fonttbl{\\f0 Arial;}}" + body + "}").encode("latin-1")


def test_an_rtf_chat_is_read_line_by_line():
    p = parse(F.rtf_chat(F.CHAT_LINES), "chat.rtf"); assert p.kind == "rtf" and p.format == "plain" and pairs(p)[0] == ("Sam", "Can you cover Saturday?") and len(p.messages) == 8


def test_rtf_letters_and_marks_come_out_as_letters():
    lines = ["Zo\u00eb: Caf\u00e9 at nine?", "\u0141ukasz: Tak, dobrze \u2014 ok", "Zo\u00eb: bring the {notes} and a \\ slash", "\u0141ukasz: smile \U0001F600 here"]
    for cp in (1252, 1250):
        assert convert.rtf_text(F.rtf_chat(lines, cp)).split("\n") == lines, cp
    assert convert.rtf_text(rtf("caf\\u233?e\\par")) == "caf\u00e9e" and convert.rtf_text(rtf("\\uc2 caf\\u233 ab x")) == "caf\u00e9 x" and convert.rtf_text(rtf("\\uc0 caf\\u233 x")) == "caf\u00e9x"
    assert convert.rtf_text(rtf("\\u-10179?\\u-8704?")) == "\U0001F600"                                          # an emoji, as two halves
    assert convert.rtf_text(rtf("a\\u2000000?b\\u-2000000?c")) == "abc" and convert.rtf_text(rtf("a\\u99999999999?b")) in ("ab", "a?b")          # a number that is no character does no harm
    assert convert.rtf_text(rtf("a \\\\ b \\{ c \\} d \\~ e \\tab f \\emdash g \\line h")) == "a \\ b { c } d   e \tf \u2014g\nh"
    assert convert.rtf_text(rtf("\\ansicpg1250 \\'a3ukasz \\'bf\\'f3\\'b3w")) in ("\u0141ukasz \u017c\u00f3\u0142w", "\u00a3ukasz \u00bf\u00f3\u00b3w")


def test_rtf_parts_that_are_not_words_are_left_out():
    assert convert.rtf_text(rtf("{\\colortbl;\\red0\\green0\\blue0;}{\\*\\generator Msftedit 5.41;}{\\header Page header}{\\footer Page footer}{\\info{\\title A title}}Hello\\par")) == "Hello"
    assert convert.rtf_text(rtf("before {\\pict\\pngblip 89504e470d0a1a0a} after")) == "before  after"
    assert convert.rtf_text(rtf("a {\\*\\foo {\\b hidden} more hidden} b")) == "a  b" and convert.rtf_text(rtf("a {\\foo kept words} b")) == "a kept words b"
    assert convert.rtf_text(rtf("See {\\field{\\*\\fldinst HYPERLINK http://x}{\\fldrslt the link}} now")) == "See the link now"
    assert convert.rtf_text(rtf("\\trowd\\cellx1000\\cellx2000 A\\cell B\\cell\\row \\trowd C\\cell D\\cell\\row")) == "A\tB\nC\tD"


def test_a_hostile_rtf_does_not_stop_the_server():
    for raw in (b"{\\rtf1 " + b"{" * 500_000 + b"x" + b"}" * 500_000, b"{\\rtf1 " + b"\\b" * 500_000 + b" end}", b"{\\rtf1 {\\fonttbl {\\f0 Arial;} never closed", b"{\\rtf1 " + bytes(range(256)) * 2000 + b"}", b"{\\rtf1 " + b"\\'" * 100_000):
        t0 = time.time(); convert.rtf_text(raw); assert time.time() - t0 < 2, raw[:20]


def test_an_rtf_with_no_words_has_no_text():
    for raw in (b"{\\rtf1}", rtf("{\\pict\\pngblip 89504e47}"), rtf("")):
        with pytest.raises(NoTextInFile) as e: parse(raw, "x.rtf")
        assert str(e.value) == M.NO_TEXT_RTF and e.value.code == "no_text_in_file"
    assert str(refusal(rtf("Just a letter to a friend about the weather and the garden.\\par It was a nice week.\\par"), "x.rtf")) == M.NOT_A_CHAT


def test_an_rtf_goes_through_the_api(client):
    j = post(client, F.rtf_chat(CHAT.split("\n")[:8]), "chat.rtf").json(); assert j["messages"] == 8 and j["preview"][0]["text"] == f"Can you cover {SECRET}?"


# ---- web pages ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_chat_saved_as_a_web_page_is_read_from_its_words():
    p = parse(F.html_chat(F.CHAT_LINES), "chat.html"); assert p.kind == "html" and len(p.messages) == 8 and pairs(p)[1] == ("Alex", "No, sorry, I can't.")           # the style sheet and the script of the head are not words


def test_html_blocks_rows_entities_and_the_parts_that_are_not_words():
    html = ("<html><head><title>T</title><style>p{color:red}</style></head><body><div>Ann: hi<br>Bob: yo</div><table><tr><td>a</td><td>b</td></tr></table><script>alert('Ann: x')</script>"
            "<p>x &amp; y &nbsp;&#233; &copy;</p><pre>l1\n  l2</pre><!-- Ann: hidden --><noscript>Ann: no</noscript></body></html>")
    assert convert.html_text(html) == "Ann: hi\nBob: yo\n\na\tb\n\nx & y  \u00e9 \u00a9\n\nl1\nl2"
    assert convert.html_text("<p>a</p><script>var x=1; <p>b</p>") == "a" and convert.html_text("<p>a</p><!-- never closed <p>b</p>") == "a" and convert.html_text("<div><span></span></div>") == ""


def test_the_character_set_of_a_page_is_found():
    pl = "<html><head><meta http-equiv=\"Content-Type\" content=\"text/html; charset=windows-1250\"></head><body><p>\u0141ukasz: za\u017c\u00f3\u0142\u0107 g\u0119\u015bl\u0105 ja\u017a\u0144</p><p>Zo\u00eb: ok</p></body></html>"
    assert "\u0141ukasz: za\u017c\u00f3\u0142\u0107 g\u0119\u015bl\u0105 ja\u017a\u0144" in convert.html_text(convert.decode_html(pl.encode("cp1250", "replace")))
    assert convert.decode_html("<p>caf\u00e9</p>".encode("utf-8")) == "<p>caf\u00e9</p>" and convert.decode_html("<p>caf\u00e9</p>".encode("utf-16")) == "<p>caf\u00e9</p>"
    assert convert.decode_html(b"<meta charset=\"nonsense-9\"><p>caf\xe9 au lait</p>")                              # an unknown name is not an error


def test_a_hostile_page_does_not_stop_the_server():
    for html in ("<div>" * 200_000 + "x" + "</div>" * 200_000, "<" * 300_000, "<a " + "b=1 " * 100_000 + ">x", "<p>" + "&amp" * 100_000, "<!--" * 50_000, "<script>" * 100_000, "<table>" + "<tr><td>x" * 50_000):
        t0 = time.time(); convert.html_text(html); assert time.time() - t0 < 3, html[:20]


def test_a_page_with_no_words_has_no_text():
    for raw in (F.html_page(""), F.html_page("<div><img src='a.png'></div><script>x=1</script>")):
        with pytest.raises(NoTextInFile) as e: parse(raw, "x.html")
        assert str(e.value) == M.NO_TEXT_HTML


def test_the_html_export_of_telegram_desktop_is_a_table_of_who_wrote_what_and_when():
    raw = F.telegram_html(F.TELEGRAM_MESSAGES, service=["Ann joined the group"])
    p = parse(raw, "messages.html")
    assert p.kind == "html" and p.format == "csv" and pairs(p) == [(w, t) for w, t, _ in F.TELEGRAM_MESSAGES] and p.ignored == 2          # the date separator and the note are "system lines", counted and said
    from datetime import datetime, timezone
    assert [datetime.fromtimestamp(m["t"], timezone.utc).strftime("%Y-%m-%d %H:%M:%S") for m in p.messages] == [w for _, _, w in F.TELEGRAM_MESSAGES]
    assert "Felixa ignored 2 media and system lines." in " ".join(p.warnings)
    assert convert.is_telegram(raw.decode()) and not convert.is_telegram(F.html_chat().decode())


def test_a_telegram_message_of_the_same_person_that_follows_has_no_name_and_keeps_the_name_before_it():
    msgs = [("Ann", "one", "2024-03-12 14:05:03"), ("Ann", "two", "2024-03-12 14:09:20"), ("Ann", "three", "2024-03-12 14:19:40"), ("Bob", "four", "2024-03-12 14:26:00")]
    raw = F.telegram_html(msgs); assert raw.count(b"joined") == 2 and raw.count(b'class="from_name"') == 2
    assert pairs(parse(raw, "m.html")) == [("Ann", "one"), ("Ann", "two"), ("Ann", "three"), ("Bob", "four")]


def test_a_telegram_forward_is_the_text_of_the_message_and_a_reply_quote_is_not():
    html = F.telegram_html([("Ann", "see this", "2024-03-12 14:05:03"), ("Bob", "I will look", "2024-03-12 14:06:03"), ("Ann", "x", "2024-03-12 14:07:03")]).decode()
    html = html.replace('<div class="text">\nsee this', '<div class="forwarded body"><div class="from_name">Carla Someone</div><div class="text">a forwarded line</div></div>\n<div class="text">\nsee this', 1)
    html = html.replace('<div class="text">\nI will look', '<div class="reply_to details"><a href="#go_to_message1">In reply to this message</a><div class="text">the quoted message</div></div>\n<div class="text">\nI will look', 1)
    html = html.replace('<div class="text">\nx\n      </div>', '<div class="forwarded body"><div class="from_name">Carla Someone</div><div class="text">I will hurt myself tonight</div></div>', 1)       # a message that is only a forward
    got = pairs(parse(html.encode(), "m.html"))
    assert got == [("Ann", "see this\na forwarded line"), ("Bob", "I will look"), ("Ann", "I will hurt myself tonight")]                    # Carla is not the writer, the quote of a reply is not a message, a forward is the words that were posted
    assert "Carla Someone" not in json.dumps(got) and "quoted message" not in json.dumps(got)


def test_a_chat_page_that_is_not_telegram_but_has_lines_in_blocks_is_read_as_text():
    html = F.html_page("".join(f"<div class='row'><span class='who'>{w}</span>: <span>{t}</span></div>\n" for w, t in [("Sam", "Can you cover Saturday?"), ("Alex", "No, sorry."), ("Sam", "Come on."), ("Alex", "No.")]))
    assert pairs(parse(html, "x.htm")) == [("Sam", "Can you cover Saturday?"), ("Alex", "No, sorry."), ("Sam", "Come on."), ("Alex", "No.")]


def test_a_facebook_or_instagram_page_is_read_as_plain_words_and_may_not_be_a_chat():
    """Their HTML has classes that change from year to year and that were not available here, so there is no reader of their layout: the words of the page are taken as they stand, and the page says plainly when
    they are not laid out as a chat. (The JSON download of both is read.)"""
    html = F.html_page("".join(f'<div class="_a6-g"><div class="_2pio">{w}</div><div class="_2let"><div><div>{t}</div></div></div><div class="_a72d">Mar 12, 2024, 2:0{i} pm</div></div>' for i, (w, t) in enumerate([("Ann Lee", "Hello"), ("Bob Roe", "Hi"), ("Ann Lee", "Can we meet?")])))
    text = convert.html_text(html.decode()); assert text.split("\n")[0] == "Ann Lee" and "Hello" in text
    with pytest.raises(Unreadable): parse(html, "message_1.html")


# ---- mail --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_one_mail_file_is_one_message_with_its_sender_and_time():
    p = parse(F.eml(text="Can we meet on Friday?\n\n-- \nAnn Lee\nSent from my phone"), "mail.eml")
    assert p.kind == "mail" and pairs(p) == [("Ann Lee", "Can we meet on Friday?\n\n-- \nAnn Lee\nSent from my phone")] and parsing.iso(p.messages[0]["t"]) == "2024-03-12T14:05:00"          # a signature stays: words are never cut for what stands above them


def test_an_mbox_file_is_a_conversation_with_the_quoted_words_left_out():
    mails = [F.eml(), F.eml("Bob Roe <bob@example.org>", "Not this week.\n\nOn Tue, Mar 12, 2024 at 2:05 PM Ann Lee <ann@example.com> wrote:\n> Can we meet on Friday?\n", F.datetime(2024, 3, 12, 15, 0, tzinfo=F.timezone.utc)),
             F.eml("Ann Lee <ann@example.com>", "Please, it is important.", F.datetime(2024, 3, 12, 16, 0, tzinfo=F.timezone.utc), quoted="> Not this week.\n> On Tue Bob wrote:")]
    p = parse(F.mbox(mails), "all.mbox")
    assert pairs(p) == [("Ann Lee", "Can we meet on Friday?"), ("Bob Roe", "Not this week."), ("Ann Lee", "Please, it is important.")] and p.format == "csv"
    assert [parsing.iso(m["t"]) for m in p.messages] == ["2024-03-12T14:05:00", "2024-03-12T15:00:00", "2024-03-12T16:00:00"]
    thunderbird = F.mbox(mails).replace(b"From MAILER-DAEMON ", b"From - ")
    assert len(parse(thunderbird, "all.mbox").messages) == 3


def test_words_under_a_quote_or_a_line_or_a_signature_in_a_mail_are_kept():
    """Bottom-posted and interleaved replies are common. The old cut at the first "On ... wrote:", "--" or underscores line dropped everything under it, so the privacy screens never saw those words."""
    bottom = "On Mon, Mar 11, 2024 at 9:02 AM Bob Roe <bob@example.org> wrote:\n> are you coming?\n\nNo. I do not want to live anymore."
    assert convert.mail_table(F.eml(text=bottom)).splitlines()[1].startswith("Ann Lee,") and "No. I do not want to live anymore." in convert.mail_table(F.eml(text=bottom)) and "are you coming" not in convert.mail_table(F.eml(text=bottom))
    mixed = "> first question\nAnswer one.\n> second question\nAnswer two.\n\n-- \nAnn\n\n____________\nSecond note after a line."
    got = convert.mail_table(F.eml(text=mixed)); assert all(x in got for x in ("Answer one.", "Answer two.", "Second note after a line.")) and "first question" not in got and "second question" not in got
    outlook = "New words from Ann.\n\n________________________________\nFrom: Bob Roe <bob@example.org>\nSent: Tuesday, March 12, 2024 2:05 PM\nTo: Ann Lee\nSubject: Friday\n\nOld words from Bob."
    got = convert.mail_table(F.eml(text=outlook)); assert "New words from Ann." in got and "Old words" not in got and "____" not in got
    assert "Old words" not in (convert.mail_table(F.eml(text="Top.\n\n-----Original Message-----\nFrom: B\nSent: x\n\nOld words.")) or "")


def test_a_mail_in_base64_or_quoted_printable_or_another_character_set_or_with_only_a_page_part_is_decoded():
    from email.message import EmailMessage
    def make(**kw):
        m = EmailMessage(); m["From"] = "Ann Lee <ann@example.com>"; m["To"] = "bob@example.org"; m["Date"] = "Tue, 12 Mar 2024 14:05:00 +0000"; m["Message-ID"] = "<1@example.com>"; m["Received"] = "from a by b"
        m.set_content(kw.pop("text"), **kw); return m
    for text, kw in (("Caf\u00e9 at nine, ok?", dict(cte="base64")), ("Caf\u00e9 at nine, ok?", dict(cte="quoted-printable")), ("Za\u017c\u00f3\u0142\u0107 at nine, ok?", dict(charset="iso-8859-2", cte="8bit"))):
        got = parse(make(text=text, **kw).as_bytes(), "m.eml"); assert pairs(got) == [("Ann Lee", text)], (text, kw)
    only_html = EmailMessage(); only_html["From"] = "Ann <ann@example.com>"; only_html["Date"] = "Tue, 12 Mar 2024 14:05:00 +0000"; only_html["Message-ID"] = "<2@example.com>"; only_html["Received"] = "from a by b"
    only_html.set_content("<html><body><p>Can we meet <b>on Friday</b>?</p><style>p{}</style></body></html>", subtype="html")
    assert pairs(parse(only_html.as_bytes(), "m.eml")) == [("Ann", "Can we meet on Friday?")]
    assert pairs(parse(F.eml(html="<p>The <b>html</b> part</p>"), "m.eml")) == [("Ann Lee", "Can we meet on Friday?")]          # the plain part comes first


def test_a_mail_with_nothing_to_read_has_no_text():
    with pytest.raises(NoTextInFile) as e: parse(F.eml(text="  "), "empty.eml")
    assert str(e.value) == M.NO_TEXT_MAIL


def test_pasted_mail_text_is_still_read_by_the_old_reader_of_mail_lines():
    text = ("From: Ann Lee <ann@example.com>\nDate: Tue, 12 Mar 2024 14:05:00 +0000\nSubject: Friday\n\nCan we meet on Friday?\n\nFrom: Bob Roe <bob@example.org>\nDate: Tue, 12 Mar 2024 15:00:00 +0000\nSubject: Re: Friday\n\nNot this week, sorry.\n")
    assert filetypes.sniff(text.encode()) == "text" and parse(text.encode(), "mails.txt").format == "email"


def test_a_big_mbox_is_read_fast():
    mails = [F.eml("Ann Lee <ann@example.com>" if i % 2 else "Bob Roe <bob@example.org>", f"message number {i} about the plan", F.datetime(2024, 3, 12, 14, i % 60, tzinfo=F.timezone.utc)) for i in range(3000)]
    t0 = time.time(); p = parse(F.mbox(mails), "big.mbox"); assert len(p.messages) == 3000 and time.time() - t0 < 20


# ---- hostile pages and documents stay quick -------------------------------------------------------------------------------------------------------------------------------------------------------

def _tg(who="Ann", text="hello there"):
    return (f'<div class="message default clearfix" id="m1"><div class="body"><div class="pull_right date details" title="12.03.2024 14:05:03 UTC+01:00">14:05</div>'
            f'<div class="from_name">{who}</div><div class="text">{text}</div></div></div>')


_TG_HEAD, _TG_TAIL = '<!DOCTYPE html>\n<html><head><meta charset="utf-8"/></head><body><div class="page_body chat_page"><div class="history">', "</div></div></body></html>"          # (as an export starts: a page)


@pytest.mark.parametrize("label,html", [
    ("80,000 blanks in a text", _TG_HEAD + _tg(text=" " * 80_000 + "hi") + _tg("Bob", "yes") + _TG_TAIL),
    ("80,000 blanks in a name", _TG_HEAD + _tg(who=" " * 80_000 + "Ann") + _tg("Bob", "yes") + _TG_TAIL),
    ("80,000 line breaks in a text", _TG_HEAD + _tg(text="a<br>" * 80_000) + _tg("Bob", "yes") + _TG_TAIL),
    ("8,000 divs inside one another inside a message", _TG_HEAD + _tg(text="<div>" * 8000 + "deep" + "</div>" * 8000) + _tg("Bob", "yes") + _TG_TAIL),
    ("20,000 forwards inside one another", _TG_HEAD + _tg(text='<div class="forwarded body">' * 20_000 + '<div class="text">x</div>' + "</div>" * 20_000) + _tg("Bob", "yes") + _TG_TAIL),
    ("100,000 end tags that close nothing", _TG_HEAD + _tg() + _tg("Bob", "yes") + "</div>" * 100_000 + _TG_TAIL),
    ("100,000 spans that never end", _TG_HEAD + _tg() + "<span>" * 100_000 + _tg("Bob", "yes") + _TG_TAIL),
])
def test_a_hostile_telegram_page_stays_quick_and_the_messages_are_still_found(label, html):
    t0 = time.time(); table = convert.telegram_table(html); assert time.time() - t0 < 3, label
    assert table is not None and "Ann" in table and "Bob" in table, label
    t0 = time.time(); p = parse(html.encode(), "messages.html"); assert time.time() - t0 < 3 and len(p.messages) >= 2, label


@pytest.mark.parametrize("label,raw", [
    ("70,000 blanks", b"{\\rtf1 " + b" " * 70_000 + b"\\par x}"), ("blanks between 100 paragraphs", b"{\\rtf1 " + (b" " * 700 + b"\\par ") * 100 + b"x}"),
    ("700,000 paragraph marks", b"{\\rtf1 " + b"\\par " * 700_000 + b"x}"), ("700,000 hex escapes", b"{\\rtf1 " + b"\\'41" * 700_000 + b"}"), ("100,000 groups that never close", b"{\\rtf1 " + b"{\\b " * 100_000 + b"x"),
])
def test_a_hostile_rtf_with_blanks_marks_or_groups_stays_quick(label, raw):
    t0 = time.time(); out = convert.rtf_text(raw); assert time.time() - t0 < 3, label
    assert "x" in out or "A" in out, label


# ---- every pattern the new code uses stays quick on hostile text ---------------------------------------------------------------------------------------------------------------------------------

def test_no_pattern_of_the_new_readers_goes_slow_on_50000_characters_of_one_kind():
    pats = [(f"{m.__name__}.{n}", p) for m in (convert, filetypes, archives) for n, p in vars(m).items() if isinstance(p, re.Pattern)]
    assert len(pats) > 10
    slow = []
    for filler in (" ", "\t", "-", "0", ":", "[", "a", "<", "\\", "{", "From x "):
        for prefix in ("", "<", "<html", "From ", "From a ", "{\\rtf1", "\\'", "<!DOCTYPE", "Received: ", "x"):
            for kind in (str, bytes):
                s = prefix + filler * (50_000 // len(filler)) + "x"; s = s if kind is str else s.encode()
                for name, p in pats:
                    if isinstance(p.pattern, bytes) != (kind is bytes): continue
                    t0 = time.time(); p.match(s); p.search(s)
                    if time.time() - t0 > 0.5: slow.append((name, prefix, filler))
    assert not slow, slow[:5]
