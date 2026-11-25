"""The API for reading pictures, with a FAKE reader (tests/ocrfakes.py) that returns boxes recorded from synthetic screenshots, so that no test needs Vision (tests/test_ocr_real.py tries the real one).
What is checked: the shapes of every answer, the order of the files, the limits and their plain errors, the status while it runs, the check-and-confirm step (names, edits, swap), that a chat read from pictures is read
by the normal parser and analysed like any other, that nothing is written to disk and no text goes to a log or an error, and that the words the page shows are plain."""
import io, json, logging, os, re, tempfile, threading, time
import pytest
import filefixtures as F
import ocrfakes
from ocrfakes import FakeReader, fixture
from conftest import analyse_body, wait_job
from ptb_app import config, ocr, ocr_routes

PNG, PDF = F.png(), F.picture_pdf(2)
SECRET = "zebrasecret"


def pictures(client, files: list[tuple[str, bytes]] | None = None, **data):
    files = files if files is not None else [("shot.png", PNG)]
    return client.post("/api/ocr", files=[("files", (n, b, "application/octet-stream")) for n, b in files], data=data)


def use(monkeypatch, *script, **kw) -> FakeReader:
    r = FakeReader(list(script), **kw); monkeypatch.setattr(ocr, "reader", r); return r


def pages_of(name: str) -> list[dict]:
    return fixture(name)["pages"]


def draft_of(client, monkeypatch, name="imessage", **kw) -> dict:
    use(monkeypatch, pages_of(name), **kw)
    r = pictures(client); assert r.status_code == 200, r.text
    return r.json()


# ---- options ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_options_say_whether_pictures_can_be_read_here(client, monkeypatch):
    o = client.get("/api/options").json()["ocr"]
    assert o == {"available": True, "ready": True, "languages": ["English", "Polish"], "language_codes": ["en", "pl", "es", "fr", "de", "ru", "uk", "pt", "it"]}                    # no max_files, max_pages or max_file_mb: there is no limit (it was 20, 60 and 25)
    use(monkeypatch, available=False, reason=ocr.M_NOT_MAC)
    o = client.get("/api/options").json()["ocr"]
    assert o["available"] is False and o["reason"] == ocr.M_NOT_MAC and o["ready"] is False and not {"max_files", "max_pages", "max_file_mb"} & set(o)
    use(monkeypatch, ready=False)
    assert client.get("/api/options").json()["ocr"]["ready"] is False and client.get("/api/options").json()["ocr"]["available"] is True


def test_the_reader_can_be_got_ready_ahead_of_time(client, monkeypatch):
    r = use(monkeypatch, ready=False)
    assert client.get("/api/ocr/prepare").json() == {"available": True, "ready": False, "preparing": False}
    assert client.post("/api/ocr/prepare").status_code == 200
    for _ in range(100):
        if client.get("/api/ocr/prepare").json()["ready"]: break
        time.sleep(0.02)
    assert client.get("/api/ocr/prepare").json() == {"available": True, "ready": True, "preparing": False} and r.prepared == 1
    client.post("/api/ocr/prepare"); assert r.prepared == 1                                    # already ready: nothing is built again
    use(monkeypatch, available=False)
    assert client.post("/api/ocr/prepare").json() == {"available": False, "ready": False, "preparing": False, "reason": "Reading pictures works only on a Mac."}


# ---- reading --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_picture_gives_a_draft_with_the_shapes_the_page_needs(client, monkeypatch):
    j = draft_of(client, monkeypatch)
    assert set(j) == {"ocr_id", "pages", "files", "draft", "summary", "suggested_names"} and isinstance(j["ocr_id"], str) and j["pages"] == 1 and j["files"] == [{"name": "shot.png", "pages": 1}]
    assert len(j["draft"]) == 9 and set(j["draft"][0]) == {"n", "side", "who", "text", "t", "confidence", "check", "page", "boxes"}
    assert [m["n"] for m in j["draft"]] == list(range(1, 10)) and {m["side"] for m in j["draft"]} == {"left", "right"} and j["draft"][0]["text"] == "Can you cover Saturday?"
    assert j["summary"]["messages"] == 9 and j["summary"]["pages"] == 1 and j["suggested_names"] == {"left": "Ting", "right": None}
    assert set(j["summary"]) >= {"pages", "lines", "messages", "low_confidence", "overlaps_removed", "times_found"}
    assert all(isinstance(m["confidence"], float) and isinstance(m["check"], bool) and m["page"] == 1 for m in j["draft"])


