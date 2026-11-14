"""Teaching files from the Tracks (tracks_teach.py): the slot made at the end of a run, the windows, the answer that reads back through tracks_ai.validate, the checks of a person, the split by chat, the privacy of every file,
the teacher rules, the files and their rights. Everything is made up."""
from __future__ import annotations
import hashlib, json, os, re, stat
from datetime import datetime, timezone
from pathlib import Path

import pytest
from aifakes import PretendModel
from test_tracks_ai import ASKED, CHAT, LINE, ROWS, RULES, chat, reads_as_entries, request

from ptb_app import callers, pipeline, review_export as RX, review_store as RS, tracks as T, tracks_ai as A, tracks_teach as TT

RAW_CHAT = [tuple(x.split(": ", 1)) for x in CHAT.splitlines()]
PRIVATE = ("Anna", "Piotr", "Acme", "Warsaw", "Ted", "Marla", "Ewa", "Tesco", "ted.smith", "7700 900123", "example.org", "kill you")
CODE = "1234567890abcdef"                                  # a chat code that is neither held back nor in the valid slice


FOUR = ("conflict", "escalation", "moral", "passive")      # the tracks the Tracks pass reads: Empathy has a pass of its own (tests/test_empathy_teach.py)


def slot_of(rows, keys=FOUR, engine="claude_cli", incognito=False, rules=RULES):
    """The slot of a run with a pretend model that marks by the word lists of RULES."""
    model = PretendModel(tracks=reads_as_entries(rules)); model.teach = {}
    if incognito: model.incognito = lambda s: s
    pipeline.run(chat(rows), request(list(keys), engine=engine), model, None, None, None)
    assert model.teach, "no slot"
    return model.teach


def made(slot, code=CODE, **kw):
    return TT.build([{**slot, "code": code, **kw}])


def texts(built) -> str:
    return json.dumps({k: v for k, v in built.items() if k != "manifest"}) + json.dumps(built["manifest"])


# ---- the slot -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_slot_holds_the_masked_messages_the_ai_read_and_the_confidence_of_every_mark():
    s = slot_of(ROWS)
    assert s["kind"] == "tracks" and s["keys"] == list(FOUR) and s["by"] == "ai" and s["stage"] == "final" and s["source"] == "model"
    assert s["teacher"] == {"engine": "claude_cli", "model": "sonnet", "label": "Sonnet"}
    assert [m["i"] for m in s["msgs"]] == list(range(1, len(ROWS) + 1)) and all(m["read"] and m["kind"] == "text" for m in s["msgs"])
    assert {m["label"] for m in s["msgs"]} == {"P1", "P2"}
    assert s["conf"]["conflict"] == {i: 3 for i, (_w, t) in enumerate(ROWS, 1) if RULES["conflict"](t)}
    assert s["answers"] == {k: {} for k in FOUR}


def test_the_slot_is_not_made_without_the_hook_and_the_result_does_not_change():
    model = PretendModel(tracks=reads_as_entries(RULES)); plain = pipeline.run(chat(ROWS), request(["conflict"]), model, None, None, None)
    model2 = PretendModel(tracks=reads_as_entries(RULES)); model2.teach = {}; kept = pipeline.run(chat(ROWS), request(["conflict"]), model2, None, None, None)
    assert model2.teach and not hasattr(model, "teach")
    strip = lambda r: {k: v for k, v in r.items() if k != "summary"} | {"summary": {k: v for k, v in r["summary"].items() if k != "speed"}}
    assert strip(plain) == strip(kept) and set(plain) == set(kept)                                       # the result has the same keys and values with and without the slot


def test_only_the_messages_that_were_read_are_kept_with_the_three_lines_before():
    rows = ROWS * 4                                                                                      # 156 messages: five windows
    model = PretendModel(tracks=reads_as_entries(RULES)); model.teach = {}
    model.fail = {}
    pipeline.run(chat(rows), request(["conflict"]), model, None, None, None)
    assert len(model.teach["msgs"]) == len(rows)


def test_a_message_set_aside_is_never_in_the_slot_as_text():
    rows = [("Sam", "You never listen to me."), ("Alex", "I will kill you."), ("Sam", "Stop blaming me."), ("Alex", "Okay.")] * 6
    s = slot_of(rows, ["conflict"])
    aside = [m for m in s["msgs"] if m["kind"] == "withheld"]
    assert aside and all(m["text"] == "[message withheld]" and not m["read"] for m in aside) and "kill" not in json.dumps(s)


