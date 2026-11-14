"""Fixes after the SECOND audit of reading pictures (RF-06 to RF-09, RF-15 to RF-18, RF-21, and the touch targets of the picture list). Everything is made up: boxes written by hand, boxes that Apple's Vision found on
SYNTHETIC pictures (tests/ocr_fixtures/a2_*.json, drawn by tests/audit2_shots.py and recorded by `python tests/make_ocr_fixtures.py audit2`), and a few pictures read by the real reader (skipped when this is not a Mac).
No real chat, no real screenshot, no real document and no real person.

What the checkers found, and what is checked here:
  RF-06  a bubble whose name line was not taken for a name got the name of the bubble before it, with no "check this" (the name "Omar" has a low box, so the gap to its words looked too wide). Now the gap is measured with a
         margin, a name is never carried to a bubble that starts with a name-like line, and every name that is carried over from the bubble before is a guess ("check this").
  RF-07  a long scrolled chat was called "columns of text, not a chat": the short replies on the right ("Ok") start at places of their own and looked like columns. They are right aligned: they end in one place.
  RF-08  the name of a sender above the bubble, outside it (iMessage, Messenger, Google Messages), was a message of one word and nobody was named.
  RF-09  pictures and PDFs of documents were not told "This may not be a chat" (fewer than six messages, or one side with long paragraphs), and the title of the page ("Notes", "Agenda") was proposed as a person.
  RF-15  the name of the chat in the header, or the bar of a pinned message, was kept as the first message with no "check this" and no note.
  RF-16  a photo of a screen turned a few degrees kept the network and the clock of the status bar and the name of the header as messages.
  RF-17  the time inside the only bubble of a picture was a second message; on a phone held on its side the back arrow and "Name >" were messages.
  RF-18  a name that the reader got wrong by one letter ("Ivam" for "Ivan") was a second person.
  RF-21  the note about the order of the pages of a PDF said "Pictures".
Also here: avatars with a letter in them are not messages (a group chat drawn like Telegram or Messenger was read as columns of text)."""
import copy, re, sys
import pytest
import ocrfakes
from ocrfakes import page
from ptb_app import ocr, ocr_layout as LY, ocr_text as T

import shots
from datetime import date
TODAY = date(2026, 10, 30)


def build(pages: list[dict], pdf: bool = False) -> dict:
    return LY.build([dict(p, n=i, pdf=pdf) for i, p in enumerate(pages, 1)], today=TODAY)


def fixture(name: str):
    f = ocrfakes.fixture(name)
    return f, build(f["pages"], pdf=bool(f.get("pdf")))


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.casefold())


def match(res: dict, truth: list[dict]) -> None:
    """The draft has the messages of the truth, in the order, with the same side and the same name; the words may differ by a letter or two (the reader writes "OK" for "Ok")."""
    got = res["messages"]
    assert len(got) == len(truth), [(m["side"], m["who"], m["text"][:20]) for m in got]
    for g, t in zip(got, truth):
        assert g["side"] == t["side"] and (g["who"] or None) == (t["who"] or None), (g["side"], g["who"], g["text"][:25], t)
        a, b = norm(t["text"]), norm(g["text"])
        assert a == b or (len(a) > 3 and (a in b or b in a)) or (len(a) <= 3 and a[:1] == b[:1]), (g["text"], t["text"])


# ---- RF-06 and RF-08: the names above the bubbles ---------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["a2_group_outside", "a2_group_outside_dark", "a2_group_outside_avatars", "a2_group_inside_wa", "a2_group_inside_avatars"])
def test_the_name_of_a_sender_above_or_in_the_bubble_is_the_name_of_that_bubble_and_never_a_message(name):
    f, res = fixture(name)
    match(res, f["truth"])
    assert res["summary"]["chat_like"] is True and res["summary"]["notes"] == [] and res["suggested_names"] == {"left": None, "right": None}       # a group has no one name for the left side
    assert not [m for m in res["messages"] if m["side"] == "left" and not m["who"]]


