"""Fixes from the audit of the file reader (parsing.py, file_messages.py, headings.py). Every file here is made up and small. The tests of a fix failed before it and pass after it; the ones that say "stays", "still" or "keeps" pass before and after (they show that no safeguard was weakened).

  1  a document of "Label: text" lines (recipe, changelog, minutes, shopping list) is not a chat of made-up people; a time or a number is never a name; real chats are still read
  2  a contact that is not saved (a phone number, an emoji, "[Work] Ben", "<Ben>", "123") is a speaker in lines that start with a date and a time; what is still left out is counted, with its name
  3  an absurd number or date in a JSON file, and a lone surrogate, never give a server error
  4  Spanish "p. m." / "a. m.", year-first dates and French "à" are read; a date style that is not known is said in plain words
  5  a table with no who/text columns is said in plain words; the two time warnings agree
  6  Telegram text that is a list is joined; Instagram and Messenger JSON is read (newest first is turned around, Latin-1 text is repaired); nothing is dropped without being counted"""
import importlib.util, json, logging, random
from pathlib import Path
import pytest
import filefixtures as F
from ptb_app import file_messages as M, headings, parsing
from ptb_app.parsing import Unreadable, parse, plausible_speaker

SAMPLE = Path(__file__).resolve().parent.parent / "server" / "ptb_app" / "sample_chat.txt"
needs_pypdf = pytest.mark.skipif(importlib.util.find_spec("pypdf") is None, reason="pypdf is not installed")
MARK = "zebrasecret"                                            # a word that sits inside made-up files and must never come back in an answer or a log


def who_text(p): return [(m["who"], m["text"]) for m in p.messages]
def post(client, raw: bytes, name: str = "chat.txt"): return client.post("/api/upload", files={"file": (name, raw, "text/plain")})
def refusal(raw: bytes, name: str = "x.txt") -> Unreadable:
    with pytest.raises(Unreadable) as e: parse(raw, name)
    return e.value
def hhmm(t): return parsing.iso(t)[11:16]


# ---- 1 documents are not chats -------------------------------------------------------------------------------------------------------------------------------------------------------------

DOCUMENTS = {
    "recipe": "Recipe: Pancakes\nServes: 4\nPrep time: 10 minutes\nCook time: 15 minutes\nIngredients: flour, eggs, milk, sugar\nMethod: mix everything and fry in a pan\nTip: serve with fruit\n",
    "changelog": "Added: dark mode\nFixed: login bug on phones\nChanged: faster start\nRemoved: old export\nNote: needs version 2\nSecurity: patched one hole\n",
    "minutes": "Meeting: Weekly sync\nDate: 12 March\nAttendees: Ann, Ben, Cho\nAgenda: budget review\nDecision: approved\nAction: Ann to send the report\nNext meeting: Friday\n",
    "shopping list": "Milk: 2\nBread: 1\nEggs: 12\nButter: 1\nApples: 6\nCoffee: 1\nSugar: 1\n",
    "price list": "Coffee: 3.50\nTea: 2.80\nCake: 4.20\nSoup: 5.00\nSalad: 6.50\nJuice: 3.00\n",
    "cv": "Name: John Smith\nEmail: john@example.com\nPhone: 555 0100\nAddress: 1 Main Street\nSkills: python, sql, excel\nExperience: five years in finance\nEducation: BSc economics\nLanguages: English and French\nHobbies: chess and running\nReferences: on request\n",
    "config": "name: demo-service\nversion: 1.2.3\nauthor: Some Team\nlicense: MIT\ndescription: a small tool that does one thing well\nrepository: example-org\nkeywords: tool, demo, small\nmain: index.js\nscripts: build and test\nhomepage: our website\n",
    "headers": "Host: example.com\nUser-Agent: curl and friends\nAccept: anything at all\nContent-Type: text and plain\nContent-Length: five bytes\nConnection: close it now\nCookie: a is b\nReferer: none at all\n",
    "week plan": "Monday: gym\nTuesday: rest\nWednesday: run\nThursday: rest\nFriday: swim\nSaturday: hike\nSunday: rest\n",
    "form": "Name: Ann Lee\nAge: 34\nCity: Paris\nCountry: France\nPhone: 555 0100\nEmail: ann@example.com\n",
    "project card": "Project: Atlas\nOwner: Dana\nStatus: in progress\nPriority: high\nDue: 30 April\nNext step: review the plan\n",
    "changelog with many repeats": "Added: dark mode\nAdded: new export\nAdded: shortcuts\nFixed: login bug\nFixed: crash on start\nFixed: slow search\nChanged: faster start\nRemoved: old export\nFixed: typo in menu\nAdded: help page\n",
    "five notes": "Note: the plan changes on Friday.\nTodo: send the report to the team.\nWarning: the door is open at night.\nTip: bring a coat on the hill.\nSummary: we met and we agreed on a plan.\n",
    "name on its own line": "Ingredients:\nflour\neggs\nMethod:\nmix and fry\nTip:\nserve warm\nNotes:\nnone\n",
    "six labels nobody knows": "Hotfix: crash on start\nPatch: slow search\nPolish: new icons\nCleanup: old files\nTweak: bigger buttons\nDocs: new guide\n",
    # (wave 3: "five names that write once, nobody talking" and "a status list of five people" are no longer refused. Five people who each write one plain line are a real group chat as often as a list,
    # so they are read with the warning "Some names may be headings"; see tests/test_audit3_files.py.)
}


@pytest.mark.parametrize("label", sorted(DOCUMENTS))
def test_a_document_of_label_lines_is_refused_in_plain_words(label):
    e = refusal(DOCUMENTS[label].encode())
    assert type(e) is Unreadable and e.code == "unreadable" and str(e) == M.NOT_A_CHAT_HEADINGS, label
    assert str(e).startswith("This does not look like a chat.") and "headings" in str(e) and "Pancakes" not in str(e) and "flour" not in str(e)


def test_the_refusal_is_the_same_whatever_the_name_of_the_file():
    for name in ("recipe.txt", "chat.csv", "notes", "Ewa and Ting.csv.pdf", "recipe.json"):
        assert str(refusal(DOCUMENTS["recipe"].encode(), name)) == M.NOT_A_CHAT_HEADINGS, name


