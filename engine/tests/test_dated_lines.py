"""Lines that start with a date and a time and then have the name after a bar ("2026-11-06 18:00:00 | Ann: hi"), as a person pastes them from a log or an own export. Made-up chats only. Read by `parsing._lines_dated`."""
from __future__ import annotations
from collections import Counter

import pytest

from ptb_app import filetypes, parsing

DAY = ("2026-11-06 18:00:00 | Ann: Can you send the draft by Wednesday?\n2026-11-06 18:01:22 | Ben: I will see.\n2026-11-06 18:02:10 | Ann: Please do. It is late already.\n"
       "2026-11-06 18:03:45 | Cara: I can help with the draft.\n2026-11-06 18:04:33 | Ben: Fine.\n")


def read(text: str):
    return parsing.parse(text.encode(), "pasted-text.txt", pasted=True)


def people(p) -> dict:
    return dict(Counter(m["who"] for m in p.messages))


def test_a_bar_after_the_time_gives_the_people_and_the_times():
    p = read(DAY)
    assert p.format == "dated" and people(p) == {"Ann": 2, "Ben": 2, "Cara": 1} and all(m["t"] is not None for m in p.messages) and not p.warnings
    assert [m["text"] for m in p.messages][:2] == ["Can you send the draft by Wednesday?", "I will see."]
    assert parsing.iso(p.messages[0]["t"]) == "2026-11-06T18:00:00" and parsing.iso(p.messages[-1]["t"]) == "2026-11-06T18:04:33"


def test_days_with_a_blank_line_between_them_are_one_chat():
    p = read(DAY + "\n" + DAY.replace("11-06", "11-08") + "\n" + DAY.replace("11-06", "11-10"))
    assert p.format == "dated" and len(p.messages) == 15 and people(p) == {"Ann": 6, "Ben": 6, "Cara": 3} and not p.warnings
    assert parsing.iso(p.messages[5]["t"]) == "2026-11-08T18:00:00" and parsing.iso(p.messages[-1]["t"]) == "2026-11-10T18:04:33"


@pytest.mark.parametrize("old,new", [(" | ", " — "), (" | ", " ¦ "), (" | ", " │ "), (" | ", " "), (" | ", "|"), ("2026-11-06 ", "2026-11-06T")])
def test_the_mark_between_the_time_and_the_name_can_be_another_one_or_none(old, new):
    p = read(DAY.replace(old, new))
    assert p.format == "dated" and people(p) == {"Ann": 2, "Ben": 2, "Cara": 1} and all(m["t"] is not None for m in p.messages)


def test_a_letter_for_the_zone_after_the_time_is_read_and_said():
    p = read(DAY.replace("2026-11-06 ", "2026-11-06T").replace(" |", "Z |"))
    assert p.format == "dated" and len(p.messages) == 5 and any("time zone" in w for w in p.warnings)


def test_a_message_over_several_lines_keeps_its_lines():
    p = read("2026-11-06 18:00:00 | Ann: First line\nsecond line\n\nthird line\n2026-11-06 18:01:00 | Ben: Short.\n2026-11-06 18:02:00 | Ann: Done.\n")
    assert p.format == "dated" and len(p.messages) == 3 and p.messages[0]["text"] == "First line\nsecond line\nthird line"


def test_a_bar_inside_the_text_stays_in_the_text():
    p = read("2026-11-06 18:00:00 | Ann: pick a | b | c\n2026-11-06 18:01:00 | Ben: x | y\n")
    assert people(p) == {"Ann": 1, "Ben": 1} and p.messages[0]["text"] == "pick a | b | c"


def test_a_bar_between_the_name_and_the_text_also_works():
    p = read("2026-11-06 18:00:00 | Ann | Can you send it?\n2026-11-06 18:01:00 | Ben | I will see.\n2026-11-06 18:02:00 | Ann | Please do. Note: it is late.\n")
    assert p.format == "dated" and people(p) == {"Ann": 2, "Ben": 1} and p.messages[2]["text"] == "Please do. Note: it is late."


def test_a_name_with_a_colon_later_in_the_line_is_not_cut_in_the_middle():
    p = read("2026-11-06 18:00:00 | Ann | Note: bring the draft\n2026-11-06 18:01:00 | Ben | Ok: will do\n")
    assert people(p) == {"Ann": 1, "Ben": 1}


