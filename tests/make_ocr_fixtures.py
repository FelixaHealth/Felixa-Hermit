"""Records the boxes of text that Apple's Vision finds on SYNTHETIC chat screenshots (drawn with PIL in tests/shots.py: no real chat, no real person) into tests/ocr_fixtures/*.json, so that the layout tests run
on real reader output without needing the reader. Run it by hand on a Mac when the drawing code or the reader changes:

    python tests/make_ocr_fixtures.py              # every fixture
    python tests/make_ocr_fixtures.py phones       # only the phone-like ones (phone_*.json: see tests/phone_shots.py)
    python tests/make_ocr_fixtures.py audit2       # only the pictures of the second round of the audit (a2_*.json: see tests/audit2_shots.py)
    python tests/make_ocr_fixtures.py audit3       # only the pictures of the third round (a3_*.json: see tests/audit3_shots.py)
    PTB_OLD_COPY=/path/to/copy-from-before-wave-3 python tests/make_ocr_fixtures.py audit4   # only the pictures of the fourth round (a4_*.json: see tests/audit4_shots.py); with the folder of an older copy of
                                                   # the app, what that copy's layout made of the same boxes is recorded too (`old`), so that a test can say "at least as good as before wave 3"

Each file is {"pages": [{page, width, height, lines: [{text, confidence, x, y, w, h}]}], "truth": [{side, who, text, time}]}: what the reader found, and what a perfect reader would find."""
from __future__ import annotations
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "server"))
import shots
from shots import M


def record(name: str, pictures: list[tuple], reader, expected: list | None = None) -> None:
    """`expected` is the truth when pictures overlap (the messages once each); else the truth of the pictures."""
    pages = []; truth = []
    for img, t in pictures:
        got = reader.read(shots.to_png(img), 60)
        for p in got: pages.append({"page": len(pages) + 1, "width": p["width"], "height": p["height"], "lines": [{**l, "confidence": round(l["confidence"], 3), "x": round(l["x"], 5), "y": round(l["y"], 5), "w": round(l["w"], 5), "h": round(l["h"], 5)} for l in p["lines"]]})
        truth += t
    if expected is not None: truth = expected
    (HERE / "ocr_fixtures").mkdir(exist_ok=True)
    (HERE / "ocr_fixtures" / f"{name}.json").write_text(json.dumps({"pages": pages, "truth": truth}, ensure_ascii=False, indent=None, separators=(",", ":")), encoding="utf-8")
    print(f"{name}: {len(pages)} page(s), {sum(len(p['lines']) for p in pages)} lines, {len(truth)} messages")


def main() -> None:
    from ptb_app import ocr
    ocr.prepare(); reader = ocr.reader
    en = lambda: [M(s, t) for s, t in shots.EN]
    m = en(); m[0].date = "Today 5:58 PM"; m[-1].status = "Delivered"
    record("imessage", [shots.render("imessage", m)], reader)
    m = en(); m[0].date = "Today 5:58 PM"; m[-1].status = "Delivered"
    record("imessage_keyboard", [shots.render("imessage", m, keyboard=True)], reader)
    m = en(); m[0].date = "Yesterday 9:12 PM"; m[5].date = "Today 8:03 AM"; m[-1].status = "Read 8:10 AM"
    record("imessage_dark", [shots.render("imessage", m, dark=True)], reader)
    m = en()
    for i, x in enumerate(m): x.time = f"10:{40 + i:02d}"
    m[0].date = "12 March 2024"
    record("whatsapp", [shots.render("whatsapp", m)], reader)
    m = en()
    for i, x in enumerate(m): x.time = f"21:{10 + i:02d}"
    m[0].date = "Yesterday"
    record("whatsapp_dark", [shots.render("whatsapp", m, dark=True)], reader)
    m = [M(s, t) for s, t in shots.PL]
    for i, x in enumerate(m): x.time = f"18:{20 + i:02d}"
    m[0].date = "12 marca 2024"
    record("polish", [shots.render("whatsapp", m)], reader)
    m = [M(s, t) for s, t in shots.ES]
    for i, x in enumerate(m): x.time = f"09:{30 + i:02d}"
    record("spanish", [shots.render("whatsapp", m)], reader)
    names = {0: "Marek", 2: "Anna", 3: "Anna", 5: "Anna", 7: "Marek"}
    m = [M(s, t) for s, t in shots.EN[:8]]
    for i, x in enumerate(m):
        x.time = f"10:{40 + i:02d}"; x.who = names.get(i, "Marek") if x.side == "left" else None
    m[0].date = "Today"
    record("group", [shots.render("group", m)], reader)
    m = en()
    for i, x in enumerate(m): x.who = "Anna Kowalska" if x.side == "left" else "Marek Nowak"; x.time = f"10:{40 + i:02d} AM"
    m[0].date = "Monday, March 11th"
    record("slack", [shots.render("slack", m)], reader)
    long = [M(s, t) for s, t in shots.LONG]
    long[0].date = "Tue, Feb 20 at 6:51 PM"
    record("scrolled", shots.scrolled("imessage", long, overlap=2), reader, [dict(side=x.side, who=None, text=x.text, time=None) for x in long])
    long = [M(s, t, time=f"10:{i:02d}") for i, (s, t) in enumerate(shots.LONG)]
    pics = shots.scrolled("whatsapp", long, overlap=2)
    record("scrolled_pdf", pics, reader, [dict(side=x.side, who=None, text=x.text, time=x.time) for x in long])
    other_fonts(reader)
    more_shapes(reader)


