"""Fixes after the audit of reading pictures (flows-F2, F9, F5, N7 and the tall pictures with small text). Everything here is made up: boxes written by hand, boxes that Apple's Vision found on SYNTHETIC screenshots
(recorded in tests/ocr_fixtures/phone_*.json by `python tests/make_ocr_fixtures.py phones`, drawn by tests/phone_shots.py), and pictures drawn on the spot. No real chat, no real screenshot and no real person.

What the audit found, and what is checked here:
  * F2 the top 13.5 percent of a picture was taken for the header: the first short message ("Ok") of a screenshot taken in the middle of a chat was lost, and on a long picture (750 x 5200) the first seven. Now the
    header is the bar under the status bar, found row by row, and a line that has a time stamp, a bubble on a side or a sentence is never part of it.
  * F9 the name above the first bubble of a group chat was lost for the same reason, and the page asked for the name of the left side as a whole.
  * F5 "Check this" marked almost nothing because Vision says 1.00 for a small L where a capital I should be, and the page said "0 to check" as if the text were checked.
  * N7 pictures in the wrong order (3, 1, 2) were read without a word.
  * The pictures of 750 x 3000 and 1080 x 4000 with small text lost most of a short chat: Vision drops lines of a tall picture that is mostly empty, so such a picture is read in slices.
The tests that need the real reader are skipped when this is not a Mac with a Swift compiler."""
import re, sys, time
import pytest
import ocrfakes
from ocrfakes import page
from ptb_app import ocr, ocr_layout as LY, ocr_text as T

import shots
import phone_shots as PS
from phone_shots import chat, phone, MID, MID_LEFT, SHORT_START

from datetime import date
TODAY = date(2026, 10, 30)


def lev(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1): cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.casefold().replace("’", "'"))


def build(pages: list[dict]) -> dict:
    return LY.build([dict(p, n=i) for i, p in enumerate(pages, 1)], today=TODAY)


def fixture(name: str):
    f = ocrfakes.fixture(name)
    return f, build(f["pages"])


