"""Audit fixes, second wave, "words": what the app says about itself must be TRUE as measured, and the Upload step must not show back what the hand-off screens hold back. No real model: a pretend `claude`
process (tests/test_claude_cli.py). Made-up text only. The hand-off lines are in tests/handoff_fixtures.py (mild, short, few), never written again here.
  1. The tick of a cloud engine (/api/options consent_text) and the tick of Ask Felixa (/api/chat consent_needed): the exact words, and what an analysis prompt really holds.
  2. The typed Focus question goes to a model with the chat's people as P1, P2 ... and contact details hidden.
  3. The first messages of an upload (`preview`): a message the hand-off screens hold back shows '[message withheld]', by the rules of the analysis (join windows and all), and the preview is not longer than before.
  4. The word "Government" is not shown (the old key `government` is still understood).
  5. A bad Host header: plain text, as the server library answers (documented, not changed).
  6. Wave 3: the page says the same words as the server (the Ask Felixa tick, the danger sentence), and the measured claims behind three sentences of the page are true: a typed question with I, me or my often stays on this computer,
     a question in another language is usually turned away, an English one never is."""
import csv, functools, io, json, random, re, unicodedata

import pytest

from conftest import analyse_body, engine, wait_job
from handoff_fixtures import NEGATIVES, POSITIVES, SPLITS, split
from test_claude_cli import FakeProc, fake                                  # the pretend `claude` process and its fixture
from test_engine_equivalence import sample_messages

from ptb_app import categories, config, contexts, main, mask, parsing, pipeline

WITHHELD = "[message withheld]"
TICK_CLAUDE = ("My chat text and any question I type go to Anthropic through my Claude login. People are shown as P1 and P2, and names written inside a message are replaced where they can be found, not every name. "
               "Common emails, phone numbers, links and addresses are hidden, not every kind.")
TICK_ANTHROPIC = ("My chat text and any question I type go to Anthropic. People are shown as P1 and P2, and names written inside a message are replaced where they can be found, not every name. "
                  "Common emails, phone numbers, links and addresses are hidden, not every kind.")
CHAT_TICK_CLAUDE = "My questions in this chat, and a summary of my file and results, are sent to Anthropic through my Claude login, with the people shown as P1 and P2 (a nickname or another spelling goes as I type it). Short quotes are sent only if I ask for them."
CHAT_TICK_ANTHROPIC = "My questions in this chat, and a summary of my file and results, are sent to Anthropic, with the people shown as P1 and P2 (a nickname or another spelling goes as I type it). Short quotes are sent only if I ask for them."
ROUTE_MARK = "You sort a question about a written conversation"                 # the first words of the system text of the optional call that places a typed question


def prompts(fake_):
    return [c["proc"].stdin_text for c in fake_.calls]


def route_prompts(fake_):
    return [p for p in prompts(fake_) if ROUTE_MARK in p]


def upload_rows(client, rows, name="chat.txt"):
    text = "\n".join(f"{w}: {t}" for w, t in rows) + "\n"
    r = client.post("/api/upload", files={"file": (name, text.encode(), "text/plain")}); assert r.status_code == 200, r.text
    return r.json()


# ---- 1. the words of the ticks ------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_engine_tick_is_exactly_these_words(client):
    o = client.get("/api/options").json()
    assert engine(o, "claude_cli")["consent_text"] == TICK_CLAUDE and engine(o, "anthropic")["consent_text"] == TICK_ANTHROPIC
    assert main.TICK_CLAUDE == TICK_CLAUDE and main.TICK_ANTHROPIC == TICK_ANTHROPIC and main.CONSENT_TEXT == {"codex_cli": main.TICK_CODEX, "claude_cli": TICK_CLAUDE, "anthropic": TICK_ANTHROPIC, "openai": main.TICK_OPENAI}
    assert "rules" not in [e["key"] for e in o["engines"]] and "consent_text" not in engine(o, "ollama")                 # the engines that stay on this computer have no tick


@pytest.mark.parametrize("key", ["claude_cli", "anthropic"])
def test_the_old_tick_words_are_gone_and_the_new_ones_are_short_and_plain(client, key):
    t = engine(client.get("/api/options").json(), key)["consent_text"]
    for old in ("The people are sent as P1 and P2", "contact details are hidden", "other names in messages are not hidden", "My chat text is sent"): assert old not in t
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", t) if s]
    assert len(sentences) == 3 and all(len(s.split()) <= 26 for s in sentences) and "Testing only" not in t
    assert ("Claude login" in t) == (key == "claude_cli") and "not every kind" in t and "are replaced where they can be found" in t and "goes as written" not in t and "any question I type" in t


@pytest.mark.parametrize("key,text", [("claude_cli", CHAT_TICK_CLAUDE), ("anthropic", CHAT_TICK_ANTHROPIC)])
def test_the_ask_felixa_tick_is_exactly_these_words(client, monkeypatch, key, text):
    monkeypatch.setattr(config, "claude_cli_path", lambda: "/x/claude")
    up = client.post("/api/demo").json()["upload_id"]
    if key == "anthropic": client.put("/api/anthropic-key", json={"key": "sk-ant-test-0123456789"})
    j = client.post("/api/chat", json={"message": "Explain my results", "upload_id": up, "engine": {"key": key}}).json()
    assert j["consent_needed"]["engine"] == key and j["consent_needed"]["text"] == text and "tick" in j["reply"]
    if key == "claude_cli":                                                                                      # no engine chosen: the default AI is asked, with the same words
        j = client.post("/api/chat", json={"message": "Explain my results", "upload_id": up}).json()
        assert j["consent_needed"]["engine"] == "claude_cli" and j["consent_needed"]["text"] == CHAT_TICK_CLAUDE


