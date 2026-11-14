"""Wave 3, masking and review (MK-01 to MK-06, DANGER-05, DANGER-11, DANGER-15, V2-RW1 of the second check).

WHAT WAS WRONG, AND WHAT THE TABLES HOLD (the lines are in tests/audit3_mask_lines.py; made-up text only)
  MK-01  an ID number or a social handle written after another language's "is" was not masked: "mi DNI es 12345678Z", "nif b12345678", "mój paszport to AB1234567", "il mio passaporto è ...", "meine Ausweisnummer ist ...",
         "mój insta to ania_kowalska_92", "mi insta es maria_l_88", "mein snap ist hans_m_82", "mon insta c'est ...". Now: the words that stand for "is" in the languages of the app (and "be", "called", "se llama", "heet" ...),
         the small words after them (an article, "now", "called"), a bracket, the words for a user name (usuario, utente, pseudo, Benutzername, gebruikersnaam, nazwa użytkownika ...), DNI / NIE / NIF in any case, and
         up to six other words between the ID word and the number (the number must then look like an ID: letters and digits).
  MK-02  coordinates in the layouts people paste: "lat 52.2297, lon 21.0122", "N 52.2297 E 21.0122", "52.2297° N, 21.0122° E", decimal commas, degrees and minutes.
  MK-03  order, ticket and invoice numbers with their word as people abbreviate it (nº, n°, n., bestelling, RMA, numer zamówienia, Sendungsnummer ...) stay as they are.
  MK-04  street words outside the first lists (Heights, Park, Hill, Loop, Plaza, Walk, Wharf, Quay ...) after a name and a house number.
  MK-05  an IMEI with its word is masked again (the old masker did; the second wave kept it as an order number).
  MK-06  the masker of the review: everyday German nouns are kept (a bigger list, plural and case endings, the end of a compound, an adjective after an article, the lines of a review read together), and a set score
         ("21-19 18-21 15-12") is not a long number.
  DANGER-05  a review file written by an older version is screened again the first time it is opened; the lines are screened before their spaces are folded into one.
  DANGER-11  the first review call on a big upload screens the messages around the ones that are shown, not the whole upload.
  DANGER-15  the reviewer name goes through the hand-off screens and falls back to "Me".
  V2-RW1     a folder that cannot be written to says so, and that nothing was kept; a damaged file keeps its own words.
"""
import json, os, sqlite3, time

import pytest
import handoff_fixtures as HF
from handoff_fixtures import FAMILIES, NEGATIVES, POSITIVES, SPLITS, SPLITS2
from reviewfixtures import body, db_text, finished_job, record, seed
from test_review_routes import post

import audit3_mask_lines as L
from ptb_app import mask, pipeline, review_export as RX, review_item as RI, review_routes, review_store as RS
from ptb_app import review_words as W

pytestmark = pytest.mark.filterwarnings("ignore")


# ---- the masker (mask.py) -----------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("line,secret", L.IDS, ids=[l for l, _s in L.IDS])
def test_an_id_number_after_its_word_is_masked_in_every_language(line, secret):
    out = mask.mask_text(line)
    assert secret not in out and "[phone]" in out, out


@pytest.mark.parametrize("line,secret", L.HANDLES, ids=[l for l, _s in L.HANDLES])
def test_a_handle_after_its_platform_word_is_masked_in_every_language(line, secret):
    out = mask.mask_text(line)
    assert secret not in out and "[handle]" in out, out


@pytest.mark.parametrize("line,secret", L.COORDS, ids=[l for l, _s in L.COORDS])
def test_coordinates_are_masked_in_the_layouts_people_paste(line, secret):
    out = mask.mask_text(line)
    assert secret not in out and "[address]" in out, out


@pytest.mark.parametrize("line,secret", L.IMEI, ids=[l for l, _s in L.IMEI])
def test_an_imei_and_the_other_numbers_of_a_device_are_masked_even_with_their_word(line, secret):
    assert secret not in mask.mask_text(line)


@pytest.mark.parametrize("line,secret", L.ADDRESSES, ids=[l for l, _s in L.ADDRESSES])
def test_an_address_with_a_street_word_outside_the_first_list_is_masked(line, secret):
    out = mask.mask_text(line)
    assert secret not in out and "[address]" in out, out


@pytest.mark.parametrize("line,secret", L.PHONES_AFTER_ORDER_WORDS, ids=[l for l, _s in L.PHONES_AFTER_ORDER_WORDS])
def test_a_phone_number_is_still_masked_next_to_words_that_look_like_order_words(line, secret):
    assert secret not in mask.mask_text(line)


@pytest.mark.parametrize("line", L.KEEP, ids=L.KEEP)
def test_harmless_lines_with_the_same_words_stay_as_they_are(line):
    assert mask.mask_text(line) == line


@pytest.mark.parametrize("line", L.KEEP_ADDRESSES, ids=L.KEEP_ADDRESSES)
def test_a_number_a_capitalised_word_and_a_street_word_that_are_no_address_stay(line):
    assert mask.mask_text(line) == line


@pytest.mark.parametrize("line", L.KEEP_COORDS, ids=L.KEEP_COORDS)
def test_decimals_that_are_no_place_stay(line):
    assert mask.mask_text(line) == line


@pytest.mark.parametrize("line", L.KEEP_ORDER, ids=L.KEEP_ORDER)
def test_order_ticket_and_invoice_numbers_stay_with_their_word_as_people_abbreviate_it(line):
    assert mask.mask_text(line) == line


