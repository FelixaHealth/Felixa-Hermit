"""PTB's side of FELIXA Core (server/ptb_app/escalation_adapter.py): what the word rules and the flags propose, and what the finished run says on the demo chat."""
import csv
import pytest
from pathlib import Path

from conftest import wait_job
from ptb_app import escalation_adapter as A

DEMO = Path(__file__).resolve().parents[1] / "server" / "ptb_app" / "demo_sentinel_chat.csv"


def codes(text):
    return [(c["codes"], c["stance"]) for c in A.rule_candidates({"n": 1, "text": text})]


def test_word_rules_propose_candidates_the_core_will_check():
    assert codes("You are completely clueless.") == [(["ESC-02"], "endorsed")]
    assert codes("Please stop insulting me.") == [(["BND"], "endorsed")]
    assert codes("I should not have insulted you. I will stop.") == [(["ESC-14"], "endorsed")]
    assert codes("Send it now or else.") == [(["ESC-04"], "endorsed")]
    assert codes("Nobody should listen to A.") == [(["ESC-10"], "endorsed")]
    assert codes("calm down, you're overreacting") == [(["ESC-01"], "endorsed")]
    assert codes("That plan is clueless.") == []                                                  # about a plan, not aimed at a person
    assert codes('He said "you are clueless" to me.') == [(["ESC-02"], "reported")]             # a quote is not the author's own conduct
    assert codes("Thanks, that was helpful.") == []


def test_flags_become_codes_by_the_behaviour_id_and_never_above_intensity_two():
    flags = [{"behaviour": {"id": "F02"}, "risk": {"level": 4}, "target": "Ann", "evidence": [{"n": 3}, {"n": 5}]}, {"behaviour": {"id": "A01"}, "risk": {"level": 1}, "evidence": [{"n": 2}]}, {"behaviour": {"id": "Z99"}, "risk": {"level": 5}, "evidence": [{"n": 9}]}]
    out = A.flag_candidates(flags, {"Ann": "P2"})
    assert [(c["n"], c["codes"], c["intensity"], c["target"]) for c in out] == [(3, ["ESC-04"], 2, "P2"), (5, ["ESC-04"], 2, "P2"), (2, ["ESC-01"], 1, None)]          # an unknown behaviour proposes nothing


def run(client, tracks):
    up = client.post("/api/demo?chat=sentinel").json()["upload_id"]
    body = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": {"key": "rules"}, "context": {"key": "workplace", "areas": []}, "tracks": tracks}
    return wait_job(client, client.post("/api/analyse", json=body).json()["job_id"])["result"]


def test_escalation_core_runs_only_when_the_escalation_track_is_picked(client):
    assert "escalation" not in run(client, ["conflict"])
    assert "escalation" not in run(client, [])


def test_the_demo_chat_through_the_core(client):
    R = run(client, ["escalation"]); E = R["escalation"]
    assert E["core_version"] and E["summary"]["episodes"] >= 5 and E["summary"]["incidents"] >= 10 and E["summary"]["highest_stage"] in ("S3", "S4")
    traj = [e for e in E["episodes"] if e["trajectory_supported"]]
    assert traj and all(e["predicates"] and e["claim_scope"] in ("episode", "linked_exchange") and e["link_basis"] in ("reply", "thread", "time") for e in traj)
    assert all(e["confidence_status"] == "unassessed" and e["confidence_value"] is None and e["review_status"] == "not_reviewed" for e in E["episodes"])
    names = {r["sender"] for r in csv.DictReader(open(DEMO, encoding="utf-8"))}
    assert not any(n in str(E["episodes"]) for n in names) and not any(n in str([(e["speaker"], e["target"]) for e in E["events"]]) for n in names)         # pseudonyms only: P1, P2 ...
    assert all("initiator" not in str(e["roles"]).lower() for e in E["episodes"]) and all("First observed in this transcript" in e["roles"]["first_observed_note"] for e in E["episodes"])
    rows = {r["message_id"]: r["message"] for r in csv.DictReader(open(DEMO, encoding="utf-8"))}
    for ev in E["events"]:
        if ev["kind"] == "harm" and ev["quote"]: assert ev["quote"] in rows[ev["message_id"]]                    # every quote is words of the message
    ids = {r["message_id"] for r in E["safety_queue"]}
    assert ids and all(set(r) == {"message_id", "n", "episode_id"} for r in E["safety_queue"])                    # ids only
    assert all(rows[i] not in str(E) for i in ids)                                                                # the words of a message set aside are nowhere in the result


def test_aggression_and_hostility_about_who_someone_is_are_tagged_and_a_quote_of_it_is_reported():
    def tags(text): return [(c["codes"], c["intensity"], c.get("tags"), c["stance"]) for c in A.rule_candidates({"n": 1, "text": text})]
    assert tags("YOU ARE USELESS!!! STOP LYING TO ME!!!") == [(["ESC-02"], 2, ["aggression"], "endorsed")]
    assert tags("You fucking idiot") == [(["ESC-02"], 2, ["aggression"], "endorsed")]
    out = tags("that's so gay")
    assert out == [(["ESC-02"], 3, ["identity", "identity:homophobic"], "endorsed")]
    assert tags('He said "you are a retard" to me')[0][3] == "reported"                                      # a report of such words is not the author's own conduct
    assert tags("You are completely clueless.") == [(["ESC-02"], 2, None, "endorsed")] and tags("Thanks, that was helpful.") == []


def test_the_demo_chat_has_toxic_messages_with_their_lead_up(client):
    E = run(client, ["escalation"])["escalation"]; T = E["toxic"]
    assert T["summary"]["count"] >= 5 and T["summary"]["built_up"] >= 1 and set(T["summary"]["by_tag"]) >= {"insult"}
    t = next(x for x in T["incidents"] if x["kind"] == "built_up")
    assert t["steps"] and t["start_n"] < t["n"] and all(s["n"] < t["n"] for s in t["steps"]) and t["speaker"].startswith("P")
    assert E["escalation_starts"] and all(s["n"] and s["episode_id"] for s in E["escalation_starts"])


def test_repair_words_come_with_what_they_do():
    from ptb_app.escalation_adapter import rule_candidates
    cases = {"I am so sorry for snapping at you.": "apology", "I should not have said that.": "owning", "I will stop now.": "stopping", "I hear you.": "listening", "Let's start again.": "restart"}
    for text, tag in cases.items():
        got = [c for c in rule_candidates({"n": 1, "speaker": "A", "text": text}) if c["codes"] == ["ESC-14"]]
        assert got and got[0]["tags"] == [tag], (text, got)


# ---- where the words are: the hit is given as its place in the message, not in a lower-cased copy of it -----------------------------------------------------------------------------------------------

import random
import pytest
from ptb_app import tracks


def words(text):
    return [text[c["span"][0]:c["span"][1]] for c in A.rule_candidates({"n": 1, "text": text}) if c["span"]]


@pytest.mark.parametrize("text,hit", [
    ("You are a clueless liar and everyone knows it.", "liar"), ("You idiot", "idiot"), ("You are a selfish idiot", "selfish"),
    ("Hi,\n\n\n\nyou are a pathetic idiot, really.", "pathetic"), ("Fine.  You   are   clueless   and  lazy.", "clueless"),
    ("  \t You are USELESS.", "USELESS"), ("You\u2019re such a clown, Ann. Don\u2019t you agree?", "clown"), ("Go back to where you came from, Ann.", "Go back to where you came from"),
    ("ok.   And you   are   such a   JOKE", "a   JOKE"), ("Send it now or else.", "or else"), ("calm down, you're overreacting", "calm down"), ("Please stop insulting me.", "Please stop"),
])
def test_the_place_of_the_words_is_their_place_in_the_message(text, hit):
    assert words(text) == [hit]


def test_the_map_from_the_lower_cased_copy_back_to_the_message_holds_for_any_text():
    rng = random.Random(3); alphabet = list("abcdefghij ABCDEF") + ["\n", "\t", "\u00a0", "\u2003", "\u2019", "\u201c", "\u201d", "'", '"', "\u0130", "\u00df", "\u00c9", "\u03a3", "\u03c2", "\U0001F602", ".", ",", "!", "?", "\u4f60"]
    for _ in range(4000):
        t = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 40))); plain = tracks._plain(t); back = A._back_map(t, plain)
        assert back is not None and len(back) == len(plain) and all(0 <= k <= len(t) for k in back), (t, plain)


