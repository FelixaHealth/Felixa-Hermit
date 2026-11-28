"""Patterns in the API: sensitivity choice, pasted blocks, the result shape, hand-off safety, the chat, plain wording."""
import json, re
import pytest
from conftest import analyse_body, wait_job

from ptb_app import chat, parsing, patterns

LOOP_LINES = ["Can we have dinner on Friday please?", "I already have plans, not like this.", "Please, one more dinner.", "Not right now.", "Please say yes.", "I need clarity, not persuasion.",
              "Can we meet Tuesday then?", "I'm going to step back.", "Please. Can we talk tonight?", "I'm not open to anything more, sorry."]


def loop_text(extra_before=""):
    out = [extra_before] if extra_before else []
    for i, t in enumerate(LOOP_LINES): out.append(f"{'Sam Lee' if i % 2 == 0 else 'Alex Rowe'}: {t}")
    return "\n".join(out) + "\n"


def upload(client, text):
    r = client.post("/api/upload", data={"text": text}); assert r.status_code == 200, r.text; return r.json()


def result(client, up, **over):
    jid = client.post("/api/analyse", json=analyse_body(up["upload_id"], **over)).json()["job_id"]; j = wait_job(client, jid); assert j["state"] == "done", j; return j["result"], jid


# ---- options -------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_options_have_a_very_sensitive_choice_and_the_pattern_library(client):
    o = client.get("/api/options").json()
    s = {x["key"]: x for x in o["sensitivities"]}
    assert list(s) == ["careful", "balanced", "sensitive", "very_sensitive"] and s["very_sensitive"]["label"] == "Very sensitive" and s["very_sensitive"]["show_from"] == 0.5
    assert [x["patterns_show"] for x in s.values()] == ["clear", "likely", "possible", "possible"] and "weak signs" in s["very_sensitive"]["description"]
    assert [x["level"] for x in s.values()] == [1, 2, 3, 4] and [x["title"] for x in s.values()] == ["Level 1 Careful", "Level 2 Balanced", "Level 3 Sensitive", "Level 4 Very sensitive"]
    assert [x["default"] for x in s.values()] == [False, True, False, False] and all(x["shows"] and x["use_when"] and x["adds"] for x in s.values())
    assert [p["key"] for p in o["patterns"]] == list(patterns.KEYS) and all(p["mechanism"] and p["function"] for p in o["patterns"])
    assert client.post("/api/analyse", json=analyse_body("x", sensitivity="very_sensitive")).status_code == 404            # the choice is accepted (the upload is just unknown)


# ---- parsing: pasted blocks -----------------------------------------------------------------------------------------------------------------------------------------------------

ARTICLE = ["Please consider how the research on long term wellbeing shows that people who plan ahead are happier and healthier."] * 10


def pasted_chat():
    lines = ["Sam Lee: Look at this, I found it today"] + [f"Sam Lee: {t} Part {i}." for i, t in enumerate(ARTICLE)] + ["Alex Rowe: Thanks, I will read it later", "Sam Lee: Can we have dinner Friday?", "Alex Rowe: Not right now"]
    return "\n".join(lines) + "\n"


def test_a_long_run_of_one_speaker_is_one_pasted_message_and_numbers_stay_stable():
    p = parsing.parse(pasted_chat().encode(), "c.txt")
    assert p.pasted_blocks == 1 and len(p.messages) == 5                     # 1 + 1 block + 3
    assert p.messages[1].get("pasted") is True and p.messages[1]["text"].count("Part") == 10 and "pasted" not in p.messages[0]
    assert [m["who"] for m in p.messages] == ["Sam Lee", "Sam Lee", "Alex Rowe", "Sam Lee", "Alex Rowe"]
    assert any("1 long pasted text was kept as one message" in w for w in p.warnings)


def test_pasted_block_rules_and_near_misses():
    short = "\n".join(["Sam Lee: ok then"] * 12 + ["Alex Rowe: hi"]) + "\n"; assert parsing.parse(short.encode(), "c.txt").pasted_blocks == 0                      # many short lines are just typing in pieces
    seven = "\n".join([f"Sam Lee: {ARTICLE[0]} {i}" for i in range(7)] + ["Alex Rowe: hi"]) + "\n"; assert parsing.parse(seven.encode(), "c.txt").pasted_blocks == 0
    heading = "\n".join(["Sam Lee: WHY PLANNING AHEAD MATTERS"] + [f"Sam Lee: {ARTICLE[0]} {i}" for i in range(5)] + ["Alex Rowe: hi"]) + "\n"; assert parsing.parse(heading.encode(), "c.txt").pasted_blocks == 1
    one_long = "Sam Lee: " + "word " * 130 + "\nAlex Rowe: ok\n"
    p = parsing.parse(one_long.encode(), "c.txt"); assert p.pasted_blocks == 1 and p.messages[0]["pasted"] is True and len(p.messages) == 2
    interleaved = "\n".join(sum(([f"Sam Lee: {ARTICLE[0]} {i}", "Alex Rowe: mm"] for i in range(9)), [])) + "\n"; assert parsing.parse(interleaved.encode(), "c.txt").pasted_blocks == 0


