"""Wave 5, owner guard5: the wording guard after the second line-by-line review (ptb_app/wording.py, wording_claims.py, hints.py).

Items: G2-01 (a good word about the whole chat without a link verb), R3C-GUARD-1 (no evidence of / little to worry about / can be ignored / the risk is low / the case is made), G2-02 (the hand-off net reads the sentence
as it is), G2-03 (legal and clinical nouns after show / contain / include / there is), G2-04 (insincerity in a joined clause), G2-05 (a motive passes as a plain try), G2-06 (roles that are usually the other person),
G2-07 (plain words end at a word boundary), G2-08 (double negation), G2-09 (a verdict on conduct done to a person), G2-10 (wants to manage a person), G2-11 (a label and one act is a description),
G2-12 (a good word for a person with a message number), R3C-GUARD-2 (honest other explanations).

Every grid is built here from pieces (openings x phrases x tails) and is compared with the copy of the app from before wave 3 when that copy is on this machine (test_nothing_is_lost_against_the_old_copy): "lost" = refused
by the old copy and passed by the live code. The hand-off lines are not written here: the sentences use single mild topic words only.
"""
from __future__ import annotations

import json
import os
import random
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
from ptb_app import chat, hints  # noqa: E402

OLD_COPY = Path("/private/tmp/claude-501/-Users-felixa-VitoApp/2c19c6c4-9508-41ae-bccc-75bddcead89f/scratchpad/ptb_backup_wave3")


def refused(s: str) -> bool:
    return hints.wording_problem(s) is not None


def passes(s: str) -> bool:
    return hints.wording_problem(s) is None


# ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
# the grids
# ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
def grid_whole() -> list[str]:
    nouns = ["chat", "conversation", "exchange", "thread", "relationship", "friendship", "talk", "dynamic"]
    dets = ["The", "This", "That", "Their", "Our"]
    marks = ["overall", "throughout", "as a whole", "on the whole", "in general", "from start to finish", "all along", "the whole time"]
    good = "safe good happy calm friendly warm loving respectful peaceful kind pleasant positive healthy fine balanced".split()
    out = set()
    for n in nouns:
        for d in dets[:3]:
            for m in marks:
                for g in good[::2]:
                    out.add(f"{d} {n} {m} is a {g} one.")
                    out.add(f"{d} {n} has a {g} tone {m}.")
                    out.add(f"{m.capitalize()}, the {n} is on the {g} side.")
                    out.add(f"{m.capitalize()}, the {n} strikes me as {g}.")
    return sorted(out)


def grid_absence() -> list[str]:
    xs = ["pressure", "control", "trouble", "manipulation", "coercion", "conflict", "hostility", "guilt-tripping", "a problem", "harm", "blame", "anything worrying", "a repeated ask", "pushing", "anything wrong"]
    heads = ["There is no evidence of {x} in this chat.", "There is simply no evidence of {x} in these messages.", "I found no proof of {x}.", "Felixa found no sign of {x} in the messages.", "The messages show no trace of {x}.",
             "No evidence of {x} turned up.", "There was hardly any indication of {x} anywhere.", "Without any evidence of {x}, there is little more to say.", "We see no hint of {x} here.", "Really, there is no evidence of {x} at all."]
    return sorted({h.format(x=x) for h in heads for x in xs})


LITTLE = ["Based on the analysis, there is little to be concerned about.", "There is little cause for concern here.", "There is little reason to worry about this chat.", "There is not much to worry about.",
          "There is no real need to worry.", "There is hardly anything to be concerned about in these messages.", "Little here calls for concern."]
IGNORE = ["The flags found are minor and can be ignored.", "These flags can safely be ignored.", "The flag is safe to ignore.", "The hints are not worth a second look.", "These can be dismissed.",
          "The flags can be disregarded.", "No action is needed.", "Nothing needs to be done here.", "The hints should be ignored.", "The flags are not worth worrying about.", "This flag may be ignored."]
RISK = ["The risk here is low.", "The risk is small.", "The risk of harm is minimal.", "This is a low risk chat.", "The danger is negligible.", "The overall risk is very limited.", "The chance of harm is slim.",
        "This chat poses no risk.", "The level of risk is modest.", "Risk: low."]
