"""The Hermit AI reader (hermit_reader): sparse cues, `seen`, the halved retry, failed windows, made-up codes, masking, consent, High Risk's "not read". A fake caller only: no network, no model, made-up text."""
import asyncio, json, re

from ptb_app import callers, hermit_reader as R
from ptb_app.engine import ptb_cues


def prep(lines, flags=None):
    return [{"i": i + 1, "speaker": "x", "label": "P1" if i % 2 == 0 else "P2", "text": t, "hand": False, "pasted": False, "contact": False, "block": False, **(flags or {}).get(i + 1, {})} for i, t in enumerate(lines)]


CUE = ptb_cues.cue_ids()[0]


def kind_of(system):
    if "check ONE claim" in system or "You check one claim" in system: return "confirm"
    if "cue ids" in system: return "cues"
    if "signs of escalation" in system: return "escalation"
    if "open toxic wording" in system: return "toxic"
    if "calming behaviour" in system: return "dem"
    if "violent_threat" in system: return "hate"
    return "coercion"


class Fake:
    """Answers each layer from a function(call number, user text) -> dict | str | Exception. Records every user and system text."""
    def __init__(self, **answers):
        self.answers = answers; self.n: dict[str, int] = {}; self.seen_text: list[str] = []; self.log: list[tuple[str, str]] = []

    async def __call__(self, system, user, model, schema):
        k = kind_of(system); self.n[k] = self.n.get(k, 0) + 1; self.seen_text += [system, user]; self.log.append((k, user))
        a = self.answers.get(k, lambda c, u: self.calm(k, u))
        r = a(self.n[k], user) if callable(a) else a
        if isinstance(r, BaseException): raise r
        return (r if isinstance(r, str) else json.dumps(r)), {"done_reason": "stop"}

    @staticmethod
    def calm(k, user):
        if k == "cues": return {"seen": max(int(x) for x in re.findall(r"^>>(\d+)\.", user, re.M)), "r": []}
        if k == "confirm": return {"answer": "no"}
        nums = [int(x) for x in re.findall(r"^\[(\d+)\]", user, re.M)]; lo, hi = [int(x) for x in re.search(r"from \[(\d+)\] to \[(\d+)\]", user).groups()]
        last = max(n for n in nums if lo <= n <= hi)
        if k == "toxic": return {"seen": last, "r": [{"n": n, "t": []} for n in nums if lo <= n <= hi]}
        if k == "dem": return {"seen": last, "r": [{"n": n, "d": []} for n in nums if lo <= n <= hi]}
        return {"seen": last, "r": [{"n": n, "e": []} for n in nums if lo <= n <= hi]} if k == "escalation" else {"seen": last, "items": []}


def run(msgs, fake, **kw):
    kw.setdefault("model", "m"); kw.setdefault("engine", "ollama"); return asyncio.run(R.read_chat(msgs, caller=fake, **kw))


def last_marked(user): return max(int(x) for x in re.findall(r"^>>(\d+)\.", user, re.M))


def test_a_calm_chat_is_read_to_the_end_by_all_layers():
    r = run(prep(["hello", "hi", "how are you", "fine"]), Fake())
    for layer in R.LAYERS: assert set(r.status[layer].values()) == {"ok"}
    assert r.high_risk_complete and r.notice is None and r.cues == {} and r.escalation == () and r.not_read == {"cues": (), "escalation": (), "toxic": (), "dem": (), "high_risk": ()}


def test_a_cue_is_kept_on_the_right_message_and_the_numbers_are_the_chats():
    def cues(c, u): return {"seen": last_marked(u), "r": [{"n": 2, "c": [{"id": CUE, "k": 2, "p": 3}]}]}
    r = run(prep(["a", "b", "c"]), Fake(cues=cues))
    assert list(r.cues) == [2] and r.cues[2][0].cue == CUE and r.cues[2][0].k == 2 and r.status["cues"] == {1: "ok", 2: "ok", 3: "ok"}