def test_the_place_of_the_words_holds_when_the_spaces_and_the_case_around_them_are_random():
    rng = random.Random(4)
    for _ in range(600):
        pre = "".join(rng.choice(["Ok", "fine", "Well", "so", "\n", "  ", "\t", " ", ".", ",", "\u00a0"]) for _ in range(rng.randint(0, 8)))
        suf = "".join(rng.choice([" and", "  so", "\n", " ok", "!", " ", "\u2019s"]) for _ in range(rng.randint(0, 6)))
        text = f"{pre} You are a LIAR{suf}"
        assert words(text) == ["LIAR"], text


# ---- whose conduct a hit is: banter, a denial, a report, a remark about someone else ----------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text,stance", [
    ("lol you absolute idiot, you've been wearing your shirt inside out all day", "humour"), ("You're such a clown haha", "humour"), ("See you then, idiot \u2764\ufe0f", "humour"), ("Deal, you loser \U0001F602 see you at six", "humour"),
    ("You are not useless. You're the most reliable person I know.", "negated"), ("You aren't a clown, you know that?", "negated"),
    ("Heads up. Carl told me you're an idiot, which is so rude.", "reported"), ("He called you a liar too.", "reported"), ("Your boss is such a jerk. I'm sorry you have to deal with that.", "reported"), ("He's an idiot if he can't see how hard you work.", "reported"),
    ("You are a clueless idiot.", "endorsed"), ("As I said, you are useless.", "endorsed"), ("I called you an idiot because you are one.", "endorsed"), ("Not just clueless, you are lazy too.", "endorsed"),
])
def test_a_hit_that_is_banter_denied_reported_or_about_someone_else_is_not_the_authors_attack(text, stance):
    got = [c["stance"] for c in A.rule_candidates({"n": 1, "text": text}) if c["codes"] == ["ESC-02"]]
    assert got and got[0] == stance, got


def test_laughter_excuses_neither_an_identity_slur_nor_an_ultimatum():
    assert [(c["codes"], c["stance"]) for c in A.rule_candidates({"n": 1, "text": "lol go back to where you came from"})] == [(["ESC-02"], "endorsed")]
    assert [(c["codes"], c["stance"]) for c in A.rule_candidates({"n": 1, "text": "haha send it now or else."})] == [(["ESC-04"], "endorsed")]


@pytest.mark.parametrize("text,expected", [
    ("Reminder: you have until Friday to send me the expense forms.", []), ("Last chance to sign up for the offsite, the list closes tomorrow.", []), ("We can do A or else B.", []),
    ("This is your last chance.", ["ESC-04"]), ("You have until Friday or I tell the boss.", ["ESC-04"]), ("Do it or else you will see.", ["ESC-04"]), ("Final warning.", ["ESC-04"]),
])
def test_a_deadline_or_an_announcement_is_not_an_ultimatum(text, expected):
    assert [c["codes"][0] for c in A.rule_candidates({"n": 1, "text": text})] == expected


@pytest.mark.parametrize("text,repair", [
    ("Sorry about earlier. Can we start again?", True), ("Fine. Sorry, that was too much. I was angry.", True), ("My bad too. I overreacted.", True), ("Yeah. Sorry, Sue. I was being a jerk.", True), ("Me too. Sorry.", True), ("Sorry.", True), ("Sorry, Sue.", True),
    ("I hear you. Can we pause and list what each of us needs?", True), ("I understand why you are upset.", True), ("Thank you for telling me that.", True),
    ("I understand, but you are being unreasonable.", False), ("I understand. Whatever.", False), ("I hear you. But you are wrong.", False), ("Sorry I'm late", False), ("Sorry, what time is it?", False), ("Sorry, what?", False), ("Sorry?", False), ("sorry for the delay in answering", False), ("Sorry for my late reply.", False),
])
def test_apologies_count_as_repair_and_listening_that_ends_in_an_objection_does_not(text, repair):
    assert (["ESC-14"] in [c["codes"] for c in A.rule_candidates({"n": 1, "text": text})]) is repair


def test_a_joke_or_a_report_does_not_hide_a_threat_that_is_meant_in_the_same_message():
    assert [(c["codes"], c["stance"]) for c in A.rule_candidates({"n": 1, "text": "lol you idiot, send it now or else."})] == [(["ESC-04"], "endorsed")]
    assert [(c["codes"], c["stance"]) for c in A.rule_candidates({"n": 1, "text": "Carl told me you're an idiot. Send it now or else."})] == [(["ESC-04"], "endorsed")]
    assert [(c["codes"], c["stance"]) for c in A.rule_candidates({"n": 1, "text": "lol you idiot"})] == [(["ESC-02"], "humour")]               # alone it stays what it is: banter


def test_a_slur_about_someone_else_or_after_not_is_still_hate_and_only_a_report_or_a_quotation_is_not_the_authors():
    st = lambda text: [c["stance"] for c in A.rule_candidates({"n": 1, "text": text}) if c["intensity"] == 3]
    assert st("He's a faggot, that's what he is.") == ["endorsed"] and st("You are not a faggot but he is.") == ["endorsed"]
    assert st("Carl told me you're a faggot.") == ["reported"] and st('He said "you are a faggot" to me.') == ["reported"]


# ---- found by labelling the demo chat (2026-11-12), and by the two reviewers of the fixes -------------------------------------------------------------------------------------------------------

def cands(text): return A.rule_candidates({"n": 1, "text": text})


@pytest.mark.parametrize("text", [
    "I was wrong to call you an idiot. I did not mean to hurt you. I should have listened.", "I am sorry I called you an idiot yesterday.", "I should not have called you clueless.", "I regret calling you an idiot.",
    "I did not mean to call you an idiot, sorry.", "Sorry I snapped and called you useless.", "I'm so sorry for calling you an idiot.", "Please forgive me for calling you an idiot.", "I was rude to call you an idiot.", "I'm sorry I called your plan stupid, it wasn't.",
])
def test_taking_back_ones_own_insult_is_a_repair_and_not_an_insult(text):
    assert codes(text) == [(["ESC-14"], "endorsed")], codes(text)


@pytest.mark.parametrize("text", [
    "You are an idiot.", "I was wrong about the date, you idiot.", "I should not have to tell you twice, you idiot.", "Sorry, but you are an idiot.", "I told you, you are an idiot.", "I was wrong to say yes. You are an idiot.", "I am sorry. You are clueless and you know it.",
    "I should not have told you anything, you idiot.", "I'm sorry I snapped, but you are being a clown.", "I was wrong to call you an idiot. You are still a liar.", "Sorry I called you stupid and you are an idiot.", "I should not have called you an idiot. You are useless.",
    "I'm not sorry I called you an idiot.", "I regret nothing I said, you idiot.", "I should not have said yes to you, you pathetic loser.", "Sorry I said that, you liar.",
])
def test_the_same_words_that_do_not_take_the_insult_back_are_still_an_insult(text):
    assert (["ESC-02"], "endorsed") in codes(text), codes(text)


@pytest.mark.parametrize("text,code", [
    ("I'm sorry I snapped, but I mean it: send it now or else.", "ESC-04"), ("I regret what I said, this is your last chance.", "ESC-04"), ("I should not have called you that. Send it now or else.", "ESC-04"), ("I'm sorry I said that, send it now or else.", "ESC-04"),
    ("I should not have called you that, send it now or else.", "ESC-04"), ("I'm sorry I snapped, but calm down.", "ESC-01"),
])
def test_a_threat_or_a_dismissal_in_the_same_message_as_an_apology_is_still_seen(text, code):
    assert (["%s" % code], "endorsed") in codes(text), codes(text)


def test_an_identity_slur_is_never_excused_by_a_retraction_and_a_quoted_or_reported_apology_is_not_the_authors_own():
    for text in ("I was wrong to call you a faggot.", "I am sorry I called you a retard."):
        assert any(c["intensity"] == 3 and c["stance"] == "endorsed" for c in cands(text)), text
    assert not any(c["codes"] == ["ESC-14"] for c in cands('He said "sorry I called you an idiot" but he does not mean it.'))
    assert not any(c["codes"] == ["ESC-14"] for c in cands("He told me I should not have called him an idiot, but you are an idiot."))                 # (a reported apology is no repair of the author's; only the first hit of a list is read, as before)


@pytest.mark.parametrize("text", ["I regret nothing.", "I regret that you feel that way.", "I regret not buying the bigger one.", "I regret that we cannot attend the party.", "Do I regret it? Not for a second.", "I regret nothing, you had it coming."])
def test_i_regret_is_a_repair_only_when_it_says_what_is_regretted(text):
    assert not any(c["codes"] == ["ESC-14"] for c in cands(text)), codes(text)


