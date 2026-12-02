#!/usr/bin/env bash
# Starts the pull worker on the computer that has Ollama and the Hermit engine (see PULL_WORKER.md). It installs nothing.
# Settings come from the environment, or from a small file (default: pull_worker.env next to this script, never committed; HERMIT_PULL_ENV names another file):
#     HERMIT_MASTER_URL=https://your-master.example
#     HERMIT_WORKER_KEY=the-long-random-key-set-on-the-master
#     HERMIT_ENGINE_URL=http://127.0.0.1:8797        # optional
#     HERMIT_PULL_EVERY=60                           # optional, seconds
# Extra arguments go to pull_worker.py (for example --once).
set -eu
cd "$(dirname "$0")"
ENVFILE="${HERMIT_PULL_ENV:-pull_worker.env}"
if [ -f "$ENVFILE" ]; then
  case "$ENVFILE" in /*) f="$ENVFILE" ;; *) f="./$ENVFILE" ;; esac
  set -a; . "$f"; set +a
fi
if [ -z "${HERMIT_MASTER_URL:-}" ] || [ -z "${HERMIT_WORKER_KEY:-}" ]; then
  echo "Set HERMIT_MASTER_URL and HERMIT_WORKER_KEY (in the environment or in $ENVFILE). See pull_worker.env.example." >&2
  exit 2
fi
command -v python3 >/dev/null 2>&1 || { echo "python3 was not found." >&2; exit 2; }
exec python3 pull_worker.py "$@"
