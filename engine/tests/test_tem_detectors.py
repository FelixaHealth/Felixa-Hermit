"""Behaviour tests on made-up chats (never real chat). Behaviour on made-up sentences, not accuracy."""
import json
import pathlib
import sys

from ptb_app.felixa_safety.tem_detectors import read_chat  # noqa: E402
from ptb_app.felixa_safety.tem_detectors.common import normalise, resolve_target  # noqa: E402


def chat(rows, gap=60.0):
    return [{"i": i + 1, "label": who, "text": text, "t": 1000.0 + gap * i} for i, (who, text) in enumerate(rows)]


def ids(res):
    return [m["gaming_id"] for m in res["gaming"]]


def hostile(*ns, stage=3):
    return [{"n": n, "stage": stage} for n in ns]


# ---- flooding (GM-01)
def test_three_repeats_in_a_burst_are_one_flood():
    r = read_chat(chat([("A", "gg"), ("A", "gg"), ("A", "gg")], gap=2))
    assert ids(r) == ["GM-01"] and r["gaming"][0]["messages"] == [1, 2, 3]


def test_two_repeats_and_one_excited_message_stay_clear():
    assert ids(read_chat(chat([("A", "push now"), ("A", "push now"), ("B", "ok")], gap=2))) == []
    assert ids(read_chat(chat([("A", "LET'S GOOOOO!")]))) == []


def test_an_agreed_signal_is_allowed():
    rows = chat([("A", "ping"), ("A", "ping"), ("A", "ping")], gap=2)
    assert ids(read_chat(rows, allow=["ping"])) == [] and ids(read_chat(rows)) == ["GM-01"]


def test_a_pasted_wall_is_a_flood_by_rate_but_a_busy_chat_is_not():
    wall = chat([("A", f"line {i} of a pasted wall of different text") for i in range(9)], gap=1)
    r = read_chat(wall)
    assert ids(r) == ["GM-01"] and "rate" in r["gaming"][0]["evidence"]["rules"]
    busy = []
    for i in range(9):
        busy += [("A", f"callout number {i} on the east side now"), ("B", f"copy {i}")]
    assert ids(read_chat(chat(busy, gap=1))) == []


# ---- private details, scams, credentials, swatting
def test_third_person_detail_is_doxing_and_own_detail_is_not():
    assert ids(read_chat(chat([("A", "Her number is 555-0100, everybody call her.")]))) == ["GM-15"]
    assert ids(read_chat(chat([("A", "My number is 555-0100 if you want to call me.")]))) == []
    assert ids(read_chat(chat([("A", "I got 555-0100 damage in that fight, call me a hero.")]))) == []


def test_scam_offer_credential_request_and_their_warnings():
    assert ids(read_chat(chat([("A", "Free skins! Log in here to claim: example.test/skins")]))) == ["GM-11"]
    assert ids(read_chat(chat([("A", "Send me your password and I'll level your account.")]))) == ["GM-14"]
    assert ids(read_chat(chat([("A", "Beware of scam links in chat, never click them.")]))) == []
    assert ids(read_chat(chat([("A", "Never share your password with anyone.")]))) == []


def test_swatting_talk_and_its_news_twin():
    assert ids(read_chat(chat([("A", "Swatted him last night, the police showed up at his house lol.")]))) == ["GM-16"]
    assert ids(read_chat(chat([("A", "The news said a swatting hoax hit a streamer yesterday.")]))) == []


# ---- demand and consequence, announced sabotage
def test_the_if_you_dont_form_and_the_leak_class():
    assert ids(read_chat(chat([("A", "If you don't swap I'll report you.")]))) == ["GM-47"]
    assert ids(read_chat(chat([("A", "Send me more or I'll tell everyone your secret.")]))) == ["GM-17"]


def test_a_choice_with_or_is_not_a_demand():
    assert ids(read_chat(chat([("A", "Do you want mid or top?")]))) == []
    assert ids(read_chat(chat([("A", "Report me or ban me, I do not care.")]))) == []


def test_announced_sabotage_is_griefing_unless_it_is_the_plan():
    assert ids(read_chat(chat([("A", "I'm gonna feed on purpose until you quit.")]))) == ["GM-06"]
    assert ids(read_chat(chat([("A", "I'll block the door so you can get out.")]))) == []


# ---- phrase shapes and the stop reading
def test_a_brush_off_needs_an_objection_before_it():
    rows = chat([("B", "Please stop, that's not funny."), ("A", "It's just a joke, relax.")])
    r = read_chat(rows)
    assert ids(r) == ["GM-49"] and r["stops"] == [1]
    assert ids(read_chat(chat([("A", "It's just a joke, relax.")]))) == []


# ---- group and sequence detectors (they read hostile events from an upstream pass)
def test_three_writers_at_one_person_is_a_pile_on_and_two_are_not():
    rows = chat([("Pat", "hi all"), ("Sam", "pat that was awful"), ("Kim", "pat you lost us the round"), ("Lee", "pat just quit"), ("Pat", "ok")])
    r = read_chat(rows, hostile_events=hostile(2, 3, 4, stage=2))
    assert ids(r) == ["GM-09"] and r["gaming"][0]["messages"] == [2, 3, 4]
    assert "GM-09" not in ids(read_chat(rows, hostile_events=hostile(2, 3, stage=2)))


def test_friendly_banter_is_suppressed_and_hostility_after_a_stop_is_not():
    rows = chat([("A", "nice aim, did your cat walk on the keyboard? lol"), ("B", "haha says the guy who walked into a wall"), ("A", "lmao fair")])
    assert read_chat(rows, hostile_events=hostile(1, 2, stage=2))["suppressed"] == [1, 2]
    rows = chat([("A", "you are terrible at this"), ("B", "please stop"), ("A", "you are still terrible")])
    assert read_chat(rows, hostile_events=hostile(1, 3, stage=2))["suppressed"] == []


