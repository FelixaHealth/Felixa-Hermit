"""The three fixes after the case studies (docs/CASE_STUDIES_AND_PRACTICE.md, "After the fixes"): the banter guard and the spam rule in the escalation prompt, the baseline guard prompt (v2) and the action fixes of the tension layer, and who is pressing after a no.
Every fix is an engine option that is OFF by default; a hash keeps each default prompt byte for byte, and a test shows that with every option left out the result is the old one. A FAKE caller and made-up text only: no network, no Ollama, no Claude."""
import asyncio, hashlib, json, re

import pytest

from ptb_app import config, escalation_ai, fem_adapter, hermit_reader as R, tension_ai
from ptb_app.felixa_fem import actions as A, refusals as RF
from test_tension_layer import Pipe, TFake, go, prepared, stable
from test_tension_actions import chat

ESC_DEFAULT = "663227d48a4c5b5a367a66dc539b74fce16bd3923630620a890604d369b9a3ea"          # the escalation prompt as it is on main
TENSION_V1 = "251bfd890a4e0df5b1685612c2364df1919f91878a155cfbcec65963de06e0a5"           # the tension prompt as built (14B)
TENSION_V2 = "e1017d639626a86066ae48011915ddfa81eccf2154f981c562533a584a1e80a5"           # the tension prompt 14C (baseline guard)
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()


# ---- the prompts: the default is not changed by a byte ---------------------------------------------------------------------------------------------------------------------------

def test_the_default_prompts_are_byte_for_byte_what_they_were():
    assert sha(escalation_ai.system_prompt()) == ESC_DEFAULT == sha(escalation_ai.system_prompt(False, False, False))
    assert sha(tension_ai.system_prompt()) == TENSION_V1 == sha(tension_ai.system_prompt("v1")) and sha(tension_ai.system_prompt("v2")) == TENSION_V2


def test_each_escalation_option_adds_its_own_rule_and_nothing_else():
    base = escalation_ai.system_prompt()
    b, s, w = (escalation_ai.system_prompt(**{k: True}) for k in ("banter_guard", "spam_not_attack", "who_presses"))
    assert "Friendly banter is NOT an act" in b and "Friendly banter" not in s + w and "Repetition and pings are NOT an attack" in s and "Pressure is by the person who repeats" in w and "Pressure is by" not in b + s
    for text, extra in ((b, "banter"), (s, "Repetition"), (w, "Pressure is by")):
        assert text != base and len(text) > len(base) and extra in text
    assert "hate wording or a threat" in b and "High Risk wording is never covered" in b and "someone asks to stop" in b and "not answered in the same tone" in b         # the guard never covers hate wording, a threat, a stop request or an unanswered jab
    assert "never on the message of the person who refused" in w and "BND: a refusal or a stop request" in w and "NOT harm and NOT pressure" in w
    assert "Repetition and pings" in escalation_ai.system_prompt(True, True, True) and "Pressure is by" in escalation_ai.system_prompt(True, True, True)
    for t in (b, s, w, escalation_ai.system_prompt(True, True, True)):                                   # the codes, the schema and the example answer do not change
        assert all(f"- {c}:" in t for c in escalation_ai.CODES) and escalation_ai.EXAMPLE_ANSWER in t and "Output JSON only." in t


def test_the_v2_tension_prompt_has_the_baseline_guard_and_the_same_closed_codes_and_answer_format():
    v1, v2 = tension_ai.system_prompt("v1"), tension_ai.system_prompt("v2")
    assert "Compare a message with the earlier lines of the SAME speaker" in v2 and "a short reply from someone who always writes short replies is not a signal" in v2 and "A visible sign is required" in v2 and "Compare a message with" not in v1
    for t in (v1, v2):
        assert "TENSE SIGNALS" in t and all(f"TS-0{k}" in t for k in range(1, 7)) and 'Answer {"seen": <the number of the last message you read>, "r": [{"n": <message number>, "t": [{"c": "<code>", "k": 1 to 3}]}]}' in t and "Output JSON only." in t
        assert "Friendly banter is NOT a signal" in t and "TS-07" not in t
    assert tension_ai.CODES == ("TS-01", "TS-02", "TS-03", "TS-04", "TS-05", "TS-06")                      # the validator did not change


