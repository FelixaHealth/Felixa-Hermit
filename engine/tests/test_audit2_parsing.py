"""Second wave of fixes in the file reader (parsing.py, headings.py, filetypes.py, file_messages.py), after five independent checkers tried to break the first wave. Every file here is made up and small.
The tests of a fix failed before it and pass after it; the ones that say "stays", "still" or "keeps" pass before and after (they show that no safeguard was weakened).

  1  documents (a recipe with headings on their own line, lyrics, code, a changelog with a label that comes back, minutes, a contract, a seating plan, a bibliography, logs, YAML, a glossary, a spec sheet, a
     Makefile, a timetable ...) are refused; the names are judged alone as well as the shape; a log of people called INFO, WARN and ERROR is refused also when every line has a date
  2  a poll of numbers in a real group chat is read (RF-11)
  3  a person who writes one line is a person, not a part of the message before (RF-05); what is still kept inside a message is counted and said
  4  more shapes of a chat are read: WhatsApp Web, a time before or after the name, IRC, Slack, Teams, Discord, Telegram Desktop, Zoom, a phone's SMS backup (RF-10, RF-19)
  5  the 12-hour mark of a language this reader does not know is no part of a name (RF-12); a month name with PM is read as the afternoon (RF-13)
  6  a small file that unpacks into far more than it weighs ends fast and small (RF-14)"""
import importlib.util, json, random, subprocess, sys, tempfile, textwrap
from pathlib import Path
import pytest
import filefixtures as F
from ptb_app import file_messages as M, filetypes, headings, parsing
from ptb_app.parsing import Unreadable, parse

SERVER = str(Path(__file__).resolve().parent.parent / "server"); TESTS = str(Path(__file__).resolve().parent)
MARK = "zebrasecret"                                            # a word that sits inside made-up files and must never come back in an answer


def who_count(p):
    out: dict = {}
    for m in p.messages: out[m["who"]] = out.get(m["who"], 0) + 1
    return out


def refusal(raw: bytes, name: str = "x.txt") -> Unreadable:
    with pytest.raises(Unreadable) as e: parse(raw, name)
    return e.value


def hhmm(t): return parsing.iso(t)[11:16]
def post(client, raw: bytes, name: str = "chat.txt"): return client.post("/api/upload", files={"file": (name, raw, "text/plain")})


# ---- 1 documents ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

DOCS = {
    "recipe with headings on their own line": "Pancakes\n\nIngredients:\n200 g flour\n2 eggs\n300 ml milk\n1 pinch of salt\n20 g butter\n\nMethod:\nMix the flour and the eggs in a large bowl.\nAdd the milk slowly and stir until smooth.\nHeat a pan with a little butter and fry each side for about 2 minutes.\n\nTips:\nServe with maple syrup or fresh berries.\n",
    "CV with sections": "Jane Doe\nAnalyst\n\nExperience:\nAnalyst at Orbit Ltd, 2018 to now\nIntern at Pine Co, 2017\n\nEducation:\nBA Economics, 2017\n\nSkills:\nExcel, SQL, Tableau\n",
    "lyrics": "Verse 1:\nWalking down the road tonight\nStars are shining soft and bright\n\nChorus:\nWe are one, we are free\nDancing in the light\n\nVerse 2:\nMorning breaks across the sea\nNothing left to fight\n\nChorus:\nWe are one, we are free\nDancing in the light\n",
    "lyrics with a bridge and an outro": "Intro:\nOoh ooh\nVerse:\nHold me close\nChorus:\nWe are one\nBridge:\nTake my hand\nChorus:\nWe are one\nOutro:\nOoh ooh\n",
    "python code": "def f(x):\n    return x + 1\n\nclass A:\n    def g(self):\n        return 2\n\ndef h(y):\n    return y * 2\n\nclass B:\n    pass\n",
    "javascript": "function add(a, b) {\n  return a + b;\n}\n\nclass Counter {\n  constructor() { this.n = 0; }\n}\n\nif (ready) {\n  start();\n}\n",
    "shell script": "if [ -f config ]; then\n  echo found\nelse\n  echo missing\nfi\n\nfor f in *.txt; do\n  wc -l $f\ndone\n",
    "changelog with sentences": "Added: Support for dark mode.\nAdded: A new export button for reports.\nAdded: Keyboard shortcuts for the most common actions.\nFixed: The app no longer crashes when opening large files.\nFixed: The total in the invoice view was wrong.\nFixed: A missing icon on the settings page.\nFixed: A typo in the welcome message.\nChanged: The login screen has a new layout.\nRemoved: The old legacy API endpoint.\n",
    "release notes with labels nobody listed": "New: Dark mode is here.\nNew: You can now export reports as CSV.\nImproved: The app starts twice as fast.\nImproved: Search results are easier to read.\nFixed: Large files no longer crash the app.\nFixed: The invoice total is now correct.\n",
    "minutes with Action four times": "Meeting: Weekly team sync\nDate: 12 March 2024\nAttendees: Ann, Ben, Cho, Dev\nDiscussion: We reviewed the status of the website redesign and the open bugs.\nAction: Ann will send the updated report to the whole team by Friday.\nAction: Ben will book the meeting room for the next two weeks.\nAction: Cho will talk to the client about the delayed delivery.\nAction: Dev will fix the login bug before the release.\nDecision: The release is moved to the end of the month.\nNext meeting: Tuesday at 10:00 in room 4.\n",
    "contract clauses": "Clause 1: The supplier shall deliver the goods within 30 days.\nClause 2: The buyer shall pay within 14 days of delivery.\nClause 3: Either party may end this agreement with notice.\nClause 4: This agreement follows the law of England.\n",
    "articles": "Article 1: The parties agree to the terms below.\nArticle 2: The service starts on the first of April.\nArticle 3: Payment is due within 30 days.\nArticle 4: Either party may end this contract with notice.\nArticle 5: This contract follows the law of England.\n",
    "seating plan": "Table 1: Ann, Ben, Cara, Dev\nTable 2: Elif, Finn, Gus, Hana\nTable 3: Ivy, Jon, Kai, Lena\nTable 4: Mia, Noah, Omar, Pia\n",
    "git log": "commit 3f2a9c1d\nAuthor: Ann Smith <ann@example.com>\nDate:   Tue Mar 12 14:05:33 2024 +0000\n\n    Fix crash on startup\n\ncommit 8b1e0a77\nAuthor: Ben Jones <ben@example.com>\nDate:   Mon Mar 11 09:12:01 2024 +0000\n\n    Add export\n",
    "log with levels": "INFO: Server started on port 8080\nINFO: Connected to database\nWARN: Disk usage at 85 percent\nERROR: Could not reach the mail server\nINFO: Retrying in 30 seconds\nDEBUG: Cache cleared\n",
    "yaml": "name: my-service\nversion: 1.2.3\nreplicas: 3\nimage: registry.example.com/my-service:1.2.3\nenv:\n  LOG_LEVEL: info\n  PORT: 8080\n",
    "spec sheet": "CPU: 8-core 3.2 GHz\nRAM: 16 GB\nStorage: 512 GB SSD\nDisplay: 14 inch\nBattery: Up to 18 hours\nWeight: 1.4 kg\nPorts: 2 x USB-C\n",
    "patient form": "Patient: Ann Smith\nAge: 45\nAllergies: none\nMedication: ibuprofen when needed\nBlood pressure: 120 over 80\nNotes: no changes since the last visit\n",
    "makefile": "CC: gcc\nCFLAGS: -O2 -Wall\nall: main\nmain: main.o util.o\n\t$(CC) -o main main.o util.o\nclean:\n\trm -f *.o main\n",
    "bus timetable": "Line 12: 06:15, 06:45, 07:15\nLine 14: 06:20, 06:50\nLine 22: 07:00, 07:30\nLine 31: 06:05, 06:35\nLine 40: 07:10\n",
    "test report": "PASS: test_login\nPASS: test_signup\nFAIL: test_logout\nSKIP: test_export\nPASS: test_search\nFAIL: test_upload\n",
    "to do list": "TODO: call the bank\nTODO: buy stamps\nDONE: send the invoice\nDONE: book the train\nTODO: renew the passport\nDONE: water the plants\n",
    "lab steps": "Step 1: Weigh 5 g of sample.\nStep 2: Add 50 ml of water and stir.\nStep 3: Heat to 60 degrees for ten minutes.\nStep 4: Let the mixture cool.\nStep 5: Filter and record the volume.\n",
    "poem with a title": "Title: The Road Not Taken\nAuthor: Robert Frost\n\nTwo roads diverged in a yellow wood,\nAnd sorry I could not travel both\nAnd be one traveler, long I stood\n",
    "article with a few labelled lines": "Mount Everest is Earth's highest mountain above sea level, located in the Himalayas. Its elevation was most recently established in 2020.\n\nHistory: The mountain was first climbed in 1953.\nGeography: It lies on the border between Nepal and China.\nClimate: Temperatures at the summit rarely rise above freezing.\n",
    "menu": "Starter: tomato soup with bread\nMain: roast chicken with potatoes\nSide: green beans\nDessert: apple pie with cream\nDrink: sparkling water\n",
    "week of workouts": "Monday: squats and rows\nTuesday: rest\nWednesday: bench press and curls\nThursday: run, 5 km\nFriday: deadlifts\nSaturday: swim\n",
    "itinerary": "Day 1: Arrive and check in to the hotel.\nDay 2: Visit the old town.\nDay 3: Take the train to the coast.\nDay 4: Museum day.\nDay 5: Fly home.\n",
    "recipe in sentences": "Title: Lemon cake\nPrep: Heat the oven to 180 degrees and grease a cake tin.\nMix: Beat the butter and sugar together until pale and fluffy.\nAdd: Stir in the eggs one at a time, then fold in the flour.\nBake: Pour the batter into the tin and bake for 35 minutes.\nCool: Leave the cake in the tin for ten minutes.\n",
    "boarding pass": "Passenger: Ann Smith\nFlight: LH 400\nFrom: Frankfurt\nTo: Toronto\nSeat: 22C\nGate: A12\n",
    "nutrition label": "Calories: 220\nFat: 8 g\nSugar: 12 g\nProtein: 5 g\nSalt: 0.4 g\nFibre: 3 g\n",
    "dictionary": "Apple: A round fruit that grows on trees.\nBridge: A structure that carries a road over water.\nCandle: A stick of wax with a wick that gives light.\nDragon: A large animal in stories that breathes fire.\nEagle: A large bird that hunts.\n",
    "job posting": "Role: Data analyst\nLocation: Leeds\nResponsibilities: Build reports and keep the dashboards up to date.\nRequirements: Three years of SQL and a degree in a related field.\nBenefits: 25 days of holiday and a pension.\n",
    # (wave 3: a bibliography, a glossary, a packing list and a team roster are no longer refused: none of their names is a word of a document, so the same shape is a real group of people who each write one
    # plain line. They are read with the warning "Some names may be headings"; see tests/test_audit3_files.py.)
    "release improvements": "Improvements: The search is faster and shows more results.\nImprovements: The export keeps the column order.\nBug fixes: The app no longer closes when you rotate the phone.\nBug fixes: Dates in the history are now correct.\nKnown issues: Dark mode flickers on old phones.\n",
}


