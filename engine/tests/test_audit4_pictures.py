"""Fixes after the THIRD independent check of reading pictures (V3-P1 to V3-P5, C-05, C-07 and what the line-by-line comparison with the copy from before wave 3 found). Everything is made up: boxes written by hand, boxes that
Apple's Vision found on SYNTHETIC pictures (tests/ocr_fixtures/a4_*.json, drawn by tests/audit4_shots.py and recorded by `python tests/make_ocr_fixtures.py audit4`), and a few pictures read by the real reader (skipped when
this is not a Mac). No real chat, no real screenshot, no real document and no real person. Only DRAWN pictures were measured: nothing here says how real screenshots of these apps read.

  V3-P1  a list of names and times (Slack, Discord, Mattermost, Google Chat) in which one person's run of messages shares ONE header was read as one column of text, with the names and the times left in the words and nothing
         marked. Now it is a list: the names, the times, "Check this" on the lines that go on from a header.
  V3-P2  photos of a screen with other text on the desk, and a screen that stands off centre (see the tests of that part)
  V3-P3  a menu as a phone screenshot was a chat with made-up people ("The Green Door", "Mains"): headings that come again count as names that come again. Now a page with the strong signs of a document is asked about and
         nobody is made of a heading.
  V3-P4  (a regression) a chat cut out of its screen with one person's bubbles only (3 to 5 messages, nothing of a chat app around them) was asked "This may not be a chat" since wave 3; before it was not. A short page of
         one side is asked about only when its messages stand as the lines of a page of text, not with the room of bubbles round them.
  V3-P5  scrolled pictures whose header is read another way on the next picture ("Marcus" and ") Marcus"): the header stayed in the messages and hid the repeated lines, so they were said twice.
  C-05   (a regression) a transcript of "Name: text" lines with three or more names, of which fewer than two write twice, lost every name since wave 3.
  C-07   (a regression) a damaged picture whose header says 0 by 0 said "no words found, try a sharper picture"; it said "could not open the picture" before.

The comparison with the old copy is pinned in two ways: the fixtures hold what the copy from before wave 3 made of the same boxes (`old`, see `audit4_shots.score`), and the grids of C-05 and V3-P4 hold, cell by cell, what that copy
said (`OLD_*`), so that an old behaviour that was lost cannot be lost again without a test saying so."""
import io, json, re, sys
from datetime import date

import pytest
import ocrfakes
from ocrfakes import page
from ptb_app import ocr, ocr_layout as LY, ocr_text as T
from test_ocr_layout import bubble, chat_page

import audit4_shots as A4

TODAY = date(2026, 10, 30)
A4_NAMES = list(A4.SCENES)


def build(pages: list[dict], pdf: bool = False) -> dict:
    return LY.build([dict(p, n=i, pdf=pdf) for i, p in enumerate(pages, 1)], today=TODAY)


def fixture(name: str) -> tuple[dict, dict]:
    f = ocrfakes.fixture(f"a4_{name}")
    return f, build(f["pages"])


def family(fam: str) -> list[str]:
    return [n for n in A4_NAMES if A4.SCENES[n][2] == fam]


def asked(res: dict) -> bool:
    return res["summary"]["chat_like"] is False


def people(res: dict) -> list[str]:
    return sorted({m["who"] for m in res["messages"] if m["who"]})


# ---- the pictures: new against the copy from before wave 3 ------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_there_are_at_least_sixty_new_drawn_pictures_and_each_has_the_boxes_the_truth_and_what_the_old_copy_made_of_it():
    assert len(A4_NAMES) >= 60 and len({n for n in A4_NAMES}) == len(A4_NAMES)
    pictures = sum(len(ocrfakes.fixture(f"a4_{n}")["pages"]) for n in A4_NAMES)
    assert pictures >= 70                                                                                                   # (a scrolled chat is three pictures)
    for n in A4_NAMES:
        f = ocrfakes.fixture(f"a4_{n}")
        assert f["pages"] and f["family"] == A4.SCENES[n][2] and "old" in f and f["old"]["messages"] >= 1, n


@pytest.mark.parametrize("name", family("lists"))
def test_a_list_in_which_a_run_of_messages_shares_one_header_is_a_list_with_its_names_and_is_never_worse_than_before(name):
    f, res = fixture(name); new = A4.score(res, f["truth"]); old = f["old"]
    assert res["summary"]["layout"] == "named" and res["summary"]["chat_like"] is not False, new
    assert new["who_ok"] >= max(old["who_ok"], 0.85 * new["found"]) and new["found"] >= old["found"] - 1, (new, old)        # the names, and no message lost
    assert new["who_silent"] <= old["who_silent"] and new["extra"] <= old["extra"], (new, old)                             # a wrong name says "Check this"; no more junk lines than before
    assert not [m for m in res["messages"] if re.search(r"\b\d{1,2}:\d{2}\s?(?:AM|PM)\b", m["text"]) and m["who"] and m["text"].startswith(m["who"])]       # the name and the time are not left in the words


