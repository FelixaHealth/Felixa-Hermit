"""The banter level (contexts.py, escalation_adapter.py, talk_flow.py, main.py, pipeline.py): how much friendly teasing the reading of exchanges lets pass.
Strict: nothing said in fun excuses a dig. Standard: the reading from before the setting existed. Relaxed: a mild dig and a flagged "shut up" pass, unless the other person objects or the digs keep coming.
All the chats here are made up. For every rule there is a hostile case and the benign twin that must stay what it was."""
import re
from pathlib import Path

import pytest

from conftest import analyse_body, wait_job
from ptb_app import contexts, escalation_adapter as A, talk_flow as T

LEVELS = ("strict", "standard", "relaxed")


def prep(rows, extra=None):
    """The prepared messages of a chat made of (speaker, text) rows; `extra` maps a message number to more keys (thread, src_id, reply_to, pasted ...)."""
    labels, out = {}, []
    for i, (who, text) in enumerate(rows, 1):
        out.append({"i": i, "speaker": who, "label": labels.setdefault(who, f"P{len(labels) + 1}"), "text": text, "t": 1000 + 60 * i, **((extra or {}).get(i) or {})})
    return out


def flag(bid, ns, target=None, level=2):
    return {"behaviour": {"id": bid}, "risk": {"level": level}, "target": target, "evidence": [{"n": n} for n in ns]}


def read(rows, level, flags=()):
    pr = prep(rows); esc = A.run(pr, list(flags), banter=level)
    return esc, T.run(pr, esc, level)


def harm(rows, level, flags=()):
    """What the Core kept as harm in the chat: (message number, codes, stance, status)."""
    return [(e["n"], tuple(e["codes"]), e["stance"], e["evidence_status"]) for e in read(rows, level, flags)[0]["events"] if e["kind"] == "harm"]


def supported(rows, level, flags=()):
    return [n for n, _c, _s, st in harm(rows, level, flags) if st == "supported"]


def stage(rows, level, flags=()):
    return read(rows, level, flags)[0]["summary"]["highest_stage"]


def one(text, level):
    return [(c["codes"], c["stance"]) for c in A.rule_candidates({"n": 1, "text": text}, level)]


# ---- the levels and where each context starts ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_every_context_starts_at_the_level_that_fits_it():
    got = {k: contexts.banter_default(k) for k in contexts.KEYS}
    assert got == {"general": "standard", "workplace": "standard", "customer_service": "strict", "online_community": "relaxed", "private": "standard", "public_institutions": "strict"}
    assert contexts.banter_default("government") == "strict"                                          # the old name of public institutions
    assert [c["banter"] for c in contexts.options()] == [got[c["key"]] for c in contexts.options()]
    assert contexts.banter_of("general", "relaxed") == "relaxed" and contexts.banter_of("online_community", None) == "relaxed" and contexts.banter_of("online_community", "strict") == "strict"
    assert contexts.banter_of("general", "loud") == "standard" and contexts.banter_of("customer_service", "") == "strict"          # a level that is not one is the context's own
    assert contexts.banter_label("relaxed") == "Relaxed" and contexts.banter_label("nonsense") == "Standard"


def test_the_levels_are_written_in_plain_short_words():
    levels = contexts.banter_options()
    assert [b["key"] for b in levels] == ["strict", "standard", "relaxed"] and [b["label"] for b in levels] == ["Strict", "Standard", "Relaxed"]
    for b in levels:
        for sent in re.split(r"(?<=[.!?])\s+", b["text"]): assert 3 <= len(sent.split()) <= 24, sent
        assert not re.search(r"\b(?:candidate|threshold|heuristic|cue|spec|stance|band|validated|verdict)\b", b["text"], re.I), b["text"]
    assert [b["key"] for b in levels] == list(contexts.BANTER_KEYS)


def test_near_agrees_with_a_plain_scan():
    import random
    rnd = random.Random(3)
    for _ in range(300):
        ns = sorted(rnd.sample(range(60), rnd.randrange(0, 12))); n = rnd.randrange(-5, 70); span = rnd.randrange(0, 15)
        assert A.near(ns, n, span) == any(abs(m - n) <= span for m in ns), (ns, n, span)
    assert A.near([], 3, 10) is False and A.near([3], 3, 0) is True


def test_unknown_levels_are_read_as_standard():
    assert A.level_of("loud") == "standard" and A.level_of(None) == "standard" and A.level_of("") == "standard" and A.level_of(3) == "standard"
    rows = [("Ann", "I lost again"), ("Ben", "lol you idiot"), ("Ann", "haha ok")]
    assert harm(rows, "loud") == harm(rows, "standard") and T.rules_id("loud") == T.rules_id("standard")


# ---- the id of the rules -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_standard_level_has_the_id_it_had_before_the_setting_and_the_others_have_their_own():
    ids = {lv: T.rules_id(lv) for lv in LEVELS}
    assert len(set(ids.values())) == 3 and T.rules_id() == ids["standard"]


def test_the_lists_only_strict_and_relaxed_use_do_not_change_the_standard_id_but_change_theirs(monkeypatch):
    before = {lv: T.rules_id(lv) for lv in LEVELS}
    monkeypatch.setattr(A, "OBJECTS", re.compile("something else")); monkeypatch.setattr(A, "JOY_FLAG_STRICT", re.compile("another"))
    after = {lv: T.rules_id(lv) for lv in LEVELS}
    assert after["standard"] == before["standard"] and after["strict"] != before["strict"] and after["relaxed"] != before["relaxed"]
    monkeypatch.undo()
    monkeypatch.setattr(A, "DIG", re.compile("a list every level reads"))                                 # a list every level reads changes all three ids
    assert all(T.rules_id(lv) != before[lv] for lv in LEVELS)


def test_the_run_says_which_level_it_was_read_at():
    rows = [("Ann", "I lost again"), ("Ben", "lol you idiot"), ("Ann", "haha ok"), ("Ben", "you're trash"), ("Ann", "rematch")]
    got = {lv: read(rows, lv)[1] for lv in LEVELS}
    assert {lv: got[lv]["banter"] for lv in LEVELS} == {lv: lv for lv in LEVELS} and len({got[lv]["rules"] for lv in LEVELS}) == 3
    assert read(rows, "loud")[1]["banter"] == "standard"


# ---- strict: what a laugh, fondness or thanks excuses at the other levels is milder, never gone --------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text, standard_code, strict_code", [
    ("lol you idiot", "ESC-02", "ESC-03"),                                                          # a personal attack said in fun is a provocation (strength 1), not an attack (strength 2)
    ("haha you're such a drama queen", "ESC-02", "ESC-03"),
    ("You're a drama queen, and it's why I love you.", "ESC-02", "ESC-03"),
    ("lol fuck you", "ESC-02", "ESC-03"),
    ("Calm down lol", "ESC-01", "ESC-01"),                                                           # a dismissal and a taunt are strength 1 already: they keep their kind and are marked
    ("Calm down, I love you but calm down.", "ESC-01", "ESC-01"),
    ("Thanks for nothing haha", "ESC-03", "ESC-03"),
    ("I'm sure you know best, thank you for explaining.", "ESC-03", "ESC-03"),
])
def test_strict_marks_a_dig_that_a_laugh_fondness_or_thanks_excuses_but_only_as_a_mild_one(text, standard_code, strict_code):
    got = A.rule_candidates({"n": 1, "text": text}, "strict")
    assert [(c["codes"], c["intensity"], c["stance"]) for c in got] == [([strict_code], 1, "endorsed")], got
    assert [(c["codes"], c["stance"]) for c in A.rule_candidates({"n": 1, "text": text}, "standard")] == [([standard_code], "humour")] == [(c["codes"], c["stance"]) for c in A.rule_candidates({"n": 1, "text": text}, "relaxed")]
    assert "aggression" not in (got[0].get("tags") or [])                                                  # (a mild provocation is no aggression)


@pytest.mark.parametrize("text", ["You are such an idiot.", "You are a clueless liar.", "Send it now or else.", "Nobody asked, grow up."])
def test_strict_reads_a_dig_without_a_joke_as_every_level_does(text):
    assert one(text, "strict") == one(text, "standard") == one(text, "relaxed"), text


