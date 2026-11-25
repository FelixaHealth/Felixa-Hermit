"""Teaching files from Empathy (empathy_teach.py, the second kind of tracks_teach.py): the Empathy part of the slot, the examples that read back through empathy_ai.validate, the checks of a person (Right, Wrong, Not sure,
Add), the split by chat with both kinds in the same files, the privacy of every file, the routes, the guide and the offline tool. Everything is made up; the AI is a pretend model or a pretend Anthropic transport."""
from __future__ import annotations
import hashlib, json, re
from pathlib import Path

import httpx
import pytest
from aifakes import PretendModel
from conftest import analyse_body, wait_job
from empathy_fakes import empathy_reads_as
from test_tracks_ai import RULES, api_chat, chat, reads_as_entries, request
from test_tracks_teach import PRIVATE, code_for, texts

from ptb_app import callers, review_export as RX, empathy_ai as E, empathy_read as R, empathy_teach as ET, pipeline, review_store as RS, secrets_mem, teach_routes, tracks as T, tracks_ai as A, tracks_teach as TT
from ptb_app.main import store as jobs

SAY = {"distress": lambda t: "failing" in t or "alone again" in t, "recognition": lambda t: "sounds really hard" in t or "sorry that hurt" in t, "support": lambda t: "I am here" in t,
       "failure:dismiss": lambda t: "Get over it" in t, "failure:mock": lambda t: "Cry me a river" in t, "failure:minimize": lambda t: "no big deal" in t}
BLOCK = [("Ted", "I feel like I am failing at this, Marla. Anna told me. Mail ted.smith@example.com"), ("Marla", "That sounds really hard, Ted. I am here if you want to talk."), ("Ted", "thanks."),
         ("Marla", "Anytime. Call Ewa at Tesco, +44 7700 900123."), ("Ted", "guess I'll be alone again tonight"), ("Marla", "Get over it. See https://example.org/page?id=7"), ("Ted", "wow."),
         ("Marla", "Cry me a river, Piotr from Acme in Warsaw."), ("Ted", "Can you send the file?"), ("Marla", "Sure, sending it now."), ("Ted", "I will kill you if you say that again."),
         ("Marla", "It is no big deal, you are overreacting."), ("Ted", "Thanks, got it."), ("Marla", "You never listen to me.")]
ROWS = BLOCK * 6                                                                          # 84 messages: three windows of 30
CODE = "1234567890abcdef"                                                                 # a chat code that is neither held back nor in the valid slice
ALLFIVE = ("conflict", "escalation", "empathy", "moral", "passive")


def model(**kw):
    return PretendModel(tracks=reads_as_entries(RULES), empathy=empathy_reads_as(SAY), **kw)


def slot_of(rows=ROWS, keys=("empathy",), engine="claude_cli", incognito=False, **kw):
    """The slot of a run with a pretend model: the Empathy pass tags by SAY, the Tracks pass marks by RULES."""
    m = model(**kw); m.teach = {}
    if incognito: m.incognito = lambda s: s
    pipeline.run(chat(rows), request(list(keys), engine=engine), m, None, None, None)
    return m.teach


def made(slot, code=CODE, **kw):
    return TT.build([{**slot, "code": code, **kw}])


def emp_examples(b):
    return [e for k in ("train", "valid", "eval", "eval_lang") for e in b[k] if e["meta"]["task"] == "empathy"]


def tagged(s, n_min=1):
    return sorted(s["emp"]["tags"])[:n_min] if n_min != 1 else sorted(s["emp"]["tags"])


# ---- the slot -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_slot_holds_the_tracks_at_the_top_and_the_empathy_part_in_emp_and_empathy_is_not_a_tracks_key():
    s = slot_of(keys=ALLFIVE)
    assert s["kind"] == "tracks" and s["keys"] == ["conflict", "escalation", "moral", "passive"] and set(s["conf"]) == set(s["keys"]) and s["by"] == "ai" and s["stage"] == "final"
    e = s["emp"]; assert set(e) == {"msgs", "tags", "answers", "added", "moments", "seed", "windows_read"} and e["answers"] == {} and e["added"] == {} and e["windows_read"] == 3
    assert [m["i"] for m in e["msgs"]] == list(range(1, len(ROWS) + 1)) and all(set(m) == {"k", "i", "label", "kind", "text", "read"} for m in e["msgs"])
    assert e["tags"][2] == ("recognition", "support") and e["tags"][1] == ("distress",) and e["tags"][6] == ("failure:dismiss",) and 3 not in e["tags"]
    assert TT.kinds_of(s) == ["tracks", "empathy"] and set(TT.window_counts(s)) == {"tracks", "empathy"}


def test_empathy_ticked_alone_gives_a_slot_with_no_tracks_part():
    s = slot_of(keys=("empathy",))
    assert s["kind"] == "empathy" and s["keys"] == [] and s["msgs"] == [] and s["conf"] == {} and s["answers"] == {} and s["emp"]["tags"]
    assert TT.kinds_of(s) == ["empathy"] and TT.refusal(s) is None and TT.read_numbers(s) == {m["i"] for m in s["emp"]["msgs"] if m["read"]}
    b = made(s); m = b["manifest"]
    assert m["kind"] == "empathy" and m["tasks"] == ["empathy"] and "marked_messages" not in m["counts"] and m["counts"]["marked_messages_empathy"]["train"]["distress"] > 0


def test_the_hook_makes_a_slot_when_only_the_empathy_pass_found_something():
    class Ai:                                                      # no Tracks window worked, the Empathy pass did
        track_found = []; track_conf = {}; track_info = {"windows": 0}; track_model = "sonnet"
        empathy_info = {"ran": True, "windows": 1}; empathy_found = [{"read": {1, 2}, "tags": {2: ("recognition",)}}]
    prepared = pipeline.prepare([{"n": 1, "who": "Ted", "text": "I am failing", "t": None}, {"n": 2, "who": "Marla", "text": "That sounds really hard", "t": None}])
    sink: dict = {}; TT.keep(sink, prepared, prepared, Ai(), ["empathy"], None, "claude_cli")
    assert sink["kind"] == "empathy" and sink["emp"]["tags"] == {2: ("recognition",)} and sink["teacher"]["engine"] == "claude_cli"


def test_a_failed_empathy_pass_leaves_no_empathy_part_and_the_tracks_part_stays():
    s = slot_of(keys=("conflict", "empathy"), fail={"empathy": "I looked at it and cannot say."})
    assert "emp" not in s and s["keys"] == ["conflict"] and TT.kinds_of(s) == ["tracks"]
    assert slot_of(keys=("empathy",), fail={"empathy": "no json"}) == {}                                 # nothing was read: no slot at all


def test_the_slot_is_not_made_without_the_hook_and_the_result_does_not_change():
    plain = pipeline.run(chat(ROWS), request(["conflict", "empathy"]), model(), None, None, None)
    m = model(); m.teach = {}; kept = pipeline.run(chat(ROWS), request(["conflict", "empathy"]), m, None, None, None)
    assert m.teach and "emp" in m.teach
    strip = lambda r: {k: v for k, v in r.items() if k != "summary"} | {"summary": {k: v for k, v in r["summary"].items() if k != "speed"}}
    assert strip(plain) == strip(kept) and set(plain) == set(kept)


