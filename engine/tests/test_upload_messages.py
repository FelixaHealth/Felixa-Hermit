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

def test_a_recording_keeps_the_name_and_the_times_it_was_given(client):
    csv = b"Speaker,Text,Timestamp\nSpeaker 1,hello there,2026-11-01 10:00:00\nSpeaker 2,hi,2026-11-01 10:00:07\n"
    r = client.post("/api/sources/upload", files={"file": ("x.csv", csv, "text/csv")}, data={"label": "  Recording   1 Nov  " + "x" * 90})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["label"].startswith("Recording 1 Nov x") and len(d["label"]) == 60 and d["people"] == 2 and d["first_at"].startswith("2026-11-01")
    assert client.post("/api/sources/upload", files={"file": ("x.csv", csv, "text/csv")}).json()["label"] == "Text file"
    csv = b"Speaker,Text,seconds_since_start\nSpeaker 1,hello there,0\nSpeaker 2,hi,7\n"
    assert client.post("/api/sources/upload", files={"file": ("y.csv", csv, "text/csv")}).json()["relative_times"] is True


# --- the speech files of the Record button (ptb_app/voice_assets.py): only the listed files, nothing downloaded here
from ptb_app import voice_assets as V  # noqa: E402

TINY = "Xenova/whisper-tiny/resolve/main/config.json"


@pytest.mark.parametrize("path", [TINY, "Xenova/whisper-base/resolve/main/onnx/encoder_model_quantized.onnx",
                                  "onnx-community/wespeaker-voxceleb-resnet34-LM/resolve/main/onnx/model_quantized.onnx"])
def test_listed_model_files_are_wanted(path):
    assert V.WANTED.fullmatch(path)


@pytest.mark.parametrize("path", ["", "../secret", "Xenova/whisper-tiny/resolve/main/../../x", "Xenova/whisper-large/resolve/main/config.json",
                                  "Xenova/whisper-tiny/resolve/main/model.bin", TINY + "?x=1", "/etc/passwd"])
def test_nothing_else_is_served_or_downloaded(path, monkeypatch):
    monkeypatch.setattr(V.urllib.request, "urlopen", lambda *a, **k: pytest.fail("must not download"))
    assert V.model_file(path) is None


def test_a_kept_file_is_served_without_a_download(tmp_path, monkeypatch):
    monkeypatch.setenv("FELIXA_WHISPER_DIR", str(tmp_path))
    monkeypatch.setattr(V.urllib.request, "urlopen", lambda *a, **k: pytest.fail("must not download"))
    (tmp_path / "Xenova/whisper-tiny/resolve/main").mkdir(parents=True)
    (tmp_path / TINY).write_text("{}")
    assert V.model_file(TINY) == tmp_path / TINY


def test_a_download_that_fails_leaves_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("FELIXA_WHISPER_DIR", str(tmp_path))
    def broken(*a, **k): raise OSError("offline")
    monkeypatch.setattr(V.urllib.request, "urlopen", broken)
    assert V.model_file(TINY) is None
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]


def test_the_program_files_are_in_the_sealed_copy():
    for name in V.FILES:
        assert (V.PROGRAM / name).is_file(), name
    assert "'wasm-unsafe-eval'" in V.program("worker.js").headers["content-security-policy"]
    assert V.program("LICENSE-voices.txt").status_code == 404


def test_every_file_the_speech_program_loads_is_served():
    import re                                     # a newer Phantom copy may add a file: unlisted, the worker cannot start at all
    for name in V.FILES:
        if not name.endswith((".js", ".mjs")) or name in ("transformers.js", "ort-wasm-simd-threaded.mjs"): continue
        for wanted in re.findall(r"""(?:from\s+|import\(\s*|new URL\()\s*['"]\./([^'"]+)['"]""", (V.PROGRAM / name).read_text(encoding="utf-8")):
            assert wanted in V.FILES, f"{name} loads {wanted}, which voice_assets.FILES does not serve"
