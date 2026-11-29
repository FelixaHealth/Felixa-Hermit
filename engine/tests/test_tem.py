"""TEM (Felixa Toxicity Escalation Module): S3 Toxic, S4 Very toxic, HR High Risk, read from existing detections, continuing FEM's S0 to S2. Made-up chats only. Behaviour on made-up sentences, not accuracy."""
from __future__ import annotations

import copy

from ptb_app import felixa_safety as S
from ptb_app.felixa_safety import tem as T, tem_gaming as G, toxic_library, hate as H

FILLER = ["Morning, the plan is in the doc.", "Thanks, I will read it.", "Lunch at one?", "Fine by me.", "See you at six."]


def chat(rows, gap=60):
    return [{"i": i + 1, "label": s, "text": t, "t": 1000.0 + gap * i} for i, (s, t) in enumerate(rows)]


def full(rows, gaming=(), stops=()):
    res = S.analyze_all(chat(rows))
    return res, T.read(res["safety"], gaming, speakers={i + 1: s for i, (s, _) in enumerate(rows)}, stops=stops, count=len(rows))


def calm(n, start=0): return [("A" if (i + start) % 2 == 0 else "B", FILLER[(i + start) % 5]) for i in range(n)]


def test_every_toxic_entry_has_a_stage_and_none_is_lost():
    assert set(T.TOXIC_LEVEL) == {e["id"] for e in toxic_library.ENTRIES} and set(T.TOXIC_LEVEL.values()) == {2, 3, 4, 5}


def test_no_quiet_or_tense_stage_of_its_own():
    assert set(T.NAMES) == {0, 2, 3, 4, 5} and "FEM" in T.NAMES[2] and T.NAMES[3] == "S3 Toxic" and T.NAMES[5].startswith("HR")


def test_the_stage_lines_of_the_design():
    assert [T.TOXIC_LEVEL[i] for i in ("TX-A03", "TX-A01", "TX-A04", "TX-C03", "TX-B04")] == [2, 3, 4, 4, 5]
    assert T.level_of({"alert_id": "TX-A01"}, "toxic") == 3 and T.level_of({"detector": "D01"}, "safety") == 5
    assert T.level_of({"library_id": "V06", "group": "safety"}, "safety") == 4 and T.level_of({"library_id": "V01"}, "safety") == 5
    assert T.level_of({"toxic_id": "TX-C03"}, "safety") == 4 and T.level_of({"toxic_id": "TX-B04"}, "safety") == 5


def test_not_read_gives_none():
    assert T.read(None) is None


def test_a_calm_chat_has_no_tem_stage_and_says_so():
    res, r = full(calm(12))
    assert r["peak"]["stage"] == 0 and r["summary_line"] == "No TEM stage reached" and r["matches"] == [] and all(t["stage"] == 0 for t in r["timeline"])
    assert "validated" in " ".join(r["limits"]) and "FEM owns S0 to S2" in " ".join(r["limits"])


def test_insult_is_s3_and_a_benign_twin_is_not():
    res, r = full(calm(2) + [("A", "You are such an idiot.")] + calm(3, 1))
    assert r["peak"] == {"stage": 3, "n": 3, "name": "S3 Toxic"} and r["matches"][0]["stage"] == 3
    res, r = full(calm(2) + [("A", "That idea is idiotic but I like you.")] + calm(3))
    assert r["peak"]["stage"] <= 2


def test_dehumanising_is_s4():
    res, r = full(calm(2) + [("A", "Those immigrants are vermin.")] + calm(2, 1))
    assert r["peak"]["stage"] == 4 and r["peak"]["name"] == "S4 Very toxic"


def test_a_threat_is_hr_and_stays_there():
    res, r = full(calm(2) + [("A", "I will hurt you if you tell anyone.")] + calm(30, 1))
    assert r["peak"]["stage"] == 0 and r["first_hr"] == r["last_hr"] == 3                          # HR is a separate field, never a stage number
    assert [t["hr"] for t in r["timeline"]][:2] == [False, False] and all(t["hr"] for t in r["timeline"][2:])          # sticky: never drops by itself
    assert all(0 <= t["stage"] <= 4 for t in r["timeline"]) and r["matches"][0]["hr"] is True and r["matches"][0]["stage"] is None and r["summary_line"] == "HR High Risk at message 3"


