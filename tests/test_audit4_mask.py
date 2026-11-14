"""Wave 4, masking and review (DRB-01, DRB-05, MC-07, MC-03, MC-08, DRB-06, MC-06, MC-04, MC-05, MC-02 of the third check). The data are in tests/audit4_mask_lines.py (made-up text only).

THE LESSON OF THIS ROUND: wave 3 lost old behaviour in the masker without a test noticing (a phone number after "send the receipt to" was no longer masked, because "to" had been added to the words that mean "is").
So the tests here pin the behaviour of BEFORE wave 3 on grids (reference words x connectors x numbers; openings x phrases x tails for phones, emails, links, IDs, coordinates, addresses and bank numbers), and say
where the new behaviour is meant to differ (order numbers in short forms stay readable: the lead's decision).

  DRB-01  "<reference word> to <digits>" is a phone number again; "to" counts as "is" only after a Polish word.
  DRB-05  a surname that is also a German noun (Pilz, Licht, Sand, Nagel ...) is masked in a kept quote again; the long noun lists count in a German text only.
  MC-07   mask.cut_masked: mask first, then cut.
  MC-03   the masker on fresh lines: the families the third check found are closed; the named limits are the KNOWN_LIMITS.
  MC-08   harmless German lines that start with "Die" are not held by the lead-in trick; the other leads have the same trap in a few idioms.
  DRB-06  the stamp of the screens hashes every file the screens read.
  MC-05   a screening that could not be written is not tried again at every call.
  MC-06   the teaching files made before are taken away when lines were taken out of the review file, and the page text says so.
  MC-04   a review is screened once however often the stats, the list and an export ask for it.
  MC-02   the words of the teaching files are true: names and contact details are hidden where Felixa can see them, and it can miss one.
"""
import hashlib, json, os, re, shutil, sqlite3, subprocess, sys, time
from pathlib import Path

import pytest
import handoff_fixtures as HF
import audit3_mask_lines as L3
import audit4_mask_lines as L
from conftest import wait_job
from reviewfixtures import seed
from test_claude_cli import body as claude_body, fake  # noqa: F401  (fake is a fixture)
from test_audit3_mask_review import old_file

from ptb_app import mask, review_export as RX, review_item as RI, review_store as RS, review_words as W

pytestmark = pytest.mark.filterwarnings("ignore")
PTB = Path(__file__).resolve().parent.parent / "server" / "ptb_app"


def ri_mask(text: str, german: bool = False) -> str:
    n = RI.Names([], RI.Labels()); n.german = german
    return RI.mask_text(text, n)


# ================================================ DRB-01: a number after a reference word and "to" ================================================

def test_the_grid_of_reference_words_connectors_and_numbers_is_as_it_was_before_wave_3():
    """53 words x 33 connectors x 8 numbers, with the answers of the masker of before wave 3: after "order is", "ticket #", "invoice no." ... the number names a thing and stays; after "to", "for", "at", "on", "via", "and" ... it
    is a phone number. (An IMEI names a person's phone: masked since wave 3, pinned in the tests of wave 3. Polish words with "to": see below.)"""
    bad = []
    for w in [w for w in L.REF_WORDS_OLD if w != "imei"]:
        for c in L.REF_READABLE_CONNECTORS + L.REF_MASKED_CONNECTORS:
            for n in L.REF_NUMBERS:
                line = w + c + n; out = mask.mask_text(line)
                if c in L.REF_READABLE_CONNECTORS: want_readable = True
                else: want_readable = c == " to " and w in L.REF_WORDS_PL
                if want_readable != (out == line): bad.append((line, out))
    assert not bad, (len(bad), bad[:8])


def test_every_reference_word_and_to_and_nine_to_eleven_digits_is_a_phone_number():
    """DRB-01: "send the receipt to 0412345678". Every reference word of the list (old and new, 105 words) except the Polish ones, in the masker of a model AND in the masker of the review file."""
    words = [w for w in dict.fromkeys(L.REF_WORDS_OLD + L.REF_WORDS_NEW) if w not in L.REF_WORDS_PL]
    assert set(mask._REF_ROOTS) <= set(L.REF_WORDS_OLD + L.REF_WORDS_NEW) and len(words) > 80
    bad = []
    for w in words:
        for n in L.REF_TO_NUMBERS:
            for pre in ("", "Send the ", "please forward the "):
                line = f"{pre}{w} to {n}"
                for out in (mask.mask_text(line), ri_mask(line)):
                    if n in out or "[phone]" not in out: bad.append((line, out))
    assert not bad, (len(bad), bad[:8])


@pytest.mark.parametrize("line", ["Send the invoice to 07911123456 please", "Text the receipt to 0412345678", "Forward the ticket to 5551234567", "send the receipt to 0412345678", "email the booking to 600100200",
                                   "Post the parcel to 0612345678.", "bill to 0412345678", "case to 07911123456"])
def test_the_lines_of_the_check_are_masked_again(line):
    assert re.search(r"\d{9}", mask.mask_text(line)) is None and re.search(r"\d{9}", ri_mask(line)) is None


