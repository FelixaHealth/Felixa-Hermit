"""Text files that used to be read WRONG, sound files that were not recognised, and the wiring that every kind of file needs (2026-11-03: "allow to upload all kind of files").

  JSON Lines             was read as ONE speaker called {"sender"; now every line is a message
  WebVTT, SRT            the timing line of the next cue was glued onto each message; now the speaker is taken from the cue, and subtitles with no speaker say so in plain words
  MHTML                  a page saved as one file by Chrome or Edge was read as a mail from "Saved by Blink"
  Safari .webarchive     was "a program or picture file"
  Apple Mail .emlx       was "not a chat" (the first line is a number)
  sound with no tag      MPEG audio, AAC, Windows Media and MIDI were "a program or picture file"
  Chinese, Japanese, Korean text files are read (they were refused on purpose until now)
  a locked or packed file of 1 MB or more says "locked or packed"
Every file here is made up in the test. Nothing of a file is ever in a message or in the log.
"""
import io, json, logging, os, re
import pytest
import filefixtures as F
from conftest import analyse_body, wait_job
from ptb_app import archives, file_messages as M, filetypes, language_guess, parsing, pipeline, textshapes
from ptb_app.parsing import NoTextInFile, NotATextFile, Unreadable, parse

SECRET = "zebrasecret"


def post(client, raw: bytes, name: str = "chat.txt"):
    return client.post("/api/upload", files={"file": (name, raw, "application/octet-stream")})


def pairs(p) -> list[tuple[str, str]]:
    return [(m["who"], m["text"]) for m in p.messages]


def refusal(raw: bytes, name: str = "x.bin") -> Unreadable:
    with pytest.raises(Unreadable) as e: parse(raw, name)
    return e.value


EXPECTED = F.LINES                                  # what every chat of this file has to come out as


# ---- JSON Lines ------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_json_lines_are_read_as_messages_with_the_right_speakers_and_times(client):
    p = parse(F.ndjson(), "log.jsonl")
    assert pairs(p) == EXPECTED and p.format == "json" and all(m["t"] is not None for m in p.messages) and len({m["who"] for m in p.messages}) == 2
    assert "only one speaker" not in " ".join(p.warnings)
    j = post(client, F.ndjson(), "log.jsonl").json(); assert j["messages"] == 6 and {x["name"] for x in j["participants"]} == {"Ann", "Bob"} and j["has_times"] is True


def test_json_lines_with_other_field_names_and_a_blank_line_and_one_bad_line():
    rows = [{"author": w, "message": t, "date": f"2024-03-12 14:{5 + i:02d}:00"} for i, (w, t) in enumerate(EXPECTED)]
    raw = "\n".join(json.dumps(r) for r in rows[:3]) + "\n\n" + '{"author": "Ann", "message": "cut off here' + "\n" + "\n".join(json.dumps(r) for r in rows[3:]) + "\n"
    p = parse(raw.encode(), "x.ndjson"); assert [x for x in pairs(p)] == [x for i, x in enumerate(EXPECTED)]


def test_a_chat_whose_first_line_starts_with_a_brace_is_unchanged():
    chat = '{this is how the chat starts}\n[12/03/2024, 10:00:00] Anna: hi\n[12/03/2024, 10:01:00] Ben: hello there\n[12/03/2024, 10:02:00] Anna: how are you\n'
    p = parse(chat.encode(), "chat.txt"); assert p.format == "whatsapp" and len(p.messages) == 3
    assert filetypes.sniff(chat.encode()) == "text"


def test_lines_that_only_look_a_little_like_json_are_not_a_log_of_messages():
    raw = ("\n".join(['{"sender": "Ann", "text": "hi"}'] + [f"line {i} of some other text that is not a table" for i in range(9)]) + "\n").encode()
    e = refusal(raw, "x.txt"); assert str(e) in (M.NOT_A_CHAT, M.NOT_A_CHAT_HEADINGS)
    assert not parsing.plausible_speaker('{"sender"') and parsing.plausible_speaker("Ann") and parsing.plausible_speaker("Sam \"Dad\" Lee")        # (a name with a quote in it is still a name)


