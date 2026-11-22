"""Fixes after the THIRD audit of reading pictures (RF2-06 to RF2-09, RF2-12, V2-PIC1, and DANGER-12). Everything is made up: boxes written by hand, boxes that Apple's Vision found on SYNTHETIC pictures
(tests/ocr_fixtures/a3_*.json, drawn by tests/audit3_shots.py and recorded by `python tests/make_ocr_fixtures.py audit3`), and a few pictures read by the real reader (skipped when this is not a Mac).
No real chat, no real screenshot, no real document and no real person.

What the checkers found, and what is checked here:
  RF2-06  a list of names and times (Slack, Discord, Teams, Google Chat) whose reader gave the name and the time in two boxes put a message under the wrong person with no "Check this", and kept the name in the words.
          Now the two boxes are one header, a message with no header of its own takes the person before it as a guess ("Check this"), and a line that is the name of another person of the chat is never left in the words.
  RF2-07  a wide message of a person on the left of a group chat with avatars (the middle of the bubble is near the middle of the chat) was dropped as a notice, with no note and no flag. Now only lines that are all centred,
          or that start like a notice of the app, are dropped; the others stay and say "Check this"; and the notes say how many lines were left out.
  RF2-08  a photo of a screen turned 3 to 8 degrees was read as columns, lost bubbles, or put the words of two people in one message. Now the boxes are turned back before anything is decided.
  RF2-09  a picture of a document with headings (a CV, a menu, an invoice) got people made of its headings, and a short or one-sided page was not asked about. Now a heading is a person only when two names come again,
          a heading each time with a block of lines under it is a sign of a document, and a short page of one side with nothing of a chat app in it is asked about.
  V2-PIC1 a one-page CV was a chat; a scrolled chat that says "Ok" and "Thanks" again and again got false notes about the order of the pages and the same messages twice.
  RF2-12  a picture that is one or two pixels across gave "The text reader stopped" (HTTP 500); now it gives the answer for a picture with no words (422).
  DANGER-12  the check screen shows the text of the person's own picture; the reader never logs it."""
import io, logging, math, re, sys
from datetime import date

import pytest
import ocrfakes
from ocrfakes import page
from ptb_app import ocr, ocr_layout as LY, ocr_text as T
from test_ocr_layout import bubble, chat_page, TWO

import shots

TODAY = date(2026, 10, 30)


def build(pages: list[dict], pdf: bool = False) -> dict:
    return LY.build([dict(p, n=i, pdf=pdf) for i, p in enumerate(pages, 1)], today=TODAY)


def fixture(name: str) -> tuple[dict, dict]:
    f = ocrfakes.fixture(name)
    return f, build(f["pages"], pdf=bool(f.get("pdf")))


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.casefold())


def same(a: str, b: str) -> bool:
    import difflib
    a, b = norm(a), norm(b)
    return bool(a and b) and difflib.SequenceMatcher(None, a, b).ratio() >= 0.72


def report(res: dict, truth: list[dict]) -> dict:
    """Each message of the truth is looked for in the draft (the words may differ by a letter or two). Counts: found, wrong side, wrong name (and of those how many say nothing: no "Check this"), no name."""
    used: set[int] = set(); out = dict(found=0, side_wrong=0, who_right=0, who_none=0, who_wrong=0, who_wrong_silent=0, who_total=0)
    for t in truth:
        best = next((k for k, m in enumerate(res["messages"]) if k not in used and same(t["text"], m["text"])), None)
        if best is None: continue
        used.add(best); m = res["messages"][best]; out["found"] += 1
        if res["summary"]["layout"] != "named" and m["side"] != t["side"]: out["side_wrong"] += 1
        if t.get("who") and t["side"] == "left":
            out["who_total"] += 1
            if not m["who"]: out["who_none"] += 1
            elif norm(m["who"]) == norm(t["who"]): out["who_right"] += 1
            else:
                out["who_wrong"] += 1
                if not m["check"]: out["who_wrong_silent"] += 1
    return out


def turn(boxes: list[tuple], degrees: float, W: int, H: int) -> list[tuple]:
    """The boxes of an upright page as the reader gives them for the page turned counter-clockwise by `degrees` about its middle: every box is turned and held by its four corners (so it is taller and wider)."""
    th = math.radians(degrees); c, s = math.cos(th), math.sin(th); px, py = W / 2, H / 2; out = []
    for t, x0, y0, x1, y1, *rest in boxes:
        pts = [(px + (x - px) * c + (y - py) * s, py - (x - px) * s + (y - py) * c) for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1))]
        out.append((t, min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts), *rest))
    return out


# ---- RF2-06: a name and a time in two boxes ---------------------------------------------------------------------------------------------------------------------------------------------------------

SPLIT = ["a3_split_slack", "a3_split_gchat", "a3_split_teams", "a3_split_mattermost", "a3_split_discord_consec"]


@pytest.mark.parametrize("name", SPLIT)
def test_a_list_of_names_and_times_gives_every_message_to_the_person_who_wrote_it_even_when_the_reader_split_the_name_from_the_time(name):
    f, res = fixture(name); r = report(res, f["truth"])
    assert res["summary"]["layout"] == "named" and res["summary"]["chat_like"] is True
    assert r["found"] >= len(f["truth"]) - 1 and r["who_right"] >= r["who_total"] - 1 and r["who_wrong"] == 0 and r["who_wrong_silent"] == 0, r
    assert not [m for m in res["messages"] if re.fullmatch(r"\s*(?:Today at )?\d{1,2}:\d{2} (?:AM|PM)\s*", m["text"])]                    # the time of a header is not a message
    assert not [m for m in res["messages"] if m["who"] and m["text"].startswith(m["who"] + " ")]                                        # and the name is not left in the words


def _header_page(rows: list[tuple], split: set[int], W: int = 1170, H: int = 2532) -> dict:
    """A list of names and times as the reader may give it: each row is (name, time, words); the rows of `split` have the name and the time in two boxes on one row, the others in one box."""
    boxes = [("9:41", 47, 33, 125, 69)]; y = 264
    for k, (who, when, words) in enumerate(rows):
        nw = len(who) * 22
        if k in split: boxes += [(who, 202, y, 202 + nw, y + 41), (when, 202 + nw + 16, y + 6, 202 + nw + 16 + len(when) * 14, y + 33)]
        else: boxes.append((f"{who} {when}", 202, y, 202 + nw + 16 + len(when) * 14, y + 41))
        boxes.append((words, 202, y + 74, 202 + len(words) * 24, y + 122)); y += 180
    return page(boxes + [("Message #general", 77, 2400, 349, 2440)], width=W, height=H)


