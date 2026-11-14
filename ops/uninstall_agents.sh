#!/bin/bash
# Stops and removes the three agents of PTB (awake, server, tunnel). Nothing else.
for l in com.felixa.ptb.tunnel com.felixa.ptb.server com.felixa.ptb.awake; do launchctl bootout "gui/$(id -u)/$l" 2>/dev/null || true; rm -f "$HOME/Library/LaunchAgents/$l.plist"; done
echo "Removed."