def test_a_message_above_seen_is_missing_and_never_clean_after_the_retry():
    f = Fake(cues=lambda c, u: {"seen": 0, "r": []})
    r = run(prep(["a", "b", "c", "d"]), f)
    assert set(r.status["cues"].values()) == {"missing"} and f.n["cues"] == 3 and r.coverage["cues"]["retries"] == 1           # one call, then the unread halves, once
    assert r.not_read["cues"] == (1, 2, 3, 4) and r.cues == {}


def test_an_unusable_window_is_retried_with_its_unread_messages_in_halves_and_then_counts():
    def cues(c, u):
        if c == 1: return "this is not json"
        return {"seen": last_marked(u), "r": []}
    f = Fake(cues=cues); r = run(prep(["a", "b", "c", "d"]), f)
    assert f.n["cues"] == 3 and set(r.status["cues"].values()) == {"ok"}
    assert [len(re.findall(r"^>>", u, re.M)) for k, u in f.log if k == "cues"] == [4, 2, 2]                   # the whole window, then two halves


def test_a_partly_read_window_asks_again_only_for_what_was_not_read():
    def cues(c, u): return {"seen": 2, "r": []} if c == 1 else {"seen": last_marked(u), "r": []}
    f = Fake(cues=cues); r = run(prep(["a", "b", "c", "d"]), f)
    assert set(r.status["cues"].values()) == {"ok"} and f.n["cues"] == 3
    marked = [re.findall(r"^>>\d+\. [A-Z]: (.*)$", u, re.M) for k, u in f.log if k == "cues"]
    assert marked[1] == ["c"] and marked[2] == ["d"]


def test_a_call_that_fails_outright_is_not_retried_and_the_other_windows_go_on():
    msgs = prep([f"line {i}" for i in range(30)])           # three windows of the cue reader (14, 14, 2)
    def cues(c, u): return callers.LlmError("claude_cli_error") if c == 1 else {"seen": last_marked(u), "r": []}
    f = Fake(cues=cues); r = run(msgs, f)
    assert f.n["cues"] == 3 and [r.status["cues"][n] for n in (1, 14, 15, 30)] == ["missing", "missing", "ok", "ok"]
    assert r.high_risk_complete and r.status["escalation"][1] == "ok"                        # the other layers are not touched


def test_a_fatal_fault_stops_the_calls_and_the_rest_is_unavailable():
    msgs = prep([f"line {i}" for i in range(70)])           # three escalation windows of 30
    f = Fake(escalation=lambda c, u: callers.LlmError("claude_cli_login")); r = run(msgs, f)
    assert f.n["escalation"] == 1 and set(r.status["escalation"].values()) <= {"missing", "unavailable"} and "unavailable" in r.status["escalation"].values()
    assert r.coverage["escalation"]["reasons"] == {"claude_cli_login": 1} and set(r.status["cues"].values()) == {"ok"}


def test_garbage_and_crashing_callers_never_raise():
    class Boom:
        async def __call__(self, *a): raise RuntimeError("boom")
    r = run(prep(["a", "b"]), Boom())
    assert all(set(r.status[l].values()) <= {"missing", "unavailable"} for l in R.LAYERS) and not r.high_risk_complete and r.notice
    r = run(prep(["a", "b"]), Fake(cues="[1,2", escalation="{}", coercion=7, hate="null"))
    assert "ok" not in r.status["cues"].values() and "ok" not in r.status["high_risk"].values()
    assert asyncio.run(R.read_chat(None, model="m", engine="ollama", caller=Fake())).messages == 0
    assert asyncio.run(R.read_chat([{"no": "i"}], model="m", engine="ollama", caller=Fake())).messages in (0, 1)


def test_a_made_up_code_is_dropped_in_every_layer():
    cues = lambda c, u: {"seen": last_marked(u), "r": [{"n": 1, "c": [{"id": "ZZZ-99", "k": 2, "p": 3}, {"id": CUE, "k": 1, "p": 1}]}]}
    esc = lambda c, u: {"seen": 2, "r": [{"n": 1, "e": [{"c": "ESC-99", "i": 2, "s": "endorsed"}, {"c": "ESC-02", "i": 2, "s": "endorsed"}]}, {"n": 2, "e": []}]}
    hate = lambda c, u: {"seen": 2, "items": [{"n": 1, "act": "made_up_act", "stance": "endorsed", "quote": "you are a worm"}]}
    r = run(prep(["you are a worm", "ok"]), Fake(cues=cues, escalation=esc, hate=hate))
    assert [h.cue for h in r.cues[1]] == [CUE] and r.coverage["cues"]["unknown_ids"] == 1
    assert [c["codes"] for c in r.escalation] == [["ESC-02"]] and r.coverage["escalation"]["unknown_codes"] == 1
    assert r.hate_facts == () and r.status["high_risk"] == {1: "ok", 2: "ok"}


