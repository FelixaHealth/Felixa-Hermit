"""Name replacement inside message text (server/ptb_app/namepseudo.py). Made-up names only."""
import json, os, time

import pytest

from ptb_app import namepseudo as N


def rep(senders, roster=None, labels=None): return N.build(senders, roster, labels)


def test_sender_name_parts_and_full_name_are_replaced_with_the_label():
    r = rep(["Anna Berg", "Tomas Oyelaran"])
    assert r("Anna Berg said hi to Tomas") == "P1 said hi to P2"
    assert r("ask Berg or Oyelaran") == "ask P1 or P2"


def test_case_possessive_plural_punctuation_and_mentions():
    r = rep(["Anna Berg"])
    assert r("ANNA, anna! (Anna) 'Anna' Anna's idea, Annas car, @Anna and @anna.") == "P1, P1! (P1) 'P1' P1's idea, P1 car, @P1 and @P1."
    assert r("Anna’s") == "P1’s"
    assert r("anna.berg and anna_berg and Anna-Berg") == "P1 and P1 and P1"


def test_diacritics_are_folded_in_both_directions():
    r = rep(["José Quill", "Zoe Fenn"])
    assert r("Jose, JOSÉ, José's and Zoë, ZOE.") == "P1, P1, P1's and P2, P2."
    assert r("Café José!") == "Café P1!"                            # a decomposed accent (e + combining mark) is kept in the rest of the text
    assert r("Straße Zoë") == "Straße P2"                               # a character that folds to two letters does not move the other matches


def test_a_name_inside_another_word_does_not_match():
    r = rep(["Anna Berg"])
    assert r("Hannah and Annabel and bananas and Annals") == "Hannah and Annabel and bananas and Annals"
    assert r("Anna") == "P1"


def test_common_word_part_is_skipped_unless_whole_label_or_roster():
    r = rep(["Mark Stone", "Grace Hale"])
    assert r("Mark my words, Grace, said Stone and Hale") == "Mark my words, Grace, said P1 and P2"
    assert r("Mark Stone and Grace Hale") == "P1 and P2"                              # the full name is always replaced
    whole = rep(["Mark"])
    assert whole("Mark said so") == "P1 said so"                                      # the whole sender label is replaced even though it is a common word
    forced = rep(["Mark Stone"], {"P1": ["Mark"]})
    assert forced("Mark said so") == "P1 said so"


def test_roster_nickname_call_sign_and_role_with_stable_labels():
    roster = {"P7": ["Anna Berg", "Annie"], "MCC-1": ["Houston", "Flight Director"], "CREW-2": ["Falcon 2"], "_note": "ignored"}
    r = rep(["Tomas Oyelaran"], roster)
    assert r("Annie told Houston and the flight director; Falcon 2 copies") == "P7 told MCC-1 and the MCC-1; CREW-2 copies"
    assert r("Flight and Director alone stay") == "Flight and Director alone stay"      # a role is matched as written, not in parts
    assert r("Berg called Tomas") == "P7 called P1"                                    # the person in the roster keeps P7; the others skip it
    assert N.assign_labels(["Tomas Oyelaran", "Anna B."], roster) == {"Tomas Oyelaran": "P1", "Anna B.": "P7"}


def test_same_person_gets_the_same_label_in_two_chats():
    roster = {"P3": ["Anna Berg"], "P4": ["Tomas Oyelaran"]}
    chat1 = [{"who": "Tomas Oyelaran", "text": "hi Anna"}, {"who": "Anna Berg", "text": "hi Tomas"}]
    chat2 = [{"who": "Zed Quarry", "text": "hello Anna"}, {"who": "Anna Berg", "text": "hi Zed"}]
    a, _ = N.mask_messages(chat1, roster); b, _ = N.mask_messages(chat2, roster)
    assert [m["who"] for m in a] == ["P4", "P3"] and a[0]["text"] == "hi P3" and a[1]["text"] == "hi P4"
    assert [m["who"] for m in b] == ["P1", "P3"] and b[0]["text"] == "hello P3" and b[1]["text"] == "hi P1"
    assert N.mask_messages(chat1, roster)[0] == a                                       # the same on a second run


def test_masking_twice_changes_nothing():
    roster = {"P1": ["Anna Berg"], "MCC-1": ["Houston"]}
    once, _ = N.mask_messages([{"who": "Anna Berg", "text": "Houston, Anna here"}, {"who": "Houston", "text": "copy Anna"}, {"who": "Kim Roe", "text": "hi"}], roster)
    twice, _ = N.mask_messages(once, roster)
    assert twice == once and [m["who"] for m in once] == ["P1", "MCC-1", "P2"]


def test_quoted_replies_and_shared_first_names():
    r = rep(["Anna Berg", "Anna Cole"])
    assert r("> Anna Berg wrote: ok\nAnna Cole: no. Anna?") == "> P1 wrote: ok\nP2: no. [name]?"


def test_empty_roster_and_no_senders():
    assert rep([])("Anna Berg said hi") == "Anna Berg said hi"
    assert N.mask_messages([], {})[0] == []
    assert rep(["Anna"], {})("hi Anna") == "hi P1"


