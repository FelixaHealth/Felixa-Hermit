"""What a track row carries for the Empathy window (web/js/empathy.js): every marked message number, how sure the AI was (clear or likely), the first third of the stretches against the last third, what a direction needs, and, for
Empathy only, a few of the marked messages themselves. And the sentence for a track in which nothing was found. Made-up text only, no model, no network."""
import json, re
from pathlib import Path

import pytest

from aifakes import PretendModel
from test_tracks_ai import ROWS, chat, request
from ptb_app import config, pipeline, tracks as T

APP = Path(__file__).resolve().parent.parent
LINES = ["I am so sorry, that sounds really hard.", "How are you holding up?", "I am here if you want to talk.", "That must have hurt. I did not mean to make it worse.", "I understand why you are upset.", "Take care of yourself, okay?",
         "Thank you for telling me. That sounds exhausting.", "I care about you, and I am sorry.", "That sounds so lonely. I am here.", "I hear you. That is a lot to carry."]


def rows(n, marked=(), text="ok then"):
    out = []
    for i in range(1, n + 1):
        out.append({"i": i, "text": LINES[marked.index(i) % len(LINES)] if i in marked else f"{text} {i}", "t": 1760000000.0 + 60 * i, "speaker": "Sam" if i % 2 else "Alex", "label": "P1" if i % 2 else "P2",
                    "hand": False, "contact": False, "pasted": False, "block": False})
    return out


def ai(read, **marks):
    return {"read": set(read), "marks": {k: set(v) for k, v in marks.items()}}


def row(prepared, key="empathy", a=None):
    return T.build(prepared, [key], ai=a if a is not None else ai(range(1, len(prepared) + 1), **{key: ()}))[0]


# ---- the numbers of a row ---------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_row_lists_every_marked_message_and_the_evidence_is_the_first_eight_of_them():
    p = rows(60, tuple(range(2, 60, 3)))                                   # 20 marked
    r = row(p, a=ai(range(1, 61), empathy=range(2, 60, 3)))
    assert r["marked"] == list(range(2, 60, 3)) and r["hits"] == 20 and r["evidence"] == r["marked"][:8] and len(r["marked"]) == r["hits"]