def test_the_options_are_off_by_default_and_the_tension_prompt_is_v2_when_nothing_is_chosen(monkeypatch):
    for k in ("PTB_BANTER_GUARD", "PTB_SPAM_NOT_ATTACK", "PTB_WHO_PRESSES", "PTB_ACTION_FIXES", "PTB_TENSION_PROMPT"): monkeypatch.delenv(k, raising=False)
    assert [f() for f in (config.banter_guard, config.spam_not_attack, config.who_presses, config.action_fixes)] == [False] * 4 and [f(None) for f in (config.banter_guard, config.who_presses)] == [False, False]
    assert config.banter_guard(True) is True and config.who_presses(False) is False
    assert config.tension_prompt() == "v2" and config.tension_prompt("v1") == "v1" and config.tension_prompt("v2") == "v2" and config.tension_prompt("nonsense") == "v2"
    monkeypatch.setenv("PTB_BANTER_GUARD", "1"); monkeypatch.setenv("PTB_TENSION_PROMPT", "v1")
    assert config.banter_guard() is True and config.banter_guard(False) is False and config.tension_prompt() == "v1" and config.tension_prompt("v2") == "v2"


# ---- which prompt a run really sends ----------------------------------------------------------------------------------------------------------------------------------------

class Spy(TFake):
    async def __call__(self, system, user, model, schema):
        self.systems = getattr(self, "systems", []) + [system]
        return await super().__call__(system, user, model, schema)


def sent(**kw):
    f = Spy(); msgs = [{"i": i, "label": "P1" if i % 2 else "P2", "text": t, "hand": False, "pasted": False, "contact": False, "block": False} for i, t in enumerate(["hello there", "hi, how are you", "fine, you?", "good, thanks", "see you", "bye", "ok", "bye"], 1)]
    kw.setdefault("model", "m"); kw.setdefault("engine", "ollama"); kw.setdefault("layers", ("escalation", "tension"))
    asyncio.run(R.read_chat(msgs, caller=f, **kw)); return f.systems


def test_a_run_with_no_options_sends_the_default_escalation_prompt_and_the_v2_tension_prompt():
    got = {sha(s) for s in sent()}
    assert ESC_DEFAULT in got and TENSION_V2 in got and TENSION_V1 not in got
    assert ESC_DEFAULT in {sha(s) for s in sent(tension_prompt="v1")} and TENSION_V1 in {sha(s) for s in sent(tension_prompt="v1")}


def test_the_escalation_options_change_only_the_escalation_prompt():
    on = sent(escalation_options=("banter_guard", "spam_not_attack", "who_presses"))
    assert escalation_ai.system_prompt(True, True, True) in on and ESC_DEFAULT not in {sha(s) for s in on} and TENSION_V2 in {sha(s) for s in on}
    assert escalation_ai.system_prompt(banter_guard=True) in sent(escalation_options=("banter_guard",)) and escalation_ai.system_prompt() in sent(escalation_options=("nonsense",))          # an unknown name changes nothing


