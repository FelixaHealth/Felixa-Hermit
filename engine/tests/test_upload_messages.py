"""GET /api/uploads/{id}/messages: the Teach page of Hermit reads back what the file reader found, whatever kind of file it was."""
import io, json, zipfile
import filefixtures as F
from conftest import *            # noqa: F401,F403  (the app and client fixtures)

def up(client, raw, name="chat.txt"):
    r = client.post("/api/upload", files={"file": (name, raw, "application/octet-stream")}); assert r.status_code == 200, r.text
    return r.json()["upload_id"]

def test_text_chat_messages_come_back_in_order(client):
    uid = up(client, F.WA_CHAT.encode())
    d = client.get(f"/api/uploads/{uid}/messages").json()
    assert d["messages"] and all(set(m) == {"n", "who", "text", "at"} for m in d["messages"])
    assert [m["n"] for m in d["messages"]] == sorted(m["n"] for m in d["messages"])

def test_json_and_csv_and_zip_are_read_by_the_same_reader(client):
    csv = "Sender,Message,Time\nAnn,hello there,2026-11-01 10:00\nBob,hi,2026-11-01 10:01\nAnn,ready?,2026-11-01 10:02\n".encode()
    assert [m["who"] for m in client.get(f"/api/uploads/{up(client, csv, 'x.csv')}/messages").json()["messages"]] == ["Ann", "Bob", "Ann"]
    js = json.dumps([{"sender_name": "Ann", "content": "one", "timestamp_ms": 1790000000000}, {"sender_name": "Bob", "content": "two", "timestamp_ms": 1790000060000}]).encode()
    assert len(client.get(f"/api/uploads/{up(client, js, 'm.json')}/messages").json()["messages"]) == 2
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z: z.writestr("_chat.txt", F.WA_CHAT)
    assert client.get(f"/api/uploads/{up(client, buf.getvalue(), 'chat.zip')}/messages").json()["messages"]

def test_unknown_or_forgotten_upload_is_404(client):
    assert client.get("/api/uploads/nope/messages").status_code == 404
    uid = up(client, F.WA_CHAT.encode()); client.delete(f"/api/uploads/{uid}")
    assert client.get(f"/api/uploads/{uid}/messages").status_code == 404