def test_the_two_parts_of_the_trend_are_the_parts_the_direction_compares():
    p = rows(60)
    marked = list(range(1, 21)) + [50]                                      # early heavy, late light: the direction is "fell"
    r = row(p, a=ai(range(1, 61), empathy=marked))
    tr = r["trend"]; k = max(1, len(r["series"]) // 3)
    assert tr["k"] == k and tr["early"]["from_n"] == r["series"][0]["from_n"] and tr["early"]["to_n"] == r["series"][k - 1]["to_n"] and tr["late"]["from_n"] == r["series"][-k]["from_n"] and tr["late"]["to_n"] == r["series"][-1]["to_n"]
    assert tr["early"]["hits"] == sum(s["hits"] for s in r["series"][:k]) and tr["early"]["read"] == sum(s["read"] for s in r["series"][:k])
    assert tr["late"]["hits"] == sum(s["hits"] for s in r["series"][-k:]) and tr["late"]["read"] == sum(s["read"] for s in r["series"][-k:])
    e, l = tr["early"]["hits"] / tr["early"]["read"], tr["late"]["hits"] / tr["late"]["read"]
    assert r["direction"] == "fell" and e - l >= T.MIN_POINTS and e >= l * T.MIN_RATIO                  # the numbers the page shows are the ones that gave the direction


def test_with_fewer_stretches_than_a_comparison_needs_there_is_no_trend():
    r = row(rows(2), a=ai(range(1, 3), empathy=[1]))
    assert len(r["series"]) < T.MIN_STRETCHES and r["trend"] is None and r["direction"] == "too_few"


def test_every_row_says_what_a_direction_needs():
    assert T.NEEDS == {"read": 12, "hits": 4, "stretches": 3, "points": 8, "ratio": 1.5}
    assert T.NEEDS["read"] == T.MIN_READ and T.NEEDS["hits"] == T.MIN_HITS and T.NEEDS["stretches"] == T.MIN_STRETCHES and T.NEEDS["points"] / 100 == T.MIN_POINTS and T.NEEDS["ratio"] == T.MIN_RATIO
    for r in T.build(rows(40), list(T.KEYS), ai=ai(range(1, 41), **{k: () for k in T.KEYS})): assert r["needs"] == T.NEEDS and r["needs"] is not T.NEEDS


# ---- how sure the AI was ---------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_clear_marks_are_the_ones_the_ai_was_sure_of_and_only_marks_that_count_can_be_clear():
    p = rows(40, (3, 9, 14, 22, 30))
    a = {**ai(range(1, 41), empathy=[3, 9, 14, 22, 30]), "conf": {("empathy", 3): 3, ("empathy", 9): 2, ("empathy", 14): 3, ("empathy", 22): 2, ("empathy", 30): 3, ("empathy", 31): 3, ("conflict", 3): 3}}
    r = row(p, a=a)
    assert r["clear"] == [3, 14, 30] and set(r["clear"]) <= set(r["marked"]) and r["hits"] == 5                # message 31 was not marked, and a conflict mark is another track's
    assert row(p, a=ai(range(1, 41), empathy=[3, 9]))["clear"] == []                                         # no sureness given: none is called clear
    assert row(p)["clear"] == [] and T.build(p, ["empathy"])[0]["clear"] == []                                # the word rules have no sureness at all


# ---- examples ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_only_the_empathy_row_quotes_and_it_quotes_an_even_spread_of_at_most_six_marked_messages():
    marked = tuple(range(2, 100, 3))                                       # 33 marked
    p = rows(100, marked); out = T.build(p, ["conflict", "empathy"], ai=ai(range(1, 101), conflict=marked, empathy=marked))
    by = {r["key"]: r for r in out}
    assert by["conflict"]["examples"] == [] and len(by["empathy"]["examples"]) == T.EXAMPLES == 6
    ns = [e["n"] for e in by["empathy"]["examples"]]
    assert ns[0] == marked[0] and ns[-1] == marked[-1] and ns == sorted(ns) and set(ns) <= set(marked) and len(set(ns)) == 6
    gaps = [b - a for a, b in zip(ns, ns[1:])]; assert max(gaps) - min(gaps) <= 6                              # spread along the chat, not the first six
    for e in by["empathy"]["examples"]:
        assert set(e) == {"n", "at", "text"}                               # a message number, a time and the words: never the writer, never a label
        assert e["text"] == next(m["text"] for m in p if m["i"] == e["n"]) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d", e["at"])


def test_few_marked_messages_are_all_quoted_and_none_gives_no_example():
    p = rows(40, (5, 20)); r = row(p, a=ai(range(1, 41), empathy=[5, 20]))
    assert [e["n"] for e in r["examples"]] == [5, 20]
    assert row(p, a=ai(range(1, 41), empathy=[]))["examples"] == []
    assert T._spread([1, 2, 3, 4, 5, 6, 7], 1) == [4] and T._spread([], 3) == [] and T._spread([1, 2], 0) == [] and T._spread(list(range(10)), 2) == [0, 9] and T._spread(list(range(10)), 4) == [0, 3, 6, 9]


def test_an_example_is_cut_at_the_length_a_flag_quotes_and_a_message_without_a_time_has_none():
    p = rows(30, (4,)); p[3]["text"] = "I am so sorry. " * 40; p[3]["t"] = None
    e = row(p, a=ai(range(1, 31), empathy=[4]))["examples"][0]
    assert len(e["text"]) == config.EVIDENCE_CHARS == 240 and e["at"] is None


def test_a_message_that_is_set_aside_or_is_not_a_message_is_never_marked_or_quoted():
    p = rows(30, (3, 6, 9, 12, 15))
    p[5]["hand"] = True; p[8]["contact"] = True; p[11]["pasted"] = True; p[14]["block"] = True                  # 6, 9, 12 and 15
    r = row(p, a=ai(range(1, 31), empathy=[3, 6, 9, 12, 15]))
    assert r["marked"] == [3] and [e["n"] for e in r["examples"]] == [3] and r["hits"] == 1
    assert all("kill" not in e["text"] for e in r["examples"])


def test_a_whole_run_quotes_no_message_that_was_set_aside_and_no_writer():
    threat = "I will kill you, you will regret it tonight."
    data = [("Sam", "You never listen to me.")] * 5 + [("Alex", threat)] + [("Sam", "I understand, that sounds hard.")] * 20
    model = PretendModel(empathy=lambda user: {"seen": 26, "r": [{"n": n, "t": ["recognition"]} for n in range(1, 27)]})          # Empathy is read by its own pass
    res = pipeline.run(chat(data), request(["empathy"]), model, None, None, None)
    emp = res["tracks"][0]; blob = json.dumps(emp); reading = emp.pop("reading"); plain = json.dumps(emp)
    assert threat not in blob and "kill you" not in blob and 6 not in emp["marked"] and all(e["n"] != 6 for e in emp["examples"])
    assert "Sam" not in blob and "Alex" not in blob and "P1" not in plain and "P2" not in plain                                  # a track never names anyone; the reading of Empathy says who by the labels of the run (P1, P2), never by name
    assert emp["examples"] and len(emp["marked"]) == emp["hits"]


# ---- "not detected" ----------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_track_in_which_nothing_was_found_says_not_detected_and_one_that_read_nothing_does_not():
    for key in T.KEYS:
        said = T._SAY[key]
        assert set(said) == {"none", "rose", "fell", "steady", "too_few"} and said["none"] == T.NONE_AI and T.NONE_AI == "Not detected in the messages read. That does not mean there was none."          # it says what was done, not what the chat holds
        r = row(rows(30), key=key, a=ai(range(1, 31), **{key: ()}))
        assert r["hits"] == 0 and r["read"] == 30 and r["summary"] == said["none"] and r["direction"] == "too_few"            # the direction word stays: the page labels the row "Not detected"
        r = T.build(rows(30), [key], [])[0]; assert r["source"] == "rules" and r["hits"] == 0 and r["summary"] == T.NONE_RULES and "word rules" in T.NONE_RULES and "does not mean" in T.NONE_RULES          # the word rules miss most of the wording: the row says who looked
        r = row(rows(30), key=key, a=ai([999], **{key: ()}))                 # the AI "read" a message that is not in the chat: nothing was read
        assert r["read"] == 0 and r["summary"] == said["too_few"] and r["series"] == []
        r = row(rows(30, (2,)), key=key, a=ai(range(1, 31), **{key: [2]})); assert r["hits"] == 1 and r["summary"] == said["too_few"]          # found, but too few to give a direction


def test_no_sentence_of_a_row_says_safe_proof_or_nothing_strong_enough():
    for said in T._SAY.values():
        for text in said.values(): assert not re.search(r"\b(safe|proof|proves?|toxic|strong enough|diagnos)", text, re.I), text


# ---- what the page says about how far to trust it ---------------------------------------------------------------------------------------------------------------------------------------
# Until 2026-11-03 the window quoted the figures that the Tracks pass had measured for "empathy" (TRUST, TRUST_LOCAL in empathy.js, pinned here to the README and the logs). The Empathy rebuild reads empathy with its own pass, so those
# figures described another pass: they are gone, and the window shows the agreement that comes with the result (row.reading.agreement, from server/ptb_app/empathy_models.py). The word-count content quotes no figure at all.

def test_the_window_quotes_no_fixed_figure_of_the_old_tracks_measurement():
    for name in ("empathy.js", "empathy_parts.js", "empathy_read.js"):
        js = (APP / "web" / "js" / name).read_text(); code = re.sub(r"(?m)//.*$", "", js)
        assert "TRUST" not in code, name                                                                         # no constant of fixed figures any more
        assert not re.search(r"In a test on|found about|more of this model's marks|find about 1 in 10", code), name  # no sentence that quotes the old measurement


def test_the_word_count_content_says_nothing_about_agreement():
    js = (APP / "web" / "js" / "empathy.js").read_text()
    assert "Word rules read English wording only. They miss many caring messages." in js
    assert "The AI can be wrong, and it can miss caring wording." in js
    assert "The six signs of empathy need an AI to read the chat. This window shows the word count only. To read them with an AI, go to the Engine step and run again." in js


def test_the_lines_that_show_what_counts_are_made_up_and_not_from_any_measured_set():
    js = (APP / "web" / "js" / "empathy.js").read_text()
    shown = re.findall(r"'([^']+)'", re.search(r"const COUNTS = \[(.*?)\];", js, re.S).group(1)) + re.findall(r"'([^']+)'", re.search(r"const NOT_COUNTS = \[(.*?)\];", js, re.S).group(1))
    assert len(shown) == 8
    texts = set()
    for f in list((APP / "tests" / "track_ai_sets").glob("*.json")) + list((APP / "tests" / "disclosure_ai_sets").glob("*.json")):
        def walk(v):
            if isinstance(v, dict):
                for x in v.values(): walk(x)
            elif isinstance(v, list):
                for x in v: walk(x)
            elif isinstance(v, str): texts.add(v.strip().lower())
        walk(json.loads(f.read_text()))
    assert texts, "the measured sets were not found"
    for line in shown: assert line.strip().lower() not in texts, line


# ---- how sure the AI was travels from the model's answer to the row of a whole run --------------------------------------------------------------------------------------------------------

def test_how_sure_the_ai_was_reaches_the_row_of_a_whole_run():
    from test_tracks_ai import reads_as
    sure = {n: (3 if n % 2 else 2) for n in range(1, 27)}
    model = PretendModel(tracks=lambda user: {"seen": 26, "marks": [{"n": n, "k": "conflict", "c": sure[n]} for n in range(1, 27)]})          # (Empathy is read by a pass that gives no sureness: its `clear` is empty, see tests/test_empathy_pipeline.py)
    res = pipeline.run(chat([("Sam", "I understand, that sounds hard.")] * 26), request(["conflict"]), model, None, None, None)
    emp = res["tracks"][0]
    assert emp["marked"] and emp["clear"] == [n for n in emp["marked"] if sure[n] == 3] and 0 < len(emp["clear"]) < len(emp["marked"])


# ---- the lines the word rules count ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_lines_that_show_what_counts_are_counted_by_the_rules_exactly_as_the_window_says():
    js = (APP / "web" / "js" / "empathy.js").read_text()
    grab = lambda name: re.findall(r"'([^']+)'", re.search(rf"const {name} = \[(.*?)\];", js, re.S).group(1))
    counts, miss, nots = grab("COUNTS"), grab("RULES_MISS"), grab("NOT_COUNTS")
    assert miss and set(miss) <= set(counts)
    for line in counts: assert T.read_message(line)["empathy"] is (line not in miss), line                  # the window shows a line as counted for the word rules only when they count it
    for line in nots: assert T.read_message(line)["empathy"] is False, line