def test_the_slot_never_holds_a_name_a_contact_or_a_danger_line():
    s = slot_of(RAW_CHAT, ["conflict", "passive"])
    assert not [x for x in PRIVATE if x in json.dumps(s)]
    assert "[email]" in json.dumps(s) and "[phone]" in json.dumps(s) and "[link]" in json.dumps(s) and "[name]" in json.dumps(s)


def test_the_masker_is_built_from_the_scoped_messages_not_the_whole_upload():
    mask = TT.make_masker([{"who": "Ted", "text": "hello"}, {"who": "Marla", "text": "hi"}])
    assert mask("Ted, you never listen") == "[name], you never listen" and "P1" not in mask("Marla said so")
    assert mask("My code is P7 and Kenji wrote it") .count("P7") == 1                                       # a P label the author wrote stays as written


def test_a_pasted_block_is_only_a_marker():
    rows = [("Sam", "You never listen to me."), ("Alex", "Okay."), ("Sam", "Stop blaming me.")] * 6
    msgs = chat(rows); msgs[3]["pasted"] = True; msgs[3]["text"] = "THE PASTED ARTICLE SAYS SOMETHING LONG"
    model = PretendModel(tracks=reads_as_entries(RULES)); model.teach = {}
    pipeline.run(msgs, request(["conflict"]), model, None, None, None)
    assert "PASTED ARTICLE" not in json.dumps(model.teach) and any(m["kind"] == "pasted" and m["text"] == "[pasted text]" for m in model.teach["msgs"])


def test_the_keep_hook_never_ends_a_run():
    class Broken:
        track_found = [{"read": {1}, "marks": {"conflict": set()}}]; track_conf = {}
        @property
        def track_info(self): raise RuntimeError("boom")
    sink: dict = {}; TT.keep(sink, [], [], Broken(), ["conflict"]); assert sink == {}


# ---- the examples ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_an_example_is_system_user_assistant_with_the_apps_own_prompts():
    s = slot_of(ROWS); b = made(s)
    e = (b["train"] + b["valid"] + b["eval"])[0]
    assert [m["role"] for m in e["messages"]] == ["system", "user", "assistant"]
    assert e["messages"][0]["content"] == A.system_prompt(FOUR)
    user = e["messages"][1]["content"]
    assert user.startswith("Here is part of a chat.") and "CONVERSATION START" in user and re.search(r"Read the messages from \[\d+\] to \[\d+\]", user)
    assert set(e["meta"]) == {"id", "chat", "kind", "task", "keys", "label", "marks", "teacher", "prompt", "system", "format"} and e["meta"]["format"] == TT.FORMAT and e["meta"]["kind"] == "tracks" and e["meta"]["task"] == "tracks"
    assert e["meta"]["prompt"] == hashlib.sha256(Path(A.__file__).read_bytes()).hexdigest()[:16] == b["manifest"]["prompt"]["tracks_ai"]
    assert e["meta"]["chat"] == CODE[:8] and "_quotes" not in TT.line(e) and "_marks" not in TT.line(e)


def test_every_answer_reads_back_to_the_same_marks_through_the_apps_own_validate():
    s = slot_of(ROWS); n = 0
    for sw in (TT.screen(w) for w in TT.windows(s)):
        ans = TT.answer_json(s, sw); raw = json.loads(ans); assert list(raw) == ["seen", "r"] and raw["seen"] == max(sw["read"]) and ans == json.dumps(raw, separators=(",", ":"))
        read, marks = A.validate(raw, sw["read"], s["keys"])
        assert read == set(sw["read"])
        for k in s["keys"]: assert marks[k] == {x for x in sw["read"] if s["conf"][k].get(x, 0) >= 2}
        n += 1
    assert n == 2


def test_the_answer_has_an_entry_for_every_line_from_the_first_to_the_last_message_to_read():
    s = slot_of(ROWS, ["conflict"]); sw = TT.screen(TT.windows(s)[0]); raw = json.loads(TT.answer_json(s, sw))
    assert [x["n"] for x in raw["r"]] == [x["n"] for x in sw["lines"] if min(sw["read"]) <= x["n"] <= max(sw["read"])]
    assert all(set(x) == {"n", "t"} and all(set(t) == {"k", "c"} for t in x["t"]) for x in raw["r"])