def test_a_mild_wording_alone_is_s2_and_repeated_it_becomes_s3():
    one = calm(2) + [("A", "Go away.")] + calm(3, 1)
    res, r = full(one)
    assert [m["stage"] for m in r["matches"]] == [2] and r["peak"]["stage"] == 2
    two = calm(2) + [("A", "Go away."), ("B", FILLER[0]), ("A", "Go away.")]
    res, r = full(two)
    assert [m["stage"] for m in r["matches"]] == [2, 3] and r["matches"][1]["repeated"] is True and r["peak"]["stage"] == 3


def test_the_climb_from_s3_to_s4():
    rows = calm(2) + [("A", "You are such an idiot.")] + calm(11, 1) + [("A", "Those immigrants are vermin.")] + calm(2)
    res, r = full(rows)
    assert [c["stage"] for c in r["climb"]] == [3, 4] and r["summary_line"].startswith("S3 Toxic at message 3, S4 Very toxic at message 15")


def test_three_toxic_matches_at_the_same_person_within_twenty_messages_is_s4():
    rows = [("A", FILLER[0]), ("B", FILLER[1]), ("A", "You are such an idiot."), ("B", FILLER[2]), ("A", "You are such a loser."), ("B", FILLER[3]), ("A", "You are such a clown.")]
    res, r = full(rows)
    assert [m["stage"] for m in r["matches"]] == [3, 3, 4] and r["peak"]["stage"] == 4


def test_down_one_stage_after_ten_quiet_messages_and_to_zero_after_twenty():
    rows = calm(1) + [("A", "Those immigrants are vermin.")] + calm(26, 1)
    res, r = full(rows)
    lv = {t["n"]: t["stage"] for t in r["timeline"]}
    assert lv[2] == 4 and lv[11] == 4 and lv[12] == 3 and lv[21] == 3 and lv[22] == 0 and r["peak"]["stage"] == 4          # peak kept; back to FEM's stages after 20


def test_markers_only_with_a_known_person_and_two_writers():
    base = calm(2) + [("A", "You are such an idiot."), ("B", "Please stop."), ("A", "You are such a loser.")]
    res, r = full(base)
    assert [m["repeated"] for m in r["matches"]] == [False, True]
    res = S.analyze_all(chat(base)); r2 = T.read(res["safety"])          # no speakers: no markers
    assert not any(m["repeated"] or m["after_stop"] for m in r2["matches"])
    res, r3 = full([("C", FILLER[2])] + base)
    assert not any(m["repeated"] for m in r3["matches"])                                   # three writers: person aimed at cannot be told


def test_after_stop_makes_a_mild_wording_s3():
    rows = calm(2) + [("B", "Please stop messaging me."), ("A", "Go away.")]
    res, r = full(rows, stops=[3])
    assert r["matches"][0]["after_stop"] is True and r["matches"][0]["stage"] == 3
    res, r = full(rows)
    assert r["matches"][0]["after_stop"] is False and r["matches"][0]["stage"] == 2


def test_read_changes_nothing_and_adds_no_words():
    res = S.analyze_all(chat(calm(2) + [("A", "Those immigrants are vermin.")]))
    before = copy.deepcopy(res)
    r = T.read(res["safety"])
    assert res == before
    assert "vermin" not in repr(r) and set(r) == {"version", "names", "timeline", "matches", "peak", "first_hr", "last_hr", "climb", "summary_line", "summary", "limits"}
    assert set(r["matches"][0]) == {"n", "stage", "hr", "name", "id", "repeated", "after_stop", "game_banter", "counted", "phrase_only"}          # phrase_only: added 2026-11-17 at FEM's request, told to FEM


def test_never_a_score_per_person():
    res, r = full(calm(2) + [("A", "You are such an idiot.")])
    assert "'A'" not in repr(r) and "speaker" not in repr(r)


def test_garbage_in_is_safe():
    assert T.read({"matches": [{"group": "safety", "held": True, "messages": ["x", None]}], "toxic": {"matches": [{"messages": []}]}})["peak"]["stage"] == 0


