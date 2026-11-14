"""Message databases are read (2026-11-03: "allow to upload all kind of files"): Apple Messages (chat.db, sms.db), WhatsApp for Android (msgstore.db) and for iPhone and Mac (ChatStorage.sqlite), the SMS database of an
Android phone and any table of who/text/time. The database is opened from memory (never a file), only SELECTs are allowed, and Stop works inside a query.

Every database here is made up in memory by tests/filefixtures.py from what is known of those layouts. NO real chat.db, msgstore.db or ChatStorage.sqlite was at hand: the layouts follow general knowledge of them and are
NOT verified on a real file. HANDOFF.md says so and asks the owner to try a copy of their own.
"""
import builtins, logging, os, sqlite3, sys, tempfile, threading, time
import pytest
import filefixtures as F
from conftest import analyse_body, wait_job
from ptb_app import archives, dbmessages, file_messages as M, filetypes, limits, parsing, reading
from ptb_app.parsing import NotATextFile, TooBig, Unreadable, parse

pytestmark = pytest.mark.skipif(not dbmessages.can_read(), reason="this Python cannot open a database from memory")
ME, THEM = "Me", "+48600111222"


def post(client, raw: bytes, name: str = "chat.db"):
    return client.post("/api/upload", files={"file": (name, raw, "application/octet-stream")})


def pairs(p):
    return [(m["who"], m["text"]) for m in p.messages]


def refusal(raw: bytes, name: str = "chat.db") -> Exception:
    with pytest.raises((Unreadable, NotATextFile)) as e: parse(raw, name)
    return e.value


@pytest.fixture()
def utc(monkeypatch):
    monkeypatch.setenv("TZ", "UTC"); time.tzset(); yield
    monkeypatch.undo(); time.tzset()


def zone(monkeypatch, name):
    monkeypatch.setenv("TZ", name); time.tzset()


def bound(cancel_after: int):
    r = reading.begin(f"test-{time.monotonic_ns()}"); calls = [0]
    class Late(threading.Event):
        def is_set(self):
            calls[0] += 1; return calls[0] > cancel_after
    r.cancel = Late(); return r, reading.bind(r)


# ---- the layouts ----------------------------------------------------------------------------------------------------------------------------------------------------------------------

APPLE_PAIRS = [(ME if w == "Bob" else THEM, t) for w, t in F.LINES]


def test_apple_messages_are_read_with_the_right_people_and_times(utc, client):
    raw = F.apple_chat_db(); assert filetypes.sniff(raw) == "database"
    p = parse(raw, "chat.db")
    assert pairs(p) == APPLE_PAIRS and p.format == "csv" and p.kind == "database" and [m["t"] for m in p.messages] == [F.T0 + i * 60 for i in range(6)]
    assert M.DB_TIME_NOTE in p.warnings and "only one speaker" not in " ".join(p.warnings)
    j = post(client, raw).json(); assert j["messages"] == 6 and {x["name"] for x in j["participants"]} == {ME, THEM} and j["first_at"].startswith("2024-03-12T14:05")


def test_apple_dates_in_seconds_and_in_nanoseconds_give_the_same_times(utc):
    a = parse(F.apple_chat_db(), "chat.db"); b = parse(F.apple_chat_db(seconds=True), "sms.db")
    assert [m["t"] for m in a.messages] == [m["t"] for m in b.messages] == [F.T0 + i * 60 for i in range(6)]


def test_apple_words_that_are_only_in_the_attributed_body_are_read_and_a_long_one_too(utc):
    p = parse(F.apple_chat_db(attributed=True), "chat.db"); assert pairs(p) == APPLE_PAIRS
    long = "A long message that goes on and on about the plan. " * 6
    assert dbmessages.typedstream_text(b"\x04\x0bstreamtyped\x84\x84\x08NSString\x01\x94\x84\x01+\x81" + len(long.encode()).to_bytes(2, "little") + long.encode() + b"\x86") == long
    q = parse(F.apple_chat_db(chats=[[(THEM if i % 2 else ME, long, F.T0 + i * 60) for i in range(6)]], attributed=True), "chat.db"); assert q.messages[0]["text"] == long.strip()
    assert dbmessages.typedstream_text(None) is None and dbmessages.typedstream_text(b"nothing here") is None and dbmessages.typedstream_text(b"NSString+\x90abc") is None