ROWS = [("Aisha", "9:01 AM", "That is good news after last month"), ("Tomás", "9:04 AM", "Can someone review my pull request"), ("Aisha", "9:07 AM", "I will chase them this afternoon"),
        ("Wei", "9:10 AM", "Looking at it now"), ("Greta", "9:13 AM", "Done, check the thread"), ("Tomás", "9:16 AM", "Great, thanks everyone"), ("Greta", "9:19 AM", "Left a few comments")]


@pytest.mark.parametrize("split", [{4}, {0, 2, 4, 5}, set(range(7))])
def test_a_header_in_two_boxes_and_a_header_in_one_box_are_read_alike(split):
    res = build([_header_page(ROWS, split)])
    assert [(m["who"], m["text"]) for m in res["messages"]] == [(w, t) for w, _when, t in ROWS]
    assert [m["t"] for m in res["messages"]] == [w.replace(" AM", "").rjust(5, "0") for _n, w, _t in ROWS]                                  # the time of the header is the time of the message
    assert not any(m["check"] for m in res["messages"]) and res["summary"]["layout"] == "named" and res["summary"]["times_found"] == 7


def test_the_two_boxes_of_a_header_are_joined_only_when_they_stand_on_one_row_close_together():
    pg = LY.read_page(_header_page(ROWS, {4}), 1); LY.strip_chrome(pg); LY.find_labels(pg)
    pairs = LY.header_pairs(pg)
    assert [(a.text, s.text) for a, s in pairs] == [("Greta", "9:13 AM")]
    far = [("9:41", 47, 33, 125, 69), ("Greta", 202, 300, 300, 341), ("9:13 AM", 900, 306, 1040, 333), ("Done, check the thread", 202, 374, 700, 422)]
    pg = LY.read_page(page(far), 1); assert LY.header_pairs(pg) == []                                                                       # a time at the far side of the page is not the time of that name
    low = [("Greta", 202, 300, 300, 341), ("9:13 AM", 320, 520, 440, 547)]
    pg = LY.read_page(page(low), 1); assert LY.header_pairs(pg) == []                                                                       # nor one that stands on another row
    ok = [("Good Night", 202, 300, 400, 341), ("10:42", 420, 306, 520, 333)]
    pg = LY.read_page(page(ok), 1); assert len(LY.header_pairs(pg)) == 1                                                                    # (a name and a time on a row are a pair; whether the page is a list is decided from all the rows)


def test_one_bubble_with_two_capitalised_words_and_a_time_on_its_row_does_not_turn_a_chat_into_a_list():
    items = chat_page([("left", ["Are you free on Friday?"]), ("right", ["I think so. Why?"]), ("left", ["I need help with the move.", "It takes about three hours."]), ("right", ["Ok"])], start=300)
    items += [("Good Night", 81, 900, 300, 952), ("10:42", 320, 910, 400, 940)]
    res = build([page(items)])
    assert res["summary"]["layout"] == "two_sides" and all(m["who"] is None for m in res["messages"]) and [m["side"] for m in res["messages"]] == ["left", "right", "left", "right", "left"]


def test_a_message_with_no_header_of_its_own_goes_on_with_the_person_before_and_says_check_this():
    rows = [("Aisha", "9:01 AM", "That is good news"), ("Tomás", "9:04 AM", "Can someone review my pull request")]
    pg = _header_page(rows + [("Wei", "9:10 AM", "Looking at it now")], set())
    pg["lines"] += page([("And one more thing about the plan", 202, 1050, 202 + 33 * 24, 1098)])["lines"]                                   # Slack and Teams write a header once for a run of messages
    res = build([pg]); got = [(m["who"], m["text"], m["check"]) for m in res["messages"]]
    assert got[:3] == [("Aisha", "That is good news", False), ("Tomás", "Can someone review my pull request", False), ("Wei", "Looking at it now", False)]      # the text right under its own header is not a guess
    assert got[3] == ("Wei", "And one more thing about the plan", True)                                                                      # the one after it is
    lines = [("9:41", 94, 16, 206, 62), ("Ewa: hello there", 90, 700, 600, 746), ("Marek: hi, how are you", 90, 780, 700, 826), ("and I have news", 90, 930, 500, 976), ("Ewa: tell me", 90, 1100, 500, 1146), ("Marek: later", 90, 1180, 400, 1226), ("Ewa: ok", 90, 1260, 300, 1306)]
    res = build([page(lines)]); texts = [(m["who"], m["text"], m["check"]) for m in res["messages"]]
    assert ("Marek", "and I have news", True) in texts and all(not c for w, t, c in texts if t != "and I have news")                           # a line with no "Name:" goes on with the person before it: a guess


def test_the_name_of_a_person_who_has_a_header_elsewhere_is_never_left_in_the_words_of_the_next_message():
    rows = [("Aisha", "9:01 AM", "That is good news"), ("Tomás", "9:04 AM", "Can someone review my pull request"), ("Aisha", "9:07 AM", "I will chase them this afternoon"), ("Tomás", "9:10 AM", "Thanks")]
    pg = _header_page(rows, set())
    far = page([("Aisha", 202, 1050, 300, 1091), ("9:13 AM", 900, 1056, 1040, 1083), ("Done, check the thread", 202, 1124, 700, 1172)])        # the time is too far away to be this name's time
    pg["lines"] += far["lines"]
    res = build([pg]); last = res["messages"][-1]
    assert last["who"] == "Aisha" and last["text"] == "Done, check the thread" and last["check"] is True


@pytest.mark.parametrize("text,want", [
    ("Greta 9:13 AM", ("Greta", "9:13 AM")), ("Greta Today at 9:13 AM", ("Greta", "Today at 9:13 AM")), ("Greta Yesterday at 9:13 PM", ("Greta", "Yesterday at 9:13 PM")), ("Greta Mon 9:16 AM", ("Greta", "Mon 9:16 AM")),
    ("Greta Mar 12 9:16 AM", ("Greta", "Mar 12 9:16 AM")), ("Greta 12/03/2024 09:16", ("Greta", "12/03/2024 09:16")), ("Lena Wed 18:40", ("Lena", "Wed 18:40")), ("Anna Maria 10:42", ("Anna Maria", "10:42")),
    ("Marek Nowak, today at 10:42", ("Marek Nowak", "today at 10:42")), ("Greta Mon, Mar 12 at 9:16 AM", ("Greta", "Mon, Mar 12 at 9:16 AM")), ("Anna Today 14:05", ("Anna", "Today 14:05")),
    ("Żaneta Dzisiaj o 09:13", ("Żaneta", "Dzisiaj o 09:13")), ("Łukasz Wczoraj o 21:40", ("Łukasz", "Wczoraj o 21:40")), ("Marta Hoy a las 9:13", ("Marta", "Hoy a las 9:13")), ("Pablo Ayer a las 21:13", ("Pablo", "Ayer a las 21:13")),
    ("Hans Heute um 09:13 Uhr", ("Hans", "Heute um 09:13 Uhr")), ("Élodie Aujourd'hui à 09:13", ("Élodie", "Aujourd'hui à 09:13")), ("João Hoje às 09:13", ("João", "Hoje às 09:13")), ("Luca Oggi alle 09:13", ("Luca", "Oggi alle 09:13")),
    ("Иван Сегодня, в 09:13", ("Иван", "Сегодня, в 09:13")),
    ("Ok 10:42", None), ("Thanks 10:30", None), ("Call Sam at 5:30", None), ("Meet me at 9:16 AM", None), ("I will be there at 10:30", None), ("Greta 9:13 AM Sure", None), ("10:42 AM", None), ("Sam at 5:30", None),
    ("Ok hoy a las 9", None), ("Dame las 9:13", None), ("Vamos a las 9:13", None)])
