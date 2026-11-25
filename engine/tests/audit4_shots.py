"""Made-up pictures for the fourth round of the audit of reading pictures (tests/test_audit4_pictures.py). The designs are new: they are NOT those of tests/shots.py, audit2_shots.py, audit3_shots.py or phone_shots.py.
  lists      Slack, Discord, Mattermost, Google Chat as they really look: one header ("Nadia Khan  10:04 AM") for a whole run of one person's messages (V3-P1), with the letter of the avatar sometimes read into the name
  crops      a chat cut out of its screen (no status bar, no header, no box to type in): one person's bubbles only, bubbles with a lot of room round them or close together (V3-P4)
  pages      a short page of text on a phone: a note, a poem, a flyer, a ticket, a card with a password (they must still be asked about)
  menus      a menu or a price list as a phone screenshot, prices at the end of the lines or in a box of their own (V3-P3)
  scrolls    a chat in three pictures that each repeat the header and the last lines of the one before, many of them one word long (V3-P5)
  transcripts  lines of "Name: text" in a notes app, with three to five people (C-05), and lines of a form that look like them
  photos     a chat screen photographed: smaller than the photo, not in its middle, turned a few degrees, the first message two lines long (V3-P2)
Everything is drawn with PIL: no real chat, no real person, no real document; the names, shops and amounts are invented. `python tests/make_ocr_fixtures.py audit4` draws them and records what Apple's Vision finds
(tests/ocr_fixtures/a4_*.json, with what a perfect reader would find, and what the copy of the app from before wave 3 made of the same boxes when PTB_OLD_COPY points to it). The layout tests run on the recorded
boxes and need neither the fonts nor the reader.

`scene(name)` gives (pictures: one picture or a list of them, truth, family); `SCENES` is the list of names in the order they are recorded."""
from __future__ import annotations
import random
from PIL import Image, ImageDraw

from audit2_shots import font, wrap

PEOPLE = ["Nadia Khan", "Oskar Lind", "Greta Vogel", "Mateo Silva", "Hana Ito", "Rafael Cruz", "Ines Duarte", "Kwame Boateng", "Lena Fuchs", "Dario Conte"]
WORK = ["The build is green again", "I pushed the fix to the branch", "Can someone look at the staging site", "Standup moves to ten", "Notes are in the shared folder", "I will join from the train", "The client wants a call on Friday",
        "Reviewing the pull request now", "Thanks, that helps", "Lunch at one?", "Deploy is scheduled for six", "Please add it to the board", "I am out on Monday", "The invoice is attached", "Moving the demo to Thursday",
        "Ok", "Done", "Sounds good", "Will do", "Not yet", "Yes", "Later", "Can you resend the link?", "The meeting room is booked until noon"]
TALK_A = ["Where are you?", "At the bus stop, it is late again.", "Did you get my message about dinner?", "Not yet, my phone died.", "Ok, call me when you charge it.", "Will do, ten minutes.", "Bring bread please.", "Sure."]


# ---- lists: one header for a run of messages ----------------------------------------------------------------------------------------------------------------------------------------------------------------

APPS = {
    "slackish": dict(bg=(255, 255, 255), ink=(28, 28, 30), meta=(120, 120, 128), bar=(250, 250, 252), av="square", name_bold=True, stamp="{t}"),
    "discordish": dict(bg=(54, 57, 63), ink=(220, 221, 222), meta=(140, 145, 152), bar=(47, 49, 54), av="circle", name_bold=True, stamp="Today at {t}", name_col=True),
    "mmost": dict(bg=(252, 252, 253), ink=(61, 60, 64), meta=(130, 130, 138), bar=(244, 245, 247), av="circle", name_bold=True, stamp="{t}"),
    "gchatish": dict(bg=(255, 255, 255), ink=(32, 33, 36), meta=(95, 99, 104), bar=(241, 243, 244), av="circle", name_bold=False, stamp="{t}"),
    "plain": dict(bg=(245, 242, 235), ink=(40, 36, 30), meta=(130, 120, 105), bar=(236, 231, 220), av="none", name_bold=True, stamp="{t}"),
}
NAMECOL = [(235, 100, 90), (80, 160, 230), (90, 190, 120), (190, 120, 230), (240, 170, 60), (60, 190, 190)]