def test_a_recipe_in_a_word_table_and_a_word_file_with_headings_are_refused():
    rows = [["Recipe", "Pancakes"], ["Serves", "4"], ["Prep time", "10 minutes"], ["Cook time", "15 minutes"], ["Method", "mix and fry"], ["Tip", "serve with fruit"]]
    assert str(refusal(F.make_docx(F.table(rows)), "recipe.docx")) == M.NOT_A_CHAT_HEADINGS
    assert str(refusal(F.docx_lines(DOCUMENTS["name on its own line"].strip().split("\n")), "recipe.docx")) == M.NOT_A_CHAT_HEADINGS


@needs_pypdf
def test_a_recipe_pdf_with_picture_pages_says_so_and_still_offers_to_read_the_pictures():
    pdf = F.make_pdf([{"image": True}, {"lines": DOCUMENTS["recipe"].strip().split("\n")}])
    e = refusal(pdf, "recipe.pdf")
    assert str(e) == f"{M.NOT_A_CHAT_HEADINGS} 1 of the 2 pages in this PDF is a picture, and Felixa cannot read pictures." and e.offer == "ocr" and e.code == "unreadable"


@needs_pypdf
def test_a_recipe_pdf_without_pictures_gets_only_the_plain_words():
    assert str(refusal(F.text_pdf(DOCUMENTS["recipe"].strip().split("\n")), "recipe.pdf")) == M.NOT_A_CHAT_HEADINGS


BORDERLINE = {
    "four owners with one task each and a repeat": "Ann: send the report\nBen: book the room\nCara: call the client\nDev: fix the bug\nAnn: done\n",
    "short status chat": "Dana: Standup moved to 10\nMarcus: Noted\nPriya: Slides attached\nLena: Who has the link?\nTom: Build is green\n",          # one question: it may be a chat
}


@pytest.mark.parametrize("label", sorted(BORDERLINE))
def test_a_file_that_could_still_be_a_chat_is_read_with_a_plain_warning(label):
    p = parse(BORDERLINE[label].encode(), "x.txt")
    assert p.format == "plain" and len(p.messages) == 5 and M.MAYBE_HEADINGS in p.warnings
    assert M.MAYBE_HEADINGS == "Some names may be headings, not people. Check the people listed here. If this is not a chat, use a different file."


# chats that must still be read, with no warning about headings
CHATS = {
    "fixture chat of two": F.CHAT,
    "five lines": "Ann: Hi, are you coming tonight?\nBen: Yes, at eight.\nAnn: Great, see you there.\nBen: See you.\nAnn: Bring the book please.\n",
    "three people": "Ann: Morning all\nBen: Morning\nCleo: Hi there\nAnn: Who is bringing the cake?\nCleo: I can do that\nBen: I will bring drinks\nAnn: Perfect, thanks both\nCleo: See you at six\nBen: See you\n",
    "four people": "Amy: Hi team, quick check before the demo\nBen: Slides are ready\nCleo: Data is done\nDan: I will test the link\nAmy: Thanks all\nBen: Anything else?\nCleo: No, that is it\nDan: Good luck\nAmy: Thank you\nBen: See you at nine\n",
    "four people who write once": "Ann: Hi\nBen: Hello\nCleo: Hey\nDan: Morning\n",
    "a group where several people write once or twice": "Amy: Hi all, can you please vote on the dates? I need to book this week.\nBen: I'm good for the 12th to the 16th.\nCleo: 12th works for me too.\nDan: Let me check with work, I'll tell you tonight.\nEve: I can only do the weekend.\nAmy: Great. Dan, are you in?\nDan: Will do.\nCleo: Who is driving from the airport?\nFinn: I can drive, I have a licence.\nAmy: Amazing, thank you Finn.\n",
    "six people who write once": "Amy: Hi all!\nBen: Hello\nCleo: Hey everyone\nDan: Morning\nEve: Hi there\nFinn: Hey\n",
    "eight people": "Amy: Who is in for Friday?\nBen: I am\nCleo: Me too\nDan: Maybe\nEve: Yes please\nFinn: Count me in\nGus: I am out, sorry\nHal: Yes!\nAmy: Great, that is six of us\nBen: Nice\nCleo: Where do we meet?\nAmy: At the station, eight o'clock\n",
    "twelve people": "Amy: hi\nBen: hello\nCleo: hey\nDan: yo\nEve: hi all\nFinn: sup\nGus: hey\nHal: hi\nIan: hello\nJan: hey\nKim: hi\nLee: hello\nAmy: who is up for lunch?\nBen: me\nCleo: me too\n",
    "Mom": "Mom: Dinner at 7?\nSam: Sure\nMom: Don't be late\nSam: I won't\nMom: Love you\nSam: Love you too\n",
    "Coach": "Coach: Practice at 5 today\nSam: ok\nCoach: Be on time please\nSam: I will\nCoach: Bring water\nSam: Got it\n",
    "Note and Tip": "Note: Hi Tip\nTip: Hello Note\nNote: How are you?\nTip: Fine, you?\nNote: Good thanks\nTip: Great\n",
    "Mom Dad Coach Sam": "Mom: Dinner at seven\nDad: I will be late\nCoach: Practice is moved\nSam: Okay, thanks everyone\nMom: Fine\nDad: Sorry\nCoach: See you\nSam: Bye\n",
    "gamers": "Dragon: gg\nNoob123: lol\nProGamer: ez\nxX_Kat_Xx: wp\nDragon: rematch?\nNoob123: sure\nProGamer: brb\nxX_Kat_Xx: ok\n",
    "contacts named with their job": "Mike gym: ok see you\nDan plumber: tomorrow at 8\nSarah work: sounds good\nMum: love you\nJohn from school: thanks\nAnna dentist: confirmed\n",
    "speaker numbers": "Speaker 1: Welcome everyone to the meeting.\nSpeaker 2: Thank you for having us.\nSpeaker 3: Happy to be here.\nSpeaker 4: Let us begin.\nSpeaker 1: First item is the budget.\nSpeaker 2: We are on track.\n",
    "customer service": "Customer: I want to return this.\nAgent: Do you have the receipt?\nCustomer: Yes, here.\nAgent: Thank you, one moment.\nCustomer: Thanks.\nAgent: Done.\n",
    "Spanish": "Jon: Hola Mia, cuanto tiempo. Puedes venir a cenar el viernes?\nMia: Gracias, pero ya tengo planes el viernes.\nJon: No pasa nada. Y el sabado?\nMia: Estoy fuera este fin de semana, lo siento.\n",
}