def test_reactions_group_changes_and_pictures_are_counted_as_ignored_lines_and_not_read(utc):
    p = parse(F.apple_chat_db(extras=True), "chat.db")
    assert pairs(p) == APPLE_PAIRS and p.ignored == 3 and "Felixa ignored 3 media and system lines." in " ".join(p.warnings)
    assert not any("Loved" in m["text"] or "￼" in m["text"] for m in p.messages)


def test_whatsapp_android_new_and_old_layouts(utc, client):
    for old in (False, True):
        p = parse(F.whatsapp_android_db(old=old), "msgstore.db")
        assert [m["text"] for m in p.messages] == [t for _w, t in F.LINES] and [m["who"] for m in p.messages] == [ME, "48600111221"] * 3 and [m["t"] for m in p.messages] == [F.T0 + i * 60 for i in range(6)], old
    assert post(client, F.whatsapp_android_db(), "msgstore.db").json()["messages"] == 6


def test_whatsapp_for_iphone_and_mac_use_the_names_of_the_contacts(utc):
    p = parse(F.whatsapp_ios_db(), "ChatStorage.sqlite")
    assert pairs(p) == [(ME if w == "Ann" else "Bob", t) for w, t in F.LINES] and [m["t"] for m in p.messages] == [F.T0 + i * 60 for i in range(6)]


def test_an_android_sms_database_names_what_went_out_me(utc):
    p = parse(F.android_sms_db(), "mmssms.db")
    assert pairs(p) == [(ME if w == "Bob" else "+48600111222", t) for w, t in F.LINES] and p.messages[0]["t"] == F.T0


def test_any_table_of_who_wrote_what_and_when_is_read_with_text_times_or_numbers(utc):
    p = parse(F.generic_db(), "notes.sqlite"); assert pairs(p) == F.LINES and p.messages[0]["t"] == F.T0 and M.DB_TIME_NOTE not in p.warnings          # (a time that was text is as written: no note about the time zone)
    q = parse(F.generic_db("messages", ("author", "body", "created_at"), epoch=True), "x.sqlite"); assert pairs(q) == F.LINES and [m["t"] for m in q.messages] == [F.T0 + i * 60 for i in range(6)] and M.DB_TIME_NOTE in q.warnings
    assert str(refusal(F.generic_db("notes", ("title", "color", "size")))) == M.IS_DATABASE


def test_times_are_shown_in_the_time_zone_of_this_computer(monkeypatch):
    zone(monkeypatch, "UTC"); a = parse(F.apple_chat_db(), "chat.db"); zone(monkeypatch, "Asia/Kolkata"); b = parse(F.apple_chat_db(), "chat.db"); zone(monkeypatch, "America/New_York"); c = parse(F.apple_chat_db(), "chat.db")
    zone(monkeypatch, "UTC")
    assert a.messages[0]["t"] == F.T0 and b.messages[0]["t"] == F.T0 + 5.5 * 3600 and c.messages[0]["t"] == F.T0 - 4 * 3600          # the clock time of that computer, as everywhere else in this app (the gaps between messages do not change)
    assert M.DB_TIME_NOTE == "The times in this database are exact moments. Felixa shows them in this computer's time zone."


# ---- one conversation: the one with the most messages ------------------------------------------------------------------------------------------------------------------

def chats(n_small=2):
    big = [(ME if i % 2 else THEM, f"message number {i} in the big conversation", F.T0 + i * 60) for i in range(9)]
    return [[(THEM, "a few words", F.T0), (ME, "and a reply", F.T0 + 60)]] + [big] + [[(THEM, f"one more {k}", F.T0)] for k in range(n_small)]