def other_fonts(reader) -> None:
    """The same kind of chats in other fonts: how wide a line is decides where a title ends and a message begins, and where a bubble ends."""
    saved = shots.FONTS[:]
    try:
        shots.FONTS[:] = ["/System/Library/Fonts/Supplemental/Arial.ttf"]; shots._cache.clear()
        m = [M(s, t, time=f"10:{40 + i:02d}") for i, (s, t) in enumerate(shots.ES)]
        record("spanish_arial", [shots.render("whatsapp", m)], reader)                                      # the first message is a wide line of 32 characters under the header
        shots.FONTS[:] = ["/System/Library/Fonts/Helvetica.ttc"]; shots._cache.clear()
        m = [M(s, t, time=f"10:{40 + i:02d}") for i, (s, t) in enumerate(shots.EN)]
        record("whatsapp_dark_helvetica", [shots.render("whatsapp", m, dark=True)], reader)                  # a time inside the bubble gives the right edge of a short message on the right
    finally: shots.FONTS[:] = saved; shots._cache.clear()


def more_shapes(reader) -> None:
    """Shapes that a randomized sweep over sizes, fonts and chrome found to be hard: a wrapped line that ends in one short word, a screenshot with no status bar (the header is a name and "online"), a person who writes once
    in a group, and a small group chat where the names are all different."""
    saved = shots.FONTS[:]
    try:
        shots.FONTS[:] = ["/System/Library/Fonts/Helvetica.ttc"]; shots._cache.clear()
        m = [M(s, t, time=f"10:{(i * 3) % 60:02d}") for i, (s, t) in enumerate(shots.LONG[:10])]
        record("wrapped_end", [shots.render("whatsapp", m, width=1242, height=2688, text_pt=19, status_bar=False, header=None, input_bar=False)], reader)       # "I do not remember which one it" / "was."
    finally: shots.FONTS[:] = saved; shots._cache.clear()
    m = [M(s, t, time=f"10:{40 + i:02d}") for i, (s, t) in enumerate(shots.EN)]
    record("whatsapp_cropped", [shots.render("whatsapp", m, status_bar=False, header="Marek", input_bar=True)], reader)
    names = {0: "Marek", 2: "Anna", 3: "Marek", 5: "Marek", 7: "Marek"}
    m = [M(s, t, time=f"10:{40 + i:02d}") for i, (s, t) in enumerate(shots.EN[:8])]
    for i, x in enumerate(m): x.who = names.get(i, "Marek") if x.side == "left" else None
    record("group_once", [shots.render("group", m)], reader)
    m = [M(s, t, time=f"09:{30 + i:02d}") for i, (s, t) in enumerate(shots.ES)]
    m[0].who = "Anna"; m[2].who = "Marek"
    record("group_small", [shots.render("group", m)], reader)