def test_a_message_the_ai_gave_no_entry_is_not_read_never_calm():
    def esc(c, u):                                          # entries for 1 to 3 of 4; the fourth is left out every time
        return {"seen": 4, "r": [{"n": n, "e": []} for n in (1, 2, 3)]}
    f = Fake(escalation=esc); r = run(prep(["a", "b", "c", "d"]), f)
    assert r.status["escalation"] == {1: "ok", 2: "ok", 3: "ok", 4: "unparsable"} and r.not_read["escalation"] == (4,)
    assert f.n["escalation"] == 2                          # the whole window, then the one unread message once


def test_the_escalation_layer_keeps_a_valid_proposal_for_the_core_to_check():
    esc = lambda c, u: {"seen": 2, "r": [{"n": 1, "e": []}, {"n": 2, "e": [{"c": "ESC-02", "i": 2, "to": "P1", "s": "endorsed"}]}]}
    r = run(prep(["a", "you are clueless"]), Fake(escalation=esc))
    assert len(r.escalation) == 1 and r.escalation[0]["n"] == 2 and r.escalation[0]["target"] == "P1" and r.escalation[0]["source"] == "ai"


def test_high_risk_acts_need_the_words_to_be_in_the_message_and_hate_gets_a_second_look():
    hate = lambda c, u: {"seen": 2, "items": [{"n": 2, "act": "dehumanisation", "characteristic": "race_origin", "target": None, "stance": "endorsed", "quote": "they are vermin"},
                                              {"n": 1, "act": "violent_threat", "stance": "endorsed", "quote": "words that are not there"}]}
    f = Fake(hate=hate, confirm=lambda c, u: {"answer": "yes"}); r = run(prep(["fine", "they are vermin"]), f)
    assert [x["n"] for x in r.hate_facts] == [2] and r.hate_confirmed == frozenset({(2, "dehumanisation")}) and f.n["confirm"] == 1
    r = run(prep(["fine", "they are vermin"]), Fake(hate=hate))
    assert r.hate_confirmed == frozenset() and len(r.hate_facts) == 1


def test_high_risk_says_it_did_not_read_when_a_call_failed():
    f = Fake(coercion=lambda c, u: callers.LlmError("claude_cli_timeout"))
    r = run(prep(["a", "b", "c"]), f)
    assert not r.high_risk_complete and r.not_read["high_risk"] == (1, 2, 3) and r.notice == "High Risk could not read 3 of 3 messages. Nobody has checked them, so do not take silence as safe."
    assert set(r.status["cues"].values()) == {"ok"} and r.coverage["high_risk"]["reasons"]


def test_a_missing_seen_in_a_high_risk_answer_is_not_read():
    f = Fake(coercion=lambda c, u: {"items": []}); r = run(prep(["a", "b"]), f)
    assert r.status["high_risk"] == {1: "unparsable", 2: "unparsable"} and f.n["coercion"] == 3 and not r.high_risk_complete


def test_everything_is_read_pasted_blocks_contact_lines_and_list_blocks_too():
    f = Fake(); r = run(prep(["a", "write to x@y.zz", "pasted threat text", "list item", "b"], {2: {"contact": True}, 3: {"pasted": True}, 4: {"block": True}}), f)
    for layer in R.LAYERS: assert set(r.status[layer].values()) == {"ok"}
    assert r.high_risk_complete and any("pasted threat text" in u and "[pasted text]" not in u for k, u in f.log if k == "coercion")


def test_a_hand_off_message_is_read_like_any_other_no_screen_needed():
    f = Fake(); r = run(prep(["a", "secret words here", "b"], {2: {"hand": True}}), f)
    assert all("secret words here" in u for k, u in f.log if k in ("cues", "escalation", "coercion", "hate")) and "[message withheld]" not in " ".join(u for _, u in f.log)
    assert set(r.status["high_risk"].values()) == {"ok"}


