#!/usr/bin/env bash
# Builds the folder that GitHub Pages serves: only what the Hermit app needs, nothing else from this repo.
# Usage: bash hermit-app/make_site.sh [output-folder]   (default: _site)
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
out="${1:-_site}"
rm -rf "$out"
mkdir -p "$out/icons"
cp "$here/index.html" "$here/manifest.webmanifest" "$here/sw.js" "$out/"
cp "$here"/icons/icon-192.png "$here"/icons/icon-512.png "$here"/icons/icon-512-maskable.png "$out/icons/"
touch "$out/.nojekyll"
# a quick check that the pieces the browser needs are there and well formed
python3 - "$out" <<'PY'
import json, sys, pathlib
out = pathlib.Path(sys.argv[1])
m = json.loads((out / "manifest.webmanifest").read_text())
for icon in m["icons"]:
    assert (out / icon["src"]).is_file(), "missing icon " + icon["src"]
assert (out / "sw.js").read_text().strip(), "sw.js is empty"
html = (out / "index.html").read_text(encoding="utf-8")
assert 'rel="manifest"' in html and "<title>Felixa Hermit</title>" in html, "index.html is not the Hermit app"
print("site ok:", sorted(str(p.relative_to(out)) for p in out.rglob("*") if p.is_file()))
PY
