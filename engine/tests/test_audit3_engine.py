"""Wave 3, the "engine_run" owner: an answer made of a code fence and blank space no longer freezes the server, the prompt's own pattern example is no longer a real pattern in disguise (and a real
pattern equal to it is no longer thrown away), the Promises word list tells a promise from the same words used otherwise, the check keeps the error codes, and a Stop is felt within a fraction of a second
also when the messages are long. Made-up text only; no real model, no real `claude`.

  RUN2-01    the fence expressions were cubic in a run of blank space; every other expression that reads a model answer or an uploaded message is linear too (tests with a time limit, in a child process)
  RUN2-06    the example of the pattern prompt cites message numbers no chat has; a copy of it is refused whatever its spacing, a real pattern on messages 3 to 7 is kept (V2-REG-PAT)
  RUN2-04/05 words of promise: "I'll keep my promise this time, tomorrow at ten" is a promise, "He left soon after the meeting" is not (five sets of lines, written before the rules were run on them)
  RUN2-07    verify.Checks keeps the error codes of the checks that failed
  RUN2-08    the word rules look at Stop every LOOK_CHARS characters as well as every LOOK_EVERY messages
"""
import asyncio, collections, json, os, random, re, select, signal, time

import pytest

import audit3_promise_lines as L
from ptb_app import callers, config, pattern_detect as pd, pattern_lexicon as lex, patterns_ai as pai, pipeline, verify
from test_claude_cli import FakeProc, fake                                    # the fake process and its fixture
from test_engine_equivalence import sample_messages
from test_patterns_ai import NAMES, prepared_for, window_of

SYS = verify.system_prompt("screening")
USER = "CLAIM: x\nCHAT START\n*[5] P1: hello\n [6] P2: hi\nCHAT END"


# ---- a child process with a time limit: a cubic expression would run for hours on the old code, so the test fails in seconds instead ------------------------------------------------------------------

def timed(fn, *args, kill_after: float = 4.0):
    """Runs fn(*args) in a forked child and returns the seconds it took, or None when it was still running after `kill_after` seconds (the child is killed)."""
    if not hasattr(os, "fork"): pytest.skip("needs fork")
    r, w = os.pipe(); pid = os.fork()
    if pid == 0:
        try:
            os.close(r); t0 = time.perf_counter()
            try: fn(*args)
            except BaseException: pass
            os.write(w, repr(time.perf_counter() - t0).encode())
        finally: os._exit(0)
    os.close(w)
    try:
        if select.select([r], [], [], kill_after)[0]:
            data = os.read(r, 64); return float(data) if data else None
        os.kill(pid, signal.SIGKILL); return None
    finally:
        os.close(r); os.waitpid(pid, 0)


# ---- RUN2-01: blank space after a code fence --------------------------------------------------------------------------------------------------------------------------------------------------------

def _answering(text):
    async def caller(system, user, model, schema): return text, {"done_reason": "stop"}
    return caller


def _all_readers(text):
    """Every way an answer is read, one after the other. Returns nothing."""
    callers._clean_json_text(text, SYS, USER); callers._clean_json_text(text); callers.is_copy(text, SYS, USER); callers._final_text(text, SYS, True, USER); callers._final_text(text, SYS, False, USER)
    callers.loads_loose(text, SYS, USER); callers.loads_loose(text); asyncio.run(callers.ask_json(_answering(text), "m", SYS, USER, None, 30.0))
    out, _ = callers._final_text(text, SYS, True, USER); callers.is_copy(out, SYS, USER); asyncio.run(callers.ask_json(_answering(out), "m", SYS, USER, None, 30.0))          # the way the real callers hand an answer on