def test_dates_with_the_day_first_say_how_they_were_read():
    p = read(DAY.replace("2026-11-06", "06/11/2026"))
    assert p.format == "dated" and len(p.messages) == 5 and any("day/month/year" in w for w in p.warnings)
    assert not any("day/month/year" in w for w in read(DAY).warnings)                                    # a year first has nothing to guess


def test_one_speaker_is_said():
    p = read("2026-11-06 18:00:00 | Ann: one\n2026-11-06 18:01:00 | Ann: two\n2026-11-06 18:02:00 | Ann: three\n")
    assert people(p) == {"Ann": 3} and any("only one speaker" in w for w in p.warnings)


def test_the_text_of_a_single_day_without_names_is_not_read_as_people():
    with pytest.raises(parsing.Unreadable):
        read("2026-11-06 18:00:00 | hello there\n2026-11-06 18:01:00 | how are you\n2026-11-06 18:02:00 | fine thanks\n")


LOG = "2026-11-06 18:00:00 INFO: server started\n2026-11-06 18:00:01 INFO: listening on 8080\n2026-11-06 18:00:02 WARN: slow query\n2026-11-06 18:00:03 INFO: request done\n2026-11-06 18:00:04 ERROR: failed\n"


@pytest.mark.parametrize("text", [LOG, LOG.replace(" INFO", " | INFO").replace(" WARN", " | WARN").replace(" ERROR", " | ERROR")])
def test_a_log_with_levels_is_not_read_as_people(text):
    with pytest.raises(parsing.Unreadable):
        read(text)


def test_a_log_is_taken_in_as_text_when_every_file_is_taken_in(monkeypatch):
    monkeypatch.delenv("PTB_STRICT_FILES", raising=False)
    assert not filetypes.strict()
    p = read(LOG)
    assert p.format == "plain" and not any(m["who"] in ("INFO", "WARN", "ERROR") for m in p.messages) and any("not a chat" in w for w in p.warnings)


def test_whatsapp_lines_are_still_whatsapp_and_a_table_is_not_dated_lines():
    assert read("12/03/2024, 14:05 - Ann: hi\n12/03/2024, 14:06 - Ben: hello\n12/03/2024, 14:07 - Ann: ok\n").format == "whatsapp"
    assert read("[2026-11-06 18:00] Ann: hi\n[2026-11-06 18:01] Ben: ho\n[2026-11-06 18:02] Ann: ok\n").format == "bracketed"
    with pytest.raises(parsing.Unreadable):
        read("| 2026-11-06 18:00 | Ann | hi |\n| 2026-11-06 18:01 | Ben | ho |\n| 2026-11-06 18:02 | Ann | ok |\n")


def test_a_name_that_is_a_word_of_a_log_level_does_not_make_a_log_a_chat():
    p = read("2026-11-06 18:00:00 | Ann: hi\n2026-11-06 18:01:00 | Info: hello\n2026-11-06 18:02:00 | Ann: ok\n2026-11-06 18:03:00 | Info: bye\n")
    assert people(p) == {"Ann": 2, "Info": 2}                                                       # two names that write twice are people; only a file made of levels is a log


def test_the_upload_route_reads_the_paste_as_people_with_times(client):
    r = client.post("/api/upload", data={"text": DAY + "\n" + DAY.replace("11-06", "11-08")})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["format"] == "dated" and j["messages"] == 10 and sorted(x["name"] for x in j["participants"]) == ["Ann", "Ben", "Cara"] and j["first_at"].startswith("2026-11-06") and j["last_at"].startswith("2026-11-08")


@pytest.mark.parametrize("lead", ["  ", "    ", "\t", "\u00a0\u00a0", "\u200b", "\ufeff", " \t "])
def test_blanks_and_invisible_marks_in_front_of_every_line_are_left_out(lead):
    """A block that was copied from a code box, a mail or a window is often indented. Before this it was read as a comments section with one "message" for each paragraph."""
    text = "\n".join(lead + l for l in DAY.split("\n"))
    p = read(text)
    assert p.format == "dated" and people(p) == {"Ann": 2, "Ben": 2, "Cara": 1} and all(m["t"] is not None for m in p.messages) and not p.warnings
    assert [m["text"] for m in p.messages][:2] == ["Can you send the draft by Wednesday?", "I will see."]
    q = read("\n".join(lead + l for l in (DAY + "\n" + DAY.replace("11-06", "11-08")).split("\n")))
    assert q.format == "dated" and len(q.messages) == 10                                                      # (two days with a blank line between them)


