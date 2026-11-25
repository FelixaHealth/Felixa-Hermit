"""Wave 5, files and pictures (owner files5): the second line-by-line review of the readers for files and for pictures (DR2-OCR-01 to 07, DR2F-01 to 07, R3C-FILE-1, R3C-PIC-1).
Everything is made up. The picture tests use boxes that Apple's Vision found on SYNTHETIC pictures (tests/ocr_fixtures/a5_files5.json; each of them was read right by the copy from before wave 3, wrongly by the
code after wave 4, and is read right again now), boxes made up here, and grids of made-up text. No real chat, no real screenshot, no Vision.

  DR2-OCR-01  short capitalised replies with their time on the same row (WhatsApp, Telegram) were taken for a list of names and times: the replies vanished and became people
  DR2-OCR-02  a sender whose name ends in a short English weekday ("Li Sun 10:04 AM") lost that word
  DR2-OCR-03  a crop of a group chat in which only others write lost all names when fewer than two of them wrote twice
  DR2-OCR-04  the same picture twice with only short lines was no longer removed
  DR2-OCR-05  "Name: text" transcripts with three or more speakers lost all speakers when the answers were short
  DR2-OCR-06  one-sided crops of a desktop-size chat were asked "This may not be a chat"
  DR2-OCR-07  a notice that is not centred was not left out when its first line cut the phrase
  R3C-PIC-1   a CV or a letter in larger type was read as a chat with no question
  DR2F-01     a UTF-8 chat with a damaged byte, a cut last character or emoji as surrogate pairs was refused
  DR2F-02     non-chat documents with codes ("Rule 3", "BA117", "GK") were read as chats with a warning
  DR2F-03     time-zone notes for chats that have no stamps; DR2F-04 wrong "dates" and "table" sentences; DR2F-05 Q and A transcripts refused; DR2F-06 Persian years refused
  R3C-FILE-1  a short UTF-16 chat was refused as a program or picture file"""
import json, random, re
from datetime import date
from pathlib import Path

import pytest
from ptb_app import file_messages as M, filetypes, headings, ocr_layout as LY, ocr_text as T, parsing
from ptb_app.parsing import Unreadable, parse

TODAY = date(2026, 10, 30)
FIX = json.loads((Path(__file__).resolve().parent / "ocr_fixtures" / "a5_files5.json").read_text(encoding="utf-8"))


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.casefold())


def build(pages: list[dict]) -> dict:
    return LY.build([dict(p, n=i) for i, p in enumerate(pages, 1)], today=TODAY)


def family(name: str) -> list[str]:
    return sorted(k for k, v in FIX.items() if v["family"] == name)


def refusal(raw: bytes, name: str = "x.txt") -> Unreadable:
    with pytest.raises(Unreadable) as e: parse(raw, name)
    return e.value


# ---- pictures ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", family("replies"))
def test_short_capitalised_replies_with_their_time_are_messages_and_not_a_list_of_names(name):
    f = FIX[name]; res = build(f["pages"]); got = res["messages"]
    assert [norm(m["text"]) for m in got] == [norm(t["text"]) for t in f["truth"]]          # nothing vanished and no time is stuck to the words
    assert all(m["who"] is None for m in got) and res["summary"]["layout"] != "named"      # a reply is not the name of a person


def test_a_list_of_names_and_times_with_words_under_each_is_still_a_list():
    # the header of Slack, Discord and Teams: the name and the time are two boxes on a row, the words stand right under them at the same left edge
    from ocrfakes import page
    rows = [("Aisha", "9:01 AM", "That is good news after last month"), ("Tomas", "9:04 AM", "Can someone review my pull request"), ("Aisha", "9:07 AM", "I will chase them this afternoon"), ("Wei", "9:10 AM", "Looking at it now")]
    boxes = []; y = 300
    for who, when, words in rows:
        boxes += [(who, 202, y, 202 + 14 * len(who), y + 41), (when, 202 + 14 * len(who) + 16, y + 6, 202 + 14 * len(who) + 16 + 14 * len(when), y + 33), (words, 202, y + 74, 202 + 24 * len(words), y + 122)]; y += 180
    res = build([page(boxes, width=1920, height=1080)])
    assert [(m["who"], m["text"]) for m in res["messages"]] == [(w, t) for w, _when, t in rows] and res["summary"]["layout"] == "named"