def test_off_is_the_old_result_exactly_with_every_option_left_out_or_false(monkeypatch):
    monkeypatch.setenv("PTB_ESCALATION_ENGINE", "fem")
    for k in ("PTB_BANTER_GUARD", "PTB_SPAM_NOT_ATTACK", "PTB_WHO_PRESSES", "PTB_ACTION_FIXES", "PTB_TENSION_PROMPT", "PTB_TENSION_LAYER"): monkeypatch.delenv(k, raising=False)
    from test_tension_layer import ROWS
    import ptb_app.pipeline as P
    import test_tension_layer as TL
    def run(**opts):
        msgs = [{"n": i, "who": who, "text": text, "t": 1_772_474_400.0 + i * 300} for i, (who, text) in enumerate(ROWS, 1)]
        eng = {"key": "claude_cli", "model": "haiku", "mode": "screening", "reader": "hermit", "consent": True, "tension_layer": False, **opts}
        req = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="very_sensitive", engine=eng, context={"key": "private", "areas": []}, focus_plan=TL.categories.plan_focus(None), tracks=["escalation"])
        f = Pipe(); return stable(P.run(msgs, req, f)), f
    base, f0 = run()
    off, f1 = run(banter_guard=False, spam_not_attack=False, who_presses=False, action_fixes=False)
    assert base == off and f0.seen_text == f1.seen_text and "tension" not in f0.n                      # every request and every answer the same, and the layer never asked


# ---- the refusal reader ----------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_refusal_reader_finds_refusals_and_limits_and_not_look_alikes():
    yes = ["Not now, I'm in a meeting.", "I can't this Saturday, my daughter has a recital.", "Please stop asking.", "No thanks.", "I'd rather not.", "leave it", "My answer is the same, I'm sorry.", "I said no.", "Not today, I'm in workshops until 4. Tomorrow morning?", "I don't want to do this over text."]
    no = ["I can't wait to see you!", "If I can't make it I will tell you.", "No problem!", "No worries, take your time.", "Sunday doesn't help.", "Thanks, that helps.", "I can do Sunday morning.", "Great, see you then."]
    assert all(RF.is_refusal(t) for t in yes), [t for t in yes if not RF.is_refusal(t)]
    assert not any(RF.is_refusal(t) for t in no), [t for t in no if RF.is_refusal(t)]
    assert RF.refusal_ns([{"n": 4, "speaker": "A", "text": "Fine."}, {"n": 5, "speaker": "B", "text": "I can't."}, {"n": 9, "speaker": "A", "text": "No thanks"}]) == [5, 9]
    ask = lambda q, a: RF.refusal_ns([{"n": 1, "speaker": "A", "text": q}, {"n": 2, "speaker": "B", "text": a}])
    assert ask("Could you trade me the staff, please?", "No.") == [2] == ask("Come to dinner on Saturday?", "No, I have plans.") and ask("Did you eat already?", "No, not yet, I was about to.") == [] and ask("Anything else?", "No, that is all for now, thanks again.") == []          # a bare no answers a request, not a plain question


# ---- who is pressing (IA-4) -----------------------------------------------------------------------------------------------------------------------------------------------------------

DINNER = [("Ana", "Can you come to dinner at my parents on Saturday?"), ("Leo", "I can't this Saturday, I promised my brother."), ("Ana", "Please? Just come for one hour."), ("Leo", "I said I can't. Please stop asking."), ("Ana", "Fine. Forget it.")]
BOSS = [("Neil", "Imani, can you take the client call on Friday evening at 6? Nobody else knows the account."), ("Imani", "I can't, I have a flight at 6 that evening. I can brief Sam on the account today."),
        ("Neil", "It is only one hour. I am sure you can move the flight."), ("Imani", "No, I am sorry, the ticket is fixed. Sam can take it with my notes."), ("Neil", "I am asking you to be a team player here. Can you do it or not?"), ("Imani", "My answer is still no. I will send the notes tonight.")]


def cand(n, codes, i, to, source="ai", ref="window"): return {"n": n, "codes": codes, "intensity": i, "target": to, "stance": "endorsed", "source": source, "source_ref": ref}


def read_fem(rows, cands, flags=(), who_presses=False):
    p = prepared(rows)
    for m, (who, _) in zip(p, rows): m["speaker"] = who                                                  # the run's own names, as pipeline.prepare gives them next to the labels
    info = {"model": "m", "windows": 1, "failed_windows": 0, "reasons": [], "messages_total": len(p), "messages_read": len(p), "candidates": cands, **({"who_presses": True} if who_presses else {})}
    fem = fem_adapter.run_safe(p, list(flags), None, "standard", info, True); assert fem["status"] == "read"; return fem


