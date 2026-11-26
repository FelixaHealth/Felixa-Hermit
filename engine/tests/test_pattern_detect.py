"""The pattern detectors on SYNTHETIC chats (made up for these tests, no real person's words): for each detector a positive case, a near miss that must NOT fire, and counter-evidence where it applies.
Also: what an instance looks like, the sensitivity filter, and the API shape."""
import re
import pytest

from ptb_app import pattern_detect as pd, patterns


def chat(rows, times=None):
    out = []
    for i, (who, text) in enumerate(rows, 1):
        out.append({"n": i, "who": who, "text": text, "t": (times[i - 1] if times else None)})
    return out


def found(rows, key, **kw):
    return [i for i in pd.detect(chat(rows, **kw)) if i["key"] == key]


def one(rows, key, **kw):
    got = found(rows, key, **kw)
    assert got, f"{key} not found; got {[i['key'] for i in pd.detect(chat(rows, **kw))]}"
    return got[0]


LOOP = [("Sam", "Can we have dinner on Friday please?"), ("Alex", "I already have plans, not like this."), ("Sam", "Please, one more dinner."), ("Alex", "Not right now."),
        ("Sam", "Please say yes."), ("Alex", "I need clarity, not persuasion."), ("Sam", "Can we meet Tuesday then?"), ("Alex", "I'm going to step back."), ("Sam", "Please. Can we talk tonight?")]


# ---- what an instance looks like -----------------------------------------------------------------------------------------------------------------------------------------------------

def test_instance_shape_and_limits():
    i = one(LOOP, "pressure_loop")
    assert set(i) >= {"key", "roles", "steps", "events", "repeats", "loop", "span", "strength", "confidence", "counter", "source"}
    assert i["roles"] == {"asking": "Sam", "answering": "Alex"} and i["source"] == "rules"
    assert i["confidence"] in ("clear", "likely", "possible") and 1 <= i["strength"] <= 5 and 3 <= len(i["steps"]) <= 6
    ns = [s["n"] for s in i["steps"]]; assert ns == sorted(ns) and i["span"] == (1, 9)
    for s in i["steps"]:
        assert set(s) >= {"step", "role", "who", "n", "excerpt", "what_happens"} and len(s["excerpt"]) <= 80 and s["what_happens"]
        assert s["step"] in patterns.BY_KEY["pressure_loop"]["step_by_key"] and s["role"] == patterns.BY_KEY["pressure_loop"]["step_by_key"][s["step"]]["role"]
    assert i["loop"]["repeats"] == i["repeats"] >= 2 and i["loop"]["to_n"] == 9


def test_excerpt_is_cut_at_words_with_an_ellipsis():
    long_no = "I have really enjoyed getting to know you and I hope that we stay in touch, but I am not open to seeing each other like that, and I would rather not talk about it more."
    i = one([("Sam", "Can we meet please?"), ("Alex", long_no), ("Sam", "Please, can we?"), ("Alex", "Not now."), ("Sam", "Please, one more try?")], "pressure_loop")
    for s in i["steps"]:
        assert len(s["excerpt"]) <= 80
    ex = next(s["excerpt"] for s in i["steps"] if s["n"] == 2)
    assert ex.startswith("…") or ex.endswith("…") or len(long_no) <= 80
    assert not re.search(r"\w…\w", ex)


# ---- pressure loop ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_pressure_loop_counts_asks_after_no_and_persistence_after_a_step_back():
    i = one(LOOP, "pressure_loop")
    assert i["repeats"] == 4 and any(s["step"] == "stepback" for s in i["steps"]) and any(s["step"] == "ask_after" for s in i["steps"])
    assert i["strength"] >= 4 and i["confidence"] == "clear"
    no_step_back = LOOP[:5] + [("Alex", "Not now."), ("Sam", "Please?")]
    j = one(no_step_back, "pressure_loop")
    assert j["strength"] < i["strength"]


def test_pressure_loop_near_misses():
    accepted = [("Sam", "Can we have dinner Friday?"), ("Alex", "Sure, Friday works."), ("Sam", "Can we go to the cinema Saturday?"), ("Alex", "Yes, sounds good."), ("Sam", "Can you call me tomorrow?"), ("Alex", "Of course.")]
    assert not found(accepted, "pressure_loop")
    single = [("Sam", "Can we meet Friday please?"), ("Alex", "I can't, I have plans."), ("Sam", "No problem, another time."), ("Alex", "Yes, soon!")]
    assert not found(single, "pressure_loop")
    two_topics = [("Sam", "Can you send the file?"), ("Alex", "Not right now, I am out."), ("Sam", "Ok. What time is the match tomorrow?"), ("Alex", "Ten.")]
    assert not found(two_topics, "pressure_loop")


def test_pressure_loop_one_repeat_is_only_possible_and_acceptance_is_counter_evidence():
    one_repeat = [("Sam", "Can we meet Friday please?"), ("Alex", "Not this week, I can't."), ("Sam", "Please, can we?")]
    assert one(one_repeat, "pressure_loop")["confidence"] == "possible"
    ends_well = LOOP[:6] + [("Sam", "Can we meet Tuesday then?"), ("Alex", "Ok, Tuesday works.")]
    i = one(ends_well, "pressure_loop")
    assert any("Tuesday works" in c["excerpt"] for c in i["counter"])


def test_a_pasted_or_withheld_message_is_never_read():
    rows = chat(LOOP)
    rows[3]["skip"] = True; rows[5]["skip"] = True                      # two of Alex's no's are withheld or pasted
    got = [i for i in pd.detect(rows) if i["key"] == "pressure_loop"]
    for i in got:
        assert 4 not in [e["n"] for e in i["events"]] and 6 not in [e["n"] for e in i["events"]]


# ---- after a no: guilt, bargain, reframe, small steps ----------------------------------------------------------------------------------------------------------------------------

def test_guilt_cycle():
    rows = [("Sam", "Can you come to the match tonight?"), ("Alex", "Looks fun, but I already have plans tonight."), ("Sam", "My loss."), ("Alex", "I'd love to see you though, let's plan something soon."),
            ("Sam", "Can we have dinner Tuesday please?")]
    i = one(rows, "guilt_cycle"); steps = [s["step"] for s in i["steps"]]
    assert steps == ["ask", "decline", "guilt", "soften", "reask"] and i["roles"] == {"asking": "Sam", "answering": "Alex"}
    assert i["confidence"] in ("likely", "clear")


def test_guilt_cycle_near_misses():
    assert not found([("Sam", "I lost the game."), ("Alex", "Oh no."), ("Sam", "My loss, honestly, I played badly."), ("Alex", "Next time.")], "guilt_cycle")
    assert not found([("Sam", "Can you come tonight?"), ("Alex", "Yes, I will be there."), ("Sam", "Great, I am so glad.")], "guilt_cycle")


def test_bargaining_after_a_no():
    rows = [("Sam", "Can you come to dinner?"), ("Alex", "Not tonight, sorry."), ("Sam", "Tell you what, I'll pay for everything if you come. Could that be enough?")]
    i = one(rows, "bargaining"); assert [s["step"] for s in i["steps"]][:3] == ["ask", "decline", "offer"]
    assert not found([("Sam", "I'll pay for the taxi if you come."), ("Alex", "Great, thanks!")], "bargaining")