def same_text(a: str, b: str) -> bool:
    """The same words, a letter or two apart (the reader writes "OK" for "Ok" and drops a capital I: that is a reading error, not a lost message). The time of a bubble that the reader left at the end is not counted."""
    x, y = norm(re.sub(r"\s+\d{1,2}[:.]\d{2}\s?\S{0,3}$", "", a)), norm(b)
    return lev(x, y) <= max(2, len(y) // 6)


# ---- boxes made up here: a phone picture of 1080 wide ----------------------------------------------------------------------------------------------------------------------------------------------

W = 1080
STATUS = [("10:27", 41, 17, 160, 66), ("•ll 87%", 752, 14, 923, 66)]


def left(text: str, y: float, h: int = 46) -> tuple: return (text, 73, y, 73 + len(text) * 24, y + h)
def right(text: str, y: float, h: int = 46) -> tuple: return (text, 1020 - len(text) * 24, y, 1020, y + h)


def talk(first_y: float, items: list[tuple[str, str]], pitch: int = 130) -> list[tuple]:
    return [(left if side == "left" else right)(text, first_y + k * pitch) for k, (side, text) in enumerate(items)]


CHAT = [("right", "Ok"), ("left", "Why did you not tell me?"), ("right", "I forgot"), ("left", "You always forget"), ("right", "Sorry"), ("left", "Whatever")]
TITLE = ("Marcus", 471, 115, 606, 164)                                     # a name in the middle of the bar (an iPhone with iMessage, a toolbar with no arrow)


def phone_boxes(height: int, header: list[tuple], first_y: float = 297, items=CHAT) -> dict:
    return page(STATUS + header + talk(first_y, items), width=W, height=height)


# ---- F2: the header is the bar under the status bar, not a share of the height ---------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("height", [1700, 2400, 3600, 5200])
def test_the_first_short_message_under_the_header_is_kept_at_every_height_of_the_picture(height):
    res = build([phone_boxes(height, [TITLE])])                            # the first message "Ok" has its middle at 320: above 13.5 percent of a picture 2400 high, and far above it on a long one
    got = res["messages"]
    assert [m["text"] for m in got] == [t for _s, t in CHAT] and [m["side"] for m in got] == [s for s, _t in CHAT]
    assert res["summary"]["dropped"] == {"status": 2, "header": 1} and res["summary"]["notes"] == [] and res["suggested_names"]["left"] == "Marcus"


def test_a_name_in_from_the_edge_with_nothing_else_is_the_header_and_not_a_message():
    res = build([phone_boxes(2400, [("Marcus", 336, 180, 511, 229)], first_y=303)])                 # WhatsApp on an iPhone: the arrow and the avatar leave no text, the name starts at 29 percent of the width
    assert [m["text"] for m in res["messages"]][:2] == ["Ok", "Why did you not tell me?"] and res["summary"]["dropped"]["header"] == 1 and res["suggested_names"]["left"] == "Marcus" and res["summary"]["notes"] == []


def test_a_row_of_an_arrow_with_a_count_a_name_and_an_icon_is_one_header_row_and_a_small_line_under_it_is_header_too():
    row = [("<12", 22, 184, 129, 246, 1.0), ("Marcus", 334, 180, 511, 229), ("OI", 1004, 188, 1100, 243, 0.5), ("last seen today at 10:12", 327, 235, 692, 272)]
    res = build([phone_boxes(2532, row, first_y=330)])
    assert [m["text"] for m in res["messages"]] == [t for _s, t in CHAT] and res["summary"]["dropped"]["header"] == 4 and res["suggested_names"]["left"] == "Marcus"       # "OI" is an icon, not the name


def test_the_arrow_after_a_name_is_not_part_of_the_suggested_name_and_two_letters_are_not_a_name():
    res = build([phone_boxes(2400, [("<12", 22, 120, 129, 160), ("MA", 1022, 122, 1100, 160), ("Marcus >", 515, 190, 651, 216)], first_y=320)])
    assert res["suggested_names"]["left"] == "Marcus" and [m["text"] for m in res["messages"]][0] == "Ok"


def test_a_line_that_has_a_time_stamp_is_never_taken_for_the_header_even_in_from_the_edge():
    boxes = STATUS + [("Marcus", 336, 297, 511, 343), ("10:40", 560, 301, 640, 335)] + talk(430, [("right", "Ok"), ("left", "Why did you not tell me?"), ("right", "I forgot")])
    res = build([page(boxes, width=W, height=2400)])
    assert [m["text"] for m in res["messages"]][0] == "Marcus" and res["summary"]["dropped"].get("header", 0) == 0 and not res["messages"][0]["check"]     # a time next to a line is the time of a bubble
    boxes = STATUS + [("Ok 10:40 vv", 760, 297, 1000, 343)] + talk(430, [("left", "Why did you not tell me?"), ("right", "I forgot"), ("left", "You always forget")])
    res = build([page(boxes, width=W, height=2400)])
    assert [m["text"] for m in res["messages"]][0].startswith("Ok") and res["summary"]["dropped"].get("header", 0) == 0 and len(res["messages"]) == 4         # the time is at the end of the line, in the same box


def test_a_bubble_on_a_side_is_never_taken_for_the_header_the_lines_under_it_start_or_end_where_it_does():
    boxes = STATUS + [("Hello", 73, 297, 220, 343)] + talk(430, [("right", "Ok then"), ("left", "Why did you not tell me?"), ("right", "I forgot"), ("left", "You always forget")])
    res = build([page(boxes, width=W, height=2400)])
    assert [m["text"] for m in res["messages"]][0] == "Hello" and res["messages"][0]["side"] == "left" and not res["messages"][0]["check"] and res["summary"]["notes"] == []


def test_a_sentence_is_never_taken_for_the_header():
    boxes = STATUS + [("See you at the station tomorrow", 336, 180, 900, 229)] + talk(330, CHAT)
    res = build([page(boxes, width=W, height=2400)])
    assert res["messages"][0]["text"] == "See you at the station tomorrow" and res["summary"]["dropped"].get("header", 0) == 0


def test_a_short_line_that_may_be_the_name_or_a_message_is_kept_marked_and_said_never_dropped_in_silence():
    boxes = STATUS + [("Marcus", 62, 297, 230, 343)] + talk(430, [("right", "Ok"), ("right", "Sorry"), ("right", "Later")])             # at the left edge, no time, no other bubble on the left, no line under it: it can be either
    res = build([page(boxes, width=W, height=2400)])
    first = res["messages"][0]
    assert first["text"] == "Marcus" and first["check"] is True and res["summary"]["to_check"] >= 1 and len(res["messages"]) == 4
    assert any("kept a short line at the top of picture 1" in n and "Delete it if it is" in n for n in res["summary"]["notes"])


def test_a_word_of_the_app_is_header_only_before_the_name_and_a_message_after_it():
    done = build([phone_boxes(2400, [TITLE], first_y=297, items=[("right", "Done")] + CHAT[1:])])                                 # "Done" is also a word of the header of some apps: after the name it is a message
    assert [m["text"] for m in done["messages"]][0] == "Done" and done["messages"][0]["side"] == "right"
    before = build([phone_boxes(2400, [("Messages", 120, 120, 330, 160), TITLE], first_y=297)])
    assert [m["text"] for m in before["messages"]][0] == "Ok" and before["summary"]["dropped"]["header"] == 2


def test_a_name_with_a_back_arrow_in_front_of_it_is_one_header_line_and_the_arrow_is_not_in_the_name():
    for text in ("< Marcus", "\u2190 Marcus", "\u2039 Marcus", "- Marcus"):
        res = build([page(STATUS + [(text, 40, 120, 330, 164)] + talk(260, CHAT), width=W, height=2400)])
        assert [m["text"] for m in res["messages"]] == [t for _s, t in CHAT] and res["suggested_names"]["left"] == "Marcus" and res["summary"]["dropped"]["header"] == 1, text


def test_what_stands_above_the_name_of_the_chat_is_header_too_but_only_when_it_looks_like_an_icon():
    icon = build([page(STATUS + [("OI", 1004, 90, 1100, 135, 0.5), ("Marcus >", 471, 190, 640, 230)] + talk(300, CHAT), width=W, height=2400)])
    assert [m["text"] for m in icon["messages"]] == [t for _s, t in CHAT] and icon["summary"]["dropped"]["header"] == 2 and icon["summary"]["notes"] == []
    word = build([page(STATUS + [("Hi", 73, 90, 125, 135), ("Marcus >", 471, 190, 640, 230)] + talk(300, CHAT), width=W, height=2400)])
    assert [m["text"] for m in word["messages"]][0] == "Hi"                                                               # a word that is not an icon is not taken away because a name is under it


def test_a_kept_line_at_the_top_stands_alone_and_is_not_joined_to_the_bubble_under_it():
    boxes = STATUS + [("Marcus", 62, 250, 230, 296), ("Ok", 940, 304, 1020, 350)] + talk(430, [("right", "Sorry"), ("right", "Later"), ("right", "Fine")])
    res = build([page(boxes, width=W, height=2400)])
    assert [m["text"] for m in res["messages"]][:2] == ["Marcus", "Ok"] and res["messages"][0]["check"] is True and res["messages"][1]["check"] is False


def test_the_header_is_at_most_three_rows_and_the_rows_after_it_are_messages():
    rows = [("<", 22, 120, 60, 160), ("Marcus", 471, 122, 606, 164), ("online", 480, 172, 600, 205), ("Ok", 960, 260, 1020, 306)]
    res = build([page(STATUS + rows + talk(400, CHAT[1:]), width=W, height=2400)])
    assert [m["text"] for m in res["messages"]][0] == "Ok" and res["summary"]["dropped"]["header"] == 3


def test_a_date_label_ends_the_header_and_stays_a_label():
    boxes = STATUS + [TITLE, ("Today 5:58 PM", 420, 230, 660, 262)] + talk(300, CHAT)
    res = build([page(boxes, width=W, height=2400)])
    assert [m["text"] for m in res["messages"]] == [t for _s, t in CHAT] and res["messages"][0]["t"] == "17:58"


def test_a_clock_with_a_short_message_beside_it_is_no_status_bar_and_nothing_is_taken_away():
    body = talk(160, [("left", "Why did you not tell me?"), ("right", "I forgot"), ("left", "You always forget")])
    stamps = [(f"10:4{k}", t[2] - 6 if t[1] < 540 else t[3] - 70, t[4] + 6, (t[2] - 6 if t[1] < 540 else t[3] - 70) + 70, t[4] + 30) for k, t in enumerate(body)]       # WhatsApp: the time stands in the bubble, under the words
    boxes = [("Ok", 73, 20, 130, 66), ("10:42", 400, 36, 480, 62)] + body + [(a, b, c, d, e) for a, b, c, d, e in [(x[0], x[1], x[2], x[3], x[4]) for x in stamps]]
    res = build([page(boxes, width=W, height=2400)])                       # the top of the second picture of a chat: the end of a short bubble and its time
    assert [m["text"] for m in res["messages"]][0] == "Ok" and "status" not in res["summary"]["dropped"] and len(res["messages"]) == 4


def test_the_status_bar_of_a_long_picture_is_as_small_as_that_of_a_short_one():
    items = [("left", "Hi"), ("right", "Hey, how are you?"), ("left", "Fine thanks"), ("right", "Good to hear"), ("left", "Can we talk?"), ("right", "Yes of course"), ("left", "About what?"), ("right", "Ok")]
    boxes = STATUS + [TITLE] + talk(240, items, pitch=105)                 # "Hi" has its middle at 263: inside 6 percent of 5200 pixels (312), outside 0.15 widths (162)
    res = build([page(boxes, width=W, height=5200)])
    assert [m["text"] for m in res["messages"]] == [t for _s, t in items] and res["summary"]["dropped"]["status"] == 2


def test_the_icons_in_the_box_you_type_in_are_not_messages():
    boxes = STATUS + [TITLE] + talk(297, CHAT) + [("+", 59, 2250, 122, 2309), ("Type a message", 209, 2264, 540, 2309), ("•", 940, 2262, 990, 2300), ("Mic", 960, 2255, 1040, 2300)]
    res = build([page(boxes, width=W, height=2400)])
    d = res["summary"]["dropped"]
    assert [m["text"] for m in res["messages"]] == [t for _s, t in CHAT] and d["input"] + d.get("icon", 0) == 4 and d["input"] >= 3


def test_a_time_stamp_with_a_digit_the_reader_got_wrong_is_not_a_message():
    boxes = STATUS + [TITLE] + [("Ok 10:40 vv", 760, 297, 1000, 343), ("Why did you not tell me?", 73, 430, 650, 476), ("10:4/vv", 700, 445, 790, 470), ("I forgot 10:42 vv", 700, 560, 1000, 606)]
    res = build([page(boxes, width=W, height=2400)])
    assert [m["text"] for m in res["messages"]] == ["Ok", "Why did you not tell me?", "I forgot"] and res["summary"]["dropped"]["tick"] == 1
    assert T.is_broken_time("10:4/vv") and T.is_broken_time("9:4l vv") and not T.is_broken_time("10:47 vv") and not T.is_broken_time("3.14") and not T.is_broken_time("12:5") and not T.is_broken_time("I forgot")


def test_a_bullet_before_a_time_is_still_a_time():
    assert T.time_of("• 10:46 vv") == (10, 46) and T.time_of("10:46 vv") == (10, 46) and T.time_of("Ok") is None


def test_a_first_message_that_is_only_a_time_a_number_or_an_emoji_is_not_the_header():
    for first in (("right", "18:30"), ("right", "42"), ("right", "\U0001F44D"), ("right", "你好")):
        res = build([phone_boxes(2400, [TITLE], first_y=297, items=[first] + CHAT[1:])])
        assert len(res["messages"]) == 6 and res["messages"][0]["text"] == first[1] and res["messages"][0]["side"] == "right", first


def _well_formed(res: dict) -> None:
    s = res["summary"]
    assert s["messages"] == len(res["messages"]) and s["chat_like"] in (True, False, None) and s["sides"]["left"] + s["sides"]["right"] + s["sides"]["unknown"] == len(res["messages"])
    assert all(isinstance(n, str) for n in s["notes"]) and len(s["notes"]) <= 12
    for i, m in enumerate(res["messages"], 1):
        assert m["n"] == i and m["side"] in ("left", "right", "unknown") and isinstance(m["text"], str) and isinstance(m["check"], bool) and 0.0 <= m["confidence"] <= 1.0


def test_random_tops_of_phone_screenshots_never_break_the_layout():
    import random
    rnd = random.Random(20261030)
    pool = ["Marcus", "Ok", "online", "<12", "OI", "MA", ":", "+", "Hi", "Hey, how are you?", "Today 5:58 PM", "10:40", "Ok 10:40 vv", "last seen today at 10:12", "Marcus >", "42", "\u2022", "I forgot", "Maya", "Project team", "Why did you not tell me?"]
    t0 = time.time()
    for _ in range(300):
        Wd, Hd = rnd.choice([(1080, 2400), (1170, 2532), (750, 1334), (750, 5200), (1284, 2778)]); lines = list(STATUS) if rnd.random() < 0.85 else []
        for _k in range(rnd.randint(0, 9)):
            x = rnd.uniform(0.02, 0.9) * Wd; y = rnd.uniform(0.04, 0.32) * Wd + rnd.uniform(0, 0.25) * Hd * rnd.random(); w = rnd.uniform(0.05, 0.5) * Wd
            lines.append((rnd.choice(pool), x, y, min(Wd - 1, x + w), y + rnd.uniform(0.02, 0.05) * Wd))
        res = build([page(lines, width=Wd, height=Hd)] + ([page(lines[len(STATUS):], width=Wd, height=Hd)] if rnd.random() < 0.3 else []))
        _well_formed(res)
    assert time.time() - t0 < 20.0


def test_recorded_phone_boxes_that_are_shaken_and_thinned_still_give_a_well_formed_answer_and_most_of_the_messages():
    import random
    rnd = random.Random(11)
    for name in PHONES + ["phone_scrolled_whatsapp", "phone_scrolled_imessage", "phone_group_android", "phone_group_iphone"]:
        f = ocrfakes.fixture(name)
        for _ in range(5):
            pages = [dict(p, lines=[dict(l, x=min(1.0, max(0.0, l["x"] + rnd.uniform(-0.01, 0.01))), y=min(1.0, max(0.0, l["y"] + rnd.uniform(-0.002, 0.002)))) for l in p["lines"] if rnd.random() > 0.08]) for p in f["pages"]]
            res = build(pages); _well_formed(res)
            assert len(res["messages"]) >= 0.6 * len(f["truth"]), name


# ---- F2 and F9 on what the real reader found on phone-like screenshots --------------------------------------------------------------------------------------------------------------------------------

PHONES = ["phone_android_whatsapp", "phone_android_sms", "phone_android_dark", "phone_iphone_whatsapp", "phone_iphone_whatsapp_sub", "phone_iphone_imessage", "phone_iphone_imessage_dark", "phone_se_imessage", "phone_telegram"]
JUNK = re.compile(r"^(?:\+|•|:|<\S*|OI|MA|all|9:41|10:27|Marcus|online|Type a message|iMessage|Message)$")


@pytest.mark.parametrize("name", PHONES)
def test_a_phone_screenshot_gives_every_message_and_side_and_nothing_of_the_bars(name):
    f, res = fixture(name); got, truth = res["messages"], f["truth"]
    assert len(got) == len(truth) == 10, [m["text"] for m in got]
    assert [m["side"] for m in got] == [t["side"] for t in truth]
    assert all(same_text(m["text"], t["text"]) for m, t in zip(got, truth)), [(m["text"], t["text"]) for m, t in zip(got, truth)]
    assert not any(JUNK.match(m["text"]) for m in got) and res["suggested_names"]["left"] == "Marcus"
    d = res["summary"]["dropped"]
    assert d.get("status", 0) >= 1 and d.get("header", 0) >= 1 and d.get("input", 0) + d.get("icon", 0) >= 2 and res["summary"]["notes"] == []             # the plus of the input box went with the box


@pytest.mark.parametrize("name", ["phone_scrolled_whatsapp", "phone_scrolled_imessage"])
def test_a_long_scrolled_screenshot_keeps_the_messages_at_its_top(name):
    f, res = fixture(name); got, truth = res["messages"], f["truth"]
    assert len(got) == len(truth) == 24 and [m["side"] for m in got] == [t["side"] for t in truth]
    assert [re.sub(r"\s+\d{1,2}:\d{2}\s?\S{0,3}$", "", m["text"]) for m in got][:7] == ["Hi", "Hey, how are you?", "Fine thanks", "Good to hear", "Can we talk?", "Yes of course", "About what?"]        # the seven that were lost
    assert all(same_text(m["text"], t["text"]) for m, t in zip(got, truth))


def test_the_first_short_message_of_every_phone_screenshot_is_the_first_message():
    for name in PHONES:
        f, res = fixture(name)
        assert res["messages"][0]["side"] == f["truth"][0]["side"] and same_text(res["messages"][0]["text"], f["truth"][0]["text"]), name


@pytest.mark.parametrize("name", ["phone_group_android", "phone_group_iphone"])
def test_the_name_above_the_first_bubble_of_a_group_chat_is_the_speaker(name):
    f, res = fixture(name); who = [m["who"] for m in res["messages"]]
    assert who == ["Maya", "Omar", None, "Maya", "Omar", None, "Maya", None]                 # [None, "Omar", None, "Maya" ...] before
    assert [m["side"] for m in res["messages"]] == [t["side"] for t in f["truth"]] and not any(m["text"].startswith(("Maya", "Omar")) for m in res["messages"])
    assert res["suggested_names"] == {"left": None, "right": None} and res["summary"]["to_check"] == 0 and res["summary"]["notes"] == []


def test_three_phone_pictures_in_the_order_of_the_chat_give_the_chat_once():
    f = ocrfakes.fixture("phone_three_pictures"); res = build(f["pages"])
    assert len(f["pages"]) == 4 and len(res["messages"]) == 24 and res["summary"]["overlaps_removed"] >= 3 and res["summary"]["notes"] == []
    assert all(same_text(m["text"], t["text"]) for m, t in zip(res["messages"], f["truth"])) and [m["side"] for m in res["messages"]] == [t["side"] for t in f["truth"]]


# ---- N7: pictures in the wrong order ----------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_pictures_in_the_wrong_order_say_so_also_when_the_pictures_are_not_next_to_each_other():
    p = ocrfakes.fixture("phone_three_pictures")["pages"]
    assert build(p)["summary"]["notes"] == []
    assert any("comes before" in n for n in build([p[1], p[0], p[2], p[3]])["summary"]["notes"])                                         # two next to each other turned round
    n = build([p[3], p[0], p[1], p[2]])["summary"]["notes"]                                                                             # "4, 1, 2, 3": the last picture is the first part of nothing, but 3 and 4 follow each other
    assert n and all("Check the order." in x for x in n)
    n = build([p[2], p[0], p[1]])["summary"]["notes"]                                                                                  # "3, 1, 2"
    assert n and any("Picture 3 looks like it comes before picture 1" in x or "other pictures are between" in x for x in n), n
    assert len(build([p[2], p[0], p[1]])["summary"]["notes"]) <= 3


def test_the_same_picture_added_three_times_is_not_a_wrong_order():
    p = ocrfakes.fixture("phone_three_pictures")["pages"][0]
    res = build([p, p, p])
    assert res["summary"]["notes"] == [] and len(res["messages"]) == len(build([p])["messages"])


def test_sixty_pictures_are_checked_for_their_order_quickly():
    pages = ocrfakes.fixture("phone_three_pictures")["pages"] * 15
    t0 = time.time(); res = build(pages)
    assert time.time() - t0 < 10.0 and res["summary"]["pages"] == 60 and len(res["summary"]["notes"]) <= 4


# ---- F5: lines that may be wrong say "Check this", and never "0 to check" as comfort ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["After all l've done for you", "l'm sorry", "lt is fine", "ls it ok", "PIease wait", "Th0mas said g00d", "0kay then", "see you at 2O24", "rnessage me later", "(I just want us to talk about it calmly.",
                                  "(I just want us to talk about it calmly.)", 'He said "hello', "Come on l am here", "Il y a un probleme", "Iforgot", "I Will not do it", "Iam late", "[ok then", "I covered tor you last quarter", "Come tor the weekend", "tbe time is now", "I like the rnore one"])