def test_a_name_followed_by_a_time_or_by_a_day_and_a_time_is_a_header_and_a_sentence_with_a_time_is_not(text, want):
    assert T.split_header(text) == want


# ---- RF2-07: a wide message on the left of a group chat is not a notice ---------------------------------------------------------------------------------------------------------------------------------

def _group_with_avatars(extra: list[tuple] | None = None) -> list[tuple]:
    """A group chat like Telegram with avatars (1080 x 2400): the bubbles on the left start at 0.17 of the width (the avatar is at their left), one of them is a long line that ends at 0.75: the middle of it is 0.46."""
    boxes = [("9:41", 97, 36, 185, 72), ("Team", 270, 137, 420, 182), ("online", 271, 199, 370, 230), ("Nora", 184, 324, 276, 360), ("Please call me when you can", 184, 377, 788, 435), ("N", 49, 468, 87, 509), ("9:00", 735, 487, 800, 515),
             ("Please call me when you can.", 382, 600, 1000, 658), ("See you tomorrow morning", 380, 672, 950, 720), ("Nora", 184, 883, 275, 915), ("We should leave early", 184, 938, 650, 990), ("N", 49, 982, 87, 1023),
             ("Sofia", 184, 1110, 278, 1142), ("Can we talk tonight", 184, 1165, 598, 1217), ("S", 49, 1210, 85, 1251), ("Sven", 184, 1337, 275, 1372), ("Can you send me the address", 184, 1390, 811, 1442), ("S", 49, 1478, 83, 1517),
             ("Do you have the receipt", 415, 1608, 925, 1660), ("9:35", 945, 1670, 1010, 1698), ("Type a message", 195, 2300, 515, 2340)]
    return boxes + (extra or [])


def test_a_wide_one_line_message_of_a_person_on_the_left_of_a_group_chat_is_never_dropped_as_a_notice():
    res = build([page(_group_with_avatars(), width=1080, height=2400)])
    got = [m for m in res["messages"] if m["text"].endswith("Can you send me the address")]
    assert len(got) == 1 and got[0]["side"] in ("left", "unknown") and (got[0]["who"] == "Sven" or got[0]["check"] is True)
    assert res["summary"]["dropped"].get("notice", 0) == 0


@pytest.mark.parametrize("name", ["a3_group_wide_left", "a3_group_wide_outside", "a3_group_random_a", "a3_group_random_b", "a3_group_all_left_outside", "a3_group_all_left_inside"])
def test_no_message_of_a_group_chat_with_avatars_is_lost_and_none_is_called_a_notice(name):
    f, res = fixture(name); r = report(res, f["truth"])
    assert r["found"] == len(f["truth"]) and res["summary"]["dropped"].get("notice", 0) == 0 and r["side_wrong"] == 0 and r["who_wrong"] == 0 and r["who_none"] == 0, r


def test_a_wide_message_in_the_middle_with_no_side_is_kept_and_says_check_this():
    boxes = [(t, x0, y0, x1, y1) for t, x0, y0, x1, y1 in [("A short message", 90, 300, 480, 346), ("Fine", 960, 420, 1090, 466), ("Another one", 90, 560, 420, 606), ("Ok", 980, 680, 1090, 726)]]
    boxes += [("I have been thinking about what you said yesterday and I", 250, 820, 860, 868), ("still do not understand why you did not tell me before the meeting", 250, 870, 880, 918), ("started, so please call me.", 250, 920, 640, 968)]
    res = build([page(boxes, width=1170, height=2532)]); odd = [m for m in res["messages"] if m["text"].startswith("I have been thinking")]
    assert len(odd) == 1 and odd[0]["side"] == "unknown" and odd[0]["check"] is True and res["summary"]["dropped"].get("notice", 0) == 0


def test_a_notice_of_centred_lines_is_still_dropped_and_the_note_says_how_many_lines_went():
    notice = [("Messages and calls are end-to-end encrypted. No one outside of", 200, 130, 970, 170), ("this chat, not even WhatsApp, can read or listen to", 220, 180, 950, 220), ("them.", 540, 230, 630, 270)]
    res = build([page(notice + chat_page(TWO, start=330))])
    assert [m["text"] for m in res["messages"]][0] == "Are you free on Friday?" and res["summary"]["dropped"]["notice"] == 3
    assert res["summary"]["notes"] == ["Felixa left out 3 lines in the middle of picture 1. They look like notices from the app, not messages."]
    one = [("You created this group", 330, 640, 840, 680)]
    res = build([page(chat_page(TWO[:2], start=300) + one + chat_page(TWO[2:], start=760))])
    assert [m["text"] for m in res["messages"]][:3] == ["Are you free on Friday?", "I think so. Why?", "I need help with the move. It takes about three hours."] and res["summary"]["dropped"]["notice"] == 1
    assert res["summary"]["notes"] == ["Felixa left out 1 line in the middle of picture 1. It looks like a notice from the app, not a message."]
    two_pages = build([page(chat_page(TWO[:2], start=300) + one + chat_page(TWO[2:], start=760)), page(chat_page(TWO, start=330) + [("Messages are end-to-end encrypted", 300, 2200, 880, 2240)])])
    assert any(re.fullmatch(r"Felixa left out 2 lines in the middle of pictures 1 and 2\. They look like notices from the app, not messages\.", n) for n in two_pages["summary"]["notes"]), two_pages["summary"]["notes"]


def test_a_line_that_starts_like_a_notice_goes_even_when_it_is_not_quite_centred_and_a_message_in_the_same_place_does_not():
    mix = lambda middle: build([page(chat_page(TWO[:2], start=300) + middle + chat_page(TWO[2:], start=760))])
    off = [("Marta created this group", 270, 640, 810, 680)]                                            # the middle of it is 0.46 of the width, not 0.5
    res = mix(off); assert "Marta created this group" not in [m["text"] for m in res["messages"]] and res["summary"]["dropped"]["notice"] == 1
    same_place = [("Please call me when you can today", 270, 640, 810, 680)]
    res = mix(same_place); got = [m for m in res["messages"] if m["text"] == "Please call me when you can today"]
    assert len(got) == 1 and res["summary"]["dropped"].get("notice", 0) == 0 and (got[0]["check"] is True or got[0]["side"] != "unknown")


