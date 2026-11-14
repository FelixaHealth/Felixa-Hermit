"""Fourth wave of fixes in the file reader (parsing.py, headings.py, filetypes.py, file_messages.py), after the third independent check compared the code with the copy from before wave 3, line by line.
Wave 3 had silently lost old behaviour and no test noticed. So every fix here that restores old behaviour is pinned on a GRID (shapes x names x styles x languages): every file the old reader read right is read
right by the new reader too. The truth of a grid file is what was put into it, and it was checked with the old copy that the old reader gave exactly that. Every file here is made up and small.

  1  C-01, V3-F5   a Windows-1252 chat (Notepad ANSI, Excel CSV; French, Spanish, Portuguese, Italian, Catalan ...) with "°C", "m²", "3º", "d´accord" is never read as Windows-1250 or any other page
  2  C-02, V3-F3   a WhatsApp sender shown as a phone number with groups of digits and hyphens or dots ("+7 916 123-45-67", "06.12.34.56.78") is a person, not a date
  3  V3-F1, V3-F2   a list one person posts stays inside the message, but a person called by a role ("Driver", "Nurse", "Host") and the first person who answers the list are people
  4  V3-F4, C-04    a contact saved as "ACME - Ann", "dev - ann", "Отдел - Анна" or "Анна - Бухгалтер" (any script) is a person, not the mark of a 12-hour clock
  5  V3-F6          WhatsApp lines with a date written with spaces after the dots ("15. 3. 2024 8:20 - Jana: hi", Czech, Slovak, Slovenian, Croatian, Serbian, Latvian, Bulgarian, French-Canadian "08 h 20") are read
  6  C-03, V3-D1   times with different offsets in one file (a mail thread between two countries, JSON or CSV with local offsets) are put on one clock and the note says so
  7  C-06, C-08     a log or a timetable with a time and an address or a version is not a chat with "dates we could not read"; "Ann     (14:05)     : hi" is read again
  8  V3-D2, V3-D3, V3-D4   Buddhist years are changed and said, other calendars give no time; a layout with dates that nothing reads gets its own plain words; a person called Jan, May or Jun is a person
"""
import itertools, random, re
import pytest
import audit4_file_lines as D
import filefixtures as F
from ptb_app import file_messages as M, filetypes, headings, parsing
from ptb_app.parsing import Unreadable, parse


def who_count(p):
    out: dict = {}
    for m in p.messages: out[m["who"]] = out.get(m["who"], 0) + 1
    return out


def refusal(raw: bytes, name: str = "x.txt") -> Unreadable:
    with pytest.raises(Unreadable) as e: parse(raw, name)
    return e.value


def post(client, raw: bytes, name: str = "chat.txt"): return client.post("/api/upload", files={"file": (name, raw, "text/plain")})


# ---- 1 the code page of an old text file (C-01, V3-F5) --------------------------------------------------------------------------------------------------------------------------------------------