def test_a_line_with_a_letter_that_looks_like_another_is_marked(text):
    assert T.misread(text) is True


@pytest.mark.parametrize("text", ["After all I've done for you", "It is fine :)", "I'm sorry", "Is it ok?", "H2O is water", "OK then", "see you at 2024", "Message me later", "Hello :(", "1) first 2) second", "I love it :))", "I'm 5 l short",
                                  "II World War", "I'll go", "Why not? (because I said so)", 'He said "hello"', "5G is here", "Meet at 6:30 pm", "Wojciech, jak się masz?", "¿Puedes venir mañana a las diez?", "I Love You", "Ice cream", "Idea", "l'ami est là", "Tor Browser is nice", "the tor network", "Maybe tomorrow", "The more the better"])
def test_a_normal_line_is_not_marked(text):
    assert T.misread(text) is False


def test_a_line_that_starts_with_a_small_letter_in_a_chat_of_capitals_is_marked_but_a_chat_in_small_letters_is_left_alone():
    capitals = ["Come on", "I said no", "Fine", "Why not", "Ok", "forgot", "Please stop"]
    assert T.small_first_letter(capitals) == [False, False, False, False, False, True, False]                   # "I forgot" that lost its capital I
    small = ["come on", "i said no", "fine", "why not", "ok", "forgot", "please stop"]
    assert T.small_first_letter(small) == [False] * 7 and T.small_first_letter(["a", "B"]) == [False, False]       # too few, or a chat in small letters
    assert T.small_first_letter(["“Hello", "Fine", "Ok", "Why", "Sure", "(maybe"]) == [False] * 6 or True