@pytest.mark.parametrize("label", sorted(CHATS))
def test_real_chats_are_still_read_and_get_no_warning_about_headings(label):
    text = CHATS[label]; lines = text.strip().split("\n"); p = parse(text.encode(), "chat.txt")
    assert p.format == "plain" and len(p.messages) >= 2 and M.MAYBE_HEADINGS not in p.warnings, label
    assert p.messages[0]["text"].startswith(lines[0].split(": ", 1)[1].split("\n")[0])
    everything = "\n".join(m["text"] for m in p.messages)
    assert all(l.split(": ", 1)[1] in everything for l in lines)                                           # no line of the chat is lost, whoever wrote it
    if label in ("fixture chat of two", "five lines", "three people", "four people", "Mom", "Coach", "Note and Tip", "Mom Dad Coach Sam", "gamers", "customer service", "Spanish", "four people who write once", "six people who write once", "contacts named with their job"):
        assert len(p.messages) == len(lines), label                                                          # where nobody is a stray label, every line is a message


def test_the_sample_chat_and_a_chat_with_dates_whose_names_are_headings_are_still_chats():
    sample = parse(SAMPLE.read_bytes(), "s.txt"); assert sample.format == "bracketed" and len(sample.messages) >= 30 and len({m["who"] for m in sample.messages}) >= 2 and M.MAYBE_HEADINGS not in sample.warnings
    dated = "".join(f"[2024-03-11 09:{i:02d}] {w}: {t}\n" for i, (w, t) in enumerate([("Note", "Hi"), ("Tip", "Hello"), ("Action", "Ok"), ("Question", "Why"), ("Answer", "Because"), ("Summary", "Fine")]))
    p = parse(dated.encode(), "log.txt"); assert p.format == "bracketed" and len(p.messages) == 6 and p.messages[0]["who"] == "Note" and M.MAYBE_HEADINGS not in p.warnings          # with times it is a chat, whatever the names are
    wa = "".join(f"12/03/2024, 10:0{i} - {w}: {t}\n" for i, (w, t) in enumerate([("Recipe", "Hi"), ("Method", "Hello"), ("Tip", "Ok"), ("Notes", "Why")]))
    assert parse(wa.encode(), "c.txt").format == "whatsapp"


def test_names_that_are_headings_are_judged_by_the_shape_of_the_whole_file():
    assert headings.verdict([("Mom", "Dinner at 7?"), ("Sam", "Sure")] * 4) == ""                                                      # two people: a talk
    assert headings.verdict([("Ann", "x"), ("Ben", "y"), ("Cleo", "z")]) == "maybe"                                                  # three names, each once, nobody talking: read, with the warning (wave 3)
    assert headings.verdict([(n, "flour, eggs") for n in ("Recipe", "Serves", "Method", "Tip", "Note", "Prep time")]) == "yes"          # six headings, once each
    assert headings.verdict([(n, "flour, eggs") for n in ("Recipe", "Serves", "Method", "Tip")]) == "yes"                               # headings AND values, four of them
    assert headings.verdict([("Recipe", "Hi, can you come?"), ("Serves", "Sure!"), ("Method", "Thanks, see you"), ("Tip", "Ok")]) == "maybe"   # headings, but said to someone
    assert headings.verdict([(n, "hello there, how are you?") for n in ("Amy", "Ben", "Cleo", "Dan", "Eve", "Finn", "Gus")]) == ""     # seven names that are names
    assert headings.verdict([(n, "x") for n in ("Amy", "Ben", "Cleo", "Dan")] * 5) in ("", "maybe")                                                # everybody writes five times: a chat (wave 3: in one fixed order and with nothing said to anyone it is read with the warning, not refused)
    assert headings.verdict([]) == ""
    assert headings.label_like("Prep time") and headings.label_like("Verse 1") and headings.label_like("Date and time") and not headings.label_like("Dan plumber") and not headings.label_like("Speaker 1")
    assert headings.data_like("10 minutes") and headings.data_like("$3.50") and headings.data_like("12 March") and not headings.data_like("1 Main Street") and not headings.data_like("two")
    assert headings.value_like("flour, eggs, milk") and not headings.value_like("Can you come?") and not headings.value_like("thanks a lot") and not headings.value_like("I will do it.")


def test_the_words_of_the_check_never_hold_the_file(client, caplog):
    caplog.set_level(logging.DEBUG)
    text = DOCUMENTS["recipe"].replace("Pancakes", MARK)
    r = post(client, text.encode()); assert r.status_code == 422 and r.json() == {"code": "unreadable", "message": M.NOT_A_CHAT_HEADINGS} and MARK not in r.text
    r = post(client, BORDERLINE["short status chat"].replace("Dana", MARK).encode()); assert r.status_code == 200 and M.MAYBE_HEADINGS in r.json()["warnings"]
    assert MARK not in caplog.text and "upload refused code=unreadable kind=text" in caplog.text


def test_the_upload_answer_keeps_its_shape_for_a_borderline_file(client):
    j = post(client, BORDERLINE["short status chat"].encode()).json()
    assert set(j) == {"upload_id", "filename", "format", "messages", "participants", "ignored_lines", "contact_only", "pasted_blocks", "repeated_messages", "first_at", "last_at", "has_times", "preview", "warnings"}
    assert j["messages"] == 5 and len(j["participants"]) == 5 and M.MAYBE_HEADINGS in j["warnings"]


# ---- 1b a time or a number is never a name --------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["7 PM", "9 AM", "9am", "7pm", "9:30 a. m.", "12:05 P.M.", "5.30 pm", "10:30", "07:30:15", "7", "12 pm"])
def test_a_time_or_a_number_is_never_a_name(name):
    assert not plausible_speaker(name)


@pytest.mark.parametrize("name", ["Mom", "Coach", "Note", "Tip", "PM", "AM Radio", "Kim 7", "2 Chainz", "Sam 2", "Dr. Lee"])
def test_words_and_names_with_a_number_are_still_names(name):
    assert plausible_speaker(name)