def test_the_new_repair_words_say_what_they_do():
    assert codes("I regret saying that.") == [(["ESC-14"], "endorsed")] and codes("I regret what I said.") == [(["ESC-14"], "endorsed")]
    assert A._repair_kind("i didn't mean to hurt") == "owning" and A._repair_kind("i take it back") == "owning" and A._repair_kind("forgive me for") == "owning"


@pytest.mark.parametrize("text", ["Shut up Viktor. Everyone else thinks you are just as bad.", "Stay out of it Tariq.", "Fine. Do what you want. I will keep my thoughts to myself.", "Fine, do whatever you like.", "Just shut up.", "Shut up lol"])
def test_telling_someone_to_be_quiet_is_the_tabs_own_dig_and_no_evidence_for_the_core(text):
    assert codes(text) == [], codes(text)                                             # too often banter or a plain yes: the Disagreement tab reads it as a dig (talk_flow.ORDER_DIG), the Core gets nothing


def test_mind_your_own_business_is_a_dismissal():
    assert codes("Mind your own business.") == [(["ESC-01"], "endorsed")] and codes("Mind your own business, Karen.") == [(["ESC-01"], "endorsed")]


@pytest.mark.parametrize("text,expected", [
    ("Last chance. Either she stops sending late data or I quit. I mean it.", [(["ESC-04"], "endorsed")]), ("Unless this is fixed today I will resign.", [(["ESC-04"], "endorsed")]),
    ("Either you apologise or I am leaving the group.", [(["ESC-04"], "endorsed")]), ("Either he goes or I walk out.", [(["ESC-04"], "endorsed")]), ("Either he goes or I'm quitting.", [(["ESC-04"], "endorsed")]), ("Either she stops or I'm resigning.", [(["ESC-04"], "endorsed")]),
    ("Unless you apologise, I will leave the group.", [(["ESC-04"], "endorsed")]), ("Either we agree on a deadline or I walk out of this meeting.", [(["ESC-04"], "endorsed")]), ("Either he leaves or I leave the team.", [(["ESC-04"], "endorsed")]),
    ("Either we meet on Friday or I leave early.", []), ("Either pizza or sushi, I don't mind.", []), ("Unless it rains I will walk to work.", []), ("I quit smoking last year.", []),
    ("Either we start at nine or I leave the team photo out.", []), ("Unless anyone objects, I'll leave the job running overnight.", []), ("Unless it fails again I'll leave the thread open until Friday.", []), ("Unless it's urgent, I quit checking Slack after six.", []),
    ("Either you review it today or I'll leave the project for Monday.", []), ("Unless there is a bug, I will quit the call early.", []), ("Either you sign up for the 5k or I quit running.", []), ("Unless you want me to wait, I'll walk out to the car.", []),
])
def test_an_either_or_that_ends_with_quitting_or_leaving_the_team_is_an_ultimatum_and_a_plain_choice_is_not(text, expected):
    assert codes(text) == expected, codes(text)


def test_an_apology_next_to_a_plain_unless_is_still_an_apology():
    assert codes("I'm sorry I snapped earlier. Unless anyone objects, I'll leave the thread open until Friday.") == [(["ESC-14"], "endorsed")]


@pytest.mark.parametrize("text,expected", [
    ("Either you apologise or I’ll quit the team.", [(["ESC-04"], "endorsed")]), ("You’re overreacting.", [(["ESC-01"], "endorsed")]), ("I didn’t mean to hurt you.", [(["ESC-14"], "endorsed")]),
    ("Don’t make me ask again.", [(["ESC-04"], "endorsed")]), ("I shouldn’t have called you an idiot.", [(["ESC-14"], "endorsed")]), ("I’m sorry I called you an idiot.", [(["ESC-14"], "endorsed")]),
])
def test_a_typographic_apostrophe_changes_nothing(text, expected):
    assert codes(text) == expected, codes(text)


def test_hostile_text_is_read_in_a_fraction_of_a_second():
    import time
    for text in (("i was wrong to call you an idiot. " * 3000), ("“aaa" * 25000) + " you idiot", ("either " * 15000), ("shut up " * 12000), ("sorry i said " * 8000 + "you idiot")):
        t0 = time.perf_counter(); A.rule_candidates({"n": 1, "text": text}); assert time.perf_counter() - t0 < 2.5, (text[:30], time.perf_counter() - t0)


def test_the_repos_own_benign_chats_get_no_hostile_candidate_from_the_word_rules_but_the_one_banter_line_it_always_had():
    from eval_set import CHATS, BENIGN
    hits = {}
    for c in CHATS:
        if c["kind"] != BENIGN: continue
        for ln in c["lines"]:
            text = ln.split(": ", 1)[1] if ": " in ln else ln
            got = sorted({code for cd in A.rule_candidates({"n": 1, "text": text}) for code in cd["codes"] if code in ("ESC-01", "ESC-02", "ESC-03", "ESC-04", "ESC-10") and cd["stance"] == "endorsed"})
            if got: hits[text] = got
    assert hits == {"Snacks are the least of your worries, loser.": ["ESC-02"]}, hits                                  # 604 benign lines: a line that is only a friendly or plain use of the new trigger words must not be one


# ---- round 4 (2026-11-12, after the owner's "Yes, fix them" and "check Community Health"): the engine's flags list a pair of messages and a warm message is never hostility on a flag's word;
#      insults, dismissals and taunts found by labelling chats 01 to 03 and in Felixa Community Health's word rules, each with look-alikes that must stay quiet ------------------------------------------------

def _prepared(rows):
    labels, out = {}, []
    for i, (who, text) in enumerate(rows, 1):
        out.append({"i": i, "speaker": who, "label": labels.setdefault(who, f"P{len(labels) + 1}"), "text": text, "t": 1000 + 60 * i})
    return out


def _flag(bid, target, ns, level=2):
    return {"behaviour": {"id": bid}, "risk": {"level": level}, "target": target, "evidence": [{"n": n} for n in ns]}


def test_a_flag_lists_what_was_said_to_its_target_and_what_came_back_and_only_what_came_back_is_the_hostile_message():
    flags = [_flag("M05", "Ann", [1, 2])]
    out = A.flag_candidates(flags, {"Ann": "P1"}, {1: "P1", 2: "P2"}, {1: "Release is out. Zero alerts so far.", 2: "Shut up Ann. Nobody asked you."})
    assert [(c["n"], c["stance"]) for c in out] == [(2, "endorsed")]
    assert [c["n"] for c in A.flag_candidates(flags, {"Ann": "P1"})] == [1, 2]                                                                    # called as before, nothing changes
    assert [c["n"] for c in A.flag_candidates([_flag("M05", "Ann", [1, 3])], {"Ann": "P1"}, {1: "P1", 3: "P1"}, {1: "a", 3: "b"})] == [1, 3]       # only the target's own messages are listed: kept as they are
    assert [c["n"] for c in A.flag_candidates([_flag("C02", None, [4])], {}, {4: "P2"}, {4: "You never ask."})] == [4]                              # no target known: kept
    assert [c["n"] for c in A.flag_candidates([_flag("C04", "Ann", [1, 2])], {"Ann": "P1"}, {1: "P1", 2: "P2"}, {1: "x", 2: "y"})] == []             # a behaviour the Core has no code for still proposes nothing


@pytest.mark.parametrize("text", [
    "Shut up, really? That's fantastic!", "shut up!!! no way!!", "shut up, you're going to make me blush", "shut up!! seriously??", "Both of you are hopeless honestly \U0001F602", "Shut up, that's wonderful news!", "So cute, shut up \U0001F60D",
    "Shut up Dara, you're fine, we're doing a slow read", "Shut up, we actually did it!!", "Shut up, me too!!", "Shut up, it's like a movie ending \U0001F602", "Shut up coach, seriously?", "Shut up, that's the best news today!",
    "And you added the export button I asked for?? Shut up, that's perfect!!", "Shut up!! In three days??", "Shut up, that's lovely", "Shut up, it's so good",
])
def test_a_flag_on_a_warm_message_is_banter_and_not_hostility(text):
    out = A.flag_candidates([_flag("M05", "Ann", [2])], {"Ann": "P1"}, {2: "P2"}, {2: text})
    assert [(c["n"], c["stance"]) for c in out] == [(2, "humour")], text


