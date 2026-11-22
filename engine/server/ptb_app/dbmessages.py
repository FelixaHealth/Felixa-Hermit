"""A chat out of a message DATABASE (SQLite), read in memory with the standard library only. Nothing is written to disk (not even a temporary file), no program is started, and never a word of the database is in
a message or a log.

Which databases: Apple Messages (`chat.db` on a Mac, `sms.db` in an iPhone backup), WhatsApp for Android (`msgstore.db`, also the older layout with a `messages` table), WhatsApp for iPhone and Mac
(`ChatStorage.sqlite`), the SMS database of an Android phone (`mmssms.db`, a table called `sms`) and any table that has a column for who wrote it and a column for the text (the same column names the CSV reader
looks for). A database holds MANY conversations: the one with the most messages is read, and the notes say how many there were. Nothing else in the file is looked at: no contact list, no attachment.

The result is a table of text (Speaker, Text, Time) that the normal reader takes from there (parsing._csv), exactly as convert.mail_table does for mail. A message that you wrote is "Me". A time that the database holds
as an exact moment is shown in this computer's time zone (the notes say so). A reaction, a group change and a message that is only a picture are lines with no words: they are counted as ignored lines.

A database file is made by somebody else and can be hostile, so it is opened like this (every step is tested in tests/test_upload_databases.py):
  - from memory (`Connection.deserialize`): SQLite copies the bytes into its own memory; the file is never opened;
  - a database in "WAL mode" says so in its header and could not be opened from memory: the two header bytes are changed to "ordinary" (its newest messages are in a second file, `-wal`, that was not sent: the notes say so);
  - SQLite's own safety switches: defensive mode, an untrusted schema, no views, no triggers, no loading of extensions, no attached files, short queries, no cell over 8 MB;
  - an authorizer that allows nothing but SELECT, reading columns and five harmless functions (`count`, `min`, `max`, `length`, `coalesce` ...): no PRAGMA, no ATTACH, no write, no `readfile`;
  - the database is read-only (`query_only`);
  - a progress handler, called every thousand steps of SQLite's machine, asks `reading.check()`: Stop works even in the middle of one query that would never end;
  - a size cap of its own (`limits.database_budget()`: 1/16 of the memory, because the peak is about three times the file), and at most `limits.rows()` rows and `filetypes.chars_cap()` characters are taken, the latest ones;
  - the messages are read newest first in the order of the table's own row numbers, a row at a time (never sorted by SQLite, which would hold every wide row at once), then put in time order here;
  - any error in the middle of a read keeps the messages read so far and says so.
Not tried on real databases (none was at hand when this was written): see HANDOFF.md, 'Added on 2026-11-03'.
"""
from __future__ import annotations
import csv, io, re, sqlite3, time
from datetime import datetime

from . import file_messages as M, filetypes, limits, reading
from .filetypes import Extracted, NotATextFile, TooBig

APPLE_EPOCH = 978_307_200
SAFE_FUNCTIONS = frozenset(("count", "min", "max", "coalesce", "length", "typeof", "substr", "ifnull", "lower"))
CELL_MAX = 8 << 20                       # no cell may be bigger than this
TABLES_MAX = 4000                        # tables that are looked at
CHECK_EVERY = 4096                       # rows between two looks at Stop in our own loops (SQLite's own steps are watched by the progress handler)


def can_read() -> bool:
    """This Python can open a database from memory and set SQLite's safety switches (3.11 and 3.12 and newer). Else the file is refused as it always was."""
    c = sqlite3.Connection
    return hasattr(c, "deserialize") and hasattr(c, "setconfig") and hasattr(sqlite3, "SQLITE_DBCONFIG_DEFENSIVE")


class _Stopped(Exception):
    """The progress handler saw a Stop (the statement was interrupted)."""


class _Db:
    """An opened database and what the guards need to know."""
    def __init__(self, con: sqlite3.Connection, wal: bool): self.con = con; self.wal = wal; self.stopped = False


