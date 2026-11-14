"""The style sheets and diagram.js, third audit (wave 3, page_css): P-01 to P-05 and P-11.

These checks read the files as text, so they are quick and need no browser. What they guard is written next to each check. The real checks, with a real Chrome, are in web/tests/wave3_css_checks.mjs
(the PDF of the report, the strip at 320 px, big text, the browser's own font-size setting); the old ones are print_check.mjs, look_check.mjs and css_wave2_check.mjs.
PTB_WEB_ROOT points the checks at another copy of the web folder (for example the copy from before the change, where they must fail).
"""
import os
import re
from pathlib import Path

import pytest

from test_audit_css import CSS, WEB, block, decl, rules_of

DIAGRAM = (WEB / "js" / "diagram.js").read_text(encoding="utf-8")


def paper() -> str:
    return block(CSS["print.css"], "@media print")


def nocomments(text: str) -> str:
    """The text without /* ... */ and without // ... comments (the scripts of the page have no web address in a string where this is used)."""
    return re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", "", text, flags=re.S))


# ---------- P-11: "New" and "Changed" are not printed ----------

def test_the_new_and_changed_tags_are_not_printed():
    """A tag says "New" or "Changed" since the quick results. Paper has no "before", so the word means nothing there (P-11). .new-tag is also the class of "Changed"."""
    hide = [sel for sel, body in rules_of(paper()) if re.search(r"display:\s*none\s*!important", body)]
    assert any(".new-tag" in [s.strip() for s in sel.split(",")] for sel in hide)
    keep = [sel for sel, body in rules_of(paper()) if "print-color-adjust" in body]
    assert not any(".new-tag" in sel for sel in keep), "a tag that is not printed does not need its colours kept"


# ---------- P-01: the pictures are drawn again for paper, in one column ----------

def test_a_picture_is_drawn_again_for_paper_before_printing_and_for_the_screen_after():
    """P-01: a picture with a column for every person is as tall as 5 or 6 steps allow, so on paper it was scaled down until its words printed at 5.8 to 7.1 pt for 3 to 5 people. Before printing every picture is
    drawn again in one column (the layout of a phone), and the screen drawing comes back afterwards."""
    assert re.search(r"addEventListener\('beforeprint',\s*\(\)\s*=>\s*forPaper\(true\)\)", DIAGRAM)
    assert re.search(r"addEventListener\('afterprint',\s*\(\)\s*=>\s*forPaper\(false\)\)", DIAGRAM)
    assert re.search(r"export const PAPER_W = \d+", DIAGRAM)
    assert re.search(r"drawDiagram\(spec,\s*PAPER_W,\s*\{\s*tall:\s*true\s*\}\)", DIAGRAM), "the picture for paper is the one-column drawing at a width of its own"
    assert re.search(r"wide\s*=\s*!opts\.tall\s*&&\s*W\s*>=\s*520\s*&&\s*k\s*>\s*1", DIAGRAM), "a tall drawing never has a column for every person"
    assert "dg-paper" in DIAGRAM


def test_the_list_of_pictures_does_not_lose_a_picture_that_is_not_on_the_page_yet():
    """The first try forgot every picture of the page but the last one: when more than 48 were known it dropped those whose box was not in the document yet, and a picture is made before its card is put on
    the page. A picture that is gone is found by the weak reference (WeakRef), never by isConnected at the time it is made."""
    mount = DIAGRAM[DIAGRAM.index("export function mountDiagram"):DIAGRAM.index("const forPaper")]
    assert "isConnected" not in nocomments(mount)
    assert "WeakRef" in DIAGRAM and re.search(r"held\s*=\s*new WeakMap", DIAGRAM), "the draw function lives as long as its box"


def test_the_picture_that_is_not_printed_stays_as_it_is():
    """The picture "How this pattern works" is not printed (patterns.css hides .pt-how in print), so it is not drawn again."""
    assert re.search(r"if\s*\(spec\.generic\s*\|\|\s*on\s*===\s*paper\)\s*return", DIAGRAM)