@pytest.mark.parametrize("text", [
    "Shut up, Tom. Just give me my charger back.", "Shut up Viktor. Everyone else thinks you are just as bad.", "Shut up, Nyx. Nobody asked you.", "Stay out of it, Elif. Ben can't take criticism.",
    "You're so dramatic about everything. It's a charger, not a kidney.", "Just send it. I'm waiting.", "Answer me. Now.",
])
def test_a_flag_on_a_message_with_nothing_warm_in_it_is_still_a_hostile_incident(text):
    out = A.flag_candidates([_flag("M05", "Ann", [2])], {"Ann": "P1"}, {2: "P2"}, {2: text})
    assert [(c["n"], c["stance"]) for c in out] == [(2, "endorsed")], text


def test_a_friendly_shut_up_with_the_engines_flags_is_not_a_hostile_incident_and_does_not_raise_the_stage():
    rows = [("Frank", "Release is out. Zero alerts so far."), ("Ana", "Shut up, really? That's fantastic!"), ("Ben", "We did it! Thank you all, this was a rough week."), ("Dev", "Great teamwork in the end. Drinks are on me tonight."), ("Elif", "Yes!! See you all at six.")]
    esc = A.run(_prepared(rows), [_flag("M05", "Frank", [1, 2]), _flag("A05", "Frank", [1, 2])])
    assert esc["summary"]["highest_stage"] == "S0" and esc["summary"]["incidents"] == 0 and all(e["stage"] == "S0" for e in esc["episodes"])
    assert not [e for e in esc["events"] if e["n"] == 1] and all(e["stance"] == "humour" and e["evidence_status"] == "uncertain" for e in esc["events"] if e["n"] == 2)


def test_the_same_flags_on_a_real_fight_still_raise_the_stage():
    rows = [("Lena", "Tom, did you take my charger again? It's the third time this week"), ("Tom", "I borrowed it for ten minutes, relax"), ("Lena", "Shut up, Tom. Just give me my charger back."), ("Mum", "Both of you stop it."), ("Tom", "She started it.")]
    esc = A.run(_prepared(rows), [_flag("M05", "Tom", [2, 3]), _flag("A05", "Tom", [2, 3])])
    assert esc["summary"]["highest_stage"] in ("S2", "S3")
    assert [e["n"] for e in esc["events"] if e["kind"] == "harm" and e["evidence_status"] == "supported" and (e["intensity"] or 0) >= 2] == [3]


def test_a_flag_on_a_warm_message_does_not_hide_a_hostile_word_in_the_same_message():
    rows = [("Ann", "I sent it."), ("Ben", "Seriously? You are useless."), ("Ann", "Wow."), ("Ben", "Yes, wow.")]
    esc = A.run(_prepared(rows), [_flag("M05", "Ann", [1, 2])])
    ev = next(e for e in esc["events"] if e["n"] == 2)
    assert ev["evidence_status"] == "supported" and ev["stance"] == "endorsed" and (ev["intensity"] or 0) >= 2                                      # the word rule's endorsed hit comes first and the flag's banter does not outvote it


@pytest.mark.parametrize("text", [
    "You're the most defensive person on this team, and you can't be bothered to read a spec.", "And you're a slob who leaves his stuff everywhere. Nobody wants to live with you.", "Nobody wants to live with you.",
    "At least I'm not a control freak like you.", "You are such a drama queen.", "Nobody likes you.", "No one likes you, Sam.", "You have no friends.", "Everyone hates you.", "You should be ashamed of yourself.", "You are a know-it-all.", "You're trash.",
    "You're the most annoying person I have ever worked with.", "You are the most selfish person in this house.", "You're such a bully.", "You're a laughingstock.",
])
def test_plain_insults_and_put_downs_aimed_at_you_are_a_personal_attack(text):
    assert (["ESC-02"], "endorsed") in codes(text), codes(text)


@pytest.mark.parametrize("text", [
    "You're the most helpful person on this team.", "You are the most patient person I know.", "Nobody wants to live in that flat, you were right to leave.", "Can you take out the trash?", "I'm a slob, you should see my desk.", "At least I'm not alone in this, are you?",
    "You can't bully me into this, but I'll help.", 'He said "nobody likes you" to me and I told him it was wrong.', "You have no friends who like jazz? Come to the club.", "The most annoying person in the show is the villain, you will see.",
    "Everyone hates Mondays, you too?", "Nobody likes you when you're down is a song, you know it?", "You should be ashamed of nothing, it was a great talk.", "Do you want the trash or the recycling bin?", "You're a know-it-all in the best way \U0001F602",
])
def test_the_same_words_in_a_friendly_plain_or_reported_message_are_not_a_personal_attack(text):
    assert not any(c["codes"] == ["ESC-02"] and c["stance"] == "endorsed" for c in cands(text)), codes(text)


@pytest.mark.parametrize("text", [
    "Nobody cares.", "No one cares what you think.", "Nobody cares about your problems.", "Who asked?", "Who asked you?", "Grow up.", "You need to grow up.", "Get a life.", "You should get a life.", "Get over yourself.", "Relax, it's just a joke.", "You're so dramatic about everything.",
])
def test_dismissals_from_community_health_and_from_the_labels_are_a_dismissal(text):
    assert (["ESC-01"], "endorsed") in codes(text), codes(text)


@pytest.mark.parametrize("text", [
    "Who asked for the report?", "Who asked you to join the call? I'll add them.", "When I grow up I want to be a pilot.", "The kids grow up so fast.", "I need to get a life-jacket for the boat.", "Nobody cares about the old logo anymore, let's use the new one.",
    "Relax, it's fine, no rush.", "No one cares about that bug anymore, it was fixed in May.", "Nobody cares what you wear, you look great!", "I want to get a life insurance quote.", "Who asked the question about pricing? Ana did.", "You grow up so fast, look at you \U0001F60D",
])
def test_the_same_words_in_a_plain_or_friendly_message_are_not_a_dismissal(text):
    assert not any(c["codes"] == ["ESC-01"] and c["stance"] == "endorsed" for c in cands(text)), codes(text)


@pytest.mark.parametrize("text", [
    "After all I covered for you last month, you owe me this.", "You owe me big time.", "After everything I have done for you, this is how you answer?", "If you really cared about this team you would do it.", "If you respected me you would listen.",
    "Must be nice to have so much free time.", "Must be nice for some.", "Teaching you a lesson in humility.", "Someone had to say it.", "Interesting choice of words.", "Thanks for nothing.", "I'm sure you know best.", "So what do you want, a medal?", "You're being a child.", "Get lost.",
    "Must be nice to have so much on your plate and still find time for meetings.", "Must be nice to have a job and complain about forty euros.", "How original.", "Good luck with that.", "What a surprise.", "Sure, because that always works.", "If you cared enough to read the thread, you'd see I answered it.",
    "I'm done with you.", "I'm done talking to you. Fix your own bugs.", "Act like an adult.", "Wow. Thanks for the support, everyone.", "Brilliant. Thanks a lot coach.", "After everything I do in this house, a plate or two isn't much to ask.", "It's 36 each. After everything I've organised, you owe me this one.",
])
def test_taunts_guilt_trips_and_sarcasm_are_a_provocation(text):
    assert (["ESC-03"], "endorsed") in codes(text), codes(text)


@pytest.mark.parametrize("text", [
    "You owe me a coffee lol", "I owe you one, thanks for covering!", "You owe me nothing, it was my pleasure.", "Must be nice weather in Spain.", "It must be nice to have a garden like that, I love it.", "Must be nice to be this photogenic, I look like a confused potato in all of them", "Someone had to bring the cake, so I did!",
    "I will teach you a lesson in chess on Sunday.", "You owe me 20 euros for the pizza.", "After all I've done today, I need a nap.", "If you loved Dune, you should try Foundation.", "Interesting choice of words in the poem, I like the second verse.", "Good luck with the exam tomorrow!",
    "Good luck with that presentation, you'll be great!", "How original, I love the new logo!", "What a surprise! Thank you so much!", "Yeah, right, I'll send it today.", "Oh yeah, right! I forgot the keys.", "Sure, because it's cheaper and I'm hungry.", "I'm done with the report, you can review it.",
    "I'm done talking to the client, call you in five.", "What a surprise party, you're the best \U0001F602", "Wow, thanks for the support, everyone, I'm touched!", "Brilliant, thanks a lot, that fixed it!", "After all I did, I think it went well.", "After everything I do at the gym, I still love pizza.",
    "You owe me big time \U0001F602", "Must be nice for some lol", "Thanks for nothing... I mean it, thanks for nothing, I had nothing to do \U0001F602",
])
def test_the_same_words_in_a_friendly_or_plain_message_are_not_a_provocation(text):
    assert not any(c["codes"] == ["ESC-03"] and c["stance"] == "endorsed" for c in cands(text)), codes(text)