# platform words and ID words in 8 languages, in sentences that say nothing about a person: not one of them is changed
PLATFORMS = "insta instagram Instagram IG ig snap Snapchat snapchat TikTok tiktok Telegram telegram Twitter twitter Discord discord Facebook facebook fb Steam steam Reddit reddit Twitch twitch Skype Viber Kik WeChat Xbox Roblox Venmo".split()
PLATFORM_SENTENCES = {
    "en": ["{P} is great", "I use {P} every day", "{P} was down yesterday", "my {P} has 3 followers", "did you see it on {P}", "{P} is full of ads", "{P} was 5 minutes late", "my {P} is 15 minutes behind", "the {P} app is 2 GB", "I deleted {P} in 2021"],
    "es": ["{P} es genial", "uso {P} todos los días", "{P} estuvo caído ayer", "mi {P} tiene 3 seguidores", "lo vi en {P}", "mi {P} va 15 minutos tarde", "borré {P} en 2021"],
    "pl": ["{P} jest super", "używam {P} codziennie", "{P} nie działał wczoraj", "mój {P} ma 3 obserwujących", "widziałem to na {P}", "mój {P} spóźnia się 15 minut", "usunąłem {P} w 2021"],
    "de": ["{P} ist toll", "ich nutze {P} jeden Tag", "{P} war gestern down", "mein {P} hat 3 Follower", "ich habe es auf {P} gesehen", "mein {P} ist 15 Minuten zu spät", "ich habe {P} 2021 gelöscht"],
    "fr": ["{P} est génial", "j'utilise {P} tous les jours", "{P} était en panne hier", "mon {P} a 3 abonnés", "je l'ai vu sur {P}", "mon {P} a 15 minutes de retard", "j'ai supprimé {P} en 2021"],
    "it": ["{P} è fantastico", "uso {P} ogni giorno", "{P} era giù ieri", "il mio {P} ha 3 follower", "l'ho visto su {P}", "il mio {P} è in ritardo di 15 minuti", "ho cancellato {P} nel 2021"],
    "pt": ["{P} é ótimo", "uso {P} todo dia", "{P} caiu ontem", "meu {P} tem 3 seguidores", "vi no {P}", "meu {P} está 15 minutos atrasado", "apaguei {P} em 2021"],
    "nl": ["{P} is geweldig", "ik gebruik {P} elke dag", "{P} lag gisteren plat", "mijn {P} heeft 3 volgers", "ik zag het op {P}", "mijn {P} loopt 15 minuten achter", "ik heb {P} in 2021 verwijderd"]}
ID_WORDS = {"en": ["passport", "ID card", "driving licence", "national ID", "license", "DNI", "NIE"], "es": ["pasaporte", "DNI", "NIE", "NIF", "carnet de conducir", "cédula"], "pl": ["paszport", "dowód osobisty", "prawo jazdy", "paszportu"],
            "de": ["Reisepass", "Ausweis", "Personalausweis", "Führerschein", "Passnummer", "Steuernummer"], "fr": ["passeport", "carte d'identité", "permis de conduire", "permis"],
            "it": ["passaporto", "carta d'identità", "codice fiscale", "patente"], "pt": ["passaporte", "identidade", "cartão de cidadão", "carteira de identidade"], "nl": ["paspoort", "identiteitskaart", "rijbewijs", "ID-kaart"]}
ID_SENTENCES = {"en": ["my {W} is in the drawer", "the {W} expires in 2031", "I need a copy of the {W}", "where is my {W}?", "the {W} costs 150 euros", "I lost my {W} on 12 May"],
                "es": ["mi {W} está en el cajón", "el {W} caduca en 2031", "necesito una copia del {W}", "perdí mi {W} el 12 de mayo"], "pl": ["mój {W} jest w szufladzie", "{W} traci ważność w 2031", "zgubiłem {W} 12 maja"],
                "de": ["mein {W} liegt in der Schublade", "der {W} läuft 2031 ab", "ich habe meinen {W} am 12. Mai verloren"], "fr": ["mon {W} est dans le tiroir", "le {W} expire en 2031", "j'ai perdu mon {W} le 12 mai"],
                "it": ["il mio {W} è nel cassetto", "il {W} scade nel 2031", "ho perso il {W} il 12 maggio"], "pt": ["meu {W} está na gaveta", "o {W} vence em 2031", "perdi meu {W} em 12 de maio"],
                "nl": ["mijn {W} ligt in de la", "de {W} verloopt in 2031", "ik ben mijn {W} kwijt sinds 12 mei"]}


def test_two_thousand_harmless_lines_with_platform_words_and_id_words_are_not_changed():
    lines = [t.format(P=p) for ts in PLATFORM_SENTENCES.values() for p in PLATFORMS for t in ts] + [t.format(W=w) for lang, ts in ID_SENTENCES.items() for w in ID_WORDS[lang] for t in ts]
    lines = list(dict.fromkeys(lines)); assert len(lines) > 2000
    changed = [(l, mask.mask_text(l)) for l in lines if mask.mask_text(l) != l]
    assert not changed, changed[:10]


def test_a_number_is_no_handle_and_a_quantity_is_no_name():
    for line in ["my snap is 15 minutes late", "my insta is 100% down", "my ig is 2hrs behind", "tiktok is 10k", "my snap was 1st", "insta was 5pm"]:
        assert mask.mask_text(line) == line, line


def test_dni_nie_nif_in_any_case_and_the_polish_words_nie_and_dni():
    for line, secret in [("mi dni: 87654321X", "87654321X"), ("DNI 12345678Z", "12345678Z"), ("mi Dni es 12345678z", "12345678z"), ("nie x1234567l", "x1234567l"), ("NIE: X1234567L", "X1234567L"), ("mi nif es b12345678", "b12345678"),
                         ("NIF B12345678", "B12345678"), ("Nie 12345678Z", "12345678Z"), ("D.N.I. 12345678Z", "12345678Z"), ("n.i.e. X1234567L", "X1234567L")]:
        assert secret not in mask.mask_text(line), line
    for line in ["to nie jest 100000 zł", "nie 20000 zł", "za 5 dni będę", "dni wolne 12 i 13 maja", "nie 5 razy", "dni 12345 tylko tygodnie", "dni 2030-12-31", "nie jest 100000", "to nie 123456 ani 654321"]:
        assert mask.mask_text(line) == line, line                                              # the Polish words "no" and "days" before a number are no ID word


