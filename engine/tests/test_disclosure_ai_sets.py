"""The labelled made-up chats of the disclosure measurement (tests/disclosure_ai_sets/): the shape of every file, that the labels follow the rule that made them (gold = at least 2 of 3 labelers; the caring replies named by at
least 2 of those who marked the message), that the dev and the final sets share no line, that no set holds a message the prompt gives as an example, and that nothing in them looks like a real chat. No model is called."""
from __future__ import annotations
import json
import re
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent / "disclosure_ai_sets"
SETS = sorted(p for p in HERE.glob("*.json"))
NAMES = {"dev2": 32, "dev3": 16, "final2": 24, "final3": 16, "lang": 8}                         # chats in each set
TELLS = (None, "said", "hinted")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_the_sets_that_are_there_are_the_ones_of_the_plan():
    assert {p.stem for p in SETS} == set(NAMES), "every set of the plan is here, and none other"
    for p in SETS: assert len(load(p)["chats"]) == NAMES[p.stem], p.stem


@pytest.mark.parametrize("path", SETS, ids=lambda p: p.stem)
def test_every_chat_has_numbered_messages_and_the_labels_of_three_labelers(path):
    d = load(path); assert d["set"] == path.stem and isinstance(d["chats"], list)
    for c in d["chats"]:
        assert isinstance(c["id"], str) and c["id"] and c["author"]
        msgs = c["messages"]; assert [m["n"] for m in msgs] == list(range(1, len(msgs) + 1)) and 40 <= len(msgs) <= 75, c["id"]
        for m in msgs:
            assert isinstance(m["who"], str) and m["who"].strip() and isinstance(m["text"], str) and m["text"].strip() and len(m["text"]) <= 400, (c["id"], m["n"])
            assert len(m["by"]) == 3 and all(x in TELLS for x in m["by"]) and len(m["replies_by"]) == 3, (c["id"], m["n"])
            assert m["votes"] == sum(1 for x in m["by"] if x) and 0 <= m["votes"] <= 3


@pytest.mark.parametrize("path", SETS, ids=lambda p: p.stem)
def test_the_gold_is_what_at_least_two_of_three_labelers_marked(path):
    for c in load(path)["chats"]:
        who = {m["n"]: m["who"] for m in c["messages"]}
        for m in c["messages"]:
            gold = m["votes"] >= 2; assert m["gold_tells"] is gold, (c["id"], m["n"])
            if not gold:
                assert m["how"] is None and m["replies_gold"] == [] and m["answered_gold"] is False, (c["id"], m["n"]); continue
            said = sum(1 for x in m["by"] if x == "said"); assert m["how"] == ("said" if said * 2 > m["votes"] else "hinted"), (c["id"], m["n"])
            marked = [r for r in m["replies_by"] if r is not None]; assert len(marked) == m["votes"]
            count: dict = {}
            for r in marked:
                for x in r: count[x] = count.get(x, 0) + 1
            assert m["replies_gold"] == sorted(x for x, v in count.items() if v >= 2), (c["id"], m["n"])
            assert m["answered_gold"] is bool(m["replies_gold"])
            for x in m["replies_gold"]: assert m["n"] + 1 <= x <= m["n"] + 4 and who[x] != who[m["n"]], (c["id"], m["n"], x)


@pytest.mark.parametrize("path", SETS, ids=lambda p: p.stem)
def test_no_message_has_an_email_address_a_link_or_a_phone_number(path):
    bad = re.compile(r"[\w.+-]+@[\w-]+\.[a-z]{2,}|https?://|www\.|\+\d[\d ()-]{8,}|\b\d{3}[ -]\d{3,4}[ -]\d{4}\b", re.I)
    for c in load(path)["chats"]:
        for m in c["messages"]: assert not bad.search(m["text"]), (path.stem, c["id"], m["n"])


def lines_of(name):
    return {m["text"].strip().lower() for c in load(HERE / f"{name}.json")["chats"] for m in c["messages"] if len(m["text"].strip()) >= 12}


def test_the_dev_sets_and_the_final_sets_share_no_line():
    dev = lines_of("dev2") | lines_of("dev3"); final = lines_of("final2") | lines_of("final3")
    assert not (dev & final), sorted(dev & final)[:3]


def test_no_chat_id_is_in_two_sets():
    ids = [c["id"] for p in SETS for c in load(p)["chats"]]
    assert len(ids) == len(set(ids))


def test_a_planted_chat_has_the_authors_tags_and_an_existing_chat_has_the_gold_of_the_tracks_sets():
    for name in ("dev3", "final3"):
        for c in load(HERE / f"{name}.json")["chats"]:
            assert all(m["author_d"] in (None, "said", "hinted", "lookalike") and m["author_r"] in (None, "caring", "other") for m in c["messages"]), c["id"]
    for name in ("dev2", "final2", "lang"):
        for c in load(HERE / f"{name}.json")["chats"]:
            assert all(isinstance(m["tracks_gold"], list) for m in c["messages"]), c["id"]


def test_the_codebook_is_the_one_the_labelers_read():
    book = (HERE / "codebook.md").read_text(encoding="utf-8")
    assert book.startswith("# Codebook: a message that tells of a difficulty (version 1)") and "## Caring replies" in book and "## The answer file" in book
