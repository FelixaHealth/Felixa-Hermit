#!/usr/bin/env python3
"""Zips the app's files and puts the zip in Google Drive: Felixa PTB > App backup. Keeps the newest KEEP backups and removes older ones that PTB made.
Needs Google Drive connected (Settings > Google Drive). Leaves out: .env, keys, saved reviews, the Python environment, caches. Run: ops/backup_to_drive.py   (uses the PTB Python environment)."""
import datetime, io, json, os, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "server"))
from ptb_app import drive            # noqa: E402

KEEP = 5
SKIP_DIRS = {"__pycache__", ".pytest_cache", "node_modules", ".venv", "venv", ".git"}
SKIP_FILES = {".DS_Store", ".env"}
RESTORE = """# Felixa PTB: backup of the app ({day})

This is a copy of the app's files. Google Drive cannot run it: it needs a computer.

To run it again on a Mac:
1. Unzip this file. Open Terminal in the unzipped folder.
2. Make a Python 3.12 environment: `python3 -m venv venv && venv/bin/pip install -r requirements.txt`
3. Start it: `./run.sh` (it opens http://127.0.0.1:8795).
4. For an always-on service and the phone address, see HANDOFF.md and the ops folder.

Not in this copy, on purpose: Google keys and sign-in, saved reviews (ptb_reviews.db), the Python environment, and any chat or result.
"""


def build() -> bytes:
    buf = io.BytesIO(); day = datetime.date.today().isoformat()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(ROOT.rglob("*")):
            rel = p.relative_to(ROOT)
            if p.is_dir() or SKIP_DIRS & set(rel.parts) or p.name in SKIP_FILES or p.suffix == ".pyc" or p.suffix == ".db": continue
            z.write(p, str(rel))
        z.writestr("RESTORE.md", RESTORE.format(day=day))
    return buf.getvalue()


def main() -> int:
    if not (drive.client() and drive._read_token()):
        print("Google Drive is not connected. Connect it in Settings > Google Drive first."); return 1
    data, day = build(), datetime.datetime.now().strftime("%Y-%m-%d_%H%M")
    bk = drive.folder("App backup", drive.folder(drive.ROOT_NAME))
    tok = drive._access()
    r = drive._http("POST", drive.UPLOAD + "/files", params={"uploadType": "resumable", "fields": "id,name"}, headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Type": "application/zip"}, content=json.dumps({"name": f"PTB-app_backup_{day}.zip", "parents": [bk]}).encode())
    r.raise_for_status()
    up = drive._http("PUT", r.headers["location"], headers={"Content-Type": "application/zip"}, content=data); up.raise_for_status()
    old = drive._api("GET", f"{drive.API}/files", params={"q": f"'{bk}' in parents and trashed=false and name contains 'PTB-app_backup_'", "fields": "files(id,name,createdTime)", "orderBy": "createdTime desc", "pageSize": 50}).get("files") or []
    for f in old[KEEP:]: drive._api("DELETE", f"{drive.API}/files/{f['id']}")
    print(f"Saved {up.json().get('name', '')} ({len(data) // 1024} KB) to Google Drive, in Felixa PTB, App backup. Kept the newest {min(KEEP, len(old))}.")
    return 0


if __name__ == "__main__": sys.exit(main())