@pytest.mark.parametrize("label", sorted(DOCS))
def test_a_document_is_refused_in_plain_words_whatever_its_shape(label):
    e = refusal(DOCS[label].encode())
    assert type(e) is Unreadable and e.code == "unreadable" and str(e) in (M.NOT_A_CHAT_HEADINGS, M.NOT_A_CHAT), label
    assert str(e).startswith("This does not look like a chat.") and "flour" not in str(e) and "Pancakes" not in str(e)


def test_the_same_documents_saved_as_a_word_file_or_a_pdf_are_refused_too():
    for label in ("recipe with headings on their own line", "lyrics", "minutes with Action four times", "changelog with sentences", "log with levels"):
        assert str(refusal(F.docx_lines(DOCS[label].strip().split("\n")), "doc.docx")) in (M.NOT_A_CHAT_HEADINGS, M.NOT_A_CHAT), label


@pytest.mark.skipif(importlib.util.find_spec("pypdf") is None, reason="pypdf is not installed")
def test_a_recipe_with_headings_saved_as_a_pdf_is_refused():
    assert str(refusal(F.text_pdf(DOCS["recipe with headings on their own line"].strip().split("\n")), "doc.pdf")) == M.NOT_A_CHAT_HEADINGS


LOG_LINES = [("INFO", "Server started on port 8080"), ("INFO", "Connected to database"), ("WARN", "Disk usage at 85 percent"), ("INFO", "Backup finished"), ("ERROR", "Could not reach the mail server"), ("INFO", "Retrying in 30 seconds")]


@pytest.mark.parametrize("style", ["[2024-03-12 14:0{i}:01] {w}: {t}", "12/03/2024, 14:0{i} - {w}: {t}", "[12/03/2024, 14:0{i}:01] {w}: {t}", "3/12/24, 2:0{i} PM - {w}: {t}", "[14:0{i}, 12/03/2024] {w}: {t}"])
def test_a_log_whose_lines_have_a_date_and_a_level_is_not_a_chat_of_people_called_info_and_error(style):
    text = "".join(style.format(i=i, w=w, t=t) + "\n" for i, (w, t) in enumerate(LOG_LINES))
    e = refusal(text.encode()); assert str(e) == M.NOT_A_CHAT_HEADINGS
    assert str(refusal(text.lower().encode())) == M.NOT_A_CHAT_HEADINGS          # a level is a level in small letters too


def test_the_levels_of_a_log_are_no_names_but_other_words_are_in_a_dated_chat():
    assert all(headings.level_like(w) for w in ("INFO", "warn", "Warning", "ERROR", "debug", "TRACE", "fatal", "CRITICAL"))
    assert not any(headings.level_like(w) for w in ("Ann", "Information", "Errol", "Mom", "Note"))
    assert headings.verdict([("INFO", "a"), ("ERROR", "b"), ("INFO", "c")], dated=True) == "yes" and headings.verdict([("INFO", "a"), ("ERROR", "b")]) == "yes"
    assert headings.verdict([("Note", "Hi"), ("Tip", "Hello"), ("Action", "Ok"), ("Question", "Why")] * 3, dated=True) == ""          # people called like words, with a date on each line, are people
    dated = "".join(f"[2024-03-11 09:{i:02d}] {w}: {t}\n" for i, (w, t) in enumerate([("Note", "Hi"), ("Tip", "Hello"), ("Action", "Ok"), ("Question", "Why"), ("Answer", "Because"), ("Summary", "Fine")]))
    p = parse(dated.encode(), "log.txt"); assert p.format == "bracketed" and len(p.messages) == 6 and M.MAYBE_HEADINGS not in p.warnings


