#!/usr/bin/env bash
# One command for the first small training run on this Mac. It asks for the worker key (typing is hidden, nothing is saved or printed),
# checks the Mac, pulls the Teach ratings from Master and trains a tiny research-only test model. Nothing goes live.
set -euo pipefail
cd "$(dirname "$0")"
export HERMIT_MASTER_URL="${HERMIT_MASTER_URL:-https://master.felixahealth.com}"
if [ -z "${HERMIT_WORKER_KEY:-}" ]; then
  printf "Paste the worker key from Master (Training Lab > Data > Show key), then press Return. You will not see it: "
  read -rs HERMIT_WORKER_KEY; echo; export HERMIT_WORKER_KEY
fi
python3 mac_agent.py check
python3 mac_agent.py smoke --master "$HERMIT_MASTER_URL" --blind-only "$@"