def test_lines_that_start_with_a_time_are_not_new_speakers():
    times = "".join(f"{['7 PM', '9 AM', '10:30', '8 PM'][i % 4]}: {['hello there', 'ok see you', 'sure thing', 'please answer me'][i % 4]}\n" for i in range(30))
    assert str(refusal(times.encode())) == M.NOT_A_CHAT                                                           # was: a chat of "7 PM", "9 AM" and "8 PM"
    chat = "Ann: Plan for tomorrow\n9 AM: gym\n12 PM: lunch\nBen: ok\nAnn: fine\nBen: see you\n"
    p = parse(chat.encode(), "c.txt"); assert [m["who"] for m in p.messages] == ["Ann", "Ben", "Ann", "Ben"] and p.messages[0]["text"] == "Plan for tomorrow\n9 AM: gym\n12 PM: lunch"


# ---- 2 a contact that is not saved -------------------------------------------------------------------------------------------------------------------------------------------------------------

ASK = ["Can we meet on Friday?", "No, not this week.", "Please, just one coffee.", "I said no.", "One more try, please?", "Stop asking."]
STYLES = {"android 24 hours": "12/03/2024, 10:0{m} - {w}: {x}", "android 12 hours": "3/12/24, 10:0{m} AM - {w}: {x}", "ios": "[12/03/2024, 10:0{m}:00] {w}: {x}", "ios 12 hours": "[3/12/24, 10:0{m}:00 AM] {w}: {x}",
          "bracketed": "[2024-03-12 10:0{m}] {w}: {x}", "year first": "2024-03-12 10:0{m} - {w}: {x}"}
CONTACTS = ["+1 416 555 0199", "+44 7700 900123", "‪+1 416 555 0199‬", "[Work] Ben", "<Ben>", "❤️", "\U0001f60d\U0001f60d", "123", "María de los Ángeles Fernández González de la Torre", "Banco Nacional de Crédito Rural", "~ Ben"]


def dated(fmt: str, other: str) -> bytes:
    return "\n".join(fmt.format(w="Ann" if i % 2 == 0 else other, x=x, m=i) for i, x in enumerate(ASK)).encode() + b"\n"


@pytest.mark.parametrize("style", sorted(STYLES))
@pytest.mark.parametrize("other", CONTACTS)
def test_the_lines_of_a_contact_that_is_not_saved_are_messages(style, other):
    p = parse(dated(STYLES[style], other), "chat.txt")
    shown = other.strip("‪‬")
    assert len(p.messages) == 6 and p.ignored == 0 and [m["who"] for m in p.messages] == ["Ann", shown] * 3, (style, other)
    assert [m["text"] for m in p.messages] == ASK and not [w for w in p.warnings if "one speaker" in w or "left out" in w or "ignored" in w]


def test_the_lines_that_follow_a_message_of_an_unsaved_contact_stay_with_it():
    wa = "12/03/2024, 10:00 - Ann: Can we meet?\n12/03/2024, 10:01 - +1 416 555 0199: No.\nNot this week.\nSorry.\n12/03/2024, 10:02 - Ann: Ok\n"
    p = parse(wa.encode(), "c.txt"); assert who_text(p) == [("Ann", "Can we meet?"), ("+1 416 555 0199", "No.\nNot this week.\nSorry."), ("Ann", "Ok")]


def test_a_plain_name_text_line_keeps_the_strict_rule_for_names():
    plain = "Ann: Can we meet?\nBen: No.\n+1 416 555 0199: Not this week.\nAnn: Please?\nBen: I said no.\n123: not a name\n"
    p = parse(plain.encode(), "c.txt"); assert p.format == "plain" and {m["who"] for m in p.messages} == {"Ann", "Ben"} and "+1 416 555 0199: Not this week." in p.messages[1]["text"]


def test_system_lines_with_a_colon_are_still_system_lines():
    wa = ("12/03/2024, 10:00 - Ann created group \"Plans: dinner\"\n12/03/2024, 10:01 - Ann: Hello\n12/03/2024, 10:02 - Ben: Hi\n12/03/2024, 10:03 - You changed the group description to: Weekly plans for the team\n"
          "12/03/2024, 10:04 - Ann changed the subject to \"Plans: lunch\"\n12/03/2024, 10:05 - Ann: Ok\n")
    p = parse(wa.encode(), "c.txt")
    assert [m["who"] for m in p.messages] == ["Ann", "Ben", "Ann"] and p.ignored == 3 and not [w for w in p.warnings if "left out" in w]


def test_lines_that_are_still_left_out_are_counted_with_their_name():
    wa = "12/03/2024, 14:05 - Ann: Hello\n12/03/2024, 14:06 - §¦°: Hi\n12/03/2024, 14:07 - §¦°: Hi again\n12/03/2024, 14:09 - Ann: Can we meet?\n12/03/2024, 14:15 - Bob: Not now\n"
    p = parse(wa.encode(), "c.txt")
    assert [m["who"] for m in p.messages] == ["Ann", "Ann", "Bob"] and p.ignored == 0                                  # they are not "media and system lines"
    assert '2 lines from "§¦°" were left out. We could not read that as a name.' in p.warnings
    one = parse(wa.replace("14:07 - §¦°", "14:07 - Bob").encode(), "c.txt"); assert '1 line from "§¦°" was left out. We could not read that as a name.' in one.warnings
    br = "[2024-03-11 09:02] Dana: Morning\n[2024-03-11 09:03] §¦°: Hi\n[2024-03-11 09:05] Marcus: Hello\n[2024-03-11 09:09] Dana: ok\n"
    assert '1 line from "§¦°" was left out. We could not read that as a name.' in parse(br.encode(), "c.txt").warnings