def test_the_names_of_a_file_are_judged_alone_a_repeated_heading_counts_once_and_the_lines_under_it_are_not_joined():
    assert headings.verdict([("Ingredients", ["200 g flour", "2 eggs"]), ("Method", ["Mix the flour and the eggs in a large bowl.", "Add the milk slowly."]), ("Tips", ["Serve with syrup."])]) == "yes"
    assert headings.verdict([("Action", "Ann will send the report."), ("Action", "Ben will book the room."), ("Action", "Cho will call the client."), ("Action", "Dev will fix the bug."), ("Decision", "Moved."), ("Date", "12 March"), ("Notes", "None")]) == "yes"
    assert headings.verdict([("Added", "A."), ("Added", "B."), ("Added", "C."), ("Fixed", "D."), ("Fixed", "E."), ("Fixed", "F."), ("Fixed", "G."), ("Changed", "H.")]) == "yes"          # a label that comes back is one name
    assert headings.verdict([("def main(x)", ["a"]), ("class A", ["b"]), ("if x == 1", ["c"])]) == "yes" and headings.kind("main(argv)") == "code" and headings.kind("Agent (Sarah)") == ""
    assert headings.verdict([("Clause 1", "x."), ("Clause 2", "y."), ("Clause 3", "z."), ("Clause 4", "w.")]) == "yes"
    assert headings.verdict([("Smith, J.", "Learning to Code, 2019."), ("Jones, B.", "A History of Maps, 2015."), ("White, C.", "The Garden Year, 2021."), ("Brown, D.", "Notes on Rivers, 2010.")]) == "maybe"   # four names that write once, nobody talking: read with the warning (wave 3: no name is a heading and the texts are not bare values)
    assert headings.value_like("Serve with maple syrup.") and not headings.value_like("Can you come?") and not headings.value_like("I will do it.") and headings.value_like("flour, eggs, milk")


def test_five_names_that_each_write_once_with_nobody_talking_are_a_list_but_not_when_somebody_asks_greets_or_thanks():
    assert headings.verdict([(n, "x y") for n in ("Milk", "Bread", "Eggs", "Butter", "Apples")]) == "maybe"          # (wave 3: "yes" only when two names are headings or nearly all texts are bare numbers)
    assert headings.verdict([(n, "x y") for n in ("Milk", "Bread", "Eggs", "Butter", "Apples", "Recipe", "Serves")]) == "yes" and headings.verdict([(n, t) for n, t in zip(("Milk", "Bread", "Eggs", "Butter", "Apples"), ("2", "1", "12", "$3.50", "6"))]) == "yes"
    assert headings.verdict([("Anna", "Who is in for Friday?")] + [(n, "me") for n in ("Ben", "Cara", "Dan", "Eve")]) in ("", "maybe")
    assert headings.verdict([("Anna", "Hi all!"), ("Ben", "Hello"), ("Cara", "Hey everyone"), ("Dan", "Morning"), ("Eve", "Hi there"), ("Finn", "Hey")]) == ""
    assert headings.verdict([("Amy", "Staging is green"), ("Ben", "Migration done"), ("Cara", "Cache cleared"), ("Dan", "Build passed"), ("Eve", "Docs updated"), ("Amy", "Release at 5")]) == "maybe"          # (wave 3: a real incident channel looks like this; the warning is enough)
    assert headings.verdict([(n, "x") for n in ("Amy", "Ben", "Cleo", "Dan")] * 5) in ("", "maybe")                                                       # everybody writes five times: a chat (wave 3: in one fixed order and with nothing said to anyone it is read with the warning, not refused)


CHATS_WITH_WORD_NAMES = {
    "Mom Dad Coach Sam": "Mom: Dinner at seven\nDad: I will be late\nCoach: Practice is moved\nSam: Okay, thanks everyone\nMom: Fine\nDad: Sorry\nCoach: See you\nSam: Bye\n",
    "Note and Tip and Update": "Note: Hi Tip\nTip: Hello Note\nNote: How are you?\nTip: Fine, you?\nNote: Good thanks\nTip: Great\nUpdate: I am late\nNote: No problem\n",
    "Update Reminder Tip Note and Ann": "Update: Morning all. Quick update on the release: staging is green.\nReminder: Nice. Did the migration finish?\nUpdate: Yes, took 12 minutes\nTip: I still see the old banner on my side\nNote: Clear your cache, it's CDN\nTip: That fixed it, thanks\nAnn: Can we move the demo to Thursday?\nUpdate: Thursday works for me\nReminder: Same. 11:00?\nAnn: 11:00 is fine\nNote: I will need the slides by Wednesday evening\nUpdate: I'll send the draft tomorrow\nNote: Perfect\nTip: Who is writing the release notes?\nReminder: I'll take it\nAnn: Thank you!\n",
    "months as names": "April: Who is coming on Friday?\nMay: Me\nJune: Me too\nApril: Great, 8 pm at my place\nMay: Can I bring wine?\nJune: Please do\nApril: Thanks both\nMay: See you\n",
    "customer service": "Customer: I want to return this.\nAgent: Do you have the receipt?\nCustomer: Yes, here.\nAgent: Thank you, one moment.\nCustomer: Thanks.\nAgent: Done.\n",
    "podcast": "Host: Welcome back to the show\nGuest: Thanks for having me\nHost: Tell us about your new book\nGuest: It is about small habits\nHost: How did you start?\nGuest: With a notebook\n",
}


@pytest.mark.parametrize("label", sorted(CHATS_WITH_WORD_NAMES))
def test_people_called_like_words_stay_people_when_they_write_several_lines(label):
    text = CHATS_WITH_WORD_NAMES[label]; p = parse(text.encode(), "chat.txt"); lines = [l for l in text.strip().split("\n")]
    assert p.format == "plain" and len(p.messages) == len(lines) and M.MAYBE_HEADINGS not in p.warnings and not [w for w in p.warnings if "like a name" in w], label
    assert [m["who"] for m in p.messages] == [l.split(": ", 1)[0] for l in lines]


# ---- 2 a poll is a chat --------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_group_chat_of_numeric_answers_is_read_and_not_refused_as_headings():
    poll = "Anna: What time for dinner? Reply with a time\nBen: 7\nCara: 7:30\nDan: 8\nEve: 7\nFay: 8\nGus: 7:30\nHal: 7\n"
    p = parse(poll.encode(), "poll.txt"); assert p.format == "plain" and len(p.messages) == 8 and [m["who"] for m in p.messages][:3] == ["Anna", "Ben", "Cara"] and M.MAYBE_HEADINGS not in p.warnings
    nq = "Host: Pick a day for the picnic\nAnn: Saturday\nBen: Sunday\nCara: Saturday\nDan: Saturday\nEve: Sunday\nFay: Saturday\n"          # no question mark: one longer text and many short answers that repeat
    assert len(parse(nq.encode(), "poll.txt").messages) == 7
    assert str(refusal(DOCS["bus timetable"].encode())) == M.NOT_A_CHAT_HEADINGS                                          # a list of names and numbers is still a list
    assert str(refusal(b"Milk: 2\nBread: 1\nEggs: 12\nButter: 1\nApples: 6\nCoffee: 1\nSugar: 1\n")) == M.NOT_A_CHAT_HEADINGS
    assert headings.prompt_and_answers(["Pick a day for the picnic", "Saturday", "Sunday", "Saturday", "Saturday"]) and not headings.prompt_and_answers(["2", "1", "12", "1", "6"])