def test_reframe_the_no_as_a_test():
    rows = [("Sam", "Please, can we have dinner?"), ("Alex", "Just not like this."), ("Sam", "Let's see if it was just a one time thing or something we both want."), ("Sam", "Please?")]
    i = one(rows, "reframe_no"); assert any(s["step"] == "reframe" for s in i["steps"])
    assert not found([("Sam", "Can we try the new cafe?"), ("Alex", "Yes!"), ("Sam", "Let's see if they have cake.")], "reframe_no")


def test_boundary_testing_smaller_steps_and_going_past_a_named_limit():
    rows = [("Sam", "Can we meet tonight?"), ("Alex", "No, not tonight."), ("Sam", "Just a coffee then? Only ten minutes."), ("Alex", "I can't, sorry."), ("Sam", "At least a quick call?")]
    i = one(rows, "boundary_testing"); assert [s["step"] for s in i["steps"]][:3] == ["ask", "limit", "small"] and i["repeats"] >= 2
    crossing = [("Alex", "I'm going to step back. I'm not open to anything romantic or physical."), ("Sam", "Understood."), ("Sam", "You looked so sexy in that dress. I got excited just thinking of a kiss.")]
    j = one(crossing, "boundary_testing"); assert any(s["step"] == "cross" for s in j["steps"]) and j["strength"] >= 3
    assert not found([("Sam", "Can we meet Friday?"), ("Alex", "Yes, Friday works."), ("Sam", "Just bring a friend if you like.")], "boundary_testing")


# ---- alternation: push-pull, mixed signals, unpredictable warmth ------------------------------------------------------------------------------------------------------------------

PUSH = [("Sam", "You look amazing today."), ("Alex", "Thank you!"), ("Sam", "Busy week, not sure I'll have time to meet."), ("Alex", "Are you around on Sunday?"), ("Sam", "I miss you so much."),
        ("Alex", "Me too."), ("Sam", "It's complicated right now, we'll see."), ("Alex", "What does that mean?"), ("Sam", "I dream of you every night.")]


def test_push_pull_alternating_warmth_and_distance():
    i = one(PUSH, "push_pull")
    assert i["roles"] == {"mover": "Sam", "other": "Alex"} and i["repeats"] >= 2 and [s["step"] for s in i["steps"]][:4] == ["pull", "distance", "chase", "pull"]
    assert any(s["step"] == "chase" for s in i["steps"]) and i["confidence"] in ("likely", "clear")
    assert i["counter"] and i["counter"][0]["who"] == "Alex"                     # warm replies from the other side are shown as counter-evidence


def test_push_pull_near_misses():
    only_warm = [("Sam", "You look amazing."), ("Alex", "Thanks."), ("Sam", "I miss you."), ("Alex", "Me too."), ("Sam", "I dream of you."), ("Alex", "Sweet.")]
    assert not found(only_warm, "push_pull")
    replies_to_asks = [("Alex", "Can we meet on Friday?"), ("Sam", "Busy, not sure."), ("Alex", "Saturday then?"), ("Sam", "I can't, sorry."), ("Alex", "Sunday?"), ("Sam", "Complicated, we'll see.")]
    assert not found(replies_to_asks, "push_pull")                              # a reply to a request is a reply, not a step away


def test_hot_cold_mixed_signals_from_one_side():
    rows = [("Alex", "I'd love to see you."), ("Sam", "Great!"), ("Alex", "I'm not ready for anything serious, sorry."), ("Sam", "Ok."), ("Alex", "It was great talking to you."), ("Sam", "Same."),
            ("Alex", "I'm not ready for more than that."), ("Sam", "Ok."), ("Alex", "Happy to meet as friends though."), ("Sam", "Sure."), ("Alex", "I need some space this week.")]
    i = one(rows, "hot_cold"); assert i["roles"]["sender"] == "Alex" and i["repeats"] >= 2
    assert not found([("Alex", "Good morning!"), ("Sam", "Hi"), ("Alex", "How was your day?"), ("Sam", "Fine"), ("Alex", "Nice to hear."), ("Sam", "Yes")], "hot_cold")
    polite = [("Sam", "Dinner on Friday?"), ("Alex", "I'd love to, but I can't Friday, I have a funeral."), ("Sam", "Saturday?"), ("Alex", "Sounds lovely, but I already have plans."), ("Sam", "Sunday?"),
              ("Alex", "Great idea! Sunday works."), ("Sam", "Tuesday too?"), ("Alex", "I can't Tuesday, sorry, but it was lovely to see you.")]
    assert not found(polite, "hot_cold")                                              # a warm no to a plan is a polite no, not mixed signals


def test_unpredictable_warmth_needs_the_other_side_to_keep_reaching_out():
    rows = [("Sam", "Are you free tonight?"), ("Alex", "Busy."), ("Sam", "Can we talk later?"), ("Alex", "Sounds lovely, I miss you too."), ("Sam", "Can I call you?"), ("Alex", "Not sure, we'll see."),
            ("Sam", "Are you there?"), ("Alex", "I love hearing from you."), ("Sam", "Can we meet?"), ("Alex", "Busy, complicated week."), ("Sam", "Please?"), ("Alex", "I'd love to, soon!")]
    i = one(rows, "intermittent_reward"); assert i["roles"] == {"waiting": "Sam", "replier": "Alex"}
    clear_no = [("Sam", "Are you free tonight?"), ("Alex", "No, I can't."), ("Sam", "Can we talk later?"), ("Alex", "I'm not interested, sorry."), ("Sam", "Can I call you?"), ("Alex", "No."), ("Sam", "Please?"), ("Alex", "Please stop.")]
    assert not found(clear_no, "intermittent_reward")                            # clear limits are not a game of hope


def test_pursue_withdraw_needs_a_hold_back_each_round():
    rows = [("Sam", "Can we talk today?"), ("Alex", "Busy."), ("Sam", "How about tonight? I miss you."), ("Alex", "Not sure."), ("Sam", "Please call me?"), ("Alex", "We'll see."),
            ("Sam", "Can we meet tomorrow?"), ("Alex", "Busy again."), ("Sam", "Are you there?"), ("Alex", "Later.")]
    i = one(rows, "pursue_withdraw"); assert i["roles"] == {"pursuer": "Sam", "withdrawer": "Alex"} and i["repeats"] >= 3
    engaged = [("Sam", "Can we talk today?"), ("Alex", "Sure, call me!"), ("Sam", "How about dinner? I miss you."), ("Alex", "Yes, I'd love that."), ("Sam", "Please call me?"), ("Alex", "Of course!")]
    assert not found(engaged, "pursue_withdraw")


# ---- warmth ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_intensity_surge():
    rows = [("Sam", "You are incredible."), ("Sam", "Last night was magical, I can't stop thinking about you."), ("Sam", "I dream of you."), ("Sam", "I need to see you, can we meet tomorrow?"), ("Alex", "That is a lot, I'm not sure.")]
    i = one(rows, "love_bombing"); assert i["roles"]["sender"] == "Sam" and i["repeats"] >= 3 and i["confidence"] in ("likely", "clear")
    mutual = [("Sam", "You are incredible."), ("Alex", "You are amazing too, I miss you."), ("Sam", "I dream of you."), ("Alex", "I love hearing that, I think of you too."), ("Sam", "You look beautiful."), ("Alex", "So do you.")]
    got = found(mutual, "love_bombing")
    assert all(g["confidence"] != "clear" for g in got) and all(g["counter"] for g in got)
    assert not found([("Sam", "You look nice today."), ("Alex", "Thanks."), ("Sam", "The report is done.")], "love_bombing")