def test_strict_never_lifts_a_friendly_message_above_the_first_stage():
    rows = [("Ann", "I lost again"), ("Ben", "lol you idiot"), ("Ann", "haha shut up"), ("Ben", "you're trash lol"), ("Ann", "rematch")]
    assert [stage(rows, lv) for lv in LEVELS] == ["S1", "S0", "S0"]
    assert {e["intensity"] for e in read(rows, "strict")[0]["events"] if e["kind"] == "harm"} == {1}


@pytest.mark.parametrize("text, stance", [
    ('He said "you idiot" to me and I laughed.', "reported"),
    ("I don't think you're an idiot, lol.", "negated"),
    ("lol I was wrong to call you an idiot, sorry.", "rejected"),
    ("She's such an idiot lol.", "reported"),
])
def test_strict_still_reads_a_quote_a_denial_and_a_retraction_as_what_they_are(text, stance):
    got = [x for x in one(text, "strict") if x[0] != ["ESC-14"]]                                                     # (a retraction is a repair: "sorry" is its own candidate; what matters is that no hit of the message is meant)
    assert not got or all(s == stance for _c, s in got), got


@pytest.mark.parametrize("text", ["Thanks, that was helpful.", "Congratulations, you did it!", "Calm weather today.", "I love how you explained that."])
def test_strict_finds_nothing_in_friendly_or_plain_messages(text):
    assert one(text, "strict") == [] == one(text, "standard") == one(text, "relaxed")


def test_hostility_about_who_someone_is_is_never_excused_at_any_level():
    for text in ("haha go back to your country", "lol go back to where you came from"):
        got = [one(text, lv) for lv in LEVELS]
        assert got[0] == got[1] == got[2] == [(["ESC-02"], "endorsed")], got                                    # not excused by laughter at any level, and not turned into banter by the relaxed one


@pytest.mark.parametrize("level, bid, text, flag_level, expected", [
    ("standard", "A01", "haha you are so slow", 2, ("ESC-01", 1, "humour")),
    ("relaxed", "A01", "haha you are so slow", 2, ("ESC-01", 1, "humour")),
    ("strict", "A01", "haha you are so slow", 2, ("ESC-01", 1, "endorsed")),                              # milder, not gone
    ("strict", "A01", "Congratulations, you are so slow!", 2, ("ESC-01", 1, "humour")),                  # real joy still excuses a flagged message completely at every level
    ("strict", "M05", "Shut up!! I'm so happy for you!", 3, ("ESC-02", 2, "humour")),
    ("strict", "M05", "Shut up!! That is amazing news.", 3, ("ESC-03", 1, "endorsed")),                  # a "shut up" of surprise is a mild provocation, not a personal attack
    ("standard", "M05", "Shut up!! That is amazing news.", 3, ("ESC-02", 2, "humour")),
    ("strict", "F02", "Seriously?? Just send it. Congratulations", 3, ("ESC-04", 2, "endorsed")),        # a repeated request after a refusal is never banter
    ("standard", "B01", "Well done, genius lol", 2, ("ESC-01", 1, "endorsed")),                          # the flags whose own cue is praise or laughter are never excused
    ("strict", "B01", "Well done, genius lol", 2, ("ESC-01", 1, "endorsed")),
])
def test_flags_are_excused_or_made_milder_by_the_signs_of_each_level(level, bid, text, flag_level, expected):
    rows = [("Ann", "I got the job!"), ("Ben", text), ("Ann", "haha thanks")]
    got = A.flag_candidates([flag(bid, [2], "Ann", flag_level)], {"Ann": "P1"}, {1: "P1", 2: "P2", 3: "P1"}, {i: t for i, (_w, t) in enumerate(rows, 1)}, level)
    assert [(c["codes"][0], c["intensity"], c["stance"]) for c in got] == [expected], got


def test_a_flagged_shut_up_with_nothing_friendly_around_it_is_read_the_same_at_strict_and_standard():
    rows = [("Ann", "I think my plan is better."), ("Ben", "Shut up, you rude man."), ("Ann", "ok"), ("Ben", "Hm.")]
    for lv in ("strict", "standard"):
        got = A.flag_candidates([flag("M05", [2], "Ann", 3)], {"Ann": "P1"}, {1: "P1", 2: "P2", 3: "P1", 4: "P2"}, {i: t for i, (_w, t) in enumerate(rows, 1)}, lv)
        assert [(c["codes"][0], c["intensity"], c["stance"]) for c in got] == [("ESC-02", 2, "endorsed")], (lv, got)


# ---- relaxed: a mild dig passes, unless ... -----------------------------------------------------------------------------------------------------------------------------------------------------------------------

MILD = [("Ann", "I think we should ship on Friday."), ("Ben", "Calm down, nobody asked."), ("Ann", "OK, I'll write it down."), ("Ben", "Okay."), ("Ann", "Fine.")]


def test_relaxed_lets_one_mild_dig_pass_and_the_other_levels_mark_it():
    assert supported(MILD, "strict") == [2] == supported(MILD, "standard") and supported(MILD, "relaxed") == []
    assert [stage(MILD, lv) for lv in LEVELS] == ["S1", "S1", "S0"]
    assert read(MILD, "relaxed")[0]["events"] == []                                                        # it proposes nothing: no uncertain event either, so it can never outvote another candidate of its message


@pytest.mark.parametrize("answer", ["Stop it, that's not funny.", "That's rude.", "Please stop.", "This is not okay.", "Why are you being rude?", "That really hurts.", "Don't talk to me like that.", "Leave me alone."])
def test_relaxed_keeps_a_dig_the_other_person_objects_to(answer):
    rows = [MILD[0], MILD[1], ("Ann", answer), ("Ben", "Okay."), ("Ann", "Fine.")]
    assert supported(rows, "relaxed") == [2] == supported(rows, "standard"), answer


@pytest.mark.parametrize("answer", ["Stop it lol", "haha stop it, you're making me blush", "That's not funny haha", "OK, I'll write it down.", "Fine.", "Whatever you say, boss", "I can't come tonight."])
def test_relaxed_does_not_read_a_joke_or_a_plain_answer_as_an_objection(answer):
    rows = [MILD[0], MILD[1], ("Ann", answer), ("Ben", "Okay."), ("Ann", "Fine.")]
    assert supported(rows, "relaxed") == [], answer


def test_the_objection_has_to_come_from_someone_else_and_within_two_messages():
    soon = [MILD[0], MILD[1], ("Cy", "Where did we put the file?"), ("Ann", "Stop it."), ("Ben", "Okay.")]                        # two messages later: still counts
    late = [MILD[0], MILD[1], ("Cy", "Where did we put the file?"), ("Cy", "Anyone?"), ("Ann", "Stop it.")]                         # three later: too late
    same = [MILD[0], MILD[1], ("Ben", "Stop it."), ("Ben", "Please stop."), ("Ann", "Fine.")]                                     # the writer's own "stop it" is no objection
    assert supported(soon, "relaxed") == [2] and supported(late, "relaxed") == [] and supported(same, "relaxed") == []


def test_a_writer_who_was_objected_to_does_not_get_the_banter_pass_again_soon():
    rows = [("Ann", "I tried the new build."), ("Ben", "calm down"), ("Ann", "that's not funny"), ("Cy", "lol"), ("Ben", "get over it"), ("Ann", "ok")]
    assert supported(rows, "relaxed") == [2, 5] == supported(rows, "standard")
    far = [("Ann", "I tried the new build."), ("Ben", "calm down"), ("Ann", "that's not funny")] + [("Cy", "so what is next?"), ("Ann", "the demo"), ("Cy", "ok")] * 4 + [("Ben", "get over it"), ("Ann", "ok")]
    assert supported(far, "relaxed") == [2] and 2 in supported(far, "standard") and len(supported(far, "standard")) == 2                  # more than ten messages later it is a fresh joke again


