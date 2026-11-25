"""Boxes of text -> a chat. The layout step is pure Python, so these tests feed it boxes: boxes that Apple's Vision found on SYNTHETIC screenshots (recorded in tests/ocr_fixtures by tests/make_ocr_fixtures.py: iMessage-like,
WhatsApp-like, a group chat, a Slack-like list, a keyboard, scrolled pictures, two languages) and boxes made up here for the cases a drawing cannot show (a split bubble, a side list, a table, a transcript).
No real chat, no real screenshot and no Vision is used."""
import re, time
from datetime import date
import pytest
import ocrfakes
from ocrfakes import page
from ptb_app import ocr_layout as LY, ocr_text as T

TODAY = date(2026, 10, 30)


def lev(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1): cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def norm(s: str) -> str:
    return re.sub(r"\s+", "", s).casefold()


def cer(truth: list[str], got: list[str]) -> float:
    want, have = norm("".join(truth)), norm("".join(got))
    return lev(want, have) / max(1, len(want))


def build(pages: list[dict], today: date = TODAY) -> dict:
    return LY.build([dict(p, n=i) for i, p in enumerate(pages, 1)], today=today)


def run_fixture(name: str) -> tuple[dict, list[dict]]:
    f = ocrfakes.fixture(name)
    return build(f["pages"]), f["truth"]


ALL = ["imessage", "imessage_keyboard", "imessage_dark", "whatsapp", "whatsapp_dark", "polish", "spanish", "group", "scrolled", "scrolled_pdf", "spanish_arial", "whatsapp_dark_helvetica", "wrapped_end", "whatsapp_cropped", "group_once"]


# ---- recorded boxes of every style -----------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ALL)
def test_each_style_gives_the_messages_the_sides_and_the_names(name):
    res, truth = run_fixture(name); got = res["messages"]
    assert len(got) == len(truth), name
    assert [m["side"] for m in got] == [t["side"] for t in truth], name                          # the sides come from where the bubbles sit
    assert [m["who"] for m in got] == [t["who"] for t in truth], name                            # the names above the bubbles of a group chat
    assert cer([t["text"] for t in truth], [m["text"] for m in got]) < 0.05, name                # under 5 percent of the letters wrong
    assert [m["n"] for m in got] == list(range(1, len(got) + 1))
    s = res["summary"]
    assert s["messages"] == len(got) and s["pages"] == len(ocrfakes.fixture(name)["pages"]) and s["lines"] >= len(got)


@pytest.mark.parametrize("name", ALL + ["slack"])
def test_nothing_that_is_not_the_chat_is_left_in_a_message(name):
    res, _ = run_fixture(name)
    junk = re.compile(r"(?i)^(9:41|5g 87|delivered|read \d|imessage|type a message|message|online|ting|space|return|123|[a-z])$")
    for m in res["messages"]:
        assert not junk.match(m["text"].strip()), (name, m["text"])
        assert not re.search(r"\b(?:9:41|Delivered|Type a message)\b", m["text"]), (name, m["text"])


def test_the_status_bar_the_header_the_input_box_and_delivered_are_dropped_and_counted():
    res, _ = run_fixture("imessage")
    d = res["summary"]["dropped"]
    assert d == {"status": 2, "header": 1, "note": 1, "input": 1}
    assert res["suggested_names"] == {"left": "Ting", "right": None}                              # the name in the header is the person on the left


def test_a_wide_first_message_under_the_header_is_not_taken_for_the_title():
    res, truth = run_fixture("spanish_arial")                                                    # the first message is one line of 32 characters, as wide as two thirds of the screen
    assert [m["side"] for m in res["messages"]] == ["left", "right", "left"] and res["messages"][0]["text"] == "¿Puedes venir mañana a las diez?" and res["summary"]["dropped"]["header"] == 2
    res = build([page([("Ting", 480, 190, 690, 235)] + chat_page(TWO, start=330))])               # a title is short and centred: it is still dropped
    assert [m["text"] for m in res["messages"]][0] == "Are you free on Friday?" and res["summary"]["dropped"]["header"] == 1


def test_the_time_inside_a_bubble_gives_the_right_edge_of_a_short_message_on_the_right():
    res, truth = run_fixture("whatsapp_dark_helvetica")                                           # "No, sorry. I can't this week." sits near the middle, its time at the right edge of the bubble
    assert [m["side"] for m in res["messages"]] == [t["side"] for t in truth] and "unknown" not in [m["side"] for m in res["messages"]]


def test_the_short_end_of_a_wrapped_line_stays_in_its_bubble():
    res, truth = run_fixture("wrapped_end")                                                        # "I do not remember which one it" / "was.": the box of "was." sits low, as it has no tall letters
    assert len(res["messages"]) == len(truth) == 10 and res["messages"][8]["text"] == "I do not remember which one it was."


def test_a_screenshot_with_no_status_bar_loses_the_name_and_the_online_line_of_its_header():
    res, truth = run_fixture("whatsapp_cropped")
    assert len(res["messages"]) == 9 and res["summary"]["dropped"]["header"] == 2 and res["suggested_names"] == {"left": "Marek", "right": None}
    assert not any(m["text"] in ("Marek", "online") or m["text"].startswith("Marek ") for m in res["messages"])


def test_a_person_who_writes_once_in_a_group_has_a_name_above_the_bubble_like_the_others():
    res, truth = run_fixture("group_once")
    assert [m["who"] for m in res["messages"]] == ["Marek", None, "Anna", None, "Marek", "Marek", None, "Marek"] and not any(m["text"].startswith(("Anna", "Marek")) for m in res["messages"])


def test_a_name_that_was_not_taken_as_a_name_says_check_this():
    res, truth = run_fixture("group_small")                                                        # three messages: no name comes twice, so the names stay in the words, and they are marked
    assert [m["check"] for m in res["messages"]] == [True, False, True] and res["messages"][0]["text"].startswith("Anna ") and res["messages"][2]["text"].startswith("Marek ")
    assert not any(m["check"] for m in run_fixture("spanish")[0]["messages"]) and not any(m["check"] for m in run_fixture("imessage")[0]["messages"])         # a chat of two people has no such mark