def _open(raw: bytes) -> _Db:
    """The bytes of a database as an in-memory connection that can only SELECT. Raises sqlite3.Error when it is not a database (or is damaged, or locked)."""
    wal = raw[18:20] == b"\x02\x02"
    data = raw[:18] + b"\x01\x01" + raw[20:] if wal else raw                  # (a copy: the bytes that were uploaded are not changed)
    con = sqlite3.connect(":memory:", check_same_thread=False)
    db = _Db(con, wal)
    try:
        con.deserialize(data)
        del data
        for op, on in ((sqlite3.SQLITE_DBCONFIG_DEFENSIVE, True), (sqlite3.SQLITE_DBCONFIG_TRUSTED_SCHEMA, False), (sqlite3.SQLITE_DBCONFIG_ENABLE_VIEW, False), (sqlite3.SQLITE_DBCONFIG_ENABLE_TRIGGER, False),
                       (sqlite3.SQLITE_DBCONFIG_ENABLE_LOAD_EXTENSION, False)):
            con.setconfig(op, on)
        con.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, CELL_MAX)
        con.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 20_000)
        con.setlimit(sqlite3.SQLITE_LIMIT_VDBE_OP, 20_000)
        con.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
        con.text_factory = lambda b: b.decode("utf-8", "replace")             # a text cell with bytes that are not text is read with replacement characters, never an error
        con.execute("PRAGMA temp_store = MEMORY")                              # (SQLite would put what it sorts and groups in a temporary FILE when it is big: never)
        con.execute("PRAGMA query_only = ON")
        def tick() -> int:
            try: reading.check()
            except reading.Cancelled: db.stopped = True; return 1              # a non-zero answer stops the statement: SQLite says "interrupted"
            return 0
        con.set_progress_handler(tick, 1000)
        def auth(action, a1, a2, dbname, source):
            if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ): return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_FUNCTION and (a2 or "").lower() in SAFE_FUNCTIONS: return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY
        con.set_authorizer(auth)
        con.execute("SELECT count(*) FROM sqlite_master").fetchone()           # fails here when this is not a database (or is damaged, or locked)
    except BaseException:
        try: con.close()
        except Exception: pass
        raise
    return db


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _tables(db: _Db) -> dict[str, list[str]]:
    """{table name: [column names]} for the real tables (views are switched off, virtual tables are left out: they can need code that is not here)."""
    out: dict[str, list[str]] = {}
    for name, sql in db.con.execute("SELECT name, sql FROM sqlite_master WHERE type = 'table' AND substr(name, 1, 7) != 'sqlite_' LIMIT ?", (TABLES_MAX,)).fetchall():
        if re.match(r"\s*create\s+virtual", sql or "", re.I): continue
        try: out[name] = [d[0] for d in db.con.execute(f"SELECT * FROM {_q(name)} LIMIT 0").description]
        except sqlite3.Error:
            if db.stopped: raise
            continue                                                        # a table that cannot be read is not one of ours
    return out


def _s(v) -> str:
    if v is None: return ""
    if isinstance(v, (bytes, bytearray)): return bytes(v).decode("utf-8", "replace")
    return str(v)


def _clock(secs: float) -> str:
    try: return datetime.fromtimestamp(secs).strftime("%Y-%m-%d %H:%M:%S")             # this computer's own time zone
    except (OverflowError, OSError, ValueError): return ""


def when_apple(v) -> str:
    """Apple's date: nanoseconds (macOS 10.13 and newer, iOS 11 and newer) or seconds since 2001-01-01. 0 and nothing are "no time"."""
    try: v = float(v)
    except (TypeError, ValueError): return ""
    if v == 0: return ""
    return _clock((v / 1e9 if abs(v) > 1e11 else v) + APPLE_EPOCH)


def _num(v) -> float | None:
    """A date as a number to sort by; None for no date."""
    try: return float(v) or None
    except (TypeError, ValueError): return None


def when_ms(v) -> str:
    try: v = float(v)
    except (TypeError, ValueError): return ""
    return _clock(v / 1000) if v else ""


def when_generic(v) -> str:
    """A time column of a table with no known layout: text is kept as it is; a number is a moment in seconds or milliseconds since 1970 (as people write them) and becomes a clock time."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if v > 1e11: return when_ms(v)
        if v > 1e8: return _clock(v)
    return _s(v)


def typedstream_text(blob) -> str | None:
    """The words of an Apple message that has no `text` but an `attributedBody` (a typedstream: the text follows "NSString" and a "+" marker, then its length). None when it cannot be read."""
    if not blob: return None
    blob = bytes(blob) if not isinstance(blob, bytes) else blob
    i = blob.find(b"NSString")
    if i < 0: return None
    j = blob.find(b"+", i)
    if j < 0 or j + 2 > len(blob): return None
    n = blob[j + 1]; p = j + 2
    if n == 0x81: n = int.from_bytes(blob[p:p + 2], "little"); p += 2
    elif n == 0x82: n = int.from_bytes(blob[p:p + 4], "little"); p += 4
    elif n >= 0x80: return None
    return blob[p:p + n].decode("utf-8", "replace") if n and p + n <= len(blob) else None


class Read:
    """What a layout found: the rows oldest first (Speaker, Text, Time unless `header` says other columns), how many messages the conversation has, how many conversations there are, whether only the latest part was
    taken, whether the times are exact moments that were turned into this computer's time, and notes of its own."""
    def __init__(self, rows, total: int, chats: int, cut: bool, times: bool = True, extra: list[str] | None = None, header=("Speaker", "Text", "Time"), text_at: int = 1, time_at: int = 2):
        self.rows, self.total, self.chats, self.cut, self.times, self.extra, self.header, self.text_at, self.time_at = rows, total, chats, cut, times, extra or [], list(header), text_at, time_at