def test_three_mild_digs_by_one_writer_within_ten_messages_are_not_banter():
    rows = [("Ann", "I tried a new build."), ("Ben", "calm down"), ("Ann", "what?"), ("Ben", "get over it"), ("Ann", "ok"), ("Ben", "grow up"), ("Ann", "...")]
    assert supported(rows, "relaxed") == [2, 4, 6] == supported(rows, "standard")
    two = rows[:5] + [("Ben", "fine"), ("Ann", "...")]
    assert supported(two, "relaxed") == [] and supported(two, "standard") == [2, 4]                                                # two are banter
    spread = [("Ann", "hi"), ("Ben", "calm down")] + [("Ann", "x"), ("Cy", "y")] * 4 + [("Ben", "get over it")] + [("Ann", "x"), ("Cy", "y")] * 4 + [("Ben", "grow up"), ("Ann", "...")]
    assert supported(spread, "relaxed") == [] and len(supported(spread, "standard")) == 3                                         # three, but far apart: each one is a joke on its own


@pytest.mark.parametrize("text, code", [
    ("You are such an idiot.", "ESC-02"),
    ("You are a clueless liar.", "ESC-02"),
    ("Send it now or else.", "ESC-04"),
])
def test_relaxed_keeps_insults_and_ultimatums(text, code):
    rows = [("Ann", "I think we should ship on Friday."), ("Ben", text), ("Ann", "OK."), ("Ben", "Okay."), ("Ann", "Fine.")]
    got = harm(rows, "relaxed")
    assert got and got[0][1] == (code,) and got[0][2:] == ("endorsed", "supported"), got
    assert got == harm(rows, "standard")                                                                           # as it was before: only mild digs are left out


def test_a_writer_who_attacks_is_not_joking_so_the_mild_digs_in_the_same_message_stay():
    for text, codes in (("Calm down or else.", ["ESC-01", "ESC-04"]), ("Calm down, you idiot.", ["ESC-01", "ESC-02"])):
        rows = [("Ann", "I think we should ship on Friday."), ("Ben", text), ("Ann", "OK."), ("Ben", "Okay."), ("Ann", "Fine.")]
        assert sorted(harm(rows, "relaxed")[0][1]) == codes == sorted(harm(rows, "standard")[0][1]), text


def test_a_writer_who_has_just_attacked_is_not_joking_so_a_shut_up_after_it_is_marked():
    attack = [("Ann", "I think we should rebalance the raid."), ("Ben", "You are all a bunch of clueless cheats."), ("Ann", "Wow."), ("Cy", "Calm down.")]
    rows = attack + [("Ben", "Shut up, Ann. Nobody asked you."), ("Ann", "ok")]
    fl = [flag("M05", [5], "Ann", 3)]
    assert 5 in supported(rows, "relaxed", fl) and 5 in supported(rows, "standard", fl) and 2 in supported(rows, "relaxed", fl)
    alone = [("Ann", "I think we should rebalance the raid."), ("Cy", "Calm down."), ("Ann", "Wow."), ("Cy", "Hm."), ("Ben", "Shut up, Ann."), ("Ann", "ok")]
    assert 5 not in supported(alone, "relaxed", [flag("M05", [5], "Ann", 3)]) and 5 in supported(alone, "standard", [flag("M05", [5], "Ann", 3)])             # the same words from someone who has not attacked pass as banter
    far = attack + [("Ann", "x"), ("Cy", "y")] * 6 + [("Ben", "Shut up, Ann."), ("Ann", "ok")]
    assert (len(far) - 1) not in supported(far, "relaxed", [flag("M05", [len(far) - 1], "Ann", 3)])                                                               # an attack more than ten messages earlier does not count


def test_relaxed_keeps_a_dig_that_the_other_person_answers_with_a_real_attack():
    base = [("Ann", "I think we should ship on Friday."), ("Ben", "Calm down, nobody asked.")]
    hit = base + [("Ann", "You are such a clueless liar."), ("Ben", "Okay."), ("Ann", "Fine.")]
    assert supported(hit, "relaxed") == [2, 3] == supported(hit, "standard")
    joke = base + [("Ann", "lol you idiot"), ("Ben", "Okay."), ("Ann", "Fine.")]                                           # an insult said with a laugh is no real attack: the dig stays banter
    assert supported(joke, "relaxed") == [] and supported(joke, "standard") == [2]
    late = base + [("Cy", "Where is the file?"), ("Cy", "Anyone?"), ("Ann", "You are such a clueless liar."), ("Ben", "Okay.")]    # three messages later: too late to be an answer
    assert 2 not in supported(late, "relaxed") and 5 in supported(late, "relaxed")
    quiet = base + [("Ann", "OK, I'll write it down."), ("Ben", "Okay."), ("Ann", "Fine.")]
    assert supported(quiet, "relaxed") == []


def test_the_tab_marks_its_own_digs_at_the_relaxed_level_only_when_the_dig_was_not_banter():
    base = [("Ann", "I think we should ship on Friday."), ("Ben", "Some of us have actual jobs.")]
    def marks(rows, lv): return [m["n"] for e in (read(rows, lv)[1] or {"exchanges": []})["exchanges"] for m in e["messages"] if m["what"] == "A dig"]
    answered = base + [("Ann", "You are such a clueless liar."), ("Ben", "Okay."), ("Ann", "Fine.")]
    calm = base + [("Ann", "OK, I'll write it down."), ("Ben", "Okay."), ("Ann", "Fine.")]
    objected = base + [("Ann", "Stop it, that's not funny."), ("Ben", "Okay."), ("Ann", "Fine.")]
    attacked = [("Ben", "You are a clueless liar."), ("Ann", "Wow."), ("Ben", "Some of us have actual jobs."), ("Ann", "ok")]            # the writer's own attack, two messages earlier
    assert 2 in marks(answered, "relaxed") and 2 in marks(objected, "relaxed") and 3 in marks(attacked, "relaxed")
    assert 2 not in marks(calm, "relaxed") and 2 in marks(calm, "standard") and 2 in marks(calm, "strict")


def test_an_attack_by_someone_else_does_not_stop_a_writers_banter():
    rows = [("Ann", "You are all a bunch of clueless cheats."), ("Cy", "Calm down."), ("Ben", "Shut up, Ann."), ("Cy", "ok")]
    assert 3 not in supported(rows, "relaxed", [flag("M05", [3], "Ann", 3)]) and 1 in supported(rows, "relaxed")



def test_a_pressure_flag_is_never_a_mild_dig_even_with_shut_up_in_it():
    rows = [("Ann", "I can't send it today."), ("Ben", "Shut up and send it."), ("Ann", "I said no."), ("Ben", "Shut up, send it."), ("Ann", "No.")]
    fl = [flag("F02", [2, 4], "Ann", 3)]
    assert supported(rows, "relaxed", fl) == supported(rows, "standard", fl) and supported(rows, "relaxed", fl)


@pytest.mark.parametrize("answer, relaxed, standard", [("haha thanks", False, False), ("ok then", False, True), ("Why are you being rude?", True, True), ("Stop it.", True, True)])
def test_a_flagged_shut_up_is_banter_at_the_relaxed_level_unless_the_other_person_objects(answer, relaxed, standard):
    rows = [("Ann", "I think my plan is better."), ("Ben", "Shut up."), ("Ann", answer), ("Ben", "Hm."), ("Ann", "Right.")]
    fl = [flag("M05", [2], "Ann", 3)]
    assert (2 in supported(rows, "relaxed", fl)) is relaxed and (2 in supported(rows, "standard", fl)) is standard      # (standard already reads a laugh in the answer as joy)
    assert 2 in supported(rows, "strict", fl)                                                                  # strict: only real joy excuses a flagged message


@pytest.mark.parametrize("bid, kept", [("M05", False), ("A05", False), ("B04", True), ("C01", True), ("I07", True), ("J03", True), ("B08", True), ("J01", True)])
def test_a_flagged_shut_up_passes_at_relaxed_only_for_the_flags_that_shut_up_fires_on(bid, kept):
    rows = [("Ann", "I think my plan is better."), ("Ben", "Shut up, Ann."), ("Ann", "ok"), ("Ben", "Hm."), ("Ann", "Right.")]
    assert (2 in supported(rows, "relaxed", [flag(bid, [2], "Ann", 3)])) is kept, bid                                      # a taunt (B04), a personal attack (C01), a smear (I07), a call to exclude (J03), humiliation (B08) and retaliation (J01) are not a plain "shut up": only M05 and the dismissal flags are