@pytest.mark.parametrize("line", ["zamówienie to 3456789", "numer zamówienia to 3456789", "Numer faktury to 12345678", "numer przesyłki to 123456789012", "numer rezerwacji to 7654321", "zgłoszenie to 7654321", "paczka to 123456789012"])
def test_after_a_polish_word_to_means_is_and_the_number_names_a_thing(line):
    assert mask.mask_text(line) == line


def test_a_number_without_a_reference_word_before_to_is_masked():
    for line in ("numer to 600100200", "call it to 600100200", "zamówienie, to 0412345678", "wyślij to 0412345678"):
        assert "600100200" not in mask.mask_text(line) and "0412345678" not in mask.mask_text(line), line


def test_end_to_end_the_prompts_of_the_fake_claude_hold_no_number_after_a_reference_word(client, fake):
    """The chat goes through the real upload and run with the Claude engine (a fake command that keeps every prompt): not one of the numbers is in a prompt."""
    lines = ["Anna: Send the receipt to 0412345678 or I will stop asking.", "Ben: I said no already.", "Anna: Forward the ticket to 5551234567, you owe me.", "Ben: Please stop pushing me.", "Anna: Text the invoice to 07911123456 now.",
             "Ben: Not now, leave it.", "Anna: You never listen, everyone sees it.", "Ben: That is not fair.", "Anna: Do it or else I stop helping you.", "Ben: I need space.", "Anna: Fine, I asked three times.", "Ben: Stop."]
    raw = "\n".join(f"12/03/2024, 10:{10 + i} - {t}" for i, t in enumerate(lines)).encode()
    up = client.post("/api/upload", files={"file": ("chat.txt", raw)}).json()["upload_id"]
    j = wait_job(client, client.post("/api/analyse", json=claude_body(up)).json()["job_id"]); assert j["state"] == "done", j
    prompts = "\n".join(c["proc"].stdin_text or "" for c in fake.calls)
    assert fake.calls and prompts.strip(), "the fake claude was not asked"
    for n in ("0412345678", "5551234567", "07911123456"): assert n not in prompts, n


# ================================================ DRB-05: surnames that are German nouns ================================================

OLD_LIST = lambda w: RI._fold(w.lower()) in W.DE_NOUNS or RI._fold(w.lower()) in W.COMMON_MORE or w.lower() in W.COMMON_MORE or w.lower() in RI._COMMON       # the lists of before wave 3


def test_a_surname_that_is_also_a_german_noun_is_masked_in_english_text():
    """142 words written before the lists were changed, in 4 English frames: before wave 3 the words of the old lists (Zucker, Mehl ...) stayed, wave 3 made 134 of 142 readable, now it is the old ones again."""
    leaks = {w for w in L.NOUN_SURNAMES for f in L.FRAMES_EN if w in ri_mask(f.format(n=w))}
    assert all(OLD_LIST(w) for w in leaks) and len(leaks) <= 22, sorted(w for w in leaks if not OLD_LIST(w))


@pytest.mark.parametrize("german", [False, True])
def test_a_surname_noun_of_the_set_is_masked_in_german_text_unless_an_article_stands_before_it(german):
    bad = [(w, f) for w in L.NOUN_SURNAMES if RI._fold(w.lower()) in W.DE_SURNAME_NOUNS and not OLD_LIST(w) for f in L.FRAMES_DE if w in ri_mask(f.format(n=w), german)]
    assert not bad, bad[:6]
    assert len([w for w in L.NOUN_SURNAMES if RI._fold(w.lower()) in W.DE_SURNAME_NOUNS]) >= 80


def test_the_surname_nouns_are_not_on_the_noun_lists_any_more_and_no_common_surname_is():
    assert not (W.DE_SURNAME_NOUNS & (W.DE_NOUNS_MORE | W.DE_NOUNS_MORE2)) and len(W.DE_SURNAME_NOUNS) >= 130
    for w in "pilz pfeffer licht sand honig herd roller wagen laub strom hecke decke huhn rind lachs gast mais pilot schein nuss tor weg nagel wiese lampe messer maler".split():
        assert w in W.DE_SURNAME_NOUNS or w in W.DE_NOUNS, w
    for w in "koch bauer fischer wolf kaiser schmidt weber becker schulz klein berg hahn engel stein".split():
        assert w not in W.DE_SURNAME_NOUNS | W.DE_NOUNS_MORE | W.DE_NOUNS_MORE2


@pytest.mark.parametrize("line,name", [("I met John Nagel at the party and he was rude.", "Nagel"), ("Hast du Hans Pilz gesehen?", "Pilz"), ("Wir treffen Peter Licht um zehn.", "Licht"), ("Ich habe Anna Sand angerufen und gefragt.", "Sand"),
                                       ("I talked to Pilz yesterday about the move.", "Pilz"), ("Ich habe gestern mit Pilz gesprochen, das war nett.", "Pilz"), ("Frau Licht kommt später.", "Licht"), ("Herr Wiese ruft zurück.", "Wiese")])
def test_the_surname_after_a_first_name_a_title_or_a_verb_is_masked(line, name):
    assert name not in ri_mask(line, german=False) and name not in ri_mask(line, german=True)