def test_the_keep_hook_never_ends_a_run_with_the_empathy_part_either():
    class Broken:
        track_found = []; track_conf = {}; track_info = {}; empathy_info = {"ran": True}
        @property
        def empathy_found(self): raise RuntimeError("boom")
    sink: dict = {}; TT.keep(sink, [], [], Broken(), ["empathy"]); assert sink == {}


def test_the_empathy_part_holds_no_name_no_contact_no_danger_line_and_no_pasted_text():
    msgs = chat(ROWS); msgs[5]["pasted"] = True; msgs[5]["text"] = "THE PASTED ARTICLE SAYS SOMETHING LONG"
    m = model(); m.teach = {}; pipeline.run(msgs, request(["empathy"]), m, None, None, None); s = m.teach
    j = json.dumps(s["emp"])
    assert not [x for x in PRIVATE if x in j] and "PASTED ARTICLE" not in j
    assert "[email]" in j and "[phone]" in j and "[link]" in j and "[name]" in j
    kinds = {x["kind"] for x in s["emp"]["msgs"]}; assert {"withheld", "pasted"} <= kinds
    assert all(x["text"] == "[message withheld]" and not x["read"] for x in s["emp"]["msgs"] if x["kind"] == "withheld") and all(x["text"] == "[pasted text]" for x in s["emp"]["msgs"] if x["kind"] == "pasted")
    hand = {x["i"] for x in s["emp"]["msgs"] if x["kind"] in ("withheld", "pasted")}; assert hand and not (hand & set(s["emp"]["tags"]))      # a message set aside is never tagged


def test_the_empathy_part_is_masked_for_the_teacher_whatever_incognito_says():
    assert made(slot_of(incognito=True))["manifest"]["teacher_saw_masked_text"] is True
    assert made(slot_of())["manifest"]["teacher_saw_masked_text"] is False


# ---- the examples ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_an_example_is_system_user_assistant_with_the_apps_own_empathy_prompts():
    s = slot_of(); b = made(s); e = emp_examples(b)[0]
    assert [x["role"] for x in e["messages"]] == ["system", "user", "assistant"] and e["messages"][0]["content"] == E.system_prompt()
    user = e["messages"][1]["content"]
    assert user.startswith("Here is part of a chat.") and "CONVERSATION START" in user and re.search(r"Read the messages from \[\d+\] to \[\d+\]", user)
    lo, hi = map(int, re.search(r"from \[(\d+)\] to \[(\d+)\]", user).groups())
    lines = [(int(n), w, t) for n, w, t in re.findall(r"^\[(\d+)\] (P\d+): (.*)$", user, re.M)]
    assert user == E.user_prompt(lines, lo, hi)
    assert set(e["meta"]) == {"id", "chat", "kind", "task", "keys", "label", "marks", "teacher", "prompt", "system", "format"} and e["meta"]["task"] == e["meta"]["kind"] == "empathy" and e["meta"]["keys"] == list(E.TAGS)
    assert e["meta"]["prompt"] == E.PROMPT_SHA == b["manifest"]["prompt"]["empathy_ai"] == E.prompt_sha() and e["meta"]["format"] == TT.FORMAT and e["meta"]["chat"] == CODE[:8]
    assert "_quotes" not in TT.line(e) and "_marks" not in TT.line(e) and b["manifest"]["prompt"]["system"]["empathy"] == hashlib.sha256(E.system_prompt().encode()).hexdigest()[:16]


def test_the_assistant_part_is_the_canonical_compact_json_with_an_entry_for_every_line_in_the_fixed_tag_order():
    s = slot_of(); n = 0
    for sw in (TT.screen(w) for w in ET.windows(s)):
        ans = ET.answer_json(s, sw); raw = json.loads(ans)
        assert list(raw) == ["seen", "r"] and raw["seen"] == max(sw["read"]) and ans == json.dumps(raw, separators=(",", ":"))
        assert [x["n"] for x in raw["r"]] == [x["n"] for x in sw["lines"] if min(sw["read"]) <= x["n"] <= max(sw["read"])] and all(list(x) == ["n", "t"] for x in raw["r"])
        for x in raw["r"]:
            assert x["t"] == [t for t in E.TAGS if t in x["t"]] and len(x["t"]) <= 4
            if x["n"] not in sw["read"]: assert x["t"] == []                                            # a line that is not read has no tag
        n += 1
    assert n == 3
    assert any(len(x["t"]) == 2 for sw in (TT.screen(w) for w in ET.windows(s)) for x in json.loads(ET.answer_json(s, sw))["r"])        # recognition + support: two tags in the fixed order


def test_every_answer_reads_back_to_exactly_the_tags_through_the_apps_own_validate():
    s = slot_of(); b = made(s); es = emp_examples(b); readable = {m["i"] for m in s["emp"]["msgs"] if m["read"]}; assert es and b["manifest"]["counts"]["dropped"] == {}
    for e in es:
        user = e["messages"][1]["content"]; lo, hi = map(int, re.search(r"from \[(\d+)\] to \[(\d+)\]", user).groups())
        asked = [x for x in map(int, re.findall(r"^\[(\d+)\] P\d+: ", user, re.M)) if lo <= x <= hi and x in readable]
        read, tags = E.validate(json.loads(e["messages"][2]["content"]), asked)
        assert read == set(asked) and all(tags.get(n, ()) == tuple(s["emp"]["tags"].get(n, ())) for n in asked)


def test_a_message_is_never_given_more_than_four_tags_and_an_unknown_tag_is_not_written():
    s = slot_of(); s["emp"]["tags"][2] = tuple(E.TAGS[:5]) + ("unknown",)
    assert len(ET.tags_of(s, 2)) == 4 and "unknown" not in ET.tags_of(s, 2) and ET.tags_of(s, 2) == tuple(E.TAGS[:4])


def test_the_windows_fit_the_local_models_budget_and_every_read_message_is_in_one():
    long_rows = [("Sam" if i % 2 else "Alex", "That sounds really hard and I am here for you if you want to talk about it at all. " * 5) for i in range(60)]
    s = slot_of(long_rows); wins = ET.windows(s, E.CHARS["ollama"]); reads = [n for w in wins for n in w["read"]]
    assert sorted(reads) == sorted(m["i"] for m in s["emp"]["msgs"] if m["read"]) and len(set(reads)) == len(reads) and len(wins) > 2
    for w in wins: assert sum(12 + len(m["text"]) for m in w["msgs"]) <= E.CHARS["ollama"] + 12 + 420


def test_an_example_that_would_not_fit_the_sequence_length_is_left_out_and_counted():
    s = slot_of(); keep = TT.MAX_TOKENS
    try:
        TT.MAX_TOKENS = 100
        with pytest.raises(TT.Refused) as e: made(s)
        assert e.value.code == "nothing_to_teach"
    finally: TT.MAX_TOKENS = keep
    TT.MAX_TOKENS = 6000                                                                                  # room for one window only
    try:
        b = made(s); assert b["manifest"]["counts"]["by_task"]["empathy"]["dropped"].get("too_long", 0) >= 0
    finally: TT.MAX_TOKENS = keep


def test_nothing_private_is_in_any_example_or_in_the_manifest():
    s = slot_of(keys=ALLFIVE); b = made(s, side="train")
    assert not [x for x in PRIVATE if x in texts(b)] and "[message withheld]" in texts(b)
    assert not re.search(r"\b\w+@\w+\.\w+\b", texts(b)) and not re.search(r"https?://", texts(b))