NOTICES = ["Messages and calls are end-to-end encrypted. No one outside of", "You created this group", "You created group \"Team\"", "Ana created this group", "You were added", "Marek added you", "Tom left", "You left", "Ola joined the group",
           "Missed voice call", "Voice call 2:15", "Video call", "Your security code with Anna changed", "Tap to learn more", "Wiadomości i połączenia są szyfrowane end-to-end", "Utworzono grupę",
           "Los mensajes y las llamadas están cifrados de extremo a extremo", "Creaste el grupo", "Nachrichten und Anrufe sind Ende-zu-Ende-verschlüsselt", "Les messages et les appels sont chiffrés de bout en bout",
           "Сообщения и звонки защищены сквозным шифрованием", "You blocked this contact", "Say hi to Anna", "You are now connected on Messenger", "Marta Kowalska created group", "Anna utworzyła grupę", "Piotr dodał Cię",
           "Maria salió del grupo", "Hans hat dich hinzugefügt", "You changed the group icon", "Ola changed the subject to Dinner", "+48 600 123 456 joined using this group's invite link", "Marek added Ola, Piotr and Ewa",
           "You removed Ewa", "Ana changed the group name to \"Roma trip\""]
MESSAGES = ["I left my keys at home", "Tom left early", "Video call at five?", "Voice call me when you land", "You added the wrong number", "I created a group for the trip", "Can you call me", "Did you see that they joined the group last week",
            "Messages are fine", "She added you to the list", "Say hi to your mum", "Your security is important to me", "Your code changed my mind", "He left", "We left", "Anna added a new plan", "Sam joined late",
            "Yes I created group chats before", "They joined the group", "It was added", "Anna added you to the wrong list", "Please call me when you can", "Can you send me the address", "Tap the screen to learn how"]


def test_the_words_of_a_notice_of_a_chat_app_are_known_in_nine_languages_and_words_of_a_person_that_look_like_them_are_not():
    assert [t for t in NOTICES if not T.is_notice_start(t)] == []
    assert [t for t in MESSAGES if T.is_notice_start(t)] == []


# ---- RF2-08: a photo of a screen that is turned ------------------------------------------------------------------------------------------------------------------------------------------------------------

def _upright_chat() -> list[tuple]:
    boxes = [("10:27", 94, 640, 206, 686), ("Marcus", 264, 700, 428, 742), ("online", 261, 750, 366, 784)]
    return boxes + chat_page(TWO * 3, start=840)


@pytest.mark.parametrize("degrees", [-8, -6, -5, -3, 3, 4, 5, 6, 8])
def test_a_page_turned_by_a_few_degrees_is_read_like_the_same_page_standing_straight(degrees):
    up = build([page(_upright_chat(), width=1170, height=2532)])
    turned_boxes = turn(_upright_chat(), degrees, 1170, 2532)
    pg = LY.read_page(page(turned_boxes, width=1170, height=2532), 1); angle = LY.tilt_angle(pg)
    assert abs(angle - degrees) <= 0.6, angle
    res = build([page(turned_boxes, width=1170, height=2532)])
    assert [(m["side"], m["text"]) for m in res["messages"]] == [(m["side"], m["text"]) for m in up["messages"]]
    assert res["summary"]["chat_like"] is True and res["summary"]["sides"]["unknown"] == 0 and res["summary"]["notes"] == []


@pytest.mark.parametrize("degrees", [-7, -4, 3, 6])
def test_a_group_chat_with_names_inside_the_bubbles_keeps_its_names_when_the_page_is_turned(degrees):
    def group() -> list[tuple]:
        boxes = [("10:27", 94, 640, 206, 686)]; y = 800
        for who, words in [("Hugo", "Who has the key?"), ("Zoe", "I left it at the desk."), ("Hugo", "Thanks, I will fetch it."), ("Ivan", "I will bring the printouts."), ("Zoe", "Ok, see you at nine.")]:
            boxes += [(who, 60, y, 60 + 28 * len(who), y + 35), (words, 60, y + 52, 60 + 24 * len(words), y + 98), (f"10:{40 + y // 200}", 60 + 24 * len(words) + 30, y + 74, 60 + 24 * len(words) + 100, y + 100)]; y += 230
        return boxes
    up = build([page(group(), width=1080, height=2400)]); res = build([page(turn(group(), degrees, 1080, 2400), width=1080, height=2400)])
    assert [(m["who"], m["text"]) for m in res["messages"]] == [(m["who"], m["text"]) for m in up["messages"]] and [m["who"] for m in res["messages"]] == ["Hugo", "Zoe", "Hugo", "Ivan", "Zoe"]


TURNED = {"a3_tilt_wa_p3": 3, "a3_tilt_wa_m6": -6, "a3_tilt_im_p8": 8, "a3_tilt_tg_group_m5": -5, "a3_tilt_ms_group_p4": 4, "a3_slack_turned": 4, "a3_doc_cv_photo": 4, "a3_doc_minutes_photo": -3}


@pytest.mark.parametrize("name", [n for n in TURNED if "doc" not in n and "slack" not in n])
def test_a_photo_of_a_chat_screen_turned_a_few_degrees_gives_every_message_its_side_and_its_name(name):
    f, res = fixture(name); r = report(res, f["truth"])
    assert r["found"] == len(f["truth"]) and r["side_wrong"] == 0 and r["who_wrong"] == 0 and r["who_none"] == 0, r
    assert res["summary"]["chat_like"] is True and res["summary"]["sides"]["unknown"] == 0 and res["summary"]["layout"] == "two_sides" and res["summary"]["to_check"] == 0
    assert not [m for m in res["messages"] if T.is_status_text(m["text"]) or re.search(r"5G|Marta|online|^[<>]$", m["text"])]                                       # no status bar, no header among the messages


def test_a_turned_list_of_names_and_times_is_read_with_its_names():
    f, res = fixture("a3_slack_turned"); r = report(res, f["truth"])
    assert r["found"] >= len(f["truth"]) - 1 and r["who_right"] >= r["who_total"] - 1 and r["who_wrong_silent"] == 0 and res["summary"]["layout"] == "named"