def test_a_message_never_gets_more_than_three_tracks_and_a_mark_below_two_is_no_mark():
    s = slot_of(ROWS, ["conflict", "escalation", "moral", "passive"]); s["keys"] = list(T.KEYS)               # marks_of is a pure function: the order of the five tracks decides which three win
    s["conf"] = {k: {1: 3 if k != "passive" else 1, 2: 2} for k in s["keys"]}
    assert TT.marks_of(s, 1) == {"conflict": 3, "escalation": 3, "empathy": 3} and TT.marks_of(s, 2) == {"conflict": 2, "escalation": 2, "empathy": 2}
    assert TT.marks_of(s, 3) == {}


def test_the_windows_fit_the_local_models_budget_and_every_read_message_is_in_one():
    long_rows = [("Sam" if i % 2 else "Alex", "You never listen to me and that is not fair at all. " * 6) for i in range(60)]
    s = slot_of(long_rows, ["conflict"]); wins = TT.windows(s, A.CHARS["ollama"])
    reads = [n for w in wins for n in w["read"]]
    assert sorted(reads) == sorted(m["i"] for m in s["msgs"] if m["read"]) and len(set(reads)) == len(reads)
    assert len(wins) > len(A.make_windows([{"i": m["i"], "label": m["label"], "text": m["text"], "hand": False} for m in s["msgs"]], budget=A.CHARS["claude_cli"])) - 1
    for w in wins: assert sum(12 + len(m["text"]) for m in w["msgs"]) <= A.CHARS["ollama"] + 12 + 420


def test_an_example_that_would_not_fit_the_sequence_length_is_left_out_and_counted():
    s = slot_of(ROWS, ["conflict"]); monkey_len = TT.MAX_TOKENS
    try:
        TT.MAX_TOKENS = 100; b = made(s, side="train")
    except TT.Refused as e: assert e.code == "nothing_to_teach"
    else: raise AssertionError("expected a refusal")
    finally: TT.MAX_TOKENS = monkey_len


def test_nothing_private_is_in_any_example_or_in_the_manifest():
    s = slot_of(RAW_CHAT, ["conflict", "passive"]); b = made(s, side="train")
    assert not [x for x in PRIVATE if x in texts(b)]
    assert "[message withheld]" in texts(b)
    assert not re.search(r"\b\w+@\w+\.\w+\b", texts(b)) and not re.search(r"https?://", texts(b))


def test_a_line_the_hand_off_screen_holds_is_withheld_and_its_mark_is_dropped():
    rows = [("Sam", "You never listen to me."), ("Alex", "Fine."), ("Sam", "Stop it."), ("Alex", "Okay then.")] * 6
    s = slot_of(rows, ["conflict"])
    target = next(m for m in s["msgs"] if m["text"] == "Stop it.")
    target["text"] = "I will kill you if you say that again."                                              # the older screen of the run let it through: the screen at the export does not
    b = made(s, side="train"); allt = json.dumps(b["train"])
    assert "kill you" not in allt
    e = next(x for x in b["train"] if f"[{target['i']}] " in x["messages"][1]["content"])
    assert f"[{target['i']}] P1: [message withheld]" in e["messages"][1]["content"]
    entry = next(x for x in json.loads(e["messages"][2]["content"])["r"] if x["n"] == target["i"]); assert entry["t"] == []


def test_the_teacher_is_named_in_the_manifest_with_the_label_source_and_the_masking():
    b = made(slot_of(ROWS, incognito=True), side="train"); m = b["manifest"]
    assert m["teacher"] == {"engine": "claude_cli", "model": "sonnet", "label": "Sonnet"} and m["label_source"] == "model" and m["teacher_saw_masked_text"] is True
    assert m["format"] == TT.FORMAT and m["kind"] == "tracks" and datetime.strptime(m["created_at"], "%Y-%m-%dT%H:%M:%SZ")
    assert made(slot_of(ROWS), side="train")["manifest"]["teacher_saw_masked_text"] is False
    assert {"train", "valid", "eval", "windows_seen", "checked", "dropped", "chats"} <= set(m["counts"]) and m["counts"]["train"] == 2