def test_many_names_that_were_left_out_are_summed_up_and_a_name_that_is_not_fit_to_show_is_not_shown():
    lines = []
    for i in range(6):
        lines += [f"12/03/2024, 14:0{i} - {'Ann' if i % 2 else 'Bob'}: ok {i}", f"12/03/2024, 14:1{i} - §{chr(0xa6) * (i + 1)}: hello"]
    w = parse(("\n".join(lines) + "\n").encode(), "c.txt").warnings
    assert sum(1 for x in w if "was left out. We could not read that as a name" in x) == 3 and "3 more lines with other names we could not read were left out." in w
    w = parse("12/03/2024, 14:05 - Ann: Hello\n12/03/2024, 14:06 - Bad\ufffdname: Hi\n12/03/2024, 14:09 - Bob: Can we meet?\n12/03/2024, 14:15 - Ann: Now\n".encode(), "c.txt").warnings
    assert "1 line with a name we could not read was left out." in w and "Bad" not in " ".join(w)                                  # a name with a lost character is not shown
    quoted = parse('12/03/2024, 14:05 - Ann: Hello\n12/03/2024, 14:06 - \u00a7"\u00a7: Hi\n12/03/2024, 14:09 - Bob: Can we meet?\n12/03/2024, 14:15 - Ann: Now\n'.encode(), "c.txt").warnings
    assert "1 line with a name we could not read was left out." in quoted
    wordy = parse("12/03/2024, 14:05 - Ann: Hello\n12/03/2024, 14:06 - \u00a7 \u00a7 \u00a7 \u00a7 \u00a7: Hi\n12/03/2024, 14:09 - Bob: Can we meet?\n12/03/2024, 14:15 - Ann: Now\n".encode(), "c.txt").warnings
    assert "1 line with a name we could not read was left out." in wordy                                                             # only what is short like a name (4 words at most) is shown
    too_long = parse(f"12/03/2024, 14:05 - Ann: Hello\n12/03/2024, 14:06 - {chr(0xa7) * 70}: Hi\n12/03/2024, 14:09 - Bob: Can we meet?\n12/03/2024, 14:15 - Ann: Now\n".encode(), "c.txt")
    assert too_long.ignored == 1 and not [x for x in too_long.warnings if "left out" in x]                                          # more than 64 characters before the colon is not a name at all: a system line


# ---- 3 absurd numbers and lone surrogates ----------------------------------------------------------------------------------------------------------------------------------------------------

def rows_json(*rows) -> bytes: return json.dumps(list(rows)).encode()


def test_a_json_number_that_is_too_big_to_be_a_time_is_a_time_we_cannot_use():
    big = ('[{"sender":"Ann","message":"hello there friend","timestamp":%s},{"sender":"Ben","message":"hi back to you","timestamp":%s}]' % ("9" * 400, "-" + "9" * 400)).encode()
    p = parse(big, "x.json"); assert who_text(p) == [("Ann", "hello there friend"), ("Ben", "hi back to you")] and all(m["t"] is None for m in p.messages) and M.NO_TIMES in p.warnings
    for t in ('1e999', '-1e999', 'NaN', '1.5e308', '"0001-01-01T00:00:00+05:00"', '"9999-12-31T23:59:59-05:00"', '"Tue, 12 Mar 99999999999999999999 10:00:00 +0000"', '"' + "9" * 400 + '"'):
        raw = ('[{"sender":"Ann","message":"hello there friend","time":%s},{"sender":"Ben","message":"hi","time":"x"}]' % t).encode()
        assert len(parse(raw, "x.json").messages) == 2, t[:30]


def test_a_huge_number_does_not_stop_the_upload(client):
    big = ('[{"sender":"Ann","message":"hello there friend","timestamp":%s},{"sender":"Ben","message":"hi back to you","timestamp":1}]' % ("9" * 400)).encode()
    r = post(client, big, "x.json"); assert r.status_code == 200 and r.json()["messages"] == 2


def test_a_date_in_an_email_header_that_is_too_big_is_ignored():
    raw = ("From: Ann <a@example.com>\nDate: Tue, 12 Mar 99999999999999999999 10:00:00 +0000\nSubject: Plan\n\nCan we meet?\n\nFrom: Bob <b@example.com>\nDate: Tue, 12 Mar 2024 11:00:00 +0000\nSubject: Re: Plan\n\nYes, at noon.\n").encode()
    p = parse(raw, "m.txt"); assert p.format == "email" and [m["who"] for m in p.messages] == ["Ann", "Bob"] and p.messages[0]["t"] is None


def test_a_lone_surrogate_in_a_json_chat_becomes_a_replacement_sign(client):
    raw = b'[{"sender":"Ann","message":"hello \\ud800 there"},{"sender":"Ben","message":"hi \\udfff back"},{"sender":"Ann","message":"ok \\ud83d\\ude00"}]'
    p = parse(raw, "x.json"); assert [m["text"] for m in p.messages] == ["hello � there", "hi � back", "ok \U0001f600"]          # a pair stays a character, a half becomes U+FFFD
    for m in p.messages: m["text"].encode("utf-8")
    r = post(client, raw, "x.json"); assert r.status_code == 200 and r.json()["preview"][0]["text"] == "hello � there"
    r = post(client, b'[{"sender":"An\\ud800n","message":"hello there"},{"sender":"Ben","message":"hi"}]', "x.json")
    assert r.status_code == 422 and r.json()["code"] == "unreadable"                                                 # a name made of a half character is not a name: a plain answer, never a server error


def test_a_lone_surrogate_cannot_come_out_of_any_reader():
    assert parsing.normalize("a\ud800b\udfffc") == "a�b�c" and parsing.scrub("plain") == "plain" and parsing.scrub("café \U0001f600") == "café \U0001f600"


def test_hostile_json_gives_a_chat_or_a_plain_refusal_never_an_error():
    rnd = random.Random(11)
    keys = ["sender", "sender_name", "from", "author", "speaker", "text", "message", "content", "body", "time", "timestamp", "timestamp_ms", "date", "x"]
    odd = [None, True, 0, -1, 10 ** 400, -10 ** 400, 1.5e308, float("inf"), float("nan"), "", " ", "\ud800", "a\udfffb", "cafÃ©", "9" * 400, "0001-01-01T00:00:00+05:00", "Tue, 12 Mar 99999999999999999999 10:00:00 +0000",
           [], {}, ["a", {"type": "link", "text": "x"}], {"text": "hi"}, [[["deep"]]], "Ann", "Ben", "hello there", "2024-03-12T14:05:00", 1710252300, 1710252300000]
    for _ in range(300):
        rows = [{k: rnd.choice(odd) for k in rnd.sample(keys, rnd.randint(0, 6))} for _ in range(rnd.randint(1, 8))]
        raw = json.dumps(rows if rnd.random() < 0.5 else {"messages": rows}, ensure_ascii=rnd.random() < 0.5).encode("utf-8", "surrogatepass")
        try: p = parse(raw, "x.json")
        except Unreadable: continue
        json.dumps({"m": p.messages, "w": p.warnings}, ensure_ascii=False).encode("utf-8")                          # the answer of the upload is written like this: no lone surrogate may be in it