def test_the_angle_of_each_picture_is_found_and_a_picture_that_stands_straight_has_none():
    for name, degrees in TURNED.items():
        f = ocrfakes.fixture(name); got = LY.tilt_angle(LY.read_page(dict(f["pages"][0], n=1), 1))
        assert abs(got - degrees) <= 1.0, (name, got)
    straight = ["a2_long_chat", "a2_group_outside", "a2_group_inside_wa", "a2_oneside_wa", "a3_group_wide_left", "a3_group_wide_outside", "a3_split_slack", "a3_split_teams", "a3_teams_consec", "a3_doc_cv", "a3_doc_invoice", "a3_doc_menu",
                "imessage", "whatsapp", "group", "slack", "spanish", "phone_iphone_whatsapp", "phone_scrolled_imessage"]
    for name in straight:
        f = ocrfakes.fixture(name); assert all(LY.tilt_angle(LY.read_page(dict(p, n=1), 1)) == 0.0 for p in f["pages"]), name
    assert LY.tilt_angle(LY.read_page(page([]), 1)) == 0.0 and LY.tilt_angle(LY.read_page(page([("Hello there", 100, 100, 400, 150)] * 5), 1)) == 0.0          # too few lines to tell


def test_the_boxes_that_go_back_to_the_check_screen_are_the_ones_the_reader_gave_not_the_ones_turned_back():
    f = ocrfakes.fixture("a3_tilt_wa_p3"); res = build(f["pages"])
    raw = {l["text"]: l for l in f["pages"][0]["lines"]}; first = res["messages"][0]
    line = raw[next(t for t in raw if same(t, first["text"]) or first["text"].startswith(t))]
    b = first["boxes"][0]; assert abs(b[1] - round(line["x"], 4)) < 1e-3 and abs(b[2] - round(line["y"], 4)) < 1e-3 and abs(b[3] - round(line["w"], 4)) < 1e-3 and abs(b[4] - round(line["h"], 4)) < 1e-3


def test_a_turned_photo_is_made_the_size_of_its_screen_and_a_straight_one_is_left_as_it_is():
    f = ocrfakes.fixture("a3_tilt_wa_p3"); pg = LY.read_page(dict(f["pages"][0], n=1), 1); W0, H0 = pg.W, pg.H; LY.deskew(pg)
    assert pg.tilt > 2.0 and pg.W < 0.8 * W0 and pg.H < H0 and all(-5 <= l.x0 and l.x1 <= pg.W + 5 for l in pg.lines if l.conf >= 0.3)
    f = ocrfakes.fixture("a3_group_wide_left"); pg = LY.read_page(dict(f["pages"][0], n=1), 1); before = [(l.x0, l.y0) for l in pg.lines]; assert LY.deskew(pg) == 0.0 and [(l.x0, l.y0) for l in pg.lines] == before


def test_a_message_that_holds_the_name_of_another_person_of_the_chat_in_its_words_says_check_this():
    ln = lambda t, y: LY.Ln(t, 1.0, 60, 60 + 20 * len(t), y, y + 40, 1, 1000, 2000, 0.06, y / 2000, 0.3, 0.02)
    msgs = [{"who": "Mum", "text": "Dinner on Sunday at one Dad I will do the roast", "lines": [ln("Dinner on Sunday at one", 100), ln("Dad", 160), ln("I will do the roast", 220)], "guess": False},
            {"who": "Dad", "text": "Fine", "lines": [ln("Fine", 400)], "guess": False}, {"who": "Mum", "text": "Dad, thanks for the roast", "lines": [ln("Dad, thanks for the roast", 500)], "guess": False},
            {"who": "Dad", "text": "Dad", "lines": [ln("Dad", 600), ln("I am Dad", 660)], "guess": False}]
    assert LY.mark_foreign_names(msgs) == 1 and [m["guess"] for m in msgs] == [True, False, False, False]
    alone = [{"who": "Mum", "text": "Dad", "lines": [ln("Dad", 100), ln("hello", 160)], "guess": False}]
    assert LY.mark_foreign_names(alone) == 0                                                              # one person only: nobody else to be the name of


# ---- RF2-09: documents ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

DOCS = ["a3_doc_cv", "a3_doc_cv_photo", "a3_doc_cv_phone", "a3_doc_menu", "a3_doc_invoice", "a3_doc_invoice_photo", "a3_doc_contacts", "a3_doc_flyer_phone", "a3_doc_poem_phone", "a3_doc_minutes_photo", "a3_doc_recipe_pdf"]


@pytest.mark.parametrize("name", DOCS)
def test_a_picture_or_a_pdf_of_a_document_gets_the_question_and_no_person_is_made_of_a_heading(name):
    f, res = fixture(name)
    assert res["summary"]["chat_like"] is False and res["suggested_names"] == {"left": None, "right": None}
    assert all(m["who"] is None for m in res["messages"]) and res["summary"]["layout"] != "named"


def _cv_boxes(W: int = 1654, close: bool = True) -> list[tuple]:
    out = [("Marta Lindqvist", 130, 150, 650, 210), ("Product Designer", 130, 225, 560, 275)]; y = 380
    for head, para in [("Summary", ["Designer with ten years of experience in products", "for small teams and big ones, from first sketch", "to the last pixel."]), ("Experience", ["Lead designer, Northwind Studio, 2019 to 2024", "Built the booking flow and the design system."]),
                       ("Education", ["BA Design, Riverside College, 2011 to 2015"]), ("Skills", ["Sketching, prototyping, research, workshops"])]:
        out.append((head, 130, y, 130 + len(head) * 30, y + 54)); y += 66 if close else 110                  # the heading is part of the block under it, or a block of its own
        for ln in para: out.append((ln, 130, y, 130 + len(ln) * 24, y + 44)); y += 56
        y += 50
    return out


@pytest.mark.parametrize("close", [True, False])
def test_a_page_with_a_heading_each_and_a_block_of_lines_under_it_is_a_document_and_nobody_is_called_by_a_heading(close):
    res = build([page(_cv_boxes(close=close), width=1654, height=2339)])
    assert res["summary"]["chat_like"] is False and all(m["who"] is None for m in res["messages"]) and res["suggested_names"] == {"left": None, "right": None}
    assert LY._heading_starts([{"who": None, "lines": [LY.Ln(t, 1.0, x0, x1, y0, y1, 1, 1654, 2339, 0, 0, 0, 0) for t, x0, y0, x1, y1 in grp]} for grp in
                               [[("Experience", 130, 0, 450, 54), ("Lead designer, Northwind Studio, 2019", 130, 60, 900, 104)], [("Skills", 130, 200, 310, 254), ("Sketching, prototyping, research", 130, 260, 800, 304)]]]) == 2