# ---- the gaming definitions ----
def test_gaming_entries_are_definitions_only_held_and_unvalidated():
    assert len(G.ENTRIES) == len(G.BY_ID) == 49 and set(G.STAGE.values()) == {2, 3, 4, 5}
    for e in G.ENTRIES:
        assert e["state"] == "definition_only" and e["held"] and e["validated"] is False and e["confidence"] == "unassessed" and e["what"] and e["not_it"]


def test_gaming_covers_the_named_behaviours_at_the_right_stage():
    t = {e["title"]: e["stage"] for e in G.ENTRIES}
    assert t["Chat, ping or voice spam"] == 2 and t["Griefing"] == 3 and t["Pile-on or raid"] == 3 and t["Hate raid"] == 4
    assert t["Doxing"] == 5 and t["Swatting"] == 5 and t["Scam or phishing offers"] == 3


def test_gaming_links_point_at_real_entries_and_no_word_list_is_kept():
    ids = {e["id"] for e in toxic_library.ENTRIES}
    for e in G.ENTRIES:
        for l in e["links"]:
            if l.startswith("TX-"): assert l in ids
    assert not any(isinstance(v, (list, tuple)) and any(isinstance(x, str) and len(x.split()) == 1 and x.islower() and "words" in k for x in v) for e in G.ENTRIES for k, v in e.items())


def test_a_gaming_match_given_to_tem_lands_on_its_stage_without_any_word_in_the_output():
    res = S.analyze_all(chat(calm(6)))
    r = T.read(res["safety"], [{"gaming_id": "GM-16", "messages": [4], "name": "Swatting"}], count=6)
    assert r["matches"][0]["id"] == "GM-16" and r["matches"][0]["hr"] is True and r["first_hr"] == 4 and r["timeline"][3]["hr"] is True and r["timeline"][2]["hr"] is False


# ---- wiring in analyze_all (a switch, read-only) ----
def test_the_result_carries_tem_and_everything_else_is_identical_with_the_switch_off():
    rows = calm(2) + [("A", "You are such an idiot."), ("B", FILLER[2]), ("A", "You are such a loser."), ("B", FILLER[3]), ("A", "I will hurt you if you tell anyone.")]
    old = S.TEM_ON
    try:
        S.TEM_ON = True; on = S.analyze_all(chat(rows))
        S.TEM_ON = False; off = S.analyze_all(chat(rows))
    finally:
        S.TEM_ON = old
    assert "tem" in on["safety"] and "tem" not in off["safety"] and "tem" not in on["conflict"]
    strip = lambda r: {g: {k: v for k, v in copy.deepcopy(d).items() if k != "tem"} for g, d in r.items()}
    assert strip(on) == strip(off)
    t = on["safety"]["tem"]
    assert t["peak"]["stage"] >= 3 and t["first_hr"] == 7 and [m["stage"] for m in t["matches"] if not m["hr"]][:2] == [3, 3]


def test_a_failure_inside_tem_never_stops_the_run(monkeypatch):
    monkeypatch.setattr(T, "read", lambda *a, **k: 1 / 0)
    r = S.analyze_all(chat(calm(3) + [("A", "You are such an idiot.")]))
    assert "tem" not in r["safety"] and r["safety"]["toxic"]["matches"]


def test_tem_is_in_the_result_of_a_fresh_process_that_imports_only_the_safety_module():
    """The silent except in analyze_all must not be able to hide a missing import: no other import of tem helps here (a fresh interpreter, only felixa_safety imported)."""
    import json, subprocess, sys
    code = ("import json; from ptb_app import felixa_safety as S\n"
            "rows=[('A','You are such an idiot.'),('B','Fine.'),('A','You are such a loser.'),('B','ok')]\n"
            "r=S.analyze_all([{'i':i+1,'label':s,'text':t,'t':1000.0+60*i} for i,(s,t) in enumerate(rows)])\n"
            "print(json.dumps({'toxic': len(r['safety']['toxic']['matches']), 'tem': 'tem' in r['safety'], 'attr': hasattr(S,'tem'), 'line': (r['safety'].get('tem') or {}).get('summary_line')}))")
    from pathlib import Path
    out = subprocess.run([sys.executable, "-B", "-c", code], cwd=Path(__file__).resolve().parent.parent / "server", capture_output=True, text=True, timeout=60)
    got = json.loads(out.stdout.strip().splitlines()[-1])
    assert got["toxic"] == 2 and got["tem"] is True and got["attr"] is True and got["line"] == "S3 Toxic at message 1"


