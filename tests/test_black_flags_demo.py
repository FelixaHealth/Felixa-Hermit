"""The "Black flags demo": a made-up chat of 50 lines (a date and a time, a name, the words; six people A to E and M over three days, 2026-11-06, 2026-11-08 and 2026-11-10) of a closed group with pressure, isolation, secrecy and
threats, supplied by the owner for trying the black flags. One click on the Upload step loads it (POST /api/demo?chat=black_flags). It is read by the reader of dated lines and shown under its own name."""
import re
from collections import Counter
from pathlib import Path

from conftest import wait_job
from ptb_app import parsing, pipeline

FILE = Path(__file__).resolve().parents[1] / "server" / "ptb_app" / "demo_black_flags_chat.txt"
TRACKS = ["conflict", "escalation", "empathy", "moral", "passive"]
PEOPLE = {"A": 19, "B": 8, "C": 7, "D": 7, "E": 7, "M": 2}
STAMP = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} \| [A-E M]: \S")


def test_the_data_file_holds_fifty_lines_in_three_day_blocks():
    text = FILE.read_text(encoding="utf-8")
    lines = [l for l in text.split("\n") if l.strip()]
    assert len(lines) == 50 and all(STAMP.match(l) for l in lines), [l for l in lines if not STAMP.match(l)]
    assert [l[:10] for l in lines] == sorted(l[:10] for l in lines)                                              # days only go forward
    assert sorted({l[:10] for l in lines}) == ["2026-11-06", "2026-11-08", "2026-11-10"]
    assert text.count("\n\n") == 2 and text.endswith(".\n")                                                       # a blank line between the three days, one newline at the end
    assert Counter(l[22] for l in lines) == PEOPLE


def test_the_demo_route_reads_fifty_messages_from_six_people_with_their_times(client):
    r = client.post("/api/demo?chat=black_flags"); assert r.status_code == 200, r.text
    j = r.json()
    assert j["filename"] == "Black flags demo" and j["format"] == "dated" and j["messages"] == 50 and not j["warnings"]
    assert {p["name"]: p["messages"] for p in j["participants"]} == PEOPLE
    assert j["has_times"] is True and j["first_at"] == "2026-11-06T18:00:00" and j["last_at"] == "2026-11-10T20:16:42"
    assert [m["who"] for m in j["preview"][:3]] == ["A", "B", "A"] and j["preview"][0]["at"] == "2026-11-06T18:00:00"


def test_the_demo_is_read_the_same_when_every_file_is_taken_in(client, monkeypatch):
    monkeypatch.delenv("PTB_STRICT_FILES", raising=False)
    j = client.post("/api/demo?chat=black_flags").json()
    assert j["format"] == "dated" and j["messages"] == 50 and len(j["participants"]) == 6


def test_the_other_demos_are_unchanged_and_an_unknown_name_gives_the_sample(client):
    assert client.post("/api/demo").json()["filename"] == "sample-workplace-chat.txt"
    assert client.post("/api/demo?chat=sentinel").json()["filename"] == "sentinel-cyber-group-demo-chat.csv"
    assert client.post("/api/demo?chat=nope").json()["filename"] == "sample-workplace-chat.txt"


def test_the_demo_holds_threats_that_the_hand_off_screen_sets_aside():
    """The hint under the button says that some messages are set aside: a message that says it will send private messages to a family is one of them."""
    msgs = parsing.parse(FILE.read_bytes(), "black-flags-demo.txt").messages
    held = [n for n, m in enumerate(msgs, 1) if pipeline.is_handoff(m["text"])]
    assert 28 in held and len(held) >= 1, held


def test_a_run_of_the_demo_with_the_word_rules_says_how_many_messages_it_read(client):
    up = client.post("/api/demo?chat=black_flags").json()["upload_id"]
    body = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": {"key": "rules"}, "context": {"key": "general", "areas": []}, "tracks": TRACKS}
    j = wait_job(client, client.post("/api/analyse", json=body).json()["job_id"]); assert j["state"] == "done"
    R = j["result"]
    assert R["summary"].get("messages_handoff", 0) >= 1
    E = R["escalation"]["summary"]
    assert E["messages"] == 50 and E["episodes"] == 3                                                            # three exchanges (one for each day, the days are more than four hours apart) made of the 50 messages
    assert [e["ns"][0] for e in R["escalation"]["episodes"]] == [1, 17, 35] and sum(len(e["ns"]) for e in R["escalation"]["episodes"]) == 50


def test_the_demo_text_is_read_as_fifty_messages_when_it_is_pasted_indented_or_with_words_in_front(client, monkeypatch):
    """The owner's complaint was "50 messages, not 3": a paste with blanks in front of every line was read as a comments section of 3 paragraphs, and words in front of the first date (the owner's own "add timestamp to this: ...") lost the first message."""
    text = FILE.read_text(encoding="utf-8")
    variants = ["\n".join("  " + l for l in text.split("\n")), "\n".join("\t" + l for l in text.split("\n")), "add timestamp to this: " + text, "add timestamp to this:\n" + text, "Here are 50 messages.\n\nadd timestamp to this: " + text, "\ufeff" + text, text.replace("\n", "\r\n")]
    for strict in (True, False):
        if not strict: monkeypatch.delenv("PTB_STRICT_FILES", raising=False)
        for v in variants:
            j = client.post("/api/upload", data={"text": v}).json()
            assert j["format"] == "dated" and j["messages"] == 50 and {p["name"]: p["messages"] for p in j["participants"]} == PEOPLE and j["has_times"], (strict, v[:40])


def test_the_demo_text_with_the_usual_copy_marks_is_read_as_fifty_messages(client):
    """A list from a word processor or an AI answer, a mail reply, numbered lines, a code box, a text in quotes: the people and the times are the same."""
    text = FILE.read_text(encoding="utf-8"); lines = text.split("\n")
    def marked(m): return "\n".join((m + l) if l.strip() else l for l in lines)
    n = iter(range(1, 100))
    variants = {"bullet": marked("- "), "dot": marked("\u2022 "), "star": marked("* "), "quote": marked("> "), "arrow": marked("\u2192 "),
                "numbers": "\n".join((f"{next(n)}. " + l) if l.strip() else l for l in lines), "code box": "```\n" + text + "```\n", "code box glued": "```" + text.strip() + "```",
                "in quotes": '"' + text.strip() + '"', "title": "Black flags chat\n\n" + text, "bold names": text.replace(" | A:", " | **A**:").replace(" | B:", " | **B**:").replace(" | C:", " | **C**:").replace(" | D:", " | **D**:").replace(" | E:", " | **E**:").replace(" | M:", " | **M**:")}
    for name, v in variants.items():
        j = client.post("/api/upload", data={"text": v}).json()
        assert j["format"] == "dated" and j["messages"] == 50 and {p["name"]: p["messages"] for p in j["participants"]} == PEOPLE and j["has_times"], name