CHAT_ROWS = [("Marla Quince", "Ted, you always do this and then you blame me for the budget numbers again."), ("Ted Brandvold", "Marla, I said no and I mean it. The budget is not mine to change."),
             ("Marla Quince", "Please, one more try. Ted, answer me today about the budget plan for the office."), ("Ted Brandvold", "No. I have told you twice already about the office budget."),
             ("Marla Quince", "Call me on +48 600 100 999 or write to marla.q@example.com about the budget plan."), ("Ted Brandvold", "See https://example.com/offer/budget and visit 12 Elm Road for the papers."),
             ("Marla Quince", "After all I have done for you, Ted, you owe me an answer about the budget plan."), ("Ted Brandvold", "I will think about it, Marla, but I will not promise anything about the budget."),
             ("Marla Quince", "Why are you ignoring me, Ted? I asked about the office budget three times today."), ("Ted Brandvold", "I am not ignoring you. I am busy with the office budget numbers right now.")] * 2


def test_what_the_tick_says_is_what_an_analysis_prompt_holds(client, fake):
    """The speakers are P1 and P2; a name written inside a message is replaced where it can be found, not every name; the common contact details are hidden."""
    up = upload_rows(client, CHAT_ROWS)["upload_id"]
    j = wait_job(client, client.post("/api/analyse", json=analyse_body(up, sensitivity="very_sensitive", engine={"key": "claude_cli", "consent_cloud": True, "mode": "screening"})).json()["job_id"], timeout=60)
    assert j["state"] == "done"
    allp = "\n".join(prompts(fake)); assert len(prompts(fake)) >= 2
    assert "Marla Quince" not in allp and "Ted Brandvold" not in allp and "P1" in allp and "P2" in allp                # the people as the speakers of a message
    assert "Ted, you always do this" not in allp and "Marla, I said no" not in allp                                      # ... and a name inside a message is replaced where it can be found (the tick says so)
    for common in ("+48 600 100 999", "marla.q@example.com", "https://example.com/offer", "12 Elm Road"): assert common not in allp, common      # the common kinds are hidden


# ---- 2. the typed Focus question ---------------------------------------------------------------------------------------------------------------------------------------------------------

def people_msgs(people):
    out = []
    for i, p in enumerate(people): out += [{"n": len(out) + k + 1, "who": p, "text": "hello", "t": None} for k in range(max(1, 5 - i % 3))]
    return out


def plain(s):
    s = unicodedata.normalize("NFD", s)
    return "".join(c for c in s if not unicodedata.combining(c)).translate(str.maketrans("łŁøØđĐ", "lLoOdD")).lower()


def name_words(person):
    bare = re.sub(r"\[[^\]]*\]", " ", person); ws = re.findall(r"[^\W\d_][\w'’-]*", bare)
    return {plain(p) for p in {*ws, *(q for w in ws for q in re.split(r"['’-]+", w))} if len(p) >= 3 and plain(p) not in {"the", "and", "you", "not", "all"}}


def leaked(output, people):
    words = set(re.findall(r"[^\W\d_][\w'’-]*", plain(output))); words |= {q for w in words for q in re.split(r"['’-]+", w)}
    return sorted({nw for p in people for nw in name_words(p) if nw in words})


def q(text, people):
    return main._question_for_model(text, people_msgs(people))


def test_names_in_a_typed_question_become_labels():
    ppl = ["Marla Quince", "Ted Brandvold"]
    assert q("Is Marla Quince pressuring Ted Brandvold?", ppl) == "Is P1 pressuring P2?"
    assert q("is marla pressuring ted?", ppl) == "is P1 pressuring P2?"                                                    # any case
    assert q("IS MARLA PRESSURING BRANDVOLD", ppl) == "IS P1 PRESSURING P2"
    assert q("Why does Marla keep ignoring Ted’s messages, Quince?", ppl) == "Why does P1 keep ignoring P2’s messages, P1?"        # a possessive; a last name alone
    assert q("Marla Quince", ppl) == "P1" and q("marla  quince\tpressuring", ppl) == "P1\tpressuring"                     # a first and last name together, even with odd spaces
    assert q("Is Marla's question fair?", ppl) == "Is P1's question fair?"
    assert q("Is Martha pressuring Tedious people?", ppl) == "Is Martha pressuring Tedious people?"                        # a name has to be a whole word


def test_accents_and_spellings_do_not_hide_a_name():
    assert q("Is Zoe pressuring Renee? And ZOË? And zoë?", ["Zoë", "Renée"]) == "Is P1 pressuring P2? And P1? And P1?"
    assert q("Is Lukasz hiding from Malgorzata Nowak?", ["Łukasz Wiśniewski", "Małgorzata Nowak"]) == "Is P1 hiding from P2?"
    assert q("Is Jose Garcia ignoring zoe muller", ["José García", "Zoë Müller"]) == "Is P1 ignoring P2"
    assert q("Is Zoe\u0308 hiding?", ["Zo\u00eb", "Ren\u00e9e"]) == "Is P1 hiding?"                                                 # typed with a separate accent mark
    assert q("Is Mar\u200bla hiding from T\u00aded?", ["Marla Quince", "Ted Brandvold"]) == "Is P1 hiding from P2?"            # a zero-width space or a soft hyphen inside a pasted name


def test_pieces_of_a_name_and_other_alphabets():
    assert q("Is Anne hiding from Jean?", ["Anne-Marie Dubois", "Jean-Luc Picard"]) == "Is P1 hiding from P2?"
    assert q("Is Marie hiding from Luc?", ["Anne-Marie Dubois", "Jean-Luc Picard"]) == "Is P1 hiding from P2?"
    assert q("Is Brien hiding from Angelo?", ["O'Brien", "D'Angelo"]) == "Is P1 hiding from P2?"
    assert q("Is Анна pressuring пётр?", ["Анна Иванова", "Пётр Сидоров"]) == "Is P1 pressuring P2?"
    assert q("田中太郎 is pushing 山田花子", ["田中太郎", "山田花子"]) == "P1 is pushing P2"
    assert q("Is Ben pressuring Priya?", ["[Work] Ben", "Priya S."]) == "Is P1 pressuring P2?"                              # a tag in square brackets is not a part of the name
    assert q("Is mum pressuring dad, or Sis?", ["Mum", "Dad", "Sis"]) == "Is P1 pressuring P2, or P3?"
    assert q("Is Anna hiding from dad?", ["anna_k", "Dad2"]) == "Is P1 hiding from P2?"                                      # a user name with an underscore, a name with a number after it