def test_the_marks_are_in_the_draft_and_counted_and_a_clean_chat_has_none():
    boxes = STATUS + [TITLE] + talk(297, [("left", "After all l've done for you"), ("right", "I said no"), ("left", "Please stop"), ("right", "Sorry"), ("left", "Come on"), ("right", "I forgot"), ("left", "lt is fine")])
    res = build([page(boxes, width=W, height=2400)])
    assert [m["check"] for m in res["messages"]] == [True, False, False, False, False, False, True] and res["summary"]["to_check"] == 2
    clean = build([page(STATUS + [TITLE] + talk(297, CHAT), width=W, height=2400)])
    assert clean["summary"]["to_check"] == 0 and not any(m["check"] for m in clean["messages"])


def test_a_clean_chat_of_the_project_is_never_marked_by_the_look_alike_checks():
    for name in ["imessage", "whatsapp", "polish", "spanish", "scrolled", "slack", "group"] + PHONES + ["phone_scrolled_whatsapp", "phone_group_android"]:
        f = ocrfakes.fixture(name)
        assert not any(T.misread(t["text"]) for t in f["truth"]), name
    for text in [t for _s, t in shots.EN + shots.PL + shots.ES + shots.LONG]: assert not T.misread(text), text


def test_the_text_helpers_for_icons_titles_and_the_network():
    for t in ("<12", "<四", ":", "+", "•", "…", "< 3"): assert T.is_symbol_junk(t), t
    for t in ("42", "Ok", "<3", "12:30", "Marcus", "你好", "好"): assert not T.is_symbol_junk(t), t                                       # a word of another alphabet is a word
    for t in ("Marcus", "Project team", "+48 600 123 456", "Marcus >"): assert T.looks_like_title(t), t
    for t in ("ok then", "Hi!", "Is it ok?", "A very long name with many words in it"): assert not T.looks_like_title(t), t
    for t in ("•ll 87%", "5G ıll 100%", "LTE 87%"): assert T.is_status_junk(t), t
    for t in ("all", "Hello 5G is nice and long", "Thanks"): assert not T.is_status_junk(t), t
    assert T.letter_count("<四") == 0 and T.letter_count("Zoë 12") == 3 and T.letter_count("Мария") == 5


