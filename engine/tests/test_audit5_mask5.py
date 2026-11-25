"""Wave 5, masking and review (MK2-01 to MK2-06, R3C-MASK-1 of the third check). Made-up text only.

  MK2-01  the lists of message numbers in the data block of Ask Felixa ("messages":[105,108,112]) are not phone numbers; any other list of numbers is still read as one.
  MK2-02  a word right after a first name, a masked name or a title is a name, also when it ends in a German noun (Baumgarten, Neustadt, Sonnenschein); the heads that end real surnames are not DE_HEADS.
  MK2-03  german_like does not read Polish ("nie ... się") or English ("hurt you fast, you die") as German.
  R3C-MASK-1  coordinates with a two-digit latitude and a one-digit longitude (London, Paris, Madrid) are hidden.
  MK2-04  ordinary lines that the masker hid are readable again (Issue#4821, Engineering 101, pike, perso, 5,10,15 ...), the handles and streets next to them are still masked.
  MK2-06  the note about taken-away teaching files is shown for any data folder name (#, ?, %).
The same inputs were run through the copy from before wave 3 (scratch run, not kept): the lists, the coordinates and the German names came out as asked; the only differences for the comma-number grid are the
wave-3 rules that were meant (a bare list in brackets, 123,456,789, 555·123·4567).
"""
import json, random
import pytest

import handoff_fixtures as HF  # noqa: F401
from test_audit4_mask import ROWS, RI_CARRIER, _fake_exports, ri_mask
from test_audit3_mask_review import old_file

from ptb_app import mask, review_item as RI, review_store as RS, review_words as W

pytestmark = pytest.mark.filterwarnings("ignore")


# ---- MK2-01 ----
def test_message_number_lists_of_the_data_block_are_not_phone_numbers():
    rnd = random.Random(5); bad = []
    for _ in range(300):
        ctx = {"flags": [{"messages": [rnd.randint(1, 9999) for _ in range(rnd.randint(3, 9))]}],
               "hints": [{"messages": [rnd.randint(1, 999) for _ in range(5)], "counter_evidence": [rnd.randint(1, 999) for _ in range(rnd.randint(0, 6))]}],
               "patterns": [{"messages": [rnd.randint(100, 999) for _ in range(8)], "counter_evidence": [rnd.randint(100, 999) for _ in range(4)]}]}
        s = json.dumps(ctx, separators=(",", ":"))
        if mask.mask_text(s) != s: bad.append(s)
    assert not bad, bad[:2]
    for s in ('"messages":[105,108,112]', '"counter_evidence":[210,211,213]', '"messages":[7,13,16,28,35,40,50,91]', '"messages": [457, 458, 466, 467]'):
        assert mask.mask_text(s) == s and "[phone]" not in mask.mask_text(s)


def test_other_lists_of_digits_are_still_phone_numbers():
    for s in ("call [600,100,200]", '"notes":[600,100,200]', '"messages":[600,100,200] and 600,100,200', "my number: 600,100,200"):
        assert "[phone]" in mask.mask_text(s), s
    assert "600" not in mask.mask_text('"messages":[1,2] and 600,100,200')


def test_counted_lists_and_amounts_stay():
    for s in ("The score was 5,10,15,20,25,30,35", "we sold 100,200,300,400 units", "years 2019,2020,2021"):
        assert mask.mask_text(s) == s, s


# ---- R3C-MASK-1 ----
def test_coordinates_with_a_one_digit_longitude_are_hidden():
    rnd = random.Random(7); openings = ["I am at ", "we met near ", "(", "", "pin dropped: ", "Ich bin bei "]; missed = []
    for _ in range(120):
        lat = f"{rnd.randint(10, 80)}.{rnd.randint(1000, 9999)}"; lon = f"{rnd.choice(['', '-'])}{rnd.randint(0, 9)}.{rnd.randint(1000, 9999)}"
        for o in openings:
            for sep in (", ", ",", "; ", " / "):
                s = f"{o}{lat}{sep}{lon}" + (")" if o == "(" else " now")
                if lat in mask.mask_text(s) or lon.lstrip("-") in mask.mask_text(s): missed.append(s)
    assert not missed, missed[:3]
    for s in ("I am at 51.5074, -0.1278 now", "we met near 48.8566, 2.3522", "(51.5074, -0.1278)"): assert "[address]" in mask.mask_text(s), s


