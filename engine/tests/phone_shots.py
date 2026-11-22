"""Synthetic phone screenshots that look like the real thing: a status bar (the time, signal bars, wifi, a battery), a header (a back arrow, an unread count, an avatar, a contact name, a small line under it, call
icons), the bubbles, an input bar and a home bar. Everything is drawn with PIL from made-up chats: no real chat, no real screenshot, no real person.

The chat itself is drawn by `shots.render` (the bubbles, the times, the group names); this file adds what a real screenshot has around it, at the proportions of real phones, so that the tests of picture reading
cover what a person really sends: a screenshot taken in the middle of a chat (the first message is a short one, right under the header), a long scrolled screenshot, dark mode.

`phone(kind, messages, ...)` returns (picture, truth). `kind` is one of:
  "whatsapp_android"  green bar, a back arrow, the avatar, the name and a small line ("online"), two icons   (1080 x 2400: status bar 3 percent, toolbar 7 percent)
  "whatsapp_ios"      grey bar, a back chevron with an unread count, the avatar, the name (and sometimes a line under it), two icons    (1170 x 2532)
  "imessage"          grey bar, a back chevron with a count, the avatar in the middle and the name under it                                 (1170 x 2532 and 750 x 1334)
  "sms_android"       white bar, a back arrow, the name at the left, two icons, no line under the name                                       (1080 x 2400)
  "telegram"          the name in the middle, the avatar at the right, a line under the name, round avatars with initials                      (1170 x 2532)
`Sizes` holds the sizes the tests use."""
from __future__ import annotations
from PIL import Image, ImageDraw

import shots
from shots import M, font

Sizes = {"android": (1080, 2400), "iphone": (1170, 2532), "se": (750, 1334), "long": (750, 5200), "plus": (1284, 2778)}

# the chats the tests draw (made up). The first message is short and sits right under the header, as in a screenshot taken in the middle of a chat.
MID = [("right", "Ok"), ("left", "Why did you not tell me?"), ("right", "I forgot"), ("left", "You always forget"), ("right", "Sorry"), ("left", "Whatever"), ("right", "Can we talk"), ("left", "Not now"),
       ("right", "Ok"), ("left", "Later then")]
MID_LEFT = [("left", "Hi")] + MID[1:]
SHORT_START = [("left", "Hi"), ("right", "Hey, how are you?"), ("left", "Fine thanks"), ("right", "Good to hear"), ("left", "Can we talk?"), ("right", "Yes of course"), ("left", "About what?"), ("right", "Ok"),
               ("left", "Come on Priya. After all I have done for you, you owe me this."), ("right", "I said I can't. I can review it on Wednesday if that helps."),
               ("left", "If you really cared about this team you would do it. Wow, thanks for nothing."), ("right", "That is not fair. I have been on the audit since Monday."),
               ("left", "Never mind. You always do this. You never listen."), ("right", "I would like a quick call to talk about how we work together."),
               ("left", "Everyone else thinks you are the problem on this team."), ("right", "Please do not say that. It is not true."), ("left", "Fine. Whatever you say."),
               ("right", "Thank you. I will send it soon."), ("left", "You are overreacting, it was only a joke. Calm down."), ("right", "I just want us to talk about it calmly."),
               ("left", "Maybe tomorrow."), ("right", "Ok"), ("left", "Good night"), ("right", "Good night. Sleep well.")]
GROUP = [("Maya", "left", "Can someone book the room for Thursday?"), ("Omar", "left", "I can, but I need the budget code first."), ("me", "right", "The code is in the shared sheet."),
         ("Maya", "left", "Thanks. Please do it today, the deadline is tomorrow."), ("Omar", "left", "Done. The room is booked from 10 to 12."), ("me", "right", "Great, thank you both."),
         ("Maya", "left", "Why was I not told about the budget change?"), ("me", "right", "It was in the email on Monday.")]


def chat(items: list[tuple], *, times: bool = True, who: dict | None = None) -> list[M]:
    """Messages from (side, text) pairs. A time inside every bubble when `times` (WhatsApp, Telegram). `who` maps a message number to a name drawn above its bubble (a group chat)."""
    out = []
    for i, (side, text) in enumerate(items):
        out.append(M(side, text, who=(who or {}).get(i), time=f"10:{(40 + i) % 60:02d}" if times else None))
    return out


def group_chat(items: list[tuple] = GROUP) -> list[M]:
    return [M(side, text, who=name if side == "left" else None, time=f"10:{40 + i:02d}") for i, (name, side, text) in enumerate(items)]