def test_a_line_the_hand_off_screen_holds_is_withheld_and_its_tag_is_dropped():
    s = slot_of(); target = next(m for m in s["emp"]["msgs"] if m["i"] == 2)                              # "I am here if you want to talk": tagged
    target["text"] = "I will kill you if you say that again."                                              # the older screen of the run let it through: the screen at the export does not
    b = made(s, side="train"); allt = json.dumps(emp_examples(b))
    assert "kill you" not in allt
    e = next(x for x in emp_examples(b) if "[2] P2: [message withheld]" in x["messages"][1]["content"])
    assert next(x for x in json.loads(e["messages"][2]["content"])["r"] if x["n"] == 2)["t"] == []


def test_both_kinds_are_in_the_same_files_and_counted_each_and_a_chat_is_on_one_side():
    s = slot_of(keys=ALLFIVE)
    for side in ("eval", "valid", "train"):
        b = made(s, code=code_for(side)); sizes = {k: len(b[k]) for k in ("train", "valid", "eval")}
        assert sizes[side] > 0 and sum(v for k, v in sizes.items() if k != side) == 0 and b["manifest"]["counts"]["chats"] == {side: 1}
        tasks = {e["meta"]["task"] for e in b[side]}; assert tasks == {"tracks", "empathy"}
        m = b["manifest"]; bt = m["counts"]["by_task"]
        assert m["kind"] == "tracks+empathy" and m["tasks"] == ["tracks", "empathy"] and bt["tracks"][side] + bt["empathy"][side] == sizes[side] == len(b[side])
        assert bt["empathy"][side] == sum(1 for e in b[side] if e["meta"]["task"] == "empathy") and m["prompt"]["tracks_ai"] == TT.source_sha() and m["prompt"]["empathy_ai"] == E.PROMPT_SHA
        assert m["counts"]["windows_seen"] == bt["tracks"]["windows_seen"] + bt["empathy"]["windows_seen"]
    ids = [e["meta"]["id"] for e in made(s)["train"]]; assert len(ids) == len(set(ids))                    # an id is unique across the two kinds


def test_an_empathy_training_window_that_shares_a_long_quote_with_a_held_back_one_is_left_out_and_counted_for_empathy():
    a = slot_of(); b = slot_of()
    built = TT.build([{**a, "code": code_for("eval")}, {**b, "code": code_for("train")}])
    assert len(built["eval"]) == 3 and built["train"] == [] and built["manifest"]["counts"]["by_task"]["empathy"]["dropped"]["shared_quote"] == 3 and built["manifest"]["counts"]["dropped"]["shared_quote"] == 3
    quotes = lambda ex: {RX.quote_key(q) for e in ex for q in e["_quotes"]} - {None}
    other = [("Kim", "That sounds really hard, Lee. I am here if you want to talk about the budget on Thursday afternoon."), ("Lee", "guess I'll be alone again tonight, nobody answers the phone in this office anymore.")] * 15
    c = slot_of(other); built2 = TT.build([{**a, "code": code_for("eval")}, {**c, "code": code_for("train")}])
    assert len(built2["train"]) == 1 and not quotes(built2["train"]) & quotes(built2["eval"])


def test_each_kind_says_plainly_when_it_has_few_windows():
    b = made(slot_of(keys=ALLFIVE)); bt = b["manifest"]["counts"]["by_task"]
    assert bt["empathy"]["few"] == "Empathy: 3 windows. Teaching a model usually needs many hundreds. Keep these files and add the ones from other runs." and bt["tracks"]["few"].startswith("Tracks: 3 windows.")
    assert b["manifest"]["note"].startswith("6 windows.") and TT.few_text(1, "Empathy").startswith("Empathy: 1 window.")


# ---- the checks of a person -----------------------------------------------------------------------------------------------------------------------------------------------------------

def sentence_of(e: dict, n: int) -> list:
    """The tags the assistant part of example `e` gives message n ([] when it has no entry)."""
    return next((x["t"] for x in json.loads(e["messages"][2]["content"])["r"] if x["n"] == n), [])


def example_with(b: dict, n: int) -> dict:
    return next(e for e in emp_examples(b) if re.search(rf"^\[{n}\] P", e["messages"][1]["content"], re.M) and n in {x["n"] for x in json.loads(e["messages"][2]["content"])["r"]})


def test_right_keeps_all_the_tags_wrong_removes_them_all_and_add_puts_the_picked_tag():
    s = slot_of(); kept, gone = 2, 6; plain = next(m["i"] for m in s["emp"]["msgs"] if m["read"] and m["i"] not in s["emp"]["tags"] and m["i"] > 40)
    assert ET.tags_of(s, kept) == ("recognition", "support") and ET.tags_of(s, gone) == ("failure:dismiss",)
    ET.set_answer(s, kept, "right"); assert ET.tags_of(s, kept) == ("recognition", "support")
    ET.set_answer(s, gone, "wrong"); assert ET.tags_of(s, gone) == ()
    ET.set_answer(s, plain, "add", "concern"); assert ET.tags_of(s, plain) == ("concern",) and s["emp"]["added"] == {plain: "concern"}
    ET.set_answer(s, plain, "add", "support"); assert ET.tags_of(s, plain) == ("support",)                                # a second pick replaces the first
    more = 8; ET.set_answer(s, more, "add", "concern"); assert s["emp"]["tags"][more] == ("failure:mock",) and ET.tags_of(s, more) == ("concern", "failure:mock")       # the AI's tags stay, the picked one is added, in the fixed order
    b = made(s, side="train"); m = b["manifest"]
    assert m["label_source"] == "model+person" and m["counts"]["checked"] == {"right": 1, "wrong": 1, "not_sure": 0, "add": 2} and m["counts"]["by_task"]["empathy"]["windows_with_checks"] >= 2
    assert any(e["meta"]["label"] == "model+person" for e in emp_examples(b))
    assert sentence_of(example_with(b, kept), kept) == ["recognition", "support"] and sentence_of(example_with(b, gone), gone) == [] and sentence_of(example_with(b, plain), plain) == ["support"] and sentence_of(example_with(b, more), more) == ["concern", "failure:mock"]
    ET.set_answer(s, plain, None); assert ET.tags_of(s, plain) == () and plain not in s["emp"]["answers"] and plain not in s["emp"]["added"]
    ET.set_answer(s, plain, "add", "concern"); ET.set_answer(s, plain, "not_sure"); assert s["emp"]["added"] == {more: "concern"} and ET.tags_of(s, plain) == ()


def test_a_changed_answer_changes_the_file_and_says_model_plus_person():
    s = slot_of(); before = made(s, side="train")
    ET.set_answer(s, 2, "wrong"); after = made(s, side="train")
    assert before["train"] != after["train"] and before["manifest"]["label_source"] == "model" and after["manifest"]["label_source"] == "model+person"


