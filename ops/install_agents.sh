#!/bin/bash
# Makes PTB start by itself when you log in, and keeps the Mac awake while it is on power. Run: ops/install_agents.sh [--tunnel]
# --tunnel also starts the tunnel by itself (ops/tunnel.yml makes it a permanent address). Nothing here touches the agents of other apps.
set -e
cd "$(dirname "$0")/.."; ops/deploy.sh; ROOT="$HOME/Library/Application Support/PTB/app"; AG="$HOME/Library/LaunchAgents"; LOGS="$HOME/Library/Logs/PTB"; mkdir -p "$AG" "$LOGS"
chmod +x ops/*.sh
plist() {  # label, then the program and its arguments; the log is $LOGS/<name>.log
  local label="$1" name="$2"; shift 2; local args=""; for a in "$@"; do args="$args<string>$a</string>"; done
  cat > "$AG/$label.plist" <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$label</string>
  <key>ProgramArguments</key><array>$args</array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>10</integer>
  <key>StandardOutPath</key><string>$LOGS/$name.log</string>
  <key>StandardErrorPath</key><string>$LOGS/$name.log</string>
</dict></plist>
P
}
load() { launchctl bootout "gui/$(id -u)/$1" 2>/dev/null || true; launchctl bootstrap "gui/$(id -u)" "$AG/$1.plist"; }
plist com.felixa.ptb.awake awake /usr/bin/caffeinate -i -s
plist com.felixa.ptb.server server /bin/bash "$ROOT/ops/ptb_server.sh"
plist com.felixa.ptb.tunnel tunnel /bin/bash "$ROOT/ops/ptb_tunnel.sh"
load com.felixa.ptb.awake; load com.felixa.ptb.server
if [ "${1:-}" = "--tunnel" ]; then load com.felixa.ptb.tunnel; else launchctl bootout "gui/$(id -u)/com.felixa.ptb.tunnel" 2>/dev/null || true; echo "The tunnel agent is written but not started (use --tunnel)."; fi
echo "Installed. Logs: $LOGS. Check with ops/status.sh"