def test_a_pattern_of_7_steps_or_more_still_has_no_picture_on_paper():
    """The picture of 7 steps is 7.1 to 7.3 pt in the best case and under 7 pt as soon as a step needs a second line, so it is still left out (css_wave2_check.mjs checks the PDF)."""
    hide = [body for sel, body in rules_of(paper()) if ":nth-child(7)" in sel and ".dg-host" in sel]
    assert hide and "display: none" in hide[0]


# ---------- P-02: no page that holds only a tail or only a head ----------

def test_the_head_of_a_pattern_of_5_steps_or_more_may_sit_apart_from_its_picture():
    """P-02: a card head kept with a big picture needs a page of its own, so a short tail of the card before (two messages) was alone on a page with 84 percent empty. From 5 steps the head may sit at the
    bottom of that page and the picture goes on the next one (it could already for 6 steps)."""
    p = paper()
    assert any(":nth-child(5)" in sel and sel.endswith(".pt-head") and "break-after: auto" in body for sel, body in rules_of(p))
    assert not any(":nth-child(6)" in sel and sel.endswith(".pt-head") for sel, body in rules_of(p)), "one rule for 5 steps or more"
    assert any(sel == ".pt-head" and "break-after: avoid" in body for sel, body in rules_of(p)), "up to 4 steps the title stays with its picture"


def test_the_head_the_legends_and_a_picture_of_6_steps_fit_one_page():
    """P-02: the head (100 px), the legends (43 to 68 px) and the picture of 6 steps (100vh minus 48 mm: 798 px on Letter) were 5 to 10 px more than a page, so a head that began a page stood alone on it. The
    picture is 12 mm shorter now. In one column the words still print at 7.8 pt or more (Letter), 8.4 pt (A4)."""
    six = next(body for sel, body in rules_of(paper()) if ":nth-child(6)" in sel and sel.endswith(".dg"))
    assert re.search(r"calc\(100vh\s*-\s*60mm\)", six)
    dg = next(body for sel, body in rules_of(paper()) if sel == ".dg")
    assert re.search(r"calc\(100vh\s*-\s*76mm\)", dg), "up to 5 steps the picture is as tall as before"


# ---------- P-03: the warm and distant strip follows the room it has ----------

def test_the_strip_is_a_container_and_its_marks_follow_the_room():
    """P-03: at 320 px and 200 percent text the columns of the steps were 6 px wide for marks of 24 px. The strip is a container; a mark is 1.5 rem and gets smaller only when its column is narrower; the
    row height follows the text (rem), so a bigger text is not cut."""
    pat = CSS["patterns.css"]
    assert re.search(r"container-type:\s*inline-size", decl(pat, ".swing"))
    grid = decl(pat, ".swing-grid")
    assert re.search(r"grid-template-columns:\s*var\(--lab\)\s*repeat\(var\(--n\),\s*minmax\(0,\s*1fr\)\)", grid)
    assert re.search(r"grid-template-rows:\s*repeat\(3,\s*2rem\)", grid), "rows follow the text size and nothing else (the line is an svg with a ratio of its own: as content it made a strip of 4 steps 44 px per row)"
    assert "--col" in grid and re.search(r"100cqw", grid)
    supports = block(pat, "@supports (width: 1cqw)")
    assert re.search(r"width:\s*clamp\(14px,\s*calc\(var\(--col\)\s*-\s*2px\),\s*1\.5rem\)", supports)
    assert re.search(r"font-size:\s*min\(\.75rem,\s*calc\(var\(--col\)\s*\*\s*\.55\)\)", supports), "the number in a small mark gets smaller with it"


def test_the_bands_of_the_strip_are_drawn_by_a_pseudo_element_so_that_the_names_can_sit_above():
    pat = CSS["patterns.css"]
    before = decl(pat, ".swing-grid::before")
    assert "linear-gradient" in before and re.search(r"grid-row:\s*1\s*/\s*4", before) and re.search(r"grid-column:\s*1\s*/\s*-1", before)
    assert "linear-gradient" not in decl(pat, ".swing-grid"), "a gradient on the grid itself would run behind the names when they are above"