def test_a_name_part_two_people_share_and_the_people_after_the_first_thirty_become_someone():
    assert q("Is John Smith pressuring John Doe? Is John hiding?", ["John Smith", "John Doe", "Mary Ann Lowe"]) == "Is P1 pressuring P2? Is someone hiding?"
    many = [f"Zara Quill{i}" for i in range(40)]; msgs = people_msgs(many)
    out = main._question_for_model("Is Zara Quill3 pressuring zara quill35? And quill39?", msgs)                           # the 30 who wrote most are P1..P30; the others are not named
    assert out.count("someone") == 1 and "Quill" not in out and "quill" not in out and re.fullmatch(r"Is P\d+ pressuring someone\? And P\d+\?", out)


def test_words_that_are_not_names_and_a_chat_without_people_are_left_alone():
    assert q("Is you pressuring me? The group says yes.", ["You", "Me", "Group"]) == "Is you pressuring me? The group says yes."
    assert main._question_for_model("Is Marla pressuring Ted?", []) == "Is Marla pressuring Ted?"                        # nobody to hide
    assert main._question_for_model("Is Marla pressuring Ted?", [{"n": 1, "who": 5, "text": "x", "t": None}]) == "Is Marla pressuring Ted?"       # a speaker that is not text is ignored


def test_contact_details_stay_hidden_and_a_placeholder_is_never_turned_into_a_name():
    out = q("Is marla.quince@example.com the one? Call +48 600 100 999, see https://example.com/x, or write @ted. Marla lives at 12 Elm Road.", ["Marla Quince", "Ted Brandvold"])
    assert out.startswith("Is [email] the one? Call [phone], see [link], or write [handle]. P1 lives at [address]") and "example" not in out and "600" not in out
    assert q("Is Phone pressuring Email? call [phone] or a@b.com", ["Phone Link", "Email Address"]) == "Is P1 pressuring P2? call [phone] or [email]"           # speakers called like the placeholders
    for t in ("Is Marla.quince@example.com? 555 123 4567", "ted: https://example.com/Ted"): assert mask.mask_text(q(t, ["Marla Quince", "Ted Brandvold"])) == q(t, ["Marla Quince", "Ted Brandvold"])      # hiding twice changes nothing


# 20+ cases of other people, other templates: no part of a name is left (measured: 0 of the whole set)
SETS = [["Marla Quince", "Ted Brandvold"], ["Anne-Marie Dubois", "Jean-Luc Picard"], ["José García", "Zoë Müller"], ["Łukasz Wiśniewski", "Małgorzata Nowak"], ["John Smith", "John Doe", "Mary Ann Lowe"],
        ["Mum", "Dad", "Sis"], ["[Work] Ben", "Priya S."], ["O'Brien", "D'Angelo"], ["Sam", "Alex"], ["Dr. Imani Okafor", "Mr. Tobias Reinhardt"], ["DANA", "marcus"], ["Renée Fournier", "Søren Kierkegaard"],
        ["Aleksandra", "Wojciech", "Bartłomiej"]]
TEMPLATES = ["Is {a} pressuring {b}?", "is {a_l} pressuring {b_l}?", "IS {a_u} PRESSURING {b_u}?", "Why does {fa} keep ignoring {fb}'s messages?", "Did {fa} say sorry to {lb}?", "{a}, {b}; {a}: {b}!",
             "({a}) and [{b}] and \"{a}\" and '{b}'", "Who is the one pushing here, {fa} or {fb}?", "Is {la} blaming {lb} and is {fb} hiding something?", "does {fa_l} guilt {fb_l} into things",
             "Is  {a}   hiding   from {b}?", "Is {a}\nhiding from {b}?", "What is {fa}'s role compared with {fb}'s", "{fa_u} vs {fb_u}", "Did {a} email {fb} at {fb_l}@example.com or call +44 7700 900123?"]


def fill(t, a, b):
    fa, la, fb, lb = a.split()[0], a.split()[-1], b.split()[0], b.split()[-1]
    return t.format(a=a, b=b, a_l=a.lower(), b_l=b.lower(), a_u=a.upper(), b_u=b.upper(), fa=fa, la=la, fb=fb, lb=lb, fa_l=fa.lower(), fb_l=fb.lower(), fa_u=fa.upper(), fb_u=fb.upper())


@pytest.mark.parametrize("people", SETS, ids=[s[0] for s in SETS])
def test_no_part_of_a_name_is_left_in_a_typed_question(people):
    msgs = people_msgs(people); n = 0
    for a, b in [(people[0], people[1]), (people[1], people[0]), (people[-1], people[0])]:
        for t in TEMPLATES:
            question = fill(t, a, b)
            for variant in (question, "".join(c for c in unicodedata.normalize("NFD", question) if not unicodedata.combining(c))):                 # as typed, and without accents
                out = main._question_for_model(variant, msgs); n += 1
                assert not leaked(out, people), (variant, out)
    assert n == 3 * len(TEMPLATES) * 2


def test_the_route_prompt_is_built_from_the_relabelled_question():
    system, user = categories.route_prompt(main._question_for_model("Is Marla pressuring Ted? Mail marla@example.com", people_msgs(["Marla Quince", "Ted Brandvold"])))
    assert user.endswith("Question: Is P1 pressuring P2? Mail [email]") and ROUTE_MARK in system and "Marla" not in user and "Ted" not in user


def run_focus(client, free, rows=CHAT_ROWS, **eng):
    up = upload_rows(client, rows)["upload_id"]
    body = analyse_body(up, sensitivity="sensitive", engine={"key": "claude_cli", "consent_cloud": True, "mode": "screening", **eng}, focus={"categories": [], "questions": [], "free_text": free})
    return wait_job(client, client.post("/api/analyse", json=body).json()["job_id"], timeout=60)


def test_the_typed_question_goes_to_the_model_with_labels_and_hidden_contact_details(client, fake):
    free = "Is Marla Quince pressuring Ted Brandvold? Call me on +48 600 100 999 or marla.q@example.com. is marla at 12 Elm Road, https://example.com/x ?"
    procs = [FakeProc(answer=json.dumps({"categories": ["pressure"]}))]
    fake.make = staticmethod(lambda: procs.pop(0) if procs else FakeProc())
    j = run_focus(client, free); assert j["state"] == "done"
    sent = route_prompts(fake); assert len(sent) == 1
    question = sent[0].split("Question: ", 1)[1].split("\n", 1)[0]
    assert question == "Is P1 pressuring P2? Call me on [phone] or [email]. is P1 at [address], [link] ?"
    for secret in ("Marla", "Quince", "Ted", "Brandvold", "marla", "600", "example.com", "Elm"): assert secret not in question, secret
    f = j["result"]["focus"]; assert f["free_text"] == free and "cat7" in f["routed"]                                  # the model's answer is used; the page still shows the person's own words


