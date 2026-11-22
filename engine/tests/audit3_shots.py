"""Made-up pictures for the third round of the audit of reading pictures (tests/test_audit3_pictures.py): lists of messages as Slack, Discord, Teams and Google Chat draw them (the name and the time of each message in two
boxes), group chats with avatars, photos of a screen turned a few degrees (`photo`), many kinds of documents (a CV, a menu, minutes, a recipe, a timetable, an invoice ...), and scrolled chats that repeat short lines.
Everything is drawn with PIL: no real chat, no real person, no real document; the names, the shops and the amounts are invented.

`python tests/make_ocr_fixtures.py audit3` draws a few of them and records what Apple's Vision finds (tests/ocr_fixtures/a3_*.json). The fonts are those of a Mac; the layout tests run on the recorded boxes and need neither.

`transcript(spec)` returns (picture, truth); `photo(picture, degrees)` turns a picture as a photo of a screen is turned; `doc(kind, rng)` returns a picture of a document; `CHATS3` holds a few specs by name."""
from __future__ import annotations
import random
from PIL import Image, ImageDraw, ImageFilter, ImageChops

import audit2_shots as A2
from audit2_shots import font, wrap

# ---- lists of messages (Slack, Discord, Teams, Google Chat): everything on the left, a name and a time in front of each message ------------------------------------------------------------------------------

APPS = {
    "slack": dict(bg=(255, 255, 255), fg=(29, 28, 29), meta=(97, 96, 97), bar=(248, 248, 248), avatar="square", tx=60, nsz=15, msz=15, tsz=11, gap=8, fmt="{t}", namecol=False),
    "discord": dict(bg=(49, 51, 56), fg=(219, 222, 225), meta=(148, 155, 164), bar=(43, 45, 49), avatar="circle", tx=72, nsz=16, msz=16, tsz=12, gap=10, fmt="Today at {t}", namecol=True),
    "teams": dict(bg=(245, 245, 245), fg=(36, 36, 36), meta=(97, 97, 97), bar=(235, 235, 245), avatar="circle", tx=56, nsz=14, msz=14, tsz=12, gap=8, fmt="{t}", namecol=False),
    "gchat": dict(bg=(255, 255, 255), fg=(32, 33, 36), meta=(95, 99, 104), bar=(241, 243, 244), avatar="circle", tx=56, nsz=14, msz=14, tsz=11, gap=6, fmt="{t}", namecol=False),
    "mattermost": dict(bg=(255, 255, 255), fg=(63, 67, 80), meta=(120, 124, 135), bar=(245, 246, 247), avatar="square", tx=54, nsz=14, msz=14, tsz=11, gap=10, fmt="{t}", namecol=False),
}
NAMECOL = [(235, 100, 90), (80, 160, 230), (90, 190, 120), (190, 120, 230), (240, 170, 60), (60, 190, 190)]