def list_screen(spec: dict) -> tuple[Image.Image, list[dict]]:
    """spec: app, size, font, px (text height), runs [(who, [texts])], start (minutes after 9:00), step, fmt ("12" or "24"), tsz (size of the time against the name), gap (between name and time, in px of text),
    title, status (True, "clock" for a clock only), input, glue (the avatar letter is drawn right at the name, so that the reader gives them as one line), tight (smaller room between messages)."""
    app = APPS[spec.get("app", "slackish")]; W, H = spec.get("size", (1080, 2400)); u = W / 1080.0; px = int(spec.get("px", 38) * u); fam = spec.get("font", "arial")
    img = Image.new("RGB", (W, H), app["bg"]); d = ImageDraw.Draw(img); f = font(fam, px); fb = font(fam, px, app["name_bold"]); ft = font(fam, int(px * spec.get("tsz", 0.7)))
    y = 0
    if spec.get("status", True):
        d.text((int(W * 0.07), int(H * 0.012)), spec.get("clock", "10:27"), font=font("arial", int(W * 0.04), True), fill=app["ink"])
        if spec.get("status") != "clock": d.rounded_rectangle([int(W * 0.84), int(H * 0.014), int(W * 0.93), int(H * 0.014 + W * 0.034)], 5, outline=app["ink"], width=3)
        y = int(W * 0.12)
    d.rectangle([0, y, W, y + int(W * 0.14)], fill=app["bar"]); d.text((int(W * 0.05), y + int(W * 0.04)), spec.get("title", "# design-team"), font=font(fam, int(px * 1.1), True), fill=app["ink"]); y += int(W * 0.17)
    bottom = H - int(W * 0.15) if spec.get("input", True) else H - 20
    avw = int(px * 1.9) if app["av"] != "none" else 0; left = int(W * 0.04) + avw + int(px * 0.55); maxw = W - left - int(W * 0.05); room = 0.35 if spec.get("tight") else 0.8
    truth: list[dict] = []; t = 9 * 60 + int(spec.get("start", 3)); colmap: dict = {}
    for who, texts in spec["runs"]:
        lines = [wrap(x, f, maxw) for x in texts]; need = int(px * 1.5) + sum(len(l) * int(px * 1.35) + int(px * room) for l in lines)
        if y + need > bottom: break
        if app["av"] != "none":
            col = colmap.setdefault(who, NAMECOL[len(colmap) % len(NAMECOL)]); x = int(W * 0.04)
            (d.ellipse if app["av"] == "circle" else (lambda b, fill: d.rounded_rectangle(b, int(avw * 0.15), fill=fill)))([x, y, x + avw, y + avw], fill=col)
            if spec.get("glue"): d.text((left - fb.getlength(who[:1]) - int(px * 0.35), y + int(px * 0.05)), who[:1], font=fb, fill=(40, 40, 40))                  # the letter stands right at the name: one line for the reader
            else: d.text((x + avw / 2 - fb.getlength(who[:1]) / 2, y + avw * 0.22), who[:1], font=fb, fill=(255, 255, 255))
        hh, mm = divmod(t, 60); stamp = app["stamp"].format(t=f"{hh % 12 or 12}:{mm:02d} {'AM' if hh < 12 else 'PM'}" if spec.get("fmt", "12") == "12" else f"{hh:02d}:{mm:02d}")
        d.text((left, y), who, font=fb, fill=(app.get("name_col") and NAMECOL[list(colmap).index(who) % 6]) or app["ink"])
        d.text((left + fb.getlength(who) + int(px * spec.get("gap", 0.55)), y + int(px * 0.2)), stamp, font=ft, fill=app["meta"]); y += int(px * 1.5)
        for k, (text, ls) in enumerate(zip(texts, lines)):
            for ln in ls: d.text((left, y), ln, font=f, fill=app["ink"]); y += int(px * 1.35)
            y += int(px * (room if k < len(texts) - 1 else 0.8)); truth.append(dict(side="left", who=who, text=text, time=stamp if k == 0 else None))                   # more room before a new header than between the messages of one run
        t += spec.get("step", 3)
    if spec.get("input", True):
        d.rounded_rectangle([int(W * 0.04), H - int(W * 0.12), int(W * 0.96), H - int(W * 0.03)], int(px * 0.4), outline=app["meta"], width=2); d.text((int(W * 0.07), H - int(W * 0.095)), "Message " + spec.get("title", "# design-team").replace("# ", "#"), font=ft, fill=app["meta"])
    return img, truth