def test_an_indented_paste_is_not_a_comments_section_when_every_file_is_taken_in(monkeypatch):
    monkeypatch.delenv("PTB_STRICT_FILES", raising=False)
    p = read("\n".join("  " + l for l in DAY.split("\n")))
    assert p.format == "dated" and len(p.messages) == 5 and not any("comments section" in w for w in p.warnings)


@pytest.mark.parametrize("lead_in", ["add timestamp to this: ", "Here is the chat, please read it: ", "Chat export - ", "Text:", "a long sentence of words " * 6 + ": "])          # (the last one is 152 characters)
def test_words_typed_in_front_of_the_first_date_are_cut_off(lead_in):
    """"add timestamp to this: 2026-11-06 18:00:00 | Ann: ..." (the words of the person, then the paste on the same line): the first message is kept, the words are not a message."""
    p = read(lead_in + DAY)
    assert p.format == "dated" and people(p) == {"Ann": 2, "Ben": 2, "Cara": 1} and p.messages[0]["who"] == "Ann" and p.messages[0]["text"] == "Can you send the draft by Wednesday?"
    assert parsing.iso(p.messages[0]["t"]) == "2026-11-06T18:00:00"
    own_line = read(lead_in.strip() + "\n" + DAY)
    assert own_line.format == "dated" and len(own_line.messages) == 5


def test_indent_and_words_in_front_together():
    p = read("\n".join("  " + l for l in ("add timestamp to this: " + DAY).split("\n")))
    assert p.format == "dated" and len(p.messages) == 5 and p.messages[0]["text"] == "Can you send the draft by Wednesday?"


def test_a_sentence_with_a_date_in_it_on_the_first_line_is_not_a_message():
    p = read("We met on 2026-11-06 18:00 | and talked a lot\n" + DAY)
    assert len(p.messages) == 5 and people(p) == {"Ann": 2, "Ben": 2, "Cara": 1}


def test_an_indented_log_is_still_not_people():
    with pytest.raises(parsing.Unreadable):
        read("\n".join("    " + l for l in LOG.split("\n")))
    with pytest.raises(parsing.Unreadable):
        read("\n".join("  " + l.replace(" INFO", " | INFO").replace(" WARN", " | WARN").replace(" ERROR", " | ERROR") for l in LOG.split("\n")))


def test_words_and_a_date_in_the_middle_of_a_line_do_not_make_a_chat():
    with pytest.raises(parsing.Unreadable):
        read("Notes: 2026-11-06 18:00 | review done\nNotes: 2026-11-06 19:00 | next steps\nNotes: 2026-11-06 20:00 | closed\n")


# ---- what a copy puts in front of the lines, and other ways a paste differs from the clean text (made-up chats only) ----------------------------------------------------------------------------------------

LINES = DAY.rstrip("\n").split("\n")
SAID = "We left out what stood in front of the dates"
THREE = {"Ann": 2, "Ben": 2, "Cara": 1}


@pytest.mark.parametrize("mark", ["- ", "* ", "• ", "> ", ">> ", "→ ", "-\t", "  - ", "\t• "])
def test_a_mark_in_front_of_every_line_is_left_out_and_said(mark):
    """A list from a word processor or an AI answer, a mail reply, a quote: before this it was read as a comments section with one "message" for each paragraph."""
    p = read("\n".join(mark + l for l in LINES))
    assert p.format == "dated" and people(p) == THREE and len(p.messages) == 5 and all(m["t"] is not None for m in p.messages)
    assert p.messages[0]["text"] == "Can you send the draft by Wednesday?" and any(SAID in w for w in p.warnings)


@pytest.mark.parametrize("fmt", ["{n}. ", "{n}) ", "({n}) ", "[{n}] ", "#{n} ", "{n}: ", "{n:02d}. "])
def test_a_number_in_front_of_every_line_is_left_out_and_said(fmt):
    p = read("\n".join(fmt.format(n=n) + l for n, l in enumerate(LINES, 1)))
    assert p.format == "dated" and people(p) == THREE and len(p.messages) == 5 and any(SAID in w for w in p.warnings)


def test_a_code_fence_around_the_chat_is_not_a_message_or_a_part_of_one():
    p = read("```\n" + DAY + "```\n")
    assert p.format == "dated" and people(p) == THREE and p.messages[-1]["text"] == "Fine."
    q = read("```" + DAY.strip() + "```")                                      # (the fences stand on the first and the last line)
    assert q.format == "dated" and len(q.messages) == 5 and q.messages[0]["text"] == "Can you send the draft by Wednesday?"


