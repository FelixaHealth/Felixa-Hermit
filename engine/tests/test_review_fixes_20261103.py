"""What the independent reviewers of 2026-11-03 found and what was fixed, one test each (made-up chats only; the AI is a pretend Anthropic transport)."""
from __future__ import annotations
import json, re

from conftest import analyse_body, wait_job
from test_tracks_ai import api_chat, mocked_anthropic

from ptb_app import incognito, pipeline


def test_incognito_gives_the_names_the_labels_the_prompts_use_after_a_volume_cut(client, monkeypatch):
    """The names are swapped for P1, P2 from the order of the speakers in the messages the run reads, as the lines of the prompts are labelled (the whole upload had Anna first, so Cara became P3 while the prompt called her P2)."""
    lines = ["Anna: hello everyone", "Anna: is anyone there?"] + [f"Bob: thanks for the update {i}" if i % 2 else f"Cara: Bob, I said that in the other meeting {i}" for i in range(40)]
    sent = mocked_anthropic(monkeypatch); up = api_chat(client, "\n".join(lines))
    b = analyse_body(up, engine={"key": "anthropic", "model": "claude-haiku-5-5", "consent_cloud": True, "mode": "screening", "incognito": True}, tracks=["conflict"], volume={"mode": "last", "n": 20})
    r = client.post("/api/analyse", json=b); assert r.status_code == 200, r.text; assert wait_job(client, r.json()["job_id"])["state"] == "done"
    prompts = " ".join(json.dumps(x) for x in sent)
    assert "Bob" not in prompts and "Cara" not in prompts and "P3" not in prompts                         # nobody in the messages that are read is called P3, and no name is left
    tracks = [json.dumps(x).replace("\\n", "\n") for x in sent if "CONVERSATION START" in json.dumps(x)]; assert tracks                     # the Tracks pass labels the speakers P1, P2 in the order they first write in the messages that are read
    assert any("P1: P2, I said that in the other meeting" in t for t in tracks)                              # Cara writes first there (P1) and names Bob (P2): the name inside the line has the label of the person it names


def test_incognito_build_uses_the_messages_it_is_given():
    msgs = [{"who": "Bob", "text": "hi Cara", "t": None}, {"who": "Cara", "text": "hi Bob", "t": None}]
    swap = incognito.build(msgs)
    assert swap("Cara said hi to Bob") == "P2 said hi to P1"


def test_incognito_swaps_a_name_shouted_in_capitals_and_a_name_with_an_apostrophe_s_but_not_small_letters():
    """A name found once is hidden when it is shouted (ANNA) and when it has 's. Small letters are left: a first name can also be an ordinary word of the instructions (mark, rose, bill), and the swap is made on the whole prompt."""
    msgs = [{"who": "Bob", "text": "I met Anna and Sarah at the bar", "t": None}, {"who": "Cara", "text": "ok", "t": None}]
    swap = incognito.build(msgs)
    assert swap("ANNA is nice. SARAH left. Anna's sister. Sarah's bag. BOB and Bob") == "[name] is nice. [name] left. [name]'s sister. [name]'s bag. P1 and P1"
    assert swap("anna said hi") == "anna said hi"                                                        # the known limit: a name in small letters stays
    assert swap("the annals of the barn") == "the annals of the barn"                                   # only the whole word