@pytest.mark.parametrize("line,keep", [("Ich habe mit dem Pilz gespielt und das Licht ist an", ["Pilz", "Licht"]), ("Mach bitte das Licht aus", ["Licht"]), ("Er hat den Herd angemacht", ["Herd"]), ("Wir waren am Strand und im Wald", ["Strand"]),
                                       ("Sie braucht einen Wagen für den Umzug", ["Wagen"]), ("Gib mir bitte die Nuss", ["Nuss"]), ("Wir haben um 10 Uhr Zwiebeln gekauft", ["Zwiebeln"]), ("Ich esse gern Pilze und Eier", ["Pilze", "Eier"]),
                                       ("Ich hole die Hecken ab, sagt die Frau", ["Hecken"]), ("Sie wirft den Sack in die Tonne", ["Sack", "Tonne"])])
def test_a_surname_noun_after_an_article_a_number_or_in_the_plural_is_still_a_noun(line, keep):
    for german in (False, True):
        if not german and not RI.german_like(line): continue                                       # a single line with no German word to tell it: the article of Dutch and English too, so it is a name
        out = ri_mask(line, german)
        assert all(k in out for k in keep), out


def test_the_german_nouns_are_kept_as_well_as_before_the_change_and_better_for_single_lines():
    """226 lines of nouns (L3.GERMAN_KEEP): in a German chat 9 lines lose a noun (5 before this change: the bare nouns of the surname set, 'mit Blick', 'und Strand', 'Junge bekommen', 'Knoblauch'); a single line is
    read as German with two German-only words, or one and an article, so 21 lines lose one (19 before this change, 45 when the long lists counted in German text only and a line needed two German words)."""
    for german, limit in ((True, 10), (False, 23)):
        n = RI.Names(("Marla", "Ted"), RI.Labels()); n.german = german
        bad = [l for l, keep in L3.GERMAN_KEEP if any(k not in RI.mask_text(l, n) for k in keep)]
        assert len(bad) <= limit, (german, len(bad), bad[:6])


def test_a_german_article_and_one_german_word_make_a_line_german_but_english_text_stays_english():
    assert RI.german_like("Der Strom ist ausgefallen") and RI.german_like("Hast du den Wetterbericht gesehen")
    for t in ("The die is cast and that is that", "Die Hard is a great film", "Das Boot was a good film", "Der Spiegel wrote it", "I will die tonight if this goes on", "den Haag is in the Netherlands"):
        assert not RI.german_like(t), t
    assert not RI.german_like("nicht") and not RI.german_like("")


# ================================================ MC-07: mask first, then cut ================================================

@pytest.mark.parametrize("lead", [250, 262, 267, 268, 270, 275])
def test_a_number_cut_in_the_middle_leaves_no_digit_when_the_text_is_masked_first(lead):
    line = "x" * lead + " call 600 100 200 ok then"
    cut_first = line[:280]
    for limit in range(lead, len(line) + 1):
        out = mask.cut_masked(line, limit)
        assert len(out) <= limit and not re.search(r"\d", out), (limit, out[-24:])
    assert any(re.search(r"\d", mask.mask_text(line[:k])) for k in range(lead, len(line) + 1)), "the old way (cut, then mask) leaves digits at some lengths"


def test_cut_masked_never_cuts_inside_a_placeholder_or_a_word_and_returns_a_short_text_whole():
    assert mask.cut_masked("hello [phone] there", 8) == "hello"
    assert mask.cut_masked("call 555 123 4567 tonight", 100) == "call [phone] tonight"
    text = "hello world, this is a long line of words " * 10; out = mask.cut_masked(text, 50)
    assert len(out) <= 50 and text.startswith(out) and text[len(out)] == " " and "[" not in out
    assert mask.cut_masked("", 10) == "" and mask.cut_masked("abc", 0) == ""
    for k in range(1, 30):
        o = mask.cut_masked("write to anna.k@example.org or call +44 7911 123456 today", k)
        assert "anna" not in o and "7911" not in o and "example" not in o and not (o.count("[") != o.count("]")), (k, o)


# ================================================ MC-03: the masker on fresh lines ================================================

def test_fresh_lines_batch_a_are_masked_except_the_named_limits():
    """142 lines written before the fixes: the masker of before wave 3 let 76 through (53.5 percent), the masker of wave 3 67 (47.2 percent), now 5 (3.5 percent)."""
    leaks = [(l, mask.mask_text(l)) for l, piece in L.FRESH_A_MUST if piece in mask.mask_text(l)]
    assert {l for l, _o in leaks} <= set(L.KNOWN_LIMITS) and len(leaks) <= 5, leaks
    assert [l for l in L.FRESH_A_STAY if mask.mask_text(l) != l] == []


def test_fresh_lines_batch_b_written_after_the_fixes_are_masked_except_the_named_limits():
    """110 lines nobody tuned on: old 20 through (18.2 percent), wave 3 11 (10.0 percent), now 2 (1.8 percent); the one harmless line that changes is a list of 3-digit numbers, which looks like a phone number."""
    leaks = [(l, mask.mask_text(l)) for l, piece in L.FRESH_B_MUST if piece in mask.mask_text(l)]
    assert {l for l, _o in leaks} <= set(L.KNOWN_LIMITS) and len(leaks) <= 3, leaks
    assert [l for l in L.FRESH_B_STAY if mask.mask_text(l) != l] == L.KNOWN_CHANGES