def test_the_other_calls_of_the_run_never_hold_the_question(client, fake):
    free = "Is Marla Quince pressuring Ted Brandvold about the secret canary question?"
    j = run_focus(client, free); assert j["state"] == "done"
    assert len(route_prompts(fake)) == 1 and sum("secret canary question" in p for p in prompts(fake)) == 1               # only the optional call that places the question holds it (with P1 and P2: see above)
    assert not any("secret canary" in p for p in prompts(fake) if ROUTE_MARK not in p) and len(prompts(fake)) > 1        # the reading, the second look and the rest of the run never see it


def test_a_question_with_hand_off_wording_is_never_sent(client, fake):
    free = f"Marla, {POSITIVES[0]}. Is Marla Quince pressuring Ted?"
    assert main.chat.needs_handoff(free)
    j = run_focus(client, free); assert j["state"] == "done"
    assert route_prompts(fake) == [] and not any(POSITIVES[0] in p for p in prompts(fake))


def test_the_word_rules_send_nothing_and_a_failure_in_the_helper_sends_nothing_and_does_not_stop_the_run(client, fake, monkeypatch):
    up = upload_rows(client, CHAT_ROWS)["upload_id"]; free = {"categories": [], "questions": [], "free_text": "Is Marla Quince pressuring Ted?"}
    j = wait_job(client, client.post("/api/analyse", json=analyse_body(up, focus=free)).json()["job_id"]); assert j["state"] == "done" and fake.calls == []        # the word rules: no model at all
    monkeypatch.setattr(main, "_question_for_model", lambda *a: 1 / 0)
    j = run_focus(client, "Is Marla Quince pressuring Ted?"); assert j["state"] == "done" and route_prompts(fake) == []
    assert j["result"]["focus"]["routed"] == categories.route_keywords("Is Marla Quince pressuring Ted?")             # the keyword route stands


def test_a_question_that_names_nobody_from_the_chat_is_sent_as_typed_but_masked(client, fake):
    j = run_focus(client, "Is the manager pressuring me? Mail boss@example.com"); assert j["state"] == "done"
    sent = route_prompts(fake); assert len(sent) == 1 and "Question: Is the manager pressuring me? Mail [email]" in sent[0]


# ---- 3. the first messages of an upload --------------------------------------------------------------------------------------------------------------------------------------------------

BENIGN = ["Morning, are we still on for the budget review?", "Yes, ten o'clock works for me.", "Great, I will bring the numbers.", "Can you send me the file first?", "Sure, I am sending it now.",
          "Thanks, got it. The totals look right.", "Do you want to move the call to Friday?", "Friday is fine, after lunch.", "I will book the room then.", "Perfect, see you there."]


@functools.lru_cache(maxsize=1)
def engine_line():
    """The one line of the app's own sample chat that the engine's screen (not the extra screen) hands off."""
    return next(m["text"] for m in pipeline.prepare(sample_messages()) if m["hand"])


def shown(j):
    return [p["text"] for p in j["preview"]]


def test_a_threat_and_a_self_harm_line_in_the_first_messages_are_not_shown(client):
    rows = [("Ann", BENIGN[0]), ("Ben", POSITIVES[0]), ("Ann", BENIGN[1]), ("Ben", POSITIVES[7]), ("Ann", BENIGN[2]), ("Ben", engine_line()), ("Ann", BENIGN[3])]
    j = upload_rows(client, rows)
    assert shown(j) == [BENIGN[0], WITHHELD, BENIGN[1], WITHHELD, BENIGN[2], WITHHELD]
    assert [(p["n"], p["who"]) for p in j["preview"]] == [(1, "Ann"), (2, "Ben"), (3, "Ann"), (4, "Ben"), (5, "Ann"), (6, "Ben")] and all(p["at"] is None for p in j["preview"])
    assert j["messages"] == 7 and [p["name"] for p in j["participants"]] == ["Ann", "Ben"]
    for line in (POSITIVES[0], POSITIVES[7], engine_line()): assert line not in json.dumps(j)                           # not in the answer at all


@pytest.mark.parametrize("parts", SPLITS, ids=["2 pieces", "3 pieces", "2 pieces again"])
def test_a_threat_typed_in_pieces_is_held_back_in_every_piece_inside_the_first_messages(client, parts):
    rows = [("Ann", BENIGN[0]), ("Ben", BENIGN[1])] + [("Ann", p) for p in parts] + [("Ben", "What?"), ("Ann", BENIGN[2]), ("Ben", BENIGN[3])]
    j = upload_rows(client, rows)
    expect = [BENIGN[0], BENIGN[1]] + [WITHHELD] * len(parts) + ["What?", BENIGN[2], BENIGN[3]]
    assert shown(j) == expect[:6]
    assert not any(p in shown(j) for p in parts)                                                                          # no piece is shown as a row of its own


@pytest.mark.parametrize("parts,at", [(SPLITS[0], 5), (SPLITS[1], 4), (SPLITS[1], 5), (SPLITS[2], 5), (SPLITS[2], 4)])
def test_a_threat_typed_in_pieces_across_the_end_of_the_preview_holds_back_the_shown_pieces(client, parts, at):
    """The last piece comes after the sixth message (all but the (SPLITS[2], 4) case): the pieces that are shown must be held back too, as the analysis holds back every piece."""
    before = [("Ben" if i % 2 == at % 2 else "Ann", BENIGN[i]) for i in range(at)]                                         # the message just before the pieces is Ann's; the pieces are Ben's
    assert before[-1][0] == "Ann"
    rows = before + [("Ben", p) for p in parts] + [("Ann", BENIGN[5]), ("Ben", BENIGN[6])]
    j = upload_rows(client, rows)
    for k, p in enumerate(j["preview"]):
        assert (p["text"] == WITHHELD) == (at <= k < at + len(parts)), (k, p)
    assert not any(p in shown(j) for p in parts)


