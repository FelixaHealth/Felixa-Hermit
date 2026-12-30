"""Reads the messages of a public web page from a link the person typed (POST /api/sources/link).

Hermit follows who pushes whom, so a page is read only when it says who wrote each message:
Discourse forums, Bluesky and Mastodon threads (from the open data they publish), and a page or text file laid out as a chat.

The engine runs on a server, so the fetch refuses anything that is not a public address. The check happens on the address the
connection is actually made to, on every redirect, and the page is cut at a size and a time limit. The safety rules are those of
Felixa Phantom's linkfetch.py.
"""
from __future__ import annotations

import html, http.client, ipaddress, json, re, socket, ssl, time, urllib.parse
from datetime import datetime

from . import convert, parsing

MAX_BYTES = 2_000_000
TIMEOUT = 12                    # seconds for one connection step
PAGE_SECONDS = 20               # ... and for one whole answer, so a page that trickles cannot hold a worker
ALL_SECONDS = 60                # ... and for one link, however many requests it needs
MAX_REDIRECTS = 3
MAX_MESSAGES = 2000
PORTS = {80, 443, 8080, 8443}
USER_AGENT = "FelixaHermit/1.0 (reads one public page a person asked for)"
NO_NAMES = "This page does not say who wrote each message, so Hermit cannot follow who pushes whom. Copy the chat with the names, then use Paste."


class LinkError(ValueError):
    """A reason, in words for the person, why a link could not be read."""


def public_address(host: str, port: int) -> str:
    """The first public IP address `host` resolves to. Raises LinkError when it has none, or when any address it resolves to is not public."""
    try: found = {item[4][0] for item in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)}
    except (OSError, UnicodeError): raise LinkError("That address could not be found.") from None
    addresses = [ipaddress.ip_address(a.split("%")[0]) for a in found]
    if not addresses or not all(a.is_global and not a.is_multicast for a in addresses): raise LinkError("That address is not a public web page.")
    return str(sorted(addresses, key=lambda a: (a.version, str(a)))[0])


class _Plain(http.client.HTTPConnection):
    def connect(self):
        self.sock = socket.create_connection((public_address(self.host, self.port), self.port), self.timeout)


class _Secure(http.client.HTTPSConnection):
    def connect(self):
        sock = socket.create_connection((public_address(self.host, self.port), self.port), self.timeout)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)          # certificate checked against the NAME, connection made to the checked IP


def _connect(scheme: str, host: str, port: int):
    if scheme == "https": return _Secure(host, port, timeout=TIMEOUT, context=ssl.create_default_context())
    return _Plain(host, port, timeout=TIMEOUT)


def check_url(url: str):
    try:
        parts = urllib.parse.urlsplit(url.strip()); port = parts.port
    except ValueError: raise LinkError("Use a full web address starting with https://") from None
    if parts.scheme not in ("http", "https") or not parts.hostname: raise LinkError("Use a full web address starting with https://")
    if parts.username or parts.password: raise LinkError("A web address with a password in it is not accepted.")
    port = port or (443 if parts.scheme == "https" else 80)
    if port not in PORTS: raise LinkError("That port is not allowed.")
    return parts, port


def fetch_page(url: str, opener=None, data: bool = False, until: float | None = None) -> tuple[str, str]:
    """(text, content type) of the page at `url`, following up to MAX_REDIRECTS redirects. `opener(scheme, host, port)` returns a connection; tests replace it.
    `data=True` asks for the JSON that a site publishes for its own public pages instead of the page."""
    until = until or time.monotonic() + ALL_SECONDS
    for _ in range(MAX_REDIRECTS + 1):
        parts, port = check_url(url)
        if time.monotonic() > until: raise LinkError("The page took too long to answer.")
        conn = (opener or _connect)(parts.scheme, parts.hostname, port)
        try:
            path = urllib.parse.urlunsplit(("", "", parts.path or "/", parts.query, ""))
            conn.request("GET", path, headers={"Host": parts.netloc, "User-Agent": USER_AGENT, "Accept": "application/json" if data else "text/html,text/plain;q=0.9",
                                               "Accept-Encoding": "identity", "Connection": "close"})
            response = conn.getresponse()
            if response.status in (301, 302, 303, 307, 308) and response.getheader("Location"):
                url = urllib.parse.urljoin(url, response.getheader("Location")); continue
            if response.status != 200: raise LinkError(f"The page answered with an error ({response.status}).")
            header = response.getheader("Content-Type") or ""
            kind = header.split(";")[0].strip().lower()
            if not (kind.startswith("text/") or kind in ("application/xhtml+xml", "") or (data and kind.endswith("json"))): raise LinkError("That link is not a web page or a text file.")
            stop = min(until, time.monotonic() + PAGE_SECONDS); body = b""
            while len(body) < MAX_BYTES:
                if time.monotonic() > stop: raise LinkError("The page took too long to answer.")
                piece = response.read1(min(65536, MAX_BYTES - len(body)))
                if not piece: break
                body += piece
            charset = "utf-8"
            for piece in header.split(";")[1:]:
                if piece.strip().lower().startswith("charset="): charset = piece.split("=", 1)[1].strip().strip("\"'") or "utf-8"
            try: return body.decode(charset, errors="replace"), kind
            except LookupError: return body.decode("utf-8", errors="replace"), kind
        except (OSError, http.client.HTTPException, UnicodeError) as e:
            raise LinkError("The page could not be reached.") from e
        finally:
            conn.close()
    raise LinkError("The link redirects too many times.")