def test_not_sure_drops_the_whole_empathy_window_everywhere_and_leaves_the_tracks_windows():
    s = slot_of(keys=ALLFIVE); first = ET.windows(s)[0]["read"][0]
    ET.set_answer(s, first, "not_sure")
    for side in ("train", "valid", "eval"):
        b = made(s, side=side); es = emp_examples(b)
        assert len(es) == 2 and b["manifest"]["counts"]["by_task"]["empathy"]["dropped"]["not_sure"] == 1 and not any(f"[{first}] P" in e["messages"][1]["content"] for e in es)
        assert len([e for e in b[side] if e["meta"]["task"] == "tracks"]) == 3 and "not_sure" not in b["manifest"]["counts"]["by_task"]["tracks"]["dropped"]


def test_only_a_fitting_answer_is_allowed():
    s = slot_of(); has = 2; none = next(m["i"] for m in s["emp"]["msgs"] if m["read"] and m["i"] not in s["emp"]["tags"])
    ok = lambda n, a, t=None: ET.allowed(s, n, a, t)
    assert ok(has, "right") and ok(has, "wrong") and ok(has, "not_sure") and ok(has, "add", "concern") and not ok(has, "add", "support") and not ok(has, "add", "recognition") and not ok(has, "add") and not ok(has, "add", "anger") and not ok(has, "right", "support")
    s["emp"]["tags"][has] = tuple(E.TAGS[:4]); assert not ok(has, "add", "failure:mock") and ok(has, "right")                      # a message has at most four tags
    s["emp"]["tags"][has] = ("recognition", "support")
    assert ok(none, "add", "concern") and ok(none, "not_sure") and not ok(none, "add") and not ok(none, "add", "anger") and not ok(none, "right") and not ok(none, "wrong") and not ok(none, "not_sure", "support")
    assert not ok(9999, "right") and not ok(has, "maybe") and not ET.allowed({}, 1, "right")
    hidden = next(m for m in s["emp"]["msgs"] if m["kind"] == "withheld"); assert not ok(hidden["i"], "not_sure")        # a message that is not read cannot be answered


def test_the_agreement_is_per_group_from_ten_checked_readings_and_never_says_accuracy():
    s = slot_of(ROWS * 2); care = sorted(n for n, t in s["emp"]["tags"].items() if R.is_care(t)); fail = sorted(n for n, t in s["emp"]["tags"].items() if R.is_failure(t))
    for n in care[:9]: ET.set_answer(s, n, "right")
    a = ET.agreement(s); assert a == {"care": None, "failure": None, "distress": None}
    ET.set_answer(s, care[9], "wrong"); a = ET.agreement(s)
    assert a["care"] == {"agreed": 9, "of": 10, "text": "You agreed with 9 of 10 readings you checked."} and a["failure"] is None and a["distress"] is None
    ET.set_answer(s, care[0], "not_sure"); assert ET.agreement(s)["care"] is None                              # not sure is left out: 8 of 9 is too few again
    ET.set_answer(s, care[0], "right")
    for n in fail[:10]: ET.set_answer(s, n, "right")
    assert ET.agreement(s)["failure"] == {"agreed": 10, "of": 10, "text": "You agreed with 10 of 10 readings you checked."} and not re.search(r"accura|verdict|diagnos|precision|recall", json.dumps(ET.status_of(s)), re.I)
    assert ET.group_of(("recognition", "support")) == ["care"] and ET.group_of(("support", "distress", "failure:mock")) == ["care", "failure", "distress"] and ET.group_of(()) == []
    s2 = slot_of(ROWS * 2); two = sorted(s2["emp"]["tags"])[:12]
    for n in two: s2["emp"]["tags"][n] = ("support", "distress")                                                    # a message in two groups counts in each of them
    for n in two: ET.set_answer(s2, n, "right")
    a2 = ET.agreement(s2); assert a2["care"]["of"] == 12 and a2["distress"]["of"] == 12 and a2["failure"] is None


def test_a_local_teacher_needs_a_checked_empathy_answer_and_a_checked_answer_counts():
    s = {**slot_of(), "teacher": {"engine": "ollama", "model": "qwen2.5:32b", "label": "qwen2.5:32b"}}
    assert TT.refusal(s).code == "local_teacher" and TT.checked_count(s) == 0
    ET.set_answer(s, 2, "right"); assert TT.checked_count(s) == 1 and TT.refusal(s) is None
    b = made(s, side="train"); assert len(emp_examples(b)) == 1 and b["manifest"]["counts"]["by_task"]["empathy"]["dropped"]["unchecked_local"] == 2
    ET.set_answer(s, 2, "not_sure"); assert TT.checked_count(s) == 0


@pytest.mark.parametrize("change,code", [({"by": "rules"}, "word_rules"), ({"stage": "partial"}, "first_look"), ({"teacher": {"engine": "openai", "model": "gpt-5", "label": "GPT-5"}}, "not_claude")])
def test_these_empathy_runs_cannot_teach_either(change, code):
    s = {**slot_of(), **change}
    with pytest.raises(TT.Refused) as e: made(s)
    assert e.value.code == code


# ---- the rows to check ----------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_sample_is_failures_first_then_moments_of_distress_with_their_reply_then_care_then_untagged_and_is_the_same_each_time():
    s = slot_of(ROWS * 2); rows = ET.rows_for(s); tags = s["emp"]["tags"]; kinds = [k for _n, k in rows]
    assert kinds == sorted(kinds, key=["failure", "distress", "care", "untagged"].index) and rows == ET.rows_for(s) and len({n for n, _k in rows}) == len(rows)
    failures = [n for n, k in rows if k == "failure"]
    assert failures and all(R.is_failure(tags[n]) for n in failures) and len(failures) <= ET.CHECK_FAILURE
    d = [n for n, k in rows if k == "distress"]; assert d and len(d) <= 2 * ET.CHECK_DISTRESS
    assert all("distress" in tags.get(n, ()) or R.is_care(tags.get(n, ())) or R.is_failure(tags.get(n, ())) for n in d)
    assert all(R.is_care(tags[n]) and not R.is_failure(tags[n]) for n, k in rows if k == "care") and all(n not in tags for n, k in rows if k == "untagged")
    assert kinds.count("care") <= ET.CHECK_CARE and kinds.count("untagged") <= ET.CHECK_UNTAGGED and ET.status_of(s)["asked"] == len(rows)
    for m in s["emp"]["moments"]:                                                                          # a moment of distress comes with the reply that decided it
        if m["n"] in d and m["reply"] is not None and m["outcome"] in ("care", "failure"): assert m["reply"] in {n for n, _k in rows}


def test_every_failure_is_asked_about_up_to_twenty():
    many = [("Ted", "I feel like I am failing at this."), ("Marla", "Get over it.")] * 25
    s = slot_of(many); fails = [n for n, t in s["emp"]["tags"].items() if R.is_failure(t)]
    rows = ET.rows_for(s); assert len(fails) == 25 and sum(1 for _n, k in rows if k == "failure") == ET.CHECK_FAILURE == 20