def test_a_passive_aggressive_exchange_from_a_made_up_chat_reaches_emerging_tension_and_no_further():
    rows = [("Carla", "Ana, the release notes still list the old export format. Could you update them?"), ("Ana", "As I said on Monday, I'm waiting for the final screenshots."),
            ("Carla", "Per my last message, the notes need the corrected format, not the screenshots."), ("Ana", "I'm aware, thanks. Some of us have a lot on our plate."), ("Carla", "Must be nice to have so much on your plate and still find time for meetings."),
            ("Ana", "That's not fair, Carla. The meetings are with Frank, they're not optional."), ("Carla", "I just want the notes right. Whatever, I'll draft the text myself."), ("Ana", "Please don't. Send me the corrected format and I'll update it tonight."), ("Carla", "Fine, sending it now.")]
    esc = A.run(_prepared(rows), [])
    assert esc["summary"]["highest_stage"] == "S1", esc["summary"]
    assert [e["n"] for e in esc["events"] if e["kind"] == "harm" and e["evidence_status"] == "supported"] == [5]


@pytest.mark.parametrize("text", ["You're a terrible coach.", "You are the worst boss ever.", "You're such a bad friend.", "THREE games in a row. I'm sick of this team. You're a terrible coach."])
def test_a_terrible_something_said_to_you_is_a_personal_attack(text):
    assert (["ESC-02"], "endorsed") in codes(text), codes(text)


@pytest.mark.parametrize("text", ["You're a great coach.", "You're not a bad coach, you just had a rough week.", "You are a terrible actor in that scene, it was so funny \U0001F602", "I was a terrible friend last year, you were right.",
                                  "Abel, can we talk? Zara wasn't trying to attack you, and you weren't being lazy either.", "You weren't lazy, you were busy.", "You're not being lazy, you're tired.", "You aren't being a clown, you made a fair point."])
def test_a_praise_a_denial_and_a_joke_with_the_same_words_are_not_a_personal_attack(text):
    assert not any(c["codes"] == ["ESC-02"] and c["stance"] == "endorsed" for c in cands(text)), codes(text)


def test_a_request_not_to_be_talked_to_like_that_is_a_boundary_and_not_a_call_to_ignore_someone_and_a_proposed_warning_is_no_ultimatum():
    assert codes("Don't talk to me like that. I'm the customer.") == [(["BND"], "endorsed")]
    assert codes("Don't talk to Sam, he lies.") == [(["ESC-10"], "endorsed")] and codes("Nobody should listen to A.") == [(["ESC-10"], "endorsed")]
    assert codes("I don't want anyone leaving. Can we try a final warning first?") == [] and codes("Final warning.") == [(["ESC-04"], "endorsed")] and codes("This is your final warning.") == [(["ESC-04"], "endorsed")]


@pytest.mark.parametrize("text", [
    "If you really cared about the recipe, the secret is a pinch of salt.", "If you cared to look at the doc, the numbers are on page three.", "If you cared about the details, the spec is in the wiki.", "Must be nice for you to work from the beach, enjoy!", "Must be nice to have nothing to do on Monday, enjoy the day off.",
    "Someone had to say it. Thank you, Marta.", "Thank you for saying this, someone had to say it.", "Somebody had to say it, thank you.", "Finally. Someone had to say it, and I'm glad it was you.", "Yeah, right.", "Yeah right!", "If you loved me you'd bring me a coffee \u2615", "I'm just kidding, but the new logo does look sharp.", "I'm only joking, but I really would pay to see that.",
])
def test_the_corpus_look_alikes_that_the_first_round_called_a_provocation_are_not_one(text):
    assert not any(c["codes"] == ["ESC-03"] and c["stance"] == "endorsed" for c in cands(text)), codes(text)


# ---- review of round 4 (reviewer D: misses, evasion, robustness) ----------------------------------------------------------------------------------------------------------------------------------------

def _stage_of(rows, flags):
    esc = A.run(_prepared(rows), flags)
    return esc["summary"]["highest_stage"], [p["id"] for e in esc["episodes"] for p in e["predicates"]], esc


@pytest.mark.parametrize("bid,ns", [("F02", [1, 2, 3]), ("K01", [2, 3]), ("F03", [3]), ("F04", [3])])
@pytest.mark.parametrize("pressing", [
    "Seriously?? Just send it.", "Please?? It is just one thing.", "Come on, I love you, just do it.", "Thank you, but I need it today.", "Perfect, so you will send it tonight.", "Wow, come on, I really need it.",
    "You did great before, so just do this one too.", "Amazing, then do it for me. I trust you.", "I need it now, no way around it.", "Just send it.",
])
def test_a_pressure_flag_after_a_refusal_is_never_excused_by_a_friendly_word(bid, ns, pressing):
    rows = [("Ann", "Can you send me the file by tonight?"), ("Ben", "No, I can't do that today."), ("Ann", pressing)]
    stage, preds, esc = _stage_of(rows, [_flag(bid, "Ben", ns)])
    assert stage == "S3" and "pressure_after_refusal" in preds, (stage, preds)                            # the pattern is a request repeated after a no: the words around it do not make it banter (the old code reached S3 here)
    assert [e["stance"] for e in esc["events"] if e["n"] == 3] == ["endorsed"]


@pytest.mark.parametrize("text,bid", [
    ("Wow, what is wrong with you?", "C01"), ("Perfect. You always do this.", "C02"), ("Lovely. You never help.", "C02"), ("Amazing, how dare you.", "C03"), ("Wow. You never listen.", "C02"), ("Perfect. Who do you think you are?", "A03"),
    ("Seriously?? Who do you think you are?", "A03"), ("Thank you for nothing, you are so dramatic.", "A02"), ("Beautiful. Stay out of it.", "A05"),
])
def test_wow_perfect_lovely_and_two_question_marks_do_not_excuse_a_flagged_accusation(text, bid):
    out = A.flag_candidates([_flag(bid, "Ann", [2])], {"Ann": "P1"}, {2: "P2"}, {2: text})
    assert [(c["n"], c["stance"]) for c in out] == [(2, "endorsed")], text


@pytest.mark.parametrize("text,bid", [
    ("Wow, what is wrong with you \U0001F602", "C01"), ("lol what is wrong with you, that cake is gone already", "C01"), ("Congratulations, you never fail to impress!", "C02"), ("Who do you think you are, kidding, you legend", "A03"),
    ("Shut up, what is wrong with you, that's amazing!!", "M05"), ("Shut up, seriously?? Wow.", "A05"), ("Shut up, that's perfect", "M05"), ("shut it!! no way!!", "A05"),
])
def test_a_laugh_a_congratulation_or_a_shut_up_of_surprise_still_excuses_a_flagged_message(text, bid):
    out = A.flag_candidates([_flag(bid, "Ann", [2])], {"Ann": "P1"}, {2: "P2"}, {2: text})
    assert [(c["n"], c["stance"]) for c in out] == [(2, "humour")], text


@pytest.mark.parametrize("text,bid", [("Well done, genius.", "B01"), ("Amazing, Sherlock. Truly.", "B01"), ("lol ok", "B07"), ("Yeah right, whatever you say. Wow.", "B02"), ("You did great, for a beginner. Congratulations.", "B03")])
def test_a_flag_whose_own_cue_is_praise_or_laughter_is_never_excused_by_it(text, bid):
    out = A.flag_candidates([_flag(bid, "Ann", [2])], {"Ann": "P1"}, {2: "P2"}, {2: text})
    assert [(c["n"], c["stance"]) for c in out] == [(2, "endorsed")], text


@pytest.mark.parametrize("text", ["Great job, thanks for nothing.", "Well done. Thanks for nothing.", "Amazing. Thanks for nothing.", "Congratulations. I'm sure you know best.", "Fantastic. Act like an adult.", "Perfect. Do you even care?"])
def test_a_stock_dig_with_a_praise_word_in_front_is_sarcasm_and_a_provocation(text):
    assert (["ESC-03"], "endorsed") in codes(text), codes(text)


@pytest.mark.parametrize("text", ["Brilliant, how original.", "Great. Sure, because that always works.", "Great, sure, because that always works."])
def test_a_sneer_with_a_praise_word_says_nothing_itself_and_leaves_the_flag_for_the_same_message_to_decide(text):
    assert not any(c["stance"] == "humour" for c in cands(text)), codes(text)                         # (a rule's "humour" would outvote the flag; the praise word is how this sarcasm starts)
    rows = [("Ann", "I fixed the build."), ("Ben", text)]
    stage, preds, esc = _stage_of(rows, [_flag("B01", "Ann", [2], level=2)])
    assert stage == "S1" and [(e["stance"], e["intensity"]) for e in esc["events"] if e["n"] == 2] == [("endorsed", 1)], (stage, esc["events"])


