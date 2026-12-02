#!/usr/bin/env bash
# Starts the Hermit master: this dashboard with contributions switched on, and, when cloudflared is installed, a quick tunnel so the Hermit app can reach it.
# Settings come from a small .env-style file (default: master.env next to this script, never committed; HERMIT_MASTER_ENV names another file):
#     HERMIT_MASTER_EMAIL=you@example.com
#     HERMIT_SMTP_HOST=smtp.gmail.com
#     HERMIT_SMTP_PORT=587
#     HERMIT_SMTP_USER=you@gmail.com
#     HERMIT_SMTP_PASS=an-app-password          # a Gmail app password, not your normal one
#     HERMIT_APP_URL=https://your-hosted-app/   # where the Hermit app is served; used only to print the ?master= link
# Anything not set has a default (see docs/CONTRIBUTE_API.md). Without HERMIT_SMTP_HOST the mails wait in the outbox in Teach.
set -eu
cd "$(dirname "$0")"

ENVFILE="${HERMIT_MASTER_ENV:-master.env}"
if [ -f "$ENVFILE" ]; then
  case "$ENVFILE" in /*) f="$ENVFILE" ;; *) f="./$ENVFILE" ;; esac
  set -a; . "$f"; set +a
else
  echo "No $ENVFILE found. Using defaults (mail goes to the outbox). See master.env.example."
fi

export HERMIT_CONTRIBUTE=1
export HERMIT_HOST="${HERMIT_HOST:-127.0.0.1}"
export HERMIT_PORT="${HERMIT_PORT:-8821}"
APP_URL="${HERMIT_APP_URL:-http://127.0.0.1:8797/}"
TUNNEL_PID=""
cleanup() { [ -n "$TUNNEL_PID" ] && kill "$TUNNEL_PID" 2>/dev/null || true; rm -f "${TUNNEL_LOG:-}"; }
trap cleanup EXIT INT TERM

if command -v cloudflared >/dev/null 2>&1; then
  TUNNEL_LOG="$(mktemp)"
  cloudflared tunnel --url "http://127.0.0.1:$HERMIT_PORT" >"$TUNNEL_LOG" 2>&1 &
  TUNNEL_PID=$!
  ADDR=""
  for _ in $(seq 1 60); do
    ADDR="$(grep -Eo 'https://[a-z0-9-]+\.trycloudflare\.com' "$TUNNEL_LOG" | head -n 1 || true)"
    [ -n "$ADDR" ] && break
    kill -0 "$TUNNEL_PID" 2>/dev/null || break
    sleep 1
  done
  if [ -n "$ADDR" ]; then
    export HERMIT_PUBLIC_URL="${HERMIT_PUBLIC_URL:-$ADDR}"
    LINK="${APP_URL%%\?*}?master=$(python3 -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.argv[1], safe=""))' "$ADDR")"
    echo
    echo "Tunnel address (changes every time you start a quick tunnel): $ADDR"
    echo "Open the app with this link to point it at this master:"
    echo "  $LINK"
    echo "Invite mails use: $HERMIT_PUBLIC_URL"
    echo
  else
    echo "The tunnel did not give an address. Last lines from cloudflared:"; tail -n 5 "$TUNNEL_LOG" || true
  fi
else
  cat <<'MSG'

cloudflared is not installed, so the master is only reachable on this computer.
To let the app reach it from outside:
  macOS:   brew install cloudflared
  then run this script again. It starts a quick tunnel and prints the address and the ?master= link.
A quick tunnel gets a new address every time. For a stable address, make a named tunnel on a domain you control
(cloudflared tunnel login; cloudflared tunnel create hermit; cloudflared tunnel route dns hermit master.yourdomain.example),
run it with: cloudflared tunnel run --url http://127.0.0.1:8821 hermit, and set HERMIT_PUBLIC_URL=https://master.yourdomain.example in master.env.

MSG
fi

echo "Starting the master on http://$HERMIT_HOST:$HERMIT_PORT (contributions on). Stop with Ctrl-C."
python3 server.py