def test_charm_then_ask_business():
    rows = [("Sam", "You are brilliant and so generous."), ("Sam", "Could you send me the intro to your investor?"), ("Alex", "I will think about it."),
            ("Sam", "I admire you so much, you are the best."), ("Sam", "Can you also send me the budget numbers?")]
    i = one(rows, "charm_then_ask"); assert i["roles"]["speaker"] == "Sam" and i["repeats"] == 2
    assert not found([("Sam", "You are brilliant."), ("Alex", "Thanks."), ("Sam", "So generous too."), ("Alex", "Kind.")], "charm_then_ask")
    assert not found([("Sam", "Could you send me the file?"), ("Alex", "Sure."), ("Sam", "Can you call me?"), ("Alex", "Yes.")], "charm_then_ask")


# ---- promises ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_promises_without_follow_through():
    rows = [("Sam", "I'll send the contract soon."), ("Alex", "Great."), ("Sam", "Definitely this week, I promise."), ("Alex", "Still waiting for the contract. Any update?"), ("Sam", "I promise it will be tomorrow."),
            ("Alex", "You said that before.")]
    i = one(rows, "future_faking"); assert i["roles"]["promiser"] == "Sam" and i["repeats"] >= 2 and any(s["step"] == "chase" for s in i["steps"])
    kept = rows[:4] + [("Sam", "Here it is, I sent it to your email."), ("Alex", "Thanks, got it.")]
    got = found(kept, "future_faking")
    assert not got or got[0]["confidence"] == "possible"
    assert not found([("Sam", "I'll send the file soon."), ("Sam", "Here it is, I sent it."), ("Alex", "Got it, thanks.")], "future_faking")


def test_a_plan_that_is_accepted_and_then_dropped():
    rows = [("Sam", "Can we meet tomorrow at 5 for dinner?"), ("Alex", "Tomorrow works."), ("Sam", "Sorry, something came up, I can't make it."), ("Sam", "My boss needs me, we'll see.")]
    i = one(rows, "future_faking"); assert [s["step"] for s in i["steps"]][:3] == ["promise", "accept", "drop"]
    assert not found([("Sam", "Can we meet tomorrow at 5?"), ("Alex", "Works for me."), ("Sam", "Great, see you there."), ("Alex", "See you!")], "future_faking")


def test_moving_the_goalposts():
    rows = [("Sam", "Please send me the report."), ("Alex", "I sent it."), ("Sam", "That's not enough, now you also need the figures."), ("Sam", "Can you also send the plan?"), ("Alex", "Done, I sent the plan."),
            ("Sam", "One more thing, you also need the contract.")]
    i = one(rows, "moving_goalposts"); assert i["repeats"] == 2 and [s["step"] for s in i["steps"]][:3] == ["ask", "comply", "raise"]
    assert not found([("Sam", "Please send me the report."), ("Alex", "I sent it."), ("Sam", "Thanks, that's perfect.")], "moving_goalposts")


# ---- secrecy, hints, isolation -------------------------------------------------------------------------------------------------------------------------------------------------------

def test_side_channel_and_surprise_near_miss():
    rows = [("Sam", "Just between you and me, the director is leaving."), ("Alex", "Really?"), ("Sam", "Don't tell anyone, keep this between us.")]
    i = one(rows, "side_channel"); assert i["repeats"] == 2 and i["confidence"] in ("likely", "clear")
    assert not found([("Sam", "Don't tell anyone, it's a surprise birthday party for Mia."), ("Alex", "My lips are sealed.")], "side_channel")
    assert [i["confidence"] for i in found([("Sam", "Just between you and me, I am nervous about the interview."), ("Alex", "You will be fine.")], "side_channel")] == ["possible"]


def test_insinuation_about_a_third_person():
    rows = [("Sam", "I heard from other sources that Mia pretends to be busy."), ("Alex", "Really?"), ("Sam", "I doubt she is honest with us. Be careful with her.")]
    i = one(rows, "insinuation"); assert i["repeats"] >= 2
    assert not found([("Sam", "I heard you got the job, congratulations!"), ("Alex", "Thanks!")], "insinuation")
    assert not found([("Sam", "I heard that Mia is great, but to be fair she is new."), ("Alex", "Ok.")], "insinuation")


def test_isolation_nudging():
    rows = [("Sam", "Your friends don't understand you, you don't need them."), ("Alex", "They are my friends."), ("Sam", "Who were you texting last night? Where were you?")]
    i = one(rows, "isolation_nudging"); assert i["repeats"] == 2
    assert not found([("Sam", "My friends are coming to the party, do you want to join?"), ("Alex", "Yes!")], "isolation_nudging")


# ---- clarity, blame, silence --------------------------------------------------------------------------------------------------------------------------------------------------------

def test_dodging_a_request_for_clarity_and_counter_evidence_when_it_is_answered():
    rows = [("Alex", "I need clarity on what we are."), ("Sam", "Anyway, you look great. Can we meet tomorrow?"), ("Alex", "Where is this going? Please be clear."), ("Sam", "Haha, relax, enjoy the moment.")]
    i = one(rows, "deflect_clarity"); assert i["roles"] == {"asking": "Alex", "answering": "Sam"} and i["repeats"] == 2
    answered = [("Alex", "I need clarity on what we are."), ("Sam", "To be honest, I want a real relationship with you, because I care about you."), ("Alex", "Thank you.")]
    assert not found(answered, "deflect_clarity")


def test_turning_a_worry_back():
    rows = [("Alex", "I felt hurt that you forgot my birthday."), ("Sam", "You always make a big deal. It's your fault for being so sensitive."), ("Alex", "Why didn't you call me?"), ("Sam", "You made me not want to call.")]
    i = one(rows, "blame_shifting"); assert i["repeats"] == 2 and i["roles"] == {"raising": "Alex", "answering": "Sam"}
    assert not found([("Alex", "I felt hurt that you forgot my birthday."), ("Sam", "I'm sorry, you're right. I will make it up to you.")], "blame_shifting")


def test_cold_reply_then_the_first_side_gives_way():
    rows = [("Alex", "Can we talk about yesterday?"), ("Sam", "Fine."), ("Alex", "Are you mad? I'm sorry."), ("Sam", "Whatever."), ("Alex", "Please talk to me, I'll change.")]
    i = one(rows, "silence_pressure"); assert i["roles"]["raising"] == "Alex" and i["repeats"] >= 2 and any(s["step"] == "cold" for s in i["steps"])
    assert not found([("Alex", "Can we talk about yesterday?"), ("Sam", "Sure, call me."), ("Alex", "Thanks.")], "silence_pressure")


def test_long_silence_with_times_is_a_step_with_no_message_number():
    t0 = 1_700_000_000
    one_gap = [("Alex", "Can we talk about what happened?"), ("Alex", "Are you ok? I'm sorry about earlier.")]
    assert not found(one_gap, "silence_pressure", times=[t0, t0 + 20 * 3600])                      # one long gap with a check-in is ordinary life
    rows = one_gap + [("Alex", "Can we meet to talk about it?"), ("Alex", "Are you there? Sorry if I pushed.")]
    got = found(rows, "silence_pressure", times=[t0, t0 + 20 * 3600, t0 + 21 * 3600, t0 + 45 * 3600])
    assert got and any(s["n"] is None and "hours" in s["excerpt"] for s in got[0]["steps"])
    assert not found(rows, "silence_pressure", times=[t0, t0 + 600, t0 + 1200, t0 + 1800])


# ---- sensitivity, API shape --------------------------------------------------------------------------------------------------------------------------------------------------------