def list_spec(i: int) -> dict:
    """The spec of the i-th made-up list: the same one every time. Two to four people, runs of one to five messages, the app, the size, the time format and the look of the header all change."""
    rng = random.Random(4400 + i); apps = list(APPS); app = apps[i % len(apps)]; people = rng.sample(PEOPLE, rng.choice([2, 3, 3, 4])); runs = []; prev = None; pool = rng.sample(WORK, len(WORK))          # (no sentence twice on a picture)
    for _ in range(rng.choice([3, 4, 4, 5])):
        who = rng.choice([p for p in people if p != prev]); prev = who; k = rng.choice([1, 2, 2, 3, 4, 5]); runs.append((who, [pool.pop() for _ in range(k)]))
    return dict(app=app, size=rng.choice([(1080, 2400), (1170, 2532), (828, 1792), (1080, 2340)]), font=rng.choice(["arial", "helv", "verdana", "tahoma", "trebuchet"]), px=rng.choice([34, 38, 42]), runs=runs, start=rng.randint(0, 40), step=rng.choice([1, 2, 5]),
                fmt=rng.choice(["12", "12", "24"]), tsz=rng.choice([0.6, 0.7, 0.8]), gap=rng.choice([0.35, 0.55, 0.9]), title=rng.choice(["# design-team", "# release", "Project room", "General"]), glue=(i % 4 == 1 and app != "plain"), tight=(i % 3 == 2),
                status=rng.choice([True, True, "clock"]), input=rng.random() < 0.7)


# ---- crops: a chat with nothing around it -------------------------------------------------------------------------------------------------------------------------------------------------------------------------

THEMES = {
    "sms": dict(bg=(255, 255, 255), left=(229, 229, 234), right=(52, 199, 89), tl=(0, 0, 0), tr=(255, 255, 255), r=0.55),
    "grey": dict(bg=(255, 255, 255), left=(233, 233, 235), right=(0, 122, 255), tl=(0, 0, 0), tr=(255, 255, 255), r=0.6),
    "night": dict(bg=(20, 22, 26), left=(58, 60, 66), right=(88, 86, 214), tl=(240, 240, 244), tr=(255, 255, 255), r=0.5),
    "yellow": dict(bg=(171, 193, 214), left=(255, 255, 255), right=(254, 229, 0), tl=(30, 30, 30), tr=(30, 30, 30), r=0.35),
    "beige": dict(bg=(235, 228, 216), left=(255, 255, 255), right=(214, 245, 190), tl=(20, 25, 28), tr=(20, 25, 28), r=0.3),
    "teal": dict(bg=(240, 250, 248), left=(255, 255, 255), right=(30, 160, 150), tl=(20, 40, 40), tr=(255, 255, 255), r=0.7),
}


