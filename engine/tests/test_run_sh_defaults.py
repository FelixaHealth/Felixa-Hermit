"""run.sh keeps two defaults: the data folder is outside the folders iCloud copies, and Python writes no bytecode into the project.

Wave 3 rewrote run.sh and lost both lines without a single test noticing, because every other test of run.sh sets PTB_DATA_DIR itself. These tests start run.sh with a stand-in Python that
does not start the server: for `-m uvicorn` it prints the two settings it was started with. Made-up paths only; nothing is written outside the temporary folder.
"""
from __future__ import annotations

import os
import platform
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PORT = "9648"


def start_run_sh(tmp_path: Path, **env_extra):
    """Runs `bash run.sh` with a stand-in Python; returns (exit code, the DATA= and NOBYTE= lines it printed, stderr)."""
    wrap = tmp_path / f"python_{uuid.uuid4().hex}.sh"
    wrap.write_text(
        '#!/bin/bash\n'
        'if [ "$1" = "-m" ] && [ "$2" = "uvicorn" ]; then echo "DATA=${PTB_DATA_DIR-unset}"; echo "NOBYTE=${PYTHONDONTWRITEBYTECODE-unset}"; exit 0; fi\n'
        f'exec "{sys.executable}" "$@"\n')
    wrap.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if k not in ("PTB_DATA_DIR", "PYTHONDONTWRITEBYTECODE", "XDG_DATA_HOME")}
    env.update(PTB_PYTHON=str(wrap), PTB_PORT=PORT, HOME=str(tmp_path))
    env.update(env_extra)
    p = subprocess.run(["bash", "run.sh"], cwd=ROOT, env=env, capture_output=True, text=True, timeout=30)
    got = {line.split("=", 1)[0]: line.split("=", 1)[1] for line in p.stdout.splitlines() if line.startswith(("DATA=", "NOBYTE="))}
    return p.returncode, got, p.stderr


def test_the_data_folder_defaults_to_a_place_icloud_does_not_copy(tmp_path):
    code, got, err = start_run_sh(tmp_path)
    if "already in use" in err: pytest.skip("that port is in use here")
    assert code == 0, err
    if platform.system() == "Darwin": assert got["DATA"] == str(tmp_path / "Library" / "Application Support" / "PTB")
    else: assert got["DATA"] == str(tmp_path / ".local" / "share" / "ptb")
    assert "Documents" not in got["DATA"] and "Desktop" not in got["DATA"]


def test_the_data_folder_is_not_the_folder_of_the_app(tmp_path):
    code, got, err = start_run_sh(tmp_path)
    if "already in use" in err: pytest.skip("that port is in use here")
    assert code == 0, err
    assert not Path(got["DATA"]).is_relative_to(ROOT)


def test_a_data_folder_given_by_the_person_is_kept(tmp_path):
    mine = str(tmp_path / "my data")
    code, got, err = start_run_sh(tmp_path, PTB_DATA_DIR=mine)
    if "already in use" in err: pytest.skip("that port is in use here")
    assert code == 0, err
    assert got["DATA"] == mine


@pytest.mark.skipif(platform.system() == "Darwin", reason="XDG_DATA_HOME is read on other systems only")
def test_xdg_data_home_is_used_outside_a_mac(tmp_path):
    code, got, err = start_run_sh(tmp_path, XDG_DATA_HOME=str(tmp_path / "xdg"))
    if "already in use" in err: pytest.skip("that port is in use here")
    assert code == 0, err
    assert got["DATA"] == str(tmp_path / "xdg" / "ptb")


def test_python_is_told_not_to_write_bytecode_into_the_project(tmp_path):
    code, got, err = start_run_sh(tmp_path)
    if "already in use" in err: pytest.skip("that port is in use here")
    assert code == 0, err
    assert got["NOBYTE"] == "1"


def test_run_sh_is_valid_bash():
    p = subprocess.run(["bash", "-n", "run.sh"], cwd=ROOT, capture_output=True, text=True, timeout=20)
    assert p.returncode == 0, p.stderr
