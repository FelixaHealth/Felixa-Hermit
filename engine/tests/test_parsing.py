import csv, io, json
import pytest
from ptb_app import parsing
from ptb_app.parsing import Unreadable, parse


def who_text(p): return [(m["who"], m["text"]) for m in p.messages]


def test_whatsapp_day_first_and_multiline_and_system_lines():
    raw = ("‎12/03/2024, 14:05 - Messages and calls are end-to-end encrypted. No one outside of this chat can read them.\n"
           "13/03/2024, 14:05 - Ann: Hello there\nsecond line of Ann\n"
           "13/03/2024, 14:07 - Bob: <Media omitted>\n"
           "13/03/2024, 14:09 - Bob: Hi Ann\n").encode()
    p = parse(raw, "chat.txt")
    assert p.format == "whatsapp"
    assert who_text(p) == [("Ann", "Hello there\nsecond line of Ann"), ("Bob", "Hi Ann")]
    assert p.messages[0]["t"] is not None and p.messages[1]["t"] - p.messages[0]["t"] == 240


def test_whatsapp_brackets_us_dates_and_ampm():
    raw = ("[3/14/24, 2:05:33 PM] Ann: first\n[3/14/24, 2:06:00 PM] Bob: second\n").encode()
    p = parse(raw)
    assert p.format == "whatsapp" and who_text(p) == [("Ann", "first"), ("Bob", "second")]
    from datetime import datetime, timezone
    assert datetime.fromtimestamp(p.messages[0]["t"], timezone.utc).strftime("%Y-%m-%d %H:%M:%S") == "2024-03-14 14:05:33"


def test_bracketed_slack_teams_style_iso():
    raw = b"[2024-03-11 09:02] Dana: Morning\ncontinued\n[2024-03-11 09:05] Marcus: Hi Dana: how are you?\n"
    p = parse(raw)
    assert p.format == "bracketed"
    assert who_text(p) == [("Dana", "Morning\ncontinued"), ("Marcus", "Hi Dana: how are you?")]
    assert p.messages[1]["t"] - p.messages[0]["t"] == 180


def test_bracketed_day_month_with_seconds():
    p = parse(b"[12/03/2024 14:05:33] Ann: a\n[12/03/2024 14:06:33] Bob: b\n")
    assert p.format == "bracketed" and p.messages[1]["t"] - p.messages[0]["t"] == 60


def test_plain_name_lines_no_times():
    p = parse(b"Sam: Can you cover Saturday?\nAlex: No, sorry.\nSam: Come on.\nAlex: No.\nNote: this is a continuation line\n")
    assert p.format == "plain"
    assert [m["who"] for m in p.messages] == ["Sam", "Alex", "Sam", "Alex"]
    assert p.messages[3]["text"].endswith("continuation line")
    assert any("no times" in w for w in p.warnings)
    assert all(m["t"] is None for m in p.messages)


def test_single_speaker_warns():
    p = parse(b"Sam: one\nSam: two\n")
    assert any("one speaker" in w.lower() for w in p.warnings)


def test_csv_columns_and_separate_date_time():
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["Sender", "Message", "Date", "Time"]); w.writerow(["Ann", "hi, there", "2024-03-01", "10:00"]); w.writerow(["Bob", "hello", "2024-03-01", "10:05"]); w.writerow(["", "skipped", "", ""])
    p = parse(buf.getvalue().encode(), "x.csv")
    assert p.format == "csv" and who_text(p) == [("Ann", "hi, there"), ("Bob", "hello")]
    assert p.messages[1]["t"] - p.messages[0]["t"] == 300


def test_csv_semicolon_and_timestamp_epoch():
    p = parse(b"author;body;timestamp\nAnn;one;1700000000\nBob;two;1700000060000\n", "x.csv")
    assert p.format == "csv" and p.messages[1]["t"] - p.messages[0]["t"] == 60


def test_json_list_and_wrapped():
    data = [{"speaker": "Ann", "text": "one", "time": "2024-03-01T10:00:00Z"}, {"sender": "Bob", "message": "two", "timestamp": 1709287500}]
    p = parse(json.dumps(data).encode(), "x.json")
    assert p.format == "json" and who_text(p) == [("Ann", "one"), ("Bob", "two")] and p.messages[0]["t"] is not None
    p2 = parse(json.dumps({"messages": [{"author": "Ann", "text": "x"}, {"author": "Bob", "text": "y"}]}).encode())
    assert len(p2.messages) == 2 and p2.messages[0]["t"] is None


def test_json_without_messages_is_unreadable():
    with pytest.raises(Unreadable): parse(b'{"foo": 1}')
    with pytest.raises(Unreadable): parse(b'[{"a": 1}]')


def test_email_style():
    raw = ("From: Ann Smith <ann@example.com>\nDate: Tue, 12 Mar 2024 10:00:00 +0000\nSubject: Plan\n\nCan we meet?\n\nOn Mon, Bob wrote:\n> old stuff\n\n"
           "From: Bob <bob@example.com>\nDate: Tue, 12 Mar 2024 11:00:00 +0000\nSubject: Re: Plan\n\nYes, at noon.\n> quoted\n").encode()
    p = parse(raw)
    assert p.format == "email"
    assert who_text(p) == [("Ann Smith", "Can we meet?"), ("Bob", "Yes, at noon.")]
    assert p.messages[1]["t"] - p.messages[0]["t"] == 3600


@pytest.mark.parametrize("raw", [b"", b"   \n  ", b"just some words without any structure at all", b"\x00\x01\x02"])
def test_unreadable(raw):
    with pytest.raises(Unreadable): parse(raw)