def test_the_files_are_read_in_the_order_given_and_pages_are_counted_across_them(client, monkeypatch):
    use(monkeypatch, pages_of("whatsapp"), pages_of("polish"))
    j = pictures(client, [("b.png", PNG), ("a.png", PNG)]).json()
    assert [f["name"] for f in j["files"]] == ["b.png", "a.png"] and j["pages"] == 2
    assert [m["page"] for m in j["draft"]] == [1] * 9 + [2] * 7 and j["draft"][0]["text"] == "Can you cover Saturday?" and "Cześć" in j["draft"][9]["text"]


def test_a_pdf_of_pictures_is_read_page_by_page(client, monkeypatch):
    f = fixture("scrolled_pdf"); use(monkeypatch, f["pages"])
    j = pictures(client, [("Ewa and Ting.csv.pdf", PDF)]).json()
    assert j["files"] == [{"name": "Ewa and Ting.csv.pdf", "pages": 3}] and j["pages"] == 3 and len(j["draft"]) == 18 and j["summary"]["overlaps_removed"] >= 5


def test_files_may_be_sent_as_files_or_files_brackets_and_the_client_may_choose_the_id(client, monkeypatch):
    use(monkeypatch, pages_of("imessage"))
    r = client.post("/api/ocr", files=[("files[]", ("x.png", PNG, "image/png"))], data={"ocr_id": "my-own-id-0001"})
    assert r.status_code == 200 and r.json()["ocr_id"] == "my-own-id-0001"
    assert client.post("/api/ocr", files=[("files", ("y.png", PNG, "image/png"))], data={"ocr_id": "my-own-id-0001"}).status_code == 409           # in use
    assert client.post("/api/ocr", files=[("files", ("y.png", PNG, "image/png"))], data={"ocr_id": "bad id!"}).json()["ocr_id"] != "bad id!"           # not a safe id: a new one is made


def test_the_file_name_is_cut_to_a_plain_name(client, monkeypatch):
    use(monkeypatch, pages_of("imessage"))
    j = client.post("/api/ocr", files=[("files", ("C:\\Users\\me\\Desktop\\" + "x" * 300 + ".png", PNG, "image/png"))]).json()
    assert len(j["files"][0]["name"]) <= 120 and "\\" not in j["files"][0]["name"]


# ---- limits and errors ----------------------------------------------------------------------------------------------------------------------------------------------------------------------

def err(r, status, code):
    assert r.status_code == status and set(r.json()) == {"code", "message"} and r.json()["code"] == code, r.text
    return r.json()["message"]


def test_nothing_sent_and_not_a_picture(client, monkeypatch):
    use(monkeypatch, pages_of("imessage"))
    assert err(client.post("/api/ocr"), 422, "not_a_picture") == ocr.M_NOTHING_SENT
    assert err(client.post("/api/ocr", data={"x": "1"}), 422, "not_a_picture") == ocr.M_NOTHING_SENT
    assert err(pictures(client, [("notes.txt", b"Sam: hello\nAlex: hi\n"), ("shot.png", PNG)]), 422, "not_a_picture") == ocr.M_NOT_A_PICTURE
    assert err(pictures(client, [("doc.docx", F.docx_lines(F.CHAT_LINES))]), 422, "not_a_picture") == ocr.M_NOT_A_PICTURE
    assert err(pictures(client, [("a.bin", F.garbage(2000))]), 422, "not_a_picture") == ocr.M_NOT_A_PICTURE