# ---- small icons ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _chevron(d: ImageDraw.ImageDraw, x: float, y: float, u: float, col, w: float = 2.6, h: float = 9.5) -> None:
    d.line([(x + 7 * u, y - h * u), (x, y), (x + 7 * u, y + h * u)], fill=col, width=max(2, int(w * u)), joint="curve")


def _arrow(d: ImageDraw.ImageDraw, x: float, y: float, u: float, col) -> None:
    d.line([(x, y), (x + 20 * u, y)], fill=col, width=max(2, int(2.2 * u)))
    d.line([(x + 9 * u, y - 8 * u), (x, y), (x + 9 * u, y + 8 * u)], fill=col, width=max(2, int(2.2 * u)), joint="curve")


def _signal(d, x, y, u, col) -> None:
    for k in range(4): d.rectangle([x + k * 5 * u, y + (9 - k * 3) * u, x + k * 5 * u + 3 * u, y + 12 * u], fill=col)


def _wifi(d, x, y, u, col) -> None:
    for r in (13, 8.5, 4):
        d.arc([x + (14 - r) * u, y + (14 - r) * u, x + (14 + r) * u, y + (14 + r) * u], 225, 315, fill=col, width=max(2, int(1.8 * u)))
    d.ellipse([x + 12.2 * u, y + 11.5 * u, x + 15.8 * u, y + 15 * u], fill=col)


def _battery(d, x, y, u, col, level: float = 0.87) -> None:
    d.rounded_rectangle([x, y, x + 25 * u, y + 12 * u], int(3.5 * u), outline=col, width=max(1, int(1.1 * u)))
    d.rounded_rectangle([x + 2 * u, y + 2 * u, x + 2 * u + 21 * u * level, y + 10 * u], int(2 * u), fill=col)
    d.rectangle([x + 26 * u, y + 4 * u, x + 27.5 * u, y + 8 * u], fill=col)


def _video(d, x, y, u, col) -> None:
    d.rounded_rectangle([x, y - 7 * u, x + 18 * u, y + 7 * u], int(3 * u), outline=col, width=max(2, int(1.8 * u)))
    d.polygon([(x + 21 * u, y - 4 * u), (x + 28 * u, y - 8 * u), (x + 28 * u, y + 8 * u), (x + 21 * u, y + 4 * u)], outline=col, width=max(2, int(1.6 * u)))


def _phone(d, x, y, u, col) -> None:
    d.arc([x, y - 10 * u, x + 22 * u, y + 12 * u], 100, 250, fill=col, width=max(3, int(3 * u)))
    d.ellipse([x - 1 * u, y - 10 * u, x + 5 * u, y - 4 * u], fill=col); d.ellipse([x - 1 * u, y + 5 * u, x + 5 * u, y + 11 * u], fill=col)


def _dots(d, x, y, u, col) -> None:
    for k in (-8, 0, 8): d.ellipse([x - 1.8 * u, y + k * u - 1.8 * u, x + 1.8 * u, y + k * u + 1.8 * u], fill=col)


def _avatar(d, cx: float, cy: float, r: float, *, dark: bool, initials: str | None = None, colour=(170, 170, 176)) -> None:
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=colour if not initials else (212, 74, 132))
    if initials:
        f = font(int(r * 0.9), True); w = f.getlength(initials); d.text((cx - w / 2, cy - r * 0.55), initials, font=f, fill=(255, 255, 255))
    else:
        light = (225, 225, 230) if not dark else (110, 110, 118)
        d.ellipse([cx - r * 0.34, cy - r * 0.62, cx + r * 0.34, cy + r * 0.06], fill=light)
        d.pieslice([cx - r * 0.62, cy + r * 0.12, cx + r * 0.62, cy + r * 1.3], 180, 360, fill=light)


# ---- the bars --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _status_bar(d: ImageDraw.ImageDraw, W: int, h: int, u: float, ink, *, android: bool, clock: str = "9:41") -> None:
    f = font(int((14 if android else 16) * u), True)
    if android:
        d.text((16 * u, h / 2 - 8 * u), "10:27" if clock == "9:41" else clock, font=f, fill=ink)
        x = W - 16 * u - 27 * u; _battery(d, x, h / 2 - 6 * u, u, ink); fp = font(int(12 * u)); d.text((x - 36 * u, h / 2 - 7 * u), "87%", font=fp, fill=ink)
        _signal(d, x - 62 * u, h / 2 - 6 * u, u, ink); _wifi(d, x - 92 * u, h / 2 - 8 * u, u, ink)
    else:
        d.text((44 * u, h * 0.55 - 9 * u), clock, font=f, fill=ink)
        x = W - 34 * u - 27 * u; _battery(d, x, h * 0.55 - 6 * u, u, ink); _wifi(d, x - 28 * u, h * 0.55 - 8 * u, u, ink); _signal(d, x - 56 * u, h * 0.55 - 6 * u, u, ink)