def transcript(spec: dict) -> tuple[Image.Image, list[dict]]:
    """spec: app, dark, size, font, scale, title, messages [{who, text, time}], consecutive (a second message of the same person has no header line), tsz, gap, status, input, sep (a date line before message k: {k: "Today"})."""
    app = APPS[spec.get("app", "slack")]; W, H = spec.get("size", (1170, 2532)); u = min(W, H) / 390.0 * spec.get("scale", 1.0); fam = spec.get("font", "arial")
    dark = spec.get("dark", False)
    bg, fg, meta, bar = ((49, 51, 56), (219, 222, 225), (148, 155, 164), (43, 45, 49)) if dark else (app["bg"], app["fg"], app["meta"], app["bar"])         # dark: one palette for every app
    img = Image.new("RGB", (W, H), bg); d = ImageDraw.Draw(img); y = 0.0
    if spec.get("status", True):
        d.text((int(26 * u), int(12 * u)), spec.get("clock", "9:41"), font=font(fam, int(15 * u), True), fill=fg); d.rounded_rectangle([int(330 * u), int(14 * u), int(360 * u), int(27 * u)], 3, outline=fg, width=2); y = 46 * u
    d.rectangle([0, y, W, y + 46 * u], fill=bar); d.text((16 * u, y + 12 * u), spec.get("title", "# general"), font=font(fam, int(16 * u), True), fill=fg); y += 54 * u
    nsz, msz, tsz, gap = app["nsz"], app["msz"], spec.get("tsz", app["tsz"]), spec.get("gap", app["gap"]); tx = app["tx"] * u
    f_n = font(fam, int(nsz * u), True); f_m = font(fam, int(msz * u)); f_t = font(fam, int(tsz * u)); lh = msz * 1.45 * u
    truth: list[dict] = []; prev = None; colmap: dict = {}; seps = spec.get("sep") or {}
    bottom = H - 70 * u if spec.get("input", True) else H - 20 * u
    for k, m in enumerate(spec["messages"]):
        who, text, tm = m["who"], m["text"], m.get("time", "")
        lines = wrap(text, f_m, W - tx - 24 * u); head = not (spec.get("consecutive") and who == prev)
        need = (len(lines) * lh) + ((nsz * 1.5 * u) if head else 4 * u) + 14 * u + (30 * u if k in seps else 0)
        if y + need > bottom: break
        if k in seps:
            d.line([(16 * u, y + 12 * u), (W - 16 * u, y + 12 * u)], fill=meta, width=1); lab = seps[k]; lw = font(fam, int(11 * u)).getlength(lab)
            d.rectangle([(W - lw) / 2 - 8 * u, y + 2 * u, (W + lw) / 2 + 8 * u, y + 22 * u], fill=bg); d.text(((W - lw) / 2, y + 4 * u), lab, font=font(fam, int(11 * u)), fill=meta); y += 30 * u; prev = None; head = True
        if head:
            col = colmap.setdefault(who, NAMECOL[len(colmap) % len(NAMECOL)]); r = 18 * u if app["avatar"] == "circle" else 6 * u
            box = [14 * u, y + 2 * u, 14 * u + 2 * r if app["avatar"] == "circle" else 14 * u + 36 * u, y + 2 * u + (2 * r if app["avatar"] == "circle" else 36 * u)]
            (d.ellipse if app["avatar"] == "circle" else (lambda b, fill: d.rounded_rectangle(b, 6 * u, fill=fill)))(box, fill=col)
            d.text(((box[0] + box[2]) / 2 - 5 * u, (box[1] + box[3]) / 2 - 8 * u), who[:1].upper(), font=font(fam, int(15 * u), True), fill=(255, 255, 255))
            d.text((tx, y), who, font=f_n, fill=col if app["namecol"] else fg)
            stamp = (spec.get("fmt") or app["fmt"]).format(t=tm)
            d.text((tx + f_n.getlength(who) + gap * u, y + (nsz - tsz) * 0.6 * u), stamp, font=f_t, fill=meta); y += nsz * 1.5 * u
        else: y += 2 * u
        for ln in lines: d.text((tx, y), ln, font=f_m, fill=fg); y += lh
        y += 12 * u; prev = who; truth.append(dict(side="left", who=who, text=text, time=tm))
    if spec.get("input", True):
        d.rounded_rectangle([16 * u, H - 60 * u, W - 16 * u, H - 20 * u], 8 * u, fill=bg, outline=meta, width=2); d.text((30 * u, H - 48 * u), spec.get("placeholder", "Message #general"), font=font(fam, int(14 * u)), fill=meta)
    return img, truth


# ---- a photo of a screen ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def photo(img: Image.Image, degrees: float, *, seed: int = 1, desk=(70, 55, 45), margin: float = 0.1, blur: float = 0.6, noise: int = 6, bezel: bool = True) -> Image.Image:
    """The picture turned by `degrees` (counter-clockwise when positive) on a desk, with a bezel, a little blur and noise: a photo of a screen. The canvas grows so that nothing is cut."""
    W, H = img.size; m = int(max(W, H) * margin); canvas = Image.new("RGB", (W + 2 * m, H + 2 * m), desk)
    if bezel:
        bz = Image.new("RGB", (W + 36, H + 36), (12, 12, 14)); bz.paste(img.convert("RGB"), (18, 18)); canvas.paste(bz, (m - 18, m - 18))
    else: canvas.paste(img.convert("RGB"), (m, m))
    out = canvas.rotate(degrees, resample=Image.BICUBIC, expand=True, fillcolor=desk)
    if blur: out = out.filter(ImageFilter.GaussianBlur(blur))
    if noise:
        n = Image.effect_noise(out.size, noise).convert("RGB"); out = Image.blend(out, ImageChops.add(out, n, 1.0, -128), 0.3)
    return out


# ---- conversations ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

SHORT = ["Ok", "Yes", "No", "Thanks", "Sure", "Later", "Got it", "Fine", "See you", "Nice", "Maybe", "Done", "Soon", "Right"]
MEDIUM = ["Where are you now?", "I am on my way, ten minutes", "Can you send me the address?", "The train is late again", "Did you see the message from the school?", "We can meet at the station",
          "I will call you after lunch", "Please do not wait for me", "The shop closes at six today", "I forgot my keys at the office", "Can someone cover Saturday?", "That works for me, thank you",
          "I put the parcel in the hall", "Dinner is at seven, bring the wine", "We need to talk about the budget", "I am not angry, just tired"]