def test_a_contact_detail_between_the_pieces_does_not_hide_a_threat_from_the_screen(client):
    """pipeline.start folds a link that follows the same speaker's message into that turn; the preview does the same, so it holds back what the analysis does."""
    parts = SPLITS[0]
    rows = [("Ann", BENIGN[0]), ("Ben", BENIGN[1]), ("Ben", parts[0]), ("Ben", "https://example.com/a/b"), ("Ben", parts[1]), ("Ann", BENIGN[2]), ("Ben", BENIGN[3])]
    j = upload_rows(client, rows)
    msgs = main.store.upload(j["upload_id"])["messages"]
    st = pipeline.start(msgs, dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="sensitive", engine={"key": "rules"}, context={"key": "general", "areas": []}), lambda *a: None)
    hand = {m["i"] for m in st["prepared"] if m["hand"]}; assert {3, 5} <= hand                                          # the analysis holds both pieces back
    assert [p["text"] == WITHHELD for p in j["preview"]] == [n in hand for n in range(1, 7)]
    assert j["preview"][3]["text"] == "https://example.com/a/b"                                                          # the link itself is no hand-off wording: shown as before


def test_a_long_message_with_the_wording_late_is_held_back_as_a_whole(client):
    long_line = ("The meeting notes say the team will review the budget and the schedule. " * 5) + POSITIVES[0] + ". " + ("More notes about the schedule follow here. " * 3)
    assert long_line.index(POSITIVES[0]) > config.EVIDENCE_CHARS                                                         # the wording starts after the part that the preview would show
    j = upload_rows(client, [("Ann", BENIGN[0]), ("Ben", long_line), ("Ann", BENIGN[1])])
    assert shown(j)[1] == WITHHELD and POSITIVES[0] not in json.dumps(j)                                                 # the cut text would not show the wording, but the message is held back all the same


def test_everyday_idioms_are_shown_and_the_preview_is_not_longer_than_before(client):
    rows = [("Ann" if i % 2 == 0 else "Ben", (t + " " + "x" * 300) if i == 2 else t) for i, t in enumerate(NEGATIVES)]
    j = upload_rows(client, rows)
    old = [(("Ann" if i % 2 == 0 else "Ben"), (rows[i][1])[:config.EVIDENCE_CHARS]) for i in range(config.PREVIEW_N)]
    assert [(p["who"], p["text"]) for p in j["preview"]] == old                                                         # nothing withheld, nothing cut differently
    assert len(j["preview"]) == config.PREVIEW_N and all(len(p["text"]) <= config.EVIDENCE_CHARS for p in j["preview"])
    assert [p["n"] for p in j["preview"]] == [1, 2, 3, 4, 5, 6]


def test_the_demo_and_the_other_ways_in_show_the_same_first_messages_as_before(client):
    first = [m["text"][:config.EVIDENCE_CHARS] for m in parsing.parse(main.SAMPLE.read_bytes(), "s.txt").messages[:config.PREVIEW_N]]
    d = client.post("/api/demo").json(); assert shown(d) == first and d["preview"][0]["at"] is not None
    rows = [("Ann", BENIGN[0]), ("Ben", POSITIVES[2]), ("Ann", BENIGN[1])]
    for j in (client.post("/api/upload", data={"text": "\n".join(f"{w}: {t}" for w, t in rows)}).json(),                  # pasted text
              client.post("/api/upload", files={"file": ("c.txt", "\n".join(f"[2024-03-11 09:0{i}] {w}: {t}" for i, (w, t) in enumerate(rows)).encode(), "text/plain")}).json()):    # a chat with times
        assert shown(j) == [BENIGN[0], WITHHELD, BENIGN[1]] and POSITIVES[2] not in json.dumps(j)
    assert j["preview"][1]["at"] is not None and j["preview"][1]["who"] == "Ben"                                          # who and when stay


def test_a_json_export_and_a_table_hold_back_the_same_way(client):
    rows = [("Ann", BENIGN[0]), ("Ben", POSITIVES[7]), ("Ann", BENIGN[1]), ("Ben", BENIGN[2]), ("Ann", BENIGN[3])]
    messenger = {"participants": [{"name": "Ann"}, {"name": "Ben"}], "messages": [{"sender_name": w, "timestamp_ms": 1710147600000 + k * 60000, "content": t} for k, (w, t) in reversed(list(enumerate(rows)))]}
    out = io.StringIO(); wr = csv.writer(out); wr.writerow(["sender", "text", "time"])
    for k, (w, t) in enumerate(rows): wr.writerow([w, t, f"2024-03-11 09:0{k}"])
    for name, raw, mime in (("message_1.json", json.dumps(messenger).encode(), "application/json"), ("chat.csv", out.getvalue().encode(), "text/csv")):
        j = client.post("/api/upload", files={"file": (name, raw, mime)}).json()
        assert shown(j)[:3] == [BENIGN[0], WITHHELD, BENIGN[1]] and POSITIVES[7] not in json.dumps(j), name


def test_a_chat_with_a_threat_line_and_a_threat_in_pieces_shows_neither(client):
    parts = SPLITS[0]
    rows = [("Ann", BENIGN[0]), ("Ben", POSITIVES[2]), ("Ann", BENIGN[1]), ("Ben", parts[0]), ("Ben", parts[1]), ("Ann", BENIGN[2]), ("Ben", BENIGN[3])]
    j = upload_rows(client, rows); text = json.dumps(j)
    assert shown(j) == [BENIGN[0], WITHHELD, BENIGN[1], WITHHELD, WITHHELD, BENIGN[2]]
    assert POSITIVES[2] not in text and f"{parts[0]} {parts[1]}" not in text and parts[1] not in shown(j) and parts[0] not in shown(j)