def test_the_lists_as_a_whole_old_against_new():
    new = [A4.score(fixture(n)[1], fixture(n)[0]["truth"]) for n in family("lists")]; old = [fixture(n)[0]["old"] for n in family("lists")]
    assert sum(1 for s in new if s["layout"] == "named") == len(new) == 16 and sum(1 for s in old if s["layout"] == "named") <= 2                  # measured: 16 of 16 against 2 of 16
    assert sum(s["who_ok"] for s in new) >= 150 and sum(s["who_ok"] for s in old) <= 10                                                        # measured: 160 of 163 found against 4 of 149
    assert sum(s["who_silent"] for s in new) <= 1


@pytest.mark.parametrize("name", [n for n in family("lists")])
def test_a_message_that_goes_on_under_a_header_says_check_this_and_the_message_with_its_own_header_does_not(name):
    f, res = fixture(name)
    guessed = [m for m in res["messages"] if m["who"] and m["check"]]; own = [m for m in res["messages"] if m["who"] and m["t"] and not m["check"]]
    assert own and len(own) >= len({m["who"] for m in res["messages"] if m["who"]}) - 1 and (guessed or len(res["messages"]) <= len(own) + 1)


@pytest.mark.parametrize("name", family("crops"))
def test_a_chat_cut_out_of_its_screen_with_the_room_of_bubbles_between_its_messages_is_not_asked_about_as_before_wave_3(name):
    f, res = fixture(name); old = f["old"]
    assert res["summary"]["chat_like"] is None and old["chat_like"] is None and res["summary"]["messages"] == old["messages"]       # 14 of 14: no question, and no message lost or added
    assert A4.score(res, f["truth"])["found"] == len(f["truth"]) and A4.score(res, f["truth"])["side_ok"] == len(f["truth"])


def test_the_cost_that_is_left_is_a_chat_cut_out_with_almost_no_room_between_the_bubbles_it_is_asked_about_and_the_old_copy_did_not():
    got = {n: asked(fixture(n)[1]) for n in family("snug")}; old = {n: fixture(n)[0]["old"]["chat_like"] is False for n in family("snug")}
    assert not any(old.values()) and 3 <= sum(got.values()) <= 5 and len(got) == 6                                          # measured: 4 of 6 snug crops are asked about (and 0 of 14 roomy ones): the person can always go on


@pytest.mark.parametrize("name", family("pages"))
def test_a_short_page_of_text_is_asked_about_when_its_lines_stand_close_together_and_never_with_a_person_made_of_a_heading(name):
    f, res = fixture(name)
    assert people(res) == [] and res["summary"]["layout"] != "named"
    assert asked(res) or name in ("page_note_0", "page_note_1")                                                             # the two notes whose lines are spaced like bubbles are not asked about: the same as before wave 3


def test_short_pages_of_text_as_a_whole_old_against_new():
    got = [asked(fixture(n)[1]) for n in family("pages")]; old = [fixture(n)[0]["old"]["chat_like"] is False for n in family("pages")]
    assert sum(got) == 10 and sum(old) == 6 and all(g or not o for g, o in zip(got, old))                                    # 10 of 12 asked (wave 3 asked 12 of 12, the copy before it 6): none that was asked before is lost


@pytest.mark.parametrize("name", family("menus"))
def test_a_menu_as_a_phone_screenshot_is_asked_about_and_nobody_is_made_of_a_heading(name):
    f, res = fixture(name)
    assert asked(res) and people(res) == [] and res["suggested_names"] == {"left": None, "right": None} and res["summary"]["layout"] != "named", (name, res["summary"]["layout"])


@pytest.mark.parametrize("name", family("scrolls"))
def test_a_scrolled_chat_whose_header_is_read_another_way_on_the_next_picture_has_every_message_once(name):
    f, res = fixture(name); new = A4.score(res, f["truth"]); old = f["old"]
    assert not [m for m in res["messages"] if re.fullmatch(r"[)(\[\]|•\s]*[A-Z][a-z]+", m["text"]) and m["text"].strip(") ") in ("Marcus", "Selin", "Tobias", "Wanda")]      # the header is not a message
    assert new["extra"] <= old["extra"] and new["found"] >= old["found"] - 2 and abs(new["messages"] - 42) <= max(abs(old["messages"] - 42), 1), (new, old)


def test_the_scrolled_chats_as_a_whole_old_against_new():
    new = [A4.score(fixture(n)[1], fixture(n)[0]["truth"]) for n in family("scrolls")]; old = [fixture(n)[0]["old"] for n in family("scrolls")]
    assert sum(s["messages"] for s in new) == 252 and sum(s["messages"] for s in old) >= 262                                  # measured: 252 messages for 252 (the copy before wave 3 gave 265 or more)


@pytest.mark.parametrize("name", family("transcripts"))
def test_a_transcript_of_name_and_text_lines_with_three_to_five_people_keeps_every_name(name):
    f, res = fixture(name); new = A4.score(res, f["truth"]); old = f["old"]
    assert new["who_ok"] == new["who_total"] == len(f["truth"]) == old["who_ok"] and res["summary"]["chat_like"] is not False and res["summary"]["layout"] == "named"


@pytest.mark.parametrize("name", family("forms"))
def test_the_lines_of_a_form_are_still_not_people_as_wave_3_made_them(name):
    f, res = fixture(name)
    assert people(res) == [] and asked(res) and any(m["text"].startswith(("Serves", "Prep", "Cook", "Cost", "Level")) for m in res["messages"])           # the label stays in the words