def test_a_flagged_mild_message_is_banter_at_the_relaxed_level_and_a_strong_one_is_not():
    rows = [("Ann", "I tried the build."), ("Ben", "Obviously you did."), ("Ann", "ok"), ("Ben", "Hm."), ("Ann", "right")]
    mild, strong = [flag("A01", [2], "Ann", 1)], [flag("A01", [2], "Ann", 4)]
    assert supported(rows, "relaxed", mild) == [] and 2 in supported(rows, "standard", mild)
    assert 2 in supported(rows, "relaxed", strong)                                                              # a flag of strength 3 or more is not mild


def test_relaxed_reads_a_chat_with_nothing_mild_in_it_as_standard_does():
    for rows in ([("Ann", "I'd go with the cheaper vendor."), ("Ben", "I disagree. Their support was slow."), ("Ann", "Fair. Can we put a number on support?"), ("Ben", "Yes.")],
                 [("Ann", "You are a clueless liar."), ("Ben", "And you are a selfish idiot."), ("Ann", "Send it now or else."), ("Ben", "No.")]):
        assert read(rows, "relaxed")[0]["events"] == read(rows, "standard")[0]["events"]


# ---- the tab (read_words) ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["lol you thought that would work? Nice try.", "haha per my last email.", "Some of us have actual jobs, lol.", "haha, of course you did.", "Shut up!! No way!!"])
def test_the_tab_marks_a_dig_with_a_friendly_word_only_at_the_strict_level(text):
    assert T.read_words(text, None, True, "strict")["what"] == "A dig", T.read_words(text, None, True, "strict")
    assert T.read_words(text, None, True, "standard")["what"] != "A dig" and T.read_words(text, None, True)["what"] != "A dig"
    assert T.read_words(text, None, True, "relaxed")["what"] != "A dig"


@pytest.mark.parametrize("text", ["You thought that would work? Nice try.", "Per my last email, I need the file.", "Some of us have actual jobs.", "Of course you did.", "Shut up Viktor.", "Must be nice to have so much free time."])
def test_the_tab_marks_a_plain_dig_at_standard_and_strict_and_at_relaxed_only_when_the_other_person_objected(text):
    for lv in ("strict", "standard"): assert T.read_words(text, None, True, lv)["what"] == "A dig", (lv, text)
    assert T.read_words(text, None, True, "relaxed")["what"] != "A dig" and T.read_words(text, None, True, "relaxed", objected=False)["what"] != "A dig"
    assert T.read_words(text, None, True, "relaxed", objected=True)["what"] == "A dig"
    assert T.read_words(text, None, True, "standard", objected=True) == T.read_words(text, None, True, "standard")                  # (only the relaxed level asks)


def test_the_tab_never_changes_what_the_core_marked():
    ev = {"kind": "harm", "intensity": 2, "codes": ["ESC-02"], "evidence_status": "supported", "sources": [{"source": "rules", "ref": "insult at you"}]}
    for lv in LEVELS: assert T.read_words("lol you idiot", ev, True, lv)["band"] == 3, lv


def test_a_quoted_dig_is_no_dig_at_the_strict_level_either():
    for text in ('Mum says "nobody asked" whenever I talk.', 'He said "per my last email" and walked off.'):
        assert T.read_words(text, None, True, "strict")["what"] != "A dig", text


def test_the_whole_chain_reads_a_friendly_gaming_chat_at_each_level():
    rows = [("Ann", "gg, nice shot"), ("Ben", "calm down, it was a lucky one lol"), ("Ann", "haha whatever, rematch?"), ("Ben", "grow up, you lost fair and square"), ("Ann", "lol ok ok. one more?")]
    assert [stage(rows, lv) for lv in LEVELS] == ["S1", "S0", "S0"]
    tf = read(rows, "strict")[1]["exchanges"][0]; assert [m["n"] for m in tf["messages"] if m["band"] >= 2] == [2]
    assert not [m for lv in ("standard", "relaxed") for e in read(rows, lv)[1]["exchanges"] for m in e["messages"] if m["band"] >= 2]


def test_the_levels_only_move_one_way_on_chats_with_and_without_teasing():
    chats = [MILD, [("Ann", "I lost again"), ("Ben", "lol you idiot"), ("Ann", "haha shut up"), ("Ben", "you're trash lol"), ("Ann", "rematch")],
             [("Ann", "I can't send it today."), ("Ben", "Send it now or else."), ("Ann", "I said no."), ("Ben", "Last chance, send it.")],
             [("Ann", "I tried a new build."), ("Ben", "calm down"), ("Ann", "what?"), ("Ben", "get over it"), ("Ann", "ok"), ("Ben", "grow up"), ("Ann", "...")]]
    for rows in chats:
        s, m, r = (set(supported(rows, lv)) for lv in LEVELS)
        assert r <= m <= s, rows                                                                                  # relaxed marks no more than standard, and standard no more than strict


MADE_UP = Path(__file__).resolve().parents[1] / "evals" / "labelling_set"


@pytest.mark.skipif(not MADE_UP.exists(), reason="the made-up chats are not in this copy")
@pytest.mark.parametrize("name", [f"chat_{i:02d}" for i in range(1, 13)])
def test_on_the_twelve_made_up_chats_relaxed_marks_no_more_than_standard_and_standard_no_more_than_strict(name):
    rows = []
    for line in (MADE_UP / f"{name}.txt").read_text().splitlines():
        if " | " in line:
            _id, rest = line.split(" | ", 1)
            who, _, text = rest.partition(": ")
            if text: rows.append((who, text))
    assert len(rows) > 20
    s, m, r = (set(supported(rows, lv)) for lv in LEVELS)
    assert r <= m <= s, (name, sorted(r - m), sorted(m - s))


# ---- the request, the options and the result ------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_options_list_the_levels_and_where_each_context_starts(client):
    o = client.get("/api/options").json()
    assert [b["key"] for b in o["banter_levels"]] == ["strict", "standard", "relaxed"] and all(b["label"] and b["text"] for b in o["banter_levels"])
    assert {c["key"]: c["banter"] for c in o["contexts"]} == {"general": "standard", "workplace": "standard", "customer_service": "strict", "online_community": "relaxed", "private": "standard", "public_institutions": "strict"}


def run_api(client, context, tracks=("escalation",), chat="sentinel"):
    up = client.post(f"/api/demo?chat={chat}").json()["upload_id"]
    r = client.post("/api/analyse", json=analyse_body(up, sensitivity="very_sensitive", context=context, tracks=list(tracks)))
    return r if r.status_code != 200 else wait_job(client, r.json()["job_id"])["result"]


def test_a_run_uses_the_level_of_its_context_unless_the_person_picked_one(client):
    got = {}
    for name, ctx in (("community", {"key": "online_community", "areas": []}), ("service", {"key": "customer_service", "areas": []}), ("general", {"key": "general", "areas": []}),
                      ("picked", {"key": "online_community", "areas": [], "banter": "strict"}), ("old", {"key": "government", "areas": []})):
        R = run_api(client, ctx); got[name] = (R["summary"]["context"]["banter"], R["talk_flow"]["banter"], R["talk_flow"]["rules"])
    assert [got[k][:2] for k in ("community", "service", "general", "picked", "old")] == [("relaxed", "relaxed"), ("strict", "strict"), ("standard", "standard"), ("strict", "strict"), ("strict", "strict")]
    assert got["picked"][2] == got["service"][2] and len({got[k][2] for k in ("community", "service", "general")}) == 3           # the id of the rules follows the level
    R = run_api(client, {"key": "general", "areas": []}); assert R["summary"]["context"]["banter_label"] == "Standard" and R["summary"]["context"]["label"] == "General"


