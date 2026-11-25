"""Synthetic chat screenshots for the picture-reading tests. Everything is drawn here with PIL: no real chat, no real screenshot, no real person.

`render(style, messages, ...)` returns (picture, truth). The truth is what a perfect reader would find: the messages in the order they show, each with its side, speaker, text and time.
Styles: "imessage" (blue bubbles on the right, grey on the left, a time label above a group, "Delivered"), "whatsapp" (green and white bubbles with a time inside each bubble, date chips),
"group" (like whatsapp, with a coloured name label at the top of each bubble on the left), "slack" (everything on the left, "Name  10:42" above each message).
Options: status bar, header, input bar and an on-screen keyboard (all of that is NOT part of the chat and must be dropped by the reader), dark mode, picture size.
`pdf_of_pictures(...)` wraps pictures in a PDF that has no text layer (a PDF of page pictures).
"""
from __future__ import annotations
import io, os
from dataclasses import dataclass
from PIL import Image, ImageDraw, ImageFont

FONTS = ["/System/Library/Fonts/SFNS.ttf", "/System/Library/Fonts/Helvetica.ttc", "/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"]


def have_font() -> bool:
    return any(os.path.exists(p) for p in FONTS)


_cache: dict = {}


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    key = (size, bold)
    if key in _cache: return _cache[key]
    for p in FONTS:
        if not os.path.exists(p): continue
        try:
            f = ImageFont.truetype(p, size)
            if bold:
                try: f.set_variation_by_name("Bold")
                except Exception: pass
            _cache[key] = f; return f
        except Exception: continue
    raise RuntimeError("no font found")


@dataclass
class M:
    """One message to draw. `side` is "left" or "right". `who` is shown only in the styles that show names. `time` is the time inside the bubble (whatsapp, group) or after the name (slack).
    `date` puts a centred date label before the message ("Today 5:58 PM", "12 March 2024")."""
    side: str
    text: str
    who: str | None = None
    time: str | None = None
    date: str | None = None
    status: str | None = None                  # "Delivered", "Read 10:42": drawn under a bubble on the right (imessage)


def wrap(text: str, f: ImageFont.FreeTypeFont, width: int) -> list[str]:
    lines: list[str] = []; cur = ""
    for word in text.split():
        trial = word if not cur else cur + " " + word
        if f.getlength(trial) <= width or not cur: cur = trial
        else: lines.append(cur); cur = word
    if cur: lines.append(cur)
    return lines or [""]


PALETTE = {
    "light": dict(bg=(255, 255, 255), text=(0, 0, 0), grey=(130, 130, 136), left=(233, 233, 235), left_text=(0, 0, 0), right=(11, 132, 254), right_text=(255, 255, 255), bar=(247, 247, 247), key=(255, 255, 255), kb=(209, 211, 217)),
    "dark": dict(bg=(0, 0, 0), text=(255, 255, 255), grey=(142, 142, 147), left=(38, 38, 41), left_text=(255, 255, 255), right=(11, 132, 254), right_text=(255, 255, 255), bar=(28, 28, 30), key=(80, 80, 84), kb=(43, 43, 46)),
}
WA = {
    "light": dict(bg=(236, 229, 221), left=(255, 255, 255), right=(217, 253, 211), text=(17, 27, 33), grey=(102, 119, 129), head=(7, 94, 84), head_text=(255, 255, 255), chip=(225, 245, 254), bar=(240, 242, 245)),
    "dark": dict(bg=(11, 20, 26), left=(32, 44, 51), right=(0, 92, 75), text=(233, 237, 239), grey=(134, 150, 160), head=(31, 44, 52), head_text=(233, 237, 239), chip=(24, 34, 41), bar=(31, 44, 52)),
}
NAME_COLORS = [(0, 168, 132), (212, 74, 132), (53, 100, 200), (226, 130, 30), (122, 76, 190)]