def _wa_group(names: list[tuple[str, str, float]], *, name_h: dict | None = None) -> dict:
    """A group chat drawn like WhatsApp, in boxes (1080 x 2400): `names` is [(name, words, x0 of the bubble)]; the name stands inside the bubble. `name_h` gives the height of the box of a name (a name with no tail
    letter has a low box: its gap to the words is wider)."""
    boxes = [("10:27", 94, 16, 206, 62), ("Project room", 265, 104, 547, 154), ("Ivan, Zoe, Hugo, You", 261, 157, 547, 199)]; y = 272
    for k, (name, words, _x) in enumerate(names):
        h = (name_h or {}).get(name, 35); boxes.append((name, 52, y, 52 + 30 * len(name), y + h)); ty = y + 35 + 17 + (0 if h >= 35 else 14) + 2    # the words stand at the same place; a low box leaves a wider gap
        boxes.append((words, 52, ty, 52 + 17 * len(words), ty + 46)); boxes.append((f"10:{40 + k}", 52 + 17 * len(words) + 40, ty + 36, 52 + 17 * len(words) + 118, ty + 62)); y = ty + 46 + 100
    boxes.append(("Type a message", 177, 2250, 508, 2292))
    return page(boxes, width=1080, height=2400)


def test_a_name_with_no_tail_letter_has_a_low_box_and_still_joins_its_bubble():
    people = [("Hugo", "Who has the key?", 0), ("Zoe", "I left it at the desk.", 0), ("Hugo", "Thanks, I will fetch it.", 0), ("Zoe", "Ok, see you at nine.", 0), ("Ivan", "I will bring the printouts.", 0)]
    res = build([_wa_group(people, name_h={"Zoe": 24, "Ivan": 25})])
    assert [(m["who"], m["text"]) for m in res["messages"]] == [(n, w) for n, w, _ in people]
    old = LY.NAME_GAP; LY.NAME_GAP = 0.2                                                         # with a gap as small as before the low boxes do not join: the names are messages
    try: assert len(build([_wa_group(people, name_h={"Zoe": 24, "Ivan": 25})])["messages"]) > len(people)
    finally: LY.NAME_GAP = old


def test_a_name_that_is_said_once_with_no_other_name_is_still_a_message():
    boxes = [("10:27", 94, 16, 206, 62), ("Marcus", 264, 104, 428, 146), ("online", 261, 157, 366, 192), ("Marcus", 52, 300, 180, 330), ("Why did you not tell me?", 52, 392, 650, 438), ("I forgot", 790, 560, 1020, 606),
             ("Whatever", 52, 760, 260, 806), ("Not now", 52, 900, 230, 946)]
    res = build([page(boxes, width=1080, height=2400)])
    assert "Marcus" in [m["text"] for m in res["messages"]] and all(m["who"] is None for m in res["messages"])          # one word above a bubble, said once and nowhere else: nothing says it is a name


def test_one_word_that_somebody_says_twice_is_not_the_name_of_a_group():
    boxes = [("10:27", 94, 16, 206, 62), ("Marcus", 264, 104, 428, 146), ("online", 261, 157, 366, 192)]
    for k, y in enumerate((300, 640)):                                                                 # "Whatever" and the words under it, close together; two of them, and nobody else with a name
        boxes += [("Whatever", 52, y, 250, y + 28), ("Call me when you can, I mean it.", 52, y + 62, 700, y + 108), (f"10:4{k}", 740, y + 84, 820, y + 110), ("Ok", 900, y + 220, 1020, y + 266), (f"10:5{k}", 930, y + 270, 1020, y + 296)]
    res = build([page(boxes, width=1080, height=2400)])
    assert [m["text"] for m in res["messages"]].count("Whatever") == 2 and all(m["who"] is None for m in res["messages"])


def test_a_name_carried_to_the_next_bubble_is_a_guess_and_says_check_this():
    people = [("Hugo", "Who has the key?", 0), ("Zoe", "I left it at the desk.", 0), ("Hugo", "Thanks, I will fetch it.", 0), ("Zoe", "Ok, see you at nine.", 0)]
    pg = _wa_group(people)
    pg["lines"] += page([("Bring the printouts too.", 52, 1500, 460, 1546), ("10:50", 520, 1536, 598, 1562)], width=1080, height=2400)["lines"]                # a second bubble of Zoe, with no name over it (WhatsApp writes a name once for a run of bubbles)
    res = build([pg]); last = res["messages"][-1]
    assert last["text"] == "Bring the printouts too." and last["who"] == "Zoe" and last["check"] is True
    assert [m["check"] for m in res["messages"][:-1]] == [False] * 4