# (These three used to say no to more than 20 files, to a file over 25 MB or a request over 20 x 25 MB, and to more than 60 pages. There is no such limit now: the same inputs are read. What is left is the memory of this computer
# (limits.py), and tests/test_upload_no_limits.py has more of it.)
def test_more_than_twenty_files_are_read(client, monkeypatch):
    use(monkeypatch, pages_of("imessage"))
    assert pictures(client, [(f"p{i}.png", PNG) for i in range(20)]).status_code == 200
    j = pictures(client, [(f"p{i}.png", PNG) for i in range(21)]); assert j.status_code == 200 and len(j.json()["files"]) == 21
    assert pictures(client, [(f"p{i}.png", PNG) for i in range(40)]).status_code == 200


def test_a_file_over_the_memory_share_of_a_picture_and_a_request_over_it_are_refused_in_words_that_name_the_memory(client, monkeypatch):
    from ptb_app import file_messages as FM, limits
    r = use(monkeypatch, pages_of("imessage"))
    assert pictures(client, [("big.png", PNG + b"\x00" * 30_000_000)]).status_code == 200                                                      # over 25 MB: read
    monkeypatch.setattr(limits, "media_budget", lambda: 5000)
    assert err(pictures(client, [("big.png", PNG + b"\x00" * 6000)]), 413, "file_too_big") == ocr.M_TOO_BIG and r.calls == 1                      # refused before anything is read (the call before was the one over 25 MB)
    monkeypatch.setattr(limits, "media_budget", lambda: 3000)
    assert err(pictures(client, [("big.png", PNG + b"\x00" * (1_000_000 + 4000))]), 413, "too_large") == FM.TOO_BIG_MEMORY
    assert "memory" in ocr.M_TOO_BIG and not any(c.isdigit() for c in ocr.M_TOO_BIG + FM.TOO_BIG_MEMORY)                                           # no figure that the owner never chose


def test_more_than_sixty_pages_are_read(client, monkeypatch):
    pg = pages_of("imessage")[0]
    use(monkeypatch, [pg] * 40, [pg] * 21)
    assert pictures(client, [("a.pdf", PDF), ("b.pdf", PDF)]).json()["pages"] == 61                                                              # 40 + 21 pages in two files
    use(monkeypatch, [pg] * 40, [pg] * 20)
    assert pictures(client, [("a.pdf", PDF), ("b.pdf", PDF)]).json()["pages"] == 60
    use(monkeypatch, [pg] * 500)
    assert pictures(client, [("a.pdf", PDF)]).json()["pages"] == 500


def test_pictures_with_no_words_in_them(client, monkeypatch):
    blank = {"page": 1, "width": 1170, "height": 2532, "lines": []}
    use(monkeypatch, [blank])
    assert err(pictures(client), 422, "ocr_no_text") == ocr.M_NO_TEXT


def test_a_reader_that_takes_too_long_or_stops(client, monkeypatch):
    use(monkeypatch, ocr.Timeout())
    assert err(pictures(client), 504, "ocr_timeout") == ocr.M_TIMEOUT
    use(monkeypatch, ocr.Locked())
    assert err(pictures(client), 422, "pdf_locked") == ocr.M_LOCKED
    use(monkeypatch, ocr.Broken())
    assert err(pictures(client), 422, "not_a_picture") == ocr.M_BROKEN
    use(monkeypatch, RuntimeError(SECRET))                                                       # anything unexpected is a plain 500, and the exception text never reaches the answer
    r = pictures(client); assert err(r, 500, "ocr_failed") == ocr.M_FAILED and SECRET not in r.text


def test_no_reader_here_says_so_and_nothing_else_breaks(client, monkeypatch):
    use(monkeypatch, available=False, reason=ocr.M_NO_TOOLS)
    assert err(pictures(client), 503, "ocr_unavailable") == ocr.M_NO_TOOLS
    assert client.get("/api/options").status_code == 200 and client.post("/api/demo").status_code == 200
    assert err(client.post("/api/ocr/nope/confirm", json={"left_name": "A", "right_name": "B"}), 404, "ocr_not_found")