def crop(spec: dict) -> tuple[Image.Image, list[dict]]:
    """spec: theme, font, px, width, side ("left" or "right": every bubble on that side), msgs [texts], room (the gap between bubbles in line heights, 0.5 to 1.9), pad (the room round the words inside a bubble, 0.3 is snug: WhatsApp), edge (the gap to the side of the picture). Cut to its content."""
    th = THEMES[spec["theme"]]; W = spec.get("width", 1080); u = W / 1080.0; px = int(spec.get("px", 40) * u); f = font(spec.get("font", "helv"), px); side = spec.get("side", "left"); pad = int(px * spec.get("pad", 0.55)); maxw = int(W * 0.7)
    rows = []; room = int(px * 1.2 * spec.get("room", 1.0)); edge = int(W * spec.get("edge", 0.04)); H = 40
    for text in spec["msgs"]:
        ls = wrap(text, f, maxw - 2 * pad); w = int(max(f.getlength(x) for x in ls)) + 2 * pad; h = len(ls) * int(px * 1.25) + 2 * pad; rows.append((ls, w, h)); H += h + room
    img = Image.new("RGB", (W, H), th["bg"]); d = ImageDraw.Draw(img); y = 20; truth = []
    for text, (ls, w, h) in zip(spec["msgs"], rows):
        x = edge if side == "left" else W - edge - w
        d.rounded_rectangle([x, y, x + w, y + h], int(px * th["r"]), fill=th["left" if side == "left" else "right"])
        for k, ln in enumerate(ls): d.text((x + pad, y + pad + k * int(px * 1.25)), ln, font=f, fill=th["tl" if side == "left" else "tr"])
        y += h + room; truth.append(dict(side=side, who=None, text=text, time=None))
    return img.crop((0, 0, W, y - room + 20)), truth


def crop_spec(i: int) -> dict:
    rng = random.Random(4600 + i); n = rng.choice([3, 3, 4, 4, 5]); start = rng.randint(0, 3)
    return dict(theme=list(THEMES)[i % len(THEMES)], font=rng.choice(["helv", "arial", "avenir", "verdana", "trebuchet"]), px=rng.choice([36, 40, 44]), width=rng.choice([750, 1080, 1170]), side="right" if i % 4 == 3 else "left",
                msgs=TALK_A[start:start + n], room=0.1 if i >= 14 else (rng.choice([0.55, 0.7, 1.3, 1.5, 1.8]) if i % 2 else rng.choice([1.3, 1.5, 1.8])), edge=rng.choice([0.03, 0.05, 0.07]), pad=0.3 if i >= 14 else 0.55)


# ---- short pages of text on a phone (they are asked about) ----------------------------------------------------------------------------------------------------------------------------------------------------

PAGES = {
    "note": [("h", "Shopping"), ("l", "milk and oat drink"), ("l", "brown bread"), ("l", "tomatoes"), ("l", "olive oil"), ("l", "washing powder")],
    "poem": [("h", "Harbour"), ("l", "the ferry leaves at half past six"), ("l", "a gull walks on the wet grey stones"), ("l", "somebody left a coat behind"), ("l", "and the tide came in to find it")],
    "flyer": [("h", "BOOK SALE"), ("l", "Saturday 14 June"), ("l", "9:00 to 14:00"), ("h", "Where"), ("l", "Parish hall"), ("h", "Prices"), ("l", "Paperbacks 1 euro"), ("l", "Hardbacks 2 euros")],
    "ticket": [("h", "Night train 417"), ("l", "Gdansk to Krakow"), ("l", "Departs 21:40 platform 3"), ("l", "Coach 7 seat 32"), ("l", "Passenger: Hana Ito")],
    "card": [("h", "Guest wifi"), ("l", "Network: Lindenhof"), ("l", "Password: blue-heron-44"), ("l", "Checkout is at eleven")],
    "list": [("h", "Packing"), ("l", "passport"), ("l", "charger"), ("l", "rain jacket"), ("l", "sun cream")],
}


def page_shot(spec: dict) -> tuple[Image.Image, list[dict]]:
    """A note, a card or a flyer on a phone: a status bar, then lines of one size and headings of a bigger one. spec: kind, size, font, px, status, lead (extra space under the status bar), line (the room between lines)."""
    W, H = spec.get("size", (1080, 2400)); u = W / 1080.0; px = int(spec.get("px", 40) * u); fam = spec.get("font", "helv"); img = Image.new("RGB", (W, H), spec.get("bg", (253, 250, 240))); d = ImageDraw.Draw(img)
    d.text((int(W * 0.07), int(H * 0.012)), "9:41", font=font("arial", int(W * 0.04), True), fill=(20, 20, 20)); y = int(H * 0.05 + spec.get("lead", 0))
    for kind, text in PAGES[spec["kind"]]:
        f = font(fam, int(px * (1.35 if kind == "h" else 1.0)), kind == "h"); d.text((int(W * 0.08), y), text, font=f, fill=(25, 25, 25)); y += int(px * (1.9 if kind == "h" else 1.0 + spec.get("line", 0.55)))
    return img, []