@pytest.mark.parametrize("quote", ['"', "'", "\u201c"])
def test_a_whole_text_in_quotes_keeps_its_first_message(quote):
    close = {"\u201c": "\u201d"}.get(quote, quote)
    p = read(quote + DAY.strip() + close)
    assert p.format == "dated" and len(p.messages) == 5 and p.messages[0]["who"] == "Ann" and p.messages[0]["text"] == "Can you send the draft by Wednesday?"


@pytest.mark.parametrize("make", [lambda n: f"**{n}**:", lambda n: f"**{n}:**", lambda n: f"_{n}_:", lambda n: f"`{n}`:", lambda n: f"{n}\uff1a"])
def test_names_in_bold_italics_or_back_ticks_or_with_a_full_width_colon_are_plain_names(make):
    text = DAY
    for n in ("Ann", "Ben", "Cara"): text = text.replace(f"{n}:", make(n))
    p = read(text)
    assert p.format == "dated" and people(p) == THREE


def test_the_bars_that_look_like_a_bar_and_a_fraction_of_a_second_are_read():
    assert read(DAY.replace(" | ", " \uff5c ")).format == "dated" and people(read(DAY.replace(" | ", " \u2503 "))) == THREE
    frac = DAY
    for a, b in ((":00 |", ":00.123 |"), (":22 |", ":22.456 |"), (":10 |", ":10.789 |"), (":45 |", ":45.001 |"), (":33 |", ":33.5 |")): frac = frac.replace(a, b)
    p = read(frac)
    assert p.format == "dated" and people(p) == THREE and all(m["t"] is not None for m in p.messages) and parsing.iso(p.messages[0]["t"]) == "2026-11-06T18:00:00"


def test_a_comma_after_the_date_and_a_bar_after_the_time_is_not_refused():
    p = read(DAY.replace("2026-11-06 ", "2026-11-06, "))
    assert p.format == "dated" and people(p) == THREE


def test_line_separators_of_a_paste_break_the_lines():
    assert people(read(DAY.rstrip("\n").replace("\n", "\u2028"))) == THREE and people(read(DAY.rstrip("\n").replace("\n", "\u2029"))) == THREE


def test_lines_in_front_of_the_first_message_are_left_out_and_said():
    p = read("My chat\n" + DAY)
    assert len(p.messages) == 5 and any("We left out 1 line before the first message." in w for w in p.warnings)
    q = read("My chat\nfrom Friday\n" + DAY)
    assert len(q.messages) == 5 and any("We left out 2 lines before the first message." in w for w in q.warnings)
    assert not any("left out" in w for w in read(DAY).warnings)                                                  # (nothing is said when nothing is left out)


def test_a_few_lines_with_a_mark_and_a_date_inside_messages_stay_inside_them():
    """"- 12/03/2024, 14:00 - dentist" in a list inside a message is a line of that message, not a new message."""
    chat = ("12/03/2024, 14:05 - Ann: hi there\n12/03/2024, 14:06 - Ben: my day:\n- 12/03/2024, 14:00 - dentist\n- 12/03/2024, 16:30 - lunch\n12/03/2024, 14:07 - Ann: ok thanks\n"
            "12/03/2024, 14:08 - Ben: bye\n12/03/2024, 14:09 - Ann: see you\n12/03/2024, 14:10 - Ben: later\n")
    p = read(chat)
    assert p.format == "whatsapp" and len(p.messages) == 6 and p.messages[1]["text"].count("\n") == 2 and not any(SAID in w for w in p.warnings)


@pytest.mark.parametrize("name,text", [
    ("a git log", "\n".join(f"2026-11-06 1{i}:00:00 | a1b2c{i}: fix the typo in the readme {i}" for i in range(8))),
    ("a calendar", "\n".join(f"2026-11-06 1{i}:00 | Meeting: review of part {i}" for i in range(8))),
    ("a service log with names", "\n".join(f"2026-11-06 1{i}:00:00 nginx: GET /page{i} 200" for i in range(8))),
])
@pytest.mark.parametrize("decor", ["  ", "- ", "> ", "1. "])
def test_lists_of_events_with_marks_in_front_are_not_read_as_people(name, text, decor, monkeypatch):
    """The marks may only be taken off when the text then talks like a chat: a list of events (a log, a calendar, a git log) is refused as a chat, or taken in as a comments section when every file is taken in, as it was before."""
    marked = "\n".join(decor + l for l in text.split("\n"))
    with pytest.raises(parsing.Unreadable):
        read(marked)
    monkeypatch.delenv("PTB_STRICT_FILES", raising=False)
    got = read(marked)
    assert got.format == "plain" and any("comments section" in w for w in got.warnings), (name, decor, got.format, people(got))