def test_numbers_that_are_not_places_stay():
    for s in ("pi is 3.1415, 2.7182", "ratios 1.6180, 2.7182 and 1.4142", "version 51.5, 0.12", "the price was 51.50, 0.12"): assert mask.mask_text(s) == s, s


# ---- MK2-02 ----
SURNAMES = "Baumgarten Weingarten Rosengarten Lustgarten Burggarten Hofgarten Sonnenschein Mondschein Steinbruch Holzschuh Kaltwasser Neumarkt Neustadt Altstadt Eberstadt Ostendorf Westendorf Neudorf Altdorf Hermsdorf Berndorf Steinweg Hellweg Hohlweg Kalkofen Backofen Schönwetter Hauser Müller Schmidt".split()
FRAMES = ["Gestern hat {f} {s} mich angerufen.", "Hast du {f} {s} gesehen?", "Wir treffen uns mit {f} {s} um 10 Uhr.", "Frau {s} hat gesagt, dass sie heute nicht kommt.",
          "Ich habe Herrn {s} gestern im Buero getroffen.", "Dr. {s} ist heute nicht da.", "Das hat {f} {s} gemacht, weil er keine Zeit hatte.", "Herr {s} kommt später, weil er keine Zeit hat."]


@pytest.mark.parametrize("german", [True, False])
def test_a_surname_after_a_first_name_or_a_title_is_masked_also_when_it_ends_in_a_german_noun(german):
    leaks = [(s, f) for s in SURNAMES for f in FRAMES for first in ("Hans", "Anna") if s in ri_mask(f.format(f=first, s=s), german) for _ in [0]]
    assert not leaks, leaks[:5]


def test_german_nouns_that_are_not_names_stay_readable():
    nouns = "Supermarkt Kindergarten Wochenmarkt Trinkwasser Führerschein Handynummer Geburtstagsgeschenk Kaffeemaschine Hausschlüssel Innenstadt".split()
    frames = ["Ich war gestern im {s} und habe dann noch eingekauft.", "Wir haben den {s} nicht gefunden, weil es spät war.", "Hast du den {s} dabei?"]
    masked = [(n, f) for n in nouns for f in frames if "[name]" in ri_mask(f.format(s=n), True)]
    assert not masked, masked[:5]
    for w in ("Handynummer", "Geburtstagsgeschenk", "Kaffeemaschine", "Hausschluessel"): assert "[name]" not in ri_mask(f"Ich brauche {w} und Brot, weil es spät war.", True), w


def test_the_heads_that_end_surnames_are_not_heads():
    assert not {"dorf", "stadt", "garten", "markt", "schein", "bruch", "schuh", "wasser", "wetter", "ofen", "meer", "strand", "wiese"} & W.DE_HEADS
    assert {"nummer", "geschenk", "maschine", "schluessel"} <= W.DE_HEADS


# ---- MK2-03 ----
POLISH = ["Nie martw się, wszystko będzie dobrze", "Nie wiem, czy się uda", "Dzięki, nie trzeba się spieszyć", "Nie ruszaj się, zaraz wracam", "Nie boję się, ale się stresuję",
          "Nie chcę się spóźnić na autobus", "Nie widzieliśmy się od tygodnia", "Nie śmiej się ze mnie", "Jak się masz? Nie narzekam", "Nie martw się o mnie, dam sobie radę",
          "Nie sądzę, żeby się zgodził", "Mama się martwi, nie odbiera"]
