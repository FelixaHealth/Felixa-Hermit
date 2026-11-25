"""Finding the item of a review in a result, and what the review file keeps of it: short MASKED quotes, speakers as P1, P2 ... No names, no contact details, no message with words about danger, no pasted block."""
import pytest

from ptb_app import review_item as RI

WATCH = "You had better watch your back, Priya."          # words about danger: the hand-off screen holds this message back


def chat(rows):
    return [{"n": i, "who": w, "text": t, "t": None, **({"pasted": True} if w.endswith("*") else {})} for i, (w, t) in enumerate(rows, 1)]


def flag_result(evidence, actor="Marcus", target="Priya", key="k1", bid="F01"):
    return {"summary": {"participants": ["Marcus", "Priya", "Dana"], "engine_used": {"key": "rules", "model": None, "llm_read": 0}}, "stage": "final", "hints": [], "patterns": [],
            "flags": [{"key": key, "behaviour": {"id": bid, "name": "Guilt appeal attached to a request"}, "risk": {"level": 3, "value": 3.1}, "confidence": {"value": 0.9, "band": "likely"}, "actor": actor, "target": target,
                       "evidence": [{"n": n, "who": w, "text": t} for n, w, t in evidence]}]}


def snap(rows, ev_ns, **kw):
    c = chat(rows); r = flag_result([(n, c[n - 1]["who"], c[n - 1]["text"]) for n in ev_ns], **kw); it = RI.items(r, "flag")[0]
    return RI.snapshot(it, RI.people_of(r, it, c), c)


ROWS = [("Dana", "Morning both."), ("Marcus", "Priya, could you do the data section?"), ("Priya", "I can't, sorry."), ("Marcus", "Come on Priya. After all I've done for you, you owe me this."),
        ("Priya", "I said no."), ("Marcus", "If you cared you would do it. Ask Kenji, he never says no.")]


# ---- names and speakers -----------------------------------------------------------------------------------------------------------------------------------------------------------

def test_speakers_become_p_labels_in_the_order_they_appear_in_what_is_kept():
    s = snap(ROWS, [4, 6])
    assert [q["who"] for q in s["context_before"]] == ["P1", "P2"] and [q["who"] for q in s["excerpts"]] == ["P1", "P1"]            # Marcus spoke first in what is kept, then Priya
    assert s["roles"] == {"actor": "P1", "target": "P2"} and s["withheld"] == 0


def test_the_labels_start_again_for_each_review_and_follow_who_is_in_that_review():
    s = snap(ROWS, [3, 5], actor="Priya", target="Marcus")                      # the two quotes are Priya's; before them Dana and Marcus spoke
    assert [q["who"] for q in s["context_before"]] == ["P1", "P2"] and [q["who"] for q in s["excerpts"]] == ["P3", "P3"] and s["roles"] == {"actor": "P3", "target": "P2"}
    assert s["excerpts"][0]["text"] == "I can't, sorry." and s["context_before"][1]["text"] == "P3, could you do the data section?"


def test_the_names_of_the_people_and_other_names_are_taken_out_of_the_text():
    s = snap(ROWS, [4, 6]); text = " ".join(q["text"] for q in s["excerpts"] + s["context_before"])
    for name in ("Marcus", "Priya", "Dana", "Kenji"): assert name not in text
    assert "P2, could you do the data section?" in text and "Come on P2. After all I've done for you, you owe me this." in text and "Ask [name], he never says no." in text
    assert text.count("[name]") == 1                                                      # Kenji is not in the chat: a capital letter in the middle of a sentence is a name


def test_a_name_that_is_also_an_everyday_word_is_taken_out_only_with_a_capital():
    rows = [("Will Stone", "will you come, will?"), ("Pat Lee", "Pat is late. Will said no. I will go and pat the dog.")]
    s = snap(rows, [2], actor="Pat Lee", target="Will Stone")
    t = s["excerpts"][0]["text"]
    assert "Pat is" not in t and "Will said" not in t and "I will go and pat the dog." in t and s["context_before"][0]["text"].startswith("will you come, will?")