def test_a_keyboard_is_dropped_whole():
    res, truth = run_fixture("imessage_keyboard")
    assert res["summary"]["dropped"]["keyboard"] >= 20 and len(res["messages"]) == len(truth) == 6
    assert all(len(m["text"]) > 1 for m in res["messages"])


def test_an_imessage_label_gives_the_first_message_under_it_its_time_and_the_next_ones_none():
    res, _ = run_fixture("imessage")
    ts = [m["t"] for m in res["messages"]]
    assert ts[0] == "17:58" and all(t is None for t in ts[1:])                                    # "Today" has no date, so only the time of day; the others have no time of their own
    assert res["summary"]["times_found"] == 1 and res["summary"]["times"] == "time_of_day"
    dark, _ = run_fixture("imessage_dark")
    assert [m["t"] for m in dark["messages"] if m["t"]] == ["21:12", "08:03"] and dark["summary"]["notes"] == []


def test_a_full_date_with_a_time_gives_an_iso_time_and_the_year_comes_from_the_weekday():
    res, _ = run_fixture("scrolled")
    assert res["messages"][0]["t"] == "2024-02-20T18:51:00"                                       # "Tue, Feb 20 at 6:51 PM": the latest year in which 20 February was a Tuesday
    assert res["summary"]["times"] == "date_and_time"


def test_whatsapp_gives_every_message_its_own_time_and_the_date_of_the_chip():
    res, _ = run_fixture("whatsapp")
    assert [m["t"] for m in res["messages"]] == [f"2024-03-12T10:{40 + i:02d}:00" for i in range(9)]
    assert res["summary"]["times_found"] == 9 and res["summary"]["times"] == "date_and_time"
    pl, _ = run_fixture("polish")
    assert pl["messages"][0]["t"] == "2024-03-12T18:20:00" and "Cześć" in pl["messages"][0]["text"]  # "12 marca 2024", and the letters of a second language survive


def test_a_time_inside_the_bubble_is_not_part_of_the_text():
    res, _ = run_fixture("whatsapp")
    for m in res["messages"]: assert not re.search(r"\d{1,2}:\d{2}", m["text"]) and not m["text"].endswith(("v", "vv", "VV")), m["text"]


def test_a_relative_day_gives_the_time_of_day_only():
    res, _ = run_fixture("whatsapp_dark")
    assert all(m["t"] is None or re.fullmatch(r"\d\d:\d\d", m["t"]) for m in res["messages"]) and res["summary"]["times"] == "time_of_day"


def test_the_name_above_a_bubble_on_the_left_is_the_speaker_and_a_run_of_bubbles_keeps_it():
    res, truth = run_fixture("group")
    assert [m["who"] for m in res["messages"]] == ["Marek", None, "Anna", None, "Marek", "Anna", None]
    assert all(not m["text"].startswith(("Marek", "Anna")) for m in res["messages"])             # the name is not part of the text
    assert res["suggested_names"] == {"left": None, "right": None}                                 # the header of a group names the group, not a person


def test_a_bubble_where_only_the_name_was_read_is_an_empty_message_to_check_not_a_message_called_by_the_name():
    items = []; y = 300
    for side, who, text in [("left", "Anna", ["Can you come on Friday?"]), ("right", None, ["Maybe"]), ("left", "Marek", ["I can come if it is early", "in the morning."]), ("left", "Marek", []), ("right", None, ["Ok then"]), ("left", "Anna", ["Great", "see you there"])]:
        if who:
            items.append((who, 81, y, 81 + len(who) * 26, y + 40)); y += 56
            for k, line in enumerate(text): items.append((line, 81, y + k * 60, 81 + len(line) * 24, y + k * 60 + 50))
            y += max(1, len(text)) * 60 + 70
        else:
            items += bubble(side, text, y); y += 66 * len(text) + 70
    res = build([page(items)])
    assert [m["who"] for m in res["messages"]] == ["Anna", None, "Marek", "Marek", None, "Anna"]
    lost = res["messages"][3]
    assert lost["text"] == "" and lost["check"] is True and lost["confidence"] == 0.0 and lost["side"] == "left"


def test_a_list_with_names_and_times_has_no_sides_so_the_names_give_them():
    res, truth = run_fixture("slack")
    assert res["summary"]["layout"] == "named"
    assert [m["who"] for m in res["messages"]] == [t["who"] for t in truth]
    assert [m["side"] for m in res["messages"]] == ["left" if t["who"] == "Anna Kowalska" else "right" for t in truth]
    assert res["suggested_names"] == {"left": "Anna Kowalska", "right": "Marek Nowak"}
    assert cer([t["text"] for t in truth], [m["text"] for m in res["messages"]]) < 0.05


def test_scrolled_pictures_lose_the_lines_they_repeat_and_keep_every_message_once():
    for name in ("scrolled", "scrolled_pdf"):
        f = ocrfakes.fixture(name); res = build(f["pages"]); got = res["messages"]
        assert len(got) == len(f["truth"]) == 18 and res["summary"]["overlaps_removed"] >= 2, name
        assert len({norm(m["text"]) for m in got}) == 18                                           # no message twice
        assert [norm(m["text"]) for m in got][:2] == [norm("Hi! Are you coming to the dinner on Friday?").replace("!", "."), norm("I think so. What time does it start?")] or cer([m["text"] for m in got][:2], ["Hi! Are you coming to the dinner on Friday?", "I think so. What time does it start?"]) < 0.05
        assert [m["side"] for m in got] == [t["side"] for t in f["truth"]]


def test_the_same_picture_twice_is_one_chat():
    f = ocrfakes.fixture("whatsapp"); once = build(f["pages"]); twice = build(f["pages"] * 2)
    assert [m["text"] for m in twice["messages"]] == [m["text"] for m in once["messages"]]
    assert twice["summary"]["overlaps_removed"] >= 9 and twice["summary"]["pages"] == 2


def test_pictures_in_the_wrong_order_are_said_so_and_the_order_is_kept():
    f = ocrfakes.fixture("scrolled"); a, b = f["pages"]
    res = build([b, a])
    assert any("comes before" in n for n in res["summary"]["notes"])
    assert [m["text"] for m in res["messages"]][:1] != ["Hi! Are you coming to the dinner on Friday?"]       # the order of the person is final