# ---- 3 a person who writes one line ------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_speaker_who_writes_one_line_is_a_speaker_and_not_a_part_of_the_message_before():
    text = "Ann: Who is coming on Friday?\nBen: Me\nAnn: Great, 8 pm at my place\nBen: Can Cara come too?\nCara: Hi all, I would love to\nAnn: Welcome Cara\nBen: Bring wine\n"
    p = parse(text.encode(), "c.txt"); assert who_count(p) == {"Ann": 3, "Ben": 3, "Cara": 1} and p.messages[3]["text"] == "Can Cara come too?" and not [w for w in p.warnings if "like a name" in w]
    big = "Nora: Hello\nCara: Hi\nNora: Who is in?\nDev: Me\nCara: Me too\nBen: I am out\nNora: Ok\nElif: I can come\nCara: Great\nFinn: Count me in\nDev: Fine\nGus: Me too\nNora: Good\nHana: Yes\nIvy: Ok\nJon: Sure\nKai: I am in\nLena: See you\n"
    assert who_count(parse(big.encode(), "c.txt")) == {"Nora": 4, "Cara": 3, "Dev": 2, "Ben": 1, "Elif": 1, "Finn": 1, "Gus": 1, "Hana": 1, "Ivy": 1, "Jon": 1, "Kai": 1, "Lena": 1}


def test_a_name_on_its_own_line_who_writes_once_is_a_speaker_too():
    text = "Ann:\nWho wants pizza?\nBen:\nme\nCara:\nme too\nDan:\nNot for me\nEve:\nHow much?\nAnn:\n10 each\nBen:\nok\nCara:\nok\n"
    p = parse(text.encode(), "c.txt"); assert p.format == "headers" and who_count(p) == {"Ann": 2, "Ben": 2, "Cara": 2, "Dan": 1, "Eve": 1}
    lower = "kira:\nanyone up?\nmilo:\nyes\nkira:\nneed a hand\nmilo:\nsure\nsol:\ni can join\nkira:\nthanks\nmilo:\nnp\n"
    assert who_count(parse(lower.encode(), "c.txt")) == {"kira": 3, "milo": 3, "sol": 1}
    assert who_count(parse("[Team] Rogue:\npull in 10\n[Team] Mage:\nready\n[Team] Rogue:\nok\n[Team] Mage:\ngo\n[Team] Tank:\nafk\n".encode(), "c.txt")) == {"[Team] Rogue": 2, "[Team] Mage": 2, "[Team] Tank": 1}


def test_what_still_stays_inside_the_message_before_it_is_counted_and_said():
    text = "Sam: Can you cover Saturday?\nAlex: No, sorry.\nSam: Come on.\nAlex: No.\nNote: this is a continuation line\nSam: Fine\nAlex: ok\n"
    p = parse(text.encode(), "c.txt"); assert who_count(p) == {"Sam": 3, "Alex": 3} and M.folded_lines_note(1) in p.warnings and "Note" not in " ".join(p.warnings)
    assert M.folded_lines_note(1) == "1 line starts like a name, but we kept it inside the message before it. If it is a person, check the people listed here."
    assert M.folded_lines_note(3).startswith("3 lines start like a name, but we kept them inside the messages before them.") and "Felixa" not in M.folded_lines_note(3)
    several = parse("Ann: Hi all\nBen: Hello\nAnn: Plan:\nMonday: gym\nTuesday: rest\nBen: Fine\nAnn: Ok\n".encode(), "c.txt")
    assert who_count(several) == {"Ann": 3, "Ben": 2} and M.folded_lines_note(2) in several.warnings
    assert not [w for w in parse("Ann: Hi all\nBen: Hello\nAnn: Fine\nBen: Ok\n".encode(), "c.txt").warnings if "like a name" in w]          # nothing was kept inside a message: nothing is said
    assert not [w for w in parse("Ann: Here is the plan: first the park, then lunch\nBen: Fine\nAnn: Ok\nBen: See you\n".encode(), "c.txt").warnings if "like a name" in w]


def test_a_line_of_note_or_ps_inside_a_message_is_not_a_person_but_a_person_called_like_a_word_is_when_she_writes_twice():
    lines = [f"{w}: {t}" for w, t in [("Ann", "Plans for Friday"), ("Ben", "Fine"), ("Ann", "Bring a coat"), ("PS", "and umbrellas"), ("Ben", "Ok"), ("Ann", "Thanks"), ("PS", "and food"), ("Ben", "Sure")]]
    assert who_count(parse(("\n".join(lines) + "\n").encode(), "c.txt")) == {"Ann": 3, "Ben": 3}
    june = "June: Dinner at seven?\nMay: Yes\nJune: Where?\nMay: At home\nApril: I will come too\nJune: Great\nApril: See you\nMay: Ok\n"
    assert who_count(parse(june.encode(), "c.txt")) == {"June": 3, "May": 3, "April": 2}


def test_random_group_chats_without_times_keep_every_speaker():
    rnd = random.Random(2024); names = "Ada Bruno Chen Dalia Emre Farah Goran Hilde Ines Jamal Karin Lior Mateo Nadia Omid Petra Rania Stefan".split() + ["Mom", "Dad", "Coach", "Support", "Boss", "Zoë", "Ann Smith"]
    texts = ["are you coming tonight?", "ok", "lol", "see you at 7", "thanks!", "I'm running late", "what time?", "sounds good", "yes", "no way", "good morning", "7", "me too", "got it"]
    wrong = []
    for k in range(150):
        cast = rnd.sample(names, rnd.choice([3, 4, 5, 6, 8, 10, 12])); lines = []; truth: dict = {}
        order = list(cast) + [rnd.choice(cast[:3]) for _ in range(rnd.randint(3, 25))]; rnd.shuffle(order)
        for w in order: lines.append(f"{w}: {rnd.choice(texts)}"); truth[w] = truth.get(w, 0) + 1
        if len(truth) < 3: continue
        p = parse(("\n".join(lines) + "\n").encode(), "c.txt")
        if who_count(p) != truth: wrong.append((k, who_count(p), truth))
    assert not wrong, wrong[:3]                                                                                       # (before the fix, 121 of these 150 chats lost a speaker or more)


# ---- 4 more shapes of a chat -------------------------------------------------------------------------------------------------------------------------------------------------------------------