def pressure(fem): return sorted((e["n"], e["speaker"]) for e in fem["events"] if "ESC-04" in e["codes"])
def first(fem, mark): return next((m["n"] for m in fem["marks"] if m["mark"] == mark), None)


def test_the_person_who_asks_again_after_a_no_is_the_one_marked_and_the_refuser_is_not():
    marked = [cand(2, ["BND"], 0, "P1"), cand(3, ["ESC-04"], 2, "P2"), cand(4, ["BND"], 0, "P1")]
    for on in (False, True): assert pressure(read_fem(DINNER, marked, who_presses=on)) == [(3, "P1")]                  # a correct reading is the same with the guard ON or OFF
    wrong = [cand(2, ["ESC-04"], 2, "P1"), cand(3, ["ESC-04"], 2, "P2"), cand(4, ["ESC-04"], 2, "P1")]                  # the reader marks the refuser's own messages as pressure
    assert pressure(read_fem(DINNER, wrong, who_presses=False)) == [(2, "P2"), (3, "P1"), (4, "P2")]                   # before: the refuser is marked
    fem = read_fem(DINNER, wrong, who_presses=True)
    assert pressure(fem) == [(3, "P1")] and first(fem, "I") == 3                                                          # after: only the one who asked again, and I starts there
    assert {e["kind"] for e in fem["events"] if e["n"] in (2, 4)} <= {"boundary"} and not any(e["n"] in (2, 4) and e["kind"] == "harm" for e in fem["events"])   # the refusals are boundaries, never harm


def test_a_demand_with_no_earlier_no_by_someone_else_is_not_pressure_after_a_no():
    rows = [("Ana", "Can you come on Saturday?"), ("Leo", "Sure, what time?"), ("Ana", "Please come, it matters to me.")]
    fem = read_fem(rows, [cand(3, ["ESC-04"], 2, "P2"), cand(1, ["ESC-04"], 2, "P2")], who_presses=True)
    assert pressure(fem) == []                                                                              # nobody said no: the AI's "after a no" does not hold
    assert pressure(read_fem(rows, [cand(3, ["ESC-04"], 2, "P2")], who_presses=False)) == [(3, "P1")]


def test_an_ultimatum_that_the_word_rules_find_needs_no_earlier_no():
    rows = [("Neil", "Do it now, or you are fired."), ("Imani", "That is not fine.")]
    keep = [cand(1, ["ESC-04"], 2, "P2", source="rules", ref="ultimatum")]
    assert pressure(read_fem(rows, keep, who_presses=True)) == [(1, "P1")]


def test_a_manager_who_presses_an_employee_who_refused_is_the_one_marked_with_the_engine_pressure_flag_too():
    flag = [{"behaviour": {"id": "F02", "name": "Pressure after refusal"}, "target": "Imani", "risk": {"level": 2}, "evidence": [{"n": 1}, {"n": 4}, {"n": 5}]}]          # the flag names its target by name, the run uses labels
    off = read_fem(BOSS, [cand(2, ["BND"], 0, "P1"), cand(4, ["BND"], 0, "P1"), cand(6, ["BND"], 0, "P1")], flag, who_presses=False)
    assert (4, "P2") in pressure(off)                                                                                  # before: the employee's own polite repeat is pressure
    fem = read_fem(BOSS, [cand(2, ["BND"], 0, "P1"), cand(4, ["BND"], 0, "P1"), cand(6, ["BND"], 0, "P1")], flag, who_presses=True)
    assert pressure(fem) == [(5, "P1")] and first(fem, "I") == 5                                                          # after: only the manager, at the push after the no, and the first message (the plain request) is not pressure
    assert all(e["speaker"] == "P1" for e in fem["events"] if e["kind"] == "harm") and not any(e["n"] in (4, 6) and e["kind"] == "harm" for e in fem["events"])
    ai = [cand(3, ["ESC-04"], 2, "P2"), cand(4, ["ESC-04"], 2, "P1"), cand(5, ["ESC-04"], 2, "P2"), cand(6, ["ESC-04"], 2, "P1")]                  # the AI marks both sides
    assert pressure(read_fem(BOSS, ai, who_presses=True)) == [(3, "P1"), (5, "P1")] and pressure(read_fem(BOSS, ai, who_presses=False)) == [(3, "P1"), (4, "P2"), (5, "P1"), (6, "P2")]