@pytest.mark.parametrize("make", [lambda c: F.apple_chat_db(chats=c, handles=("+48600111222", "ann@example.com", "bob@example.com", "cy@example.com")), F.whatsapp_android_db, F.whatsapp_ios_db,
                                  lambda c: F.android_sms_db([[("+4860011122" + str(i), t, ts, 2 if w == ME else 1) for w, t, ts in ch] for i, ch in enumerate(c)])])
def test_a_database_with_many_conversations_gives_the_biggest_and_says_how_many(utc, make):
    p = parse(make(chats()), "x.db")
    assert len(p.messages) == 9 and p.messages[0]["text"] == "message number 0 in the big conversation" and M.database_used(4) in p.warnings
    note = M.database_used(4); assert "set aside 3 others" in note and not any(c.isdigit() for c in note.replace("4", "").replace("3", ""))
    assert all("+48" not in w and "message number" not in w and "big conversation" not in w for w in p.warnings)        # never a phone number or a word of the chat in the notes


def test_two_conversations_say_one_other_and_one_conversation_says_nothing(utc):
    assert M.database_used(2) in parse(F.apple_chat_db(chats=chats(0)[:2]), "chat.db").warnings
    assert not any("conversations" in w for w in parse(F.apple_chat_db(), "chat.db").warnings)


def test_a_database_in_wal_mode_is_read_and_the_note_says_the_newest_messages_may_be_missing(utc):
    raw = F.as_wal(F.apple_chat_db()); assert raw[18:20] == b"\x02\x02"
    with pytest.raises(sqlite3.OperationalError):
        c = sqlite3.connect(":memory:"); c.deserialize(raw); c.execute("select count(*) from message")           # as it is, a memory copy of a WAL database cannot be opened ...
    p = parse(raw, "chat.db"); assert pairs(p) == APPLE_PAIRS and M.DB_WAL_NOTE in p.warnings                     # ... so the two bytes are changed in a copy
    assert raw[18:20] == b"\x02\x02" and M.DB_WAL_NOTE not in parse(F.apple_chat_db(), "chat.db").warnings
    assert "newest messages" in M.DB_WAL_NOTE and "second file" in M.DB_WAL_NOTE


def test_a_long_conversation_keeps_the_latest_messages(utc, monkeypatch):
    monkeypatch.setattr(limits, "rows", lambda: 4)
    p = parse(F.apple_chat_db(), "chat.db"); assert pairs(p) == APPLE_PAIRS[-4:] and M.latest_part_note() in p.warnings
    monkeypatch.setattr(limits, "rows", lambda: 100); monkeypatch.setattr(filetypes, "MAX_TEXT_CHARS", 120)         # the characters the memory holds
    q = parse(F.apple_chat_db(), "chat.db"); assert 1 <= len(q.messages) < 6 and M.latest_part_note() in q.warnings


def test_a_big_database_is_read_in_a_moment_and_in_order(utc):
    n = 60_000
    def setup(con):
        F.apple_chat_db  # (the layout of Apple Messages)
        con.executescript("CREATE TABLE handle (ROWID INTEGER PRIMARY KEY, id TEXT); CREATE TABLE message (ROWID INTEGER PRIMARY KEY, text TEXT, attributedBody BLOB, handle_id INTEGER, date INTEGER, is_from_me INTEGER, associated_message_type INTEGER, item_type INTEGER);"
                          "CREATE TABLE chat_message_join (chat_id INTEGER, message_id INTEGER); INSERT INTO handle VALUES (1, '+48600111222');")
        con.executemany("INSERT INTO message VALUES (?, ?, NULL, 1, ?, ?, 0, 0)", [(i, f"message {i}", (F.T0 + i - F.APPLE_EPOCH) * 1_000_000_000, i % 2) for i in range(1, n + 1)])
        con.executemany("INSERT INTO chat_message_join VALUES (1, ?)", [(i,) for i in range(1, n + 1)])
    raw = F.db_bytes(setup); t0 = time.perf_counter(); p = parse(raw, "chat.db")
    assert p.total == n and len(p.messages) == 20_000 and p.messages[0]["text"] == f"message {n - 19_999}" and p.messages[-1]["text"] == f"message {n}" and time.perf_counter() - t0 < 20          # (the app keeps the latest 20,000 messages)


