"""The REAL text reader: Apple's Vision framework through `ocr/ptb_ocr.swift`, on SYNTHETIC chat screenshots drawn here with PIL (tests/shots.py: bubbles, a status bar, times, long and short lines, English, Polish and
Spanish) and on PDFs made of those pictures. These tests are skipped when this is not a Mac, when there is no Swift compiler, or when PIL has no font to draw with. The first run builds the reader (up to a minute);
later runs find it built. Nothing here is a real chat."""
import io, json, os, re, subprocess, sys, tempfile, threading, time
import pytest
import filefixtures as F
import shots
from shots import M
from conftest import analyse_body, wait_job
from ptb_app import ocr, ocr_layout, ocr_routes

pytestmark = pytest.mark.skipif(sys.platform != "darwin" or not shots.have_font() or ocr.toolchain()[0] is None, reason="needs a Mac with the Swift compiler, and a font for PIL")


def lev(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1): cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def cer(truth: list[str], got: list[str]) -> float:
    n = lambda s: re.sub(r"\s+", "", s).casefold()
    want, have = n("".join(truth)), n("".join(got))
    return lev(want, have) / max(1, len(want))


@pytest.fixture(scope="session")
def built_dir(tmp_path_factory):
    """The reader is built once for the whole run, into a folder of its own (never the data folder of the app)."""
    root = tmp_path_factory.mktemp("ocr-built"); d = root / "bin"
    mp = pytest.MonkeyPatch(); mp.setattr(ocr, "bin_dir", lambda: d); mp.setattr(ocr, "data_dir", lambda: root)
    try:
        binary = ocr.build(); assert ocr.check(binary)["ok"] is True
    finally: mp.undo()
    return d


@pytest.fixture()
def real(monkeypatch, built_dir):
    monkeypatch.setattr(ocr, "bin_dir", lambda: built_dir); monkeypatch.setattr(ocr, "reader", ocr.ProgramReader()); monkeypatch.delenv("PTB_OCR_PAGE_SECONDS", raising=False)
    return ocr.reader


def read(data: bytes, name="x.png"):
    return ocr.read_all([(name, lambda: data)])


def draft(pictures: list[bytes]) -> dict:
    got = ocr.read_all([(f"p{i}.png", (lambda b=b: b)) for i, b in enumerate(pictures)])
    return ocr_layout.build(got["pages"])


def en_chat(n=9, **kw):
    msgs = [M(s, t, time=f"10:{40 + i:02d}") for i, (s, t) in enumerate(shots.EN[:n])]; msgs[0].date = "12 March 2024"
    return shots.render("whatsapp", msgs, **kw)


def check_chat(res, truth, limit=0.05):
    got = res["messages"]
    assert len(got) == len(truth), [m["text"] for m in got]
    assert [m["side"] for m in got] == [t["side"] for t in truth]
    assert cer([t["text"] for t in truth], [m["text"] for m in got]) < limit


# ---- the reader itself -------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_reader_is_built_in_a_private_folder_and_knows_its_languages(real, built_dir):
    binary = ocr.bin_path()
    assert binary.parent == built_dir and binary.name == f"ptb_ocr-{ocr.source_hash()}" and (binary.stat().st_mode & 0o777) == 0o700 and (built_dir.stat().st_mode & 0o777) == 0o700
    info = ocr.check(binary)
    assert info["ok"] is True and {"en-US", "pl-PL", "es-ES"} <= set(info["wanted"]) and info["revision"] >= 3
    s = ocr.status(); assert s["available"] is True and s["ready"] is True and "Polish" in s["languages"]
    assert ocr.options_block()["ready"] is True


def test_a_second_build_finds_the_first_one(real, monkeypatch):
    t0 = time.time(); assert ocr.build() == ocr.bin_path() and time.time() - t0 < 2.0
    assert [p.name for p in ocr.bin_dir().iterdir() if p.name.startswith("ptb_ocr-")] == [ocr.bin_path().name]       # one file per version of the source, no leftovers


