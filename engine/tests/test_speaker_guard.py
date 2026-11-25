"""The second line of defence in the chat reader: only a plausible name can be a speaker, a line that starts with an implausible "name:" is never a new speaker, and a file in which fewer than 60 percent of the
lines belong to plausible speakers is not a chat. The real formats must keep reading exactly as before."""
import json, random
import pytest
import filefixtures as F
from ptb_app import file_messages as M, parsing
from ptb_app.parsing import Unreadable, parse, plausible_speaker

GARBAGE_NAME = "PYh“¥Ä�Þ" + "OýŠ"          # the kind of "name" the old reader made out of the bytes of a picture


def who_text(p): return [(m["who"], m["text"]) for m in p.messages]


def chat(n: int = 40) -> str:
    return "".join(f"Sam: message {i} from Sam about the plan\nAlex: reply {i} from Alex about the plan\n" for i in range(n))


# ---- what a name is ------------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["Sam", "Maya Stone", "Anne-Marie", "O'Brien", "O’Brien", "José", "Мария", "李雷", "Dr. Lee", "Mum ❤️", "~ Maria", "Sam (work)", "Anna & Tom", "user_123", "J. R. R. Tolkien",
                                  "Team A/B", "Sam – Acme", "\U0001f642 Sam", "Sam 2", "Ünal", "mum", "me", "Brian Smith", "Sam Jones the Third", "Åsa", "x" * 40])
def test_these_are_names(name):
    assert plausible_speaker(name)


@pytest.mark.parametrize("name,why", [("", "empty"), ("   ", "spaces"), ("12:30", "a time"), ("+44 7700 900123", "a phone number"), ("---", "no letters"), ("123", "digits"), ("http", "the start of a link"), ("ftp", "the start of a link"),
                                      (GARBAGE_NAME, "garbage"), ("a b c d e f", "six words"), ("x" * 41, "forty-one characters"), ("Sam\tJones", "a tab"), ("Sam\x00", "a NUL"), ("Sam\x1b[0m", "an escape"),
                                      ("Sam�", "U+FFFD"), ("Cost ¥5", "a currency sign"), ("§§§", "signs"), ("Ab¦", "a broken bar"), ("\U0001f602\U0001f602", "only emoji"), ("Sam", "private use"),
                                      ("Sam\ud800", "a lone surrogate"), ("Sam°", "a degree sign"), ("Sam Jones", "a line break")])
def test_these_are_not_names(name, why):
    assert not plausible_speaker(name), why


def test_a_name_is_at_most_two_percent_odd_symbols_which_for_a_name_means_none():
    assert plausible_speaker("a" * 39 + ".") and not plausible_speaker("a" * 39 + "§")


# ---- the real formats read exactly as they did --------------------------------------------------------------------------------------------------------------------------------------------

def test_whatsapp_slack_plain_csv_and_json_still_read():
    p = parse("13/03/2024, 14:05 - Ann: Hello there\nsecond line of Ann\n13/03/2024, 14:09 - Bob: Hi Ann\n".encode(), "c.txt")
    assert p.format == "whatsapp" and who_text(p) == [("Ann", "Hello there\nsecond line of Ann"), ("Bob", "Hi Ann")]
    p = parse(b"[2024-03-11 09:02] Dana: Morning\ncontinued\n[2024-03-11 09:05] Marcus: Hi Dana: how are you?\n", "c.txt")
    assert p.format == "bracketed" and who_text(p) == [("Dana", "Morning\ncontinued"), ("Marcus", "Hi Dana: how are you?")]
    p = parse(b"Sam: Can you cover Saturday?\nAlex: No, sorry.\nSam: Come on.\nAlex: No.\n", "c.txt")
    assert p.format == "plain" and [m["who"] for m in p.messages] == ["Sam", "Alex", "Sam", "Alex"]
    p = parse(F.csv_chat(), "c.csv"); assert p.format == "csv" and who_text(p)[0] == ("Ann", "Can we meet on Friday?")
    p = parse(json.dumps([{"speaker": "Ann", "text": "one"}, {"sender": "Bob", "message": "two"}]).encode(), "c.json"); assert p.format == "json" and who_text(p) == [("Ann", "one"), ("Bob", "two")]


