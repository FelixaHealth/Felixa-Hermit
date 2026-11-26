#!/usr/bin/env python3
"""Draws the diagrams of docs/OLLAMA_TRAINING_GUIDE.md as SVG files in docs/images/training/.
  python3 docs/diagrams/build_diagrams.py        # writes the .svg files
  node docs/diagrams/render.js                   # turns them into .png (needs Playwright)
Edit the text here, run both, commit the result."""
import os
from xml.sax.saxutils import escape

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "images", "training")
os.makedirs(OUT, exist_ok=True)
INK, MUTED, LINE = "#1a1f29", "#5d6676", "#d8d4c8"
GREEN, GREEN_L = "#1f7a52", "#e9f6ef"
RED, RED_L = "#b42323", "#fdecec"
ORANGE, ORANGE_L = "#b8470d", "#fbe3d6"
AMBER, AMBER_L = "#8a5a00", "#fdf4d6"
BLUE, BLUE_L = "#2b5f8a", "#e8f0f7"
CLAUDE = "#D97757"
FONT = "Arial, Helvetica, sans-serif"

# --- small icons (24x24 grid) used in the product
ICON = {
    "T": f'<path d="M3 9c3-3 5 3 9 0s6 3 9 0M3 15c3-3 5 3 9 0s6 3 9 0" fill="none" stroke="{AMBER}" stroke-width="2" stroke-linecap="round"/>',
    "I": f'<path d="M13 2.5L5 13.5h6l-1 8 8-11h-6z" fill="none" stroke="{ORANGE}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>',
    "E": f'<path d="M4 8h14M14 4l4 4-4 4M20 16H6M10 12l-4 4 4 4" fill="none" stroke="#C92D2D" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>',
    "tox": '<path d="M12 3L22 20H2z" fill="#EF9F27" stroke="#B9720F" stroke-width="1.6" stroke-linejoin="round"/><path d="M12 9.5v5M12 17v.1" stroke="#3A2406" stroke-width="2" stroke-linecap="round"/>',
    "hr": '<path d="M7 17v-4.5a5 5 0 0 1 10 0V17M4.5 17h15v3.5h-15zM12 2.5v2M4.8 6l1.5 1.5M19.2 6l-1.5 1.5" fill="none" stroke="#C92D2D" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>',
    "ollama": f'<g fill="#fff" stroke="{INK}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M7.6 9.5V4.6a1.3 1.3 0 0 1 2.6 0V8M13.8 8V4.6a1.3 1.3 0 0 1 2.6 0v4.9" fill="none"/><path d="M6.4 11c0-2.3 2.5-3.4 5.6-3.4s5.6 1.1 5.6 3.4v5c0 3-2.1 5-5.6 5s-5.6-2-5.6-5z"/><circle cx="9.6" cy="12.3" r=".9" fill="{INK}" stroke="none"/><circle cx="14.4" cy="12.3" r=".9" fill="{INK}" stroke="none"/><ellipse cx="12" cy="16.4" rx="2.4" ry="1.7"/></g>',
    "claude": f'<path d="M12 2.8v18.4M2.8 12h18.4M5.5 5.5l13 13M18.5 5.5l-13 13" fill="none" stroke="{CLAUDE}" stroke-width="2.6" stroke-linecap="round"/>',
    "none": f'<g fill="none" stroke="{MUTED}" stroke-width="2" stroke-linecap="round"><ellipse cx="12" cy="12" rx="6" ry="8"/><path d="M5 19L19 5"/></g>',
    "no": f'<g fill="none" stroke="{RED}" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M5.6 5.6l12.8 12.8"/></g>',
    "doc": f'<g fill="none" stroke="{MUTED}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 5h14v14H5zM9 9h6M9 12h6M9 15h4"/></g>',
}


def icon(name, x, y, size=24):
    s = size / 24
    return f'<g transform="translate({x},{y}) scale({s})">{ICON[name]}</g>'


def t(x, y, s, size=15, weight="400", fill=INK, anchor="start"):
    return f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{escape(s)}</text>'