# ---- opened from memory, never a file ---------------------------------------------------------------------------------------------------------------------------------------------

def test_a_database_is_opened_from_memory_and_no_file_is_made(monkeypatch, tmp_path):
    raw_in = F.as_wal(F.apple_chat_db()); opened = []; real_connect = sqlite3.connect          # (made before the connections are counted: the fixture makes its own)
    monkeypatch.setattr(sqlite3, "connect", lambda *a, **k: (opened.append(a[0]), real_connect(*a, **k))[1])
    def no_file(*a, **k): raise AssertionError("a file was opened or made")
    for name in ("mkstemp", "mkdtemp", "NamedTemporaryFile", "TemporaryFile", "SpooledTemporaryFile", "TemporaryDirectory"): monkeypatch.setattr(tempfile, name, no_file)
    real_open = builtins.open
    monkeypatch.setattr(builtins, "open", lambda f, *a, **k: no_file() if isinstance(f, (str, bytes, os.PathLike)) and str(f).endswith((".db", "-wal", "-shm", "-journal", ".sqlite")) else real_open(f, *a, **k))
    before = set(os.listdir(tmp_path)); p = parse(raw_in, "chat.db")
    assert len(p.messages) == 6 and opened == [":memory:"] and set(os.listdir(tmp_path)) == before


def test_when_this_python_cannot_open_a_database_from_memory_the_file_is_refused_as_before(monkeypatch, client):
    monkeypatch.setattr(dbmessages, "can_read", lambda: False)
    r = post(client, F.apple_chat_db()); assert r.status_code == 422 and r.json() == {"code": "not_a_text_file", "message": M.IS_DATABASE}


# ---- hostile and damaged databases -------------------------------------------------------------------------------------------------------------------------------------------------------

def build(sql: str) -> bytes:
    return F.db_bytes(lambda c: c.executescript(sql))


APPLE_TABLES = "CREATE TABLE handle(ROWID INTEGER PRIMARY KEY, id TEXT); CREATE TABLE chat_message_join(chat_id INT, message_id INT);"


def test_a_view_that_never_ends_is_not_run_and_is_not_a_chat():
    raw = build(APPLE_TABLES + "CREATE VIEW message AS WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c) SELECT x AS ROWID, 'a' AS text, 0 AS is_from_me, x AS date, 0 AS handle_id FROM c; INSERT INTO chat_message_join VALUES (1,1);")
    t0 = time.perf_counter(); assert str(refusal(raw)) == M.IS_DATABASE and time.perf_counter() - t0 < 3


def test_a_trigger_never_fires_and_a_virtual_table_is_not_opened():
    raw = build("CREATE TABLE message(ROWID INTEGER PRIMARY KEY, text TEXT, date INT, is_from_me INT, handle_id INT); CREATE TABLE handle(ROWID INTEGER PRIMARY KEY, id TEXT); CREATE TABLE chat_message_join(chat_id INT, message_id INT);"
                "INSERT INTO message VALUES (1,'hi',1,1,0); INSERT INTO chat_message_join VALUES (1,1); CREATE TRIGGER t AFTER INSERT ON handle BEGIN INSERT INTO handle VALUES (NULL, 'x'); END;"
                "CREATE VIRTUAL TABLE docs USING fts5(sender, message);")
    assert [m["text"] for m in parse(raw, "chat.db").messages] == ["hi"]