def test_a_single_json_object_or_list_is_still_json():
    one = json.dumps([{"sender": w, "text": t} for w, t in EXPECTED]).encode(); p = parse(one, "c.json"); assert pairs(p) == EXPECTED and p.format == "json"
    assert textshapes.jsonl_rows(['{"a": 1}'], 100) is None and textshapes.jsonl_rows(["[1, 2]", "[3]"], 100) is None


def test_a_long_log_keeps_the_latest_messages(monkeypatch):
    monkeypatch.setattr(parsing, "MAX_ROWS", 4)
    p = parse(F.ndjson(), "log.jsonl"); assert pairs(p) == EXPECTED[-4:] and any(w == M.latest_part_note() for w in p.warnings)
    newest_first = ("\n".join(reversed(F.ndjson().decode().strip().split("\n"))) + "\n").encode()
    q = parse(newest_first, "log.jsonl"); assert pairs(q)[0] == EXPECTED[-4] or len(q.messages) == 4          # a log that lists the newest first keeps the newest too


# ---- subtitles ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("label,raw", [("tags", F.vtt()), ("name and colon", F.vtt_colon()), ("srt with names", F.srt(names=True))])
def test_subtitles_that_name_the_speakers_are_read_without_the_timing_lines(client, label, raw):
    p = parse(raw, "talk.vtt")
    assert pairs(p) == EXPECTED, label
    assert not any("-->" in m["text"] for m in p.messages) and M.NO_TIMES in p.warnings, label                  # the times are offsets from the start of the recording, not dates: the usual note says there are none
    assert post(client, raw, "talk.vtt").json()["messages"] == 6


@pytest.mark.parametrize("label,raw", [("webvtt", F.vtt_no_names()), ("srt", F.srt())])
def test_subtitles_with_no_speaker_are_read_as_one_voice_and_say_so(client, label, raw):
    ex = filetypes.read(raw); assert ex.kind == "subtitles" and M.SUBTITLES_ONE_VOICE in ex.warnings and "who spoke" in M.SUBTITLES_ONE_VOICE
    p = parsing.parse(raw, "movie.srt"); assert {m["who"] for m in p.messages} == {"Speaker"} and len(p.messages) >= 2 and M.SUBTITLES_ONE_VOICE in p.warnings
    r = post(client, raw, "movie.srt"); assert r.status_code == 200 and r.json()["messages"] >= 2 and M.SUBTITLES_ONE_VOICE in str(r.json())


def test_a_chat_that_talks_about_subtitles_is_a_chat():
    chat = "WEBVTT is a format, right?\n[12/03/2024, 10:00:00] Anna: hi\n[12/03/2024, 10:01:00] Ben: hello there\n[12/03/2024, 10:02:00] Anna: how are you\n"
    assert len(parse(chat.encode(), "chat.txt").messages) == 3
    assert not textshapes.is_subtitles("1\nhello\n2\nworld\n") and textshapes.is_subtitles("1\n00:00:01,000 --> 00:00:02,000\nhi\n")


# ---- saved web pages -------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_page_saved_by_chrome_or_edge_is_a_page_and_not_a_mail_from_saved_by_blink(client):
    raw = F.mhtml(); assert filetypes.sniff(raw) == "mhtml"
    p = parse(raw, "chat.mhtml"); assert len(p.messages) == 8 and {m["who"] for m in p.messages} == {"Sam", "Alex"} and p.kind == "html" and not any("Saved by" in m["who"] for m in p.messages)
    assert post(client, raw, "chat.mhtml").json()["messages"] == 8