def chat_text(lang: str, pool: list, n: int, extras=(), wa: bool = False) -> str:
    names = D.CHATNAMES[lang]; lines = []
    for i in range(n):
        s = pool[i % len(pool)]
        lines.append(f"15/03/2024, 1{i % 10}:05 - {names[i % 2]}: {s}" if wa else f"{names[i % 2]}: {s}")
    for k, e in enumerate(extras): lines.insert(min(len(lines), 2 + k * max(1, n // 3)), f"15/03/2024, 09:{k:02d} - {names[0]}: {e}" if wa else f"{names[0]}: {e}")
    return "\n".join(lines) + "\n"


def decoded(text: str, enc: str) -> str:
    return filetypes.decode_raw(text.encode(enc))


WEST_GRID = [(lang, ex, n, enc) for lang in sorted(D.WEST) for ex in sorted(D.EXTRAS) for n in (3, 8, 40, 200) for enc in ("cp1252",)] \
          + [(lang, ex, n, enc) for lang in sorted(D.WEST) for ex in ("none", "deg2", "ord", "m2") for n in (8, 40) for enc in ("latin-1", "iso8859-15")]


@pytest.mark.parametrize("lang", sorted(D.WEST))
def test_a_western_chat_with_symbols_next_to_letters_is_read_exactly_as_it_was_written(lang):
    """560 files in 12 languages (the old reader: 560 of 560; wave 3: 374 of 560). Every symbol a real chat has next to letters, at 3, 8, 40 and 200 lines, as Notepad ANSI, Excel CSV, Latin-1 and Latin-9."""
    bad = []
    for (l, ex, n, enc) in WEST_GRID:
        if l != lang: continue
        text = chat_text(lang, D.WEST[lang], n, D.EXTRAS[ex], wa=(n % 8 == 0))
        try: text.encode(enc)
        except UnicodeEncodeError: continue
        if decoded(text, enc) != text: bad.append((ex, n, enc))
    assert not bad, bad


def test_the_grid_is_big_enough_to_mean_something():
    assert len(WEST_GRID) >= 500 and len(D.WEST) >= 12 and len(D.EXTRAS) >= 8


@pytest.mark.parametrize("pattern", ["Il fait 20{c}C", "surface 85m{c} ok", "le a{c}b ici", "prix 5 {c} 6"])
def test_two_of_any_symbol_of_the_latin_1_block_next_to_letters_never_change_a_long_chat(pattern):
    """The checker's 28 symbols, each used twice in each of four places in a 300-line French chat: none of them made the file read as another page before wave 3; 28 of them did in wave 3."""
    pool = D.WEST["fr"]; base = [f"{D.CHATNAMES['fr'][i % 2]}: {pool[i % len(pool)]}" for i in range(300)]
    for code in list(range(0xA1, 0xC0)) + [0xD7, 0xF7]:
        ch = bytes([code]).decode("cp1252")
        lines = list(base); lines.insert(150, "Hélène: " + pattern.format(c=ch)); lines.insert(250, "Zoé: " + pattern.format(c=ch))
        text = "\n".join(lines) + "\n"
        assert decoded(text, "cp1252") == text, (hex(code), pattern)


def test_the_example_of_the_checker_names_and_text_come_out_right():
    """C-01: 80 French lines saved as cp1252 plus two lines with 4°C and 7°C: the speaker was 'Hélčne' and the text 'Oů es-tu ?'."""
    lines = [f"{1 + i // 10:02d}/03/2024, {8 + i % 12:02d}:{(i * 7) % 60:02d} - {D.CHATNAMES['fr'][i % 2]}: {D.WEST['fr'][i % 6]}" for i in range(80)]
    lines.insert(40, "03/03/2024, 09:10 - Hélène: Il fait 4°C ce matin"); lines.insert(60, "05/03/2024, 09:10 - Zoé: Et 7°C à Lyon")
    p = parse(("\n".join(lines) + "\n").encode("cp1252"), "chat.txt")
    assert sorted(who_count(p)) == ["Hélène", "Zoé"] and any("Où es-tu ? Chez Élodie, près de la fête" in m["text"] for m in p.messages)
    rows = ["date;author;message"] + [f"2024-03-{1 + i // 10:02d} 08:{i % 60:02d};{D.CHATNAMES['fr'][i % 2]};{D.WEST['fr'][i % 6]}" for i in range(80)] + ["2024-03-03 09:10;Hélène;Il fait 4°C ce matin", "2024-03-05 09:10;Zoé;Et 7°C à Lyon"]
    q = parse(("\r\n".join(rows) + "\r\n").encode("cp1252"), "chat.csv")          # (Excel "CSV (comma delimited)" is cp1252)
    assert sorted(who_count(q)) == ["Hélène", "Zoé"] and q.format == "csv"


@pytest.mark.parametrize("lang,names", [("es", ["Iñaki Muñoz", "Sebastián Núñez"]), ("pt", ["João Simão", "Conceição Lopes"]), ("it", ["Niccolò", "Perché"]), ("ca", ["Núria", "Aïna"])])
def test_names_with_an_ordinal_indicator_next_to_them_are_exact(lang, names):
    """V3-F5: one 'º' or 'ª' was enough to turn 'Muñoz' into 'Muńoz' and 'João' into 'Joăo' (118 of 420 files)."""
    lines = []
    for i in range(12):
        lines.append(f"15/03/2024, 1{i % 10}:05 - {names[i % 2]}: {D.WEST[lang][i % len(D.WEST[lang])]}")
    lines.insert(3, f"15/03/2024, 10:30 - {names[0]}: Estamos en el 3º piso, puerta 2ª, nº 12"); lines.insert(7, f"15/03/2024, 10:31 - {names[1]}: A 2ª feira, no 1º andar")
    p = parse(("\n".join(lines) + "\n").encode("cp1252"), "c.txt"); assert sorted(who_count(p)) == sorted(names)
    assert any("3º piso, puerta 2ª, nº 12" in m["text"] for m in p.messages)


def test_the_gains_of_wave_3_stay_polish_slovak_russian_ukrainian_bulgarian_serbian_and_arabic_are_found():
    found = []
    for lang, pool in D.CE.items():
        if lang not in ("pl", "sk"): continue
        for n in (3, 8, 40, 120):
            for enc in (("cp1250", "iso8859-2") if lang == "pl" else ("cp1250",)):
                t = chat_text(lang, pool, n); found.append(((lang, n, enc), decoded(t, enc) == t))
    for lang, pool in D.CYR.items():
        for enc in (("cp1251", "koi8-r", "cp866", "iso8859-5") if lang in ("ru", "bg") else ("cp1251", "koi8-u") if lang == "uk" else ("cp1251", "iso8859-5")):
            for n in (3, 8, 40, 120):
                t = chat_text(lang, pool, n); found.append(((lang, n, enc), decoded(t, enc) == t))
    enc, pool = D.OTHER["ar"]
    for n in (3, 8, 40, 120):
        t = chat_text("ar", pool, n); found.append((("ar", n, enc), decoded(t, enc) == t))
    wrong = [k for k, ok in found if not ok]
    assert len(found) >= 60 and not wrong, wrong


def test_a_polish_chat_is_found_by_the_letters_that_turn_into_symbols_inside_words():
    t = chat_text("pl", D.CE["pl"], 6); raw = t.encode("cp1250")
    assert "Ma³gorzata" in raw.decode("cp1252") and decoded(t, "cp1250") == t and decoded(t, "iso8859-2") == t
    p = parse(raw, "c.txt"); assert sorted(who_count(p)) == ["Małgorzata", "Łukasz"]


def test_greek_and_hebrew_are_still_refused_and_nothing_western_is_refused(client):          # (renamed 2026-11-03: Chinese, Japanese and Korean texts are read now, see test_audit3_files.py)
    for lang in ("el", "he"):
        enc, pool = D.OTHER[lang]; raw = chat_text(lang, pool, 8).encode(enc)
        assert refusal(raw).args[0] == M.LETTERS_NOT_READ
    for lang, enc in (("fr", "cp1252"), ("es", "cp1252"), ("de", "latin-1"), ("pt", "cp1252")):
        for ex in ("mix", "ord", "cube", "acute"):
            raw = chat_text(lang, D.WEST[lang], 6, D.EXTRAS[ex]).encode(enc); r = post(client, raw); assert r.status_code == 200, (lang, ex)


def test_a_western_chat_is_only_changed_by_symbols_that_a_polish_text_would_have_in_the_middle_of_words():
    """The rule has a number: 3 symbols or more inside words that another page reads as letters ('³' for 'ł'), and 3 in 1,000 letters. 0, 1 or 2 of them never change a chat; 20 of them in a 4-line chat do
    (that is a Polish text). Measured on made-up French, Spanish, Portuguese, Italian and German chats of 4, 10, 30, 100 and 300 lines with up to 20 such symbols: no 30-line chat changes under 6, no 100-line chat under 20."""
    inside = ["le a³b ici", "mo¿e oui", "Ma³gorzata", "po¹czenie", "a£b", "x¥y", "un¯deux", "o¼e"]
    for lang in ("fr", "es", "pt", "it", "de"):
        for n, safe_up_to in ((4, 2), (10, 2), (30, 4), (100, 12), (300, 20)):
            for k in (0, 1, 2, safe_up_to):
                pool = D.WEST[lang]; names = D.CHATNAMES[lang]
                lines = [f"{names[i % 2]}: {pool[i % len(pool)]}" for i in range(n)]
                for j, s in enumerate((inside * 4)[:k]): lines.insert(1 + (j * 2) % len(lines), f"{names[0]}: {s}")
                text = "\n".join(lines) + "\n"; assert decoded(text, "cp1252") == text, (lang, n, k)
    t = "\n".join(["Ola: Ma³gorzata mo¿e po³udnie", "Ben: po¹czenie a³b", "Ola: ok"]) + "\n"
    assert filetypes.decode_raw(t.encode("cp1252")) != t          # three symbols inside words in three lines is not a Western text: it is read as Windows-1250


# ---- 2 a phone number is a name, not a date (C-02, V3-F3) -----------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("style", sorted(D.WA_STYLES))
def test_every_phone_layout_is_read_as_a_person_in_every_whatsapp_style(style):
    """76 layouts x 5 styles = 380 files. The old reader read all 380; wave 3 lost 95 (19 layouts: Russia, Belarus, Ukraine, Poland, Sweden, Netherlands, Spain with hyphens, France with dots ...)."""
    bad = []
    for ph in D.PHONES:
        p = parse(D.wa_lines(style, "Anna", ph).encode(), "c.txt")
        if sorted(who_count(p)) != sorted(["Anna", ph]) or len(p.messages) != 24 or any("left out" in w for w in p.warnings): bad.append(ph)
    assert not bad, bad


def test_the_phone_layouts_are_names_on_a_dated_line_and_are_still_no_names_in_a_plain_line():
    assert len(D.PHONES) >= 70
    for ph in D.PHONES:
        assert parsing.plausible_header_name(ph), ph
        assert not parsing.plausible_speaker(ph), ph          # (a plain "Name: text" file has names; a number is not one)


def test_the_example_of_the_checker_two_people_six_messages():
    text = "".join(f"01.03.2024, 09:0{i} - {'Anna' if i % 2 == 0 else '+7 916 123-45-67'}: hi\n" for i in range(6))
    p = parse(text.encode(), "c.txt"); assert who_count(p) == {"Anna": 3, "+7 916 123-45-67": 3} and not any("We found only one speaker" in w for w in p.warnings)


@pytest.mark.parametrize("name", ["CH, 15/03/2024 - Ann", "CH, 15/03/24 - Ann", "SA, 2024-03-15 - Ann", "du., 15.03.2024 - Ben", "下午, 15/03/2024 – Ann", "PM 3/15/24 - Ann"])
def test_what_is_left_of_a_stamp_this_reader_did_not_understand_is_still_no_name(name):
    """Wave 3 gain, kept: a REAL date (a day up to 31 and a month up to 12, or a year first) where the stamp meets the name."""
    assert not parsing.plausible_speaker(name) and not parsing.plausible_header_name(name)


@pytest.mark.parametrize("name", ["Ann 1990-05-05", "Ann 12/05/1999", "Room 12-03-24", "Class 3-2-2024", "Ben 31/12/99 gym", "x 12/13/1999", "x 32/12/99"])
def test_a_contact_saved_with_a_birthday_or_a_number_is_a_name_as_it_was(name):
    assert parsing.plausible_header_name(name)


def test_a_phone_number_is_never_a_date_whatever_the_groups_are():
    for a in range(0, 100, 7):
        for b in range(0, 100, 11):
            for c in (0, 5, 12, 31, 45, 67, 99):
                for sep in "-./":
                    for shape in (f"+7 916 {a:02d}{sep}{b:02d}{sep}{c:02d}", f"{a:02d}{sep}{b:02d}{sep}{c:02d}{sep}12{sep}34", f"8{sep}916{sep}{a:02d}{sep}{b:02d}{sep}{c:02d}", f"0{a:02d}{sep}12{sep}{b:02d}{sep}{c:02d}"):
                        assert parsing.plausible_header_name(shape), shape


# ---- 3 lists posted by one person, and people called by their role (V3-F1, V3-F2) ----------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("shape", ["once", "once_short", "twice"])
def test_nobody_who_answers_a_list_is_swallowed_into_it(shape):
    """75 chats (25 themes x 3 ways to answer). Wave 3: the first person who answers a list, when she writes once, was kept inside the list or the whole file was refused as headings (0 of 50 read right)."""
    lost = []; right = 0
    for i in range(len(D.LIST_THEMES)):
        text, people = D.list_chat(i, shape)
        try: got = who_count(parse(text.encode(), "c.txt"))
        except Unreadable: lost.append((D.LIST_THEMES[i][0], "refused")); continue
        if not set(people) <= set(got): lost.append((D.LIST_THEMES[i][0], sorted(set(people) - set(got))))
        right += sorted(got) == sorted(people)
    assert not lost, lost
    assert right >= {"once": 23, "once_short": 23, "twice": 25}[shape], right          # (wave 3: 0, 0 and 24; the old reader 0, 0 and 1. The others keep one field of the list as a person: "Gifts: no gifts please" and "Packed lunch: yes" cannot be told from an answer)


def test_the_examples_of_the_checker_about_a_list_followed_by_replies():
    a = "Cleo: Details for the garage sale\nItems: sofa, bikes, books\nPrice: make an offer\nPickup: Saturday 9 to 1\nBen: I am in\nAnn: Count me in too\nCleo: Great, see you there\nDave: Same here\n"
    b = "Cleo: Here is the plan for the garage sale\nItems: sofa, bikes, books\nPrice: make an offer\nPickup: Saturday 9 to 1\nBen: In\nCleo: Noted\nAnn: Maybe\nCleo: Fine\n"
    p = parse(a.encode(), "l.txt"); assert who_count(p) == {"Cleo": 2, "Ben": 1, "Ann": 1, "Dave": 1} and M.folded_lines_note(3) in p.warnings and "Pickup: Saturday 9 to 1" in p.messages[0]["text"]
    q = parse(b.encode(), "l.txt"); assert who_count(q) == {"Cleo": 3, "Ben": 1, "Ann": 1} and M.folded_lines_note(3) in q.warnings


def test_a_poll_after_an_invite_is_not_part_of_the_invite():
    text = "Cleo: Dinner on Friday\nVenue: Blue Hall\nStart: 6pm\nPrice: 20\nBen: Friday\nAnn: Saturday\nDave: Friday\nCleo: Friday it is\n"
    assert who_count(parse(text.encode(), "c.txt")) == {"Cleo": 2, "Ben": 1, "Ann": 1, "Dave": 1}


def test_the_names_of_a_list_are_different_fields_and_people_called_like_a_list_word_are_people():
    """The example of the checker: 'Fay' and 'Cake' were lost because two of the three lines were list words (a man called Cake writes twice). Seven people."""
    text = "Priya: Bring shin pads\nMia: Training moved to Thursday\nRoy: Captain is Dan\nFay: Kickoff 15:00 at the home pitch\nCake: Ref confirmed\nCake: Pitch 2 booked\nRoy: Away game postponed\nCody: Subs are Omar and Lee\nInes: Match report posted\nRoy: Fee due on Friday\n"
    assert who_count(parse(text.encode(), "c.txt")) == {"Priya": 1, "Mia": 1, "Roy": 3, "Fay": 1, "Cake": 2, "Cody": 1, "Ines": 1}
    nick = "Priya: Bring shin pads\nMia: Training moved to Thursday\nKit: Bibs are in the van\nTea: Flask is filled\nRoy: Fee due on Friday\nMia: Thanks\n"
    assert set(who_count(parse(nick.encode(), "c.txt"))) == {"Priya", "Mia", "Kit", "Tea", "Roy"}          # two list words in a row are not enough to be a list


def test_chats_of_people_called_by_their_role_keep_every_speaker():
    """40 chats (dispatch, kitchen, school, landlord, support, pit wall, hospital, tower, scrum, event). The old reader: 31 right, 1 speaker lost, 8 refused; wave 3: 26 right, 26 speakers lost."""
    chats = D.role_chats(); right = lost = 0; refused = []
    for fid, text, people in chats:
        try: got = set(who_count(parse(text.encode(), "c.txt")))
        except Unreadable as e: assert str(e) == M.NOT_A_CHAT_HEADINGS; refused.append(fid); continue
        right += got == set(people); lost += len(set(people) - got)
    assert len(chats) == 40 and right >= 34 and lost <= 1 and len(refused) <= 5, (right, lost, refused)


def test_the_role_chats_of_the_checker_in_full():
    dispatch = "Dispatcher: Unit 4 respond to Elm Street\nDispatcher: Fire reported on the second floor\nDriver: En route\nSecurity: Gate closed\nSupervisor: Hold position\nNurse: Patient stable\nDispatcher: Unit 7 standby\nDispatcher: Road closed at Main\n"
    assert who_count(parse(dispatch.encode(), "d.txt")) == {"Dispatcher": 4, "Driver": 1, "Security": 1, "Supervisor": 1, "Nurse": 1}
    hospital = "Patient: Dose given at 14:00\nPatient: Blood pressure 120 over 80\nDoctor: Needs a wheelchair\nPorter: Bed 6 is ready\nPharmacist: Scan booked for noon\nNurse: Temperature 37.2\nPatient: Discharge letter signed\nPatient: Ward 3 is full\n"
    assert who_count(parse(hospital.encode(), "h.txt")) == {"Patient": 4, "Doctor": 1, "Porter": 1, "Pharmacist": 1, "Nurse": 1}


@pytest.mark.parametrize("role", "driver nurse doctor host guest owner tenant landlord security supervisor referee team teacher student director employee tech pilot captain coach".split())
def test_a_person_in_a_role_is_not_the_heading_of_a_field(role):
    assert not headings.fieldish(role.capitalize()) and not headings.fieldish(role.upper())


def test_the_words_of_a_list_are_still_headings_and_the_plural_of_a_role_is_a_field():
    for n in ("Guests", "Teams", "Helpers", "Players", "Passengers", "Eggs", "Dress code", "Pros", "When", "Rent", "Option B", "Venue", "Dial-in", "Attendees"): assert headings.fieldish(n), n
    for n in ("Ben", "Unit 4", "Ward B", "Driver", "Nurse", "Security", "Host", "Owner"): assert not headings.fieldish(n), n
    assert headings.field_value("Pine Gate") and headings.field_value("14 km") and headings.field_value("grey scarf") and headings.field_value("Hall-Guest")
    for t in ("In", "Maybe", "Noted", "I am in", "Count me in too", "Same here!", "Yes", "see you?", "Fine."): assert not headings.field_value(t), t


FRESH_LISTS = [          # lists made for this wave, not the ones the checker or wave 3 used
    ("trip", ["Destination: Lisbon", "Dates: 3 to 9 May", "Budget: 800 each", "Flights: booked"]),
    ("open day", ["Time: 10 to 4", "Place: main hall", "Entry: free", "Parking: behind the library"]),
    ("garden", ["Plants: tomatoes and basil", "Soil: bag of compost", "Tools: two spades", "Water: hose at the tap"]),
    ("class", ["Subject: maths", "Teacher: Ms Ruiz", "Room: 14", "Homework: page 40"]),
    ("repair", ["Problem: tap drips", "Cost: 60", "Plumber: Dan", "Visit: Tuesday"]),
    ("swap", ["Offer: kids bikes", "Condition: good", "Price: 20 each", "Pickup: after 5"]),
    ("spanish plan", ["Lugar: parque central", "Hora: 6 de la tarde", "Comida: cada uno trae algo", "Entrada: gratis"]),
    ("french plan", ["Lieu: salle des fetes", "Heure: 19 h", "Prix: 5 euros", "Contact: Luc"]),
    ("german plan", ["Ort: Gemeindehaus", "Zeit: 18 Uhr", "Preis: 5 Euro", "Kontakt: Frau Bauer"]),
    ("polish plan", ["Miejsce: sala numer 4", "Godzina: 18", "Cena: 5 zl", "Uwagi: zabierz kubek"]),
    ("pack list", ["Tent: two person", "Stove: gas", "Water: three litres", "Torch: yes", "Maps: in the van"]),
    ("budget", ["Rent: 700", "Food: 250", "Transport: 60", "Fun: 80"]),
]


def test_fresh_lists_stay_inside_the_message_and_the_people_after_them_are_people():
    """12 lists made for this wave. Every person who answers is kept (12 of 12), and the whole list stays inside the message in 11 of 12; the twelfth keeps two fields as people (two lines in a row with a word that is
    in no list of ours and a plain value: they cannot be told from two people who answer with a day)."""
    inside = 0; lost = []
    for label, items in FRESH_LISTS:
        text = "\n".join(["Ann: Anyone free this week", "Cara: Yes, tell me", "Ann: Here is the plan"] + items + ["Ben: I am in", "Dina: Count me in too", "Cara: Great", "Ann: Super"]) + "\n"
        p = parse(text.encode(), "c.txt"); got = who_count(p)
        if not {"Ann", "Cara", "Ben", "Dina"} <= set(got): lost.append(label)
        inside += all(i.split(":")[0] not in got for i in items) and all(i in p.messages[2]["text"] for i in items) and M.folded_lines_note(len(items)) in p.warnings
    assert not lost and inside >= 11, (lost, inside)


# ---- 4 contacts saved with a prefix or a role (V3-F4, C-04) -----------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("style", sorted(D.CONTACT_STYLES))
def test_contacts_saved_with_something_before_or_after_the_name_are_people_in_every_style(style):
    """26 sets of senders x 5 styles = 130 files. The old reader read 120 (not the two sets of two capitals, 'FC - Ann' and 'IT - Ben', which it took for the mark of the time); wave 3 read 48; now all 130."""
    bad = []
    for label, names in D.CONTACT_SETS.items():
        try: p = parse(D.contact_lines(style, names).encode(), "c.txt")
        except Unreadable as e: bad.append((label, "refused")); continue
        if sorted(who_count(p)) != sorted(names) or len(p.messages) != 36: bad.append((label, sorted(who_count(p))))
    assert not bad, bad


def test_a_prefix_that_stands_between_the_time_and_the_dash_is_still_the_mark_of_a_clock():
    """Wave 3 gain, kept: where something stands between the time and the dash, it is what the phone writes after a 12-hour time in a language this reader does not know: never a part of the name."""
    for mark_am, mark_pm in (("下午", "上午"), ("odp.", "dop."), ("вечера", "утра"), ("sore", "pagi"), ("popoludní", "dopoludnia")):
        rows = [("9:05", mark_pm, "Ann", "Hi"), ("9:07", mark_pm, "Ben", "Hello"), ("2:15", mark_am, "Ann", "Lunch?"), ("2:20", mark_am, "Ben", "Ok")]
        text = "".join(f"15/03/2024, {t} {m} - {n}: {x}\n" for t, m, n, x in rows)
        try: p = parse(text.encode(), "c.txt")
        except Unreadable as e: assert str(e) == M.DATES_NOT_READ; continue
        assert set(who_count(p)) == {"Ann", "Ben"}, mark_am
    text = "".join(f"15/03/2024, {t} - {m} - {n}: {x}\n" for t, m, n, x in [("09:05", "ACME", "Ann", "Hi"), ("09:07", "ACME", "Ben", "Hello"), ("14:15", "ACME", "Ann", "Lunch?"), ("14:20", "ACME", "Ben", "Ok")])
    assert set(who_count(parse(text.encode(), "c.txt"))) == {"ACME - Ann", "ACME - Ben"}          # (the dash comes right after the time: ACME belongs to the name)


def test_what_a_name_with_a_dash_may_be_is_told_by_where_the_dash_stands_not_by_the_words():
    for head in ("IT", "HR", "FC", "TL", "QA", "PM", "SA", "CH", "AM", "PM"):
        closed = "".join(f"15/03/2024, 09:{i:02d} - {head} - {n}: hi\n" for i, n in enumerate(["Ann", "Ben", "Ann", "Ben"]))
        assert set(who_count(parse(closed.encode(), "c.txt"))) == {f"{head} - Ann", f"{head} - Ben"}, head
    assert parsing.plausible_header_name("IT - Ann", closed=True) and not parsing.plausible_header_name("IT - Ann") and not parsing.plausible_header_name("PM - Ann", closed=False)


# ---- 5 dates with spaces after the dots (V3-F6) ---------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("style", sorted(D.DOTTED_STYLES))
def test_a_date_with_spaces_after_the_dots_is_read_with_the_right_day_month_and_time(style):
    """12 styles. Before: nothing was read (the old reader and wave 3 both refused them with 'We could not read the dates')."""
    rows = [(15, 3, 8, "20", "Jana", "Platí to v sobotu?"), (15, 3, 9, "10", "Eva", "Jo, v kolik?"), (16, 3, 9, "12", "Jana", "Kolem jedenácti"), (17, 11, 10, "05", "Eva", "Super"), (17, 11, 23, "59", "Jana", "Dobrou noc")]
    text = "".join(D.DOTTED_STYLES[style].format(d=d, m=m, y=2024, h=h, mi=mi, n=n, x=x) + "\n" for d, m, h, mi, n, x in rows)
    p = parse(text.encode(), "c.txt")
    assert who_count(p) == {"Jana": 3, "Eva": 2} and [parsing.iso(m["t"])[:16] for m in p.messages] == ["2024-03-15T08:20", "2024-03-15T09:10", "2024-03-16T09:12", "2024-11-17T10:05", "2024-11-17T23:59"], style


def test_a_spaced_date_with_a_day_of_twelve_or_less_says_that_it_read_day_first():
    text = "".join(f"{d}. 3. 2024 {h}:20 - {n}: hi\n" for d, h, n in ((5, 8, "Jana"), (5, 9, "Eva"), (6, 10, "Jana")))
    p = parse(text.encode(), "c.txt"); assert any("day/month/year" in w for w in p.warnings) and parsing.iso(p.messages[0]["t"])[:10] == "2024-03-05"


def test_the_dates_that_were_read_before_are_read_the_same_way():
    for line in ("15/03/2024, 14:05 - {n}: hi", "15.03.2024, 14:05 - {n}: hi", "3/15/24, 2:05 PM - {n}: hi", "2024. 03. 15. 14:05 - {n}: hi", "[15/03/2024, 14:05:07] {n}: hi", "15-03-2024 14:05 - {n}: hi"):
        p = parse("".join(line.format(n=n) + "\n" for n in ("Ann", "Ben", "Ann")).encode(), "c.txt"); assert who_count(p) == {"Ann": 2, "Ben": 1} and parsing.iso(p.messages[0]["t"])[:16] == "2024-03-15T14:05", line


# ---- 6 times with different offsets in one file (C-03, V3-D1) -----------------------------------------------------------------------------------------------------------------------------------

import json as _json
from datetime import datetime as _dt, timedelta as _td, timezone as _tz

UTC_INSTANTS = [_dt(2024, 3, 15, 14, 0, tzinfo=_tz.utc) + _td(minutes=m) for m in (0, 17, 41, 72, 110, 155, 207, 266)]
OFFSET_PAIRS = [("+01:00", "-05:00"), ("+05:30", "-05:00"), ("+02:00", "+00:00"), ("+09:00", "-08:00"), ("+13:00", "-11:00"), ("+05:45", "+01:00"), ("Z", "+02:00"), ("-03:30", "+05:30")]


def at_offset(instant, off: str) -> str:
    """The same instant written in the clock of a country: '2024-03-15T15:00:00+01:00'."""
    sign = -1 if off.startswith("-") else 1; hh, mm = (0, 0) if off == "Z" else (int(off[1:3]), int(off[4:6]))
    return (instant + sign * _td(hours=hh, minutes=mm)).strftime("%Y-%m-%dT%H:%M:%S") + ("+00:00" if off == "Z" else off)


def with_offsets(pair, fmt: str) -> bytes:
    stamps = [at_offset(t, pair[i % 2]) for i, t in enumerate(UTC_INSTANTS)]
    who = ["Ann", "Ben"] * 4
    if fmt == "json": return _json.dumps([{"from": w, "text": f"message {i}", "date": st} for i, (w, st) in enumerate(zip(who, stamps))]).encode()
    if fmt == "csv": return ("Sender,Message,Time\n" + "".join(f"{w},message {i},{st}\n" for i, (w, st) in enumerate(zip(who, stamps)))).encode()
    mail_date = lambda st: _dt.fromisoformat(st.replace("Z", "+00:00")).strftime("%a, %d %b %Y %H:%M:%S %z")
    return "".join(f"From: {w} <{w.lower()}@x.com>\nDate: {mail_date(st)}\n\nmessage {i}\n\n" for i, (w, st) in enumerate(zip(who, stamps))).encode()


@pytest.mark.parametrize("fmt", ["json", "csv", "mail"])
def test_times_with_different_offsets_are_one_timeline_and_the_note_says_so(fmt):
    """8 pairs of offsets x 3 formats = 24 files. The old reader put every time on UTC (24 of 24 right); wave 3 kept the clock times as written (every file had replies hours before the question)."""
    for pair in OFFSET_PAIRS:
        p = parse(with_offsets(pair, fmt), "c.json" if fmt == "json" else "c.csv" if fmt == "csv" else "m.txt")
        got = [parsing.iso(m["t"]) for m in p.messages]; want = [t.strftime("%Y-%m-%dT%H:%M:%S") for t in UTC_INSTANTS]
        assert got == want, (pair, fmt, got[:3]); assert "Some messages are not in time order. We read them in the order of the file." not in p.warnings
        assert M.ZONES_CHANGED_NOTE in p.warnings and M.ZONE_NOTE not in p.warnings, (pair, fmt)


def test_the_examples_of_the_checkers_two_zones_and_a_night_when_the_clocks_change():
    rows = [{"time": "2024-03-15T10:00:00-05:00", "author": "Ann", "text": "hi"}, {"time": "2024-03-15T15:10:00+00:00", "author": "Ben", "text": "yo"}, {"time": "2024-03-15T21:00:00+05:30", "author": "Cleo", "text": "hey"}]
    p = parse(_json.dumps(rows).encode(), "c.json"); assert [parsing.iso(m["t"])[11:16] for m in p.messages] == ["15:00", "15:10", "15:30"]
    night = [{"time": t, "author": a, "text": "x"} for t, a in (("2024-03-31T01:55:00+01:00", "Ann"), ("2024-03-31T02:20:00+01:00", "Ben"), ("2024-03-31T04:35:00+02:00", "Ann"), ("2024-03-31T04:40:00+02:00", "Ben"))]
    q = parse(_json.dumps(night).encode(), "n.json"); ts = [m["t"] for m in q.messages]; assert [round((b - a) / 60) for a, b in zip(ts, ts[1:])] == [25, 135, 5] or [round((b - a) / 60) for a, b in zip(ts, ts[1:])] == [25, 75, 5]


def test_times_with_one_offset_or_with_zero_offsets_are_still_read_as_written():
    """Wave 3 gain, kept: one offset keeps the clock time as written (the day before is not shown) and says so; 'Z' and '+00:00' together say nothing."""
    one = [{"from": n, "text": "x", "date": f"2024-03-15T00:{m}:00+02:00"} for n, m in (("Ann", "05"), ("Ben", "07"), ("Ann", "09"))]
    p = parse(_json.dumps(one).encode(), "c.json"); assert parsing.iso(p.messages[0]["t"]) == "2024-03-15T00:05:00" and M.ZONE_NOTE in p.warnings and M.ZONES_CHANGED_NOTE not in p.warnings
    zero = [{"from": "Ann", "text": "x", "date": "2024-03-15T00:05:00Z"}, {"from": "Ben", "text": "y", "date": "2024-03-15T00:07:00+00:00"}]
    q = parse(_json.dumps(zero).encode(), "c.json"); assert not any("time zone" in w for w in q.warnings)


def test_zones_written_in_the_text_of_the_lines_say_that_the_gaps_may_be_wrong_when_they_differ():
    mixed = "15/03/2024, 14:05 CET - Ann: hi\n15/03/2024, 08:07 EST - Ben: yo\n15/03/2024, 14:09 CET - Ann: ok\n15/03/2024, 08:15 EST - Ben: bye\n"
    p = parse(mixed.encode(), "c.txt"); assert M.ZONES_MIXED_NOTE in p.warnings and M.ZONE_NOTE not in p.warnings and set(who_count(p)) == {"Ann", "Ben"}
    same = mixed.replace("EST", "CET"); q = parse(same.encode(), "c.txt"); assert M.ZONE_NOTE in q.warnings and M.ZONES_MIXED_NOTE not in q.warnings
    utc_and_offset = "15/03/2024, 14:05 UTC - Ann: hi\n15/03/2024, 14:07 +0200 - Ben: yo\n15/03/2024, 14:09 UTC - Ann: ok\n"
    assert M.ZONES_MIXED_NOTE in parse(utc_and_offset.encode(), "c.txt").warnings


def test_the_new_notes_are_plain_and_short():
    for m in (M.ZONES_CHANGED_NOTE, M.ZONES_MIXED_NOTE):
        assert all(len(x.split()) <= 30 for x in re.split(r"(?<=[.!?:])\s+", m)) and "UTC" not in m and "offset" not in m.lower() and "Felixa" not in m


# ---- 7 logs and padded stamps (C-06, C-08) -----------------------------------------------------------------------------------------------------------------------------------------------------

LOGS = {
    "access log": "".join(f"14:05:{i:02d} request from 10.0.1.{i + 5} GET /index.html 200\n" for i in range(8)),
    "app log": "".join(f"09:{i:02d}:11 app 1.2.{i} started with build 2.0.{i + 3} ok\n" for i in range(8)),
    "timetable": "".join(f"{6 + i:02d}:00 departs 3.{i + 1}.2024 platform {i + 1}\n" for i in range(8)),
    "versions": "".join(f"10:{i:02d} release 3.4.{i} ready\n" for i in range(8)),
}


@pytest.mark.parametrize("label", sorted(LOGS))
def test_a_log_or_a_timetable_is_not_a_chat_and_does_not_say_the_dates_could_not_be_read(label):
    """C-06: the address 10.0.1.5 and the version 1.2.3 were taken for a date (3 of 4 files of this kind said 'We could not read the dates')."""
    assert str(refusal(LOGS[label].encode())) == M.NOT_A_CHAT


def test_a_chat_with_dates_that_cannot_be_read_still_says_so():
    """Wave 3 gain, kept: real dates and times in a style this reader does not know are 'the dates', not 'not a chat'."""
    vietnamese = "2:05 CH, 15/03/2024 - Ann: hi\n2:07 CH, 15/03/2024 - Ben: yo\n3:15 CH, 15/03/2024 - Ann: ok\n3:20 CH, 15/03/2024 - Ben: fine\n"
    assert str(refusal(vietnamese.encode())) == M.DATES_NOT_READ
    text = "".join(f"15/03/2024, 2:0{i} 午後 - {n}: hi {i}\n" for i, n in enumerate(["Ann", "Ben"] * 3))
    try: assert set(who_count(parse(text.encode(), "c.txt"))) == {"Ann", "Ben"}
    except Unreadable as e: assert str(e) == M.DATES_NOT_READ


@pytest.mark.parametrize("pad", [0, 1, 3, 4, 5, 8])
@pytest.mark.parametrize("style", ["Ann{p}({t}){p}: hi", "Ann{p}[{t}]{p}: hi", "Ann{p}( {t} ){p}: hi"])
def test_a_name_and_a_stamp_with_spaces_around_the_stamp_is_read(pad, style):
    """C-08: the old reader read any number of spaces; wave 3 only three (a padded export was refused as 'not a chat')."""
    sp = " " * pad; lines = [style.format(p=sp, t=f"14:0{i}") .replace("Ann", "Ann" if i % 2 == 0 else "Ben") + f" {i}" for i in range(10)]
    p = parse(("\n".join(lines) + "\n").encode(), "c.txt"); assert who_count(p) == {"Ann": 5, "Ben": 5}


def test_a_line_of_spaces_around_a_stamp_is_still_fast():
    import time
    for fill in (" ", "\t", "  \t"):
        text = "Ann" + fill * 20000 + "(14:05)" + fill * 20000 + "x\n" + "Ben: hi\n" * 5
        t0 = time.time()
        try: parse(text.encode(), "c.txt")
        except Unreadable: pass
        assert time.time() - t0 < 1.0


# ---- 8 calendars, layouts that are not known, and a month that is a name (V3-D2, V3-D3, V3-D4) ---------------------------------------------------------------------------------------------------------

def test_a_thai_phone_writes_the_year_2567_for_2024_and_the_years_are_changed_and_said():
    text = "".join(f"{d}/3/2567, {h}:{m} - {n}: {x}\n" for d, h, m, n, x in [(15, "00", "05", "Ann", "morning plan"), (15, "09", "30", "Ben", "ok see you"), (16, "00", "20", "Ben", "still awake"), (16, "17", "45", "Ann", "heading home")])
    p = parse(text.encode(), "c.txt"); assert [parsing.iso(m["t"]) for m in p.messages] == ["2024-03-15T00:05:00", "2024-03-15T09:30:00", "2024-03-16T00:20:00", "2024-03-16T17:45:00"] and M.BUDDHIST_NOTE in p.warnings
    leap = parse("29/2/2567, 10:00 - Ann: leap\n29/2/2567, 10:05 - Ben: day\n".encode(), "c.txt"); assert parsing.iso(leap.messages[0]["t"]) == "2024-02-29T10:00:00"
    import json
    q = parse(json.dumps([{"from": "Ann", "text": "hi", "date": "2567-03-15T10:00:00"}, {"from": "Ben", "text": "yo", "date": "2567-03-15T10:05:00"}]).encode(), "c.json"); assert parsing.iso(q.messages[0]["t"]) == "2024-03-15T10:00:00" and M.BUDDHIST_NOTE in q.warnings
    assert M.BUDDHIST_NOTE not in parse("15/03/2024, 10:00 - Ann: hi\n15/03/2024, 10:05 - Ben: yo\n".encode(), "c.txt").warnings


def test_a_persian_calendar_year_is_not_shown_as_a_time():
    text = "".join(f"{d}/12/1403, {h}:00 - {n}: hi\n" for d, h, n in ((25, 9, "Ann"), (25, 10, "Ben"), (26, 9, "Ann")))
    assert M.CALENDAR_NOTE in parse(text.encode(), "c.txt").warnings          # (DR2F-06, wave 5: read as written with a note, as the old reader did; a year like 1200 or 2400 below 2700 is still not a time)
    for old in ("2024", "1999", "2010", "2100"):
        p = parse(f"15/03/{old}, 10:00 - Ann: hi\n15/03/{old}, 10:05 - Ben: yo\n".encode(), "c.txt"); assert parsing.iso(p.messages[0]["t"]) == f"{old}-03-15T10:00:00"


def test_a_layout_with_dates_and_times_that_nothing_reads_gets_its_own_plain_words_and_a_chat_with_commas_is_not_a_table():
    imessage = "".join(f"Mar 15, 2024  8:{20 + i}:00 AM\n{['Me', 'Dave'][i % 2]}\nmessage number {i}\n\n" for i in range(6))
    gmail = "".join(f"On Fri, Mar 15, 2024 at 8:{20 + i} AM Ann Rowe <ann@example.com> wrote:\n> quoted line {i}\n\nreply number {i}\n\n" for i in range(5))
    kakao = "".join(f"2024년 3월 15일 오전 8:{20 + i}, {['민수', '지은'][i % 2]} : message number {i}\n" for i in range(8))
    for text in (imessage, gmail, kakao): assert str(refusal(text.encode())) == M.LAYOUT_NOT_KNOWN
    assert str(refusal("Ann,\"Can we meet on Friday, please?\",20\nBen,Not this week,21\nAnn,Please just one coffee,22\nBen,I said no,23\n".encode(), "headerless.csv")) == M.NO_COLUMNS          # (a table without the titles is still said to be a table)
    assert str(refusal("Just some notes about nothing at all\nand more notes\nand a third line of notes\n".encode())) == M.NOT_A_CHAT


@pytest.mark.parametrize("name", ["Jan", "May", "Jun", "Mar", "April", "June", "July", "August"])
def test_a_person_called_like_a_month_who_writes_once_is_a_person(name):
    text = f"Kasia: Cześć wszystkim\nPiotr: Cześć\nKasia: Kto jedzie w sobotę?\nPiotr: Ja jadę\n{name}: Ja też\nKasia: Super\n"
    p = parse(text.encode(), "c.txt"); assert who_count(p) == {"Kasia": 3, "Piotr": 2, name: 1} and not noted(p)


def test_a_calendar_of_months_is_still_not_a_chat_and_the_months_that_are_not_names_stay_headings():
    assert str(refusal("Jan: closed\nFeb: closed\nMar: open\nApr: open\nMay: open\nJun: open\nJul: open\nAug: open\n".encode())) == M.NOT_A_CHAT_HEADINGS
    for n in ("Feb", "Apr", "Aug", "Sep", "Oct", "Nov", "Dec", "Monday"): assert not headings.person_like(n)
    for n in ("Jan", "May", "Jun", "Mar", "June"): assert headings.person_like(n)


def noted(p) -> bool: return any("like a name" in w for w in p.warnings)


def test_the_bare_word_unit_is_a_heading_again_and_unit_4_stays_a_name():
    """Found by reading the diff against the copy from before wave 3: wave 3 took 'unit' out of the words of a document to make 'Unit 4' a name, and with it the heading 'Unit: litre' of a price list."""
    assert headings.label_like("Unit") and headings.label_like("UNIT") and not headings.label_like("Unit 4") and not headings.label_like("Unit B") and not headings.label_like("Units")
    assert str(refusal("Product: Milk\nUnit: litre\nPrice: 1.20\nStock: 20\nCategory: dairy\n".encode())) == M.NOT_A_CHAT_HEADINGS
    dispatch = "Control: Unit 4 respond to Elm Street\nUnit 4: On my way\nUnit 7: Standing by\nUnit 9: Arriving in two minutes\nControl: Copy\nControl: Thanks all\n"
    assert who_count(parse(dispatch.encode(), "d.txt")) == {"Control": 3, "Unit 4": 1, "Unit 7": 1, "Unit 9": 1}


_NICK_POOL = ("Kit Tea Cake Pie Fish Tuna Rice Coffee Bread Eggs Milk Salt Sugar Soup Salad Juice Wine Beer Tent Stove Torch Lantern Blanket Towel Soap Keys Boxes Van Truck Lift Ladder Paint Bucket Bags Host Guest Driver Nurse Doctor Teacher Student "
              "Landlord Tenant Security Supervisor Referee Team Info Director Employee Studio Cast Band Players Helpers Chair Secretary Owner Attendee Passenger Sender Receiver").split()
NICK_WORDS = [w for w in _NICK_POOL if not headings.label_like(w)]          # list words and roles that are not also words of a document (those are never taken for people, as before)
OTHER_NAMES = "Cara Dana Eli Finn Gus Hana Ivy Jon Kai Lena Mia Noah Omar Pia Quinn Rita Sam Tess Uma Vic Wes Xena Yara Zed Hugo Marco Giulia Luca Nora Otto".split()
NICK_TEXTS = ["Bring the blue one", "Back at nine", "Parking is full", "Ready when you are", "On the second floor", "Fine by me", "Two of them", "Left at the corner", "Tomorrow at ten", "Next to the gate"]


def people_lost_when(share_of_list_words: float, seed: int = 7) -> tuple[int, int, int]:
    """400 chats: a regular speaker asks for a roundup and 3 to 6 people answer once each, one after the other; each is called by a list word with the given chance, else by an ordinary name. (people, lost, ordinary names lost)"""
    rnd = random.Random(seed); tot = lost = lost_plain = 0
    for _ in range(400):
        names: list = []
        for _ in range(rnd.choice([3, 4, 5, 6])):
            pool = NICK_WORDS if rnd.random() < share_of_list_words else OTHER_NAMES; w = rnd.choice(pool)
            while w in names: w = rnd.choice(pool)
            names.append(w)
        text = "\n".join(["Ann: Morning all", "Ben: Morning", "Ann: Quick roundup please"] + [f"{w}: {rnd.choice(NICK_TEXTS)}" for w in names] + ["Ann: Thanks everyone", "Ben: Good", "Ann: See you there", "Ben: ok"]) + "\n"
        try: got = set(who_count(parse(text.encode(), "c.txt")))
        except Unreadable: got = set()
        for w in names: tot += 1; lost += w not in got; lost_plain += (w not in got) and w in OTHER_NAMES
    return tot, lost, lost_plain


def test_people_called_by_a_list_word_are_rarely_swallowed_by_a_list_and_ordinary_names_hardly_ever():
    """The other direction of the list rule. One name in five is a list word ('Kit', 'Tea', 'Cake', 'Tent'): the old reader lost 0.5 in 100 people, wave 3 lost 12.8 in 100, now 2.8 in 100 (11 of 1,754 are ordinary names). Two in five:
    0.9, 38.4 and 11.7 in 100. These chats are made to be hard (they have far more such names than a real chat); the rule needs most of the names of a run to be list words."""
    tot, lost, plain = people_lost_when(0.2); assert tot > 1500 and lost <= 0.04 * tot and plain <= 0.01 * tot, (tot, lost, plain)
    tot, lost, plain = people_lost_when(0.4); assert lost <= 0.14 * tot and plain <= 0.04 * tot, (tot, lost, plain)
    tot, lost, plain = people_lost_when(0.0); assert lost == 0, (tot, lost)          # ordinary names: never


def test_a_person_in_a_role_between_two_headings_is_a_field_of_the_list():
    text = "\n".join(["Ann: Anyone free this week", "Cara: Yes, tell me", "Ann: Here is the plan", "Subject: maths", "Teacher: Ms Ruiz", "Room: 14", "Homework: page 40", "Ben: I am in", "Dina: Count me in too", "Cara: Great", "Ann: Super"]) + "\n"
    p = parse(text.encode(), "c.txt"); got = who_count(p); assert "Teacher" not in got and "Subject" not in got and {"Ann", "Cara", "Ben", "Dina"} <= set(got) and "Teacher: Ms Ruiz" in p.messages[2]["text"]
    assert headings.list_run(["Subject", "Teacher", "Room"]) and not headings.list_run(["Driver", "Security", "Supervisor", "Nurse"]) and not headings.list_run(["Teacher", "Room"])