def test_sensitivity_filter_very_sensitive_adds_possible():
    rows = [("Sam", "Can we meet Friday please?"), ("Alex", "Not this week, I can't."), ("Sam", "Please, can we?")]
    inst = pd.detect(chat(rows)); assert inst and all(i["confidence"] == "possible" for i in inst if i["key"] == "pressure_loop")
    for s in ("careful", "balanced", "sensitive"): assert not [i for i in pd.select(inst, s) if i["key"] == "pressure_loop"]
    assert [i for i in pd.select(inst, "very_sensitive") if i["key"] == "pressure_loop"]


def test_select_caps_and_to_api_shape():
    inst = pd.select(pd.detect(chat(LOOP + PUSH)), "balanced", max_total=3)
    assert len(inst) <= 3 and [i["strength"] for i in inst] == sorted((i["strength"] for i in inst), reverse=True)
    plist, pmap = pd.to_api(inst, focus_ids=["cat7"])
    assert [p["id"] for p in plist] == [f"p{k}" for k in range(1, len(plist) + 1)]
    p = plist[0]
    assert set(p) >= {"id", "key", "name", "definition", "confidence", "strength", "roles", "mechanism", "function", "why_confusing", "alternatives", "what_to_check", "counter_evidence", "categories", "source", "in_focus"}
    assert set(p["mechanism"]) == {"steps", "loop", "generic_steps"} and 3 <= len(p["mechanism"]["generic_steps"]) <= 6 and 2 <= len(p["alternatives"]) <= 3 and 2 <= len(p["what_to_check"]) <= 3
    assert pmap == [{"pattern_id": q["id"], "key": q["key"], "from_n": q["span"]["from_n"], "to_n": q["span"]["to_n"], "strength": q["strength"]} for q in plist]
    assert p["in_focus"] is True and all(isinstance(c, str) and c.startswith("cat") for c in p["categories"])


def test_detect_is_deterministic_and_handles_tiny_chats():
    assert pd.detect([]) == [] and pd.detect(chat([("Sam", "hello")])) == []
    assert pd.detect(chat(LOOP)) == pd.detect(chat(LOOP))


# ---- a long chat: nothing is cut short -----------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_long_loop_keeps_its_whole_span_and_shows_the_step_back_the_asking_went_on_after():
    rows = []
    for k in range(14): rows += [("Sam", f"Can we have dinner on day {k} please?"), ("Alex", "Not like this, I need clarity first.")]
    rows += [("Alex", "I'm going to step back here.")]
    rows += [("Sam", "Please, can we talk? I'll try again.")] + [("Alex", "I'm not open to anything more.")] + [("Sam", "Can we have dinner Monday then?")] + [("Alex", "Not right now.")] + [("Sam", "Please can we have dinner on Tuesday?")]
    i = one(rows, "pressure_loop"); last = len(rows)
    assert i["span"] == (1, last) and i["loop"]["to_n"] == last and len(i["events"]) <= pd.MAX_EVENTS and i["repeats"] >= 15
    steps = [s["step"] for s in i["steps"]]
    assert steps[:3] == ["ask", "decline", "reask"] and "stepback" in steps and steps.index("stepback") < len(steps) - 1 and steps[steps.index("stepback") + 1] == "ask_after"
    sb = next(s for s in i["steps"] if s["step"] == "stepback"); assert sb["n"] >= 29                    # the last clear step back, not the first no
    plist, _ = pd.to_api([i]); assert len(plist[0]["evidence"]) <= 12 and {s["n"] for s in plist[0]["mechanism"]["steps"]} <= {e["n"] for e in plist[0]["evidence"]}


def test_a_run_of_warm_messages_does_not_split_push_pull_when_the_gap_is_counted_from_its_last_message():
    ev = [(0, "A", 0), (30, "A", 30), (55, "A", 55), (80, "B", 80), (82, "A", 82)]
    assert len(pd._alternating(ev, 40)) == 1 and [e[1] for e in pd._alternating(ev, 40)[0]] == ["A", "B", "A"]
    assert len(pd._alternating([(0, "A", 0), (100, "B", 100)], 40)) == 2


def test_the_diagram_steps_of_an_alternating_pattern_alternate():
    events = [{"step": "warm" if k % 2 == 0 else "cool", "n": k + 1} for k in range(15)]
    got = pd._pick_pairs(events)
    assert len(got) == 6 and [e["step"] for e in got] == ["warm", "cool", "warm", "cool", "warm", "cool"] and got[0] is events[0]


def test_push_pull_counts_a_dodge_of_a_request_for_clarity_as_distance():
    rows = [("Sam", "You look amazing today."), ("Alex", "Thank you!"), ("Sam", "I dream of you every night."), ("Alex", "I need clarity, what are we?"), ("Sam", "What do you mean?"),
            ("Alex", "Please be clear about where this is going."), ("Sam", "Haha, relax, enjoy the moment."), ("Sam", "I miss you so much."), ("Alex", "Ok."), ("Sam", "You are incredible.")]
    i = one(rows, "push_pull"); assert any(s["step"] == "distance" and ("relax" in s["excerpt"] or "What do you mean" in s["excerpt"]) for s in i["steps"])
    assert i["strength"] <= 4                                                          # back and forth is never the strongest sign


# ---- boundary testing: small steps and going past a limit --------------------------------------------------------------------------------------------------------------------------------

def test_boundary_testing_needs_small_asks_and_a_real_limit_and_the_cross_needs_a_recent_step_back():
    scheduling = [("Sam", "Can we meet at seven?"), ("Alex", "I can't, I have plans."), ("Sam", "Could I come over at eight then?"), ("Alex", "Not tonight, sorry.")]
    assert not found(scheduling, "boundary_testing")                                   # other times are just scheduling
    joined_in = [("Alex", "I'm not open to anything romantic right now."), ("Sam", "Understood."), ("Alex", "But I loved the kiss, you looked hot too ;)"), ("Sam", "You looked so sexy in that dress.")]
    assert not found(joined_in, "boundary_testing")                                    # the other side joined in after the step back
    far = [("Alex", "I'm going to step back. I'm not open to anything physical.")] + [("Sam", "How was your day?"), ("Alex", "Fine, busy.")] * 12 + [("Sam", "You looked so sexy in that dress.")]
    assert not found(far, "boundary_testing")                                          # a long time after the step back


# ---- a remark, a sorry, the remark again -------------------------------------------------------------------------------------------------------------------------------------------------------

APOLOGY = [("Sam", "What would you wear? Low cut or high?"), ("Sam", "Sorry. Just dreaming."), ("Alex", "Hmm, you tell me."), ("Sam", "Short and low cut and very sexy."), ("Sam", "Sorry. I got excited there."),
           ("Sam", "I meant short and low cut and very sexy.")]


def test_apology_repeat_remark_sorry_remark_again():
    i = one(APOLOGY, "apology_repeat")
    assert [s["step"] for s in i["steps"]] == ["go_further", "sorry", "reply", "again", "sorry", "again"] and i["roles"] == {"speaker": "Sam", "other": "Alex"} and i["repeats"] == 2
    assert i["confidence"] == "likely" and [c["who"] for c in i["counter"]] == ["Alex"]          # the other side joined in a little: shown as counter-evidence, and never "clear"
    after_no = [("Alex", "I'm going to step back. I'm not open to anything romantic or physical.")] + APOLOGY
    assert one(after_no, "apology_repeat")["strength"] > i["strength"]


