"""Environment research, the optional add-on. Free public sources first (Wikidata, then Wikipedia); a paid search (Brave) only when those find nothing and a key is set.
Only the place name leaves this server. People are refused: a Wikidata match that is a human is never returned."""
import json, os, re, urllib.parse, urllib.request

UA = "FelixaHermit/1.0 (environment research)"
BRAVE_KEY = os.environ.get("HERMIT_BRAVE_KEY", "")
NAME = re.compile(r"^[\w][\w '&:.,!+\-]{1,79}$")

def _get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=8) as r: return json.loads(r.read(500_000))

fetch = _get          # tests replace this

def _q(**kw): return urllib.parse.urlencode(kw)

def lookup(name):
    """Returns {"status": "found"|"not_found"|"person"|"bad_name", "source", "paid", ...}. `paid` tells the caller which engine was used."""
    name = re.sub(r"\s+", " ", str(name or "")).strip()
    if not NAME.match(name): return {"status": "bad_name", "paid": False}
    try:
        ent = fetch("https://www.wikidata.org/w/api.php?" + _q(action="wbsearchentities", search=name, language="en", format="json", limit=1)).get("search") or []
        if ent:
            qid = ent[0]["id"]
            claims = fetch("https://www.wikidata.org/w/api.php?" + _q(action="wbgetentities", ids=qid, props="claims|sitelinks", sitefilter="enwiki", format="json"))["entities"][qid]
            kinds = [c["mainsnak"]["datavalue"]["value"]["id"] for c in claims.get("claims", {}).get("P31", []) if c.get("mainsnak", {}).get("datavalue")]
            if "Q5" in kinds: return {"status": "person", "paid": False}          # a human: never researched
            title = (claims.get("sitelinks", {}).get("enwiki") or {}).get("title")
            if title:
                s = fetch("https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(title.replace(" ", "_"), safe=""))
                return {"status": "found", "paid": False, "source": "Wikipedia and Wikidata", "title": s.get("title", title), "summary": (s.get("extract") or "")[:1200],
                        "url": (s.get("content_urls", {}).get("desktop", {}) or {}).get("page", ""), "wikidata": qid, "instance_of": kinds[:5]}
    except Exception: pass                                                           # a failed free source falls through to the next
    if BRAVE_KEY:
        try:
            res = fetch("https://api.search.brave.com/res/v1/web/search?" + _q(q=name, count=5), {"X-Subscription-Token": BRAVE_KEY}).get("web", {}).get("results", [])
            if res: return {"status": "found", "paid": True, "source": "Brave Search", "title": name, "results": [{"title": r.get("title", ""), "url": r.get("url", ""), "description": r.get("description", "")} for r in res[:5]]}
        except Exception: pass
    return {"status": "not_found", "paid": False}