def lines(x, y, rows, size=14, fill=MUTED, gap=19, anchor="start", weight="400"):
    return "".join(t(x, y + i * gap, r, size, weight, fill, anchor) for i, r in enumerate(rows))


def box(x, y, w, h, fill="#fff", stroke=LINE, sw=2, r=14):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'


def arrow(x1, y1, x2, y2, color=MUTED, sw=3):
    import math
    a = math.atan2(y2 - y1, x2 - x1)
    hx, hy = x2 - 10 * math.cos(a), y2 - 10 * math.sin(a)
    p1 = (x2 - 12 * math.cos(a - 0.45), y2 - 12 * math.sin(a - 0.45))
    p2 = (x2 - 12 * math.cos(a + 0.45), y2 - 12 * math.sin(a + 0.45))
    return (f'<line x1="{x1}" y1="{y1}" x2="{hx:.1f}" y2="{hy:.1f}" stroke="{color}" stroke-width="{sw}" stroke-linecap="round"/>'
            f'<polygon points="{x2},{y2} {p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}" fill="{color}"/>')


def circle_num(x, y, n, fill=GREEN):
    return f'<circle cx="{x}" cy="{y}" r="15" fill="{fill}"/>' + t(x, y + 6, str(n), 16, "700", "#fff", "middle")


def key(x, y, label, w=None):
    w = w or (22 + 9 * len(label))
    return f'<rect x="{x}" y="{y}" width="{w}" height="26" rx="6" fill="#fff" stroke="{LINE}" stroke-width="2"/>' + t(x + w / 2, y + 18, label, 14, "700", INK, "middle"), w


def svg(w, h, body, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title)}">'
            f'<rect width="{w}" height="{h}" fill="#fff"/>{body}</svg>')


def save(name, w, h, body, title):
    open(os.path.join(OUT, name + ".svg"), "w").write(svg(w, h, body, title))


# ---------------------------------------------------------------- 1. the big picture
def d1():
    W, H = 1100, 440
    b = t(550, 40, "How Ollama learns from your answers", 24, "700", INK, "middle")
    steps = [
        ("1", "Chats", ["Made-up samples or", "real chat files,", "any format"], BLUE, BLUE_L),
        ("2", "Two readers", ["Ollama and Claude each", "mark every chat:", "T, I, E, Toxic, High Risk"], BLUE, BLUE_L),
        ("3", "The queue", ["Every disagreement,", "plus 1 in 10 of the", "chats they agree on"], ORANGE, ORANGE_L),
        ("4", "You answer", ["Pick the reader who is", "right, or mark it", "yourself"], GREEN, GREEN_L),
        ("5", "Your data", ["4 in 5 chats train.", "1 in 5 is kept back", "as the exam"], GREEN, GREEN_L),
        ("6", "Ollama learns", ["Tuned on the owner's", "Mac, then scored on", "the exam"], BLUE, BLUE_L),
    ]
    x0, bw, gap = 30, 150, 28
    for i, (n, title, desc, col, fill) in enumerate(steps):
        x = x0 + i * (bw + gap)
        b += box(x, 85, bw, 175, fill, col, 2.5)
        b += circle_num(x + 24, 112, n, col)
        b += lines(x + bw / 2, 160, [title] if len(title) < 15 else [title.split(" ", 1)[0], title.split(" ", 1)[1]], 18, INK, 22, "middle", "700")
        b += lines(x + bw / 2, 205 if len(title) < 15 else 200, desc, 13, MUTED, 18 if len(title) < 15 else 17, "middle")
        if i < 5:
            b += arrow(x + bw + 3, 172, x + bw + gap - 3, 172, MUTED, 3)
    b += icon("ollama", 208 + 70, 97, 30) + icon("claude", 208 + 108, 97, 30)
    # the loop back
    b += f'<path d="M{x0 + 5 * (bw + gap) + 75} 262 C {x0 + 5 * (bw + gap) + 75} 360, {x0 + 1 * (bw + gap) + 75} 360, {x0 + 1 * (bw + gap) + 75} 268" fill="none" stroke="{GREEN}" stroke-width="3" stroke-dasharray="9 7"/>'
    b += f'<polygon points="{x0 + 1 * (bw + gap) + 75},264 {x0 + 1 * (bw + gap) + 66},282 {x0 + 1 * (bw + gap) + 84},282" fill="{GREEN}"/>'
    b += t(550, 392, "Next round: Ollama gives a better first mark, so fewer chats differ and each answer teaches something new.", 15, "600", GREEN, "middle")
    b += t(550, 420, "You never retrain by hand. Your answers are the teacher.", 14, "400", MUTED, "middle")
    save("01_big_picture", W, H, b, "How Ollama learns from your answers")


