"""Runs the browser check of the "share chats to improve Hermit" feature of the app (hermit-app/checks/contribute_check.js). It needs node and playwright (with its chromium); without them it is skipped."""
import shutil, subprocess
from pathlib import Path

import pytest

CHECK = Path(__file__).resolve().parents[2] / "hermit-app" / "checks" / "contribute_check.js"


def _have_playwright(node):
    try:
        r = subprocess.run([node, "-e", "const p=require('playwright');process.exit(require('fs').existsSync(p.chromium.executablePath())?0:1)"], capture_output=True, timeout=60)
    except Exception:
        return False
    return r.returncode == 0


def test_contribute_check(tmp_path):
    node = shutil.which("node")
    if not node or not _have_playwright(node): pytest.skip("node with playwright and chromium is not installed")
    r = subprocess.run([node, str(CHECK)], capture_output=True, text=True, timeout=600, env={**__import__("os").environ, "CONTRIB_SHOTS": str(tmp_path)})
    assert r.returncode == 0, (r.stdout + r.stderr)[-4000:]