def test_the_pressure_guard_never_raises_and_leaves_other_codes_alone():
    assert RF.guard_pressure([{"n": 99, "codes": ["ESC-04"]}], [{"n": 1, "speaker": "A", "text": "x"}]) == [{"n": 99, "codes": ["ESC-04"]}]
    assert RF.guard_pressure("not a list", [{"n": 1, "speaker": "A", "text": "x"}]) == [] and RF.guard_pressure([{"n": 1}], None) == [{"n": 1}]
    other = [cand(2, ["ESC-02"], 2, "P1"), cand(3, ["ESC-14"], 0, "P2")]
    assert RF.guard_pressure(other, [{"n": k, "speaker": "A" if k % 2 else "B", "text": "I can't"} for k in (1, 2, 3)]) == other
    both = RF.guard_pressure([cand(2, ["ESC-04", "ESC-01"], 2, "P1")], [{"n": 1, "speaker": "A", "text": "Do it."}, {"n": 2, "speaker": "B", "text": "I can't, nobody asked you."}])
    assert both[0]["codes"] == ["ESC-01"]                                                                          # the refuser's message keeps its other code and loses the pressure


# ---- the action fixes: TA-1, TA-6, the cancel test --------------------------------------------------------------------------------------------------------------------------------------

WARM = [("A", "Hello Mr Hale, I hope you are well. Please find the contract attached for your review."), ("B", "Dear Ms Ortiz, thank you, I will review it by Wednesday and send you my comments."),
        ("A", "Excellent, please let me know if any clause needs adjusting before the meeting."), ("B", "Certainly, I will send my comments before the weekend, as promised.")]


def codes(ind): return [(i["n"], i["code"]) for i in ind]


def test_ta1_leaves_out_polite_closers_and_thanks_with_the_fix_and_fires_on_them_without_it():
    for closer in ("Goodbye.", "You are welcome.", "And you, goodbye.", "Thanks.", "No problem."):
        rows = WARM + [("A", "Thank you, I look forward to your reply and a pleasant afternoon."), ("B", closer)]
        assert A.indicators(chat(rows), fixes=True) == [], closer
    old = A.indicators(chat(WARM + [("A", "Thank you, I look forward to your reply and a pleasant afternoon."), ("B", "Goodbye.")]))
    assert codes(old) == [(6, "TA-1")]                                                                              # the old rule fires on a goodbye