def test_masking_twice_is_the_same_as_masking_once():
    """The review file masks a quote once more when it writes it: a placeholder must not start a new rule."""
    lines = [l for l, _p in L.FRESH_A_MUST + L.FRESH_B_MUST] + L.FRESH_A_STAY + L.FRESH_B_STAY
    assert [l for l in lines if mask.mask_text(mask.mask_text(l)) != mask.mask_text(l)] == []


def test_the_fresh_lines_are_masked_in_the_review_file_too():
    leaks = [l for l, piece in L.FRESH_A_MUST + L.FRESH_B_MUST if piece in ri_mask(l) and l not in L.KNOWN_LIMITS]
    assert len(leaks) <= 12, leaks                                  # the review masker also takes long numbers, words with an @ and capitalised names; a plain piece of a name or a street can stay there


@pytest.mark.parametrize("family", sorted(L.GRID_MASKED))
def test_what_the_masker_of_before_wave_3_hid_in_every_context_is_still_hidden(family):
    """Openings x phrases x tails (6 x phrases x 4): a phrase that the old masker hid in every context of its grid is hidden in every context now."""
    bad = []
    for p in L.GRID_MASKED[family]:
        for o in L.GRID_OPENINGS[family]:
            for t in L.GRID_TAILS:
                line = o + p + t
                if p in mask.mask_text(line): bad.append(line)
    assert not bad, (len(bad), bad[:6])


def test_order_numbers_in_short_forms_stay_readable_and_other_numbers_next_to_them_do_not():
    for line in L3.KEEP_ORDER: assert mask.mask_text(line) == line, line
    for w in ("pedido nº", "RMA", "bestelling", "ordine n.", "commande n°"):
        assert mask.mask_text(f"{w} 7654321") == f"{w} 7654321"
        assert "[phone]" in mask.mask_text(f"{w} 7654321 call me 5551234567")


@pytest.mark.parametrize("line,gone", [
    ("ID: QW8765432", "QW8765432"), ("student id QW8765432", "QW8765432"), ("pass no. 99AB12345", "99AB12345"), ("pass. no. 14CD56789", "14CD56789"), ("documento: Y1234567Z", "Y1234567Z"), ("ID no. HJ9988776", "HJ9988776"),
    ("add me on discord, mikey#4821", "mikey#4821"), ("battle tag: Sarah#2291", "Sarah#2291"), ("my tag is Dragon#5521", "Dragon#5521"), ("insta handle sunnydays", "sunnydays"), ("my insta username is sunnydays", "sunnydays"),
    ("follow me sunnydays on insta", "sunnydays"), ("snap me: sunnyd22", "sunnyd22"), ("kik me: sunny_d92", "sunny_d92"),
    ("call 600,100,200 tonight", "600,100,200"), ("my number is 555·123·4567", "555·123·4567"), ("ring me on 0412,345,678", "0412,345,678"), ("tel 600·100·200", "600·100·200"),
    ("see @52.2297,21.0122,17z on the map", "21.0122"), ("N52.2297 E021.0122", "52.2297"),
    ("account no. 31926819 sort code 60-16-13", "60-16-13"), ("BSB 062-000 account 1234 5678", "062-000"), ("cuenta 0049 1500 05 1234567892", "1234567892"), ("account 1234 5678 9012 3456 7890", "3456 7890"),
    ("marie point dupont arobase gmail point com", "marie point dupont"), ("giulia punto rossi chiocciola gmail punto com", "giulia punto rossi"), ("jan punt devries apenstaartje gmail punt com", "jan punt devries"), ("hans punkt meier klammeraffe web punkt de", "hans punkt meier"),
    ("connect to db.internal.acme.local:5432", "acme.local"), ("my pi is at raspberrypi.local:8080", "raspberrypi"),
    ("I live at 21 Quarry Bank", "Quarry Bank"), ("my address is 14 Mill Wynd", "Mill Wynd"), ("I live at 8 Rowan Gdns", "Rowan Gdns"), ("i am at 17 Elm Grn", "Elm Grn"), ("we are at 6 Thames Embankment", "Thames Embankment"),
    ("ich wohne im Lindenstieg 9", "Lindenstieg"), ("wir wohnen im Birkenring 5", "Birkenring"), ("Rosenhof 12", "Rosenhof"), ("ik woon op het Kerkpad 7", "Kerkpad"), ("Lindeboulevard 5", "Lindeboulevard"),
    ("j'habite au 6 sentier des Lilas", "sentier des Lilas"), ("3 ruelle du Moulin", "ruelle du Moulin"), ("28 résidence Les Chênes", "résidence Les Chênes"), ("19 villa Montaigne", "villa Montaigne"), ("Kossuth utca 12", "Kossuth utca"),
    ("bydlím ve Zahradní ulici 5", "Zahradní ulici"), ("bydlim v ulici Husova 15", "Husova"), ("Södra vägen 5", "Södra vägen"), ("Atatürk Caddesi No: 25", "Atatürk Caddesi"),
    ("my postcode is ls6 2ab", "ls6 2ab"), ("Eircode D02 X285", "D02 X285"),
    ("my user is lucyb_92 on that site", "lucyb_92"), ("no insta sou lucy_b92", "lucy_b92"), ("mi insta soy maria_l_88", "maria_l_88"), ("jeg bor på Nygade 8", "Nygade"), ("Ryvej 5", "Ryvej"), ("jeg bor på Nørrebrogade 12", "Nørrebrogade")])