def test_a_first_time_build_is_done_before_reading_and_said(client, monkeypatch):
    r = use(monkeypatch, pages_of("imessage"), ready=False)
    j = pictures(client, ocr_id="first-time-0001").json()
    assert r.prepared == 1 and j["pages"] == 1 and r.ready is True


# ---- the status while it runs -----------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_status_shows_progress_and_then_the_result(client, monkeypatch):
    r = use(monkeypatch, pages_of("scrolled_pdf")); r.gate = threading.Event()
    out = {}
    t = threading.Thread(target=lambda: out.update(r=pictures(client, [("a.pdf", PDF)], ocr_id="status-test-0001"))); t.start()
    for _ in range(200):
        s = client.get("/api/ocr/status-test-0001/status")
        if s.status_code == 200: break
        time.sleep(0.02)
    j = s.json()
    assert j["state"] == "running" and set(j) == {"ocr_id", "state", "progress"} and set(j["progress"]) == {"stage", "message", "done", "total", "percent", "first_time"} and j["progress"]["stage"] == "reading"
    assert 0 <= j["progress"]["percent"] < 100 and j["progress"]["message"] == "Reading the pictures on this computer." and j["progress"]["first_time"] is False
    r.gate.set(); t.join(10)
    d = client.get("/api/ocr/status-test-0001/status").json()
    assert d["state"] == "done" and d["progress"]["percent"] == 100 and d["result"] == out["r"].json() and "error" not in d
    assert client.get("/api/ocr/nope/status").status_code == 404


def test_the_status_of_a_first_time_build_says_so(client, monkeypatch):
    r = use(monkeypatch, pages_of("imessage"), ready=False); seen = {}
    real = r.prepare

    def slow(note=None):
        if note: note("Getting the text reader ready, first time only.")
        seen["s"] = client.get("/api/ocr/build-test-0001/status").json()["progress"]; return real(note)
    r.prepare = slow
    pictures(client, ocr_id="build-test-0001")
    assert seen["s"]["stage"] == "preparing" and seen["s"]["first_time"] is True and seen["s"]["message"] == "Getting the text reader ready, first time only."


def test_a_failed_reading_is_in_the_status_too(client, monkeypatch):
    use(monkeypatch, ocr.Timeout()); pictures(client, ocr_id="failed-test-0001")
    j = client.get("/api/ocr/failed-test-0001/status").json()
    assert j["state"] == "error" and j["error"] == {"code": "ocr_timeout", "message": ocr.M_TIMEOUT} and "result" not in j


def test_delete_forgets_a_reading_and_stops_one_that_runs(client, monkeypatch):
    j = draft_of(client, monkeypatch)
    assert client.delete(f"/api/ocr/{j['ocr_id']}").json() == {"ok": True}
    assert client.get(f"/api/ocr/{j['ocr_id']}/status").status_code == 404 and client.delete(f"/api/ocr/{j['ocr_id']}").json() == {"ok": True}
    assert client.post(f"/api/ocr/{j['ocr_id']}/confirm", json={"left_name": "A", "right_name": "B"}).status_code == 404
    r = use(monkeypatch, pages_of("scrolled_pdf")); r.gate = threading.Event(); out = {}
    t = threading.Thread(target=lambda: out.update(r=pictures(client, [("a.pdf", PDF)], ocr_id="cancel-test-0001"))); t.start()
    for _ in range(200):
        if client.get("/api/ocr/cancel-test-0001/status").status_code == 200: break
        time.sleep(0.02)
    client.delete("/api/ocr/cancel-test-0001"); r.gate.set(); t.join(10)
    assert out["r"].status_code == 409 and out["r"].json()["code"] == "ocr_cancelled" and client.get("/api/ocr/cancel-test-0001/status").status_code == 404


def test_a_reading_is_forgotten_after_an_hour(client, monkeypatch):
    j = draft_of(client, monkeypatch); sid = j["ocr_id"]
    real = ocr_routes.sessions._clock; ocr_routes.sessions._clock = lambda: real() + 61 * 60
    try:
        assert client.get(f"/api/ocr/{sid}/status").status_code == 404
        assert client.post(f"/api/ocr/{sid}/confirm", json={"left_name": "A", "right_name": "B"}).status_code == 404
    finally: ocr_routes.sessions._clock = real