LONGER = ["I have been thinking about what you said yesterday and I still do not understand why you did not tell me before the meeting started.",
          "If you can send the file tonight I will read it on the train and give you my notes before the call tomorrow morning.",
          "The landlord says the repairs will start on Monday, so please move the boxes out of the hall before you leave for work.",
          "Thank you for the lift yesterday, it saved me an hour and I would have missed the last bus without you."]
NAMES = ["Nadia", "Oskar", "Priyanka", "Tomas", "Wei", "Aisha", "Greta", "Luca", "Sven", "Imogen", "Kwame", "Dana", "Ola", "Mateo", "Yuki", "Hana", "Ines", "Rafael", "Birgit", "Anders"]


def talk(rng: random.Random, n: int, *, group: list[str] | None = None, short: float = 0.3, longer: float = 0.12, me: float = 0.4) -> list[tuple]:
    """n messages as (who, side, text). Two people (group is None) or a group (the names on the left, `me` on the right)."""
    out = []; last = None
    for _ in range(n):
        side = "right" if rng.random() < me else "left"
        who = None if side == "right" else (rng.choice(group) if group else None)
        r = rng.random(); text = rng.choice(SHORT) if r < short else rng.choice(LONGER) if r > 1 - longer else rng.choice(MEDIUM)
        if text == last: text = rng.choice(MEDIUM)
        out.append((who, side, text)); last = text
    return out


# ---- documents ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _page(size, fam, text_px, blocks, *, bg=(255, 255, 255), ink=(25, 25, 25), margin=0.08, status=False, bar=None) -> Image.Image:
    return A2.document(dict(size=size, font=fam, text=text_px, blocks=blocks, bg=bg, ink=ink, margin=margin, status=status, title_bar=bar))


def _words(rng: random.Random, lo: int, hi: int) -> str:
    pool = ("the committee agreed that the plan should be reviewed again next month because several members had not seen the figures and asked for more time to read them carefully before any decision "
            "is made about the budget for the new building and the staff who will work there once the roof has been repaired").split()
    return " ".join(rng.choice(pool) for _ in range(rng.randint(lo, hi))).capitalize() + "."