def test_a_log_with_milliseconds_and_level_words_is_still_a_log():
    with pytest.raises(parsing.Unreadable):
        read("\n".join(f"2026-11-06 18:00:0{i}.123 INFO: step {i}" for i in range(6)))


# ---- the findings of the independent review: the blanks and marks are taken off only from a paste that has them as a whole ----------------------------------------------------------------------------------

PLAIN_CHAT = ("Ann: Did you see what happened last week?\nBen: No, what happened?\nAnn: This is what he wrote:\n{q1}\n{q2}\nBen: That is rude.\nAnn: I know.\nBen: Let us talk to him.\nAnn: Tomorrow.\nBen: Fine.\nAnn: Thanks.\nBen: Sure.\n")


@pytest.mark.parametrize("lead", ["    ", "\t", "  ", "- ", "> "])
def test_a_plain_chat_that_quotes_two_dated_lines_with_blanks_or_marks_is_still_that_chat(lead):
    """Two quoted lines of another chat or a log are lines of the message before them. They must not take the whole chat over (the reader of dated lines comes before the reader of "Name: text" lines)."""
    p = read(PLAIN_CHAT.format(q1=lead + "2026-11-06 18:00:00 | Dan: I will not come", q2=lead + "2026-11-06 18:05:00 | Eve: me neither"))
    assert p.format == "plain" and people(p) == {"Ann": 5, "Ben": 5}
    assert "Dan" in p.messages[2]["text"] and "Eve" in p.messages[2]["text"]


def test_one_indented_dated_line_inside_a_message_stays_in_it():
    p = read(DAY.replace("Can you send the draft by Wednesday?", "He wrote:\n    2026-11-05 10:00:00 | Dan: no", 1))
    assert p.format == "dated" and people(p) == THREE and p.messages[0]["text"] == "He wrote:\n    2026-11-05 10:00:00 | Dan: no"          # (the blanks of a line of a message stay)


def test_an_agenda_in_a_document_is_not_people(monkeypatch):
    text = ("Minutes of the call.\n\nThe agenda was:\n    2026-11-06 09:00 | Standup: team news\n    2026-11-06 10:00 | Review: the draft\n    2026-11-06 12:00 | Lunch: with the client\n\n"
            "The next call is on Friday.\nPlease read the notes before then.\nThanks everyone.")
    with pytest.raises(parsing.Unreadable):
        read(text)
    monkeypatch.delenv("PTB_STRICT_FILES", raising=False)
    assert read(text).format == "plain"


def test_a_sentence_with_a_date_in_front_of_the_chat_is_not_cut_into_it():
    """"Chat of the meeting on 2026-11-06 18:00 about the draft:" holds a date and a time but no message: the three messages under it are the chat, and nothing is said to be ignored."""
    p = read("Here is the chat from the meeting on 2026-11-06 18:00 about the draft:\n2026-11-06 18:00 Ann: hi\n2026-11-06 18:01 Ben: hello\n2026-11-06 18:02 Ann: ok\n")
    assert p.format == "dated" and len(p.messages) == 3 and people(p) == {"Ann": 2, "Ben": 1} and p.ignored == 0 and not any("ignored" in w for w in p.warnings)


def test_a_selection_that_starts_at_the_first_word_has_nothing_in_front_of_its_first_line():
    first_clean = "\n".join([LINES[0]] + ["    " + l for l in LINES[1:]])
    p = read(first_clean)
    assert p.format == "dated" and people(p) == THREE and len(p.messages) == 5
    q = read("\n".join([LINES[0], "  " + LINES[1], "  " + LINES[2]]))
    assert q.format == "dated" and len(q.messages) == 3


@pytest.mark.parametrize("lead", ["\u3000", "\u2003", "\u3000\u3000"])
def test_blanks_of_any_kind_in_front_of_every_line_are_left_out(lead):
    p = read("\n".join(lead + l for l in LINES))
    assert p.format == "dated" and people(p) == THREE and len(p.messages) == 5


def test_the_lines_of_a_message_keep_their_blanks_in_a_chat_that_is_not_indented():
    p = read("2026-11-06 18:00:00 | Ann: Here is the list:\n  - one\n  - two\n2026-11-06 18:01:00 | Ben: ok\n2026-11-06 18:02:00 | Ann: thanks\n")
    assert p.format == "dated" and p.messages[0]["text"] == "Here is the list:\n  - one\n  - two"