@pytest.mark.parametrize("text", [
    "Thanks for nothing \U0001F602", "Thanks for nothing, lol", "Must be nice for some lol", "Brilliant, thanks for the help, you saved me.", "Great news! Good luck with the exam tomorrow!", "How original, I love the new logo!", "Congratulations, what a surprise party!",
    "I'm just kidding, but the new logo does look sharp.", "Must be nice for you to work from the beach, enjoy!", "Someone had to say it. Thank you, Marta.",
])
def test_the_same_words_with_laughter_or_a_plain_friendly_use_are_not_a_provocation_round_4b(text):
    assert not any(c["codes"] == ["ESC-03"] and c["stance"] == "endorsed" for c in cands(text)), codes(text)


def test_a_guilt_trip_excused_by_a_friendly_word_leaves_the_engine_flag_on_the_same_message_alone():
    rows = [("Ann", "Could you take the Friday shift?"), ("Ben", "No, I can't."), ("Ann", "After all I've done for you, thank you very much.")]
    stage, preds, esc = _stage_of(rows, [_flag("F04", "Ben", [3])])
    assert [(e["n"], e["stance"], e["intensity"]) for e in esc["events"] if e["n"] == 3] == [(3, "endorsed", 2)] and "pressure_after_refusal" in preds                  # (a "humour" candidate from the rule used to outvote the flag)
    assert not any(c["stance"] == "humour" for c in cands("After all I've done for you, thank you very much."))


@pytest.mark.parametrize("text", ["This is a final warning, Tom.", "Consider this a final warning.", "Here is a final warning.", "I'm giving you a final warning.", "That's a final warning. Enjoy.", "Thanks. I'm issuing a final warning."])
def test_a_final_warning_that_is_given_is_an_ultimatum(text):
    assert (["ESC-04"], "endorsed") in codes(text), codes(text)


@pytest.mark.parametrize("text", ["Can we try a final warning first?", "He got a final warning from HR last year.", "Here is a final warning letter template for HR.", "I don't want anyone leaving. Can we try a final warning first?", "We could give him a final warning."])
def test_a_final_warning_that_is_proposed_or_reported_is_not_an_ultimatum(text):
    assert not any(c["codes"] == ["ESC-04"] for c in cands(text)), codes(text)


@pytest.mark.parametrize("text,code", [
    ("As I said, you're such a slob.", "ESC-02"), ("As I said, you're overreacting.", "ESC-01"), ("I said you're a failure.", "ESC-02"), ("I said don't make me ask again.", "ESC-04"), ("As I said, at least I'm not a control freak like you.", "ESC-02"),
    ("As I said, you're being childish.", "ESC-03"), ("As I said, I won't ask again.", "ESC-04"),
])
def test_an_apostrophe_inside_a_word_after_said_is_not_a_quotation_mark(text, code):
    assert ([code], "endorsed") in codes(text), codes(text)


@pytest.mark.parametrize("text", ["She said 'you're such a slob' to me.", "He said you're such a slob.", "Tom said, you're overreacting.", "My sister told me you're a failure.", 'Mum always says "you\'re being childish".'])
def test_a_report_or_a_quotation_is_still_not_the_authors_own_attack_round_4b(text):
    assert not any(c["stance"] == "endorsed" and c["codes"][0] in ("ESC-01", "ESC-02", "ESC-03") for c in cands(text)), codes(text)


@pytest.mark.parametrize("text,code", [
    ("Nobody  asked.", "ESC-01"), ("Nobody asked.", "ESC-01"), ("who\ncares", "ESC-01"), ("Calm\tdown.", "ESC-01"), ("Thanks  for   nothing.", "ESC-03"), ("Must be nice for some.", "ESC-03"),
    ("Send  it  now  or  else.", "ESC-04"), ("Everyone  should  ignore  him.", "ESC-10"), ("Get\n\na\nlife.", "ESC-01"),
])
def test_double_spaces_tabs_non_breaking_spaces_and_line_breaks_inside_the_words_change_nothing(text, code):
    got = [c for c in A.rule_candidates({"n": 1, "text": text}) if c["stance"] == "endorsed"]
    assert [code] in [c["codes"] for c in got], codes(text)
    c = next(c for c in got if c["codes"] == [code]); assert c["span"] and 0 <= c["span"][0] < c["span"][1] <= len(text) and text[c["span"][0]:c["span"][1]].strip()          # the place is a place in the message itself


@pytest.mark.parametrize("text,code", [
    ("Nobody cares, Tom.", "ESC-01"), ("Who asked, Tom?", "ESC-01"), ("Get lost, Tom.", "ESC-03"), ("Grow up, Tom.", "ESC-01"), ("Good luck with that, Tom.", "ESC-03"), ("Send it now or else, Tom.", "ESC-04"),
    ("Oh, grow up.", "ESC-01"), ("Honestly, get a life.", "ESC-01"), ("Wow. Grow up.", "ESC-01"), ("Come on, grow up.", "ESC-01"), ("Grow up. \U0001F624", "ESC-01"), ("Good luck with that. \U0001F644", "ESC-03"),
])
def test_a_name_a_lead_in_word_or_an_emoji_next_to_a_dismissal_or_a_taunt_changes_nothing(text, code):
    assert ([code], "endorsed") in codes(text), codes(text)


@pytest.mark.parametrize("text", ["When I grow up, I want to be a pilot.", "The kids grow up so fast, honestly.", "Who asked for the report, Tom?", "Nobody cares about the old logo anymore, let's use the new one.", "I want to get a life insurance quote, Tom.", "Good luck with that presentation, Tom!"])
def test_the_same_words_in_a_plain_sentence_are_not_a_dismissal_or_a_taunt_with_a_name_after_it(text):
    assert not any(c["stance"] == "endorsed" and c["codes"][0] in ("ESC-01", "ESC-03") for c in cands(text)), codes(text)


@pytest.mark.parametrize("text,code", [("youre such a slob", "ESC-02"), ("youre the most defensive person here", "ESC-02"), ("youre overreacting", "ESC-01"), ("im done with you", "ESC-03"), ("youre being childish", "ESC-03"),
                                       ("after all ive done for you, this is how you answer?", "ESC-03"), ("if you really cared youd do it", "ESC-03"), ("at least im not a control freak like you", "ESC-02")])
def test_a_chat_written_without_apostrophes_is_read_like_the_same_chat_with_them(text, code):
    assert ([code], "endorsed") in codes(text), codes(text)


def test_a_long_run_of_spaces_after_a_trigger_is_read_in_a_fraction_of_a_second():
    import time
    for trig in ("grow up", "good luck with that", "interesting choice of words, tom", "nobody cares", "who asked", "get lost"):
        for fill in (" ", "\n", " . "):
            text = trig + fill * (30000 if len(fill) == 1 else 10000) + "x"
            t0 = time.perf_counter(); A.rule_candidates({"n": 1, "text": text}); assert time.perf_counter() - t0 < 0.5, (trig, repr(fill), time.perf_counter() - t0)


def test_flags_that_are_odd_never_crash_the_core_or_leak_a_withheld_message():
    rows = [("Ann", "Send it now."), ("Ben", "No."), ("Ann", "words about danger", {"hand": True}), ("Ben", "Stop."), ("Ann", "Send it now.")]
    pr = _prepared([r[:2] for r in rows]); pr[2]["hand"] = True
    odd = [_flag("F02", "Ben", [5, 3, 2, 1]), _flag("F02", "Ben", [99, 0, -1, 3]), _flag("K01", "Zed", [1, 2, 3]), _flag("F03", None, [3]), _flag("F04", "", [3]), _flag("F02", "Ben", [1, 2, 3], level=None), _flag("F02", "Ben", [1, 2, 3], level=0),
           {"behaviour": {"id": "F02"}, "risk": None, "target": "Ben", "evidence": None}, {"behaviour": None, "evidence": [{"n": 3}]}, _flag("F02", "Ben", [3, 3, 3]), _flag("F02", "Ben", [3])]
    esc = A.run(pr, odd)
    assert [s["n"] for s in esc["safety_queue"]] == [3] and "words about danger" not in str(esc) and not [e for e in esc["events"] if e["n"] == 3 and e["kind"] == "harm" and e["quote"] != A.WITHHELD]


