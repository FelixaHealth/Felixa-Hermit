#!/usr/bin/env python3
"""Builds the Hermit website pages (standard library only).

  site/pages/*.html         one file per page. The first lines are comments: <!--slug: escalation--> <!--title: ...--> <!--desc: ...--> <!--nav: escalation-->
                            slug "home" is /hermit/. Anything else is /hermit/<slug>/.
  site/content/blog/*.html  one file per article: <!--title--> <!--date--> <!--desc--> <!--tag--> then the text. They become /hermit/blog/<file-name>/.
  site/content/library.json white papers, articles and guides. Add an entry and rebuild. "file" (optional) is a path under /assets/library/.

Usage: python3 build_pages.py OUT_FOLDER   (OUT_FOLDER/hermit/... is written)
"""
import html, json, os, re, sys, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
def _version():
    """A short fingerprint of the shared files: a change in any of them gives phones a new address, so nobody keeps the old style or script."""
    import hashlib
    h = hashlib.sha1()
    for n in sorted(os.listdir(os.path.join(HERE, "assets"))):
        p = os.path.join(HERE, "assets", n)
        if os.path.isfile(p) and n.endswith((".css", ".js")): h.update(open(p, "rb").read())
    return h.hexdigest()[:10]


V = _version()
NAV = [("privacy", "Privacy"), ("library", "Library"), ("buy", "Buy")]

GLOBE = """<button id="globe" type="button" aria-label="Request access to Felixa Hermit"><span class="lab">Request access</span><span class="orb"><video class="fxg" src="/assets/felixa-infinity.mp4" poster="/assets/felixa-infinity-poster.webp" autoplay muted loop playsinline disablepictureinpicture preload="metadata" aria-hidden="true" width="96" height="96"></video></span></button>"""

MODAL = """<div id="rqm" role="dialog" aria-modal="true" aria-labelledby="rq-h"><div class="box"><button class="x" type="button" aria-label="Close">&times;</button>
<h2 id="rq-h">Request access</h2>
<p>Tell us who you are. The Felixa team reads every request and answers on this page with an access code.</p>
<form id="rq" novalidate>
<div><label for="f-name">Your name</label><input id="f-name" autocomplete="name" required></div>
<div><label for="f-mail">Your e-mail</label><input id="f-mail" type="email" autocomplete="email" required></div>
<div><label for="f-org">Organisation or team</label><input id="f-org" autocomplete="organization" required></div>
<div><label for="f-note">What would you use Hermit for? (optional)</label><textarea id="f-note" maxlength="300"></textarea></div>
<fieldset class="opts" id="opts" hidden></fieldset>
<div class="hp" aria-hidden="true"><label for="f-web">Leave this empty</label><input id="f-web" tabindex="-1" autocomplete="off"></div>
<button class="btn pri" id="f-go" type="submit">Send my request</button></form>
<div id="rq-out" class="msgbox" role="status" aria-live="polite"></div>
<div class="perks"><span>No card needed</span><span>Nothing deleted when the trial ends</span><span>Up to five devices</span></div></div></div>"""


NOTIFY = """<div id="ntm" role="dialog" aria-modal="true" aria-labelledby="nt-h"><div class="box"><button class="x" type="button" aria-label="Close">&times;</button>
<h2 id="nt-h">Join the newsletter</h2>
<p>Leave your e-mail address and get a note when a new white paper, research note or guide is published. We send one mail to confirm it is you. No account, no access request, no payment, and every mail has a link to unsubscribe.</p>
<form id="nt" novalidate>
<div><label for="n-mail">Your e-mail</label><input id="n-mail" type="email" autocomplete="email" required></div>
<div class="hp" aria-hidden="true"><label for="n-web">Leave this empty</label><input id="n-web" tabindex="-1" autocomplete="off"></div>
<button class="btn pri" id="n-go" type="submit">Join the newsletter</button></form>
<div id="nt-out" class="msgbox" role="status" aria-live="polite"></div></div></div>"""


DECO = '<div class="deco" aria-hidden="true"><img class="dc" src="/assets/hermit-crab.webp" alt="" width="120" height="120"></div>'