# ---- the checks of a person -----------------------------------------------------------------------------------------------------------------------------------------------------------

def test_right_keeps_wrong_removes_add_puts_a_clear_mark():
    s = slot_of(ROWS, ["conflict"]); marked = sorted(s["conf"]["conflict"])[0]; unmarked = next(m["i"] for m in s["msgs"] if m["i"] not in s["conf"]["conflict"])
    assert TT.label_of(s, "conflict", marked) == 3
    TT.set_answer(s, "conflict", marked, "right"); assert TT.label_of(s, "conflict", marked) == 3
    TT.set_answer(s, "conflict", marked, "wrong"); assert TT.label_of(s, "conflict", marked) == 0
    TT.set_answer(s, "conflict", unmarked, "add"); assert TT.label_of(s, "conflict", unmarked) == 3
    TT.set_answer(s, "conflict", unmarked, None); assert TT.label_of(s, "conflict", unmarked) == 0
    b = made(s, side="train"); assert b["manifest"]["label_source"] == "model+person" and b["manifest"]["counts"]["checked"] == {"right": 0, "wrong": 1, "not_sure": 0, "add": 0}


def test_a_changed_answer_changes_the_file_and_says_model_plus_person():
    s = slot_of(ROWS, ["conflict"]); marked = sorted(s["conf"]["conflict"])[0]
    before = made(s, side="train")
    TT.set_answer(s, "conflict", marked, "wrong"); after = made(s, side="train")
    assert before["train"] != after["train"] and after["manifest"]["label_source"] == "model+person" and after["manifest"]["counts"]["checked"] == {"right": 0, "wrong": 1, "not_sure": 0, "add": 0}
    assert before["manifest"]["label_source"] == "model" and any(e["meta"]["label"] == "model+person" for e in after["train"])
    e = next(x for x in after["train"] if marked in [r["n"] for r in json.loads(x["messages"][2]["content"])["r"]])
    assert [r["t"] for r in json.loads(e["messages"][2]["content"])["r"] if r["n"] == marked] == [[]]


def test_not_sure_drops_the_whole_window_everywhere():
    s = slot_of(ROWS, ["conflict"]); first = TT.windows(s)[0]["read"][0]
    TT.set_answer(s, "conflict", first, "not_sure")
    b = made(s, side="train")
    assert len(b["train"]) == 1 and b["manifest"]["counts"]["dropped"]["not_sure"] == 1
    assert not any(f"[{first}] P" in e["messages"][1]["content"] for e in b["train"])
    b2 = made(s, side="eval"); assert len(b2["eval"]) == 1


def test_only_a_fitting_answer_is_allowed():
    s = slot_of(ROWS, ["conflict"]); marked = sorted(s["conf"]["conflict"])[0]; unmarked = next(m["i"] for m in s["msgs"] if m["i"] not in s["conf"]["conflict"])
    assert TT.allowed(s, "conflict", marked, "right") and TT.allowed(s, "conflict", marked, "wrong") and TT.allowed(s, "conflict", marked, "not_sure") and not TT.allowed(s, "conflict", marked, "add")
    assert TT.allowed(s, "conflict", unmarked, "add") and TT.allowed(s, "conflict", unmarked, "not_sure") and not TT.allowed(s, "conflict", unmarked, "right")
    assert not TT.allowed(s, "passive", marked, "right") and not TT.allowed(s, "conflict", 9999, "add") and not TT.allowed(s, "conflict", marked, "maybe")


def test_the_sample_to_check_is_likely_first_then_a_few_clear_then_unmarked_and_is_the_same_each_time():
    s = slot_of(ROWS * 3, ["conflict"])
    for i in list(s["conf"]["conflict"])[:30]: s["conf"]["conflict"][i] = 2 if i % 2 else 3
    rows = TT.rows_for(s, "conflict"); kinds = [k for _n, k in rows]
    assert kinds == sorted(kinds, key=["likely", "clear", "unmarked"].index) and kinds.count("clear") <= TT.CHECK_CLEAR and kinds.count("likely") <= TT.CHECK_LIKELY and kinds.count("unmarked") <= TT.CHECK_UNMARKED
    assert rows == TT.rows_for(s, "conflict") and all((TT.marked(s, "conflict", n)) == (k != "unmarked") for n, k in rows)