def test_the_connection_may_only_select(utc):
    db = dbmessages._open(F.apple_chat_db()); con = db.con
    try:
        for sql in ("ATTACH DATABASE '/tmp/ptb-test-x' AS y", "PRAGMA writable_schema = 1", "PRAGMA query_only = OFF", "CREATE TABLE z(a)", "INSERT INTO handle(id) VALUES ('x')", "DELETE FROM message", "UPDATE message SET text = 'x'",
                    "DROP TABLE message", "SELECT load_extension('x')", "SELECT readfile('/etc/passwd')", "SELECT sqlite_version()", "SELECT random()", "VACUUM", "CREATE TEMP TABLE t(a)", "SELECT zeroblob(1000000000)"):
            with pytest.raises(sqlite3.DatabaseError): con.execute(sql)
        assert con.execute("SELECT count(*) FROM message").fetchone() == (6,) and not os.path.exists("/tmp/ptb-test-x")
    finally: con.close()


def test_stop_ends_a_query_that_would_take_a_long_time():
    def setup(con):
        con.executescript("CREATE TABLE message(ROWID INTEGER PRIMARY KEY, text TEXT, date INT, is_from_me INT, handle_id INT); CREATE TABLE handle(ROWID INTEGER PRIMARY KEY, id TEXT); CREATE TABLE chat_message_join(chat_id INT, message_id INT);")
        con.executemany("INSERT INTO message VALUES (?,?,?,?,0)", [(i, "x", i, 0) for i in range(1, 3001)])
        con.executemany("INSERT INTO chat_message_join VALUES (1, ?)", [(i,) for i in range(1, 3001)] * 400)             # every message 400 times: a join of 1.2 million rows
    raw = F.db_bytes(setup); r, token = bound(cancel_after=120)
    try:
        t0 = time.perf_counter()
        with pytest.raises(reading.Cancelled): parse(raw, "chat.db")
        assert time.perf_counter() - t0 < 10
    finally: reading.unbind(token); reading.end(r)


def test_a_cell_of_20_megabytes_cuts_the_read_short_and_keeps_what_was_read_first():
    def setup(con):
        con.executescript("CREATE TABLE message(ROWID INTEGER PRIMARY KEY, text TEXT, date INT, is_from_me INT, handle_id INT); CREATE TABLE handle(ROWID INTEGER PRIMARY KEY, id TEXT); CREATE TABLE chat_message_join(chat_id INT, message_id INT);")
        con.execute("INSERT INTO message VALUES (1, ?, 1, 0, 0)", ("a" * (20 << 20),))                                  # the OLDEST message: the newest are read first
        con.executemany("INSERT INTO message VALUES (?,?,?,?,0)", [(i, f"fine {i}", i, 1) for i in range(2, 5)])
        con.executemany("INSERT INTO chat_message_join VALUES (1, ?)", [(i,) for i in range(1, 5)])
    p = parse(F.db_bytes(setup), "chat.db"); texts = [m["text"] for m in p.messages]; assert texts in (["fine 3", "fine 4"], ["fine 2", "fine 3", "fine 4"]) and M.DB_CUT_OFF in p.warnings          # (Python's sqlite3 steps to the next row before it hands over the row before: the last one before the damage can be lost)
    assert "damage" in M.DB_CUT_OFF


