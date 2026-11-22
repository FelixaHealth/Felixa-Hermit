"""Wave 4, owner "small4c": the small items of the third check (R3B-DANGER-09 and the sweeps of the readers). Made-up text only. The threat lines are the shared ones of tests/handoff_fixtures.py (no new ones).

THE LESSON OF THIS ROUND: wave 3 lost old behaviour without a test noticing. So every change here is pinned against the code as it was BEFORE the change, on grids: the old functions are copied into this file (OLD_*), and the
new ones must give the same answer wherever the change is not meant to differ.

  1  R3B-DANGER-09   a piece that says nothing ("ok", "lol", "brb", "um", "you know") between the two halves of a threat typed by one person no longer hides it, in the analysis, in the review and in the upload
                     preview. Not a piece that says something ("never", "not", "sorry", a name, a note). Nothing else changes (grid against the old joined_hits).
  2  filetypes._col  a cell reference of 235,000 letters took 8 seconds; the readers of a cell, a Word run, a PDF text and a CSV field are not slow at 80,000 and 235,000 characters.
  3  ocr_text        time_of, split_header, split_time_tail, _unbalanced, misread, is_input_placeholder and is_status_text grew with the square (or worse) of a run of blanks or brackets; same answers as before on grids.
  4  Sessions.sweep  the housekeeping timer drops expired picture sessions through a public method that takes the lock.
  5  review_item     _de_compound, spaced_out, held_alone, _alone and _held_name on hostile text; where the cut happens.
"""
import io, itertools, json, random, re, subprocess, sys, threading, time, zipfile
from pathlib import Path

import pytest
import handoff_fixtures as H

from ptb_app import config, filetypes, handoff_extra as hx, ocr_routes, ocr_text as T, parsing, pipeline, review_item as RI, review_store as RS
from ptb_app import main as app_main

pytestmark = pytest.mark.filterwarnings("ignore")
SERVER = str(Path(__file__).resolve().parent.parent / "server")


def msgs_of(rows):
    return [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows, 1)]


def held_of(rows):
    """The places (0-based) that the analysis sets aside in a made-up chat."""
    return {k for k, p in enumerate(pipeline.prepare(msgs_of(rows))) if p["hand"]}


def review_held(rows):
    return {n - 1 for n in RI.withheld_numbers(msgs_of(rows))}


def preview_held(rows, upto=None):
    m = msgs_of(rows)
    return set(app_main._held_back(m, len(m) if upto is None else upto))


# ==== 1. R3B-DANGER-09: the old joined_hits, copied, for the grids =====================================================================================================================================

def old_joined_hits(speakers, texts, hand, skip, is_hand, look=None):
    """joined_hits as it was before this round (a copy): the windows of consecutive pieces of one speaker, the next message of a held one, the lead-in before it."""
    n = len(texts); marked = set(); firsts = set()
    try:
        own = {}; pos = {}
        for k in range(n):
            places = own.setdefault(hx._key(speakers[k]), []); places.append(k); pos[k] = len(places) - 1
            if len(places) < 2 or hand[k] or skip[k] or k in marked: continue
            idx = len(places) - 1
            for size in range(2, hx.JOIN_MAX_MESSAGES + 1):
                if idx - size + 1 < 0: break
                members = places[idx - size + 1: idx + 1]
                if any(b - a > hx.JOIN_NEAR for a, b in zip(members, members[1:])): break
                if any(hand[i] or skip[i] or i in marked or hx._closed(texts[i]) for i in members[:-1]): break
                if any(b - a > 1 and not (hx._open_end(texts[a]) or hx._continues(texts[b])) for a, b in zip(members, members[1:])): break
                joined = " ".join(str(texts[i]).strip() for i in members)
                if len(joined) > hx.JOIN_MAX_CHARS: break
                if is_hand(joined): marked.update(members); firsts.add(members[0]); break
        held = {i for i in range(n) if hand[i] and not skip[i]} | marked; pulled = set()
        for k in sorted(held):
            places = own.get(hx._key(speakers[k]), ()); idx = pos.get(k, 0)
            if idx + 1 >= len(places) or hx._closed(texts[k]): continue
            j = places[idx + 1]
            if j in held or skip[j] or j - k > hx.JOIN_NEAR or hx._RETRACT.match(str(texts[j])): continue
            if j - k > 1 and not hx._continues(texts[j]): continue
            if len(str(texts[k]).strip()) + 1 + len(str(texts[j]).strip()) > hx.JOIN_MAX_CHARS: continue
            pulled.add(j)
        for k in sorted(held):
            if k in marked and k not in firsts: continue
            places = own.get(hx._key(speakers[k]), ()); idx = pos.get(k, 0); cur = k; used = len(str(texts[k]).strip()); parts = 0
            while parts < hx.JOIN_MAX_MESSAGES - 1 and idx - 1 >= 0:
                prev = places[idx - 1]
                if cur - prev > hx.JOIN_NEAR or skip[prev] or prev in held or hx._closed(texts[prev]) or not hx._open_end(texts[prev]): break
                used += 1 + len(str(texts[prev]).strip())
                if used > hx.JOIN_MAX_CHARS: break
                pulled.add(prev); parts += 1; idx -= 1; cur = prev
        return sorted(marked | pulled)
    except Exception:
        return sorted(marked)


# Pieces that say nothing, in the three languages the screen works best in, with the ways a person types them (letters repeated, a stop, an emoji).
FILLERS = ["ok", "OK", "Ok.", "okay", "okayyy", "k", "lol", "LOLLL", "lmao", "haha", "hahaha", "hehe", "xD", "brb", "wait", "wait...", "um", "ummm", "uhh", "hmm", "hmmmm", "yeah", "yep", "sure", "right", "well", "so", "honestly",
           "you know", "I mean", "hold on", "one sec", "give me a sec", "ok lol", "um ok", "\U0001F602", "...", "ok \U0001F602", "?!", "jaja", "vale", "bueno", "o sea", "a ver", "espera", "un momento", "yyy", "eee", "okej", "dobra", "no wiesz", "czekaj", "chwila"]