def test_the_row_shows_the_masked_lines_that_would_be_written_and_hides_the_strength_until_answered():
    s = slot_of(RAW_CHAT, ["conflict"]); cache: dict = {}; n, kind = TT.rows_for(s, "conflict")[0]
    r = TT.row_view(s, "conflict", n, kind, cache)
    assert r and set(r) == {"n", "marked", "before", "who", "text", "answer"} and r["answer"] is None and not [x for x in PRIVATE if x in json.dumps(r)]
    TT.set_answer(s, "conflict", n, "right" if r["marked"] else "not_sure"); r2 = TT.row_view(s, "conflict", n, kind, cache); assert r2["strength"] in ("likely", "clear", None)


def test_a_message_the_screen_holds_is_not_asked_about():
    s = slot_of(ROWS, ["conflict"]); n = sorted(s["conf"]["conflict"])[0]
    for m in s["msgs"]:
        if m["i"] == n: m["text"] = "I will kill you."
    assert TT.row_view(s, "conflict", n, "clear", {}) is None


def test_the_agreement_shows_only_from_ten_checked_marks_and_never_says_accuracy():
    s = slot_of(ROWS * 2, ["conflict"]); marks = sorted(s["conf"]["conflict"])
    for n in marks[:9]: TT.set_answer(s, "conflict", n, "right")
    assert TT.status_of(s)["tracks"][0]["agreement"] is None
    TT.set_answer(s, "conflict", marks[9], "wrong"); a = TT.status_of(s)["tracks"][0]["agreement"]
    assert a == {"agreed": 9, "of": 10, "text": "You agreed with 9 of 10 marks you checked."} and not re.search(r"accura|verdict|diagnos", json.dumps(TT.status_of(s)), re.I)
    TT.set_answer(s, "conflict", marks[0], "not_sure"); assert TT.status_of(s)["tracks"][0]["agreement"] is None             # not sure is left out: 8 of 9 checked is too few again


# ---- the teacher ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("change,code", [({"by": "rules"}, "word_rules"), ({"stage": "partial"}, "first_look"), ({"teacher": {"engine": "openai", "model": "gpt-5", "label": "GPT-5"}}, "not_claude"),
                                          ({"teacher": {"engine": "ollama", "model": "qwen2.5:32b", "label": "qwen2.5:32b"}}, "local_teacher")])
def test_these_runs_cannot_teach(change, code):
    s = {**slot_of(ROWS, ["conflict"]), **change}
    r = TT.refusal(s); assert r and r.code == code and len(r.text.split(".")[0].split()) <= 30
    with pytest.raises(TT.Refused) as e: made(s)
    assert e.value.code == code


def test_claude_through_the_api_may_teach_and_a_local_teacher_needs_a_checked_answer():
    assert TT.refusal(slot_of(ROWS, ["conflict"], engine="anthropic")) is None
    s = {**slot_of(ROWS, ["conflict"]), "teacher": {"engine": "ollama", "model": "qwen2.5:32b", "label": "qwen2.5:32b"}}
    marked = sorted(s["conf"]["conflict"])[0]; TT.set_answer(s, "conflict", marked, "right")
    assert TT.refusal(s) is None
    b = made(s, side="train")                                                                           # only the window that holds a checked message is written
    assert len(b["train"]) == 1 and b["manifest"]["counts"]["dropped"]["unchecked_local"] == 1 and b["manifest"]["teacher"]["engine"] == "ollama"


# ---- the split ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def code_for(side: str, k: int = 0) -> str:
    """A chat code that goes to `side`: the first 8 digits decide the held-back test, the next 8 the valid slice."""
    held = 5 if side == "eval" else 50
    valid = 5 if side == "valid" else 50
    return f"{(100 * k + held):08x}{(100 * k + valid):08x}"


def test_the_side_of_a_chat_comes_from_its_code_alone_and_uses_two_parts_of_it():
    assert [TT.side_of(code_for(s, 7)) for s in ("eval", "valid", "train")] == ["eval", "valid", "train"]
    assert TT.side_of("zzzz") == "eval"                                                                 # a code that cannot be read is held back: never taught
    for _ in range(3): assert TT.side_of(code_for("valid", 3)) == "valid"
    held = sum(TT.side_of(hashlib.sha256(str(i).encode()).hexdigest()[:16]) == "eval" for i in range(2000)); assert 200 < held < 400      # about 15 in 100


