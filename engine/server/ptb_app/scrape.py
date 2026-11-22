"""Scrape: the public comments of a YouTube video, a Reddit thread or the chat replay of a Twitch broadcast, for the Source page. Ported from the Felixa comment scraper (Reddit through httpx, no praw).

The link a person pastes is only parsed, never requested: every request goes to a fixed API host with an id taken from the link. Public content only; the keys are the owner's :
  YouTube  a free YouTube Data API v3 key
  Reddit   a client id and secret of a free "script" app from reddit.com/prefs/apps
  Given on the Source page (Keys): held in memory only, never written to disk, never returned; the environment (YOUTUBE_API_KEY, REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET) is the fallback.
  Twitch   no key (the chat replay of a past broadcast, through Twitch's own website feed; it can stop working without notice)

What comes out is a list of messages {who, text, t}. `who` is the site's own author id and lives only as long as the request: ingest.add_upload turns it into Person A, B, C and drops it. Links, e-mail addresses, @mentions and
phone numbers are masked in the text before it is returned. Nothing is written to disk."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import unquote, urlparse

import httpx

from . import secrets_mem

MAX_ALL = 5000
UA = "FelixaHermitSource/1.0 (comment reading)"
TWITCH_GQL = "https://gql.twitch.tv/gql"
TWITCH_CLIENT = "kimne78kx3ncx6brgo4mv6wki5h1ko"      # the public id Twitch's own website uses


class ScrapeError(Exception):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message); self.status = status


def client_factory() -> httpx.AsyncClient:
    """One place that makes the HTTP client (a test replaces it)."""
    return httpx.AsyncClient(timeout=30, follow_redirects=False)


PLATFORMS = {"reddit.com": ("reddit", "Reddit"), "redd.it": ("reddit", "Reddit"), "youtube.com": ("youtube", "YouTube"), "youtu.be": ("youtube", "YouTube"), "twitch.tv": ("twitch", "Twitch")}
NOT_PUBLIC = {"facebook.com": "Facebook", "fb.com": "Facebook", "instagram.com": "Instagram", "tiktok.com": "TikTok", "twitter.com": "X", "x.com": "X", "linkedin.com": "LinkedIn", "threads.net": "Threads"}
KEYS = {"youtube": ["youtube"], "reddit": ["reddit_id", "reddit_secret"], "twitch": []}


def missing(site: str) -> list[str]:
    return [k for k in KEYS[site] if not secrets_mem.get_key(k)]


def configured() -> dict:
    """{youtube: bool, reddit: bool, twitch: True}: whether each site can be read now. Never a key."""
    return {"youtube": not missing("youtube"), "reddit": not missing("reddit"), "twitch": True}


def detect(url: str, want: Optional[str] = None) -> dict:
    """{ok, platform, label, ref, note}. `want` is the site the person chose; a link from another site is refused with a plain note."""
    u = (url or "").strip()
    if len(u) > 500: return {"ok": False, "note": "That link is too long."}
    if u and not re.match(r"^[a-z][a-z0-9+.-]*://", u, re.I): u = "https://" + u
    try: p = urlparse(u)
    except ValueError: p = None
    host = (p.hostname or "").lower().removeprefix("www.") if p else ""
    if not p or p.scheme not in ("http", "https") or "." not in host: return {"ok": False, "note": "Paste a full link, for example https://www.youtube.com/watch?v=…"}
    for suffix, label in NOT_PUBLIC.items():
        if host == suffix or host.endswith("." + suffix): return {"ok": False, "note": f"{label} does not share comments publicly. Export them and use Upload."}
    for suffix, (key, label) in PLATFORMS.items():
        if host == suffix or host.endswith("." + suffix):
            if want and want != key: return {"ok": False, "note": f"That link is from {label}. Choose {label} to read it."}
            ref = _reference(key, p)
            if not ref: return {"ok": False, "note": f"That {label} link does not point at one {'broadcast' if key == 'twitch' else 'post or video'}. Open it and copy its link."}
            return {"ok": True, "platform": key, "label": label, "ref": ref, "note": ""}
    return {"ok": False, "note": "Felixa Hermit does not read that site. Export the comments and use Upload."}


def _reference(key: str, p) -> Optional[str]:
    path = unquote(p.path or ""); host = (p.hostname or "").lower(); q = p.query or ""
    if key == "reddit":
        m = re.search(r"/comments/([a-z0-9]{4,10})", path, re.I)
        if m: return m.group(1)
        return path.strip("/") if host.endswith("redd.it") and re.fullmatch(r"[a-z0-9]{4,10}", path.strip("/"), re.I) else None
    if key == "youtube":
        if host.endswith("youtu.be"): v = path.strip("/").split("/")[0]
        else:
            m = re.search(r"(?:^|&)v=([\w-]{11})", q) or re.search(r"/(?:shorts|live|embed)/([\w-]{11})", path)
            v = m.group(1) if m else ""
        return v if re.fullmatch(r"[\w-]{11}", v or "") else None
    if key == "twitch":
        m = re.fullmatch(r"(?:/[^/]+)?/videos?/(\d{5,15})", path); return m.group(1) if m else None
    return None


# ---- removing what identifies a person from the text ------------------------------------------------------------------------------------------------------------------------
_URL = re.compile(r"(?:https?://|www\.)\S+", re.I)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_MENTION = re.compile(r"(?<![\w/])(?:@|/?u/)[A-Za-z0-9_.\-]{2,32}")
_PHONE = re.compile(r"(?<!\w)\+?\d[\d\s().\-]{7,}\d(?!\w)")


def scrub_text(text: str) -> str:
    t = _URL.sub("[link]", text or ""); t = _EMAIL.sub("[email]", t); t = _MENTION.sub("[user]", t)
    t = _PHONE.sub(lambda m: "[phone]" if sum(c.isdigit() for c in m.group(0)) >= 9 else m.group(0), t)
    return re.sub(r"[ \t]+", " ", re.sub(r"\n{3,}", "\n\n", t)).strip()


def _clean(t: str) -> str: return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t or "")).strip()


def _epoch(ts) -> Optional[float]:
    try:
        if isinstance(ts, (int, float)): return float(ts)
        d = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()
    except (ValueError, OSError, TypeError): return None


async def _json(c: httpx.AsyncClient, url: str, *, params=None, headers=None, method="GET", body=None, data=None, auth=None):
    r = await c.request(method, url, params=params, headers={"User-Agent": UA, "Accept": "application/json", **(headers or {})}, json=body, data=data, auth=auth)
    if r.status_code == 404: raise ScrapeError("That post or video could not be found. Check the link and that it is public.", 404)
    if r.status_code in (401, 403): raise ScrapeError("The site refused access to those comments (private, removed, or the key is not allowed to read it).", 403)
    if r.status_code == 429: raise ScrapeError("The site is limiting requests. Try again in a few minutes.", 429)
    r.raise_for_status(); return r.json()


# ---- one reader per site: {title, comments:[{who, text, t}], partial} ------------------------------------------------------------------------------------------------
async def fetch_youtube(ref: str, limit: int) -> dict:
    key = secrets_mem.get_key("youtube")
    if not key: raise ScrapeError("YouTube comments need a free YouTube Data API key. Add it under Keys.", 503)
    out: list[dict] = []; token = None; partial = False
    async with client_factory() as c:
        vr = await c.get("https://www.googleapis.com/youtube/v3/videos", params={"part": "snippet", "id": ref, "key": key}, headers={"User-Agent": UA})
        if vr.status_code in (400, 403): raise ScrapeError("YouTube refused the request. Check the API key and its quota.", 502)
        if vr.status_code == 404: raise ScrapeError("That video could not be found.", 404)
        vr.raise_for_status(); items = vr.json().get("items", [])
        if not items: raise ScrapeError("That video could not be found.", 404)
        title = items[0]["snippet"].get("title")
        while len(out) < limit:
            params = {"part": "snippet,replies", "videoId": ref, "maxResults": 100, "order": "time", "textFormat": "plainText", "key": key}
            if token: params["pageToken"] = token
            r = await c.get("https://www.googleapis.com/youtube/v3/commentThreads", params=params, headers={"User-Agent": UA})
            if r.status_code == 403 and "commentsDisabled" in r.text: raise ScrapeError("Comments are turned off on that video.", 403)
            if r.status_code in (400, 403): raise ScrapeError("YouTube refused the request. Check the API key and its quota.", 502)
            if r.status_code == 404: raise ScrapeError("That video could not be found.", 404)
            r.raise_for_status(); data = r.json()
            for it in data.get("items", []):
                top = it["snippet"]["topLevelComment"]
                for cm in [top] + it.get("replies", {}).get("comments", []):
                    s = cm["snippet"]
                    out.append({"who": s.get("authorChannelId", {}).get("value") or s.get("authorDisplayName", "") or cm["id"], "text": s.get("textDisplay", ""), "t": _epoch(s.get("publishedAt"))})
                if it["snippet"].get("totalReplyCount", 0) > len(it.get("replies", {}).get("comments", [])): partial = True
            token = data.get("nextPageToken")
            if not token: break
    return {"title": title, "comments": out, "partial": partial}


async def fetch_reddit(ref: str, limit: int) -> dict:
    cid, secret = secrets_mem.get_key("reddit_id"), secrets_mem.get_key("reddit_secret")
    if not cid or not secret: raise ScrapeError("Reddit blocks anonymous reads. Add a Reddit client id and secret (a free app from reddit.com/prefs/apps) under Keys.", 503)
    async with client_factory() as c:
        tok = await _json(c, "https://www.reddit.com/api/v1/access_token", method="POST", data={"grant_type": "client_credentials"}, auth=(cid, secret))
        access = tok.get("access_token")
        if not access: raise ScrapeError("Reddit refused the key. Check the Reddit client id and secret under Keys.", 403)
        data = await _json(c, f"https://oauth.reddit.com/comments/{ref}", params={"limit": min(limit, 500), "depth": 10, "raw_json": 1}, headers={"Authorization": f"bearer {access}"})
    if not isinstance(data, list) or len(data) < 2: raise ScrapeError("Could not read that post from Reddit.", 502)
    post = (data[0].get("data", {}).get("children") or [{}])[0].get("data", {}); out: list[dict] = []; partial = False

    def walk(listing):
        nonlocal partial
        for ch in (listing or {}).get("data", {}).get("children", []):
            if ch.get("kind") == "more": partial = True; continue
            d = ch.get("data", {}); body = d.get("body"); author = d.get("author")
            if body and body not in ("[deleted]", "[removed]") and author and author != "[deleted]": out.append({"who": author, "text": body, "t": _epoch(d.get("created_utc"))})
            if isinstance(d.get("replies"), dict): walk(d["replies"])
    walk(data[1])
    return {"title": post.get("title"), "comments": out, "partial": partial}


async def fetch_twitch(ref: str, limit: int) -> dict:
    h = {"Client-ID": TWITCH_CLIENT}

    def op(name, variables, sha): return [{"operationName": name, "variables": variables, "extensions": {"persistedQuery": {"version": 1, "sha256Hash": sha}}}]
    async with client_factory() as c:
        meta = await _json(c, TWITCH_GQL, headers=h, method="POST", body=op("VideoMetadata", {"channelLogin": "", "videoID": ref}, "45111672eea2e507f8ba44d101a61862f9c56b11dee09a15634cb75cb9b9084d"))
        video = ((meta[0] if isinstance(meta, list) else meta).get("data") or {}).get("video")
        if not video: raise ScrapeError("That Twitch broadcast could not be found, or its chat replay is not available.", 404)
        out: list[dict] = []; cursor = None; pages = 0
        while len(out) < limit and pages < 200:
            vars_ = {"videoID": ref, **({"cursor": cursor} if cursor else {"contentOffsetSeconds": 0})}
            res = await _json(c, TWITCH_GQL, headers=h, method="POST", body=op("VideoCommentsByOffsetOrCursor", vars_, "b70a3591ff0f4e0313d126c6a1502d79a1c02baebb288227c582044aa76adf6a"))
            first = res[0] if isinstance(res, list) else res
            comments = ((first.get("data") or {}).get("video") or {}).get("comments")
            if comments is None: raise ScrapeError("Twitch no longer shares chat replays this way, so Felixa Hermit cannot read that broadcast.", 502)
            for e in comments.get("edges", []):
                n = e["node"]; text = "".join(f.get("text", "") for f in (n.get("message") or {}).get("fragments", []))
                if text.strip(): out.append({"who": (n.get("commenter") or {}).get("id") or n["id"], "text": text, "t": _epoch(n.get("createdAt"))})
                cursor = e.get("cursor")
            pages += 1
            if not comments.get("pageInfo", {}).get("hasNextPage") or not cursor: break
    return {"title": video.get("title"), "comments": out, "partial": False}


FETCHERS = {"youtube": fetch_youtube, "reddit": fetch_reddit, "twitch": fetch_twitch}


async def read(url: str, want: Optional[str] = None, limit: int = 2000) -> dict:
    """{platform, label, title, messages:[{who, text, t}] oldest first, partial}. Raises ScrapeError with a plain message."""
    d = detect(url, want)
    if not d["ok"]: raise ScrapeError(d["note"], 400)
    cap = max(1, min(limit, MAX_ALL))
    try: thread = await FETCHERS[d["platform"]](d["ref"], cap)
    except httpx.HTTPError: raise ScrapeError("Could not reach " + d["label"] + ".")
    msgs = []
    for c in thread["comments"]:
        text = scrub_text(c["text"] or "")
        if text: msgs.append({"who": c["who"] or "?", "text": text, "t": c["t"]})
    msgs.sort(key=lambda m: (m["t"] is None, m["t"] or 0))
    return {"platform": d["platform"], "label": d["label"], "title": scrub_text(thread.get("title") or ""), "messages": msgs[-cap:], "partial": bool(thread.get("partial")) or len(msgs) > cap}