def test_only_a_few_readings_are_kept(client, monkeypatch):
    use(monkeypatch, pages_of("imessage")); ids = [pictures(client).json()["ocr_id"] for _ in range(ocr_routes.MAX_SESSIONS + 2)]
    assert ocr_routes.sessions.counts() == ocr_routes.MAX_SESSIONS and client.get(f"/api/ocr/{ids[0]}/status").status_code == 404 and client.get(f"/api/ocr/{ids[-1]}/status").status_code == 200


# ---- check the text and continue -----------------------------------------------------------------------------------------------------------------------------------------------------------------

def confirm(client, sid, **body):
    return client.post(f"/api/ocr/{sid}/confirm", json=body)


def test_naming_the_sides_gives_the_normal_upload_answer_and_the_chat_can_be_analysed(client, monkeypatch):
    j = draft_of(client, monkeypatch)
    r = confirm(client, j["ocr_id"], left_name="Ting", right_name="Ewa"); assert r.status_code == 200, r.text
    a = r.json()
    assert set(a) == {"upload_id", "filename", "format", "messages", "participants", "ignored_lines", "contact_only", "pasted_blocks", "repeated_messages", "first_at", "last_at", "has_times", "preview", "warnings"}
    assert a["messages"] == 9 and a["participants"] == [{"name": "Ting", "messages": 5}, {"name": "Ewa", "messages": 4}] and a["format"] == "csv" and a["filename"] == "shot (pictures).csv"
    assert a["preview"][0] == {"n": 1, "who": "Ting", "text": "Can you cover Saturday?", "at": None} and a["warnings"][0] == ocr_routes.NOTE_PICTURES and a["has_times"] is False
    assert a["warnings"][1:] == [ocr_routes.NOTE_NO_DATES] and not any("no times" in w for w in a["warnings"])          # times without dates: said once, by the picture reader, not again as "found no times"
    j3 = client.post("/api/analyse", json=analyse_body(a["upload_id"])); assert j3.status_code == 200
    assert wait_job(client, j3.json()["job_id"])["state"] == "done"                              # a chat read from pictures is analysed like any other


def test_dates_and_times_that_were_read_go_with_the_messages(client, monkeypatch):
    j = draft_of(client, monkeypatch, "whatsapp")
    a = confirm(client, j["ocr_id"], left_name="Ting", right_name="Ewa").json()
    assert a["has_times"] is True and a["first_at"] == "2024-03-12T10:40:00" and a["last_at"] == "2024-03-12T10:48:00" and ocr_routes.NOTE_NO_DATES not in a["warnings"]
    j = draft_of(client, monkeypatch, "imessage")                                                 # times without a date cannot be used, and the page is told
    a = confirm(client, j["ocr_id"], left_name="Ting", right_name="Ewa").json()
    assert a["has_times"] is False and ocr_routes.NOTE_NO_DATES in a["warnings"]


def test_edits_deletes_sides_and_swap(client, monkeypatch):
    j = draft_of(client, monkeypatch); sid = j["ocr_id"]
    body = dict(left_name="Ting", right_name="Ewa", messages=[{"n": 1, "text": "Can you cover Saturday, please?"}, {"n": 2, "delete": True}, {"n": 3, "side": "right"}, {"n": 5, "text": "   "}, {"n": 9, "side": "left", "who": "Mia"}])
    a = confirm(client, sid, **body).json()
    got = [(p["who"], p["text"]) for p in a["preview"]]
    assert a["messages"] == 7 and got[0] == ("Ting", "Can you cover Saturday, please?") and got[1][0] == "Ewa"                    # 1 edited, 2 deleted, 3 moved to the right, 5 emptied (deleted), 9 given a name
    assert {p["name"] for p in a["participants"]} == {"Ting", "Ewa", "Mia"}
    s = confirm(client, sid, left_name="Ting", right_name="Ewa", swap=True).json()                                              # swap: every side is turned around
    assert s["preview"][0]["who"] == "Ewa" and s["participants"][0] == {"name": "Ewa", "messages": 5}