def test_a_whole_chat_goes_to_one_side_and_never_to_two():
    s = slot_of(ROWS * 4, ["conflict"])
    for side in ("eval", "valid", "train"):
        b = made(s, code=code_for(side)); sizes = {k: len(b[k]) for k in ("train", "valid", "eval")}
        assert sizes[side] > 0 and sum(v for k, v in sizes.items() if k != side) == 0
        assert b["manifest"]["counts"]["chats"] == {side: 1}


def test_a_training_window_that_shares_a_long_quote_with_a_held_back_one_is_left_out():
    a = slot_of(ROWS, ["conflict"]); b = slot_of(ROWS, ["conflict"])
    built = TT.build([{**a, "code": code_for("eval")}, {**b, "code": code_for("train")}])
    assert len(built["eval"]) == 2 and built["train"] == [] and built["manifest"]["counts"]["dropped"]["shared_quote"] == 2
    other = [("Kim", "Please send the budget before the meeting on Thursday afternoon."), ("Lee", "I disagree, that is not what we agreed at all, stop saying it.")] * 12
    c = slot_of(other, ["conflict"]); built2 = TT.build([{**a, "code": code_for("eval")}, {**c, "code": code_for("train")}])
    assert len(built2["train"]) == 1 and len(built2["eval"]) == 2
    quotes = lambda ex: {RX.quote_key(q) for e in ex for q in e["_quotes"]} - {None}
    assert not quotes(built2["train"]) & quotes(built2["eval"])


def test_nothing_to_teach_is_refused_and_a_few_windows_say_so_plainly():
    s = slot_of(ROWS, ["conflict"]); s["msgs"] = [m for m in s["msgs"] if False]
    with pytest.raises(TT.Refused) as e: made(s)
    assert e.value.code == "nothing_to_teach"
    b = made(slot_of(ROWS, ["conflict"]), side="train"); assert b["manifest"]["note"] == "2 windows. Teaching a model usually needs many hundreds. Keep these files and add the ones from other runs."
    assert TT.few_text(1).startswith("1 window.")


def test_the_registry_has_the_tracks_kind_and_takes_another():
    assert "tracks" in TT.KINDS and callable(TT.KINDS["tracks"]["windows"])
    TT.register("probe", {"label": "Probe"})
    try: assert TT.KINDS["probe"] == {"label": "Probe"}
    finally: TT.KINDS.pop("probe")


# ---- the files and their rights -------------------------------------------------------------------------------------------------------------------------------------------------------

def mode(p) -> int:
    return stat.S_IMODE(os.stat(p).st_mode)


def test_the_files_are_written_with_private_rights_in_the_exports_folder():
    b = made(slot_of(ROWS * 4, ["conflict"]), side="train"); w = TT.write(b, now=datetime(2026, 11, 3, 10, 0, 0))
    folder = Path(w["folder"]); assert folder.parent == RS.exports_dir() and re.match(r"^\d{8}-\d{6}", folder.name) and mode(folder) == 0o700
    assert sorted(w["files"]) == sorted(["train.jsonl", "valid.jsonl", "eval.jsonl", "manifest.json", "README.txt", "Modelfile.example"])
    for n in w["files"]: assert mode(folder / n) == 0o600
    lines = (folder / "train.jsonl").read_text().splitlines(); assert len(lines) == len(b["train"]) and all(set(json.loads(x)) == {"messages", "meta"} for x in lines)
    assert (folder / "valid.jsonl").read_text() == "" and json.loads((folder / "manifest.json").read_text())["counts"]["train"] == len(lines)
    assert RX.list_exports()[0]["counts"] == {"train": len(lines), "eval": 0}                              # the review page lists these folders too