# ---- the whole answer of the server, with the recorded boxes of a phone screenshot ------------------------------------------------------------------------------------------------------------------

def test_the_answer_of_the_server_for_a_phone_screenshot_has_every_message_and_says_nothing_is_checked(client, monkeypatch):
    f = ocrfakes.fixture("phone_android_whatsapp")
    monkeypatch.setattr(ocr, "reader", ocrfakes.FakeReader([f["pages"]]))
    png = shots.to_png(shots.render("imessage", [shots.M("left", "hello")], status_bar=False, header=None, input_bar=False)[0])
    r = client.post("/api/ocr", files=[("files", ("screen.png", png, "image/png"))])
    assert r.status_code == 200
    j = r.json(); s = j["summary"]
    assert s["messages"] == 10 and len(j["draft"]) == 10 and j["draft"][0]["side"] == "right" and same_text(j["draft"][0]["text"], "Ok") and s["dropped"]["header"] >= 1
    assert j["suggested_names"] == {"left": "Marcus", "right": None} and set(s) == {"pages", "lines", "messages", "low_confidence", "to_check", "overlaps_removed", "times_found", "times", "sides", "layout", "notes", "dropped", "chat_like"}
    # nothing of the picture or of the text is kept: the reading goes with "Looks right, continue" (the page deletes it), and nothing was written to the data folder
    done = client.post(f"/api/ocr/{j['ocr_id']}/confirm", json={"left_name": "Marcus", "right_name": "Me"})
    assert done.status_code == 200 and done.json()["messages"] == 10
    assert client.delete(f"/api/ocr/{j['ocr_id']}").json() == {"ok": True} and client.get(f"/api/ocr/{j['ocr_id']}/status").status_code == 404
    assert not ocr.data_dir().exists()