def layout(slug, title, desc, nav, body):
    links = "".join(f'<a class="l{" on" if nav == k else ""}" href="/hermit/{k}/">{t}</a>' for k, t in NAV)
    canon = "/hermit/" if slug == "home" else f"/hermit/{slug}/"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc, quote=True)}">
<meta name="theme-color" content="#0B0A0E">
<meta property="og:title" content="{html.escape(title, quote=True)}"><meta property="og:description" content="{html.escape(desc, quote=True)}"><meta property="og:type" content="website"><meta property="og:image" content="/assets/hermit-logo.webp">
<link rel="canonical" href="{canon}">
<!-- The address of the Hermit master. build_site.sh --master https://... writes it here. Empty: the request form says access is not open yet. -->
<meta name="hermit-master" content="">
<link rel="icon" type="image/png" href="/assets/hermit-favicon.png?v={V}">
<link rel="stylesheet" href="/assets/hermit.css?v={V}">
</head>
<body>
<canvas id="bgfx" aria-hidden="true"></canvas><div class="progress" aria-hidden="true"></div>
<header class="nav"><div class="wrap"><a class="brand" href="/hermit/" aria-label="Felixa Hermit, home"><img class="bcr" src="/assets/hermit-crab.webp?v={V}" alt="" width="64" height="64"><img class="bwi" src="/assets/hermit-wordmark.webp?v={V}" alt="Felixa Hermit" width="485" height="130"></a>
<button class="burger" type="button" aria-label="Menu" aria-expanded="false">&#9776;</button>
<nav class="links" aria-label="Main"><a class="l hm" href="/hermit/" aria-label="Home" title="Home"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 11l9-8 9 8"/><path d="M5 10v10h5v-6h4v6h5V10"/></svg></a>{links}<a class="l" href="/hermit/downloads/">Downloads</a><a class="l open" href="/hermit/app/?start=1">Try for free</a></nav></div></header>
<main>
{body}
</main>
<section class="final"><div class="wrap rv"><canvas class="g3d gl" width="240" height="240" aria-hidden="true"><img src="/assets/master-globe.webp" alt="" width="120" height="120"></canvas><h2>Catch the next conflict <span class="grad">while it is still a mood.</span></h2>
<p>Try Hermit free for 14 days, with no card. Request access, bring one real chat, and watch the stages appear message by message.</p>
<div class="cta"><a class="btn pri" href="#access" data-request>Request access</a><a class="btn ghost" href="/hermit/buy/">See pricing</a></div></div></section>
<footer class="foot"><div class="wrap"><div class="cols">
<div><h4>Product</h4><a href="/hermit/buy/">Pricing</a><a href="/hermit/downloads/">Downloads</a><a href="/hermit/app/?start=1">Try for free</a></div>
<div><h4>Learn</h4><a href="/hermit/library/">Library</a><a href="/hermit/privacy/">Privacy</a></div>
<div><h4>Felixa</h4><a href="#access" data-request>Request access</a><a href="/hermit/buy/">Talk to us</a><a href="https://www.drewabio.com/" target="_blank" rel="noopener">About the CEO</a><a href="mailto:connect@felixahealth.com">connect@felixahealth.com</a><a href="mailto:ewa@felixahealth.com">ewa@felixahealth.com</a></div>
</div><div class="fdl"><a class="fd" href="/hermit/app/?start=1"><img src="/assets/hermit-lockup.webp?v={V}" alt="Felixa Hermit" width="72" height="76" loading="lazy"><span><b>Hermit app</b><i>Free download for Mac and PC</i></span></a><a class="fd" href="/phantom/"><img src="/assets/phantom-logo.png?v={V}" alt="Felixa Phantom" width="72" height="62" loading="lazy"><span><b>Phantom app</b><i>Keep your community safe</i></span></a><a class="fd" href="/hermit/deciphier/"><img src="/assets/deciphier-art.png?v={V}" alt="Felixa Decipher" width="72" height="72" loading="lazy"><span><b>Decipher</b><i>Separate app. $19.99 USD one time, or free with Hermit</i></span></a>
<a class="fd" href="https://www.vibecheckbot.com/" target="_blank" rel="noopener"><img src="/assets/vibecheck-icon.webp?v={V}" alt="Felixa Vibe Check" width="72" height="43" loading="lazy"><span><b>Vibe Check</b><i>Discord bot for your community</i></span></a></div>
<p style="margin-top:30px;font-size:14px">&copy; Felixa Health. Hermit reads the conversation and leaves every judgement about people to you.</p></div></footer>
{GLOBE}
{MODAL}
{NOTIFY}
<script src="/assets/globe3d.js?v={V}" defer></script>
<script src="/assets/hermit.js?v={V}" defer></script>
<script src="/assets/guide.js?v={V}" defer></script>
<script src="/assets/install.js?v={V}" defer></script>
</body>
</html>
"""


def meta(text, key, default=""):
    m = re.search(r"<!--\s*" + key + r":\s*(.*?)\s*-->", text, re.S)
    return m.group(1).strip() if m else default


def strip_meta(text):
    return re.sub(r"<!--\s*(slug|title|desc|nav|date|tag|read):.*?-->\s*", "", text, flags=re.S)


def lighten(body):
    """Less text: no small eyebrow titles; cards, steps and lead lines keep their first sentence."""
    body = re.sub(r'<span class="eyebrow"[^>]*>.*?</span>\s*', '', body, flags=re.S)
    body = re.sub(r'<span class="tag"[^>]*>.*?</span>\s*', '', body, flags=re.S)
    body = re.sub(r'<p><b>Use it when</b>.*?</p>\s*', '', body, flags=re.S)
    body = re.sub(r'(</ul>)\s*<p>(?:(?!</p>|<a ).)*</p>', r'\1', body, flags=re.S)
    body = re.sub(r'<ul>(.*?)</ul>', lambda m: '<ul>' + ''.join(re.findall(r'<li>.*?</li>', m.group(1), re.S)[:3]) + '</ul>', body, flags=re.S)
    body = re.sub(r'(<div class="panel"[^>]*>(?:(?!</div>).)*?<p>)([^<]*)(</p>)', lambda m: m.group(1) + (re.split(r'(?<=[a-z0-9\)\u201d;])\.\s+(?=[A-Z&])', m.group(2), maxsplit=1)[0] if '<' not in m.group(2) else m.group(2)) + m.group(3), body, flags=re.S)
    body = re.sub(r'<(ul|ol)>.*?</\1>', '', body, flags=re.S)
    def first(m):
        pre, txt, post = m.group(1), m.group(2), m.group(3)
        if "<" in txt: return m.group(0)
        s = re.split(r'(?<=[a-z0-9\)\u201d;])\.\s+(?=[A-Z&])', txt, maxsplit=1)[0]
        if not s.endswith((".", "?", "!", ";", "&rdquo;")): s += "."
        return pre + s + post
    body = re.sub(r'(<div class="(?:card|step)[^"]*"[^>]*>(?:(?!</div>).)*?<p>)([^<]*)(</p>)', first, body, flags=re.S)
    body = re.sub(r'(<article class="card[^>]*>(?:(?!</article>).)*?<p>)([^<]*)(</p>)', first, body, flags=re.S)
    body = re.sub(r'(<a class="card[^>]*>(?:(?!</a>).)*?<p>)([^<]*)(</p>)', first, body, flags=re.S)
    body = re.sub(r'(<p>)([^<]*)(</p>)', first, body)
    return body


def write(out, rel, content):
    p = os.path.join(out, "hermit", rel, "index.html") if rel else os.path.join(out, "hermit", "index.html")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(content)


def library_html():
    items = json.load(open(os.path.join(HERE, "content", "library.json"), encoding="utf-8"))
    names = {"whitepaper": "White papers", "article": "Articles", "guide": "Guides", "research": "Research"}
    cards = []
    for i in items:
        soon = i.get("status", "soon") != "ready"
        if soon:
            act = f'<a class="btn ghost sm" href="#notify" data-notify="Tell me when &ldquo;{html.escape(i["title"], quote=True)}&rdquo; is out.">Notify me</a>'
        else:
            act = f'<a class="btn pri sm" href="{html.escape(i["file"], quote=True)}">Read</a>'
        cards.append(f'<article class="card item rv" data-k="{i.get("cat","research")}" data-t="{html.escape((i["title"]+" "+i["summary"]+" "+i.get("meta","")).lower(), quote=True)}"><span class="tag{" soon" if soon else ""}">{"Coming soon" if soon else names.get(i["kind"], i["kind"]).rstrip("s")}</span><h3>{html.escape(i["title"])}</h3><p>{html.escape(i["summary"])}</p><div class="meta">{html.escape(names.get(i["kind"], i["kind"]))} &middot; {html.escape(i.get("meta", ""))}</div><div style="margin-top:14px">{act}</div></article>')
    return f'<div class="grid g3" id="libgrid">{"".join(cards)}</div>'


def blog_posts():
    d = os.path.join(HERE, "content", "blog"); posts = []
    if not os.path.isdir(d):
        return posts
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".html"):
            continue
        t = open(os.path.join(d, fn), encoding="utf-8").read()
        posts.append({"slug": fn[:-5], "title": meta(t, "title"), "date": meta(t, "date"), "desc": meta(t, "desc"), "tag": meta(t, "tag", "Article"), "read": meta(t, "read", "5 min"), "body": strip_meta(t)})
    posts.sort(key=lambda p: p["date"], reverse=True)
    return posts


def fmt_date(s):
    try:
        return datetime.date.fromisoformat(s).strftime("%-d %B %Y")
    except ValueError:
        return s


def main(out):
    pages = os.path.join(HERE, "pages")
    posts = blog_posts()
    for fn in sorted(os.listdir(pages)):
        if not fn.endswith(".html"):
            continue
        t = open(os.path.join(pages, fn), encoding="utf-8").read()
        slug, title, desc, nav = meta(t, "slug"), meta(t, "title"), meta(t, "desc"), meta(t, "nav")
        body = lighten(strip_meta(t))
        if "{{LIBRARY}}" in body:
            body = body.replace("{{LIBRARY}}", library_html())
        if "{{BLOG}}" in body:
            cards = "".join(f'<a class="card item rv" href="/hermit/blog/{p["slug"]}/"><span class="tag">{html.escape(p["tag"])}</span><h3>{html.escape(p["title"])}</h3><p>{html.escape(p["desc"])}</p><div class="meta">{fmt_date(p["date"])} &middot; {html.escape(p["read"])} read</div></a>' for p in posts)
            body = body.replace("{{BLOG}}", f'<div class="grid g3">{cards}</div>')
        html = layout(slug, title, desc, nav, body.replace("@V@", V))
        if slug == "deciphier": html = html.replace("/assets/hermit-favicon.png", "/assets/deciphier-favicon.png")
        if slug == "downloads": html = html.replace("</head>", "<style>.foot .fdl{display:none}</style></head>", 1)   # the page lists the apps itself: no second list in the footer
        if slug != "deciphier": html = html.replace("</head>", '<link rel="manifest" href="/hermit/app/manifest.webmanifest"></head>', 1)
        if slug == "deciphier": html = html.replace("</head>", '<link rel="manifest" href="/assets/deciphier.webmanifest"><link rel="apple-touch-icon" href="/assets/deciphier-180.png"><meta name="theme-color" content="#000000"></head>', 1)
        write(out, "" if slug == "home" else slug, html)
        if slug == "deciphier":
            open(os.path.join(out, "hermit", "deciphier", "sw.js"), "w").write("/* Decipher page: lets the browser offer Install. It keeps nothing offline. */\nself.addEventListener('install',()=>self.skipWaiting());\nself.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));\nself.addEventListener('fetch',()=>{});\n")
    for p in posts:
        body = f'<section class="phero"><div class="wrap narrow rv"><div class="crumbs"><a href="/hermit/blog/">Blog</a> &rsaquo; {html.escape(p["tag"])}</div><h1>{html.escape(p["title"])}</h1><p class="lead">{html.escape(p["desc"])}</p><div class="hint">{fmt_date(p["date"])} &middot; {html.escape(p["read"])} read &middot; Felixa Health</div></div></section><section style="padding-top:20px"><div class="wrap narrow post">{p["body"]}<div class="card" style="margin-top:44px"><h3>See it on your own chat</h3><p>Hermit reads a real conversation and shows the stage after every message. The trial lasts 14 days.</p><div class="cta"><a class="btn pri" href="#access" data-request>Request access</a></div></div></div></section>'
        write(out, f"blog/{p['slug']}", layout("blog/" + p["slug"], p["title"] + " | Felixa Hermit", p["desc"], "blog", body))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "_www")
