#!/bin/bash
# What runs, what is reachable and which AI is connected. Reads only; changes nothing.
cd "$(dirname "$0")/.." || exit 1
PORT="${PTB_PORT:-8795}"
echo "Agents:"; launchctl list | grep -E "com.felixa.ptb" | awk '{print "  " $3 "  pid=" $1 "  last exit=" $2}'
echo "Awake: $(pmset -g | grep -c 'caffeinate') caffeinate holds the Mac awake"
echo "PTB on this Mac: $(curl -s -o /dev/null -w '%{http_code}' --max-time 4 http://127.0.0.1:$PORT/)"
A="$(ops/address.sh)"; echo "Address for the phone: ${A:-none yet}"
[ -n "$A" ] && echo "  seen from the internet (a sign-in page is the right answer): $(curl -s -o /dev/null -w '%{http_code}' --max-time 8 "$A/login.html")"
echo "AI engines:"; curl -s --max-time 4 "http://127.0.0.1:$PORT/api/options" | python3 -c "
import sys, json
for e in json.load(sys.stdin)['engines']: print('  %-10s %s' % (e['key'], 'connected' if e['available'] else 'not connected'))" 2>/dev/null