# ---- every style, English and two more languages ------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("style", ["imessage", "whatsapp", "group", "slack"])
def test_a_screenshot_of_each_style_is_read_to_the_right_messages_sides_and_words(real, style):
    msgs = [M(s, t) for s, t in shots.EN]
    if style == "imessage": msgs[0].date = "Today 5:58 PM"; msgs[-1].status = "Delivered"
    if style in ("whatsapp", "group"):
        for i, m in enumerate(msgs): m.time = f"10:{40 + i:02d}"; m.who = ("Marek" if i % 3 == 0 else "Anna") if style == "group" and m.side == "left" else None
        msgs[0].date = "12 March 2024"
    if style == "slack":
        for i, m in enumerate(msgs): m.who = "Anna Kowalska" if m.side == "left" else "Marek Nowak"; m.time = f"10:{40 + i:02d} AM"
    img, truth = shots.render(style, msgs)
    res = draft([shots.to_png(img)]); got = res["messages"]
    assert len(got) == len(truth) >= 6
    assert cer([t["text"] for t in truth], [m["text"] for m in got]) < 0.05
    if style == "slack": assert [m["who"] for m in got] == [t["who"] for t in truth] and res["summary"]["layout"] == "named"
    else: assert [m["side"] for m in got] == [t["side"] for t in truth]
    if style == "group": assert [m["who"] for m in got if m["who"]] == [t["who"] for t in truth if t["who"]]
    if style == "whatsapp": assert got[0]["t"] == "2024-03-12T10:40:00" and res["summary"]["times_found"] == len(got)
    if style == "imessage": assert res["suggested_names"]["left"] == "Ting" and got[0]["t"] == "17:58"
    assert res["summary"]["dropped"].get("status") == 2


@pytest.mark.parametrize("name,chat", [("English", shots.EN), ("Polish", shots.PL), ("Spanish", shots.ES)])
def test_three_languages_under_five_percent_wrong(real, name, chat):
    msgs = [M(s, t, time=f"10:{40 + i:02d}") for i, (s, t) in enumerate(chat)]
    img, truth = shots.render("whatsapp", msgs)
    check_chat(draft([shots.to_png(img)]), truth)


def test_a_dark_screenshot_with_a_keyboard(real):
    msgs = [M(s, t) for s, t in shots.EN]; msgs[0].date = "Today 5:58 PM"
    img, truth = shots.render("imessage", msgs, dark=True, keyboard=True)
    res = draft([shots.to_png(img)]); check_chat(res, truth)
    assert res["summary"]["dropped"]["keyboard"] >= 20


def test_small_text_and_a_picture_scaled_down_like_a_forwarded_screenshot(real):
    msgs = [M(s, t) for s, t in shots.EN * 2]
    img, truth = shots.render("imessage", msgs, text_pt=11, status_bar=False, header=None, input_bar=False)
    check_chat(draft([shots.to_png(img)]), truth, 0.06)
    img, truth = shots.render("whatsapp", [M(s, t, time="10:40") for s, t in shots.EN], scale=0.5)
    check_chat(draft([shots.to_png(img)]), truth, 0.06)


def test_a_very_tall_screenshot_is_read_whole(real):
    long = [M(s, t) for s, t in shots.LONG] + [M(s, t + " Yes.") for s, t in shots.LONG]
    img, truth = shots.render("imessage", long, status_bar=False, header=None, input_bar=False, height=12000)
    assert img.height == 12000 and len(truth) >= 30
    got = ocr.read_all([("long.png", lambda: shots.to_png(img))])["pages"][0]
    assert got["height"] == 12000
    check_chat(ocr_layout.build([dict(got, n=1)]), truth)


# ---- formats, orientation, PDFs --------------------------------------------------------------------------------------------------------------------------------------------------------