def test_a_bubble_that_starts_with_a_name_that_was_not_recognised_never_gets_the_name_of_the_bubble_before():
    people = [("Hugo", "Who has the key?", 0), ("Zoe", "I left it at the desk.", 0), ("Hugo", "Thanks, I will fetch it.", 0), ("Zoe", "Ok, see you at nine.", 0)]
    pg = _wa_group(people)
    pg["lines"] += page([("Noel", 52, 1500, 150, 1530, 0.4), ("I can bring a ladder.", 52, 1552, 470, 1598), ("10:50", 520, 1588, 598, 1614)], width=1080, height=2400)["lines"]       # the reader was not sure of the name
    res = build([pg]); last = res["messages"][-1]
    assert last["who"] != "Zoe" and "ladder" in last["text"] and last["check"] is True


# ---- RF-18: a name read by one letter wrong ----------------------------------------------------------------------------------------------------------------------------------------------------------------

def _msg(who, text="x"):
    return {"who": who, "text": text, "kind": "bubbles", "guess": False, "side": "left"}


def test_a_name_one_letter_away_from_another_is_the_same_person_and_says_check_this():
    msgs = [_msg("Ivan"), _msg("Ivan"), _msg("Zoe"), _msg("Ivam"), _msg("Zoe")]
    n = LY.merge_close_names(msgs)
    assert [m["who"] for m in msgs] == ["Ivan", "Ivan", "Zoe", "Ivan", "Zoe"] and [m["guess"] for m in msgs] == [True, True, False, True, False] and n == 3
    msgs = [_msg("Mayar"), _msg("Maya"), _msg("Maya"), _msg("Omar"), _msg("Omar")]
    LY.merge_close_names(msgs); assert {m["who"] for m in msgs} == {"Maya", "Omar"}                                   # the one said more often is kept, whoever it is


def test_the_spelling_in_the_list_of_members_of_the_header_decides_and_only_the_changed_messages_ask():
    msgs = [_msg("Ivam"), _msg("Ivan"), _msg("Ivam")]
    LY.merge_close_names(msgs, {"ivan", "zoe"})
    assert [m["who"] for m in msgs] == ["Ivan", "Ivan", "Ivan"] and [m["guess"] for m in msgs] == [True, False, True]


def test_two_people_with_names_that_are_close_are_not_merged_when_each_of_them_writes_often_or_the_names_are_short():
    msgs = [_msg("Anna")] * 4 + [_msg("Anne")] * 4
    assert LY.merge_close_names(msgs) == 0 and {m["who"] for m in msgs} == {"Anna", "Anne"}
    msgs = [_msg("Ann"), _msg("Ana"), _msg("Ann")]
    assert LY.merge_close_names(msgs) == 0                                                                           # three letters: one letter is a third of the name
    assert LY._one_edit("maya", "mayar") and LY._one_edit("omar", "omer") and LY._one_edit("anna", "ana") and not LY._one_edit("anna", "anne2x") and not LY._one_edit("maya", "maya") and not LY._one_edit("abcd", "badc")


def test_a_misread_name_in_a_picture_is_one_person_and_the_message_says_check_this():
    f = copy.deepcopy(ocrfakes.fixture("a2_group_inside_wa")); lines = f["pages"][0]["lines"]
    first = next(l for l in lines if l["text"] == "Ivan"); first["text"] = "Ivam"
    res = build(f["pages"])
    ivan = [m for m in res["messages"] if m["who"] and m["who"].startswith("Iv")]
    assert {m["who"] for m in ivan} == {"Ivan"} and len(ivan) == 2 and [m["check"] for m in ivan].count(True) == 1


# ---- RF-07: a long chat is a chat; a report is not --------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_long_scrolled_chat_with_short_replies_on_the_right_is_a_chat_with_every_side_known():
    f, res = fixture("a2_long_chat")
    match(res, [dict(t, who=None) for t in f["truth"]])
    assert res["summary"]["chat_like"] is True and res["summary"]["notes"] == [] and res["summary"]["sides"]["unknown"] == 0 and res["summary"]["layout"] == "two_sides"


def test_right_edges_that_are_the_same_are_right_aligned_and_a_column_is_not():
    blocks = lambda L, R, n: [LY.Block(1, [LY.Ln("x" * 20, 1.0, L * 1000, R * 1000, 10 * i, 10 * i + 8, 1, 1000, 1000, L, 0.01 * i, R - L, 0.008)]) for i in range(n)]
    right = blocks(0.78, 0.94, 3) + blocks(0.30, 0.94, 3) + blocks(0.05, 0.60, 4)
    for b in right: b.nL, b.nR = b.L / 1000, b.RS / 1000
    assert len(LY.right_aligned(right)) == 6                                                                         # three that end in one place and start in two others
    col = blocks(0.69, 0.94, 5)
    for b in col: b.nL, b.nR = b.L / 1000, b.RS / 1000
    assert LY.right_aligned(col) == set() and LY.right_aligned([]) == set()                                          # five that start in the same place: a column of text