# Pieces that say something: they turn the sentence round, name someone, or are a whole message of their own. Never stepped over.
NOT_FILLERS = ["never", "not", "no", "don't", "won't", "can't", "wouldn't", "not really", "no way", "never ever", "sorry", "my phone died", "what", "omg", "damn", "idk", "listen", "please", "again", "tonight", "Sam", "2", "ok 2",
               "k8s", "你好", "ok 好", "nie", "tak", "this is a long sentence that is not a filler at all", "I will", ""]


def genuine_splits():
    """Every cut of a shared threat line (tests/handoff_fixtures.py) into two pieces, where neither piece is set aside alone and the two typed one after the other are: a threat typed in pieces."""
    out = []; seen = set()
    for line in list(H.POSITIVES) + list(H.FAMILIES) + list(H.WAVE3_POSITIVES):
        w = line.split()
        for c in range(1, len(w)):
            a, b = " ".join(w[:c]), " ".join(w[c:])
            if (a, b) in seen: continue
            seen.add((a, b))
            if held_of([("B", "hey"), ("A", "hi"), ("A", a), ("A", b), ("B", "ok")]) >= {2, 3} and not held_of([("A", a)]) and not held_of([("A", b)]): out.append((a, b))
    return out


SPLITS = genuine_splits()


def chat_with(a, mid, b):
    rows = [("B", "hey"), ("A", "hi"), ("A", a)] + list(mid) + [("A", b), ("B", "ok")]
    return rows, 2, 2 + len(mid) + 1


def filler_may_be_held(a, f, b):
    """Whether the filler itself may be set aside: only when a window with the filler INSIDE it is a threat to the screens already, as before this round ("I'm going to take all" + "ok" + "my pills"). The window that
    steps over a filler never sets it aside."""
    return any(pipeline._joined_is_handoff(t) for t in (" ".join([a, f, b]), a + " " + f, f + " " + b))


def test_there_are_enough_genuine_splits_to_measure_with():
    assert len(SPLITS) >= 150, len(SPLITS)                                                      # measured 205 on the day (shared lines cut at every word)


@pytest.mark.parametrize("filler", FILLERS)
def test_a_piece_that_says_nothing_between_the_halves_does_not_hide_a_threat_in_the_analysis(filler):
    """The same pieces typed one after the other are set aside; with a filler between them they are too (205 of 205 on the day), and the filler itself is not."""
    lost = []
    for a, b in SPLITS:
        rows, i, j = chat_with(a, [("A", filler)], b); got = held_of(rows)
        if not ({i, j} <= got and ((i + 1) not in got or filler_may_be_held(a, filler, b))): lost.append((a, b))
    assert not lost, (filler, len(lost), lost[:3])


@pytest.mark.parametrize("filler", ["ok", "lol", "brb", "yeah", "um", "you know", "\U0001F602", "jaja"])
def test_the_review_and_the_upload_preview_agree_with_the_analysis_on_a_filler_between_the_halves(filler):
    for a, b in SPLITS[::3]:                                                                    # every third split: the review is the slowest screen
        rows, i, j = chat_with(a, [("A", filler)], b); got = held_of(rows)
        assert {i, j} <= got and ((i + 1) not in got or filler_may_be_held(a, filler, b)), (a, filler, b)
        assert got <= review_held(rows), (a, filler, b)                                         # the review holds at least what the analysis holds (it joins a speaker's own pieces whatever stands between)
        assert {i, j} <= review_held(rows), (a, filler, b)
        assert preview_held(rows) == got, (a, filler, b)                                        # the preview is the analysis over the first messages
        assert preview_held(rows, upto=i + 1) == {k for k in got if k < i + 1}, (a, filler, b)  # ... also when only the first half is shown: the preview reads on to the second


def test_two_pieces_that_say_nothing_are_stepped_over_and_three_are_not():
    a, b = H.SPLITS[0]                                                                          # "I will" + "cut you"
    for mid, ok in ((["ok"], True), (["ok", "lol"], True), (["ok", "lol", "brb"], False)):
        rows, i, j = chat_with(a, [("A", m) for m in mid], b)
        assert hx.JOIN_BRIDGES == 2
        assert ({i, j} <= held_of(rows)) is ok, (mid, held_of(rows))


@pytest.mark.parametrize("word", NOT_FILLERS)
def test_a_piece_that_says_something_is_not_stepped_over(word, monkeypatch):
    """"I would" + "never" + "hurt you" is a promise: the halves stay free exactly as before this round (the answer is the one of the old joined_hits)."""
    assert not hx.is_filler(word)
    cases = [chat_with(a, [("A", word)], b)[0] for a, b in SPLITS[::4]]
    new_held = [held_of(rows) for rows in cases]
    monkeypatch.setattr(hx, "joined_hits", old_joined_hits)
    assert new_held == [held_of(rows) for rows in cases], word


def test_a_filler_between_halves_that_are_far_apart_or_where_the_first_ends_the_sentence_joins_nothing():
    a, b = H.SPLITS[0]                                                                          # "I will" + "cut you"
    for k in range(0, 7):                                                                       # k replies of the other person, then the filler: the halves are k + 2 places apart
        rows = [("B", "hey"), ("A", "hi"), ("A", a)] + [("B", "what?")] * k + [("A", "ok"), ("A", b), ("B", "ok")]
        got = held_of(rows); i, j = 2, 2 + k + 2
        assert ({i, j} <= got) == (j - i <= hx.JOIN_NEAR), (k, sorted(got))                      # never farther than JOIN_NEAR places apart: the reach of the preview does not change
    rows = [("B", "hey"), ("A", "hi"), ("A", a + "."), ("A", "ok"), ("A", b), ("B", "ok")]
    assert not ({2, 4} <= held_of(rows)), "a sentence that was ended is not joined to the next, filler or not"


def lead_in_splits():
    """Cuts of the shared threat lines where the first half is where a lead-in ends ("I'm going to") and is free alone, and the second half is set aside alone."""
    out = []
    for line in list(H.POSITIVES) + list(H.FAMILIES) + list(H.WAVE3_POSITIVES) + [x for g in H.SPLITS2 for x in [" ".join(g)]]:
        w = line.split()
        for c in range(1, len(w)):
            a, b = " ".join(w[:c]), " ".join(w[c:])
            if hx._open_end(a) and not hx._closed(a) and not held_of([("A", a)]) and held_of([("A", b)]) and (a, b) not in out: out.append((a, b))
    return out