@pytest.mark.parametrize("name", family("weekday_name"))
def test_a_sender_whose_name_ends_in_a_short_weekday_keeps_it(name):
    f = FIX[name]; res = build(f["pages"])
    assert [m["who"] for m in res["messages"]] == [t["who"] for t in f["truth"]]


def test_a_short_weekday_after_a_name_is_a_day_only_when_the_page_shows_it_is():
    days = T.short_days(["Priya Mon 9:16 AM", "Ben Mon 9:20 AM", "Cara Mon 9:25 AM", "Hello"])
    assert days == {"mon"}                                                                                                    # three senders: a page of one day
    assert T.short_days(["Priya 9:10 AM", "Priya Mon 9:16 AM", "Ben 9:20 AM"]) == {"mon"}                                     # one sender seen with a day and without
    assert T.short_days(["Kim Sun 14:05", "Li Sun 14:05", "Ewa 14:05", "Kim Sun 14:07"]) == frozenset()                          # always after the same two names: the end of a name
    tok = T.SHORT_DAYS.set(frozenset())
    try:
        for name in ("Li Sun", "Phạm Thu", "Nguyen Thi Thu", "Ewa Sat", "Ali Wed", "Pat Fri", "Jo Mon", "Aung Mon", "Hansen Tue"):
            assert T.split_header(f"{name} 10:04 AM") == (name, "10:04 AM"), name
    finally: T.SHORT_DAYS.reset(tok)
    assert T.split_header("Greta Mon 9:16 AM") == ("Greta", "Mon 9:16 AM")                                                    # outside a picture all of them are days, as before


@pytest.mark.parametrize("name", family("group_crop"))
def test_a_crop_of_a_group_chat_where_only_others_write_keeps_the_names_of_its_senders(name):
    f = FIX[name]; res = build(f["pages"])
    assert [m["who"] for m in res["messages"]] == [t["who"] for t in f["truth"]]


def test_a_document_with_a_heading_each_is_still_not_a_list_of_people():
    from ocrfakes import page
    boxes = [("Experience", 90, 300, 330, 346), ("Studio Nine, lead designer, from 2019 to 2024, apps for banks and airlines", 90, 360, 1050, 406), ("Education", 90, 560, 300, 606), ("University of Leeds, BA Design, finished in 2016 with honours", 90, 620, 1000, 666),
             ("Skills", 90, 820, 230, 866), ("Figma, prototyping, research, accessibility, workshops, hiring and teaching", 90, 880, 1040, 926)]
    res = build([page(boxes, width=1170, height=1800)])
    assert all(m["who"] is None for m in res["messages"]) and res["summary"]["chat_like"] is not True


@pytest.mark.parametrize("name", family("dup_short"))
def test_the_same_picture_twice_is_removed_when_all_its_lines_are_short(name):
    pages = FIX[name]["pages"]; one = build(pages); two = build(pages + pages)
    assert len(two["messages"]) == len(one["messages"]) and two["summary"]["overlaps_removed"] >= len(one["messages"]) - 1


def test_two_different_pictures_with_the_same_short_words_are_not_taken_for_one():
    from ocrfakes import page
    def pic(words):
        return page([(w, 90, 300 + 200 * i, 90 + 40 * len(w), 346 + 200 * i) for i, w in enumerate(words)], width=1170, height=2000)
    res = build([pic(["Yes", "No", "Ok", "Sure"]), pic(["Later", "Sorry", "Thanks", "Done"])])
    assert len(res["messages"]) == 8 and res["summary"]["overlaps_removed"] == 0


@pytest.mark.parametrize("name", family("transcript"))
def test_names_of_a_transcript_stay_when_one_writes_twice_and_the_answers_are_short(name):
    f = FIX[name]; res = build(f["pages"])
    assert [m["who"] for m in res["messages"]] == [t["who"] for t in f["truth"]]


