#!/usr/bin/env bash
# Copies the built Hermit app (hermit-app/index.html) to the file the master serves to approved people (route GET /api/license/app, docs/LICENSE_API.md).
# Usage: bash owner-dashboard/publish_app.sh [source-file]        The target is HERMIT_APP_FILE (default: owner-dashboard/web/hermit-app.html).
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
src="${1:-$here/../hermit-app/index.html}"
dst="${HERMIT_APP_FILE:-$here/web/hermit-app.html}"
[ -f "$src" ] || { echo "No app file at $src" >&2; exit 1; }
grep -q "<title>Felixa Hermit</title>" "$src" || { echo "$src does not look like the Hermit app" >&2; exit 1; }
mkdir -p "$(dirname "$dst")"
tmp="$(mktemp "$dst.XXXXXX")"
cp "$src" "$tmp"
chmod 0644 "$tmp"
mv "$tmp" "$dst"          # replaced in one step, so a running master never serves half a file
echo "Published $(wc -c < "$dst") bytes to $dst"
sha="$(sha256sum "$dst" 2>/dev/null | cut -d' ' -f1 || shasum -a 256 "$dst" | cut -d' ' -f1)"
echo "sha256 $sha"