def doc(kind: str, rng: random.Random, *, size=(1654, 2339), fam: str = "arial", px: int = 32) -> Image.Image:
    """A picture of a made-up document. kinds: cv, menu, minutes, recipe, article, notes, timetable, invoice, flyer, letter, poem, glossary, faq, terms, price_list, worksheet, readme, bio, schedule, table."""
    P = lambda a, b: ("p", _words(rng, a, b))
    if kind == "cv":
        blocks = [("h", "Marta Lindqvist"), ("l", "Product Designer"), ("sp", 0.6), ("h", "Summary"), P(18, 28), ("sp", 0.4), ("h", "Experience"), ("l", "Lead designer, Northwind Studio, 2019 to 2024"), P(14, 22), ("l", "Designer, Aster Labs, 2015 to 2019"), P(12, 20),
                  ("sp", 0.4), ("h", "Education"), ("l", "BA Design, Riverside College, 2011 to 2015"), ("sp", 0.4), ("h", "Skills"), ("l", "Sketching, prototyping, research, workshops")]
    elif kind == "menu":
        blocks = [("h", "The Corner Table"), ("sp", 0.5), ("h", "Breakfast"), ("l", "Eggs on toast .......... 6.50"), ("l", "Porridge with honey .... 4.80"), ("l", "Fruit and yoghurt ...... 5.20"), ("sp", 0.5), ("h", "Lunch"),
                  ("l", "Tomato soup ............. 5.90"), ("l", "Cheese sandwich ......... 7.20"), ("l", "Green salad ............ 6.40"), ("sp", 0.5), ("h", "Drinks"), ("l", "Coffee ................. 2.90"), ("l", "Tea .................... 2.50"), ("l", "Orange juice ........... 3.40")]
    elif kind == "menu_plain":
        blocks = [("h", "Evening Menu"), ("sp", 0.4), ("h", "Starters"), ("l", "Soup of the day"), ("l", "Goat cheese salad"), ("l", "Mushroom toast"), ("sp", 0.4), ("h", "Mains"), ("l", "Roast chicken with potatoes"), ("l", "Baked fish with lemon"), ("l", "Vegetable curry"), ("sp", 0.4), ("h", "Desserts"), ("l", "Apple tart"), ("l", "Chocolate pudding")]
    elif kind == "minutes":
        blocks = [("h", "Minutes of the board meeting"), ("l", "Date: 14 March 2024"), ("l", "Present: Ann, Ben, Chloe, Dev"), ("l", "Apologies: Elif"), ("sp", 0.5), ("h", "1. Opening"), P(10, 18), ("h", "2. Budget"), P(14, 24), ("h", "3. Actions"),
                  ("b", "Ann to send the revised plan by Friday"), ("b", "Ben to book the hall for April"), ("b", "Dev to reply to the council")]
    elif kind == "recipe":
        blocks = [("h", "Tomato soup"), ("l", "Serves: 4"), ("l", "Time: 35 minutes"), ("sp", 0.5), ("h", "Ingredients"), ("b", "1 kg ripe tomatoes"), ("b", "1 onion"), ("b", "2 cloves of garlic"), ("b", "500 ml stock"), ("sp", 0.5), ("h", "Method"),
                  ("l", "1. Chop the onion and fry it gently."), ("l", "2. Add the tomatoes and the garlic."), ("l", "3. Pour in the stock and simmer."), ("l", "4. Blend until smooth and season.")]
    elif kind == "article":
        blocks = [("h", "Why the harbour is changing"), ("l", "By Idris Mahlaba"), ("sp", 0.4), P(40, 60), P(40, 60), P(30, 50)]
    elif kind == "notes":
        blocks = [("l", "# Project notes"), ("sp", 0.3), ("b", "call the supplier about the delay"), ("b", "check the invoice from March"), ("b", "ask Lena for the new floor plan"), ("b", "book the van for Thursday"), ("b", "send the photos to the printer")]
    elif kind == "timetable":
        blocks = [("h", "Bus 42 timetable"), ("sp", 0.4), ("l", "06:10   Harbour"), ("l", "06:25   Market Square"), ("l", "06:40   Library"), ("l", "06:55   Hospital"), ("l", "07:10   Station"), ("l", "07:25   Airport")]
    elif kind == "invoice":
        blocks = [("h", "INVOICE 2041"), ("l", "Bluebird Plumbing"), ("l", "Date: 2 May 2024"), ("sp", 0.4), ("l", "Call-out fee ........ 60.00"), ("l", "Parts ............... 42.50"), ("l", "Labour (2 h) ........ 90.00"), ("l", "VAT ................. 38.50"), ("l", "TOTAL .............. 231.00")]
    elif kind == "flyer":
        blocks = [("h", "SUMMER FAIR"), ("l", "Saturday 8 June"), ("l", "10:00 to 16:00"), ("sp", 0.4), ("h", "Music"), ("l", "Stalls and cake"), ("h", "Games"), ("l", "Free entry for children"), ("sp", 0.4), ("l", "Linden Road Hall")]
    elif kind == "letter":
        blocks = [("l", "Mr and Mrs Okafor"), ("l", "7 Linden Road"), ("sp", 0.6), ("p", "Dear neighbours, we are writing to tell you that the road will be closed on Saturday for the summer fair. " + _words(rng, 12, 20)), P(20, 30), ("p", "Yours sincerely, the committee")]
    elif kind == "poem":
        blocks = [("l", "Autumn road"), ("sp", 0.3), ("l", "the leaves come down in slow brown rain"), ("l", "the river holds the evening light"), ("l", "a heron stands where the water bends"), ("l", "and waits for the long cold night")]
    elif kind == "glossary":
        blocks = [("h", "Glossary"), ("l", "Budget: the plan for money to be spent"), ("l", "Quorum: the number of members needed"), ("l", "Agenda: the list of items to discuss"), ("l", "Minutes: the written record"), ("l", "Motion: a proposal put to a vote")]
    elif kind == "faq":
        blocks = [("h", "Questions"), ("l", "Q: When does the shop open?"), ("l", "A: At nine every day."), ("sp", 0.3), ("l", "Q: Can I return an item?"), ("l", "A: Yes, within thirty days."), ("sp", 0.3), ("l", "Q: Do you deliver?"), ("l", "A: Yes, in the city.")]
    elif kind == "terms":
        blocks = [("h", "Terms of use"), ("l", "1. The service is provided as it is."), P(14, 24), ("l", "2. You must not share your password."), P(14, 24), ("l", "3. We may change these terms."), P(10, 18)]
    elif kind == "price_list":
        blocks = [("h", "Price list"), ("l", "Haircut ........ 25.00"), ("l", "Colour ........ 60.00"), ("l", "Beard trim ..... 12.00"), ("l", "Shampoo ........ 8.00"), ("l", "Styling ....... 30.00")]
    elif kind == "worksheet":
        blocks = [("h", "Maths worksheet 4"), ("l", "Name: ____________"), ("sp", 0.3), ("l", "1. 12 + 15 = ___"), ("l", "2. 30 - 8 = ___"), ("l", "3. 6 x 7 = ___"), ("l", "4. 81 / 9 = ___"), ("l", "5. 14 + 29 = ___")]
    elif kind == "readme":
        blocks = [("l", "# Garden Planner"), ("l", ""), ("l", "A small tool to plan a vegetable bed."), ("l", ""), ("l", "## Install"), ("l", "    pip install gardenplan"), ("l", ""), ("l", "## Usage"), ("l", "    gardenplan new --width 3")]
    elif kind == "bio":
        blocks = [("h", "About the speaker"), P(30, 45), P(24, 36)]
    elif kind == "schedule":
        blocks = [("h", "Weekend schedule"), ("sp", 0.3), ("l", "Saturday"), ("l", "09:00  Registration"), ("l", "10:00  Opening talk"), ("l", "12:30  Lunch"), ("sp", 0.3), ("l", "Sunday"), ("l", "09:30  Workshop"), ("l", "11:30  Closing")]
    elif kind == "shopping":
        blocks = [("h", "Shopping list"), ("l", "milk"), ("l", "bread"), ("l", "eggs"), ("l", "apples"), ("l", "coffee"), ("l", "rice")]
    elif kind == "email":
        blocks = [("l", "From: Priya Menon"), ("l", "To: Team Operations"), ("l", "Subject: Warehouse move"), ("l", "Date: 28 April 2024"), ("sp", 0.8), P(20, 30), P(14, 22), ("l", "Kind regards, Priya")]
    elif kind == "form":
        blocks = [("h", "Registration form"), ("l", "Name: ______________"), ("l", "Address: ___________"), ("l", "Phone: ____________"), ("l", "Date of birth: ____"), ("l", "Signature: ________")]
    elif kind == "key_values":
        blocks = [("h", "Device details"), ("l", "Model: Aster 5"), ("l", "Colour: Grey"), ("l", "Memory: 128 GB"), ("l", "Battery: 4500 mAh"), ("l", "Weight: 180 g"), ("l", "Warranty: 24 months")]
    elif kind == "slide":
        blocks = [("h", "Quarterly review"), ("b", "Sales up four percent"), ("b", "Two new offices opened"), ("b", "Hiring plan for spring"), ("b", "Risks and next steps")]
    elif kind == "contacts":
        blocks = [("h", "Contacts"), ("l", "Anna Kowalska   600 123 456"), ("l", "Marek Nowak     601 222 333"), ("l", "Ewa Zielinska   602 333 444"), ("l", "Piotr Lis        603 444 555")]
    elif kind == "chapter":
        blocks = [("h", "Chapter 3"), P(40, 60), P(40, 60), P(30, 50)]
    elif kind == "certificate":
        blocks = [("h", "Certificate of completion"), ("sp", 0.6), ("l", "This certifies that"), ("h", "Hana Iwasaki"), ("l", "has completed the course in Garden Design"), ("l", "on the 12th of June 2024")]
    else:
        raise KeyError(kind)
    return _page(size, fam, px, blocks)