def test_names_above_the_words_that_come_again_are_still_people_on_a_page_with_everything_at_the_left_edge():
    lines = []; y = 200
    for who, words in [("Anna", ["Are you coming to the party tonight?", "Everyone is asking about you."]), ("Marek", ["I think so.", "I need to finish the report first."]), ("Anna", ["Please do not be late again.", "It starts at eight sharp."]),
                       ("Marek", ["I will be there on time.", "I promise this time."])]:
        lines.append((who, 90, y, 90 + len(who) * 28, y + 44)); y += 56
        for w in words: lines.append((w, 90, y, 90 + len(w) * 24, y + 46)); y += 56
        y += 70
    res = build([page(lines, width=1080, height=2400)])
    assert [m["who"] for m in res["messages"]] == ["Anna", "Marek", "Anna", "Marek"] and res["summary"]["chat_like"] is not False


def test_a_small_group_chat_with_the_box_you_type_in_keeps_the_names_above_its_bubbles_even_when_one_name_comes_again_once():
    boxes = [("9:41", 28, 12, 92, 38), ("Family", 300, 62, 450, 100), ("Sven", 52, 234, 125, 262), ("I will bring the", 62, 292, 340, 330), ("documents. Let me", 62, 330, 390, 368), ("check my calendar", 62, 368, 394, 406),
             ("Nora", 52, 522, 125, 550), ("That works for me. I", 64, 582, 480, 620), ("forgot my charger again", 64, 620, 484, 658), ("Sven", 52, 756, 125, 784), ("I am running ten minutes", 60, 818, 488, 856), ("late", 60, 856, 140, 894), ("Message", 70, 1260, 200, 1295)]
    res = build([page(boxes, width=750, height=1334)])
    assert [m["who"] for m in res["messages"]] == ["Sven", "Nora", "Sven"]


def test_a_list_of_label_lines_that_each_stand_once_is_not_a_list_of_people_and_two_people_who_talk_twice_are():
    labels = [("9:41", 94, 16, 206, 62), ("Serves: 4", 90, 700, 400, 746), ("Prep: ten minutes", 90, 820, 560, 866), ("Cook: fifteen minutes", 90, 940, 600, 986), ("Cost: low", 90, 1060, 360, 1106), ("Level: easy", 90, 1180, 380, 1226), ("Source: my gran", 90, 1300, 500, 1346)]
    res = build([page(labels, width=1080, height=2400)]); assert all(m["who"] is None for m in res["messages"]) and res["summary"]["chat_like"] is False
    talk = [("9:41", 94, 16, 206, 62), ("Ewa: hello there", 90, 700, 600, 746), ("Marek: hi, how are you", 90, 820, 700, 866), ("Ewa: fine, you?", 90, 940, 500, 986), ("Marek: tired", 90, 1060, 400, 1106), ("Ewa: go to bed", 90, 1180, 500, 1226)]
    res = build([page(talk, width=1080, height=2400)]); assert [m["who"] for m in res["messages"]] == ["Ewa", "Marek", "Ewa", "Marek", "Ewa"]
    msgs = lambda *names: [{"who": n, "head": None, "kind": "table"} for n in names]
    assert LY.labels_not_people(msgs("Mechanism", "Function", "Context"), "bubbles") and not LY.labels_not_people(msgs("Ann", "Bob", "Ann", "Bob"), "bubbles")
    assert not LY.labels_not_people(msgs("Ann", "Bob"), "bubbles") and not LY.labels_not_people(msgs("Ann", "Bob", "Cy", "Ann", "Bob"), "bubbles") and LY.labels_not_people(msgs("Ann", "Bob", "Cy", "Dee", "Ann"), "bubbles")


def test_a_column_of_prices_at_the_right_of_a_page_is_not_a_chat_of_messages_on_the_right():
    rows = [("Call-out fee", 130, 400, 560, 450), ("Parts", 130, 500, 300, 550), ("Labour (2 h)", 130, 600, 500, 650), ("VAT", 130, 700, 260, 750), ("TOTAL", 130, 800, 330, 850)]
    amounts = [("60.00", 1000, 400, 1130, 450), ("42.50", 1000, 500, 1130, 550), ("90.00", 1000, 600, 1130, 650), ("38.50", 1000, 700, 1130, 750), ("231.00", 990, 800, 1130, 850)]
    res = build([page([("INVOICE 2041", 130, 200, 560, 260)] + rows + amounts, width=1240, height=1754)])
    assert res["summary"]["chat_like"] is False and all(m["who"] is None for m in res["messages"])
    assert LY._only_figures("60.00") and LY._only_figures("1,200") and LY._only_figures("12 %") and not LY._only_figures("Ok") and not LY._only_figures("5") and not LY._only_figures("at 5.30") and not LY._only_figures("")


def _lone(side_x: list[tuple]) -> dict:
    return page(side_x, width=1080, height=2400)


def test_a_short_page_of_one_side_with_nothing_of_a_chat_app_in_it_is_asked_about_and_the_other_pages_are_not():
    bubbles = [("Where were you last night?", 90, 300, 700, 346), ("I waited an hour.", 90, 400, 520, 446), ("Do not bother answering.", 90, 500, 660, 546)]
    lines = [("Where were you last night?", 90, 300, 700, 346), ("I waited more than an hour.", 90, 382, 580, 428), ("Do not bother answering me.", 90, 464, 660, 510)]                  # the same three, one under the other like the lines of a page (V3-P4: with the room of bubbles round them they are the crop of a chat)
    assert build([_lone(lines)])["summary"]["chat_like"] is False                                                                                # three lines on one side, no times, no box to type in, close together
    assert build([_lone(bubbles)])["summary"]["chat_like"] is None                                                                               # three bubbles on one side with room round them: too few to say, as before wave 3
    assert build([_lone(bubbles + [("Type a message", 160, 2300, 520, 2340)])])["summary"]["chat_like"] is None                                    # the box you type in: it is a chat app, and three are too few to say
    two = [("Where were you last night?", 90, 300, 700, 346), ("At work.", 780, 400, 1000, 446), ("Ok", 90, 500, 200, 546)]
    assert build([_lone(two)])["summary"]["chat_like"] is None                                                                                    # two sides
    assert build([_lone(bubbles + [("Fine.", 90, 600, 250, 646), ("Call me.", 90, 700, 300, 746), ("Now.", 90, 800, 200, 846)])])["summary"]["chat_like"] is True               # six bubbles on one side: a person's messages
    assert LY.chat_like([{"side": "left", "who": None}] * 3, False, False) is False and LY.chat_like([{"side": "left", "who": None}] * 3, False, True) is None
    assert LY.chat_like([{"side": "left", "who": None}, {"side": "right", "who": None}], False, False) is None and LY.chat_like([{"side": "unknown", "who": None}] * 2, False, False) is False and LY.chat_like([], False, False) is None
    one_paragraph = [("Service agreement", 308, 213, 730, 277), ("1. The Provider shall deliver the services described", 298, 315, 1263, 369), ("2. The Client shall pay the fees within thirty days", 294, 370, 1174, 423),
                     ("3. Either party may terminate this agreement with", 292, 420, 1385, 474), ("4. This agreement is governed by the laws of England", 289, 473, 1240, 527)]
    assert build([page(one_paragraph[1:], width=1478, height=1964)])["summary"]["chat_like"] is False                                           # one paragraph a little to the right is not "a message on the right"