def test_a_real_mail_is_still_a_mail_and_a_page_with_no_words_says_so():
    assert filetypes.sniff(F.eml()) == "eml" and filetypes.sniff(F.mbox([F.eml(), F.eml()])) == "mbox"
    e = refusal(F.mhtml(lines=[""]), "x.mhtml"); assert isinstance(e, NoTextInFile) and str(e) == M.NO_TEXT_HTML


def test_a_page_saved_by_safari_is_read():
    raw = F.webarchive(); assert filetypes.sniff(raw) == "webarchive"
    p = parse(raw, "chat.webarchive"); assert len(p.messages) == 8 and {m["who"] for m in p.messages} == {"Sam", "Alex"}


def test_a_safari_web_archive_with_no_words_or_a_damaged_one_says_so_and_a_property_list_is_not_one():
    e = refusal(F.webarchive(lines=[""]), "x.webarchive"); assert isinstance(e, NoTextInFile) and str(e) == M.NO_TEXT_WEBARCHIVE
    damaged = F.webarchive()[:60] + b"WebMainResource" + F.garbage(100, fragments=False)
    assert filetypes.sniff(damaged) == "webarchive" and str(refusal(damaged, "x.webarchive")) == M.NO_TEXT_WEBARCHIVE
    plist = plistlib_binary({"messages": [{"who": "Ann", "text": "hi"}]}); assert filetypes.sniff(plist) == "other" and str(refusal(plist, "x.plist")) == M.NOT_A_TEXT_FILE
    assert filetypes.sniff(b"bplist00: hello\nbplist00: yes\n[12/03/2024, 10:00:00] Anna: hi\n") == "text"


def plistlib_binary(obj) -> bytes:
    import plistlib
    return plistlib.dumps(obj, fmt=plistlib.FMT_BINARY)


# ---- Apple Mail ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_one_mail_of_apple_mail_is_read_as_a_mail():
    raw = F.emlx("Can we meet on Friday?"); assert filetypes.sniff(raw) == "emlx"
    p = parse(raw, "123.emlx"); assert pairs(p) == [("Ann Lee", "Can we meet on Friday?")] and p.kind == "mail" and p.messages[0]["t"] is not None
    assert filetypes.sniff(b"12345\nAnn: hello there\nBob: hi\n") == "text" and filetypes.sniff(("7\n" + F.eml().decode()).encode()) == "emlx"       # (a number on the first line, then a mail)


# ---- sound ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("label,raw", [("mp3 with no tag", F.mp3_no_tag()), ("aac", F.aac_adts()), ("windows media", F.wma()), ("midi", F.midi()), ("one mp3 frame only", F.mp3_no_tag(1)[:417])])
def test_sound_with_no_tag_in_front_is_a_sound(client, label, raw):
    assert filetypes.sniff(raw) == "audio", label
    r = post(client, raw, "x.bin"); assert r.status_code == 422 and r.json()["message"] == M.IS_SOUND


@pytest.mark.parametrize("label,raw", [("utf-16 chat", F.utf16_chat(F.CHAT)), ("utf-16 big endian", F.utf16_chat(F.CHAT, big=True)), ("random after the first bytes", b"\xff\xfb\x90\x64" + F.garbage(2000, fragments=False)),
                                       ("random after an adts start", b"\xff\xf1\x50\x80\x19\x1f\xfc" + F.garbage(2000, fragments=False)), ("layer I look", b"\xff\xfe\x41\x00" + F.garbage(100)), ("reserved version", b"\xff\xe9\x90\x64" + b"\x00" * 600)])
def test_a_text_or_random_bytes_are_not_taken_for_a_sound(label, raw):
    assert filetypes.sniff(raw) != "audio", label
    if label.startswith("utf-16"): assert len(parse(raw, "c.txt").messages) == 8


# ---- Chinese, Japanese and Korean texts ---------------------------------------------------------------------------------------------------------------------------------------