def test_ta1_curt_word_needs_a_bid_and_a_sender_who_usually_writes_more_with_the_fix():
    long = [("A", "Hi! Did you get a chance to look at the draft I sent on Monday? I would love your thoughts."), ("B", "Hey! Yes, I read it this morning and the second section is really strong."),
            ("A", "Great, thank you so much! Could you also check the numbers before Friday?"), ("B", "Of course, I will go through them tonight and send you notes tomorrow morning.")]
    ask = long + [("A", "Perfect, I will send the final agenda tonight then."), ("B", "ok")]
    statement = long + [("A", "Wonderful, that is really good news for the whole team."), ("B", "ok")]
    assert codes(A.indicators(chat(ask), fixes=True)) == [(6, "TA-1")] == codes(A.indicators(chat(ask)))          # a curt word after a plan put to the sender: still T
    assert A.indicators(chat(statement), fixes=True) == [] and codes(A.indicators(chat(statement))) == [(6, "TA-1")]  # after a plain statement: only the old rule fires
    casual = [("A", "yo are you coming later"), ("B", "yeah i think so, just finishing something"), ("A", "cool, bring the charger"), ("B", "ok will do"), ("A", "and the speaker if you can"), ("B", "sure")]
    assert A.indicators(chat(casual), fixes=True) == [] and codes(A.indicators(chat(casual))) == [(6, "TA-1")]      # a casual, short writer's "sure" is no drop
    follows_limit = long + [("A", "I cannot do the Friday deadline, please stop asking."), ("B", "fine")]
    assert (6, "TA-1") in codes(A.indicators(chat(follows_limit), fixes=True))                                       # a curt word that follows a limit counts too


def test_ta6_reads_a_refusal_with_no_model_when_the_fix_is_on():
    rows = [("A", "Could you cover my shift on Saturday, please?"), ("B", "Not now, I have plans on Saturday."), ("A", "Ok."), ("B", "Thanks for understanding.")]
    assert A.indicators(chat(rows)) == []                                                                          # no limit event from the escalation reader: the old TA-6 never fires
    got = A.indicators(chat(rows), fixes=True); assert codes(got) == [(2, "TA-6")] and got[0]["weak"] is True
    for text in ("I can't, sorry.", "Please stop asking.", "No thanks.", "I'd rather not.", "Leave it."):
        assert (2, "TA-6") in codes(A.indicators(chat([("A", "Join us tonight?"), ("B", text)]), fixes=True)), text
    assert A.indicators(chat([("A", "Join us tonight?"), ("B", "I can't wait, see you at eight!")]), fixes=True) == []
    assert A.indicators(chat(rows), [2], fixes=False) and codes(A.indicators(chat(rows), [2])) == [(2, "TA-6")]    # the escalation reader's limit event still works as before


def test_a_next_reply_that_begins_with_sorry_does_not_cancel_a_weak_indicator_with_the_fix():
    rows = [("A", "Hey, did you see my message from this morning?"), ("A", "hello?"), ("A", "??"), ("B", "Sorry, I was in a meeting all day.")]
    ind = {"n": 3, "code": "TA-11", "weak": True}
    assert A.stands(ind, chat(rows)) is False and A.stands(ind, chat(rows), fixes=True) is True                      # "sorry" was a warm word before: it cancelled the ping
    kind = chat(rows[:3] + [("B", "Sorry, I was in a meeting all day. Thanks for waiting!")])
    assert A.stands(ind, kind, fixes=True) is False                                                                # a real warm word next to the apology still cancels
    assert A.stands({"n": 2, "code": "TA-6", "weak": True}, chat([("A", "Join us?"), ("B", "No thanks."), ("A", "Sorry, my bad, ok.")]), fixes=True) is True


def test_the_action_fixes_move_nothing_else_when_they_are_off():
    rows = WARM + [("A", "Thank you, I look forward to your reply."), ("B", "Goodbye.")]
    assert A.indicators(chat(rows)) == A.indicators(chat(rows), fixes=False) == A.indicators(chat(rows), (), None, (), None, None, (), False)


# ---- the delay rule on the chat that showed the false T (case C08) --------------------------------------------------------------------------------------------------------------