def test_contact_details_are_masked_before_the_caller_sees_a_prompt():
    f = Fake(); run(prep(["write to bob@example.com", "call +44 20 7946 0958 or see https://example.com/x"]), f)
    joined = "\n".join(f.seen_text)
    assert "bob@example.com" not in joined and "https://example.com/x" not in joined and "7946 0958" not in joined and f.log


def test_names_are_hidden_when_the_caller_hides_them():
    f = Fake(); f.incognito = lambda t: t.replace("Gregor", "Person X"); run(prep(["Gregor said no", "ok"]), f)
    assert "Gregor" not in "\n".join(f.seen_text) and "Person X" in "\n".join(f.seen_text)


def test_the_claude_login_is_refused_without_the_tick_and_nothing_is_sent():
    f = Fake(); r = run(prep(["a", "b"]), f, engine="claude_cli", consent=False)
    assert f.log == [] and r.info["refused"] == "consent_required" and not r.high_risk_complete and set(r.status["cues"].values()) == {"unavailable"}
    f = Fake(); r = run(prep(["a", "b"]), f, engine="claude_cli", consent=True)
    assert f.log and r.info["refused"] is None and r.high_risk_complete


def test_a_cloud_engine_needs_the_tick_an_unknown_engine_is_refused_and_the_default_is_the_claude_login():
    f = Fake(); r = run(prep(["a"]), f, engine="gemini", consent=True)
    assert f.log == [] and r.info["refused"] == "engine_not_allowed" and R.DEFAULT_ENGINE == "claude_cli" and R.consent_problem("ollama", False) is None
    for key in ("claude_cli", "codex_cli", "anthropic", "openai"):
        assert R.consent_problem(key, False) == "consent_required" and R.consent_problem(key, True) is None


def test_a_layer_can_be_asked_for_alone():
    f = Fake(); r = run(prep(["a", "b"]), f, layers=("cues",))
    assert set(r.status) == {"cues"} and set(k for k, _ in f.log) == {"cues"} and r.notice is None and not r.high_risk_complete


def test_the_result_holds_no_message_text_when_nothing_was_found():
    r = run(prep(["my very private sentence", "another private sentence"]), Fake())
    assert "private" not in repr(r)


def test_prompt_sizes_are_measured_and_one_merged_prompt_is_far_bigger_than_any_single_call():
    s = R.prompt_sizes()
    assert s["cues"]["system"] > 8000 and s["cues_tuned"]["system"] < 3000 and s["merged"]["system"] > 2 * max(s[k]["system"] for k in ("escalation", "coercion", "hate"))
    assert all(s[k]["tokens"] < 5000 for k in ("cues", "escalation", "coercion", "hate")) and s["merged"]["tokens"] > 5000


def test_the_cue_layer_can_be_handed_to_the_pipeline_by_message_index_and_a_missed_message_is_not_read():
    def cues(c, u): return {"seen": last_marked(u), "r": [{"n": 2, "c": [{"id": CUE, "k": 3, "p": 4}]}]}
    msgs = prep(["a", "b", "c"]); r = run(msgs, Fake(cues=cues)); hits, ok = R.reading_parts(r, msgs)
    assert ok == {0, 1, 2} and list(hits) == [1] and hits[1][0].cue == CUE
    r = run(msgs, Fake(cues=lambda c, u: callers.LlmError("claude_cli_error")))
    assert R.reading_parts(r, msgs) == ({}, set())


def test_the_toxic_layer_keeps_only_real_entries_the_author_means_and_says_what_it_did_not_read():
    tox = lambda c, u: {"seen": 3, "r": [{"n": 1, "t": [{"c": "TX-A01", "s": "endorsed"}, {"c": "TX-Z99", "s": "endorsed"}, {"c": "TX-A02", "s": "quoted"}]}, {"n": 2, "t": []}, {"n": 3, "t": [{"c": "TX-A03", "s": "endorsed"}]}]}
    r = run(prep(["you clown", "ok", "SHOUT"]), Fake(toxic=tox))
    assert [c["entry"] for c in r.toxic] == ["TX-A01"] and set(r.status["toxic"].values()) == {"ok"}              # a made-up id, a quote and an entry no model reads (TX-A03) are dropped
    r = run(prep(["a", "b"]), Fake(toxic=lambda c, u: callers.LlmError("claude_cli_timeout")))
    assert r.not_read["toxic"] == (1, 2) and set(r.status["cues"].values()) == {"ok"}