DOC_KINDS = ["cv", "menu", "menu_plain", "minutes", "recipe", "article", "notes", "timetable", "invoice", "flyer", "letter", "poem", "glossary", "faq", "terms", "price_list", "worksheet", "readme", "bio", "schedule",
             "shopping", "email", "form", "key_values", "slide", "contacts", "chapter", "certificate"]


def table_page(rng: random.Random, size=(1654, 2339), fam: str = "arial", px: int = 30, rows: int = 8) -> Image.Image:
    """A grid: a heading at the left of each row and a sentence to the right of it (a report, a table of a form)."""
    W, H = size; img = Image.new("RGB", (W, H), (255, 255, 255)); d = ImageDraw.Draw(img); y = int(H * 0.05); f = font(fam, px); fb = font(fam, px, True)
    heads = ["Aim", "Scope", "Method", "Owner", "Risks", "Budget", "Timing", "Review", "Outputs", "Inputs"][:rows]
    for hd in heads:
        d.text((int(W * 0.07), y), hd, font=fb, fill=(0, 0, 0)); lines = wrap(_words(rng, 10, 18), f, W * 0.55)
        for i, ln in enumerate(lines): d.text((int(W * 0.30), y + i * int(px * 1.4)), ln, font=f, fill=(30, 30, 30))
        y += max(len(lines) * int(px * 1.4), int(px * 1.5)) + int(px * 1.2)
    return img


# ---- scrolled chats that repeat short lines ----------------------------------------------------------------------------------------------------------------------------------------------------------