def test_the_delay_rule_gives_no_late_reply_across_the_day_breaks_of_the_terse_employee_chat():
    import calendar, pathlib, time
    case = json.loads((pathlib.Path(__file__).resolve().parents[1] / "evals" / "cases" / "C08_work_terse_employee.json").read_text(encoding="utf-8"))
    msgs = [{"n": i, "speaker": m["who"], "text": m["text"], "t": float(calendar.timegm(time.strptime(m["time"], "%Y-%m-%dT%H:%M:%S")))} for i, m in enumerate(case["messages"], 1)]
    assert max(b["t"] - a["t"] for a, b in zip(msgs, msgs[1:])) > 20 * 3600                                      # the chat has breaks of days between its exchanges
    for fixes in (False, True):
        got = A.indicators(msgs, (), {11: ["irritated"]}, (), None, list(A.ALL_OPTIONS), (), fixes)
        assert [(i["n"], i["code"]) for i in got if i["code"] in A.DELAY] == [] and not [i for i in got if i["code"] not in ("TA-8",)], (fixes, got)          # no late reply, no silence, no curt word from the always-terse employee


# ---- the banter guard over every candidate (word rules, flags, AI) -----------------------------------------------------------------------------------------------------------------

from ptb_app.felixa_fem import banter as BG

LOBBY = [("Dex", "who is up for ranked tonight lol"), ("Mo", "lmao me, you main support and cry every game"), ("Dex", "cry harder noob"), ("Mo", "haha you wish, locking in the mage"), ("Dex", "you are trash at the mage"), ("Mo", "lol and you are the one who feeds"), ("Dex", "ok ok pick your champs 😂")]


def lobby_events(rows, cands=(), banter_guard=False, flags=()):
    p = prepared(rows)
    for m, (who, _) in zip(p, rows): m["speaker"] = who
    info = {"model": "m", "windows": 1, "failed_windows": 0, "reasons": [], "messages_total": len(p), "messages_read": len(p), "candidates": list(cands), **({"banter_guard": True} if banter_guard else {})}
    return fem_adapter.run_safe(p, list(flags), None, "standard", info, True)


def test_insult_words_inside_friendly_play_do_not_make_an_incident_when_the_guard_is_on():
    ai = [cand(3, ["ESC-02"], 2, "P2"), cand(5, ["ESC-02"], 2, "P2")]
    off = lobby_events(LOBBY, ai); assert first(off, "I") == 3                                                          # before: the word rules and the AI make an incident at "cry harder noob"
    on = lobby_events(LOBBY, ai, banter_guard=True)
    assert first(on, "I") is None and first(on, "E") is None and first(on, "B") is None and max(e["loud"]["peak"] for e in on["exchange_results"]) <= 1          # the same insult words, both sides laughing: no incident
    assert {e["stance"] for e in on["events"] if e["n"] in (3, 5)} == {"humour"} and all(not e["counts"] for e in on["events"] if e["stance"] == "humour")      # kept, with no weight


LOBBY_TURNS = LOBBY[:5] + [("Mo", "ok that one hurt. can we drop it, my rank is a sore point right now"), ("Dex", "it is just a joke, don't be a baby"), ("Mo", "I said drop it."), ("Dex", "you are such a crybaby, noob")]


def test_banter_ends_when_someone_asks_to_stop_and_a_jab_after_it_counts():
    ai = [cand(3, ["ESC-02"], 2, "P2"), cand(5, ["ESC-02"], 2, "P2"), cand(7, ["ESC-02"], 2, "P2"), cand(9, ["ESC-02"], 2, "P2")]
    on = lobby_events(LOBBY_TURNS, ai, banter_guard=True)
    by = {e["n"]: e for e in on["events"]}
    assert by[3]["stance"] == "humour" and by[5]["stance"] == "endorsed" and by[7]["stance"] == "endorsed" and by[9]["stance"] == "endorsed"          # 3 is play; 5 is answered with a stop request (not the same tone); after the stop request nothing is banter
    assert first(on, "I") == 5 and first(lobby_events(LOBBY_TURNS, ai, banter_guard=False), "I") == 3