# ---- V2-PIC1: a CV, and short lines said again and again --------------------------------------------------------------------------------------------------------------------------------------------

def test_a_one_page_cv_picture_is_asked_about():
    f, res = fixture("a3_doc_cv")
    assert res["summary"]["chat_like"] is False and len(res["messages"]) >= 5 and res["summary"]["sides"]["right"] == 0


def test_a_scrolled_chat_that_says_ok_and_thanks_again_and_again_has_every_message_once_and_no_note_about_the_order():
    f, res = fixture("a3_repeat_pdf"); got = [(m["side"], m["text"]) for m in res["messages"]]
    assert len(f["pages"]) == 3 and len(got) == len(f["truth"]) == 24 and res["summary"]["notes"] == []
    assert all(s == t["side"] and same(g, t["text"]) for (s, g), t in zip(got, f["truth"])) and res["summary"]["overlaps_removed"] >= 4


def _scrolled(rows_a: list[str], rows_b: list[str], gap: int = 150, W: int = 1080, H: int = 2400) -> list[dict]:
    """Two pictures of one chat (all bubbles on the left, `gap` pixels apart): the second starts with the last lines of the first (the same words, `shift` pixels higher)."""
    def pg(rows: list[str]) -> dict:
        return page([(t, 90, 300 + gap * i, 90 + max(60, len(t) * 26), 346 + gap * i) for i, t in enumerate(rows)], width=W, height=H)
    return [pg(rows_a), pg(rows_b)]


LONG = ["Did you move the meeting to Thursday?", "I will send the slides tonight", "The train is late again today", "Can you cover Saturday for me?", "Dinner is at seven, bring the wine", "We need to talk about the budget"]


def test_short_lines_that_come_again_far_apart_are_not_taken_for_the_overlap_or_for_a_picture_in_the_wrong_order():
    a = ["Ok", "Thanks", "Ok", "Thanks"] + LONG[:3] + ["Ok", "Thanks"]                                    # the first picture starts and ends with "Ok", "Thanks"
    b = ["Ok", "Thanks"] + LONG[3:] + ["Ok", "Thanks", "Ok", "Thanks"]                                     # the second one starts with the end of the first, and ends the way the first one starts
    res = build(_scrolled(a, b))
    assert res["summary"]["notes"] == [] and res["summary"]["overlaps_removed"] == 2
    assert [m["text"] for m in res["messages"]] == a + b[2:]                                                # (with the old rule the stretch of two short lines was too short to prove anything, and the end of the second picture looked like the start of the first)


def test_lines_that_say_ok_and_thanks_are_the_same_lines_only_when_they_moved_up_together():
    ln = lambda t, y: LY.Ln(t, 1.0, 90, 200, y, y + 46, 1, 1080, 2400, 0.083, y / 2400, 0.1, 0.02)
    tail = [ln("Ok", 1900), ln("Thanks", 2050)]; head = [ln("Ok", 300), ln("Thanks", 450)]
    assert LY.scroll_consistent(list(zip(tail, head))) and LY.find_overlap(tail, head) == 2
    skew = [ln("Ok", 300), ln("Thanks", 900)]
    assert not LY.scroll_consistent(list(zip(tail, skew))) and LY.find_overlap(tail, skew) == 0
    assert not LY.scroll_consistent(list(zip(tail[:1], head[:1]))) and not LY.scroll_consistent(list(zip(head, tail)))                         # one pair, or lines that moved down, prove nothing
    long_tail = [ln("The train is late again today", 1900), ln("Ok", 2050)]; long_head = [ln("The train is late again today", 700), ln("Ok", 900)]
    assert LY.find_overlap(long_tail, long_head) == 2                                                      # long lines prove it by their words, wherever they moved


def test_pictures_that_were_scaled_differently_still_lose_their_repeated_long_lines():
    a = LONG[:4]; b = LONG[3:]
    first = page([(t, 90, 300 + 150 * i, 90 + len(t) * 26, 346 + 150 * i) for i, t in enumerate(a)], width=1080, height=2400)
    second = page([(t, 60, 200 + 100 * i, 60 + len(t) * 17, 236 + 100 * i) for i, t in enumerate(b)], width=720, height=1600)
    res = build([first, second]); assert [m["text"] for m in res["messages"]] == LONG and res["summary"]["overlaps_removed"] == 1 and res["summary"]["notes"] == []


# ---- RF2-12: a picture of one or two pixels ---------------------------------------------------------------------------------------------------------------------------------------------------------

def _png(w: int, h: int, fmt: str = "PNG") -> bytes:
    from PIL import Image
    b = io.BytesIO(); Image.new("RGB", (w, h), (255, 255, 255)).save(b, fmt); return b.getvalue()


pil = pytest.importorskip("PIL")


@pytest.mark.parametrize("fmt", ["PNG", "JPEG", "GIF", "BMP", "WEBP"])
@pytest.mark.parametrize("size", [(1, 1), (2, 2), (1, 5000), (5000, 1), (2, 40), (40, 2), (3, 3), (100, 60), (1000, 2000), (7, 3)])
def test_the_size_of_a_picture_is_read_from_its_header(fmt, size):
    assert ocr.image_size(_png(*size, fmt)) == size


def test_the_size_of_a_picture_that_is_not_one_of_the_known_kinds_or_is_cut_short_is_not_guessed():
    from PIL import Image
    b = io.BytesIO(); im = Image.new("RGB", (640, 480)); exif = Image.Exif(); exif[0x010E] = "x" * 100; im.save(b, "JPEG", exif=exif, progressive=True)
    assert ocr.image_size(b.getvalue()) == (640, 480)                                                      # a JPEG with an EXIF block and a progressive scan
    for raw in (b"", b"\x89PNG\r\n\x1a\n", b"\xff\xd8", b"%PDF-1.4\n", b"BM", b"GIF89a", b"RIFF\x00\x00\x00\x00WEBP", b"not a picture at all", _png(50, 50)[:20], _png(50, 50, "JPEG")[:12]):
        assert ocr.image_size(raw) is None, raw[:12]