REPEATY = [("left", "Did the meeting move?"), ("right", "Ok"), ("left", "To Thursday at ten."), ("right", "Thanks"), ("left", "Same room."), ("right", "Ok"), ("left", "Can you tell Ola?"), ("right", "Sure"), ("left", "Thanks"), ("right", "Ok"),
           ("left", "The slides are not ready."), ("right", "Ok"), ("left", "I need one more day."), ("right", "Thanks"), ("left", "Ok"), ("right", "Send what you have tonight."), ("left", "Sure"), ("right", "Thanks"),
           ("left", "Are we still on for lunch?"), ("right", "Yes"), ("left", "Ok"), ("right", "At one."), ("left", "Thanks"), ("right", "Ok"), ("left", "See you there."), ("right", "Ok"), ("left", "Bye"), ("right", "Bye")]


CHATS3: dict[str, dict] = {
    "slack_split": dict(app="slack", dark=False, size=(1170, 2532), font="arial", messages=[dict(who=w, text=t, time=f"9:{10 + 3 * i:02d} AM") for i, (w, t) in enumerate([
        ("Nadia", "Morning team, standup in five"), ("Oskar", "Joining now, the link is in the invite"), ("Priyanka", "Can you share the numbers from yesterday?"), ("Nadia", "Done, check the thread"), ("Greta", "Left a few comments on the draft"),
        ("Oskar", "Please add it to the board"), ("Greta", "Looking at it now"), ("Priyanka", "Great, thanks everyone")])]),
    "discord_dark": dict(app="discord", dark=True, size=(1080, 2400), font="verdana", messages=[dict(who=w, text=t, time=f"9:{20 + 2 * i:02d} AM") for i, (w, t) in enumerate([
        ("Luca", "Who is joining the call?"), ("Imogen", "Me, give me two minutes"), ("Kwame", "I can share my screen"), ("Luca", "Good, start with the budget"), ("Imogen", "Back now"), ("Kwame", "Sharing")])]),
}


# ---- the pictures that tests/make_ocr_fixtures.py audit3 draws and records (tests/ocr_fixtures/a3_*.json) ---------------------------------------------------------------------------------------------------
# Each one stands for a kind of picture that went wrong: the name and the time of a message in two boxes, a photo of a screen turned a few degrees, a wide message of a person on the left of a group chat, a document
# with headings, a scrolled chat that says "Ok" and "Thanks" again and again.

def _gm(group: list[tuple], times: bool = True) -> list[dict]:
    return A2.gmsgs(group, times)


TALK_B = [("left", "Where are you?"), ("right", "At the station, the train is late."), ("left", "You said you would be home by seven."), ("right", "I know, there was a signal failure near Brno."), ("left", "Dinner is getting cold."),
          ("right", "Start without me, I will be there in an hour."), ("left", "That is what you said last Friday."), ("right", "Please do not start. I am already stressed."), ("left", "Fine."), ("right", "I will bring dessert.")]
GROUP_WIDE = [("Nora", "left", "Please call me when you get a chance today."), ("me", "right", "Will do, after the meeting."), ("Sofia", "left", "Can you send me the address of the place?"), ("Sven", "left", "We should probably leave a bit earlier tomorrow."),
              ("Nora", "left", "Do you remember where we parked the car last time?"), ("me", "right", "Behind the library, I think."), ("Sven", "left", "Thanks for letting me know."), ("Sofia", "left", "Bring a jacket, it is cold in the evening.")]
GROUP_ALL_LEFT = [("Birgit", "left", "The shop closes at six today, so please go before."), ("Wei", "left", "Dinner is at seven, bring the wine and the bread."), ("Wei", "left", "Can you send me the address?"), ("Luca", "left", "I forgot my keys at the office again."),
                  ("Luca", "left", "Did you see the message from the school?"), ("Luca", "left", "I will call you after lunch."), ("Birgit", "left", "I am not angry, just tired of waiting."), ("Luca", "left", "Please do not wait for me, I will be late.")]
TG_AV = dict(design="tg", theme="tg", font="trebuchet", size=(1080, 2400), text=16.5, header="centre", sub="5 members", names="inside", avatars=True, placeholder="Message")
MS_AV = dict(design="ms", theme="mint", font="arial", size=(1284, 2778), text=17, header="avatar", names="outside", avatars=True, placeholder="Aa", name_dx=4)

TEAMS_CONSEC = dict(app="teams", dark=False, size=(1170, 2532), font="tahoma", consecutive=True, title="Project room", messages=[dict(who=w, text=t, time=f"10:{5 * i:02d} AM") for i, (w, t) in enumerate([
    ("Priyanka", "Can you share the numbers from yesterday?"), ("Priyanka", "I need them for the review."), ("Oskar", "Sending them now."), ("Nadia", "Thanks, got it."), ("Nadia", "One question about the second table."),
    ("Oskar", "Go ahead."), ("Priyanka", "The totals look different from last week."), ("Oskar", "I changed the way I count returns.")])])
