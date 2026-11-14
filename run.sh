#!/usr/bin/env bash
# Starts Pre-Toxic Behaviour (PTB) on http://127.0.0.1:8795 . Optional .env next to this file may set ANTHROPIC_API_KEY, OLLAMA_URL, PTB_CLAUDE_BIN (testing-only cloud engines; see README), PTB_PORT and PTB_HOST.
set -euo pipefail
cd "$(dirname "$0")"
if [ -f .env ]; then set -a; . ./.env; set +a; fi
HOST="${PTB_HOST:-127.0.0.1}"
PORT="${PTB_PORT:-8795}"
# The port is a whole number from 1024 up (below that a program needs more rights) to 65535. Said here, before anything else, in one line.
digits="${PORT#"${PORT%%[!0]*}"}"                           # without leading zeros: 08795 is 8795
case "$PORT" in ''|*[!0-9]*) digits="x" ;; esac
if [ "$digits" = "x" ] || [ "${#digits}" -gt 5 ] || [ "${digits:-0}" -lt 1024 ] || [ "${digits:-0}" -gt 65535 ]; then
  echo "PTB_PORT must be a whole number from 1024 to 65535 (it is \"$PORT\"). Example: PTB_PORT=8796 ./run.sh" >&2
  exit 1
fi
PORT="$digits"
# Which Python: PTB_PYTHON, else .venv in this folder, else the Felixa chat environment on the owner's Mac, else python3. It must have the packages in requirements.txt.
PY="${PTB_PYTHON:-}"
if [ -n "$PY" ] && ! { [ -x "$PY" ] || command -v "$PY" >/dev/null 2>&1; }; then
  echo "PTB_PYTHON is set to \"$PY\", but there is no such program. Set it to a Python 3.10 or newer, or remove it." >&2
  exit 1
fi
if [ -z "$PY" ]; then
  for c in "./.venv/bin/python" "/Users/felixa/Desktop/FELIXA_End_to_End_MVP_Local/Felixa chat/.venv/bin/python"; do
    if [ -x "$c" ]; then PY="$c"; break; fi
  done
fi
[ -n "$PY" ] || PY="$(command -v python3 || true)"
# One look at the Python: its version, then the packages of requirements.txt that cannot be imported (their pip names). A Python that does not run at all says nothing.
found=""; [ -z "$PY" ] || found="$("$PY" -c 'import importlib, sys
miss = []
for mod, pkg in (("fastapi", "fastapi"), ("uvicorn", "uvicorn"), ("httpx", "httpx"), ("multipart", "python-multipart"), ("pydantic", "pydantic"), ("pypdf", "pypdf")):
    try: importlib.import_module(mod)
    except Exception: miss.append(pkg)
print("%d.%d" % sys.version_info[:2], " ".join(miss))' 2>/dev/null || true)"
have="${found%% *}"; missing=""; [ "$found" = "$have" ] || missing="${found#* }"
major="${have%%.*}"; minor="${have#*.}"
if [ -z "$have" ] || [ "${major:-0}" -lt 3 ] || { [ "${major:-0}" -eq 3 ] && [ "${minor:-0}" -lt 10 ]; }; then
  echo "PTB needs Python 3.10 or newer with the packages in requirements.txt${have:+ (the Python found here is $have)}. Do this once, in this folder:" >&2
  echo "  python3 -m venv .venv && .venv/bin/pip install -r requirements.txt" >&2
  echo "If python3 is older than 3.10, install a newer Python first (python.org, or: brew install python@3.12) and make the folder with that one: python3.12 -m venv .venv" >&2
  echo "Then run ./run.sh again. (Or set PTB_PYTHON to a Python that has them.)" >&2
  exit 1
fi
hard="${missing//pypdf/}"; hard="$(echo $hard)"          # the packages without which the server cannot start (pypdf only reads PDF files)
if [ -n "${PTB_PYTHON:-}" ]; then fix="\"$PY\" -m pip install -r requirements.txt"
elif [ "$PY" = "./.venv/bin/python" ]; then fix=".venv/bin/pip install -r requirements.txt"
else fix="python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"; fi
if [ -n "$hard" ]; then
  echo "These packages are missing: ${hard// /, }. Install them once, in this folder: $fix" >&2
  exit 1
fi
if [ -n "$missing" ]; then
  echo "PDF files cannot be read: the package pypdf is missing. Install it once, in this folder: $fix (everything else works)." >&2
fi
export PYTHONDONTWRITEBYTECODE=1
# Kept reviews and the picture reader live outside folders that iCloud copies (on a Mac, Documents and Desktop are copied). PTB_DATA_DIR (or the .env) overrides this.
if [ -z "${PTB_DATA_DIR:-}" ]; then
  if [ "$(uname)" = "Darwin" ]; then export PTB_DATA_DIR="$HOME/Library/Application Support/PTB"; else export PTB_DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/ptb"; fi
fi
if "$PY" -c 'import socket, sys; s = socket.socket(); s.settimeout(1); sys.exit(0 if s.connect_ex((sys.argv[1], int(sys.argv[2]))) == 0 else 1)' "$HOST" "$PORT" 2>/dev/null; then
  echo "Port $PORT is already in use. Stop the other program, or start PTB on another port: PTB_PORT=8796 ./run.sh" >&2
  exit 1
fi
echo "Pre-Toxic Behaviour (PTB) -> http://${HOST}:${PORT}"          # said last, just before the server takes over this process (exec): everything that can be known beforehand has been checked
exec "$PY" -m uvicorn ptb_app.main:app --app-dir server --host "$HOST" --port "$PORT" --no-server-header
