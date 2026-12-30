"""Storage encryption in the engine: shared files and saved reviews (atrest.py; the module's own tests are in owner-dashboard/tests/test_atrest.py)."""
import json, sqlite3

import pytest

from ptb_app import atrest, ingest
from ptb_app import review_store as RS
from reviewfixtures import record

KEY = "k" * 40
SECRET = "meet me behind the gym on Friday"


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMIT_DATA", str(tmp_path)); monkeypatch.setenv("PTB_DATA_DIR", str(tmp_path / "engine")); monkeypatch.setenv("PTB_KEEP_UPLOADS", "1")
    monkeypatch.delenv("HERMIT_DATA_KEY", raising=False)
    ingest._loaded_from = None
    yield tmp_path
    ingest._loaded_from = None; ingest._uploads.clear()


def disk(home):
    return b"".join(p.read_bytes() for p in home.rglob("*") if p.is_file() and "before-encryption" not in p.parts)


def keep(uid="up_1"):
    ingest._uploads[uid] = {"created_at": "2026-01-01", "label": "Chat", "messages": [{"who": "P1", "text": SECRET}]}
    ingest._keep(uid)


def reload():
    ingest._loaded_from = None; ingest._load()
    return ingest._uploads


def test_a_shared_file_is_kept_encrypted_and_read_back(home, monkeypatch):
    monkeypatch.setenv("HERMIT_DATA_KEY", KEY)
    keep()
    assert b"gym" not in disk(home)
    assert reload()["up_1"]["messages"][0]["text"] == SECRET
    monkeypatch.delenv("HERMIT_DATA_KEY")
    assert "up_1" not in reload() and (home / "engine" / "added" / "up_1.json").exists()      # locked: not shown, never removed
    with pytest.raises(atrest.Locked): keep("up_2")


def test_files_and_reviews_from_before_the_key_are_encrypted(home, monkeypatch):
    keep(); RS.store.save(record(), b"run-1", consent=True)
    con = sqlite3.connect(RS.db_path()); con.execute("UPDATE reviews SET excerpts=?", (json.dumps([{"speaker": "P1", "text": SECRET}]),)); con.commit(); con.close()
    assert b"gym" in disk(home)
    monkeypatch.setenv("HERMIT_DATA_KEY", KEY)
    from ptb_app.main import seal_storage
    seal_storage()
    assert b"gym" not in disk(home)
    assert reload()["up_1"]["messages"][0]["text"] == SECRET
    con = sqlite3.connect(RS.db_path()); con.row_factory = sqlite3.Row
    row = con.execute("SELECT * FROM reviews").fetchone(); con.close()
    assert row["excerpts"].startswith(atrest.TEXT) and RS._decode(row)["excerpts"][0]["text"] == SECRET


def test_screening_again_never_empties_a_locked_review(home, monkeypatch):
    monkeypatch.setenv("HERMIT_DATA_KEY", KEY)
    RS.store.save(record(), b"run-1", consent=True)
    con = sqlite3.connect(RS.db_path()); con.row_factory = sqlite3.Row
    before = tuple(con.execute("SELECT excerpts, context_before FROM reviews").fetchone())
    assert before[0].startswith(atrest.TEXT)
    monkeypatch.delenv("HERMIT_DATA_KEY")
    with pytest.raises(atrest.Locked): RS.rescreen(con)
    assert tuple(con.execute("SELECT excerpts, context_before FROM reviews").fetchone()) == before
    monkeypatch.setenv("HERMIT_DATA_KEY", KEY)
    RS.rescreen(con)
    assert RS._decode(con.execute("SELECT * FROM reviews").fetchone())["excerpts"]
    con.close()