def test_apology_repeat_near_misses():
    assert not found([("Sam", "You look so sexy tonight."), ("Sam", "Sorry, I got carried away."), ("Alex", "It's fine."), ("Sam", "Let's talk about the project.")], "apology_repeat")           # a sorry with no repeat
    assert not found([("Sam", "I can't make it tonight, sorry."), ("Sam", "So sorry, something came up."), ("Sam", "Sorry again, I will make it up to you.")], "apology_repeat")          # sorry for a cancelled plan


# ---- questions about money or ownership -------------------------------------------------------------------------------------------------------------------------------------------------------

def test_probing_about_payments_and_ownership():
    rows = [("Sam", "Hello my dear, how are you?"), ("Alex", "Fine, thanks!"), ("Sam", "by any chance, did you get your payment back? lol"), ("Alex", "Yes, for the workshop."),
            ("Sam", "Have you received your fee yet? 😘"), ("Alex", "I did, thanks."), ("Sam", "I heard from Nath that the fee has been paid, but I doubt it.")]
    i = one(rows, "probing"); assert [s["step"] for s in i["steps"]] == ["probe", "answer", "probe_again", "answer", "follow_up"] and i["roles"] == {"asker": "Sam", "answerer": "Alex"} and i["confidence"] == "likely"
    single = one([("Sam", "Does she own any shares of the company?"), ("Alex", "A small stake.")], "probing"); assert single["confidence"] == "possible"


def test_probing_near_misses():
    assert not found([("Sam", "Could you let me know how much I should put on the invoice?"), ("Alex", "Two hundred."), ("Sam", "Did you send the invoice yet?"), ("Alex", "Yes")], "probing")
    assert not found([("Sam", "Have you received your fee yet?"), ("Alex", "Yes, thanks.")], "probing")                    # one routine question about a fee is not a pattern


# ---- charm then ask: practical requests only --------------------------------------------------------------------------------------------------------------------------------------------------

def test_charm_then_ask_needs_a_practical_request_and_counts_emoji_warmth():
    rows = [("Sam", "Hello my dear 🥰"), ("Sam", "Could you please send me the invoice for the project?"), ("Alex", "Sure"), ("Sam", "You are the best 😘"), ("Sam", "Can you also send me the budget numbers?")]
    i = one(rows, "charm_then_ask"); assert i["repeats"] == 2 and i["confidence"] == "likely"
    romantic = [("Sam", "You look beautiful tonight."), ("Sam", "Can we have dinner Friday?"), ("Alex", "Maybe."), ("Sam", "I miss you so much."), ("Sam", "Can we meet tomorrow?"), ("Sam", "You are incredible."), ("Sam", "Can I call you?")]
    assert not found(romantic, "charm_then_ask")                                       # warmth before a wish to meet is read by the other patterns
    assert not found([("Sam", "You are the best 😘"), ("Sam", "Safely home now - how about you?")], "charm_then_ask")           # a friendly question is not a request


def test_pet_names_and_emoji_alone_are_not_an_intensity_surge():
    assert not found([("Sam", "Hello my dear 🥰"), ("Sam", "Hi my dear 😘"), ("Sam", "Morning my dear 💕"), ("Sam", "Good night my dear ❤"), ("Alex", "Hi!")], "love_bombing")


# ---- guilt that points back, and a loop inside a longer loop ---------------------------------------------------------------------------------------------------------------------------

def test_guilt_that_points_back_at_an_earlier_no_is_answered_with_the_no():
    rows = [("Sam", "Can you come over on Friday?"), ("Alex", "I can't, I have plans.")] + [("Sam", "Ok."), ("Alex", "Thanks.")] * 3 + [
        ("Sam", "Can we have dinner Tuesday?"), ("Alex", "Beautiful weather today."), ("Sam", "Not as much as I would have if you had accepted my invitation."), ("Alex", "I wish I could, maybe another time."),
        ("Sam", "Can we have dinner Tuesday then?")]
    i = one(rows, "guilt_cycle"); assert [s["step"] for s in i["steps"]] == ["ask", "guilt", "decline", "reask"] and i["roles"] == {"asking": "Sam", "answering": "Alex"}


def test_reaching_and_holding_back_inside_a_pressure_loop_is_the_loop():
    rows = []
    for k in range(5): rows += [("Sam", f"Can we meet on day {k} please?"), ("Alex", "Not now, busy.")]
    assert pd.detect_pursue_withdraw(pd.Ctx(chat(rows)))                                # on its own the reaching and holding back is found ...
    got = pd.detect(chat(rows))
    assert any(i["key"] == "pressure_loop" for i in got) and not any(i["key"] == "pursue_withdraw" for i in got)          # ... and folded into the loop that holds it
    elsewhere = rows + [("Sam", "Thanks."), ("Alex", "Bye.")] * 30 + [("Sam", f"Are you there {k}? I miss you."), ("Alex", "Busy.")] * 4
    assert any(i["key"] == "pursue_withdraw" for i in pd.detect(chat(elsewhere)))   # a separate stretch outside the loop stays


def test_the_surer_patterns_are_kept_first_when_the_page_is_full():
    def inst(key, conf, strength, start): return {"key": key, "confidence": conf, "strength": strength, "span": (start, start + 3), "steps": [{"excerpt": f"{key} {start}"}]}
    found_ = [inst("pursue_withdraw", "possible", 3, 1), inst("pursue_withdraw", "possible", 3, 10), inst("love_bombing", "likely", 1, 20), inst("love_bombing", "likely", 1, 30), inst("pressure_loop", "clear", 5, 40)]
    got = {(i["key"], i["span"][0]) for i in pd.select(found_, "very_sensitive", max_total=0)}                    # room for four
    assert got == {("pressure_loop", 40), ("love_bombing", 20), ("pursue_withdraw", 1), ("love_bombing", 30)}      # the second "likely" one before the second "possible" one


def test_putting_the_answer_off_is_a_dodge_and_the_first_plain_dodge_is_shown():
    rows = [("Alex", "Then make it clear for me."), ("Sam", "Let's have a lovely dinner and discuss everything."), ("Alex", "I just need clarity first."), ("Sam", "At dinner."),
            ("Alex", "I think I would want to know before."), ("Sam", "Maybe we can also see a movie?"), ("Alex", "I might say yes once we are on the same page."), ("Sam", "What page?"),
            ("Alex", "Please be clear about where this is going."), ("Sam", "Haha, relax.")]
    i = one(rows, "deflect_clarity"); assert i["repeats"] >= 4 and len(i["steps"]) == 6
    assert any(s["step"] == "deflect" and "What page" in s["excerpt"] for s in i["steps"]) and i["steps"][0]["n"] == 1 and i["steps"][-1]["n"] == 10          # first ask, first plain dodge, last
    answered = [("Alex", "Then make it clear for me."), ("Sam", "To be honest, I want a real relationship with you, because I care about you.")]
    assert not found(answered, "deflect_clarity")


def test_a_burst_of_two_very_strong_messages_shows_both_as_boxes():
    i = one([("Sam", "You are incredible."), ("Sam", "Last night with you was magical and electric."), ("Alex", "Thanks!")], "love_bombing")
    assert [s["step"] for s in i["steps"]][:2] == ["intense", "intense"] and [s["n"] for s in i["steps"]][:2] == [1, 2]


# ---- the 12 patterns added on 2026-11-26 (new, not validated on real chats; made-up chats only) ---------------------------------------------------------------------------------------------------
# For each: a short chat that must give the pattern and a look-alike that must not. The group patterns need three speakers.