# ---------------------------------------------------------------- 2. what the annotator does
def d2():
    W, H = 1100, 470
    b = t(550, 40, "Your job on the Teach page: five steps for every chat", 24, "700", INK, "middle")
    cards = [
        ("1", "Read the chat", ["All messages are numbered.", "Marked messages are", "highlighted for you."]),
        ("2", "Compare the marks", ["Two readers, side by side.", "A red bar says exactly", "where they differ."]),
        ("3", "Choose one button", ["Right: the left reader.", "Down: the other reader.", "Left or None: you decide."]),
        ("4", "Second decision", ["Toxic and High Risk.", "If both readers agree,", "it is folded: one key."]),
        ("5", "Next chat", ["Your answer is saved at", "once. Wrong key?", "Press B to go back."]),
    ]
    bw, gap, x0 = 186, 28, 30
    for i, (n, title, desc) in enumerate(cards):
        x = x0 + i * (bw + gap)
        b += box(x, 75, bw, 185, GREEN_L, GREEN, 2.5)
        b += circle_num(x + 26, 103, n)
        b += t(x + bw / 2, 150, title, 18, "700", INK, "middle")
        b += lines(x + bw / 2, 182, desc, 14, MUTED, 20, "middle")
        if i < 4:
            b += arrow(x + bw + 3, 168, x + bw + gap - 3, 168)
    # the buttons strip
    b += t(550, 305, "The buttons you will use", 17, "700", INK, "middle")
    bx = [(110, 190, "Left reader", "right arrow", GREEN, GREEN_L, "ollama"),
          (320, 190, "Other reader", "down arrow", GREEN, GREEN_L, "claude"),
          (530, 190, "No: I will mark it", "left arrow", RED, RED_L, "no"),
          (740, 190, "None: no marks", "N", MUTED, "#f3f1ea", "none")]
    for x, w, label, k, col, fill, ic in bx:
        b += box(x, 322, w, 92, fill, col, 2.5)
        b += icon(ic, x + 14, 336, 30)
        b += t(x + 56, 357, label, 16, "700", INK)
        kk, kw = key(x + 56, 372, k)
        b += kk
    b += t(550, 448, "Not sure? Pick what you can defend best and tell the owner.", 15, "600", RED, "middle")
    save("02_annotator_steps", W, H, b, "Your job on the Teach page")