def test_a_page_of_three_columns_of_text_is_still_not_a_chat():
    boxes = []
    for col, x0 in enumerate((70, 390, 710)):
        for row in range(5):
            y = 200 + row * 330
            for k in range(3): boxes.append((f"Paragraph {col}{row} line {k} of a report", x0, y + k * 50, x0 + 280, y + 40 + k * 50))
    res = build([page(boxes, width=1080, height=2400)])
    assert res["summary"]["chat_like"] is False and any("columns of text" in n for n in res["summary"]["notes"])


# ---- RF-15, RF-16 and RF-17: the top of a picture ---------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name,first", [("a2_tilt5_wa", "Ok"), ("a2_tilt7_im", "Ok")])
def test_a_photo_of_a_screen_turned_a_few_degrees_has_no_status_bar_and_no_header_among_its_messages(name, first):
    f, res = fixture(name)
    texts = [m["text"] for m in res["messages"]]
    assert re.fullmatch(r"(?i)o\w?", texts[0]) or texts[0].lower().startswith("ok"), texts[:3]
    assert not [t for t in texts if T.is_status_text(t) or re.search(r"5G|Marta|online|^[-.•]*[al]{2,3}\b|^L$", t)], texts
    assert res["suggested_names"]["left"] == "Marta" and res["summary"]["dropped"].get("status", 0) >= 1


def test_the_slope_of_a_picture_is_found_from_the_left_edges_of_its_bubbles_and_a_straight_picture_has_none():
    straight = ocrfakes.fixture("a2_long_chat")["pages"][0]; turned = ocrfakes.fixture("a2_tilt5_wa")["pages"][0]
    assert LY.tilt_slope(LY.read_page(straight, 1)) == 0.0 and 0.06 <= LY.tilt_slope(LY.read_page(turned, 1)) <= 0.11        # tan 5 degrees is 0.087
    assert LY.tilt_slope(LY.read_page(page([]), 1)) == 0.0


def test_the_network_and_the_battery_of_a_turned_picture_stand_higher_than_the_clock_and_are_still_status():
    boxes = [("5G", 828, 18, 894, 52), ("0:27", 0, 81, 94, 128), ("Marcus >", 414, 304, 557, 347)]
    for k in range(6): boxes += [(f"A message of the left side {k}", 40 + 16 * k, 600 + 300 * k, 600 + 16 * k, 650 + 300 * k)]        # the left edges drift to the right as the picture goes down: it is turned
    res = build([page(boxes, width=1170, height=2532)])
    assert not [m for m in res["messages"] if m["text"] in ("5G", "0:27", "Marcus >")] and res["summary"]["dropped"]["status"] == 2


@pytest.mark.parametrize("name,words", [("a2_pinned_en", "Pinned: Rent is due on Friday"), ("a2_pinned_pl", "Przypięta wiadomość: Spotkanie o 10")])
def test_the_bar_of_a_pinned_message_is_kept_marked_and_said(name, words):
    f, res = fixture(name)
    first = res["messages"][0]
    assert first["text"] == words and first["check"] is True and len(res["messages"]) == len(f["truth"]) + 1
    assert any(n.startswith("Felixa kept a pinned line at the top of picture 1.") for n in res["summary"]["notes"])
    assert T.is_pinned(words) and T.is_pinned("Mensaje fijado: cena") and T.is_pinned("Message épinglé : dîner") and T.is_pinned("Angeheftet: Treffen") and T.is_pinned_label("Pinned message") and not T.is_pinned("I pinned it") and not T.is_pinned_label(words)


def test_a_pinned_bar_under_a_header_that_is_taller_than_usual_is_found_too():
    boxes = [("5G", 1021, 44, 1074, 80), ("10:27", 112, 59, 242, 110), ("Tap to return to call 02:15", 412, 245, 1023, 295), ("Tom", 380, 367, 543, 430), ("online", 380, 444, 543, 494), ("Pinned: Meeting at 10", 63, 576, 647, 630),
             ("Let us talk about it tonight", 77, 743, 847, 807, 1.0), ("10:41", 880, 790, 960, 820)]
    for k in range(4): boxes += [(f"Sorry about the message {k}", 77, 900 + 170 * k, 640, 960 + 170 * k), ("10:4%d" % k, 700, 960 + 170 * k, 780, 990 + 170 * k)]
    res = build([page(boxes, width=1440, height=3120)])
    assert res["messages"][0]["text"] == "Pinned: Meeting at 10" and res["messages"][0]["check"] is True and any("pinned line" in n for n in res["summary"]["notes"])