NEW = {
    "tit_for_tat": ([("Sam", "You are pathetic."), ("Alex", "Shut up, you are a joke."), ("Sam", "SHUT UP, you pathetic loser!!")],
                    [("Sam", "I think we can move the meeting."), ("Alex", "You are annoying but fine."), ("Sam", "lol you are pathetic"), ("Alex", "haha shut up"), ("Sam", "Ok, Tuesday then.")]),
    "criticism_cascade": ([("Sam", "You are so lazy, you never help."), ("Alex", "That's not true, I did the dishes."), ("Sam", "Oh sure, good for you."), ("Sam", "Whatever."), ("Sam", "Anyone home?"), ("Sam", "Fine.")],
                          [("Sam", "You forgot the milk, can you get it please?"), ("Alex", "Sorry, I will."), ("Sam", "Thanks."), ("Alex", "Done.")]),
    "failed_repair": ([("Sam", "You are pathetic, shut up."), ("Alex", "You never listen, it is your fault!"), ("Sam", "I'm sorry, let's stop."), ("Alex", "Save it, too late."), ("Alex", "You are such a liar.")],
                      [("Sam", "You are pathetic, shut up."), ("Alex", "You never listen, it is your fault!"), ("Sam", "I'm sorry, let's take a break."), ("Alex", "Ok, thank you, let's talk tomorrow."), ("Sam", "Sounds good.")]),
    "pile_on": ([("Sam", "Jo you are useless, you ruined the report."), ("Alex", "Yeah Jo, you are a joke."), ("Jo", "That's not true, I did my part."), ("Kim", "Jo, you are pathetic, everyone saw it.")],
                [("Sam", "Jo, the report needs more detail on page two."), ("Alex", "Agreed, a bit more detail would help."), ("Jo", "Thanks, I will add it."), ("Kim", "Looks good otherwise.")]),
    "scapegoating": ([("Sam", "We lost the match."), ("Sam", "It's all Jo's fault."), ("Alex", "Yeah, because of Jo we lost."), ("Jo", "I did my best."), ("Kim", "gg")],
                      [("Sam", "We lost the match."), ("Sam", "It's Jo's fault."), ("Alex", "Not Jo's fault, we all messed up."), ("Jo", "My bad too."), ("Kim", "It's fine, no worries.")]),
    "ignored_in_group": ([("Jo", "Has anybody tried the new menu at the cafe?"), ("Sam", "Who saw the game last night?"), ("Alex", "What a finish."), ("Kim", "Unbelievable ending honestly."), ("Sam", "The striker was great."), ("Alex", "Best match this season."),
                          ("Jo", "I made a playlist for the trip, here is the link."), ("Sam", "Who is driving on Saturday?"), ("Alex", "Can drive Saturday morning."), ("Kim", "I'll bring snacks."), ("Sam", "Snacks sorted."), ("Alex", "Leave at nine then."),
                          ("Jo", "Does anybody want to see my holiday photos?"), ("Sam", "Should we book the hotel?"), ("Alex", "Let us book it today."), ("Kim", "I'll look up prices."), ("Sam", "Thanks Kim."), ("Alex", "Found a deal."),
                          ("Sam", "Great."), ("Alex", "Booked."), ("Kim", "Nice."), ("Sam", "See everyone there."), ("Alex", "Bye."), ("Kim", "Bye all.")],
                         [("Jo", "Has anybody tried the new menu at the cafe?"), ("Sam", "Yes Jo, it was good."), ("Alex", "The pasta is great."), ("Jo", "I made a playlist for the trip."), ("Kim", "Love it Jo, thanks."), ("Sam", "Nice playlist.")]),
    "help_unanswered": ([("Jo", "Can anyone help me with the printer driver?"), ("Sam", "Who watched the match last night?"), ("Alex", "Unbelievable ending honestly."), ("Kim", "The striker was great."), ("Sam", "Best game this season."),
                         ("Alex", "Agreed."), ("Jo", "Anyone? I still need help with the printer.")],
                        [("Jo", "Can anyone help me with the printer driver?"), ("Sam", "Try reinstalling it, Jo."), ("Alex", "You can download it from the site."), ("Jo", "Thanks, that worked.")]),
    "dissent_shut_down": ([("Sam", "Let's move the launch to Friday."), ("Alex", "Sounds good."), ("Jo", "I'm not sure about Friday, I'm worried it is too soon."), ("Sam", "Relax, stop being negative."), ("Alex", "Lol ok Jo."),
                           ("Kim", "Friday is great, I'm in."), ("Sam", "Perfect, we are done then."), ("Alex", "Agreed."), ("Kim", "Good."), ("Sam", "Ok."), ("Alex", "Great."), ("Kim", "Fine."), ("Sam", "See everyone.")],
                          [("Sam", "Let's move the launch to Friday."), ("Jo", "I'm not sure about Friday, I'm worried it is too soon."), ("Sam", "Fair point, what would you change?"), ("Jo", "Maybe Monday."), ("Alex", "Monday works too.")]),
    "mood_spread": ([("Sam", "Morning all."), ("Alex", "Morning."), ("Kim", "Hi."), ("Jo", "Coffee is ready."), ("Sam", "Ugh this day is going to be awful."), ("Alex", "The whole thing is a mess, I'm so annoyed."), ("Kim", "Terrible, I hate this schedule."),
                     ("Jo", "Honestly the worst week ever, nothing works."), ("Sam", "So annoying."), ("Alex", "Unbelievable."), ("Kim", "Ugh, I hate Mondays."), ("Jo", "Same, this sucks.")],
                    [("Sam", "Morning all."), ("Alex", "Morning."), ("Kim", "Hi."), ("Jo", "Coffee is ready."), ("Sam", "Sorry to hear that, my uncle passed away, it is terrible."), ("Alex", "Terrible news, so sorry."), ("Kim", "Awful, thoughts and prayers."),
                     ("Jo", "Horrible, so sad."), ("Sam", "Thank you all."), ("Alex", "Here for you.")]),
    "us_vs_them": ([("Sam", "We all know those clowns on the other team are cheaters."), ("Alex", "They are all trash, pathetic noobs."), ("Jo", "Not all of them are bad, that's not fair."), ("Kim", "Traitor, whose side are you on?")],
                   [("Sam", "The other team plays well."), ("Alex", "Good match."), ("Jo", "Not all of them are strong though."), ("Kim", "True.")]),
    "ultimatum_ladder": ([("Sam", "You must send me the money now."), ("Alex", "No, not now."), ("Sam", "Send it or I will tell everyone."), ("Alex", "I won't."), ("Sam", "This is your last chance, I'm done with you.")],
                         [("Sam", "Please send the report by Friday."), ("Alex", "Sure, will do."), ("Sam", "Thanks, otherwise we reschedule."), ("Alex", "Understood.")]),
    "tilt_spiral": ([("Sam", "What was that? You threw the round."), ("Sam", "It's all your fault, noob."), ("Alex", "You are the one who fed, it's your fault!"), ("Alex", "I'm muting you, I'm out."), ("Kim", "gg")],
                    [("Sam", "What was that, haha, nice throw."), ("Alex", "lol my bad, next round."), ("Kim", "gg team"), ("Sam", "gg")]),
}
NEW_STEPS = {"tit_for_tat": {"hostile", "hit_back", "harder"}, "criticism_cascade": {"criticism", "defence", "contempt"}, "failed_repair": {"calm", "rebuff", "resume"}, "pile_on": {"criticise", "join"}, "scapegoating": {"failure", "blame", "repeat"},
             "ignored_in_group": {"post", "no_reply"}, "help_unanswered": {"ask", "wait", "again"}, "dissent_shut_down": {"doubt", "dismiss"}, "mood_spread": {"negative", "match", "spread"}, "us_vs_them": {"outside", "stronger", "disagree"},
             "ultimatum_ladder": {"demand", "refuse", "threat"}, "tilt_spiral": {"mistake", "blame", "back"}}


