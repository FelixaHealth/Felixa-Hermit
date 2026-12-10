#!/bin/sh
# Runs inside the container. As root: make the volume writable, then run again as the unprivileged user.
# As that user: start the engine on 127.0.0.1 (restarted if it stops), then the dashboard on the port the host gives us.
set -e
APP_ROOT="${APP_ROOT:-/app}"; RUN_AS="${RUN_AS:-hermit}"
# The public Hermit website (www.felixahealth.com) is this same image started with HERMIT_ROLE=website: no engine, no Tailscale, no dashboard.
if [ "${HERMIT_ROLE:-}" = "website" ]; then
  OUT="${SITE_OUT:-/tmp/www}"
  bash "$APP_ROOT/site/build_site.sh" --master "${HERMIT_MASTER_ADDRESS:-https://master.felixahealth.com}" "$OUT" >/dev/null
  exec python3 "$APP_ROOT/site/web/serve.py" "$OUT"
fi
if [ "$(id -u)" = "0" ] && [ -z "$HERMIT_DROPPED" ]; then
  mkdir -p "$HERMIT_DATA" "$PTB_DATA_DIR" "$HERMIT_DATA/home"
  chown -R "$RUN_AS" "$HERMIT_DATA" 2>/dev/null || true
  export HERMIT_DROPPED=1
  exec setpriv --reuid="$RUN_AS" --regid="$RUN_AS" --init-groups "$APP_ROOT/start.sh"
fi
export HOME="$HERMIT_DATA/home"       # the Claude login lives here, on the volume, so it survives a restart
# The owner's Mac over a Cloudflare Tunnel (free, protected by Cloudflare Access): Ollama appears here at 127.0.0.1:11434. Only when CF_OLLAMA_HOST, CF_ACCESS_CLIENT_ID and CF_ACCESS_CLIENT_SECRET are all set; Tailscale below is then skipped.
if [ -n "$CF_OLLAMA_HOST" ] && [ -n "$CF_ACCESS_CLIENT_ID" ] && [ -n "$CF_ACCESS_CLIENT_SECRET" ] && command -v cloudflared >/dev/null 2>&1; then
  ( while true; do cloudflared access tcp --hostname "$CF_OLLAMA_HOST" --url 127.0.0.1:11434 --service-token-id "$CF_ACCESS_CLIENT_ID" --service-token-secret "$CF_ACCESS_CLIENT_SECRET" 2>&1 | sed 's/^/cloudflared: /'; echo "cloudflared stopped, starting it again in 3 seconds" >&2; sleep 3; done ) &
  export HERMIT_CF_LINK=1
fi
# The owner's Mac over Tailscale: the engine and Hermit Master find Ollama at 127.0.0.1:11434 as if it ran here. Only when TS_AUTHKEY and TS_OLLAMA_HOST are set.
if [ -z "$HERMIT_CF_LINK" ] && { [ -n "$TS_AUTHKEY" ] || [ -n "$TS_OLLAMA_HOST" ]; } && command -v tailscaled >/dev/null 2>&1; then
  mkdir -p "$HERMIT_DATA/tailscale"
  ( while true; do TS_DEBUG_MTU="${TS_MTU:-1000}" tailscaled --tun=userspace-networking --socks5-server=127.0.0.1:1055 --state="$HERMIT_DATA/tailscale/state" --socket=/tmp/tailscaled.sock >/tmp/tailscaled.log 2>&1; sleep 3; done ) &
  # Packet size: TS_MTU (default 1000) because larger Tailscale packets are lost on Railway's network.
  # With TS_AUTHKEY it joins by itself. Without it, the sign-in link is written to the log ("To authenticate, visit: ..."): open it once and approve; the login is kept on the volume.
  ( sleep 5; if [ -n "$TS_AUTHKEY" ]; then tailscale --socket=/tmp/tailscaled.sock up --authkey="$TS_AUTHKEY" --hostname="${TS_HOSTNAME:-hermit-railway}" --accept-dns=false 2>&1; else tailscale --socket=/tmp/tailscaled.sock up --hostname="${TS_HOSTNAME:-hermit-railway}" --accept-dns=false 2>&1; fi | while IFS= read -r l; do echo "tailscale: $l"; done ) &
  ( sleep 45; tailscale --socket=/tmp/tailscaled.sock status 2>&1 | while IFS= read -r l; do echo "tailscale status: $l"; done ) &
  # what the Tailscale client sees, once, a minute after start: a ping to the Mac, then the last lines of its own log
  ( sleep 70; [ -n "$TS_OLLAMA_HOST" ] && { timeout 20 tailscale --socket=/tmp/tailscaled.sock ping --c 2 --timeout 5s "$TS_OLLAMA_HOST" 2>&1 | while IFS= read -r l; do echo "tailscale ping: $l"; done; tail -25 /tmp/tailscaled.log 2>/dev/null | while IFS= read -r l; do echo "tailscaled log: $l"; done; } ) &
  if [ -n "$TS_OLLAMA_HOST" ]; then
    ( while true; do python3 "$APP_ROOT/railway/ts_forward.py" 11434 "$TS_OLLAMA_HOST" "${TS_OLLAMA_PORT:-11434}" 1055; sleep 3; done ) &
  fi
fi
( while true; do
    python3 -m uvicorn ptb_app.main:app --app-dir "$APP_ROOT/engine/server" --host 127.0.0.1 --port 8795 --no-server-header
    echo "engine stopped, starting it again in 3 seconds" >&2; sleep 3
  done ) &
export HERMIT_HOST=0.0.0.0 HERMIT_PORT="${PORT:-8810}"
cd "$APP_ROOT/owner-dashboard"
exec python3 server.py