def test_names_with_accents_apostrophes_and_capitals_inside_are_taken_out_too():
    n = RI.Names(["A", "B"], RI.Labels())
    assert RI.mask_text("Ask José or Zoë tomorrow, and tell Łukasz. Müller said no. Ask Jean-Luc, O'Brien and D’Angelo.", n) == "Ask [name] or [name] tomorrow, and tell [name]. [name] said no. Ask [name], [name] and [name]."
    assert RI.mask_text("Tell McDonald it's ok. I'll tell Ann. Don't ask Bob's mum. I'd say Sam's right.", n) == "Tell [name] it's ok. I'll tell [name]. Don't ask [name]'s mum. I'd say [name]'s right."
    assert RI.mask_text("WHATEVER you say, iPhone is fine. It's Tuesday in March. OK? HR knows. I'm sure it's Dr Who.", n) == "WHATEVER you say, iPhone is fine. It's Tuesday in March. OK? HR knows. I'm sure it's Dr Who."


def test_two_people_with_the_same_first_name_become_name_not_a_guess():
    rows = [("Sam Lee", "hi"), ("Sam Roe", "Sam, do not do that"), ("Dana", "x")]
    s = snap(rows, [2], actor="Sam Roe", target="Sam Lee")
    assert "Sam" not in s["excerpts"][0]["text"] and "[name]" in s["excerpts"][0]["text"]


# ---- contact details ---------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("raw,gone", [
    ("write to jo.smith@example.com now", "jo.smith"), ("call 555-123-4567 tonight", "555-123"), ("call +44 7911 123456 tonight", "7911"), ("see https://secret.example.org/a?b=1", "secret.example"),
    ("see www.secret-site.com/x", "secret-site"), ("ping @someone_here please", "someone_here"), ("my card 4111 1111 1111 1111", "4111"), ("IBAN GB82 WEST 1234 5698 7654 32", "GB82"),
    ("I live at 221 Baker Street, London", "Baker"), ("ssn 123-45-6789", "123-45"), ("box P.O. Box 4567", "4567")])
def test_contact_details_and_long_numbers_are_masked(raw, gone):
    rows = [("A", "hello"), ("B", raw), ("A", "ok")]
    s = snap(rows, [2], actor="B", target="A")
    assert gone not in s["excerpts"][0]["text"], s


# ---- danger and pasted blocks ------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_message_with_words_about_danger_is_never_kept_as_a_quote():
    rows = ROWS + [("Marcus", WATCH)]
    s = snap(rows, [4, 7])
    assert s["withheld"] == 1 and len(s["excerpts"]) == 1 and all("watch" not in q["text"] for q in s["excerpts"] + s["context_before"])


def test_a_message_with_words_about_danger_as_context_is_withheld():
    rows = [("Marcus", WATCH), ("Priya", "I said no."), ("Marcus", "If you cared you would do it.")]
    s = snap(rows, [3])
    assert [q["text"] for q in s["context_before"]] == ["[message withheld]", "I said no."] and s["withheld"] == 1


def test_a_pasted_block_is_never_kept():
    rows = [("Marcus", "a"), ("Priya*", "A WHOLE LONG ARTICLE PASTED IN"), ("Marcus", "If you cared you would do it."), ("Priya*", "ANOTHER PASTED BLOCK")]
    s = snap(rows, [3, 4])
    assert [q["text"] for q in s["context_before"]] == ["a", "[pasted text]"] and [q["text"] for q in s["excerpts"]] == ["If you cared you would do it."] and s["withheld"] == 1
    assert "ARTICLE" not in str(s) and "ANOTHER" not in str(s)


def test_a_failure_of_the_danger_screen_keeps_nothing(monkeypatch):
    monkeypatch.setattr(RI, "is_handoff", lambda t: True)
    s = snap(ROWS, [4, 6]); assert s["excerpts"] == [] and all(q["text"] == "[message withheld]" for q in s["context_before"])


# ---- how much is kept --------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_at_most_three_quotes_of_240_characters_and_two_messages_before():
    rows = [("A", f"earlier message number {i}") for i in range(6)] + [("B", "word " * 90)] + [("B", f"quote number {i} " + "x" * 30) for i in range(8)]
    ns = list(range(7, 15)); s = snap(rows, ns, actor="B", target="A")
    assert len(s["excerpts"]) == 3 and len(s["context_before"]) == 2 and all(len(q["text"]) <= RI.EXCERPT_CHARS for q in s["excerpts"])
    assert [q["text"] for q in s["context_before"]] == ["earlier message number 4", "earlier message number 5"]
    assert s["excerpts"][0]["text"].endswith("…") and len(s["excerpts"][0]["text"]) <= 240