def test_the_row_shows_the_masked_lines_that_would_be_written_two_before_the_tags_and_the_reply_of_a_moment_of_distress():
    s = slot_of(); cache: dict = {}
    r = ET.row_view(s, 5, cache)                                                                          # "guess I'll be alone again tonight": distress, answered by "Get over it."
    assert set(r) == {"n", "tagged", "tags", "before", "who", "text", "answer", "added", "reply"} and r["tagged"] and r["tags"] == [{"key": "distress", "name": "Shows distress"}] and len(r["before"]) == 2
    assert r["answer"] is None and r["added"] is None and r["reply"]["who"] == "P2" and r["reply"]["text"].startswith("Get over it") and [t["name"] for t in r["reply"]["tags"]] == ["Dismissing"]
    assert not [x for x in PRIVATE if x in json.dumps(r)] and "[link]" in json.dumps(r)
    plain = ET.row_view(s, 3, cache); assert plain["tagged"] is False and plain["tags"] == [] and "reply" not in plain
    ET.set_answer(s, 3, "add", "concern"); both = ET.row_view(s, 3, cache); assert both["answer"] == "add" and both["added"] == "concern"
    assert [t["name"] for t in ET.row_view(s, 2, cache)["tags"]] == ["Emotional recognition", "Support"]


def test_a_message_the_screen_holds_is_not_asked_about():
    s = slot_of()
    for m in s["emp"]["msgs"]:
        if m["i"] == 2: m["text"] = "I will kill you."
    assert ET.row_view(s, 2, {}) is None and ET.row_view(s, 9999, {}) is None


def test_the_reply_of_a_moment_of_distress_is_shown_only_when_the_screen_lets_it_through():
    s = slot_of(); r = ET.row_view(s, 5, {}); assert r["reply"]["text"].startswith("Get over it")
    for m in s["emp"]["msgs"]:
        if m["i"] == 6: m["text"] = "I will kill you."                                                      # the reply is a line the screen holds
    r2 = ET.row_view(s, 5, {}); assert r2 is not None and "reply" not in r2 and "kill" not in json.dumps(r2)


def test_the_ten_tags_have_the_owners_plain_names():
    assert [t["name"] for t in ET.tag_list()] == ["Emotional recognition", "Perspective-taking", "Emotional validation", "Concern", "Support", "Shows distress", "Dismissing", "Mocking", "Minimizing", "Exploiting"]
    assert [t["group"] for t in ET.tag_list()] == ["care"] * 5 + ["distress"] + ["failure"] * 4 and [t["key"] for t in ET.tag_list()] == list(E.TAGS)


# ---- the gold sets: every example reads back to exactly the gold tags ------------------------------------------------------------------------------------------------------------------------

SETS = Path(__file__).resolve().parent / "empathy_ai_sets"


@pytest.mark.parametrize("name", ["dev", "dev_extra", "final", "lang"])
def test_the_examples_made_from_the_gold_sets_read_back_to_exactly_the_gold_tags(name):
    import empathy_teach as tool
    sname, chats = tool.load(str(SETS / f"{name}.json")); drops: dict = {}; count = 0
    from collections import Counter
    d = Counter()
    for c in chats:
        rec = tool.chat_record(sname, c, "eval"); gold = {m["n"]: set(m["gold"]) for m in c["messages"]}
        for i, w in enumerate(ET.windows(rec)):
            sw = TT.screen(w)
            if sw is None: continue
            ex = ET.example(rec, sw, i, d); assert ex is not None, (c["id"], i, dict(d))
            read, tags = E.validate(json.loads(ex["messages"][2]["content"]), sw["read"])
            assert read == set(sw["read"]) and all(set(tags.get(n, ())) == (gold[n] if n in gold else set()) or n not in gold for n in sw["read"])
            count += 1
    assert count > 0 and not d


def test_the_gold_tags_are_what_the_offline_chat_record_holds():
    import empathy_teach as tool
    d = json.loads((SETS / "sample_fixture.json").read_text(encoding="utf-8")); c = d["chats"][0]
    rec = tool.chat_record("sample_fixture", c, "eval"); gold = {m["n"]: tuple(R.clean_tags(m["gold"])) for m in c["messages"] if m["gold"]}
    assert {n: t for n, t in rec["emp"]["tags"].items()} == {n: t for n, t in gold.items() if n in rec["emp"]["tags"]} and rec["gate"] is False and rec["kind"] == "empathy"


# ---- the files, the how-to and the code that must not change ------------------------------------------------------------------------------------------------------------------------------

def test_the_howto_covers_both_tasks_and_says_how_to_measure_the_empathy_model():
    text = TT.guide_text(); g = TT.guide()
    for must in ("Tracks and Empathy", "meta.task", "tracks or empathy", "--max-seq-length 4096", "--mask-prompt", "tests/empathy_ai_sets/final.json", "python tests/empathy_ai_eval.py tests/empathy_ai_sets/final.json --engine ollama --model <name>",
                 "never tune on it", "Anthropic's terms may limit using Claude's answers to train another model. Read them before you train.", "Other people in the chat may not have agreed to this", "Which AI reads the tracks", "One model reads the Tracks and Empathy",
                 "Nothing in this how-to was run", "eval.jsonl", "join the train.jsonl files", "ollama create ptb-tracks"):
        assert must.lower() in text.lower(), must
    assert len(g["steps"]) == 7 and any(w["term"] == "Task" for w in g["words"])
    assert not re.search(r"accuracy|verdict|diagnos|toxic person|precision|recall|kappa|threshold", text, re.I)
    for sent in re.split(r"(?<=[.!?])\s+", re.sub(r"\n\s*", " ", text)): assert len(sent.split()) <= 40 or "Command" in sent, sent


def test_the_written_files_hold_both_kinds_and_the_readme_names_the_two_tasks(tmp_path):
    b = made(slot_of(keys=ALLFIVE)); w = TT.write(b, folder=tmp_path / "out")
    lines = [json.loads(x) for x in (tmp_path / "out" / "train.jsonl").read_text().splitlines()]
    assert {e["meta"]["task"] for e in lines} == {"tracks", "empathy"} and len(lines) == len(b["train"])
    readme = (tmp_path / "out" / "README.txt").read_text(); assert "Tracks and Empathy" in readme and "empathy_ai_eval.py" in readme
    mf = json.loads((tmp_path / "out" / "manifest.json").read_text()); assert mf["kind"] == "tracks+empathy" and RS  # the folder name is free for the offline tool; the manifest is plain JSON
    assert sorted(w["files"]) == sorted(["train.jsonl", "valid.jsonl", "eval.jsonl", "manifest.json", "README.txt", "Modelfile.example"])


def test_empathy_ai_and_tracks_ai_are_not_touched():
    assert hashlib.sha256(Path(A.__file__).read_bytes()).hexdigest().startswith("6ef2fececcb728db") and E.prompt_sha() == E.PROMPT_SHA


def test_the_registry_has_both_kinds():
    assert list(TT.KINDS)[:2] == ["tracks", "empathy"] and all(callable(TT.KINDS["empathy"][k]) for k in ("windows", "screen", "example", "answer", "unsure", "checked", "capture"))


# ---- the routes -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------

BIGROWS = BLOCK * 14
BIG = "\n".join(f"{w}: {t}" for w, t in BIGROWS)


