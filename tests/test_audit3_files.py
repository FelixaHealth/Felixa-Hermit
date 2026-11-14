"""Third wave of fixes in the file reader (parsing.py, headings.py, filetypes.py, file_messages.py), after six independent checkers attacked the second wave. Every file here is made up and small.
The tests of a fix failed before it and pass after it; the ones that say "stays", "still" or "keeps" pass before and after (they show that no safeguard was weakened, and no chat is refused for it).

  1  RF2-04  a line of spaces, tabs, dashes, digits or brackets must never stop the server: the patterns are bounded, and no line is read longer than parsing.LINE_MAX
  2  RF2-01  real groups of short, plain facts are read (with the warning at most); a document is refused only when a name is a heading or the texts are bare values
  3  RF2-02  a list or an invite that ONE person posts inside a message stays inside it (and is counted); people who answer one after the other stay people
  4  RF2-03  documents that were read silently as chats of made-up people are now refused or read with the warning: records, short READMEs, recipes with three headings, flashcards
  5  RF2-05  a person who writes one line is a person, or the note says a line was kept inside the message before it (never silent)
  6  V2-RF12  the 12-hour mark of any language is no part of a name: the file is read right or refused with "We could not read the dates"
  7  RF2-11  a time zone after a time is left out (and said); an offset keeps the clock time as written (and says so)
  8  RF2-13  old Windows code pages (Polish, Russian ...) are read right; a text whose letters fit nothing is refused in plain words
  9  V2-FR1  without pypdf the 422 tells what to install"""
import random, re, time
import pytest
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


def noted(p) -> bool: return any("like a name" in w for w in p.warnings)
def warned_headings(p) -> bool: return M.MAYBE_HEADINGS in p.warnings
def post(client, raw: bytes, name: str = "chat.txt"): return client.post("/api/upload", files={"file": (name, raw, "text/plain")})


# ---- 1 a line that would stop the server (RF2-04) ---------------------------------------------------------------------------------------------------------------------------------------------------

FILLERS = {"spaces": " ", "tabs": "\t", "no-break spaces": " ", "ideographic spaces": "　", "dashes": "-", "em dashes": "—", "digits": "1", "zeros": "0", "colons": ":", "open brackets": "[", "close brackets": "]",
           "open parens": "(", "commas": ",", "dots": ".", "slashes": "/", "letters": "a", "digit-space": "1 ", "colon-space": ": ", "dash-space": "- ", "bracket-space": "[ ", "dot-space": ". ", "tab-space": "\t "}
PREFIXES = ["", "[", "[ ", "14:05:00 From a", "14:05:00 From ", "Ann (", "Ann [", "Ann:", "12/03/2024, 14:05 - ", "[12/03/2024, 14:05:07] ", "14:05\tAnn\t", "[Team] Ann", "A", "<a", "1", "Mar 15", "From:", "(14:05) ", "2024-03-15 14:05:33\tnick\t"]
PROSE = "Hello there my friend\nHow are you today\nFine thanks and you\n{L}\nSee you later then\n"