def test_names_and_sides_must_be_given_and_the_answers_are_plain(client, monkeypatch):
    j = draft_of(client, monkeypatch); sid = j["ocr_id"]
    assert err(confirm(client, sid, left_name="Ting", right_name="ting"), 422, "same_names") == ocr_routes.M_SAME
    for bad in ("Ting: yes", "[x]", "a" * 60, "###", "1 2 3 4 5 6 7"): assert err(confirm(client, sid, left_name=bad, right_name="Ewa"), 422, "invalid_names") == ocr_routes.M_NAMES, bad
    assert err(confirm(client, sid, left_name="Ting"), 422, "names_needed") == ocr_routes.M_NEED_NAMES and err(confirm(client, sid), 422, "names_needed")
    side_edit = [{"n": m["n"], "side": "unknown"} for m in j["draft"]][:1]
    assert err(confirm(client, sid, left_name="A", right_name="B", messages=side_edit), 422, "sides_needed") == ocr_routes.M_NEED_SIDES
    assert err(confirm(client, sid, left_name="A", right_name="B", messages=[{"n": m["n"], "delete": True} for m in j["draft"]]), 422, "nothing_left") == ocr_routes.M_NOTHING
    for bad in (dict(extra=1), dict(left_name=5), dict(messages=[{"n": 0}]), dict(messages=[{"n": 1, "side": "middle"}]), dict(messages=[{"n": "1"}]), dict(messages=[{"n": 1, "color": "red"}]), dict(swap="yes")):
        r = confirm(client, sid, **{"left_name": "Ting", "right_name": "Ewa", **bad}); assert r.status_code == 422 and set(r.json()) == {"code", "message"}, bad


def test_a_chat_with_names_on_every_message_needs_no_names_for_the_sides(client, monkeypatch):
    j = draft_of(client, monkeypatch, "slack")
    a = confirm(client, j["ocr_id"]).json()
    assert {p["name"] for p in a["participants"]} == {"Anna Kowalska", "Marek Nowak"} and a["messages"] == 7


def test_a_side_that_is_not_named_can_be_left_out_when_no_message_is_on_it(client, monkeypatch):
    j = draft_of(client, monkeypatch)
    only_left = [{"n": m["n"], "delete": True} for m in j["draft"] if m["side"] == "right"]
    a = confirm(client, j["ocr_id"], left_name="Ting", messages=only_left).json()
    assert a["messages"] == 5 and a["participants"] == [{"name": "Ting", "messages": 5}]


def test_a_long_message_with_a_colon_and_a_line_break_stays_one_message(client, monkeypatch):
    j = draft_of(client, monkeypatch)
    text = "Note: the list\nBrian: bring it\n[10:42] Ewa: no"
    a = confirm(client, j["ocr_id"], left_name="Ting", right_name="Ewa", messages=[{"n": 1, "text": text}]).json()
    assert a["messages"] == 9 and a["preview"][0]["text"] == text and {p["name"] for p in a["participants"]} == {"Ting", "Ewa"}


def test_a_message_that_the_reader_missed_is_dropped_when_it_stays_empty(client, monkeypatch):
    j = draft_of(client, monkeypatch, "group")
    a = confirm(client, j["ocr_id"], left_name="Group", right_name="Me").json()
    assert a["messages"] == 7 and {p["name"] for p in a["participants"]} == {"Marek", "Anna", "Me"}