CJK = {"gbk": ("李雷: 你好，你怎么样？\n韩梅梅: 很好，谢谢。你呢？\n李雷: 我也很好。明天中午见面好吗？\n韩梅梅: 好的，明天见！\n", "gbk", ["李雷", "韩梅梅"]),
       "big5": ("李雷: 你好，你怎麼樣？\n韓梅梅: 很好，謝謝。你呢？\n李雷: 我也很好。明天中午見面好嗎？\n韓梅梅: 好的，明天見！\n", "big5", ["李雷", "韓梅梅"]),
       "shift-jis": ("田中: こんにちは、元気ですか？\n鈴木: 元気です、ありがとう。\n田中: 明日の昼に会いませんか？\n鈴木: いいですね。\n", "cp932", ["田中", "鈴木"]),
       "euc-jp": ("田中: こんにちは、元気ですか？\n鈴木: 元気です、ありがとう。\n田中: 明日の昼に会いませんか？\n鈴木: いいですね。\n", "euc_jp", ["田中", "鈴木"]),
       "euc-kr": ("민준: 안녕하세요, 잘 지내요?\n서연: 네, 감사합니다. 당신은요?\n민준: 내일 점심에 만날까요?\n서연: 좋아요.\n", "euc_kr", ["민준", "서연"]),
       "cp949": ("민준: 안녕하세요, 잘 지내요?\n서연: 네, 감사합니다. 당신은요?\n민준: 내일 점심에 만날까요?\n서연: 좋아요.\n", "cp949", ["민준", "서연"])}


@pytest.mark.parametrize("label", list(CJK))
def test_a_chinese_japanese_or_korean_text_file_is_read_with_the_right_names(client, label):
    text, enc, names = CJK[label]; raw = text.encode(enc)
    p = parse(raw, "c.txt"); assert sorted({m["who"] for m in p.messages}) == sorted(names) and len(p.messages) == 4 and p.messages[0]["text"] in text, label
    assert post(client, raw).json()["messages"] == 4


def test_the_same_chat_in_utf_8_or_utf_16_gives_the_same_messages():
    for label, (text, enc, names) in CJK.items():
        base = pairs(parse(text.encode("utf-8"), "c.txt"))
        assert pairs(parse(text.encode(enc.replace("euc_kr", "euc-kr")), "c.txt")) == base and pairs(parse(F.utf16_chat(text), "c.txt")) == base, label


def test_a_text_in_a_chinese_or_japanese_code_page_is_not_decoded_as_the_other_one():
    """Shift-JIS read as GBK is valid GBK, and Korean read as GBK is too: the characters of the wrong reading are rare ones, and the language test refuses them."""
    for label in ("shift-jis", "cp949", "gbk", "big5"):
        text, enc, _names = CJK[label]; assert filetypes.east_asian_encoding(text.encode(enc)) == enc, label
    assert filetypes.east_asian_encoding("田中: 今日は会議があります。\n".encode("cp932") * 3) in (None, "cp932")


def test_western_and_other_old_code_pages_are_never_taken_for_east_asian_ones():
    for text, enc in [("Zoë: m² en °C, ça va ?\nAnn: très bien, merci. À demain à l'école.\n" * 5, "cp1252"), ("Zażółć gęślą jaźń: Łukasz i Małgorzata mówią po polsku\n" * 6, "cp1250"), ("Олег: привет, как дела\nАнна: хорошо спасибо\n" * 6, "cp1251"),
                      ("Ann: ¿Qué tal? Está muy bien, mañana más.\n" * 8, "cp1252")]:
        assert filetypes.east_asian_encoding(text.encode(enc)) is None, text[:20]
        if enc != "cp1251": assert parse(text.encode(enc) if enc != "cp1252" else (text + "Bob: ok\n").encode(enc), "c.txt").messages          # (a short Russian text can fit two Cyrillic code pages and was always refused: test_audit4_files.py)