def test_under_15_rem_the_three_names_are_above_the_strip_and_the_steps_share_the_width():
    pat = CSS["patterns.css"]
    narrow = block(pat, "@container (max-width: 15rem)")
    assert re.search(r"\.swing-grid\s*\{\s*--lab:\s*0px", narrow)
    assert re.search(r"\.swing-lab\s*\{[^}]*grid-column:\s*1\s*/\s*-1", narrow)
    rows = [re.search(rf"\.swing-lab\.{r}\s*\{{\s*grid-row:\s*(-\d+)", narrow) for r in ("r0", "r1", "r2")]
    assert all(rows), "each name has its own row above the first row of the strip"
    assert [int(m.group(1)) for m in rows] == [-7, -6, -5], "Warm, In between, Distant, in the order of the rows of the strip, ending right above its first row"


def test_the_marks_of_the_strip_are_not_a_grid_of_a_fixed_size_any_more():
    """A grid without its own columns that is not in the net would have an auto column (test_audit_css.py); the mark is a flex box that centres its number."""
    pat = CSS["patterns.css"]
    dot = decl(pat, ".swing-dot")
    assert re.search(r"display:\s*flex", dot) and "display: grid" not in dot
    assert re.search(r"aspect-ratio:\s*1", dot)


# ---------- P-04: the bars of Review and teaching grow with the text ----------

def test_the_review_bars_are_at_least_26_px_high_and_grow_with_the_number_in_them():
    """P-04: the bar was 26 px high with overflow hidden, and the number in it is text: at 200 percent it is 36 px, so only its upper half showed."""
    bar = decl(CSS["review.css"], ".rva-bar")
    assert re.search(r"min-height:\s*26px", bar)
    assert not re.search(r"(^|[;\s])height:", bar)


# ---------- P-05: all text follows the font-size setting of the browser ----------

def test_the_text_of_the_page_is_in_rem_so_the_font_size_setting_of_the_browser_reaches_all_of_it():
    """P-05: body had font: 16px, so a browser set to 32 px made the hints, the buttons and the footer 28 px (they are in rem) and left the paragraphs at 16 px. Nothing outside the pictures is set in px:
    the pictures (.dg ...) are drawn by diagram.js at sizes it measured in px, and the print sheet sets the size of the paper."""
    body = decl(CSS["base.css"], "body")
    assert re.search(r"font:\s*400\s+1rem/1\.55", body) and not re.search(r"font(-size)?:[^;]*\d+px", body)
    loose = []
    for f, text in CSS.items():
        for sel, b in rules_of(text):
            if sel.startswith("@") or not re.search(r"font-size:\s*[\d.]+px|font:[^;]*\s[\d.]+px", b):
                continue
            names = [x.strip() for x in sel.split(",")]
            if all(x.startswith(".dg") for x in names):                       # the words inside a picture (an SVG drawn at sizes that diagram.js measured in px)
                continue
            if f == "print.css" and names == ["html"]:                        # the size of the page on paper
                continue
            loose.append(f"{f}: {sel}")
    assert not loose, loose


# ---------- big text, found by P-05 (the text is now really 200 percent) ----------

def test_the_estimate_of_the_volume_step_goes_under_its_number_when_there_is_no_room():
    """Before P-05 the words next to the number were 16 px at "200 percent". Really 200 percent, at 320 px they ran 6 px past the screen. They wrap under the number (flex-wrap), and the basis is small
    enough (6 rem) that at the normal size on a phone they stay beside it as before."""
    comp = CSS["components.css"]
    assert re.search(r"flex-wrap:\s*wrap", decl(comp, ".estimate"))
    txt = decl(comp, ".estimate .txt")
    assert re.search(r"flex:\s*1 1 6rem", txt) and re.search(r"min-width:\s*0", txt)


def test_the_rows_of_the_review_step_stack_under_11_rem_so_the_edit_button_is_not_cut():
    comp = CSS["components.css"]
    assert re.search(r"container-type:\s*inline-size", decl(comp, ".review-list"))
    stack = block(comp, "@container (max-width: 11rem)")
    assert re.search(r"\.review-row\s*\{\s*grid-template-columns:\s*36px minmax\(0,\s*1fr\)", stack)
    assert re.search(r"\.review-row \.link-btn\s*\{[^}]*grid-row:\s*3", stack)
    after_media = comp.index("@container (max-width: 11rem)") > comp.index("@media (max-width: 640px) { .review-row")
    assert after_media, "the rule must come after the phone rule, which places the same boxes"