def test_the_boxes_of_a_message_are_kept_for_the_check_screen():
    res, _ = run_fixture("imessage")
    for m in res["messages"]:
        assert m["boxes"] and all(len(b) == 5 and b[0] == 1 and all(0.0 <= v <= 1.0 for v in b[1:]) for b in m["boxes"])
    assert len(res["messages"][2]["boxes"]) == 2                                                    # a bubble of two lines has two boxes
    assert {"n", "side", "who", "text", "t", "confidence", "check", "page", "boxes"} == set(res["messages"][0])


def test_the_summary_says_what_was_found():
    res, _ = run_fixture("whatsapp")
    s = res["summary"]
    assert set(s) == {"pages", "lines", "messages", "low_confidence", "to_check", "overlaps_removed", "times_found", "times", "sides", "layout", "notes", "dropped", "chat_like"}
    assert s["sides"] == {"left": 5, "right": 4, "unknown": 0} and s["layout"] == "two_sides" and s["low_confidence"] == 0 and s["to_check"] == 0 and s["chat_like"] is True


# ---- boxes made up here -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def bubble(side: str, lines: list[str], y: float, W: int = 1170, h: int = 52, cw: int = 24, conf: float = 1.0) -> list[tuple]:
    """The boxes of one bubble, drawn the way a phone does: left bubbles start at the left margin, right bubbles end at the right margin, lines are 66 px apart."""
    out = []; width = max(min(len(t) * cw, 760) for t in lines); x0 = 81 if side == "left" else 1093 - width
    for k, t in enumerate(lines): w = min(len(t) * cw, 760); out.append((t, x0, y + k * 66, x0 + w, y + k * 66 + h, conf))
    return out


def chat_page(items: list[tuple[str, list[str]]], start: float = 300, gap: float = 70, **kw) -> list[tuple]:
    out = []; y = start
    for side, lines in items:
        out += bubble(side, lines, y, **kw); y += len(lines) * 66 + gap
    return out


TWO = [("left", ["Are you free on Friday?"]), ("right", ["I think so. Why?"]), ("left", ["I need help with the move.", "It takes about three hours."]), ("right", ["Ok"]), ("left", ["Great, thank you so much."])]


def test_the_sides_come_from_where_the_bubbles_sit_even_without_a_status_bar_or_a_header():
    res = build([page(chat_page(TWO, start=40))])                                                   # a cropped screenshot: only bubbles
    assert [m["side"] for m in res["messages"]] == ["left", "right", "left", "right", "left"] and len(res["messages"]) == 5
    assert res["messages"][2]["text"] == "I need help with the move. It takes about three hours."
    assert res["summary"]["dropped"] == {}


def test_a_wide_bubble_that_nearly_fills_the_screen_still_gets_the_side_of_its_edge():
    items = TWO + [("left", ["This is a very long message that fills nearly the whole width of the screen because the person typed a lot of words."]), ("right", ["And this one is long as well, so it starts further to the right than the short ones do."])]
    items[-2] = ("left", ["This is a long message that fills much of the screen, since the", "person typed a lot of words and it goes on and on."]); items[-1] = ("right", ["And this one is long as well, so it starts further", "to the right than the short ones do, but it ends at the edge."])
    pages = page(chat_page(items, start=40, cw=26))
    res = build([pages])
    assert [m["side"] for m in res["messages"]] == ["left", "right", "left", "right", "left", "left", "right"]


def test_a_page_with_only_right_bubbles_and_a_page_with_only_left_bubbles():
    right = build([page(chat_page([("right", ["Ok"]), ("right", ["See you at six, I will be there on time."]), ("right", ["Bye"]), ("right", ["Thanks again for everything."])], start=40))])
    assert {m["side"] for m in right["messages"]} == {"right"} and len(right["messages"]) == 4
    left = build([page(chat_page([("left", ["Hello there"]), ("left", ["How are you today? It has been a long time."]), ("left", ["Fine"]), ("left", ["Call me later when you can."])], start=40))])
    assert {m["side"] for m in left["messages"]} == {"left"} and len(left["messages"]) == 4


def test_a_bubble_cut_by_the_end_of_one_picture_goes_on_at_the_top_of_the_next():
    a = chat_page(TWO[:2], start=40) + [("This is the start of a long message that does not fit on", 81, 2400, 81 + 1170 - 300, 2452, 1.0), ("the first picture, so it is cut right here at the bottom", 81, 2466, 81 + 1170 - 300, 2518, 1.0)]
    b = [("and it goes on at the top of the next picture, where the rest of it is.", 81, 2, 81 + 1170 - 300, 54, 1.0)] + chat_page([("right", ["Ok, I read it."])], start=140)
    res = build([page(a), page(b)])
    texts = [m["text"] for m in res["messages"]]
    assert len(texts) == 4 and texts[2].startswith("This is the start") and texts[2].endswith("where the rest of it is.") and texts[3] == "Ok, I read it."
    c = chat_page(TWO[:2], start=40) + [("Short message that is complete.", 81, 2400, 81 + 700, 2452, 1.0)]                # a message that is complete is not joined to the next one
    d = [("A different message at the top of the next picture.", 81, 300, 81 + 900, 352, 1.0)]
    assert len(build([page(c), page(d)])["messages"]) == 4


def test_a_side_list_of_other_chats_on_a_wide_screenshot_is_not_part_of_the_chat():
    W, H = 1600, 900; side = []
    for k in range(8): side += [(f"Contact {k}", 40, 100 + k * 90, 220, 130 + k * 90), ("last message preview...", 40, 132 + k * 90, 330, 158 + k * 90)]
    chat = []
    for k, (s, t) in enumerate([("left", "Hello, are you there?"), ("right", "Yes, I am here."), ("left", "Good, I have a question about Friday."), ("right", "Go ahead.")]):
        w = len(t) * 14; x0 = 420 if s == "left" else 1560 - w; chat.append((t, x0, 150 + k * 110, x0 + w, 182 + k * 110))
    res = build([page(side + chat, width=W, height=H)])
    assert [m["text"] for m in res["messages"]] == ["Hello, are you there?", "Yes, I am here.", "Good, I have a question about Friday.", "Go ahead."]
    assert res["summary"]["dropped"]["sidebar"] == 16