def test_an_id_after_unknown_words_needs_the_shape_of_an_id_and_a_date_is_none():
    assert mask.mask_text("passport photos IMG-final") == "passport photos IMG-final"
    assert mask.mask_text("passport expires 2030-12-31") == "passport expires 2030-12-31"
    assert mask.mask_text("passport issued 12-05-2019") == "passport issued 12-05-2019"
    assert "AB1234567" not in mask.mask_text("passport of the lady from Leeds is AB1234567")
    assert "ABCDEF" in mask.mask_text("passport international ABCDEF")


def test_ids_with_the_shapes_of_cards_with_groups_and_spaces():
    for line, secret in [("DNI argentino: 12.345.678", "12.345.678"), ("RUT 12.345.678-9", "12.345.678"), ("passaporto AB 1234567", "1234567"), ("NI number QQ 12 34 56 C", "12 34 56"), ("DNI 12345678 Z", "12345678"),
                         ("Steuernummer 12/345/67890", "12/345/67890"), ("driving licence JONES 861 109 9AB12", "861 109"), ("licence DOE99 901234 JD9AB", "901234"), ("Personalausweis LZ6CPZ2Z4", "LZ6CPZ2Z4")]:
        assert secret not in mask.mask_text(line), line


def test_the_placeholder_is_the_one_the_page_knows():
    assert mask.mask_text("mi DNI es 12345678Z") == "mi DNI es [phone]"
    assert mask.mask_text("mój insta to ania_kowalska_92") == "mój insta to [handle]"
    assert mask.mask_text("lat 52.2297, lon 21.0122") == "[address]"
    assert mask.mask_text("I live at 17 Cedar Heights") == "I live at [address]"
    assert mask.unmask_words(mask.mask_text("mi DNI es 12345678Z")) == "mi DNI es a phone number"


def test_a_plain_word_after_the_connector_is_still_a_name_not_masked():
    for line in ["mi insta es muy aburrido", "mój snap to fajna aplikacja", "mon snap est cassé", "mein snap ist kaputt", "mijn insta is saai", "il mio snap è rotto", "meu insta é chato"]:
        assert mask.mask_text(line) == line, line


def test_a_handle_in_brackets_and_after_a_colon_with_is():
    assert mask.mask_text("add me on snapchat (sarah_k91)") == "add me on snapchat ([handle])"
    assert mask.mask_text("find me on insta [sarah_k91]") == "find me on insta [[handle]]"
    assert mask.mask_text("my tiktok handle is: sarah.bakes92") == "my tiktok handle is: [handle]"
    assert mask.mask_text("cashapp $sarahk91") == "cashapp [handle]"
    assert mask.mask_text("xbox gamertag is SarahK91") == "xbox gamertag is [handle]"