@pytest.mark.parametrize("prefix", PREFIXES)
@pytest.mark.parametrize("filler", sorted(FILLERS))
def test_a_line_of_200000_characters_is_read_in_well_under_a_second(prefix, filler):
    line = prefix + FILLERS[filler] * (200_000 // len(FILLERS[filler])) + "x"
    for template in (PROSE, "Ann: Hello\nBen: Hi\nAnn: How are you\nBen: Fine\n{L}\nAnn: ok\n", "12/03/2024, 14:05 - Ann: Hello\n12/03/2024, 14:06 - Ben: Hi\n12/03/2024, 14:09 - Ann: Hi again\n{L}\n"):
        raw = template.replace("{L}", line).encode(); t0 = time.time()
        try: parse(raw, "x.txt")
        except Unreadable: pass
        assert time.time() - t0 < 0.5, (prefix, filler)


def test_the_two_patterns_that_stopped_the_server_are_bounded_themselves_not_only_by_the_line_cut():
    for rx, s in ((parsing._ZOOM, "14:05:00 From a" + " " * 200_000 + "x"), (parsing._ZOOM, "14:05:00\tFrom" + " " * 200_000), (parsing._BRACKET, "[" + " " * 200_000), (parsing._BRACKET, "[" + "\t" * 200_000 + "]"),
                  (parsing._NAME_STAMP, "A" + " " * 200_000 + "z"), (parsing._EDITED, "1" + " " * 200_000), (parsing._TRAIL_MEDIA, "1" + " " * 200_000), (filetypes._FORMAT_NOISE, "1" + "[" * 200_000)):
        t0 = time.time(); rx.match(s); rx.search(s)
        assert time.time() - t0 < 0.5, (rx.pattern[:40], s[:20])


ADVERSARIAL = [" ", "\t", "\u3000", "-", "0", ":", "[", "a", "1 ", "[ "]


def test_no_pattern_of_the_reader_goes_slow_on_50000_characters_of_one_kind():
    """Every compiled pattern of parsing.py, headings.py and filetypes.py, used with match and with search (the reader uses some only with fullmatch or on short names: that is stricter than it needs to be)."""
    import re
    pats = [(f"{m.__name__}.{n}", p) for m in (parsing, headings, filetypes) for n, p in vars(m).items() if isinstance(p, re.Pattern) and isinstance(p.pattern, str)]          # (the two patterns that look for words inside a file of bytes work on bytes: filetypes._RUN_ASCII and _RUN_UTF16)
    assert len(pats) > 40
    slow = []
    for filler in ADVERSARIAL:
        for prefix in ("", "[", "14:05:00 From a", "12/03/2024, 14:05 - ", "Ann (", "1"):
            s = prefix + filler * (50_000 // len(filler)) + "x"
            for name, p in pats:
                t0 = time.time(); p.match(s); p.search(s)
                if time.time() - t0 > 0.5: slow.append((name, prefix, filler))
    assert not slow, slow[:5]


def test_zoom_and_bracketed_lines_are_still_read():
    zoom = "14:05:00 From  Ann Smith : Hi all\n14:05:20\tFrom Ben Jones to Everyone:\tHello Ann\n14:06:10 From Ann Smith : How is the sound?\n14:06:40 From Ben Jones : Fine\n"
    p = parse(zoom.encode(), "chat.txt"); assert who_count(p) == {"Ann Smith": 2, "Ben Jones": 2}
    slack = "[15-Mar-24 02:05 PM] Ann: hi\n[15-Mar-24 02:06 PM] Ben: hello\n[15-Mar-24 02:07 PM] Ann: ok\n"
    assert who_count(parse(slack.encode(), "chat.txt")) == {"Ann": 2, "Ben": 1}


def test_a_line_is_cut_at_line_max_and_nothing_that_is_kept_is_lost():
    assert parsing.LINE_MAX == parsing.config.MAX_TEXT_CHARS + 600
    lines, cut = parsing._tail_lines("a\n" + "b" * 1_000_000 + "\nc"); assert [len(l) for l in lines] == [1, parsing.LINE_MAX, 1] and not cut
    long = "x" * 900_000 + " <This message was edited>"
    p = parse(f"Ann: hello\nBen: {long}\nAnn: ok\nBen: fine\n".encode(), "c.txt")
    assert [len(m["text"]) for m in p.messages] == [5, parsing.config.MAX_TEXT_CHARS, 2, 4] and p.messages[1]["text"] == "x" * parsing.config.MAX_TEXT_CHARS and p.messages[1].get("pasted") in (None, True)
    p2 = parse((f"Ann: hello\nBen: {'y' * 3000} <This message was edited>\nAnn: ok\n").encode(), "c.txt"); assert p2.messages[1]["text"] == "y" * 3000          # a short message still loses the mark


def test_hostile_files_made_of_many_long_lines_end_fast():
    for raw in (("hello there\n" + ("[" + " " * 4000 + "\n") * 2000).encode(), ("hello there\nhow are you\n" + ("14:05:00 From a" + " " * 4000 + "x\n") * 2000).encode(), (" " * 9_000_000).encode(), ("hello\n" + ("\t" * 400 + "\n") * 20000).encode()):
        t0 = time.time()
        try: parse(raw, "x.txt")
        except Unreadable: pass
        assert time.time() - t0 < 2.0


def test_the_server_keeps_answering_after_a_hostile_line(client):
    raw = ("Hello there\nHow are you\nFine thanks\n14:05:00 From a" + " " * 200_000 + "x\n").encode(); t0 = time.time()
    r = post(client, raw); assert r.status_code in (200, 422) and time.time() - t0 < 2.0
    r = client.get("/api/options"); assert r.status_code == 200 and time.time() - t0 < 3.0
    r = post(client, ("[" + " " * 200_000 + "\nAnn: hi\nBen: hello\n").encode()); assert r.status_code in (200, 422) and time.time() - t0 < 4.0


def test_a_sender_in_a_mail_and_the_first_line_of_a_table_cannot_be_slow():
    mail = "From: " + " " * 300_000 + "x\nDate: Tue, 12 Mar 2024 10:00:00 +0000\n\nhello there\n\nFrom: Ben <b@x.com>\nDate: Tue, 12 Mar 2024 11:00:00 +0000\n\nok\n"
    csv_text = "Sender,Message,Time\n" + "Ann," + '"' + " " * 300_000 + '"' + ",2024-03-12 10:00\nBen,ok,2024-03-12 10:01\n"
    head = "a," * 300_000 + "\nAnn,hi\n"
    for raw in (mail, csv_text, head):
        t0 = time.time()
        try: parse(raw.encode(), "x.txt")
        except Unreadable: pass
        assert time.time() - t0 < 1.0


# ---- 2 real groups of short, plain facts are read (RF2-01) --------------------------------------------------------------------------------------------------------------------------------------

DRY_HAND = {
    "incident": "Maya: API latency is up since 09:40\nJoel: Database CPU at 92 percent\nSana: Deploy 4417 went out at 09:31\nPete: Rolling back now\nLin: Rollback complete, latency normal\nMaya: Postmortem tomorrow 10:00\n",
    "building": "Mr Bright: Lift is out of order\nMs Chan: Heating works on floors 1 to 3\nMr Dube: Roof repair starts Monday\nMrs Ek: Water off Thursday 9 to 12\nMs Fox: Fire drill next week\n",
    "scores": "Leo: Full time, 2-1 to us\nRavi: Man of the match was Sam\nSam: Two assists\nNico: Next fixture is Sunday at 11\nBea: Kit needs washing before then\nLeo: Pitch is booked until 1\n",
    "kitchen": "Tom: Fridge cleanout is Friday\nUna: Dishwasher is broken again\nVal: Coffee beans are low\nWes: New kettle arrived\nXena: Microwave is fixed\n",
    "polish": "Agnieszka: Dostawa jest o 9:30\nBartek: Spotkanie przesuniete na piatek\nCelina: Faktura 128 oplacona\nDawid: Klucze sa u portiera\nEwa: Winda nie dziala od rana\nBartek: Paczka czeka w punkcie\n",
    "spanish": "Alba: La reunion es a las 5\nBruno: El paquete llega el jueves\nCarmen: La factura 128 esta pagada\nDiego: Las llaves estan con el portero\nElena: El ascensor no funciona\n",
    "german": "Anke: Lieferung kommt um 9\nBernd: Termin auf Freitag verschoben\nClara: Rechnung 128 ist bezahlt\nDieter: Schluessel liegen beim Hausmeister\nElke: Aufzug ist ausser Betrieb\nAnke: Elternabend um 18 Uhr\n",
    "french": "Amelie: La livraison arrive a 9 h\nBruno: Reunion deplacee a vendredi\nChloe: Facture 128 payee\nDidier: Les cles sont chez le gardien\nElodie: L'ascenseur est en panne\n",
    "garden": "Flora: Tomatoes are ripe\nBasil: Frost warning tonight\nHazel: Compost bin is full\nRowan: Seed order arrived\nFlora: Hose is leaking at the tap\nBasil: Plot 12 has been weeded\n",
    "delivery": "Kofi: Pallet 12 is at gate 3\nInes: Truck 7 is 20 minutes out\nTobias: Van 2 has a flat tyre\nLena: Route B is closed at the bridge\nAhmed: Customer moved the slot to 14:00\n",
    "dispatch": "Control: Unit 4 respond to Elm Street\nUnit 4: On my way\nUnit 7: Standing by\nUnit 9: Arriving in two minutes\nControl: Copy\nControl: Thanks all\n",
    "school": "Helen: Bake sale is on the 14th\nRaj: Library books due Friday\nInes: Early dismissal at 1:30 on Wednesday\nTomas: Bus 12 runs 10 minutes late today\nWendy: Parent evening starts at 6\nRaj: School photos are on the 20th\n",
}


@pytest.mark.parametrize("label", sorted(DRY_HAND))
def test_a_real_group_of_short_plain_facts_is_read_and_every_person_is_kept(label):
    text = DRY_HAND[label]; truth: dict = {}
    for l in text.strip().split("\n"): truth[l.split(": ", 1)[0]] = truth.get(l.split(": ", 1)[0], 0) + 1
    p = parse(text.encode(), "chat.txt"); assert who_count(p) == truth and p.format == "plain"          # (the warning "Some names may be headings" is fine; a refusal is not)


FACTS = ["API latency is up since 09:40", "Database CPU at 92 percent", "Deploy 4417 went out at 09:31", "Rolling back now", "Postmortem tomorrow 10:00", "Disk at 81 percent on node 3", "Queue length is 4200", "Cache hit rate 94 percent",
         "Cert expires on the 3rd", "Build 982 failed on tests", "Hotfix is merged", "Backup finished at 02:10", "Staging is green", "Bake sale is on the 14th", "Library books due Friday", "Lift is out of order", "Roof repair starts Monday",
         "Water off Thursday 9 to 12", "Next fixture is Sunday at 11", "Kit needs washing before then", "Truck 7 is 20 minutes out", "Route B is closed at the bridge", "Dentist on Tuesday at 4", "Flight lands at 18:40", "Frost warning tonight"]
FIRST = "Ann Ben Cara Dan Eve Finn Gus Hana Ivy Jon Kai Lena Mia Noah Omar Pia Quinn Rita Sam Tess Uma Vic Wes Xena Yara Zed Agnieszka Bartek Celina Dawid Ewa Filip Alba Bruno Carmen Diego Elena Anke Bernd Clara Amelie Chloe Hugo Marco Giulia Luca".split()


def test_random_groups_of_four_to_eight_people_who_write_once_or_twice_are_never_refused():
    rnd = random.Random(31); wrong = []; refused = 0
    for k in range(120):
        cast = rnd.sample(FIRST, rnd.choice([4, 5, 5, 6, 6, 7, 8])); seq = list(cast) + [n for n in cast if rnd.random() < 0.3]; rnd.shuffle(seq)
        for i in range(1, len(seq)):
            if seq[i] == seq[i - 1]: seq[i], seq[(i + 2) % len(seq)] = seq[(i + 2) % len(seq)], seq[i]
        if any(seq[i] == seq[i - 1] for i in range(1, len(seq))): continue
        truth: dict = {}
        for n in seq: truth[n] = truth.get(n, 0) + 1
        text = "".join(f"{n}: {rnd.choice(FACTS)}\n" for n in seq)
        try: p = parse(text.encode(), "c.txt")
        except Unreadable: refused += 1; continue
        if who_count(p) != truth: wrong.append((k, who_count(p), truth))
    assert refused == 0 and not wrong, (refused, wrong[:2])          # (before: about 3 of 10 such chats were refused as "headings")


def test_the_once_rule_says_yes_only_for_headings_or_bare_values_and_maybe_for_people():
    five = ("Maya", "Joel", "Sana", "Pete", "Lin"); plain = [(n, t) for n, t in zip(five, ("API latency is up", "Database CPU at 92 percent", "Deploy went out", "Rolling back now", "Rollback complete"))]
    assert headings.verdict(plain) == "maybe"                                                                             # five names that are names, each once, nobody talking: read, with the warning
    assert headings.verdict(plain[:4]) == "maybe"                                                                         # and four
    assert headings.verdict([(n, "x y") for n in ("Recipe", "Serves", "Milk", "Bread", "Eggs")]) == "yes"                # a heading among the names: a list
    assert headings.verdict([("Recipe", "x y")] + [(n, "x y") for n in ("Milk", "Bread", "Eggs", "Butter")]) == "yes" and headings.verdict([("Unit 4", "x y")] + [(n, "x y") for n in ("Milk", "Bread", "Eggs", "Butter")]) == "maybe"   # ("Unit 4" is a name)
    assert headings.verdict([(n, t) for n, t in zip(("Milk", "Bread", "Eggs", "Butter", "Apples"), ("2", "1", "12", "$3.50", "6"))]) == "yes"          # nearly all texts are bare numbers
    assert headings.verdict([(n, t) for n, t in zip(("Milk", "Bread", "Eggs", "Butter", "Apples"), ("2", "1", "12", "$3.50", "some"))]) == "yes"
    assert headings.verdict([(n, "x y") for n in ("Added", "Fixed", "Changed", "Removed")]) == "yes"                       # headings stay refused (the label rule)
    assert headings.verdict([("Cara", "Pizza?"), ("Dan", "Sure")] + [(n, "ok") for n in ("Eve", "Finn", "Gus")]) in ("", "maybe")


DOCS_NOW_WARNED = {          # documents the second wave refused; their names are ordinary words, so the shape alone cannot tell them from a real group: they are read, with the warning, never silently
    "bibliography": "Smith, J.: Learning to Code, Oxford University Press, 2019.\nJones, B.: A History of Maps, Penguin, 2015.\nWhite, C.: The Garden Year, Bloomsbury, 2021.\nBrown, D.: Notes on Rivers, Faber, 2010.\n",
    "glossary": "Algorithm: A set of steps for solving a problem.\nBrowser: A program for viewing web pages.\nCache: A place where data is stored for quick access.\nDomain: The name of a website, such as example.com.\nEncryption: A way of hiding data so only the right people can read it.\n",
    "packing list": "Clothes: 3 shirts, 2 trousers, jacket\nToiletries: toothbrush, shampoo\nDocuments: passport, tickets\nElectronics: phone, charger, camera\nMisc: sunglasses, book\n",
    "team roster": "Manager: Ann Smith\nDeveloper: Ben Jones\nDesigner: Cara White\nTester: Dev Patel\nWriter: Elif Kaya\n",
    "five names that write once": "Milk: whole\nBread: rye\nEggs: free range\nButter: salted\nApples: green\n",
    "a status list of five people": "Dana: Standup moved to 10\nMarcus: Noted\nPriya: Slides attached\nLena: Reviewing now\nTom: Build is green\n",
}


@pytest.mark.parametrize("label", sorted(DOCS_NOW_WARNED))
def test_a_document_without_headings_in_its_names_is_read_with_the_warning_never_silently(label):
    try: p = parse(DOCS_NOW_WARNED[label].encode(), "x.txt")
    except Unreadable as e: assert str(e) == M.NOT_A_CHAT_HEADINGS; return
    assert warned_headings(p), label


DOCS_STILL_REFUSED = {
    "price list": "Milk: 1.20\nBread: 2.50\nEggs: 3.10\nButter: 2.80\nCheese: 4.00\nApples: 1.90\n",
    "recipe": "Recipe: Pancakes\nServes: 4\nPrep time: 10 minutes\nMethod: mix everything and fry in a pan\nTip: serve with fruit\n",
    "invoice": "Invoice: 2024-118\nCustomer: Orbit Ltd\nAmount: 450.00\nDue: 30 April\nStatus: open\n",
    "changelog": "Added: dark mode\nFixed: crash on start\nChanged: login layout\nRemoved: old API\nFixed: typo in menu\n",
    "test report": "PASS: login\nPASS: signup\nFAIL: logout\nSKIP: export\nPASS: search\n",
}


@pytest.mark.parametrize("label", sorted(DOCS_STILL_REFUSED))
def test_a_document_with_headings_or_numbers_for_values_is_still_refused(label):
    assert str(refusal(DOCS_STILL_REFUSED[label].encode())) == M.NOT_A_CHAT_HEADINGS


# ---- 3 a list or an invite that one person posts (RF2-02) ------------------------------------------------------------------------------------------------------------------------------------

LISTS = [
    ("invite", ["Event: Mira's birthday", "When: Saturday 7pm", "Where: 12 Elm Street", "Bring: snacks or a drink", "RSVP: reply here"]),
    ("wifi", ["Wifi: GuestNet", "Password: summer2024", "Parking: level 2", "Check-in: after 3pm"]),
    ("trip", ["Departs: 08:10 from platform 2", "Arrives: 11:45", "Seat: 14C", "Gate: B7"]),
    ("proscons", ["Pros: cheap and close", "Cons: noisy at night"]),
    ("options", ["Option A: Friday dinner", "Option B: Saturday lunch", "Option C: Sunday brunch"]),
    ("venue", ["Venue: Blue Hall", "Start: 6pm", "End: 11pm", "Dress code: smart casual"]),
    ("flight", ["Flight: LH 400", "Terminal: 2", "Boarding: 17:20", "Baggage: 1 piece"]),
    ("spanish", ["Evento: cumple de Marta", "Cuando: sabado a las 7", "Donde: calle Olmo 12", "Trae: algo de beber", "Confirma: responde aqui"]),
    ("german", ["Treffpunkt: Bahnhof", "Abfahrt: 8 Uhr", "Rueckkehr: gegen 18 Uhr", "Mitbringen: Sonnencreme"]),
    ("french", ["Date: samedi", "Heure: 19 h", "Lieu: salle des fetes", "Tarif: 5 euros", "Contact: Luc"]),
    ("meeting", ["Agenda: budget and hiring", "Attendees: Ann, Dan, Eve", "Location: room 5", "Dial-in: 555 0142"]),
    ("rental", ["Available: from 1 June", "Bedrooms: 2", "Pets: allowed", "Deposit: one month"]),
    ("shopping", ["Eggs: 6", "Butter: 250 g", "Bread: 2 loaves", "Milk: 3 litres"]),
    ("camping", ["Tent: 2 person", "Stove: gas", "Water: 3 litres", "Torch: yes"]),
    ("budget", ["Rent: 700", "Food: 250", "Transport: 60", "Fun: 80"]),
    ("birthday", ["Occasion: Eva turns 30", "Time: 6pm sharp", "Address: 14 Birch Road", "Gift ideas: books or plants", "Contact: ring me"]),
    ("lost pet", ["Breed: tabby", "Colour: grey with white paws", "Last seen: Oak Street", "Phone: 555 0199"]),
    ("concert", ["Band: The Lanterns", "Doors: 7pm", "Tickets: 25 each", "Venue: the Dome"]),
    ("ski", ["Resort: Alpe Verde", "Lodging: chalet 4", "Lift pass: 3 days", "Rental: skis at the hut"]),
    ("visa", ["Passport: valid to 2027", "Photo: two copies", "Fee: 60 pounds", "Interview: 3 June"]),
    # written later, with other words (wave 3, files_parse): 16 of 25 and 24 of 26 fresh lists of this kind were kept inside the message after the word lists had been widened once; see the README numbers
    ("yard sale", ["Furniture: sofa and two chairs", "Books: about 80", "Clothes: kids sizes", "Open: 8 to 2"]),
    ("babysitter", ["Bedtime: 8pm", "Allergies: peanuts", "Doctor: Dr Roy 555 0102", "Snacks: fruit only"]),
    ("road trip", ["Route: via the coast", "Stops: Brighton and Dover", "Fuel: fill up at Dover", "Playlist: shared link"]),
    ("house rules", ["Quiet: after 10pm", "Guests: tell us first", "Laundry: Tuesday and Friday", "Bins: Monday night"]),
    ("workshop", ["Topic: pottery basics", "Level: beginners", "Length: 3 hours", "Price: 40 pounds", "Spots: 12"]),
    ("german flea market", ["Wann: Samstag 9 bis 14 Uhr", "Wo: Schulhof", "Stand: 5 Euro", "Aufbau: ab 8 Uhr", "Kontakt: Frau Bauer"]),
    ("italian dinner", ["Quando: venerdi sera", "Dove: da Mario", "Menu: pesce", "Prezzo: 30 euro", "Prenotare: entro giovedi"]),
    ("study group", ["Subject: biology", "Chapter: 7", "Location: library", "Bring: notes"]),
    ("online class", ["Link: in the group", "Code: 4455", "Host: Ms Kim", "Recording: yes", "Length: 1 hour"]),
    ("tournament", ["Teams: eight", "Format: knockout", "Pitch: north field", "Kickoff: 10am", "Referees: two"]),
    ("polish meeting", ["Temat: zebranie rodzicow", "Godzina: 18", "Sala: 4", "Czas: 45 minut"]),
]


def chat_with_list(items, intro="Details below", before=True):
    pre = ["Ben: Anyone free this week", "Ann: Yes, listen"] if before else []
    return "\n".join(pre + [f"Ann: {intro}"] + items + ["Ben: Count me in", "Cara: I will be there", "Ann: Great", "Ben: Can I bring a plus one?", "Cara: Sure"]) + "\n"


@pytest.mark.parametrize("label,items", LISTS, ids=[l for l, _ in LISTS])
def test_the_lines_of_a_list_one_person_posts_stay_inside_the_message_and_are_counted(label, items):
    p = parse(chat_with_list(items).encode(), "c.txt")
    assert set(who_count(p)) == {"Ann", "Ben", "Cara"}, (label, who_count(p))
    first_ann = next(m for m in p.messages if m["who"] == "Ann" and "Details below" in m["text"])
    assert all(i in first_ann["text"] for i in items)                                          # every line of the list is in the message of the person who posted it
    assert M.folded_lines_note(len(items)) in p.warnings                                       # and the note counts them


def test_the_example_of_the_checker_is_read_as_three_people():
    text = "Cleo: Party time!\nEvent: Mira's birthday\nWhen: Saturday 7pm\nWhere: 12 Elm Street\nBring: snacks or a drink\nRSVP: reply here\nDev: Count me in\nEli: I will be there, bringing chips\nCleo: Yay\nDev: Can I bring a plus one?\nCleo: Sure\n"
    p = parse(text.encode(), "c.txt"); assert who_count(p) == {"Cleo": 3, "Dev": 2, "Eli": 1} and M.folded_lines_note(5) in p.warnings
    assert "Event: Mira's birthday" in p.messages[0]["text"] and "RSVP: reply here" in p.messages[0]["text"]


def test_a_list_posted_twice_in_two_messages_stays_inside_them():
    text = "Ann: Which flat should we take?\nBen: I made a list\nPros: closer to work, bigger kitchen\nCons: no balcony, noisy street\nPrice: 1450 a month\nAnn: Hmm, and the other one?\nBen: Pros: balcony, cheaper\nCons: 40 min commute\nPrice: 1300 a month\nAnn: I prefer the second\nBen: Okay let us visit it on Saturday\n"
    p = parse(text.encode(), "c.txt"); assert who_count(p) == {"Ann": 3, "Ben": 3} and M.folded_lines_note(5) in p.warnings


RUNS = [          # different people who each write one short line, one after the other: they stay people
    ("potluck", "Potluck on Friday, tell me what you bring", ["Chips", "Drinks", "Cake"]), ("poll", "Pick a day for the trip", ["Friday", "Saturday", "Saturday"]), ("scores", "Final scores please", ["2-1", "3-3", "0-1"]),
    ("intro", "Welcome to the group", ["Hello I am a nurse", "Hi from Leeds", "Hey, teacher here"]), ("here", "Who is here", ["Here", "Here", "Late"]), ("venue", "Vote on the venue", ["Hall", "Pub", "Hall"]),
    ("sizes", "T-shirt sizes", ["M", "L", "S"]), ("eta", "ETAs", ["10 min", "5 min", "20 min"]), ("numbers", "Reply with number of slices", ["2", "3", "2", "1", "4", "2", "3", "2"]),
    ("times", "Arrival times", ["17:30", "18:00", "18:15", "19:00"]), ("cities", "Where do you live", ["Leeds", "Oslo", "Rome"]), ("colours", "Pick a colour", ["Red", "Blue", "Green", "Blue"]),
]


@pytest.mark.parametrize("label,intro,answers", RUNS, ids=[r[0] for r in RUNS])
def test_people_who_answer_one_after_the_other_are_not_a_list(label, intro, answers):
    cast = ["Bo", "Cy", "Di", "El", "Fy", "Gu", "Hy", "Ik"][:len(answers)]
    text = "Ann: Morning\nZed: Morning, all set\nAnn: " + intro + "\n" + "".join(f"{n}: {a}\n" for n, a in zip(cast, answers)) + "Ann: Great, thanks\nZed: Good\n"
    p = parse(text.encode(), "c.txt"); assert set(cast) <= set(who_count(p)) and not noted(p)          # every one of them is a person, and nothing was kept inside a message


def test_the_list_rule_needs_a_speaker_above_and_headings_in_the_names():
    only = "Event: Mira's birthday\nWhen: Saturday 7pm\nWhere: 12 Elm Street\n"
    p = parse((only + "Ann: hi\nBen: hello\nAnn: ok\nBen: fine\nAnn: see you\nBen: bye\nAnn: later\nBen: ok\n").encode(), "c.txt")
    assert M.folded_lines_note(3) not in p.warnings and all("Event:" not in m["text"] and "When:" not in m["text"] for m in p.messages) and set(who_count(p)) == {"Ann", "Ben"}          # nothing above the list: nobody posted it
    assert not headings.list_run(["Ben", "Cara"]) and headings.list_run(["When", "Where"]) and not headings.list_run(["When"]) and not headings.list_run(["When", "Ben", "Cara", "Dan"]) and headings.list_run(["Eggs", "Butter", "Bread"])
    assert headings.fieldish("Option B") and headings.fieldish("Dress code") and headings.fieldish("Pros") and not headings.fieldish("Unit 4") and not headings.fieldish("Ward B") and not headings.fieldish("Ben")


def test_a_person_called_like_a_heading_who_writes_often_is_never_folded():
    lines = [("Ann", "Plans"), ("Support", "yes"), ("Ben", "ok"), ("Support", "no way"), ("Support", "got it"), ("Cara", "lol"), ("Support", "yes"), ("Ann", "7"), ("Support", "7")]
    p = parse(("".join(f"{w}: {t}\n" for w, t in lines)).encode(), "c.txt"); assert who_count(p)["Support"] == 5


# ---- 4 documents read silently as chats of made-up people (RF2-03) -------------------------------------------------------------------------------------------------------------------------

SCHEMAS = [["Make", "Mileage", "Engine", "Gearbox"], ["Species", "Habitat", "Diet"], ["Planet", "Moons", "Radius"], ["Cheese", "Milk", "Aged"], ["Peak", "Elevation", "Range", "First ascent"], ["Ship", "Tonnage", "Launched"],
           ["Painting", "Painter", "Museum"], ["Employee", "Dept", "Salary"], ["Gene", "Chromosome", "Protein"], ["Trail", "Length", "Difficulty", "Dogs"], ["Tool", "Voltage", "Warranty"], ["Wine", "Region", "Vintage"],
           ["Camera", "Sensor", "Weight"], ["Bus", "Departs", "Arrives", "Platform"], ["Poet", "Born", "Famous poem"], ["Cat", "Age", "Vaccines"], ["Rezept", "Dauer", "Portionen"], ["Producto", "Precio", "Cantidad"],
           ["Produit", "Prix", "Stock"], ["Produkt", "Cena", "Ilosc"], ["Artikel", "Preis", "Menge"], ["Product", "Price", "Stock"], ["Song", "Artist", "Album"], ["Title", "Director", "Year"]]
VALUES = ["alpha", "beta", "12", "340", "red", "blue", "north", "south", "2019", "1.5 kg", "high", "low", "yes", "no", "24.90", "139.00", "12 March", "Tuesday", "small", "large", "Toyota", "Ola Berg", "Mars", "Rioja"]


@pytest.mark.parametrize("fields", SCHEMAS, ids=["+".join(f)[:30] for f in SCHEMAS])
def test_a_list_of_records_is_never_read_silently_as_people(fields):
    rnd = random.Random(sum(map(len, fields))); text = "".join(f"{f}: {rnd.choice(VALUES)}\n" for _ in range(rnd.choice([3, 4, 6])) for f in fields)
    try: p = parse(text.encode(), "r.txt")
    except Unreadable as e: assert str(e) == M.NOT_A_CHAT_HEADINGS; return
    assert warned_headings(p)


HEADINGS3 = [["Setup", "Usage", "Troubleshooting"], ["Ingredients", "Method", "Tips"], ["Zutaten", "Zubereitung", "Tipp"], ["Ingredientes", "Preparacion", "Consejos"], ["Skladniki", "Przygotowanie", "Uwagi"],
             ["Ingredienti", "Procedimento", "Consigli"], ["Ingrediënten", "Bereiding", "Tip"], ["Beredning", "Tillbehor", "Servering"], ["Pros", "Cons", "Verdict"], ["Before", "During", "After"], ["Goal", "Plan", "Risks"],
             ["Symptoms", "Causes", "Treatment"], ["Mission", "Vision", "Values"], ["Warmup", "Workout", "Cooldown"], ["Mix", "Bake", "Serve"], ["Arrival", "Check in", "Departure"], ["Entrada", "Plato principal", "Postre"],
             ["Vorspeise", "Hauptgang", "Nachtisch"], ["Install", "Run", "Configure", "License"], ["Overview", "Rules", "Contact"]]
BODY = ["Run the installer and wait.", "Press the green button.", "See the log folder for errors.", "Stir for five minutes.", "Keep it cool and dry.", "Use a large bowl.", "Check twice before you leave."]


@pytest.mark.parametrize("heads", HEADINGS3, ids=["+".join(h)[:30] for h in HEADINGS3])
@pytest.mark.parametrize("style", ["own line", "inline"])
def test_a_short_document_with_three_headings_is_never_read_silently_as_people(heads, style):
    rnd = random.Random(len("".join(heads))); text = "".join((f"{h}:\n{rnd.choice(BODY)}\n" if style == "own line" else f"{h}: {rnd.choice(BODY)}\n") for h in heads)
    try: p = parse(text.encode(), "d.txt")
    except Unreadable as e: assert str(e) == M.NOT_A_CHAT_HEADINGS; return
    assert warned_headings(p)


def test_flashcards_and_the_order_of_records_are_seen():
    assert headings.verdict([("Q", "Capital of France?"), ("A", "Paris")] * 3) in ("yes", "maybe") and headings.verdict([("Question", "Why?"), ("Answer", "Because")] * 3) in ("yes", "maybe")
    assert headings.fixed_order(list("abcabcab")) and headings.fixed_order(list("abcdabdabcd")) and not headings.fixed_order(list("abcbab")) and not headings.fixed_order(list("ababab")) and not headings.fixed_order(list("abc"))
    assert headings.verdict([(n, "x") for n in ("Alpha", "Bravo", "Charlie")] * 4) == "maybe" and headings.verdict([(n, "x") for n in ("Make", "Mileage", "Engine")] * 4) == "yes" and headings.verdict([("Setup", "x"), ("Usage", "y"), ("Troubleshooting", "z")]) == "maybe"
    for q, a in (("Q", "A"), ("q", "a")):
        p = parse(f"{q}: Capital of France?\n{a}: Paris\n{q}: Largest planet?\n{a}: Jupiter\n{q}: H2O is?\n{a}: Water\n".encode(), "f.txt"); assert warned_headings(p)


def test_real_chats_that_look_a_little_like_it_are_still_read_without_a_warning():
    for text in ("Ann: Hi, are you coming tonight?\nBen: Yes, at eight.\nCara: Great, see you there.\nAnn: Bring the book please.\nBen: Will do!\n",
                 "Ann: Who is bringing the cake?\nBen: I can do that\nCara: I will bring drinks\nAnn: Perfect, thanks both\nBen: See you at six\nCara: See you\n",
                 "Ann: Morning\nBen: Morning!\nCara: Hi all\nAnn: Ready?\nBen: Yes\nCara: Ok\n"):
        p = parse(text.encode(), "c.txt"); assert not warned_headings(p) and len(who_count(p)) == 3


# ---- 5 a person who writes one line (RF2-05) -------------------------------------------------------------------------------------------------------------------------------------------------------

ONE_LINE = ["An Nguyen", "Or Katz", "So Yeon", "Hi Jun", "Yes Man", "Ok Kim", "The Rock", "The Boss", "The Don", "J.R.", "T.J.", "B.J.", "A.J.", "J.K.", "Dr. Ito", "Mr Bright", "Mrs Lee", "Ms. Fox", "Info", "Trace", "Alert", "Notice", "Debug",
            "Warn", "Error Pat", "Alert Level 2", "Maria de los Angeles Garcia", "Jose Luis Rodriguez Zapatero", "Ana Maria da Silva Santos", "Jan van der Berg", "Mary Jane Watson", "Anne-Marie", "O'Neil", "D'Angelo", "McDonald",
            "Big Mike", "Little Sue", "Mom", "Dad", "Coach", "Nurse Kay", "Chef Marco", "kira", "xX_Hilde_Xx", "gamer_99", "ZED", "Bob (work)", "Agent (Sarah)", "[Team] Rogue", "李雷", "田中 太郎", "Иван", "Ольга Петрова", "محمد", "שרה",
            "Ünal", "Zoë", "Łukasz", "Sinéad", "Nguyen Van An", "Kim Min Jun", "Aarav Shah", "Omar bin Khalid", "Ali", "Bo", "Z", "K2", "R2D2", "Ms Piggy", "Sir Lancelot", "Santa", "Anna K.", "John F. Kennedy", "A. B. Cooper", "Prof X", "Mr T",
            "Dear Abby", "Hello Kitty", "Hey Arnold", "Yes Yes", "No No", "Maybe Baby", "Because Max", "And Andy", "But Beth", "So What", "Or Else", "An Idea", "The End", "A Team", "As One", "If Lee", "Class Rep", "For Sale"]


@pytest.mark.parametrize("name", ONE_LINE)
def test_a_person_who_writes_one_line_is_a_person_or_the_note_says_a_line_was_kept_inside_a_message(name):
    base = ["Ann: Are we still on for Friday?", "Ben: Yes, seven o'clock", "Cara: I can bring dessert", "Ann: Perfect, thank you", "Ben: Do we need to book?", f"{name}: Table for five is fine by me", "Cara: I will call them tomorrow", "Ann: Great", "Ben: Thanks Cara", "Cara: No problem"]
    p = parse(("\n".join(base) + "\n").encode(), "c.txt"); who = who_count(p)
    assert name in who or noted(p), name
    assert {"Ann", "Ben", "Cara"} <= set(who)
    if name in who: assert sum(who.values()) == 10                                                      # a person: the line is her own message
    else: assert sum(who.values()) == 9                                                                # kept inside the message before it: said in the note


SENTENCE_STARTS = ["Here is the plan", "As you said", "Thanks for this", "See below", "Long story short", "To be honest", "Just so you know", "The problem is this", "The reason", "Because of that", "Sorry about that", "One more thing", "In short"]


@pytest.mark.parametrize("start", SENTENCE_STARTS)
def test_the_start_of_a_sentence_is_not_made_a_person(start):
    base = ["Ann: Are we still on for Friday?", "Ben: Yes, seven o'clock", f"{start}: the table is at seven and we need five seats", "Cara: I can bring dessert", "Ann: Perfect, thank you", "Ben: Great"]
    p = parse(("\n".join(base) + "\n").encode(), "c.txt"); assert set(who_count(p)) == {"Ann", "Ben", "Cara"}


def test_what_could_be_a_person_is_counted_and_a_sentence_is_not():
    for n in ("An Nguyen", "The Boss", "Hi Jun", "J.R.", "T.J.", "Info", "Trace", "Alert", "María José García López", "Jose Luis Rodriguez Zapatero", "Anna K.", "If Lee", "Class Rep"): assert headings.could_be_person(n), n
    for n in ("Here is the plan", "As you said", "Dear all", "Hi everyone", "The plan is", "def main(x)", "x == 1", "Thanks.", "Ok?", "What now!", "Long story short", "Maria de los Angeles Garcia Lopez Perez"): assert not headings.could_be_person(n), n
    for n in ("J.R.", "T.J.", "Anna K.", "Jan van der Berg", "Maria de los Angeles Garcia", "Dr. Ito", "Mary Jane Watson"): assert headings.person_like(n), n
    assert not headings.person_like("Jose Luis Rodriguez Zapatero") and not headings.person_like("Meeting Notes From Today") and headings.could_be_person("Meeting Notes From Today")          # four words without a part like "de": counted in the note, not made a person
    assert not headings.person_like("Thanks.") and not headings.person_like("Info") and not headings.person_like("The Boss")


# ---- 6 the 12-hour mark of any language (V2-RF12) ----------------------------------------------------------------------------------------------------------------------------------------------

MARKS = {"Hebrew": ('לפנה"צ', 'אחה"צ'), "Vietnamese": ("SA", "CH"), "Thai": ("ก่อนเที่ยง", "หลังเที่ยง"), "Hindi": ("पूर्वाह्न", "अपराह्न"), "Persian": ("ق.ظ", "ب.ظ"), "Urdu": ("صبح", "شام"), "Japanese": ("午前", "午後"),
         "Chinese": ("上午", "下午"), "Korean": ("오전", "오후"), "Czech": ("dop.", "odp."), "Polish": ("przed poł.", "po poł."), "Greek": ("π.μ.", "μ.μ."), "Hungarian": ("de.", "du."), "Arabic": ("ص", "م"), "Portuguese": ("da manhã", "da tarde"),
         "Slovak": ("dopoludnia", "popoludní"), "Finnish": ("ap.", "ip."), "Swedish": ("fm", "em"), "Ukrainian": ("дп", "пп"), "Bulgarian": ("пр.об.", "сл.об."), "Filipino": ("NU", "NH"), "Malay": ("PG", "PTG"), "Swahili": ("asubuhi", "jioni"),
         "Turkish": ("ÖÖ", "ÖS"), "Indonesian": ("pagi", "sore"), "Russian": ("утра", "вечера"), "Lithuanian": ("priešpiet", "popiet"), "Latvian": ("priekšpusdienā", "pēcpusdienā"), "Icelandic": ("f.h.", "e.h."), "Croatian": ("prijepodne", "poslijepodne"),
         "Georgian": ("დილის", "საღამოს"), "Armenian": ("առավոտյան", "երեկոյան"), "Bengali": ("পূর্বাহ্ণ", "অপরাহ্ণ"), "Tamil": ("முற்பகல்", "பிற்பகல்"), "Telugu": ("ఉదయం", "సాయంత్రం"), "Burmese": ("နံနက်", "ညနေ"), "Khmer": ("ព្រឹក", "ល្ងាច"),
         "Amharic": ("ጥዋት", "ከሰዓት"), "Macedonian": ("претпладне", "попладне"), "Welsh": ("yb", "yh")}
STYLES = {"android": "15/03/2024, {t} {m} - {n}: {x}", "android US": "3/15/24, {t} {m} - {n}: {x}", "iphone": "[15/03/2024, {t}:07 {m}] {n}: {x}", "iphone US": "[3/15/24, {t}:07 {m}] {n}: {x}", "web": "[{t} {m}, 15/03/2024] {n}: {x}"}
ROWS = [("2:05", "Ann", "Are you coming?"), ("2:07", "Ben", "Yes I am."), ("3:15", "Ann", "Bring the table."), ("3:20", "Ben", "Ok.")]


@pytest.mark.parametrize("language", sorted(MARKS))
@pytest.mark.parametrize("style", sorted(STYLES))
def test_the_12_hour_mark_of_a_phone_is_never_part_of_a_name(language, style):
    mark = MARKS[language][1]; text = "\n".join(STYLES[style].format(t=t, m=mark, n=n, x=x) for t, n, x in ROWS) + "\n"
    try: p = parse(text.encode(), "c.txt")
    except Unreadable as e: assert str(e) == M.DATES_NOT_READ; return
    assert set(who_count(p)) == {"Ann", "Ben"}


def test_the_marks_of_a_whole_day_in_one_file_are_not_names_either():
    for language, (am, pm) in MARKS.items():
        rows = [("9:05", am, "Ann", "Are you coming?"), ("9:07", am, "Ben", "Yes I am."), ("10:12", am, "Ann", "Great."), ("2:05", pm, "Ann", "Bring the table."), ("2:20", pm, "Ben", "Ok.")]
        text = "\n".join(f"15/03/2024, {t} {m} - {n}: {x}" for t, m, n, x in rows) + "\n"
        try: p = parse(text.encode(), "c.txt")
        except Unreadable as e: assert str(e) == M.DATES_NOT_READ, language; continue
        assert set(who_count(p)) == {"Ann", "Ben"}, language


def test_the_time_first_and_date_after_style_is_refused_with_the_dates_not_made_into_a_name():
    text = "2:05 CH, 15/03/2024 - Ann: Are you coming?\n2:07 CH, 15/03/2024 - Ben: Yes I am.\n3:15 CH, 15/03/2024 - Ann: Bring the table.\n3:20 CH, 15/03/2024 - Ben: Ok.\n"
    assert str(refusal(text.encode())) == M.DATES_NOT_READ
    assert not parsing.plausible_speaker("CH, 15/03/2024 - Ann") and not parsing.plausible_header_name("CH, 15/03/2024 - Ann") and not parsing.plausible_header_name("下午] Ann") and not parsing.plausible_header_name("odp.] Ben")
    assert parsing.plausible_header_name("[Work] Ben") and parsing.plausible_header_name("+1 416 555 0199") and parsing.plausible_header_name("Mike - Plumber") and parsing.plausible_speaker("Ann 2nd")


def test_the_12_hour_marks_the_reader_knows_are_still_read_right():
    for mark_am, mark_pm in (("AM", "PM"), ("am", "pm"), ("a.m.", "p.m."), ("a. m.", "p. m."), ("A.M.", "P.M.")):
        rows = [("9:05", mark_am, "Ann", "Hi"), ("9:07", mark_am, "Ben", "Hello"), ("2:15", mark_pm, "Ann", "Lunch?"), ("2:20", mark_pm, "Ben", "Ok")]
        for style in ("15/03/2024, {t} {m} - {n}: {x}", "3/15/24, {t} {m} - {n}: {x}", "[3/15/24, {t}:07 {m}] {n}: {x}"):
            p = parse(("\n".join(style.format(t=t, m=m, n=n, x=x) for t, m, n, x in rows) + "\n").encode(), "c.txt"); assert who_count(p) == {"Ann": 2, "Ben": 2}, (mark_am, style)
            assert [parsing.iso(m["t"])[11:16] for m in p.messages] == ["09:05", "09:07", "14:15", "14:20"], (mark_am, style)


DASH_NAMES = ["Mike - Plumber", "Mom - Home", "Dr. Smith - Dentist", "Sara - Boss", "Ola - Work", "Tom - Landlord", "Anna – Mobile", "Jan - Kowalski", "Lee - Gym", "Pat - School", "Kim - Cousin", "Rob - Car"]


@pytest.mark.parametrize("name", DASH_NAMES)
def test_a_contact_named_with_a_dash_is_still_a_name(name):
    for style in ("15/03/2024, {h}:{m} - {n}: {x}", "[15/03/2024, {h}:{m}:07] {n}: {x}"):
        rows = [("14", "05", "Felixa", "Hi, are you free?"), ("14", "07", name, "Yes, come over."), ("15", "10", "Felixa", "On my way."), ("15", "12", name, "Door is open.")]
        assert who_count(parse(("\n".join(style.format(h=h, m=m, n=n, x=x) for h, m, n, x in rows) + "\n").encode(), "c.txt")) == {"Felixa": 2, name: 2}
    rows = [("09", "05", "Felixa", "Hi"), ("09", "07", name, "Yes."), ("10", "10", "Felixa", "On my way."), ("10", "12", name, "Door is open.")]
    text = "".join(f"3/15/24, {int(h)}:{m} AM - {n}: {x}\n" for h, m, n, x in rows); assert who_count(parse(text.encode(), "c.txt")) == {"Felixa": 2, name: 2}


def test_when_every_name_has_a_dash_and_looks_like_a_first_name_it_is_still_read():
    text = "".join(f"15/03/2024, {h}:{m} - {n}: {x}\n" for h, m, n, x in [("08", "05", "Mike - Plumber", "Are you coming?"), ("08", "07", "Sara - Boss", "Yes I am."), ("09", "10", "Mike - Plumber", "Great."), ("09", "12", "Sara - Boss", "Ok.")])
    assert who_count(parse(text.encode(), "c.txt")) == {"Mike - Plumber": 2, "Sara - Boss": 2}
    assert parsing._glued_marks(["下午 - Ann", "下午 - Ben", "上午 - Ann"]) and parsing._glued_marks(["PM - Ann", "PM - Ben"]) and parsing._glued_marks(["odp.] Ann", "odp.] Ben"]) and not parsing._glued_marks(["Mike - Plumber", "Sara - Boss"])
    assert not parsing._glued_marks(["Ann", "Ben - Boss"]) and not parsing._glued_marks(["Ann - Work", "Ben", "Cara"]) and not parsing._glued_marks(["PM - Ann"])


# ---- 7 time zones (RF2-11) --------------------------------------------------------------------------------------------------------------------------------------------------------------------------

ZONES = ["UTC", "GMT", "CET", "CEST", "EET", "EEST", "WET", "BST", "IST", "MSK", "EST", "EDT", "CST", "CDT", "MST", "PST", "PDT", "AKST", "HST", "AEST", "AEDT", "NZST", "JST", "KST", "HKT", "SGT", "SAST", "UTC+2", "UTC+02:00", "GMT+1",
         "GMT+01:00", "UTC-5", "UTC+5:30", "+02:00", "+0200", "-0500", "Z"]
ZSTYLES = {"android": "15/03/2024, {h}:{m} {z} - {n}: {x}", "iphone": "[15/03/2024, {h}:{m}:07 {z}] {n}: {x}", "bracketed": "[2024-03-15 {h}:{m} {z}] {n}: {x}", "dashed": "2024-03-15 {h}:{m} {z} - {n}: {x}"}
ZROWS = [("00", "05", "Ann", "still up?"), ("00", "07", "Ben", "yes"), ("00", "09", "Ann", "ok"), ("00", "15", "Ben", "good night")]


@pytest.mark.parametrize("zone", ZONES)
@pytest.mark.parametrize("style", sorted(ZSTYLES))
def test_a_time_zone_after_the_time_is_left_out_and_said(zone, style):
    p = parse(("\n".join(ZSTYLES[style].format(h=h, m=m, z=zone, n=n, x=x) for h, m, n, x in ZROWS) + "\n").encode(), "c.txt")
    assert who_count(p) == {"Ann": 2, "Ben": 2}                                                    # not "CET - Ann"
    assert [parsing.iso(m["t"])[:16] for m in p.messages] == ["2024-03-15T00:05", "2024-03-15T00:07", "2024-03-15T00:09", "2024-03-15T00:15"]          # the clock time as written
    assert M.ZONE_NOTE in p.warnings


@pytest.mark.parametrize("offset", ["+02:00", "-05:00", "+0530", "+0200", "-0800", "+01:00", "+14:00", "-03:30", ".000+02:00"])
def test_an_offset_in_a_table_keeps_the_clock_time_as_written_and_says_so(offset):
    import json
    rows = [{"from": n, "text": x, "date": f"2024-03-15T{h}:{m}:00{offset}"} for h, m, n, x in ZROWS]
    p = parse(json.dumps(rows).encode(), "c.json"); assert [parsing.iso(m["t"]) for m in p.messages][0] == "2024-03-15T00:05:00" and M.ZONE_NOTE in p.warnings
    csv_text = "Sender,Message,Time\n" + "".join(f"{n},{x},2024-03-15T{h}:{m}:00{offset}\n" for h, m, n, x in ZROWS)
    p = parse(csv_text.encode(), "c.csv"); assert parsing.iso(p.messages[0]["t"]) == "2024-03-15T00:05:00" and M.ZONE_NOTE in p.warnings


def test_a_time_in_utc_and_a_mail_date_are_read_as_written():
    import json
    p = parse(json.dumps([{"from": "Ann", "text": "hi", "date": "2024-03-15T00:05:00Z"}, {"from": "Ben", "text": "yo", "date": "2024-03-15T00:07:00+00:00"}]).encode(), "c.json")
    assert parsing.iso(p.messages[0]["t"]) == "2024-03-15T00:05:00" and M.ZONE_NOTE not in p.warnings                  # a zero offset changes nothing: nothing to say
    mail = "From: Ann <a@x.com>\nDate: Fri, 15 Mar 2024 00:05:00 +0200\n\nhello there\n\nFrom: Ben <b@x.com>\nDate: Fri, 15 Mar 2024 00:09:00 +0200\n\nok\n"
    p = parse(mail.encode(), "m.txt"); assert parsing.iso(p.messages[0]["t"]) == "2024-03-15T00:05:00" and M.ZONE_NOTE in p.warnings
    assert parsing.iso(parse("12/03/2024, 14:05 - Ann: hi\n12/03/2024, 14:06 - Ben: yo\n".encode(), "c.txt").messages[0]["t"]) == "2024-03-12T14:05:00" and M.ZONE_NOTE not in parse("12/03/2024, 14:05 - Ann: hi\n12/03/2024, 14:06 - Ben: yo\n".encode(), "c.txt").warnings


def test_a_name_that_looks_like_a_zone_is_still_a_name():
    p = parse("15/03/2024, 14:05 - CAT: hi\n15/03/2024, 14:06 - Zoe: hello\n15/03/2024, 14:07 - CAT: ok\n[15/03/2024, 14:08:07] BST: fine\n".encode(), "c.txt"); assert who_count(p) == {"CAT": 2, "Zoe": 1, "BST": 1} and M.ZONE_NOTE not in p.warnings


# ---- 8 old code pages (RF2-13) ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

CHATS = {
    "pl": (["Łukasz", "Małgorzata"], ["Cześć, jak się masz?", "Dobrze, dziękuję. A ty?", "Też dobrze. Może spotkamy się jutro w południe?", "Świetnie, będę o dwunastej.", "Zjemy coś dobrego w mieście.", "Zgoda, do zobaczenia!"], ["cp1250", "iso8859-2"]),
    "ru": (["Олег", "Ирина"], ["Привет, как дела?", "Хорошо, спасибо. А у тебя?", "Тоже хорошо. Может, встретимся завтра в полдень?", "Отлично, я буду в двенадцать.", "Пообедаем в городе.", "Договорились, до встречи!"], ["cp1251", "koi8-r", "cp866", "iso8859-5"]),
    "uk": (["Олена", "Богдан"], ["Привіт, як справи?", "Добре, дякую. А в тебе?", "Теж добре. Може, зустрінемось завтра опівдні?", "Чудово, я буду о дванадцятій.", "Пообідаємо в місті.", "Домовились, до зустрічі!"], ["cp1251", "koi8-u"]),
    "bg": (["Борис", "Мария"], ["Здравей, как си?", "Добре съм, благодаря. А ти?", "И аз съм добре. Да се срещнем ли утре по обяд?", "Чудесно, ще дойда в дванайсет.", "Ще обядваме в града.", "Разбрахме се, до скоро!"], ["cp1251"]),
    "fr": (["Éloïse", "Gaëtan"], ["Salut, ça va ?", "Très bien, merci. Et toi ?", "Moi aussi. On se voit demain à midi ?", "Parfait, je serai là à midi.", "On mangera quelque chose en ville.", "D'accord, à demain !"], ["cp1252", "latin-1", "iso8859-15"]),
    "de": (["Jürgen", "Brigitte"], ["Hallo, wie geht's?", "Gut, danke. Und dir?", "Mir auch. Treffen wir uns morgen um zwölf?", "Gern, ich bin pünktlich da.", "Wir essen etwas in der Stadt.", "Abgemacht, bis morgen!"], ["cp1252", "latin-1", "iso8859-15"]),
    "es": (["José", "Begoña"], ["Hola, ¿cómo estás?", "Bien, gracias. ¿Y tú?", "También. ¿Nos vemos mañana a mediodía?", "Perfecto, estaré allí a las doce.", "Comeremos algo en la ciudad.", "De acuerdo, ¡hasta mañana!"], ["cp1252", "latin-1", "iso8859-15"]),
    "pt": (["João", "Conceição"], ["Olá, tudo bem?", "Tudo bem, obrigado. E você?", "Também. Vamos nos ver amanhã ao meio-dia?", "Perfeito, estarei lá às doze.", "Vamos comer algo na cidade.", "Combinado, até amanhã!"], ["cp1252", "latin-1", "iso8859-15"]),
    "sv": (["Åsa", "Östen"], ["Hej, hur mår du?", "Bra, tack. Och du?", "Också bra. Ses vi i morgon klockan tolv?", "Perfekt, jag är där tolv.", "Vi äter något i stan.", "Överens, vi ses!"], ["cp1252", "latin-1", "iso8859-15"]),
    "it": (["Niccolò", "Perché"], ["Ciao, come stai?", "Bene, grazie. E tu?", "Anch'io. Ci vediamo domani a mezzogiorno?", "Perfetto, sarò lì alle dodici.", "Mangeremo qualcosa in città.", "D'accordo, a domani!"], ["cp1252", "latin-1", "iso8859-15"]),
}


def chat_bytes(lang, enc, wa=False):
    names, texts, _ = CHATS[lang]
    text = "".join((f"15/03/2024, 1{i}:05 - {names[i % 2]}: {t}\n" if wa else f"{names[i % 2]}: {t}\n") for i, t in enumerate(texts))
    return text.encode(enc), names


@pytest.mark.parametrize("lang", sorted(CHATS))
@pytest.mark.parametrize("wa", [False, True])
def test_a_chat_saved_in_an_old_code_page_is_read_with_the_right_names(lang, wa):
    for enc in CHATS[lang][2]:
        raw, names = chat_bytes(lang, enc, wa); p = parse(raw, "c.txt"); assert sorted(who_count(p)) == sorted(names), (lang, enc)
        assert all(m["text"][0].isalpha() or m["text"][0] in "¿¡" for m in p.messages), (lang, enc)


def test_utf8_and_utf16_are_untouched_and_the_old_default_stays_for_western_texts():
    for lang in ("pl", "ru", "fr"):
        names, texts, _ = CHATS[lang]; text = "".join(f"{names[i % 2]}: {t}\n" for i, t in enumerate(texts))
        assert sorted(who_count(parse(text.encode("utf-8"), "c.txt"))) == sorted(names) and sorted(who_count(parse(text.encode("utf-8-sig"), "c.txt"))) == sorted(names) and sorted(who_count(parse(F.utf16_chat(text), "c.txt"))) == sorted(names)
    assert filetypes.decode_old("Zoë: m² en °C, ça va ?\n".encode("cp1252")) == ("Zoë: m² en °C, ça va ?\n", True)
    assert filetypes.decode_raw("Ann: price 5 € – “quoted”\n".encode("cp1252")) == "Ann: price 5 € – “quoted”\n"


@pytest.mark.parametrize("enc,text,names", [("gbk", "李雷: 你好，你怎么样？\n韩梅梅: 很好，谢谢。你呢？\n李雷: 我也很好。明天中午见面好吗？\n韩梅梅: 好的，明天见！\n", ["李雷", "韩梅梅"]),
                                            ("cp932", "田中: こんにちは、元気ですか？\n鈴木: 元気です、ありがとう。\n田中: 明日の昼に会いませんか？\n鈴木: いいですね。\n", ["田中", "鈴木"]),
                                            ("cp949", "민준: 안녕하세요, 잘 지내요?\n서연: 네, 감사합니다. 당신은요?\n민준: 내일 점심에 만날까요?\n서연: 좋아요.\n", ["민준", "서연"])])
def test_a_text_in_a_chinese_japanese_or_korean_code_page_is_read_now_with_the_right_names(client, enc, text, names):
    """CHANGED ON PURPOSE (2026-11-03). Until then these were refused ("a wrong name is worse than none"). The owner asked for no limits on what can be uploaded, so a text that decodes from end to end in ONE
    of these code pages, with the characters that the language really uses (filetypes.east_asian_encoding), is read; a text that fits no language clearly is still refused (next test)."""
    p = parse(text.encode(enc), "c.txt"); assert sorted(who_count(p)) == sorted(names) and len(p.messages) == 4 and p.messages[0]["text"] in text
    j = post(client, text.encode(enc)).json(); assert j["messages"] == 4 and sorted(x["name"] for x in j["participants"]) == sorted(names)


def test_a_text_whose_characters_fit_no_language_clearly_is_still_refused_in_plain_words():
    rare = "黯黜黝黠黥黧黩黪黫黬黭黮黯鼗鼙鼚鼛鼜鼝鼞鼟"
    raw = f"李雷: {rare}\n韩梅梅: {rare[::-1]}\n李雷: {rare[3:]}\n韩梅梅: {rare[:9]}\n".encode("gbk")
    e = refusal(raw); assert str(e) == M.LETTERS_NOT_READ and e.code == "unreadable"


def test_random_bytes_are_still_not_text_and_a_program_is_still_a_program():
    assert filetypes.sniff(F.garbage(3000, fragments=False)) == "binary" and filetypes.sniff(F.pe()) == "program" and filetypes.looks_binary(F.garbage(2000))
    assert filetypes.looks_binary(b"Sam: hi\x00\nAlex: yes\n") and filetypes.sniff(b"Sam: hello there\n" * 60 + b"\xef\xbf\xbd" * 40) == "binary"


# ---- 9 what to install (V2-FR1) and the plain words ---------------------------------------------------------------------------------------------------------------------------------------------

def test_without_pypdf_the_message_says_what_to_install(monkeypatch, client):
    import sys
    monkeypatch.setitem(sys.modules, "pypdf", None)
    e = refusal(F.text_pdf(), "c.pdf"); assert str(e) == M.NO_PDF_READER == "Reading PDF files needs the pypdf package. Install it with: pip install pypdf" and e.code == "unreadable"
    r = post(client, F.text_pdf(), "c.pdf"); assert r.status_code == 422 and r.json()["message"] == M.NO_PDF_READER


def test_the_new_words_are_plain_and_short():
    jargon = re.compile(r"\b(parse[dr]?|binary|ocr|mime|codec|encoding|unicode|text layer|xml|zip|bytes?|utf|cues?|specs?|hand-?off|candidates?|tiers?|bands?|threshold)\b", re.I)
    for m in (M.ZONE_NOTE, M.LETTERS_NOT_READ, M.NO_PDF_READER, M.folded_lines_note(1), M.folded_lines_note(5), M.MAYBE_HEADINGS, M.NOT_A_CHAT_HEADINGS):
        assert not jargon.search(m) and all(len(s.split()) <= 30 for s in re.split(r"(?<=[.!?:])\s+", m)), m
    assert M.ZONE_NOTE == "Some times had a time zone. We read the time as written and left the zone out." and "Felixa" not in M.LETTERS_NOT_READ