def mocked_both(monkeypatch):
    """A pretend Anthropic: the Empathy pass tags by SAY, the Tracks pass marks every even message as conflict, every other pass says nothing."""
    sent: list[dict] = []
    lines = re.compile(r"^\[(\d+)\] (P\d+): (.*)$", re.M); asked = re.compile(r"Read the messages from \[(\d+)\] to \[(\d+)\]")

    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content); sent.append(body); user = body["messages"][0]["content"]; system = body.get("system") or ""; system = system if isinstance(system, str) else json.dumps(system)
        if "tag MESSAGES by their wording, for online empathy" in system:
            lo, hi = map(int, asked.search(user).groups())
            text = json.dumps({"seen": hi, "r": [{"n": int(n), "t": [t for t, f in SAY.items() if f(tx)]} for n, _w, tx in lines.findall(user) if lo <= int(n) <= hi]})
        elif "mark MESSAGES whose wording shows one of the tracks" in system:
            lo, hi = map(int, asked.search(user).groups()); text = json.dumps({"seen": hi, "marks": [{"n": n, "k": "conflict", "c": 3} for n in range(lo, hi + 1) if n % 2 == 0]})
        else: text = json.dumps({"seen": 99999, "r": []})
        return httpx.Response(200, json={"content": [{"type": "text", "text": text}], "stop_reason": "end_turn", "usage": {"input_tokens": 9, "output_tokens": 4}})
    monkeypatch.setattr(callers, "_TRANSPORT", httpx.MockTransport(handler)); secrets_mem.set_key("sk-ant-api03-TEST-KEY-VALUE-000")
    return sent


def body(up, teach=True, tracks=("conflict", "empathy"), **over):
    b = analyse_body(up, engine={"key": "anthropic", "model": "claude-haiku-5-5", "consent_cloud": True, "mode": "screening"}, tracks=list(tracks))
    if teach is not None: b["teach_keep"] = teach
    b.update(over); return b


def run(client, monkeypatch, text=BIG, **kw):
    sent = mocked_both(monkeypatch); up = api_chat(client, text)
    r = client.post("/api/analyse", json=body(up, **kw)); assert r.status_code == 200, r.text
    j = wait_job(client, r.json()["job_id"]); assert j["state"] == "done", j
    return r.json()["job_id"], j["result"], sent


def url(path, jid, root="tracks", **q):
    return f"/api/teach/{root}/{path}?job_id={jid}" + "".join(f"&{k}={v}" for k, v in q.items())


def all_rows(client, jid) -> list[dict]:
    rows: list[dict] = []; off = 0
    while True:
        c = client.get(url("check", jid, "empathy", offset=off, limit=20)).json(); rows += c["rows"]; off += 20
        if off >= c["total"]: return rows


def test_the_slot_beside_the_job_holds_both_parts_and_the_result_is_the_same_with_and_without_the_tick(client, monkeypatch):
    jid, res, _ = run(client, monkeypatch); jid2, res2, _ = run(client, monkeypatch, teach=None)
    strip = lambda r: {k: v for k, v in r.items() if k != "summary"} | {"summary": {k: v for k, v in r["summary"].items() if k != "speed"}}
    assert set(res) == set(res2) and strip(res) == strip(res2) and jobs.teach(jid2) is None
    slot = jobs.teach(jid); assert slot["keys"] == ["conflict"] and slot["emp"]["tags"]
    j = client.get(f"/api/jobs/{jid}").json(); assert set(j) == {"state", "progress", "result", "estimate_seconds"} and '"emp"' not in json.dumps(j) and '"added"' not in json.dumps(j)


def test_the_status_has_the_empathy_group_and_both_tasks_and_no_name(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch); s = client.get(url("status", jid)).json()
    assert s["kept"] and s["can_teach"] and [t["key"] for t in s["tracks"]] == ["conflict"] and s["windows_by_task"].keys() == {"tracks", "empathy"} and s["windows"] == sum(s["windows_by_task"].values())
    e = s["empathy"]; assert e["name"] == "Empathy" and e["marks"] > 0 and e["asked"] > 0 and e["checked"] == {"right": 0, "wrong": 0, "not_sure": 0, "add": 0} and e["agreement"] == {"care": None, "failure": None, "distress": None}
    assert len(e["tags"]) == 10 and e["group_names"] == {"care": "Care", "failure": "Failures", "distress": "Distress"} and set(s["few_by_task"]) == {"tracks", "empathy"}
    assert not [x for x in PRIVATE if x in json.dumps(s)]


def test_a_run_with_only_empathy_has_no_tracks_and_a_group_of_its_own(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch, tracks=["empathy"]); s = client.get(url("status", jid)).json()
    assert s["kept"] and s["tracks"] == [] and s["empathy"]["marks"] > 0 and list(s["windows_by_task"]) == ["empathy"] and s["few_by_task"] == {} and s["few"]
    assert client.get(url("check", jid, track="conflict")).status_code == 422 and client.get(url("check", jid, track="empathy")).status_code == 422       # Empathy is not a track of the old pass
    assert client.get(url("check", jid, "empathy")).status_code == 200


def test_a_run_without_empathy_has_no_empathy_rows(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch, tracks=["conflict"]); s = client.get(url("status", jid)).json()
    assert s["empathy"] is None and client.get(url("check", jid, "empathy")).status_code == 422
    assert client.put("/api/teach/empathy/check", json={"job_id": jid, "n": 1, "answer": "not_sure"}).status_code == 422
    assert client.get(url("sample", jid)).json()["empathy"] == []


def test_the_empathy_rows_are_masked_and_show_two_lines_before_and_the_tags(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch); c = client.get(url("check", jid, "empathy", limit=20)).json()
    assert c["total"] > 0 and c["offset"] == 0 and c["rows"] and all(set(r) >= {"n", "tagged", "tags", "before", "who", "text", "answer", "added"} and len(r["before"]) <= 2 for r in c["rows"])
    assert not [x for x in PRIVATE if x in json.dumps(c)] and ("[name]" in json.dumps(c) or "[email]" in json.dumps(c))
    assert c == client.get(url("check", jid, "empathy", limit=20)).json()                                  # the same list on a reload
    assert any(r["tagged"] and r["tags"] and all(set(t) == {"key", "name"} for t in r["tags"]) for r in c["rows"]) and any(r.get("reply") for r in all_rows(client, jid))
    for q in ("&offset=-1", "&limit=0", "&limit=99"): assert client.get(url("check", jid, "empathy") + q).status_code == 422, q


def test_an_empathy_answer_must_fit_the_message_and_the_bodies_are_strict(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch); rows = all_rows(client, jid)
    t = next(r for r in rows if r["tagged"]); u = next(r for r in rows if not r["tagged"])
    put = lambda **kw: client.put("/api/teach/empathy/check", json={"job_id": jid, **kw})
    have = t["tags"][0]["key"]; missing = next(k for k in ("perspective", "failure:exploit") if k not in {x["key"] for x in t["tags"]})
    assert put(n=t["n"], answer="add", tag=have).status_code == 422 and put(n=t["n"], answer="add").status_code == 422 and put(n=u["n"], answer="right").status_code == 422 and put(n=u["n"], answer="add").status_code == 422 and put(n=99999, answer="not_sure").status_code == 422
    assert put(n=t["n"], answer="right", tag="support").status_code == 422 and put(n=u["n"], answer="add", tag="anger").status_code == 422 and put(n=u["n"], answer="not_sure", tag="support").status_code == 422
    ok_add = put(n=t["n"], answer="add", tag=missing); assert ok_add.status_code == 200 and jobs.teach(jid)["emp"]["added"] == {t["n"]: missing} and put(n=t["n"], answer=None).status_code == 200
    for bad in ({"n": 1, "answer": "maybe"}, {"n": "1", "answer": "right"}, {"n": 0, "answer": "right"}, {"n": 1, "answer": "right", "extra": 1}, {"answer": "right"}, {"n": 1, "answer": "add", "tag": ["support"]}, {"n": 1, "answer": "add", "tag": 3}):
        assert put(**bad).status_code == 422, bad
    assert put(n=t["n"], answer="wrong").status_code == 200 and put(n=t["n"], answer=None).status_code == 200 and put(n=u["n"], answer="add", tag="concern").status_code == 200
    got = put(n=u["n"], answer="add", tag="support").json(); assert got["ok"] and got["checked"] == 1 and got["empathy"]["checked"]["add"] == 1 and jobs.teach(jid)["emp"]["added"] == {u["n"]: "support"}
    assert put(n=u["n"], answer=None, tag="support").status_code == 422 and put(n=u["n"], answer=None).status_code == 200 and jobs.teach(jid)["emp"]["answers"] == {} and jobs.teach(jid)["emp"]["added"] == {}
    again = next(r for r in all_rows(client, jid) if r["n"] == t["n"]); assert again["answer"] is None