def test_the_three_quotes_are_spread_over_the_item_and_in_the_order_of_the_chat():
    ev = [{"n": n} for n in (3, 4, 9, 10, 17, 30)]
    assert [e["n"] for e in RI.pick(ev)] == [3, 9, 30] and [e["n"] for e in RI.pick(ev[:2])] == [3, 4] and RI.pick([{"n": None}, {"n": True}, {}]) == []
    assert [e["n"] for e in RI.pick([{"n": 5}, {"n": 5}, {"n": 2}])] == [2, 5]


def test_without_the_chat_the_quotes_come_from_the_result_and_there_is_no_context():
    c = chat(ROWS); r = flag_result([(4, "Marcus", c[3]["text"]), (6, "Marcus", c[5]["text"])]); it = RI.items(r, "flag")[0]
    s = RI.snapshot(it, RI.people_of(r, it, None), None)
    assert s["context_before"] == [] and len(s["excerpts"]) == 2 and "Marcus" not in str(s) and "Priya" not in str(s)


def test_a_quote_cut_by_the_result_loses_its_last_word():
    long = ("word " * 47).strip() + " brok"                                                  # 240 characters in all: the result cut it in the middle of a word
    assert len(long) >= 238
    r = flag_result([(2, "Marcus", long)]); it = RI.items(r, "flag")[0]
    s = RI.snapshot(it, ["Marcus"], None); assert "brok" not in s["excerpts"][0]["text"]


def test_a_quote_is_never_cut_in_the_middle_of_a_placeholder():
    out = RI.fit("x" * 235 + "[email] tail", 240)
    assert out == "x" * 235 + "…" and "[" not in out                                       # the cut would have fallen inside [email]: the whole placeholder goes
    assert RI.fit("word " * 60, 240).endswith("word…") and len(RI.fit("word " * 60, 240)) <= 240 and RI.fit("short") == "short"
    assert RI.fit("a [email] b " * 30, 240).count("[") == RI.fit("a [email] b " * 30, 240).count("]")


def test_a_message_that_says_nothing_after_masking_is_left_out():
    rows = [("A", "hi"), ("B", "jo@example.com"), ("B", "If you cared you would do it.")]
    s = snap(rows, [2, 3], actor="B", target="A")
    assert [q["text"] for q in s["excerpts"]] == ["If you cared you would do it."] and RI.has_words("[email] and P2") and not RI.has_words("[email] P1 [phone]")


# ---- finding the item ----------------------------------------------------------------------------------------------------------------------------------------------------------------

def result_of_everything():
    return {"stage": "final", "summary": {"participants": ["A", "B"], "engine_used": {"key": "rules"}},
            "flags": [{"key": "fk1", "behaviour": {"id": "F01", "name": "n"}, "risk": {"level": 3}, "confidence": {"value": 0.9, "band": "likely"}, "actor": "A", "target": "B", "evidence": [{"n": 2, "who": "A", "text": "x"}]},
                      {"key": "fk2", "behaviour": {"id": "F01", "name": "n"}, "risk": {"level": 2}, "confidence": {"value": 0.7, "band": "likely"}, "actor": "B", "target": "A", "evidence": [{"n": 5, "who": "B", "text": "y"}]}],
            "patterns": [{"id": "p1", "uid": "guilt_cycle-2", "key": "guilt_cycle", "name": "Guilt cycle", "strength": 4, "confidence": "clear", "roles": {"asking": "A", "answering": "B"},
                          "mechanism": {"steps": [{"n": 2, "who": "A", "excerpt": "ask"}, {"n": None, "who": "B", "excerpt": ""}, {"n": 3, "who": "B", "excerpt": "no"}]}, "evidence": []}],
            "hints": [{"category_key": "pressure", "category_name": "Boundaries", "strength": 2, "evidence": [{"n": 7, "who": "A", "text": "h1"}]}, {"category_key": "pressure", "category_name": "Boundaries", "strength": 1, "evidence": [{"n": 7, "who": "A", "text": "h2"}]},
                      {"category_key": "trust", "category_name": "Trust", "strength": 1, "evidence": []}]}