def render(style: str, messages: list[M], *, width: int = 1170, height: int = 2532, dark: bool = False, status_bar: bool = True, header: str | None = "Ting", input_bar: bool = True,
           keyboard: bool = False, scale: float = 1.0, text_pt: float = 17.0, top_gap: int = 24) -> tuple[Image.Image, list[dict]]:
    """Draw a screenshot. Messages are drawn from the top of the chat area downwards and stop when the area is full; whatever was drawn is in the truth.
    `scale` is the pixel density relative to a 1170 px wide phone (1.0 = 3x). `text_pt` is the point size of message text (17 = iMessage)."""
    W, H = width, height; u = W / 390.0                       # one "point"
    sty = style if style in ("imessage", "whatsapp", "group", "slack") else "imessage"
    mode = "dark" if dark else "light"; P = PALETTE[mode]; WP = WA[mode]
    wa = sty in ("whatsapp", "group")
    img = Image.new("RGB", (W, H), WP["bg"] if wa else P["bg"]); d = ImageDraw.Draw(img)
    ink = WP["text"] if wa else P["text"]; grey = WP["grey"] if wa else P["grey"]
    f_msg = font(int(text_pt * u)); f_small = font(int(11 * u)); f_time = font(int(11 * u)); f_head = font(int(17 * u), True); f_name = font(int(14 * u), True); f_chip = font(int(12.5 * u))
    top = 0
    if status_bar:
        fs = font(int(16 * u), True)
        d.text((int(34 * u), int(14 * u)), "9:41", font=fs, fill=ink)
        d.text((int(300 * u), int(14 * u)), "5G", font=fs, fill=ink); d.text((int(335 * u), int(14 * u)), "87", font=fs, fill=ink)
        top = int(50 * u)
    if header is not None:
        hh = int(60 * u)
        if wa: d.rectangle([0, top, W, top + hh], fill=WP["head"])
        else: d.rectangle([0, top, W, top + hh], fill=P["bar"])
        if sty in ("imessage",):
            d.ellipse([W // 2 - int(18 * u), top + int(4 * u), W // 2 + int(18 * u), top + int(40 * u)], fill=(170, 170, 176))
            tw = f_small.getlength(header); d.text(((W - tw) / 2, top + int(42 * u)), header, font=f_small, fill=ink)
        elif sty == "slack":
            d.text((int(16 * u), top + int(18 * u)), header, font=f_head, fill=ink)
        else:
            d.ellipse([int(40 * u), top + int(12 * u), int(76 * u), top + int(48 * u)], fill=(170, 170, 176))
            d.text((int(88 * u), top + int(10 * u)), header, font=f_head, fill=WP["head_text"]); d.text((int(88 * u), top + int(34 * u)), "online", font=f_small, fill=WP["head_text"])
        top += hh
    bottom = H - int(34 * u)                                   # the home indicator
    if keyboard:
        kb_h = int(300 * u); bottom = H - kb_h
        d.rectangle([0, bottom, W, H], fill=P["kb"])
        rows = ["QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM"]
        for r, row in enumerate(rows):
            y = bottom + int((12 + r * 52) * u); kw = int(34 * u); gap = int(6 * u); total = len(row) * kw + (len(row) - 1) * gap; x = (W - total) // 2
            for ch in row:
                d.rounded_rectangle([x, y, x + kw, y + int(44 * u)], int(5 * u), fill=P["key"]); cw = font(int(20 * u)).getlength(ch)
                d.text((x + (kw - cw) / 2, y + int(8 * u)), ch, font=font(int(20 * u)), fill=P["text"]); x += kw + gap
        d.text((int(30 * u), bottom + int(176 * u)), "123", font=font(int(16 * u)), fill=P["text"]); d.text((int(150 * u), bottom + int(176 * u)), "space", font=font(int(16 * u)), fill=P["text"])
        d.text((int(320 * u), bottom + int(176 * u)), "return", font=font(int(16 * u)), fill=P["text"])
    if input_bar:
        bh = int(48 * u); y1 = bottom - int(6 * u); y0 = y1 - bh
        d.rectangle([0, y0, W, y1], fill=WP["bar"] if wa else P["bar"])
        d.rounded_rectangle([int(46 * u), y0 + int(8 * u), W - int(16 * u), y1 - int(8 * u)], int(16 * u), outline=(200, 200, 205), fill=(255, 255, 255) if not dark else (40, 40, 44))
        d.text((int(60 * u), y0 + int(13 * u)), "Type a message" if wa else ("Message" if sty == "slack" else "iMessage"), font=f_msg, fill=(150, 150, 156))
        bottom = y0 - int(6 * u)
    # ---- the chat area, drawn from the top; first measure everything, then draw ---------------------------------------------------------------------------------------------------------
    area_top = top + int(top_gap * u)
    max_w = int(W * 0.74); pad_x = int(14 * u); pad_y = int(8 * u); margin = int(13 * u); lh = int(text_pt * 1.29 * u)
    y = area_top; truth: list[dict] = []; last_side = None
    for i, m in enumerate(messages):
        left = m.side == "left"
        if sty == "slack":
            avatar = int(34 * u); x_text = int(16 * u) + avatar + int(10 * u); lines = wrap(m.text, f_msg, W - x_text - int(16 * u))
            block = int(20 * u) + len(lines) * lh + int(14 * u)
            if m.date:
                block += int(34 * u)
            if y + block > bottom: break
            if m.date:
                tw = f_chip.getlength(m.date); d.line([int(16 * u), y + int(14 * u), W - int(16 * u), y + int(14 * u)], fill=(220, 220, 224), width=max(1, int(u / 2)))
                d.rounded_rectangle([(W - tw) / 2 - int(10 * u), y + int(3 * u), (W + tw) / 2 + int(10 * u), y + int(26 * u)], int(11 * u), fill=P["bg"], outline=(200, 200, 205))
                d.text(((W - tw) / 2, y + int(5 * u)), m.date, font=f_chip, fill=grey); y += int(34 * u)
            d.rounded_rectangle([int(16 * u), y + int(2 * u), int(16 * u) + avatar, y + int(2 * u) + avatar], int(5 * u), fill=NAME_COLORS[sum(map(ord, m.who or "")) % len(NAME_COLORS)])
            nm = m.who or ""; d.text((x_text, y), nm, font=f_name, fill=ink)
            if m.time: d.text((x_text + f_name.getlength(nm) + int(8 * u), y + int(3 * u)), m.time, font=f_time, fill=grey)
            ty = y + int(20 * u)
            for ln in lines: d.text((x_text, ty), ln, font=f_msg, fill=ink); ty += lh
            y += block; truth.append(dict(side="left", who=m.who, text=m.text, time=m.time)); continue
        # bubbles
        label = (m.who if sty == "group" and left and m.who else None)
        body_w = max_w - 2 * pad_x
        lines = wrap(m.text, f_msg, body_w)
        text_w = max(f_msg.getlength(l) for l in lines)
        time_on_last = False
        if wa and m.time:
            tw = f_time.getlength(m.time) + int(18 * u)           # the time and (on the right) two ticks
            if f_msg.getlength(lines[-1]) + int(10 * u) + tw <= body_w: time_on_last = True
            else: lines = lines + [""]
            text_w = max(text_w, f_msg.getlength(lines[-2] if not time_on_last and len(lines) > 1 else lines[-1]) + (int(10 * u) + tw if time_on_last else 0), tw)
        if label: text_w = max(text_w, f_name.getlength(label))
        bw = int(text_w) + 2 * pad_x; bh = len(lines) * lh + 2 * pad_y + (int(18 * u) if label else 0)
        extra_top = 0
        if m.date:
            extra_top = int(38 * u) if wa else int(34 * u)
        gap = (int(2 * u) if m.side == last_side and not m.date else int(10 * u)) if i else 0
        extra_bottom = int(16 * u) if m.status else 0
        if y + gap + extra_top + bh + extra_bottom > bottom: break
        y += gap
        if m.date:
            tw = f_chip.getlength(m.date)
            if wa:
                d.rounded_rectangle([(W - tw) / 2 - int(10 * u), y + int(4 * u), (W + tw) / 2 + int(10 * u), y + int(28 * u)], int(9 * u), fill=WP["chip"]); d.text(((W - tw) / 2, y + int(6 * u)), m.date, font=f_chip, fill=grey)
            else: d.text(((W - tw) / 2, y + int(8 * u)), m.date, font=f_chip, fill=grey)
            y += extra_top
        x0 = margin if left else W - margin - bw
        fill = (WP if wa else P)["left" if left else "right"]; tcol = ink if (wa or left) else P["right_text"]
        d.rounded_rectangle([x0, y, x0 + bw, y + bh], int(16 * u), fill=fill)
        ty = y + pad_y
        if label:
            d.text((x0 + pad_x, ty), label, font=f_name, fill=NAME_COLORS[sum(map(ord, label)) % len(NAME_COLORS)]); ty += int(18 * u)
        for k, ln in enumerate(lines):
            d.text((x0 + pad_x, ty), ln, font=f_msg, fill=tcol)
            if wa and m.time and k == len(lines) - 1:
                tx = x0 + bw - pad_x - f_time.getlength(m.time) - (int(16 * u) if not left else 0)
                d.text((tx, ty + (int(4 * u) if time_on_last else 0)), m.time, font=f_time, fill=grey)
                if not left: d.text((x0 + bw - pad_x - int(14 * u), ty + int(4 * u)), "vv", font=f_time, fill=(83, 189, 235))
            ty += lh
        y += bh
        if m.status:
            tw = f_small.getlength(m.status); d.text((W - margin - tw, y + int(2 * u)), m.status, font=f_small, fill=grey); y += extra_bottom
        truth.append(dict(side=m.side, who=m.who, text=m.text, time=m.time)); last_side = m.side
    if scale != 1.0: img = img.resize((max(1, int(W * scale)), max(1, int(H * scale))), Image.LANCZOS)
    return img, truth


# ---- PDFs -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def to_png(img: Image.Image) -> bytes:
    b = io.BytesIO(); img.save(b, "PNG"); return b.getvalue()


def to_jpeg(img: Image.Image, quality: int = 88) -> bytes:
    b = io.BytesIO(); img.convert("RGB").save(b, "JPEG", quality=quality); return b.getvalue()


def pdf_of_pictures(images: list[Image.Image], *, fit_a4: bool = True, dpi: int = 150) -> bytes:
    """A PDF with one picture per page and no text at all. With `fit_a4` each picture is scaled to fit an A4 page (white margins), as a printed or exported chat looks."""
    pages = []
    for im in images:
        im = im.convert("RGB")
        if fit_a4:
            pw, ph = int(8.27 * dpi), int(11.69 * dpi); s = min(pw / im.width, ph / im.height); r = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
            page = Image.new("RGB", (pw, ph), (255, 255, 255)); page.paste(r, ((pw - r.width) // 2, (ph - r.height) // 2)); pages.append(page)
        else: pages.append(im)
    b = io.BytesIO(); pages[0].save(b, "PDF", resolution=float(dpi), save_all=True, append_images=pages[1:]); return b.getvalue()


# ---- the chats the tests draw ------------------------------------------------------------------------------------------------------------------------------------------------------------

EN = [("left", "Can you cover Saturday?"), ("right", "No, sorry. I can't this week."), ("left", "Come on, after everything I have done for you, you owe me this one."),
      ("right", "I said no."), ("left", "Ok"), ("left", "If you really cared about this team you would do it, and you know that."), ("right", "Please stop asking. The answer will be the same tomorrow."),
      ("left", "Fine. I will ask again after the weekend, when you have had time to think about it properly."), ("right", "Ok")]

PL = [("left", "Cześć! Możesz dziś odebrać dzieci ze szkoły?"), ("right", "Niestety nie, mam spotkanie do szóstej."), ("left", "Zawsze masz jakieś spotkanie, kiedy cię o coś proszę."),
      ("right", "To nieprawda, wczoraj pomogłem ci z zakupami."), ("left", "Tak"), ("left", "Dobrze, zapytam mamę. Ale pamiętaj, że to już trzeci raz w tym tygodniu."), ("right", "Rozumiem. Dziękuję za wyrozumiałość.")]

ES = [("left", "¿Puedes venir mañana a las diez?"), ("right", "Sí, pero solo una hora, tengo otra reunión después."), ("left", "Perfecto, gracias por avisarme con tiempo.")]


def scrolled(style: str, messages: list[M], *, overlap: int = 2, **kw) -> list[tuple[Image.Image, list[dict]]]:
    """A long chat as consecutive screenshots, each starting `overlap` messages before the end of the one before (as when a person scrolls a little and takes another screenshot). Every picture has its own status bar,
    header and input box."""
    out = []; i = 0
    while i < len(messages):
        img, truth = render(style, messages[i:], **kw)
        if not truth: break
        out.append((img, truth)); i += max(1, len(truth) - (overlap if i + len(truth) < len(messages) else 0))
        if i + len(truth) >= len(messages) and out[-1][1] and i >= len(messages) - 0: break
    return out


LONG = [("left", "Hi! Are you coming to the dinner on Friday?"), ("right", "I think so. What time does it start?"), ("left", "Around seven. Marta is cooking, so please do not be late this time."),
        ("right", "That was one time, and the train was cancelled."), ("left", "You always have a reason."), ("right", "That is not fair."), ("left", "Fine."),
        ("left", "Can you bring the wine? The one from last month, the red."), ("right", "I do not remember which one it was."), ("left", "Of course you do not."),
        ("right", "Why are you being like this today?"), ("left", "I am not being like anything. I just asked you for one small thing."), ("right", "Ok. I will find it and bring it."),
        ("left", "Thank you. See you on Friday then."), ("right", "See you. Please do not be angry with me."), ("left", "I am not angry. I am tired."),
        ("right", "Then let us talk tomorrow, when we are both rested and calm."), ("left", "Maybe. We will see how the day goes at work.")]


# ---- pages that are not chats, and things a real screenshot has that the drawings above do not ----------------------------------------------------------------------------------------------------

def report_pages() -> list[Image.Image]:
    """Four A4 pages of a made-up report, as pictures: a grid of small figures, a page of paragraphs with a heading and bullets, and two tables (a heading at the left of each row, a paragraph to the right).
    Nothing here is a chat, so the reader must not make people, sides or a conversation out of it."""
    W, H = 1240, 1754; f = font(26); fb = font(30, True); fs = font(22)
    def blank() -> tuple[Image.Image, ImageDraw.ImageDraw]:
        im = Image.new("RGB", (W, H), (255, 255, 255)); return im, ImageDraw.Draw(im)
    pages = []
    im, d = blank(); d.text((60, 50), "SUMMARY", font=fb, fill=(0, 0, 0))
    for r in range(12):
        for c in range(4):
            x, y = 60 + c * 290, 140 + r * 120
            d.text((x, y), f"Metric {r * 4 + c + 1}:", font=fs, fill=(60, 60, 60)); d.text((x, y + 36), f"{12 + r * 5 + c}%", font=f, fill=(0, 90, 200))
    pages.append(im)
    im, d = blank(); d.text((60, 60), "OVERVIEW OF THE PERIOD", font=fb, fill=(0, 0, 0)); y = 130
    for k in range(5):
        para = f"Section {k + 1} explains how the figures changed over the period, what may have caused the change, and what should be checked before any conclusion is drawn from the numbers shown here."
        for ln in wrap(para, f, W - 140): d.text((60, y), ln, font=f, fill=(20, 20, 20)); y += 38
        y += 34
    for b in ("First point to remember about the data", "Second point about how it was collected", "Third point about its limits"): d.text((70, y), "• " + b, font=f, fill=(20, 20, 20)); y += 44
    pages.append(im)
    for page, heads in enumerate((["Mechanism", "Function", "Other explanations", "What to check", "Evidence", "Context", "Risk", "Summary"], ["Next step", "Open question", "Scope", "Method", "Sources", "Limits"])):
        im, d = blank(); y = 120
        for k, hd in enumerate(heads):
            d.text((60, y), hd, font=fb, fill=(0, 0, 0))
            lines = wrap(f"Row {page * 8 + k + 1} describes how the messages answer each other and what it may do in the exchange, in plain words that anyone can follow.", f, 780)
            for i, ln in enumerate(lines): d.text((380, y + i * 38), ln, font=f, fill=(20, 20, 20))
            y += max(len(lines) * 38, 50) + 70
        pages.append(im)
    return pages


def whatsapp_with_extras() -> tuple[Image.Image, list[tuple[str, str]]]:
    """A WhatsApp-like screenshot with what real ones have and `render` does not draw: an end-to-end encryption notice of three centred lines (the last one short), a date chip, and a reply that quotes the message above it
    inside the same bubble. Returns the picture and the messages a reader should find, as (side, text); the quote is read as a message of its own (a known weakness)."""
    W, H = 1170, 2532; u = W / 390.0; WP = WA["light"]
    img = Image.new("RGB", (W, H), WP["bg"]); d = ImageDraw.Draw(img)
    f = font(int(17 * u)); fs = font(int(11 * u)); fn = font(int(14 * u), True); fh = font(int(17 * u), True); fq = font(int(14 * u)); fc = font(int(12.5 * u))
    d.text((int(34 * u), int(14 * u)), "9:41", font=font(int(16 * u), True), fill=(0, 0, 0)); d.text((int(300 * u), int(14 * u)), "5G", font=font(int(16 * u), True), fill=(0, 0, 0)); d.text((int(335 * u), int(14 * u)), "87", font=font(int(16 * u), True), fill=(0, 0, 0))
    d.rectangle([0, int(50 * u), W, int(110 * u)], fill=WP["head"]); d.text((int(88 * u), int(60 * u)), "Ewa", font=fh, fill=(255, 255, 255)); d.text((int(88 * u), int(84 * u)), "online", font=fs, fill=(255, 255, 255))
    y = int(134 * u); truth: list[tuple[str, str]] = []

    def chip(text: str) -> None:
        nonlocal y
        lines = wrap(text, fc, int(W * 0.8) - 2 * int(12 * u)); h = len(lines) * int(17 * u) + int(14 * u); tw = max(fc.getlength(l) for l in lines) + int(24 * u)
        d.rounded_rectangle([(W - tw) / 2, y, (W + tw) / 2, y + h], int(9 * u), fill=(255, 243, 196))
        for i, l in enumerate(lines): d.text(((W - fc.getlength(l)) / 2, y + int(7 * u) + i * int(17 * u)), l, font=fc, fill=(90, 80, 40))
        y += h + int(14 * u)

    def bubble(side: str, text: str, time: str, quote: tuple[str, str] | None = None) -> None:
        nonlocal y
        left = side == "left"; max_w = int(W * 0.74); pad = int(14 * u); lines = wrap(text, f, max_w - 2 * pad); tw = max([f.getlength(l) for l in lines] + [fs.getlength(time) + int(30 * u)]); qh = 0; ql: list[str] = []
        if quote:
            ql = wrap(quote[1], fq, max_w - 2 * pad - int(20 * u)); qh = int(8 * u) + int(18 * u) + len(ql) * int(18 * u) + int(8 * u); tw = max(tw, max(fq.getlength(l) for l in ql) + int(20 * u), fn.getlength(quote[0]) + int(20 * u))
        lh = int(22 * u); bw = int(tw) + 2 * pad; bh = int(8 * u) + qh + len(lines) * lh + int(22 * u); x0 = int(13 * u) if left else W - int(13 * u) - bw
        d.rounded_rectangle([x0, y, x0 + bw, y + bh], int(14 * u), fill=WP["left" if left else "right"]); ty = y + int(8 * u)
        if quote:
            d.rounded_rectangle([x0 + int(6 * u), ty, x0 + bw - int(6 * u), ty + qh - int(4 * u)], int(8 * u), fill=(240, 240, 240) if left else (200, 235, 195)); d.rectangle([x0 + int(6 * u), ty, x0 + int(10 * u), ty + qh - int(4 * u)], fill=(212, 74, 132))
            d.text((x0 + int(18 * u), ty + int(6 * u)), quote[0], font=fn, fill=(212, 74, 132))
            for i, l in enumerate(ql): d.text((x0 + int(18 * u), ty + int(26 * u) + i * int(18 * u)), l, font=fq, fill=(80, 80, 80))
            ty += qh
        for l in lines: d.text((x0 + pad, ty), l, font=f, fill=(17, 27, 33)); ty += lh
        d.text((x0 + bw - pad - fs.getlength(time) - (int(16 * u) if not left else 0), y + bh - int(20 * u)), time, font=fs, fill=WP["grey"])
        if not left: d.text((x0 + bw - pad - int(14 * u), y + bh - int(20 * u)), "vv", font=fs, fill=(83, 189, 235))
        y += bh + int(10 * u); truth.append((side, text))

    chip("Messages and calls are end-to-end encrypted. No one outside of this chat, not even WhatsApp, can read or listen to them.")
    chip("12 March 2024")
    bubble("left", "Did you see the photo I sent you yesterday?", "10:40")
    bubble("right", "Yes. It was really nice, thank you.", "10:41", quote=("Ewa", "Did you see the photo I sent you yesterday?"))
    bubble("left", "Look at this one too, I took it this morning.", "10:42")
    bubble("right", "Great place. Where is it?", "10:43")
    bubble("left", "It is near the old station, we can go there together.", "10:44")
    bubble("right", "I would like that. Is Saturday good for you?", "10:45")
    return img, truth