def test_lines_with_only_an_invisible_mark_are_blank_lines_everywhere():
    text = "".join(l + "\n\u200b\n" for l in LINES)
    p = read(text)
    assert p.format == "dated" and people(p) == THREE and len(p.messages) == 5
    q = read("".join(l + "\n\u200c\n" for l in LINES))                       # (a zero-width non-joiner is not removed by the text clean-up: the line is blank for the reader and for the checks alike)
    assert q.format == "dated" and len(q.messages) == 5


def test_the_note_about_day_and_month_is_kept_when_the_chat_is_indented():
    text = "\n".join("  " + l.replace("2026-11-06", "06/11/2026") for l in LINES)
    p = read(text)
    assert p.format == "dated" and any("day/month/year" in w for w in p.warnings)
    assert any("day/month/year" in w for w in read("\n".join(l.replace("2026-11-06", "06/11/2026") for l in LINES)).warnings)


def test_words_on_the_last_line_of_a_longer_preface_are_cut_off_too():
    """The whole message of the person pasted: a sentence, a blank line, then "add timestamp to this: 2026-11-06 18:00:00 | Ann: ..." glued to the first message."""
    preface = "Here are 5 messages not 3. Also, please save it as a demo\n\nadd timestamp to this: "
    p = read(preface + DAY)
    assert p.format == "dated" and people(p) == THREE and len(p.messages) == 5 and p.messages[0]["text"] == "Can you send the draft by Wednesday?"
    assert any("We left out 1 line before the first message." in w for w in p.warnings)               # (the sentence is said to be left out; the glued words are not a line of their own)
    q = read("Text of the chat:\nadd timestamp to this: " + DAY)
    assert q.format == "dated" and len(q.messages) == 5


# ---- the findings of the second review round ---------------------------------------------------------------------------------------------------------------------------------------------------------------

QUOTED_LOG = ("2026-11-06 18:00:00 | Ann: look at this log from the server\n{log}2026-11-06 18:01:00 | Bob: thanks, I will read it\n2026-11-06 18:02:00 | Ann: ok\n")


@pytest.mark.parametrize("lead", ["    ", "\t", "  ", "- ", "> ", "* "])
@pytest.mark.parametrize("steps", [3, 9])
def test_a_log_quoted_inside_a_message_of_a_dated_chat_stays_inside_it(lead, steps):
    """The quoted lines have blanks or marks in front, the heads of the chat do not: the lines are not a paste that is indented, and no speaker "INFO" is made."""
    log = "".join(f"{lead}2026-11-05 10:00:{i:02d} INFO: step {i} done\n" for i in range(steps))
    p = read(QUOTED_LOG.format(log=log))
    assert p.format == "dated" and people(p) == {"Ann": 2, "Bob": 1} and len(p.messages) == 3 and "INFO: step 0 done" in p.messages[0]["text"]
    assert not any("INFO" == m["who"] for m in p.messages)


def test_a_marked_paste_in_which_every_message_has_a_second_line_is_still_cleaned():
    two = "".join(f"2026-11-06 18:0{i}:00 | {'Ann' if i % 2 == 0 else 'Bob'}: hello number {i}?\nthanks, I will tell you soon\n" for i in range(6))
    for lead in ("> ", "- ", "    "):
        p = read("".join(lead + l + "\n" for l in two.splitlines()))
        assert p.format == "dated" and len(p.messages) == 6 and people(p) == {"Ann": 3, "Bob": 3} and p.messages[0]["text"].startswith("hello number 0?\n") and "thanks, I will tell you soon" in p.messages[0]["text"], lead


def test_the_notes_of_the_readers_that_were_only_tried_are_not_kept(monkeypatch):
    """A bulleted list with years that look like another calendar, read as a comments section, says nothing about a calendar."""
    monkeypatch.delenv("PTB_STRICT_FILES", raising=False)
    text = "".join(f"- 2567-11-06 18:00:0{i} | server: {w}\n" for i, w in enumerate(["started", "stopped", "crashed", "restarted"]))
    got = read(text)
    assert got.format == "plain" and not any("Buddhist" in w or "calendar" in w for w in got.warnings), got.warnings