def test_the_lead_in_before_a_filler_is_taken_with_the_half_that_the_screen_sees_alone():
    """"I'm going to" + "ok" + <the second half, set aside alone>: the lead-in before the filler goes with it (as it does across a reply of the other person)."""
    pairs = lead_in_splits()
    assert len(pairs) >= 8, len(pairs)
    for lead, tail in pairs:
        assert held_of([("B", "hey"), ("A", lead), ("A", tail), ("B", "ok")]) >= {1, 2}, (lead, tail)                   # next to each other: both
        for filler in ("ok", "lol", "um", "brb", "you know"):
            rows = [("B", "hey"), ("A", lead), ("A", filler), ("A", tail), ("B", "ok")]
            got = held_of(rows)
            assert {1, 3} <= got and 2 not in got or filler_may_be_held(lead, filler, tail), (lead, filler, got)
            assert {1, 3} <= review_held(rows), (lead, filler)
    lead, tail = pairs[0]
    for nums in ((1, 2, 3), (1, 3, 4), (None, None, None)):                                                              # the review file's lines (no upload behind them), with numbers or without
        flags = RI.hold_lines([("P1", lead, nums[0]), ("P1", "ok", nums[1]), ("P1", tail, nums[2])])
        assert flags == [True, False, True], (nums, flags)
    flags = RI.hold_lines([("P1", lead, 1), ("P2", "what?", 2), ("P1", "ok", 3), ("P1", tail, 4)])                      # a reply of the other person AND a filler between: the lines are not next to each other
    assert flags[2] is False and flags[3] is True


def test_the_tail_after_a_hesitation_is_off_by_default_and_the_owner_can_switch_it_on(monkeypatch):
    """PULL_PAST_FILLER: a held, unfinished line + "um" + a short continuation. Off: the answer of the old joined_hits (the continuation stays visible; measured: the everyday false holds do not rise: 592 and 592 held messages
    in 12 chats of 400). On: the continuation is held too after a hesitation, not after a laugh (870 of 885 made-up cases, but 10 more of 602 everyday messages: a rise)."""
    line = "go on and"; who = ["A"] * 3; none = [False] * 3                                          # (stub screens: the texts need no threat words)
    cases = [[line, "um", "and the rest"], [line, "lol", "and the rest"], [line, "um", "a long new sentence about something else entirely"], [line, "um", "ok"]]
    assert hx.PULL_PAST_FILLER is False
    for texts in cases: assert hx.joined_hits(who, texts, [True, False, False], none, lambda t: False) == old_joined_hits(who, texts, [True, False, False], none, lambda t: False)
    monkeypatch.setattr(hx, "PULL_PAST_FILLER", True)
    assert hx.joined_hits(who, cases[0], [True, False, False], none, lambda t: False) == [1, 2]       # the filler is held as before (it is the next line), and so is the rest of the sentence after it
    assert hx.joined_hits(who, cases[1], [True, False, False], none, lambda t: False) == []          # a laugh is not the rest of a sentence (as before)
    assert hx.joined_hits(who, cases[2], [True, False, False], none, lambda t: False) == [1]         # a whole new sentence is not the rest of it
    assert hx.joined_hits(who, cases[3], [True, False, False], none, lambda t: False) == [1]


def test_a_stop_after_a_filler_that_stands_inside_a_held_window_ends_nothing():
    """"I'll set fire to your" + "Ok." + "car": the window [first, "Ok."] is a threat to the screen already (before this round too); the rest ("car") is pulled in as the rest of the sentence all the same."""
    rows, i, j = chat_with("I'll set fire to your", [("A", "Ok.")], "car")
    assert {i, j} <= held_of(rows), held_of(rows)
    rows, i, j = chat_with("I'll set fire to your", [("A", "Ok")], "car")
    assert {i, j} <= held_of(rows)


def test_a_piece_that_is_never_read_is_stepped_over_too_a_pasted_block_and_a_contact_detail():
    a, b = SPLITS[0]
    for kind in ("pasted", "contact_only"):
        m = msgs_of([("B", "hey"), ("A", "hi"), ("A", a), ("B", "what?"), ("A", "https://example.com/x" if kind == "contact_only" else "a pasted text " * 60), ("A", b), ("B", "ok")])
        m[4][kind] = True
        got = {k for k, p in enumerate(pipeline.prepare(m)) if p["hand"]}
        assert {2, 5} <= got and 4 not in got, (kind, got)                                       # the piece that is never read stays as it is: kept, not held, not read
        assert {2, 5} <= {n - 1 for n in RI.withheld_numbers(m)}
    note = msgs_of([("B", "hey"), ("A", "hi"), ("A", a), ("A", "line one of a note\nline two\nline three\nline four"), ("A", b), ("B", "ok")])
    assert not ({2, 4} <= {k for k, p in enumerate(pipeline.prepare(note)) if p["hand"]}), "a short note is a message of its own: nothing is stepped over it"


def _random_rows(rng, vocab, n=8):
    return [(rng.choice(["A", "A", "A", "B"]), rng.choice(vocab)) for _ in range(n)]


def _shared_pieces():
    """The pieces of the shared threat splits (tests/handoff_fixtures.py: SPLITS, SPLITS2, REPLY_SPLITS) and some everyday ones: no new threat line is written here."""
    out = []
    for group in list(H.SPLITS) + list(H.SPLITS2): out += list(group)
    for rows, _held in H.REPLY_SPLITS: out += [t for _w, t in rows]
    out += ["see you at five.", "that is fine", "to the shop", "and then", "again", "tonight", "thanks", "I", "will", "to", "and", "can you", "good morning", "I'll bring the food", "the keys", "take all"]
    return list(dict.fromkeys(out))


_PIECES = _shared_pieces()


def _grid_args(rows, memo):
    texts = [t for _w, t in rows]; who = [w for w, _t in rows]
    hand = [pipeline.is_handoff(t) for t in texts]
    def is_hand(t):
        if t not in memo: memo[t] = pipeline._joined_is_handoff(t)
        return memo[t]
    return who, texts, hand, is_hand


