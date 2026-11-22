"""The browser reader for a copy of the Messages database (docs/mockups/chatdb.js): made-up database, read by node, nothing real."""
import json, shutil, sqlite3, subprocess
from pathlib import Path
import pytest

JS = Path(__file__).resolve().parent.parent / "docs" / "mockups" / "chatdb.js"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def att(t):
    b = t.encode(); n = len(b)
    ln = bytes([n]) if n < 128 else b"\x81" + n.to_bytes(2, "little")
    return b"\x04\x0bstreamtyped\x81\xe8\x03\x84\x01@\x84\x84\x84\x12NSAttributedString\x00\x84\x84\x08NSObject\x00\x85\x92\x84\x84\x84\x08NSString\x01\x94\x84\x01+" + ln + b + b"\x86\x84\x02iI\x01"


def make(path):
    c = sqlite3.connect(path)
    c.executescript("""CREATE TABLE message (ROWID INTEGER PRIMARY KEY AUTOINCREMENT, guid TEXT UNIQUE NOT NULL, text TEXT, handle_id INTEGER DEFAULT 0, date INTEGER, is_from_me INTEGER DEFAULT 0, associated_message_type INTEGER DEFAULT 0, attributedBody BLOB);
CREATE TABLE chat_message_join (chat_id INTEGER, message_id INTEGER, PRIMARY KEY (chat_id, message_id));""")
    base = 700000000 * 10**9
    for i in range(600):                       # enough rows for a tree of several pages
        t = f"message {i} " + ("long " * 900 if i == 7 else "hello")   # one text longer than a page
        mine = i % 3 == 0
        c.execute("insert into message(guid,text,handle_id,date,is_from_me,attributedBody) values (?,?,?,?,?,?)",
                  (f"m{i}", None if i % 4 == 0 else t, 0 if mine else 1 + i % 2, base + i * 30 * 10**9, int(mine), att(t) if i % 4 == 0 else None))
        c.execute("insert into chat_message_join values (1,?)", (i + 1,))
    c.execute("insert into message(guid,text,handle_id,date,associated_message_type) values ('r','Liked it',1,?,2000)", (base + 10**13,))
    c.execute("insert into chat_message_join values (1,601)")
    c.commit(); c.close()


def run(db):
    code = f"const fs=require('fs'),C=require({json.dumps(str(JS))});const L=C.chats(fs.readFileSync({json.dumps(str(db))}));console.log(JSON.stringify({{n:L.map(x=>x.count),e:C.exportChat(L[0])}}))"
    return json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)


def test_a_chat_is_read_with_text_encoded_text_and_long_text_and_reactions_are_left_out(tmp_path):
    db = tmp_path / "chat.db"; make(db)
    r = run(db); m = r["e"]["messages"]
    assert r["n"] == [600] and r["e"]["message_count"] == 600 and r["e"]["schema_version"] == "felixa.messages.privacy.v1"
    assert m[0]["text"] == "message 0 hello" and m[4]["text"] == "message 4 hello"      # 0 and 4 were stored only in the encoded field
    assert len(m[7]["text"]) > 4000 and not any("Liked it" in x["text"] for x in m)
    assert {x["sender_alias"] for x in m} == {"Person-001", "Person-002", "Person-003"} and m[0]["seconds_since_start"] == 0 and m[599]["seconds_since_start"] == 599 * 30
    assert "+1555" not in json.dumps(r)


def test_a_file_that_is_not_a_database_is_refused_in_plain_words(tmp_path):
    bad = tmp_path / "x.db"; bad.write_bytes(b"hello" * 100)
    code = f"const C=require({json.dumps(str(JS))});try{{C.chats(require('fs').readFileSync({json.dumps(str(bad))}))}}catch(e){{console.log(e.message)}}"
    assert "not a Messages database" in subprocess.run(["node", "-e", code], capture_output=True, text=True).stdout