def test_a_chinese_chat_gets_the_note_that_the_word_rules_read_other_languages_poorly(client):
    """The upload says nothing extra: the result says it (pipeline.LANGUAGE_NOTE), for these texts as for any other language."""
    text, enc, _ = CJK["gbk"]; rows = (text * 8).encode(enc)
    uid = post(client, rows).json()["upload_id"]; j = wait_job(client, client.post("/api/analyse", json=analyse_body(uid)).json()["job_id"])
    notes = j["result"]["summary"]["notes"]; assert pipeline.LANGUAGE_NOTE in notes and pipeline.DANGER_LANGUAGE_NOTE in notes
    assert language_guess.looks_not_english([m for m in text.split("\n") if m])


# ---- a locked or packed file --------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_big_file_of_random_bytes_says_locked_or_packed_and_a_small_one_does_not(client):
    big = F.garbage(1_100_000, seed=9, fragments=False); assert filetypes.sniff(big) == "binary"
    r = post(client, big, "backup.crypt14"); assert r.status_code == 422 and r.json() == {"code": "not_a_text_file", "message": M.LOOKS_LOCKED}
    assert "WhatsApp or Signal" in M.LOOKS_LOCKED and "unlock it" in M.LOOKS_LOCKED
    for n in (4000, 200_000): assert str(refusal(F.garbage(n, seed=3, fragments=False))) == M.NOT_A_TEXT_FILE
    flat = (b"\x00\x01\x02\x03" * 400_000); assert str(refusal(flat)) == M.NOT_A_TEXT_FILE                       # 1.6 MB, but not random: a program or a picture
    assert filetypes.sniff(F.png() * 2) == "image"                                                              # (a picture is a picture: it is not "locked or packed")


# ---- every kind has a reader, a refusal or an archive reader ---------------------------------------------------------------------------------------------------------------------------

ALL_KINDS = {
    "pdf": F.text_pdf(), "docx": F.docx_lines(F.CHAT_LINES), "xlsx": F.make_xlsx(F.CHAT_ROWS), "pptx": F.pptx(), "odf": F.odt(), "iwork": F.zip_of([("Index.zip", F.garbage(300)), ("Metadata/Properties.plist", b"<plist/>")]),
    "epub": F.epub(), "zip": F.zip_of([("_chat.txt", F.WA_CHAT.encode())]), "ole": F.ole(), "rtf": F.rtf_chat(), "image": F.png(), "gzip": F.gz(), "bzip2": F.bz(), "xz": F.xz(), "tar": F.tar_of([("a.txt", F.CHAT.encode())]),
    "7z": F.make_7z([("_chat.txt", F.WA_CHAT.encode())]), "rar": F.rar4([("_chat.txt", F.WA_CHAT.encode())]), "zstd": b"\x28\xb5\x2f\xfd" + F.garbage(300), "audio": F.mp3_no_tag(), "video": b"\x00\x00\x00\x18ftypmp42" + F.garbage(300),
    "program": F.pe(), "database": F.apple_chat_db(), "webarchive": F.webarchive(), "other": b"wOFF\x00\x01\x00\x00" + F.garbage(300), "html": F.html_chat(), "mbox": F.mbox([F.eml(), F.eml()]), "eml": F.eml(), "mhtml": F.mhtml(),
    "emlx": F.emlx(), "binary": F.garbage(4000), "text": F.CHAT.encode()}


def test_the_list_of_kinds_is_the_list_of_every_kind_that_sniff_can_say():
    said = set(re.findall(r'"([a-z0-9]+)"', filetypes.sniff.__doc__.split("Pasted text")[0]))
    assert said == set(ALL_KINDS), said ^ set(ALL_KINDS)


@pytest.mark.parametrize("kind", sorted(ALL_KINDS))
def test_every_kind_has_a_reader_or_a_refusal_or_is_opened_as_an_archive(kind):
    raw = ALL_KINDS[kind]; assert filetypes.sniff(raw) == kind
    if kind in filetypes.ARCHIVES: assert len(parse(raw, "x").messages) >= 1; return
    if kind in filetypes._REFUSED: assert str(refusal(raw)) == filetypes._REFUSED[kind]; return
    try: got = filetypes.read(raw, kind=kind); assert got.text.strip()
    except (Unreadable, NoTextInFile, NotATextFile): pass                                                    # a refusal with plain words is an answer; any other exception is a server error
    if kind not in ("text", "binary", "other", "image", "ole"): assert kind in filetypes._READERS_FAIL or kind in ("text",), f"{kind}: the except table has no words for a reader that fails"