@pytest.mark.parametrize("fmt", ["PNG", "JPEG"])
@pytest.mark.parametrize("size", [(1, 1), (2, 2), (1, 5000), (5000, 1), (2, 40), (40, 2)])
def test_a_picture_with_a_side_of_fewer_than_three_pixels_is_answered_as_a_picture_with_no_words_and_never_reaches_the_reader(fmt, size, monkeypatch):
    reader = ocrfakes.FakeReader([[page([("Hello", 50, 300, 300, 350)])]]); monkeypatch.setattr(ocr, "reader", reader); raw = _png(*size, fmt)
    with pytest.raises(ocr.NoText) as e: ocr.read_all([("tiny", lambda: raw)])
    assert e.value.code == "ocr_no_text" and e.value.status == 422 and reader.calls == 0


def test_a_tiny_picture_among_good_ones_is_an_empty_page_and_the_others_are_read(monkeypatch):
    reader = ocrfakes.FakeReader([[page([("Hello", 50, 300, 300, 350)])]]); monkeypatch.setattr(ocr, "reader", reader)
    one, good = _png(1, 1), shots.to_png(shots.render("imessage", [shots.M("left", "Hi")])[0]) if shots.have_font() else _png(300, 300)
    got = ocr.read_all([("tiny.png", lambda: one), ("good.png", lambda: good), ("tiny2.png", lambda: one)])
    assert [f["pages"] for f in got["files"]] == [1, 1, 1] and [len(p["lines"]) for p in got["pages"]] == [0, 1, 0] and reader.calls == 1 and [p["n"] for p in got["pages"]] == [1, 2, 3]


@pytest.mark.parametrize("size", [(1, 1), (2, 2), (1, 5000), (5000, 1), (2, 40)])
def test_the_api_answers_a_tiny_picture_with_the_no_words_answer_and_not_with_a_server_error(client, monkeypatch, size):
    reader = ocrfakes.FakeReader([[page([("Hello", 50, 300, 300, 350)])]]); monkeypatch.setattr(ocr, "reader", reader)
    r = client.post("/api/ocr", files=[("files", ("tiny.png", _png(*size), "image/png"))])
    assert r.status_code == 422 and r.json() == {"code": "ocr_no_text", "message": ocr.M_NO_TEXT} and reader.calls == 0


# the real reader (skipped when this is not a Mac with the Swift compiler): the program itself must not stop on a tiny picture either, for a picture that gets past the check in Python

_real_ok = sys.platform == "darwin" and shots.have_font() and ocr.toolchain()[0] is not None
if _real_ok:
    from test_ocr_real import built_dir, real                                                              # noqa: F401  (the reader is built once for the whole run, into a folder of its own)
else:
    @pytest.fixture()
    def real():
        pytest.skip("needs a Mac with the Swift compiler, and a font for PIL")


@pytest.mark.parametrize("fmt", ["PNG", "JPEG", "GIF", "BMP", "WEBP"])
def test_real_reader_a_picture_of_one_or_two_pixels_has_no_words_and_the_program_does_not_stop(real, fmt):
    for size in [(1, 1), (2, 2), (1, 300), (300, 1), (2, 40), (40, 2), (3, 50), (50, 3)]:
        pages = ocr.reader.read(_png(*size, fmt), 60)                                                      # straight to the program, so the check in Python is not what saves it
        assert sum(len(p["lines"]) for p in pages) == 0, (fmt, size)
    with pytest.raises(ocr.NoText): ocr.read_all([("a.png", lambda: _png(1, 1)), ("b.png", lambda: _png(2, 2, "JPEG"))])


def test_real_reader_a_chat_turned_by_a_few_degrees_and_a_document_are_read_as_they_are(real):
    import audit3_shots as A3
    for name, degrees in [("tilt_wa_p3", 3), ("tilt_im_p8", 8)]:
        img, truth = A3.scene(name)
        got = ocr.read_all([("p.png", lambda img=img: shots.to_png(img))]); res = LY.build(got["pages"], today=TODAY)
        r = report(res, truth)
        assert r["found"] == len(truth) and r["side_wrong"] == 0 and res["summary"]["chat_like"] is True, (name, r)
    img, _t = A3.scene("doc_cv"); got = ocr.read_all([("cv.png", lambda: shots.to_png(img))]); res = LY.build(got["pages"], today=TODAY)
    assert res["summary"]["chat_like"] is False and all(m["who"] is None for m in res["messages"])


# ---- DANGER-12: nothing of a picture is logged --------------------------------------------------------------------------------------------------------------------------------------------------------

SECRETS = ["zebraquux", "marmeladeflux", "quuxfrobnitz"]


def test_the_reader_logs_no_word_of_a_picture_not_when_it_works_not_when_it_fails_and_not_in_an_error(client, monkeypatch, caplog):
    boxes = [(f"The {SECRETS[0]} saw {SECRETS[1]}", 90, 300, 800, 346), (f"Call me about {SECRETS[2]}", 300, 420, 1000, 466), ("Ok", 90, 540, 200, 586)] + [(f"line {k} of {SECRETS[0]}", 90, 640 + 100 * k, 600, 686 + 100 * k) for k in range(4)]
    caplog.set_level(logging.DEBUG)
    monkeypatch.setattr(ocr, "reader", ocrfakes.FakeReader([[page(boxes, width=1080, height=2400)]]))
    r = client.post("/api/ocr", files=[("files", ("a.png", _png(300, 300), "image/png"))]); assert r.status_code == 200
    draft = r.json()["draft"]; assert any(SECRETS[0] in m["text"] for m in draft)                         # the check screen shows the person's own text (decided: so that they can correct it)
    r2 = client.post(f"/api/ocr/{r.json()['ocr_id']}/confirm", json={"left_name": "A", "right_name": "B"})
    monkeypatch.setattr(ocr, "reader", ocrfakes.FakeReader([RuntimeError(f"boom {SECRETS[0]}")]))
    r3 = client.post("/api/ocr", files=[("files", ("b.png", _png(300, 300), "image/png"))]); assert r3.status_code == 500
    monkeypatch.setattr(ocr, "reader", ocrfakes.FakeReader([ocr.OcrError()]))
    r4 = client.post("/api/ocr", files=[("files", ("c.png", _png(300, 300), "image/png"))])
    for secret in SECRETS:
        assert secret not in caplog.text and secret not in r3.text and secret not in r4.text, secret
    assert r2.status_code in (200, 422) and caplog.text.count("ocr ") >= 1                                  # it does log that it read (numbers only)


def test_the_notes_the_reader_adds_never_hold_a_word_of_the_picture_and_are_short_and_plain():
    notice = [("Messages and calls are end-to-end encrypted. No one outside of", 200, 130, 970, 170), ("them.", 540, 230, 630, 270)]
    res = build([page(notice + chat_page(TWO, start=330))])
    assert res["summary"]["notes"] and all(len(n.split()) <= 30 and "encrypted" not in n and "Friday" not in n for n in res["summary"]["notes"])