def test_unreadable_message_has_no_content():
    try: parse(b"secret words secret words")
    except Unreadable as e: assert "secret" not in str(e)


def test_utf16_and_cp1252():
    p = parse("Ann: café\nBob: ok\n".encode("utf-16"))
    assert p.messages[0]["text"] == "café"
    p = parse("Ann: café\nBob: ok\n".encode("cp1252"))
    assert p.messages[0]["text"] == "café"


def test_message_cap_keeps_latest(monkeypatch):
    monkeypatch.setattr(parsing.config, "MAX_MESSAGES", 5)
    raw = "\n".join(f"{'AB'[i % 2]}: m{i}" for i in range(12)).encode()
    p = parse(raw)
    assert len(p.messages) == 5 and p.messages[-1]["text"] == "m11" and any("latest" in w for w in p.warnings)


# ---- phone-company notices, articles pasted line by line, a chat pasted twice ---------------------------------------------------------------------------------------------------------

def test_phone_company_voicemail_notices_are_system_lines():
    raw = ("Ann: Can you call me tonight?\nAnn: You've received a voicemail via MMS – a complimentary service from Bell. ( bell.ca/voicemailmms )\nBob: Sure, I will\n"
           "Ann: 1 new message waiting. Call 00021 to listen to it directly. Or press and hold 1 for voicemail.\nBob: Talk soon\n").encode()
    p = parse(raw, "c.txt")
    assert who_text(p) == [("Ann", "Can you call me tonight?"), ("Bob", "Sure, I will"), ("Bob", "Talk soon")] and p.ignored == 2


def article_lines(n, who="Sam"):
    return [f"{who}: Energy policy needs clear plans, step {i}." for i in range(n)]        # about 42 characters a line: too short for the old 60-character rule


def test_an_article_pasted_one_sentence_per_line_is_one_pasted_message():
    text = "\n".join(["Sam: What do you think of this one?"] + article_lines(30) + ["Alex: Interesting, thanks", "Sam: Can we talk tonight?", "Alex: Sure"]) + "\n"
    p = parse(text.encode(), "c.txt")
    assert p.pasted_blocks == 1 and len(p.messages) == 5 and p.messages[1].get("pasted") is True and p.messages[1]["text"].count("step") == 30
    assert [m["who"] for m in p.messages] == ["Sam", "Sam", "Alex", "Sam", "Alex"] and any("long pasted text was kept as one message" in w for w in p.warnings)


def test_the_pasted_text_warning_reads_well_for_one_and_for_many():
    one = "\n".join(["Sam: Look at this"] + article_lines(30) + ["Alex: Interesting, thanks"]) + "\n"
    w = " ".join(parse(one.encode(), "c.txt").warnings); assert "1 long pasted text was kept as one message. It is not read for patterns." in w and "each" not in w
    other = [f"Sam: Housing plans need fair rules and open budgets, point {i}." for i in range(30)]                                  # different words, or the second one would count as the chat pasted twice
    two = "\n".join(["Sam: Look at this"] + article_lines(30) + ["Alex: Interesting, thanks", "Sam: And this one"] + other + ["Alex: Thanks again"]) + "\n"
    p = parse(two.encode(), "c.txt"); w = " ".join(p.warnings)
    assert p.pasted_blocks == 2 and "2 long pasted texts were each kept as one message. They are not read for patterns." in w


def test_long_run_rule_near_misses():
    nineteen = "\n".join(article_lines(19) + ["Alex: ok"]) + "\n"; assert parse(nineteen.encode(), "c.txt").pasted_blocks == 0                         # one line short
    chatter = "\n".join([f"Sam: ok then {i}" for i in range(40)] + ["Alex: hi"]) + "\n"; assert parse(chatter.encode(), "c.txt").pasted_blocks == 0       # many short lines are typing in pieces
    talk = "\n".join(sum(([f"Sam: Energy policy needs clear plans, step {i}.", "Alex: mm"] for i in range(25)), [])) + "\n"; assert parse(talk.encode(), "c.txt").pasted_blocks == 0


def dialogue(n=30):
    who = ("Sam", "Alex")
    return [(who[i % 2], f"Message number {i} about our plan for the {i + 3}th of the month, please read it") for i in range(n)]


def as_text(rows): return "\n".join(f"{w}: {t}" for w, t in rows) + "\n"


def test_the_same_part_of_a_chat_twice_is_read_once():
    rows = dialogue(30)
    p = parse(as_text([("Sam", "A first line that only the file start has")] + rows + [("Alex", "A short seam line before the copy")] + rows).encode(), "c.txt")
    assert p.repeated == 30 and len(p.messages) == 32 and p.messages[-1]["text"].startswith("A short seam")           # the first copy and the seam stay, so numbers do not move
    assert who_text(p)[1:31] == rows and any("in the file twice" in w for w in p.warnings)
    q = parse(as_text(rows + rows).encode(), "c.txt"); assert q.repeated == 30 and who_text(q) == rows


def test_repeated_copy_near_misses():
    rows = dialogue(40)
    assert parse(as_text(rows).encode(), "c.txt").repeated == 0
    changed = [(w, t if i % 3 else t.replace("Message", "Reply")) for i, (w, t) in enumerate(rows)]
    assert parse(as_text(rows + changed).encode(), "c.txt").repeated == 0                                              # a copy with a third of it changed is a different stretch
    short = [("Sam", "ok"), ("Alex", "yes")] * 40
    assert parse(as_text(short).encode(), "c.txt").repeated == 0                                                       # short replies repeat all the time
    assert parse(as_text(dialogue(12) + dialogue(12)).encode(), "c.txt").repeated == 0                                  # too short to be sure