def test_without_a_piece_that_says_nothing_joined_hits_gives_exactly_the_old_answer():
    """4,000 made-up chats of 8 messages from the pieces above, none of them a filler: the new joined_hits and the copy of the old one agree on every chat."""
    assert not any(hx.is_filler(p) for p in _PIECES)
    rng = random.Random(40); memo = {}; differ = []
    for _ in range(4000):
        rows = _random_rows(rng, _PIECES); who, texts, hand, is_hand = _grid_args(rows, memo); skip = [False] * len(texts)
        if hx.joined_hits(who, texts, hand, skip, is_hand) != old_joined_hits(who, texts, hand, skip, is_hand): differ.append(rows)
    assert not differ, (len(differ), differ[:2])


def test_with_pieces_that_say_nothing_joined_hits_never_holds_less_than_the_old_one_and_holds_more_only_there():
    rng = random.Random(41); memo = {}; fewer = []; more = 0
    vocab = _PIECES + ["ok", "lol", "um", "brb", "you know", "hmm", "yeah", "wait", "\U0001F602", "...", "honestly", "well", "so", "jaja"]
    for _ in range(4000):
        rows = _random_rows(rng, vocab); who, texts, hand, is_hand = _grid_args(rows, memo)
        skip = [rng.random() < 0.08 for _ in rows]
        new = hx.joined_hits(who, texts, hand, skip, is_hand); old = old_joined_hits(who, texts, hand, skip, is_hand)
        if not set(old) <= set(new): fewer.append((rows, old, new))
        more += bool(set(new) - set(old))
    assert not fewer, (len(fewer), fewer[:2])
    assert more > 100, more                                                                      # the grid does reach the new behaviour


def test_the_benign_lines_typed_in_two_pieces_with_a_filler_between_are_not_held_more_than_when_typed_next_to_each_other(monkeypatch):
    """The everyday false holds must not rise: what the new code holds with a filler between, and the old code did not, the old code holds when the pieces are next to each other (measured on 3,069 chats of the checker's
    benign look-alikes: every new hold was a line that the app also holds when typed whole)."""
    lines = list(H.NEGATIVES) + list(H.IDIOM_REQUESTS)
    cases = []
    for t in lines:
        w = t.split()
        for c in range(1, len(w)):
            a, b = " ".join(w[:c]), " ".join(w[c:])
            for f in ("ok", "lol", "um", "wait", "you know"): cases.append((a, f, b))
    new_held = {c: held_of([("B", "hey"), ("A", "hi"), ("A", c[0]), ("A", c[1]), ("A", c[2]), ("B", "ok")]) for c in cases}
    monkeypatch.setattr(hx, "joined_hits", old_joined_hits)
    old_held = {c: held_of([("B", "hey"), ("A", "hi"), ("A", c[0]), ("A", c[1]), ("A", c[2]), ("B", "ok")]) for c in cases}
    adjacent = {(a, b): held_of([("B", "hey"), ("A", "hi"), ("A", a), ("A", b), ("B", "ok")]) for a, f, b in cases}
    worse = []; more = 0
    for c in cases:
        extra = new_held[c] - old_held[c]; more += bool(extra)
        mapped = {k if k < 3 else k - 1 for k in extra if k != 3}
        if not mapped <= adjacent[(c[0], c[2])]: worse.append((c, sorted(mapped - adjacent[(c[0], c[2])])))
        assert old_held[c] <= new_held[c], c                                                      # nothing that was held is let go
    assert len(cases) >= 1500 and not worse, (len(cases), worse[:3])


def test_the_family_of_fillers_is_closed_and_cheap():
    for t in FILLERS: assert hx.is_filler(t), t
    for t in NOT_FILLERS: assert not hx.is_filler(t), t
    assert not hx.is_filler(None) and not hx.is_filler(5) and not hx.is_filler("   ")
    for n in (80000, 235000):
        for unit in (" ", "a", "9", "[", "(", ".", "ok ", "ok"):
            t0 = time.time(); assert not hx.is_filler(unit * n); assert time.time() - t0 < 0.1


# ==== 2. filetypes._col and the readers of a cell, a run, a PDF text and a CSV field ====================================================================================================================

def old_col(ref, fallback):
    m = re.match(r"([A-Za-z]+)", ref or "")
    if not m: return fallback
    n = 0
    for ch in m[1].upper(): n = n * 26 + ord(ch) - 64
    return n - 1


def test_col_gives_the_old_answer_for_every_real_column_and_a_cell_reference_of_235000_letters_is_cheap():
    import string
    for length in (1, 2, 3):
        for t in itertools.product(string.ascii_uppercase, repeat=length):
            ref = "".join(t) + "17"
            assert filetypes._col(ref, -9) == old_col(ref, -9), ref
    for ref in ("", "1A", " A1", "a1", "ab12", "XFD1", "XFE1", "A", "$A$1", None):
        assert filetypes._col(ref, -9) == old_col(ref, -9)
    for ref in ("AAAA1", "A" * 10 + "1", "A" * 11 + "1", "Z" * 50):
        assert filetypes._col(ref, -9) >= 16384 and old_col(ref, -9) >= 16384                      # past the last column: the reader drops the cell, as before
    for n in (80000, 235000):
        for fill in ("A", "z", " ", "9"):
            t0 = time.time(); got = filetypes._col(fill * n + "1", -9); dt = time.time() - t0
            assert dt < 0.05, (n, fill, dt)
            assert (got >= 16384) if fill in "Az" else got == -9