def test_a_pinned_label_with_the_message_in_the_next_line_marks_both_lines():
    boxes = [("5G", 828, 18, 894, 52), ("10:27", 100, 16, 206, 62), ("Marcus", 264, 104, 428, 146), ("online", 261, 157, 366, 192), ("Pinned message", 20, 240, 330, 280), ("Dinner at eight", 20, 285, 300, 325)]
    for k in range(5): boxes += [(f"Message number {k} of the chat", 52, 450 + 160 * k, 650, 500 + 160 * k), (f"10:4{k}", 700, 500 + 160 * k, 780, 528 + 160 * k)]
    res = build([page(boxes, width=1080, height=2400)])
    assert res["messages"][0]["text"] == "Pinned message Dinner at eight" and res["messages"][0]["check"] is True and res["messages"][1]["check"] is False


def test_the_name_of_the_chat_next_to_the_avatar_with_no_status_bar_is_dropped_or_marked_never_kept_unmarked():
    f, res = fixture("a2_nostatus_left_header")
    assert [m["text"] for m in res["messages"]][:1] == ["Ok"] or res["messages"][0]["check"] is True
    assert "<" not in [m["text"] for m in res["messages"]]
    boxes = [("Gabriela", 253, 54, 408, 104), ("Sure", 58, 202, 169, 243), ("Whatever", 58, 334, 283, 383), ("Ok", 1044, 474, 1114, 519), ("Hi", 1059, 607, 1111, 655), ("Can we talk", 58, 750, 327, 795)]    # no status bar, the name of the chat in from the edge
    res = build([page(boxes, width=1170, height=2532)])
    first = res["messages"][0]
    assert first["text"] != "Gabriela" or (first["check"] is True and any("kept a short line at the top of picture 1" in n for n in res["summary"]["notes"]))
    boxes = [("Hi", 58, 54, 130, 100), ("Sure", 58, 202, 169, 243), ("Whatever", 58, 334, 283, 383), ("Ok", 1044, 474, 1114, 519), ("Can we talk", 58, 750, 327, 795), ("Yes", 1050, 900, 1114, 940)]    # a first message at the top of a cropped picture
    res = build([page(boxes, width=1170, height=2532)])
    assert [m["text"] for m in res["messages"]][:2] == ["Hi", "Sure"] and not any("kept a short line" in n for n in res["summary"]["notes"])


def test_the_back_arrow_and_the_name_with_a_chevron_are_not_messages_on_a_phone_held_on_its_side():
    f, res = fixture("a2_landscape_im")
    match(res, f["truth"])
    assert res["suggested_names"]["left"] == "Marta" and res["summary"]["dropped"].get("status", 0) >= 1 and res["summary"]["dropped"].get("header", 0) >= 1


def test_a_phone_held_on_its_side_with_no_status_bar_still_loses_its_back_arrow_and_its_header():
    boxes = [("<", 29, 177, 88, 243), ("Marta >", 1203, 272, 1332, 305), ("Ok", 2396, 383, 2462, 427), ("Did you find the keys?", 74, 522, 556, 574), ("Not yet, I will look again after lunch.", 1704, 673, 2462, 717),
             ("They were on the shelf by the door.", 74, 809, 832, 861), ("iMessage", 76, 980, 292, 1024)]
    res = build([page(boxes, width=2532, height=1170)])
    assert [m["text"] for m in res["messages"]] == ["Ok", "Did you find the keys?", "Not yet, I will look again after lunch.", "They were on the shelf by the door."] and res["suggested_names"]["left"] == "Marta"


def test_the_time_in_the_only_bubble_of_a_picture_is_its_time_and_not_a_second_message():
    f, res = fixture("a2_one_bubble")
    assert [(m["text"], m["t"]) for m in res["messages"]] == [("Call me when you are free.", "09:10")]
    boxes = [("10:27", 94, 16, 206, 62), ("Marcus", 264, 104, 428, 146), ("online", 261, 157, 366, 192), ("Ok", 55, 279, 125, 321), ("10:40", 125, 310, 209, 335), ("Type a message", 181, 2250, 508, 2292)]       # the time in a line of its own, small, by the words
    res = build([page(boxes, width=1080, height=2400)])
    assert [(m["text"], m["t"]) for m in res["messages"]] == [("Ok", "10:40")]