def test_names_with_emoji_accents_a_tilde_and_apostrophes_are_speakers():
    wa = ("12/03/2024, 14:05 - Mum ❤️: Hello there\n12/03/2024, 14:06 - ~ Maria: Hi\n12/03/2024, 14:09 - Mum ❤️: Can we meet?\n12/03/2024, 14:15 - ~ Maria: Not now\n"
          "12/03/2024, 14:16 - Zoë O’Brien: Hello all\n")
    p = parse(wa.encode(), "c.txt")
    assert p.format == "whatsapp" and [m["who"] for m in p.messages] == ["Mum ❤️", "~ Maria", "Mum ❤️", "~ Maria", "Zoë O’Brien"]
    plain = "José \U0001f642: hola\nZoë O'Brien: hello\nJosé \U0001f642: que tal\nZoë O'Brien: fine\n"
    assert [m["who"] for m in parse(plain.encode(), "c.txt").messages] == ["José \U0001f642", "Zoë O'Brien", "José \U0001f642", "Zoë O'Brien"]


def test_a_line_break_character_in_a_message_is_a_new_line():
    assert who_text(parse("Sam: first second\nAlex: third\n".encode(), "c.txt")) == [("Sam", "first\nsecond"), ("Alex", "third")]


# ---- implausible names are never speakers --------------------------------------------------------------------------------------------------------------------------------------------

def test_a_line_that_starts_with_a_garbage_name_is_not_a_new_speaker():
    p = parse((chat() + f"{GARBAGE_NAME}: some junk here\nAlex: ok\n").encode(), "c.txt")
    assert {m["who"] for m in p.messages} == {"Sam", "Alex"} and len(p.messages) == 81
    junk = [m for m in p.messages if "some junk here" in m["text"]]; assert len(junk) == 1 and junk[0]["who"] == "Alex"           # it stays part of the message before it
    q = parse((chat() + "".join(f"{GARBAGE_NAME}{i}: junk line {i}\n" for i in range(5))).encode(), "c.txt")
    assert {m["who"] for m in q.messages} == {"Sam", "Alex"}


def test_a_whatsapp_line_with_a_garbage_name_is_never_a_message_and_is_said():
    wa = f"12/03/2024, 14:05 - Ann: Hello there\n12/03/2024, 14:06 - §¦°: Hi\n12/03/2024, 14:09 - Ann: Can we meet?\n12/03/2024, 14:15 - Bob: Not now\n"
    p = parse(wa.encode(), "c.txt"); assert [m["who"] for m in p.messages] == ["Ann", "Ann", "Bob"] and p.ignored == 0          # not a "media or system line": it is counted on its own, with its name
    assert '1 line from "§¦°" was left out. We could not read that as a name.' in p.warnings


def test_a_file_where_every_name_is_garbage_is_not_a_chat():
    text = "".join(f"{GARBAGE_NAME}{i % 3}: line {i} of the junk\n" for i in range(30))
    with pytest.raises(Unreadable) as e: parse(text.encode(), "c.txt")
    assert str(e.value) in (M.NOT_A_CHAT, M.NOT_A_TEXT_FILE) and "junk" not in str(e.value)          # garbage may be caught as a non-text file first or as a non-chat: either way no people are made of it


def test_a_column_of_garbage_names_in_a_csv_or_json_file_is_not_a_chat():
    rows = "\n".join(f"{GARBAGE_NAME}{i},hello {i}" for i in range(10))
    with pytest.raises(Unreadable): parse(("Sender,Message\n" + rows + "\n").encode(), "c.csv")
    with pytest.raises(Unreadable): parse(json.dumps([{"sender": f"{GARBAGE_NAME}{i}", "text": "hi"} for i in range(10)]).encode(), "c.json")
    p = parse(("Sender,Message\n" + rows + "\nAnn,real one\nBob,real two\n" + "\n".join(f"Ann,more {i}\nBob,more {i}" for i in range(30)) + "\n").encode(), "c.csv")
    assert {m["who"] for m in p.messages} == {"Ann", "Bob"}                                                     # a few bad rows in a good file are dropped
    q = parse(json.dumps([{"sender": "ann@example.com", "text": "hi"}, {"sender": "U01ABC", "text": "yo"}, {"sender": "+14155550100", "text": "hey"}]).encode(), "c.json")
    assert [m["who"] for m in q.messages] == ["ann@example.com", "U01ABC", "+14155550100"]                      # ids, emails and numbers named in a column are fine