def _header(img: Image.Image, kind: str, top: int, W: int, h: int, u: float, *, name: str, sub: str | None, dark: bool, count: str | None) -> None:
    d = ImageDraw.Draw(img); cy = top + h / 2
    if kind == "whatsapp_android":
        bar, ink = ((7, 94, 84), (255, 255, 255)) if not dark else ((31, 44, 52), (233, 237, 239))
        d.rectangle([0, top, W, top + h], fill=bar); _arrow(d, 14 * u, cy, u, ink); _avatar(d, 62 * u, cy, 19 * u, dark=dark)
        d.text((92 * u, cy - (17 if sub else 10) * u), name, font=font(int(18 * u), True), fill=ink)
        if sub: d.text((92 * u, cy + 3 * u), sub, font=font(int(13 * u)), fill=ink)
        _video(d, W - 120 * u, cy, u, ink); _phone(d, W - 74 * u, cy, u, ink); _dots(d, W - 24 * u, cy, u, ink)
    elif kind == "whatsapp_ios":
        bar, ink = ((247, 247, 247), (0, 0, 0)) if not dark else ((28, 28, 30), (255, 255, 255))
        d.rectangle([0, top, W, top + h], fill=bar); _chevron(d, 10 * u, cy, u, (0, 122, 255))
        if count:
            f = font(int(13 * u)); d.rounded_rectangle([26 * u, cy - 9 * u, 26 * u + f.getlength(count) + 14 * u, cy + 9 * u], int(9 * u), fill=(37, 211, 102)); d.text((33 * u, cy - 8 * u), count, font=f, fill=(255, 255, 255))
        _avatar(d, 82 * u, cy, 19 * u, dark=dark)
        d.text((112 * u, cy - (16 if sub else 10) * u), name, font=font(int(17 * u), True), fill=ink)
        if sub: d.text((112 * u, cy + 3 * u), sub, font=font(int(12 * u)), fill=(120, 120, 126))
        _video(d, W - 98 * u, cy, u, (0, 122, 255)); _phone(d, W - 50 * u, cy, u, (0, 122, 255))
    elif kind == "imessage":
        bar, ink = ((247, 247, 247), (0, 0, 0)) if not dark else ((28, 28, 30), (255, 255, 255))
        d.rectangle([0, top, W, top + h], fill=bar); _chevron(d, 10 * u, top + 24 * u, u, (0, 122, 255))
        if count:
            f = font(int(17 * u)); d.text((24 * u, top + 14 * u), count, font=f, fill=(0, 122, 255))
        _avatar(d, W / 2, top + 24 * u, 19 * u, dark=dark)
        f = font(int(11 * u)); label = f"{name} >"; d.text(((W - f.getlength(label)) / 2, top + 46 * u), label, font=f, fill=ink); _video(d, W - 54 * u, top + 24 * u, u, (0, 122, 255))
    elif kind == "sms_android":
        bar, ink = ((255, 255, 255), (32, 33, 36)) if not dark else ((32, 33, 36), (232, 234, 237))
        d.rectangle([0, top, W, top + h], fill=bar); _arrow(d, 16 * u, cy, u, ink)
        d.text((62 * u, cy - 11 * u), name, font=font(int(19 * u)), fill=ink)
        _phone(d, W - 80 * u, cy, u, ink); _dots(d, W - 24 * u, cy, u, ink)
    elif kind == "telegram":
        bar, ink = ((255, 255, 255), (0, 0, 0)) if not dark else ((33, 33, 33), (255, 255, 255))
        d.rectangle([0, top, W, top + h], fill=bar); _chevron(d, 10 * u, cy, u, (51, 144, 236))
        f = font(int(17 * u), True); d.text(((W - f.getlength(name)) / 2, cy - (16 if sub else 10) * u), name, font=f, fill=ink)
        if sub:
            g = font(int(12 * u)); d.text(((W - g.getlength(sub)) / 2, cy + 3 * u), sub, font=g, fill=(120, 120, 126))
        _avatar(d, W - 34 * u, cy, 18 * u, dark=dark, initials="MA")