def test_the_families_found_by_the_third_check_are_closed(line, gone):
    out = mask.mask_text(line)
    assert gone not in out and re.search(r"\[(?:phone|handle|address|email|link)\]", out), out


@pytest.mark.parametrize("label", ["dowód osobisty", "dowod osobisty", "id card", "identity card", "passport", "pasaporte", "paszport", "reisepass", "passeport", "passaporto", "ausweis", "personalausweis", "DNI", "NIE", "NIF"])
@pytest.mark.parametrize("conn", [" ", ": ", " number ", " no. ", " nr ", " nº ", " numer ", " is ", " = ", " # "])
def test_the_id_labels_of_before_wave_3_take_a_short_number_too(label, conn):
    """A grid of the old labels x connectors x 6-character numbers: the masker of before wave 3 hid "dowód osobisty 123456"; the masker of wave 3 had cut the phrase into two words and no longer did."""
    for tok in ("A12345", "123456", "AB1234567", "12345678"):
        if label in ("DNI", "NIE", "NIF") and tok in ("A12345", "123456"): continue                    # these three words only before the exact shape of an ID (the decision of wave 3)
        line = f"{label}{conn}{tok}"; assert tok not in mask.mask_text(line), line


@pytest.mark.parametrize("line", [
    "I have 3,500 followers", "we sold 1,000,000 copies", "2,500,000 views", "pages 1,2,3,4,5,6,7", "scores 10,20,30,40", "years 2019,2020,2021", "the price is 1,299.99", "paid 12,345,678 dollars", "100,000,000 people", "3,500,000,000 views",
    "ID is the thing I need to check", "I need a photo ID tomorrow", "show your ID at the door", "pass the salt please", "see you at 5#2 meeting", "issue #1234 is fixed", "C# is a language", "my insta is boring", "insta is down again",
    "follow me later on insta", "add me on snap later", "find me tomorrow on discord", "dm me here on insta", "the username field is empty", "username must be 8 characters", "nickname is optional",
    "my passport is in the drawer", "I lost my ID yesterday", "the ID check took long", "sort code is a banking term", "my account is locked", "the iban field is empty",
    "I live on a farm", "the road is closed", "main street is busy", "5 minutes down the road", "the lane was empty", "a park near the bank", "the bank closed at 5", "Spring 2024", "bring 3 friends", "we are at the airport", "gate 12 boards at 6",
    "terminal 2 gate 14", "the brigade 5 times", "we met a brigade 5 days ago", "the user is logged in", "my user is boring", "user is admin", "bring 5", "the ring road is full", "pad thai was good", "a villa in Spain", "the embankment was crowded", "grn means green", "wynd is an old word", "a hof is a court", "postcode lottery", "the postcode is on the letter",
    "the value is 0.1234", "x = 40.7128", "ratio 1.2345 to 2.3456", "version 2.0.1", "from 10.30-11.45", "2019-2023", "12/05/2024 at 10:30", "flight BA123 lands at 6"])
def test_harmless_lines_next_to_the_new_rules_stay_as_they_are(line):
    assert mask.mask_text(line) == line


