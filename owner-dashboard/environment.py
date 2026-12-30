"""Environment research, the optional add-on. Free public sources first (Wikidata, then Wikipedia); a paid search (Brave) only when those find nothing and a key is set.
Only the place name leaves this server. People are refused: a Wikidata match that is a human is never returned."""
import json, os, re, urllib.parse, urllib.request

UA = "FelixaHermit/1.0 (environment research)"
BRAVE_KEY = os.environ.get("HERMIT_BRAVE_KEY", "")
NAME = re.compile(r"^[\w][\w '&:.,!+\-]{1,79}$")

def _get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=8) as r: return json.loads(r.read(500_000))

def _post(url, form, headers=None):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(form).encode(), method="POST", headers={"User-Agent": UA, "Accept": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=8) as r: return json.loads(r.read(200_000))

fetch = _get          # tests replace these
post = _post

def _q(**kw): return urllib.parse.urlencode(kw)

def _base(name):
    """Free and paid web sources. Returns {"status": "found"|"not_found"|"person"|"bad_name", "source", "paid", ...}. `paid` tells the caller which engine was used."""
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


# ---- sources an organization connects with its own keys. Only aggregated text comes back: no names, handles or authors of individual people.
SOURCES = {"youtube": "API key", "twitch": "client id and secret, written id:secret", "reddit": "client id and secret, written id:secret"}

def _clip(t, n): return re.sub(r"\s+", " ", str(t or "")).strip()[:n]

def _youtube(name, key):
    ch = fetch("https://www.googleapis.com/youtube/v3/search?" + _q(part="snippet", q=name, type="channel", maxResults=1, key=key)).get("items") or []
    vid = fetch("https://www.googleapis.com/youtube/v3/search?" + _q(part="snippet", q=name, type="video", maxResults=1, order="relevance", key=key)).get("items") or []
    out = {"description": _clip(ch[0]["snippet"].get("description"), 600) if ch else "", "comments": []}
    if vid:
        cs = fetch("https://www.googleapis.com/youtube/v3/commentThreads?" + _q(part="snippet", videoId=vid[0]["id"]["videoId"], maxResults=100, order="relevance", textFormat="plainText", key=key)).get("items") or []
        out["comments"] = [_clip(c["snippet"]["topLevelComment"]["snippet"].get("textDisplay"), 240) for c in cs]       # the text only, never the author
    out["items"] = len(out["comments"]) + (1 if out["description"] else 0)
    return out

def _twitch(name, secret):
    cid, _, sec = secret.partition(":")
    tok = post("https://id.twitch.tv/oauth2/token", {"client_id": cid, "client_secret": sec, "grant_type": "client_credentials"})["access_token"]
    h = {"Client-Id": cid, "Authorization": "Bearer " + tok}
    cat = fetch("https://api.twitch.tv/helix/search/categories?" + _q(query=name, first=1), h).get("data") or []
    if not cat: return {"items": 0}
    st = fetch("https://api.twitch.tv/helix/streams?" + _q(game_id=cat[0]["id"], first=100), h).get("data") or []
    langs, tags = {}, {}
    for x in st:
        langs[x.get("language", "")] = langs.get(x.get("language", ""), 0) + 1
        for t in x.get("tags") or []: tags[t] = tags.get(t, 0) + 1
    return {"category": _clip(cat[0].get("name"), 80), "live_streams": len(st), "viewers": sum(x.get("viewer_count", 0) for x in st),
            "languages": sorted(langs, key=langs.get, reverse=True)[:5], "tags": sorted(tags, key=tags.get, reverse=True)[:10], "items": len(st)}

def _reddit(name, secret):
    import base64
    cid, _, sec = secret.partition(":")
    tok = post("https://www.reddit.com/api/v1/access_token", {"grant_type": "client_credentials"}, {"Authorization": "Basic " + base64.b64encode(f"{cid}:{sec}".encode()).decode()})["access_token"]
    h = {"Authorization": "Bearer " + tok}
    sub = (fetch("https://oauth.reddit.com/subreddits/search?" + _q(q=name, limit=1), h).get("data", {}).get("children") or [])
    if not sub: return {"items": 0}
    d = sub[0]["data"]
    posts = fetch(f"https://oauth.reddit.com/r/{urllib.parse.quote(d['display_name'], safe='')}/top?" + _q(t="month", limit=25), h).get("data", {}).get("children") or []
    return {"community": _clip(d.get("display_name"), 60), "description": _clip(d.get("public_description"), 400), "members": d.get("subscribers", 0), "adult": bool(d.get("over18")),
            "top_titles": [_clip(p["data"].get("title"), 140) for p in posts], "comments_on_top": sum(p["data"].get("num_comments", 0) for p in posts), "items": len(posts)}

_RUN = {"youtube": _youtube, "twitch": _twitch, "reddit": _reddit}

def lookup(name, sources=None):
    """The base answer plus one block for each source the organization connected. A source that fails says so and never shows its key."""
    r = _base(name)
    if r["status"] in ("bad_name", "person") or not sources: return r
    name = re.sub(r"\s+", " ", str(name)).strip(); deep = {}
    for k, secret in sources.items():
        if k in _RUN:
            try: deep[k] = _RUN[k](name, secret)
            except Exception: deep[k] = {"error": "Could not read " + k + ". Check the key in Sources.", "items": 0}
    if deep:
        r["deep"] = deep
        if r["status"] == "not_found" and any(v.get("items") for v in deep.values()): r.update(status="found", source="Connected sources")
    return r