def test_a_transcript_in_a_table_names_the_rows_and_the_names_give_the_sides():
    rows = [("Ewa", ["How was the meeting today?"]), ("Ting", ["It was long, and I am tired."]), ("Ewa", ["Did they agree to the plan?"]), ("Ting", ["Not yet. We will see on Monday."]), ("Ewa", ["Ok, call me when you are home."])]
    lines = []; y = 200
    for who, text in rows:
        lines += [(who, 60, y, 60 + len(who) * 28, y + 36), (text[0], 330, y, 330 + len(text[0]) * 26, y + 36)]; y += 90
    res = build([page(lines, width=1800, height=2572)])
    assert [m["who"] for m in res["messages"]] == ["Ewa", "Ting", "Ewa", "Ting", "Ewa"] and [m["side"] for m in res["messages"]] == ["left", "right", "left", "right", "left"]
    assert res["messages"][1]["text"] == "It was long, and I am tired." and res["suggested_names"] == {"left": "Ewa", "right": "Ting"} and res["summary"]["layout"] == "named"


def test_a_transcript_with_the_name_above_each_paragraph():
    lines = []; y = 100
    for who, para in [("Ewa Kowalska", ["I think we should start", "early tomorrow."]), ("Ting Zhang", ["Fine with me, but I need", "the files first."]), ("Ewa Kowalska", ["I sent them an hour ago.", "Please check again."]),
                      ("Ting Zhang", ["Found them. Thank you."])]:
        lines.append((who, 90, y, 90 + len(who) * 24, y + 40)); y += 56
        for t in para: lines.append((t, 90, y, 90 + len(t) * 24, y + 40)); y += 54
        y += 70
    res = build([page(lines, width=1800, height=2572)])
    assert [m["who"] for m in res["messages"]] == ["Ewa Kowalska", "Ting Zhang", "Ewa Kowalska", "Ting Zhang"]
    assert res["messages"][0]["text"] == "I think we should start early tomorrow." and [m["side"] for m in res["messages"]] == ["left", "right", "left", "right"]


def test_name_colon_text_lines_are_a_transcript_too():
    lines = []; y = 100
    for k, (who, t) in enumerate([("Ewa", "Hello, how are you today?"), ("Ting", "I am fine, thank you."), ("Ewa", "Do you have time on Friday?"), ("Ting", "Yes, after lunch."), ("Ewa", "Great, see you then.")]):
        txt = f"{who}: {t}"; lines.append((txt, 90, y, 90 + len(txt) * 24, y + 40)); y += 110
    res = build([page(lines, width=1800, height=2572)])
    assert [m["who"] for m in res["messages"]] == ["Ewa", "Ting", "Ewa", "Ting", "Ewa"] and res["messages"][0]["text"] == "Hello, how are you today?"


def test_a_page_of_columns_is_not_a_chat_and_says_so():
    lines = []
    for r in range(10):
        for c, x in enumerate((60, 520, 980, 1440)): lines.append((f"cell {r}.{c} value", x, 200 + r * 60, x + 330, 236 + r * 60))
    res = build([page(lines, width=1800, height=2572)])
    assert any("columns of text" in n for n in res["summary"]["notes"]) and all(m["side"] == "unknown" and m["check"] for m in res["messages"])
    assert res["summary"]["chat_like"] is False


# ---- documents that are not chats: a report, a table of headings, a dashboard (the page asks "This may not be a chat" first) -----------------------------------------------------------------------

HEADINGS = ["Mechanism", "Function", "Other explanations", "What to check", "Evidence", "Context", "Risk", "Summary", "Next step", "Open question"]
PARAGRAPH = ("This row describes how the messages answer each other,", "and what it may do in the exchange, in plain words.")


def report_table(page_no: int = 1, rows: int = 8, offset: int = 0) -> dict:
    """A page that holds a table: a heading at the left of every row and a paragraph of two lines to the right of it. The page of a report, not of a chat."""
    lines = []; y = 200
    for k in range(rows):
        label = HEADINGS[(offset + k) % len(HEADINGS)]
        lines.append((label, 60, y, 60 + len(label) * 22, y + 36))
        for j, t in enumerate(PARAGRAPH): lines.append((t, 520, y + j * 44, 520 + len(t) * 22, y + j * 44 + 36))
        y += 150
    return page(lines, width=1800, height=2572, number=page_no)


def dashboard(page_no: int = 1) -> dict:
    """Small labels and percentages in a grid, as a screenshot of a statistics page has them."""
    lines = []
    for r in range(14):
        for c, x in enumerate((60, 520, 980, 1440)): lines.append((f"Share {r}.{c}: {10 + r * 3 + c}%", x, 140 + r * 80, x + 300, 176 + r * 80))
    return page(lines, width=1800, height=2572, number=page_no)


def test_the_headings_at_the_left_of_a_report_are_not_the_names_of_people():
    res = build([report_table()])
    assert len(res["messages"]) == 8 and all(m["who"] is None for m in res["messages"])
    assert res["messages"][0]["text"] == "Mechanism: This row describes how the messages answer each other, and what it may do in the exchange, in plain words." and res["messages"][2]["text"].startswith("Other explanations: ")       # the heading is part of the text
    assert all(m["side"] == "unknown" for m in res["messages"]) and res["suggested_names"] == {"left": None, "right": None}
    assert res["summary"]["chat_like"] is False and res["summary"]["layout"] != "named"


def test_a_pdf_of_a_dashboard_and_a_report_is_not_a_chat_and_no_page_makes_up_people():
    res = build([dashboard(1), dashboard(2), report_table(3, rows=10), report_table(4, rows=6, offset=3)])
    s = res["summary"]
    assert s["chat_like"] is False and s["sides"]["left"] == 0 and s["sides"]["right"] == 0 and s["sides"]["unknown"] == s["messages"] > 50
    assert not any(m["who"] for m in res["messages"]) and res["suggested_names"] == {"left": None, "right": None}
    assert sum("columns of text" in n for n in s["notes"]) == 2