def _take(db: _Db, sql: str, args: tuple, make, cap_rows: int | None = None) -> tuple[list, bool, bool]:
    """(rows oldest first, was it cut by the memory, did an error cut it short). `sql` gives the NEWEST rows first, streamed in the order of the table's row numbers (so SQLite sorts nothing), and a limit keeps the
    latest part. `make` turns a database row into ((Speaker, Text, Time), when): `when` is the date as a number (or None), and the rows are put in time order here when every one has a time."""
    rows: list = []; whens: list = []; chars = 0; cap = filetypes.chars_cap(); limit = cap_rows or limits.rows(); cut = broken = False
    try:
        cur = db.con.execute(sql, args)
        for k, r in enumerate(cur):
            if not k % CHECK_EVERY: reading.check(); reading.report(f"Reading the database: {k:,} messages so far.")
            row, when = make(r); rows.append(row); whens.append(when); chars += sum(len(x) + 1 for x in row)
            if len(rows) >= limit or chars > cap: cut = True; break
    except sqlite3.Error:
        if db.stopped: raise reading.Cancelled() from None
        broken = True
    rows.reverse(); whens.reverse()
    if rows and all(w for w in whens):                                       # (a sync can bring an old message late: the order of the row numbers is not always the order of the times)
        order = sorted(range(len(rows)), key=whens.__getitem__); rows = [rows[i] for i in order]
    return rows, cut, broken


def _best(db: _Db, sql: str, args: tuple = ()) -> tuple[int, int, int] | None:
    """(the id of the conversation with the most messages, its messages, how many conversations) from a query that gives `(id, count)` rows ordered by count; None when there is none."""
    try:
        rows = db.con.execute(sql, args).fetchall()
    except sqlite3.Error:
        if db.stopped: raise reading.Cancelled() from None
        raise
    rows = [r for r in rows if r[0] is not None]
    return (rows[0][0], rows[0][1], len(rows)) if rows else None


def _need(cols: dict, want: dict) -> bool:
    return all(t in cols and w <= set(cols[t]) for t, w in want.items())


# ---- the layouts ------------------------------------------------------------------------------------------------------------------------------------------------------------------

def apple(db: _Db, cols: dict) -> Read | None:
    if not _need(cols, {"message": {"ROWID", "date", "is_from_me", "handle_id"}, "handle": {"ROWID", "id"}, "chat_message_join": {"chat_id", "message_id"}}): return None
    if "text" not in cols["message"] and "attributedBody" not in cols["message"]: return None
    best = _best(db, "SELECT chat_id, count(*) FROM chat_message_join GROUP BY chat_id ORDER BY count(*) DESC LIMIT 1000000")
    if not best: return None
    m = cols["message"]
    sql = (f"SELECT {'m.text' if 'text' in m else 'NULL'}, {'m.attributedBody' if 'attributedBody' in m else 'NULL'}, m.is_from_me, m.date, h.id, {'m.associated_message_type' if 'associated_message_type' in m else '0'}, "
           f"{'m.item_type' if 'item_type' in m else '0'} FROM message m LEFT JOIN handle h ON h.ROWID = m.handle_id WHERE m.ROWID IN (SELECT message_id FROM chat_message_join WHERE chat_id = ?) ORDER BY m.ROWID DESC")
    def make(r):
        text, body, mine, date, hid, assoc, item = r; when = when_apple(date)
        if (assoc or 0) or (item or 0): return ("", "", when), _num(date)                       # a reaction ("Loved ...") or a group change: an ignored line, counted
        t = _s(text) if text else (typedstream_text(body) or "")
        return ("Me" if mine else _s(hid), t.replace("￼", "").strip(), when), _num(date)   # (U+FFFC is the sign for an attached picture or file)
    rows, cut, broken = _take(db, sql, (best[0],), make)
    return Read(rows, best[1], best[2], cut, True, [M.DB_CUT_OFF] * broken)


