"""The style sheets: the printed report, the pattern map and the touch sizes (audit items ux-F5, ux-F11, ux-F12 and the Review button at 320 px).

These checks read the style sheets as text, so they are quick and need no browser. What they guard is written next to each check. The real checks, with a real Chrome,
are web/tests/print_check.mjs (prints the results to PDF and looks at the paper) and web/tests/look_check.mjs (four screen sizes, light and dark).
PTB_WEB_ROOT points the checks at another copy of the web folder (for example the copy from before the change, where they must fail).
"""
import os
import re
from pathlib import Path

import pytest

WEB = Path(os.environ.get("PTB_WEB_ROOT") or Path(__file__).resolve().parents[1] / "web")
CSS = {p.name: p.read_text(encoding="utf-8") for p in sorted((WEB / "css").glob("*.css"))}


def block(src: str, head: str) -> str:
    """The text between the braces of the first rule that starts with `head` (nested braces are counted)."""
    i = src.find(head)
    assert i >= 0, f"{head!r} not found"
    j = src.index("{", i)
    depth, k = 0, j
    while k < len(src):
        depth += src[k] == "{"
        depth -= src[k] == "}"
        if depth == 0:
            break
        k += 1
    return src[j + 1:k]


def rules_of(text: str):
    """(selectors, body) of every rule that has no rule inside it; comments are left out."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return [(sel.strip(), body) for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", text)]


def names(text: str) -> set:
    return set(re.findall(r"(--[\w-]+)\s*:", text))


# ---------- the printed report ----------

def test_paper_puts_back_every_colour_that_the_dark_theme_changes():
    """Dark ink on white paper, whatever the theme on the screen: every colour that a dark rule changes is set again, with !important, in the print rules."""
    dark = set()
    for f in ("base.css", "patterns.css", "review.css"):
        dark |= names(block(CSS[f], ':root[data-theme="dark"]')) | names(block(CSS[f], ':root:not([data-theme="light"])'))
    assert len(dark) > 40
    paper = block(CSS["print.css"], "@media print")
    root = block(paper, ":root")
    missing = sorted(n for n in dark if not re.search(rf"{re.escape(n)}\s*:[^;]*!important", root))
    assert not missing, f"dark colours that print.css does not put back: {missing}"
    assert re.search(r"color-scheme:\s*light\s*!important", root)


def test_the_page_box_that_is_a_grid_by_its_style_attribute_is_a_block_on_paper():
    """results.js gives its box display: grid in a style attribute. A grid that is cut by a page break prints its second half over the first (ux-F5), so print.css wins with !important."""
    assert re.search(r"\.panel-body\s*>\s*div\s*\{\s*display:\s*block\s*!important", CSS["print.css"])


@pytest.mark.parametrize("cls", [".res-block", ".flags", ".flag-group", ".bp-card", ".answers", ".pmap", ".pt-list-wrap", ".pt-head", ".hint-card", ".notes", ".timeline"])
def test_a_box_that_can_run_over_a_page_is_a_block_on_paper(cls):
    paper = block(CSS["print.css"], "@media print")
    hit = [body for sel, body in rules_of(paper) if re.search(rf"(^|,)\s*{re.escape(cls)}\s*(,|$)", sel) and "display: block" in body]
    assert hit, f"{cls} is not a plain block in the print rules"


def test_two_boxes_side_by_side_on_paper_are_a_table_not_a_grid():
    paper = block(CSS["print.css"], "@media print")
    assert any(".flag-grid" in sel and "display: table" in body for sel, body in rules_of(paper))


def test_cards_are_not_split_and_the_pictures_fit_a_page():
    paper = block(CSS["print.css"], "@media print")
    avoid = " ".join(sel for sel, body in rules_of(paper) if "break-inside: avoid" in body)
    for cls in (".flag", ".hint-card", ".ans", ".dg-host"):
        assert re.search(rf"{re.escape(cls)}(?![\w-])", avoid), f"{cls} may be split by a page break"
    assert re.search(r"\.dg\s*\{[^}]*max-height:\s*\d+mm", paper), "a picture of a pattern has no height limit, so it can be taller than a page"


def test_no_control_prints():
    paper = block(CSS["print.css"], "@media print")
    hidden = " ".join(sel for sel, body in rules_of(paper) if "display: none" in body)
    for cls in (".btn", ".link-btn", ".lens", ".rv", ".rv-start", ".stepper", ".topbar", "#chat-root"):
        assert re.search(rf"{re.escape(cls)}(?![\w-])", hidden), f"{cls} is not hidden on paper"


# ---------- the pattern map ----------

def test_the_pattern_map_fades_the_bar_and_never_the_words():
    """ux-F11: opacity on the whole button made the labels 1/5 and 2/5 under 4.5 to 1. The bar background fades; the label sits on a solid chip."""
    pat = CSS["patterns.css"]
    for s in ("s1", "s2", "s3"):
        rule = re.search(rf"\.pmap-bar\.{s}\s*\{{([^}}]*)\}}", pat)
        assert rule and "opacity" not in rule.group(1), f".pmap-bar.{s} still fades the whole button"
    assert re.search(r"\.pmap-bar\s*>\s*span\s*\{[^}]*background:\s*var\(--surface\)", pat)
    assert not re.search(r"\.pmap-bar\s*\{[^}]*opacity", pat)


# ---------- the touch sizes and the width of the page ----------

def test_a_wide_grid_minimum_never_pushes_the_page_wider_than_the_screen():
    """The Review button ran 11 px past the edge at 320 px because a grid in "What is going on" wanted 260 px, and the box of the whole page grew with it.
    Inside a card a phone at 320 px has 216 px; so from 216 px up, a minimum must give way: minmax(min(NNNpx, 100%), 1fr). (A rule that is only for wide screens, min-width, is left alone.)"""
    bad = []
    for f, text in CSS.items():
        wide = []
        for m in re.finditer(r"@media[^{]*\(min-width[^{]*\{", text):               # the stretches of the file that are only for wide screens
            j = m.end() - 1
            depth, k = 0, j
            while k < len(text):
                depth += text[k] == "{"
                depth -= text[k] == "}"
                if depth == 0:
                    break
                k += 1
            wide.append((m.start(), k))
        for m in re.finditer(r"minmax\(\s*(\d+)px\s*,\s*1fr\s*\)", text):
            if int(m.group(1)) >= 216 and not any(a <= m.start() <= b for a, b in wide):
                bad.append(f"{f}: {m.group(0)}")
    assert not bad, bad


def test_the_one_column_of_a_step_is_never_wider_than_the_screen():
    assert re.search(r"\.panel-body\s*>\s*div\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\)", CSS["layout.css"])


def test_touch_screens_get_44_px_controls():
    """ux-F12: header icons, steps, small buttons, tabs, chips and links are at least 44 px on a phone and on any touch screen. A mouse on a wide screen keeps the small look."""
    touch = r"@media \(pointer: coarse\), \(max-width: 640px\)"
    for f in ("base.css", "layout.css", "components.css", "chat.css", "patterns.css", "review.css"):
        assert re.search(touch, CSS[f]), f"{f} has no touch rules"
    assert re.search(rf"{touch}\s*\{{[^@]*\.btn-sm\s*\{{\s*min-height:\s*44px", CSS["base.css"])
    assert re.search(r"\.top-actions \.btn[^{}]*\{[^}]*min-height:\s*44px", CSS["layout.css"])
    assert re.search(r"\.step-btn[^{}]*\{[^}]*min-height:\s*44px", CSS["layout.css"])
    assert re.search(r"\.link-btn\s*\{[^}]*min-height:\s*44px", CSS["components.css"])
    assert re.search(r"\.pmap-bar\s*\{[^}]*min-width:\s*max\(44px,\s*2\.375rem\)", CSS["patterns.css"])          # 44 px for a finger, and more when the text is bigger (wave 4, PG-04)


def test_the_timeline_bars_are_24_px_wide_and_44_px_high_on_a_touch_screen():
    comp = CSS["components.css"]
    assert re.search(r"\.tl-bars\s*\{[^}]*grid-template-columns:\s*repeat\(auto-fill,\s*minmax\(24px,\s*1fr\)\)", comp)
    assert re.search(r"\.tl-b\s*\{[^}]*height:\s*44px", comp)


# ---------- long names, big text and the paper (audit FRONT-08, FRONT-09, FRONT-10 and FRONT-13) ----------
# These read the style sheets as text. The real checks, with a real Chrome, are in web/tests/css_wave2_check.mjs (long names at five sizes, big text, the PDF of the report).

def strip_blocks(src: str, head: str) -> str:
    """The style sheet without the blocks that start with `head` (for example '@container'): what holds at the normal size."""
    out, i = [], 0
    while True:
        j = src.find(head, i)
        if j < 0:
            out.append(src[i:])
            return "".join(out)
        out.append(src[i:j])
        k = src.index("{", j)
        depth = 0
        while k < len(src):
            depth += src[k] == "{"
            depth -= src[k] == "}"
            if depth == 0:
                break
            k += 1
        i = k + 1


def decl(src: str, selector: str) -> str:
    """The declarations of every rule that has exactly `selector` in its list (rules inside @media and @container too), joined."""
    return " ".join(body for sel, body in rules_of(src) if selector in [s.strip() for s in sel.split(",")])


def net_of_fixes() -> set:
    """The classes of the grids whose one column is minmax(0, 1fr) by the rule in fixes.css."""
    text = re.sub(r"/\*.*?\*/", "", CSS["fixes.css"], flags=re.S)
    m = re.search(r":where\(([^)]*)\)\s*\{\s*grid-template-columns:\s*minmax\(0,\s*1fr\)\s*;?\s*\}", text, flags=re.S)
    assert m, "fixes.css has no rule that gives the grids a column that can shrink"
    return {s.strip() for s in m.group(1).split(",")}


def test_the_picture_box_of_a_pattern_has_a_column_that_can_shrink():
    """FRONT-08: the legend of the picture ('Who is who') made the box of the picture wider than the card at 320 px when a name was 26 letters or more, and the card cut it."""
    for sel in (".pt-diagram", ".dg-fig"):
        assert re.search(r"grid-template-columns:\s*minmax\(0,\s*1fr\)", decl(CSS["patterns.css"], sel)), f"{sel} can be wider than its card"


def test_a_long_name_wraps_in_the_legend_of_the_picture():
    pat = CSS["patterns.css"]
    assert re.search(r"min-width:\s*0", decl(pat, ".dg-legend li"))
    b = decl(pat, ".dg-legend b")
    assert re.search(r"overflow-wrap:\s*anywhere", b) and re.search(r"min-width:\s*0", b)


def test_the_name_and_the_date_of_a_message_are_two_parts_of_a_row_that_wraps():
    """FRONT-08: they are written with no space between them, so the date could never wrap and a last word of 14 letters or more pushed the card wider at 320 px."""
    who = decl(CSS["components.css"], ".ev .who")
    assert re.search(r"display:\s*flex", who) and re.search(r"flex-wrap:\s*wrap", who)
    assert "margin-left" not in decl(CSS["components.css"], ".ev .who span"), "the space between the name and the date is the gap of the row, not a margin that cannot wrap"


def test_the_line_under_the_title_of_a_flag_lets_a_long_name_wrap():
    comp = CSS["components.css"]
    assert re.search(r"min-width:\s*0", decl(comp, ".flag-meta > *"))
    assert re.search(r"overflow-wrap:\s*anywhere", decl(comp, ".flag-meta .dir"))


def test_every_grid_that_holds_text_from_a_chat_has_a_column_that_can_shrink():
    """A grid with one column and no template has an auto column, as wide as the widest word inside it. The card (overflow hidden) cuts what sticks out. The net is in fixes.css (:where, no weight: a grid that has
    its own columns keeps them). Every grid of the style sheets without its own columns is in the net, or is a box of a fixed size, or is on the list below with the reason it needs nothing."""
    net = net_of_fixes()
    need = {".field", ".res-block", ".flag-head", ".flag-text", ".flag-gauges", ".hint-card", ".ans", ".bp-card", ".pt-head", ".pt-diagram", ".dg-fig", ".pt-box", ".pt-list", ".cat", ".cat-body",
            ".choice-body", ".ev-list", ".panel-head", ".lens", ".lm-card", ".meter", ".conf", ".dg-types", ".rvq-quotes"}
    assert need <= net, f"not in the net: {sorted(need - net)}"
    allowed = {  # the reason is next to each one
        ".chat-log", ".chat-ul", ".chat-apply", ".chat-compose",                      # the chat: a bubble has min-width 0 and breaks any word (chat.css)
        ".dropzone", ".stage-list", ".dist-item", ".drawer-body ul.bul", ".scale-list", ".live-banner",   # fixed words, or a width of their own (min(560px, 100%))
        ".brand-name", ".steps", ".lm-seg", ".pmap-bar", ".rv-key", ".rvq", ".rva-tiles", ".rva-seg",   # the header, small centred boxes, bars, the review queue (own rows and min-width 0)
        ".rv-v input:checked + .rv-vb .rv-tick",
    }
    loose = []
    for f, text in CSS.items():
        if f in ("fixes.css", "ocr.css"):
            continue
        for sel, body in rules_of(text):
            if sel.startswith("@") or not re.search(r"display:\s*(inline-)?grid", body) or re.search(r"grid-template-columns|grid-auto-flow", body):
                continue
            if re.search(r"(^|[;\s])width:\s*\d+px", body):                      # a box of a fixed size (an icon, a dot): it has no column that grows
                continue
            for s in (x.strip() for x in sel.split(",")):
                if s not in net and s not in allowed:
                    loose.append(f"{f}: {s}")
    assert not loose, f"grids with an auto column that are not in the net: {loose}"


def test_the_boxes_the_page_makes_a_grid_by_style_attribute_have_one_column_that_can_shrink():
    """steps.js and results.js give some boxes display: grid in a style attribute (the summary of a chat, the estimate). Their column is minmax(0, 1fr) too (the who-pills of a chat with a long name made it 307 px in a 246 px box)."""
    assert re.search(r':where\([^)]*\.panel-body[^)]*\)\s*:where\(\[style\*="display: grid"\]\)\s*\{\s*grid-template-columns:\s*minmax\(0,\s*1fr\)', CSS["fixes.css"])


def test_long_words_break_where_they_must_and_controls_keep_their_words():
    """break-word on the page does not change how wide a box wants to be (numbers in a row keep their size); anywhere is only on the text that can hold a name. The first try, anywhere on the page, made the
    number of messages in the estimate break in two ('4' and '0')."""
    fx = re.sub(r"/\*.*?\*/", "", CSS["fixes.css"], flags=re.S)
    assert re.search(r"body\s*\{\s*overflow-wrap:\s*break-word", fx)
    anywhere = next(sel for sel, body in rules_of(fx) if re.search(r"overflow-wrap:\s*anywhere", body) and "p," in sel)
    for s in (".ev .who", ".flag-meta", ".stat .v", ".who-pill", "li", "p"):
        assert s in [x.strip() for x in anywhere.split(",")], f"{s} can hold a name and may not break"
    normal = next(sel for sel, body in rules_of(fx) if re.search(r"overflow-wrap:\s*normal", body) and "button" in sel)
    for s in ("button", ".btn", ".chip", "input"):
        assert s in [x.strip() for x in normal.split(",")], f"{s} must keep its words whole"
    assert re.search(r"overflow-wrap:\s*normal", decl(CSS["meter.css"], ".lm-label")), "the meter labels break a word only when the text is big (container query in meter.css)"


def test_the_volume_row_gives_way_when_the_text_is_big():
    """FRONT-10: at 200 percent text on a 375 px phone the number box (7.5 rem = 240 px) and the two buttons were 43 px wider than the panel, and the quick picks under it with them."""
    comp = CSS["components.css"]
    row = decl(comp, ".num-row")
    assert re.search(r"flex-wrap:\s*wrap", row)
    num = decl(comp, ".num-in")
    assert re.search(r"min-width:\s*0", num) and re.search(r"max-width:\s*7\.5rem", num) and re.search(r"flex:\s*1 1 4rem", num)
    assert re.search(r"\.field", " ".join(net_of_fixes())), "the field that holds the row can be widened by it"


def test_the_meter_labels_sit_two_by_two_when_there_is_no_room_for_four_columns():
    """FRONT-10: at 200 percent text 'Balanced' ran into 'Sensitive' and the last label was pushed out of the box; at 320 px the meter on the results page had the same. The room is counted in rem (container query), so
    bigger text gets there first and the normal size at 320 px keeps its four columns."""
    m = CSS["meter.css"]
    assert re.search(r"\.lm-hit\s*\{[^}]*container-type:\s*inline-size", m)
    assert re.search(r"@container\s*\(max-width:\s*15\.25rem\)\s*\{[^@]*?\.lm-labels\s*\{[^}]*repeat\(2", m, flags=re.S)
    assert re.search(r"\.lm-more\s*\{[^}]*container-type:\s*inline-size", m)
    assert re.search(r"@container\s*\(max-width:\s*13rem\)\s*\{[^@]*?\.lm-segs\s*\{[^}]*repeat\(2", m, flags=re.S)
    base = strip_blocks(m, "@container")
    assert not re.search(r"\.lm-labels\s*\{[^}]*repeat\(2", base), "two columns at the normal size"


def test_the_names_under_the_strength_bar_are_left_out_when_there_is_no_room():
    comp = CSS["components.css"]
    assert re.search(r"\.meter\s*\{[^}]*container-type:\s*inline-size", comp)
    assert re.search(r"@container\s*\(max-width:\s*11\.5rem\)\s*\{\s*\.meter-names\s*\{\s*display:\s*none", comp)


def test_the_title_of_a_card_may_break_a_word_only_when_the_text_is_big():
    """FRONT-10: 'Concealment and Accountability' pushed the tick out of its card at 200 percent. At the normal size nothing may break (a first try, anywhere on the title, made 'Private conversation' break
    its last letter at 1280 px), so the rule is in a container query in rem that no row reaches at the normal size (the narrowest row of a card is 10.4 rem)."""
    for css, row, name in (("components.css", ".choice-top", ".choice-title"), ("focus.css", ".cat-top", ".cat-name")):
        src = CSS[css]
        assert re.search(rf"{re.escape(row)}\s*\{{[^}}]*container-type:\s*inline-size", src)
        assert re.search(rf"@container\s*\(max-width:\s*10\.3rem\)\s*\{{\s*{re.escape(name)}\s*\{{[^}}]*overflow-wrap:\s*anywhere", src)
        assert "anywhere" not in decl(strip_blocks(src, "@container"), name), f"{name} breaks words at the normal size"


def test_the_five_strength_boxes_sit_in_a_list_when_the_text_is_big():
    """At 150 percent text on a tablet or a laptop 'Moderate' was wider than its fifth of the row and was cut. Under 40 rem (a laptop and a tablet at the normal size have 43 rem) they sit in a list, as on a phone."""
    comp = CSS["components.css"]
    assert re.search(r"\.res-block:has\(> \.dist\)\s*\{[^}]*container-type:\s*inline-size", comp)
    assert re.search(r"@container\s*\(max-width:\s*40rem\)\s*\{[^@]*?\.dist\s*\{[^}]*grid-template-columns:\s*1fr", comp, flags=re.S)


def test_the_labels_of_the_setup_panel_break_a_word_when_the_text_is_big():
    """'SENSITIVITY' at 200 percent text is wider than the 256 px of the panel at 1280 px."""
    lay = CSS["layout.css"]
    for sel in (".setup-row .k", ".setup-row .v"):
        assert re.search(r"overflow-wrap:\s*anywhere", decl(lay, sel)), sel


def test_the_review_buttons_may_break_a_line_only_when_the_text_is_big():
    """'Save my view' never breaks a word at the normal size (an earlier audit fix), but at 320 px and 200 percent text it was 5 px wider than its card. The row is 14 rem or more at the normal size."""
    assert re.search(r"\.rv-actions\s*\{[^}]*container-type:\s*inline-size", CSS["review.css"])
    fx = CSS["fixes.css"]
    assert re.search(r"@container\s*\(max-width:\s*12rem\)\s*\{\s*\.rv-actions \.btn\s*\{\s*white-space:\s*normal", fx)
    assert "white-space: nowrap" in decl(strip_blocks(fx, "@container"), ".rv-actions .btn"), "at the normal size the words stay on one line"


def test_an_icon_button_is_never_squeezed_under_44_px():
    """FRONT-10 and the touch size: the Close button of the help drawer was 41.6 px wide at 200 percent text on a 375 px phone, because a long title next to it took the room and the button could shrink."""
    assert re.search(r"flex:\s*none", decl(CSS["base.css"], ".btn-icon"))
    assert re.search(r"width:\s*44px", decl(CSS["base.css"], ".btn-icon"))


def test_the_chip_column_of_the_step_types_gives_way_when_the_text_is_big():
    pat = CSS["patterns.css"]
    assert re.search(r"\.dg-types\s*\{[^}]*container-type:\s*inline-size", pat)
    assert re.search(r"@container\s*\(max-width:\s*12rem\)\s*\{\s*\.dg-types li\s*\{\s*grid-template-columns:\s*minmax\(0,\s*1fr\)", pat)


def test_the_picture_on_paper_is_as_tall_as_a_page_allows_and_its_words_are_big_enough():
    """FRONT-13: the pictures were scaled to a height of 175 mm, so the words in a picture of 5 steps printed at 6.8 pt and in one of 6 steps at 5.8 pt. 100vh is the height of the page inside its margins (Chrome), so one
    rule is right for A4 and for Letter. The words are 12.5 px or more: 12.5 px at 75 percent is 7.0 pt, and a picture of up to 6 steps is not scaled below that."""
    paper = block(CSS["print.css"], "@media print")
    dg = next(body for sel, body in rules_of(paper) if sel == ".dg")
    assert re.search(r"max-height:\s*max\(120mm,\s*min\(215mm,\s*calc\(100vh\s*-\s*76mm\)\)\)", dg), "up to 5 steps the picture is 76 mm shorter than the page: head, legends and picture fit one page"
    assert re.search(r"max-height:\s*175mm", dg), "a browser that does not know min() keeps a height limit"
    six = next(body for sel, body in rules_of(paper) if ":nth-child(6)" in sel and sel.endswith(".dg"))
    assert re.search(r"calc\(100vh\s*-\s*60mm\)", six), "a picture of 6 steps is as tall as the page allows after its head and its legends (wave 3: 12 mm shorter than before, so that the head, the legends and the picture fit one page)"
    sel = next(sel for sel, body in rules_of(paper) if ".dg-quote" in sel and "font-size" in body)
    words = next(body for sel2, body in rules_of(paper) if sel2 == sel)
    for cls in (".dg-quote", ".dg-n", ".dg-role", ".dg-num-t", "dg-chip-t"):
        assert cls in sel, f"{cls} is under 7 pt on paper"
    px = float(re.search(r"font-size:\s*([\d.]+)px", words).group(1))
    assert px * 0.75 * 0.75 >= 7.0 - 0.01, "the words of a picture scaled to 75 percent are under 7 pt"
    assert re.search(r"\.meter-names\s*\{\s*font-size:\s*\.75rem", paper), "the five names under a strength bar printed at 6.96 pt"


def test_the_title_of_a_pattern_stays_with_its_picture_on_paper():
    """Up to 4 steps. From 5 steps the head and the picture are about a page together, so the title is allowed to be on the page before (wave 3, P-02: before, from 6 steps) and the rule says so."""
    paper = block(CSS["print.css"], "@media print")
    assert any(sel == ".pt-head" and "break-after: avoid" in body for sel, body in rules_of(paper))
    assert any(":nth-child(5)" in sel and sel.endswith(".pt-head") and "break-after: auto" in body for sel, body in rules_of(paper))
    assert any(sel == ".pt-diagram > .sub-h" and "display: none" in body for sel, body in rules_of(paper)), "the head, the legends and the picture have to fit one page"


def test_a_pattern_of_7_steps_or_more_has_no_picture_on_paper_and_says_so():
    """A picture of 7 steps prints at 6 pt and one of 12 steps at 3.6 pt. The steps are in the list of messages under it. :has() counts the steps (the list in words has one item for each); a browser that does
    not know :has() drops these rules and prints the picture, small, as before."""
    paper = block(CSS["print.css"], "@media print")
    hide = [body for sel, body in rules_of(paper) if ":nth-child(7)" in sel and ".dg-host" in sel]
    assert hide and "display: none" in hide[0]
    note = [body for sel, body in rules_of(paper) if ":nth-child(7)" in sel and "::before" in sel]
    assert note and "Too many steps for a picture on paper" in note[0]


def test_no_print_hides_a_span_inside_a_card_and_inside_a_sentence():
    """FRONT-09: the sentences that talk about a control that is not on paper (move the meter, pick one to filter) are spans with the class no-print. display: none !important is on the class itself, so it works in
    an answer card, in the subtitle of the timeline and everywhere else."""
    paper = block(CSS["print.css"], "@media print")
    hide = next(sel for sel, body in rules_of(paper) if re.search(r"display:\s*none\s*!important", body) and ".no-print" in sel)
    assert ".no-print" in [s.strip() for s in hide.split(",")]
    for sel, body in rules_of(paper):
        if ".no-print" in sel and "display" in body and "none" not in body:
            raise AssertionError(f"a print rule shows something with no-print again: {sel}")
