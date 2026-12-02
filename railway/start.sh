#!/bin/sh
# Runs inside the container. As root: make the volume writable, then run again as the unprivileged user.
# As that user: start the engine on 127.0.0.1 (restarted if it stops), then the dashboard on the port the host gives us.
set -e
APP_ROOT="${APP_ROOT:-/app}"; RUN_AS="${RUN_AS:-hermit}"
if [ "$(id -u)" = "0" ] && [ -z "$HERMIT_DROPPED" ]; then
  mkdir -p "$HERMIT_DATA" "$PTB_DATA_DIR" "$HERMIT_DATA/home"
  chown -R "$RUN_AS" "$HERMIT_DATA" 2>/dev/null || true
  export HERMIT_DROPPED=1
  exec setpriv --reuid="$RUN_AS" --regid="$RUN_AS" --init-groups "$APP_ROOT/start.sh"
fi
export HOME="$HERMIT_DATA/home"       # the Claude login lives here, on the volume, so it survives a restart
( while true; do
    python3 -m uvicorn ptb_app.main:app --app-dir "$APP_ROOT/engine/server" --host 127.0.0.1 --port 8795 --no-server-header
    echo "engine stopped, starting it again in 3 seconds" >&2; sleep 3
  done ) &
export HERMIT_HOST=0.0.0.0 HERMIT_PORT="${PORT:-8810}"
cd "$APP_ROOT/owner-dashboard"
exec python3 server.py