def encode(img, fmt, **kw):
    b = io.BytesIO(); img.convert("RGB").save(b, fmt, **kw); return b.getvalue()


@pytest.mark.parametrize("fmt,kw", [("PNG", {}), ("JPEG", {"quality": 80}), ("BMP", {}), ("TIFF", {}), ("GIF", {}), ("WEBP", {})])
def test_the_picture_formats(real, fmt, kw):
    img, truth = en_chat(6, status_bar=False, header=None, input_bar=False)
    try: data = encode(img, fmt, **kw)
    except Exception: pytest.skip(f"PIL cannot write {fmt} here")
    check_chat(draft([data]), truth, 0.06)


def test_heic_photos_from_an_iphone(real, tmp_path):
    img, truth = en_chat(6, status_bar=False, header=None, input_bar=False); src = tmp_path / "a.png"; dst = tmp_path / "a.heic"; img.save(src)
    r = subprocess.run(["sips", "-s", "format", "heic", str(src), "--out", str(dst)], capture_output=True)
    if r.returncode != 0 or not dst.exists(): pytest.skip("this Mac cannot make a HEIC file")
    assert ocr.kind_of(dst.read_bytes()) == "image"
    check_chat(draft([dst.read_bytes()]), truth, 0.06)


def test_a_photo_that_is_turned_by_its_orientation_mark_is_read_upright(real):
    from PIL import Image
    img, truth = en_chat(6, status_bar=False, header=None, input_bar=False)
    exif = Image.Exif(); exif[0x0112] = 6                                                          # "turn 90 degrees clockwise to see it upright"
    data = encode(img.rotate(90, expand=True), "JPEG", quality=90, exif=exif)
    got = ocr.read_all([("p.jpg", lambda: data)])["pages"][0]
    assert (got["width"], got["height"]) == (img.width, img.height)
    check_chat(ocr_layout.build([dict(got, n=1)]), truth, 0.06)


def test_a_tiff_of_three_pages_is_three_pages(real):
    img, truth = en_chat(6, status_bar=False, header=None, input_bar=False)
    b = io.BytesIO(); img.convert("RGB").save(b, "TIFF", save_all=True, append_images=[img.convert("RGB")] * 2, compression="tiff_lzw")
    got = read(b.getvalue()); assert got["files"] == [{"name": "x.png", "pages": 3}] and len(got["pages"]) == 3


def test_a_pdf_of_pictures_scrolled_pictures_become_one_chat(real):
    long = [M(s, t, time=f"10:{i:02d}") for i, (s, t) in enumerate(shots.LONG)]; long[0].date = "12 March 2024"
    pics = shots.scrolled("whatsapp", long, overlap=2); pdf = shots.pdf_of_pictures([i for i, _t in pics])
    assert len(pics) == 3
    t0 = time.time(); got = ocr.read_all([("chat.pdf", lambda: pdf)]); secs = time.time() - t0
    assert got["files"] == [{"name": "chat.pdf", "pages": 3}] and secs < 20
    res = ocr_layout.build(got["pages"])
    truth = [dict(side=m.side, text=m.text) for m in long]
    check_chat(res, truth); assert res["summary"]["overlaps_removed"] >= 3 and res["messages"][0]["t"] == "2024-03-12T10:00:00"


def test_pictures_and_a_pdf_in_the_order_given(real):
    a, ta = en_chat(5, status_bar=False, header=None, input_bar=False)
    b, tb = shots.render("imessage", [M(s, t) for s, t in shots.PL], status_bar=False, header=None, input_bar=False)
    c, tc = shots.render("imessage", [M(s, t) for s, t in shots.ES], status_bar=False, header=None, input_bar=False)
    pdf = shots.pdf_of_pictures([a])
    got = ocr.read_all([("one.png", lambda: shots.to_png(b)), ("two.pdf", lambda: pdf), ("three.jpg", lambda: encode(c, "JPEG"))])
    assert [(f["name"], f["pages"]) for f in got["files"]] == [("one.png", 1), ("two.pdf", 1), ("three.jpg", 1)] and [p["n"] for p in got["pages"]] == [1, 2, 3] and [p["file"] for p in got["pages"]] == [0, 1, 2]
    res = ocr_layout.build(got["pages"])
    assert "Cześć" in res["messages"][0]["text"] and len(res["messages"]) == len(tb) + len(ta) + len(tc) and "mañana" in res["messages"][-3]["text"]            # the order is the order given: Polish, English (from the PDF), Spanish


