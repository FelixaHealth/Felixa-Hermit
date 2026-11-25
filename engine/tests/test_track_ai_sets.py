"""The made-up labelled chats of tests/track_ai_sets: their shape, that they are made up (no contact detail), that the prompt does not contain them, and the arithmetic of tests/track_ai_eval.py. No model is called."""
from __future__ import annotations
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import track_ai_eval as E  # noqa: E402
from ptb_app import tracks as T, tracks_ai as A  # noqa: E402

SETS = Path(__file__).resolve().parent / "track_ai_sets"
SHAPE = {"dev2": (32, 1897), "final2": (24, 1416), "lang": (8, 495)}


def chats(name):
    return json.loads((SETS / f"{name}.json").read_text(encoding="utf-8"))["chats"]


@pytest.mark.parametrize("name", SHAPE)
def test_each_set_has_the_chats_and_messages_it_says(name):
    cs = chats(name); n_chats, n_msgs = SHAPE[name]
    assert len(cs) == n_chats and sum(len(c["messages"]) for c in cs) == n_msgs and len({c["id"] for c in cs}) == n_chats


@pytest.mark.parametrize("name", SHAPE)
def test_every_message_has_its_votes_and_its_gold_labels_are_two_of_three(name):
    for c in chats(name):
        assert [m["n"] for m in c["messages"]] == list(range(1, len(c["messages"]) + 1))
        for m in c["messages"]:
            assert set(m["gold"]) <= set(T.KEYS) and set(m["votes"]) == set(T.KEYS) and len(m["by"]) == 3 and m["text"].strip() and m["who"].strip()
            assert sorted(k for k, v in m["votes"].items() if v >= 2) == sorted(m["gold"]) == sorted(k for k in T.KEYS if sum(k in b for b in m["by"]) >= 2)


def test_the_development_and_final_sets_have_no_author_in_common():
    assert not {c["author"] for c in chats("dev2")} & {c["author"] for c in chats("final2")} and not {c["id"] for c in chats("dev2")} & {c["id"] for c in chats("final2")}


@pytest.mark.parametrize("name", SHAPE)
def test_the_chats_are_made_up_no_contact_detail_in_them(name):
    rx = re.compile(r"[\w.+-]+@[\w-]+\.\w|https?://|www\.|\+\d[\d\s-]{7,}|\b\d{3}[\s-]\d{3}[\s-]\d{4}\b")
    for c in chats(name):
        for m in c["messages"]: assert not rx.search(m["text"]), (c["id"], m["n"])


def test_no_line_of_a_set_is_in_the_prompt():
    prompt = A.system_prompt(T.KEYS).lower()
    for name in SHAPE:
        for c in chats(name):
            for m in c["messages"]:
                t = m["text"].strip().lower()
                assert len(t) < 25 or t not in prompt, (name, c["id"], m["n"])
    lines = {m["text"].strip().lower() for name in SHAPE for c in chats(name) for m in c["messages"]}
    assert not [ln for ln in A.EXAMPLE_CHAT.splitlines() if ln.split(": ", 1)[1].strip().lower() in lines]


def test_every_track_is_on_a_fair_share_of_each_set_and_most_messages_show_none():
    for name in SHAPE:
        msgs = [m for c in chats(name) for m in c["messages"]]
        assert sum(1 for m in msgs if not m["gold"]) / len(msgs) > 0.45
        for k in T.KEYS: assert sum(1 for m in msgs if k in m["gold"]) >= 20, (name, k)


def rows(*items):
    return [{"gold": set(g), "pred": set(p)} for g, p in items]


def test_the_measure_counts_true_and_false_positives_the_way_it_says():
    r = rows(({"conflict"}, {"conflict"}), ({"conflict"}, set()), (set(), {"conflict"}), (set(), set()), (set(), set()))
    m = E.metrics(r, "conflict", lambda x: "conflict" in x["pred"])
    assert (m["tp"], m["fp"], m["fn"], m["tn"]) == (1, 1, 1, 2) and m["precision"] == 0.5 and m["recall"] == 0.5 and m["f1"] == 0.5 and m["fpr"] == pytest.approx(1 / 3)
    none = E.metrics(rows((set(), set())), "conflict", lambda x: False); assert none["precision"] is None and none["recall"] is None and none["f1"] == 0.0


def test_the_interval_stays_between_zero_and_one_and_narrows_with_more_lines():
    from track_eval import wilson
    lo, hi = wilson(0, 10); assert lo == 0.0 and 0 < hi < 0.35
    lo, hi = wilson(10, 10); assert hi == 1.0 and lo > 0.65
    assert wilson(50, 100)[1] - wilson(50, 100)[0] < wilson(5, 10)[1] - wilson(5, 10)[0] and wilson(0, 0) == (None, None)