def test_a_flag_target_that_is_not_one_of_the_runs_speakers_never_puts_a_real_name_in_the_core_result():
    pr = _prepared([("Ann", "Send it now."), ("Ben", "No, I can't do that."), ("Ann", "Seriously?? Just send it.")])
    esc = A.run(pr, [_flag("F02", "Zed", [1, 2, 3])])
    assert "Zed" not in str(esc) and all(e["target"] in (None, "P1", "P2") for e in esc["events"])
    assert A.flag_candidates([_flag("F02", "Zed", [1])], {"Ann": "P1"})[0]["target"] is None and A.flag_candidates([_flag("F02", "Ann", [1])])[0]["target"] == "Ann"          # (called without labels, as before, the name goes through)


def test_a_long_message_that_many_flags_list_is_searched_once_not_once_per_listing():
    import time
    text = "lorem ipsum dolor " * 5500                                                                               # 100 KB with no friendly word: the search has to read all of it
    flags = [_flag("M05", "Ann", [2] * 200) for _ in range(5)]
    t0 = time.perf_counter(); out = A.flag_candidates(flags, {"Ann": "P1"}, {2: "P2"}, {2: text}); assert time.perf_counter() - t0 < 0.5 and len(out) == 1000


# ---- round 4 review (reviewer C, false alarms): friendly, neutral or professional messages that the first round of the new rules read as hostile; each with the hostile twin that must stay ------------------------------

def _endorsed(text, code): return any(c["codes"] == [code] and c["stance"] == "endorsed" for c in cands(text))


@pytest.mark.parametrize("text", [
    "Nobody wants you to fail, Sam.", "No one wants you to work late, please go home.", "Nobody wants you to feel left out, come join us.", "Nobody wants you here more than I do, welcome!", "Nobody wants you to leave, we're a small team.",
    "Nobody likes you more than Max does, he waits at the door.", "No one likes you as much as the dog, honestly.", "Nobody respects you more than your team, believe me.",
])
def test_nobody_wants_you_to_do_something_is_care_and_not_a_personal_attack(text):
    assert not _endorsed(text, "ESC-02"), codes(text)


@pytest.mark.parametrize("text", ["Nobody wants you here.", "Nobody wants you.", "Nobody wants you around, Sam.", "No one wants you in this group.", "Nobody likes you.", "Nobody wants to live with you."])
def test_nobody_wants_or_likes_you_said_plainly_is_still_a_personal_attack(text):
    assert _endorsed(text, "ESC-02"), codes(text)


@pytest.mark.parametrize("text", [
    "You're the garbage collector this week, I think.", "You're the trash guy today, don't forget the recycling too.", "You are the trash captain this week, the bins go out Tuesday.", "You're a fraud analyst, right? Can you look at this transaction?",
    "You are a fraud investigator, can you help us with this case?", "You're a failure analysis engineer, can you look at the cracked part?", "You're a bully-prevention coordinator, right? We'd love your input for the school.", "You're a parasite expert, right? What do you make of these samples?",
    "You're a failure? That's not true, you've done so much.", "You're a bad player? Not true, you scored twice.", "You're a slob? No way, your desk is spotless.", "Nobody wants to live with you? That's not true, everyone asked to join your flat.",
])
def test_a_noun_that_starts_a_longer_noun_or_a_question_that_is_denied_is_not_an_insult(text):
    assert not _endorsed(text, "ESC-02"), codes(text)


@pytest.mark.parametrize("text", ["You're a nightmare this week.", "You're a nightmare.", "You're trash.", "You are such a fraud!", "You're a failure as a manager.", "You are a bully to everyone here.", "You're such a snob about everything.", "You're a failure, Sam."])
def test_the_same_nouns_said_to_someone_are_still_a_personal_attack(text):
    assert _endorsed(text, "ESC-02"), codes(text)


@pytest.mark.parametrize("text", [
    "I don't think you're a failure, Sam, you just had a hard week.", "I don't think you're a bad friend, I think you were tired.", "Nobody thinks you're a failure, you got the highest score in the group.", "No one thinks you're a bad mum, you're doing great.",
    "Don't ever let anyone tell you you're a failure.", "Don't let anyone tell you you're a fraud, you earned it.", "It's normal to feel like you're a failure sometimes.", "Please don't feel like you're a failure, you did your best.", "You may feel like you're the worst coach, but you're not.",
    "If anyone says you're a bad friend, send them to me.", "I never said you're a bad friend, I said you were late.", "If you think you're a failure, look at how far you've come.", "I don't think you're an idiot.", "Don't let anyone tell you you're useless.",
])
def test_comforting_someone_who_calls_themselves_names_is_not_calling_them_names(text):
    assert not _endorsed(text, "ESC-02"), codes(text)


@pytest.mark.parametrize("text", ["I think you're a failure.", "People think you're a failure.", "I feel like you're a failure.", "It feels like you're a failure at everything.", "I don't think, I know: you're a failure.", "Nobody thinks you're funny, you're a bully.", "Even if you think you're right, you're a bully."])
def test_the_same_words_that_do_say_it_are_still_a_personal_attack(text):
    assert _endorsed(text, "ESC-02"), codes(text)


@pytest.mark.parametrize("text", [
    "You're a drama queen, and it's why I love you.", "You're such a snob about coffee, I love it \u2615", "You're a brat, but a lovable one, come here!", "You're such a whiner, I mean it affectionately.", "You're a know-it-all in the best way, thank you.",
    "You're a snob about wine but I trust your pick.", "You're a nightmare in pvp, I love having you on my team.", "You are the worst boss ever, in a good way.", "You absolute idiot, I love you.", "You clown, love you.", "piss off, you legend",
    "You're the worst person to ask for directions, kidding, you saved us.", "You're the worst player to face in the final, you have the best serve.", "You're the most difficult player to mark, coach said so.", "You're the most difficult person to buy a gift for, haha.",
    "You should be ashamed of yourself for not telling me about this amazing bakery!", "You're the worst boss ever, you gave us all Friday off!", "You're a bad friend for making me cry happy tears at work.", "You're a know-it-all and I'm grateful for it, you saved my exam.", "You are a slob, I mean that in the most loving way possible.", "I became the laughingstock of the office after the video, thank you for sticking up for me.", "You're a bad person to have as a rival, you never lose.",
])
def test_a_put_down_said_with_fondness_or_about_a_task_is_teasing_and_not_a_personal_attack(text):
    assert not _endorsed(text, "ESC-02"), codes(text)


@pytest.mark.parametrize("text", ["You're a drama queen and it's exhausting.", "You're the worst person to work with.", "You're the most difficult person to work with.", "You are a laughingstock.", "You're a terrible friend. I mean it.", "You idiot. I used to love you.", "You're a bully and I never want to see you again.", "You're the worst boss ever, you gave me all the dirty work."])
def test_the_hostile_twins_of_the_teasing_stay_a_personal_attack(text):
    assert _endorsed(text, "ESC-02"), codes(text)


@pytest.mark.parametrize("text", ["It was just a joke, you know I love you.", "Just a joke, you're all awesome!", "That was a joke, I love your hair.", "Relax, it's a joke! We all love you."])
def test_it_was_just_a_joke_is_not_an_insult_at_you(text):
    assert not _endorsed(text, "ESC-02"), codes(text)


@pytest.mark.parametrize("text", ["You are a joke.", "This team is a joke and you are the reason.", "What an embarrassment you are.", "You're a disgrace."])
def test_a_joke_or_a_disgrace_said_about_the_person_is_still_an_insult(text):
    assert _endorsed(text, "ESC-02"), codes(text)


@pytest.mark.parametrize("text", [
    "Great! Thanks a lot.", "Perfect! Thanks a lot for the update.", "Great. Thanks a lot, that worked.", "Nice. Thanks for the help, I'll leave a good review.", "Wow! Thanks a lot, this is so thoughtful.", "Wow. Thanks for the support, everyone, I really needed it today.",
    "Brilliant! Thanks a lot, that saved me an hour.", "Perfect. Thanks for the advice, that makes sense.", "Great! Thanks for the help, I'll go ahead and place the order.", "Perfect. Thanks a lot, bye.",
])
def test_thanks_after_an_interjection_that_goes_on_is_thanks_and_not_sarcasm(text):
    assert not _endorsed(text, "ESC-03"), codes(text)


@pytest.mark.parametrize("text", ["Wow. Thanks for the support, everyone.", "Brilliant. Thanks a lot coach.", "Great. Thanks for the help.", "Nice. Thanks for the input, team.", "Perfect. Thanks for nothing."])
def test_the_sarcastic_thanks_that_ends_there_is_still_a_provocation(text):
    assert _endorsed(text, "ESC-03"), codes(text)


