#!/usr/bin/env bash
# Builds the folder to unzip on the server: /hermit (this page), /hermit/app (the strict loader, no app code), /assets (shared style and logos).
# Usage: bash site/build_site.sh --master https://master.example.com [output-folder]   (default folder: _www)
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; root="$(dirname "$here")"
master=""; if [ "${1:-}" = "--master" ]; then master="${2:?--master needs an address}"; shift 2; fi
out="${1:-_www}"
rm -rf "$out"; mkdir -p "$out/assets" "$out/hermit"
cp -r "$here"/assets/* "$out/assets/"
python3 "$here/build_pages.py" "$out"
if [ -n "$master" ]; then
  python3 - "$out/hermit" "$master" <<'PY'
import os, sys
from urllib.parse import urlsplit
root,u=sys.argv[1],sys.argv[2].strip().rstrip("/"); s=urlsplit(u)
assert s.scheme in("https","http") and s.netloc and not s.path.strip("/"), "the master address must look like https://master.example.com"
n=0
for d,_,fs in os.walk(root):
    if os.path.relpath(d,root).startswith("app"): continue
    for f in fs:
        if f!="index.html": continue
        p=os.path.join(d,f); h=open(p,encoding="utf-8").read(); k=h.replace('<meta name="hermit-master" content="">','<meta name="hermit-master" content="'+u+'">')
        if k!=h: open(p,"w",encoding="utf-8").write(k); n+=1
assert n, "no page had the master meta tag"
PY
fi
HERMIT_MASTER_URL="$master" bash "$root/hermit-app/make_site.sh" --strict "$out/hermit/app" >/dev/null
test ! -e "$out/hermit/app/app.html" || { echo "the app file must not be in the site"; exit 1; }
echo "site ok:"; (cd "$out" && find . -type f | sort)
