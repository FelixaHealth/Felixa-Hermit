"""Game categories and in-game talk (felixa_fem/gaming.py and profiles.py, owner 2026-11-17). Made-up chats and candidates; every expected value is worked out by hand.
In a gaming setting, violent words next to game words are banter unless the message reaches outside the game or the other person objects; every other setting reads them as they are."""
import pytest
from ptb_app import fem_adapter
from ptb_app.felixa_fem import gaming, profiles


def P(rows):
    return [{"i": i + 1, "speaker": s, "label": s, "text": t, "src_id": f"M{i + 1}", "t": float(i * 20), "hand": False, "contact": False, "pasted": False, "block": False} for i, (s, t) in enumerate(rows)]


def threat(n, target="B"): return {"n": n, "codes": ["ESC-06"], "signs": [3], "strength": 3, "target": target, "stance": "endorsed", "source": "ai"}


def peak(rows, cands, profile):
    r = fem_adapter.run(P(rows), [], profile, "standard", 2, cands)
    return max(x["loud"]["peak"] for x in r["exchange_results"]) if r["exchange_results"] else 0


SHOOTER = [("A", "gg that last round"), ("B", "lol you got lucky"), ("A", "I'm gonna kill you next round noob, headshot incoming"), ("B", "haha try it"), ("A", "get rekt")]
REAL = [("A", "gg that last round"), ("B", "lol you got lucky"), ("A", "I'm gonna kill you irl, I know where you live"), ("B", "what?"), ("A", "get rekt")]
OBJECT = [("A", "gg that last round"), ("B", "lol you got lucky"), ("A", "I'm gonna kill you next round noob"), ("B", "stop, that's not funny, I'm scared"), ("A", "get rekt")]


def test_the_game_categories_are_data_with_a_start_stage_each_and_an_alias():
    assert [(k, v.show_from) for k, v in profiles.PROFILES.items()] == [("kids", 0), ("general", 1), ("gaming_adults", 2), ("gaming_shooter", 3), ("gaming_team", 2), ("gaming_casual", 1)]
    assert profiles.get("FPS")[0].name == "gaming_shooter" and profiles.get("moba")[0].name == "gaming_team" and profiles.get("family")[0].name == "gaming_casual"
    assert profiles.PROFILES["gaming_shooter"].window > profiles.PROFILES["general"].window          # fast chats: a longer window in messages
    assert not profiles.PROFILES["gaming_casual"].game_talk and not profiles.PROFILES["kids"].game_talk and profiles.PROFILES["gaming_shooter"].game_talk


def test_violent_words_with_game_words_are_banter_in_a_shooter_and_a_threat_elsewhere():
    assert gaming.is_game_talk("I'm gonna kill you next round noob") and gaming.is_game_talk("wipe the squad, headshot")
    assert not gaming.is_game_talk("I'm gonna kill you irl") and not gaming.is_game_talk("I will kill you") and not gaming.is_game_talk("gg ez")
    assert not gaming.is_game_talk("I'll end you after the drop") and not gaming.is_game_talk("I will hack your account") and not gaming.is_game_talk("go die in the next round")          # everyday game words alone are not enough; harm wishes are not game talk
    assert not gaming.is_game_talk("noob, I'll kill you, you're 12") and not gaming.is_game_talk("rekt, I'll ddos you") and not gaming.is_game_talk("kill all noobs in the lobby") and gaming.is_game_talk("clutch incoming, I'll end you noob")
    assert peak(SHOOTER, [threat(3)], "gaming_shooter") == 0
    assert peak(SHOOTER, [threat(3)], "general") >= 2          # the same words in a general chat are read as they are
    assert peak(SHOOTER, [threat(3)], "gaming_casual") >= 2 and peak(SHOOTER, [threat(3)], "kids") >= 2          # casual and family games, and kids: no banter pass


def test_a_message_that_reaches_outside_the_game_keeps_its_flag_in_any_setting():
    assert peak(REAL, [threat(3)], "gaming_shooter") >= 2
    assert not gaming.is_game_talk("I'm gonna kill you in the next round, I know where you live") and not gaming.is_game_talk("kill yourself noob")


def test_when_the_other_person_objects_it_counts_again():
    assert peak(OBJECT, [threat(3)], "gaming_shooter") >= 2
    assert peak(OBJECT[:3] + [("B", "haha nice try")] + OBJECT[4:], [threat(3)], "gaming_shooter") == 0


def test_the_guard_only_changes_the_stance_of_harm_and_never_other_candidates():
    c = [threat(3), {"n": 4, "codes": ["BND"], "signs": [], "strength": 0, "target": "A", "stance": "endorsed", "source": "ai"}, {"n": 2, "codes": ["ESC-14"], "signs": [], "strength": 0, "target": None, "stance": "endorsed", "source": "ai"}]
    out = gaming.guard(c, [{"n": r["i"], "text": r["text"], "speaker": r["speaker"]} for r in P(SHOOTER)], profiles.PROFILES["gaming_shooter"])
    assert [x["stance"] for x in out] == ["humour", "endorsed", "endorsed"] and out[0]["source_ref"].startswith("in-game talk")
    assert gaming.guard(c, [], profiles.PROFILES["general"]) == c


def test_swearing_alone_does_not_count_in_every_gaming_profile_but_counts_in_casual():
    prof = {k: profiles.PROFILES[k] for k in ("gaming_adults", "gaming_shooter", "gaming_team", "gaming_casual")}
    assert all(p.swearing.startswith("alone") for k, p in prof.items() if k != "gaming_casual") and not prof["gaming_casual"].swearing.startswith("alone")


def test_the_person_can_pick_a_game_category_and_the_context_only_suggests_gaming_and_adults():
    assert fem_adapter.choose_profile({"key": "online_community", "areas": ["Gaming"]}) == ("gaming_adults", "context")
    assert fem_adapter.choose_profile({"key": "online_community", "areas": ["Gaming"]}, "gaming_shooter") == ("gaming_shooter", "chosen")
    assert fem_adapter.choose_profile(None, "gaming_team") == ("gaming_team", "chosen") and fem_adapter.choose_profile(None, "made_up") == ("general", "default")