# ---- menus ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

MENUS = [("Starters", [("Leek soup", "5.50"), ("Goat cheese salad", "7.00"), ("Fried squid", "8.50")]), ("Mains", [("Roast chicken", "14.50"), ("Baked cod", "16.00"), ("Mushroom pie", "12.50")]),
         ("Sweet", [("Apple tart", "6.00"), ("Chocolate pot", "5.50")]), ("Drinks", [("Filter coffee", "2.80"), ("Mint tea", "2.60"), ("Elderflower", "3.20")])]


def menu_shot(spec: dict) -> tuple[Image.Image, list[dict]]:
    """A menu on a phone. spec: size, font, px, mode ("inline": the price at the end of the line; "box": the price in a column of its own; "dots": dotted leaders), title, sections, status."""
    W, H = spec.get("size", (1170, 2532)); u = W / 1170.0; px = int(spec.get("px", 40) * u); fam = spec.get("font", "arial"); img = Image.new("RGB", (W, H), (255, 255, 255)); d = ImageDraw.Draw(img)
    d.text((int(W * 0.07), int(H * 0.012)), "9:41", font=font("arial", int(W * 0.04), True), fill=(0, 0, 0)); d.text((int(W * 0.78), int(H * 0.012)), "5G", font=font("arial", int(W * 0.035)), fill=(0, 0, 0)); y = int(H * 0.07)
    d.text((int(W * 0.07), y), spec.get("title", "The Blue Heron"), font=font(fam, int(px * 1.3), True), fill=(0, 0, 0)); y += int(px * 2.3); mode = spec.get("mode", "inline")
    for head, items in spec.get("sections", MENUS):
        d.text((int(W * 0.07), y), head, font=font(fam, int(px * 1.1), True), fill=(0, 0, 0)); y += int(px * 1.7)
        for name, price in items:
            f = font(fam, px)
            if mode == "inline": d.text((int(W * 0.07), y), f"{name} {price}", font=f, fill=(30, 30, 30))
            elif mode == "dots":
                dots = "." * max(3, int((W * 0.8 - f.getlength(name) - f.getlength(price)) / f.getlength("."))); d.text((int(W * 0.07), y), f"{name} {dots} {price}", font=f, fill=(30, 30, 30))
            else: d.text((int(W * 0.07), y), name, font=f, fill=(30, 30, 30)); d.text((int(W * 0.8), y), price, font=f, fill=(30, 30, 30))
            y += int(px * 1.5)
        y += int(px * 0.9)
    return img, []


# ---- scrolled chats: the header and the last lines come again --------------------------------------------------------------------------------------------------------------------------------------------------------

SHORT = ["Ok", "No", "Yes", "Thanks", "Fine", "Sure", "Later", "Done", "Got it", "Why?"]
LONG = ["I will check and get back to you this afternoon", "Can you send me the address again please", "That is not what we agreed last week", "Please call me when you can talk", "We need to decide before Friday", "The tickets are in the shared folder"]