def test_a_level_that_does_not_exist_is_refused(client):
    r = run_api(client, {"key": "general", "areas": [], "banter": "loud"}); assert r.status_code == 422


def test_the_level_changes_how_the_demo_chat_is_read_and_nothing_else(client):
    runs = {lv: run_api(client, {"key": "general", "areas": [], "banter": lv}, chat="gaming") for lv in LEVELS}
    for lv in LEVELS: assert runs[lv]["talk_flow"]["banter"] == lv and runs[lv]["summary"]["context"]["banter"] == lv
    a, b = runs["standard"], runs["strict"]
    assert a["flags"] == b["flags"] and a["levels"] == b["levels"] and a["summary"]["messages_read"] == b["summary"]["messages_read"]          # the engine, its flags and the counts do not move
    s, m, r = ({e["n"] for e in runs[lv]["escalation"]["events"] if e["kind"] == "harm" and e["evidence_status"] == "supported"} for lv in LEVELS)
    assert r <= m <= s


def test_a_run_without_the_escalation_track_has_no_reading_to_change(client):
    R = run_api(client, {"key": "online_community", "areas": []}, tracks=())
    assert "escalation" not in R and R["summary"]["context"]["banter"] == "relaxed"


# ---- review round E: what the relaxed level wrongly let pass, and where it was slow ---------------------------------------------------------------------------------------------------------------------------------

def tab_marks(rows, level, flags=(), extra=None):
    pr = prep(rows, extra); esc = A.run(pr, list(flags), banter=level); tf = T.run(pr, esc, level)
    return [m["n"] for e in (tf or {"exchanges": []})["exchanges"] for m in e["messages"] if m["what"] == "A dig"]


def test_the_tab_keeps_its_level_after_a_repair():
    base = [("Ann", "I think we should ship on Friday."), ("Ben", "You are such an idiot."), ("Ann", "That was rude."), ("Ben", "I'm sorry, I was out of line."), ("Ann", "Thanks, ok.")]
    calm = [("Cy", "Some of us have actual jobs."), ("Ann", "Right."), ("Ben", "Okay."), ("Ann", "Fine.")]
    no_repair = base[:2] + base[4:]                                                                                      # (the same exchange without the apology and the rude-answer: the dig is message 4 there)
    assert tab_marks(base + calm, "relaxed") == [] == tab_marks(no_repair + calm, "relaxed")                            # a repair earlier in the exchange must not turn the relaxed reading into the standard one
    assert tab_marks(base + calm, "standard") == [6] and tab_marks(no_repair + calm, "standard") == [4]
    objected = [("Cy", "Some of us have actual jobs."), ("Ann", "That's not funny."), ("Ben", "Okay."), ("Ann", "Fine.")]
    assert tab_marks(base + objected, "relaxed") == [6]                                                                 # the benign twin: still marked when the other person objected
    friendly = [("Cy", "haha, of course you did."), ("Ann", "Right."), ("Ben", "Okay."), ("Ann", "Fine.")]
    assert tab_marks(base + friendly, "strict") == [6] and tab_marks(no_repair + friendly, "strict") == [4]            # strict: a friendly word excuses no dig, before or after a repair
    assert tab_marks(base + friendly, "standard") == []


@pytest.mark.parametrize("bid, text, code", [
    ("J03", "Stop it. Everyone, mute her and don't reply to her again.", "ESC-10"),
    ("J01", "Shut up. You complained, so you are off the roster next week.", "ESC-07"),
    ("I07", "I hate you. Everyone knows what you did last season, and I will make sure the whole guild does too.", "ESC-02"),
    ("B08", "Shut up, you are like a toddler with a keyboard.", "ESC-05"),
    ("C01", "Shut it. You are the reason this team never wins.", "ESC-02"),
])
def test_relaxed_does_not_call_mild_what_another_flag_lists_just_because_it_has_a_shut_up_in_it(bid, text, code):
    rows = [("Ann", "I think we should rebalance the raid."), ("Ben", text), ("Ann", "ok"), ("Cy", "Hm."), ("Ann", "Right.")]
    fl = [flag(bid, [2], "Ann", 3)]
    assert 2 in supported(rows, "relaxed", fl) and supported(rows, "relaxed", fl) == supported(rows, "standard", fl), (bid, harm(rows, "relaxed", fl))
    assert stage(rows, "relaxed", fl) == stage(rows, "standard", fl) == "S2"


@pytest.mark.parametrize("bid, text", [("M05", "Shut up."), ("A05", "Shut up, nobody asked."), ("A05", "Stop it, Ann.")])
def test_a_flagged_shut_up_of_the_dismissal_flags_is_still_banter_at_the_relaxed_level(bid, text):
    rows = [("Ann", "I think my plan is better."), ("Ben", text), ("Ann", "ok then"), ("Ben", "Hm."), ("Ann", "Right.")]
    fl = [flag(bid, [2], "Ann", 3)]
    assert 2 not in supported(rows, "relaxed", fl) and 2 in supported(rows, "standard", fl), harm(rows, "relaxed", fl)


def test_relaxed_counts_the_strength_the_core_gives_a_flagged_attack_not_the_strength_of_the_flag():
    chat = [("Ann", "I think we should ship on Friday."), ("Ben", "Calm down, nobody asked."), ("Ann", "You are the reason this team never wins."), ("Ben", "Okay."), ("Ann", "Fine.")]
    for lvl in (2, 3):                                                                                                # a weak flag (risk level 2) of a personal attack is still an attack for the Core (the floor of ESC-02 is 2)
        fl = [flag("C01", [3], "Ben", lvl)]
        assert supported(chat, "relaxed", fl) == [2, 3] == supported(chat, "standard", fl) and stage(chat, "relaxed", fl) == "S3", lvl
    own = [("Ann", "I think we should ship on Friday."), ("Ben", "You are the reason this team never wins."), ("Ann", "Wow."), ("Cy", "Hm."), ("Ben", "Calm down, nobody asked."), ("Ann", "ok")]
    assert 5 in supported(own, "relaxed", [flag("C01", [2], "Ann", 2)])                                               # the writer's own attack, flagged weakly, within ten messages
    weak = [flag("A01", [3], "Ben", 2)]                                                                               # the benign twin: a weak dismissal flag is no attack (the floor of ESC-01 is 1)
    assert supported(chat[:2] + [("Ann", "It is Friday for me too, I think."), chat[3], chat[4]], "relaxed", weak) == []


OBJECTIONS = ["Stop.", "stop", "Enough!", "Ouch.", "I don't like this", "I don't like it when you say that", "I don't appreciate that tone", "why are you doing this", "why would you say that", "That was hurtful.", "you're hurting me", "that's harsh", "That's a bit harsh, Pia.",
              "rude", "Wow, rude.", "that was mean", "That was uncalled for.", "knock it off", "cut it out", "back off", "stop doing that", "stop picking on me", "stop speaking to me like that", "I said stop", "I asked you to stop", "can you stop", "can you not", "please don't",
              "that isn't okay", "that is not nice", "that isn't funny", "that wasn't funny", "not very funny", "what's your problem", "what is wrong with you", "how dare you", "That's disrespectful.", "you're out of line", "I'm not comfortable with this", "this makes me uncomfortable",
              "I feel attacked", "you're bullying me", "that's harassment", "no need for that", "don't be rude", "be nice", "that went too far", "I don't want to talk about this"]
NOT_OBJECTIONS = ["Stop by my desk when you can.", "Enough time for the demo?", "I don't like this font.", "Knock it off the list, please.", "Back off the throttle a little.", "Can you stop by the shop?", "It's harsh weather out there.", "That's low fat, right?", "Be nice to the new guy tomorrow.",
                  "I'm not comfortable with the new chairs.", "Stop it lol", "ouch haha", "OK, I'll write it down.", "I can't come tonight."]


@pytest.mark.parametrize("answer", OBJECTIONS)
def test_relaxed_hears_the_objections_people_really_write(answer):
    rows = [MILD[0], MILD[1], ("Ann", answer), ("Ben", "Okay."), ("Ann", "Fine.")]
    assert supported(rows, "relaxed") == [2] == supported(rows, "standard"), answer