def test_a_table_of_people_who_each_speak_more_than_once_is_still_a_transcript():
    rows = [("Ewa", "How was the meeting today?"), ("Ting", "It was long, and I am tired."), ("Ewa", "Did they agree to the plan?"), ("Ting", "Not yet. We will see on Monday."), ("Ewa", "Ok, call me when you are home."),
            ("Ting", "I will, after the train."), ("Ewa", "Good."), ("Ting", "Talk later.")]
    lines = []; y = 200
    for who, text in rows: lines += [(who, 60, y, 60 + len(who) * 28, y + 36), (text, 330, y, 330 + len(text) * 26, y + 36)]; y += 90
    res = build([page(lines, width=1800, height=2572)])
    assert [m["who"] for m in res["messages"]] == [w for w, _t in rows] and res["summary"]["chat_like"] is True and res["summary"]["layout"] == "named"


def test_a_chat_of_every_style_is_a_chat_and_a_few_messages_are_too_few_to_say():
    for name in ALL + ["slack"]:
        res, truth = run_fixture(name); assert res["summary"]["chat_like"] is (True if len(truth) >= 6 else None), name            # spanish has 3 messages: too few to say
    assert build([page(chat_page(TWO[:2], start=40))])["summary"]["chat_like"] is None
    one_side = [("right", ["Ok"]), ("right", ["See you at six, I will be there."]), ("right", ["Bye"]), ("right", ["Thanks again for everything."]), ("right", ["Sleep well"]), ("right", ["Talk soon"])]
    assert build([page(chat_page(one_side, start=40))])["summary"]["chat_like"] is True                                  # one person's bubbles are a chat too


def test_label_lines_that_are_all_different_are_words_of_a_note_and_not_people():
    lines = []; y = 100
    for label in HEADINGS[:8]: txt = f"{label}: {PARAGRAPH[0][:40]}"; lines.append((txt, 90, y, 90 + len(txt) * 24, y + 40)); y += 110
    res = build([page(lines, width=1800, height=2572)])
    assert all(m["who"] is None for m in res["messages"]) and res["messages"][0]["text"] == f"Mechanism: {PARAGRAPH[0][:40]}" and res["summary"]["chat_like"] is False


def test_a_low_confidence_line_marks_the_message_check_this():
    items = chat_page(TWO[:3], start=40)
    items[0] = items[0][:5] + (0.3,)
    res = build([page(items + chat_page([("right", ["Ok"])], start=600))])
    assert res["messages"][0]["check"] is True and res["messages"][0]["confidence"] == 0.3 and res["messages"][1]["check"] is False
    assert res["summary"]["low_confidence"] == 1 and res["summary"]["to_check"] == 1
    junk = build([page(chat_page([("left", ["Hello there, how are you"]), ("right", ["@@@@ ##### ~~~~ %%%%"]), ("left", ["Fine"]), ("right", ["Good"])], start=40))])
    assert junk["messages"][1]["check"] is True and junk["messages"][0]["check"] is False             # text that looks misread is flagged even when the reader was sure


def test_a_message_that_is_only_a_time_is_a_message_in_a_chat_that_has_no_times_in_its_bubbles():
    items = chat_page([("left", ["What time shall we meet?"]), ("right", ["18:30"]), ("left", ["Perfect, see you then."]), ("right", ["Ok"])], start=40)
    res = build([page(items)])
    assert [m["text"] for m in res["messages"]] == ["What time shall we meet?", "18:30", "Perfect, see you then.", "Ok"]


def test_a_centred_time_between_groups_is_a_label_and_a_name_with_a_time_starts_a_message():
    items = chat_page([("left", ["Hi there"]), ("right", ["Hello"])], start=40) + [("10:42 AM", 520, 300, 700, 340)] + chat_page([("left", ["Are you coming?"]), ("right", ["Yes"]), ("left", ["Fine"])], start=380)
    res = build([page(items)])
    assert [m["text"] for m in res["messages"]] == ["Hi there", "Hello", "Are you coming?", "Yes", "Fine"] and res["messages"][2]["t"] == "10:42"
    discord = []; y = 100
    for who, when, t in [("Anna", "Today at 10:42 AM", "Hello everyone"), ("Marek", "Today at 10:44 AM", "Hi Anna, how are you?"), ("Anna", "Today at 10:45 AM", "Fine, thanks"), ("Marek", "Today at 10:47 AM", "Good to hear")]:
        discord += [(f"{who}  {when}", 170, y, 700, y + 40), (t, 170, y + 56, 170 + len(t) * 24, y + 96)]; y += 190
    res = build([page(discord, width=1800, height=2572)])
    assert [m["who"] for m in res["messages"]] == ["Anna", "Marek", "Anna", "Marek"] and [m["t"] for m in res["messages"]] == ["10:42", "10:44", "10:45", "10:47"]


def test_numeric_dates_are_read_day_first_unless_a_day_above_twelve_says_otherwise():
    def chat(label: str) -> dict:
        items = [(label, 480, 300, 700, 340)] + [(t, x, y, x + w, y + 40) for t, x, y, w in [("Hello there", 90, 380, 300), ("Hi", 960, 480, 130), ("How are you", 90, 580, 300), ("Fine", 940, 680, 150)]]
        return build([page(items)])
    assert chat("12/03/2024")["messages"][0]["t"] is None                                                     # a date alone gives no time
    wa = []
    for k, (label, t) in enumerate([("12/03/2024", "10:40"), ("25/03/2024", "11:15")]):
        wa += [(label, 480, 300 + k * 500, 700, 340 + k * 500), ("Hello there friend", 90, 380 + k * 500, 450, 420 + k * 500), (t, 380, 440 + k * 500, 450, 470 + k * 500), ("Hi", 960, 480 + k * 500, 1090, 520 + k * 500), (t, 1000, 540 + k * 500, 1090, 570 + k * 500)]
    res = build([page(wa)])
    assert [m["t"] for m in res["messages"] if m["t"]][:1] == ["2024-03-12T10:40:00"]


def test_no_lines_at_all_is_an_empty_draft_and_never_an_error():
    res = build([page([])])
    assert res["messages"] == [] and res["summary"]["messages"] == 0 and res["suggested_names"] == {"left": None, "right": None}