# ---- how much of the file is the chat ------------------------------------------------------------------------------------------------------------------------------------------------

PROSE = [f"This is a long sentence number {i} in a paragraph about something else, and it goes on for a while." for i in range(30)]


def test_fewer_than_60_percent_of_the_lines_in_the_chat_means_it_is_not_a_chat():
    for text in ("\n".join(PROSE) + "\nSam: hi\nAlex: hello\n", "\n".join(PROSE) + "\nNote: first note\nNote: second note\n"):
        with pytest.raises(Unreadable) as e: parse(text.encode(), "c.txt")
        assert str(e.value) == M.NOT_A_CHAT
    ok = parse(("Here is the chat:\nSam: hi\nAlex: hello\nSam: ok\n").encode(), "c.txt"); assert len(ok.messages) == 3                  # a short lead-in line is fine
    ok = parse(("Sam: hi\nAlex: hello\n" + "\n".join(PROSE[:5]) + "\n").encode(), "c.txt"); assert len(ok.messages) == 2                   # so is a long message that goes on over many lines
    wa = "\n".join(PROSE) + "\n12/03/2024, 14:05 - Ann: Hello\n12/03/2024, 14:06 - Bob: Hi\n"
    with pytest.raises(Unreadable): parse(wa.encode(), "c.txt")


def test_long_messages_over_many_lines_count_as_part_of_the_chat():
    wa = "".join(f"12/03/2024, 14:{i:02d} - {'Ann' if i % 2 else 'Bob'}: first line {i}\n" + "".join(f"more of message {i}, line {k}\n" for k in range(6)) for i in range(20))
    p = parse(wa.encode(), "c.txt"); assert p.format == "whatsapp" and len(p.messages) == 20 and p.messages[0]["text"].count("\n") == 6


def test_prose_with_a_colon_in_many_lines_is_not_a_chat():
    text = "\n".join(f"The reason for decision number {i} is simple: we did the work and it was fine." for i in range(30)) + "\n"
    with pytest.raises(Unreadable): parse(text.encode(), "c.txt")
    mostly = "\n".join(PROSE) + "\nNote: one\nNote: two\nThe plan for the third of March is as follows: we agreed to meet again.\n"
    with pytest.raises(Unreadable): parse(mostly.encode(), "c.txt")


# ---- a name on its own line, then that person's lines ---------------------------------------------------------------------------------------------------------------------------------

def test_a_name_on_its_own_line_followed_by_message_lines():
    p = parse(b"Sam:\nhello\nhow are you\nAlex:\nfine\nthanks\nSam:\nok\n", "c.txt")
    assert p.format == "headers" and who_text(p) == [("Sam", "hello"), ("Sam", "how are you"), ("Alex", "fine"), ("Alex", "thanks"), ("Sam", "ok")]
    assert who_text(parse(b"Sam:\nhi\nAlex:\nhello\n", "c.txt")) == [("Sam", "hi"), ("Alex", "hello")]                  # a very short chat: every name counts
    assert who_text(parse(b"Sam: \nhi\n\nAlex:   \n\nhello\n", "c.txt")) == [("Sam", "hi"), ("Alex", "hello")]           # spaces after the colon, empty lines