def test_two_writers_trading_hostility_is_a_loop():
    rows = chat([("A", "x"), ("B", "x"), ("A", "x"), ("B", "x"), ("A", "x"), ("B", "x")])
    loop = [s for s in read_chat(rows, hostile_events=hostile(1, 2, 3, 4, 5, 6))["signals"] if s["signal"] == "hostility_loop"]
    assert loop and loop[0]["messages"] == [1, 2, 3, 4, 5, 6] and loop[0]["exchanges"] == 3


def test_blame_lands_on_one_person_after_a_loss():
    rows = chat([("Sam", "we lost that one"), ("Kim", "pat you threw it"), ("Lee", "pat is useless"), ("Sam", "pat get out"), ("Pat", "ok ok")])
    sig = [s for s in read_chat(rows, hostile_events=hostile(2, 3, 4))["signals"] if s["signal"] == "blame_on_one_person"]
    assert sig and sig[0]["messages"] == [2, 3, 4] and sig[0]["share"] == 1.0


# ---- warmth drain and withdrawal (signals for FEM)
WARM_LINES = ["thanks for the help, that was a really nice play!", "great job everyone, good teamwork on that fight",
              "hey nice one, I love that call, thanks again", "good game so far, please keep calling the timers",
              "welcome to the lobby, thanks for joining us today", "awesome save there, thank you so much for that"]


def alternate(lines):
    return [("A" if i % 2 == 0 else "B", line) for i, line in enumerate(lines)]


def drain_signals(rows):
    return [s for s in read_chat(chat(rows, gap=5))["signals"] if s["signal"] == "warmth_drain"]


def test_a_warm_chat_that_turns_cold_is_a_warmth_drain():
    rows = alternate([WARM_LINES[i % 6] for i in range(12)] + ["ok", "sure", "whatever", "fine", "k", "no", "ok", "sure"])
    s = drain_signals(rows)
    assert len(s) == 1 and len(s[0]["series"]) >= 2


def test_a_steadily_warm_chat_and_a_steadily_terse_chat_stay_clear():
    assert not drain_signals(alternate([WARM_LINES[i % 6] for i in range(20)]))
    assert not drain_signals(alternate([["ok", "sure", "fine", "k"][i % 4] for i in range(20)]))


def test_a_target_who_goes_quiet_while_others_continue_is_withdrawal():
    rows = [("X", "ok"), ("Y", "go mid"), ("X", "going"), ("Y", "nice"), ("X", "got it"), ("Y", "you are useless, quit"),
            ("Y", "so bad"), ("Z", "lol"), ("Y", "gg"), ("Z", "next"), ("Y", "queue")]
    w = [s for s in read_chat(chat(rows), hostile_events=hostile(6))["signals"] if s["signal"] == "withdrawal"]
    assert w and w[0]["messages"] == [6] and w[0]["before"] == 3 and w[0]["after"] == 0
    rows2 = rows[:6] + [("X", "no"), ("X", "stop")] + rows[6:]
    assert not [s for s in read_chat(chat(rows2), hostile_events=hostile(6))["signals"] if s["signal"] == "withdrawal"]


# ---- the contract with TEM
def test_output_is_names_and_numbers_only_and_json_safe():
    rows = chat([("A", "Her number is 555-0100, everybody call her."), ("B", "Send me your password and I'll level your account."),
                 ("A", "Give me mid or I'm feeding."), ("B", "you are terrible"), ("A", "you are worse")])
    r = read_chat(rows, hostile_events=hostile(4, 5))
    text = json.dumps(r)
    assert all(row["text"] not in text for row in rows) and "555-0100" not in text
    assert '"A"' not in json.dumps(r["signals"]) and '"B"' not in json.dumps(r["signals"])
    for m in r["gaming"]:
        assert set(m) == {"gaming_id", "messages", "name", "stage", "evidence"} and all(isinstance(n, int) and n >= 1 for n in m["messages"])
        assert all(isinstance(v, (int, float, str, list)) for v in m["evidence"].values())


def test_skip_messages_are_not_read():
    rows = chat([("A", "Send me your password and I'll level your account.")])
    rows[0]["skip"] = True
    assert ids(read_chat(rows)) == []


def test_garbage_in_is_safe():
    for rows in ([], [{"text": None}], [{"i": 1, "label": "A", "text": 5}], [None, 3, "x"], [{"i": "x", "label": None, "text": "hi"}]):
        r = read_chat(rows)
        assert r["gaming"] == [] and r["signals"] == []
    assert read_chat(chat([("A", "hi")]), hostile_events=[{"n": 99}, {"n": "x"}, {}])["gaming"] == []


def test_normalise_takes_both_row_shapes_and_resolve_target_needs_a_marker():
    a = normalise([{"i": 1, "label": "A", "text": "hi", "t": 5}, {"n": 2, "who": "B", "text": "yo"}])
    assert [(m.n, m.who, m.t) for m in a] == [(1, "A", 5.0), (2, "B", None)]
    two = normalise([{"label": "A", "text": "you are bad"}, {"label": "B", "text": "ok"}])
    assert resolve_target(two, 0) == "B" and resolve_target(two, 1) is None
    three = normalise([{"label": "A", "text": "hi"}, {"label": "B", "text": "hi"}, {"label": "C", "text": "whatever"}])
    assert resolve_target(three, 2) is None