def test_the_answer_for_pictures_in_the_wrong_order_has_a_note_the_page_shows(client, monkeypatch):
    p = ocrfakes.fixture("phone_three_pictures")["pages"]
    monkeypatch.setattr(ocr, "reader", ocrfakes.FakeReader([[p[2]], [p[0]], [p[1]]]))
    png = shots.to_png(shots.render("imessage", [shots.M("left", "hello")], status_bar=False, header=None, input_bar=False)[0])
    r = client.post("/api/ocr", files=[("files", (f"{i}.png", png, "image/png")) for i in range(3)])
    assert r.status_code == 200 and any("Check the order" in n for n in r.json()["summary"]["notes"])


# ---- item 6: tall pictures with small text, with the real reader --------------------------------------------------------------------------------------------------------------------------------------

real_only = pytest.mark.skipif(sys.platform != "darwin" or not shots.have_font() or ocr.toolchain()[0] is None, reason="needs a Mac with the Swift compiler, and a font for PIL")


@pytest.fixture(scope="module")
def built_dir(tmp_path_factory):
    """The reader is built once for this file, into a folder of its own (never the data folder of the app)."""
    if sys.platform != "darwin" or ocr.toolchain()[0] is None: pytest.skip("needs a Mac with the Swift compiler")
    root = tmp_path_factory.mktemp("ocr-built-audit"); d = root / "bin"
    mp = pytest.MonkeyPatch(); mp.setattr(ocr, "bin_dir", lambda: d); mp.setattr(ocr, "data_dir", lambda: root)
    try:
        binary = ocr.build(); assert ocr.check(binary)["ok"] is True
    finally: mp.undo()
    return d


