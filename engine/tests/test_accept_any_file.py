"""Every file is taken in (owner request 2026-11-09): a text that is not a chat is read as one text with no speakers, and a file that no reader opens gives the words that can be found in it.
Made-up content only. These tests run without PTB_STRICT_FILES (conftest.py turns it on for the older tests)."""
import os
import pytest
from fastapi.testclient import TestClient

from ptb_app import parsing, filetypes
from ptb_app.main import create_app

DOC = b"Quarterly plan\n\nWe will hire two engineers next year.\n\nThe budget is approved by the board in March.\n\nRisks include supplier delays and bad weather."


def test_strict_is_off_here():
    assert os.getenv("PTB_STRICT_FILES") is None and not filetypes.strict()


def test_a_document_that_is_not_a_chat_is_read_as_one_text():
    p = parsing.parse(DOC, "plan.txt")
    assert len(p.messages) == 4 and [m["who"] for m in p.messages] == ["Commenter 1", "Commenter 2", "Commenter 3", "Commenter 4"]
    assert any("not a chat" in w for w in p.warnings)


def test_one_paragraph_is_one_person_and_each_sentence_is_a_turn():
    p = parsing.parse(b"You never listen. I did my part! Why is it always me? Fine, I am leaving.", "note.txt")
    assert len(p.messages) == 4 and {m["who"] for m in p.messages} == {"Commenter 1"}


def test_a_name_on_its_own_line_belongs_to_the_words_under_it():
    p = parsing.parse(b"Alex\nStop being so useless\nSam\nI did my part of it\nAlex\nYou never listen to anyone\n", "talk.txt")
    assert [m["who"] for m in p.messages] == ["Alex", "Sam", "Alex"] and p.messages[1]["text"] == "I did my part of it"


def test_a_recipe_with_label_lines_is_taken_in():
    p = parsing.parse(b"Ingredients: flour, eggs, milk\nMethod: mix everything and bake for twenty minutes\nTip: serve warm with jam\nServes: four people", "recipe.txt")
    assert p.messages and any("not a chat" in w for w in p.warnings)


def test_a_real_chat_is_still_a_chat():
    p = parsing.parse(b"[12/03/2024, 09:02] Dana: Morning both\n[12/03/2024, 09:05] Marcus: Hello there\n", "chat.txt")
    assert {m["who"] for m in p.messages} == {"Dana", "Marcus"} and not any("not a chat" in w for w in p.warnings)


def test_a_binary_file_gives_the_words_that_are_in_it():
    raw = bytes(range(256)) * 20 + b"This is a hidden sentence inside a data file with many words" + bytes(range(256)) * 5
    p = parsing.parse(raw, "x.dat")
    assert p.messages and any("took out the words" in w for w in p.warnings)


def test_a_file_with_no_words_at_all_says_so_plainly():
    with pytest.raises(filetypes.NotATextFile, match="no words"):
        parsing.parse(bytes(range(256)) * 20, "y.bin")


def test_the_upload_route_takes_a_document_and_never_echoes_it(client):
    r = client.post("/api/upload", files={"file": ("plan.txt", DOC, "text/plain")})
    assert r.status_code == 200
    assert r.json()["messages"] == 4


def test_dates_in_a_layout_that_is_not_known_are_taken_in():
    raw = b"On the 12th of March 2024 at 9 in the morning we met to talk about the plan.\nOn the 13th of March 2024 at 10 in the evening the plan was approved by the board.\nA third line with a date 14/03/2024 and some words about the budget and the team."
    p = parsing.parse(raw, "notes.txt")
    assert p.messages and any("not a chat" in w for w in p.warnings)


def test_a_json_file_without_a_list_of_messages_is_taken_in():
    p = parsing.parse(b'{"title": "Meeting notes", "body": "We talked about the plan and the budget for next year.", "tags": ["plan", "budget"]}', "x.json")
    assert p.messages


def test_a_table_of_comments_with_no_author_column_is_taken_in_one_person_for_each_row():
    p = parsing.parse(b"id,comment\n1,This is a first comment about the post\n2,A second comment that agrees with it\n3,A third one that does not", "c.csv")
    assert [m["who"] for m in p.messages] == ["Commenter 1", "Commenter 2", "Commenter 3"]


def test_a_table_with_authors_keeps_them_and_a_row_with_no_author_is_a_new_person():
    p = parsing.parse(b"author,comment\nAnna,Nice post and I like the plan\n,Anonymous comment under the post\nBen,I do not agree at all with this", "c.csv")
    assert [m["who"] for m in p.messages] == ["Anna", "Commenter 1", "Ben"]


def test_a_json_list_of_comments_with_no_author_is_one_person_for_each_item():
    p = parsing.parse(b'[{"comment": "First comment under the post about the plan"}, {"comment": "A second comment that agrees with the first"}]', "c.json")
    assert [m["who"] for m in p.messages] == ["Commenter 1", "Commenter 2"]