def _json(url, opener, until):
    text, _ = fetch_page(url, opener, data=True, until=until)
    try: return json.loads(text)
    except (ValueError, RecursionError): raise LinkError("That page answered in a form that could not be read (it may be too large).") from None


def _words(markup) -> str:
    """The words of one post's HTML. A quote of an earlier post is left out: those are another person's words."""
    text = re.sub(r"(?is)<(script|style|blockquote|aside)\b.*?</\1>", " ", markup if isinstance(markup, str) else "")
    text = re.sub(r"(?i)</?(p|br|li|div)\b[^>]*>", " ", text)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", text)).split())


def _when(value):
    try: return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except (ValueError, OverflowError): return None


def _dict(x) -> dict:
    return x if isinstance(x, dict) else {}


def _list(x) -> list:
    return x if isinstance(x, list) else []


def _msg(who, text, at):
    return {"who": str(who or "").strip(), "text": " ".join(str(text or "").split()), "t": _when(at)}


def _bluesky(parts, opener, until):
    m = re.match(r"/profile/([^/]+)/post/([A-Za-z0-9]+)", parts.path)
    if parts.hostname not in ("bsky.app", "www.bsky.app") or not m: return None
    uri = urllib.parse.quote(f"at://{m.group(1)}/app.bsky.feed.post/{m.group(2)}", safe="")
    data = _dict(_json(f"https://public.api.bsky.app/xrpc/app.bsky.feed.getPostThread?uri={uri}&depth=10&parentHeight=0", opener, until))
    out, todo = [], [data.get("thread")]
    while todo and len(out) < MAX_MESSAGES:
        node = _dict(todo.pop()); post = _dict(node.get("post")); record = _dict(post.get("record"))
        if record.get("text"): out.append(_msg(_dict(post.get("author")).get("handle"), record.get("text"), record.get("createdAt")))
        todo.extend(_list(node.get("replies")))
    return out


def _mastodon(parts, opener, until):
    m = re.match(r"/@[^/]+/(\d{6,25})$", parts.path) or re.match(r"/users/[^/]+/statuses/(\d{6,25})$", parts.path)
    if not m: return None
    base = f"https://{parts.netloc}/api/v1/statuses/{m.group(1)}"
    first = _json(base, opener, until)
    if not isinstance(first, dict) or "content" not in first: return None
    posts = [first] + _list(_dict(_json(base + "/context", opener, until)).get("descendants"))
    return [_msg(_dict(p.get("account")).get("acct"), _words(p.get("content")), p.get("created_at")) for p in map(_dict, posts[:MAX_MESSAGES])]


def _discourse(parts, opener, until):
    m = re.match(r"(.*?)/t/(?:[^/]+/)?(\d+)(?:/\d+)?/?$", parts.path)
    if not m: return None
    topic = f"{parts.scheme}://{parts.netloc}{m.group(1)}/t/{m.group(2)}"
    try: data = _json(topic + ".json", opener, until)
    except LinkError: return None                                       # not a Discourse forum: read the page as usual
    stream = _dict(_dict(data).get("post_stream"))
    posts = _list(stream.get("posts"))
    if not posts: return None
    have = {_dict(p).get("id") for p in posts}
    rest = [i for i in _list(stream.get("stream")) if isinstance(i, int) and i not in have][:MAX_MESSAGES - len(posts)]
    for start in range(0, len(rest), 100):                              # the first answer holds 20 posts; the others are asked for by number
        query = "&".join(f"post_ids[]={i}" for i in rest[start:start + 100])
        posts += _list(_dict(_dict(_json(f"{topic}/posts.json?{query}", opener, until)).get("post_stream")).get("posts"))
    return [_msg(p.get("username"), _words(p.get("cooked")), p.get("created_at")) for p in map(_dict, posts) if p.get("post_type", 1) == 1]


def _as_chat(text: str, kind: str) -> list[dict]:
    """A page or a text file laid out as a chat, read by the same reader as an uploaded file. A web page also has to date its lines,
    because a menu or a table of "Label: value" lines must never be taken for people talking."""
    page = kind != "text/plain"
    words = convert.html_text(text) if page else text
    try: parsed = parsing.parse(words.encode("utf-8"), "page.txt")
    except (parsing.TooBig, parsing.Unreadable): raise LinkError(NO_NAMES) from None
    real = [m for m in parsed.messages if m.get("text") and m.get("who") and not m.get("system") and not m.get("left_out")]
    if page and sum(1 for m in real if m.get("t") is not None) < 0.8 * len(real): raise LinkError(NO_NAMES)
    if page and len(real) < 5: raise LinkError(NO_NAMES)
    return [{"who": m["who"], "text": m["text"], "t": m["t"]} for m in real]


ADAPTERS = (_bluesky, _mastodon, _discourse)


def read_link(url: str, opener=None) -> tuple[str, list[dict]]:
    """(host, messages) of a public page; each message is {who, text, t}. Raises LinkError."""
    parts, _ = check_url(url)
    until = time.monotonic() + ALL_SECONDS
    found = None
    for adapter in ADAPTERS:
        found = adapter(parts, opener, until)
        if found is not None: break
    if found is None:
        text, kind = fetch_page(url, opener, until=until)
        found = _as_chat(text, kind)
    found = [m for m in found if m["who"] and m["text"]]
    if all(m["t"] is not None for m in found): found.sort(key=lambda m: m["t"])
    if len({m["who"] for m in found}) < 2: raise LinkError(NO_NAMES)
    return parts.hostname, found[-MAX_MESSAGES:]