def test_the_rule_for_labels_a_grid_both_ways():
    PEOPLE = ["Anna", "Marek", "Ewa", "Tom", "Priya", "Omar", "Zoe", "Ivan", "Sara", "Luca"]
    SENT = ["Are you coming tonight?", "Not sure yet, I have to finish the report first.", "I'll be there at eight.", "Can someone bring the speakers?", "Which restaurant did you book?", "Did anyone talk to Marta?",
            "What time does the train leave?", "Thanks for sending the photos!", "Where are we sitting?", "I can't make it, sorry."]
    SHORT = ["Ok", "Sounds good", "Fine, thanks.", "Near the window.", "Yes, ten o'clock.", "Friday", "Tomorrow", "Seven", "Home", "Maybe", "Later", "At the station", "Same place", "Good idea"]
    rng = random.Random(5); wrong = {0.3: 0, 0.5: 0}; total = {0.3: 0, 0.5: 0}
    for p_short in (0.3, 0.5):
        for _ in range(1500):
            people = rng.sample(PEOPLE, rng.choice([3, 4, 5])); rows = []; last = None
            for _i in range(rng.choice([4, 5, 6, 8, 10])):
                p = rng.choice([x for x in people if x != last]); last = p
                rows.append({"who": p, "head": None, "kind": "one_column", "text": rng.choice(SHORT) if rng.random() < p_short else rng.choice(SENT)})
            if len({r["who"] for r in rows}) < 3: continue
            total[p_short] += 1; wrong[p_short] += LY.labels_not_people(rows, "prefix")
    assert wrong[0.3] / total[0.3] < 0.012 and wrong[0.5] / total[0.5] < 0.03                                                 # measured 0.6 and 1.6 percent (wave 4: 2.6 and 7.2)
    rows = lambda *w: [{"who": n, "head": None, "kind": "table", "text": t} for n, t in w]                                    # the other way: forms and scoreboards are still labels
    assert LY.labels_not_people(rows(("Serves", "4"), ("Prep", "ten minutes"), ("Cook", "fifteen minutes"), ("Serves", "6")), "prefix")
    assert LY.labels_not_people(rows(("Ann", "4"), ("Ben", "low"), ("Cleo", "easy"), ("Ann", "128 GB")), "prefix")


@pytest.mark.parametrize("name", family("desk_crop"))
def test_a_one_sided_crop_of_a_wide_chat_window_is_not_asked(name):
    assert build(FIX[name]["pages"])["summary"]["chat_like"] is not False


@pytest.mark.parametrize("name", family("notice_left"))
def test_a_notice_that_is_not_centred_and_wraps_inside_its_phrase_is_left_out(name):
    f = FIX[name]; res = build(f["pages"])
    assert [norm(m["text"]) for m in res["messages"]] == [norm(t["text"]) for t in f["truth"]]
    assert any("notices" in n for n in res["summary"]["notes"])


def test_a_cv_and_a_letter_in_larger_type_are_asked_and_a_chat_with_gaps_is_not():
    assert build(FIX["sheet_CV"]["pages"])["summary"]["chat_like"] is False
    assert build(FIX["sheet_business_letter"]["pages"])["summary"]["chat_like"] is False
    assert build(FIX["sheet_prose_paragraph"]["pages"])["summary"]["chat_like"] is False
    for name in family("replies"): assert build(FIX[name]["pages"])["summary"]["chat_like"] is not False                       # a phone chat is never asked


# ---- files ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

GERMAN = ("15/03/2024, 14:05 - Lukas: Hast du die Unterlagen schon abgeschickt?\n15/03/2024, 14:06 - Henrike: Der Schirm steht im Flur neben der Tür\n15/03/2024, 14:07 - Lukas: Schön, danke für den Käse und die Hilfe morgen\n" * 6).encode("utf-8")
PORTUGUESE = ("15/03/2024, 14:05 - Inês: Já enviaste a informação à Conceição?\n15/03/2024, 14:06 - João: Sim, mandei ontem à noite, está tudo na pasta\n15/03/2024, 14:07 - Inês: Ótimo, obrigada pela ajuda e pela paciência\n" * 6).encode("utf-8")


def cesu(s: str) -> bytes:
    out = bytearray()
    for ch in s:
        cp = ord(ch)
        if cp > 0xFFFF:
            cp -= 0x10000
            for u in (0xD800 + (cp >> 10), 0xDC00 + (cp & 0x3FF)): out += bytes([0xE0 | (u >> 12), 0x80 | ((u >> 6) & 0x3F), 0x80 | (u & 0x3F)])
        else: out += ch.encode("utf-8")
    return bytes(out)