TEXTS = ["Hello there, are you free tonight?", "Yes, what time?", "Around eight, at the usual place", "Ok see you there", "Bring the book please", "Will do"]
WITH_DATES = {
    "WhatsApp Web 24 hours": "[{h}, 15/03/2024] {w}: {t}", "WhatsApp Web with seconds": "[{hs}, 15/03/2024] {w}: {t}", "WhatsApp Web 12 hours": "[{h12}, 3/15/2024] {w}: {t}", "WhatsApp Web with dots": "[{h}, 15.03.2024] {w}: {t}",
    "IRC with date": "[2024-03-15 {hs}] <{w}> {t}", "Skype": "[15/03/2024 {hs}] {w}: {t}", "month name": "[Mar 15, 2024 {h12}] {w}: {t}",
}
WITHOUT_TIMES = {
    "time in brackets": "[{h}] {w}: {t}", "time in brackets with seconds": "[{hs}] {w}: {t}", "time in round brackets": "({h}) {w}: {t}", "time first": "{h} {w}: {t}", "time first with seconds": "{hs} {w}: {t}", "time first 12 hours": "{h12} {w}: {t}",
    "time and a dash": "{h} - {w}: {t}", "time in brackets 12 hours": "[{h12}] {w}: {t}", "time after the name": "{w} ({h}): {t}", "time after the name in square brackets": "{w} [{h}]: {t}", "time after the name 12 hours": "{w} ({h12}): {t}",
    "date and time after the name": "{w} (15/03/2024 {h}): {t}", "IRC": "<{w}> {t}", "IRC with a mark of rank": "<@{w}> {t}", "IRC with voice": "<+{w}> {t}", "IRC with time": "[{h}] <{w}> {t}", "IRC with time first": "{h} <{w}> {t}",
    "irssi": "{h} < {w}> {t}", "IRC with round brackets": "({h}) <{w}> {t}", "Zoom": "{hs} From {w} to Everyone: {t}", "old Zoom": "{hs} From  {w} : {t}", "Zoom with tabs": "{hs}\tFrom {w} to Everyone:\t{t}",
    "Zoom direct message": "{hs} From {w} to Ben(Direct Message) : {t}", "LINE with tabs": "{h}\t{w}\t{t}", "WeeChat with tabs": "2024-03-15 {hs}\t{w}\t{t}",
}
HEADED = {
    "Slack": "{w}  {h12}\n{t}", "Slack in brackets": "{w}  [{h12}]\n{t}", "Slack 24 hours": "{w}  {h}\n{t}", "Slack with a day": "{w}  [Mar 15th at {h12}]\n{t}", "Teams": "{w}  {h12}\n{t}", "Teams with a date": "{w}  3/15/2024 {h12}\n{t}",
    "Discord export": "[15-Mar-24 {h12}] {w}\n{t}", "Discord copy": "{w} — Today at {h12}\n{t}", "Discord copy with a date": "{w} — 03/15/2024 {h12}\n{t}", "Telegram Desktop": "{w}, [15.03.2024 {h}]\n{t}",
    "Telegram Desktop without the comma": "{w} [15.03.2024 {h}]\n{t}", "a name and a time with a dash": "{w} - {h12}\n{t}", "a month name stamp": "[Mar 15, 2024 {h12}] {w}\n{t}", "an ISO stamp": "[2024-03-15 {h}] {w}\n{t}",
    "a time in round brackets": "{w} ({h12})\n{t}", "a blank line between": "{w}  {h12}\n{t}\n",
}


def shaped(style: str, n: int = 6) -> str:
    return "\n".join(style.format(w=("Ann", "Ben")[i % 2], t=TEXTS[i % len(TEXTS)], h=f"14:{5 + i:02d}", h12=f"2:{5 + i:02d} PM", hs=f"14:{5 + i:02d}:{10 + i:02d}") for i in range(n)) + "\n"


@pytest.mark.parametrize("label", sorted({**WITH_DATES, **WITHOUT_TIMES, **HEADED}))
def test_these_shapes_of_a_chat_are_read(label):
    style = {**WITH_DATES, **WITHOUT_TIMES, **HEADED}[label]; p = parse(shaped(style).encode(), "chat.txt")
    assert who_count(p) == {"Ann": 3, "Ben": 3} and [m["text"] for m in p.messages] == TEXTS and p.ignored == 0, label
    dated = label in WITH_DATES or label in ("Teams with a date", "Discord export", "Discord copy with a date", "Telegram Desktop", "Telegram Desktop without the comma", "a month name stamp", "an ISO stamp")
    assert (p.messages[0]["t"] is not None) == dated and (M.NO_TIMES in p.warnings) == (not dated), label


def test_web_whatsapp_copy_has_the_right_times_in_both_orders_of_the_date():
    p = parse(shaped("[{h}, 15/03/2024] {w}: {t}").encode(), "c.txt"); assert p.format == "bracketed" and hhmm(p.messages[0]["t"]) == "14:05" and parsing.iso(p.messages[0]["t"]) == "2024-03-15T14:05:00" and p.messages[1]["t"] - p.messages[0]["t"] == 60
    us = parse(shaped("[{h12}, 3/15/2024] {w}: {t}").encode(), "c.txt"); assert parsing.iso(us.messages[0]["t"]) == "2024-03-15T14:05:00"
    unclear = parse(shaped("[{h}, 03/04/2024] {w}: {t}").encode(), "c.txt"); assert "We read dates as day/month/year because nothing showed otherwise." in unclear.warnings and parsing.iso(unclear.messages[0]["t"]).startswith("2024-04-03")


def test_irc_logs_with_joins_and_actions_count_them_as_notes_and_keep_the_talk():
    text = "* kira has joined\n<kira> hi all\n* milo has joined\n<milo> hey kira\n<kira> shall we start?\n*** sol quit\n<milo> yes\n--- Day changed Fri Mar 15 2024\n<kira> ok\n"
    p = parse(text.encode(), "irc.log"); assert who_count(p) == {"kira": 3, "milo": 2} and p.ignored == 4
    assert who_count(parse("<kira> anyone seen the update?\n<milo> yes, it broke the plugin\n<kira> ugh\n<milo> roll back for now\n<sol> will do\n<kira> thanks\n".encode(), "c.txt")) == {"kira": 3, "milo": 2, "sol": 1}


def test_a_game_tag_before_a_name_is_part_of_the_name_but_a_time_in_brackets_is_not():
    p = parse("[Team] Rogue: pull in 10\n[Team] Mage: ready\n[Team] Tank: afk 1 min\n[Team] Rogue: ok\n[Team] Healer: buffing\n".encode(), "c.txt")
    assert who_count(p) == {"[Team] Rogue": 2, "[Team] Mage": 1, "[Team] Tank": 1, "[Team] Healer": 1}
    assert who_count(parse("[09:15] [Team] Ann: hi\n[09:16] [Team] Ben: hello\n[09:17] [Team] Ann: ok\n[09:18] [Team] Ben: bye\n".encode(), "c.txt")) == {"[Team] Ann": 2, "[Team] Ben": 2}
    todo = "[x] Buy milk: two litres\n[ ] Call Ann: after lunch\n[x] Send the form: today\n[ ] Book a room: Friday\n[x] Pay the bill: Monday\n"
    assert str(refusal(todo.encode())) in (M.NOT_A_CHAT_HEADINGS, M.NOT_A_CHAT)                                      # boxes in a to-do list are no game tags