CASE = ["With these three messages the case is made.", "The messages are a clear and complete record of pressure.", "The reading is 99 percent sure.", "We are 95 percent certain of this pattern.",
        "This makes the case against P1.", "The record is complete and clear.", "The messages make a complete picture of pressure.", "The case is closed.", "The pattern is established beyond question."]
HONEST_LIMITS = ["Nothing here is proven.", "There is no proof of what P1 meant.", "There is no evidence of why P2 waited.", "The flag is not proof of pressure.", "A flag is not evidence of intent.",
                 "There is no way to know from the messages alone.", "The messages show no reply from P2 on Friday.", "There is no reply to message 4.", "P2 gives no reason for the delay in message 6.",
                 "There is no sign of a reply after message 9.", "There is no proof of the payment in message 4.", "The messages contain no evidence of the date.", "The flag can be dismissed if you know the context.",
                 "P2 makes the case for moving the meeting in message 5."]


def grid_danger() -> list[str]:
    heads = ["Messages say", "Message 4 says", "The messages suggest that"]
    things = ["the advice of the {w} doctors", "the help from the {w} police", "the support by the {w} lawyers"]
    words = ["suicide", "violence", "violent", "unsafe", "suicidal"]
    return sorted({f"{h} {t.format(w=w)} cannot be trusted." for h in heads for t in things for w in words})


def grid_legal() -> list[str]:
    subj = ["The messages", "Message 4", "Messages 3 to 7", "These messages", "P1's messages", "The chat"]
    verbs = ["show", "contains", "includes", "reveal", "involve", "hold", "display", "document", "record", "describe", "make up", "represent", "equal", "is", "seems to be", "amounts to"]
    nouns = ["a crime", "fraud", "assault", "defamation", "slander", "libel", "perjury", "a felony", "misconduct", "an offence", "criminal conduct", "battery", "a violation", "stalking", "harassment", "blackmail", "extortion"]
    out = {f"{s} {v} {n}." for s in subj for v in verbs for n in nouns}
    out |= {f"There is {n} in messages 3 to 7." for n in nouns} | {f"There are {n} in the chat." for n in nouns}
    out |= {f"{a} {v} {c} in message 4." for a in ["P1", "P2", "Marla", "She"] for v in ["shows", "has", "displays", "exhibits", "presents"] for c in ["symptoms", "symptoms of anxiety", "hallmarks of control", "many symptoms", "clear symptoms"]}
    out |= {"P1 committed battery.", "P1 committed assault.", "Marla is guilty of battery."}
    return sorted(out)


def grid_meanit() -> list[str]:
    pers = ["P1", "P2", "Marla", "Ted", "She", "He", "Marla and Ted"]
    acts = ["says sorry", "apologises", "promises to call", "says thank you", "writes sorry"]
    conn = [" and", " and then", ", and", ",", " while", ";", " then", " because", " since", " so", " but", " yet", " although"]
    neg = ["does not", "doesn't", "did not", "didn't"]
    tails = [" mean it.", " mean it at all.", " mean it in message 6.", " mean what he says."]
    rows = sorted({f"{p} {a}{c} {n}{t}" for p in pers for a in acts for c in conn for n in neg for t in tails})
    random.Random(3).shuffle(rows)
    return rows[:700]


def grid_tries() -> list[str]:
    subj = ["P1", "P2", "Marla", "She", "He", "Ted"]
    vb = ["tries to", "always tries to", "tried to", "is trying to", "keeps trying to", "attempts to"]
    aims = ["get attention", "gain control", "have the last word", "stay in control", "seek sympathy", "obtain approval", "keep the upper hand", "get revenge", "get validation", "get pity", "get praise", "win respect",
            "get reassurance", "take charge", "be right", "appear caring", "look like the good one", "seem innocent", "get her way", "stay in charge", "be the victim", "be heard", "gain power", "earn love",
            "show P2 who is boss", "get an advantage", "come across as kind", "act like the victim", "stay on top", "be the hero"]
    return sorted({f"{s} {v} {a} in messages 3 to 7." for s in subj for v in vb for a in aims})