def test_every_picture_that_the_old_copy_read_well_is_read_at_least_as_well_now():
    """The line-by-line comparison that wave 3 lacked: for every drawn picture, no message less, no side or name less right, no more junk, no more silent wrong names, no question that was not asked before for a chat
    (the one exception that is the aim of wave 3: forms and short pages of text)."""
    lost = []
    for n in A4_NAMES:
        f, res = fixture(n); new = A4.score(res, f["truth"]); old = f["old"]; fam = f["family"]
        if fam in ("forms", "pages", "menus"): continue
        if fam == "snug" and asked(res): continue                                                                           # the known cost (see above)
        if new["found"] < old["found"] - (1 if fam == "scrolls" else 0) or new["side_ok"] < old["side_ok"] - (1 if fam == "scrolls" else 0) or new["who_ok"] < old["who_ok"] or new["extra"] > old["extra"] or new["who_silent"] > old["who_silent"]: lost.append(n)
        if asked(res) and old["chat_like"] is not False and fam not in ("snug",): lost.append(n + " asked")
    assert not lost, lost


# ---- C-05: a transcript of "Name: text" lines with three or more names (a grid: names x who writes again x what is said) --------------------------------------------------------------------------------------------------------

NAMESETS = {3: ["Ann", "Ben", "Cleo"], 4: ["Ann", "Ben", "Cleo", "Dan"], 5: ["Ann", "Ben", "Cleo", "Dan", "Eli"]}
SAYS = {"talk": ["are we still on for Friday?", "yes, seven at the usual place", "I can only come at eight", "I am out of town this week", "count me in", "ok, then next week", "I will book the table"],
        "answers": ["ok", "yes", "fine", "sure", "later", "thanks", "no", "maybe"],
        "values": ["4", "ten minutes", "fifteen minutes", "low", "easy", "Grey", "128 GB"]}


def transcript_cell(n: int, again: str, kind: str) -> tuple[dict, list[str]]:
    """A page of lines "Name: text" (a notes app): `n` people, each once, then `again` (none, one, two) of them once more, and what they say (`kind`). Returns (the page, the names in the order of the lines)."""
    names = NAMESETS[n] + {"none": [], "one": [NAMESETS[n][0]], "two": NAMESETS[n][:2]}[again]; says = SAYS[kind]
    lines = [("9:41", 94, 16, 206, 62)] + [(f"{w}: {says[i % len(says)]}", 90, 300 + 120 * i, 90 + 22 * len(f"{w}: {says[i % len(says)]}"), 346 + 120 * i) for i, w in enumerate(names)]
    return page(lines, width=1080, height=2400), names


CELLS = [(n, again, kind) for n in (3, 4, 5) for again in ("none", "one", "two") for kind in ("talk", "answers", "values")]
# what the copy from before wave 3 did in each of the 27 cells (run on the same boxes when this was written): were the names kept? (3 names that each write once are 3 lines: too few to be read as "Name: text" lines at all)
OLD_NAMES_KEPT = {c: not (c[0] == 3 and c[1] == "none") for c in CELLS}


@pytest.mark.parametrize("n,again,kind", CELLS)
def test_names_that_say_things_to_each_other_stay_names_in_a_transcript_whatever_the_number_of_names_and_who_writes_again(n, again, kind):
    pg, names = transcript_cell(n, again, kind); res = build([pg]); got = [m["who"] for m in res["messages"]]
    if kind in ("talk", "answers"): assert (got == names) == OLD_NAMES_KEPT[(n, again, kind)], (got, names)                  # exactly as before wave 3, cell by cell
    elif again == "two": assert got == names                                                                                  # two people who each write twice are a conversation, whatever they say
    else: assert all(w is None for w in got)                                                                                   # values after a short word, nobody writes twice but one: a form or a scoreboard, as wave 3 made it
    if got == names: assert res["summary"]["layout"] == "named"


def test_the_two_real_vision_transcripts_of_the_checker_keep_their_names():
    f = ocrfakes.fixture("a4_talk_0"); res = build(f["pages"])
    assert [m["who"] for m in res["messages"]] == [t["who"] for t in f["truth"]] and f["wave3"]["who_ok"] < f["old"]["who_ok"] == len(f["truth"])


def test_a_name_that_is_a_word_of_a_form_still_makes_three_names_that_write_once_into_a_form():
    rows = lambda *w: [{"who": n, "head": None, "kind": "table", "text": t} for n, t in w]
    assert LY.labels_not_people(rows(("Serves", "4"), ("Prep", "ten minutes"), ("Cook", "fifteen minutes")), "prefix")                         # words of a form: labels
    assert LY.labels_not_people(rows(("Mechanism", "a pull then a push"), ("Function", "keeps contact"), ("Context", "after a fight")), "prefix")      # values after a short word: labels
    assert not LY.labels_not_people(rows(("Ann", "are we still on for Friday?"), ("Ben", "yes, seven at the usual place"), ("Cleo", "I can only come at eight"), ("Ann", "ok")), "prefix")
    assert not LY.labels_not_people(rows(("Ann", "ok"), ("Ben", "yes"), ("Cleo", "fine")), "prefix")                                           # answers that people send alone are talk