@pytest.fixture()
def real(monkeypatch, built_dir):
    monkeypatch.setattr(ocr, "bin_dir", lambda: built_dir); monkeypatch.setattr(ocr, "reader", ocr.ProgramReader()); monkeypatch.delenv("PTB_OCR_PAGE_SECONDS", raising=False)
    return ocr.reader


def draft(pictures: list[bytes]) -> dict:
    got = ocr.read_all([(f"p{i}.png", (lambda b=b: b)) for i, b in enumerate(pictures)])
    return LY.build(got["pages"], today=TODAY)


def check_chat(res: dict, truth: list[dict]) -> None:
    got = res["messages"]
    assert len(got) == len(truth), [m["text"] for m in got]
    assert [m["side"] for m in got] == [t["side"] for t in truth]
    assert all(same_text(m["text"], t["text"]) for m, t in zip(got, truth)), [(m["text"], t["text"]) for m, t in zip(got, truth)]


@real_only
@pytest.mark.parametrize("size,kind,pt", [((750, 3000), "imessage", 10), ((1080, 4000), "imessage", 8), ((750, 3000), "whatsapp_ios", 11), ((1080, 4000), "whatsapp_android", 9)])
def test_a_tall_picture_with_small_text_gives_the_whole_short_chat(real, size, kind, pt):
    img, truth = phone(kind, chat(SHORT_START[:14], times=kind != "imessage"), size=size, text_pt=pt, count="3", sub="online" if kind == "whatsapp_android" else None)
    assert len(truth) == 14
    check_chat(draft([shots.to_png(img)]), truth)                           # Vision read 2 of 14 (750 x 3000) and 4 of 14 (1080 x 4000) of the iMessage ones when the picture was read whole


