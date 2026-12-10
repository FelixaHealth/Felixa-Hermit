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
python3 "$here/build_phantom.py" "$out"
if [ -n "$master" ]; then
  for web in hermit phantom; do
[ -d "$out/$web" ] || continue
python3 - "$out/$web" "$master" <<'PY'
import os, sys
from urllib.parse import urlsplit
root,u=sys.argv[1],sys.argv[2].strip().rstrip("/"); s=urlsplit(u)
assert s.scheme in("https","http") and s.netloc and not s.query and not s.fragment, "the master address must look like https://master.example.com or https://www.example.com/master"
n=0
for d,_,fs in os.walk(root):
    if os.path.relpath(d,root).startswith("app"): continue
    for f in fs:
        if f!="index.html": continue
        p=os.path.join(d,f); h=open(p,encoding="utf-8").read(); k=h.replace('<meta name="hermit-master" content="">','<meta name="hermit-master" content="'+u+'">')
        if k!=h: open(p,"w",encoding="utf-8").write(k); n+=1
assert n, "no page had the master meta tag"
PY
done
fi
HERMIT_MASTER_URL="$master" bash "$root/hermit-app/make_site.sh" --strict "$out/hermit/app" >/dev/null
test ! -e "$out/hermit/app/app.html" || { echo "the app file must not be in the site"; exit 1; }
# Interactive Pattern Map demo: the real app with its sample chat, opened on the Pattern Map only (same origin, so the home page can frame it).
for view in patterns:patterns behaviour:bpt; do
name="${view%%:*}"; sec="${view##*:}"
mkdir -p "$out/hermit/demo/$name"
python3 - "$root/hermit-app/index.html" "$out/hermit/demo/$name/index.html" "$sec" <<'PY'
import sys,re
h=open(sys.argv[1],encoding="utf-8").read()
sec=sys.argv[3]
inj="""<style>body.pm-only #pm-live,body.pm-only #sbar,body.pm-only .sb,body.pm-only .topbar,body.pm-only #mbar,body.pm-only #sbunfold,body.pm-only #sbscrim,body.pm-only .fc-launch,body.pm-only #fchat,body.pm-only [aria-label*="enu"],body.pm-only #sbopen,body.pm-only #welcome.pm-off{display:none!important}body.pm-only .app{display:block!important}body.pm-only main{margin:0!important;padding:10px!important;max-width:none!important;width:100%!important}</style>
<script>(function(){document.documentElement.classList.add('pm-only');function go(){document.body.classList.add('pm-only');var n=0,t=setInterval(function(){var w=document.getElementById('welcome');if(w)w.hidden=true;var s=document.getElementById('@SEC@');if(typeof window.show==='function'&&s&&s.classList.contains('hide'))window.show('@SEC@');if(++n>40)clearInterval(t);},300);}
if(document.readyState==='complete')go();else window.addEventListener('load',go);})();</script>"""
inj=inj.replace("@SEC@",sec)
h=h.replace("<head>","<head><script>try{sessionStorage.setItem('hermit-welcomed','1')}catch(e){}</script>",1)
h=re.sub(r"navigator\.serviceWorker\.register\([^)]*\)","Promise.resolve()",h)
i=h.rindex("</body>"); h=h[:i]+inj+h[i:]
open(sys.argv[2],"w",encoding="utf-8").write(h)
PY
done

# Standalone Pattern Map window with the Pattern Game (own page, back button to the website).
mkdir -p "$out/hermit/patterns"
V="$(cat "$out"/assets/hermit.css "$out"/assets/hermit.js | sha1sum | cut -c1-10)"
sed "s/@V@/$V/" "$here/standalone/patterns.html" > "$out/hermit/patterns/index.html"
echo "site ok:"; (cd "$out" && find . -type f | sort)
