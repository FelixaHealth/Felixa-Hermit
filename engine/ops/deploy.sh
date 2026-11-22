#!/bin/bash
# Copies PTB to ~/Library/Application Support/PTB/app (macOS blocks background agents from reading Documents and Desktop) and makes its Python environment there. Run again after every code change, then: launchctl kickstart -k gui/$(id -u)/com.felixa.ptb.server
set -e
SRC="$(cd "$(dirname "$0")/.." && pwd)"; BASE="$HOME/Library/Application Support/PTB"; APP="$BASE/app"; VENV="$BASE/venv"
mkdir -p "$APP"
rsync -a --delete --exclude '.venv' --exclude '__pycache__' --exclude 'tests' --exclude '.env' --exclude 'node_modules' "$SRC/server" "$SRC/web" "$SRC/demo" "$SRC/ops" "$SRC/run.sh" "$SRC/requirements.txt" "$APP/"
[ -f "$SRC/.env" ] && { cp "$SRC/.env" "$APP/.env"; chmod 600 "$APP/.env"; }
if [ ! -x "$VENV/bin/python" ]; then
  BASEPY="${PTB_BASE_PYTHON:-/usr/local/bin/python3}"
  "$BASEPY" -m venv "$VENV"
  "$VENV/bin/pip" install --quiet --upgrade pip
  "$VENV/bin/pip" install --quiet 'fastapi>=0.110' 'uvicorn>=0.27' 'httpx>=0.27' 'python-multipart>=0.0.9' 'pydantic>=2' 'pypdf>=4'
fi
ln -sfn "$VENV" "$APP/.venv"
echo "Deployed to $APP"
# A fresh copy of the app goes to Google Drive too (if it is connected): never stops a deploy
"$VENV/bin/python" "$SRC/ops/backup_to_drive.py" || echo "The Google Drive backup was skipped."