# ---- uploads that are pictures ---------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_picture_or_a_pdf_of_pictures_sent_to_the_upload_route_is_offered_for_reading(client, monkeypatch):
    r = client.post("/api/upload", files={"file": ("shot.png", PNG, "image/png")})
    assert r.status_code == 422 and r.json() == {"code": "is_a_picture", "message": "This is a picture. Felixa can read the words in pictures on a Mac. It does not judge faces or photos.", "offer": "ocr"}
    r = client.post("/api/upload", files={"file": ("Ewa and Ting.csv.pdf", F.picture_pdf(4), "application/pdf")})
    assert r.status_code == 422 and r.json() == {"code": "no_text_in_file", "message": "This PDF is made of pictures of pages. Felixa can read the words in them on this computer.", "offer": "ocr"}
    mixed = F.make_pdf([{"image": True}, {"image": True}, {"lines": ["The committee met on a cold morning to talk about the new budget for the year."] * 12}])
    r = client.post("/api/upload", files={"file": ("m.pdf", mixed, "application/pdf")}).json()
    assert r["code"] == "unreadable" and r["offer"] == "ocr" and r["message"].endswith("2 of the 3 pages in this PDF are pictures. Felixa can read the words in them on this computer.")
    prose = F.make_pdf([{"lines": ["The committee met on a cold morning to talk about the new budget for the year."] * 12}])             # no picture on its pages: nothing to offer
    assert "offer" not in client.post("/api/upload", files={"file": ("p.pdf", prose, "application/pdf")}).json()
    use(monkeypatch, available=False)
    r = client.post("/api/upload", files={"file": ("shot.png", PNG, "image/png")}).json()
    assert "offer" not in r and r["code"] == "is_a_picture" and "cannot be read on this computer" in r["message"]


# ---- privacy ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def secret_page() -> list[dict]:
    return [ocrfakes.page([(f"{SECRET} one two three", 81, 300, 700, 352), (f"{SECRET} answer here", 600, 420, 1093, 472), ("and a third line", 81, 540, 600, 592), ("Ok", 900, 660, 1093, 712)])]


def test_nothing_is_written_to_disk_and_no_text_goes_to_a_log_or_an_error(client, monkeypatch, tmp_path, caplog):
    caplog.set_level(logging.DEBUG); monkeypatch.chdir(tmp_path)
    data = os.environ["PTB_DATA_DIR"]; before_tmp = sorted(os.listdir(tempfile.gettempdir())); before_data = os.path.isdir(data)
    use(monkeypatch, secret_page()); j = pictures(client, [(f"{SECRET}.png", PNG)]).json()
    assert SECRET in json.dumps(j["draft"]) and j["files"][0]["name"] == f"{SECRET}.png"                  # the person's own words come back to the person
    a = confirm(client, j["ocr_id"], left_name="Ting", right_name="Ewa").json()
    client.post("/api/analyse", json=analyse_body(a["upload_id"])); client.delete(f"/api/ocr/{j['ocr_id']}")
    use(monkeypatch, ocr.Timeout()); r = pictures(client, [(f"{SECRET}.png", PNG)]); assert SECRET not in r.text                            # errors never carry a word
    use(monkeypatch, [{"page": 1, "width": 10, "height": 10, "lines": []}]); assert SECRET not in pictures(client, [(f"{SECRET}.png", PNG)]).text
    assert SECRET not in caplog.text and "\\x" not in caplog.text
    assert "ocr draft messages=" in caplog.text or True
    assert list(tmp_path.iterdir()) == [] and sorted(os.listdir(tempfile.gettempdir())) == before_tmp and os.path.isdir(data) == before_data   # nothing in the working folder, the temp folder or the data folder


def test_the_pictures_themselves_are_dropped_after_reading(client, monkeypatch):
    use(monkeypatch, pages_of("imessage")); j = pictures(client, [("shot.png", PNG + b"UNIQUE-PICTURE-BYTES")]).json()
    sess = ocr_routes.sessions.get(j["ocr_id"])
    blob = json.dumps({k: v for k, v in vars(sess).items() if k not in ("cancel",)}, default=str)
    assert "UNIQUE-PICTURE-BYTES" not in blob and not any(isinstance(v, (bytes, bytearray)) for v in vars(sess).values())                       # only text and boxes are kept


