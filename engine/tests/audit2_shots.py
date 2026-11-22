"""Made-up pictures for the second round of the audit of reading pictures (tests/test_audit2_pictures.py): group chats with the names of the people above the bubbles (outside them, as iMessage and Messenger draw them,
or inside them), avatars with a letter in them, a long scrolled chat, a photo of a screen turned a few degrees, a pinned message under the header, a very short chat, a phone held on its side, one person's messages only, and
documents (a menu, an agenda, an invoice, a letter, a README, a PDF of two pages). Everything is drawn with PIL: no real chat, no real person, no real document; the names, the shops and the amounts are invented.

`python tests/make_ocr_fixtures.py audit2` draws them and records what Apple's Vision finds (tests/ocr_fixtures/a2_*.json). The fonts are those of a Mac; the layout tests run on the recorded boxes and need neither.

`chat(spec)` returns (picture, truth); `document(spec)` returns a picture. `CHATS` and `DOCS` hold the specs by name."""
from __future__ import annotations
from PIL import Image, ImageDraw, ImageFont

SUP = "/System/Library/Fonts/Supplemental/"
FONTS = {"arial": SUP + "Arial.ttf", "arial_b": SUP + "Arial Bold.ttf", "georgia": SUP + "Georgia.ttf", "georgia_b": SUP + "Georgia Bold.ttf", "verdana": SUP + "Verdana.ttf", "verdana_b": SUP + "Verdana Bold.ttf",
         "trebuchet": SUP + "Trebuchet MS.ttf", "trebuchet_b": SUP + "Trebuchet MS Bold.ttf", "tahoma": SUP + "Tahoma.ttf", "tahoma_b": SUP + "Tahoma Bold.ttf", "times": SUP + "Times New Roman.ttf", "times_b": SUP + "Times New Roman Bold.ttf",
         "courier": SUP + "Courier New.ttf", "courier_b": SUP + "Courier New Bold.ttf", "helv": "/System/Library/Fonts/Helvetica.ttc", "avenir": "/System/Library/Fonts/Avenir.ttc"}
_cache: dict = {}