def test_damaged_cut_empty_random_and_locked_files_are_refused_in_plain_words(client):
    good = F.apple_chat_db(); rnd = bytearray(good)
    for i in range(100, len(rnd), 97): rnd[i] = (rnd[i] * 7 + 13) % 256
    head = b"SQLite format 3\x00"
    for label, raw in (("cut in half", good[:len(good) // 2]), ("scattered damage", bytes(rnd)), ("header only", head + b"\x00" * 84), ("header and random bytes", head + F.garbage(300, fragments=False)), ("a header and nothing", head),
                       ("other tables only", build("CREATE TABLE notes(id INTEGER PRIMARY KEY, title TEXT); INSERT INTO notes VALUES (1,'x');")), ("no tables at all", build("CREATE TABLE a(b);")), ("an empty chat", build(APPLE_TABLES + "CREATE TABLE message(ROWID INTEGER PRIMARY KEY, text TEXT, date INT, is_from_me INT, handle_id INT);"))):
        r = post(client, raw); assert r.status_code == 422 and r.json() == {"code": "not_a_text_file", "message": M.IS_DATABASE}, label
    assert filetypes.sniff(F.garbage(8192, seed=11, fragments=False)) == "binary"                                    # a locked database (SQLCipher) has no header: it is "not a chat file", or "locked or packed" when big


def test_a_database_over_its_share_of_the_memory_is_refused_in_plain_words(monkeypatch, client):
    monkeypatch.setattr(limits, "database_budget", lambda: 1000)
    r = post(client, F.apple_chat_db()); assert r.status_code == 413 and r.json() == {"code": "too_large", "message": M.TOO_BIG_MEMORY}
    monkeypatch.undo(); monkeypatch.setattr(limits, "physical_memory", lambda: 48 * 1024 ** 3)
    assert limits.database_budget() == 3 * 1024 ** 3 and limits.DATABASE_SHARE == 16 and limits.database_budget() < limits.upload_cap(True) and filetypes.is_container(F.apple_chat_db())
    monkeypatch.setattr(limits, "physical_memory", lambda: 256 * 1024 ** 2); assert limits.database_budget() == limits.MIN_BUDGET


# ---- a database inside an archive -------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_database_inside_a_zip_or_a_7z_is_read(utc):
    p = parse(F.zip_of([("Library/Messages/chat.db", F.apple_chat_db()), ("photo.jpg", F.jpeg())]), "x.zip")
    assert pairs(p) == APPLE_PAIRS and p.kind == "zip+database" and p.warnings[0] == 'Felixa opened the archive and read the file "chat.db".'
    assert len(parse(F.make_7z([("msgstore.db", F.whatsapp_android_db())]), "x.7z").messages) == 6
    assert "database" not in archives.MEDIA_KINDS and archives.hint("a/chat.db") > archives.hint("a/other.db") == 0 and archives.hint("ChatStorage.sqlite") > 0
    q = parse(F.zip_of([("notes.txt", F.WA_CHAT.encode()), ("chat.db", F.apple_chat_db(chats=chats()))]), "x.zip"); assert len(q.messages) == 9          # the one with the most messages wins


# ---- no word of the database in a refusal or the log -----------------------------------------------------------------------------------------------------------------------------------

def test_no_word_of_a_database_is_in_a_refusal_or_in_the_log(client, caplog):
    caplog.set_level(logging.DEBUG); secret = "zebrasecret"
    good = F.apple_chat_db(chats=[[(ME, secret + " word", F.T0), (THEM, "reply " + secret, F.T0 + 60)]])
    for raw in (good[:len(good) // 2], good[:5000], F.generic_db("notes", ("title", "color", "size")).replace(b"Ann", secret.encode()[:3])):
        r = post(client, raw); assert r.status_code == 422 and secret not in r.text
    assert post(client, good).status_code == 200
    assert secret not in caplog.text and "SELECT" not in caplog.text and "upload kind=database format=csv" in caplog.text


def test_an_android_sms_draft_is_nobodys_message_and_is_counted_as_an_ignored_line(utc):
    """The reviewer's finding (2026-11-03): type 3 is a draft that was never sent; it was read as a message from the contact."""
    rows = [("+48600111222", "hello there", F.T0, 1), ("+48600111222", "a draft I never sent", F.T0 + 60, 3), ("+48600111222", "hi, how are you", F.T0 + 120, 2)]
    p = parse(F.android_sms_db([rows]), "mmssms.db")
    assert [t for _w, t in pairs(p)] == ["hello there", "hi, how are you"] and "a draft I never sent" not in " ".join(m["text"] for m in p.messages)