def test_find_by_key_by_reference_or_by_what_the_page_has():
    r = result_of_everything()
    assert RI.find(r, "flag", "F01")["ref"] == "fk1"                                      # the first, which is the strongest
    assert RI.find(r, "flag", "F01", "fk2")["ref"] == "fk2" and RI.find(r, "flag", "fk2")["ref"] == "fk2" and RI.find(r, "flag", "F01", "nope") is None and RI.find(r, "flag", "F99") is None
    assert RI.find(r, "flag", "F02", "fk1") is None                                       # a reference with the wrong behaviour is not that item
    assert RI.find(r, "pattern", "guilt_cycle")["ref"] == "guilt_cycle-2" and RI.find(r, "pattern", "p1")["key"] == "guilt_cycle" and RI.find(r, "pattern", "guilt_cycle", "p1")["key"] == "guilt_cycle"
    assert RI.find(r, "hint", "pressure")["ref"] == "pressure-7" and RI.find(r, "hint", "pressure", "pressure-7-2")["ref"] == "pressure-7-2" and RI.find(r, "hint", "pressure-7-2")["ref"] == "pressure-7-2"
    assert RI.find(r, "hint", "1")["ref"] == "pressure-7-2" and RI.find(r, "hint", "2")["key"] == "trust" and RI.find(r, "hint", "3") is None
    assert RI.find(r, "other", "x") is None and RI.find({}, "flag", "F01") is None and RI.find(r, "flag", "1") is None


def result_with_candidates():
    """A result as the sensitivity meter makes it: the plain lists show what the chosen level shows, `candidates` holds every finding, each with its `min_level`."""
    r = result_of_everything(); allf = [dict(r["flags"][0], min_level=1), dict(r["flags"][1], min_level=3), dict(r["flags"][0], key="fk3", min_level=4, evidence=[{"n": 9, "who": "A", "text": "z"}])]
    allp = [dict(r["patterns"][0], min_level=2), dict(r["patterns"][0], id="p2", uid="pressure_loop-9", key="pressure_loop", name="Pressure loop", min_level=4)]
    allh = [dict(r["hints"][0], min_level=3), dict(r["hints"][2], min_level=4)]
    return dict(r, flags=allf[:1], patterns=allp[:1], hints=allh[:1], candidates={"flags": allf, "patterns": allp, "hints": allh})


def test_the_plain_lists_are_what_the_chosen_level_shows_and_the_candidates_are_everything():
    r = result_with_candidates()
    assert [i["ref"] for i in RI.items(r, "flag")] == ["fk1"] and [i["ref"] for i in RI.items(r, "flag", every=True)] == ["fk1", "fk2", "fk3"] and [i["min_level"] for i in RI.items(r, "flag", every=True)] == [1, 3, 4]
    assert [[i["ref"] for i in RI.items(r, "flag", level=n)] for n in (1, 2, 3, 4)] == [["fk1"], ["fk1"], ["fk1", "fk2"], ["fk1", "fk2", "fk3"]]
    assert [[i["key"] for i in RI.items(r, "pattern", level=n)] for n in (1, 2, 3, 4)] == [[], ["guilt_cycle"], ["guilt_cycle"], ["guilt_cycle", "pressure_loop"]]
    assert [[i["ref"] for i in RI.items(r, "hint", level=n)] for n in (2, 3, 4)] == [[], ["pressure-7"], ["pressure-7", "trust-0"]]
    assert [i["min_level"] for i in RI.items(result_of_everything(), "flag")] == [None, None] and len(RI.items(result_of_everything(), "flag", level=1)) == 2           # a result with no meter shows all of its list