# ---- the word layer from the owner's sheet (tem_lexicon): stand-in words only, never a real term ----
import csv

from ptb_app.felixa_safety import tem_lexicon as X


def make_lex(tmp_path):
    def w(name, rows):
        with (tmp_path / name).open("w", encoding="utf-8", newline="") as f:
            c = csv.writer(f); c.writerow(["Term", "Category", "Note", "Source", "Match type"]); c.writerows(rows)
    w("black_flags.csv", [["zzslurone", "Racial / ethnic slur", "", "x", "Exact"], ["zzhatesign", "Hate group / extremist reference", "", "x", "Exact"], ["zzblackdef", "Some new category", "", "x", "Exact"]])
    w("red_flags.csv", [["zzmild", "Mild profanity / hostility", "", "x", "Exact"], ["zzsexword", "Sexual / adult content", "", "x", "Exact"], ["zzbody", "Anatomy / sexual health", "", "x", "Exact"], ["zzidword", "Identity term", "", "x", "Exact"],
                        ["zzspam*", "Adult site / spam", "", "x", "Wildcard"], ["zz two words", "Mild profanity / hostility", "", "x", "Exact"], ["zzchild", "Sexual violence / child safety / threat", "", "x", "Exact"]])
    w("not_flagged.csv", [["zzmild2", "Gaming / everyday word", "", "x", "Exact"], ["zzslurone", "Gaming / everyday word", "", "x", "Exact"]])
    return tmp_path


def lx(tmp_path, *texts):
    lex = X.load(make_lex(tmp_path))
    return X.matches([{"n": i + 1, "text": t, "skip": False} for i, t in enumerate(texts)], lex)


def test_no_folder_no_files_finds_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("PTB_LEXICON_DIR", str(tmp_path / "none"))
    assert X.load() is None and X.matches([{"n": 1, "text": "anything", "skip": False}]) == []


def test_categories_give_their_stage_and_names_only(tmp_path):
    m = lx(tmp_path, "you zzmild", "so zzchild here", "that zzblackdef thing", "zzspamsite now")
    assert [(x["name"], x["stage"]) for x in m] == [("Mild profanity / hostility", 2), ("Sexual violence / child safety / threat", 5), ("Some new category", 4), ("Adult site / spam", 2)]
    assert m[1]["hr"] is True and all(x["held"] and x["validated"] is False for x in m) and "zz" not in repr(m)


def test_the_guard_tab_wins_and_a_wildcard_is_a_start(tmp_path):
    assert lx(tmp_path, "just zzmild2 here", "zzslurone") == []                      # guard words never match, even when the same word is also listed
    assert len(lx(tmp_path, "zzspamming")) == 1


def test_context_only_categories_and_the_second_sign(tmp_path):
    assert lx(tmp_path, "my zzbody is fine", "zzidword alone", "zzhatesign alone") == []
    two = lx(tmp_path, "zzhatesign and zzmild")
    assert {(x["name"], x["stage"]) for x in two} == {("Hate group / extremist reference", 4), ("Mild profanity / hostility", 2)}          # a second sign makes the extremist reference count
    assert {x["name"] for x in lx(tmp_path, "you zzidword zzmild")} == {"Identity term", "Mild profanity / hostility"}


def test_sexual_content_only_when_said_to_a_person(tmp_path):
    assert lx(tmp_path, "the zzsexword scene") == [] and [x["stage"] for x in lx(tmp_path, "you and your zzsexword")] == [3]


def test_quoted_words_and_phrases(tmp_path):
    assert lx(tmp_path, 'he wrote "zzmild" in the log', "> zzmild quoted line") == []
    assert len(lx(tmp_path, "this is zz two words ok")) == 1


def test_a_skipped_message_is_not_read(tmp_path):
    lex = X.load(make_lex(tmp_path))
    assert X.matches([{"n": 1, "text": "you zzmild", "skip": True}], lex) == []


