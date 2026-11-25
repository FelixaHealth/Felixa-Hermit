#!/usr/bin/env bash
# Nightly: copy both dashboard databases safely (SQLite .backup), keep 14 days. Run from cron on the server.
# hermit.db holds accounts and numbers. teach.db holds the Teach queue and the owner's answers (chat text, masked): the answers are the training data, so keep them.
set -euo pipefail
D=/var/backups/hermit; mkdir -p "$D"
for NAME in hermit teach; do
docker compose -f "$(dirname "$0")/docker-compose.yml" exec -T dashboard env DB_NAME="$NAME" python3 - <<'PY' > "$D/$NAME-$(date +%F).db"
import sqlite3, sys, os
path = os.path.join(os.environ["HERMIT_DATA"], os.environ["DB_NAME"] + ".db")
if not os.path.exists(path): sys.exit(0)
src = sqlite3.connect(path); dst = sqlite3.connect("/tmp/b.db"); src.backup(dst); dst.close()
sys.stdout.buffer.write(open("/tmp/b.db", "rb").read())
PY
done
find "$D" -name '*-*.db' -mtime +14 -delete
find "$D" -name '*.db' -size 0 -delete