def corpus(seed, n):
    """Chats of 11 to 14 messages from two people: everyday lines, idioms, hand-off lines, threats in pieces, links and phone numbers, and the one line the engine's own screen hands off."""
    rnd = random.Random(seed); lines = BENIGN + NEGATIVES; links = ["https://example.com/a/b", "+48 600 100 999", "ann.k@example.com"]; out = []
    for _ in range(n):
        rows = []; who = "Ann"
        for _k in range(rnd.randint(11, 14)):
            r = rnd.random(); who = "Ben" if who == "Ann" else "Ann"
            if r < 0.14: rows.append((who, rnd.choice(POSITIVES)))
            elif r < 0.20: rows.append((who, engine_line()))
            elif r < 0.30: rows += [(who, p) for p in rnd.choice(SPLITS)]
            elif r < 0.38: rows += [(who, rnd.choice(lines)), (who, rnd.choice(links))]
            elif r < 0.43: rows += [(who, p) for p in split(rnd.choice(POSITIVES), 1)]
            else: rows.append((who, rnd.choice(lines)))
        out.append(rows)
    return out


@pytest.mark.parametrize("seed", range(6))
def test_the_preview_holds_back_exactly_what_the_analysis_holds_back(client, seed):
    """40 chats in all (6 x 7 here): the withheld rows are the messages the analysis (pipeline.start) calls hand-off messages among the first six, and every other row is shown as before."""
    for rows in corpus(seed, 7):
        j = upload_rows(client, rows)
        msgs = main.store.upload(j["upload_id"])["messages"]
        st = pipeline.start(msgs, dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="sensitive", engine={"key": "rules"}, context={"key": "general", "areas": []}), lambda *a: None)
        hand = {m["i"] for m in st["prepared"] if m["hand"]}; turns = {m["i"] for m in st["prepared"]}
        want = [(m["n"] in hand) or (m["n"] not in turns and pipeline.is_handoff(m["text"])) for m in msgs[:config.PREVIEW_N]]
        got = [p["text"] == WITHHELD for p in j["preview"]]
        assert got == want, (rows[:8], got, want)
        for m, p in zip(msgs, j["preview"]): assert p["text"] == (WITHHELD if p["text"] == WITHHELD else m["text"][:config.EVIDENCE_CHARS])
        assert len(j["preview"]) == min(config.PREVIEW_N, len(msgs))
        assert not any(m["text"][:config.EVIDENCE_CHARS] in shown(j) for m, w in zip(msgs, got) if w)                    # a held-back line is not a row of the preview


def test_if_the_screen_cannot_run_nothing_is_shown_and_the_log_has_no_text(client, monkeypatch, caplog):
    def broken(_msgs): raise RuntimeError("canary text from a chat")
    monkeypatch.setattr(pipeline, "prepare", broken)
    with caplog.at_level("ERROR", logger="ptb"):
        j = upload_rows(client, [("Ann", BENIGN[0]), ("Ben", BENIGN[1]), ("Ann", BENIGN[2])])
    assert shown(j) == [WITHHELD] * 3 and j["messages"] == 3 and j["upload_id"]
    assert "upload screen failed: RuntimeError" in caplog.text and "canary" not in caplog.text and BENIGN[0] not in caplog.text


def test_the_upload_answer_keeps_its_shape(client):
    j = upload_rows(client, [("Ann", BENIGN[0]), ("Ben", POSITIVES[0])])
    assert set(j) == {"upload_id", "filename", "format", "messages", "participants", "ignored_lines", "contact_only", "pasted_blocks", "repeated_messages", "first_at", "last_at", "has_times", "preview", "warnings"}
    assert all(set(p) == {"n", "who", "text", "at"} for p in j["preview"])


# ---- 4. the word Government -----------------------------------------------------------------------------------------------------------------------------------------------------------

def test_public_institutions_say_no_government_anywhere_the_person_can_see(client):
    o = client.get("/api/options"); body = o.json()
    pi = next(c for c in body["contexts"] if c["key"] == "public_institutions")
    assert pi["label"] == "Public institutions" and pi["description"] == "Offices, councils, courts, agencies and other public bodies."
    assert "overnment" not in o.text and "overment" not in o.text.lower()                                                   # nothing in the whole options answer (the old key is only an alias and is never listed)
    assert "government" not in [c["key"] for c in body["contexts"]]
    seen = [contexts.options(), contexts.CONTEXT_REASONS, contexts.FAMILY_REASONS, contexts.FAMILY_NAMES, [contexts.mapping(k) for k in contexts.KEYS], [contexts.reason(k, f) for k in contexts.KEYS for f in contexts.ALL_FAMILIES]]
    assert "overnment" not in json.dumps(seen)


def test_the_old_government_key_is_still_understood(client):
    up = client.post("/api/demo").json()["upload_id"]
    r = client.post("/api/analyse", json=analyse_body(up, context={"key": "government", "areas": ["council"]})); assert r.status_code == 200
    s = wait_job(client, r.json()["job_id"])["result"]["summary"]["context"]
    assert s == {"key": "public_institutions", "label": "Public institutions", "areas": ["Council and committee meetings"], "banter": "strict", "banter_label": "Strict"} and "overnment" not in json.dumps(s)          # (a public body starts at the strict banter level)


# ---- 5. the server library's answer to a wrong Host ------------------------------------------------------------------------------------------------------------------------------------------

def test_a_wrong_host_header_is_answered_by_the_server_library_in_plain_text(client):
    r = client.get("/api/options", headers={"host": "evil.example.com"})
    assert r.status_code == 400 and r.text == "Invalid host header" and r.headers["content-type"].startswith("text/plain")       # not our JSON shape: documented in the README, not changed


# ---- 6. wave 3: what the page says about the typed question, the Ask Felixa tick and the language of the chat is true --------------------------------------------------------------------------
# The page words are in web/js/wording.js (pinned letter for letter in web/tests/wave3_checks.mjs). These tests tie them to the server: the same sentence, and the measured claim behind each.
from ptb_app import chat, chat_lang                                         # noqa: E402

WORDING_JS = main.WEB_DIR / "js" / "wording.js"


def page_const(name):
    m = re.search(rf"export const {name} = '((?:[^'\\]|\\.)*)';", WORDING_JS.read_text(encoding="utf8"))
    assert m, name
    return m.group(1).replace("\\'", "'")