def test_tem_is_fed_from_the_ai_high_risk_wins_and_a_stop_request_is_taken_from_the_escalation_layer():
    from ptb_app import hermit_tem
    msgs = prep(["you are a clown", "please stop", "I will hurt you", "ok"])
    tox = lambda c, u: {"seen": 4, "r": [{"n": 1, "t": [{"c": "TX-A01", "s": "endorsed"}]}, {"n": 2, "t": []}, {"n": 3, "t": [{"c": "TX-A04", "s": "endorsed"}]}, {"n": 4, "t": []}]}
    esc = lambda c, u: {"seen": 4, "r": [{"n": 1, "e": []}, {"n": 2, "e": [{"c": "BND", "i": 0, "s": "endorsed"}]}, {"n": 3, "e": []}, {"n": 4, "e": []}]}
    co = lambda c, u: {"seen": 4, "items": [{"n": 3, "act": "harm_threat", "target": "P1", "stance": "endorsed", "quote": "I will hurt you"}]}
    res = run(msgs, Fake(toxic=tox, escalation=esc, coercion=co)); out = hermit_tem.read(res, msgs, "m")
    assert out["tem"] is not None and out["complete"] and out["toxic"]["dropped"] == 0                   # the Toxic match on message 3 stays: a message can be both Toxic and High Risk (owner decision, 2026-11-25)
    assert [x["messages"] for x in out["toxic"]["matches"]] == [[1], [3]]
    assert hermit_tem.read(run(msgs, Fake(toxic=lambda c, u: callers.LlmError("claude_cli_timeout"))), msgs, "m")["complete"] is False
    assert hermit_tem.read(None, msgs, "m") == {"tem": None, "toxic": {"matches": [], "promoted": [], "dropped": 0}, "high_risk_matches": 0, "complete": False}


def test_merging_into_the_safety_list_adds_the_ai_matches_and_keeps_the_word_rule_ones_and_a_copy_is_returned():
    from ptb_app import hermit_tem
    word = {"matches": [{"id": "S001", "valence": "risk", "incident": "x"}], "held": [], "messages": {}, "toxic": {"matches": [], "summary": {}}, "summary": {"matches": 1}, "limits": [], "tem": {"v": "words"}}
    hr = {"matches": [{"id": "A001", "valence": "risk", "incident": "A-1", "messages": [1]}, {"id": "S001", "valence": "risk"}], "held": [{"match": "A001", "n": 1}], "messages": {"1": {"quote": "q"}}, "not_read": [2], "notice": "N"}
    out = hermit_tem.merge_into_safety(word, hr, {"tem": {"v": "ai"}, "toxic": {"matches": [{"id": "T001"}]}})
    assert [m["id"] for m in out["matches"]] == ["S001", "A001"] and out["held"] == [{"match": "A001", "n": 1}] and out["tem"] == {"v": "ai"} and out["tem_words"] == {"v": "words"} and out["toxic"]["matches"] == [{"id": "T001"}]
    assert out["hermit_not_read"] == [2] and "N" in out["limits"] and len(word["matches"]) == 1 and hermit_tem.merge_into_safety(None, hr, {}) is None


def test_the_dem_layer_keeps_only_real_rungs_the_author_means_aimed_at_a_real_label():
    dm = lambda c, u: {"seen": 3, "r": [{"n": 1, "d": [{"c": "R2", "to": "P2", "s": "endorsed"}, {"c": "R9", "s": "endorsed"}, {"c": "R3", "to": "P2", "s": "humour"}]}, {"n": 2, "d": [{"c": "R4", "to": "Nobody", "s": "endorsed"}]}, {"n": 3, "d": []}]}
    r = run(prep(["that sounds hard", "let us pause", "ok"]), Fake(dem=dm))
    assert [(c["n"], c["rung"], c["to"]) for c in r.dem] == [(1, "R2", "P2"), (2, "R4", None)] and set(r.status["dem"].values()) == {"ok"}
    r = run(prep(["a", "b"]), Fake(dem=lambda c, u: callers.LlmError("claude_cli_timeout")))
    assert r.not_read["dem"] == (1, 2) and set(r.status["cues"].values()) == {"ok"}