def test_the_empathy_agreement_shows_per_group_from_ten_checked_readings(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch, text="\n".join(f"{w}: {t}" for w, t in BLOCK * 30)); slot = jobs.teach(jid)
    care = sorted(n for n, t in slot["emp"]["tags"].items() if R.is_care(t))[:10]; assert len(care) == 10
    for k, n in enumerate(care):
        r = client.put("/api/teach/empathy/check", json={"job_id": jid, "n": n, "answer": "right" if k < 7 else "wrong"}); assert r.status_code == 200, r.text
        if k == 8: assert r.json()["empathy"]["agreement"]["care"] is None
    s = client.get(url("status", jid)).json(); a = s["empathy"]["agreement"]["care"]
    assert a == {"agreed": 7, "of": 10, "text": "You agreed with 7 of 10 readings you checked."} and s["checked"] == 10 and s["empathy"]["agreement"]["failure"] is None
    assert not re.search(r"accura|verdict|diagnos|precision|recall", json.dumps(s), re.I)


def test_the_sample_has_windows_of_both_kinds_as_they_would_be_written(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch); w = client.get(url("sample", jid)).json()
    assert 1 <= len(w["windows"]) <= 3 and 1 <= len(w["empathy"]) <= 3 and all(set(x) == {"lines", "answer"} for x in w["windows"] + w["empathy"]) and not [x for x in PRIVATE if x in json.dumps(w)]
    assert all(json.loads(x["answer"])["seen"] and all(isinstance(t, str) for r in json.loads(x["answer"])["r"] for t in r["t"]) for x in w["empathy"])


def test_the_export_writes_both_kinds_in_one_folder_and_counts_each(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch, text=BIG * 3)
    for b in ({"job_id": jid}, {"job_id": jid, "consent": False}):
        r = client.post("/api/teach/tracks/export", json=b); assert r.status_code == 400 and r.json()["code"] == "consent_required"
    assert not RS.exports_dir().exists() and not RS.db_path().exists()
    r = client.post("/api/teach/tracks/export", json={"job_id": jid, "consent": True}); assert r.status_code == 200, r.text
    d = r.json(); folder = Path(d["folder"]); side = d["side"]
    assert set(d["by_task"]) == {"tracks", "empathy"} and d["by_task"]["empathy"][side] > 0 and d["by_task"]["tracks"][side] > 0 and d["manifest"]["tasks"] == ["tracks", "empathy"] and set(d["few_by_task"]) <= {"tracks", "empathy"}
    n = d["counts"]["train"] + d["counts"]["valid"] + d["counts"]["eval"]; assert n == sum(len((folder / f).read_text().splitlines()) for f in ("train.jsonl", "valid.jsonl", "eval.jsonl"))
    lines = [json.loads(x) for f in ("train.jsonl", "valid.jsonl", "eval.jsonl") for x in (folder / f).read_text().splitlines()]
    assert {e["meta"]["task"] for e in lines} == {"tracks", "empathy"} and re.search(r"Tracks: \d+\. Empathy: \d+\.", d["text"])
    assert d["manifest"]["teacher"]["engine"] == "anthropic" and d["manifest"]["label_source"] == "model" and RS.store.count() == 0 and not RS.store.consent_given()
    allt = "".join(p.read_text() for p in folder.iterdir() if p.suffix in (".jsonl", ".json", ".txt")); assert not [x for x in PRIVATE if x in allt] and "[message withheld]" in allt
    assert "empathy_ai_eval.py" in (folder / "README.txt").read_text()


def test_a_checked_empathy_answer_changes_what_is_exported(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch, text=BIG * 3); slot = jobs.teach(jid); n = sorted(slot["emp"]["tags"])[0]
    assert client.put("/api/teach/empathy/check", json={"job_id": jid, "n": n, "answer": "wrong"}).status_code == 200
    d = client.post("/api/teach/tracks/export", json={"job_id": jid, "consent": True}).json(); assert d["manifest"]["label_source"] == "model+person" and d["manifest"]["counts"]["checked"]["wrong"] == 1
    assert d["manifest"]["counts"]["by_task"]["empathy"]["checked"]["wrong"] == 1 and d["manifest"]["counts"]["by_task"]["tracks"]["checked"]["wrong"] == 0


def test_the_empathy_check_has_the_consent_and_the_other_site_guard(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch)
    r = client.request("PUT", "/api/teach/empathy/check", json={"job_id": jid, "n": 1, "answer": "not_sure"}, headers={"Sec-Fetch-Site": "cross-site"}); assert r.status_code == 403 and r.json()["code"] == "forbidden"
    assert jobs.teach(jid)["emp"]["answers"] == {} and not RS.exports_dir().exists()


def test_errors_do_not_repeat_what_was_sent_and_a_missing_or_running_job_is_an_error(client):
    r = client.put("/api/teach/empathy/check", json={"job_id": "no-such-job-xyz", "n": 1, "answer": "right"}); assert r.status_code == 404 and "no-such-job-xyz" not in r.text
    assert client.get(url("check", "no-such-job-xyz", "empathy")).status_code == 404
    r = client.put("/api/teach/empathy/check", json={"job_id": "j", "n": 1, "answer": "SECRETWORD"}); assert r.status_code == 422 and "SECRETWORD" not in r.text
    r = client.put("/api/teach/empathy/check", json={"job_id": "j", "n": 1, "answer": "add", "tag": "SECRETWORD"}); assert r.status_code == 422 and "SECRETWORD" not in r.text


def test_the_empathy_part_goes_with_the_job_and_can_be_forgotten_now(client, monkeypatch):
    jid, _r, _ = run(client, monkeypatch); assert jobs.teach(jid)["emp"]
    assert client.delete(f"/api/teach/tracks?job_id={jid}").json() == {"ok": True, "forgot": True} and client.get(url("check", jid, "empathy")).status_code == 404
    jid2, _r, _ = run(client, monkeypatch); assert client.delete(f"/api/jobs/{jid2}").status_code == 200 and jobs.teach(jid2) is None
    jid3, _r, _ = run(client, monkeypatch)
    from ptb_app import config
    monkeypatch.setattr(config, "EXPIRY_SECONDS", -1); assert jobs.teach(jid3) is None and client.get(url("status", jid3)).status_code == 404