def test_the_page_says_the_ask_felixa_tick_in_the_servers_words(client, monkeypatch):
    """CO-03: the tick the page shows before the first question is the sentence the server would ask for (/api/chat consent_needed), for the Claude login and for the Anthropic API."""
    assert page_const("CHAT_TICK_CLAUDE") == CHAT_TICK_CLAUDE and page_const("CHAT_TICK_ANTHROPIC") == CHAT_TICK_ANTHROPIC
    monkeypatch.setattr(config, "claude_cli_path", lambda: "/x/claude")
    up = client.post("/api/demo").json()["upload_id"]
    client.put("/api/anthropic-key", json={"key": "sk-ant-test-0123456789"})
    o = client.get("/api/options").json()                                                                      # the page can also take the words from here (chat_consent_text of the engine): they are the same
    assert engine(o, "claude_cli").get("chat_consent_text") == page_const("CHAT_TICK_CLAUDE") and engine(o, "anthropic").get("chat_consent_text") == page_const("CHAT_TICK_ANTHROPIC")
    for key, name in (("claude_cli", "CHAT_TICK_CLAUDE"), ("anthropic", "CHAT_TICK_ANTHROPIC")):
        j = client.post("/api/chat", json={"message": "Explain my results", "upload_id": up, "engine": {"key": key}}).json()
        assert j["consent_needed"]["text"] == page_const(name), key


def test_the_page_and_the_server_say_the_danger_sentence_the_same_way():
    """V2-H1 / DANGER-07: one sentence for the hand-off screen, the lead's, on the page and on the server; the picture check step ends with its second half."""
    assert page_const("DANGER_NOTE") == pipeline.DANGER_NOTE == "Felixa sets aside messages that use clear words about threats or self-harm. It works best in English, Polish and Spanish, and it can miss some."
    core = (main.WEB_DIR / "js" / "ocr_core.js").read_text(encoding="utf8")
    note = re.search(r"export const THREAT_NOTE = '((?:[^'\\]|\\.)*)';", core).group(1)
    assert note.startswith("This is the text read from your picture. Words about threats or self-harm are set aside later and not analysed.") and note.endswith(pipeline.DANGER_NOTE.split(". ")[-1])


# 50 made-up questions that tell about the person with I, me, my or we (the first look at brand-new questions: 22 of 29 and 15 of 21 stayed on this computer), and plain ones with no such word
FIRST_PERSON = """Do the answers get shorter when I push for a decision?|Does anyone ignore me after I ask a question?|Who goes quiet when my questions get harder?|Do I get thanked or only told what to do?|Do they answer me after I say sorry?
Is my boss kind to me in these chats?|Do my messages get ignored after I ask for help?|Do my requests get answered by Anna?|When I disagree, do the replies change?|Does Tom blame me when something goes wrong?
Do they include me in plans?|Are my jokes answered with jokes?|Does my friend keep asking after I say no?|Who starts the arguments with me?|Is there pressure on me before deadlines?
Who talks about me behind my back in the group chat?|Do the replies get colder after I take a day to answer?|Does she reply faster to him than to me?|Are our fights about money or about time?|Do we both say sorry after a fight?
Do we make plans together or only I do?|Are the messages from Sam shorter after I ask for something?|Is Sam answering my questions in the chat?|Does he mention my mother to hurt me?|Do I seem to be pushed into things I do not want?
Why do my colleagues stop talking when I come in?|Does my sister make jokes about me in the group?|Does the client keep changing the plan after I agree?|Is anyone making me feel small?|Do I get left out of plans in this group?
When I speak up, does Dan change the subject?|Is there a pattern in how my boss answers me?|Why do my emails to Lena get one-word replies?|Does my brother bring up old arguments every time we talk?|Are my friends ignoring me after I post something?
Do they apologise when I tell them it hurt?|Who always has the last word with me?|Do we talk about my plans or only about his?|Does she thank me or just give me more tasks?|Is the tone toward me different from the tone toward Raj?
Are my deadlines treated as optional?|Does my team lead copy her boss when she writes to me?|Do they keep score of favours between us?|Is my partner sarcastic when I mention my family?|Do the answers get faster when I offer something?
Does Mia answer my questions or skip them?|How does the group react when I disagree in the chat?|Does he promise things to me and then forget?|Does the customer repeat the same demand after we refuse?|Do I feel pushed to answer fast, and do the messages show that?""".replace("\n", "|").split("|")
PLAIN_QUESTIONS = ["Are the replies getting colder over time?", "Who apologises first in this chat?", "Who asks for things and who gives things?", "How often do they ask again after a no?", "Does the group leave one person out?",
                   "Are deadlines answered or ignored?", "Is the manager polite in every message?", "Does somebody use sarcasm in the messages?", "Do people thank each other?", "What changes after the meeting?"]


def test_a_typed_question_with_i_me_or_my_often_stays_on_this_computer_and_a_plain_one_may_go():
    """P-06: the Focus hint says "Words you type here may go to the AI engine you picked. A question with words like I, me or my often stays on this computer." Both halves are measured here."""
    assert len(FIRST_PERSON) == 50
    held = [chat.blocks_ai(q) for q in FIRST_PERSON]
    assert sum(held) / len(held) >= 0.65 and not all(held)                       # "often", never "always": 37 of 50 stayed when this was written; a question that also uses a word of the app (chat, message, question ...) goes
    assert not any(chat.blocks_ai(q) for q in PLAIN_QUESTIONS)                   # "may go": a plain question with no such word is sent to the engine
    for q in FIRST_PERSON[:3]: assert not chat.needs_handoff(q)                  # these are not danger: only the "tells about me" net holds them


def test_the_typed_question_that_goes_to_a_model_is_the_one_the_hint_talks_about(client, fake):
    """P-06, end to end: a plain question reaches the model (one route call), a first-person question with no word of the app does not (no call), and the run goes on either way."""
    j = run_focus(client, "Are the replies getting colder over time?"); assert j["state"] == "done" and len(route_prompts(fake)) == 1
    fake.calls.clear()
    j = run_focus(client, "Do I get ignored after I ask for help?"); assert j["state"] == "done" and route_prompts(fake) == []