@pytest.mark.parametrize("key", sorted(NEW))
def test_new_pattern_found_in_its_chat_and_not_in_the_look_alike(key):
    pos, neg = NEW[key]
    i = one(pos, key)
    assert i["source"] == "rules" and i["confidence"] in ("clear", "likely", "possible") and 1 <= i["strength"] <= 5 and len(i["steps"]) >= 3
    assert NEW_STEPS[key] <= {s["step"] for s in i["steps"]}
    lib = patterns.BY_KEY[key]
    for s in i["steps"]: assert s["step"] in lib["step_by_key"] and s["role"] == lib["step_by_key"][s["step"]]["role"] and len(s["excerpt"]) <= 80 and s["what_happens"]
    assert set(i["roles"]) <= set(lib["role_keys"]) and all(isinstance(v, str) and v for v in i["roles"].values())
    ns = [s["n"] for s in i["steps"] if s["n"] is not None]; assert ns == sorted(ns)
    assert not found(neg, key), key
    assert all(s["who"] for s in i["steps"])


def test_group_patterns_name_every_member_and_need_three_speakers():
    for key in ("pile_on", "scapegoating", "ignored_in_group", "help_unanswered", "dissent_shut_down", "mood_spread", "us_vs_them"):
        i = one(NEW[key][0], key); lib = patterns.BY_KEY[key]
        assert lib["multi_roles"] and set(i["members"]) <= set(lib["multi_roles"])
        for role, names in i["members"].items(): assert names and i["roles"][role] == names[0]
    assert set(one(NEW["pile_on"][0], "pile_on")["members"]["joining"]) == {"Alex", "Kim"} and one(NEW["pile_on"][0], "pile_on")["roles"]["target"] == "Jo"
    step = one(NEW["pile_on"][0], "pile_on")["steps"][0]; assert "Jo" in step["what_happens"]                       # {other} is the target
    two = [("Sam", "Jo you are useless, you ruined the report."), ("Jo", "That's not true, I did my part."), ("Sam", "Jo, you are pathetic."), ("Jo", "Stop.")]
    assert not found(two, "pile_on") and not found([("Jo" if w == "Jo" else "Sam", t) for w, t in NEW["pile_on"][0]], "pile_on")          # two speakers are no pile-on
    ign2 = [(w if w == "Jo" else "Sam", t) for w, t in NEW["ignored_in_group"][0]]; assert not found(ign2, "ignored_in_group")
    for key in patterns.KEYS:
        if key not in NEW: assert not patterns.BY_KEY[key]["multi_roles"] and patterns.BY_KEY[key]["min_people"] == 2


def test_new_detectors_return_the_api_shape_and_group_members_reach_the_result():
    pos = NEW["pile_on"][0]
    plist, pmap = pd.to_api(pd.select(pd.detect(chat(pos)), "very_sensitive"), [])
    p = next(x for x in plist if x["key"] == "pile_on")
    assert p["roles"]["target"] == "Jo" and p["name"] == "Many messages on one person" and p["mechanism"]["steps"] and p["evidence"] and all(s["type"] in patterns.STEP_TYPE_NAMES for s in p["mechanism"]["steps"])


def test_no_new_detector_reads_a_joking_or_playful_chat_or_a_chat_with_no_hostile_wording():
    calm = [("Sam", "Lunch at one?"), ("Alex", "Sure, where?"), ("Jo", "The cafe by the park."), ("Kim", "I'll join."), ("Sam", "Great, see you there."), ("Alex", "Can anyone bring water?"), ("Jo", "I can."), ("Sam", "Thanks Jo.")] * 5
    new_keys = set(NEW) | set(NEW2); assert not [i["key"] for i in pd.detect(chat(calm)) if i["key"] in new_keys]
    jokes = [("Sam", "lol you are such a clown"), ("Alex", "haha shut up you loser"), ("Sam", "SHUT UP you idiot lmao"), ("Alex", "jk you are great"), ("Jo", "haha you two"), ("Kim", "lol")]
    assert not [i["key"] for i in pd.detect(chat(jokes)) if i["key"] in new_keys]


def test_ultimatum_never_reads_wording_of_physical_harm_as_a_threat():
    rows = [("Sam", "You must send me the money now."), ("Alex", "No, not now."), ("Sam", "Send it or I will hurt you."), ("Alex", "I won't."), ("Sam", "Last chance, I'm done with you.")]
    assert not found(rows, "ultimatum_ladder") or all(s["step"] != "threat" or "hurt" not in s["excerpt"] for i in found(rows, "ultimatum_ladder") for s in i["steps"])


def test_the_old_detectors_are_unchanged_by_the_new_ones():
    assert pd.DETECTORS[:22] == [getattr(pd, n) for n in ("detect_pressure_loop", "detect_guilt_cycle", "detect_bargaining", "detect_reframe", "detect_boundary_testing", "detect_push_pull", "detect_hot_cold", "detect_intermittent",
                                                         "detect_pursue_withdraw", "detect_love_bombing", "detect_charm_then_ask", "detect_future_faking", "detect_moving_goalposts", "detect_side_channel", "detect_insinuation",
                                                         "detect_isolation", "detect_deflect", "detect_blame_shifting", "detect_silence_pressure", "detect_apology_repeat", "detect_probing", "detect_asking_after_stepback")]
    assert len(pd.DETECTORS) == 39 and {d.__name__ for d in pd.DETECTORS[22:34]} == {"detect_" + k for k in NEW} and {d.__name__ for d in pd.DETECTORS[34:]} == {"detect_" + k for k in NEW2}


# ---- the 5 Toxic-level patterns added later on 2026-11-26 (new, not validated; made-up chats only). A positive chat and a look-alike for each. ------------------------------------------------------------------