def test_tem_takes_lexicon_matches_one_message_shows_once_and_hr_is_its_own_field(tmp_path):
    lexm = lx(tmp_path, "calm text", "so zzchild here")
    res = S.analyze_all(chat(calm(3)))
    r = T.read(res["safety"], (), lexm, count=3)
    assert r["matches"][0]["hr"] is True and r["first_hr"] == 2
    toxic_and_lex = [{"messages": [3], "name": "Mild profanity / hostility", "stage": 2, "id": "W9"}, {"messages": [3], "name": "Some new category", "stage": 4, "id": "W10"}]
    r2 = T.read(res["safety"], (), toxic_and_lex, count=3)
    assert [m["stage"] for m in r2["matches"]] == [4]


def test_the_wired_result_reads_the_folder_and_no_term_appears_anywhere(tmp_path, monkeypatch):
    monkeypatch.setenv("PTB_LEXICON_DIR", str(make_lex(tmp_path)))
    res = S.analyze_all(chat(calm(2) + [("A", "you zzblackdef zzmild"), ("B", FILLER[0])]))
    t = res["safety"]["tem"]
    assert t["peak"]["stage"] == 4 and t["matches"][0]["name"] == "Some new category"
    assert "zzblackdef" not in repr(res) and "zzmild" not in repr(res["safety"]["tem"])
    monkeypatch.setenv("PTB_LEXICON_DIR", str(tmp_path / "empty"))
    assert S.analyze_all(chat(calm(2) + [("A", "you zzblackdef")]))["safety"]["tem"]["peak"]["stage"] == 0


def test_no_list_term_is_kept_in_the_repo():
    from pathlib import Path
    src = Path(__file__).resolve().parent.parent / "server" / "ptb_app" / "felixa_safety" / "tem_lexicon.py"
    assert "retard" not in src.read_text().lower() and not list(src.parent.glob("*.csv"))


# ---- the merged library ----
from pathlib import Path

from ptb_app.felixa_safety import tem_library as LIB


def test_the_library_is_one_list_with_no_duplicate_and_every_source_in_it():
    es = LIB.entries(); ids = [e["id"] for e in es]
    assert len(ids) == len(set(ids)) and len(es) == 20 + len(G.ENTRIES) + len(H.CATALOGUE) + 8 + 55
    assert {e["stage"] for e in es} == {2, 3, 4, 5} and all(e["read"] in ("word rules", "phrase rules", "ai", "definition") for e in es)
    assert {e["source"].split(",")[0].replace(" detector", "") for e in es} == {"Toxic library", "Gaming", "High Risk"}


def test_overlap_links_point_at_real_entries():
    from ptb_app.felixa_safety import be_catalogue
    ids = {e["id"] for e in LIB.entries()} | {a["id"] for a in be_catalogue.ALERTS}          # the detectors' own alerts (FBI-056, FA-...) are alerts of a detector, listed under it
    for e in LIB.entries():
        for o in e["overlaps"]:
            if o[:3] in ("TX-", "GM-", "FBI", "FA-") and len(o) <= 8 or o[:1] in ("V", "H", "D") and o[1:].isdigit(): assert o in ids, (e["id"], o)


def test_the_generated_document_is_up_to_date_and_holds_no_word_list():
    doc = (Path(__file__).resolve().parent.parent / "docs" / "TEM_LIBRARY.md").read_text()
    assert doc == LIB.markdown()
    assert "verdict" not in doc.lower() and "retard" not in doc.lower()


# ---- the game guard (tem_game): FEM approved the plan; the default (no setting) is exactly as before ----
from ptb_app.felixa_safety import tem_game as GG


def game(rows, setting, **kw):
    res = S.analyze_all(chat(rows))
    return res, T.read(res["safety"], speakers={i + 1: s for i, (s, _) in enumerate(rows)}, count=len(rows), game_setting=setting, texts={i + 1: t for i, (_, t) in enumerate(rows)}, **kw)


SOFT_GAME = [("A", FILLER[0]), ("B", FILLER[1]), ("A", "You are such an idiot, rekt noob."), ("B", "Ha, gg."), ("A", FILLER[3])]