def bubble_screen(msgs: list[tuple], *, name: str = "Marcus", W: int = 1080, px: int = 38, header: str = "frag", fam: str = "helv", times: bool = True) -> Image.Image:
    """A tall screenshot of a chat with a header on top (a back arrow, an avatar, the name; with header "frag" the avatar's edge and the name are one line for the reader) and the bubbles: each message is (side, text, time)."""
    f = font(fam, px); ft = font(fam, int(px * 0.6)); pad = int(px * 0.5); rows = []; H = int(W * 0.34)
    for side, text, tm in msgs:
        ls = wrap(text, f, int(W * 0.62)); w = int(max(f.getlength(x) for x in ls)) + 2 * pad + (int(ft.getlength(tm)) + 12 if times else 0); h = len(ls) * int(px * 1.25) + 2 * pad; rows.append((side, ls, tm, w, h)); H += h + int(px * 0.7)
    H += int(W * 0.2); img = Image.new("RGB", (W, H), (236, 229, 221)); d = ImageDraw.Draw(img)
    d.text((int(W * 0.07), int(W * 0.02)), "9:41", font=font("arial", int(W * 0.04), True), fill=(0, 0, 0)); d.rectangle([0, int(W * 0.09), W, int(W * 0.25)], fill=(7, 94, 84))
    d.ellipse([int(W * 0.12), int(W * 0.1), int(W * 0.12) + int(W * 0.12), int(W * 0.1) + int(W * 0.12)], fill=(180, 190, 195)); d.text((int(W * 0.03), int(W * 0.14)), "<", font=font("arial", int(W * 0.05), True), fill=(255, 255, 255))
    d.text((int(W * 0.255) if header == "frag" else int(W * 0.27), int(W * 0.14)), (") " if header == "frag" else "") + name, font=font(fam, int(px * 1.05), True), fill=(255, 255, 255)); y = int(W * 0.3)
    for side, ls, tm, w, h in rows:
        x = int(W * 0.04) if side == "left" else W - int(W * 0.04) - w
        d.rounded_rectangle([x, y, x + w, y + h], int(px * 0.4), fill=(255, 255, 255) if side == "left" else (220, 248, 198))
        for k, ln in enumerate(ls): d.text((x + pad, y + pad + k * int(px * 1.25)), ln, font=f, fill=(20, 20, 20))
        if times: d.text((x + w - pad - ft.getlength(tm), y + h - pad - int(px * 0.55)), tm, font=ft, fill=(120, 130, 135))
        y += h + int(px * 0.7)
    d.rounded_rectangle([int(W * 0.03), H - int(W * 0.15), int(W * 0.8), H - int(W * 0.04)], int(W * 0.05), fill=(255, 255, 255)); d.text((int(W * 0.07), H - int(W * 0.115)), "Message", font=ft, fill=(140, 140, 140))
    return img


def scroll_set(i: int) -> tuple[list[Image.Image], list[dict]]:
    """Three pictures of one chat of 42 messages, each repeating the last two to four lines of the one before and the header at the top. Many of the messages are one word."""
    rng = random.Random(4800 + i); msgs = []; side = "left"
    for k in range(42):
        if rng.random() < 0.6: side = "right" if side == "left" else "left"
        text = rng.choice(SHORT) if rng.random() < [0.4, 0.7, 0.9][i % 3] else rng.choice(LONG); msgs.append((side, text, f"{9 + k // 50}:{(k * 7) % 60:02d}"))
    ov = [2, 3, 4][i % 3]; cuts = [msgs[0:16], msgs[16 - ov:32 - ov], msgs[32 - 2 * ov:42]]
    name, fam = rng.choice(["Marcus", "Selin", "Tobias", "Wanda"]), rng.choice(["helv", "arial", "verdana"])                      # the same header on every picture of the chat
    return [bubble_screen(c, name=name, header="frag" if i % 2 == 0 else "plain", fam=fam) for c in cuts], [dict(side=s, who=None, text=t, time=tm) for s, t, tm in msgs]


# ---- transcripts and forms ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

TRANSCRIPT = [("Ann", "are we still on for Friday?"), ("Ben", "yes, seven at the usual place"), ("Cleo", "I can only come at eight"), ("Dan", "I am out of town this week"), ("Ann", "ok, then next week"), ("Ann", "I will book the table"),
              ("Eli", "count me in"), ("Ben", "great, see you all there")]
FORM = [("Serves", "4"), ("Prep", "ten minutes"), ("Cook", "fifteen minutes"), ("Cost", "low"), ("Level", "easy")]