def test_a_time_in_small_letters_by_a_bubble_is_never_a_message_but_a_time_in_the_size_of_the_words_is():
    chat = [("Why did you not tell me?", 52, 600, 650, 646), ("I forgot", 790, 760, 1020, 806), ("You always forget", 52, 920, 520, 966)]
    small = build([page([("Ok", 790, 440, 860, 486), ("10:40", 800, 480, 880, 506)] + chat, width=1080, height=2400)])
    assert "10:40" not in [m["text"] for m in small["messages"]] and small["messages"][0]["t"] == "10:40"
    big = build([page([("18:30", 790, 440, 920, 486)] + chat, width=1080, height=2400)])
    assert big["messages"][0]["text"] == "18:30"                                                                       # somebody answered "18:30": as big as the words, it is a message
    assert T.is_broken_time("12•33 vV") and T.is_broken_time("12·51 vv") and T.is_broken_time("8:2/ V1") and not T.is_broken_time("I forgot")
    assert T.time_of("8:21 V1") == (8, 21) and T.time_of("10:49 vl") == (10, 49)                                              # the ticks read as "V1" or "vl" after a time that was read well: a time


# ---- RF-09: documents ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["a2_doc_agenda_phone", "a2_doc_receipt_phone", "a2_doc_email_a4", "a2_doc_letter_a4", "a2_doc_readme_window", "a2_doc_newsletter_pdf"])
def test_a_picture_or_a_pdf_of_a_document_is_said_not_to_be_a_chat_and_its_title_is_not_a_name(name):
    f, res = fixture(name)
    s = res["summary"]
    assert s["chat_like"] is False and res["suggested_names"] == {"left": None, "right": None}
    assert all(m["who"] is None for m in res["messages"])


@pytest.mark.parametrize("name", ["a2_oneside_cropped", "a2_oneside_wa", "a2_oneside_long", "a2_one_bubble"])
def test_one_persons_bubbles_only_are_still_a_chat_and_are_not_asked_about(name):
    f, res = fixture(name)
    assert res["summary"]["chat_like"] is not False and res["summary"]["sides"]["left"] == len(f["truth"])


def test_a_chat_screenshot_with_the_header_of_a_chat_app_keeps_the_name_of_the_chat_as_the_suggested_name():
    _f, res = fixture("a2_oneside_wa")
    assert res["suggested_names"]["left"] == "Marta"                                                                   # times in the bubbles, the box you type in: a chat app
    _f, res = fixture("a2_landscape_im")
    assert res["suggested_names"]["left"] == "Marta"                                                                   # "Marta >" is the header of a chat in iMessage


def test_a_short_one_sided_page_that_looks_like_a_page_of_notes_is_asked_about_even_with_two_messages():
    boxes = [("10:27", 94, 16, 206, 62), ("Notes", 440, 104, 640, 154), ("Serves: 4", 52, 300, 300, 346), ("Prep time: 10 minutes", 52, 346, 560, 392), ("Cook time: 15 minutes", 52, 392, 560, 438),
             ("200 g flour", 52, 560, 400, 606), ("2 eggs", 52, 606, 300, 652), ("1. Mix the flour and the eggs in a large bowl.", 52, 800, 960, 846), ("2. Add the milk slowly and stir until smooth.", 52, 846, 940, 892)]
    res = build([page(boxes, width=1080, height=2400)])
    assert res["summary"]["messages"] < 6 and res["summary"]["chat_like"] is False and res["suggested_names"]["left"] is None


def test_the_signs_of_a_document_and_of_a_chat_app():
    msg = lambda *t: {"lines": [LY.Ln(x, 1.0, 50, 50 + 14 * len(x), 100 + 50 * i, 140 + 50 * i, 1, 1000, 2000, 0.05, 0.05, 0.4, 0.02) for i, x in enumerate(t)], "text": " ".join(t), "side": "left", "who": None, "time": None}
    pg = LY.Page(1, 1000, 2000, [])
    assert LY.document_score([pg], [msg("Date: 12 March", "Place: the hall", "Action: Ann to call")]) >= 2
    assert LY.document_score([pg], [msg("1. Mix the flour", "2. Add the milk", "3. Heat a pan")]) >= 2
    assert LY.document_score([pg], [msg("Tea ........ 2.50", "Coffee ........ 3.00", "Cake ........ 4.00")]) >= 2
    assert LY.document_score([pg], [msg("Where were you last night?")]) < LY.DOC_SCORE and LY.document_score([pg], [msg("Fine.", "Call me.", "Now.")]) < LY.DOC_SCORE
    assert not LY._ragged([LY.Ln(t, 1.0, 0, w, 0, 10, 1, 1, 1, 0, 0, 0, 0) for t, w in (("I have been waiting for an", 600), ("answer since this morning and", 590), ("nobody told me.", 300))])