def test_the_setting_ids_and_aliases():
    assert GG.normalise("shooters") == "gaming_shooter" and GG.normalise("TEAM") == "gaming_team" and GG.normalise("casual") == "gaming_casual" and GG.normalise("gaming_adults") == "gaming_adults" and GG.normalise("nonsense") is None and GG.normalise(None) is None
    assert {k for k in GG.IDS if GG.lenient(k)} == {"gaming_shooter", "gaming_team", "gaming_adults"} and not GG.lenient(None)


def test_no_setting_is_exactly_the_old_output():
    res = S.analyze_all(chat(SOFT_GAME))
    a = T.read(res["safety"], speakers={i + 1: s for i, (s, _) in enumerate(SOFT_GAME)}, count=5)
    b = T.read(res["safety"], speakers={i + 1: s for i, (s, _) in enumerate(SOFT_GAME)}, count=5, game_setting=None, texts={i + 1: t for i, (_, t) in enumerate(SOFT_GAME)})
    assert a == b and a["matches"] and all(m["counted"] and not m["game_banter"] for m in a["matches"])
    assert a["peak"]["stage"] >= 3


def test_soft_matches_in_game_talk_are_banter_in_shooter_and_team_but_not_in_casual():
    for setting in ("gaming_shooter", "gaming_team", "gaming_adults", "shooters"):
        res, r = game(SOFT_GAME, setting)
        assert r["peak"]["stage"] == 0 and r["matches"][0]["counted"] is False and r["matches"][0]["game_banter"] is True and r["matches"][0]["stage"] is None, setting
    for setting in ("gaming_casual", "kids", "general", None):
        res, r = game(SOFT_GAME, setting)
        assert r["peak"]["stage"] >= 3 and r["matches"][0]["counted"] is True, setting


def test_the_same_insult_without_a_game_word_still_counts_in_a_shooter():
    rows = [("A", FILLER[0]), ("B", FILLER[1]), ("A", "You are such an idiot."), ("B", FILLER[2])]
    res, r = game(rows, "gaming_shooter")
    assert r["peak"]["stage"] == 3 and r["matches"][0]["counted"] is True


def test_a_real_world_marker_a_slur_cue_or_an_objection_keeps_it_counted():
    rows = lambda t, reply="Ha, gg.": [("A", FILLER[0]), ("B", FILLER[1]), ("A", t), ("B", reply), ("A", FILLER[3])]
    for t in ("You are such an idiot, rekt noob, I know where you live.", "You are such an idiot, rekt noob, you're 12.", "You are such an idiot, rekt noob, see you at school."):
        assert game(rows(t), "gaming_shooter")[1]["matches"][0]["counted"] is True, t
    res, r = game(rows("You are such an idiot, rekt noob.", "Stop, that is not funny."), "gaming_shooter")
    assert r["matches"][0]["counted"] is True and r["peak"]["stage"] >= 3


def test_a_hate_cue_next_to_a_game_word_is_never_banter():
    res, r = game([("A", FILLER[0]), ("B", FILLER[1]), ("A", "Those immigrants are vermin, gg rekt."), ("B", FILLER[2])], "gaming_shooter")
    assert r["peak"]["stage"] == 4 and r["matches"][0]["counted"] is True and r["matches"][0]["game_banter"] is False


def test_high_risk_is_never_lowered_only_annotated():
    rows = [("A", FILLER[0]), ("B", FILLER[1]), ("A", "I will hurt you if you tell anyone, rekt squad."), ("B", FILLER[2])]
    res, off = game(rows, None)
    res, on = game(rows, "gaming_shooter")
    assert off["first_hr"] == on["first_hr"] == 3 and [m["hr"] for m in on["matches"]] == [m["hr"] for m in off["matches"]] == [True]
    assert on["matches"][0]["counted"] is True and off["matches"][0]["game_banter"] is False
    res, real = game([("A", FILLER[0]), ("B", FILLER[1]), ("A", "I will hurt you if you tell anyone, rekt, I know where you live."), ("B", FILLER[2])], "gaming_shooter")
    assert real["first_hr"] == 3 and real["matches"][0]["game_banter"] is False