@pytest.mark.parametrize("base,people", [(GERMAN, {"Lukas", "Henrike"}), (PORTUGUESE, {"Inês", "João"})])
def test_a_utf8_chat_with_a_damaged_byte_a_cut_last_character_or_surrogate_pair_emoji_is_read(base, people):
    for where in (0.3, 0.5, 0.98):
        b = bytearray(base); b[int(len(b) * where)] = 0xFF
        p = parse(bytes(b), "c.txt"); assert {m["who"] for m in p.messages} == people
    cut = base.rstrip(b"\n") + "ä".encode("utf-8")[:1]
    assert {m["who"] for m in parse(cut, "c.txt").messages} == people
    text = base.decode("utf-8").replace("Hilfe", "Hilfe \U0001F44D").replace("ajuda", "ajuda \U0001F600").replace("abgeschickt?", "abgeschickt? \U0001F62D")
    p = parse(cesu(text), "c.txt"); assert {m["who"] for m in p.messages} == people and any("\U0001F600" in m["text"] or "\U0001F44D" in m["text"] for m in p.messages)


def test_an_old_code_page_is_still_found_and_a_damaged_utf8_file_is_not_mistaken_for_one():
    pl = ("15/03/2024, 14:05 - Małgorzata: Czy możesz przynieść książki jutro?\n15/03/2024, 14:06 - Zbigniew: Tak, południe będzie dobre dla mnie\n" * 5).encode("cp1250")
    assert {m["who"] for m in parse(pl, "c.txt").messages} == {"Małgorzata", "Zbigniew"}
    ru = ("15/03/2024, 14:05 - Олег: Привет, как дела у тебя сегодня?\n15/03/2024, 14:06 - Ирина: Хорошо, спасибо большое за вопрос\n" * 5).encode("cp1251")
    assert {m["who"] for m in parse(ru, "c.txt").messages} == {"Олег", "Ирина"}
    assert filetypes.decode_old(("Ma³gorzata: mo¿e jutro? Za¿ó³ć ³ódź\n" * 8).encode("cp1252", "replace"))[0] is not None


def test_a_western_text_is_not_taken_for_east_asian_by_its_accented_bytes():
    raw = ("15/03/2024, 14:05 - Zoë: où êtes-vous allés hier soir à côté\n" * 8).encode("cp1252")
    assert not filetypes._east_asian(raw)
    assert {m["who"] for m in parse(raw, "c.txt").messages} == {"Zoë"}


CODED = [("Rule", "Be kind"), ("Rule", "No running"), ("Rule", "Return the keys"), ("Rule", "Close the door"), ("Rule", "Wash up"), ("Rule", "Switch off the light")]


def test_documents_with_codes_for_names_are_refused_and_chats_of_people_who_write_once_are_not():
    rules = "".join(f"{k} {i}: {t}\n" for i, (k, t) in enumerate(CODED, 1)).encode()
    assert str(refusal(rules)) == M.NOT_A_CHAT_HEADINGS
    flights = b"AF821: cancelled\nBA967: delayed\nLH501: cancelled\nSK659: cancelled\nSK431: boarding\nKL861: cancelled\n"
    assert str(refusal(flights)) == M.NOT_A_CHAT_HEADINGS
    lineup = b"GK: Quinn Novak\nRB: Lena Stone\nCB: Farid Stone\nLB: Pia Silva\nCM: Rosa Silva\nAM: Wen Reyes\n"
    assert str(refusal(lineup)) == M.NOT_A_CHAT_HEADINGS
    names = "Ann Ben Cara Dev Eli Fay Gus Hana Ivo Jun Kim Leo Mia Noa Omar Pia Quin Rae Sam Tess Uma Vik Wes Zoe".split()
    facts = ["the car is outside", "lunch is at noon", "bring the keys", "the meeting moved to room four", "server is back up", "parked on level two", "flight is delayed", "ordered the pizza", "package arrived today"]
    rng = random.Random(5); refused = 0
    for _ in range(200):
        who = rng.sample(names, rng.randint(5, 9))
        for style in (str, str.lower):
            try: parse("\n".join(f"{style(n)}: {rng.choice(facts)}" for n in who).encode(), "x.txt")
            except Unreadable: refused += 1
    assert refused == 0                                                                                                       # people, written with a capital or not, who each write once: never refused