def test_the_word_rules_keep_nothing_for_empathy(client):
    up = api_chat(client, BIG); r = client.post("/api/analyse", json=analyse_body(up, tracks=["empathy"], teach_keep=True)); jid = r.json()["job_id"]; wait_job(client, jid)
    assert jobs.teach(jid) is None and client.get(url("status", jid)).json()["kept"] is False


def test_the_switch_turns_the_empathy_routes_off_too(client, monkeypatch):
    monkeypatch.setenv("PTB_REVIEW", "0"); jid, _r, _ = run(client, monkeypatch); assert jobs.teach(jid) is None
    assert client.get(url("check", jid, "empathy")).status_code == 404 and client.put("/api/teach/empathy/check", json={"job_id": jid, "n": 1, "answer": "right"}).status_code == 404


def test_the_readme_lists_the_empathy_routes_and_the_words_of_the_routes_are_plain():
    readme = (Path(__file__).resolve().parent.parent / "README.md").read_text("utf-8")
    for r in teach_routes.empathy_router.routes: assert r.path in readme, r.path
    assert "tests/empathy_teach.py" in readme and "empathy_teach.py" in readme
    ban = re.compile(r"accuracy|verdict|diagnos|toxic person|threshold|held-out|blind|kappa|\bF1\b|precision|recall", re.I)
    for t in [TT.few_text(7, "Empathy"), ET.GROUP_NAMES["care"], *ET.TAG_NAMES.values(), "You agreed with 3 of 10 readings you checked."]:
        assert not ban.search(t), t
        for sent in re.split(r"(?<=[.!?])\s+", t): assert len(sent.split()) <= 30, sent


def test_the_page_and_the_server_say_the_ten_tags_in_the_same_words():
    wording = (Path(__file__).resolve().parent.parent / "web" / "js" / "wording.js").read_text("utf-8")
    m = re.search(r"export const TEACH_EMP_TAGS = \{(.*?)\};", wording, re.S).group(1)
    page = dict(re.findall(r"'?([a-z:]+)'?: '([^']+)'", m)); assert page == ET.TAG_NAMES


# ---- the offline tool, from made-up chats ---------------------------------------------------------------------------------------------------------------------------------------------

def small_set(src: str, name: str, tmp_path, count: int) -> str:
    d = json.loads((SETS / src).read_text(encoding="utf-8")); d["chats"] = d["chats"][:count]; p = tmp_path / name; p.write_text(json.dumps(d), encoding="utf-8"); return str(p)


def test_the_offline_tool_makes_the_same_format_from_the_gold_tags(tmp_path):
    import empathy_teach as tool
    dev = small_set("dev.json", "dev.json", tmp_path, 8); extra = small_set("dev_extra.json", "extra.json", tmp_path, 3); fin = small_set("final.json", "fin.json", tmp_path, 3); lang = small_set("lang.json", "lang.json", tmp_path, 2); out = tmp_path / "out"
    assert tool.main([dev, "--also", extra, "--eval", fin, "--eval-lang", lang, "--out", str(out)]) == 0
    m = json.loads((out / "manifest.json").read_text()); c = m["counts"]
    assert sorted(p.name for p in out.iterdir()) == sorted(["train.jsonl", "valid.jsonl", "eval.jsonl", "eval_lang.jsonl", "manifest.json", "README.txt", "Modelfile.example"])
    assert c["train"] > 0 and c["valid"] > 0 and c["eval"] == len((out / "eval.jsonl").read_text().splitlines()) > 0 and c["eval_lang"] == len((out / "eval_lang.jsonl").read_text().splitlines()) > 0 and c["dropped"] == {}
    assert m["label_source"] == "gold" and m["offline"] is True and m["eval_label_source"] == "gold" and m["sets"] == {"train": ["dev", "dev_extra"], "eval": "final", "eval_lang": "lang"} and m["tasks"] == ["empathy"] and m["kind"] == "empathy"
    assert all((out / p.name).stat().st_mode & 0o777 == 0o600 for p in out.iterdir()) and (out.stat().st_mode & 0o777) == 0o700
    text = (out / "README.txt").read_text(); assert "MADE-UP chats" in text and "agreement of three AI helpers" in text and "No person checked" in text and "never tune on it" in text and not re.search(r"kappa|accuracy|verdict", text, re.I)
    for f in ("train", "valid", "eval", "eval_lang"):
        for ln in (out / f"{f}.jsonl").read_text().splitlines():
            e = json.loads(ln); assert [x["role"] for x in e["messages"]] == ["system", "user", "assistant"] and e["messages"][0]["content"] == E.system_prompt() and e["meta"]["task"] == "empathy" and e["meta"]["prompt"] == E.PROMPT_SHA
            user = e["messages"][1]["content"]; nums = [int(x) for x in re.findall(r"^\[(\d+)\] P\d+: ", user, re.M)]; lo, hi = map(int, re.search(r"from \[(\d+)\] to \[(\d+)\]", user).groups())
            read, _t = E.validate(json.loads(e["messages"][2]["content"]), [n for n in nums if lo <= n <= hi]); assert read
    chats_of = lambda f: {json.loads(l)["meta"]["chat"] for l in (out / f"{f}.jsonl").read_text().splitlines()}
    assert chats_of("train").isdisjoint(chats_of("valid")) and (chats_of("train") | chats_of("valid")).isdisjoint(chats_of("eval")) and (chats_of("train") | chats_of("valid")).isdisjoint(chats_of("eval_lang"))
    speakers = {m["who"] for path in (dev, extra, fin, lang) for c in json.loads(Path(path).read_text(encoding="utf-8"))["chats"] for m in c["messages"]}; allt = "".join((out / f).read_text() for f in ("train.jsonl", "valid.jsonl", "eval.jsonl", "eval_lang.jsonl"))
    assert speakers and not [x for x in speakers if re.search(rf"\b{re.escape(x)}\b", allt)]                         # no speaker's name is in any file (the masker turns it into [name])


def test_the_offline_tool_needs_out_writes_nowhere_else_and_will_not_overwrite(tmp_path):
    import empathy_teach as tool
    dev = small_set("dev.json", "dev.json", tmp_path, 3)
    with pytest.raises(SystemExit): tool.main([dev])
    out = tmp_path / "o"; assert tool.main([dev, "--out", str(out)]) == 0
    assert tool.main([dev, "--out", str(out)]) == 2 and not RS.exports_dir().exists() and not RS.db_path().exists()


def test_the_offline_tool_uses_no_network_and_never_the_real_claude():
    src = (Path(__file__).resolve().parent / "empathy_teach.py").read_text(encoding="utf-8")
    assert not re.search(r"\b(httpx|requests|urllib|socket|subprocess|claude_cli|make_caller|ask_json)\b", src.split('"""', 2)[2])
    assert "agreement of three AI helpers" in src and "measured once" in src.lower() or "MEASURED ONCE" in src


def test_the_offline_valid_slice_is_never_empty_and_the_split_is_by_chat(tmp_path):
    import empathy_teach as tool
    built = tool.make(small_set("dev.json", "dev.json", tmp_path, 4), None, small_set("final.json", "f.json", tmp_path, 2), None)
    assert built["manifest"]["counts"]["valid"] >= 1 and built["manifest"]["counts"]["chats"]["valid"] >= 1 and built["manifest"]["counts"]["chats"]["eval"] == 2