# ---- V3-P4: a short page of one side (a grid: how many messages x which side x how much room between them x what they say) ------------------------------------------------------------------------------------------

def one_side_cell(n: int, side: str, room: float, kind: str) -> dict:
    """`n` bubbles on one side, no status bar, no header, no box to type in. `room` is the gap between two bubbles in line heights (the line is 52 px high)."""
    says = {"sentences": ["Where were you last night?", "I waited an hour at the station.", "Do not bother answering me.", "Fine, I will call you tomorrow.", "Bring the keys when you come."],
            "words": ["Ok", "Yes", "Thanks", "Fine", "Sure"]}[kind]; out = []; y = 60.0
    for i in range(n):
        t = says[i]; w = len(t) * 24 if kind == "sentences" else len(t) * 30 + 20; x0 = 81 if side == "left" else 1093 - w
        out.append((t, x0, y, x0 + w, y + 52)); y += 52 * (1 + room)
    return page(out, width=1170, height=int(y + 80))


ROOMS = {"bubbles_1_0": 1.0, "bubbles_1_4": 1.4, "bubbles_1_8": 1.8, "text_0_75": 0.75}
ONE_SIDE = [(n, side, room, kind) for n in (3, 4, 5) for side in ("left", "right") for room in ROOMS for kind in ("sentences", "words")]
OLD_ASKED = {c: None for c in ONE_SIDE}                                                                                      # what the copy from before wave 3 said in each of these 48 cells (run when this was written): nothing, the question was never asked for a short page without the look of a document


@pytest.mark.parametrize("n,side,room,kind", ONE_SIDE)
def test_a_short_page_of_one_side_is_asked_about_only_when_its_messages_stand_as_the_lines_of_a_page(n, side, room, kind):
    res = build([one_side_cell(n, side, ROOMS[room], kind)]); verdict = res["summary"]["chat_like"]
    assert [m["side"] for m in res["messages"]] == [side] * n, [m["side"] for m in res["messages"]]                                    # the sides and the messages are as before
    if room.startswith("bubbles") or side == "right": assert verdict is OLD_ASKED[(n, side, room, kind)] is None                    # the crop of a chat (and messages on the right: a sign of a chat): not asked, as before wave 3
    else: assert verdict is False and OLD_ASKED[(n, side, room, kind)] is None                                                  # lines on the left close together: asked (wave 3)


def test_one_message_of_several_lines_that_wrap_is_a_bubble_and_one_of_lines_of_all_lengths_is_a_list():
    wrap_ = [("Where were you last night, you said you", 90, 300, 880, 346), ("would be home by seven and I waited", 90, 350, 880, 396), ("for an hour at the station.", 90, 400, 640, 446)]
    lst = [("milk", 90, 300, 300, 346), ("brown bread and butter", 90, 350, 700, 396), ("tomatoes", 90, 400, 400, 446), ("rice", 90, 450, 250, 496)]
    assert build([page(wrap_, width=1080, height=2400)])["summary"]["chat_like"] is None and build([page(lst, width=1080, height=2400)])["summary"]["chat_like"] is False


# ---- V3-P1: a list in which a run of messages shares one header (boxes made by hand) ---------------------------------------------------------------------------------------------------------------------------------------

def slack_page(runs: list[tuple[str, str, list[str]]], *, split: bool = False, avatar: str = "", W: int = 1080, H: int = 2400, gap: float = 40) -> dict:
    """A list as Slack draws it: one header "Name  9:04 AM" for each run, the messages of the run under it one under the other. `runs` is [(name, time, [texts])]; `split` gives the name and the time as two boxes;
    `avatar` is the piece of the avatar that the reader joined to the front of the header: "letter", "stray", "sign" or "two" (see below)."""
    boxes = [("9:41", 70, 20, 180, 60), ("# project-apollo", 50, 150, 400, 200)]; y = 300.0
    for who, when, texts in runs:
        nw = len(who) * 26
        if split: boxes += [(who, 139, y, 139 + nw, y + 40), (when, 139 + nw + 18, y + 6, 139 + nw + 18 + len(when) * 16, y + 34)]
        else:
            front = {"": "", "letter": who[:1], "stray": "A", "sign": ",", "two": "".join(w[:1] for w in who.split()[:2])}[avatar]                    # a piece of the avatar in front of the header: the right letter, a wrong one, the edge of a circle, the two letters of Teams
            boxes.append(((front + " " if front else "") + f"{who} {when}", 139 - (60 if front else 0), y, 139 + nw + 18 + len(when) * 16, y + 40))
        y += 54
        for t in texts: boxes.append((t, 139, y, 139 + len(t) * 22, y + 40)); y += 40 + gap
        y += 36
    return page(boxes + [("Message #project-apollo", 60, H - 130, 400, H - 90)], width=W, height=H)


RUNS = [("Priya Nair", "10:04 AM", ["Slides are attached", "Tests pass on my machine", "Can someone check staging", "Standup in five minutes", "Looking at it now"]), ("Amira Haddad", "10:08 AM", ["Deploy finished without errors"]),
        ("Tom Becker", "10:11 AM", ["Slides are attached too", "Thanks for the quick turnaround"])]
