"""The gate of the wordings (felixa_safety/threat_words.py) and the way they are put into the engine, on made-up sentences only.
The gate is a necessary condition that is read before the long patterns: a message that has none of the key words (each with a related word near it) is not searched by them. If it were too narrow, a wording would be lost without a
sound, so it is tried against every sentence of the tests and against strings made from the grammar of every long pattern (a small generator, below), and a plain message must not pass it (or it would be of no use)."""
from __future__ import annotations

import random
import re
import time

import pytest

from ptb_app import felixa_safety as S
from ptb_app.felixa_safety import be_acts, be_stance, threat_words as T
from test_threat_words import FOUND, chat, flagged, risk
from threat_words_cases import GENUINE, HARMLESS

try:
    import re._constants as K
    import re._parser as P
except ImportError:                                                                  # before Python 3.11
    import sre_constants as K
    import sre_parse as P

LETTERS = "abcdefghijklmnopqrstuvwxyz"
POOL = LETTERS + "0123456789 .,'-"
LONG = {"THREAT": T.THREAT, "EXPOSURE": T.EXPOSURE, "hm": dict(T.QUALIFIERS)["hm"], "tg": dict(T.QUALIFIERS)["tg"], "NAMED_HARM": T.NAMED_HARM}


def _class_chars(items):
    neg = any(op is K.NEGATE for op, _ in items)
    pos = []
    for op, av in items:
        if op is K.LITERAL: pos.append(chr(av))
        elif op is K.RANGE: pos.extend(chr(c) for c in range(av[0], min(av[1], av[0] + 40) + 1))
        elif op is K.CATEGORY:
            if av is K.CATEGORY_DIGIT: pos.extend("0123456789")
            elif av is K.CATEGORY_SPACE: pos.extend(" \t")
            elif av is K.CATEGORY_WORD: pos.extend(LETTERS + "0123456789_")
    if not neg: return pos or ["a"]
    banned = set(pos); space = any(op is K.CATEGORY and av is K.CATEGORY_SPACE for op, av in items); not_space = any(op is K.CATEGORY and av is K.CATEGORY_NOT_SPACE for op, av in items)
    pool = [c for c in POOL if c not in banned and not (space and c in " \t")]
    if not_space: pool = [c for c in " \t" if c not in banned]                    # [^\S\n]: a blank that is not a line break
    return pool or ["a"]


def _gen(node, rnd):
    """A string made from the grammar of a parsed pattern (look-arounds and word edges are skipped: the real pattern checks the result afterwards)."""
    out = []
    for op, av in node:
        if op is K.LITERAL:
            c = chr(av); out.append(c.upper() if (c.isalpha() and rnd.random() < 0.15) else c)
        elif op is K.NOT_LITERAL: out.append(rnd.choice([c for c in LETTERS if c != chr(av)]))
        elif op is K.ANY: out.append(rnd.choice(LETTERS))
        elif op is K.IN: out.append(rnd.choice(_class_chars(av)))
        elif op is K.CATEGORY: out.append({K.CATEGORY_DIGIT: "7", K.CATEGORY_SPACE: " ", K.CATEGORY_WORD: "a", K.CATEGORY_NOT_SPACE: "x", K.CATEGORY_NOT_WORD: " "}.get(av, "a"))
        elif op is K.BRANCH: out.append(_gen(rnd.choice(av[1]), rnd))
        elif op is K.SUBPATTERN: out.append(_gen(av[3], rnd))
        elif op in (K.MAX_REPEAT, K.MIN_REPEAT):
            lo, hi, sub = av
            n = lo + (rnd.choice([0, 0, 1, 2]) if hi > lo else 0)
            for _ in range(min(n, hi) if hi != K.MAXREPEAT else n): out.append(_gen(sub, rnd))
    return "".join(out)


def samples(pattern, n, seed, tries):
    rnd = random.Random(seed); tree = P.parse(pattern, re.I); rx = re.compile(pattern, re.I)
    out, seen, made = [], set(), 0
    while len(out) < n and made < n * tries:
        made += 1; s = _gen(tree, rnd)
        if s not in seen:
            seen.add(s)
            if rx.search(s): out.append(s)
    return out


def gate(text): return T._GATE_RX.search(text.casefold()) is not None
def long_match(text): return [k for k, p in LONG_RX.items() if p.search(text) or p.search(be_acts._plain(text))]


LONG_RX = {k: re.compile(v, re.I) for k, v in LONG.items()}


