"""Deciphier, the one-click Mac helper that docs/mockups/deciphier.js builds: the zip keeps the script runnable, and the script copies a made-up Messages database to a made-up Desktop."""
import os, shutil, sqlite3, stat, subprocess, zipfile
from pathlib import Path
import pytest

JS = Path(__file__).resolve().parent.parent / "docs" / "mockups" / "deciphier.js"
pytestmark = pytest.mark.skipif(shutil.which("node") is None or shutil.which("sqlite3") is None, reason="node or sqlite3 is missing")


def build(tmp):
    code = f"const D=require({str(JS)!r});const fs=require('fs');fs.writeFileSync({str(tmp / 'D.zip')!r},D.file());"
    subprocess.run(["node", "-e", code], check=True)
    with zipfile.ZipFile(tmp / "D.zip") as z:
        assert z.testzip() is None and z.namelist() == ["Deciphier.command"]
        assert stat.S_IMODE(z.infolist()[0].external_attr >> 16) == 0o755          # still runnable after it is unzipped
        z.extract("Deciphier.command", tmp)
    return tmp / "Deciphier.command"


def run(script, home, tmp):
    fake = tmp / "bin"; fake.mkdir(exist_ok=True); (fake / "open").write_text("#!/bin/sh\n"); (fake / "open").chmod(0o755)   # no Finder window in a test
    env = {**os.environ, "HOME": str(home), "PATH": f"{fake}:{os.environ['PATH']}", "TERM": "dumb"}
    return subprocess.run(["bash", str(script)], env=env, capture_output=True, text=True).stdout


def test_the_script_copies_the_database_to_the_desktop(tmp_path):
    script = build(tmp_path); home = tmp_path / "home"; (home / "Library/Messages").mkdir(parents=True); (home / "Desktop").mkdir()
    c = sqlite3.connect(home / "Library/Messages/chat.db"); c.execute("create table message(text)"); c.executemany("insert into message values (?)", [("a",), ("b",)]); c.commit(); c.close()
    assert "Done" in run(script, home, tmp_path)
    c = sqlite3.connect(home / "Desktop/chat.db"); assert c.execute("select count(*) from message").fetchone()[0] == 2


def test_with_no_access_it_says_so_and_makes_nothing(tmp_path):
    script = build(tmp_path); home = tmp_path / "home"; (home / "Desktop").mkdir(parents=True)
    out = run(script, home, tmp_path)
    assert "macOS said no" in out and not (home / "Desktop/chat.db").exists() and not (home / "Library").exists()