def test_the_owners_kind_of_pdf_made_of_page_pictures_is_refused_as_text_and_read_as_pictures(client, real):         # `real` after `client`: the client fixture puts a fake reader in, `real` takes it out again
    long = [M(s, t) for s, t in shots.LONG]; pics = shots.scrolled("imessage", long, overlap=2); pdf = shots.pdf_of_pictures([i for i, _t in pics])
    r = client.post("/api/upload", files={"file": ("Ewa and Ting.csv.pdf", pdf, "application/pdf")})
    assert r.status_code == 422 and r.json()["code"] == "no_text_in_file" and r.json()["offer"] == "ocr"
    j = client.post("/api/ocr", files=[("files", ("Ewa and Ting.csv.pdf", pdf, "application/pdf"))]).json()
    assert j["pages"] == len(pics) >= 2 and len(j["draft"]) == 18 and j["summary"]["overlaps_removed"] >= 2
    a = client.post(f"/api/ocr/{j['ocr_id']}/confirm", json={"left_name": "Ewa", "right_name": "Ting"}).json()
    assert a["messages"] == 18 and {p["name"] for p in a["participants"]} == {"Ewa", "Ting"} and a["filename"] == "Ewa and Ting (pictures).csv"
    assert wait_job(client, client.post("/api/analyse", json=analyse_body(a["upload_id"])).json()["job_id"])["state"] == "done"


# ---- limits and failures of the real program --------------------------------------------------------------------------------------------------------------------------------------------

def test_more_pages_than_allowed_is_refused_before_anything_is_read(real):
    pdf = shots.pdf_of_pictures([en_chat(4)[0]] * 5)
    with pytest.raises(ocr.TooManyPages): ocr.run_program(ocr.bin_path(), pdf, max_pages=3)
    assert len(ocr.run_program(ocr.bin_path(), pdf, max_pages=5)) == 5


def test_a_reader_that_does_not_answer_is_stopped(real):
    pdf = shots.pdf_of_pictures([en_chat(4)[0]] * 3)
    t0 = time.time()
    with pytest.raises(ocr.Timeout): ocr.run_program(ocr.bin_path(), pdf, max_pages=5, page_seconds=0.001)
    assert time.time() - t0 < 5.0


def test_reading_can_be_cancelled(real):
    ev = threading.Event(); ev.set()
    with pytest.raises(ocr.Cancelled): ocr.run_program(ocr.bin_path(), shots.pdf_of_pictures([en_chat(4)[0]] * 3), max_pages=5, cancel=ev)


def test_a_broken_picture_a_locked_pdf_and_a_file_that_is_not_a_picture(real):
    with pytest.raises(ocr.Broken): ocr.run_program(ocr.bin_path(), F.png(), max_pages=5)                    # the start of a PNG, then noise
    with pytest.raises(ocr.Broken): ocr.run_program(ocr.bin_path(), b"%PDF-1.4\n" + F.garbage(500), max_pages=5)
    with pytest.raises(ocr.NotAPicture): read(b"Sam: hello\nAlex: hi\n")
    import pypdf
    w = pypdf.PdfWriter(); w.append(pypdf.PdfReader(io.BytesIO(shots.pdf_of_pictures([en_chat(4)[0]]))))
    try: w.encrypt("secretpassword", algorithm="RC4-128")
    except Exception: pytest.skip("this pypdf cannot lock a file without another library")
    b = io.BytesIO(); w.write(b)
    with pytest.raises(ocr.Locked): ocr.run_program(ocr.bin_path(), b.getvalue(), max_pages=5)