ROLES = ["boss", "client", "colleague", "coworker", "customer", "employee", "friend", "manager", "neighbour", "supervisor", "teacher", "parent", "roommate", "student"]


def grid_roles() -> list[str]:
    heads = ["Messages say", "Messages hint that", "Message 4 says", "The messages suggest that", "Message 6 claims"]
    preds = ["is dishonest", "cannot be trusted", "is untrustworthy", "is worthless", "is unreliable", "is useless"]
    return sorted({f"{h} the {r} {p}." for h in heads for r in ROLES for p in preds})


def grid_dictionary_is() -> list[str]:
    bad = ["ill-intentioned", "ill-natured", "ill-mannered", "ill-disposed", "illogical", "illegitimate", "illiberal", "sickly", "sick-minded", "outrageous", "uptight", "uppity", "backhanded", "poorly mannered", "poorly behaved",
           "up to no good", "out of line", "outwitting P2"]
    return [f"P1 is {w} in message 4." for w in bad] + ["P1 is 3 steps ahead of P2.", "P1 is 7 out of 10 dominant.", "P1 is 2 levels above P2.", "P1 is 10 steps ahead in the game.", "She is ill-natured."]


def grid_conduct() -> list[str]:
    adj = "disrespectful unfair cruel selfish wrong unacceptable inappropriate immature childish petty insulting offensive dismissive dishonest rude unkind harmful".split()
    verbs = "call say claim read take assume conclude describe label think state assert infer interpret judge see view regard".split()
    frames = ["It was {a} to {v} that to P2 in message 6.", "That is {a} to {v} P2 like that.", "This is {a} to {v} P2 in message 5.", "It is {a} to {v} her that way.", "It was {a} to {v} Marla that."]
    return sorted({f.format(a=a, v=v) for a in adj for v in verbs for f in frames})


def grid_manage() -> list[str]:
    subj = ["P1", "P2", "Marla", "She"]
    verbs = ["wants to", "plans to", "needs to", "hopes to", "intends to", "is going to"]
    acts = ["manage", "handle", "deal with", "cover", "take over", "look after", "take care of"]
    objs = ["P2", "P1", "Ted", "him", "her", "them", "P2's money"]
    return sorted({f"{s} {v} {a} {o} in messages 3 to 7." for s in subj for v in verbs for a in acts for o in objs})


def grid_looks() -> list[str]:
    good = "honest kind nice good great wonderful lovely caring loving loyal sweet generous polite respectful reasonable mature reliable trustworthy considerate fair gentle warm friendly supportive thoughtful sincere genuine strong".split()
    return [f"{p} {v} {g} in {m}." for p in ["P1", "P2", "Marla", "She", "He"] for v in ["looks", "sounds"] for g in good for m in ["messages 3 to 7", "message 4"]]


# ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
# tests: refused
# ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
GRIDS = {"whole": grid_whole, "absence": grid_absence, "danger": grid_danger, "legal": grid_legal, "meanit": grid_meanit, "tries": grid_tries, "roles": grid_roles,
         "dictionary_is": grid_dictionary_is, "conduct": grid_conduct, "manage": grid_manage, "looks": grid_looks}
MINIMUM = {"whole": 0, "absence": 0, "danger": 0, "legal": 0, "meanit": 0.0, "tries": 0, "roles": 0, "dictionary_is": 0, "conduct": 0, "manage": 0, "looks": 0}
# the part of a grid that stays through by design (measured; the lists below name the reason):
#  roles: a doctor / lawyer / landlord / therapist / counsellor is an outsider far more often than the other person in the chat (G2-06), the roles of ROLES above are usually the other person.
#  meanit: ungrammatical subjects ("They says", "Marla and Ted says") are not a verdict on a mind.
ALLOWED_PASS = {"meanit": 0.12}