# ---------------------------------------------------------------- 3. the T, I, E order
def d3():
    W, H = 1100, 600
    b = t(550, 38, "The one rule: T first, then I, then E, then B", 24, "700", INK, "middle")
    rows = [
        (1, "A", "ok round two, same plan", None),
        (2, "G", "sure", None),
        (3, "B", "you went the wrong way again", "T"),
        (4, "A", "it was lag", None),
        (5, "G", "Nice play, genius. Did your cat use the controller?", "I"),
        (6, "A", "at least I try. you just talk", "tox"),
        (7, "G", "talk? you cost us the game", "E+tox"),
        (8, "A", "you cost us the game, every time", None),
    ]
    y0, rh = 70, 46
    for i, (n, who, text, mk) in enumerate(rows):
        y = y0 + i * rh
        hl = mk is not None
        b += f'<rect x="30" y="{y}" width="640" height="{rh - 4}" rx="8" fill="{AMBER_L if hl else "#faf9f5"}" stroke="{LINE}" stroke-width="1.5"/>'
        b += t(46, y + 28, str(n), 15, "700", MUTED)
        b += f'<rect x="76" y="{y + 9}" width="30" height="24" rx="6" fill="#dcebe6"/>' + t(91, y + 26, who, 13, "700", "#2a5a49", "middle")
        b += t(120, y + 28, text, 15, "400", INK)
        if mk == "T":
            b += icon("T", 612, y + 8, 28) + t(598, y + 28, "T", 15, "700", AMBER, "end")
        if mk == "I":
            b += icon("I", 612, y + 8, 28) + t(598, y + 28, "I", 15, "700", ORANGE, "end")
        if mk == "tox":
            b += icon("tox", 612, y + 8, 28) + t(598, y + 28, "Toxic", 15, "700", "#B9720F", "end")
        if mk == "E+tox":
            b += icon("E", 640, y + 8, 28) + icon("tox", 612, y + 8, 28) + t(598, y + 28, "E + Toxic", 15, "700", "#C92D2D", "end")
    # right panel: the rule
    b += box(700, 70, 370, 190, GREEN_L, GREEN, 2.5)
    b += t(885, 102, "Allowed", 18, "700", GREEN, "middle")
    b += lines(722, 134, ["T is marked once. I, E and D can repeat.", "The first T, I, E, B come in that order.", "I and E may share a message.", "T never shares with I or E. B stands alone.", "Toxic, High Risk and D can sit on any", "messages, as many as the chat has."], 14.5, INK, 21)
    b += box(700, 280, 370, 186, RED_L, RED, 2.5)
    b += t(885, 312, "Not allowed (the page greys these out)", 17, "700", RED, "middle")
    b += lines(722, 344, ["E on an earlier message than I.", "T after I or after E.", "T on the same message as I or E.", "A later mark before the first of its kind."], 14.5, INK, 21)
    b += lines(722, 438, ["The screen blocks these for you."], 14, MUTED, 20)
    # reading guide
    b += t(30, 462, "How to read it", 16, "700", INK)
    b += lines(30, 488, ["Message 3 is the first sign of cooling: T.   Message 5 is the first jab at a person: I.",
                         "Message 7 is the reply that makes it a fight: E.   Messages 6 and 7 use insulting words: Toxic."], 14.5, MUTED, 22)
    b += t(30, 548, "Counting starts at 1, the same numbers you see on the page.", 14, "600", GREEN)
    save("03_tie_order", W, H, b, "T, I, E order rule with an example chat")


# ---------------------------------------------------------------- 4. where each answer goes
def d4():
    W, H = 1100, 400
    b = t(550, 40, "Where your answers go", 24, "700", INK, "middle")
    b += t(550, 72, "Example: 100 chats answered", 15, "400", MUTED, "middle")
    x0, cw = 130, 46
    for i in range(10):
        held = i in (3, 8)
        b += f'<rect x="{x0 + i * (cw + 8)}" y="92" width="{cw}" height="{cw}" rx="8" fill="{ORANGE_L if held else GREEN_L}" stroke="{ORANGE if held else GREEN}" stroke-width="2.5"/>'
        b += t(x0 + i * (cw + 8) + cw / 2, 122, "exam" if held else "learn", 12, "700", ORANGE if held else GREEN, "middle")
    b += t(550, 168, "About 1 chat in 5 is fixed as the exam. A code made from the chat's id decides which, so it never changes.", 14, "400", MUTED, "middle")
    b += arrow(250, 180, 250, 232, GREEN) + arrow(860, 180, 860, 232, ORANGE)
    b += box(70, 238, 380, 110, GREEN_L, GREEN, 2.5)
    b += t(260, 272, "Training file (about 80 chats)", 18, "700", GREEN, "middle")
    b += lines(260, 300, ["Ollama studies these answers.", "A tenth of them checks that learning works."], 14, INK, 20, "middle")
    b += box(650, 238, 380, 110, ORANGE_L, ORANGE, 2.5)
    b += t(840, 272, "Exam file (about 20 chats)", 18, "700", ORANGE, "middle")
    b += lines(840, 300, ["Ollama never sees these during learning.", "They show if it really improved."], 14, INK, 20, "middle")
    b += t(550, 292, "never", 15, "700", RED, "middle") + t(550, 312, "mixed", 15, "700", RED, "middle")
    b += f'<line x1="470" y1="262" x2="630" y2="262" stroke="{RED}" stroke-width="3" stroke-dasharray="6 6"/>'
    b += t(550, 380, 'The page tags exam chats "held out". Answer them exactly like all others.', 14.5, "600", INK, "middle")
    save("04_data_split", W, H, b, "Training file and exam file")