def text_shot(spec: dict) -> tuple[Image.Image, list[dict]]:
    """Lines of "Name: text" in a notes app or an editor. spec: lines [(name, text)], font, px, size, dark."""
    W, H = spec.get("size", (1080, 2400)); u = W / 1080.0; px = int(spec.get("px", 40) * u); f = font(spec.get("font", "courier"), px); dark = spec.get("dark", False)
    img = Image.new("RGB", (W, H), (30, 31, 34) if dark else (255, 253, 245)); d = ImageDraw.Draw(img); ink = (225, 226, 230) if dark else (30, 30, 30)
    d.text((int(W * 0.07), int(H * 0.012)), "9:41", font=font("arial", int(W * 0.04), True), fill=ink); y = int(H * 0.06); truth = []
    for name, text in spec["lines"]:
        d.text((int(W * 0.07), y), f"{name}: {text}", font=f, fill=ink); y += int(px * 1.9); truth.append(dict(side="left", who=name, text=text, time=None))
    return img, truth


# ---- photos of a screen that is smaller than the photo and not in its middle (V3-P2) ---------------------------------------------------------------------------------------------------------------------------------------

PHOTO_TALK = [("left", "Something came up with the client, I cannot just leave tonight.", "10:46"), ("right", "You always say that.", "10:48"), ("left", "That is not fair, I texted you at four.", "10:50"),
              ("right", "After I had already cooked.", "10:52"), ("left", "I am sorry. Start without me.", "10:54"), ("right", "Forget it, I will eat alone.", "10:56"), ("left", "Please do not be like that.", "10:58"),
              ("right", "Like what?", "11:00"), ("left", "Cold. I am trying.", "11:02"), ("right", "We will talk when you are home.", "11:04")]