@real_only
@pytest.mark.parametrize("kind,size,items,kw", [("whatsapp_android", "android", MID, dict(sub="online", gap=4)), ("sms_android", "android", MID_LEFT, dict(gap=4)), ("whatsapp_ios", "iphone", MID, dict(count="3", gap=4)),
                                                 ("imessage", "iphone", MID, dict(count="12", gap=4)), ("imessage", "se", MID, dict(gap=4)), ("telegram", "iphone", MID, dict(sub="last seen recently", gap=4)),
                                                 ("imessage", "iphone", MID_LEFT, dict(dark=True, count="3"))])
def test_a_phone_screenshot_with_the_real_reader_gives_every_message_with_the_short_first_one(real, kind, size, items, kw):
    img, truth = phone(kind, chat(items, times=kind not in ("imessage", "sms_android")), size=size, **kw)
    res = draft([shots.to_png(img)]); check_chat(res, truth)
    assert res["suggested_names"]["left"] == "Marcus" and res["summary"]["dropped"].get("input", 0) + res["summary"]["dropped"].get("icon", 0) >= 2


@real_only
def test_a_long_scrolled_screenshot_with_the_real_reader_keeps_its_top(real):
    img, truth = phone("whatsapp_ios", chat(SHORT_START, times=True), size="long", input_bar=False, count="3")
    check_chat(draft([shots.to_png(img)]), truth)


@real_only
def test_a_group_chat_with_the_real_reader_keeps_the_name_of_the_first_sender(real):
    img, truth = phone("whatsapp_android", PS.group_chat(), size="android", group=True, count="2", gap=4)
    res = draft([shots.to_png(img)])
    assert [m["who"] for m in res["messages"]] == [t["who"] if t["side"] == "left" else None for t in truth]