def test_the_howto_and_the_modelfile_say_what_was_not_run_and_what_to_do():
    text = TT.guide_text(); mf = TT.MODELFILE_TEXT
    for must in ("--max-seq-length 4096", "--mask-prompt", "ollama create ptb-tracks", "fuse", "Nothing in this how-to was run", "eval.jsonl", "never share", "Anthropic's terms may limit using Claude's answers to train another model. Read them before you train.",
                 "Other people in the chat may not have agreed to this", "Which AI reads the tracks", "join the train.jsonl files"):
        assert must.lower() in text.lower(), must
    assert "FROM qwen2.5:32b" in mf and "ADAPTER ./adapter" in mf and "PARAMETER temperature 0" in mf and not re.search(r"^SYSTEM", mf, re.M)
    assert not re.search(r"accuracy|verdict|diagnos|toxic person|precision|recall|kappa|threshold", text + mf, re.I)
    for sent in re.split(r"(?<=[.!?])\s+", re.sub(r"\n\s*", " ", text)): assert len(sent.split()) <= 40 or "Command" in sent, sent


def test_delete_all_removes_the_teaching_files_and_leaves_a_file_of_your_own():
    w = TT.write(made(slot_of(ROWS * 4, ["conflict"]), side="train")); folder = Path(w["folder"]); mine = folder / "my-notes.txt"; mine.write_text("mine")
    gone = RS.store.delete_all()
    assert gone["exports"] == 0 and mine.read_text() == "mine" and not [x for x in folder.iterdir() if x.name != "my-notes.txt"]
    w2 = TT.write(made(slot_of(ROWS * 4, ["conflict"]), side="train")); assert RS.store.delete_all()["exports"] == 1 and not Path(w2["folder"]).exists()


def test_the_chat_code_makes_the_review_file_only_when_asked_and_is_stable():
    assert RS.store.chat_code(b"chat:one") is None and not RS.db_path().exists()
    a = RS.store.chat_code(b"chat:one", create=True); assert RS.db_path().exists() and mode(RS.db_path()) == 0o600
    assert a == RS.store.chat_code(b"chat:one") == RS.store.chat_code(b"chat:one", create=True) and a != RS.store.chat_code(b"chat:two") and len(a) == RS.RUN_HASH_CHARS and "one" not in a
    assert RS.store.count() == 0 and not RS.store.consent_given()                                           # a code is not a review and gives no consent
    assert "valid.jsonl" in RS.EXPORT_FILES


def test_tracks_ai_is_not_touched():
    assert hashlib.sha256(Path(A.__file__).read_bytes()).hexdigest().startswith("6ef2fececcb728db")


# ---- the offline tool, from made-up chats ---------------------------------------------------------------------------------------------------------------------------------------------------

SETS = Path(__file__).resolve().parent / "track_ai_sets"


def small_set(src: str, name: str, tmp_path, count: int) -> str:
    d = json.loads((SETS / src).read_text(encoding="utf-8")); d["chats"] = d["chats"][:count]; p = tmp_path / name; p.write_text(json.dumps(d), encoding="utf-8"); return str(p)


def test_the_offline_tool_makes_the_same_format_from_the_gold_labels(tmp_path, capsys):
    import track_teach
    FOUR = [k for k in T.KEYS if k != "empathy"]
    train = small_set("dev2.json", "dev.json", tmp_path, 10); ev = small_set("final2.json", "fin.json", tmp_path, 3); lang = small_set("lang.json", "lang.json", tmp_path, 2)
    out = tmp_path / "out"
    assert track_teach.main([train, "--eval", ev, "--eval-lang", lang, "--labels", "gold", "--out", str(out)]) == 0
    m = json.loads((out / "manifest.json").read_text()); c = m["counts"]
    assert sorted(p.name for p in out.iterdir()) == sorted(["train.jsonl", "valid.jsonl", "eval.jsonl", "eval_lang.jsonl", "manifest.json", "README.txt", "Modelfile.example"])
    assert c["train"] + c["valid"] > 0 and c["valid"] > 0 and c["eval"] == len((out / "eval.jsonl").read_text().splitlines()) and c["eval_lang"] == len((out / "eval_lang.jsonl").read_text().splitlines()) > 0
    assert m["label_source"] == "gold" and m["offline"] is True and m["eval_label_source"] == "gold" and m["sets"] == {"train": "dev2", "eval": "final2", "eval_lang": "lang"}
    assert all(mode(p) == 0o600 for p in out.iterdir()) and mode(out) == 0o700
    text = (out / "README.txt").read_text(); assert "MADE-UP chats" in text and "gold labels of the AI helpers" in text and "No person checked" in text and "eval.jsonl once for each trained model" in text
    assert not re.search(r"kappa|accuracy|verdict", text, re.I)
    for f in ("train", "valid", "eval", "eval_lang"):
        for ln in (out / f"{f}.jsonl").read_text().splitlines():
            e = json.loads(ln); assert [x["role"] for x in e["messages"]] == ["system", "user", "assistant"] and e["messages"][0]["content"] == A.system_prompt(FOUR)          # the four tracks the Tracks pass reads (Empathy has its own pass)
            user = e["messages"][1]["content"]; nums = [int(x) for x in re.findall(r"^\[(\d+)\] P\d: ", user, re.M)]; lo, hi = map(int, re.search(r"from \[(\d+)\] to \[(\d+)\]", user).groups())
            read, _marks = A.validate(json.loads(e["messages"][2]["content"]), [n for n in nums if lo <= n <= hi], FOUR); assert read
    train_chats = {json.loads(l)["meta"]["chat"] for f in ("train", "valid") for l in (out / f"{f}.jsonl").read_text().splitlines()}
    assert train_chats.isdisjoint({json.loads(l)["meta"]["chat"] for l in (out / "eval.jsonl").read_text().splitlines()})            # a chat is never on both sides
    assert not set(json.loads(l)["meta"]["chat"] for l in (out / "train.jsonl").read_text().splitlines()) & set(json.loads(l)["meta"]["chat"] for l in (out / "valid.jsonl").read_text().splitlines())