def phone_shapes(reader) -> None:
    """Screenshots that look like real phones (tests/phone_shots.py): a status bar, a header with a back arrow, an unread count, an avatar, the name and a small line under it, call icons, then the bubbles, an input
    box with a plus, a home bar. The first message is a short one ("Ok") right under the header, and the first bubble of a group chat has the name of its sender above it. Sizes: 1080 x 2400, 1170 x 2532, 750 x 1334, a
    long scrolled screenshot of 750 x 5200, dark mode, and screenshots of one chat in the order of the chat."""
    import phone_shots as PS
    from phone_shots import phone, chat, group_chat, MID, MID_LEFT, SHORT_START

    def one(name, kind, size, items, **kw):
        times = kw.pop("times", kind not in ("imessage", "sms_android"))
        record(name, [phone(kind, chat(items, times=times), size=size, **kw)], reader)
    one("phone_android_whatsapp", "whatsapp_android", "android", MID, sub="online", gap=4)
    one("phone_android_sms", "sms_android", "android", MID_LEFT, gap=4)
    one("phone_android_dark", "whatsapp_android", "android", MID, sub="online", dark=True)
    one("phone_iphone_whatsapp", "whatsapp_ios", "iphone", MID, count="3", gap=4)
    one("phone_iphone_whatsapp_sub", "whatsapp_ios", "iphone", MID_LEFT, count="12", sub="last seen today at 10:12", gap=4)
    one("phone_iphone_imessage", "imessage", "iphone", MID, count="12", gap=4)
    one("phone_iphone_imessage_dark", "imessage", "iphone", MID_LEFT, count="3", dark=True)
    one("phone_se_imessage", "imessage", "se", MID, gap=4)
    one("phone_telegram", "telegram", "iphone", MID, sub="last seen recently", gap=4)
    one("phone_scrolled_whatsapp", "whatsapp_ios", "long", SHORT_START, input_bar=False, count="3")
    one("phone_scrolled_imessage", "imessage", "long", SHORT_START, input_bar=False, count="3")
    for kind, size, name in (("whatsapp_android", "android", "phone_group_android"), ("whatsapp_ios", "iphone", "phone_group_iphone")):
        record(name, [phone(kind, group_chat(), size=size, group=True, count="2", gap=4)], reader)
    pics = PS.scrolled("imessage", SHORT_START, size="se", overlap=2, times=False, count="3")
    record("phone_three_pictures", pics, reader, [dict(side=s, who=None, text=t, time=None) for s, t in SHORT_START])


def audit2_shapes(reader) -> None:
    """The pictures of the second round of the audit (tests/audit2_shots.py, tests/test_audit2_pictures.py): group chats with the names inside and outside the bubbles, avatars with a letter in them, a long scrolled chat, photos of
    a screen turned a few degrees, a pinned message, one bubble, a phone on its side, one person's messages only, and documents (a PDF of two pages included). Recorded as a2_*.json."""
    import audit2_shots as A2
    for name, spec in A2.CHATS.items():
        img, truth = A2.chat(spec); record(f"a2_{name}", [(img, truth)], reader)
    for name, spec in A2.DOCS.items():
        img = A2.document(spec)
        if name.endswith("_pdf"):
            page2 = A2.document(dict(spec, blocks=spec["blocks"][-2:] + [("p", "The club thanks the parish council for the use of the hall and the kitchen all year.")]))
            record_pdf(f"a2_{name}", [img, page2], reader)
        else: record(f"a2_{name}", [(img, [])], reader)


def audit3_shapes(reader) -> None:
    """The pictures of the third round of the audit (tests/audit3_shots.py `SCENES`, tests/test_audit3_pictures.py): lists of messages with the name and the time in two boxes, photos of a screen turned a few degrees,
    a wide message on the left of a group chat, documents with headings (a PDF of two pages and a photo included), and a scrolled chat that repeats short lines (a PDF). Recorded as a3_*.json."""
    import audit3_shots as A3
    for name in A3.SCENES:
        pics, truth = A3.scene(name)
        if isinstance(pics, list): record_pdf(f"a3_{name}", pics, reader, truth)
        else: record(f"a3_{name}", [(pics, truth)], reader, truth)


def _old_layout(var: str = "PTB_OLD_COPY"):
    """The `ocr_layout` module of an older copy of the app (the folder named by the environment variable `var`, the one that holds `server/ptb_app`), loaded under another name so that it does not meet the live one; None
    when there is no such folder."""
    import importlib, importlib.util, os
    root = os.environ.get(var, "").strip()
    if not root or not (Path(root) / "server" / "ptb_app" / "__init__.py").is_file(): return None
    pkg = Path(root) / "server" / "ptb_app"; name = "ptb_" + var.lower(); spec = importlib.util.spec_from_file_location(name, pkg / "__init__.py", submodule_search_locations=[str(pkg)])
    mod = importlib.util.module_from_spec(spec); sys.modules[name] = mod; spec.loader.exec_module(mod)
    return importlib.import_module(name + ".ocr_layout")