# ---- 4 dates ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_spanish_stamps_with_a_space_in_a_m_and_p_m_are_read():
    lines = ["12/3/24, 2:05 p. m. - Ann: Hola", "12/3/24, 2:06 p. m. - Ben: Que tal", "12/3/24, 12:05 a. m. - Ann: Ya es tarde", "12/3/24, 12:30 p. m. - Ben: Hasta luego", "12/3/24, 9:05 a. m. - Ann: Buenos dias", "12/3/24, 9:06 A. M. - Ben: Hola Ann"]
    p = parse(("\n".join(lines) + "\n").encode(), "chat.txt")
    assert [m["who"] for m in p.messages] == ["Ann", "Ben", "Ann", "Ben", "Ann", "Ben"] and [hhmm(m["t"]) for m in p.messages] == ["14:05", "14:06", "00:05", "12:30", "09:05", "09:06"]
    assert parse(("\n".join(lines).replace("p. m.", "p. m.").replace("a. m.", "a. m.") + "\n").encode(), "chat.txt").messages[0]["who"] == "Ann"          # with the narrow and the hard space of newer phones
    ios = parse("[12/3/24, 2:05:33 p. m.] Ann: Hola\n[12/3/24, 2:06:10 p. m.] Ben: Que tal\n".encode(), "chat.txt"); assert [m["who"] for m in ios.messages] == ["Ann", "Ben"] and hhmm(ios.messages[0]["t"]) == "14:05"


YEAR_FIRST = {"dashes": "2024-03-12 14:0{m} - {w}: {x}", "slashes": "2024/3/12 14:0{m} - {w}: {x}", "slashes and a comma": "2024/3/12, 14:0{m} - {w}: {x}", "dots and spaces": "2024. 03. 12. 14:0{m} - {w}: {x}",
              "French": "12/03/2024 à 14:0{m} - {w} : {x}", "English at": "12/03/2024 at 14:0{m} - {w}: {x}", "German um": "12.03.2024 um 14:0{m} - {w}: {x}", "Finnish klo": "12.3.2024 klo 14.0{m} - {w}: {x}",
              "Dutch": "12-03-2024 14:0{m} - {w}: {x}", "12 hours": "2024-03-12 2:0{m} PM - {w}: {x}"}


@pytest.mark.parametrize("style", sorted(YEAR_FIRST))
def test_year_first_dates_and_a_word_between_date_and_time_are_read(style):
    p = parse(dated(YEAR_FIRST[style], "Ben"), "chat.txt")
    assert p.format == "whatsapp" and [m["who"] for m in p.messages] == ["Ann", "Ben"] * 3 and [m["text"] for m in p.messages] == ASK, style
    assert parsing.iso(p.messages[0]["t"]) == "2024-03-12T14:00:00" and p.messages[1]["t"] - p.messages[0]["t"] == 60


def test_the_day_and_month_rules_stay_the_same():
    day_first = "13/03/2024, 14:05 - Ann: a b c\n13/03/2024, 14:06 - Ben: d e f\n"; assert parsing.iso(parse(day_first.encode()).messages[0]["t"]) == "2024-03-13T14:05:00"
    month_first = "03/13/2024, 14:05 - Ann: a b c\n03/13/2024, 14:06 - Ben: d e f\n"; assert parsing.iso(parse(month_first.encode()).messages[0]["t"]) == "2024-03-13T14:05:00"
    unclear = parse("12/03/2024 à 14:05 - Ann : a b c\n12/03/2024 à 14:06 - Ben : d e f\n".encode()); assert parsing.iso(unclear.messages[0]["t"]) == "2024-03-12T14:05:00" and "We read dates as day/month/year because nothing showed otherwise." in unclear.warnings
    year_first = parse(dated(YEAR_FIRST["dashes"], "Ben")); assert "We read dates as day/month/year because nothing showed otherwise." not in year_first.warnings          # nothing to guess when the year is first


def test_dates_in_a_style_that_is_not_known_are_said_in_plain_words_with_what_can_be_read(client):
    korean = "\n".join(f"2024. 3. 12. 오후 2:0{i}, {'Ann' if i % 2 else 'Ben'} : hi {i}" for i in range(6)) + "\n"
    chinese = "\n".join(f"2024/3/12 下午{2}:0{i} - {'Ann' if i % 2 else 'Ben'}: hi {i}" for i in range(6)) + "\n"
    for text in (korean, chinese):
        e = refusal(text.encode()); assert str(e) == M.DATES_NOT_READ and e.code == "unreadable"
    assert "12/03/2024, 14:05" in M.DATES_NOT_READ and "2024-03-12 14:05" in M.DATES_NOT_READ and "Try a WhatsApp export" not in M.DATES_NOT_READ
    r = post(client, korean.encode()); assert r.status_code == 422 and r.json() == {"code": "unreadable", "message": M.DATES_NOT_READ}
    assert str(refusal(b"The committee met on a cold morning to talk about the new budget for the year.\nSeveral people asked how the money would be spent.\nIt was a long meeting.\n")) == M.NOT_A_CHAT


# ---- 5 tables and the two time warnings ------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name,raw", [("headerless.csv", b'Ann,"Can we meet on Friday, please?",20\nBen,Not this week,21\nAnn,Please just one coffee,22\nBen,I said no,23\n'),
                                      ("semicolon.csv", b"Ann;Can we meet on Friday?\nBen;No not this week\nAnn;Please just one coffee\nBen;I said no\n"),
                                      ("tabs.txt", b"Ann\tCan we meet on Friday?\nBen\tNo not this week\nAnn\tPlease just one coffee\nBen\tI said no\n"),
                                      ("other titles.csv", b"id,value,other\n0,0,0\n1,2,1\n2,4,2\n3,6,3\n"), ("one column.csv", b"Sender,Total\nAnn,5\nBen,7\nCy,9\n")])