def hostile(n):
    return {
        "fence + spaces": "```json" + " " * n + "x", "fence + newlines": "```\n" + "\n" * n + "x", "fence + CRLF": "```json" + "\r\n" * (n // 2), "fence + tabs + fence": "```json" + "\t" * n + "```x",
        "fence + em-spaces": "```json" + " " * n + "x", "fence + no-break spaces": "```" + " " * n + "x", "spaces + fence": " " * n + "```", "fence + spaces + fence + spaces": "```" + " " * n + "```" + " " * n,
        "backticks": "`" * n, "many fences": "```" * (n // 3), "open braces": "{" * n, "open brackets": "[" * n, "nested objects": '{"a":' * (n // 5), "quotes": '"' * n, "unterminated string": '{"a": "' + "x" * n,
        "unfinished lists, then numbers": "[" * 40 + "1," * (n // 2), "json then blanks": '{"a": 1}' + " " * n, "blanks then json": " " * n + '{"a": 1}', "commas and blanks": ", " * (n // 2) + "}",
        "words": "word " * (n // 5), "fence, braces, blanks": "```json\n{" + " " * n,
    }


SHAPES = sorted(hostile(10))


@pytest.mark.parametrize("n", [2_000, 20_000, 200_000])
@pytest.mark.parametrize("shape", SHAPES)
def test_an_answer_of_blank_space_quotes_braces_or_backticks_is_read_in_a_fraction_of_a_second(shape, n):
    text = hostile(n)[shape]; took = timed(_all_readers, text)
    assert took is not None and took < 0.3, f"{shape} x {n}: {took}"


def test_the_exact_answer_that_froze_the_server_is_refused_at_once(fake):
    text = "```json" + " " * 20_000 + "x"                                                                          # a fence, blank space and one letter: 4 seconds for 2,000 spaces before, hours for 20,000
    fake.make = staticmethod(lambda: FakeProc(answer=text))

    def run():
        out, meta = asyncio.run(callers.ClaudeCliCaller()(SYS, USER, "haiku", None)); assert out in ("", text.strip(), "x") or len(out) < 40
        a = asyncio.run(callers.ask_json(callers.ClaudeCliCaller(), "haiku", SYS, USER, None, 30.0)); assert not a.ok and a.reason in ("not_json", "empty")
    took = timed(run); assert took is not None and took < 0.5, took


_OLD_WHOLE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.S)                                         # the expressions that were replaced: kept here as the measure of what they did
_OLD_ANY = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.S)
_ATOMS = ["```", "```json", "json", " ", "  ", "\n", "\t", "\r\n", " ", "{", "}", "[", "]", '"', ",", ":", "a", "1", "x ", '{"a": 1}', "[1]", "[1, 2,]", "Here:", " thanks", "`", "``", "````", "JSON", "```JSON"]


def test_the_string_code_cuts_a_fence_exactly_where_the_expressions_did():
    rnd = random.Random(2026); checked = 0
    texts = ["", " ", "```", "``````", "```json```", "```jsonx```", "`````", "```json\n{}\n```", "  ```json\n{\"a\":1}\n```  ", "```\n{\"a\":1}\n```\n```", "a ```{\"a\":1}``` b", "````json\n{}\n```", '{"a":1}```', "```json", "json```"]
    texts += ["".join(rnd.choice(_ATOMS) for _ in range(rnd.choice([1, 2, 3, 4, 5, 6, 8, 12]))) for _ in range(4000)]
    for t in texts:
        m = _OLD_WHOLE.match(t); assert callers._whole_fence(t) == (m.group(1) if m else None), repr(t)
        f = _OLD_ANY.search(t.strip()); assert callers._first_fence(t.strip()) == (f.group(1).strip() if f else None), repr(t)
        checked += 1
    assert checked > 4000


def test_an_answer_is_scanned_once_not_four_to_six_times(monkeypatch):
    seen = collections.Counter(); real = callers._scan

    def counting(text, system="", user=""):
        seen[len(text)] += 1; return real(text, system, user)
    monkeypatch.setattr(callers, "_scan", counting)
    text = 'Here is the answer:\n```json\n{"verdict": "holds", "reason": "no_plain_explanation", "messages": []}\n```\nDone.'
    out, copied = callers._final_text(text, SYS, True, USER); assert not copied and json.loads(out)["verdict"] == "holds" and sum(seen.values()) == 1; seen.clear()
    a = asyncio.run(callers.ask_json(_answering(text), "m", SYS, USER, None, 30.0)); assert a.ok and a.value["verdict"] == "holds" and sum(seen.values()) == 1; seen.clear()
    assert callers.is_copy(text, SYS, USER) is False and sum(seen.values()) == 1


def test_a_text_of_unfinished_openings_costs_a_bounded_time_in_decoding():
    text = "[" * 40 + "1," * 120_000                                                                          # forty openings, each decoded to the end of the text before it failed: about 40 times the work
    took = timed(callers._clean_json_text, text, SYS, USER); assert took is not None and took < 0.3, took
    big_user = ("{" * 30 + '"a": 1,' * 2000 + " ") * 30                                                         # the chat part of a prompt: the same bound
    took = timed(callers._shapes_in, big_user); assert took is not None and took < 0.3, took


def test_an_answer_is_read_only_as_far_as_a_real_answer_can_be_long():
    far = " " * (callers._SCAN_CHARS + 10) + '{"verdict": "holds"}'
    assert callers._clean_json_text(far) != '{"verdict": "holds"}'                                              # past the limit nothing is looked at: a reading, a check or a pattern list is a few thousand characters at most
    assert callers._clean_json_text(' ' * 1000 + '{"verdict": "holds"}') == '{"verdict": "holds"}'


# ---- RUN2-01: the same for every other expression that reads a model answer or an uploaded message --------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("n", [2_000, 20_000, 200_000])
@pytest.mark.parametrize("blank", [" ", "\t", "\n", "\r\n", " ", " ", "\f"])
def test_a_message_number_made_of_blank_space_is_no_number_and_costs_nothing(blank, n):
    s = blank * n
    def run():
        assert pai._num(s) is None and pai._num(s + "5") is None and pai._num("[" + s + "5") is None
        assert pai._strength(s) == 2 and pai._norm(s) == "" and pai.resolve_key(s) is None
        assert verify._message_number(s) is None and verify._message_number(s + "5") is None
        v = verify.validate({"verdict": "weaker", "reason": "other", "messages": [s, "5", s]}, {5}); assert v is not None and v.messages == [5]
    took = timed(run); assert took is not None and took < 0.3, took


def test_a_pattern_answer_full_of_blank_space_is_dropped_at_once():
    window = window_of(prepared_for([("Sam Lee", "Can we?"), ("Alex Rowe", "No."), ("Sam Lee", "Please?"), ("Alex Rowe", "No."), ("Sam Lee", "Please?")]))
    blank = " " * 150_000
    steps = [{"n": blank + "1", "step": "ask"}, {"n": 2, "step": blank}, {"n": 3, "step": "reask"}, {"n": 4, "step": "decline"}, {"n": 5, "step": "reask"}]

    def run():
        for raw in ({"patterns": [{"key": "pressure_loop", "steps": steps, "strength": blank, "counter_evidence": [blank, blank], "note": blank}]}, {"patterns": [{"key": blank, "steps": steps}]},
                    {"patterns": [{"key": "pressure_loop", "steps": steps[:1] * 20, "strength": 2}]}, {"patterns": blank}, blank):
            pai.validate(raw, window, NAMES)
        assert pai.valid_polish({"headline": blank, "paragraph": blank}, {"headline": "x", "paragraph": "y"}, {}) is None
    took = timed(run); assert took is not None and took < 0.3, took


@pytest.mark.parametrize("bad", [float("inf"), float("-inf"), float("nan"), "1" * 5000, "9" * 400, -(10 ** 400), 10 ** 400, True, None, [1], {"n": 1}])
def test_a_message_number_or_strength_that_is_not_a_number_never_raises(bad):
    pai._num(bad); pai._strength(bad); verify._message_number(bad)
    assert pai._num(bad) is None or isinstance(pai._num(bad), int)
    v = verify.validate({"verdict": "weaker", "reason": "other", "messages": [bad, 5]}, {5}); assert v is not None and v.messages == [5]
    window = window_of(prepared_for([("Sam Lee", "Can we?"), ("Alex Rowe", "No."), ("Sam Lee", "Please?"), ("Alex Rowe", "No."), ("Sam Lee", "Please?")]))
    steps = [{"n": 1, "step": "ask"}, {"n": 2, "step": "decline"}, {"n": 3, "step": "reask"}, {"n": 4, "step": "decline"}, {"n": 5, "step": "reask"}]
    got = pai.validate({"patterns": [{"key": "pressure_loop", "steps": steps, "strength": bad, "counter_evidence": [bad]}]}, window, NAMES); assert len(got) == 1 and 1 <= got[0]["strength"] <= 3


def test_a_note_or_a_big_picture_of_thousands_of_characters_is_not_read():
    long_note = "Messages from P1 ask again after each no from P2. " * 40
    window = window_of(prepared_for([("Sam Lee", "Can we?"), ("Alex Rowe", "No."), ("Sam Lee", "Please?"), ("Alex Rowe", "No."), ("Sam Lee", "Please?")]))
    steps = [{"n": 1, "step": "ask"}, {"n": 2, "step": "decline"}, {"n": 3, "step": "reask"}, {"n": 4, "step": "decline"}, {"n": 5, "step": "reask"}]
    got = pai.validate({"patterns": [{"key": "pressure_loop", "steps": steps, "strength": 2, "note": long_note}]}, window, NAMES); assert len(got) == 1 and got[0]["note"] is None
    assert pai.valid_polish({"headline": "x" * 500, "paragraph": "Message 3 asks. " * 200}, {"headline": "x", "paragraph": "y"}, {}) is None


# ---- RUN2-01: the word lists on a hostile message of the longest size a message can have (4,000 characters) ---------------------------------------------------------------------------------------------

HOSTILE_MESSAGES = {
    "dotted words": "a." * 2000, "dashed words": "a-" * 2000, "plus words": "a+" * 2000, "dotted syllables": "ab.cd" * 800, "dotted with digits": "a.1" * 1300, "one cue": "promise " * 500, "one cue, no space": "promise" * 570,
    "i promise": "I promise " * 400, "soon": "soon " * 800, "soon after": "soon after " * 360, "definitely": "definitely " * 360, "trust me": "trust me " * 500, "i swear": "I swear " * 600, "one day": "one day " * 500,
    "next time": "next time " * 400, "as soon as": "as soon as " * 360, "when i'm back": "when I'm back " * 280, "a promise": "a promise " * 400, "my promise": "my promise to you: " * 210, "said": "he said I promise " * 210,
    "done": "done " * 800, "i sent it": "I sent it. " * 400, "letters spaced": " ".join("I promise soon definitely" * 30), "quotes": '" ' * 2000, "article chain": ("the a an his her their its my your our that this " * 80) + " promise",
    "blank run then cue": " " * 3900 + "promise", "cue then blank run": "promise" + " " * 3900, "no sentence end": "can we " * 570, "ed words": "walked " * 570 + "definitely walked", "question marks": "soon? " * 660,
}


@pytest.mark.parametrize("name", sorted(HOSTILE_MESSAGES))
def test_a_hostile_message_of_4000_characters_is_tagged_in_a_fraction_of_a_second(name):
    text = HOSTILE_MESSAGES[name][:config.MAX_TEXT_CHARS]
    took = timed(lambda: [lex.tag(text) for _ in range(3)]); assert took is not None and took / 3 < 0.1, (name, took)


def test_the_expression_that_hides_links_and_emails_is_linear():
    for n in (4_000, 16_000, 64_000):
        s = "a." * (n // 2); took = timed(lex._LINK.sub, " ", s); assert took is not None and took < 0.3, (n, took)            # 64,000 characters took six seconds
    assert lex._LINK.sub("#", "mail me: john.smith+x@mail.example.co.uk or www.example.com/a?b=1 or http://x.y/z end") == "mail me: # or # or # end"
    assert lex.tag("Just found it: john.smith@example.com please send") and "ask" in lex.tag("please send me the file")


def test_text_past_twice_the_longest_message_is_not_tagged_and_a_message_with_thirty_failed_matches_is_not_read_to_the_end():
    assert "promise" not in lex.tag("x " * (lex.MAX_TAG_CHARS // 2 + 10) + "I promise to call you tomorrow.") and "promise" in lex.tag("I promise to call you tomorrow.")
    assert "promise" not in lex.tag("soon after " * 40 + "I promise to call you tomorrow.") and lex.MAX_CUE_TRIES == 30


# ---- RUN2-06 and V2-REG-PAT: the example of the pattern prompt -------------------------------------------------------------------------------------------------------------------------------------------------

def _sample_window():
    prepared = pipeline.prepare(sample_messages()); return {m["i"]: m for m in prepared}, {m["label"]: m["speaker"] for m in prepared}


FITS = [("Sam Lee", "Hello"), ("Alex Rowe", "Hi"), ("Sam Lee", "Can we meet on Friday?"), ("Alex Rowe", "Not this week."), ("Sam Lee", "Please, just one coffee."), ("Alex Rowe", "No, I said not now."),
        ("Sam Lee", "One more try, please?"), ("Alex Rowe", "No.")]                                                  # messages 3 to 7 are P1 P2 P1 P2 P1: a real loop there
NOFIT = FITS[:6] + [("Alex Rowe", "One more try, please?"), ("Sam Lee", "No.")]                                       # message 7 is by the other side: a repair drops it, and what is left no longer looks like the example


def _pat(**over):
    p = {"key": "pressure_loop", "steps": [{"n": n, "step": s} for n, s in pai.EXAMPLE_STEPS], "strength": 2, "counter_evidence": []}; p.update(over); return p


def _forms():
    wrap = lambda p: {"patterns": [p]}; ex = wrap(_pat()); st = pai.EXAMPLE_STEPS
    return {
        "compact": json.dumps(ex, separators=(",", ":")), "indent 2": json.dumps(ex, indent=2), "indent 4": json.dumps(ex, indent=4), "tab indent": json.dumps(ex, indent="\t"), "sorted keys": json.dumps(ex, sort_keys=True),
        "keys reversed": json.dumps({"patterns": [dict(reversed(list(_pat().items())))]}), "blanks inside": json.dumps(ex).replace(",", " , ").replace(":", " : "), "fenced": "```json\n" + json.dumps(ex, indent=2) + "\n```",
        "text before": "Here is my answer:\n" + json.dumps(ex), "text after": json.dumps(ex) + "\nHope that helps!", "CRLF": json.dumps(ex, indent=2).replace("\n", "\r\n"), "BOM": "﻿" + json.dumps(ex),
        "trailing comma": json.dumps(ex).replace("}]}", "},]}"), "bare list": json.dumps([_pat()]), "key result": json.dumps({"result": [_pat()]}), "key items": json.dumps({"items": [_pat()]}), "single pattern": json.dumps(_pat()),
        "pairs": json.dumps(wrap(_pat(steps=[[n, s] for n, s in st]))), "message key": json.dumps(wrap(_pat(steps=[{"message": n, "step": s} for n, s in st]))), "number key": json.dumps(wrap(_pat(steps=[{"number": n, "step_key": s} for n, s in st]))),
        "string numbers": json.dumps(wrap(_pat(steps=[{"n": str(n), "step": s} for n, s in st]))), "bracket numbers": json.dumps(wrap(_pat(steps=[{"n": f"[{n}]", "step": s} for n, s in st]))),
        "hash numbers": json.dumps(wrap(_pat(steps=[{"n": f"#{n}", "step": s} for n, s in st]))), "float numbers": json.dumps(wrap(_pat(steps=[{"n": float(n), "step": s} for n, s in st]))),
        "step labels": json.dumps(wrap(_pat(steps=[{"n": n, "step": {"ask": "Asks", "decline": "Says no or not now", "reask": "Asks again"}[s]} for n, s in st]))),
        "role names": json.dumps(wrap(_pat(steps=[{"n": n, "step": "the one asking" if s != "decline" else "the one answering"} for n, s in st]))),
        "pattern name": json.dumps(wrap(_pat(key="Pressure loop after a no"))), "upper key": json.dumps(wrap(_pat(key="PRESSURE_LOOP"))), "extra note": json.dumps(wrap(_pat(note="Messages from P1 ask again after each no from P2."))),
        "strength text": json.dumps(wrap(_pat(strength="2"))), "strength float": json.dumps(wrap(_pat(strength=2.0))), "no counter key": json.dumps(wrap({k: v for k, v in _pat().items() if k != "counter_evidence"})),
        "counter null": json.dumps(wrap(_pat(counter_evidence=None))), "twice": json.dumps({"patterns": [_pat(), _pat()]}), "after an empty item": json.dumps({"patterns": [{}, _pat()]}), "strength 3": json.dumps(wrap(_pat(strength=3))),
        "strength 1": json.dumps(wrap(_pat(strength=1))),
    }


def test_the_example_cites_message_numbers_no_chat_has_and_is_what_the_prompt_says():
    assert all(n <= 0 for n, _s in pai.EXAMPLE_STEPS) and len(pai.EXAMPLE_STEPS) == 5
    assert json.loads(pai.EXAMPLE_ANSWER)["patterns"][0]["steps"] == [{"n": n, "step": s} for n, s in pai.EXAMPLE_STEPS]
    assert pai.EXAMPLE_ANSWER in pai.system_prompt() and pai.EXAMPLE_CHAT in pai.system_prompt() and [int(x) for x in re.findall(r"^\[(-?\d+)\]", pai.EXAMPLE_CHAT, re.M)] == [n for n, _s in pai.EXAMPLE_STEPS]
    assert verify.EXAMPLE_ANSWER["messages"] == [0]                                                               # the check prompt does the same


@pytest.mark.parametrize("form", sorted(_forms()))
@pytest.mark.parametrize("chat", ["sample chat", "messages that fit", "messages that do not fit"])
def test_a_copy_of_the_example_is_refused_whatever_its_spacing_and_whatever_the_chat(form, chat):
    if chat == "sample chat": window, names = _sample_window()
    else:
        window = window_of(prepared_for(FITS if chat == "messages that fit" else NOFIT)); names = NAMES
    val, how = callers.loads_loose(_forms()[form])
    assert how == "ok", form
    assert pai.validate(val, window, names) == [], form


def test_a_copy_is_named_as_a_copy_before_anything_is_repaired():
    for chat in ("sample", "nofit"):
        window, names = _sample_window() if chat == "sample" else (window_of(prepared_for(NOFIT)), NAMES)
        for form in ("compact", "indent 2", "keys reversed", "string numbers", "step labels", "pairs"):
            stats = {}; assert pai.validate(callers.loads_loose(_forms()[form])[0], window, names, stats=stats) == [] and stats["rejected"]["example_copy"] == 1, (chat, form)
    stats = {}; pai.validate({"patterns": [_pat(steps=[{"n": 3, "step": "ask"}, {"n": 4, "step": "decline"}, {"n": 5, "step": "reask"}, {"n": 6, "step": "decline"}, {"n": 7, "step": "reask"}])]}, window_of(prepared_for(FITS)), NAMES, stats=stats)
    assert "example_copy" not in stats["rejected"] and stats["kept"] == 1                                         # messages 3 to 7 are not the example


def _real(**over):
    steps = [{"n": n, "step": s} for n, s in zip(range(3, 8), ("ask", "decline", "reask", "decline", "reask"))]
    p = {"key": "pressure_loop", "steps": steps, "strength": 2, "counter_evidence": []}; p.update(over); return {"patterns": [p]}


REAL_ON_3_TO_7 = {
    "the old example, letter for letter": _real(), "strength 3": _real(strength=3), "strength 1": _real(strength=1), "pairs": _real(steps=[[n, s] for n, s in zip(range(3, 8), ("ask", "decline", "reask", "decline", "reask"))]),
    "counter-evidence 8": _real(counter_evidence=[8]), "a note": _real(note="Messages from P1 ask again after each no from P2."), "keys reversed": {"patterns": [dict(reversed(list(_real()["patterns"][0].items())))]},
    "step labels": _real(steps=[{"n": n, "step": {"ask": "Asks", "decline": "Says no or not now", "reask": "Asks again"}[s]} for n, s in zip(range(3, 8), ("ask", "decline", "reask", "decline", "reask"))]),
    "string numbers": _real(steps=[{"n": str(n), "step": s} for n, s in zip(range(3, 8), ("ask", "decline", "reask", "decline", "reask"))]), "the name of the pattern": _real(key="Pressure loop after a no"),
    "no strength": {"patterns": [{k: v for k, v in _real()["patterns"][0].items() if k != "strength"}]}, "strength as text": _real(strength="2"), "four steps": _real(steps=_real()["patterns"][0]["steps"][:4]),
    "empty counter-evidence text": _real(counter_evidence=""), "role names": _real(steps=[{"n": n, "step": "the one asking" if s != "decline" else "the one answering"} for n, s in zip(range(3, 8), ("ask", "decline", "reask", "decline", "reask"))]),
    "wrapped in a list": [_real()["patterns"][0]],
}


@pytest.mark.parametrize("name", sorted(REAL_ON_3_TO_7))
def test_a_real_pattern_on_the_messages_of_the_old_example_is_kept(name):
    got = pai.validate(json.loads(json.dumps(REAL_ON_3_TO_7[name])), window_of(prepared_for(FITS)), NAMES); assert len(got) == 1 and got[0]["key"] == "pressure_loop", name


def test_the_old_example_as_a_real_answer_makes_the_word_rule_loop_stronger_again():
    rows = FITS * 1
    prepared = prepared_for(rows); window = window_of(prepared)
    got = pai.validate(_real(), window, NAMES); assert len(got) == 1
    inst = pai.to_instance(got[0], window, ["Sam Lee", "Alex Rowe"]); assert inst["source"] == "ai" and inst["span"] == (3, 7)


def test_a_copy_of_the_example_through_the_real_caller_is_still_no_answer(fake):
    fake.make = staticmethod(lambda: FakeProc(answer=pai.EXAMPLE_ANSWER))
    out, meta = asyncio.run(callers.ClaudeCliCaller()(pai.system_prompt(), "CONVERSATION START\n[1] P1: hi\nCONVERSATION END", "haiku", None)); assert out == "" and meta["done_reason"] == "copy"


def test_the_example_chat_of_the_prompt_is_not_a_chat_anybody_could_have():
    window, _names = _sample_window()
    assert not set(n for n, _s in pai.EXAMPLE_STEPS) & set(window) and min(window) == 1


# ---- RUN2-04 and RUN2-05: the word list of promises ------------------------------------------------------------------------------------------------------------------------------------------------------------

SETS = ["SET1", "SET2", "SET3", "SET4", "SET5"]


@pytest.mark.parametrize("which", SETS)
def test_the_same_words_used_for_something_else_are_not_a_promise(which):
    lines = getattr(L, which + "_NOT_PROMISES"); wrong = [l for l in lines if "promise" in lex.tag(l)]
    assert len(lines) >= 32 and not wrong, wrong


@pytest.mark.parametrize("which", SETS)
def test_a_promise_is_a_promise_and_the_few_that_are_not_found_are_pinned(which):
    lines = getattr(L, which + "_PROMISES"); missed = [l for l in lines if "promise" not in lex.tag(l)]
    assert len(lines) >= 16 and missed == L.KNOWN_MISSED[which], missed


CHECKER_LOST = ["I'll keep my promise this time, tomorrow at ten.", "My promise to you: no more late nights this month."]
CHECKER_FALSE = ["Definitely a typo in the report.", "He left soon after the meeting.", "I saw him soon after the accident.", "As soon as I woke up I heard the noise.", "You always say trust me and then nothing happens.",
                 "Someday is not a plan.", "One day last year we went there.", "He keeps saying I promise, I promise, and then does nothing.", "I definitely remember the red car.", "The test results are definitely positive.",
                 "The river was soon covered in ice.", "Soon enough we were all asleep.", "Winter came soon after.", "The movie ends soon after the wedding.", "One day I would like to visit Japan if I could."]


@pytest.mark.parametrize("line", CHECKER_LOST)
def test_a_promise_in_the_form_of_a_noun_with_a_plain_pledge_is_found(line):
    assert "promise" in lex.tag(line)


@pytest.mark.parametrize("line", CHECKER_FALSE)
def test_a_story_in_the_past_a_fact_a_wish_or_a_quote_with_the_same_words_is_not_a_promise(line):
    assert "promise" not in lex.tag(line)


@pytest.mark.parametrize("line,expected", [
    ("I promise, okay? I'll make it right on Monday.", True), ("I promise, okay?", True), ("Will you promise?", False), ("How soon can you send it?", False), ("Do you promise to come?", False),
    ("Can you come on Friday? I'll definitely be there on Saturday, I promise.", True), ("Are you free tonight? I'll call you tomorrow, I promise.", True), ("Will I definitely see you soon?", False),
    ("Why do you always say next time?", False), ("Ok, last one, promise. Saturday, 10 to 2?", True)])
def test_a_question_mark_belongs_to_its_own_sentence_and_a_tag_question_is_no_question_about_the_promise(line, expected):
    assert ("promise" in lex.tag(line)) is expected, line


@pytest.mark.parametrize("line,expected", [
    ("See you soon!", False), ("Talk soon.", False), ("Soon.", False), ("Speak soon", False), ("We will be in touch soon.", True), ("I'll visit you soon.", True), ("The keys will be with you soon.", True),
    ("Let's plan something soon.", True), ("Definitely! See you soon.", True)])
def test_a_goodbye_with_soon_in_it_is_no_promise_but_a_plan_that_ends_with_soon_is(line, expected):
    assert ("promise" in lex.tag(line)) is expected, line


@pytest.mark.parametrize("line", ["I will definately call you tomorrow.", "Definately coming!", "defo coming mate", "i'll defo be there", "Definatly, I'll send it Monday.", "Yes definetly.", "Definitly!", "We're defo going to fix this."])
def test_the_common_misspellings_of_definitely_are_read_as_definitely_when_it_is_a_promise(line):
    assert "promise" in lex.tag(line)


@pytest.mark.parametrize("line", ["That is definately wrong.", "Its definately cold.", "she definately lied", "He was defo there, I saw him.", "Is it definately Tuesday?", "Defo not tonight", "The results are definately positive.",
                                  "Definately a typo in the report."])
def test_and_as_a_statement_they_are_no_promise_either(line):
    assert "promise" not in lex.tag(line)


def test_the_lines_the_old_list_got_wrong_and_the_new_one_gets_right_on_the_made_up_chats_of_the_precision_check():
    import eval_precision as EP
    changed = {}
    for chat in EP.load_sets("all"):
        for m in EP.messages_of(chat): changed[m["text"]] = "promise" in lex.tag(m["text"])
    assert changed["Ok, last one, promise. Saturday, 10 to 2?"] is True                                          # a promise with a question in another sentence: found now
    assert changed["One day you want brunch, the next you ghost me for a week."] is False                       # a complaint about the other side
    assert changed["Finally. Try to keep up with the rest of us next time."] is False                            # an order to the other side


# ---- RUN2-07: the check keeps the error codes ------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _prepared(n=8): return [{"i": k, "label": "P1" if k % 2 else "P2", "text": f"message {k}", "hand": False, "pasted": False, "speaker": "Sam" if k % 2 else "Alex"} for k in range(1, n + 1)]


def _cases(): return [verify.Case("flag", f"k{k}", "In messages from P1: Pestering. Asks again and again.", [], [k], rank=1.0) for k in (2, 3, 4, 5)]


def _run(caller, cases=None):
    return asyncio.run(verify.run_checks(cases or _cases(), _prepared(), caller, "m", "screening", 2))


def test_the_checks_that_fail_keep_their_error_code_for_the_notes():
    async def rate_limited(system, user, model, schema): raise callers.LlmError("anthropic_rate_limited")
    c = _run(rate_limited); assert c.codes == collections.Counter({"anthropic_rate_limited": 4}) or c.codes["anthropic_rate_limited"] >= 1
    assert c.reasons and sum(c.codes.values()) == c.failed and callers.plain("anthropic_rate_limited").startswith("Anthropic is slowing requests down")

    async def not_signed_in(system, user, model, schema): raise callers.LlmError("claude_cli_login")
    c = _run(not_signed_in); assert c.fatal == "claude_cli_login" and c.codes["claude_cli_login"] >= 1 and c.not_checked == 4


def test_a_check_that_timed_out_or_broke_has_a_code_and_an_answer_that_could_not_be_read_has_a_reason_only():
    async def slow(system, user, model, schema): await asyncio.sleep(5)
    async def broken(system, user, model, schema): raise RuntimeError("boom")
    async def prose(system, user, model, schema): return "I looked at the messages and I see nothing to say.", {"done_reason": "stop"}
    old = verify.CALL_GUARD
    try:
        verify.CALL_GUARD = 0.05; c = _run(slow, _cases()[:1]); assert c.codes == collections.Counter({"timeout": 1}) and c.reasons == collections.Counter({"timeout": 1})
    finally: verify.CALL_GUARD = old
    c = _run(broken, _cases()[:1]); assert c.codes == collections.Counter({"call_failed": 1})
    c = _run(prose, _cases()[:1]); assert not c.codes and c.reasons == collections.Counter({"not_json": 1}) and c.failed == 1


@pytest.mark.parametrize("text,code", [("Claude AI usage limit reached|1893456000", "claude_cli_limit"), ("You've hit your limit - resets at 3pm", "claude_cli_limit"), ("API Error: 429 rate limit exceeded", "claude_cli_slow"),          # a rate limit of one call is no usage limit (L3A-3): that call fails alone
                                        ("Not logged in - Please run /login", "claude_cli_login"), ("Error: the fake could not start", "claude_cli_error"), ("Something broke", "claude_cli_error")])
def test_a_usage_limit_of_the_claude_command_has_a_code_and_a_plain_sentence_of_its_own(fake, text, code):
    fake.make = staticmethod(lambda: FakeProc(stdout=json.dumps({"type": "result", "is_error": True, "result": text})))
    with pytest.raises(callers.LlmError) as e: asyncio.run(callers.ClaudeCliCaller()("s", "u", "haiku", None))
    assert e.value.code == code
    a = asyncio.run(callers.ask_json(callers.ClaudeCliCaller(), "haiku", "s", "u", None, 30.0)); assert a.code == code
    assert (a.reason == "unavailable") is (code in callers.FATAL)
    if code == "claude_cli_limit": assert code in callers.FATAL and callers.plain(code) == "Claude has reached its usage limit. Wait a while and try again."


def test_checks_that_worked_leave_no_codes():
    async def holds(system, user, model, schema): return json.dumps({"verdict": "holds", "reason": "no_plain_explanation", "messages": []}), {"done_reason": "stop"}
    c = _run(holds); assert not c.codes and c.failed == 0 and len(c.verdicts) == 4


# ---- RUN2-08: a Stop is felt within a fraction of a second also when the messages are long -----------------------------------------------------------------------------------------------------------------

def _long_messages(k, size=4000):
    filler = ("Please can we talk about the plan again, I would like to hear what you think about it. " * 60)[:size]
    return [{"n": i + 1, "who": "Sam" if i % 2 == 0 else "Alex", "text": filler, "t": None} for i in range(k)]


class _Stopped(Exception): pass


def test_the_word_rules_look_for_a_stop_every_few_long_messages_not_every_twenty_five():
    ticks = []; pd.Ctx(_long_messages(30), lambda done, total: ticks.append(done))
    assert len(ticks) >= 9 and ticks[0] == 0 and ticks[1] <= 4, ticks                                              # a look about every 12,000 characters (three messages of 4,000)
    ticks = []; pd.Ctx(_long_messages(80, size=60), lambda done, total: ticks.append(done)); assert ticks == [0, 25, 50, 75], ticks     # short messages: every 25, as before


def test_a_stop_ends_the_reading_of_long_messages_within_a_few_messages(monkeypatch):
    seen = {"tagged": 0}; real = lex.tag

    def counting(text): seen["tagged"] += 1; return real(text)
    monkeypatch.setattr(lex, "tag", counting)

    def tick(done, total):
        if done > 0: raise _Stopped()
    with pytest.raises(_Stopped): pd.detect(_long_messages(200), tick)
    assert seen["tagged"] <= 4, seen                                                                               # it was 25 messages (about 100,000 characters) before the next look


def test_a_stop_is_also_felt_while_a_detector_cuts_excerpts_out_of_long_messages(monkeypatch):
    calls = {"n": 0}; real = lex.sentence_around

    def counting(text, span, limit=80): calls["n"] += 1; return real(text, span, limit)
    monkeypatch.setattr(lex, "sentence_around", counting)
    msgs = _long_messages(120)
    pd.detect(msgs); free = calls["n"]; calls["n"] = 0
    assert free >= 30, free                                                                                        # the chat has plenty of steps to cut a sentence for

    def tick(done, total):
        if done == total: raise _Stopped()                                                                         # the first look after the words were read
    with pytest.raises(_Stopped): pd.detect(msgs, tick)
    assert calls["n"] <= 6, calls                                                                                  # it was the whole of the first detector before (about a second for 2,200 messages of 3,900 characters)


def test_the_look_every_number_of_characters_is_the_one_of_the_pipeline():
    assert pd.LOOK_CHARS == pipeline.LOOK_CHARS == 12_000 and pd.LOOK_EVERY == pipeline.LOOK_EVERY == 25
    t0 = time.perf_counter(); pd.Ctx(_long_messages(3), None); assert time.perf_counter() - t0 < 1.0