# ---- RF-21: pages, not pictures ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_order_notes_say_pages_for_the_pages_of_a_pdf_and_pictures_for_pictures():
    f = ocrfakes.fixture("phone_three_pictures"); p = f["pages"]
    pictures = build([p[2], p[0], p[1]]); pages = build([p[2], p[0], p[1]], pdf=True)
    assert any(re.match(r"Picture \d looks like it comes before picture \d\. Check the order\.", n) or "other pictures are between" in n for n in pictures["summary"]["notes"]), pictures["summary"]["notes"]
    assert any(re.match(r"Page \d looks like it comes before page \d\. Check the order\.", n) or "other pages are between" in n for n in pages["summary"]["notes"]), pages["summary"]["notes"]
    assert not [n for n in pages["summary"]["notes"] if re.search(r"[Pp]icture", n)]
    assert LY._word([LY.Page(1, 1, 1, [], pdf=True), LY.Page(2, 1, 1, [], pdf=False)], 1, 2) == "picture" and LY._word([LY.Page(1, 1, 1, [], pdf=True)], 1) == "page"


@pytest.mark.skipif(sys.platform != "darwin", reason="makes a PDF of pictures with PIL fonts of a Mac")
def test_a_page_of_a_pdf_says_so_to_the_layout_and_a_picture_does_not():
    try: img, _t = shots.render("imessage", [shots.M("left", "Hi")])
    except Exception: pytest.skip("no font for PIL")
    pdf = shots.pdf_of_pictures([img, img]); png = shots.to_png(img)
    reader = ocrfakes.FakeReader([[page([("Hello", 50, 300, 300, 350)]), page([("Hello", 50, 300, 300, 350)])], [page([("Hello", 50, 300, 300, 350)])]])
    old = ocr.reader; ocr.reader = reader
    try:
        got = ocr.read_all([("a.pdf", lambda: pdf)]); assert [p["pdf"] for p in got["pages"]] == [True, True]
        got = ocr.read_all([("a.png", lambda: png)]); assert [p["pdf"] for p in got["pages"]] == [False]
    finally: ocr.reader = old


# ---- avatars with a letter in them -----------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_letter_in_the_avatar_of_a_person_is_not_a_message_and_does_not_make_the_page_columns():
    f, res = fixture("a2_group_outside_avatars")
    assert res["summary"]["chat_like"] is True and res["summary"]["sides"]["unknown"] == 0 and not [m for m in res["messages"] if len(m["text"]) <= 2 and m["text"] not in ("Ok", "OK")]
    assert res["summary"]["dropped"].get("icon", 0) >= 2
    f, res = fixture("a2_group_inside_avatars")
    assert not [m for m in res["messages"] if m["text"] in ("H", "P", "C")]
    boxes = [("K", 52, 400, 90, 440), ("K", 590, 700, 680, 740, 1.0)] + [(f"A bubble of somebody number {k}", 110, 300 + 200 * k, 600, 346 + 200 * k) for k in range(5)]
    res = build([page(boxes, width=1080, height=2400)])
    assert "K" in [m["text"] for m in res["messages"]]                                                                 # a letter that somebody sent, in a bubble, is a message


# ---- the page: touch targets of the picture list (FRONT-07, D9) are checked in web/tests/ocr_checks.mjs and web/tests/look_check.mjs ---------------------------------------------------------------------------


def test_the_css_of_the_picture_list_makes_every_button_at_least_44_px_wide_and_lets_the_row_wrap():
    css = (ocrfakes.FIXTURES.parent.parent / "web" / "css" / "ocr.css").read_text(encoding="utf-8")
    assert re.search(r"\.pic-actions \{[^}]*flex-wrap: wrap", css) and re.search(r"\.pic-actions \.btn \{[^}]*min-width: 44px", css)


# ---- the real reader, on pictures drawn here (skipped when this is not a Mac with the Swift compiler) -------------------------------------------------------------------------------------------------------

_real_ok = sys.platform == "darwin" and shots.have_font() and ocr.toolchain()[0] is not None
if _real_ok:
    from test_ocr_real import built_dir, real                                                                       # noqa: F401  (the reader is built once for the whole run, into a folder of its own)