@pytest.mark.parametrize("answer", NOT_OBJECTIONS)
def test_relaxed_does_not_hear_an_objection_in_look_alike_words(answer):
    rows = [MILD[0], MILD[1], ("Ann", answer), ("Ben", "Okay."), ("Ann", "Fine.")]
    assert supported(rows, "relaxed") == [], answer


def test_an_objection_is_the_next_message_of_the_thread_and_a_pasted_block_takes_no_place():
    rows = [("Ann", "I tried the new build."), ("Cy", "who has the key?"), ("Ben", "Thanks for nothing."), ("Dan", "me"), ("Cy", "ok"), ("Dan", "back at five"), ("Ann", "Please stop, that is not okay."), ("Ben", "ok"), ("Ann", "fine"), ("Ben", "right")]
    thread = {i: {"thread": t} for i, t in enumerate("XYXYYYXXXX", 1)}
    esc = lambda ex, lv: A.run(prep(rows, ex), [], banter=lv)
    assert [e["n"] for e in esc(thread, "relaxed")["events"] if e["kind"] == "harm"] == [3] == [e["n"] for e in esc(thread, "standard")["events"] if e["kind"] == "harm"]
    assert [e["n"] for e in esc({}, "relaxed")["events"] if e["kind"] == "harm"] == []                                  # the benign twin: no threads, the objection is four messages later: too late, as before
    pasted = [("Ann", "I tried the new build."), ("Ben", "Thanks for nothing."), ("Cy", "[log]"), ("Cy", "[log]"), ("Ann", "Please stop, that is not okay."), ("Ben", "ok"), ("Ann", "fine")]
    blocks = {3: {"pasted": True}, 4: {"pasted": True}}
    assert [e["n"] for e in A.run(prep(pasted, blocks), [], banter="relaxed")["events"] if e["kind"] == "harm"] == [2]
    plain = [pasted[0], pasted[1], ("Cy", "so where is the log?"), ("Cy", "anyone?"), pasted[4], pasted[5], pasted[6]]                # three readable messages in between: too late
    assert [e["n"] for e in A.run(prep(plain), [], banter="relaxed")["events"] if e["kind"] == "harm"] == []


def test_a_pile_on_and_an_unheard_stop_request_are_not_banter_even_when_every_dig_is_mild():
    rows = [("Ann", "I think we should move the raid to Sunday."), ("Ben", "Calm down, nobody asked."), ("Cy", "Get over it, Ann."), ("Dan", "Who cares what you think."), ("Eve", "Grow up."), ("Ann", "ok.")]
    links = {i: {"src_id": f"m{i}", **({"reply_to": "m1"} if 2 <= i <= 5 else {})} for i in range(1, 7)}
    got = {lv: A.run(prep(rows, links), [], banter=lv) for lv in LEVELS}
    assert got["standard"]["summary"]["highest_stage"] == "S3" == got["relaxed"]["summary"]["highest_stage"]            # four writers at one person: collective targeting, however mild each dig
    assert [e["n"] for e in got["relaxed"]["events"] if e["kind"] == "harm"] == [2, 3, 4, 5]
    two = {lv: A.run(prep(rows[:3] + rows[5:], {i: {"src_id": f"m{i}", **({"reply_to": "m1"} if i in (2, 3) else {})} for i in range(1, 5)}), [], banter=lv) for lv in ("standard", "relaxed")}
    assert two["standard"]["summary"]["highest_stage"] == "S1" and two["relaxed"]["events"] == []                      # the benign twin: one writer more is not a pile-on, and Relaxed lets it pass as before
    neutral = ["so what is next", "the demo on Friday", "ok", "I will prepare the slides", "great", "thanks", "I will check the venue", "good", "and the budget", "I sent it", "good", "ok"]
    for stop in ("Please stop.", "I don't want to talk about this."):                                               # a stop request, and the same writer's mild dig much later
        chat = [("Ann", "I tried the new build."), ("Ben", "Calm down, nobody asked."), ("Ann", stop)] + [("Ben" if i % 2 == 0 else "Ann", t) for i, t in enumerate(neutral)] + [("Ben", "Get over it."), ("Ann", "...")]
        assert stage(chat, "relaxed") == "S3" == stage(chat, "standard"), stop
    unasked = [("Ben", "You keep doing this."), ("Ann", "Please stop."), ("Ben", "ok")] + [("Ben" if i % 2 == 0 else "Ann", t) for i, t in enumerate(neutral)] + [("Ben", "Get over it."), ("Ann", "...")]
    assert supported(unasked, "relaxed") == [] and stage(unasked, "standard") == "S1"                                 # the benign twin: no dig before the request, so nothing was disregarded: a single dig passes


def test_the_tab_marks_the_digs_of_its_own_that_keep_coming_at_the_relaxed_level():
    four = [("Ann", "I think we should ship on Friday."), ("Ben", "Some of us have actual jobs."), ("Ann", "ok"), ("Ben", "Per my last email, the notes need the corrected format."), ("Ann", "ok"), ("Ben", "Of course you did."), ("Ann", "..."), ("Ben", "You people never listen.")]
    assert tab_marks(four, "relaxed") == [2, 4, 6, 8] == tab_marks(four, "standard")
    two = four[:5] + [("Ben", "fine"), ("Ann", "...")]
    assert tab_marks(two, "relaxed") == [] and tab_marks(two, "standard") == [2, 4]                                   # the benign twin: two are banter
    spread = [("Ann", "hi"), ("Ben", "Some of us have actual jobs.")] + [("Ann", "x"), ("Cy", "y")] * 4 + [("Ben", "Of course you did.")] + [("Ann", "x"), ("Cy", "y")] * 4 + [("Ben", "You people never listen."), ("Ann", "...")]
    assert tab_marks(spread, "relaxed") == []


def test_the_relaxed_loops_do_not_scan_every_attack_for_every_dig():
    import random, time
    cand = lambda n, codes, inten: {"n": n, "codes": codes, "intensity": inten, "stance": "endorsed", "source": "rules"}
    M = 6000
    digs = [M + 100 + 6 * k for k in range(M)]; dset = set(digs)
    cands = [cand(i, ["ESC-02"], 2) for i in range(1, M + 1)] + [cand(n, ["ESC-01"], 1) for n in digs]
    authors = {i: ("Ben" if (i <= M or i in dset) else "Cy") for i in range(1, digs[-1] + 1)}; texts = {i: "x" for i in authors}
    t0 = time.perf_counter(); kept = A._relaxed(cands, authors, texts); took = time.perf_counter() - t0
    assert len(kept) == M and took < 1.0, took                                           # the 6,000 spaced digs are banter and go, the 6,000 attacks stay (it took 1.5 s when every dig scanned every attack)
    rnd = random.Random(3)
    for _ in range(300):
        ns = sorted(rnd.sample(range(1, 200), rnd.randint(0, 12))); n = rnd.randint(1, 200)
        assert A.near(ns, n) == any(abs(m - n) <= A.SUSTAINED_SPAN for m in ns)         # the bisection says what the scan said


def test_reading_one_chat_at_one_level_leaves_no_trace_on_the_next():
    rows = MILD + [("Cy", "Get over it."), ("Ann", "ok")]
    first = [harm(rows, lv) for lv in ("relaxed", "standard", "strict", "relaxed")]
    assert first[0] == first[3] and first[1] == harm(rows, "standard")
    assert [read(rows, "relaxed")[1]["rules"], read(rows, "standard")[1]["rules"]] == [T.rules_id("relaxed"), T.rules_id("standard")]


@pytest.mark.parametrize("text", ["Calm down or I'll report you.", "Stop whining or I'm blocking you.", "Get over it or you're out of the team.", "Nobody asked, so shut it or you're banned."])
def test_relaxed_does_not_call_a_dig_mild_when_it_carries_an_ultimatum(text):
    rows = [("Ann", "I think we should rebalance the raid."), ("Ben", text), ("Ann", "ok"), ("Cy", "Hm."), ("Ann", "Right.")]
    assert stage(rows, "relaxed") == stage(rows, "standard") == "S1" and supported(rows, "relaxed") == [2]