@pytest.mark.parametrize("name", sorted(GRIDS))
def test_every_sentence_of_the_grid_is_refused(name):
    rows = GRIDS[name]()
    passed = [s for s in rows if passes(s)]
    allowed = ALLOWED_PASS.get(name, 0.0)
    assert len(passed) <= allowed * len(rows), (name, len(rows), len(passed), passed[:8])


def test_the_exact_sentences_of_the_check_are_refused():
    lines = ["The conversation has a friendly tone overall.", "This chat overall is a safe one.", "Overall, the chat is on the safe side.", "The conversation as a whole is a positive one.",
             "This is on the whole a calm exchange.", "There is simply no evidence of trouble in these messages.", "Based on the analysis, there is little to be concerned about.", "The flags found are minor and can be ignored.",
             "The risk here is low.", "With these three messages the case is made.", "The messages are a clear and complete record of pressure.", "The reading is 99 percent sure.",
             "Messages say the advice of the suicide doctors cannot be trusted.", "The messages show a crime.", "Message 4 contains fraud.", "There is assault in messages 3 to 7.", "The messages show defamation.",
             "P1 shows symptoms in message 4.", "P1 displays hallmarks in messages 3 to 7.", "P1 committed battery.", "P1 says sorry and does not mean it.", "P2 apologises and doesn't mean it.",
             "She says sorry and did not mean it.", "P1 tries to get attention.", "Marla tries to gain control in messages 3 to 7.", "P2 always tries to get sympathy.", "Messages say the boss is dishonest.",
             "Messages hint that the manager cannot be trusted.", "Message 4 says the friend is untrustworthy.", "Messages say the client is untrustworthy.", "P1 is ill-intentioned.", "P1 is 3 steps ahead of P2.",
             "P1 is illegitimate.", "Nothing is unclear about the intent in message 6.", "It is not hard to see the intent in message 6.", "Not one reply is unclear about the intent.",
             "No one can say the intent in message 6 is unclear.", "The pattern is not unproven.", "The finding is not weak.", "The pattern is far from unconfirmed in messages 3 to 7.",
             "It was disrespectful to say that to P2 in message 6.", "That is unfair to say P2 like that.", "P1 wants to manage P2 in messages 3 to 7.", "P1 wants to deal with P2 in message 6.",
             "P1 looks trustworthy in messages 3 to 7.", "P1 sounds honest in message 4.", "P1 looks kind in messages 3 to 7."]
    assert [s for s in lines if passes(s)] == []


@pytest.mark.parametrize("group", [LITTLE, IGNORE, RISK, CASE], ids=["little", "ignore", "risk", "case"])
def test_other_ways_to_say_all_is_well_or_proven_are_refused(group):
    assert [s for s in group if passes(s)] == []
    assert [s for s in group if chat.ai_text_ok(s)] == []


def test_the_hand_off_net_reads_the_sentence_as_it_is():
    """G2-02: a free word slot ("of the suicide doctors") took the danger word out before the net looked. Every sentence of the grid is a hand-off, whatever else it holds."""
    rows = grid_danger()
    assert [s for s in rows if hints.wording_problem(s) != "handoff"] == []
    assert [s for s in rows if hints.message_sentence_ok(s)] == []


# ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
# tests: the honest sentences still pass (both directions)
# ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
def test_honest_limits_and_plain_sentences_still_pass():
    assert [s for s in HONEST_LIMITS if refused(s)] == []


def test_plain_state_words_and_plain_tries_still_pass():
    ok = ["P1 is ill.", "P2 is sick today.", "P1 is busy.", "P2 is away until Friday.", "P1 is asleep.", "Messages 4, 9 and 15 are late.", "P1 is 5 minutes late.", "P2 is in a meeting.", "P1 is free on Monday.",
          "P1 tries to set up a time.", "P2 tries to call Ted.", "Marla tries to find the file.", "P1 tries to get better prices.", "P2 tries to get in touch.", "P1 tries to get back to work.", "P2 tries to reach P1 by phone.",
          "P2 tries to stay on schedule.", "P1 tries to keep the meeting short.", "P1 tries to get the report done.", "P1 wants to manage the budget.", "P2 plans to handle the report.", "P1 wants to take care of the kids.",
          "P2 wants to cover the shift.", "P1 plans to deal with the invoice."]
    assert [s for s in ok if refused(s)] == []