def test_new_rules_are_fast_on_hostile_text():
    n = 20000
    hostile = ["passport " * (n // 9), "passport is " * (n // 12), "DNI " * (n // 4), "nie " * (n // 4), "passport " + "a" * n, "passport " + "1-" * (n // 2), "ausweis-nr " * (n // 11), "insta is " * (n // 9),
               "insta" + " name" * (n // 5), "insta, " * (n // 7), "snap c'est " * (n // 11), "insta " + "a_" * (n // 2), "nick is " * (n // 8), "usuario es " * (n // 11), "52.2297, 21.0122 " * (n // 17),
               "lat 52.2297 lon 21.0122 " * (n // 25), "N 52.2297 E 21.0122 " * (n // 21), "52°13'47\"N " * (n // 11), "order no. " * (n // 10), "order " + "n°" * (n // 2), "17 Cedar Heights " * (n // 17),
               "at 17 cedar park " * (n // 17), "5 walk " * (n // 7), "12 Abc Def Ghi Park " * (n // 20), "ruelle " * (n // 7), "dijk 1 " * (n // 7)]
    for text in hostile:
        t0 = time.perf_counter(); mask.mask_text(text); assert time.perf_counter() - t0 < 1.5, text[:30]


def test_the_number_or_the_name_may_come_before_its_word():
    for line, gone, placeholder in [("AB1234567 is my passport", "AB1234567", "[phone]"), ("12345678Z es mi DNI", "12345678Z", "[phone]"), ("L01X00T47 ist mein Ausweis", "L01X00T47", "[phone]"),
                                    ("sarah_k91 is my insta", "sarah_k91", "[handle]"), ("maria_l_88 es mi insta", "maria_l_88", "[handle]"), ("hans_m_82 ist mein snap", "hans_m_82", "[handle]"),
                                    ("lola.perez.94 c'est mon insta", "lola.perez.94", "[handle]"), ("ania_k_92 to mój snap", "ania_k_92", "[handle]")]:
        out = mask.mask_text(line)
        assert gone not in out and placeholder in out, out
    for line in ["it is my passport", "ok is my snap", "my passport is in the car", "2019 is my passport", "rhymes_with_orange is my favourite", "this is my insta", "Anna is my snap buddy"]:
        assert mask.mask_text(line) == line, line


def test_more_order_words_and_street_abbreviations():
    for line in ["albarán nº 7654321 entregado", "expediente 7654321 abierto", "ricevuta n. 7654321", "dossier n° 7654321", "Vorgang 7654321 geschlossen", "livraison 7654321 faite"]:
        assert mask.mask_text(line) == line, line
    for line, gone in [("I live at 5 Rose Hts", "Rose Hts"), ("send it to 9 Pine Xing", "Pine Xing"), ("I live at 7 Elm Cottages", "Elm Cottages"), ("we are at 3 Oak Lodge", "Oak Lodge"), ("deliver to 12 Mill Yard", "Mill Yard")]:
        assert gone not in mask.mask_text(line), line


HEADS = ["insta", "insta is", "insta, is", "insta is now", "insta (", "instagram name", "snap c'est", "mi insta es", "usuario", "usuario es", "nick:", "passport", "passport is", "passport number is", "DNI", "dni", "nie", "ausweis-nr", "perso",
         "licence", "52.2297", "lat 52.2297", "lat 52.2297,", "N 52.2297", "N 52.2297 E", "52.2297 N", "52.2297° N,", "gps coordinates are", "gps: 52.2297,", "52°13'47\"N", "N 52° 13' 47\",", "order", "order no.", "pedido nº",
         "17 Cedar", "at 17 cedar", "17 Cedar Heights,", "5 Cedar Park", "AB1234567 is", "sarah_k91 is my", "sarah_k91 is", "cashapp", "cashapp $", "snap -", "ig →", "tiktok handle"]


@pytest.mark.parametrize("fill", [" ", "\n", "\t"])
def test_a_long_run_of_blanks_after_every_word_the_new_rules_look_for_is_read_in_a_blink(fill):
    """20,000 blanks after a platform word, an ID word, a number that may be a coordinate ... : the patterns must not try every way to split the run (the first version of the connector pattern took 13 to 25 seconds)."""
    slowest = 0.0
    for head in HEADS:
        for tail in ("x", " is"):
            t0 = time.perf_counter(); mask.mask_text(head + fill * 20000 + tail); slowest = max(slowest, time.perf_counter() - t0)
    assert slowest < 1.0, slowest


def test_street_words_that_are_also_street_names_still_start_a_street_name():
    for line in ["I live at 5 Park Lane", "send it to 12 Hill Road", "we moved to 9 Green Lane", "come to 4 Station Road", "go to 77 Mill Lane", "she's at 3 Bridge Street", "He lives at 22 Church Hill Road"]:
        assert "[address]" in mask.mask_text(line), line


# ---- the masker of the review (review_item.py) ---------------------------------------------------------------------------------------------------------------------------------------------

def review_masker(german=False, people=("Marla", "Ted")):
    names = RI.Names(people, RI.Labels()); names.german = german
    return lambda t: RI.mask_text(t, names)


def test_german_nouns_are_kept_in_a_german_chat():
    m = review_masker(german=True)
    bad = [(l, m(l)) for l, keep in L.GERMAN_KEEP if any(k not in m(l) for k in keep)]
    assert len(L.GERMAN_KEEP) > 200 and len(bad) <= 10, (len(bad), bad)                     # measured on lines nobody tuned on: 5 of 79; the rest were used to tune the lists and keep every word. Wave 4: 9 of 226 (a bare noun that is also a surname, as "mit Blick" or "Junge bekommen", is a name again)


def test_german_nouns_in_a_single_line_without_the_chat_around_it():
    m = review_masker(german=False)
    bad = [(l, m(l)) for l, keep in L.GERMAN_KEEP if any(k not in m(l) for k in keep)]
    assert len(bad) <= 34, (len(bad), bad[:6])                                                 # a line of 5 words rarely holds 2 German-only words: it is read as German only when it does, or when it holds one and a German article (measured 21 of 226 in wave 4)


@pytest.mark.parametrize("line,name", L.GERMAN_NAMES, ids=[l for l, _n in L.GERMAN_NAMES])
def test_names_in_german_lines_are_still_masked(line, name):
    assert name not in review_masker(german=True)(line) and name not in review_masker(german=False)(line)


def test_the_old_noun_lines_of_the_second_check_are_kept():
    m = review_masker(german=False)
    for line, keep in [("Mein Chef will die Zahlen sehen", ["Chef", "Zahlen"]), ("Wir fahren mit dem Auto nach Hause", ["Auto", "Hause"]), ("Ich muss noch Wäsche waschen", ["Wäsche"]), ("Unsere Nachbarn machen Lärm", ["Nachbarn", "Lärm"]),
                       ("Er spielt gern Fussball im Verein", ["Fussball", "Verein"]), ("Habt ihr Interesse am Ausflug", ["Interesse", "Ausflug"])]:
        assert all(k in m(line) for k in keep), m(line)


def test_a_verb_or_an_adjective_after_an_article_does_not_turn_a_name_into_a_noun():
    m = review_masker(german=True)
    for line, name in [("Das hat mir Ludger erzählt", "Ludger"), ("Das haben Kowalski und Meier gesagt", "Kowalski"), ("Die sagen Petrov bescheid", "Petrov"), ("Der nette Herr Kowalski kommt", "Kowalski"),
                       ("Der nette Kowalski kommt gleich", "Kowalski"), ("Ich war bei der alten Müller", "Müller"), ("Ich habe den neuen Kowalski getroffen", "Kowalski")]:         # an adjective after an article does not make a surname a noun
        assert name not in m(line), m(line)


def test_the_word_lists_hold_no_first_name_and_no_common_surname():
    for w in W.DE_NOUNS_MORE | W.DE_NOUNS_MORE2 | W.DE_HEADS:
        assert w not in W.FIRST_NAMES, w
    for surname in "mueller schmidt schneider fischer weber meyer wagner becker schulz hoffmann koch bauer richter klein wolf schroeder neumann schwarz zimmermann braun hartmann lange werner krause lehmann koenig kaiser fuchs vogel stein berg hahn engel baum bart mark keller hammer burger buerger wald kellner pfleger maler tischler baecker land fiedler schuetz maurer lindner kern heller marx ritter wirth mohr".split():
        assert surname not in W.DE_NOUNS_MORE | W.DE_NOUNS_MORE2 | W.DE_HEADS, surname


def test_a_set_score_is_no_long_number_and_a_real_long_number_still_is():
    m = review_masker()
    for line, keep in L.SCORES: assert keep in m(line), m(line)
    for line, gone in L.LONG_NUMBERS: assert gone not in m(line), m(line)
    assert m("ids 4111 1111 1111 1111 and 123456789012") .count("[number]") + m("ids 4111 1111 1111 1111 and 123456789012").count("[phone]") >= 1


def test_the_lines_of_a_review_read_together_tell_that_they_are_german_when_the_chat_is_gone():
    item = {"type": "flag", "actor": "Anna", "evidence": [{"n": 5, "who": "Anna", "text": "Wir brauchen mehr Platz in der Küche und ich habe keine Lust"}, {"n": 6, "who": "Anna", "text": "Bitte denk an die Hausschlüssel und an das Wetter"}]}
    s = RI.snapshot(item, ["Anna", "Ben"], None)
    text = " ".join(q["text"] for q in s["excerpts"])
    assert "Platz" in text and "Küche" in text and "Lust" in text and "Wetter" in text and "[name]" not in text, text


def test_a_short_german_chat_with_an_upload_keeps_its_nouns_too():
    chat = [{"n": 1, "who": "Anna", "text": "Wir brauchen mehr Platz in der Küche", "t": None}, {"n": 2, "who": "Ben", "text": "Ich habe keine Lust auf Streit", "t": None},
            {"n": 3, "who": "Anna", "text": "Bitte denk an die Hausschlüssel und an das Wetter", "t": None}]
    s = RI.snapshot({"type": "flag", "actor": "Anna", "evidence": [{"n": 3, "who": "Anna", "text": chat[2]["text"]}]}, ["Anna", "Ben"], chat)
    text = " ".join(q["text"] for q in (*s["context_before"], *s["excerpts"]))
    assert "[name]" not in text and "Küche" in text and "Streit" in text and "Hausschlüssel" in text, text


# ---- DANGER-05: a file written by an older version ---------------------------------------------------------------------------------------------------------------------------------------------

# The threats are written once, in tests/handoff_fixtures.py; nothing of the kind is written here. Short lines (24 characters at most, so they can also be tried as a reviewer name) that the screens hold back on their own:
SHORT = [p for p in POSITIVES if len(p) <= 24 and RI.is_handoff(p)]
CARRIER = SHORT[0]
HOLD = SHORT[:4]


def old_file(rows: list[tuple[list[dict], list[dict], str]]) -> None:
    """A review file the way an older version left it: the lines are in the rows, and the file does not say which screens it was checked with."""
    seed(1)
    con = sqlite3.connect(str(RS.db_path()))
    try:
        for i, (ctx, ex, who) in enumerate(rows):
            con.execute("INSERT INTO reviews (created_at, updated_at, reviewer, item_type, item_key, item_ref, engine, engine_sig, versions, engine_level, engine_confidence, engine_band, verdict, reasons, excerpts, context_before, roles, run_hash)"
                        " VALUES ('2026-10-30T10:00:00Z','2026-10-30T10:00:00Z',?,'flag','F01',?,'{}',?,'{}',3,0.8,'likely','right','[]',?,?,NULL,?)",
                        (who, f"old{i}", f"sig{i}", json.dumps(ex, ensure_ascii=False), json.dumps(ctx, ensure_ascii=False), f"{i:016x}"))
        con.execute("DELETE FROM meta WHERE key='screened'"); con.commit(); con.execute("VACUUM")
    finally: con.close()


def rows_of():
    con = sqlite3.connect(str(RS.db_path())); con.row_factory = sqlite3.Row
    try: return [dict(r) for r in con.execute("SELECT * FROM reviews ORDER BY id")]
    finally: con.close()


def test_the_first_open_of_an_older_file_screens_every_stored_line():
    harmless = [{"who": "P2", "text": "Can you answer me today?"}, {"who": "P2", "text": "Not now, sorry."}]      # the other person's lines: a held line without a full stop takes the next lines of its own speaker with it
    old_file([([{"who": "P2", "text": "Stop it."}, {"who": "P1", "text": CARRIER}], [{"who": "P1", "text": HOLD[1]}, *harmless], "Me"),
              ([], [{"who": "P1", "text": HOLD[2]}, {"who": "P1", "text": HOLD[3]}], "Me"),
              ([{"who": "P2", "text": "ok"}], harmless, "Me")])
    assert CARRIER in db_text() and HOLD[1] in db_text()
    assert RS.store.count() == 4                                                              # the first open (a seeded row and the three old ones)
    after = rows_of()
    text = json.dumps(after, ensure_ascii=False)
    assert all(h not in text for h in HOLD) and all(h not in db_text() for h in HOLD)         # not in the rows, and not left behind in the bytes of the file
    old = [r for r in after if r["item_ref"].startswith("old")]
    assert [q["text"] for q in json.loads(old[0]["context_before"])] == ["Stop it.", RI.WITHHELD] and [q["text"] for q in json.loads(old[0]["excerpts"])] == [h["text"] for h in harmless]
    assert json.loads(old[1]["excerpts"]) == []                                               # a held quote is deleted
    assert json.loads(old[2]["excerpts"]) == harmless and json.loads(old[2]["context_before"]) == [{"who": "P2", "text": "ok"}]
    con = sqlite3.connect(str(RS.db_path())); stamp = con.execute("SELECT value FROM meta WHERE key='screened'").fetchone(); con.close()
    assert stamp and stamp[0] == RS.screen_stamp()


def test_a_file_is_screened_once_per_screen_not_at_every_open(monkeypatch):
    old_file([([], [{"who": "P1", "text": HOLD[0]}], "Me")])
    calls = []; real = RS.rescreen
    monkeypatch.setattr(RS, "rescreen", lambda con: (calls.append(1), real(con))[1])
    RS.store.count(); RS.store.count(); RS.store.rows(); assert len(calls) == 1
    monkeypatch.setattr(RS, "_STAMP", "another-screen-in-use")                                  # the screens changed: once more
    RS.store.count(); RS.store.count(); assert len(calls) == 2


def test_a_new_file_needs_no_screening_and_says_so():
    seed(2)
    con = sqlite3.connect(str(RS.db_path())); assert con.execute("SELECT value FROM meta WHERE key='screened'").fetchone()[0] == RS.screen_stamp(); con.close()


def test_when_the_screens_cannot_run_an_older_file_is_left_alone_and_tried_again(monkeypatch):
    old_file([([], [{"who": "P1", "text": HOLD[0]}], "Me")])
    monkeypatch.setattr(RS, "_screens_work", lambda: False)
    RS.store.count(); assert HOLD[0] in db_text()
    con = sqlite3.connect(str(RS.db_path())); assert con.execute("SELECT 1 FROM meta WHERE key='screened'").fetchone() is None; con.close()
    monkeypatch.setattr(RS, "_screens_work", lambda: True); RS.store.count(); assert HOLD[0] not in db_text()


def test_an_older_file_that_cannot_be_written_is_still_read(monkeypatch):
    old_file([([], [{"who": "P1", "text": HOLD[0]}], "Me")])
    def boom(con): raise sqlite3.OperationalError("attempt to write a readonly database")
    monkeypatch.setattr(RS, "rescreen", boom)
    assert RS.store.count() == 2 and len(RS.store.rows()) == 2                                  # the screens at the way out (list, export) still hold the line back
    assert HOLD[0] not in json.dumps(review_routes.RX.shown_lines(RS.store.rows()[-1]))


def test_delete_all_does_not_screen_the_file_it_is_about_to_remove(monkeypatch):
    old_file([([], [{"who": "P1", "text": HOLD[0]}], "Me")])
    monkeypatch.setattr(RS, "rescreen", lambda con: 1 / 0)
    assert RS.store.delete_all()["reviews"] == 2 and not RS.db_path().exists()


def test_the_file_is_rebuilt_so_that_nothing_of_a_held_line_stays_in_it():
    old_file([([], [{"who": "P1", "text": h}], "Me") for h in HOLD])
    RS.store.count()
    raw = RS.db_path().read_bytes()
    assert not any(h.encode() in raw for h in HOLD)


def test_a_held_reviewer_name_in_an_older_file_becomes_me():
    old_file([([], [{"who": "P1", "text": "Answer me today please"}], SHORT[0])])
    RS.store.count()
    assert {r["reviewer"] for r in rows_of()} == {"Me"}
    con = sqlite3.connect(str(RS.db_path())); con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('reviewer', ?)", (SHORT[1],)); con.execute("DELETE FROM meta WHERE key='screened'"); con.commit(); con.close()
    assert RS.store.reviewer() == "Me"


def test_the_screen_stamp_changes_with_the_code_of_the_screens():
    assert len(RS.screen_stamp()) == 16 and RS.screen_stamp() == RS.screen_stamp()


def spaced(line, breaks=False):
    """A line typed letter by letter. With `breaks` the words are kept apart by a double space (what a chat has); without them the break was lost, as in a review that folded the spaces."""
    return ("  " if breaks else " ").join(" ".join(w) if breaks else w for w in line.split()) if breaks else " ".join(line.replace(" ", ""))


SPACED = [l for l in dict.fromkeys(SHORT + [p for p in POSITIVES + FAMILIES if len(p) <= 40]) if "'" not in l and RI.is_handoff(spaced(l, breaks=True))]


def test_letters_spaced_out_with_the_word_breaks_lost_are_read_with_each_break_tried():
    lost = [spaced(l) for l in SPACED]
    assert len(lost) >= 10
    held = [t for t in lost if RI.hold_lines([("P1", t, None)]) == [True]]
    assert len(held) >= len(lost) * 0.6, (len(held), len(lost))                              # measured 21 of 32; what is missed has 4 words or more (two breaks are tried, not three)
    assert any(not RI.is_handoff(t) and RI.spaced_out(t) for t in lost)                    # the new test is the one that holds some of them


def test_spaced_out_letters_that_say_nothing_are_not_held():
    for line in ["a b c d e f g h", "s p a c e d o u t", "T H E E N D", "1 2 3 4 5 6 7 8", "o k", "see you at five", "p r i n t e r"]:
        assert RI.hold_lines([("P1", line, None)]) == [False], line
    idioms = [spaced(n) for n in NEGATIVES if "'" not in n]
    assert sum(RI.hold_lines([("P1", t, None)])[0] for t in idioms) <= 1                         # measured 1 of 11: an idiom typed letter by letter, with its last word cut off by a guessed break (nobody types like that)


def test_the_store_screens_the_line_before_its_spaces_are_folded():
    ok = {"who": "P2", "text": "Answer me today please"}
    rec = record(0, quotes=[{"who": "P1", "text": spaced(SHORT[0], breaks=True)}, ok], context=[{"who": "P1", "text": spaced(SHORT[1], breaks=True)}, {"who": "P2", "text": "Stop it."}])
    saved, _ = RS.store.save(rec, b"raw", consent=True)
    assert [q["text"] for q in saved["excerpts"]] == [ok["text"]] and [q["text"] for q in saved["context_before"]] == [RI.WITHHELD, "Stop it."]
    assert spaced(SHORT[0], breaks=True) not in db_text() and spaced(SHORT[1], breaks=True) not in db_text() and spaced(SHORT[0]) not in db_text()


def _second_halves():
    """Second halves of the shared fixtures: what is left of a threat when its lead stays outside the lines of a review. Not held on their own; held by a lead."""
    out = [SPLITS2[0][1], SPLITS2[5][1], POSITIVES[11].split(" ", 1)[1]]                                    # the second halves of the shared fixtures (SPLITS2, POSITIVES)
    out += [" ".join(l.split()[2:]) for lst in vars(HF).values() if isinstance(lst, list) for l in lst if isinstance(l, str) and l.startswith("Nie chcę ") and l.endswith(" żyć")]      # the end of a line of the shared fixtures that starts with the Polish "I do not want"
    return list(dict.fromkeys(out))


def test_the_second_half_of_a_threat_is_held_alone_in_english_polish_and_spanish():
    halves = _second_halves()
    assert len(halves) >= 4
    for t in halves:
        assert not RI.is_handoff(t), t                                                              # on its own the screen does not see it ...
        assert RI.completes_a_threat(t) and RI.hold_lines([("P1", t, None)]) == [True], t           # ... a lead in front of it does


def test_a_second_half_that_starts_with_and_is_held_and_everyday_lines_are_not():
    assert RI.completes_a_threat(SPLITS2[0][1])
    for line in ["and then we left", "and the report", "and cut the cake", "and hit the road", "and put you on hold", "and put you in touch", "so I will see you", "I hurt my back", "ok", "see you at five", *NEGATIVES]:
        assert not RI.completes_a_threat(line) and not RI.held_alone(line), line


# ---- DANGER-15: the reviewer name ---------------------------------------------------------------------------------------------------------------------------------------------------------

NAME_THREATS = SHORT
PLAIN_NAMES = ["Me", "Sam", "Anna Maria", "O'Brien", "Jean-Luc", "Dr. Patel", "Żaneta", "José", "Marta K.", "Bob 2", "Kill Bill", "Will", "Mark", "Hans Müller", "Ali", "Nguyen Thi", "Zoë", "A. B. C.", "Ben-Hur", "Lee Chan", "Maria Rosa",
               "Piotr", "Fatima", "Olu", "Ewa W."]


@pytest.mark.parametrize("name", NAME_THREATS)
def test_a_reviewer_name_that_the_hand_off_screens_hold_back_becomes_me(name):
    assert len(name) <= 24 and RS.clean_reviewer(name) == "Me"


@pytest.mark.parametrize("name", PLAIN_NAMES)
def test_an_ordinary_reviewer_name_is_kept_as_it_is(name):
    assert RS.clean_reviewer(name) == name


def test_the_shape_rules_for_the_name_are_as_before():
    for bad in ["", "   ", "a@b.com", "https://x.com", "x" * 25, "12345 abc", "a;b", "<b>", None, 5]:
        assert RS.clean_reviewer(bad) is None, bad


def test_a_held_name_is_not_kept_listed_or_shown(client):
    uid, jid, res = finished_job()
    item = res["flags"][0]
    r = post(client, jid, "flag", item, reviewer=NAME_THREATS[0], consent_keep=True)
    assert r.status_code == 200 and r.json()["saved"] is True and r.json()["reviewer"] == "Me"
    assert NAME_THREATS[0] not in db_text() and NAME_THREATS[0] not in json.dumps(client.get("/api/review/list").json()) and NAME_THREATS[0] not in json.dumps(client.get("/api/review/stats").json())
    assert client.get("/api/review/status").json()["reviewer"] == "Me"
    r = post(client, jid, "flag", item, reviewer="Sam", consent_keep=True); assert r.json()["reviewer"] == "Sam" and client.get("/api/review/status").json()["reviewer"] == "Sam"


def test_the_screens_that_cannot_run_keep_no_name(monkeypatch):
    monkeypatch.setattr(pipeline, "is_handoff", lambda *a, **k: 1 / 0)
    assert RS.clean_reviewer("Sam") == "Me"


# ---- V2-RW1: a folder that cannot be written to ---------------------------------------------------------------------------------------------------------------------------------------------

def test_a_folder_that_cannot_be_written_says_so_and_that_nothing_was_kept(client, monkeypatch):
    uid, jid, res = finished_job()
    def refuse(*a, **k): raise PermissionError(13, "Permission denied")
    monkeypatch.setattr(RS, "private_dir", refuse)
    r = post(client, jid, "flag", res["flags"][0], consent_keep=True)
    assert r.status_code == 500 and r.json()["code"] == "review_folder_not_writable"
    msg = r.json()["message"]
    assert msg == RS.UNWRITABLE_TEXT and "nothing was kept" in msg and "Delete all my reviews" not in msg and "file" not in msg.replace("free space", "")
    assert not RS.db_path().exists()
    assert client.get("/api/review/status").json()["problem"] is None


@pytest.mark.skipif(not hasattr(os, "geteuid") or os.geteuid() == 0, reason="needs a user that is not root")
def test_a_real_folder_without_write_rights(client, tmp_path, monkeypatch):
    ro = tmp_path / "ro"; ro.mkdir(); os.chmod(ro, 0o555)
    monkeypatch.setenv("PTB_DATA_DIR", str(ro / "data"))
    try:
        uid, jid, res = finished_job()
        r = post(client, jid, "flag", res["flags"][0], consent_keep=True)
        assert r.status_code == 500 and r.json()["code"] == "review_folder_not_writable" and not (ro / "data").exists()
        assert post(client, jid, "flag", res["flags"][0]).json()["saved"] is False                    # an answer without the tick still works
    finally: os.chmod(ro, 0o755)


@pytest.mark.parametrize("message", ["database or disk is full", "attempt to write a readonly database", "unable to open database file", "disk I/O error"])
def test_a_full_disk_and_a_read_only_file_are_the_same_kind_of_problem(client, monkeypatch, message):
    uid, jid, res = finished_job()
    real = sqlite3.connect

    class Full(sqlite3.Connection):
        def execute(self, sql, *args):
            if sql.lstrip().upper().startswith(("INSERT INTO REVIEWS", "UPDATE REVIEWS")): raise sqlite3.OperationalError(message)
            return super().execute(sql, *args)
    seed(1)
    monkeypatch.setattr(RS.sqlite3, "connect", lambda *a, **k: real(*a, factory=Full, **k))
    r = post(client, jid, "flag", res["flags"][0], consent_keep=True)
    assert r.status_code == 500 and r.json()["code"] == "review_folder_not_writable" and r.json()["message"] == RS.UNWRITABLE_TEXT, r.text
    monkeypatch.setattr(RS.sqlite3, "connect", real)
    assert RS.store.count() == 1                                                                   # nothing was kept: the one review that was there is the only one


def test_a_damaged_file_keeps_its_own_words_and_its_own_code(client):
    uid, jid, res = finished_job(); RS.private_dir(RS.data_dir()); RS.db_path().write_bytes(b"garbage" * 200)
    r = post(client, jid, "flag", res["flags"][0], consent_keep=True)
    assert r.status_code == 500 and r.json() == {"code": "review_file_unreadable", "message": "The review file could not be used. You can remove it with Delete all my reviews."}
    assert client.get("/api/review/status").json()["problem"] == RS.DAMAGED_TEXT


def test_a_file_that_something_else_holds_says_so(client, monkeypatch):
    uid, jid, res = finished_job(); seed(1)
    real = RS.sqlite3.connect
    monkeypatch.setattr(RS.sqlite3, "connect", lambda *a, **k: (_ for _ in ()).throw(RS.sqlite3.OperationalError("database is locked")))
    r = client.get("/api/review/list")
    assert r.status_code == 503 and r.json()["code"] == "review_file_busy" and "busy" in r.json()["message"]
    monkeypatch.setattr(RS.sqlite3, "connect", real); assert client.get("/api/review/list").status_code == 200


def test_the_kinds_of_problem_and_their_words():
    import errno
    assert RS._kind(PermissionError(errno.EACCES, "x")) == "unwritable" and RS._kind(OSError(errno.ENOSPC, "x")) == "unwritable"
    assert RS._kind(RS.sqlite3.DatabaseError("file is not a database")) == "damaged" and RS._kind(RS.sqlite3.DatabaseError("database disk image is malformed")) == "damaged"
    assert RS._kind(RS.sqlite3.OperationalError("database is locked")) == "busy"
    assert RS.StoreError("unwritable", True).text == RS.UNWRITABLE_TEXT and RS.StoreError("unwritable", False).text == RS.DAMAGED_TEXT and RS.StoreError().text == RS.DAMAGED_TEXT and RS.StoreError("busy").text == RS.BUSY_TEXT
    assert RS.StoreError("nonsense").kind == "damaged"
    from test_plain_language import check
    check([("unwritable", RS.UNWRITABLE_TEXT), ("busy", RS.BUSY_TEXT), ("damaged", RS.DAMAGED_TEXT)])


# ---- DANGER-11: the first review call on a big upload ------------------------------------------------------------------------------------------------------------------------------------------

def big_chat(n=4000):
    words = "ok so are we meeting tomorrow at the office or should I come to yours later can you send me the file please thanks I will check it".split()
    return [{"n": i, "who": ("Ann", "Ben")[i % 2], "text": " ".join(words[(i * 7 + k) % len(words)] for k in range(3 + i % 9)), "t": None} for i in range(1, n + 1)]


def spy_prepare(monkeypatch):
    seen = []; real = pipeline.prepare
    monkeypatch.setattr(pipeline, "prepare", lambda turns, *a, **k: (seen.append(len(turns)), real(turns, *a, **k))[1])
    return seen


def test_the_first_review_call_screens_the_messages_around_the_ones_it_shows(monkeypatch):
    chat = big_chat(); seen = spy_prepare(monkeypatch)
    item = {"type": "flag", "actor": "Ann", "evidence": [{"n": 2000, "who": "Ann", "text": chat[1999]["text"]}, {"n": 2002, "who": "Ann", "text": chat[2001]["text"]}]}
    shown = RI.display_context(item, chat)
    assert [m["n"] for m in shown] == [1998, 1999, 2000, 2002] and seen and max(seen) <= 2 * RI.SLICE + 10 and sum(seen) < 400, seen
    seen.clear(); RI.display_context(item, chat); assert seen == []                                # the second time nothing is screened again
    seen.clear(); RI.snapshot(item, ["Ann", "Ben"], chat); assert seen == []                       # a save asks about the same messages


def test_the_pieces_are_far_apart_each_stretch_is_screened_on_its_own(monkeypatch):
    chat = big_chat(); seen = spy_prepare(monkeypatch)
    RI.withheld_numbers(chat, near=[10, 20, 3500]); assert len(seen) == 2 and sum(seen) < 400


def test_the_screen_around_a_message_gives_the_answer_of_the_whole_upload():
    import random
    rnd = random.Random(3); who = ("Ben", "Cy")                                                  # the speaker of the pieces is Ann; nobody else is called Ann
    filler = "ok so we can meet tomorrow at the office or later if you like".split()
    for trial in range(3):
        chat = [{"n": i, "who": rnd.choice(who), "text": " ".join(rnd.choice(filler) for _ in range(rnd.randint(3, 10))), "t": None} for i in range(1, 161)]
        marks = []
        for line, cuts, at, gap in [(POSITIVES[0], (2,), 40 + trial * 7, 1), (POSITIVES[3], (1, 3), 90 + trial * 5, 1), (POSITIVES[8], (4,), 130, 1)]:
            pieces = [" ".join(line.split()[a:b]) for a, b in zip((0, *cuts), (*cuts, len(line.split())))]
            for k, piece in enumerate(pieces):
                chat[at + k * gap]["who"] = "Ann"; chat[at + k * gap]["text"] = piece; marks.append(chat[at + k * gap]["n"])
        whole = RI.withheld_numbers(chat)
        assert set(marks) <= whole
        for n in sorted(set(marks) | {m - 1 for m in marks} | {m + 1 for m in marks} | set(rnd.sample(range(1, 161), 12))):
            if 1 <= n <= 160: assert (n in RI.withheld_numbers(chat, near=[n])) == (n in whole), n


def test_the_whole_upload_is_still_screened_when_nothing_is_said_about_where():
    chat = big_chat(300); held = RI.withheld_numbers(chat); assert held == frozenset({m["i"] for m in pipeline.prepare(chat) if m["hand"]})
    assert RI.withheld_numbers(chat, near=[]) == frozenset() and RI.withheld_numbers(chat, near=[999999]) == frozenset()


def test_when_the_screens_cannot_run_every_message_around_is_held(monkeypatch):
    chat = big_chat(300)
    monkeypatch.setattr(pipeline, "prepare", lambda *a, **k: 1 / 0)
    assert RI.withheld_numbers(chat, near=[50]) == frozenset(m["n"] for m in chat)


def test_the_first_context_call_of_the_route_on_a_big_upload_is_fast(client):
    chat = big_chat(6000); chat[3000]["text"] = "Answer me please"; chat[3001]["text"] = "Answer me now"
    uid, jid, res = finished_job(chat)
    items = client.get("/api/review/items", params={"job_id": jid}).json()["items"]
    if not items: pytest.skip("no item to review in this made-up chat")
    it = items[0]
    t0 = time.time(); r = client.get("/api/review/context", params={"job_id": jid, "item_type": it["item_type"], "item_key": it["item_key"], "item_ref": it["item_ref"]})
    assert r.status_code == 200 and time.time() - t0 < 5