def phone_photo(i: int) -> tuple[Image.Image, list[dict]]:
    """A chat screen photographed: smaller than the photo, not in its middle, turned a few degrees, a little blurred. The first message is two lines long (its first line looks like a title when the page is thought to be centred)."""
    from audit3_shots import photo
    rng = random.Random(4900 + i); scr = bubble_screen(PHOTO_TALK, name=rng.choice(["Marcus", "Selin", "Tobias"]), W=1080, px=rng.choice([36, 40]), header="plain", fam=rng.choice(["helv", "arial", "verdana"])); W, H = scr.size
    scale = rng.choice([0.7, 0.8, 0.9]); scr = scr.resize((int(W * scale), int(H * scale))); canvas = Image.new("RGB", (int(W * 1.3), int(H * 1.12)), (60, 48, 40)); dx = int(rng.uniform(-0.08, 0.08) * W); dy = int(rng.uniform(-0.03, 0.03) * H)
    canvas.paste(scr, ((canvas.width - scr.width) // 2 + dx, (canvas.height - scr.height) // 2 + dy)); angle = rng.choice([-9, -6, -4, 3, 5, 8]) + rng.uniform(-0.6, 0.6)
    return photo(canvas, angle, seed=i, margin=0.02, blur=rng.choice([0.5, 0.9]), noise=rng.choice([3, 6]), bezel=False), [dict(side=s, who=None, text=t, time=tm) for s, t, tm in PHOTO_TALK]


# ---- the list of scenes ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _scenes() -> dict[str, tuple]:
    s: dict[str, tuple] = {}
    for i in range(16): s[f"list_{i:02d}"] = ("list", list_spec(i), "lists")
    for i in range(14): s[f"crop_{i:02d}"] = ("crop", crop_spec(i), "crops")
    for i in range(14, 20): s[f"crop_{i:02d}"] = ("crop", crop_spec(i), "snug")                      # bubbles with little room round the words and between them (the honest cost: some real chats look like this)
    for k, kind in enumerate(PAGES):
        for j, (fam, px, bg) in enumerate([("helv", 40, (253, 250, 240)), ("georgia", 46, (255, 255, 255))]): s[f"page_{kind}_{j}"] = ("page", dict(kind=kind, font=fam, px=px, bg=bg, line=0.6 + 0.2 * j), "pages")
    for i, (mode, fam, size) in enumerate([("inline", "arial", (1170, 2532)), ("box", "helv", (1170, 2532)), ("dots", "courier", (1080, 2400)), ("inline", "georgia", (1080, 2400)), ("box", "verdana", (1284, 2778)), ("inline", "trebuchet", (828, 1792))]):
        s[f"menu_{i}"] = ("menu", dict(mode=mode, font=fam, size=size, sections=MENUS[: 2 + i % 3], title=["The Blue Heron", "Harbour Cafe", "Casa Lima", "Pie and Mash", "Nori Bar", "Corner Kitchen"][i]), "menus")
    for i in range(6): s[f"scroll_{i}"] = ("scroll", i, "scrolls")
    for n, names in enumerate([4, 3, 5, 4]):
        s[f"talk_{n}"] = ("text", dict(lines=TRANSCRIPT[:[6, 6, 8, 6][n]], font=["courier", "helv", "arial", "verdana"][n], dark=n % 2 == 1), "transcripts")
    for i in range(6): s[f"photo_{i}"] = ("photo", i, "photos")
    s["form_0"] = ("text", dict(lines=FORM, font="courier"), "forms"); s["form_1"] = ("text", dict(lines=FORM[:4], font="helv", dark=True), "forms")
    return s


SCENES = _scenes()


def scene(name: str) -> tuple:
    """(picture or list of pictures, truth, family) of a scene, drawn the same way every time."""
    kind, spec, family = SCENES[name]
    if kind == "list": img, truth = list_screen(spec)
    elif kind == "crop": img, truth = crop(spec)
    elif kind == "page": img, truth = page_shot(spec)
    elif kind == "menu": img, truth = menu_shot(spec)
    elif kind == "scroll": img, truth = scroll_set(spec)
    elif kind == "photo": img, truth = phone_photo(spec)
    else: img, truth = text_shot(spec)
    return img, truth, family


# ---- how well a draft matches what a perfect reader would find ---------------------------------------------------------------------------------------------------------------------------------------------------------

def _norm(t: str) -> str:
    import re
    return re.sub(r"[^a-z0-9]", "", t.casefold())


def _same(a: str, b: str) -> bool:
    import difflib
    a, b = _norm(a), _norm(b)
    return bool(a and b) and difflib.SequenceMatcher(None, a, b).ratio() >= 0.72


def score(res: dict, truth: list[dict]) -> dict:
    """Each message of the truth is looked for in the draft (the words may differ by a letter or two; a draft message that holds the whole text of several of them is a run of messages that the pictures give as one
    block, and counts for all of them). Counts: found, on the right side, with the right name, with the wrong name (and of those how many say nothing: no "Check this"), and `extra`: messages of the draft that match
    none of the truth (junk, a repeated message, a heading kept as a message)."""
    ms = res["messages"]; out = dict(found=0, side_ok=0, who_ok=0, who_total=0, who_wrong=0, who_silent=0); hit: set[int] = set(); taken: set[int] = set()
    for t in truth:
        k = next((k for k, m in enumerate(ms) if k not in taken and _same(t["text"], m["text"])), None)
        if k is None: k = next((k for k, m in enumerate(ms) if len(_norm(t["text"])) >= 3 and _norm(t["text"]) in _norm(m["text"])), None)
        else: taken.add(k)
        if k is None: continue
        hit.add(k); m = ms[k]; out["found"] += 1
        if res["summary"]["layout"] == "named" or m["side"] == t["side"]: out["side_ok"] += 1
        if t.get("who"):
            out["who_total"] += 1
            if m["who"] and _norm(m["who"]) == _norm(t["who"]): out["who_ok"] += 1
            elif m["who"]:
                out["who_wrong"] += 1; out["who_silent"] += (not m["check"])
    out["extra"] = len(ms) - len(hit); out["messages"] = len(ms); out["layout"] = res["summary"]["layout"]; out["chat_like"] = res["summary"]["chat_like"]; out["to_check"] = res["summary"]["to_check"]
    out["people"] = len({m["who"] for m in ms if m["who"]}); return out