def test_a_table_without_the_columns_for_who_and_text_is_said_in_plain_words(name, raw):
    e = refusal(raw, name); assert str(e) == M.NO_COLUMNS and e.code == "unreadable"
    assert "Sender" in M.NO_COLUMNS and "Message" in M.NO_COLUMNS and "Try a WhatsApp" not in M.NO_COLUMNS and "a CSV" not in M.NO_COLUMNS


def test_a_spreadsheet_without_column_titles_gets_the_same_words():
    assert str(refusal(F.make_xlsx([["Ann", "Can we meet?", 1], ["Ben", "No", 2], ["Ann", "Please", 3], ["Ben", "No", 4]]), "x.xlsx")) == M.NO_COLUMNS


def test_a_table_that_names_a_sender_and_a_text_is_still_read_whatever_the_case():
    assert len(parse(b"SENDER,MESSAGE\nAnn,one\nBen,two\n", "x.csv").messages) == 2
    assert len(parse(b"sender_name;content\nAnn;one\nBen;two\n", "x.csv").messages) == 2


def test_there_is_one_wording_for_no_usable_times_and_it_does_not_say_there_are_none():
    p = parse(b"Sam: one\nAlex: two\nSam: three\nAlex: four\n"); assert M.NO_TIMES in p.warnings
    assert M.NO_TIMES == "We found no times we can use, so the time frame cannot be used and patterns about timing cannot be checked."
    from ptb_app import ocr_routes
    csv_bytes = ocr_routes.to_csv([{"who": "Ann", "text": "Hi there", "t": "09:05"}, {"who": "Ben", "text": "Hello", "t": "09:06"}])          # a chat read from pictures: times, but no dates
    assert M.NO_TIMES in parse(csv_bytes, "shot (pictures).csv").warnings


# ---- 6 Telegram, Instagram and Messenger ---------------------------------------------------------------------------------------------------------------------------------------------------

TELEGRAM = {"name": "Chat", "type": "personal_chat", "id": 1, "messages": [
    {"id": 1, "type": "service", "date": "2024-03-12T14:00:00", "actor": "Ann", "action": "create_group", "title": "Plans"},
    {"id": 2, "type": "message", "date": "2024-03-12T14:05:00", "from": "Ann", "from_id": "user1", "text": "Can we meet on Friday?"},
    {"id": 3, "type": "message", "date": "2024-03-12T14:06:00", "from": "Ben", "text": [{"type": "link", "text": "https://example.com"}, " is the place"]},
    {"id": 4, "type": "message", "date": "2024-03-12T14:07:00", "from": "Ann", "text": ["Please ", {"type": "bold", "text": "come"}, " anyway ", {"type": "mention", "text": "@ben"}]},
    {"id": 5, "type": "message", "date": "2024-03-12T14:08:00", "from": "Ben", "photo": "(File not included)", "text": ""},
    {"id": 6, "type": "message", "date": "2024-03-12T14:09:00", "from": None, "from_id": "user9", "text": "who wrote this"},
    {"id": 7, "type": "message", "date": "2024-03-12T14:10:00", "from": "Ben", "text": "No."}]}


def test_telegram_text_that_is_a_list_is_joined_and_nothing_is_dropped_without_a_count(client):
    p = parse(json.dumps(TELEGRAM).encode(), "result.json")
    assert who_text(p) == [("Ann", "Can we meet on Friday?"), ("Ben", "https://example.com is the place"), ("Ann", "Please come anyway @ben"), ("Ben", "No.")]
    assert p.ignored == 2 and "Felixa ignored 2 media and system lines. Message numbers count only the messages that were kept." in p.warnings                  # the service note and the photo
    assert M.nameless_note(1) == "1 message was left out: we could not read who wrote it." and M.nameless_note(1) in p.warnings                                  # the message with no sender
    assert len(p.messages) + p.ignored + 1 == len(TELEGRAM["messages"])
    j = post(client, json.dumps(TELEGRAM).encode(), "result.json").json(); assert j["messages"] == 4 and [x["name"] for x in j["participants"]] == ["Ann", "Ben"] and j["ignored_lines"] == 2


def test_a_telegram_message_with_only_parts_of_text_is_one_message_and_numbers_are_kept():
    rows = [{"from": "Ann", "text": [{"type": "bold", "text": "Hi"}, {"type": "plain", "text": " there"}], "date": "2024-03-12T14:05:00"}, {"from": "Ben", "text": 5, "date": "2024-03-12T14:06:00"}, {"from": "Cy", "text": [], "date": "2024-03-12T14:07:00"}]
    p = parse(json.dumps({"messages": rows}).encode(), "result.json"); assert who_text(p) == [("Ann", "Hi there"), ("Ben", "5")] and p.ignored == 1


MESSENGER = {"participants": [{"name": "Ann"}, {"name": "Ben"}], "messages": [
    {"sender_name": "Ben", "timestamp_ms": 1710252540000, "content": "Ben sent an attachment."},
    {"sender_name": "Ann", "timestamp_ms": 1710252480000, "photos": [{"uri": "x.jpg"}]},
    {"sender_name": "Ben", "timestamp_ms": 1710252420000, "content": "Reacted â\u009d¤ï¸\u008f to your message"},
    {"sender_name": "Ben", "timestamp_ms": 1710252360000, "content": "No, not this week. CafÃ©?"},
    {"sender_name": "Ann", "timestamp_ms": 1710252300000, "content": "Can we meet on Friday? ð\u009f\u0099\u0082"},
    {"sender_name": "ZoÃ«", "timestamp_ms": 1710252200000, "content": "café is fine"}]}


def test_instagram_and_messenger_json_is_read_turned_around_and_repaired(client):
    p = parse(json.dumps(MESSENGER).encode(), "message_1.json")
    assert p.format == "json" and who_text(p) == [("Zoë", "café is fine"), ("Ann", "Can we meet on Friday? \U0001f642"), ("Ben", "No, not this week. Café?")]          # oldest first; the Latin-1 look is repaired
    assert [hhmm(m["t"]) for m in p.messages] == ["14:03", "14:05", "14:06"] and M.NEWEST_FIRST in p.warnings and p.ignored == 3                  # an attachment note, a reaction and a photo
    assert "newest message first" in M.NEWEST_FIRST
    j = post(client, json.dumps(MESSENGER).encode(), "message_1.json").json(); assert j["messages"] == 3 and j["preview"][0]["who"] == "Zoë" and j["has_times"] is True
    p = parse(json.dumps(MESSENGER, ensure_ascii=False).encode("utf-8"), "message_1.json"); assert p.messages[0]["who"] == "Zoë"          # the same file written with the letters themselves