def test_an_item_that_only_a_more_sensitive_level_shows_can_still_be_found():
    r = result_with_candidates()
    assert RI.find(r, "flag", "F01", "fk3")["min_level"] == 4 and RI.find(r, "flag", "fk2")["ref"] == "fk2" and RI.find(r, "pattern", "pressure_loop")["ref"] == "pressure_loop-9" and RI.find(r, "pattern", "p2")["key"] == "pressure_loop"
    assert RI.find(r, "hint", "trust")["min_level"] == 4 and RI.find(r, "hint", "1")["key"] == "trust" and RI.find(r, "flag", "F01")["ref"] == "fk1"
    plain_only = dict(r, candidates={"flags": [], "patterns": [], "hints": []})                                       # an item that is in the plain list but not in the candidates is still found
    assert RI.find(plain_only, "flag", "F01", "fk1")["ref"] == "fk1" and RI.find(plain_only, "flag", "F01", "fk3") is None


def test_hint_references_are_the_category_and_the_first_message_and_never_repeat():
    hs = result_of_everything()["hints"]
    assert RI.hint_refs(hs) == ["pressure-7", "pressure-7-2", "trust-0"] and RI.hint_refs([]) == []


def test_pattern_quotes_are_its_steps_without_a_message_number_left_out():
    it = RI.find(result_of_everything(), "pattern", "guilt_cycle")
    assert [(e["n"], e["text"]) for e in it["evidence"]] == [(2, "ask"), (3, "no")] and [e["n"] for e in RI.pick(it["evidence"])] == [2, 3]
    assert it["level"] == 4 and it["band"] == "clear" and it["confidence"] is None


def test_the_engine_that_made_a_result():
    rules = {"stage": "final", "summary": {"engine_used": {"key": "rules", "model": None, "llm_read": 0}}}
    ai = {"stage": "final", "summary": {"engine_used": {"key": "ollama", "model": "qwen2.5:7b", "llm_read": 30, "mode": "quick"}}}
    assert RI.engine_of(rules) == {"key": "rules", "model": None, "mode": None}
    assert RI.engine_of(ai) == {"key": "ollama", "model": "qwen2.5:7b", "mode": "quick"}
    assert RI.engine_of(dict(ai, stage="rules")) == {"key": "rules", "model": None, "mode": None}                      # the first look of an AI run is the word rules
    assert RI.engine_of({"stage": "final", "summary": {"engine_used": {"key": "ollama", "model": "m", "llm_read": 0}}}) == {"key": "rules", "model": None, "mode": None}   # the AI read nothing
    assert RI.engine_of({}) == {"key": "rules", "model": None, "mode": None} and RI.engine_of({"summary": {"engine_used": {"key": "bogus", "llm_read": 5}}})["key"] == "rules"


# ---- which run, and what the page may show ----------------------------------------------------------------------------------------------------------------------------------------

def test_the_run_material_is_the_chat_when_it_is_known_and_the_result_when_not():
    c = chat(ROWS); r = flag_result([(4, "Marcus", "x")])
    a = RI.chat_material(c, r); b = RI.chat_material(c, dict(r, flags=[]))                                  # the same chat is the same run whatever was found in it
    assert a == b and a.startswith(b"chat:") and b"Priya" not in a and len(a) < 60
    assert RI.chat_material(c[:-1], r) != a and RI.chat_material(None, r).startswith(b"result:") and RI.chat_material(None, r) == RI.chat_material([], r)
    changed = [dict(m) for m in c]; changed[0]["text"] = "different"; assert RI.chat_material(changed, r) != a


def test_what_the_page_sees_is_the_local_text_with_two_messages_before_and_danger_withheld():
    rows = [("A", "first"), ("B", "second"), ("A", WATCH), ("B*", "PASTED"), ("A", "If you cared you would do it."), ("B", "no")]
    c = chat(rows); r = flag_result([(5, "A", c[4]["text"]), (6, "B", "no")], actor="A", target="B"); it = RI.items(r, "flag")[0]
    shown = RI.display_context(it, c)
    assert [(m["n"], m["role"], m["kind"]) for m in shown] == [(3, "context", "withheld"), (4, "context", "pasted"), (5, "evidence", "text"), (6, "evidence", "text")]
    assert shown[0]["text"] == "[message withheld]" and shown[1]["text"] == "[pasted text]" and shown[2]["text"] == "If you cared you would do it." and shown[2]["who"] == "A"
    assert [m["n"] for m in RI.display_context(it, None)] == [5, 6] and RI.display_context({"evidence": []}, c) == []