def test_a_busy_service_is_waited_for_and_asked_again_twice_then_the_call_fails_like_any_other():
    waits = []
    async def nap(s): waits.append(s)
    old = R.SLEEP; R.SLEEP = nap
    try:
        f = Fake(cues=lambda c, u: callers.LlmError("claude_cli_slow") if c <= 2 else {"seen": last_marked(u), "r": []})
        r = run(prep(["a", "b"]), f)
        assert set(r.status["cues"].values()) == {"ok"} and f.n["cues"] == 3 and waits == [2.0, 6.0] and r.coverage["cues"]["calls"] == 3
        waits.clear(); f = Fake(cues=lambda c, u: callers.LlmError("claude_cli_slow")); r = run(prep(["a", "b"]), f)
        assert f.n["cues"] == 3 and set(r.status["cues"].values()) == {"missing"} and waits == [2.0, 6.0]            # three asks, no more
        waits.clear(); f = Fake(cues=lambda c, u: callers.LlmError("claude_cli_error")); run(prep(["a"]), f); assert f.n["cues"] == 1 and waits == []             # any other error: not asked again
    finally: R.SLEEP = old


def test_teacher_capture_is_off_by_default_and_keeps_only_masked_text_when_asked():
    msgs = prep(["write to bob@example.com", "Gregor said no"])
    f = Fake(); f.incognito = lambda t: t.replace("Gregor", "Person X"); run(msgs, f)           # no list given: nothing is kept anywhere
    keep: list = []; g = Fake(); g.incognito = f.incognito; run(msgs, g, teacher=keep)
    assert keep and {k["layer"] for k in keep} <= set(R.LAYERS) | {"confirm"}
    joined = " ".join(k["user"] + k["system"] for k in keep)
    assert "bob@example.com" not in joined and "Gregor" not in joined and "Person X" in joined
    assert all(isinstance(k["answer"], str) and k["answer"] for k in keep)


def test_a_failed_call_is_not_captured():
    keep: list = []; run(prep(["a", "b"]), Fake(cues=callers.LlmError("anthropic_overloaded"), toxic=callers.LlmError("ollama_unreachable")), teacher=keep)
    assert all(k["layer"] not in ("cues", "toxic") for k in keep)


def test_teacher_examples_are_written_privately_to_one_local_file(tmp_path):
    keep: list = []; run(prep(["write to bob@example.com", "fine"]), Fake(), teacher=keep)
    out = R.write_teacher(keep, tmp_path / "teach")
    import os, stat
    p = tmp_path / "teach" / out["file"]; lines = p.read_text().splitlines()
    assert out["count"] == len(keep) == len(lines) and stat.S_IMODE(os.stat(p).st_mode) == 0o600 and stat.S_IMODE(os.stat(p.parent).st_mode) == 0o700
    assert "bob@example.com" not in p.read_text() and json.loads(lines[0]).keys() == {"layer", "system", "user", "answer"}


def test_live_listening_reads_only_the_newest_lines_and_shows_the_earlier_ones_as_context():
    lines = [f"line number {k}" for k in range(1, 21)]
    f = Fake(); r = run(prep(lines), f, live_last=5)
    for layer in ("cues", "escalation", "toxic", "dem"): assert {i for i, s in r.status[layer].items() if s == "ok"} == {16, 17, 18, 19, 20}, layer
    esc = [u for k, u in f.log if k == "escalation"]
    assert len(esc) == 1 and "[10] P2: line number 10" in esc[0] and "[1] P1" not in esc[0] and "[20] P2: line number 20" in esc[0]
    cue = [u for k, u in f.log if k == "cues"]
    assert len(cue) == 1 and "line number 1" in cue[0]