def test_a_long_marked_paste_is_read_as_well_as_a_short_one():
    """The readers are only tried on the first 20,000 lines to decide whether the marks make it a better chat; the whole paste is cleaned."""
    n = 26000
    text = "\n".join(f"- 2026-11-06 18:{(i // 60) % 60:02d}:{i % 60:02d} | {'Ann' if i % 2 == 0 else 'Bob'}: message number {i}, is it clear?" for i in range(n))
    p = read(text)
    assert p.format == "dated" and len(p.messages) == 20000 and people(p) == {"Ann": 10000, "Bob": 10000}          # (the latest 20,000 messages are kept)
    assert p.messages[0]["text"] == "message number 6000, is it clear?" and p.messages[-1]["text"] == "message number 25999, is it clear?"


def test_the_number_of_every_line_of_a_numbered_listing_is_not_in_the_text_of_a_message():
    L = ["2026-11-06 18:00:00 | Ann: hi Bob, are you there?", "2026-11-06 18:00:20 | Bob: yes, how was your day?", "2026-11-06 18:01:05 | Ann: good, thanks!", "I went to the shop", "and bought bread", "2026-11-06 18:02:30 | Bob: nice"]
    p = read("\n".join(f"{k:6d}\t{l}" for k, l in enumerate(L, 1)) + "\n")
    assert p.format == "dated" and len(p.messages) == 4 and p.messages[2]["text"] == "good, thanks!\nI went to the shop\nand bought bread"


def test_words_in_front_of_the_first_date_leave_the_blanks_inside_the_messages_alone():
    p = read("add timestamp to this: 2026-11-06 18:00:00 | Ann: Here is the code:\n    x = 1\n    y = 2\n2026-11-06 18:01:00 | Ben: ok\n2026-11-06 18:02:00 | Ann: thanks\n")
    assert p.format == "dated" and p.messages[0]["text"] == "Here is the code:\n    x = 1\n    y = 2"


def test_the_words_that_were_cut_off_in_front_of_the_first_date_are_said():
    p = read("add timestamp to this: " + DAY)
    assert p.format == "dated" and any(SAID in w for w in p.warnings)
    assert not any(SAID in w for w in read(DAY).warnings)


def test_a_long_sentence_with_a_dated_message_inside_it_is_not_turned_into_a_message():
    sentence = "Notes of the call, where someone said afterwards, as far as I remember it was this: 2026-11-06 18:00:00 | Ann: hi Bob there"
    p = read("Some notes.\n" + sentence + "\n" + DAY)          # (on the last line of a preface only a short lead-in is cut)
    assert len(p.messages) == 5 and people(p) == THREE


@pytest.mark.parametrize("lead", ["    ", "- ", "> "])
def test_a_chat_of_short_calls_is_read_when_every_line_has_a_mark(lead):
    """Game calls ("pull", "go", "ok") do not talk like a conversation, but three people who write several times each are a chat."""
    words = ["pull", "go", "ok", "wipe", "gg", "nt", "brb", "rez", "heal", "tank up"]
    terse = "".join(f"2026-11-07 20:0{i % 10}:12 | {['Kaz', 'Mira', 'Drex'][i % 3]}: {words[i]}\n" for i in range(10))
    p = read("".join(lead + l + "\n" for l in terse.splitlines()))
    assert p.format == "dated" and len(p.messages) == 10 and people(p) == {"Kaz": 4, "Mira": 3, "Drex": 3}


# ---- the findings of the third review round: a reading that works is never replaced, and lists of events are not chats -------------------------------------------------------------------------------------

QUOTING_CHAT = ("Ann: look what he wrote\n{m}2026-11-06 18:00:00 | Dan: I will not come\nBen: that is rude\nAnn: I know\nBen: let us talk to him\nAnn: tomorrow\nBen: fine\nAnn: here is another one\n{m}2026-11-06 18:05:00 | Eve: me neither\nBen: ok\nAnn: thanks\n")


@pytest.mark.parametrize("mark", ["> ", "- ", "1. ", "  ", "\t"])
def test_a_name_text_chat_that_quotes_dated_lines_far_apart_is_still_that_chat(mark):
    """Two quoted dated lines with several lines of the chat between them: the lines of the chat are not "the lines that go on with a message", and the reading that already works is not replaced."""
    p = read(QUOTING_CHAT.format(m=mark))
    assert p.format == "plain" and people(p) == {"Ann": 5, "Ben": 4} and len(p.messages) == 9