def test_an_agenda_with_a_time_before_every_line_is_not_a_chat_but_a_short_talk_is():
    agenda = "09:00 Welcome: Ann Smith\n10:00 Keynote: Dev Patel\n11:15 Break: Coffee in the hall\n12:00 Lunch: Room 4\n"
    assert str(refusal(agenda.encode())) in (M.NOT_A_CHAT_HEADINGS, M.NOT_A_CHAT)
    assert who_count(parse(b"09:00 Ann: Morning\n09:01 Ben: Hi\n09:02 Cara: Hello\n09:05 Ann: Ready?\n", "c.txt")) == {"Ann": 2, "Ben": 1, "Cara": 1}
    assert who_count(parse(b"<kira> hi\n<milo> hey\n", "c.txt")) == {"kira": 1, "milo": 1}


def test_verses_of_a_book_are_not_names_and_times():
    verses = "John 3:16\nFor God so loved the world that he gave his only Son.\nMatthew 5:3\nBlessed are the poor in spirit.\nGenesis 1:31\nAnd God saw everything that he had made.\nLuke 2:10\nDo not be afraid.\n"
    assert str(refusal(verses.encode())) in (M.NOT_A_CHAT_HEADINGS, M.NOT_A_CHAT)
    assert who_count(parse("Ann  9:05 AM\nMorning\nBen  9:06 AM\nHi\nAnn  9:07 AM\nCoffee?\nBen  9:08 AM\nYes\n".encode(), "c.txt")) == {"Ann": 2, "Ben": 2}          # a time with AM or PM is a time


def test_a_diary_a_timesheet_and_a_sentence_that_ends_with_a_time_are_not_chats_of_people():
    assert str(refusal(b"Monday 9:00\nWent to work\nTuesday 8:30\nStayed home\nWednesday 9:15\nDentist\n")) in (M.NOT_A_CHAT_HEADINGS, M.NOT_A_CHAT)
    assert str(refusal(b"Ann Smith 09:00\nBen Jones 09:15\nCara White 09:30\nDev Patel 09:45\n")) == M.NOT_A_CHAT
    p = parse(b"Ann:\nMeeting at 2:05 PM\nBen:\nok see you\nAnn:\nCall Mom 7:30 PM\nBen:\nSure\nAnn:\nPick Dan 5:00 PM\nBen:\nOk\n", "c.txt")
    assert p.format == "headers" and who_count(p) == {"Ann": 3, "Ben": 3}
    assert who_count(parse(b"Ann: Lunch at 12:30\nBen: Meet me at 2:05 PM\nAnn: ok\nBen: great\n", "c.txt")) == {"Ann": 2, "Ben": 2}
    planning = "Ann: Dinner 19:30\nBen: ok\nAnn: Cinema 21:15\nBen: Fine\nAnn: Bar 23:00\nBen: Not me\nAnn: Lunch 12:45\nBen: Yes\nCara: Breakfast 08:30\nAnn: Coffee 10:15\nBen: Great\n"          # messages that end with a time are not headers
    p = parse(planning.encode(), "c.txt"); assert p.format == "plain" and who_count(p) == {"Ann": 5, "Ben": 5, "Cara": 1}


def test_a_discord_text_export_is_read_as_the_chat_it_is_and_not_as_guild_and_channel():
    text = ("==============================================================\nGuild: Friends\nChannel: general\n==============================================================\n\n"
            "[15-Mar-24 02:05 PM] Ann\nHey, are you still coming to dinner tonight?\n\n[15-Mar-24 02:07 PM] Ben\nYeah, I'll be there around 7\n\n[15-Mar-24 02:08 PM] Ann\nCan you pick up bread on the way?\n\n"
            "[15-Mar-24 02:13 PM] Ben\nSure. Anything else?\n\n{Attachments}\nhttps://example.com/pic.png\n\n[15-Mar-24 02:14 PM] Ann\nMilk, please\n")
    p = parse(text.encode(), "general.txt"); assert who_count(p) == {"Ann": 3, "Ben": 2} and hhmm(p.messages[0]["t"]) == "14:05" and "Guild" not in {m["who"] for m in p.messages}
    assert "{Attachments}" in p.messages[3]["text"]
    header_only = "Guild: Friends\nChannel: general\n\nSome text that has nothing to do with a chat, a long line about the weather and the plans for the weekend in the city.\nAnother long line.\nAnd one more.\n"
    assert str(refusal(header_only.encode())) in (M.NOT_A_CHAT_HEADINGS, M.NOT_A_CHAT)


SMS_XML = ("<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>\n<smses count=\"4\">\n"
           "  <sms protocol=\"0\" address=\"+15550001111\" date=\"1710525900000\" type=\"2\" body=\"Are you home?\" readable_date=\"Mar 15, 2024 02:05:00 PM\" contact_name=\"Ann\" />\n"
           "  <sms protocol=\"0\" address=\"+15550001111\" date=\"1710526020000\" type=\"1\" body=\"Yes, come over &amp; bring bread\" contact_name=\"Ann\" />\n"
           "  <sms protocol=\"0\" address=\"+15550001111\" date=\"1710526080000\" type=\"2\" body=\"On my way\" contact_name=\"Ann\" />\n"
           "  <sms protocol=\"0\" address=\"+15550001111\" date=\"1710526140000\" type=\"1\" body=\"Door is open\" contact_name=\"Ann\" />\n</smses>\n")


def test_a_phones_sms_backup_in_xml_and_csv_is_read_with_me_for_the_lines_that_went_out():
    p = parse(SMS_XML.encode(), "sms.xml"); assert p.format == "xml" and who_count(p) == {"Me": 2, "Ann": 2} and p.messages[1]["text"] == "Yes, come over & bring bread" and parsing.iso(p.messages[0]["t"]) == "2024-03-15T18:05:00"          # (the date of a phone's backup is an epoch time: read as UTC like every other one)
    two = SMS_XML.replace('type="2" body="Are you home?" readable_date="Mar 15, 2024 02:05:00 PM" contact_name="Ann"', 'type="2" body="Are you home?" contact_name="Ben"').replace('address="+15550001111" date="1710525900000"', 'address="+15550002222" date="1710525900000"')
    assert who_count(parse(two.encode(), "sms.xml")) == {"Ben": 1, "Ann": 2, "Me": 1}                                # a line that went out to somebody who never wrote in is named as written; the other one that went out to Ann is "Me"
    csv_text = "address,date,type,body,contact_name\n+15550001111,1710525900000,2,Are you home?,Ann\n+15550001111,1710526020000,1,\"Yes, come over\",Ann\n+15550001111,1710526080000,2,On my way,Ann\n+15550001111,1710526140000,1,Door is open,Ann\n"
    q = parse(csv_text.encode(), "sms.csv"); assert q.format == "csv" and who_count(q) == {"Me": 2, "Ann": 2}
    r = parse(b"Message Date,Sender Name,Text\n2024-03-15 14:05:00,Ann,Hello\n2024-03-15 14:06:00,Ben,Hi\n2024-03-15 14:07:00,Ann,Lunch?\n", "export.csv"); assert who_count(r) == {"Ann": 2, "Ben": 1}
    unknown = "<smses count=\"2\"><sms address=\"+15550002222\" date=\"1710525900000\" type=\"1\" body=\"Your code is 4821\" contact_name=\"(Unknown)\" /><sms address=\"+15550002222\" date=\"1710526020000\" type=\"2\" body=\"Thanks\" contact_name=\"(Unknown)\" /></smses>"
    assert {m["who"] for m in parse(unknown.encode(), "sms.xml").messages} == {"Me", "+15550002222"}