TRUTH = [(w, t) for w, _when, ts in RUNS for t in ts]


@pytest.mark.parametrize("split", [False, True])
@pytest.mark.parametrize("avatar", ["", "letter", "stray", "sign", "two"])
def test_a_list_with_one_header_for_a_run_of_messages_gives_each_message_to_its_person_the_ones_without_a_header_say_check_this(split, avatar):
    res = build([slack_page(RUNS, split=split, avatar="" if split else avatar)]); ms = [m for m in res["messages"] if m["text"] and m["text"] != "# project-apollo"]
    assert res["summary"]["layout"] == "named" and res["summary"]["chat_like"] is True
    assert [(m["who"], m["text"]) for m in ms] == TRUTH, [(m["who"], m["text"]) for m in ms]
    assert [m["check"] for m in ms] == [False, True, True, True, True, False, False, True]                                  # the first message under a header is sure, the ones that go on from it are a guess
    assert [m["t"] for m in ms if not m["check"]] == ["10:04", "10:08", "10:11"]                                           # the times of the headers are the times of the messages
    assert not [m for m in ms if re.search(r"\d:\d\d", m["text"]) or m["text"].startswith(("A ", ", ", "PN ", "P "))]         # no name, no time and no piece of an avatar is left in the words


def test_a_list_is_not_taken_for_a_list_of_names_and_times_when_it_is_something_else():
    lines = lambda *t: [(x, 120, 300 + 90 * i, 120 + 24 * len(x), 346 + 90 * i) for i, x in enumerate(t)]
    plan = page(lines("Doors 18:00", "Music 20:00", "Free entry for everyone", "Linden Road Hall"), width=1080, height=2400)                                                          # two times and a header with nothing under it
    assert build([plan])["summary"]["layout"] != "named" and not LY.grouped_list([], [LY.Ln("Doors 18:00", 1.0, 120, 400, 300, 346, 1, 1080, 2400, 0, 0, 0, 0)], set())
    week = page(lines("Friday 10:30", "Bring the keys", "Monday 9:00", "Call the school", "Tuesday 14:00", "Dentist"), width=1080, height=2400)                                         # a plan of the week: days are not senders
    assert build([week])["summary"]["layout"] != "named" and not any(m["who"] for m in build([week])["messages"])
    chat = chat_page([("left", ["Friday 10:30", "at the station"]), ("right", ["Ok"]), ("left", ["Monday 9:00", "at the office"]), ("right", ["Fine"]), ("left", ["Great"])], start=300)
    assert build([page(chat)])["summary"]["layout"] == "two_sides"                                                              # bubbles on both sides: a chat, even when two of its messages start like a header
    menu = page(lines("Starters", "Soup of the day 5.50", "Bruschetta: 6.00", "Mains", "Beef burger 12.50", "Cheesecake: 6.00", "Ice cream 4.50"), width=1080, height=2400)         # "Bruschetta: 6.00" is not a name and a time
    assert not any(m["who"] for m in build([menu])["messages"])


def test_the_letter_of_an_avatar_that_the_reader_joined_to_a_name_is_taken_away_only_when_it_is_one():
    def trimmed(text: str, x0: float = 40.0) -> str:
        pg = LY.read_page(page([("a line of the text of the page", 139, 300, 700, 340), ("another line of the text", 139, 360, 700, 400), ("a third line of the text", 139, 420, 700, 460), (text, x0, 500, 640, 540)], width=1080, height=2400), 1)
        LY.trim_avatar_letters(pg); return [l.text for l in pg.lines if l.text.endswith(("AM", "PM"))][0]
    assert trimmed("A Amira Haddad 10:08 AM") == "Amira Haddad 10:08 AM" and trimmed(", Greta Vogel 09:19 AM") == "Greta Vogel 09:19 AM" and trimmed("PN Priya Nair 10:04 AM") == "Priya Nair 10:04 AM"
    assert trimmed("\u2022 Hana Ito 9:35 AM") == "Hana Ito 9:35 AM" and trimmed("K Greta Vogel 9:40 AM") == "Greta Vogel 9:40 AM"                          # a letter that is not the first letter of the name, at the place of an avatar: the reader got it wrong
    assert trimmed("Ed Sheeran 10:04 AM", 139) == "Ed Sheeran 10:04 AM" and trimmed("A. Sharma 10:04 AM", 139) == "A. Sharma 10:04 AM" and trimmed("K Greta Vogel 9:40 AM", 139) == "K Greta Vogel 9:40 AM"   # a name is not cut


def test_the_old_rule_of_half_the_blocks_is_still_there_and_one_header_in_a_list_is_not_enough():
    full = slack_page([("Priya Nair", "10:04 AM", ["Slides are attached"]), ("Amira Haddad", "10:08 AM", ["Deploy finished"]), ("Tom Becker", "10:11 AM", ["Thanks"]), ("Priya Nair", "10:15 AM", ["Ok"])])
    assert build([full])["summary"]["layout"] == "named"
    one = slack_page([("Priya Nair", "10:04 AM", ["Slides are attached", "Tests pass on my machine", "Standup in five minutes", "Looking at it now"])])
    assert build([one])["summary"]["layout"] != "named"                                                                          # one sender and one header: nothing to tell people apart by