def test_a_chat_with_the_time_first_that_quotes_dated_lines_is_still_that_chat():
    p = read("[14:05] Ann: look\n> 2026-11-06 18:00:00 | Dan: no\n[14:06] Ben: ok\n[14:07] Ann: yes\n[14:08] Ben: fine\n> 2026-11-06 18:05:00 | Eve: me neither\n[14:09] Ann: bye\n")
    assert people(p) == {"Ann": 3, "Ben": 2}


@pytest.mark.parametrize("name,text", [
    ("a calendar", "\n".join(f"2026-11-06 1{i}:00 Meeting: review of part {i}" for i in range(8))),
    ("a list of tickets", "\n".join(f"2026-11-06 1{i}:00 Ticket 10{i}: printer on floor {i} is out" for i in range(8))),
])
def test_lines_with_a_date_a_time_and_a_title_without_marks_are_not_people(name, text, monkeypatch):
    with pytest.raises(parsing.Unreadable):
        read(text)
    monkeypatch.delenv("PTB_STRICT_FILES", raising=False)
    assert read(text).format == "plain", name


@pytest.mark.parametrize("text", [
    "\n".join(f"2026-11-06 1{i}:00:00 a1b2c{i}: fix the typo in the readme {i}" for i in range(8)),
    "\n".join(f"2026-11-06 1{i}:00:00 nginx: GET /page{i} 200" for i in range(8)),
])
def test_a_git_log_or_a_log_of_one_service_is_read_with_the_note_that_the_names_may_be_headings(text):
    p = read(text)
    assert any("Some names may be headings, not people" in w for w in p.warnings)


def test_a_real_chat_does_not_get_the_note_about_headings():
    for text in (DAY, "".join(f"2026-11-07 20:0{i % 10}:12 | {['Kaz', 'Mira', 'Drex'][i % 3]}: {w}\n" for i, w in enumerate(["pull", "go", "ok", "wipe", "gg", "nt", "brb", "rez", "heal", "tank up"]))):
        assert not any("headings" in w for w in read(text).warnings)


def test_names_with_a_sign_or_stars_in_a_whatsapp_or_bracketed_chat_are_kept_as_written():
    assert people(read("[15/03/2024, 14:05:33] \u2764\ufe0f Ann: hi there\n[15/03/2024, 14:06:33] \u2764\ufe0f Ben: hello\n[15/03/2024, 14:07:33] \u2764\ufe0f Ann: ok then\n[15/03/2024, 14:08:33] \u2764\ufe0f Ben: bye\n")) == {"\u2764\ufe0f Ann": 2, "\u2764\ufe0f Ben": 2}
    assert people(read("15/03/2024, 14:05 - **Ann**: hi there\n15/03/2024, 14:06 - **Ben**: hello\n15/03/2024, 14:07 - **Ann**: ok then\n15/03/2024, 14:08 - **Ben**: bye\n")) == {"**Ann**": 2, "**Ben**": 2}


def test_a_message_that_ends_with_a_code_block_keeps_its_closing_fence():
    p = read("15/03/2024, 14:05 - Ann: hi there\n15/03/2024, 14:06 - Ben: hello\n15/03/2024, 14:07 - Ann: here is code\n```python\nx = 1\n```\n")
    assert p.messages[-1]["text"] == "here is code\n```python\nx = 1\n```"


def test_blanks_in_front_of_the_first_line_only_do_not_take_the_marks_off_the_other_lines():
    p = read("  15/03/2024, 14:05 - Ann: hi there\n15/03/2024, 14:06 - Ben: he wrote\n> 15/03/2024, 13:00 - Dan: no way\n15/03/2024, 14:07 - Ann: ok then\n15/03/2024, 14:08 - Ben: bye\n")
    assert people(p) == {"Ann": 2, "Ben": 2} and p.messages[1]["text"] == "he wrote\n> 15/03/2024, 13:00 - Dan: no way"


def test_a_bracketed_chat_whose_first_line_has_blanks_in_front_keeps_its_first_message():
    p = read("  [15/03/2024, 14:05:33] Ann: hi there\n[15/03/2024, 14:06:33] Ben: hello\n[15/03/2024, 14:07:33] Ann: ok then\n[15/03/2024, 14:08:33] Ben: bye\n")
    assert len(p.messages) == 4 and people(p) == {"Ann": 2, "Ben": 2}


def test_the_closing_quote_of_a_whole_text_in_quotes_is_not_part_of_the_last_message():
    p = read('"' + DAY.strip() + '"')
    assert p.messages[-1]["text"] == "Fine." and p.messages[0]["text"] == "Can you send the draft by Wednesday?"