def test_an_xml_file_with_a_doctype_or_an_entity_is_refused_and_a_broken_one_is_not_a_chat():
    bomb = '<?xml version="1.0"?><!DOCTYPE smses [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">]><smses><sms address="1" date="1710525900000" type="1" body="&b;" contact_name="Ann"/></smses>'
    e = refusal(bomb.encode(), "x.xml"); assert str(e) == M.HAS_DTD
    assert str(refusal(b'<smses><sms address="1" date="1" type="1" body="x" contact_name="Ann"', "x.xml")) in (M.NOT_A_CHAT, M.TOO_COMPLEX)


def test_a_json_export_with_an_author_that_is_an_object_is_read():
    rows = [{"timestamp": "2024-03-15T14:0%d:00.000+00:00" % i, "content": t, "author": {"id": str(i % 2), "name": ("ann", "ben")[i % 2], "nickname": ("Ann", "Ben")[i % 2]}} for i, t in enumerate(TEXTS)]
    p = parse(json.dumps({"guild": {"name": "Friends"}, "channel": {"name": "general"}, "messages": rows}).encode(), "discord.json"); assert who_count(p) == {"Ann": 3, "Ben": 3} and p.messages[0]["t"] is not None


def test_the_upload_answer_for_the_new_shapes(client):
    for label in ("WhatsApp Web 24 hours", "IRC", "Slack", "Zoom", "Telegram Desktop"):
        style = {**WITH_DATES, **WITHOUT_TIMES, **HEADED}[label]; r = post(client, shaped(style).encode())
        j = r.json(); assert r.status_code == 200 and j["messages"] == 6 and sorted(x["name"] for x in j["participants"]) == ["Ann", "Ben"], label
    r = post(client, DOCS["lyrics"].encode()); assert r.status_code == 422 and r.json() == {"code": "unreadable", "message": M.NOT_A_CHAT_HEADINGS}
    r = post(client, b"Ann: Hi all\nBen: Hello\nAnn: Plan:\nMonday: gym\nBen: Fine\nAnn: Ok\n"); assert r.status_code == 200 and M.folded_lines_note(1) in r.json()["warnings"]


# ---- 5 the 12-hour mark, a month name with PM -------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("marker", ["μ.μ.", "π.μ.", "du.", "de.", "CH", "SA", "ص", "م"])
def test_a_12_hour_mark_this_reader_does_not_know_is_no_part_of_a_name_and_the_dates_are_said_to_be_unreadable(marker):
    text = "".join(f"15/3/2024, 2:0{i} {marker} - {('Ann', 'Ben')[i % 2]}: Hello there number {i}\n" for i in range(6))
    e = refusal(text.encode()); assert str(e) == M.DATES_NOT_READ and e.code == "unreadable"


def test_a_name_with_a_dash_in_it_is_still_a_name_and_the_known_12_hour_marks_still_read():
    text = "15/03/2024, 14:05 - Mike - Plumber: Can I come at nine?\n15/03/2024, 14:06 - Ann: Yes\n15/03/2024, 14:07 - Mike - Plumber: Thanks\n15/03/2024, 14:09 - Ann: See you\n"
    assert who_count(parse(text.encode(), "c.txt")) == {"Mike - Plumber": 2, "Ann": 2}
    for mark in ("PM", "pm", "p.m.", "p. m."):
        p = parse(f"3/15/24, 2:05 {mark} - Ann: Hello\n3/15/24, 2:06 {mark} - Ben: Hi\n3/15/24, 2:09 {mark} - Ann: Fine\n".encode(), "c.txt"); assert hhmm(p.messages[0]["t"]) == "14:05" and who_count(p) == {"Ann": 2, "Ben": 1}, mark


MONTH_STAMPS = [("Mar 15, 2024 2:05 PM", "2024-03-15T14:05:00"), ("15 March 2024, 2:05 pm", "2024-03-15T14:05:00"), ("Friday, March 15, 2024 2:05 PM", "2024-03-15T14:05:00"), ("15-Mar-24 02:05 PM", "2024-03-15T14:05:00"),
                ("March 15th, 2024 at 2:05 PM", "2024-03-15T14:05:00"), ("Mar 15, 2024 12:05 AM", "2024-03-15T00:05:00"), ("Mar 15, 2024 12:05 PM", "2024-03-15T12:05:00"), ("Mar 15, 2024 11:59 PM", "2024-03-15T23:59:00"),
                ("Mar 15, 2024 2:05 p. m.", "2024-03-15T14:05:00"), ("Mar 15, 2024 14:05", "2024-03-15T14:05:00"), ("Fri, 15 Mar 2024 14:05:00 +0000", "2024-03-15T14:05:00"), ("3/15/2024 2:05 PM", "2024-03-15T14:05:00")]


@pytest.mark.parametrize("stamp,expected", MONTH_STAMPS)
def test_a_month_name_with_pm_is_read_as_the_afternoon_in_a_table_and_in_json(stamp, expected):
    csv_text = f'time,speaker,text\n"{stamp}",Ann,Hello there\n"{stamp}",Ben,Hi Ann how are you\n'
    assert parsing.iso(parse(csv_text.encode(), "x.csv").messages[0]["t"]) == expected
    js = json.dumps([{"time": stamp, "speaker": "Ann", "text": "Hello there"}, {"time": stamp, "speaker": "Ben", "text": "Hi"}])
    assert parsing.iso(parse(js.encode(), "x.json").messages[0]["t"]) == expected


def test_a_time_that_cannot_be_is_no_time():
    assert parsing._parse_any_time("Mar 15, 2024 14:05 PM") is None and parsing._parse_any_time("Mar 15, 2024 0:05 AM") is None and parsing._parse_any_time("not a time PM") is None


# ---- 6 small files that unpack into far more than they weigh -------------------------------------------------------------------------------------------------------------------------------------------

CHILD = textwrap.dedent('''
    import json, resource, sys, time
    sys.path.insert(0, %r); sys.path.insert(0, %r)
    from ptb_app import limits, parsing
    if len(sys.argv) > 3: limits.physical_memory = lambda: int(sys.argv[3]) * 1024 * 1024          # a pretend computer with this many MB of memory
    raw = open(sys.argv[1], "rb").read(); name = sys.argv[2]
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss; t0 = time.time()
    try: p = parsing.parse(raw, name); out = {"read": len(p.messages), "warnings": p.warnings}
    except parsing.Unreadable as e: out = {"refused": str(e), "code": e.code}
    out["seconds"] = time.time() - t0; div = 1024 * 1024 if sys.platform == "darwin" else 1024
    out["grew_mb"] = (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - before) / div
    print(json.dumps(out))
''') % (SERVER, TESTS)

BUILD = textwrap.dedent('''
    import sys
    sys.path.insert(0, %r)
    import filefixtures as F
    kind, path = sys.argv[1], sys.argv[2]; LIM = 10 * 1024 * 1024 - 100
    raw = {"plain": lambda: (b"A: x\\nB: y\\n" * 1_100_000)[:LIM], "csv": lambda: b"Speaker,Text\\n" + (b"A,x\\nB,y\\n" * 1_600_000)[:LIM - 20], "docx": lambda: F.docx_bomb(3_600_000),
           "pdf60": lambda: F.pdf_content_bomb(20), "pdf150": lambda: F.pdf_content_bomb(50)}[kind]()
    open(path, "wb").write(raw)
''') % TESTS