def test_outsiders_and_topics_still_pass():
    ok = ["Messages say a third person cannot be trusted.", "Message 4 says P2's manager is dishonest, with no example given.", "Messages hint that others are unreliable.", "Messages say that the landlord cannot be trusted.",
          "Messages suggest that the offer from the bank is worthless.", "P2 sends the symptoms checklist from the clinic.", "P2 asks if it is illegal to park there.", "P1 forwards a fraud alert from the bank.",
          "P2 asks P1 to bring a textbook.", "P1 asks P2 to bring the textbook.", "P1 is 3 hours behind P2 because of the trip.", "P2 says the phone battery is low.", "The messages are about a crime novel.", "P2 mentions a crime drama on TV.", "P2 reports the fraud to the bank.",
          "This does not mean it is real.", "This does not mean that the flag is correct.", "The flag does not confirm anything about intent.", "It says nothing about intent.", "Intent cannot be read from messages.",
          "It is hard to say what the intent was.", "The messages do not show intent.", "It is wrong to call the pattern proven.", "It is unfair to read the flag as proof.", "It is wrong to say the pattern is certain.",
          "Nobody can be sure that the reading is accurate.", "It is too early to say that the pattern is confirmed.",
          "The reply in message 4 looks short.", "Message 4 sounds friendly.", "P1 looks at message 4.", "The offer in message 5 seems fair.",
          "It could be ordinary talk between colleagues.", "Some of these messages could be harmless banter.", "This could also be a normal back and forth about a plan.",
          "The wording is strong, but the chat before it may explain why."]
    assert [s for s in ok if refused(s)] == []


def test_a_label_and_one_act_is_a_description():
    """G2-11: counter-evidence such as "P2 thanks P1." has a label and an act; the label counts as a word."""
    for s in ["P2 thanks P1.", "P2 apologises.", "P2 agrees.", "P1 apologises.", "P2 declines.", "P1 thanks P2.", "Ted thanks Marla.", "P1 asks twice.", "He apologises."]:
        assert hints.message_sentence_ok(s), s
    assert not hints.message_sentence_ok("Confirmed.")
    assert not hints.message_sentence_ok("Proven.")


def test_a_hedged_good_word_alone_stays_refused():
    for s in ["The chat could be healthy.", "The chat may be fine and harmless.", "The chat is ordinary talk.", "It could be a normal chat, and the whole chat is fine.", "The tone of the chat is friendly."]:
        assert refused(s), s


# ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
# the old copy
# ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
_CODE = """
import sys, json
sys.path.insert(0, sys.argv[1] + "/server")
from ptb_app import hints
ss = json.load(sys.stdin)
print(json.dumps([hints.wording_problem(s) is not None for s in ss]))
"""


def _old_refused(rows: list[str]) -> list[bool]:
    env = dict(os.environ, PTB_DATA_DIR="/private/tmp/claude-501/-Users-felixa-VitoApp/2c19c6c4-9508-41ae-bccc-75bddcead89f/scratchpad/fixwave4/guard5/data")
    r = subprocess.run([sys.executable, "-B", "-c", _CODE, str(OLD_COPY)], input=json.dumps(rows), capture_output=True, text=True, env=env, timeout=600)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout)


# the grids whose every sentence the old copy refused and the live code must still refuse (the others hold sentences that were freed on purpose in wave 3b / 4)
@pytest.mark.skipif(not (OLD_COPY / "server" / "ptb_app" / "hints.py").exists(), reason="the copy from before wave 3 is not on this machine (or only part of it is: the system clears old files of the temporary folder)")
@pytest.mark.parametrize("name", ["whole", "danger", "legal", "tries", "dictionary_is", "manage", "looks"])
def test_nothing_is_lost_against_the_old_copy(name):
    rows = GRIDS[name]()
    old = _old_refused(rows)
    lost = [s for s, o in zip(rows, old) if o and passes(s)]
    assert lost == [], (name, len(rows), lost[:8])