def audit4_shapes(reader) -> None:
    """The pictures of the fourth round of the audit (tests/audit4_shots.py `SCENES`, tests/test_audit4_pictures.py): lists in which one person's run of messages shares one header, chats cut out of their screen, short pages of text,
    menus, scrolled chats whose pictures repeat the header and the last lines, transcripts and forms, in designs that are not those of the earlier rounds. Recorded as a4_*.json: {pages, truth, family, old}, `old` being
    what the layout of the copy named by PTB_OLD_COPY made of the same boxes (see `audit4_shots.score`), when there is one, and `wave3` the same for the copy named by PTB_WAVE3_COPY."""
    import audit4_shots as A4
    from datetime import date
    old = _old_layout(); wave3 = _old_layout("PTB_WAVE3_COPY"); today = date(2026, 10, 30)
    for name in A4.SCENES:
        pics, truth, family = A4.scene(name); pics = pics if isinstance(pics, list) else [pics]; pages = []
        for img in pics:
            for p in reader.read(shots.to_png(img), 60): pages.append({"page": len(pages) + 1, "width": p["width"], "height": p["height"], "lines": [{**l, "confidence": round(l["confidence"], 3), "x": round(l["x"], 5), "y": round(l["y"], 5), "w": round(l["w"], 5), "h": round(l["h"], 5)} for l in p["lines"]]})
        entry = {"pages": pages, "truth": truth, "family": family}
        if old is not None: entry["old"] = A4.score(old.build([dict(p, n=i) for i, p in enumerate(pages, 1)], today=today), truth)
        if wave3 is not None: entry["wave3"] = A4.score(wave3.build([dict(p, n=i) for i, p in enumerate(pages, 1)], today=today), truth)           # the copy at the end of wave 3 (PTB_WAVE3_COPY): what this round changed
        (HERE / "ocr_fixtures" / f"a4_{name}.json").write_text(json.dumps(entry, ensure_ascii=False, indent=None, separators=(",", ":")), encoding="utf-8")
        print(f"a4_{name}: {len(pages)} page(s), {sum(len(p['lines']) for p in pages)} lines, {len(truth)} messages ({family})")


def record_pdf(name: str, images: list, reader, truth: list | None = None) -> None:
    """A PDF of page pictures (no text layer), read as a PDF: the boxes of every page, as the reader gives them."""
    pages = []
    got = reader.read(shots.pdf_of_pictures(images), 60)
    for p in got: pages.append({"page": len(pages) + 1, "width": p["width"], "height": p["height"], "lines": [{**l, "confidence": round(l["confidence"], 3), "x": round(l["x"], 5), "y": round(l["y"], 5), "w": round(l["w"], 5), "h": round(l["h"], 5)} for l in p["lines"]]})
    (HERE / "ocr_fixtures" / f"{name}.json").write_text(json.dumps({"pages": pages, "truth": truth or [], "pdf": True}, ensure_ascii=False, indent=None, separators=(",", ":")), encoding="utf-8")
    print(f"{name}: {len(pages)} page(s), {sum(len(p['lines']) for p in pages)} lines (a PDF)")


if __name__ == "__main__":
    if sys.argv[1:] == ["phones"]:                                  # only the screenshots that look like real phones (the others stay as they were recorded)
        from ptb_app import ocr
        ocr.prepare(); phone_shapes(ocr.reader)
    elif sys.argv[1:] == ["audit2"]:                                # only the pictures of the second round of the audit
        from ptb_app import ocr
        ocr.prepare(); audit2_shapes(ocr.reader)
    elif sys.argv[1:] == ["audit3"]:                                # only the pictures of the third round of the audit
        from ptb_app import ocr
        ocr.prepare(); audit3_shapes(ocr.reader)
    elif sys.argv[1:] == ["audit4"]:                                # only the pictures of the fourth round of the audit (PTB_OLD_COPY: see above)
        from ptb_app import ocr
        ocr.prepare(); audit4_shapes(ocr.reader)
    else: main()