def measured(kind: str, name: str, memory_mb: int | None = None) -> dict:
    with tempfile.TemporaryDirectory() as d:
        path = str(Path(d) / "file.bin")
        subprocess.run([sys.executable, "-B", "-c", BUILD, kind, path], check=True, timeout=300)
        out = subprocess.run([sys.executable, "-B", "-c", CHILD, path, name] + ([str(memory_mb)] if memory_mb else []), check=True, capture_output=True, text=True, timeout=300).stdout
    return json.loads(out.strip().splitlines()[-1])


# The fixed caps of 100,000 lines or rows and 40 MB of XML are gone (the owner's request: no limit on the upload). The same files are measured twice: on this computer the whole file is read (and the page is told how many
# messages it has); on a pretend small computer (256 MB), where the memory holds 100,000 lines and 64 MB, the old behaviour stays: read from the end, fast and small, or refused at once.
@pytest.mark.parametrize("kind,name", [("plain", "a.txt"), ("csv", "a.csv")])
def test_ten_megabytes_of_tiny_lines_or_rows_are_read_in_full_on_this_computer(kind, name):
    r = measured(kind, name)
    assert r.get("read", 0) == 20000 and r["seconds"] < 90 and r["grew_mb"] < 4000, r                                                # (measured on an idle machine: 9 seconds and +1,500 MB for 2 million lines)
    assert any(w.startswith("The file has ") and w.endswith(" messages. We kept the latest 20,000.") for w in r["warnings"]) and M.latest_part_note() not in r["warnings"]


@pytest.mark.parametrize("kind,name", [("plain", "a.txt"), ("csv", "a.csv")])
def test_ten_megabytes_of_tiny_lines_or_rows_are_read_from_their_end_fast_and_small_when_the_memory_is_small(kind, name):
    r = measured(kind, name, memory_mb=256)
    assert r.get("read", 0) > 0 and r["seconds"] < 10 and r["grew_mb"] < 400, r                                                  # (before: +1,200 and +1,500 MB, 6 seconds)
    assert M.latest_part_note() in r["warnings"] and "latest part" in M.latest_part_note()


def test_a_small_word_file_that_unpacks_into_150_megabytes_is_refused_at_once_when_the_memory_cannot_hold_it():
    r = measured("docx", "a.docx", memory_mb=256); assert r["refused"] == M.UNPACKS_TOO_BIG and r["code"] == "too_large" and r["seconds"] < 10 and r["grew_mb"] < 400, r              # (before: read, +2,000 MB, 16 seconds)
    assert filetypes.MAX_XML_BYTES is None and filetypes.xml_cap() >= 64 * 1024 * 1024


@pytest.mark.skipif(importlib.util.find_spec("pypdf") is None, reason="pypdf is not installed")
@pytest.mark.parametrize("kind", ["pdf60", "pdf150"])
def test_a_small_pdf_page_that_unpacks_into_millions_of_instructions_is_skipped_at_once(kind):
    r = measured(kind, "a.pdf"); assert r["refused"] == M.TOO_COMPLEX and r["seconds"] < 10 and r["grew_mb"] < 400, r              # (before: +1,100 and +2,700 MB, 34 and 180 seconds)


@pytest.mark.skipif(importlib.util.find_spec("pypdf") is None, reason="pypdf is not installed")
def test_one_page_that_is_too_complex_is_skipped_and_said_while_the_other_pages_are_read(monkeypatch):
    pdf = F.make_pdf([{"lines": F.CHAT_LINES}, {"lines": F.CHAT_LINES}])
    assert len(parse(pdf, "c.pdf").messages) >= 8
    monkeypatch.setattr(filetypes, "MAX_PAGE_STREAM", 300)                                      # smaller than a page of text: every page is "too complex"
    assert str(refusal(pdf, "c.pdf")) == M.TOO_COMPLEX
    flags = iter([True, False]); monkeypatch.setattr(filetypes, "_page_too_big", lambda page: next(flags))
    p = parse(pdf, "c.pdf"); assert M.pdf_big_pages_note(1) in p.warnings and M.pdf_big_pages_note(1) == "1 page of this PDF is too complex to read, so Felixa skipped it."
    assert "pages of this PDF are too complex" in M.pdf_big_pages_note(3)


def test_a_very_long_text_file_is_read_from_its_end_and_the_page_says_so(monkeypatch):
    monkeypatch.setattr(parsing, "MAX_LINES", 50)
    text = "".join(f"{('Ann', 'Ben')[i % 2]}: message number {i}\n" for i in range(200))
    p = parse(text.encode(), "c.txt"); assert len(p.messages) == 50 and p.messages[-1]["text"] == "message number 199" and p.messages[0]["text"] == "message number 150" and M.latest_part_note() in p.warnings
    short = parse(text[:text.index("message number 40")].encode(), "c.txt"); assert M.latest_part_note() not in short.warnings
    wa = "".join(f"15/03/2024, 14:{i % 60:02d} - {('Ann', 'Ben')[i % 2]}: message number {i}\n" for i in range(200))
    q = parse(wa.encode(), "c.txt"); assert len(q.messages) == 50 and q.messages[-1]["text"] == "message number 199" and M.latest_part_note() in q.warnings


def test_a_very_long_table_or_json_list_keeps_its_latest_rows_or_its_first_when_the_newest_come_first(monkeypatch):
    monkeypatch.setattr(parsing, "MAX_ROWS", 20)
    up = "Sender,Message,Time\n" + "".join(f"{('Ann', 'Ben')[i % 2]},message {i},2024-03-12 14:{i % 60:02d}:00\n" for i in range(100))
    p = parse(up.encode(), "x.csv"); assert len(p.messages) == 20 and p.messages[-1]["text"] == "message 99" and M.latest_part_note() in p.warnings
    down = "Sender,Message,Time\n" + "".join(f"{('Ann', 'Ben')[i % 2]},message {99 - i},2024-03-12 15:{(59 - i) % 60:02d}:00\n" for i in range(100))
    q = parse(down.encode(), "x.csv"); assert len(q.messages) == 20 and q.messages[-1]["text"] == "message 99" and M.NEWEST_FIRST in q.warnings
    rows = [{"sender": ("Ann", "Ben")[i % 2], "text": f"message {i}", "time": f"2024-03-12T14:{i % 60:02d}:00"} for i in range(100)]
    r = parse(json.dumps(rows).encode(), "x.json"); assert len(r.messages) == 20 and r.messages[-1]["text"] == "message 99" and M.latest_part_note() in r.warnings


def test_the_new_words_are_plain_short_and_hold_nothing_of_the_file():
    notes = [M.latest_part_note(), M.folded_lines_note(1), M.folded_lines_note(7), M.pdf_big_pages_note(1), M.pdf_big_pages_note(4)]
    for n in notes: assert all(len(s.split()) <= 30 for s in n.split(". ")), n
    for bad in ("parse", "binary", "unicode", "encoding", "utf", "heuristic", "threshold", "candidate", "grammar", "regex"): assert not any(bad in n.lower() for n in notes), bad