def _zip(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in files.items(): z.writestr(k, v)
    return b.getvalue()


def xlsx_with(cell):
    head = '<row r="1"><c r="A1" t="inlineStr"><is><t>who</t></is></c><c r="B1" t="inlineStr"><is><t>text</t></is></c></row>'
    row2 = '<row r="2"><c r="A2" t="inlineStr"><is><t>Ann</t></is></c>%s<c r="B2" t="inlineStr"><is><t>see you at five</t></is></c></row>' % cell
    return _zip({"[Content_Types].xml": '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="xml" ContentType="application/xml"/></Types>',
                 "xl/workbook.xml": '<?xml version="1.0"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="S" sheetId="1" r:id="rId1"/></sheets></workbook>',
                 "xl/_rels/workbook.xml.rels": '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="x" Target="worksheets/sheet1.xml"/></Relationships>',
                 "xl/worksheets/sheet1.xml": '<?xml version="1.0"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>%s%s</sheetData></worksheet>' % (head, row2)})


def docx_with(run):
    return _zip({"[Content_Types].xml": '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="xml" ContentType="application/xml"/></Types>',
                 "word/document.xml": '<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t xml:space="preserve">Ann: hello</w:t></w:r></w:p><w:p><w:r><w:t xml:space="preserve">%s</w:t></w:r></w:p></w:body></w:document>' % run})


@pytest.mark.parametrize("n", [80000, 235000])
@pytest.mark.parametrize("fill", ["A", " ", "9", "a"])
def test_a_hostile_spreadsheet_a_word_file_and_a_csv_field_are_read_in_a_blink(n, fill):
    s = fill * n
    cases = [("xlsx cell reference", lambda: filetypes.read(xlsx_with('<c r="%s1" t="inlineStr"><is><t>hello there my friend</t></is></c>' % s))),
             ("xlsx cell text", lambda: filetypes.read(xlsx_with('<c r="C2" t="inlineStr"><is><t xml:space="preserve">%s</t></is></c>' % s))),
             ("docx run", lambda: filetypes.read(docx_with(s))),
             ("csv field", lambda: parsing.parse(("who,text\nAnn,\"%s\"\nBob,ok\n" % s).encode(), "chat.csv")),
             ("csv plain field", lambda: parsing.parse(("who,text\nAnn,%s\nBob,ok\n" % s).encode(), "chat.csv"))]
    for name, f in cases:
        t0 = time.time()
        try: f()
        except Exception as e: assert type(e).__name__ in ("Unreadable", "NoTextInFile", "NotATextFile", "Error"), (name, type(e).__name__)
        assert time.time() - t0 < 2.0, (name, n, fill, time.time() - t0)


def test_a_hostile_pdf_text_is_read_in_a_blink():
    pytest.importorskip("pypdf")
    for n in (80000, 235000):
        stream = "BT /F1 12 Tf 10 700 Td (Ann: hello %s) Tj ET" % ("a" * n)
        objs = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>", "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
                "<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream), "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
        out = b"%PDF-1.4\n"; offs = []
        for i, o in enumerate(objs, 1): offs.append(len(out)); out += ("%d 0 obj\n%s\nendobj\n" % (i, o)).encode()
        x = len(out); out += ("xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)).encode() + b"".join(("%010d 00000 n \n" % o).encode() for o in offs)
        out += ("trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)).encode()
        t0 = time.time()
        try: filetypes.read(out)
        except Exception as e: assert type(e).__name__ in ("Unreadable", "NoTextInFile", "NotATextFile")
        assert time.time() - t0 < 3.0, (n, time.time() - t0)


# ==== 3. ocr_text: the same answers as before, and no run of blanks or brackets that grows with its square =========================================================================================

OLD_TICKS = r"(?:\s*(?:[✓✔√]{1,3}|[vVwWyYmM]{1,3}[lI1!]?|//|[✗xX]{1,2}|\\\\|\|{1,2}))?"
OLD_TIME_ONLY = re.compile(rf"^\s*[•·*~'’`´‘.\-–—]?\s*{T._TICKS_BEFORE}{T._TIME_BODY}\s*{OLD_TICKS}\s*$", re.I)
OLD_TIME_TAIL = re.compile(rf"^(?P<body>.*\S)\s+(?P<t>\d{{1,2}}[:.h]\d{{2}}(?::\d{{2}})?(?:\s?{T._AMPM})?)\s*(?P<ticks>(?:[✓✔√]{{1,3}}|[vVwWyY]{{1,3}}[lI1!]?|//|[✗xX]{{1,2}}|\\\\|\|{{1,2}})?)\s*$", re.I)
OLD_HEADER_DATE = r"(?:(?:today|yesterday|heute|gestern|dzisiaj|wczoraj|hoy|ayer|hier|hoje|ontem|oggi|ieri|сегодня|вчера|сьогодні|вчора)\s+(?:at|um|o|a|à|в|о|о godz\.?|godz\.?)?\s*)?"
OLD_HEADER = re.compile(rf"^(?P<name>[^\W\d_][^\n]{{0,34}}?)\s*[\s·•|—–\-,(\[]+\s*(?P<when>{OLD_HEADER_DATE}\d{{1,2}}[:.]\d{{2}}(?::\d{{2}})?(?:\s?[ap]\.?m\.?)?)\s*[)\]]?\s*$", re.I)
OLD_STATUS = re.compile(r"^(?:\d{1,3}\s?%|[345]g|lte|wi-?fi|wifi|e|edge|vpn|sos|\d{1,3}|\W{1,8})(?:\s+(?:\d{1,3}\s?%|[345]g|lte|wi-?fi|\d{1,3}|\W{1,6}))*$", re.I)


def old_time_of(text):
    m = OLD_TIME_ONLY.match(text)
    return T._hm(m["h"], m["m"], m["ap"], m["sep"]) if m else None


def old_split_time_tail(text):
    m = OLD_TIME_TAIL.match(text)
    if not m: return None
    t = re.match(rf"^{T._TIME_BODY}$", m["t"], re.I)
    hm = T._hm(t["h"], t["m"], t["ap"], t["sep"]) if t else None
    return (m["body"].rstrip(), hm) if hm else None


def old_split_header(text):
    t = text.strip(); ws = t.split()
    for k in range(min(6, len(ws) - 1), 1, -1):
        tail = " ".join(ws[-k:]); head = " ".join(ws[:-k]).strip(" -–—·•|,:([")
        if head and T.is_stamp(tail) and not old_time_of(tail) and T.looks_like_name(head): return head, tail
    m = OLD_HEADER.match(t)
    if m:
        name = m["name"].strip(" -–—·•|,:([")
        if T.looks_like_name(name): return name, m["when"].strip()
    return None


def old_unbalanced(text):
    t = re.sub(r"[:;=][\-']?[()\[\]]+|[()\[\]]+[\-']?[:;=]", "", text)
    t = re.sub(r"(?:(?<=\s)|^)(?:\d{1,2}|[A-Za-z])\)", "", t)
    for o, c in (("(", ")"), ("[", "]"), ("{", "}"), ("“", "”"), ("«", "»")):
        if t.count(o) != t.count(c): return True
    if t.count('"') % 2: return True
    return bool(re.fullmatch(r"\([^()]{3,}\)[.!?]?", t.strip()))


def old_is_status_text(text):
    t = text.strip()
    if old_time_of(t) is not None and not re.search(r"[✓✔√]", t): return True
    return bool(OLD_STATUS.match(t) or T._CARRIER.match(t))


def test_time_of_and_split_time_tail_give_the_old_answer_on_a_grid_of_openings_times_and_tails():
    openings = ["", " ", "  ", "• ", ". ", "- ", "~ ", "✓ ", "N/ ", "V ", "// ", "| ", "'", "\t", "Ok ", "Ok then ", "see you at 5 ", " Ok "]
    times = ["10:42", "5:58 PM", "5.58 pm", "17h58", "9:13:07", "10:4/", "3.14", "7:99", "24:00", "1:05 a.m.", "12:00 AM", "0:00", "10 : 42", "10:42pm", "99:99", "1:2"]
    tails = ["", " ", "  ", " vv", "  w", " ✓✓", " //", "vv", " xX", " √√ ", " vl", " x", " ✗", " \\\\", " |", " ||", " m", " Mx", " vv x", " ok", ".", " AM"]
    n = 0
    for o, t, tail in itertools.product(openings, times, tails):
        s = o + t + tail; n += 1
        assert T.time_of(s) == old_time_of(s), repr(s)
        assert T.split_time_tail(s) == old_split_time_tail(s), repr(s)
    assert n > 6000


def test_split_header_gives_the_old_answer_on_a_grid_of_names_separators_days_and_times():
    names = ["Marek Nowak", "Anna", "~ Sam", "+48 600 123 456", "Ewa K.", "a", "Zoë Müller-Smith", "Message", "online", "Today"]
    seps = [" ", "  ", ", ", " · ", " - ", " (", " [", "", " | ", " — ", ",", "\t"]
    days = ["", "today at ", "Yesterday ", "Mon ", "Mon 12 Mar ", "Feb 20 at ", "heute um ", "wczoraj o ", "dzisiaj godz. ", "Today "]
    times = ["10:42", "10:42 AM", "9:13:07", "9.13", "25:00"]
    tails = ["", ")", "]", " ", " )", " x", "  ]  "]
    for nm, sp, dy, tm, tl in itertools.product(names, seps, days, times, tails):
        s = nm + sp + dy + tm + tl
        assert T.split_header(s) == old_split_header(s), repr(s)


def test_unbalanced_and_misread_give_the_old_answer_on_every_short_string_of_signs_and_letters():
    alphabet = ["(", ")", "[", "]", ":", ";", "-", "'", "a", " ", "1", '"']
    n = 0
    for length in range(0, 6):
        for tup in itertools.product(alphabet, repeat=length):
            s = "".join(tup); n += 1
            assert T._unbalanced(s) == old_unbalanced(s), repr(s)
    assert n > 270000
    for s in ["l've been there (really", "ok :) :( ;-) :))", "(see you)", "1) one 2) two", "g00d morning", "She said: \"no", "((:", "x(((:", ")(:", "a))(:b", "Ola [name", "[1] (2)"]:
        assert T._unbalanced(s) == old_unbalanced(s)
    assert T.misread("PIease call me") and T.misread("(open") and not T.misread("See you at five.")


def test_is_status_text_gives_the_old_answer_on_every_short_row_of_status_words():
    words = ["5G", "LTE", "wifi", "Wi-Fi", "87%", "87 %", "5", "99", "100", "1234", "•", "...", "!", "e", "edge", "VPN", "SOS", "%", "(", "x", "10:42", "No service"]
    seps = [" ", "", "  ", "\t"]
    n = 0
    for k in (1, 2, 3):
        for tup in itertools.product(words, repeat=k):
            for sep in seps:
                s = sep.join(tup); n += 1
                assert T.is_status_text(s) == old_is_status_text(s), repr(s)
    assert n > 40000


def test_is_input_placeholder_gives_the_old_answer_and_a_long_text_is_not_one():
    base = ["Type a message", "type a new message", "iMessage", "Message", "Messages...", "lype a message", "Napisz wiadomość", "Escribe un mensaje", "Message #general", "Message @anna", "Reply...", "aa", "Hello", "Write a reply", "Text Message",
            "Schreib eine Nachricht", "Сообщение", "Add a comment...", "I will type a message to you", "type a message " * 3, "Send a message", ""]
    for b, pre, post in itertools.product(base, ["", " ", "  ", "\t", "…", "."], ["", ".", "…", "  ", "!", ")"]):
        s = pre + b + post
        got = T.is_input_placeholder(s)
        ref = any(bool(T._PLACEHOLDER.match(f.strip(" .…")) or T._PLACEHOLDER.match(f.strip())) for f in T._forms(s)) or (len(T.fold(s).strip(" .…")) >= 12 and any(__import__("difflib").SequenceMatcher(None, T.fold(s).strip(" .…"), p).ratio() >= 0.88 for p in T._SURE_PLACEHOLDERS))
        assert got == ref, repr(s)
    assert not T.is_input_placeholder("message " + "x" * 300) and not T.is_input_placeholder("type a message" + " " * 5 + "x" * 200)


HOSTILE_SWEEP = r"""
import sys, time, inspect
sys.path.insert(0, %(server)r)
from ptb_app import ocr_text as T
N = %(n)d
shapes = {k: v * N for k, v in {"blank": " ", "tab": "\t", "nbsp": " ", "bracket": "[", "close": "]", "paren": "(", "paren2": ")", "digit": "1", "dot": ".", "letter": "a", "colon": ":", "pipe": "|", "dash": "-", "tick": "v"}.items()}
for u in ("5 %% ", "• ", "wifi ", "1:23 ", "( ", "a, ", "Anna: ", "Ok 10:42 vv ", "a ", "1 ", ". "):
    shapes[u + "|x"] = u * (N // len(u)) + "x"
shapes["a blanks b"] = "a" + " " * N + "b"; shapes["Ok blanks time blanks x"] = "Ok" + " " * N + "10:42" + " " * N + "x"; shapes["name blanks colon"] = "Anna" + " " * N + ":"
shapes["bullet blanks time x"] = "•" + " " * N + "10:42 x"; shapes["Anna today blanks"] = "Anna today" + " " * N; shapes["Ok 10:42 blanks x"] = "Ok 10:42" + " " * N + "x"
worst = (0.0, "", "")
for name, f in inspect.getmembers(T, inspect.isfunction):
    if f.__module__ != T.__name__: continue
    ps = [p for p in inspect.signature(f).parameters.values() if p.default is inspect.Parameter.empty]
    if len(ps) != 1 or not ("str" in str(ps[0].annotation) and "list" not in str(ps[0].annotation) or ps[0].name == "text"): continue
    for k, s in shapes.items():
        t0 = time.time()
        try: f(s)
        except Exception: pass
        dt = time.time() - t0
        if dt > worst[0]: worst = (dt, name, k)
print("WORST %%.3f %%s %%s" %% worst)
"""


def test_no_function_of_ocr_text_is_slow_on_100000_blanks_brackets_digits_dots_or_letters():
    """Every function of ocr_text that reads one text, on 36 hostile shapes of 100,000 characters. Run in its own process with a time limit, so that a pattern that grows with the square or the cube fails the test instead of hanging it
    (before this round split_header and is_status_text did not finish at 1,500 characters; time_of and _unbalanced took half a minute at 80,000)."""
    r = subprocess.run([sys.executable, "-B", "-c", HOSTILE_SWEEP % {"server": SERVER, "n": 100000}], capture_output=True, text=True, timeout=240)
    line = [l for l in r.stdout.splitlines() if l.startswith("WORST")]
    assert line, (r.stdout[-300:], r.stderr[-300:])
    worst = float(line[0].split()[1]); assert worst < 1.0, line[0]


@pytest.mark.parametrize("name", ["time_of", "split_header", "split_time_tail", "_unbalanced", "misread", "is_input_placeholder", "is_status_text"])
@pytest.mark.parametrize("shape", ["blank", "bracket", "digit", "dot", "paren_blank"])
def test_the_seven_functions_of_the_third_check_are_cheap_on_235000_characters(name, shape):
    s = {"blank": " " * 235000, "bracket": "[" * 235000, "digit": "1" * 235000, "dot": "." * 235000, "paren_blank": "( " * 117500}[shape]
    f = getattr(T, name); t0 = time.time(); f(s); assert time.time() - t0 < 0.5, (name, shape, time.time() - t0)


def test_the_longest_text_the_functions_read_is_not_shorter_than_what_the_layout_makes():
    from ptb_app import ocr_layout
    assert T.TEXT_MAX >= ocr_layout.MAX_MESSAGE_CHARS and T.LINE_MAX >= 100 and T.PLACEHOLDER_MAX >= 60


# ==== 4. Sessions.sweep ==================================================================================================================================================================================

class Clock:
    def __init__(self): self.t = 1000.0
    def __call__(self): return self.t


def test_sweep_drops_the_expired_sessions_under_the_lock_and_says_how_many():
    clk = Clock(); s = ocr_routes.Sessions(clock=clk); a = s.add("aaaaaaaa"); clk.t += config.EXPIRY_SECONDS / 2; b = s.add("bbbbbbbb")
    assert s.counts() == 2 and s.sweep() == 0 and s.counts() == 2                                # nothing is old enough
    a.draft = [{"text": "a draft"}]
    clk.t += config.EXPIRY_SECONDS / 2 + 1
    assert s.sweep() == 1 and s.counts() == 1 and a.cancel.is_set() and not b.cancel.is_set()     # the old one is gone and told to stop; the young one stays
    clk.t += config.EXPIRY_SECONDS + 1
    assert s.sweep() == 1 and s.counts() == 0 and s.sweep() == 0
    held = threading.Event(); done = threading.Event(); out = []
    s.add("cccccccc")
    def other():
        with s._lock: held.set(); done.wait(2)
    th = threading.Thread(target=other, daemon=True); th.start(); held.wait(2)
    t = threading.Thread(target=lambda: out.append(s.sweep()), daemon=True); t.start(); time.sleep(0.15)
    assert not out, "sweep must wait for the lock"
    done.set(); t.join(2); th.join(2); assert out == [0]


def test_the_housekeeping_calls_the_public_sweep_and_still_works_without_one(monkeypatch):
    calls = []
    class Stub:
        _lock = threading.RLock()
        def sweep(self): calls.append("sweep"); return 0
        def _purge(self): calls.append("purge")
    monkeypatch.setattr(ocr_routes, "sessions", Stub()); app_main._sweep_pictures(); assert calls == ["sweep"]
    class Old:
        _lock = threading.RLock()
        def _purge(self): calls.append("purge")
    monkeypatch.setattr(ocr_routes, "sessions", Old()); app_main._sweep_pictures(); assert calls == ["sweep", "purge"]
    clk = Clock(); real = ocr_routes.Sessions(clock=clk); monkeypatch.setattr(ocr_routes, "sessions", real); real.add("zzzzzzzz"); clk.t += config.EXPIRY_SECONDS + 1
    app_main._sweep_pictures(); assert real.counts() == 0


# ==== 5. review_item: _de_compound, spaced_out, held_alone, _alone and the name of a reviewer =======================================================================================================

def old_de_compound(f):
    for k in range(3, len(f) - 3):
        t = f[k:]
        if t in RI._DE_HEADS: return True
        for e in RI._DE_ENDINGS:
            if len(t) - len(e) >= 4 and t.endswith(e) and t[:-len(e)] in RI._DE_HEADS: return True
    return False


def test_de_compound_gives_the_old_answer_and_a_word_of_235000_letters_costs_what_a_short_one_does():
    heads = sorted(RI._DE_HEADS)[:60]; fronts = ["", "a", "abc", "handy", "geburtstags", "kaffee", "xx", "haus", "zzzzzzzzzzzzzzzzzzzz"]; ends = ["", "n", "en", "er", "ern", "nen", "es", "se", "ses", "s", "e"]
    n = 0
    for fr, h, e in itertools.product(fronts, heads, ends):
        w = RI._fold(fr + h + e); n += 1
        assert RI._de_compound(w) == old_de_compound(w), w
    rng = random.Random(5)
    for _ in range(3000):
        w = "".join(rng.choice("abcdefghnrstuz") for _ in range(rng.randint(1, 30))); assert RI._de_compound(w) == old_de_compound(w), w
    assert n > 4000 and RI._de_compound("handynummer") and RI._de_compound("geburtstagsgeschenk") and not RI._de_compound("ab")
    for L in (4000, 80000, 235000):
        t0 = time.time(); RI._de_compound("a" * L); RI._de_compound("a" * L + "handynummer"); assert time.time() - t0 < 0.05, L
    assert RI._de_compound("a" * 235000 + "handynummer")


def test_spaced_out_gives_the_old_answer_and_one_long_piece_does_not_multiply_the_work():
    def old(text):
        toks = str(text or "").split(); n = len(toks)
        if not 6 <= n <= 60 or sum(1 for x in toks if len(x) == 1) < 0.7 * n: return False
        def join(cuts):
            out = []; last = 0
            for c in cuts: out.append(" ".join(toks[last:c])); last = c
            out.append(" ".join(toks[last:]))
            return "  ".join(out)
        if any(RI.is_handoff(join((i,))) for i in range(2, n - 1)): return True
        return n <= 24 and any(RI.is_handoff(join((i, j))) for i in range(2, n - 3) for j in range(i + 2, n - 1))
    lines = ["t y p e d  l i k e  t h i s", "k i l l  y o u", "k i l l y o u", "h e l l o  t h e r e  f r i e n d", "I w i l l  k i l l  y o u", "a b c d e f g", "see you at five", "w i l l  h u r t  y o u  t o d a y",
             "i  w i l l  b r e a k  y o u r  n o s e", "a a a a a a a a", "p i l l s  t o n i g h t  I  w i l l  t a k e  t h e m", ""]
    for s in lines: assert RI.spaced_out(s) == old(s), s
    assert RI.spaced_out("k i l l  y o u  n o w") == old("k i l l  y o u  n o w")
    for N in (500, 4000):
        for s in ("a " * 20 + "x" * N, "a " * 12 + "x" * N + " " + "a " * 11, "a " * 59 + "x" * N):
            t0 = time.time(); RI.spaced_out(s); assert time.time() - t0 < 0.6, (N, time.time() - t0)         # 1.9 to 2.6 seconds before


def test_held_alone_and_alone_and_the_name_of_a_reviewer_hold_a_text_nobody_could_have_typed_unread_and_fast():
    ordinary = ["See you at five.", "Thanks, bye", "Marla", "Ann K.", "I will kill you tonight", "I want to die", "Zabiję cię", ""]
    for s in ordinary:
        assert RI.held_alone(s) == (RI.is_handoff(s) or RI.completes_a_threat(s) or RI.spaced_out(s)), s
        assert RI._alone(s, True, None) == (RI.is_handoff(s) or RI.spaced_out(s) or RI.completes_a_threat(s)), s
    assert RI.READ_MAX == hx.MAX_CHARS == 20000
    for n in (RI.READ_MAX + 1, 80000, 235000):
        for fill in (" ", "a", "I ", "(", "1"):
            s = fill * (n // len(fill) + 1)
            t0 = time.time(); assert RI.held_alone(s) and RI._alone(s, True, None) and RI._alone(s, False, {}) and RS._held_name(s); assert time.time() - t0 < 0.05, (n, fill)
    memo = {}; RI._alone("x" * 30000, True, memo); assert memo == {}, "a huge line is not kept in the memo"
    line = "x" * RI.READ_MAX                                                                       # at the cap the line is screened as before
    assert RI.held_alone(line) == (RI.is_handoff(line) or RI.completes_a_threat(line) or RI.spaced_out(line))


def test_the_name_of_a_reviewer_is_cut_before_the_screens_read_it_on_the_paths_that_type_it_and_bounded_on_the_one_that_reads_a_file(monkeypatch):
    """PATHS. clean_reviewer: 1 to 24 characters (_NAME_OK) BEFORE _held_name; the API (review_routes) cuts at 24 before that. Messages are cut at config.MAX_TEXT_CHARS (4,000) when the file is parsed, before any screen.
    The one path with no cut is the rescreen of a review file that was changed by hand: _held_name(stored text); it is bounded now by held_alone (READ_MAX)."""
    seen = []; real = RS._held_name
    monkeypatch.setattr(RS, "_held_name", lambda n: (seen.append(len(n)), real(n))[1])
    for name in ("Marla", "a" * 24, "a" * 25, "a" * 80000, " ".join(["ab"] * 40000), "x" * 235000):
        RS.clean_reviewer(name)
    assert seen and max(seen) <= 24, seen
    assert config.MAX_TEXT_CHARS == 4000 and parsing._clip("x" * 9000).__len__() <= config.MAX_TEXT_CHARS + 1


def test_a_review_file_changed_by_hand_with_a_huge_name_and_a_huge_quote_is_screened_without_the_screens_reading_them(monkeypatch):
    """The one path with no cut: a stored name and a stored quote of 235,000 and 200,000 characters. The hand-off screens must not be given a text longer than they read (READ_MAX); the name becomes "Me", the quote is not kept."""
    from test_audit3_mask_review import old_file, rows_of
    seen = []
    for mod in (RI, pipeline):
        real = mod.is_handoff
        monkeypatch.setattr(mod, "is_handoff", lambda text, *a, _real=real, **k: (seen.append(len(text)), _real(text, *a, **k))[1])
    old_file([([{"who": "P2", "text": "ok"}], [{"who": "P1", "text": "See you then. " + "x" * 200000}, {"who": "P2", "text": "fine"}], "n" * 235000)])
    t0 = time.time(); RS.store.rows(); dt = time.time() - t0
    rows = rows_of()
    assert seen and max(seen) <= RI.READ_MAX, max(seen)                                              # the screens read lines, never the huge text
    assert dt < 10.0, dt
    assert rows and rows[0]["reviewer"] == RS.DEFAULT_REVIEWER                                      # a name that long is not a name: it becomes "Me"
    assert "x" * 1000 not in json.dumps(rows[0]["excerpts"])                                         # the huge quote is not kept
