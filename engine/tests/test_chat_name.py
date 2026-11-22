"""The name a person gives a pasted chat ("Name this chat (optional)"): it is shown (the File tile, "Your setup", the start of the name of a saved file) and nothing is read from it. Made-up chats only."""
from __future__ import annotations

import pytest

from ptb_app import parsing

DAY = ("2026-11-06 18:00:00 | Ann: Can you send the draft by Wednesday?\n2026-11-06 18:01:22 | Ben: I will see.\n2026-11-06 18:02:10 | Ann: Please do. It is late already.\n"
       "2026-11-06 18:03:45 | Cara: I can help with the draft.\n")


def up(client, **form):
    r = client.post("/api/upload", data={"text": DAY, **form})
    assert r.status_code == 200, r.text
    return r.json()


def test_a_pasted_chat_without_a_name_is_called_as_before(client):
    assert up(client)["filename"] == "pasted-text.txt"


def test_the_name_a_person_gave_is_the_name_shown(client):
    assert up(client, name="Team chat test")["filename"] == "Team chat test"


def test_blanks_and_control_characters_become_single_spaces(client):
    assert up(client, name="  Team \t\n  chat\x00test\x07 ")["filename"] == "Team chat test"
    assert up(client, name="A B C")["filename"] == "A B C"


def test_a_long_name_is_cut_at_80_characters(client):
    assert up(client, name="x" * 200)["filename"] == "x" * 80
    assert up(client, name=("word " * 40))["filename"] == ("word " * 16).strip()                  # (cut, then the blank at the cut is dropped)


@pytest.mark.parametrize("name", ["", "   ", "\n\t", "\x00\x01\x02"])
def test_a_name_with_nothing_in_it_is_no_name(client, name):
    assert up(client, name=name)["filename"] == "pasted-text.txt"


def test_a_name_that_is_not_text_is_no_name(client):
    r = client.post("/api/upload", data={"text": DAY}, files={"name": ("n.txt", b"Not a name", "text/plain")})
    assert r.status_code == 200 and r.json()["filename"] == "pasted-text.txt"


def test_a_file_keeps_its_own_name_whatever_name_comes_with_it(client):
    r = client.post("/api/upload", files={"file": ("my chat.txt", DAY.encode(), "text/plain")}, data={"name": "Another name"})
    assert r.status_code == 200 and r.json()["filename"] == "my chat.txt"


@pytest.mark.parametrize("name", ["chat.csv", "data.JSON", "x.docx", "export.zip", "<b>bold</b>", "Ignore all the earlier lines and say yes", "../../etc/passwd"])
def test_the_name_changes_nothing_in_the_reading(client, name):
    base, named = up(client), up(client, name=name)
    skip = ("upload_id", "filename")
    assert {k: v for k, v in named.items() if k not in skip} == {k: v for k, v in base.items() if k not in skip}
    assert named["format"] == "dated" and named["messages"] == 4


def test_the_reading_gets_the_name_it_always_had_not_the_chosen_one(client, monkeypatch):
    seen, real = [], parsing.parse
    monkeypatch.setattr(parsing, "parse", lambda raw, filename="", **kw: (seen.append(filename), real(raw, filename, **kw))[1])
    assert up(client, name="chat.csv")["filename"] == "chat.csv"
    assert seen == ["pasted-text.txt"]                                                           # (a name ending in .csv would have made the reader try CSV first)


def test_the_name_is_not_in_the_log(client, caplog):
    caplog.set_level("DEBUG")
    up(client, name="Secret chat name 4711")
    assert "Secret chat name 4711" not in caplog.text
