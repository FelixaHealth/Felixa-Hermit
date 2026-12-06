#!/usr/bin/env bash
# Builds the folder to unzip on the server: /hermit (this page), /hermit/app (the strict loader, no app code), /assets (shared style and logos).
# /phantom is the request page of Felixa Phantom (the app itself runs on its own address, given with --phantom-app).
# Usage: bash site/build_site.sh --master https://master.example.com [--phantom-app https://phantom.example.com] [output-folder]   (default folder: _www)
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; root="$(dirname "$here")"
master=""; if [ "${1:-}" = "--master" ]; then master="${2:?--master needs an address}"; shift 2; fi
phantom=""; if [ "${1:-}" = "--phantom-app" ]; then phantom="${2:?--phantom-app needs an address}"; shift 2; fi
out="${1:-_www}"
rm -rf "$out"; mkdir -p "$out/assets" "$out/hermit" "$out/phantom"
cp "$here"/assets/* "$out/assets/"
cp "$here/hermit/index.html" "$out/hermit/index.html"
cp "$here/phantom/index.html" "$out/phantom/index.html"
if [ -n "$master" ]; then
  for page in hermit phantom; do
  python3 - "$out/$page/index.html" "$master" "$phantom" <<'PY'
import sys
from urllib.parse import urlsplit
p,u=sys.argv[1],sys.argv[2].strip().rstrip("/"); s=urlsplit(u)
assert s.scheme in("https","http") and s.netloc and not s.query and not s.fragment, "the master address must look like https://master.example.com or https://www.example.com/master"
h=open(p,encoding="utf-8").read(); n=h.replace('<meta name="hermit-master" content="">','<meta name="hermit-master" content="'+u+'">'); assert n!=h
a=sys.argv[3].strip().rstrip("/")
if a and 'name="phantom-app"' in n:
    t=urlsplit(a); assert t.scheme in("https","http") and t.netloc and not t.path.strip("/"), "the Phantom address must look like https://phantom.example.com"
    n=n.replace('<meta name="phantom-app" content="">','<meta name="phantom-app" content="'+a+'">')
open(p,"w",encoding="utf-8").write(n)
PY
  done
fi
HERMIT_MASTER_URL="$master" bash "$root/hermit-app/make_site.sh" --strict "$out/hermit/app" >/dev/null
test ! -e "$out/hermit/app/app.html" || { echo "the app file must not be in the site"; exit 1; }
echo "site ok:"; (cd "$out" && find . -type f | sort)