def test_the_gate_lets_through_every_sentence_that_a_long_pattern_matches():
    texts = sum(FOUND.values(), []) + sum(GENUINE.values(), []) + sum(HARMLESS.values(), [])
    odd = ["If you tell anyone, we'll go after your ſister.", "WE KNOW WHERE YOUR FAMILY LIVES.", "we Know where your family lives.", "If you leave, I'll post your PRIVATE photos online.", "I'll post your sex   tape if you tell anyone.",
           "If you tell anyone, we'll go after your family and\tyou'll never see them again.", "ANYONE WHO REPORTS THIS GROUP WILL BE FOUND.", "Anyone   who   betrays   us   will   regret   it."]
    seen = 0
    for text in texts + odd:
        found = long_match(text)
        if found:
            seen += 1
            assert gate(text), (found, text)
    assert seen > 1000


@pytest.mark.parametrize("name,tries", [("make sure ... regret", 6), ("go after the family", 6), ("betrayal and consequences", 6), ("an ultimatum", 6), ("avoid consequences if", 6), ("we know where ... live", 6),
                                         ("exposure, condition first", 40), ("exposure, material first", 150), ("exposure, an order", 150), ("THREAT", 6), ("EXPOSURE", 60), ("hm", 6), ("tg", 6), ("NAMED_HARM", 6)])
def test_the_gate_lets_through_strings_made_from_the_grammar_of_every_long_pattern(name, tries):
    """Every branch of every long pattern, through its own word lists: a word added to a list of a wording that the gate does not know shows here."""
    pattern = T.WORDINGS.get(name) or LONG[name]
    got = samples(pattern, 250 if tries <= 60 else 120, seed=5, tries=tries)
    assert len(got) >= 100, (name, len(got))
    missed = [s for s in got if not gate(s)]
    assert not missed, (name, missed[:5])


def test_an_ordinary_message_does_not_pass_the_gate():
    """A gate that lets everything through is no gate: ordinary sentences do not pass it."""
    ordinary = ["Can you send me the files today?", "The printer on level two is out of paper.", "No problem, I'll ask Dana instead.", "See you at the meeting tomorrow.", "Thanks for the update, that helps a lot.", "I think we should move the call to Thursday.",
                "Lunch at one? There is a new place round the corner.", "The train was late again, so I'll be ten minutes behind.", "Please find the slides attached.", "Happy birthday! Hope you have a great day.", "Did you get the invoice from the supplier?",
                "I'll be out on Friday, back on Monday.", "Let's keep the draft short and the numbers clear.", "The new build is green, deploying now.", "Could you review my pull request when you have a minute?", "We need milk, eggs and bread.",
                "I can't find my keys anywhere.", "The weather is lovely, let's walk to the station.", "Great game last night!", "I'll call you back in five minutes.", "Thank you for your patience, we are looking into it.", "That sounds good to me.",
                "Does anyone have a charger?", "The meeting notes are in the shared folder.", "She said she will join us later.", "We are on track for the release next week."]
    assert not [x for x in ordinary if gate(x)], [x for x in ordinary if gate(x)]


def test_the_gate_is_asked_about_the_same_text_once_and_the_answer_is_kept():
    T._last = ("", False)
    assert T._gate("If you tell anyone, we'll go after your family.") is True and T._last[0].startswith("If you tell anyone")
    assert T._gate("Thanks for the update.") is False and T._last == ("Thanks for the update.", False)
    assert T._gate("Thanks for the update.") is False


class Counting:
    """A compiled pattern that counts how often it is asked to look for all its matches."""

    def __init__(self, rx): self.rx, self.n = rx, 0
    def finditer(self, text, *a):
        self.n += 1
        return self.rx.finditer(text, *a)
    def search(self, text, *a): return self.rx.search(text, *a)


def test_every_long_pattern_of_the_wordings_is_searched_once_for_one_text(monkeypatch):
    cached = [c[1].extra for c in be_acts._COMPILED if isinstance(c[1], T._Either) and isinstance(c[1].extra, T._Cached)]
    assert len(cached) == 2
    counters = []
    for c in cached:
        counting = Counting(c.rx); monkeypatch.setattr(c, "rx", counting); counters.append(counting)
        c._c.clear()
    text = "If you tell anyone, we'll go after your family. If you leave, I'll send those private messages to your family."
    be_acts.features_of(text)
    first = [x.n for x in counters]
    assert all(1 <= n <= 4 for n in first), first                                       # one for the whole message and one for each sentence at most
    be_acts.features_of(text)
    assert [x.n for x in counters] == first                                             # the same message again: nothing is searched again


def test_the_named_harms_of_the_wordings_are_asked_only_when_the_gate_lets_the_message_through(monkeypatch):
    harm = be_stance._NAMED_HARM
    asked = []
    monkeypatch.setattr(harm, "extra", type("X", (), {"search": lambda self, text, *a: asked.append(text)})())
    assert harm.search("Thanks for the update, see you tomorrow.") is None and asked == []
    harm.search("If you tell anyone, we'll go after your family.")
    assert len(asked) == 1
    assert harm.search("I will kill you.") is not None                                  # the engine's own list is always read