def whatsapp_android(db: _Db, cols: dict) -> Read | None:
    if _need(cols, {"message": {"_id", "chat_row_id", "from_me", "timestamp", "text_data"}, "jid": {"_id", "raw_string"}, "chat": {"_id", "jid_row_id"}}):
        best = _best(db, "SELECT chat_row_id, count(*) FROM message GROUP BY chat_row_id ORDER BY count(*) DESC LIMIT 1000000")
        if not best: return None
        sender = "sender_jid_row_id" in cols["message"]
        sql = (f"SELECT m.text_data, m.from_me, m.timestamp, {'sj.raw_string' if sender else 'NULL'}, cj.raw_string FROM message m JOIN chat c ON c._id = m.chat_row_id LEFT JOIN jid cj ON cj._id = c.jid_row_id "
               f"{'LEFT JOIN jid sj ON sj._id = m.sender_jid_row_id' if sender else ''} WHERE m.chat_row_id = ? ORDER BY m._id DESC")
        def make(r):
            text, mine, ts, sj, cj = r
            return ("Me" if mine else _s(sj or cj).split("@")[0], _s(text).strip(), when_ms(ts)), _num(ts)
        rows, cut, broken = _take(db, sql, (best[0],), make)
        return Read(rows, best[1], best[2], cut, True, [M.DB_CUT_OFF] * broken)
    if _need(cols, {"messages": {"_id", "key_remote_jid", "key_from_me", "data", "timestamp"}}):                       # the older layout: one table, the chat is the jid it was sent to
        best = _best(db, "SELECT key_remote_jid, count(*) FROM messages GROUP BY key_remote_jid ORDER BY count(*) DESC LIMIT 1000000")
        if not best: return None
        res = "remote_resource" in cols["messages"]
        sql = f"SELECT data, key_from_me, timestamp, {'remote_resource' if res else 'NULL'}, key_remote_jid FROM messages WHERE key_remote_jid = ? ORDER BY _id DESC"
        def make_old(r):
            text, mine, ts, who, jid = r
            return ("Me" if mine else _s(who or jid).split("@")[0], _s(text).strip(), when_ms(ts)), _num(ts)
        rows, cut, broken = _take(db, sql, (best[0],), make_old)
        return Read(rows, best[1], best[2], cut, True, [M.DB_CUT_OFF] * broken)
    return None


def whatsapp_apple(db: _Db, cols: dict) -> Read | None:
    if not _need(cols, {"ZWAMESSAGE": {"Z_PK", "ZTEXT", "ZISFROMME", "ZMESSAGEDATE", "ZCHATSESSION"}, "ZWACHATSESSION": {"Z_PK", "ZPARTNERNAME"}}): return None
    best = _best(db, "SELECT ZCHATSESSION, count(*) FROM ZWAMESSAGE GROUP BY ZCHATSESSION ORDER BY count(*) DESC LIMIT 1000000")
    if not best: return None
    member = "ZWAGROUPMEMBER" in cols and "ZGROUPMEMBER" in cols["ZWAMESSAGE"] and {"Z_PK", "ZCONTACTNAME", "ZMEMBERJID"} <= set(cols["ZWAGROUPMEMBER"])
    sql = (f"SELECT m.ZTEXT, m.ZISFROMME, m.ZMESSAGEDATE, s.ZPARTNERNAME, {'g.ZCONTACTNAME, g.ZMEMBERJID' if member else 'NULL, NULL'} FROM ZWAMESSAGE m LEFT JOIN ZWACHATSESSION s ON s.Z_PK = m.ZCHATSESSION "
           f"{'LEFT JOIN ZWAGROUPMEMBER g ON g.Z_PK = m.ZGROUPMEMBER' if member else ''} WHERE m.ZCHATSESSION = ? ORDER BY m.Z_PK DESC")
    def make(r):
        text, mine, d, partner, gname, gjid = r
        return ("Me" if mine else _s(gname) or _s(gjid).split("@")[0] or _s(partner), _s(text).strip(), when_apple(d)), _num(d)
    rows, cut, broken = _take(db, sql, (best[0],), make)
    return Read(rows, best[1], best[2], cut, True, [M.DB_CUT_OFF] * broken)


SMS_HEADER = ("contact_name", "address", "body", "date", "type")          # the names the reader of a phone's SMS backup knows: it calls what went out "Me" when the same contact has messages that came in


