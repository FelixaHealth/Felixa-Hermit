#!/usr/bin/env bash
# Builds the folder that GitHub Pages (or any web server) serves: only what the Hermit app needs, nothing else from this repo.
# Usage: bash hermit-app/make_site.sh [--strict] [output-folder]   (default folder: _site)
#   without --strict: the whole app (index.html, manifest, service worker, icons).
#   with --strict:    the loader site for the licensed install (docs/LICENSE_API.md, "Strict install"): a small loader page, its service worker, manifest and icons.
#                     The app file is NOT in this folder; an approved person downloads it from the Hermit master. Set HERMIT_MASTER_URL to put the master's address into the loader page.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
strict=0
if [ "${1:-}" = "--strict" ]; then strict=1; shift; fi
out="${1:-_site}"
rm -rf "$out"
mkdir -p "$out/icons"
if [ "$strict" = 1 ]; then
  cp "$here/loader/index.html" "$out/index.html"
  cp "$here/loader/sw.js" "$here/manifest.webmanifest" "$out/"
  if [ -n "${HERMIT_MASTER_URL:-}" ]; then
    python3 - "$out/index.html" "$HERMIT_MASTER_URL" <<'PY'
import sys, re
from urllib.parse import urlsplit
path, url = sys.argv[1], sys.argv[2].strip().rstrip("/")
u = urlsplit(url)
assert u.scheme in ("https", "http") and u.netloc and not u.query and not u.fragment and not u.username, "HERMIT_MASTER_URL must be an address like https://master.example.com or https://www.example.com/master"
html = open(path, encoding="utf-8").read()
new = html.replace('<meta name="hermit-master" content="">', '<meta name="hermit-master" content="' + url + '">')
assert new != html, "the master meta tag was not found in the loader page"
open(path, "w", encoding="utf-8").write(new)
PY
  fi
else
  cp "$here/index.html" "$here/manifest.webmanifest" "$here/sw.js" "$out/"
fi
cp "$here"/icons/icon-192.png "$here"/icons/icon-512.png "$here"/icons/icon-512-maskable.png "$here"/icons/welcome-logo.png "$here"/icons/menu-logo.mp4 "$here"/icons/felixa-inter.woff2 "$here"/icons/welcome-full.mp4 "$here"/icons/welcome-full-poster.webp "$here"/icons/welcome-chats.mp4 "$here"/icons/welcome-chats-poster.webp "$here"/icons/felixa-logo.webp "$here"/icons/felixa-signin-logo.webp "$here"/icons/felixa-infinity.js "$here"/icons/felixa-form.js "$here"/icons/felixa-form-logo.webp "$here"/icons/hermit-form-logo.png "$here"/icons/phantom-form-logo.png "$here"/icons/felixa-infinity.mp4 "$here"/icons/felixa-infinity-poster.webp "$out/icons/"
touch "$out/.nojekyll"
# a quick check that the pieces the browser needs are there and well formed
if [ "$strict" = 1 ]; then
python3 - "$out" <<'PY'
import json, sys, pathlib
out = pathlib.Path(sys.argv[1])
m = json.loads((out / "manifest.webmanifest").read_text())
for icon in m["icons"]:
    assert (out / icon["src"]).is_file(), "missing icon " + icon["src"]
assert (out / "sw.js").read_text().strip(), "sw.js is empty"
html = (out / "index.html").read_text(encoding="utf-8")
assert 'name="hermit-loader"' in html and 'rel="manifest"' in html, "index.html is not the Hermit loader"
files = sorted(str(p.relative_to(out)) for p in out.rglob("*") if p.is_file())
# the strict folder must not hold the app: no app.html, no second page, and the loader page is small and has none of the app's markers
assert "app.html" not in files, "the strict folder holds app.html"
assert [f for f in files if f.endswith(".html")] == ["index.html"], "the strict folder holds another page: " + str([f for f in files if f.endswith(".html")])
assert len(html) < 120000, "index.html is too big to be the loader (%d bytes)" % len(html)
for marker in ('id="demo-result"', "HermitStages", "function specFromResult", "Pattern Map"):
    assert marker not in html, "the loader page holds app code: " + marker
for f in files:
    assert pathlib.Path(out / f).stat().st_size < 2_000_000 or f.startswith("icons/"), "a file is too big to be loader code: " + f
print("strict site ok (no app file):", files)
PY
else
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
fi