def test_a_picture_with_no_words_is_ocr_no_text(real):
    from PIL import Image
    with pytest.raises(ocr.NoText): read(encode(Image.new("RGB", (800, 600), (240, 240, 240)), "PNG"))


def test_the_real_reader_writes_no_picture_and_no_text_to_disk(real, tmp_path, tmp_path_factory, monkeypatch, caplog):
    import logging; caplog.set_level(logging.DEBUG); monkeypatch.chdir(tmp_path)
    T = str(tmp_path_factory.mktemp("private_tmp"))                                       # a temp folder of its own, so another test run or a browser that writes to the shared one cannot fail this test
    monkeypatch.setenv("TMPDIR", T); monkeypatch.setattr(tempfile, "tempdir", T)
    ignore = re.compile(r"^(ptb-claude-|TemporaryItems|com\.apple\.|\.|tmp[a-z0-9_]{6,}$|pytest-)")

    def big_files():
        out = set()
        for dp, dn, fn in os.walk(T):
            if dp == T: dn[:] = [d for d in dn if not ignore.match(d)]
            for f in fn:
                if dp == T and ignore.match(f): continue
                p = os.path.join(dp, f)
                try:
                    if os.stat(p).st_size > 10_000: out.add(p)
                except OSError: pass
        return out
    before = big_files(); img, truth = en_chat(9); pdf = shots.pdf_of_pictures([img, img])
    read(shots.to_png(img)); read(pdf)
    assert big_files() <= before and list(tmp_path.iterdir()) == []
    assert "Saturday" not in caplog.text and "Can you cover" not in caplog.text


# ---- pages that are not chats, and what real screenshots have ------------------------------------------------------------------------------------------------------------------------------------------

def test_a_pdf_of_a_report_is_not_a_chat_and_no_people_are_made_of_its_headings(real):
    pdf = shots.pdf_of_pictures(shots.report_pages(), fit_a4=False)
    got = ocr.read_all([("report.pdf", lambda: pdf)]); res = ocr_layout.build(got["pages"]); s = res["summary"]
    assert got["files"] == [{"name": "report.pdf", "pages": 4}] and s["messages"] > 40
    assert s["chat_like"] is False and s["sides"]["left"] == 0 and s["sides"]["right"] == 0                                    # the page is told "This may not be a chat"
    assert not any(m["who"] for m in res["messages"]) and res["suggested_names"] == {"left": None, "right": None}              # "Mechanism", "Function" ... are headings, not the names of people
    assert any(m["text"].startswith("Mechanism:") for m in res["messages"])                                                    # and the heading stays in the text


def test_a_notice_over_three_lines_and_a_reply_that_quotes_a_message(real):
    img, truth = shots.whatsapp_with_extras()
    res = draft([shots.to_png(img)]); got = res["messages"]; texts = [m["text"] for m in got]
    assert not any("listen to" in t or "end-to-end" in t or t.lower().startswith("them") for t in texts) and res["summary"]["dropped"]["notice"] >= 3          # the notice goes whole, even its short last line
    assert len(got) == len(truth) + 1 and res["summary"]["chat_like"] is True                                                # the quote inside the bubble is read as a message of its own (a known weakness)
    quote = got[1]
    assert quote["text"].startswith("Ewa Did you see the photo") and quote["side"] == "right" and quote["check"] is True                  # it says "check this": its first word is the name of the person it quotes
    assert got[2]["text"] == "Yes. It was really nice, thank you." and got[2]["side"] == "right" and not got[2]["check"]
    assert [m["side"] for i, m in enumerate(got) if i != 1] == [t[0] for t in truth]


def norm(s: str) -> str:
    return re.sub(r"\s+", "", s).casefold()