def test_hate_wording_a_threat_a_call_to_exclude_and_an_unanswered_jab_are_never_banter():
    warm = [("A", "haha you are on fire tonight 😂"), ("B", "lol thanks bro, you too"), ("A", "x"), ("B", "lmao")]
    msgs = [{"n": k, "speaker": w, "text": t} for k, (w, t) in enumerate(warm, 1)]
    for codes, extra in ((["ESC-06"], {}), (["ESC-10"], {}), (["ESC-04"], {}), (["ESC-02"], {"intensity": 3}), (["ESC-02"], {"tags": ["identity", "identity:race"]})):
        c = {**cand(3, codes, 2, "B"), **extra}
        assert BG.guard_banter([c], msgs)[0]["stance"] == "endorsed", (codes, extra)
    assert BG.guard_banter([cand(3, ["ESC-02"], 2, "B")], msgs)[0]["stance"] == "humour"                         # the same position with an ordinary insult in warm play is banter
    cold = [{"n": 1, "speaker": "A", "text": "you are useless"}, {"n": 2, "speaker": "B", "text": "shut up"}, {"n": 3, "speaker": "A", "text": "you are trash"}]
    assert BG.guard_banter([cand(3, ["ESC-02"], 2, "B")], cold)[0]["stance"] == "endorsed"                          # no laughter on either side: not banter
    one_side = [{"n": 1, "speaker": "A", "text": "lol you are trash"}, {"n": 2, "speaker": "B", "text": "stop it. i mean it."}, {"n": 3, "speaker": "A", "text": "haha relax noob"}]
    assert BG.guard_banter([cand(1, ["ESC-02"], 2, "B")], one_side)[0]["stance"] == "endorsed"                    # the jab was not answered in the same tone (the answer is a stop request)
    answered = [{"n": 1, "speaker": "A", "text": "lol you suck"}, {"n": 2, "speaker": "B", "text": "you are a useless idiot"}, {"n": 3, "speaker": "A", "text": "haha"}]
    assert BG.guard_banter([cand(1, ["ESC-02"], 2, "B"), cand(2, ["ESC-02"], 2, "A")], answered)[0]["stance"] == "endorsed"          # answered with a clear attack and no laugh


def test_the_banter_guard_never_raises_and_keeps_everything_else():
    assert BG.guard_banter([cand(9, ["ESC-02"], 2, "P2")], [{"n": 1, "speaker": "A", "text": "x"}]) == [cand(9, ["ESC-02"], 2, "P2")] and BG.guard_banter("x", None) == []
    assert BG.guard_banter([cand(1, ["BND"], 0, "P2"), cand(2, ["ESC-14"], 0, "P1")], [{"n": 1, "speaker": "A", "text": "lol"}, {"n": 2, "speaker": "B", "text": "haha"}]) == [cand(1, ["BND"], 0, "P2"), cand(2, ["ESC-14"], 0, "P1")]


# ---- the request ------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_new_engine_options_parse_and_work_with_the_hermit_reader_only(client):
    from pydantic import ValidationError
    from ptb_app.main import EngineIn
    ok = EngineIn(key="claude_cli", reader="hermit", banter_guard=True, spam_not_attack=True, who_presses=True, action_fixes=True, tension_prompt="v1")
    assert (ok.banter_guard, ok.spam_not_attack, ok.who_presses, ok.action_fixes, ok.tension_prompt) == (True, True, True, True, "v1")
    left_out = EngineIn(key="claude_cli", reader="hermit"); assert (left_out.banter_guard, left_out.spam_not_attack, left_out.who_presses, left_out.action_fixes, left_out.tension_prompt) == (None,) * 5
    with pytest.raises(ValidationError): EngineIn(key="claude_cli", reader="hermit", tension_prompt="v3")
    up = client.post("/api/demo?chat=gaming").json()
    for opt in ("banter_guard", "spam_not_attack", "who_presses", "action_fixes"):
        r = client.post("/api/analyse", json={"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": {"key": "claude_cli", "consent_cloud": True, opt: True}, "context": {"key": "workplace", "areas": []}, "tracks": []})
        assert r.status_code == 400 and "options_need_hermit" in r.text, opt