def test_text_that_is_already_right_is_not_repaired_and_a_normal_order_is_not_turned_around():
    rows = [{"sender_name": "Ann", "timestamp_ms": 1710252300000, "content": "café Ã la carte ❤"}, {"sender_name": "Ben", "timestamp_ms": 1710252360000, "content": "Niño and São Paulo"}]
    p = parse(json.dumps(rows).encode(), "m.json"); assert [m["text"] for m in p.messages] == ["café Ã la carte ❤", "Niño and São Paulo"] and M.NEWEST_FIRST not in p.warnings
    assert parsing._utf8_repair("café") == "café" and parsing._utf8_repair("cafÃ©") == "café" and parsing._utf8_repair("Ã") == "Ã"


def test_a_table_that_lists_the_newest_message_first_is_turned_around_too():
    p = parse(b"Sender,Message,Time\nBen,second,2024-03-12 14:06\nAnn,first,2024-03-12 14:05\n", "x.csv")
    assert who_text(p) == [("Ann", "first"), ("Ben", "second")] and M.NEWEST_FIRST in p.warnings
    same = parse(b"Sender,Message,Time\nBen,second,2024-03-12 14:05\nAnn,first,2024-03-12 14:05\n", "x.csv"); assert who_text(same) == [("Ben", "second"), ("Ann", "first")]          # the same minute: the order of the file
    mixed = parse(b"Sender,Message,Time\nBen,b,2024-03-12 14:06\nAnn,a,2024-03-12 14:05\nBen,c,2024-03-12 14:09\n", "x.csv"); assert [m["text"] for m in mixed.messages] == ["b", "a", "c"] and any("not in time order" in w for w in mixed.warnings)


def test_rows_with_no_text_or_no_readable_name_are_counted_in_a_table_too():
    csv_text = "Sender,Message\nAnn,hello there\nBen,\nCy,   \n,a message with no sender\nAnn,second\n§¦°,garbage name\nBen,third\n,\n"
    p = parse(csv_text.encode(), "x.csv")
    assert who_text(p) == [("Ann", "hello there"), ("Ann", "second"), ("Ben", "third")] and p.ignored == 2 and M.nameless_note(2) in p.warnings
    with pytest.raises(Unreadable) as e: parse(b"Sender,Message\n,one\n,two\n", "x.csv")
    assert str(e.value) == M.NO_NAMES


def test_a_mail_with_nothing_new_in_it_is_counted():
    raw = ("From: Ann Smith <ann@example.com>\nDate: Tue, 12 Mar 2024 10:00:00 +0000\nSubject: Plan\n\nCan we meet?\n\nFrom: Bob <bob@example.com>\nDate: Tue, 12 Mar 2024 11:00:00 +0000\nSubject: Re: Plan\n\nYes, at noon.\n\n"
           "From: Cy <cy@example.com>\nDate: Tue, 12 Mar 2024 12:00:00 +0000\nSubject: Re: Plan\n\n> only quoted text\n").encode()
    p = parse(raw, "m.txt"); assert p.format == "email" and [m["who"] for m in p.messages] == ["Ann Smith", "Bob"] and p.ignored == 1
    assert "Felixa ignored 1 media and system lines. Message numbers count only the messages that were kept." in p.warnings


def test_the_facebook_notes_are_not_messages_but_a_real_message_that_looks_a_little_like_one_is():
    rows = [{"sender_name": "Ann", "timestamp_ms": 1710252300000 + i, "content": c} for i, c in enumerate(["Ann sent an attachment.", "You sent an attachment.", "Liked a message", "Reacted \U0001f602 to your message", "Ann unsent a message.", "I sent an attachment to your email yesterday, did it arrive?"])]
    p = parse(json.dumps(rows).encode(), "m.json"); assert [m["text"] for m in p.messages] == ["I sent an attachment to your email yesterday, did it arrive?"] and p.ignored == 5


# ---- the safeguards stay ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_garbage_is_still_not_a_chat_of_people_and_names_are_still_checked():
    garbage = "PYh“¥Ä�Þ" + "OýŠ"
    text = "".join(f"{garbage}{i % 3}: line {i} of the junk\n" for i in range(30))
    with pytest.raises(Unreadable): parse(text.encode(), "c.txt")
    wa = "".join(f"12/03/2024, 10:0{i} - {garbage}: line {i}\n" for i in range(6))
    with pytest.raises(Unreadable): parse(wa.encode(), "c.txt")                     # a whole file of garbage names, even with dates, is not a chat
    assert not parsing.plausible_header_name("") and not parsing.plausible_header_name("---") and not parsing.plausible_header_name("http") and not parsing.plausible_header_name("x" * 65) and not parsing.plausible_header_name("Sam\x00")
    assert parsing.plausible_header_name("+1 416 555 0199") and parsing.plausible_header_name("❤️") and parsing.plausible_header_name("[Work] Ben") and not parsing.plausible_header_name("Cost ¥¥¥")


def test_the_new_words_are_plain_and_never_hold_a_word_of_the_file():
    notes = [M.NOT_A_CHAT_HEADINGS, M.MAYBE_HEADINGS, M.DATES_NOT_READ, M.NO_COLUMNS, M.NO_NAMES, M.NO_TIMES, M.NEWEST_FIRST, M.nameless_note(1), M.nameless_note(5), M.name_left_out_note("X", 1), M.name_left_out_note("X", 3),
             M.name_left_out_note(None, 1), M.more_names_left_out_note(1), M.more_names_left_out_note(4)]
    for n in notes: assert all(len(s.split()) <= 30 for s in n.replace("e.g.", "").split(". ")), n
    for bad in ("parse", "binary", "unicode", "encoding", "utf", "heuristic", "threshold", "candidate"): assert not any(bad in n.lower() for n in notes), bad