# ---- V3-P3: headings that come again are not names that come again ---------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_menu_with_a_status_bar_and_prices_is_asked_about_and_nobody_is_made_of_its_headings_while_a_group_chat_with_names_is_not_asked():
    rows = [("9:41", 70, 20, 180, 60), ("all", 800, 20, 880, 60), ("The Green Door", 90, 200, 480, 246)]; y = 300
    for head, items in [("Starters", ["Soup of the day 5.50", "Garlic bread 4.00", "Bruschetta 6.00"]), ("Mains", ["Beef burger 12.50", "Fish and chips 13.00", "Mushroom risotto 11.50"]), ("Desserts", ["Cheesecake 6.00", "Ice cream 4.50"]), ("Drinks", ["Coffee 2.80", "Tea 2.50", "Lemonade 3.00"])]:
        rows.append((head, 90, y, 90 + 22 * len(head), y + 46)); y += 52
        for it in items: rows.append((it, 90, y, 90 + 22 * len(it), y + 46)); y += 58
        y += 30
    res = build([page(rows, width=1170, height=2532)])
    assert asked(res) and people(res) == [] and res["suggested_names"] == {"left": None, "right": None}
    assert any(m["text"].startswith("Mains Beef burger") for m in res["messages"])                                                 # the heading is back in the words: nothing is lost
    group = chat_page([("left", ["Sven", "Where is the key?"]), ("right", ["On the desk."]), ("left", ["Nora", "Thanks, found it."]), ("left", ["Sven", "Good."]), ("right", ["Ok"])], start=300)
    assert build([page(group)])["summary"]["chat_like"] is not False


def test_names_that_come_again_are_still_a_sign_of_a_chat_when_nothing_of_a_document_is_there():
    msgs = [{"side": "left", "who": w, "time": None, "text": "ok", "lines": []} for w in ("Ann", "Ben", "Ann", "Ben")]
    assert LY.chat_evidence([], msgs) is True and LY.chat_evidence([], msgs, names=False) is False


# ---- V3-P5: the header of a scrolled chat that one picture lost and another kept ---------------------------------------------------------------------------------------------------------------------------------------

def scroll_pages(headers: list[str], order: list[tuple[str, str, str]], cuts: list[tuple[int, int]]) -> list[dict]:
    """Pages of a scrolled chat: each has a clock, a header row (`headers[k]` at the place where a name stands: with a piece of an icon stuck to it or not) and the messages `order[a:b]` as (side, text, time) bubbles."""
    pgs = []
    for k, (a, b) in enumerate(cuts):
        boxes = [("9:41", 70, 20, 180, 60), (headers[k], 230, 150, 470, 196)]; y = 330
        for side, text, tm in order[a:b]:
            w = len(text) * 24 + 150; x0 = 60 if side == "left" else 1020 - w; boxes.append((f"{text} {tm}", x0, y, x0 + w, y + 50)); y += 130
        pgs.append(page(boxes + [("Message", 100, 2300, 300, 2340)], width=1080, height=2400, number=k + 1))
    return pgs


def test_the_header_that_is_read_with_a_piece_of_an_icon_on_the_next_picture_is_not_a_message_and_does_not_hide_the_repeated_lines():
    order = [("left", "Ok", "9:00"), ("right", "No", "9:07"), ("left", "Thanks", "9:14"), ("right", "Yes", "9:21"), ("left", "Fine", "9:28"), ("right", "Sure", "9:35"), ("left", "Later", "9:42"), ("right", "Done", "9:49"), ("left", "Got it", "9:56")]
    res = build(scroll_pages(["Marcus", ") Marcus", "M Marcus"], order, [(0, 5), (3, 8), (6, 9)]))
    assert [m["text"] for m in res["messages"]] == [t for _s, t, _tm in order], [m["text"] for m in res["messages"]]          # every message once, in order, and no header among them
    assert res["summary"]["overlaps_removed"] == 4 and not any("Marcus" in m["text"] for m in res["messages"])
    lone = build(scroll_pages([") Marcus"], order, [(0, 5)]))                                                                    # one picture alone: a name with a piece of an icon is still a name of a chat in the header zone
    assert not any("Marcus" in m["text"] for m in lone["messages"]), lone["messages"]


def test_a_line_that_stands_where_a_header_stands_but_is_not_the_title_of_another_picture_is_a_message():
    order = [("left", "Marcus", "9:00"), ("right", "No", "9:07"), ("left", "Thanks", "9:14"), ("right", "Yes", "9:21")]
    res = build(scroll_pages(["Dana", "Dana"], order, [(0, 3), (2, 4)]))
    assert [m["text"] for m in res["messages"]] == ["Marcus", "No", "Thanks", "Yes"]


