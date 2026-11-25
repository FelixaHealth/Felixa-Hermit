"""Aliases and renumbered IDs at the door (server/ptb_app/anonymise.py). A made-up chat with made-up names and IDs; every expected value is worked out by hand."""
import copy, json

from ptb_app import anonymise as A

CHAT = [
    {"who": "Anna Kowalska", "text": "hi Tom, call me on +44 7700 900123 or mail anna.k@example.com", "t": 1000.0, "src_id": "9001", "thread": "room-77", "channel": "#gaming-eu", "reply_to": ""},
    {"who": "Tom Becker", "text": "ok Anna, I live at 12 Baker Street", "t": 1060.0, "src_id": "9002", "thread": "room-77", "channel": "#gaming-eu", "reply_to": "9001", "avatar": "http://img.example/tom.png"},
    {"who": "Anna Kowalska", "text": "Maria told me you were rude", "t": 1100.0, "src_id": "9003", "reply_to": "9999", "thread": "room-77"},
    {"who": "Tom Becker", "text": "no", "t": 1120.0, "src_id": "9004", "reply_to": "9003"},
    {"who": "", "text": "", "t": None, "system": True, "_lines": 1, "label": "Anna Kowalska joined"},
]
ORIGINALS = ["Anna", "Kowalska", "Tom", "Becker", "9001", "9002", "9003", "9004", "9999", "room-77", "gaming-eu", "example.com", "7700", "Baker", "Maria", "tom.png"]


def run(**kw): return A.anonymise(CHAT, **kw)


def test_no_original_name_id_or_detail_is_left_anywhere():
    out, rep = run()
    blob = json.dumps([out, rep])
    for o in ORIGINALS: assert o not in blob, o


def test_speakers_are_aliases_in_order_of_first_appearance():
    out, rep = run()
    assert [m["who"] for m in out] == ["P1", "P2", "P1", "P2", ""] and rep["people"] == 2


def test_ids_are_renumbered_by_position_and_replies_follow_them():
    out, rep = run()
    assert [m.get("src_id") for m in out] == ["M1", "M2", "M3", "M4", None]
    assert out[1]["reply_to"] == "M1" and out[3]["reply_to"] == "M3"
    who_of = {m["src_id"]: m["who"] for m in out if m.get("src_id")}
    assert [(m["who"], who_of[m["reply_to"]]) for m in out if m.get("reply_to")] == [("P2", "P1"), ("P2", "P1")]          # P2 answered P1 twice: the shape of the talk survives
    assert rep["replies_kept"] == 2 and rep["ids_renumbered"] == 4


def test_a_reply_to_a_message_that_is_not_there_or_an_empty_one_is_unknown_not_guessed():
    out, rep = run()
    assert "reply_to" not in out[0] and "reply_to" not in out[2] and rep["replies_unknown"] == 1          # "" is no link; "9999" is not in the chat


def test_threads_and_channels_are_renumbered_and_a_missing_one_stays_missing():
    out, rep = run()
    assert [m.get("thread") for m in out] == ["T1", "T1", "T1", None, None] and [m.get("channel") for m in out] == ["K1", "K1", None, None, None]
    assert rep["threads"] == 1 and rep["channels"] == 1


def test_a_reply_to_a_later_message_is_kept():
    chat = [{"who": "A", "text": "x", "src_id": "b1", "reply_to": "b2"}, {"who": "B", "text": "y", "src_id": "b2"}]
    out, rep = A.anonymise(chat)
    assert out[0]["reply_to"] == "M2" and rep["replies_kept"] == 1


def test_text_is_masked_contact_details_and_names():
    out, _ = run()
    assert out[0]["text"] == "hi P2, call me on [phone] or mail [email]"
    assert out[1]["text"] == "ok P1, I live at [address]"
    assert out[2]["text"] == "[name] told me you were rude"
    assert run(mask_text=False)[0][0]["text"] == CHAT[0]["text"] and run(mask_text=False)[1]["text_masked"] is False


def test_unknown_keys_are_dropped_and_named_and_a_system_line_loses_its_label():
    out, rep = run()
    assert "avatar" not in out[1] and "label" not in out[4] and rep["dropped_keys"] == ["avatar", "label"]
    assert out[4] == {"who": "", "text": "", "t": None, "system": True, "_lines": 1}


def test_the_input_is_not_changed_and_the_same_input_gives_the_same_output():
    before = copy.deepcopy(CHAT)
    a = A.anonymise(CHAT); b = A.anonymise(CHAT)
    assert CHAT == before and a == b


def test_a_duplicate_original_id_maps_to_the_first_message_and_an_empty_chat_is_fine():
    chat = [{"who": "A", "text": "x", "src_id": "d1"}, {"who": "B", "text": "y", "src_id": "d1"}, {"who": "A", "text": "z", "reply_to": "d1"}]
    out, _ = A.anonymise(chat)
    assert [m.get("src_id") for m in out] == ["M1", "M1", None] and out[2]["reply_to"] == "M1"
    assert A.anonymise([]) == ([], {"people": 0, "ids_renumbered": 0, "threads": 0, "channels": 0, "replies_kept": 0, "replies_unknown": 0, "text_masked": True, "dropped_keys": []})


def test_aliases_match_the_labels_the_pipeline_gives_so_nothing_downstream_shifts():
    out, _ = A.anonymise([{"who": "Zed", "text": "a"}, {"who": "Yan", "text": "b"}, {"who": "Zed", "text": "c"}])
    labels = {}
    pipeline_labels = [labels.setdefault(m["who"], f"P{len(labels) + 1}") for m in CHAT if m["who"]]       # the rule in pipeline.py: P<n> by first appearance
    assert pipeline_labels == ["P1", "P2", "P1", "P2"] and [m["who"] for m in out] == ["P1", "P2", "P1"]


def test_a_limit_a_name_in_small_letters_that_is_not_a_speaker_can_stay():
    out, _ = A.anonymise([{"who": "Anna", "text": "hi"}, {"who": "Tom", "text": "maria said hi to you"}])
    assert "maria" in out[1]["text"]                          # documented in the module: the masker can miss a name, the page says so
