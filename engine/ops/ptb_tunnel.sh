#!/bin/bash
# The tunnel to PTB, for launchd (com.felixa.ptb.tunnel). With ops/tunnel.yml (a NAMED tunnel, see ops/PERMANENT_ADDRESS.md) the address never changes.
# Without it, a quick tunnel is made: free, but its address changes each time it starts (ops/address.sh prints the current one).
# It never reads ~/.cloudflared/config.yml: that file belongs to another app.
cd "$(dirname "$0")" || exit 1
CF="$HOME/.local/bin/cloudflared"; [ -x "$CF" ] || CF="$(command -v cloudflared)"
PORT="${PTB_PORT:-8795}"
if [ -f tunnel.yml ]; then exec "$CF" tunnel --no-autoupdate --config "$PWD/tunnel.yml" run
else exec "$CF" tunnel --no-autoupdate --config "$PWD/empty.yml" --url "http://127.0.0.1:$PORT"; fi