def test_sixty_pages_are_laid_out_quickly():
    items = chat_page(TWO * 4, start=40); pages = [page(items) for _ in range(60)]
    t0 = time.time(); res = build(pages)
    assert time.time() - t0 < 5.0 and res["summary"]["pages"] == 60


def test_a_lone_bar_between_words_is_a_capital_i():
    assert LY.tidy("when | was young | said") == "when I was young I said" and LY.tidy("a|b") == "a|b"
    assert LY.tidy("I am not. |just asked") == "I am not. I just asked" and LY.tidy("so |'m late") == "so I'm late" and LY.tidy("a || b") == "a || b"


def test_the_two_ticks_of_a_sent_message_are_read_as_letters_and_a_time_left_in_the_words_says_check_this():
    assert T.split_time_tail("I said no. 10:43w") == ("I said no.", (10, 43)) and T.split_time_tail("Ok 10:44 vv") == ("Ok", (10, 44)) and T.split_time_tail("Ok 10:44 WW") == ("Ok", (10, 44)) and T.split_time_tail("Ok 10:44 Vy") == ("Ok", (10, 44))
    assert T.time_of("10:09 Vy") == (10, 9) and T.time_of("9:09 m") == (9, 9) and T.time_of("3.14 m") is None
    for bad in ("I said no. 10-41w", "No, sorry 10:41 vv", "Fine 10.41 ✓✓", "So there |just", "Fine 9:09 m"): assert T.suspicious(bad), bad
    for good in ("See you at 18:30", "Meet at 6:30 pm", "The score was 10-20", "It is fine", "a | b", "Call me at 5.30", "I am 1.80 m"): assert not T.suspicious(good), good


def test_a_notice_of_several_centred_lines_goes_whole_even_when_its_last_line_is_short():
    notice = [("Messages and calls are end-to-end encrypted. No one outside of", 200, 130, 970, 170), ("this chat, not even WhatsApp, can read or listen to", 220, 180, 950, 220), ("them.", 540, 230, 630, 270)]
    res = build([page(notice + chat_page(TWO, start=330))])
    assert [m["text"] for m in res["messages"]] == ["Are you free on Friday?", "I think so. Why?", "I need help with the move. It takes about three hours.", "Ok", "Great, thank you so much."]
    assert res["summary"]["dropped"]["notice"] == 3


def test_a_reply_under_a_quote_in_the_same_bubble_takes_the_side_of_the_quote_and_says_check_this():
    quote = [("Ewa", 400, 900, 480, 934), ("Did you see the photo I sent you yesterday?", 400, 944, 1075, 988), ("Yes. It was really nice.", 400, 1030, 760, 1082)]
    res = build([page(chat_page(TWO, start=40) + quote)]); got = res["messages"]
    assert [m["side"] for m in got] == ["left", "right", "left", "right", "left", "right", "right"] and got[-2]["text"] == "Ewa Did you see the photo I sent you yesterday?" and got[-1]["text"] == "Yes. It was really nice."
    assert got[-1]["check"] is True and got[-2]["check"] is True and all(not m["check"] for m in got[:5])          # the guess is marked, and so is the quote (it starts with the name of the person it quotes); nothing else is


# ---- what the words look like ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text,hm", [("5:58 PM", (17, 58)), ("17:58", (17, 58)), ("5.58 pm", (17, 58)), ("12:05 AM", (0, 5)), ("12:05 PM", (12, 5)), ("10:42 vv", (10, 42)), ("9:41", (9, 41)), ("17h58", (17, 58)),
                                      ("3.14", None), ("25:00", None), ("12:75", None), ("Ok", None), ("10:42 and more", None)])
def test_times(text, hm):
    assert T.time_of(text) == hm


@pytest.mark.parametrize("text,keys", [
    ("Today 5:58 PM", {"rel": "today", "time": (17, 58)}), ("Yesterday at 9:12 PM", {"rel": "yesterday", "time": (21, 12)}), ("Mon 12 Mar", {"wd": 0, "d": 12, "mo": 3}), ("Tue, Feb 20 at 6:51 PM", {"wd": 1, "d": 20, "mo": 2, "time": (18, 51)}),
    ("12 March 2024", {"d": 12, "mo": 3, "y": 2024}), ("March 12, 2024", {"d": 12, "mo": 3, "y": 2024}), ("Monday, March 11th", {"wd": 0, "d": 11, "mo": 3}), ("12/03/2024", {"num": (12, 3, 2024, 2, 4)}),
    ("2024-03-12", {"num": (2024, 3, 12, 4, 2)}), ("Heute", {"rel": "today"}), ("Gestern 14:05", {"rel": "yesterday", "time": (14, 5)}), ("Wczoraj", {"rel": "yesterday"}), ("Dzisiaj", {"rel": "today"}),
    ("Hoy", {"rel": "today"}), ("Ayer", {"rel": "yesterday"}), ("Hier", {"rel": "yesterday"}), ("Ontem", {"rel": "yesterday"}), ("Ieri", {"rel": "yesterday"}), ("Вчера", {"rel": "yesterday"}), ("Сьогодні", {"rel": "today"}),
    ("12 marca 2024", {"d": 12, "mo": 3, "y": 2024}), ("12 de marzo de 2024", {"d": 12, "mo": 3, "y": 2024}), ("12. März 2024", {"d": 12, "mo": 3, "y": 2024}), ("12 березня 2024", {"d": 12, "mo": 3, "y": 2024}),
    ("12 марта 2024", {"d": 12, "mo": 3, "y": 2024}), ("12 janvier 2024", {"d": 12, "mo": 1, "y": 2024}), ("Monday", {"wd": 0})])
def test_date_labels(text, keys):
    lab = T.parse_label(text)
    assert lab is not None, text
    for k, v in keys.items(): assert lab[k] == v, (text, k, lab)


@pytest.mark.parametrize("text", ["Ok", "Hello there", "Can you cover Saturday?", "5:58 PM", "March", "12", "Nie", "Sat down", "See you on Monday at the station", "Anna Kowalska 10:40 AM", "I will call you on 12 March if I can", "Tuesday works for me"])
def test_a_message_is_never_a_date_label(text):
    assert T.parse_label(text) is None