def test_one_line_of_three_that_the_reader_spelled_another_way_still_makes_the_stretch_that_two_pictures_share_but_a_line_that_is_not_there_does_not():
    mk = lambda items: [LY.Ln(t, 1.0, 60.0, 60.0 + 20 * len(t), y, y + 40, 1, 1080, 2400, 0, 0, 0, 0) for t, y in items]
    a = mk([("The tickets are in the shared folder 9:24", 900), ("Yes 9:31", 1030), ("Yes 9:38", 1160), ("YeS 9:45", 1290)])
    b = mk([("Yes 9:31", 300), ("YeS 9:38", 430), ("YeS g:45", 560), ("Later 9:52", 690)])
    assert LY.find_overlap(a, b) == 3                                                                                           # "g:45" for "9:45": the other two moved up together
    c = mk([("afternoon", 900), ("Can you send me the address again", 1030), ("please", 1160)]); d = mk([("That is not what we agreed last week 9:38", 300), ("Can you send me the address again", 430), ("please", 560)])
    assert LY.find_overlap(c, d) == 0                                                                                           # the first line of the second picture is a message of its own, not a spelling of the line before it: no stretch


# ---- C-07: a picture that is damaged is not "a picture with no words" ---------------------------------------------------------------------------------------------------------------------------------------------------

def _png_bytes(w: int, h: int, fmt: str = "PNG") -> bytes:
    from PIL import Image
    b = io.BytesIO(); Image.new("RGB", (w, h), (255, 255, 255)).save(b, fmt); return b.getvalue()


def _bad_png(w: int, h: int) -> bytes:
    """A PNG with a header that says w by h and no picture in it (the checker's 'bad_0x0.png': 68 bytes)."""
    import struct, zlib
    chunk = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IEND", b"")


@pytest.mark.parametrize("raw", [_bad_png(0, 0), _bad_png(2, 2), _bad_png(0, 300), _bad_png(300, 0)])
def test_a_png_with_a_header_and_no_picture_is_not_whole_and_goes_to_the_reader_which_says_it_could_not_open_it(raw, monkeypatch):
    assert ocr.picture_whole(raw) is False
    reader = ocrfakes.FakeReader([ocr.Broken()]); monkeypatch.setattr(ocr, "reader", reader)
    with pytest.raises(ocr.Broken) as e: ocr.read_all([("bad.png", lambda: raw)])
    assert e.value.code == "not_a_picture" and e.value.status == 422 and e.value.message == ocr.M_BROKEN and reader.calls == 1


@pytest.mark.parametrize("fmt", ["PNG", "JPEG", "GIF"])
@pytest.mark.parametrize("size", [(1, 1), (2, 2), (2, 300), (300, 2)])
def test_a_whole_picture_of_one_or_two_pixels_across_still_says_there_are_no_words_and_never_reaches_the_reader(fmt, size, monkeypatch):
    raw = _png_bytes(*size, fmt); assert ocr.picture_whole(raw) is True
    reader = ocrfakes.FakeReader([[page([("Hello", 50, 300, 300, 350)])]]); monkeypatch.setattr(ocr, "reader", reader)
    with pytest.raises(ocr.NoText): ocr.read_all([("tiny", lambda: raw)])
    assert reader.calls == 0