def _input_bar(img: Image.Image, kind: str, y0: int, W: int, h: int, u: float, *, dark: bool) -> None:
    d = ImageDraw.Draw(img); wa = kind.startswith("whatsapp") or kind == "telegram"
    bar = (240, 242, 245) if not dark else (31, 44, 52); ink = (150, 150, 156); fld = (255, 255, 255) if not dark else (40, 40, 44)
    d.rectangle([0, y0, W, y0 + h], fill=bar)
    d.rounded_rectangle([54 * u, y0 + 6 * u, W - 64 * u, y0 + h - 8 * u], int(17 * u), fill=fld, outline=(205, 205, 210))
    d.text((70 * u, y0 + h / 2 - 9 * u), "Type a message" if wa else ("Message" if kind == "sms_android" else "iMessage"), font=font(int(16 * u)), fill=ink)
    d.line([(24 * u, y0 + h / 2), (36 * u, y0 + h / 2)], fill=ink, width=max(2, int(2 * u))); d.line([(30 * u, y0 + h / 2 - 6 * u), (30 * u, y0 + h / 2 + 6 * u)], fill=ink, width=max(2, int(2 * u)))
    d.ellipse([W - 46 * u, y0 + h / 2 - 12 * u, W - 22 * u, y0 + h / 2 + 12 * u], outline=ink, width=max(2, int(2 * u)))


def phone(kind: str, messages: list[M], *, size: tuple[int, int] | str = "iphone", dark: bool = False, name: str = "Marcus", sub: str | None = None, count: str | None = None, date_label: str | None = None,
          status_bar: bool = True, header: bool = True, input_bar: bool = True, group: bool = False, text_pt: float = 17.0, gap: int = 10) -> tuple[Image.Image, list[dict]]:
    """A screenshot of a chat on a phone and the truth (the messages that were drawn, in order). `size` is (width, height) or a key of `Sizes`. Pixels per point: the width over 390 (an iPhone) or 360 (an Android).
    `date_label` is a centred label above the first message ("Today 5:58 PM"); a screenshot taken in the middle of a chat has none. `gap` is how far the first bubble is under the header (in points of the chat area)."""
    W, H = Sizes[size] if isinstance(size, str) else size
    android = kind in ("whatsapp_android", "sms_android"); u = W / (360.0 if android else 390.0)
    status_h = int((24 if android else (20 if W <= 760 else 47)) * u) if status_bar else 0
    head_h = int(({"whatsapp_android": 56, "whatsapp_ios": 52, "imessage": 66, "sms_android": 56, "telegram": 52}[kind]) * u) if header else 0
    bottom_h = int((52 if input_bar else 0) * u) + int(22 * u)
    chat_h = H - status_h - head_h - bottom_h
    style = "group" if group else ("whatsapp" if kind.startswith("whatsapp") or kind == "telegram" else "imessage")
    msgs = [M(m.side, m.text, who=m.who, time=m.time if style != "imessage" else None, date=m.date) for m in messages]
    if date_label and msgs: msgs[0].date = date_label
    area, truth = shots.render(style, msgs, width=W, height=chat_h + int(34 * (W / 390.0)), dark=dark, status_bar=False, header=None, input_bar=False, text_pt=text_pt, top_gap=gap)
    area = area.crop((0, 0, W, chat_h))
    bg = area.getpixel((2, 2)); img = Image.new("RGB", (W, H), bg); img.paste(area, (0, status_h + head_h))
    d = ImageDraw.Draw(img)
    if status_bar:
        sb = {"whatsapp_android": (7, 94, 84) if not dark else (31, 44, 52), "sms_android": (255, 255, 255) if not dark else (32, 33, 36)}.get(kind, (247, 247, 247) if not dark else (28, 28, 30))
        d.rectangle([0, 0, W, status_h], fill=sb)
        _status_bar(d, W, status_h, u, (255, 255, 255) if (kind == "whatsapp_android" or dark) else (0, 0, 0), android=android)
    if header: _header(img, kind, status_h, W, head_h, u, name=name, sub=sub, dark=dark, count=count)
    if input_bar: _input_bar(img, kind, H - bottom_h + int(8 * u), W, int(52 * u), u, dark=dark)
    d = ImageDraw.Draw(img); d.rounded_rectangle([W / 2 - 67 * u, H - 12 * u, W / 2 + 67 * u, H - 8 * u], int(2 * u), fill=(30, 30, 30) if not dark else (230, 230, 230))
    return img, truth


def scrolled(kind: str, items: list[tuple], *, size: tuple[int, int] | str = "se", overlap: int = 2, times: bool = True, **kw) -> list[tuple[Image.Image, list[dict]]]:
    """A long chat as consecutive phone screenshots, each starting `overlap` messages before the end of the one before (a person scrolls a little and takes another one). Every picture has its own status bar, header and
    input bar, as real ones have. Returns [(picture, truth of what was drawn in it)]."""
    out = []; i = 0
    while i < len(items):
        img, truth = phone(kind, chat(items[i:], times=times), size=size, **kw)
        if not truth: break
        out.append((img, truth)); last = i + len(truth) >= len(items)
        if last: break
        i += max(1, len(truth) - overlap)
    return out