def test_dates_are_resolved_only_when_they_can_be_told_for_certain():
    r = lambda s: T.resolve_date(T.parse_label(s), TODAY)
    assert r("12 March 2024") == date(2024, 3, 12) and r("Tue, Feb 20") == date(2024, 2, 20) and r("12/03/2024") == date(2024, 3, 12) and r("2024-03-12") == date(2024, 3, 12)
    assert r("Today") is None and r("Monday") is None and r("12 March") is None and r("Mon 12 Mar") is None                       # no year can be told: nothing is invented
    assert T.resolve_date(T.parse_label("Mon 12 Mar"), date(2019, 6, 1)) == date(2018, 3, 12)                               # a weekday, a day and a month fix the year when it is not long ago
    assert T.resolve_date(T.parse_label("25/03/2024"), TODAY) == date(2024, 3, 25) and T.resolve_date(T.parse_label("03/25/2024"), TODAY, day_first=True) == date(2024, 3, 25)
    assert T.numdate_is_ambiguous(T.parse_label("12/03/2024")) and not T.numdate_is_ambiguous(T.parse_label("25/03/2024")) and not T.numdate_is_ambiguous(T.parse_label("2024-03-12"))


def test_chrome_words_in_several_languages():
    for t in ("iMessage", "IMessage", "Type a message", "Message", "Napisz wiadomość", "Escribe un mensaje", "Nachricht", "Введите сообщение"): assert T.is_input_placeholder(t), t
    for t in ("Hello", "Message me later", "I will type a message soon"): assert not T.is_input_placeholder(t), t
    for t in ("Delivered", "Read 10:42 AM", "Seen", "Seen by Anna", "Dostarczono", "Przeczytano", "Zugestellt", "Прочитано"): assert T.is_delivery_note(t), t
    assert T.is_delivery_note("Read", small=True) and not T.is_delivery_note("Read", small=False) and not T.is_delivery_note("Read the book", small=True)
    assert T.is_delivery_note("Read 9:30 AM", small=False) and T.is_delivery_note("Seen 10:42", small=False) and not T.is_delivery_note("Read 5 pages", small=False)                 # a receipt with a time is one at any size
    assert T.is_input_placeholder("lype a message") and T.is_input_placeholder("Type a mesage") and not T.is_input_placeholder("Typing a message to you") and not T.is_input_placeholder("Message me later")   # a letter the reader got wrong does not hide it
    for t in ("typing...", "Anna is typing…", "pisze..."): assert T.is_typing_note(t), t
    for t in ("online", "last seen today at 10:12", "Active now", "ostatnio widziany dzisiaj o 10:12"): assert T.is_header_subtitle(t), t
    for t in ("9:41", "5G 87", "87%", "LTE", "Wi-Fi"): assert T.is_status_text(t), t
    for t in ("Hello", "Friday", "Ok then"): assert not T.is_status_text(t), t
    assert T.is_key("A") and T.is_key("space") and T.is_key("123") and not T.is_key("hello") and T.is_key_row_text("QWERTYUIOP") and not T.is_key_row_text("Hello there")


def test_names_headers_and_prefixes():
    for t in ("Anna", "Marek Nowak", "~ Sam", "+48 600 123 456", "Jean-Luc", "O'Brien"): assert T.looks_like_name(t), t
    for t in ("Ok", "Thanks", "hello there", "Fine.", "I", "Are you free?", "Dobrze", "What"): assert not T.looks_like_name(t), t
    assert T.split_header("Marek Nowak  10:42 AM") == ("Marek Nowak", "10:42 AM") and T.split_header("Anna, today at 10:42") == ("Anna", "today at 10:42") and T.split_header("Ok 10:42") is None
    assert T.split_prefix("Ewa: hello there") == ("Ewa", "hello there") and T.split_prefix("Note: bring the book") is not None and T.split_prefix("hello: there") is None
    assert T.split_time_tail("Ok 10:44 vv") == ("Ok", (10, 44)) and T.split_time_tail("Meet at 6:30") == ("Meet at", (6, 30)) and T.split_time_tail("Ok") is None
    assert T.suspicious("@@@@ ##### ~~~~") and T.suspicious("") and not T.suspicious("Hello there") and not T.suspicious("Ok") and not T.suspicious("?")


# ---- odd boxes never break the layout ----------------------------------------------------------------------------------------------------------------------------------------------------------------

def _well_formed(res: dict) -> None:
    s = res["summary"]
    assert s["messages"] == len(res["messages"]) and s["chat_like"] in (True, False, None) and s["layout"] in ("two_sides", "named", "one_column", "mixed")
    assert s["sides"]["left"] + s["sides"]["right"] + s["sides"]["unknown"] == len(res["messages"])
    for i, m in enumerate(res["messages"], 1):
        assert m["n"] == i and m["side"] in ("left", "right", "unknown") and isinstance(m["text"], str) and isinstance(m["check"], bool) and 0.0 <= m["confidence"] <= 1.0
        assert m["t"] is None or re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d|\d\d:\d\d", m["t"])
        assert m["who"] is None or isinstance(m["who"], str)


def test_random_boxes_never_break_the_layout_and_the_answer_is_always_well_formed():
    import random
    rnd = random.Random(20261030); pool = ["Ok", "Hello there", "10:42", "5:58 PM", "Today", "Yesterday 9:12 PM", "Delivered", "Read 10:42", "Anna", "Marek Nowak  10:42 AM", "Name: text", "|", "@@@@", "I think so. What time does it start?", "x" * 300,
                                           "12 March 2024", "\U0001F600", "Tak", "Cześć!", "Привет", "9:41", "5G 87", "Type a message", "iMessage", "Typing...", "23:59 vv", "1", "a|b", "Mechanism", "They look like a report."]
    t0 = time.time()
    for _ in range(250):
        W, H = rnd.choice([(390, 844), (1170, 2532), (1800, 2572), (1600, 900), (300, 300), (1, 1)]); lines = []
        for _k in range(rnd.choice([0, 1, 2, 5, 12, 40, 120])):
            x, y = rnd.uniform(-0.1, 1.1), rnd.uniform(-0.1, 1.1); w, h = rnd.choice([0.0, 0.02, 0.3, 0.8, 1.5]) * rnd.random(), rnd.choice([0.0, 0.004, 0.02, 0.1]) * rnd.random()
            lines.append({"text": rnd.choice(pool), "confidence": rnd.choice([0.0, 0.3, 0.5, 1.0, rnd.random()]), "x": min(1.0, max(0.0, x)), "y": min(1.0, max(0.0, y)), "w": min(1.0, max(0.0, w)), "h": min(1.0, max(0.0, h))})
        pages = [{"n": 1, "width": W, "height": H, "lines": lines}]
        if rnd.random() < 0.4: pages.append({"n": 2, "width": W, "height": H, "lines": [dict(l, y=min(1.0, max(0.0, l["y"] + rnd.uniform(-0.05, 0.05)))) for l in lines[: rnd.randint(0, len(lines))]]})
        _well_formed(LY.build(pages, today=TODAY))
    assert time.time() - t0 < 20.0