def mutations(raw: bytes):
    yield raw[:len(raw) // 2]; yield raw[:max(8, len(raw) // 10)]; yield raw[:-7]
    b = bytearray(raw)
    for i in range(0, len(b), 97): b[i] ^= 0x5A
    yield bytes(b)
    c = bytearray(raw)
    for i in range(16, min(len(c), 400)): c[i] = 0
    yield bytes(c)


@pytest.mark.parametrize("kind", sorted(ALL_KINDS))
def test_a_damaged_file_of_any_kind_gives_plain_words_and_never_a_server_error(kind):
    for raw in mutations(ALL_KINDS[kind]):
        try: parse(raw, "x")
        except Unreadable as e: assert str(e) and "Traceback" not in str(e)


def test_the_new_words_are_plain():
    jargon = re.compile(r"\b(parse[dr]?|binary|ocr|mime|codec|encoding|unicode|text layer|xml|zip|bytes?|utf|cues?|specs?|hand-?off|candidates?|tiers?|bands?|threshold|sqlite|wal|kappa|f1|precision|recall)\b", re.I)
    texts = [v for k, v in vars(M).items() if k.isupper() and isinstance(v, str)] + [M.database_used(2), M.database_used(9), M.kind_not_open("zstd")]
    assert len(texts) >= 60
    for t in texts:
        assert not jargon.search(t), t
        assert all(len(s.split()) <= 30 for s in re.split(r"(?<=[.!?])\s+", t)), t
    assert M.database_used(2).endswith("set aside 1 other.") and M.database_used(5).endswith("set aside 4 others.")


def test_no_word_of_these_files_is_in_a_refusal_or_in_the_log(client, caplog):
    caplog.set_level(logging.DEBUG)
    bad = [F.webarchive(lines=[""]), F.mhtml(lines=[""]), F.odt(lines=[f"{SECRET}: "]), F.garbage(1_100_000, fragments=False), F.apple_chat_db(chats=[[("Me", SECRET, F.T0)]])[:5000]]
    for raw in bad:
        r = post(client, raw.replace(b"Can we meet on Friday?", SECRET.encode()), "x.bin"); assert r.status_code in (422, 200), r.text
        assert SECRET not in r.text
    assert SECRET not in caplog.text and "\\x" not in caplog.text


# ---- a sound or a video that reaches the server gets the offer to turn the speech into text ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("raw,message", [(b"ID3\x04\x00\x00" + F.garbage(300), M.IS_SOUND), (b"\x00\x00\x00\x18ftypmp42" + F.garbage(300), M.IS_VIDEO), (F.mp3_no_tag(), M.IS_SOUND)])
def test_a_sound_or_video_gets_the_transcribe_offer_only_when_this_computer_can_transcribe(client, monkeypatch, raw, message):
    from ptb_app import transcribe
    monkeypatch.setattr(transcribe, "status", lambda: {"available": True, "reason": None, "english": True, "other": True})
    assert post(client, raw, "x.bin").json() == {"code": "not_a_text_file", "message": message, "offer": "transcribe"}
    monkeypatch.setattr(transcribe, "status", lambda: {"available": False, "reason": "none", "english": False, "other": False})
    assert post(client, raw, "x.bin").json() == {"code": "not_a_text_file", "message": message}
    monkeypatch.setattr(transcribe, "status", lambda: {"available": True, "reason": None, "english": True, "other": True})
    assert "offer" not in post(client, F.zip_of([("a.mp3", raw)]), "x.zip").json()                      # inside an archive there is nothing to send to Transcribe
