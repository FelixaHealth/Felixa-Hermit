#!/usr/bin/env bash
# One command for the first small training run on this Mac. It reads the worker key from ~/.felixa/worker.key (or asks for it, typing hidden; it is never printed),
# checks the Mac, pulls the Teach ratings from Master and trains a tiny research-only test model. Nothing goes live.
set -euo pipefail
cd "$(dirname "$0")"
export HERMIT_MASTER_URL="${HERMIT_MASTER_URL:-https://www.felixahealth.com/master}"
KEYFILE="${HERMIT_WORKER_KEY_FILE:-$HOME/.felixa/worker.key}"
if [ -z "${HERMIT_WORKER_KEY:-}" ] && [ -r "$KEYFILE" ]; then HERMIT_WORKER_KEY="$(cat "$KEYFILE")"; export HERMIT_WORKER_KEY; fi
if [ -z "${HERMIT_WORKER_KEY:-}" ]; then
  printf "Paste the worker key from Master (Training Lab > Data > Show key), then press Return. You will not see it: "
  read -rs HERMIT_WORKER_KEY; echo; export HERMIT_WORKER_KEY
fi
python3 mac_agent.py check
python3 mac_agent.py smoke --master "$HERMIT_MASTER_URL" --blind-only "$@"