def test_no_note_about_time_zones_for_a_chat_without_usable_times():
    raw = b"Ann: standup is at 10:00 CET tomorrow\nBen: ok, I will join\nAnn: the release is at 14:00 UTC\nBen: thanks\nCara: I can only do 9:30 PST\nAnn: fine\n"
    p = parse(raw, "c.txt"); assert not any("time zone" in w for w in p.warnings) and M.NO_TIMES in p.warnings
    slack = b"Ann  10:05 AM\nStandup at 10:00 CET\nBen  10:07 AM\nok see you\nAnn  10:09 AM\nthe release is at 14:00 UTC\nBen  10:10 AM\nthanks\n"
    assert not any("time zone" in w for w in parse(slack, "c.txt").warnings)
    real = b"12/03/2024, 09:01 CET - Ann: hi\n12/03/2024, 09:02 UTC - Ben: hello\n12/03/2024, 09:03 CET - Ann: ok\n"
    assert any("time zone" in w for w in parse(real, "c.txt").warnings)                                                       # a real stamp with different zones still says so


def test_a_document_with_years_and_decimals_is_not_a_chat_in_a_layout_we_cannot_read():
    prose = b"In 2023 the company earned 12.50 per share.\nBy 2024 the figure had risen to 14.75 per share.\nThe 2025 forecast is 16.20 per share.\nAnalysts expect 2026 to bring 18.40 per share.\n"
    assert str(refusal(prose)) == M.NOT_A_CHAT
    amounts = b"15/03/2024 groceries 45.20\n16/03/2024 fuel 61.80\n17/03/2024 lunch 12.50\n18/03/2024 books 33.40\n"
    assert str(refusal(amounts)) == M.NOT_A_CHAT
    for line in ("12 March 2024, 14:05 - Ann: hello there", "12 Mar 2024, 14:05 - Ann: hello there", "March 12, 2024, 2:05 PM - Ann: hello there", "12-Mar-24 14:05 - Ann: hello there", "12. März 2024, 14:05 - Ann: hello there"):
        assert str(refusal(("\n".join(line.replace("Ann", n) for n in ("Ann", "Ben", "Ann", "Ben")) + "\n").encode())) == M.DATES_NOT_READ, line      # the dates are what we cannot read; it is not a table
    csvfile = b"Ann,\"Can we meet on Friday, please?\",20\nBen,Not this week,21\nAnn,Please just one coffee,22\nBen,I said no,23\n"
    assert str(refusal(csvfile, "headerless.csv")) == M.NO_COLUMNS                                                              # a table without titles is still a table


def test_question_and_answer_transcripts_are_read_with_the_warning():
    qa = b"Q: Please state your name for the record.\nA: My name is Dana Reyes.\nQ: Describe the car you saw.\nA: It was a grey sedan, maybe a Ford.\nQ: Walk me through that evening.\nA: I was at home with my sister until nine.\n"
    p = parse(qa, "c.txt"); assert {m["who"] for m in p.messages} == {"Q", "A"} and M.MAYBE_HEADINGS in p.warnings
    for n in (2, 3, 5, 12):
        text = "".join(f"Q: Describe item number {i} for me.\nA: It was a grey one.\n" for i in range(n)).encode()
        assert M.MAYBE_HEADINGS in parse(text, "c.txt").warnings


def test_a_chat_with_persian_or_islamic_years_is_read_as_written_with_a_note():
    for year, month in (("1403", "01"), ("1445", "09")):
        raw = f"{year}/{month}/16, 14:05 - Ali: salam\n{year}/{month}/16, 14:07 - Reza: salam khoobi\n{year}/{month}/17, 09:15 - Ali: sobh bekheir\n".encode()
        p = parse(raw, "c.txt"); assert len(p.messages) == 3 and M.CALENDAR_NOTE in p.warnings
        assert p.messages[1]["t"] - p.messages[0]["t"] == 120                                                                 # the gap between two messages is right
    assert not any(M.CALENDAR_NOTE == w for w in parse(b"15/03/2024, 10:00 - Ann: hi\n15/03/2024, 10:05 - Ben: yo\n", "c.txt").warnings)


def test_a_short_utf16_chat_is_read_and_random_bytes_are_still_not_text():
    short = "\n".join(f"[12/03/2024, 09:0{i}] {'Ann' if i % 2 else 'Ben'}: {w}" for i, w in enumerate(["hi", "hello", "ok", "yes", "no", "fine", "bye", "see you"], 1)) + "\n"
    for enc in ("utf-16", "utf-16-le", "utf-16-be"):
        assert len(parse(short.encode(enc), "c.txt").messages) == 8, enc
    rng = random.Random(1)
    assert all(filetypes.looks_binary(bytes([0xFF, 0xFE]) + bytes(rng.randrange(256) for _ in range(2000))) for _ in range(50))
    assert filetypes.looks_binary(("Sam: " + "¥§¦°" * 200).encode("utf-16"))