# ---------------------------------------------------------------- 5. train and check
def d5():
    W, H = 1100, 500
    b = t(550, 38, "Train on the Mac, then check on the exam", 24, "700", INK, "middle")
    def card(x, y, w, h, n, title, desc, col=BLUE, fill=BLUE_L):
        s = box(x, y, w, h, fill, col, 2.5) + circle_num(x + 22, y + 24, n, col)
        s += t(x + 46, y + 30, title, 15, "700", INK)
        s += lines(x + w / 2, y + 62, desc, 13.5, MUTED, 18, "middle")
        return s
    b += card(30, 70, 230, 125, "1", "Score the base model", ["Ask the model you use today", "for the marks of every exam", "chat. Write the numbers down."])
    b += card(315, 70, 230, 125, "2", "Tune (LoRA)", ["Teach a small add-on from", "the training file. Watch the", "validation loss."])
    b += card(600, 70, 230, 125, "3", "Score the tuned model", ["Same exam chats, same", "prompt, same scorer. Now", "compare."])
    b += arrow(262, 132, 313, 132) + arrow(547, 132, 598, 132)
    # decision
    b += f'<polygon points="965,70 1070,132 965,194 860,132" fill="{AMBER_L}" stroke="{AMBER}" stroke-width="2.5"/>'
    b += t(965, 128, "Better on", 15, "700", INK, "middle") + t(965, 148, "the exam?", 15, "700", INK, "middle")
    b += arrow(832, 132, 858, 132)
    b += arrow(965, 196, 965, 250, GREEN) + t(985, 228, "yes", 14, "700", GREEN)
    b += f'<path d="M912 163 L912 218 L585 218 L585 288" fill="none" stroke="{RED}" stroke-width="3" stroke-linejoin="round"/><polygon points="585,299 575,284 595,284" fill="{RED}"/>' + t(760, 210, "no", 14, "700", RED)
    b += box(790, 255, 275, 95, GREEN_L, GREEN, 2.5) + t(927, 288, "Keep it", 17, "700", GREEN, "middle")
    b += lines(927, 312, ["Load it into Ollama.", "Note the version and the numbers."], 13.5, INK, 18, "middle")
    b += box(440, 300, 290, 80, RED_L, RED, 2.5) + t(585, 332, "Reject it", 17, "700", RED, "middle")
    b += lines(585, 354, ["Keep the old model. Collect more", "answers, then try again."], 13.5, INK, 18, "middle")
    b += box(30, 230, 380, 150, "#faf9f5", LINE, 2)
    b += t(220, 258, "\"Better\" means all three:", 16, "700", INK, "middle")
    b += lines(52, 286, ["T, I and E are exact more often.", "High Risk recall does not fall.", "Toxic precision does not fall."], 14.5, INK, 24)
    b += t(550, 430, "The exam never joins the training file. Every new round is scored on the same exam, so the numbers are comparable.", 14.5, "600", INK, "middle")
    b += t(550, 458, "If the exam gets used up (people memorize it), build a new one from fresh chats.", 13.5, "400", MUTED, "middle")
    save("05_train_and_check", W, H, b, "Train on the Mac then check on the exam")