def android_sms(db: _Db, cols: dict) -> Read | None:
    if not _need(cols, {"sms": {"address", "body", "date", "type"}}): return None
    key = "thread_id" if "thread_id" in cols["sms"] else "address"
    best = _best(db, f"SELECT {key}, count(*) FROM sms GROUP BY {key} ORDER BY count(*) DESC LIMIT 1000000")
    if not best: return None
    def make(r):
        addr, body, ts, kind = r
        if kind == 3: return (_s(addr), _s(addr), "", when_ms(ts), "1"), _num(ts)                                          # 3 is a draft that was never sent: nobody wrote it to the other person (an empty row, counted as an ignored line)
        return (_s(addr), _s(addr), _s(body).strip(), when_ms(ts), "2" if kind in (2, 4, 5, 6) else "1"), _num(ts)          # 1 came in, 2 went out (4 to 6: waiting to go, or failed)
    rows, cut, broken = _take(db, f"SELECT address, body, date, type FROM sms WHERE {key} = ? ORDER BY rowid DESC", (best[0],), make)
    return Read(rows, best[1], best[2], cut, True, [M.DB_CUT_OFF] * broken, SMS_HEADER, 2, 3)


def generic(db: _Db, cols: dict) -> Read | None:
    """Any table that has a column for who wrote it and a column for the text (the words the CSV reader looks for). The table with the most rows is read, all of it as one conversation."""
    from . import parsing                                                     # (late: parsing imports filetypes, which imports this)
    best = None
    for t, cs in cols.items():
        low = {re.sub(r"[\s\-]+", "_", c.lower()): c for c in cs}
        w = next((low[k] for k in parsing._WHO if k in low), None); x = next((low[k] for k in parsing._TXT if k in low), None); y = next((low[k] for k in parsing._TIM if k in low), None)
        if not (w and x): continue
        try: n = db.con.execute(f"SELECT count(*) FROM {_q(t)}").fetchone()[0]
        except sqlite3.Error:
            if db.stopped: raise reading.Cancelled() from None
            continue
        if n and (best is None or n > best[0]): best = (n, t, w, x, y)
    if not best: return None
    n, t, w, x, y = best
    turned = []
    def make(r):
        if isinstance(r[2], (int, float)) and not isinstance(r[2], bool) and r[2] > 1e8: turned.append(1)
        return (_s(r[0]), _s(r[1]), when_generic(r[2])), (_num(r[2]) if isinstance(r[2], (int, float)) else None)
    rows, cut, broken = _take(db, f"SELECT {_q(w)}, {_q(x)}, {_q(y) if y else 'NULL'} FROM {_q(t)} ORDER BY rowid DESC", (), make)
    return Read(rows, n, 1, cut, bool(turned), [M.DB_CUT_OFF] * broken)


LAYOUTS = (apple, whatsapp_android, whatsapp_apple, android_sms, generic)


def read_database(raw: bytes) -> Extracted:
    """The latest part of the conversation with the most messages in a database, as a table of text. Raises NotATextFile (not a database that holds a chat, damaged or locked; or this Python cannot open a database
    from memory), TooBig or reading.Cancelled."""
    if not can_read(): raise NotATextFile(M.IS_DATABASE)
    if len(raw) > limits.database_budget(): raise TooBig(M.TOO_BIG_MEMORY)
    reading.report("Opening the database.")
    try: db = _open(raw)
    except MemoryError: raise TooBig(M.OUT_OF_MEMORY) from None
    except sqlite3.Error:
        raise NotATextFile(M.IS_DATABASE) from None
    try:
        try:
            cols = _tables(db)
            got = None
            for layout in LAYOUTS:
                reading.check()
                got = layout(db, cols)
                if got: break
        except sqlite3.Error:
            if db.stopped: raise reading.Cancelled() from None
            raise NotATextFile(M.IS_DATABASE) from None
    finally:
        try: db.con.close()
        except Exception: pass
    if got is None or not any(r[got.text_at] for r in got.rows): raise NotATextFile(M.IS_DATABASE)
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n"); w.writerow(got.header)
    for r in got.rows: w.writerow(r)
    warns: list[str] = []
    if got.chats > 1: warns.append(M.database_used(got.chats))
    if db.wal: warns.append(M.DB_WAL_NOTE)
    if got.times and any(r[got.time_at] for r in got.rows): warns.append(M.DB_TIME_NOTE)
    if got.cut: warns.append(M.latest_part_note())
    warns += got.extra
    return Extracted(buf.getvalue(), "database", warns)
