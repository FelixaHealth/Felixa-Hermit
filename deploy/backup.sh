#!/usr/bin/env bash
# Nightly: copy the dashboard database safely (SQLite .backup), keep 14 days. Run from cron on the server.
set -euo pipefail
D=/var/backups/hermit; mkdir -p "$D"
docker compose -f "$(dirname "$0")/docker-compose.yml" exec -T dashboard python3 - <<'PY' > "$D/hermit-$(date +%F).db"
import sqlite3, sys, os
src = sqlite3.connect(os.path.join(os.environ["HERMIT_DATA"], "hermit.db")); dst = sqlite3.connect("/tmp/b.db"); src.backup(dst); dst.close()
sys.stdout.buffer.write(open("/tmp/b.db", "rb").read())
PY
find "$D" -name 'hermit-*.db' -mtime +14 -delete