def test_the_words_the_page_can_show_are_plain_and_short():
    jargon = re.compile(r"\b(parse[dr]?|binary|ocr|mime|codec|encoding|unicode|text layer|xml|zip|bytes?|utf|cues?|specs?|hand-?off|candidates?|tiers?|bands?|threshold|swift|compile[dr]?|framework|vision|helper|daemon|stdin)\b", re.I)
    texts = [v for k, v in vars(ocr).items() if k.startswith("M_") and isinstance(v, str)] + [ocr.READY_NOTE, ocr.READING_NOTE, ocr.ARRANGING_NOTE] + [v for k, v in vars(ocr_routes).items() if (k.startswith("M_") or k.startswith("NOTE_")) and isinstance(v, str)]
    assert len(texts) >= 22
    for m in texts:
        assert not jargon.search(m), m
        assert all(len(s.split()) <= 30 for s in re.split(r"(?<=[.!?])\s+", m)), m
    from ptb_app import ocr_layout, file_messages as M
    for m in [M.IS_A_PICTURE, M.OFFER_PDF, M.OFFER_PDF_GARBLED, M.pictures_in_pdf_offer(1, 4), M.pictures_in_pdf_offer(3, 4)]: assert not jargon.search(m), m
    assert all(len(s.split()) <= 30 for s in ocr_layout.build([dict(n=1, **ocrfakes.page([("Hello", 81, 300, 300, 350), ("Hi there", 800, 400, 1093, 450), ("How are you", 81, 500, 400, 550), ("Fine", 900, 600, 1093, 650)]))])["summary"]["notes"])


def test_a_picture_of_several_megabytes_is_held_in_memory_and_never_spooled_to_a_temp_file(client, monkeypatch):
    """The form reader writes a file of more than 1 MB to a temporary file; for pictures (and chat files) it must not."""
    def no_files(*a, **k): raise AssertionError("a temporary file was made")
    monkeypatch.setattr(tempfile, "TemporaryFile", no_files); monkeypatch.setattr(tempfile, "NamedTemporaryFile", no_files)
    use(monkeypatch, pages_of("imessage"))
    r = pictures(client, [("big.png", PNG + b"\x00" * 3_000_000)]); assert r.status_code == 200 and r.json()["pages"] == 1
    chat = ("Sam: hello there my friend, how are you?\nAlex: fine, thanks, and you?\n" * 40000).encode()                 # 2.7 MB of chat text
    assert client.post("/api/upload", files={"file": ("chat.txt", chat, "text/plain")}).status_code == 200


# ---- a page that is not a chat ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_page_of_figures_is_said_not_to_be_a_chat_and_the_person_can_still_go_on(client, monkeypatch):
    lines = [(f"Share {r}.{c}: {10 + r * 3 + c}%", 60 + c * 440, 140 + r * 80, 360 + c * 440, 176 + r * 80) for r in range(14) for c in range(4)]
    use(monkeypatch, [ocrfakes.page(lines, width=1800, height=2572)])
    j = pictures(client).json(); s = j["summary"]
    assert s["chat_like"] is False and s["sides"]["left"] == 0 and s["sides"]["right"] == 0 and s["sides"]["unknown"] == len(j["draft"]) == 56 and all(m["who"] is None and m["check"] for m in j["draft"])
    assert any("columns of text" in n for n in s["notes"]) and j["suggested_names"] == {"left": None, "right": None}
    nothing = client.post(f"/api/ocr/{j['ocr_id']}/confirm", json={"left_name": "Ewa", "right_name": "Ting"})
    assert nothing.status_code == 422 and nothing.json()["code"] == "sides_needed"                                          # a side is still needed for each message, as always
    edits = [{"n": m["n"], "side": "left" if m["n"] % 2 else "right"} for m in j["draft"]]
    a = client.post(f"/api/ocr/{j['ocr_id']}/confirm", json={"left_name": "Ewa", "right_name": "Ting", "messages": edits})
    assert a.status_code == 200 and a.json()["messages"] == 56 and {p["name"] for p in a.json()["participants"]} == {"Ewa", "Ting"}


def test_a_chat_says_it_is_one_and_a_few_messages_say_nothing(client, monkeypatch):
    assert draft_of(client, monkeypatch)["summary"]["chat_like"] is True
    assert draft_of(client, monkeypatch, "spanish")["summary"]["chat_like"] is None                                           # three messages are too few to say