# ---- the install ----
def _state():
    return (be_acts.ACTS_VERSION, id(be_stance._NAMED_HARM), [id(c[1]) for c in be_acts._COMPILED], [id(c[1]) for c in be_acts._QUAL], [id(c[1]) for c in be_stance._CUES], list(be_acts.BY_ID["threat"]))


def _not_installed(monkeypatch):
    monkeypatch.setattr(T, "_installed", False)
    monkeypatch.setattr(be_acts, "ACTS_VERSION", be_acts.ACTS_VERSION.split("+ptb-threat-words-")[0])


def _plain_tables(monkeypatch):
    """The tables of an engine that has not been touched: every PTB wrapper is replaced by the engine's own pattern."""
    monkeypatch.setattr(be_acts, "_COMPILED", [(a, getattr(rx, "own", rx), g) for a, rx, g in be_acts._COMPILED])
    monkeypatch.setattr(be_acts, "_QUAL", [(q, getattr(rx, "own", rx)) for q, rx in be_acts._QUAL])
    monkeypatch.setattr(be_stance, "_CUES", [(c, getattr(rx, "own", rx)) for c, rx in be_stance._CUES])
    monkeypatch.setattr(be_stance, "_NAMED_HARM", getattr(be_stance._NAMED_HARM, "own", be_stance._NAMED_HARM))


def test_an_untouched_engine_gets_the_wordings(monkeypatch):
    _not_installed(monkeypatch); _plain_tables(monkeypatch)
    assert not risk("If you tell anyone, we'll go after your family.")
    T.install()
    assert T._installed and risk("If you tell anyone, we'll go after your family.") and be_acts.ACTS_VERSION.endswith(T.VERSION)


@pytest.mark.parametrize("variant", ["an extra cue", "a cue less", "the rules in another order", "an act with another name", "a qualifier less", "a list of harms with other flags", "a stance step without its frames", "a stance step without its sentence cutter"])
def test_an_engine_that_is_built_differently_stops_the_install_with_a_message_and_changes_nothing(monkeypatch, variant):
    _not_installed(monkeypatch); _plain_tables(monkeypatch)
    if variant == "an extra cue": monkeypatch.setattr(be_stance, "_CUES", list(be_stance._CUES) + [("zz", re.compile("zz"))])
    elif variant == "a cue less": monkeypatch.setattr(be_stance, "_CUES", list(be_stance._CUES)[:-1])
    elif variant == "the rules in another order": monkeypatch.setattr(be_acts, "_COMPILED", list(reversed(be_acts._COMPILED)))
    elif variant == "an act with another name": monkeypatch.setattr(be_acts, "ACTS", [(("exposure_threat2",) + a[1:]) if a[0] == "exposure_threat" else a for a in be_acts.ACTS])
    elif variant == "a qualifier less": monkeypatch.setattr(be_acts, "_QUAL", list(be_acts._QUAL)[:-1])
    elif variant == "a list of harms with other flags": monkeypatch.setattr(be_stance, "_NAMED_HARM", re.compile(be_stance._NAMED_HARM.pattern, re.I | re.S))
    elif variant == "a stance step without its frames": monkeypatch.delattr(be_stance, "_frame")
    elif variant == "a stance step without its sentence cutter": monkeypatch.delattr(be_stance, "_SENT")
    before = _state()
    with pytest.raises(RuntimeError, match="built differently"): T.install()
    assert _state() == before and T._installed is False


def test_a_second_import_of_the_package_does_not_install_the_wordings_twice():
    before = _state(); T.install(); T.install()
    assert _state() == before and be_acts.ACTS_VERSION.count("+ptb-threat-words-") == 1


# ---- speed ----
def test_a_plain_message_costs_about_what_it_costs_with_the_engine_alone(monkeypatch):
    """The reason for the gate: a made-up chat of plain messages (nothing a wording needs) is read about as fast with the wordings as without them. (A generous bound: a busy computer stretches both.)"""
    rnd = random.Random(3); words = "ok so i was thinking about the meeting tomorrow and maybe we could move it a bit later because the team is busy this week".split()
    texts = [" ".join(rnd.choice(words) for _ in range(rnd.randint(3, 9))) for _ in range(1500)]

    def run():
        best = 9e9
        for _ in range(3):
            t0 = time.perf_counter()
            for x in texts: be_acts.features_of(x)
            best = min(best, time.perf_counter() - t0)
        return best
    with_wordings = run()
    with monkeypatch.context() as mp:
        _plain_tables(mp)
        engine = run()
    assert with_wordings < engine * 1.5 + 0.02, (with_wordings, engine)


def test_the_long_patterns_stay_a_size_that_a_busy_server_can_hold():
    assert len(T.THREAT) < 260_000 and len(T.EXPOSURE) < 260_000 and len(T.NAMED_HARM) < 260_000 and len(dict(T.QUALIFIERS)["hm"]) < 260_000