def test_nonsense_senders_make_no_names():
    r = rep(["You", "+49 170 5550123", "admin", "", "Bo"])
    assert r("you admin bo 170") == "you admin bo 170"


def test_huge_text_is_fast():
    r = rep(["Anna Berg", "Tomas Oyelaran"], {"MCC-1": ["Houston"]})
    t = "Hello Anna and Zoë, nothing here about Houston. " * 40000
    s = time.time(); out = r(t)
    assert time.time() - s < 10
    assert "Anna" not in out and "Houston" not in out and out.count("P1") == 40000


def test_roster_file_errors_are_loud(tmp_path):
    p = tmp_path / "r.json"; p.write_text(json.dumps({"P2": ["Anna Berg"]}))
    assert N.load_roster(str(p)) == {"P2": ["Anna Berg"]}
    with pytest.raises(ValueError): N.load_roster(str(tmp_path / "missing.json"))
    p.write_text("[1]")
    with pytest.raises(ValueError): N.load_roster(str(p))
    p.write_text(json.dumps({"bad label!": ["x"]}))
    with pytest.raises(ValueError): N.load_roster(str(p))


def test_leak_check_counts_only_and_skips_sentence_starts():
    msgs = [{"who": "Anna Berg", "text": "Hello Anna. Yesterday we met Kepler and Orbit crew. Kepler was late, OK? I think Kepler's fine."},
            {"who": "Tomas Oyelaran", "text": "Monday works. Ask Vesta\nSecond line starts Here"}]
    s, c = N.check_messages(msgs)
    assert c == {"kepler": 2, "orbit": 1, "vesta": 1}
    assert s["names_replaced"] == 1 and s["names_candidates"] == 3 and s["names_bands"] == {"1": 2, "2": 1, "3-5": 0, "6-10": 0, "11+": 0}
    blob = json.dumps(s)
    assert "kepler" not in blob.lower() and "Hello" not in blob


def test_command_prints_counts_and_words_only(tmp_path, capsys):
    f = tmp_path / "c.json"; f.write_text(json.dumps([{"who": "Anna Berg", "text": "We saw Kepler near Orbit and Kepler again, said Anna."}]))
    assert N.main([str(f)]) == 0
    out = capsys.readouterr().out
    assert "names_candidates" in out and "Kepler" not in out and "saw" not in out
    assert N.main([str(f), "--words"]) == 0
    out = capsys.readouterr().out
    assert "2\tkepler" in out and "near" not in out and "said" not in out


# ---- the engine's own callers --------------------------------------------------------------------------------------------------------------------------------------------------

def _roster_file(tmp_path, monkeypatch, data):
    p = tmp_path / "roster.json"; p.write_text(json.dumps(data, ensure_ascii=False)); monkeypatch.setenv(N.ROSTER_ENV, str(p))


def test_anonymise_replaces_senders_and_roster_names_inside_text(tmp_path, monkeypatch):
    from ptb_app import anonymise as A
    _roster_file(tmp_path, monkeypatch, {"P5": ["Skipper"], "MCC-1": ["Houston"]})
    chat = [{"who": "Anna Berg", "text": "Houston, Skipper here, Zoeë is late"}, {"who": "Tomas Oyelaran", "text": "Anna's fault, hannah knows"}, {"who": "Houston", "text": "copy Berg"}]
    out, _ = A.anonymise(chat)
    blob = json.dumps(out, ensure_ascii=False)
    for n in ("Anna", "Berg", "Tomas", "Oyelaran", "Houston", "Skipper"): assert n not in blob.replace("Hannah", ""), n
    assert out[0]["who"] == "P1" and out[2]["who"] == "MCC-1" and "hannah" in out[1]["text"]


def test_anonymise_without_a_roster_is_as_before_plus_sender_names(monkeypatch):
    from ptb_app import anonymise as A
    monkeypatch.delenv(N.ROSTER_ENV, raising=False)
    out, _ = A.anonymise([{"who": "Mark Stone", "text": "Stone and Mark and mark my words"}, {"who": "Kim Roe", "text": "hi"}])
    assert [m["who"] for m in out] == ["P1", "P2"] and "Stone" not in out[0]["text"] and "mark my words" in out[0]["text"]


def test_incognito_still_hides_names_and_also_the_roster(tmp_path, monkeypatch):
    from ptb_app import incognito
    msgs = [{"who": "Anna Berg", "text": "hi Tomas"}, {"who": "Tomas Oyelaran", "text": "hi Anna, Houston is calling"}]
    monkeypatch.delenv(N.ROSTER_ENV, raising=False)
    before = incognito.build(msgs)("Anna and Tomas and capcom")
    assert "Anna" not in before and "Tomas" not in before and before.endswith("capcom")      # as it always was: the masker does not know a call sign in small letters
    _roster_file(tmp_path, monkeypatch, {"MCC-1": ["CAPCOM"]})
    after = incognito.build(msgs)("Anna and Tomas and capcom")
    assert after == before[: -len("capcom")] + "MCC-1"