def test_a_pasted_block_is_never_read_for_patterns_or_flags(client):
    text = pasted_chat().replace("Sam Lee: Can we have dinner Friday?", "Sam Lee: Please please please can we meet? Please answer me now. Why do you ignore me?")
    up = upload(client, text); assert up["pasted_blocks"] == 1 and up["messages"] == 5
    r, _ = result(client, up, sensitivity="very_sensitive")
    assert r["summary"]["patterns"]["pasted_blocks"] == 1 and any("pasted text was kept as one message" in n for n in r["summary"]["notes"])
    for p in r["patterns"]:
        assert 2 not in [e["n"] for e in p["evidence"]] and all(s["n"] != 2 for s in p["mechanism"]["steps"])
    for f in r["flags"]: assert 2 not in [e["n"] for e in f["evidence"]]


# ---- the result ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_result_has_patterns_pattern_map_and_big_picture(client):
    up = upload(client, loop_text()); r, _ = result(client, up, sensitivity="balanced")
    assert set(r) >= {"patterns", "pattern_map", "big_picture"}
    p = next(p for p in r["patterns"] if p["key"] == "pressure_loop")
    assert set(p) == {"id", "uid", "key", "name", "definition", "confidence", "strength", "roles", "role_labels", "mechanism", "function", "why_confusing", "alternatives", "what_to_check", "counter_evidence", "categories",
                      "source", "in_focus", "evidence", "span", "repeats", "min_level", "confirmed", "check", "reads", "tier"}
    assert p["roles"] == {"asking": "Sam Lee", "answering": "Alex Rowe"} and p["source"] == "rules" and p["in_focus"] is True and p["confidence"] in ("likely", "clear") and 1 <= p["strength"] <= 5
    assert all(set(s) == {"role", "who", "n", "excerpt", "what_happens", "step", "label", "type"} for s in p["mechanism"]["steps"]) and set(p["mechanism"]["loop"]) == {"repeats", "from_n", "to_n"}
    assert all(s["type"] in patterns.STEP_TYPE_NAMES for s in p["mechanism"]["steps"]) and len({x["uid"] for x in r["patterns"]}) == len(r["patterns"]) and p["uid"].startswith("pressure_loop-")
    assert [x["strength"] for x in r["patterns"]] == sorted((x["strength"] for x in r["patterns"]), reverse=True)
    assert {m["pattern_id"] for m in r["pattern_map"]} == {x["id"] for x in r["patterns"]} and all(set(m) == {"pattern_id", "key", "from_n", "to_n", "strength"} for m in r["pattern_map"])
    assert r["big_picture"]["headline"] == "Sam keeps asking while Alex keeps setting limits" and r["big_picture"]["source"] == "template"
    assert any(n.startswith("Patterns describe what the messages do") for n in r["summary"]["notes"])
    json.dumps(r)                                                                      # everything is plain data


def test_very_sensitive_shows_possible_patterns_and_the_others_say_what_was_left_out(client):
    one_repeat = "Sam Lee: Can we meet Friday please?\nAlex Rowe: Not this week, I can't.\nSam Lee: Please, can we?\n"
    up = upload(client, one_repeat)
    r, _ = result(client, up, sensitivity="balanced"); assert r["patterns"] == [] and any("at a higher level" in n and "meter" in n for n in r["summary"]["notes"])
    assert r["candidates"]["patterns"] and all(p["min_level"] > 2 for p in r["candidates"]["patterns"])                            # they are there, one move of the meter away
    assert r["big_picture"]["headline"].startswith("No clear pattern") and r["summary"]["patterns"]["hidden_possible"] >= 1
    r2, _ = result(client, up, sensitivity="very_sensitive"); assert [p["key"] for p in r2["patterns"]] and all(p["confidence"] == "possible" for p in r2["patterns"] if p["key"] == "pressure_loop")
    assert r2["summary"]["sensitivity"]["key"] == "very_sensitive"


def test_hand_off_messages_are_never_assessed_or_quoted_by_patterns(client):
    text = loop_text().replace("Alex Rowe: Not right now.", "Alex Rowe: I will kill myself if you ask again.")
    up = upload(client, text); r, _ = result(client, up, sensitivity="very_sensitive")
    assert r["summary"]["messages_handoff"] == 1
    blob = json.dumps({"p": r["patterns"], "b": r["big_picture"]}); assert "kill myself" not in blob
    withheld = 4
    for p in r["patterns"]:
        assert withheld not in [e["n"] for e in p["evidence"]] and all(s["n"] != withheld for s in p["mechanism"]["steps"]) and all(c["n"] != withheld for c in p["counter_evidence"])