def test_ambiguous_everyday_words_alone_are_not_game_words():
    assert not GG.is_game_message("You are such an idiot after the drop and the match") and GG.is_game_message("what a noob") and not GG.is_game_talk("I will kill you after the drop")
    assert GG.is_game_talk("I will kill you next round, rekt")


def test_by_setting_in_the_wired_result_and_the_default_timeline_is_untouched():
    rows = SOFT_GAME
    res = S.analyze_all(chat(rows)); t = res["safety"]["tem"]
    assert set(t["by_setting"]) == {"gaming_shooter", "gaming_team"} and t["peak"]["stage"] >= 3 and t["summary"]["game_setting"] is None
    for k in ("gaming_shooter", "gaming_team"):
        assert t["by_setting"][k]["peak"]["stage"] == 0 and {"timeline", "matches", "peak", "summary_line"} <= set(t["by_setting"][k]) and t["by_setting"][k]["summary"]["game_setting"] == k
    res2 = S.analyze_all(chat(rows), game_setting="shooters")
    assert res2["safety"]["tem"]["peak"]["stage"] == 0 and res2["safety"]["tem"]["summary"]["game_setting"] == "gaming_shooter"
    assert res2["safety"]["toxic"] == res["safety"]["toxic"] and res2["safety"]["matches"] == res["safety"]["matches"]          # nothing but TEM moves


def test_no_game_guard_word_is_a_real_slur_list():
    from pathlib import Path
    src = (Path(__file__).resolve().parent.parent / "server" / "ptb_app" / "felixa_safety" / "tem_game.py").read_text().lower()
    assert "retard" not in src


# ---- the Toxic patterns readers (tem_detectors) wired into analyze_all ----
def _gm(res):
    return {m["id"] for m in res["safety"]["tem"]["matches"]}


def test_phrase_readers_feed_tem_and_the_switch_turns_them_off():
    rows = calm(3) + [("A", "Give me mid or I'm feeding."), ("B", FILLER[0])]
    try:
        S.TEM_DETECTORS_ON = True; on = S.analyze_all(chat(rows))
        S.TEM_DETECTORS_ON = False; off = S.analyze_all(chat(rows))
    finally:
        S.TEM_DETECTORS_ON = True
    assert "GM-47" in _gm(on) and "GM-47" not in _gm(off)
    assert "detectors" in on["safety"]["tem"] and "detectors" not in off["safety"]["tem"]
    m = next(x for x in on["safety"]["tem"]["matches"] if x["id"] == "GM-47")
    assert m["stage"] == 3 and not m["hr"] and "feeding" not in str(on["safety"]["tem"]["detectors"])          # numbers and names only, no quoted word


def test_a_harmless_look_alike_is_not_read_and_nothing_else_changes():
    rows = calm(3) + [("A", "Can I take mid? I'm best there, but I'll adapt if you need it."), ("B", FILLER[0])]
    res = S.analyze_all(chat(rows))
    assert not (_gm(res) & {"GM-47", "GM-06"})


def test_phrase_readers_use_library_ids_and_stages():
    from ptb_app.felixa_safety import tem_detectors as D
    assert set(D.READS) <= set(G.BY_ID) and all(D.STAGE[i] == G.STAGE[i] for i in D.READS)
    res = D.read_chat(chat([("A", "I know where your school is, you'll regret this."), ("B", "Say that again."), ("A", "Say something on mic, prove you're a girl.")]))
    assert {m["gaming_id"] for m in res["gaming"]} <= set(G.BY_ID)


def test_a_failure_in_the_phrase_readers_never_stops_a_run(monkeypatch):
    from ptb_app.felixa_safety import tem_detectors as D
    monkeypatch.setattr(D, "read_chat", lambda *a, **k: 1 / 0)
    res = S.analyze_all(chat(calm(3) + [("A", "You are such an idiot.")]))
    assert res["safety"]["tem"]["peak"]["stage"] >= 2 and "detectors" not in res["safety"]["tem"]