def font(name: str, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    key = (name, size, bold)
    if key in _cache: return _cache[key]
    try: f = ImageFont.truetype(FONTS.get(name + "_b") if bold and (name + "_b") in FONTS else FONTS[name], size)
    except Exception: f = ImageFont.truetype(FONTS["arial"], size)
    if bold and (name + "_b") not in FONTS:
        try: f.set_variation_by_name("Bold")
        except Exception: pass
    _cache[key] = f; return f


THEMES = {
    "light": dict(bg=(255, 255, 255), left=(236, 236, 238), right=(10, 132, 255), tl=(10, 10, 10), tr=(255, 255, 255), grey=(120, 120, 128), bar=(247, 247, 248), head=(247, 247, 248), ht=(10, 10, 10)),
    "dark": dict(bg=(12, 12, 14), left=(42, 42, 46), right=(52, 120, 246), tl=(245, 245, 247), tr=(255, 255, 255), grey=(150, 150, 158), bar=(28, 28, 30), head=(28, 28, 30), ht=(245, 245, 247)),
    "wa": dict(bg=(236, 229, 221), left=(255, 255, 255), right=(220, 248, 198), tl=(17, 27, 33), tr=(17, 27, 33), grey=(110, 125, 135), bar=(240, 242, 245), head=(0, 128, 105), ht=(255, 255, 255)),
    "tg": dict(bg=(200, 219, 232), left=(255, 255, 255), right=(239, 253, 222), tl=(0, 0, 0), tr=(0, 0, 0), grey=(112, 130, 142), bar=(255, 255, 255), head=(255, 255, 255), ht=(0, 0, 0)),
    "mint": dict(bg=(231, 244, 238), left=(255, 255, 255), right=(46, 150, 120), tl=(20, 40, 34), tr=(255, 255, 255), grey=(100, 130, 120), bar=(222, 238, 230), head=(46, 150, 120), ht=(255, 255, 255)),
}
NAMECOL = [(30, 140, 110), (205, 70, 125), (50, 100, 200), (220, 125, 30), (120, 75, 185), (180, 60, 60)]


def wrap(text: str, f, width: float) -> list[str]:
    lines, cur = [], ""
    for w in text.split():
        t = w if not cur else cur + " " + w
        if f.getlength(t) <= width or not cur: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines or [""]


def _avatar(d, cx, cy, r, col, letter, f) -> None:
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    if letter: d.text((cx - f.getlength(letter) / 2, cy - f.size * 0.6), letter, font=f, fill=(255, 255, 255))


def _status(d, u, th, clock, fnt) -> None:
    y = int(12 * u); col = th["tl"]; f = font(fnt, int(15 * u), True)
    d.text((int(30 * u), y), clock, font=f, fill=col); d.text((int(292 * u), y), "5G", font=font(fnt, int(13 * u)), fill=col); d.rounded_rectangle([int(334 * u), y + 2, int(364 * u), y + int(14 * u)], 3, outline=col, width=2)
    for k in range(4): d.rectangle([int((262 + k * 5) * u), y + int((12 - k * 3) * u), int((265 + k * 5) * u), y + int(14 * u)], fill=col)


def chat(spec: dict) -> tuple[Image.Image, list[dict]]:
    """Draw a chat. spec: size, theme, design ("wa", "tg", "im", "sg", "ms"), font, text (points), header ("centre", "avatar", "chevron", "left" or None), sub, title, pinned, placeholder, status, input, names ("inside" or "outside" or None),
    avatars, tilt (degrees), msgs [{who, side, text, time}], delivered, max_w, top_gap, u (pixels in a point). The truth is what a perfect reader would find: side, who and text of every message."""
    W, H = spec["size"]; u = spec.get("u") or min(W, H) / 390.0; th = THEMES[spec["theme"]]; fnt = spec.get("font", "arial"); tpt = spec.get("text", 16.5); design = spec["design"]
    img = Image.new("RGB", (W, H), th["bg"]); d = ImageDraw.Draw(img)
    f_msg = font(fnt, int(tpt * u)); f_time = font(fnt, int(tpt * 0.68 * u)); f_name = font(fnt, int(tpt * spec.get("name_ratio", 0.82) * u), True); f_head = font(fnt, int(17 * u), True); f_sub = font(fnt, int(12 * u))
    top = 0
    if spec.get("status", True): _status(d, u, th, spec.get("clock", "10:27"), fnt); top = int(46 * u)
    hv = spec.get("header", "centre")
    if hv:
        hh = int(64 * u); d.rectangle([0, top, W, top + hh], fill=th["head"]); name = spec.get("title", "Marta"); sub = spec.get("sub")
        if hv == "centre":
            d.text(((W - f_head.getlength(name)) / 2, top + int(10 * u)), name, font=f_head, fill=th["ht"])
            if sub: d.text(((W - f_sub.getlength(sub)) / 2, top + int(36 * u)), sub, font=f_sub, fill=th["grey"])
        elif hv == "avatar":
            _avatar(d, int(66 * u), top + int(32 * u), int(18 * u), (170, 170, 178), name[:1], font(fnt, int(15 * u), True)); d.text((int(94 * u), top + int(12 * u)), name, font=f_head, fill=th["ht"])
            if sub: d.text((int(94 * u), top + int(38 * u)), sub, font=f_sub, fill=th["grey"])
            d.text((int(14 * u), top + int(18 * u)), "<", font=f_head, fill=th["ht"])
        elif hv == "chevron":
            _avatar(d, W // 2, top + int(22 * u), int(17 * u), (170, 170, 178), None, f_sub); t = name + " >"; d.text(((W - f_sub.getlength(t)) / 2, top + int(44 * u)), t, font=f_sub, fill=th["ht"]); d.text((int(14 * u), top + int(14 * u)), "<", font=f_head, fill=(10, 132, 255))
        elif hv == "left": d.text((int(70 * u), top + int(20 * u)), name, font=f_head, fill=th["ht"]); d.text((int(14 * u), top + int(18 * u)), "<", font=f_head, fill=th["ht"])
        top += hh
    if spec.get("pinned"):
        ph = int(40 * u); d.rectangle([0, top, W, top + ph], fill=th["bar"]); d.text((int(14 * u), top + int(10 * u)), spec["pinned"], font=font(fnt, int(13 * u)), fill=th["tl"]); top += ph
    bottom = H - int(30 * u)
    if spec.get("input", True):
        bh = int(46 * u); d.rectangle([0, bottom - bh, W, bottom], fill=th["bar"]); d.rounded_rectangle([int(14 * u), bottom - bh + int(7 * u), W - int(14 * u), bottom - int(7 * u)], int(16 * u), outline=(190, 190, 196), fill=(255, 255, 255) if th["bg"][0] > 100 else (40, 40, 44))
        d.text((int(28 * u), bottom - bh + int(12 * u)), spec.get("placeholder", "Message"), font=f_msg, fill=(150, 150, 156)); bottom -= bh + int(6 * u)
    y = top + int(spec.get("top_gap", 16) * u); truth: list[dict] = []; last = None
    max_w = int(W * spec.get("max_w", 0.74)); px = int(13 * u); py = int(8 * u); lh = int(tpt * 1.28 * u); margin = int(12 * u); names_mode = spec.get("names"); av = spec.get("avatars", False)
    for i, m in enumerate(spec["msgs"]):
        who, side, text, tm = m["who"], m["side"], m["text"], m.get("time"); left = side == "left"
        lines = wrap(text, f_msg, max_w - 2 * px - (int(34 * u) if tm and design in ("wa", "tg") else 0)); widest = max(f_msg.getlength(l) for l in lines)
        show_time = bool(tm) and design in ("wa", "tg", "sg"); tt = f_time.getlength(tm) + (int(16 * u) if (show_time and not left and design == "wa") else 0) if show_time else 0
        inline = show_time and f_msg.getlength(lines[-1]) + int(8 * u) + tt <= max_w - 2 * px
        if show_time and not inline: lines = lines + [""]
        body = max(widest, tt if show_time else 0, (f_msg.getlength(lines[-1]) + int(8 * u) + tt) if (show_time and inline) else 0)
        label = who if (left and who and names_mode) else None; label_h = int(tpt * 1.15 * u) if label else 0; inside = names_mode == "inside"
        if label and inside: body = max(body, f_name.getlength(label))
        bw = int(body) + 2 * px; bh = len(lines) * lh + 2 * py + (label_h if inside and label else 0)
        gap = (int(3 * u) if side == last and not label else int(spec.get("gap", 11) * u)) if i else 0; out_h = label_h + int(2 * u) if (label and not inside) else 0
        if y + gap + out_h + bh > bottom: break
        y += gap; x0 = (margin + (int(40 * u) if av and left else 0)) if left else W - margin - bw
        if label and not inside: d.text((x0 + int(spec.get("name_dx", 2) * u), y), label, font=f_name, fill=NAMECOL[sum(map(ord, label)) % len(NAMECOL)]); y += out_h
        d.rounded_rectangle([x0, y, x0 + bw, y + bh], int(16 * u), fill=th["left" if left else "right"])
        if av and left: _avatar(d, margin + int(17 * u), y + bh - int(17 * u), int(16 * u), NAMECOL[sum(map(ord, who or "x")) % len(NAMECOL)], (who or "?")[:1], font(fnt, int(13 * u), True))
        ty = y + py
        if label and inside: d.text((x0 + px, ty), label, font=f_name, fill=NAMECOL[sum(map(ord, label)) % len(NAMECOL)]); ty += label_h
        col = th["tl"] if left else th["tr"]
        for k, ln in enumerate(lines):
            d.text((x0 + px, ty), ln, font=f_msg, fill=col)
            if show_time and k == len(lines) - 1:
                tx = x0 + bw - px - f_time.getlength(tm) - (int(16 * u) if (not left and design == "wa") else 0); d.text((tx, ty + int(tpt * 0.35 * u)), tm, font=f_time, fill=th["grey"])
                if not left and design == "wa": d.text((x0 + bw - px - int(14 * u), ty + int(tpt * 0.35 * u)), "vv", font=f_time, fill=(83, 189, 235))
            ty += lh
        y += bh; truth.append(dict(side=side, who=who if (left and names_mode) else None, text=text, time=tm)); last = side
    if spec.get("delivered"): d.text((W - margin - f_time.getlength("Delivered"), y + int(2 * u)), "Delivered", font=f_time, fill=th["grey"])
    if spec.get("tilt"): img = img.rotate(spec["tilt"], resample=Image.BICUBIC, fillcolor=(120, 120, 120))
    return img, truth


def msgs(talk: list[tuple], times: bool = True) -> list[dict]:
    return [dict(who=None, side=s, text=t, time=(f"09:{(10 + i) % 60:02d}" if times else None)) for i, (s, t) in enumerate(talk)]


def gmsgs(group: list[tuple], times: bool = True) -> list[dict]:
    return [dict(who=(w if w != "me" else None), side=s, text=t, time=(f"09:{(10 + i) % 60:02d}" if times else None)) for i, (w, s, t) in enumerate(group)]


TALK = [("right", "Ok"), ("left", "Did you find the keys?"), ("right", "Not yet, I will look again after lunch."), ("left", "They were on the shelf by the door."), ("right", "Yes"),
        ("left", "Good. Please lock up when you leave, the cleaners come at five."), ("right", "Will do."), ("left", "And the parcel?"), ("right", "It came this morning, I put it in the hall.")]
LONG_TALK = []
for _ in range(4):
    LONG_TALK += [("right", "Ok"), ("left", "Did the meeting move again?"), ("right", "Yes"), ("left", "To what time?"), ("right", "Thursday at ten, same room."), ("left", "No"), ("right", "Ok"), ("left", "I will tell the others."),
                  ("right", "Thanks"), ("left", "The slides are not ready, I need one more day."), ("right", "Yes, I know. Send what you have tonight."), ("left", "Ok"), ("right", "Good night")]
GROUP_A = [("Ivan", "left", "Who has the key for the back door?"), ("Zoe", "left", "I left it at the desk."), ("me", "right", "I can fetch it in ten minutes."), ("Ivan", "left", "Thanks. We start at nine."), ("Noel", "left", "Count me in."),
           ("me", "right", "Good."), ("Zoe", "left", "I will bring the printouts."), ("me", "right", "See you all there.")]
GROUP_B = [("Elena", "left", "Anyone for coffee?"), ("Dmitri", "left", "Yes please"), ("me", "right", "Give me five minutes."), ("Elena", "left", "Ok, downstairs"), ("Jonas", "left", "I am on a call, later."), ("Dmitri", "left", "See you there")]
GROUP_C = [("Hugo", "left", "The shop is closed on Monday."), ("Piotr", "left", "Then we go on Tuesday."), ("me", "right", "Tuesday works."), ("Hugo", "left", "Ok"), ("Chloe", "left", "Can someone drive?"), ("Piotr", "left", "I can."),
           ("me", "right", "Thank you Piotr."), ("Chloe", "left", "Great")]
ONE_SIDED = [("left", "Where were you last night?"), ("left", "I waited an hour."), ("left", "Do not bother answering."), ("left", "Fine."), ("left", "Call me."), ("left", "Now."), ("left", "I am not joking.")]
WA = dict(design="wa", theme="wa", font="arial", size=(1080, 2400), text=16, header="avatar", sub="online", placeholder="Type a message")
IM = dict(design="im", theme="light", font="helv", size=(1170, 2532), text=17, header="chevron", placeholder="iMessage")

CHATS: dict[str, dict] = {
    "group_outside": dict(IM, names="outside", msgs=gmsgs(GROUP_A, False)),
    "group_outside_dark": dict(IM, theme="dark", font="avenir", names="outside", name_ratio=0.74, msgs=gmsgs(GROUP_B, False)),
    "group_inside_avatars": dict(design="tg", theme="tg", font="trebuchet", size=(1170, 2532), text=16.5, header="centre", sub="4 members", names="inside", avatars=True, placeholder="Message", msgs=gmsgs(GROUP_C, True)),
    "group_outside_avatars": dict(design="ms", theme="mint", font="arial", size=(1284, 2778), text=17, header="avatar", names="outside", avatars=True, placeholder="Aa", name_dx=4, msgs=gmsgs(GROUP_C, False)),
    "group_inside_wa": dict(WA, sub="Ivan, Zoe, Noel, You", names="inside", msgs=gmsgs(GROUP_A, True)),
    "long_chat": dict(design="tg", theme="tg", font="trebuchet", size=(828, 5600), text=15, header="centre", sub="online", placeholder="Message", msgs=msgs(LONG_TALK, True)),
    "tilt5_wa": dict(WA, tilt=5, msgs=msgs(TALK, True)),
    "tilt7_im": dict(IM, tilt=-7, msgs=msgs(TALK, False)),
    "pinned_pl": dict(WA, pinned="Przypięta wiadomość: Spotkanie o 10", msgs=msgs(TALK[:8], True)),
    "pinned_en": dict(WA, pinned="Pinned: Rent is due on Friday", msgs=msgs(TALK[:8], True)),
    "one_bubble": dict(WA, msgs=msgs([("left", "Call me when you are free.")], True)),
    "landscape_im": dict(IM, size=(2532, 1170), max_w=0.5, top_gap=10, msgs=msgs(TALK[:6], False)),
    "nostatus_left_header": dict(design="sg", theme="dark", font="tahoma", size=(1080, 2400), text=16, header="left", title="Gabriela", placeholder="Signal message", status=False, msgs=msgs(TALK[:8], True)),
    "oneside_cropped": dict(IM, size=(1170, 1400), status=False, header=None, input=False, msgs=msgs(ONE_SIDED, False)),
    "oneside_wa": dict(WA, msgs=msgs(ONE_SIDED, True)),
    "oneside_long": dict(design="sg", theme="dark", font="tahoma", size=(1080, 2400), text=16, header="left", placeholder="Signal message", msgs=msgs([("left", "I have thought about it all week and I still do not understand why you did not tell me before the meeting. You knew how important it was."),
        ("left", "Every time I ask you give me a short answer and then nothing for days."), ("left", "I am tired of waiting."), ("left", "Say something."), ("left", "Anything."), ("left", "I mean it this time.")], True)),
}


# ---- documents ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def document(spec: dict) -> Image.Image:
    """spec: size, font, text (pixels), blocks [("h", heading) | ("p", paragraph) | ("l", one line) | ("b", bullet) | ("sp", space)], status, title_bar, margin, bg, ink."""
    W, H = spec["size"]; fam = spec.get("font", "arial"); u = spec.get("text", 34); ink = spec.get("ink", (20, 20, 20)); img = Image.new("RGB", (W, H), spec.get("bg", (255, 255, 255))); d = ImageDraw.Draw(img); y = int(H * 0.04)
    if spec.get("status"):
        d.text((int(W * 0.05), int(H * 0.012)), "10:27", font=font("arial", int(W * 0.036), True), fill=ink); d.rounded_rectangle([int(W * 0.84), int(H * 0.012), int(W * 0.93), int(H * 0.012 + W * 0.03)], 4, outline=ink, width=2); y = int(H * 0.05)
    if spec.get("title_bar"):
        d.rectangle([0, y, W, y + int(H * 0.05)], fill=(244, 244, 246)); f = font("arial", int(W * 0.04), True); d.text(((W - f.getlength(spec["title_bar"])) / 2, y + int(H * 0.012)), spec["title_bar"], font=f, fill=ink); y += int(H * 0.07)
    x0 = int(W * spec.get("margin", 0.08)); width = int(W * (1 - 2 * spec.get("margin", 0.08)))
    for kind, text in spec["blocks"]:
        if kind == "sp": y += int(u * text)
        elif kind == "h": d.text((x0, y), text, font=font(fam, int(u * 1.45), True), fill=ink); y += int(u * 1.45 * 1.5)
        elif kind == "p":
            f = font(fam, u)
            for ln in wrap(text, f, width): d.text((x0, y), ln, font=f, fill=ink); y += int(u * 1.4)
            y += int(u * 0.8)
        elif kind == "l": d.text((x0, y), text, font=font(fam, u), fill=ink); y += int(u * 1.4)
        elif kind == "b":
            f = font(fam, u); d.text((x0, y), "•", font=f, fill=ink)
            for ln in wrap(text, f, width - int(u * 1.4)): d.text((x0 + int(u * 1.4), y), ln, font=f, fill=ink); y += int(u * 1.4)
            y += int(u * 0.2)
    return img


DOCS: dict[str, dict] = {
    "doc_agenda_phone": dict(size=(1080, 2400), font="trebuchet", text=40, status=True, title_bar="Agenda", margin=0.07, blocks=[("h", "Staff meeting"), ("l", "10:00  Welcome and apologies"), ("l", "10:10  Budget update"), ("l", "10:40  Summer schedule"),
        ("l", "11:15  Any other business"), ("l", "11:30  Close"), ("sp", 1), ("p", "Please read the budget paper before the meeting and bring your questions.")]),
    "doc_receipt_phone": dict(size=(1080, 2400), font="courier", text=40, status=True, title_bar="Receipt", margin=0.07, blocks=[("l", "GREEN GROCER"), ("l", "Market Street 4"), ("sp", 1), ("l", "Apples 1.2kg ......... 3.60"), ("l", "Bread ................ 2.40"),
        ("l", "Cheese ............... 5.90"), ("l", "Tomatoes ............. 2.10"), ("sp", 1), ("l", "TOTAL ................ 14.00")]),
    "doc_email_a4": dict(size=(1654, 2339), font="georgia", text=33, blocks=[("l", "From: Priya Menon"), ("l", "To: Team Operations"), ("l", "Subject: Warehouse move on the 3rd"), ("l", "Date: 28 April 2024"), ("sp", 1.2),
        ("p", "Hello all, the move to the new warehouse is confirmed for the third of next month. Please label every box with your name and the room number before Friday."),
        ("p", "The lift will be reserved from nine to noon. If you cannot attend, tell me by Wednesday so that we can find someone to cover your area."), ("p", "Kind regards, Priya")]),
    "doc_letter_a4": dict(size=(1654, 2339), font="times", text=36, blocks=[("l", "Mr and Mrs Okafor"), ("l", "7 Linden Road"), ("sp", 1), ("p", "Dear neighbours, we are writing to let you know that the street will be closed on Saturday the 8th between ten and four for the summer fair."),
        ("p", "We would be glad to see you there. There will be cake, music and a book stall, and everyone is welcome."), ("p", "Yours sincerely, the Linden Road committee")]),
    "doc_readme_window": dict(size=(1920, 1080), font="courier", text=30, bg=(30, 30, 34), ink=(225, 225, 230), margin=0.06, blocks=[("l", "# Garden Planner"), ("l", ""), ("l", "A small tool to plan a vegetable bed."), ("l", ""),
        ("l", "## Install"), ("l", "    pip install gardenplan"), ("l", ""), ("l", "## Usage"), ("l", "    gardenplan new --width 3 --length 6")]),
    "doc_newsletter_pdf": dict(size=(1240, 1754), font="times", text=30, blocks=[("h", "Garden club newsletter"), ("p", "The spring show will be held in the village hall on the second Saturday of May. Entries for the flower and vegetable classes should be handed in by half past nine."),
        ("p", "We would like to thank everyone who helped to clear the beds in the park. The first planting day is the fourth of April and all are welcome."), ("p", "Next month's talk is about growing herbs on a windowsill.")]),
}
