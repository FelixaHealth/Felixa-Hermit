#!/usr/bin/env bash
# A slow stand-in for the `claude` command, for web/tests/audit_live.mjs (the checks that run with PTB_LIVE_AI=1). It needs no login, no network and no virtual environment: bash and python3 are enough (tried with Python 3.9 and 3.12).
# For every call it: reads the prompt on stdin, appends ONE line to the file named in PTB_LIVE_CALLS (a time, the kind of call and the length of the prompt, never any text of it), waits about 2 seconds
# (PTB_SLOW_SECONDS changes that), and answers in the shape of `claude -p --output-format json` with a short made-up answer that the app can use: no findings from the reading, one hint, one pattern, "holds" for each check.
# Use it only for tests, with made-up chats. It is not the real command and it says nothing about the real model.
# The SERVER (which starts this script) and the test must both get the same PTB_LIVE_CALLS, or the test cannot count the calls:
#   PTB_DATA_DIR=/tmp/ptb-test PTB_PORT=8821 PTB_CLAUDE_BIN="$PWD/web/tests/slow_claude.sh" PTB_LIVE_CALLS=/tmp/ptb-calls.txt bash run.sh
#   PTB_LIVE_URL=http://127.0.0.1:8821/ PTB_LIVE_AI=1 PTB_LIVE_CALLS=/tmp/ptb-calls.txt node web/tests/audit_live.mjs
#   Try it alone:  echo hello | PTB_SLOW_SECONDS=0 web/tests/slow_claude.sh
set -u
if ! command -v python3 >/dev/null 2>&1; then echo "slow_claude.sh needs python3 on the PATH" >&2; exit 1; fi
read -r -d '' PROGRAM <<'PY' || true
import json, os, re, sys, time

prompt = sys.stdin.read()


def kind_of(s):
    # the first words of each system prompt of the app: chat.SYSTEM, verify.system_prompt, patterns_ai.system_prompt, hints.system_prompt, patterns_ai.polish_system; anything else is the engine's reading
    if "You are Felixa, a kind helper" in s: return "chat"
    if "You check ONE claim" in s: return "check"
    if "name PATTERNS" in s: return "patterns"
    if "soft signals" in s: return "hints"
    if "rewrite a short summary" in s: return "polish"
    return "reading"


kind = kind_of(prompt)
try: delay = float(os.environ.get("PTB_SLOW_SECONDS", "2"))
except ValueError: delay = 2.0
calls = os.environ.get("PTB_LIVE_CALLS")
if calls:
    try:
        with open(calls, "a") as f: f.write(json.dumps({"t": round(time.time(), 3), "kind": kind, "chars": len(prompt)}) + "\n")
    except OSError: pass
time.sleep(max(0.0, delay))

if kind == "reading":
    # lines look like ">>3. A: text" (to label) or " 2. B: text" (context); "seen" is the highest turn to label, and no turn has a cue
    rows = re.findall(r"^(>>| )\s?(\d+)\. [A-Z]\d?: ", prompt, re.M)
    marked = [int(n) for m, n in rows if m == ">>"]
    ans = {"seen": max(marked or [int(n) for m, n in rows] or [0]), "r": []}
elif kind in ("hints", "patterns"):
    # lines look like "[12] P1: text"; the example chat of the pattern prompt uses the numbers -4 to 0, and no real message has a number below 1
    shown = [(int(n), who) for n, who in re.findall(r"^\s*\[(\d+)\] (P\d+): ", prompt, re.M) if int(n) >= 1]
    if kind == "hints":
        pick = [n for n, who in shown][:2]
        ans = {"observations": ([{"category_id": "pressure", "what_we_noticed": "The messages ask again after each no from the other side.", "message_numbers": pick, "strength": 2, "kind": "hint"}] if len(pick) >= 2 else [])}
    else:
        speakers = []
        for n, who in shown:
            if who not in speakers: speakers.append(who)
        steps = []
        if len(speakers) >= 2:
            roles = ["ask", "decline", "reask", "decline", "reask"]
            want = [speakers[0], speakers[1], speakers[0], speakers[1], speakers[0]]
            j = 0
            for n, who in shown:
                if j < 5 and who == want[j]: steps.append({"n": n, "step": roles[j]}); j += 1
        ans = {"patterns": ([{"key": "pressure_loop", "steps": steps, "strength": 3}] if len(steps) >= 3 else [])}
elif kind == "check":
    ans = {"verdict": "holds", "reason": "no_plain_explanation", "messages": []}
elif kind == "chat":
    ans = {"reply": "Start with the strongest flag and read the messages around it. Nothing here is proven.", "settings": None, "suggestions": ["What does Level 3 mean?"]}
else:
    ans = {}      # the rewrite of the big picture: an answer the app cannot use, so it keeps its own text
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": json.dumps(ans), "session_id": "slow-stand-in"}))
PY
exec python3 -c "$PROGRAM" "$@"