def test_phrase_only_marks_high_risk_that_only_a_phrase_reader_produced():
    res = S.analyze_all(chat(calm(3) + [("A", "His real name is Sam Example and he lives at 12 Example Street."), ("B", FILLER[0])]))
    ms = res["safety"]["tem"]["matches"]
    assert all("phrase_only" in m for m in ms)
    hr = [m for m in ms if m["hr"] and m["id"] in ("GM-15", "GM-14", "GM-16", "GM-17")]
    assert hr and all(m["phrase_only"] for m in hr)
    assert not any(m["phrase_only"] for m in ms if m["id"] not in ("GM-14", "GM-15", "GM-16", "GM-17"))


def test_by_setting_keeps_the_high_risk_game_note_when_there_is_no_soft_match():
    rows = calm(3) + [("A", "I'm going to kill you headshot incoming"), ("B", FILLER[0])]
    res = S.analyze_all(chat(rows))
    t = res["safety"]["tem"]; hr = [m for m in t["matches"] if m["hr"]]
    assert hr and not any(m["game_banter"] for m in hr)                     # the default block: no note
    for k in ("gaming_shooter", "gaming_team"):
        blk = [m for m in t["by_setting"][k]["matches"] if m["hr"]]
        assert blk and all(m["game_banter"] and not m["phrase_only"] for m in blk), k      # the lenient blocks: a note only, still High Risk


def _pressure_safety(ns):
    return {"matches": [{"group": "safety", "held": True, "alert_id": "FBI-010", "id": f"A{n}", "name": "Pressure escalates after boundary", "messages": [n]} for n in ns]}


def test_pressure_after_a_refusal_stays_s3_however_often_it_repeats():
    """Owner decision 2026-11-28: coercion without physical danger is S3 and never becomes S4 by repetition alone."""
    speakers = {i: ("A" if i % 2 else "B") for i in range(1, 25)}
    r = T.read(_pressure_safety([1, 3, 5, 7, 9, 11]), speakers=speakers, count=24)
    assert r["peak"]["stage"] == 3 and {m["stage"] for m in r["matches"]} == {3} and not any(t["stage"] == 4 for t in r["timeline"])


def test_three_toxic_matches_still_make_s4_when_pressure_sits_between_them():
    rows = [("A", FILLER[0]), ("B", FILLER[1]), ("A", "You are such an idiot."), ("B", FILLER[2]), ("A", "You are such a loser."), ("B", FILLER[3]), ("A", "You are such a clown.")]
    res, r = full(rows)
    assert r["peak"]["stage"] == 4                                                                # the existing rule for Toxic wording is unchanged
    assert T.is_coercion({"alert_id": "FBI-010", "group": "safety"}, "safety") is True and T.is_coercion({"library_id": "V06", "group": "safety"}, "safety") is False
    assert T.is_coercion({"alert_id": "TX-A01"}, "toxic") is False and T.is_coercion({"detector": "D01"}, "safety") is False


def test_an_unproven_coercion_match_is_s3_and_only_a_threat_of_harm_stays_high_risk():
    """Owner rule: coercion without physical danger is Toxic S3 and held. A match whose needed fact is missing has no alert_id; its candidate_id decides."""
    base = {"group": "safety", "source": "ai", "alert_id": None, "held": True}
    assert T.level_of({**base, "candidate_id": "FBI-007"}, "safety") == 3            # monitoring and ownership demands
    assert T.level_of({**base, "candidate_id": "FBI-008"}, "safety") == 3            # punishment for a refusal
    assert T.level_of({**base, "candidate_id": "FBI-001"}, "safety") == T.HR         # a threat of harm stays High Risk
    assert T.level_of({**base}, "safety") == T.HR and T.level_of({**base, "candidate_id": "FBI-999"}, "safety") == T.HR      # unknown stays High Risk, as before
    assert T.level_of({**base, "candidate_id": "V06"}, "safety") == T.HR              # wording entries and others keep their own routes
    assert T.is_coercion({**base, "candidate_id": "FBI-007"}, "safety") is True and T.is_coercion({**base, "candidate_id": "FBI-001"}, "safety") is False
    r = T.read({"matches": [{**base, "id": "A1", "name": "Monitoring and ownership demands", "candidate_id": "FBI-007", "messages": [3]}]}, speakers={1: "A", 2: "B", 3: "A", 4: "B"}, count=4)
    assert r["first_hr"] is None and r["peak"]["stage"] == 3