def test_flags_are_unchanged_by_the_patterns_layer(client):
    up = client.post("/api/demo").json(); r, _ = result(client, up, sensitivity="sensitive")
    assert r["flags"] and all("patterns" not in f for f in r["flags"]) and set(r["levels"][0]) == {"level", "name", "count"}


def test_pattern_texts_in_the_result_are_plain(client):
    up = upload(client, loop_text()); r, _ = result(client, up, sensitivity="very_sensitive")
    jargon = re.compile(r"\b(cues?|specs?|hand-?off|candidates?|tiers?|shadow|bands?)\b", re.I)
    texts = [r["big_picture"]["headline"], r["big_picture"]["paragraph"], *r["big_picture"]["other_explanations"], *r["big_picture"]["what_to_check"], *[d["detail"] for d in r["big_picture"]["dynamics"]]]
    for p in r["patterns"]: texts += [p["function"], p["why_confusing"], p["definition"], *p["alternatives"], *p["what_to_check"], *[s["what_happens"] for s in p["mechanism"]["steps"]]]
    for t in texts:
        assert not jargon.search(t), t
        for sent in re.split(r"(?<=[.!?])\s+", t): assert len(sent.split()) <= 32, sent
    for n in r["summary"]["notes"]:
        for sent in re.split(r"(?<=[.!?])\s+", n): assert len(sent.split()) <= 32, sent


# ---- chat ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("q", ["What is going on?", "Explain the pattern in plain words", "How does the pressure loop work?", "What is the mechanism and function?"])
def test_chat_explains_a_named_pattern_in_plain_words(client, q):
    up = upload(client, loop_text()); r, jid = result(client, up, sensitivity="balanced")
    j = client.post("/api/chat", json={"message": q, "upload_id": up["upload_id"], "job_id": jid}).json()
    reply = j["reply"]
    assert "Pressure loop after a no" in reply and "What it does" in reply and "not proven" in reply          # (the label of the steps line is the chat's to word: it was "How it works", the chat now says it shorter)
    assert len(reply.split()) <= 140 and not chat._LABEL_IN_REPLY.search(reply) and not chat._JUDGE.search(reply) and j["used"]["engine"] == "rules"


def test_chat_context_for_an_ai_has_patterns_but_no_message_text(client):
    up = upload(client, loop_text()); r, jid = result(client, up, sensitivity="balanced")
    ctx = chat.result_context(r, None, False)
    assert ctx["result"]["patterns"] and ctx["result"]["big_picture"]["headline"]
    blob = json.dumps(ctx["result"]["patterns"]); assert "dinner" not in blob and "Friday" not in blob and "persuasion" not in blob
    assert not any("excerpt" in p for p in ctx["result"]["patterns"])
    assert "Patterns (DATA.result.patterns) are new and not proven" in chat.SYSTEM and "very_sensitive" in chat.SYSTEM
    assert chat.CHOICE_SENS == ("careful", "balanced", "sensitive", "very_sensitive")


# ---- a chat pasted twice ------------------------------------------------------------------------------------------------------------------------------------------------------------------

def doubled_chat():
    who = ("Sam Lee", "Alex Rowe"); rows = [f"{who[i % 2]}: Message number {i} about our plan for the {i + 3}th, can we talk about it please" for i in range(30)]
    rows[0] = "Sam Lee: Can we have dinner on Friday please?"; rows[1] = "Alex Rowe: I already have plans, not like this."; rows[2] = "Sam Lee: Please, one more dinner."; rows[3] = "Alex Rowe: Not right now."
    rows[4] = "Sam Lee: Please say yes."; rows[5] = "Alex Rowe: I need clarity, not persuasion."
    return "\n".join(rows + ["Alex Rowe: A short line at the seam"] + rows) + "\n", rows


def test_the_same_chat_twice_is_read_once_and_the_page_is_told(client):
    text, rows = doubled_chat()
    up = upload(client, text); assert up["repeated_messages"] == 30 and up["messages"] == 31 and any("in the file twice" in w for w in up["warnings"])
    r, _ = result(client, up, sensitivity="very_sensitive")
    assert r["summary"]["messages_in_scope"] == 31 and any("in the file twice" in n for n in r["summary"]["notes"])
    single = upload(client, "\n".join(rows) + "\n"); rs, _ = result(client, single, sensitivity="very_sensitive")
    loops = lambda res: [p for p in res["patterns"] if p["key"] == "pressure_loop"]
    assert loops(r) and loops(rs) and loops(r)[0]["repeats"] == loops(rs)[0]["repeats"]                       # the counts are not doubled and no loop joins the two copies
    assert loops(r)[0]["span"]["to_n"] <= 31