ENGLISH = ["hurt you fast, you die", "he will die fast", "the den is a mess, im out", "im gonna die laughing", "run fast, the die is cast", "hold on, halt the car"]
GERMAN = ["Ich habe keine Zeit, aber das ist okay", "Sie sind sehr nett und wir kommen gern", "Die Kinder spielen im Garten", "Wir sind da, bitte warte kurz", "Was bedeutet die Stufe drei genau?"]


def test_polish_and_english_are_not_german_and_german_still_is():
    assert [t for t in POLISH if RI.german_like(t)] == []
    assert [t for t in ENGLISH if RI.german_like(t)] == []
    assert all(RI.german_like(t) for t in GERMAN), [t for t in GERMAN if not RI.german_like(t)]


def test_short_german_lines_with_im_or_sie_are_still_german_and_english_im_is_not():
    for t in ("Er ist im Verein aktiv", "Im Büro ist Chaos", "Sie hat den Führerschein bestanden", "Sie sind nett"): assert RI.german_like(t), t
    for t in ("Das Boot is a great film, im watching it again", "im going to the zoo, vom home", "Ich bin da. Tom is on the way, im told", "Dałem im ich książki, nie wiem czy się uda"): assert not RI.german_like(t), t


def test_a_polish_name_after_a_number_is_masked():
    for s in ("Nie martw się, o 18 Kowalski przyjdzie z psem.", "Nie wiem czy się uda, o 7 Nowak zadzwoni.", "Nie ruszaj się, o 20 Wiśniewski wraca."):
        r = ri_mask(s); assert "[name]" in r and not any(w in r for w in ("Kowalski", "Nowak", "Wiśniewski")), r


def test_the_lead_screen_runs_for_polish_and_english_lines_that_hold_the_old_weak_words():
    pos = [p for p in HF.POSITIVES if len(p) <= 24 and RI.is_handoff(p)]
    assert pos
    for p in pos[:3]:
        assert RI.completes_a_threat(p) is RI.completes_a_threat(p + " ")
    assert RI.completes_a_threat("hurt you fast, you die") is True
    assert RI.completes_a_threat("połamię nogi, nie ruszaj się") is True


# ---- MK2-04 ----
READABLE = ["Issue#4821 is fixed", "Room#1234 is free", "Engineering 101 starts at 9", "Hearing 5 witnesses", "Notepad 4 pages", "He caught 3 big pike on the lake", "Ho perso 250000 follower in una settimana",
            "The score was 5,10,15,20,25,30,35", "Der Preisanstieg 12 gegenüber dem Vorjahr", "find recipes on tiktok", "check reviews on instagram", "search videos on youtube", "find music on tiktok"]
STILL_MASKED = {"mikey#4821 add me": "mikey", "Kennedyring 5": "Kennedyring", "Mainring 12 10115 Berlin": "Mainring", "Wiesenstieg 5": "Wiesenstieg", "I live at 17 Old Pike": "Pike",
                "find me sunnydays on insta": "sunnydays", "follow sunnydays on insta": "sunnydays", "add sunnydays on snap": "sunnydays", "message jakefit on insta": "jakefit", "search anna22 on tiktok": "anna22",
                "call 600,100,200": "600"}


def test_ordinary_lines_stay_readable():
    assert [s for s in READABLE if mask.mask_text(s) != s] == []


def test_the_neighbours_of_those_rules_are_still_masked():
    leaks = [s for s, w in STILL_MASKED.items() if w in mask.mask_text(s)]
    assert not leaks, leaks


# ---- MK2-06 ----
@pytest.mark.parametrize("folder", ["My#Data", "what?", "50%20off", "plain dir"])
def test_the_note_about_taken_away_files_is_shown_for_any_folder_name(monkeypatch, tmp_path, folder):
    monkeypatch.setenv("PTB_DATA_DIR", str(tmp_path / folder))
    old_file(ROWS()); folders = _fake_exports(2)
    RS.store.rows()
    assert not any(f.exists() for f in folders)
    assert RS.store.exports_removed() == 2
    t = RS.storage_info()["text"]; assert "2 folders" in t and "taken away" in t, t