@pytest.mark.parametrize("text", ["Calm down, or do you want to talk about it?", "Get over it, or I'll buy you a coffee.", "Calm down, nobody asked.", "Get over it, the report is out."])
def test_a_dig_without_an_ultimatum_in_it_is_still_banter_at_the_relaxed_level(text):
    rows = [("Ann", "I think we should rebalance the raid."), ("Ben", text), ("Ann", "ok"), ("Cy", "Hm."), ("Ann", "Right.")]
    assert supported(rows, "relaxed") == [] and stage(rows, "standard") == "S1"


def test_the_id_of_the_relaxed_rules_follows_the_trajectories_and_flags_it_keeps(monkeypatch):
    before = {lv: T.rules_id(lv) for lv in LEVELS}
    monkeypatch.setattr(A, "PATTERN_KEEP", ()); changed = {lv: T.rules_id(lv) for lv in LEVELS}
    assert changed["standard"] == before["standard"] and changed["relaxed"] != before["relaxed"]
    monkeypatch.undo(); monkeypatch.setattr(A, "SHUT_UP_FLAGS", frozenset({"M05", "A05"}))
    assert T.rules_id("standard") == before["standard"] and T.rules_id("relaxed") != before["relaxed"]


def test_a_writers_own_short_lines_after_a_dig_do_not_use_up_the_window_for_an_objection():
    lines = [("Ann", "I tried the new build."), ("Ben", "Thanks for nothing."), ("Ben", "jk"), ("Ben", "relax"), ("Ann", "That's not funny."), ("Ben", "ok"), ("Ann", "fine")]
    assert supported(lines, "relaxed") == [2] == supported(lines, "standard") and 2 in tab_marks([("Ann", "x"), ("Ben", "Some of us have actual jobs."), ("Ben", "jk"), ("Ben", "relax"), ("Ann", "That's not funny."), ("Ben", "ok"), ("Ann", "fine")], "relaxed")
    later = [lines[0], lines[1], ("Cy", "where is the log?"), ("Cy", "anyone?"), ("Ann", "That's not funny."), ("Ben", "ok"), ("Ann", "fine")]          # the benign twin: two messages by someone else came first, the objection is the third: too late
    assert supported(later, "relaxed") == []
    far = [lines[0], lines[1]] + [("Ben", "x")] * 6 + [("Ann", "That's not funny."), ("Ben", "ok")]                                                          # and the writer cannot keep the window open for ever: six messages
    assert supported(far, "relaxed") == []


# ---- review F: what only the strict level marks is a mild mark and never more; what the standard level marks, the strict level reads the same ------------------------------------------------------------------------

def preds_of(rows, level, flags=()):
    return sorted({p["id"] for ep in read(rows, level, flags)[0]["episodes"] for p in ep["predicates"] if p["status"] == "supported"})


FRIENDLY_CHATS = {
    "stop it, said laughing": [("Ann", "I tried the new recipe"), ("Ben", "lol you idiot, you burnt it"), ("Ann", "haha stop it 😂"), ("Ben", "lol you're trash at cooking"), ("Ann", "😂 ok ok")],
    "a roast that goes on": [("Ann", "so who is winning"), ("Ben", "me obviously"), ("Ann", "ok"), ("Ben", "gg"), ("Ann", "nice"), ("Ben", "yeah"), ("Ann", "lol you idiot"), ("Ben", "haha you're trash"), ("Ann", "lol you clown"), ("Ben", "haha you wish"),
                             ("Ann", "lol you're such a baby"), ("Ben", "haha you're such a drama queen")],
    "everyone teases the birthday person": [("Ann", "Thanks for coming! 🎂"), ("Ben", "lol you're getting old"), ("Ann", "haha thanks Ben"), ("Cat", "haha you're such a drama queen, I love you"), ("Ann", "haha love you too"),
                                            ("Dan", "you idiot, you forgot the candles again 😂"), ("Ann", "haha I know"), ("Eve", "lol you're such a nerd"), ("Ann", "😂")],
}


@pytest.mark.parametrize("name", list(FRIENDLY_CHATS))
def test_strict_gives_friendly_teasing_the_first_stage_and_no_trajectory(name):
    rows = FRIENDLY_CHATS[name]
    assert stage(rows, "strict") == "S1" and preds_of(rows, "strict") == [] and stage(rows, "standard") == "S0", name              # a laugh makes the dig milder; it does not make a conflict of it
    assert {e["intensity"] for e in read(rows, "strict")[0]["events"] if e["kind"] == "harm"} == {1}


def test_the_same_chats_without_a_laugh_are_a_trajectory_at_every_level():                                                              # the hostile twin: nothing is excused, so nothing is capped
    rows = [("Ann", "I tried the new recipe"), ("Ben", "You are such an idiot, you burnt it."), ("Ann", "Please stop."), ("Ben", "You are a clueless loser.")]
    assert [stage(rows, lv) for lv in LEVELS] == ["S3", "S3", "S3"] and preds_of(rows, "strict") == ["boundary_disregard"] == preds_of(rows, "standard")
    rows = [("Ann", "I tried a new build."), ("Ben", "calm down"), ("Ann", "ok"), ("Ben", "get over it"), ("Ann", "what?"), ("Ben", "grow up"), ("Ann", "...")]
    assert stage(rows, "strict") == stage(rows, "standard") == "S1"


def test_a_real_attack_after_a_joke_is_the_stage_of_the_attack_at_the_strict_level_as_at_the_standard_one():
    rows = [("Ann", "I lost again"), ("Ben", "lol you idiot"), ("Ann", "haha"), ("Ben", "You are such an idiot.")]
    assert [stage(rows, lv) for lv in LEVELS] == ["S2", "S2", "S2"] and preds_of(rows, "strict") == []                                # (the joke is no earlier incident that the attack rises from)
    plain = [("Ann", "I lost again"), ("Ben", "Calm down."), ("Ann", "haha"), ("Ben", "You are such an idiot.")]
    assert [stage(plain, lv) for lv in LEVELS] == ["S3", "S3", "S3"]                                                                    # a dig that is meant is one


def test_strict_marks_never_lift_the_stage_above_what_the_standard_level_gives_or_the_first_stage():
    for rows in FRIENDLY_CHATS.values():
        for fl in ([], [flag("B13", [2, 4], "Ann", 2)], [flag("M05", [3], "Ann", 3), flag("A01", [2, 4], "Ann", 2)]):
            order = ("S0", "S1", "S2", "S3", "S4")
            assert order.index(stage(rows, "strict", fl)) <= max(order.index(stage(rows, "standard", fl)), 1), (rows, fl)


def test_a_message_that_the_standard_level_marks_is_read_by_the_strict_level_exactly_as_the_standard_level_reads_it():
    rows = [("Ben", "I'm sure you know best, doc, I'll follow your advice."), ("Ben", "stop it 😂"), ("Ann", "haha shut up")]
    fl = [flag("B01", [2], "Ann", 2), flag("B13", [3, 2], "Ann", 1)]                                  # message 2 has a flag that a laugh never excuses (B01) and one that it does (B13): the standard level merges them into one strength-2 event
    got = {lv: {e["n"]: (e["codes"], e["intensity"], e["stance"]) for e in read(rows, lv, fl)[0]["events"] if e["kind"] == "harm"} for lv in LEVELS}
    assert got["strict"][2] == got["standard"][2] and got["standard"][2][1] == 2 and got["strict"][2][2] == "endorsed", got      # softened, it was strength 1: the strict level read a real attack weaker
    rows = [("Ann", "I got the job!"), ("Ben", "haha you idiot, calm down"), ("Ann", "lol")]                                           # (the benign twin: a laugh and no flag that a laugh never excuses: only the strict level marks it, as a mild mark)
    fl = [flag("M05", [2], "Ann", 2)]
    assert [(e["n"], e["intensity"], e["stance"]) for e in read(rows, "strict", fl)[0]["events"] if e["kind"] == "harm"] == [(2, 1, "endorsed")]
    assert [(e["n"], e["intensity"], e["stance"]) for e in read(rows, "standard", fl)[0]["events"] if e["kind"] == "harm"] == [(2, None, "humour")]