GCHAT_WIDE = dict(app="gchat", dark=False, size=(1600, 900), font="arial", scale=0.8, title="Weekly sync", messages=[dict(who=w, text=t, time=f"9:{3 * i + 1:02d} AM") for i, (w, t) in enumerate([
    ("Ines", "Morning, is everyone here?"), ("Rafael", "Joining in a minute."), ("Birgit", "I can start the notes."), ("Ines", "Thanks Birgit."), ("Rafael", "Back now, sorry."), ("Birgit", "Ok, first point is the budget.")])])
DISCORD_TODAY = dict(app="discord", dark=True, size=(1170, 2532), font="verdana", title="# games", fmt="Today at {t}", messages=[dict(who=w, text=t, time=f"7:{10 + 4 * i:02d} PM") for i, (w, t) in enumerate([
    ("Hana", "Who is on tonight?"), ("Yuki", "Me, in ten minutes."), ("Mateo", "I will join late."), ("Hana", "Ok, we start without you."), ("Yuki", "Ready.")])])

def random_transcript(i: int, seed0: int = 31000) -> dict:
    """The spec of a made-up list of messages (the app is one of five, light or dark, any of four sizes, the time small or big, close to the name or far from it): the same one every time for the same `i` and `seed0`.
    The reader gives the name and the time in one box or in two, depending on the sizes and the gap."""
    apps = ["slack", "discord", "teams", "gchat", "mattermost"]; fonts = ["arial", "helv", "tahoma", "verdana", "trebuchet", "avenir"]
    rng = random.Random(seed0 + 1300 + i); app = apps[i % 5]; dark = rng.random() < 0.4
    members = rng.sample(NAMES, rng.choice([3, 4, 5])); msgs = []; prev = None
    for k in range(rng.choice([8, 9, 10, 11])):
        who = rng.choice(members)
        if prev == who and rng.random() < 0.6: who = rng.choice(members)
        msgs.append(dict(who=who, text=rng.choice(MEDIUM + SHORT[:6] * 2 + LONGER[:2]), time=f"{9 + k // 8}:{(3 * k + 1) % 60:02d} AM")); prev = who
    sp = dict(app=app, dark=dark, size=rng.choice([(1080, 2400), (1170, 2532), (750, 1334), (1920, 1080)]), font=rng.choice(fonts), scale=rng.choice([0.9, 1.0, 1.1]), messages=msgs, consecutive=(i % 4 == 3),
              tsz=rng.choice([9.5, 10.5, 11.5, 12.5, 13.5, 15]), gap=rng.choice([4, 8, 12, 16]), title=rng.choice(["# general", "Standup", "Project room"]))
    if i % 9 == 4: sp["sep"] = {3: "Today"}
    if sp["size"][0] > sp["size"][1]: sp["scale"] = 0.55 * sp["scale"]
    return sp


_SIZES = [(1080, 2400), (1170, 2532), (828, 1792), (1284, 2778), (750, 1334)]
_FONTS = ["arial", "helv", "tahoma", "verdana", "trebuchet", "avenir"]
_DESIGNS = [dict(design="wa", theme="wa", header="avatar", sub="online", placeholder="Type a message"), dict(design="im", theme="light", header="chevron", placeholder="iMessage"),
            dict(design="im", theme="dark", header="chevron", placeholder="iMessage"), dict(design="tg", theme="tg", header="centre", sub="online", placeholder="Message"),
            dict(design="sg", theme="dark", header="left", placeholder="Signal message", title="Gabriela"), dict(design="ms", theme="mint", header="avatar", placeholder="Aa")]
_WIDE = ["Can you send me the address of the place", "Please call me when you get a chance today", "We should probably leave a bit earlier tomorrow", "Do you remember where we parked the car"]


def random_group(i: int, seed0: int = 31000) -> dict:
    """The spec (for `audit2_shots.chat`) of a made-up group chat with avatars, names inside or outside the bubbles and some wide bubbles on the left: the same one every time for the same `i` and `seed0`."""
    rng = random.Random(seed0 + 900 + i); d = rng.choice([_DESIGNS[3], _DESIGNS[5], _DESIGNS[1], _DESIGNS[0]]); members = rng.sample(NAMES, rng.choice([3, 4])); msgs = []
    for k in range(rng.choice([8, 9, 10])):
        side = "right" if rng.random() < 0.25 else "left"; who = None if side == "right" else rng.choice(members)
        msgs.append(dict(who=who, side=side, text=rng.choice(MEDIUM + MEDIUM + LONGER[:1] + _WIDE), time=f"{9 + k // 6}:{(7 * k) % 60:02d}"))
    names = "inside" if d["design"] in ("tg", "wa") else rng.choice(["inside", "outside"])
    sp = dict(d); sp.update(size=rng.choice(_SIZES), font=rng.choice(_FONTS), text=rng.choice([15, 16, 17, 18]), msgs=msgs); sp.update(names=names, avatars=True, size=rng.choice([(1080, 2400), (1170, 2532)]), title="Team", sub="5 members")
    return sp