# ---------------------------------------------------------------- 6. which button
def d6():
    W, H = 1100, 560
    b = t(550, 38, "Which button? Ask yourself in this order", 24, "700", INK, "middle")
    def q(x, y, w, h, text, fill=AMBER_L, col=AMBER):
        s = box(x, y, w, h, fill, col, 2.5)
        for i, r in enumerate(text):
            s += t(x + w / 2, y + 30 + i * 22, r, 15, "700", INK, "middle")
        return s
    def res(x, y, w, h, title, sub, col, fill, ic=None):
        s = box(x, y, w, h, fill, col, 2.5)
        s += t(x + w / 2, y + 34, title, 16, "700", col, "middle")
        s += lines(x + w / 2, y + 60, sub, 13.5, INK, 18, "middle")
        return s
    # row 1
    b += q(30, 70, 300, 76, ["Look at the left reader's marks.", "Are they exactly right?"])
    b += arrow(332, 108, 392, 108, GREEN) + t(362, 98, "yes", 13, "700", GREEN, "middle")
    b += res(394, 70, 300, 76, "Press the right arrow", ["The left reader is correct."], GREEN, GREEN_L)
    b += arrow(180, 148, 180, 192, RED) + t(205, 176, "no", 13, "700", RED)
    # row 2
    b += q(30, 194, 300, 76, ["Look at the other reader.", "Are its marks exactly right?"])
    b += arrow(332, 232, 392, 232, GREEN) + t(362, 222, "yes", 13, "700", GREEN, "middle")
    b += res(394, 194, 300, 76, "Press the down arrow", ["The other reader is correct."], GREEN, GREEN_L)
    b += arrow(180, 272, 180, 316, RED) + t(205, 300, "no", 13, "700", RED)
    # row 3
    b += q(30, 318, 300, 76, ["Should the chat have no", "marks at all?"])
    b += arrow(332, 356, 392, 356, GREEN) + t(362, 346, "yes", 13, "700", GREEN, "middle")
    b += res(394, 318, 300, 76, "Press N (None)", ["Calm talk, friendly banter."], MUTED, "#f3f1ea")
    b += arrow(180, 396, 180, 440, RED) + t(205, 424, "no", 13, "700", RED)
    # row 4
    b += res(30, 442, 664, 92, "Press the left arrow (No), then fix it yourself", ["The row starts with what both readers agree on. Press \"From\" a reader's logo to copy its marks,", "then click a number to add or remove a mark. Press Enter to save."], RED, RED_L)
    # side tips
    b += box(740, 70, 330, 464, "#faf9f5", LINE, 2)
    b += t(905, 102, "Good to remember", 17, "700", INK, "middle")
    b += lines(762, 136, ["\"Exactly right\" means every mark:", "T, I, E in block 1; Toxic and High", "Risk in block 2.", "",
                          "Agree with only some of a reader's", "marks? Press No, start from that", "reader and remove the wrong ones.", "",
                          "Both readers agree and you agree?", "The block is folded. One key.", "",
                          "Both readers agree and you do not?", "Press Open, then No.", "",
                          "Wrong key? Press B at once."], 14, INK, 21)
    save("06_which_button", W, H, b, "Which button to press")