def test_a_cut_png_a_cut_jpeg_and_a_gif_without_its_end_are_not_whole_and_everything_else_is_left_alone():
    good = _png_bytes(300, 300); assert ocr.picture_whole(good) and not ocr.picture_whole(good[:-20]) and not ocr.picture_whole(good[:60])
    bad_crc = bytearray(good); bad_crc[40] ^= 0xFF; assert not ocr.picture_whole(bytes(bad_crc))
    jpg = _png_bytes(300, 300, "JPEG"); assert ocr.picture_whole(jpg) and not ocr.picture_whole(jpg[:len(jpg) // 2])
    gif = _png_bytes(300, 300, "GIF"); assert ocr.picture_whole(gif) and not ocr.picture_whole(gif[:-3] + b"\x00\x00\x00")
    assert ocr.picture_whole(b"%PDF-1.4 whatever") and ocr.picture_whole(b"") and ocr.picture_whole(_png_bytes(50, 50, "BMP"))


def test_the_api_says_could_not_open_for_a_damaged_picture_and_no_words_for_a_picture_that_is_whole_and_tiny(client, monkeypatch):
    reader = ocrfakes.FakeReader([ocr.Broken()]); monkeypatch.setattr(ocr, "reader", reader)
    r = client.post("/api/ocr", files=[("files", ("bad.png", _bad_png(0, 0), "image/png"))])
    assert r.status_code == 422 and r.json() == {"code": "not_a_picture", "message": ocr.M_BROKEN}
    r = client.post("/api/ocr", files=[("files", ("tiny.png", _png_bytes(2, 2), "image/png"))])
    assert r.status_code == 422 and r.json() == {"code": "ocr_no_text", "message": ocr.M_NO_TEXT}


# ---- V3-P2: a screen that is smaller than the photo and not in its middle -------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", family("photos"))
def test_a_photo_of_a_screen_that_is_smaller_than_the_photo_and_off_centre_has_every_message_whole_and_on_its_side(name):
    f, res = fixture(name); new = A4.score(res, f["truth"]); wave3 = f["wave3"]
    assert new["found"] == len(f["truth"]) == new["side_ok"] and new["extra"] == 0 and new["found"] >= wave3["found"] and new["extra"] <= wave3["extra"], (new, wave3)
    assert res["messages"][0]["text"].startswith("Something came up with the client")                                       # the first message is not cut after its first line (it was taken for the title of the chat)
    assert res["summary"]["chat_like"] is True and not asked(res)


def test_the_middle_of_a_screen_is_the_middle_of_its_text_when_the_text_reaches_both_sides_and_the_middle_of_the_photo_when_it_does_not():
    def framed(left_only: bool) -> tuple[int, float]:
        boxes = [(f"left bubble {i} with words", 400, 300 + 130 * i, 900, 346 + 130 * i) for i in range(4)]
        if not left_only: boxes += [(f"right bubble {i}", 1250 - 20 * len(f"right bubble {i}") * 1, 340 + 130 * i, 1250, 386 + 130 * i) for i in range(4)]
        pg = LY.read_page(page(boxes, width=1500, height=2000), 1); LY.frame_screen(pg); return pg.W, min(l.x0 for l in pg.lines)
    w_both, x_both = framed(False); w_left, x_left = framed(True)
    assert abs(x_both - 0.0235 * w_both) < 0.012 * w_both                                                                      # the text starts a little in from the left edge of the screen when the screen is centred on the text
    assert w_left != w_both


def test_one_page_of_the_photo_fixtures_of_the_third_round_is_read_as_before_with_the_new_centre():
    for name in ("a3_tilt_wa_p3", "a3_tilt_wa_m6", "a3_tilt_im_p8", "a3_tilt_tg_group_m5", "a3_tilt_ms_group_p4", "a3_slack_turned", "a2_tilt5_wa", "a2_tilt7_im"):
        f = ocrfakes.fixture(name); res = build(f["pages"], pdf=bool(f.get("pdf")))
        assert res["summary"]["chat_like"] is True and len(res["messages"]) >= len(f["truth"]) - 2, name


# ---- what wave 3 lost without a test noticing: short lines that two scrolled pictures repeat, when the second picture is a little bigger or smaller -----------------------------------------------------------------------------

SHORT_SAID = ["Ok", "No", "Yes", "Thanks", "Fine", "Sure", "Later", "Done", "Got it", "Why?", "Ok thanks", "Maybe", "Soon", "Right"]


def scrolled_short_lines(scale: float, k: int, trial: int, times: bool = True) -> tuple[list, list]:
    """Two pictures of one chat made of short lines. The first has twelve of them at 130 px from each other; the second repeats the last `k` at the top, drawn `scale` times as big, and goes on with three more.
    Returns the lines `items()` gives for each picture. With a time at the end of every line the words prove the stretch ("Thanks 9:14" is one message); without it only the places of the lines can."""
    import random
    rng = random.Random(1000 * k + trial); texts = [rng.choice(SHORT_SAID) for _ in range(12)]; xs = [0.06 if rng.random() < 0.5 else 0.8 for _ in texts]; ys = [200 + 130 * i for i in range(12)]
    first = list(zip(texts, xs, ys)); tail = first[-k:]; shift = tail[0][2] - 200
    second = [(t, x, 200 + (y - shift) * scale) for t, x, y in tail] + [(rng.choice(SHORT_SAID), 0.06, 200 + (ys[-1] - shift) * scale + 130) for _ in range(3)]
    def pg(items, n): return {"n": n, "width": 1080, "height": 2400, "pdf": False, "lines": [{"text": f"{t} 9:{i * 7 % 60:02d}" if times else t, "confidence": 1.0, "x": x, "y": y / 2400, "w": 0.15, "h": 40 / 2400} for i, (t, x, y) in enumerate(items)]}
    return LY.items(LY.read_page(pg(first, 1), 1)), LY.items(LY.read_page(pg(second, 2), 2))


@pytest.mark.parametrize("scale", [1.0, 1.05, 1.1, 0.92])
@pytest.mark.parametrize("k", [3, 4, 5, 6])
def test_short_lines_that_two_scrolled_pictures_repeat_are_found_whatever_the_scale_of_the_second_picture(scale, k):
    for trial in range(8):
        for times in (True, False): a, b = scrolled_short_lines(scale, k, trial, times); assert LY.find_overlap(a, b) == k, (scale, k, trial, times)               # the copy from before wave 3 found all 128 of these; wave 3 lost 18 of the 96 that are not at scale 1.0


def test_short_lines_that_only_look_alike_are_still_not_the_same_lines():
    a, b = scrolled_short_lines(1.0, 4, 0, times=False); assert LY.find_overlap(a, b) == 4                                           # no times: the places of the lines are all there is
    for l, y in zip(b[:4], [200.0, 330.0, 720.0, 780.0]): l.y1 = y + (l.y1 - l.y0); l.y0 = y                                    # the same words, but the lines stand 130, 390 and 60 px from each other: not one factor
    assert LY.find_overlap(a, b) == 0
    for l, y in zip(b[:4], [200.0, 330.0, 460.0, 590.0]): l.y1 = y + (l.y1 - l.y0); l.y0 = y; l.x0 = l.x0 + 0.1 * l.W; l.x1 = l.x1 + 0.1 * l.W    # at one distance again, but every line has moved sideways
    assert LY.find_overlap(a, b) == 0