SCENES: dict[str, tuple] = {
    "group_random_a": ("chat", random_group(2, 47000), 0),
    "group_random_b": ("chat", random_group(14, 31000), 0),
    "split_slack": ("transcript", random_transcript(30, 47000), 0),
    "split_gchat": ("transcript", random_transcript(13), 0),
    "split_teams": ("transcript", random_transcript(17), 0),
    "split_mattermost": ("transcript", random_transcript(4), 0),
    "split_discord_consec": ("transcript", random_transcript(31, 47000), 0),
    # name: (kind, spec, angle): kind "transcript" (spec of `transcript`), "chat" (spec of `A2.chat`), "doc" (kind, seed, size), "pdf_doc", "repeat"
    "teams_consec": ("transcript", TEAMS_CONSEC, 0),
    "gchat_wide": ("transcript", GCHAT_WIDE, 0),
    "discord_today": ("transcript", DISCORD_TODAY, 0),
    "slack_turned": ("transcript", CHATS3["slack_split"], 4),
    "tilt_wa_p3": ("chat", dict(A2.WA, msgs=A2.msgs(TALK_B, True)), 3),
    "tilt_wa_m6": ("chat", dict(A2.WA, theme="wa", msgs=A2.msgs(TALK_B[2:], True)), -6),
    "tilt_im_p8": ("chat", dict(A2.IM, msgs=A2.msgs(TALK_B, False)), 8),
    "tilt_tg_group_m5": ("chat", dict(TG_AV, msgs=_gm(GROUP_WIDE)), -5),
    "tilt_ms_group_p4": ("chat", dict(MS_AV, msgs=_gm(GROUP_WIDE, False)), 4),
    "group_wide_left": ("chat", dict(TG_AV, msgs=_gm(GROUP_WIDE)), 0),
    "group_all_left_outside": ("chat", dict(MS_AV, msgs=_gm(GROUP_ALL_LEFT, False)), 0),
    "group_all_left_inside": ("chat", dict(TG_AV, msgs=_gm(GROUP_ALL_LEFT)), 0),
    "group_wide_outside": ("chat", dict(MS_AV, msgs=_gm(GROUP_WIDE, False)), 0),
    "doc_cv": ("doc", ("cv", 11, (1654, 2339)), 0),
    "doc_cv_photo": ("doc", ("cv", 11, (1240, 1754)), 4),
    "doc_menu": ("doc", ("menu_plain", 12, (1080, 2000)), 0),
    "doc_invoice": ("doc", ("invoice", 13, (1654, 2339)), 0),
    "doc_cv_phone": ("doc", ("cv", 21, (1080, 2400)), 0),
    "doc_invoice_photo": ("doc", ("invoice", 13, (1240, 1754)), 5),
    "doc_contacts": ("doc", ("contacts", 23, (1654, 2339)), 0),
    "doc_flyer_phone": ("doc", ("flyer", 14, (1080, 2400)), 0),
    "doc_poem_phone": ("doc", ("poem", 15, (1080, 2400)), 0),
    "doc_minutes_photo": ("doc", ("minutes", 16, (1240, 1754)), -3),
    "doc_recipe_pdf": ("pdf_doc", ("recipe", 17, (1240, 1754)), 0),
    "repeat_pdf": ("repeat", None, 0),
}


def scene(name: str) -> tuple:
    """(picture or list of pictures, truth) of a scene of `SCENES`: drawn the same way every time."""
    kind, spec, angle = SCENES[name]
    if kind == "transcript": img, truth = transcript(spec)
    elif kind == "chat": img, truth = A2.chat(spec)
    elif kind in ("doc", "pdf_doc"):
        k, seed, size = spec; img = doc(k, random.Random(seed), size=size, fam="arial", px=30 if size[0] < 1500 else 33); truth = []
        if kind == "pdf_doc": return [img, doc(k, random.Random(seed + 100), size=size, fam="arial", px=30)], truth
    else:
        import phone_shots as PS
        items = [(s, t) for s, t in REPEATY[:24]]
        pics = PS.scrolled("whatsapp_ios", items, size="se", overlap=2, times=True, count="3")
        return [p[0] for p in pics], [dict(side=s, who=None, text=t) for s, t in items]
    if angle: img = photo(img, angle, seed=7, margin=0.1 if kind != "doc" else 0.05, bezel=kind != "doc", desk=(70, 55, 45) if kind != "doc" else (175, 165, 145))
    return img, truth