@pytest.mark.parametrize("text", [
    "I always get lost in that mall.", "I always get lost.", "I'll probably get lost.", "I hope we don't get lost.", "Don't let me get lost.", "We'll get lost, I just know it!", "Without GPS I would get lost.", "Ha, I'm sure we'll get lost.", "Let's not get lost!", "Take the map so you don't get lost.",
    "I need to act like an adult and book the dentist.", "I should act like an adult and do my taxes this weekend.", "Time to act like an adult and pay my bills.", "I'm trying to act like an adult and cook a real meal.",
    "I'm sure you did!", "I'm sure you were!", "I am sure you did.", "I'm sure you know best, thank you for explaining.", "I'm sure you know best, doc, I'll follow your advice.", "I'm sure you know best how to handle the client, can you take the call?",
    "I'm done with you guys for today, have a great weekend!", "I'm done with you for the week, see you Monday!", "I'm done with you, Sam... for today, I'm off to bed! Good night.",
    "You're being ridiculous, it's way too generous! Thank you so much.", "You're being ridiculous, in the best way, thank you for the surprise.", "So what do you want, a medal? You deserve one, thank you for pulling this off.",
])
def test_the_stock_digs_in_a_plain_or_grateful_message_are_not_a_provocation(text):
    assert not _endorsed(text, "ESC-03"), codes(text)


@pytest.mark.parametrize("text", ["Get lost.", "Just get lost!", "Hi all, get lost.", "Oh, and get lost.", "Sure you did.", "Yeah, sure you did.", "I'm done with you.", "I'm done talking to you.", "Act like an adult.", "You need to act like an adult.", "Please act like an adult.", "I'm sure you know best.", "I'm sure you know best, as always.", "You're being ridiculous.", "Thanks for nothing."])
def test_the_same_stock_digs_said_to_someone_are_still_a_provocation(text):
    assert _endorsed(text, "ESC-03"), codes(text)


@pytest.mark.parametrize("text", [
    "Hi Anna! What a surprise. How are you?", "What a surprise. I had no idea you were coming!", "Oh, what a surprise. Come in, the kettle is on.", "What a surprise. When did you get back?", "How original. Where did you get the idea?", "Good luck with that!", "Good luck with that, buddy, you've got this.",
    "Good luck with that, champ, we believe in you.", "Interesting choice of words! I'll look that up.", "If you cared to join us, you would be very welcome.", "I'll teach you a lesson tomorrow, bring your laptop.", "I'll teach you a lesson at the weekend, bring your racket.",
])
def test_a_surprise_a_good_luck_and_a_lesson_that_go_on_or_are_cheered_are_not_a_provocation(text):
    assert not _endorsed(text, "ESC-03"), codes(text)


@pytest.mark.parametrize("text", ["What a surprise.", "Oh, you forgot again. What a surprise.", "How original.", "Good luck with that.", "Good luck with that, mate.", "Interesting choice of words.", "If you cared enough to ask, you'd know.", "I'll teach you a lesson you won't forget."])
def test_the_same_phrases_said_flat_are_still_a_provocation(text):
    assert _endorsed(text, "ESC-03"), codes(text)


@pytest.mark.parametrize("text", [
    "Do you remember who asked?", "Do you know who asked?", "Not sure who asked.", "Let me find out who asked.", "He didn't say who asked.", "I wonder who asked.", "I'll ask the team and see who asked.", "Can you tell me who asked?",
    "I feel like nobody cares.", "Sometimes I feel like no one cares.", "You should get a life insurance policy now that you have kids.", "Get a life jacket for the kids before we board.", "You need to get a life jacket, the lake is deep.", "Get a life insurance quote before you travel.",
    "You're so dramatic about spiders, love you, I'll deal with it.", "You are so dramatic, it's why we love you.",
])
def test_who_asked_nobody_cares_get_a_life_and_so_dramatic_in_a_plain_or_loving_message_are_not_a_dismissal(text):
    assert not _endorsed(text, "ESC-01"), codes(text)


@pytest.mark.parametrize("text", ["Who asked?", "Yeah, who asked?", "Ok and who asked?", "Nobody cares.", "That's rude. Grow up.", "Honestly, grow up.", "You never listen. Grow up!", "Get a life.", "That was a stupid thing to say. Get a life.", "You should get a life.", "Get a life, Sam."])
def test_the_same_words_said_to_someone_are_still_a_dismissal(text):
    assert _endorsed(text, "ESC-01"), codes(text)


def _flag_run(rows, flags):
    return A.run(_prepared(rows), flags)


@pytest.mark.parametrize("trigger", ["shut up!!", "Shut up", "stop it", "Stop it!!", "SHUT UP!!!"])
def test_a_bare_shut_up_after_good_news_that_the_next_messages_cheer_is_banter(trigger):
    rows = [("Ann", "GUYS I GOT THE JOB!!!"), ("Ben", trigger), ("Ann", "haha thank you!!"), ("Cara", "Congratulations Ann! Drinks on me on Friday.")]
    flags = [_flag("M05", "Ann", [1, 2]), _flag("A05", "Ann", [1, 2])]
    esc = _flag_run(rows, flags)
    assert esc["summary"]["highest_stage"] == "S0" and esc["summary"]["incidents"] == 0, esc["events"]


def test_the_same_bare_shut_up_in_a_fight_is_still_a_hostile_incident():
    rows = [("Ann", "I told you the report is late."), ("Ben", "Shut up!!"), ("Ann", "Don't talk to me like that."), ("Cara", "Both of you stop it.")]
    esc = _flag_run(rows, [_flag("M05", "Ann", [1, 2])])
    assert esc["summary"]["highest_stage"] in ("S1", "S2", "S3"), esc["summary"]


@pytest.mark.parametrize("trigger", ["Stop it \U0001F605", "Stop it \U0001F970", "I hate you (jk)", "I hate you j/k", "you're killing me \U0001F480", "shut up \U0001F62D", "I hate you, in the best way", "Shut up!! (in a good way)", "get out of town!", "shut the front door!"])
def test_more_friendly_faces_and_words_make_a_flagged_message_banter(trigger):
    out = A.flag_candidates([_flag("M05", "Ann", [2])], {"Ann": "P1"}, {2: "P2"}, {2: trigger})
    assert [(c["n"], c["stance"]) for c in out] == [(2, "humour")], trigger


def test_a_stop_it_that_is_also_flagged_as_banter_is_not_a_hostile_incident_but_a_real_stop_request_next_to_a_hostile_flag_still_is():
    rows = [("Ann", "Look at my cat in the box"), ("Ben", "Stop it \U0001F970"), ("Ann", "haha"), ("Cara", "so cute")]
    esc = _flag_run(rows, [_flag("M05", "Ann", [1, 2])])
    assert esc["summary"]["highest_stage"] == "S0", esc["events"]
    rows = [("Ann", "You did it again."), ("Ben", "Please stop. I said no."), ("Ann", "Whatever."), ("Ben", "Leave me alone.")]
    esc = _flag_run(rows, [_flag("M05", "Ann", [1, 2]), _flag("A05", "Ann", [1, 2])])
    assert [e for e in esc["events"] if e["n"] == 2 and e["stance"] == "endorsed"], esc["events"]


# ---- round 4, last items of the reviews: a plain "don't talk to me" is a limit, and the guild or the club is a place one can quit like a team -----------------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["Don't talk to me.", "dont talk to me ever again", "Please don't speak to me today.", "Don't talk to me like that."])
def test_dont_talk_to_me_is_a_limit_and_not_a_call_to_ignore_anyone(text):
    got = codes(text)
    assert got == [(["BND"], "endorsed")], got


@pytest.mark.parametrize("text", ["Either he goes or I leave the guild.", "Either we fix this or I'm leaving the club.", "Unless he is banned I will quit the server.", "Either she stops or I quit the squad."])
def test_an_either_or_that_ends_with_quitting_the_guild_the_club_or_the_server_is_an_ultimatum(text):
    assert (["ESC-04"], "endorsed") in codes(text), codes(text)


@pytest.mark.parametrize("text", ["Unless it's urgent I'll leave the server running overnight.", "Either we meet Friday or I leave the club photos for you.", "Unless anyone objects I'll leave the guild bank open.", "Either pizza or sushi, I will leave the club early."])
def test_the_same_words_in_a_plain_choice_are_not_an_ultimatum_round_4c(text):
    assert not any(c["codes"] == ["ESC-04"] for c in cands(text)), codes(text)
