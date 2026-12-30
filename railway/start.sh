#!/bin/sh
# Runs inside the container. As root: make the volume writable, then run again as the unprivileged user.
# As that user: start the engine on 127.0.0.1 (restarted if it stops), then the dashboard on the port the host gives us.
set -e
APP_ROOT="${APP_ROOT:-/app}"; RUN_AS="${RUN_AS:-hermit}"
# The public Hermit website (www.felixahealth.com) is this same image started with HERMIT_ROLE=website: no engine, no dashboard.
if [ "${HERMIT_ROLE:-}" = "website" ]; then
  OUT="${SITE_OUT:-/tmp/www}"
  bash "$APP_ROOT/site/build_site.sh" --master "${HERMIT_MASTER_ADDRESS:-https://www.felixahealth.com/master}" "$OUT" >/dev/null
  exec python3 "$APP_ROOT/site/web/serve.py" "$OUT"
fi
if [ "$(id -u)" = "0" ] && [ -z "$HERMIT_DROPPED" ]; then
  mkdir -p "$HERMIT_DATA" "$PTB_DATA_DIR" "$HERMIT_DATA/home"
  chown -R "$RUN_AS" "$HERMIT_DATA" 2>/dev/null || true
  export HERMIT_DROPPED=1
  exec setpriv --reuid="$RUN_AS" --regid="$RUN_AS" --init-groups "$APP_ROOT/start.sh"
fi
export HOME="$HERMIT_DATA/home"       # the Claude login lives here, on the volume, so it survives a restart
python3 "$APP_ROOT/owner-dashboard/purge_kept.py" || echo "purge failed" >&2       # does nothing unless HERMIT_PURGE_KEPT=1
# The owner's Mac over a Cloudflare Tunnel (free, protected by Cloudflare Access): Ollama appears here at 127.0.0.1:11434. Only when CF_OLLAMA_HOST, CF_ACCESS_CLIENT_ID and CF_ACCESS_CLIENT_SECRET are all set.
if [ -n "$CF_OLLAMA_HOST" ] && [ -n "$CF_ACCESS_CLIENT_ID" ] && [ -n "$CF_ACCESS_CLIENT_SECRET" ] && command -v cloudflared >/dev/null 2>&1; then
  ( while true; do cloudflared access tcp --hostname "$CF_OLLAMA_HOST" --url 127.0.0.1:11434 --service-token-id "$CF_ACCESS_CLIENT_ID" --service-token-secret "$CF_ACCESS_CLIENT_SECRET" 2>&1 | sed 's/^/cloudflared: /'; echo "cloudflared stopped, starting it again in 3 seconds" >&2; sleep 3; done ) &
  export HERMIT_CF_LINK=1
fi
( while true; do
    python3 -m uvicorn ptb_app.main:app --app-dir "$APP_ROOT/engine/server" --host 127.0.0.1 --port 8795 --no-server-header
    echo "engine stopped, starting it again in 3 seconds" >&2; sleep 3
  done ) &
export HERMIT_HOST=0.0.0.0 HERMIT_PORT="${PORT:-8810}"
cd "$APP_ROOT/owner-dashboard"
exec python3 server.py