else:
    @pytest.fixture()
    def real():
        pytest.skip("needs a Mac with the Swift compiler, and a font for PIL")


def _read(img, name="x.png") -> dict:
    got = ocr.read_all([(name, lambda: shots.to_png(img))])
    return build(got["pages"])


def test_real_reader_names_above_the_bubbles_outside_them_and_avatars_with_a_letter(real):
    import audit2_shots as A2
    for name in ("group_outside", "group_outside_dark", "group_outside_avatars"):
        img, truth = A2.chat(A2.CHATS[name]); res = _read(img)
        match(res, truth)
        assert res["summary"]["chat_like"] is True and res["summary"]["sides"]["unknown"] == 0, name


def test_real_reader_a_photo_of_a_screen_turned_five_degrees_and_a_pinned_bar(real):
    import audit2_shots as A2
    img, truth = A2.chat(A2.CHATS["tilt5_wa"]); res = _read(img)
    texts = [m["text"] for m in res["messages"]]
    assert texts[0].lower().startswith("o") and not [t for t in texts if re.search(r"5G|Marta|online|^L$", t)], texts[:4]
    img, truth = A2.chat(A2.CHATS["pinned_en"]); res = _read(img)
    assert res["messages"][0]["text"].startswith("Pinned") and res["messages"][0]["check"] is True and any("pinned line" in n for n in res["summary"]["notes"])


def test_real_reader_a_document_is_asked_about_and_a_long_chat_is_not(real):
    import audit2_shots as A2
    for name in ("doc_agenda_phone", "doc_email_a4", "doc_receipt_phone"):
        res = _read(A2.document(A2.DOCS[name]))
        assert res["summary"]["chat_like"] is False and res["suggested_names"]["left"] is None, name
    img, truth = A2.chat(A2.CHATS["long_chat"]); res = _read(img)
    assert res["summary"]["chat_like"] is True and res["summary"]["sides"]["unknown"] == 0 and res["summary"]["notes"] == []


# ---- through the API (a fake reader, no Vision) ----------------------------------------------------------------------------------------------------------------------------------------------------------

def _api(client, monkeypatch, name, raw, pages) -> dict:
    monkeypatch.setattr(ocr, "reader", ocrfakes.FakeReader([pages]))
    r = client.post("/api/ocr", files=[("files", (name, raw, "application/octet-stream"))])
    assert r.status_code == 200, r.text
    return r.json()


def test_the_api_says_pages_for_the_notes_of_a_pdf_and_pictures_for_the_notes_of_a_picture(client, monkeypatch):
    p = ocrfakes.fixture("phone_three_pictures")["pages"]
    pdf = b"%PDF-1.4\n%a fake file: the reader is a fake, too\n"; png = shots.to_png(shots.render("imessage", [shots.M("left", "Hi")])[0]) if shots.have_font() else b"\x89PNG\r\n\x1a\n" + b"0" * 64
    notes = _api(client, monkeypatch, "order.pdf", pdf, [p[2], p[0], p[1]])["summary"]["notes"]
    assert notes and not [n for n in notes if re.search(r"[Pp]icture", n)] and any(re.search(r"\b[Pp]ages?\b", n) for n in notes), notes
    notes = _api(client, monkeypatch, "order.png", png, [p[2], p[0], p[1]])["summary"]["notes"]
    assert notes and not [n for n in notes if re.search(r"[Pp]age\b", n) and "columns" not in n] and any("icture" in n for n in notes), notes


def test_a_picture_of_a_document_gets_no_name_and_the_question_through_the_api_and_nothing_is_kept(client, monkeypatch, tmp_path):
    f = ocrfakes.fixture("a2_doc_agenda_phone")
    j = _api(client, monkeypatch, "agenda.png", b"\x89PNG\r\n\x1a\n" + b"0" * 64, f["pages"])
    assert j["summary"]["chat_like"] is False and j["suggested_names"] == {"left": None, "right": None} and all(m["who"] is None for m in j["draft"])
    j = _api(client, monkeypatch, "group.png", b"\x89PNG\r\n\x1a\n" + b"0" * 64, ocrfakes.fixture("a2_group_outside")["pages"])
    assert j["summary"]["chat_like"] is True and [m["who"] for m in j["draft"][:2]] == ["Ivan", "Zoe"] and j["suggested_names"] == {"left": None, "right": None}
    assert not list(tmp_path.iterdir())                                                                              # nothing written next to the tests either (the data folder of the run is its own, see conftest)
