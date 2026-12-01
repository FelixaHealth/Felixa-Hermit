#!/usr/bin/env bash
# Starts Pre-Toxic Behaviour (PTB) on http://127.0.0.1:8795 ; with --phone a phone on the same Wi-Fi can open it too (access code). Optional .env next to this file may set ANTHROPIC_API_KEY, OLLAMA_URL, PTB_CLAUDE_BIN (testing-only cloud engines; see README), PTB_PORT and PTB_HOST.
set -euo pipefail
cd "$(dirname "$0")"
if [ -f .env ]; then set -a; . ./.env; set +a; fi
PHONE=0          # ./run.sh --phone (or PTB_PHONE=1): a phone on the same Wi-Fi can open the app too, with an access code
for a in "$@"; do
  case "$a" in
    --phone) PHONE=1 ;;
    *) echo "Unknown option \"$a\". The only one is --phone (to open the app on a phone on the same Wi-Fi)." >&2; exit 1 ;;
  esac
done
[ "${PTB_PHONE:-}" != "1" ] || PHONE=1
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
CHECKHOST="$HOST"
if [ "$PHONE" = "1" ]; then
  # Phone mode: listen on the Wi-Fi, lock the app with an access code (access.py). The code is made once and kept (owner only) so the phone stays signed in after a restart.
  HOST="0.0.0.0"; CHECKHOST="127.0.0.1"
  LAN="$("$PY" -c 'import socket; s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(("10.255.255.255", 1)); print(s.getsockname()[0])' 2>/dev/null || true)"
  [ -n "$LAN" ] || LAN="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || hostname -I 2>/dev/null | awk '{print $1}' || true)"
  if [ -z "$LAN" ]; then echo "No Wi-Fi address was found. Connect this computer to the Wi-Fi and run ./run.sh --phone again." >&2; exit 1; fi
  CODEFILE="$PTB_DATA_DIR/phone-code"
  if [ -z "${PTB_ACCESS_CODE:-}" ]; then
    if [ -s "$CODEFILE" ]; then PTB_ACCESS_CODE="$(cat "$CODEFILE")"
    else
      mkdir -p "$PTB_DATA_DIR"
      PTB_ACCESS_CODE="$("$PY" -c 'import secrets, string; a = string.ascii_letters + string.digits; print("".join(secrets.choice(a) for _ in range(14)))')"
      ( umask 077; printf '%s' "$PTB_ACCESS_CODE" > "$CODEFILE" )
    fi
  fi
  export PTB_ACCESS_CODE
  export PTB_ALLOWED_HOSTS="${PTB_ALLOWED_HOSTS:+$PTB_ALLOWED_HOSTS,}$LAN,$(hostname),$(hostname -s).local"
fi
if "$PY" -c 'import socket, sys; s = socket.socket(); s.settimeout(1); sys.exit(0 if s.connect_ex((sys.argv[1], int(sys.argv[2]))) == 0 else 1)' "$CHECKHOST" "$PORT" 2>/dev/null; then
  echo "Port $PORT is already in use. Stop the other program, or start PTB on another port: PTB_PORT=8796 ./run.sh" >&2
  exit 1
fi
if [ "$PHONE" = "1" ]; then
  echo "Pre-Toxic Behaviour (PTB) -> http://127.0.0.1:${PORT}"
  echo "On your phone (same Wi-Fi), open this link once: http://${LAN}:${PORT}/login.html#${PTB_ACCESS_CODE}"
  echo "Or open http://${LAN}:${PORT} and type the access code: ${PTB_ACCESS_CODE}"
  echo "Anyone on this Wi-Fi who has the link or the code can use Hermit while it runs. Stop it with Ctrl+C. The code is kept in ${CODEFILE} (delete that file to make a new one)."
else
  echo "Pre-Toxic Behaviour (PTB) -> http://${HOST}:${PORT}"          # said last, just before the server takes over this process (exec): everything that can be known beforehand has been checked
fi
exec "$PY" -m uvicorn ptb_app.main:app --app-dir server --host "$HOST" --port "$PORT" --no-server-header