def test_the_gold_labels_map_votes_three_and_two_to_confidence_three_and_two():
    import track_teach
    chat_ = {"id": "x", "messages": [{"n": 1, "who": "A", "text": "hi", "votes": {"conflict": 3, "passive": 2, "moral": 1, "escalation": 0}, "gold": ["conflict", "passive"]}]}
    assert track_teach.gold_conf(chat_, ["conflict", "passive", "moral", "escalation"]) == {"conflict": {1: 3}, "passive": {1: 2}, "moral": {}, "escalation": {}}


def test_the_offline_tool_takes_the_marks_of_a_teacher_file_and_keeps_the_gold_for_the_eval(tmp_path):
    import track_teach
    train = small_set("dev2.json", "dev.json", tmp_path, 6); ev = small_set("final2.json", "fin.json", tmp_path, 2)
    d = json.loads(Path(train).read_text()); rows = [{"chat": ch["id"], "n": m["n"], "conf": {"conflict": 3 if m["n"] % 5 == 0 else 0, "passive": 1}} for ch in d["chats"] for m in ch["messages"] if m["n"] % 2]
    f = tmp_path / "teacher.json"; f.write_text(json.dumps({"rows": rows}))
    out = tmp_path / "out"; assert track_teach.main([train, "--eval", ev, "--labels", str(f), "--out", str(out)]) == 0
    m = json.loads((out / "manifest.json").read_text()); assert m["label_source"] == "file" and m["eval_label_source"] == "gold" and "teacher file teacher.json" in (out / "README.txt").read_text()
    for ln in (out / "train.jsonl").read_text().splitlines() + (out / "valid.jsonl").read_text().splitlines():
        raw = json.loads(json.loads(ln)["messages"][2]["content"]); assert all(x["n"] % 2 for x in raw["r"] if x["t"]) and all(t["k"] == "conflict" and t["c"] == 3 for x in raw["r"] for t in x["t"])   # c=1 marks are no marks


def test_the_offline_tool_needs_out_and_writes_nowhere_else_and_will_not_overwrite(tmp_path, capsys):
    import track_teach
    train = small_set("dev2.json", "dev.json", tmp_path, 3)
    with pytest.raises(SystemExit): track_teach.main([train, "--labels", "gold"])
    out = tmp_path / "o"; assert track_teach.main([train, "--labels", "gold", "--out", str(out)]) == 0
    assert track_teach.main([train, "--labels", "gold", "--out", str(out)]) == 2 and not RS.exports_dir().exists() and not RS.db_path().exists()


def test_the_offline_tool_uses_no_network_and_never_the_real_claude():
    src = (Path(__file__).resolve().parent / "track_teach.py").read_text(encoding="utf-8")
    assert not re.search(r"\b(httpx|requests|urllib|socket|subprocess|claude_cli|make_caller|ask_json)\b", src.split('"""', 2)[2])