def test_recorded_boxes_that_are_shaken_and_thinned_still_give_a_well_formed_answer_and_most_of_the_messages():
    import random
    rnd = random.Random(7)
    for name in ALL + ["slack"]:
        f = ocrfakes.fixture(name)
        for _ in range(6):
            pages = []
            for p in f["pages"]:
                keep = [dict(l, x=min(1.0, max(0.0, l["x"] + rnd.uniform(-0.01, 0.01))), y=min(1.0, max(0.0, l["y"] + rnd.uniform(-0.002, 0.002)))) for l in p["lines"] if rnd.random() > 0.08]
                pages.append(dict(p, lines=keep))
            res = build(pages); _well_formed(res)
            assert len(res["messages"]) >= 0.6 * len(f["truth"]), name


# ---- what a sweep over sizes, fonts and scrolled pictures found ---------------------------------------------------------------------------------------------------------------------------------------

def test_one_short_message_at_the_edge_of_two_pictures_is_said_once_but_a_message_that_comes_again_is_not_taken_away():
    def pic(msgs: list[tuple[str, str]]) -> dict: return page(chat_page([(s, [t]) for s, t in msgs], start=300))
    a = pic([("left", "Are you free on Friday?"), ("right", "I think so. Why?"), ("left", "Fine.")])
    b = pic([("left", "Fine."), ("right", "Then let us meet at six."), ("left", "Great, thank you so much.")])
    assert [m["text"] for m in build([a, b])["messages"]] == ["Are you free on Friday?", "I think so. Why?", "Fine.", "Then let us meet at six.", "Great, thank you so much."]                      # one picture repeats it: once
    c = pic([("left", "Fine."), ("left", "Are you free on Friday?"), ("left", "Fine.")])
    d = pic([("left", "Fine."), ("right", "Then let us meet at six.")])
    assert [m["text"] for m in build([c, d])["messages"]].count("Fine.") == 3                                                                                                             # "Fine." is on the page more than once: it could be another message, so it stays
    e = pic([("left", "Are you free on Friday?"), ("right", "Ok")]); f = pic([("right", "Ok"), ("left", "Fine, see you then.")])
    assert [m["text"] for m in build([e, f])["messages"]].count("Ok") == 2                                                                                                                # two letters are too few to be sure


def test_the_same_line_is_found_again_when_the_reader_writes_its_time_on_the_line_or_on_a_line_of_its_own():
    assert LY.same_line("Fine. 9:42", "Fine.") and LY.same_line("That is not fair. 9:35", "That is not fair. 9:35") and not LY.same_line("Fine. 9:42", "Fine, thanks")


def test_cyrillic_look_alikes_on_a_page_of_latin_letters_are_written_as_latin_and_a_page_of_russian_is_left_alone():
    assert T.latin_alike("Туре a message") == "Type a message" and T.latin_alike("Привет") == "Привет" and T.latin_alike("Сашa") == "Сашa" and T.is_input_placeholder("Туре a message")
    items = chat_page(TWO, start=40) + [("Туре a message", 160, 2300, 700, 2352)]
    res = build([page(items)])
    assert [m["text"] for m in res["messages"]][-1] == "Great, thank you so much." and res["summary"]["dropped"]["input"] == 1
    ru = build([page(chat_page([("left", ["Привет, как дела?"]), ("right", ["Хорошо, спасибо."]), ("left", ["Ты придешь завтра?"]), ("right", ["Да, конечно."])], start=40))])
    assert [m["text"] for m in ru["messages"]] == ["Привет, как дела?", "Хорошо, спасибо.", "Ты придешь завтра?", "Да, конечно."]


def test_the_two_ticks_on_a_line_of_their_own_are_not_a_message():
    items = chat_page(TWO[:2], start=40)
    items += [("WV", 1000, 340, 1090, 370), ("'VV", 1000, 400, 1090, 430)]
    res = build([page(items + chat_page(TWO[2:], start=500))])
    assert not any(m["text"] in ("WV", "'VV") for m in res["messages"]) and res["summary"]["dropped"]["tick"] == 2


def test_in_a_computer_window_the_title_is_centred_over_the_chat_and_not_over_the_whole_window():
    W, H = 1600, 900; side = []
    for k in range(8): side += [(f"Contact {k}", 40, 100 + k * 90, 220, 130 + k * 90), ("last message preview...", 40, 132 + k * 90, 330, 158 + k * 90)]
    chat = [("Ewa", 940, 40, 1040, 76)]                                                                       # the middle of the chat is 990, the middle of the window 800
    for k, (s, t) in enumerate([("left", "Hello, are you there?"), ("right", "Yes, I am here."), ("left", "Good, I have a question about Friday."), ("right", "Go ahead.")]):
        w = len(t) * 14; x0 = 420 if s == "left" else 1560 - w; chat.append((t, x0, 150 + k * 110, x0 + w, 182 + k * 110))
    res = build([page(side + chat, width=W, height=H)])
    assert [m["text"] for m in res["messages"]] == ["Hello, are you there?", "Yes, I am here.", "Good, I have a question about Friday.", "Go ahead."]
    assert res["summary"]["dropped"] == {"sidebar": 16, "header": 1} and res["suggested_names"]["left"] == "Ewa"