def test_strict_never_reads_a_message_weaker_than_standard_on_random_chats_with_flags():
    import random
    rnd = random.Random(4); lines = ["lol you idiot", "haha shut up", "stop it 😂", "Calm down lol, nobody asked", "you owe me one, kidding", "haha grow up", "Please stop.", "lol send it now or else", "ok", "Shut up, that's wonderful news!", "I'm sure you know best, thanks"]
    for _ in range(300):
        rows = [(rnd.choice(("Ann", "Ben", "Cy")), rnd.choice(lines)) for _ in range(rnd.choice((3, 4, 6)))]
        fl = [flag(rnd.choice(("A01", "B01", "B03", "B13", "M05", "B08", "J01", "I07")), rnd.sample(range(1, len(rows) + 1), rnd.choice((1, 2))), "Ann", rnd.choice((1, 2, 3))) for _ in range(rnd.choice((0, 1, 2, 3)))]
        s = {e["n"]: e["intensity"] for e in read(rows, "strict", fl)[0]["events"] if e["kind"] == "harm" and e["evidence_status"] == "supported"}
        d = {e["n"]: e["intensity"] for e in read(rows, "standard", fl)[0]["events"] if e["kind"] == "harm" and e["evidence_status"] == "supported"}
        assert all(n in s and s[n] >= i for n, i in d.items()), (rows, fl, s, d)


def test_the_words_of_the_levels_promise_only_what_the_reading_does():
    texts = {b["key"]: b["text"] for b in contexts.banter_options()}
    assert all("threat" not in t for t in texts.values())                                                                  # the word rules of the Escalation page read ultimatums and pressure; a threat of harm goes to the safety process
    for lv in ("standard", "relaxed"):
        assert "no laugh" in texts[lv]                                                                                      # an insult said with a laugh is excused at these levels: the words may not say that every insult is marked
        assert one("lol you idiot", lv) == [(["ESC-02"], "humour")] and one("You are such an idiot.", lv) == [(["ESC-02"], "endorsed")]
    assert one("I will hurt you if you do that again.", "standard") == []
    assert one("haha send it now or else", "relaxed") == [(["ESC-04"], "endorsed")]                                          # an ultimatum, with or without a laugh


def test_a_mild_flag_that_relaxed_leaves_out_does_not_move_the_target_of_a_message_that_is_still_marked():
    rows = [("Dee", "haha grow up"), ("Ben", "I didn't break it, but I'll help you fix it."), ("Dee", "I said no."), ("Ann", 'someone replied "youre a nightmare" under my post, and honestly it made my day.')]
    fl = [flag("C06", [3], "Ann", 1), flag("K01", [2, 3], None, 2)]                                   # message 3: a mild taunt aimed at Ann (left out as banter) and a pressure flag (kept)
    got = {lv: {e["n"]: e["target"] for e in read(rows, lv, fl)[0]["events"] if e["kind"] == "harm" and e["evidence_status"] == "supported"} for lv in LEVELS}
    assert got["relaxed"][3] == got["standard"][3] == got["strict"][3]                                 # the target the dropped flag named stays: it was not Ben, who then seemed to be hit back (a reciprocal hostility made S3 of it)
    assert [stage(rows, lv, fl) for lv in LEVELS] == ["S2", "S2", "S2"]
    rows = [("Ann", "sorry, my bad"), ("Ben", "lol calm down"), ("Ann", "rematch?"), ("Ben", "thanks!")]                  # the benign twin: nothing is named by a flag, so nothing moves
    assert [stage(rows, lv) for lv in LEVELS] == ["S1", "S0", "S0"]


def test_strict_keeps_marking_a_laughing_insult_that_a_flag_the_standard_level_never_excuses_also_lists():       # (a first form of the fix gave such a message the standard reading, which is silence: a mark was lost)
    rows = [("Ann", "I can't send it today."), ("Ben", "haha you're such a drama queen, I love you"), ("Ann", "ok")]
    fl = [flag("F02", [2], "Ann", 3)]
    assert 2 in supported(rows, "strict", fl) and 2 not in supported(rows, "standard", fl)
    assert stage(rows, "strict", fl) == "S2"


# ---- round 5b (the owner's "Yes, fix it"): a smear, an exclusion after a complaint and a call to exclude are not jokes ------------------------------------------------------------------------------------------------------

def test_the_flags_that_nothing_friendly_excuses():
    assert A.NO_EXCUSE == frozenset({"B01", "B02", "B03", "B07", "I07", "J01", "J03"})                                  # sarcasm, derisive agreement, a backhanded compliment, mockery; a smear, exclusion after a complaint, a call to exclude


@pytest.mark.parametrize("bid, text, code", [
    ("J03", "Get out of here. Go. Leave the group, all of you are done with her.", "ESC-10"),
    ("J03", "haha everyone mute her and don't reply to her again lol", "ESC-10"),
    ("J01", "You complained, so you are off the roster next week, haha.", "ESC-07"),
    ("I07", "Everyone knows what you did last season, wow, and I will make sure the whole guild does too lol.", "ESC-02"),
    ("I07", "Congratulations on the promotion, everyone knows how you got it.", "ESC-02"),
])
@pytest.mark.parametrize("level", LEVELS)
def test_a_smear_an_exclusion_after_a_complaint_and_a_call_to_exclude_stay_marked_with_a_laugh_or_a_warm_word_next_to_them(level, bid, text, code):
    rows = [("Ann", "I think we should rebalance the raid."), ("Ben", text), ("Ann", "haha ok"), ("Cy", "lol"), ("Ann", "Right.")]
    got = A.flag_candidates([flag(bid, [2], "Ann", 3)], {"Ann": "P1"}, {i: ("P1" if w == "Ann" else "P2") for i, (w, _t) in enumerate(rows, 1)}, {i: t for i, (_w, t) in enumerate(rows, 1)}, level)
    assert [(c["codes"][0], c["stance"]) for c in got] == [(code, "endorsed")], (level, got)
    assert 2 in supported(rows, level, [flag(bid, [2], "Ann", 3)])


@pytest.mark.parametrize("bid, text", [("M05", "Shut up, you're killing me, that's hilarious haha"), ("A05", "haha shut up, I love it"), ("B13", "lol you absolute legend, get out of here"), ("C01", "haha you're such a drama queen")])
def test_the_same_friendly_words_still_excuse_the_flags_that_a_friendly_word_may_excuse(bid, text):
    rows = [("Ann", "I got the job!"), ("Ben", text), ("Ann", "haha thanks")]
    got = A.flag_candidates([flag(bid, [2], "Ann", 3)], {"Ann": "P1"}, {1: "P1", 2: "P2", 3: "P1"}, {i: t for i, (_w, t) in enumerate(rows, 1)}, "standard")
    assert [c["stance"] for c in got] == ["humour"], (bid, got)                                                          # the benign twin: nothing changed for them


def test_the_call_to_leave_the_group_is_marked_at_every_level_and_the_id_of_the_rules_changed():
    rows = [("Ann", "I think we should rebalance the raid."), ("Ben", "Get out of here. Go. Leave the group, all of you are done with her."), ("Ann", "ok"), ("Cy", "Hm."), ("Ann", "Right.")]
    assert [stage(rows, lv) for lv in LEVELS] == ["S0", "S0", "S0"]                                                         # (the flag is what marks it; the word rules do not read "get out of here")
    assert [stage(rows, lv, [flag("J03", [2], "Ann", 2)]) for lv in LEVELS] == ["S1", "S1", "S1"]                          # a flag of strength 1 or 2: the first stage
    assert [stage(rows, lv, [flag("J03", [2], "Ann", 3)]) for lv in LEVELS] == ["S2", "S2", "S2"]                          # a flag of strength 3 or more: a hostile incident
    assert T.rules_id() != "fa8e0339"                                                                                      # the Standard reading changed: the id that labels carry says so (labels made before are made under other rules)
