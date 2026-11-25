"""The words of an empty result send the person to the meter only when something shows higher up (Level 4 is the end of the meter), and never say "Choose Very sensitive" (the old way: run again)."""
import eval_precision as ep
from eval_heldout import HELDOUT

from ptb_app import big_picture, pipeline


def test_the_empty_big_picture_says_move_the_meter_only_when_there_is_more_up_there():
    names = ["Ana", "Ben"]
    assert "Move the meter up to see weaker signs." in big_picture.build([], names, 36)["paragraph"]                         # not known: as before, in the new words
    assert "Move the meter up to see weaker signs." in big_picture.build([], names, 36, more_above=True)["paragraph"]
    nothing = big_picture.build([], names, 36, more_above=False)["paragraph"]
    assert "meter" not in nothing and "Very sensitive" not in nothing and "This does not mean all is well." in nothing and nothing.endswith("short chats give little to read.")


def test_a_run_with_items_only_at_level_4_says_so_at_levels_1_to_3_and_not_at_level_4():
    chat = next(c for c in HELDOUT if c["id"] == "hb02_compliments_cooking")                                               # the word rules show two weak signs here, at Level 4 only
    r = pipeline.run(ep.messages_of(chat), ep.request(chat, {"key": "rules"}))
    lc = [x["all"] for x in r["level_counts"]]; assert lc[:3] == [0, 0, 0] and lc[3] > 0
    bp = r["candidates"]["big_picture"]
    for lv in ("1", "2", "3"): assert "Move the meter up to see weaker signs." in bp[lv]["paragraph"]
    assert "meter" not in bp["4"]["paragraph"] and "Very sensitive" not in bp["4"]["paragraph"]


def test_a_run_with_nothing_at_any_level_never_sends_the_person_up_the_meter():
    chat = next(c for c in HELDOUT if c["id"] == "hb04_planning_notice")                                                   # nothing at any level with the word rules
    r = pipeline.run(ep.messages_of(chat), ep.request(chat, {"key": "rules"}))
    assert [x["all"] for x in r["level_counts"]] == [0, 0, 0, 0]
    assert all("meter" not in b["paragraph"] for b in r["candidates"]["big_picture"].values()) and "Very sensitive" not in r["big_picture"]["paragraph"]