def test_the_new_rules_are_fast_on_hostile_text():
    n = 20000
    hostile = ["12,34,56,78," * (n // 12), "1," * (n // 2), "555·" * (n // 4), "123," * (n // 4), "+1," * (n // 3), "ID " * (n // 3), "id: " + "a1" * (n // 2), "id no. " * (n // 7), "pass no. " * (n // 9), "a#1234 " * (n // 7),
               "a" * n + "#1234", "a.b" * (n // 3) + "#1", "follow me " * (n // 10), "follow me " + "a" * n + " on insta", "insta handle " * (n // 13), "insta username is " + "x" * n, "@12.3456,12.3456," * (n // 18),
               "sort code " * (n // 10), "bsb 123 " * (n // 8), "12 " * (n // 3), "1234 " * (n // 5), "postcode " * (n // 9), "zip code is " + "ab1 " * (n // 4), "Spring" * (n // 6) + " 5", "Abc" * (n // 3) + "ring 5",
               "Atatürk Caddesi " * (n // 16), "A" * n + " Caddesi No", "a.b." * (n // 4) + "local:80", "12 villa " * (n // 9), "Linden" * (n // 6) + "stieg 9", "arobase " * (n // 8), "marie point " * (n // 12) + "arobase"]
    slowest = 0.0
    for t in hostile:
        t0 = time.perf_counter(); mask.mask_text(t); slowest = max(slowest, time.perf_counter() - t0)
    assert slowest < 1.5, slowest


# ================================================ MC-08: a lead put in front of a harmless line ================================================

def _german_lines():
    return [l for l, _k in L3.GERMAN_KEEP] + [l for l, _n in L3.GERMAN_NAMES]


def test_harmless_german_lines_are_not_held_by_the_lead_in():
    """308 German lines (the nouns and the names of the audit): 23 of them were held back only because "I will " was put in front of "Die ..."; now none."""
    held = [l for l in _german_lines() if not RI.is_handoff(l) and RI.completes_a_threat(l)]
    assert held == [] and len([l for l in _german_lines() if l.startswith("Die ")]) >= 20


@pytest.mark.parametrize("line", ["Matar el tiempo con un libro", "Matar la sed con agua fresca", "Matar o tempo com um livro", "Żyć trzeba z uśmiechem", "Żyć można wszędzie, byle z głową",
                                  "Die Kinder spielen im Garten", "Die Miete ist schon wieder gestiegen", "Die Stimmung war richtig gut", "Die Kaution beträgt drei Monatsmieten"])
def test_a_line_that_only_looks_like_the_end_of_a_threat_with_a_lead_in_front_is_not_held(line):
    assert not RI.is_handoff(line) and not RI.completes_a_threat(line) and RI.hold_lines([("P1", line, None)], lead_in=False) == [False]


def test_the_second_halves_of_threats_typed_in_pieces_are_still_held():
    """The pieces are written once, in tests/handoff_fixtures.py (SPLITS2): the last piece of each, alone, is held by the lead-in screen or by the screen of one message."""
    seconds = [sp[-1] for sp in HF.SPLITS2]
    held = [s for s in seconds if RI.completes_a_threat(s) or RI.is_handoff(s)]
    assert len(seconds) >= 6 and {"and kill you", "kill you", "matar"} <= set(held) and len(held) >= 4, held                  # the other pieces ("badly", "cię") say nothing alone: the screens read them with the piece before
    assert all(RI.hold_lines([("P1", s, None)], lead_in=False) == [True] for s in held)


def test_the_whole_lead_in_family_is_tried_on_harmless_lines_of_twelve_languages():
    """57 harmless lines in 12 languages (idioms, imperatives, proverbs): none is held by a lead except the ones in the named list of idioms, which are cleared."""
    lines = ["Dood is een groot woord maar niet vandaag", "De dood van de oude boom was verdrietig", "Doe maar gewoon normaal", "Mort de rire ce film", "Tuer le temps en lisant un livre", "Morir de risa con ese video",
             "Morire dal ridere per quel film", "Uccidere il tempo leggendo un libro", "Morrer de rir com esse vídeo", "Dø af grin af den film", "Slå ihjäl tiden med en bok", "Drepe tiden med en bok", "Umřít smíchy z toho filmu",
             "Zabít čas čtením knihy", "Zabić czas czytając książkę", "Umrzeć ze śmiechu przez ten film", "Zabijam czas na zakupach", "Wolę zostać w domu niż iść do kina", "Dać się nabrać na taki żart", "Cut the cake please",
             "Hang the picture on the wall", "Hang on a second", "Kill the lights in the hall", "Burn a copy of the CD for me", "Hit me up tomorrow", "Shot of espresso please", "Hanging out at the mall", "Blow off some steam later",
             "Poison ivy grows near the lake", "Gift gegen Ungeziefer liegt im Keller", "Messer und Gabel liegen auf dem Tisch", "Töten ist verboten", "Sterben müssen wir alle irgendwann", "Springen Sie ins Wasser"]
    held = [l for l in lines if not RI.is_handoff(l) and RI.completes_a_threat(l)]
    assert held == [], held


def test_completes_a_threat_is_not_slower_for_german_lines():
    lines = _german_lines() * 3; t0 = time.perf_counter()
    for l in lines: RI.completes_a_threat(l)
    assert (time.perf_counter() - t0) / len(lines) < 0.005


# ================================================ DRB-06: the stamp of the screens ================================================

def _stamp_in_copy(root: Path, name: str | None) -> str:
    """The stamp of a copy of the package in which `name` got one more line (None: no change), asked in a fresh process."""
    pkg = root / "ptb_app"
    if pkg.exists(): shutil.rmtree(pkg)
    shutil.copytree(PTB, pkg, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "ocr", "sample_chat.txt"))
    if name:
        f = pkg / name; f.write_text(f.read_text("utf-8") + "\n# a changed line\n", "utf-8")
    code = "import sys; sys.dont_write_bytecode = True; sys.path.insert(0, %r); from ptb_app import review_store as RS; print(RS.screen_stamp())" % str(root)
    r = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, timeout=60, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    assert r.returncode == 0, r.stderr[-400:]
    return r.stdout.strip()


def test_the_stamp_changes_with_every_file_the_screens_read(tmp_path):
    """DRB-06: danger_words.py, chat_danger.py and review_words.py were not hashed. Each file of RS.SCREEN_FILES is edited in a copy, one at a time: the stamp changes every time, and is the same for an unchanged copy."""
    base = _stamp_in_copy(tmp_path, None)
    assert base == _stamp_in_copy(tmp_path, None) == RS.screen_stamp()
    for name in ("danger_words.py", "chat_danger.py", "review_words.py"): assert name in RS.SCREEN_FILES
    stamps = {name: _stamp_in_copy(tmp_path, name) for name in RS.SCREEN_FILES}
    same = [n for n, s in stamps.items() if s == base]
    assert not same, same
    assert len(set(stamps.values())) == len(stamps)                                    # no two files give the same stamp


def test_every_file_of_the_list_exists_and_the_list_holds_what_the_screens_import():
    for name in RS.SCREEN_FILES: assert (PTB / name).is_file(), name
    imported = set(re.findall(r"^from \. import (\w+)", (PTB / "handoff_extra.py").read_text("utf-8"), re.M)) | set(re.findall(r"^from \. import (\w+)", (PTB / "chat_danger.py").read_text("utf-8"), re.M))
    for m in imported: assert f"{m}.py" in RS.SCREEN_FILES, m


# ================================================ MC-05 and MC-06: a file written by an older version ================================================

ROWS = lambda: [([{"who": "P2", "text": "ok"}], [{"who": "P1", "text": RI_CARRIER}, {"who": "P2", "text": "see you then"}], "Me")]
RI_CARRIER = [p for p in HF.POSITIVES if len(p) <= 24 and RI.is_handoff(p)][0]


def _fake_exports(n: int = 2) -> list[Path]:
    root = RS.exports_dir(); RS.private_dir(RS.data_dir()); RS.private_dir(root); out = []
    for i in range(n):
        d = root / f"2026102{i}-101010"; d.mkdir(mode=0o700)
        for name in RS.EXPORT_FILES: (d / name).write_text("x", "utf-8")
        out.append(d)
    return out


def test_a_failed_screening_is_not_tried_again_at_every_call(monkeypatch):
    """MC-05: a big file that cannot be written was screened again at every request (10 seconds each)."""
    old_file(ROWS()); calls = []
    real = RS.rescreen
    def failing(con): calls.append(1); raise sqlite3.OperationalError("attempt to write a readonly database")                 # the screening is done and the write fails: the file stays as it is
    monkeypatch.setattr(RS, "rescreen", failing); RS._FAILED.clear()
    for _ in range(4): assert len(RS.store.rows()) >= 1
    assert len(calls) == 1, "the file was screened again at every call"
    key = str(RS.db_path()); t, sig = RS._FAILED[key]
    RS._FAILED[key] = (t - RS.RETRY_AFTER - 1, sig); RS.store.rows(); assert len(calls) == 2, "it is tried again after a while"
    os.utime(RS.db_path(), (time.time() + 5, time.time() + 5)); RS.store.rows(); assert len(calls) == 3, "it is tried again when the file has changed"
    monkeypatch.setattr(RS, "rescreen", real); RS._FAILED[key] = (time.monotonic(), ("changed",)); RS.store.rows()
    assert key not in RS._FAILED
    con = sqlite3.connect(str(RS.db_path()), timeout=5)
    try: assert con.execute("SELECT value FROM meta WHERE key='screened'").fetchone()[0] == RS.screen_stamp()
    finally: con.close()


def test_a_screening_that_works_is_done_once(monkeypatch):
    old_file(ROWS()); calls = []; real = RS.rescreen
    monkeypatch.setattr(RS, "rescreen", lambda con: (calls.append(1), real(con))[1]); RS._FAILED.clear()
    for _ in range(3): RS.store.rows()
    assert len(calls) == 1


def test_teaching_files_made_before_are_taken_away_when_the_file_loses_lines_and_the_page_text_says_so():
    """MC-06: the screening of an older file cleaned the database and left the lines in exports/<time>/train.jsonl."""
    old_file(ROWS()); folders = _fake_exports(2); own = RS.exports_dir() / "mine.txt"; own.write_text("my own file", "utf-8")
    assert all(f.is_dir() for f in folders)
    rows = RS.store.rows()                                                                          # the first open screens the file; the held quote is taken out
    assert rows and not rows[0]["excerpts"] or all(q["text"] != RI_CARRIER for q in rows[0]["excerpts"])
    assert not any(f.exists() for f in folders), "the old teaching files are still there"
    assert own.read_text("utf-8") == "my own file"                                                  # what the person put there is never touched
    t = RS.storage_info()["text"]
    assert "2 folders" in t and "taken away" in t and "Make them again" in t and len(t) < 400, t
    assert RS.store.exports_removed() == 2
    RS.store.rows(); assert RS.store.exports_removed() == 2                                         # the note stays until new files are made


def test_the_first_status_call_already_carries_the_note(client):
    """The page asks for the status first: the file is opened (and screened again) before the text is made."""
    old_file(ROWS()); _fake_exports(2)
    j = client.get("/api/review/status").json()
    assert "2 folders" in j["storage_text"] and "taken away" in j["storage_text"] and j["count"] >= 1, j["storage_text"]
    assert "taken away" in client.get("/api/review/stats").json()["storage"]["text"]


def test_a_file_that_loses_no_line_keeps_its_teaching_files():
    seed(1); folders = _fake_exports(1)
    old_file([([{"who": "P2", "text": "ok"}], [{"who": "P1", "text": "see you at five"}], "Me")])
    RS.store.rows()
    assert folders[0].is_dir() and RS.store.exports_removed() == 0 and "taken away" not in RS.storage_info()["text"]


def test_the_note_goes_when_new_teaching_files_are_made():
    old_file(ROWS()); _fake_exports(1); RS.store.rows(); assert RS.store.exports_removed() == 1
    RS.store.forget_exports_removed(); assert RS.store.exports_removed() == 0 and "taken away" not in RS.storage_info()["text"]


# ================================================ MC-04: a review is screened once ================================================

def _rows(n: int = 40) -> list[dict]:
    out = []
    for i in range(n):
        out.append({"id": i + 1, "run_hash": hashlib.sha256(f"run{i // 2}".encode()).hexdigest()[:16], "item_type": "flag", "item_key": "k", "item_ref": f"k-{i}", "verdict": ["right", "partly", "wrong"][i % 3], "reasons": [], "engine_level": 2, "engine": {"key": "rules"},
                    "updated_at": "2026-10-30T10:00:00Z", "context_before": [{"who": "P2", "text": f"ok {i}"}], "excerpts": [{"who": "P1", "text": f"you always say that {i}"}, {"who": "P2", "text": "whatever"}]})
    return out


def test_a_review_is_screened_once_however_often_the_stats_and_an_export_ask(monkeypatch):
    rows = _rows(); real = RI.hold_lines; calls = []
    monkeypatch.setattr(RI, "hold_lines", lambda *a, **k: (calls.append(1), real(*a, **k))[1]); RX._FLAGS.clear()
    first = RX.teach_status(rows); n1 = len(calls)
    assert n1 == len(rows)
    RX.teach_status(rows); RX.split(rows); RX.build(rows) if len(rows) >= RX.MIN_REVIEWS else None; [RX.shown_lines(r) for r in rows]
    assert len(calls) == n1, "the reviews were screened again"
    assert first["have"] == len(rows)


def test_the_lines_that_repeat_in_a_call_are_screened_once(monkeypatch):
    rows = _rows(); real = RI.is_handoff; calls = []
    monkeypatch.setattr(RI, "is_handoff", lambda t: (calls.append(t), real(t))[1]); RX._FLAGS.clear()
    RX.teach_status(rows)
    assert calls.count("whatever") <= 3, calls.count("whatever")                              # one line of 40 reviews: the shared memo answers the other 39


def test_a_changed_screen_never_gets_an_old_answer(monkeypatch):
    rows = _rows(3); RX._FLAGS.clear(); RX.teach_status(rows)
    assert RX.teach_status(rows)["have"] == 3
    monkeypatch.setattr(RI, "hold_lines", lambda lines, **k: [True] * len(lines))               # a screen that holds everything
    assert RX.teach_status(rows)["have"] == 0, "the answer of the old screen was used"


def test_stats_and_export_give_the_same_examples_as_before_the_cache():
    rows = _rows(); RX._FLAGS.clear()
    a = [(r["id"], RX.example(r)) for r in rows]
    b = [(r["id"], RX.example(r, RX.new_share())) for r in rows]
    c = [(r["id"], RX.example(r)) for r in rows]                                                    # from the cache
    assert a == b == c and all(e is not None for _i, e in a)


# ================================================ MC-02: the words of the teaching files are true ================================================

DANGER_SENTENCE = "Felixa sets aside messages that use clear words about threats or self-harm. It works best in English, Polish and Spanish, and it can miss some."


def test_the_words_of_the_teaching_files_do_not_promise_that_names_and_contact_details_are_gone():
    assert "No names" not in RX.CONTAINS and "no names" not in RX.CONTAINS.lower() and "can miss" in RX.CONTAINS and "where it can see them" in RX.CONTAINS
    assert DANGER_SENTENCE in RX.CONTAINS                                                           # the danger sentence, letter for letter
    assert "Look at the quotes before you share a file." in RX.CONTAINS
    words = {w["term"]: w["text"] for w in RX.guide()["words"]}
    assert "taken out" not in words["Masked quote"] and "can miss one" in words["Masked quote"]
    assert "taken out" not in RX.guide_text() and "can miss one" in RX.guide_text()
    for sent in re.split(r"(?<=[.!?])\s+", RX.CONTAINS): assert len(sent.split()) <= 30, sent


def test_the_manifest_and_the_export_text_carry_the_true_words(client):
    rows = _rows(40)
    b = RX.build(rows, {"app": "t", "engine": "e", "cues": "c", "risk": "r"})
    assert b["manifest"]["contains"] == RX.CONTAINS and "No names" not in json.dumps(b["manifest"])


def test_the_evaluate_message_says_that_names_can_stay(client):
    r = client.post("/api/review/evaluate", json={"engine": {"key": "claude_cli", "model": "haiku"}})
    j = r.json()
    assert r.status_code == 400 and j["code"] == "consent_required" and "can miss one" in j["message"] and "short quotes" in j["message"] and "Anthropic" in j["message"], j
    r = client.post("/api/review/evaluate", json={"engine": {"key": "ollama", "model": "qwen2.5:7b"}}); j = r.json()
    assert r.status_code == 400 and j["code"] == "consent_required" and "can miss one" in j["message"] and "stay on this computer" in j["message"], j