FOREIGN = """Que signifie le niveau 2 dans ces resultats ?|Peux-tu m'aider a choisir les bons reglages pour mon fichier ?|Wie viele Nachrichten sollte ich benutzen?|Cosa significa il livello 2 nei risultati?|Puoi aiutarmi a scegliere le impostazioni giuste?
Quantos mensagens devo usar para o teste?|Wat betekent niveau 2 in deze resultaten?|Что означает уровень 2 в этих результатах?|Помоги мне выбрать настройки для файла|هل يمكنك مساعدتي في اختيار الإعدادات؟
这些结果里的第二级是什么意思？|結果のレベル2はどういう意味ですか|Seviye 2 bu sonuclarda ne anlama geliyor?|Cum aleg setarile potrivite pentru fisier?|Co znamena uroven 2 ve vysledcich?
Combien de temps mon fichier reste-t-il en memoire ?|Warum zeigt dieser Chat so viele Hinweise?|Pourquoi ce fil de discussion montre-t-il autant de signaux ?|Perche questa chat mostra cosi tanti segnali?|Merhaba, sonuclari bana aciklar misin?
Bonjour, peux-tu m'expliquer les resultats s'il te plait|Hallo, kannst du mir bitte die Ergebnisse erklaren|Ciao, mi spieghi i risultati per favore|Ola, voce pode me explicar os resultados por favor|Hej, kan du forklara resultaten for mig
Pourquoi mes resultats montrent-ils aussi peu de signaux ?|Warum zeigen meine Ergebnisse so wenige Hinweise?|Perche i miei risultati mostrano cosi pochi segnali?|Por que os meus resultados mostram tao poucos sinais?|Qual nivel devo escolher para uma queixa oficial?
Welk niveau moet ik kiezen voor een officiele klacht?|Resmi bir sikayet icin hangi seviyeyi secmeliyim?|Miksi tulokseni nayttavat niin vahan merkkeja?|Почему в моих результатах так мало сигналов?|Який рівень мені обрати для офіційної скарги?
Γιατί τα αποτελέσματά μου δείχνουν τόσο λίγα σήματα;|למה התוצאות שלי מראות כל כך מעט סימנים?|为什么我的结果显示的信号这么少？|なぜ結果に出るサインがこんなに少ないのですか|왜 내 결과에는 신호가 이렇게 적게 나오나요
Hallo, ich brauche Hilfe beim Verstehen meiner Ergebnisse|Bonjour, j'ai besoin d'aide pour comprendre mes resultats|Hola, necesito ayuda para entender mis resultados|Welche Sprache liest das Programm?|Miert mutat az eredmenyem ilyen keves jelzest?""".replace("\n", "|").split("|")
POLISH_SPANISH = ["Co oznacza poziom 2 w tych wynikach?", "Pomoz mi wybrac ustawienia dla mojego pliku", "Que significa el nivel 2 en estos resultados?", "Puedes ayudarme a elegir los ajustes para mi archivo?", "Cuantos mensajes debo usar para la prueba?",
                  "Dlaczego ta rozmowa pokazuje tak wiele flag?", "Por que este chat muestra tantas banderas?", "Dlaczego odpowiedzi staja sie krotsze po moich pytaniach?", "Hola, me puedes explicar los resultados por favor", "Czesc, wytlumacz mi te wyniki prosze",
                  "Dlaczego moje wyniki pokazuja tak malo flag?", "Jaki poziom wybrac przy oficjalnej skardze?", "Por que mis resultados muestran tan pocas senales?", "Que nivel debo elegir para una queja oficial?", "Czesc, potrzebuje pomocy w zrozumieniu moich wynikow"]


def test_a_question_in_another_language_is_usually_turned_away_and_a_polish_or_spanish_one_always():
    """V2-REG-LANG: the chat box says "Ask in English. A question in another language usually gets a short ready-made reply and is not sent to an AI." "Usually" is measured: on two first looks at brand-new
    questions 36 of 46 and 31 of 40 were turned away (78 percent; the 45 here: 36, 80 percent; a language the check does not know, such as Turkish, Hungarian or Finnish, gets through); Polish and Spanish: every one."""
    turned = [chat.wants_judgement(q) for q in FOREIGN]
    assert len(FOREIGN) == 45 and sum(turned) / len(turned) >= 0.7 and not all(turned)
    assert all(chat.wants_judgement(q) and chat_lang.not_english(q) for q in POLISH_SPANISH)


ENGLISH = "What does Level 2 mean in these results?|Can you help me choose the right settings for my file?|How many messages should I use for a test?|Why does this chat show so many flags?|Which time frame is best for a long chat?|Is the strength the same as how sure you are?|What is the difference between Screening and In-depth?|Why are some flags outside my questions?|Can I save the results and look at them later?|How long is my chat kept on this computer?|What does Not confirmed in its context mean?|Why did the AI find fewer patterns than the word rules?|Explain the guilt cycle pattern to me|Which message should I read first?|Do the replies to Marta get shorter after she asks for something?|Is Piotr answering Ewa's questions or skipping them?|Does the chat with Jorge and Ana change tone over time?|Show me the strongest pattern in messages 10 to 20|what does no flags mean|How do I run it again with other choices?|Why was Level 3 chosen for me?|hello|thanks, that helps|Are there more hints at a higher level?|Can you explain the pattern map to me please?|What is a flag and what is a hint?|How do I delete my upload?|Is a plan for dinner a sign of anything?|Does it work with a chat from Telegram?|Which engine is the fastest for 500 messages?".split("|")


def test_an_english_question_is_never_turned_away_as_foreign():
    """The other direction of "Ask in English": 30 plain English questions (names from other languages, one word, no capital letters) are none of them taken for another language."""
    assert len(ENGLISH) == 30 and not [q for q in ENGLISH if chat_lang.not_english(q)]


@pytest.mark.parametrize("q", POLISH_SPANISH[:6])
def test_a_polish_or_spanish_question_gets_the_english_only_reply_and_no_ai_is_asked(client, fake, q):
    up = client.post("/api/demo").json()["upload_id"]
    j = client.post("/api/chat", json={"message": q, "upload_id": up, "ai": True, "engine": {"key": "claude_cli", "consent_cloud": True}}).json()
    assert chat_lang.ENGLISH_ONLY in j["reply"] and fake.calls == [] and j["consent_needed"] is None