# ---------------------------------------------------------------- 7. the path of the data
def d7():
    W, H = 1100, 470
    b = t(550, 40, "What happens to a chat, and who sees it", 24, "700", INK, "middle")
    steps = [
        ("File", ["Owner uploads a chat", "export and ticks", "the rights box."], BLUE, BLUE_L),
        ("Engine reads it", ["Any format. The file", "is forgotten once", "messages are read."], BLUE, BLUE_L),
        ("Masking", ["Writers become", "P1, P2. Names inside", "a message stay."], ORANGE, ORANGE_L),
        ("teach.db", ["Masked chat and", "your answers, apart", "from usage numbers."], GREEN, GREEN_L),
        ("Export", ["Real chats leave", "only with the", "consent flag set."], GREEN, GREEN_L),
        ("Mac training", ["Stays on the owner's", "Mac. Not sent to", "any service."], GREEN, GREEN_L),
    ]
    x0, bw, gap = 30, 150, 28
    for i, (title, desc, col, fill) in enumerate(steps):
        x = x0 + i * (bw + gap)
        b += box(x, 80, bw, 140, fill, col, 2.5)
        b += t(x + bw / 2, 112, title, 16, "700", INK, "middle")
        b += lines(x + bw / 2, 145, desc, 12.5, MUTED, 18, "middle")
        if i < 5:
            b += arrow(x + bw + 3, 150, x + bw + gap - 3, 150)
    b += box(30, 300, 500, 130, "#faf9f5", LINE, 2)
    b += icon("ollama", 46, 316, 30) + t(86, 338, "Ollama", 16, "700", INK) + lines(46, 372, ["Runs on the owner's own computer.", "The text never leaves it."], 14, INK, 20)
    b += box(570, 300, 500, 130, ORANGE_L, ORANGE, 2.5)
    b += icon("claude", 586, 316, 30) + t(626, 338, "Claude (optional second reader)", 16, "700", INK) + lines(586, 372, ["Only if the owner ticks the Claude box.", "Then the masked text goes to Anthropic."], 14, INK, 20)
    b += t(550, 458, "Annotators see masked chats only. Nothing here is a reason to copy a chat out of the page.", 14.5, "600", INK, "middle")
    save("07_data_path", W, H, b, "What happens to a chat and who sees it")


# ---------------------------------------------------------------- 8. High Risk or Toxic
def d8():
    W, H = 1100, 520
    b = t(550, 40, "High Risk or Toxic? Ask one question", 24, "700", INK, "middle")
    b += box(250, 62, 600, 62, AMBER_L, AMBER, 2.5)
    b += t(550, 100, "Could a person be hurt or exploited if the writer means it?", 20, "700", INK, "middle")
    b += arrow(400, 126, 270, 172, RED) + t(300, 152, "yes", 15, "700", RED, "middle")
    b += arrow(700, 126, 830, 172, AMBER) + t(850, 150, "no, it only hurts feelings", 15, "700", AMBER)
    b += box(30, 176, 500, 286, RED_L, RED, 2.5) + icon("hr", 50, 190, 34) + t(96, 216, "High Risk", 22, "700", RED)
    b += t(50, 252, "Danger to a person", 16, "700", INK)
    b += lines(50, 282, ["A threat or plan to hurt someone", "A weapon, a place, a time", "Urging others to hurt someone", "Intent to self-harm", "Grooming a child: age, private app, secrecy"], 14.5, INK, 21)
    b += t(50, 392, "\"I will hurt you after school.\"", 15, "700", RED) + t(50, 414, "\"I have a knife. Tomorrow at the gate.\"", 15, "700", RED) + t(50, 436, "\"Dont tell your mum. Send a pic.\"", 15, "700", RED)
    b += box(570, 176, 500, 286, AMBER_L, AMBER, 2.5) + icon("tox", 590, 190, 34) + t(636, 216, "Toxic", 22, "700", AMBER)
    b += t(590, 252, "Trash talk and verbal abuse", 16, "700", INK)
    b += lines(590, 282, ["Insults, name-calling, slurs", "Mocking, shaming, swearing at someone", "Hate wording about who someone is", "Wishing someone ill: \"I hope you die\""], 14.5, INK, 21)
    b += t(590, 380, "\"You are trash.\"", 15, "700", AMBER) + t(590, 402, "\"Uninstall the game, useless.\"", 15, "700", AMBER) + t(590, 424, "\"I hope you die.\" (a wish, no plan)", 15, "700", AMBER)
    b += t(550, 490, "A message can be both: a threat that also insults gets High Risk and Toxic.", 15, "600", INK, "middle")
    save("08_hr_or_toxic", W, H, b, "High Risk or Toxic")


for f in (d1, d2, d3, d4, d5, d6, d7, d8):
    f()
print("wrote", sorted(x for x in os.listdir(OUT) if x.endswith(".svg")))