def test_a_line_that_only_ends_with_a_colon_is_a_name_only_when_that_name_comes_often():
    blocks = "".join(f"Sam:\nline {i} of Sam\nAlex:\nline {i} of Alex\n" for i in range(30))
    text = blocks + "Alex:\nHere is the list:\nitem one\nitem two\nSam:\nok\nSam:\nHere is the list:\nitem three\n"       # "Here is the list:" is in the file twice, Sam and Alex 31 times
    p = parse(text.encode(), "c.txt"); assert p.format == "headers" and {m["who"] for m in p.messages} == {"Sam", "Alex"}
    assert any(m["text"] == "Here is the list:" for m in p.messages) and len(p.messages) == 60 + 6
    indented = "".join(f"Sam:\n\tline {i} of Sam\n\tNotes:\nAlex:\n\tline {i} of Alex\n\tNotes:\n" for i in range(5))                  # an indented line is never a name
    assert {m["who"] for m in parse(indented.encode(), "c.txt").messages} == {"Sam", "Alex"}


def test_name_lines_are_used_only_when_they_are_more_than_name_text_lines():
    text = "Sam: hi\nAlex: hello\nSam:\nSam: yes\nAlex: no\nAlex:\n"
    p = parse(text.encode(), "c.txt"); assert p.format == "plain" and len(p.messages) == 4


def test_a_chat_pasted_twice_with_a_pasted_article_reads_the_same_from_word_and_from_name_text_lines():
    """The same job as turning a messenger chat saved in Word into `Name: text` lines: both give the same messages, and the same copy is dropped, and the article is one message."""
    who = ["Anna Lindqvist", "Ben Okafor"]
    blocks = [(who[i % 2], [f"Message {i}.{k} about the plan for the {i + 3}th of the month, please read it" for k in range(1 + i % 3)]) for i in range(40)]
    blocks.insert(10, (who[0], [f"Energy policy needs clear plans and open budgets, point number {k}, as the report says" for k in range(24)]))
    twice = blocks + blocks
    p = parse(F.docx_headers(twice), "brian.docx")
    lines = "".join(f"{w}: {m}\n" for w, ms in twice for m in ms)
    q = parse(lines.encode(), "brian.txt")
    assert p.format == "headers" and q.format == "plain" and who_text(p) == who_text(q) and p.repeated == q.repeated > 0 and p.pasted_blocks == q.pasted_blocks == 1
    assert {m["who"] for m in p.messages} == set(who) and len(p.messages) == len(q.messages)
    assert [m.get("pasted") for m in p.messages] == [m.get("pasted") for m in q.messages]


# ---- whatever comes in, nobody with a garbage name comes out ---------------------------------------------------------------------------------------------------------------------------------------

def noise_text(rnd: random.Random, n: int) -> str:
    alphabet = [chr(c) for c in list(range(0x20, 0x7f)) + list(range(0xa0, 0x180)) + [0xfffd, 0x2026, 0x201c, 0x1f600, 0x4e2d, 0xe001, 0x80, 0x1b]]
    return "".join(rnd.choice(alphabet + [": ", ": ", ": ", "\n", "\n", " "]) for _ in range(n))


@pytest.mark.parametrize("seed", range(30))
def test_noise_never_comes_back_as_a_chat_of_odd_people(seed):
    rnd = random.Random(seed); text = noise_text(rnd, rnd.choice([200, 2000, 20000]))
    for raw in (text.encode("utf-8"), text.encode("utf-16"), text.encode("cp1252", "replace"), rnd.randbytes(rnd.choice([100, 3000, 30000])), F.garbage(rnd.choice([500, 5000]), seed=seed)):
        for name in ("x.txt", "x.csv", "x.pdf"):
            try: p = parse(raw, name)
            except Unreadable: continue
            assert p.messages and all(plausible_speaker(m["who"]) for m in p.messages), (seed, name)


@pytest.mark.parametrize("seed", range(8))
def test_noise_through_the_api_is_a_plain_422_or_a_chat_of_real_looking_names(client, seed):
    rnd = random.Random(1000 + seed)
    for raw in (noise_text(rnd, 3000).encode(), F.garbage(8000, seed=seed)):
        r = client.post("/api/upload", files={"file": ("Ewa and Ting.csv.pdf", raw, "application/pdf")})
        assert r.status_code == 422 or all(plausible_speaker(p["name"]) for p in r.json()["participants"])
        if r.status_code == 422: assert set(r.json()) == {"code", "message"} and r.json()["code"] in ("unreadable", "not_a_text_file")
