#!/bin/bash
# Prints the address PTB can be opened at from a phone: the permanent one when ops/tunnel.yml names it, else the address of the quick tunnel that is running now.
cd "$(dirname "$0")" || exit 1
if [ -f tunnel.yml ]; then grep -E "^\s*-?\s*hostname:" tunnel.yml | head -1 | sed -E 's/.*hostname:\s*/https:\/\//'; exit 0; fi
grep -ho "https://[a-z0-9-]*\.trycloudflare\.com" "$HOME/Library/Logs/PTB/tunnel.log" 2>/dev/null | tail -1