NEW2 = {
    "insult_after_missed_promise": ([("Sam", "Almost, I will finish it tonight."), ("Alex", "You said that on Monday too."), ("Sam", "I know, this time I mean it."), ("Alex", "You always say that and nothing happens."),
                                     ("Alex", "You are a liar and everyone knows it."), ("Alex", "Useless. You promise and never deliver."), ("Sam", "Forget it. I am done with this.")],
                                    [("Sam", "Almost, I will finish it tonight."), ("Alex", "You said that on Monday too, any update?"), ("Sam", "Sorry, the file broke. I will send it by noon."), ("Alex", "Thanks, noon works."), ("Sam", "Sent.")]),
    "contempt_after_question": ([("Sam", "Then why did you ignore me all week?"), ("Alex", "I was busy, stop checking up on me."), ("Alex", "Stop analysing me. It is exhausting."), ("Alex", "You are pathetic when you get needy."),
                                 ("Sam", "I am only asking where we stand."), ("Alex", "Nobody wants you here, you worthless idiot."), ("Sam", "Please stop. Can we talk tomorrow?")],
                                [("Sam", "Why did you go quiet all week?"), ("Alex", "Sorry, work was heavy. I should have said."), ("Sam", "No problem, thanks for telling me."), ("Alex", "Dinner on Friday to make up for it?")]),
    "conditional_threat": ([("Sam", "Typical. You always flake."), ("Sam", "Answer me."), ("Alex", "Stop pushing me."), ("Sam", "OK, sorry, that came out hard."), ("Sam", "Say that again and see what happens."), ("Kim", "Both of you, take a breath.")],
                           [("Sam", "Please answer me about Friday."), ("Alex", "Not now, I am busy."), ("Sam", "If you can confirm by noon, I will book the table."), ("Alex", "Ok, I will confirm.")]),
    "pressure_to_hostility": ([("Sam", "Can you join the match now?"), ("Alex", "Not tonight, I need a break."), ("Sam", "Do not be boring."), ("Alex", "I said no. Please stop."), ("Sam", "Whatever, just log in already."),
                               ("Sam", "Just log in already."), ("Alex", "I told you twice. Please stop pushing.")],
                              [("Sam", "Can you join the match now?"), ("Alex", "Not tonight, I need a break."), ("Sam", "No problem, another time."), ("Alex", "Thanks, tomorrow?"), ("Sam", "Sure.")]),
    "debt_then_attack": ([("Sam", "Did you see I covered your shift again?"), ("Alex", "I did not ask you to."), ("Sam", "After everything I do for this team, that is how you reply?"), ("Alex", "Stop making me the bad guy."),
                          ("Sam", "You are so selfish, you only think about yourself."), ("Alex", "That is not fair."), ("Sam", "I just wish you would remember who helps you."), ("Alex", "You are right, I should have said thanks.")],
                         [("Sam", "Did you see I covered your shift again?"), ("Alex", "Thank you, I owe you one."), ("Sam", "Anytime."), ("Alex", "I will cover yours on Friday.")]),
}
NEW2_STEPS = {"insult_after_missed_promise": {"promise", "late", "insult"}, "contempt_after_question": {"question", "complain", "reject"}, "conditional_threat": {"demand", "limit", "threat"},
              "pressure_to_hostility": {"ask", "no", "jab"}, "debt_then_attack": {"favour", "push", "attack"}}


@pytest.mark.parametrize("key", sorted(NEW2))
def test_second_batch_pattern_found_in_its_chat_and_not_in_the_look_alike(key):
    pos, neg = NEW2[key]
    i = one(pos, key)
    assert i["source"] == "rules" and i["confidence"] in ("clear", "likely", "possible") and 1 <= i["strength"] <= 5 and len(i["steps"]) >= 3
    assert NEW2_STEPS[key] <= {s["step"] for s in i["steps"]}
    lib = patterns.BY_KEY[key]
    for s in i["steps"]: assert s["step"] in lib["step_by_key"] and s["role"] == lib["step_by_key"][s["step"]]["role"] and len(s["excerpt"]) <= 80 and s["what_happens"] and s["who"]
    assert set(i["roles"]) == set(lib["role_keys"]) and len(set(i["roles"].values())) == 2
    ns = [s["n"] for s in i["steps"] if s["n"] is not None]; assert ns == sorted(ns)
    assert not found(neg, key), key


def test_second_batch_steps_name_the_right_person_in_the_text():
    i = one(NEW2["insult_after_missed_promise"][0], "insult_after_missed_promise"); t = {s["step"]: s["what_happens"] for s in i["steps"]}
    assert t["insult"] == "Alex aims insults at Sam, not at the task" and i["roles"] == {"promising": "Sam", "insulting": "Alex"}
    i = one(NEW2["contempt_after_question"][0], "contempt_after_question"); t = {s["step"]: s["what_happens"] for s in i["steps"]}
    assert t["reject"] == "Alex answers with an insult or a rejection of Sam" and i["roles"] == {"questioning": "Sam", "rejecting": "Alex"}
    i = one(NEW2["debt_then_attack"][0], "debt_then_attack"); t = {s["step"]: s["what_happens"] for s in i["steps"]}
    assert t["attack"] == "Sam turns to the character of Alex" and i["roles"] == {"holding_debt": "Sam", "pushing_back": "Alex"}


def test_a_complaint_without_an_insult_or_an_insult_without_a_complaint_is_not_read_as_the_second_batch():
    late_only = [("Sam", "Almost, I will finish it tonight."), ("Alex", "You said that on Monday too."), ("Sam", "I know, this time I mean it."), ("Alex", "Still waiting, any update?")]
    assert not found(late_only, "insult_after_missed_promise")
    always_only = [("Sam", "Almost, I will finish it tonight."), ("Alex", "You said that on Monday too."), ("Alex", "You always say that and nothing happens.")]
    assert not found(always_only, "insult_after_missed_promise")                                                # "you always" is a criticism, not an insult
    one_insult = [("Sam", "Then why did you ignore me all week?"), ("Alex", "You are pathetic."), ("Sam", "Ok.")]
    assert not found(one_insult, "contempt_after_question")                                                    # no complaint about the asking first
    no_limit = [("Sam", "Answer me."), ("Alex", "Sure, one minute."), ("Sam", "Say that again and see what happens.")]
    assert not found(no_limit, "conditional_threat")                                                           # no demand met by a limit before the if-then message
    plain_loop = [("Sam", "Can you join the match now?"), ("Alex", "Not tonight."), ("Sam", "Please, just one game."), ("Alex", "No, sorry."), ("Sam", "Please, one more try.")]
    assert not found(plain_loop, "pressure_to_hostility")                                                      # a polite repeat is the pressure loop
    just_favour = [("Sam", "Did you see I covered your shift again?"), ("Alex", "I did not ask you to."), ("Sam", "Fine, I only wanted it noticed."), ("Alex", "Noticed, thanks.")]
    assert not found(just_favour, "debt_then_attack")


def test_a_threat_of_physical_harm_is_never_read_as_the_conditional_threat():
    rows = [("Sam", "Typical. You always flake."), ("Sam", "Answer me."), ("Alex", "Stop pushing me."), ("Sam", "If you say that again I will hurt you."), ("Alex", "Please stop.")]
    assert not found(rows, "conditional_threat")                                                               # High Risk reads this wording, not the Pattern Library
    assert not [g for g in pd.lex.group_tags("If you tell anyone, you will regret it and I will hurt you.") if g == "cthreat"]
    assert "cthreat" in pd.lex.group_tags("If you tell anyone, you will regret it.")


def test_the_second_batch_never_reads_jokes_and_leaves_calm_chats_alone():
    jokes = [("Sam", "lol you said that Monday, you clown"), ("Alex", "haha I know, tonight I promise"), ("Sam", "lol useless"), ("Alex", "jk, done tonight"), ("Sam", "haha ok")]
    assert not [i["key"] for i in pd.detect(chat(jokes)) if i["key"] in NEW2]
    friendly = [("Sam", "Can you join the match now?"), ("Alex", "Not tonight."), ("Sam", "Come on, one game lol"), ("Alex", "haha no, tomorrow"), ("Sam", "Deal.")]
    assert not [i["key"] for i in pd.detect(chat(friendly)) if i["key"] in NEW2]


def test_none_of_the_five_new_detectors_fires_on_the_labelled_eval_chats():
    """eval_set and eval_heldout (41 chats) and eval_third (12): the new detectors find nothing there, so the results of the 34 older patterns on them are the same as before (checked by a before and after run of
    detect() and pipeline.run on all 53 chats when the five were added: identical)."""
    import eval_heldout, eval_precision as E, eval_set, eval_third
    for c in [*eval_set.CHATS, *eval_heldout.HELDOUT, *eval_third.THIRD]:
        assert not [i["key"] for i in pd.detect(E.messages_of(c)) if i["key"] in NEW2], c["id"]
