#!/usr/bin/env python3
"""Builds the Felixa Phantom website at OUT/phantom/ (standard library only). Same look as the Hermit site, in Phantom green.
  site/phantom_pages/*.html   <!--slug: home|privacy|downloads--><!--title: ...--><!--desc: ...--><!--nav: ...-->
Usage: python3 build_phantom.py OUT_FOLDER"""
import html, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_pages as bp
V = bp.V
GLOBE = bp.GLOBE.replace('Felixa Hermit', 'Felixa Phantom')
MODAL = bp.MODAL.replace('What would you use Hermit for?', 'What would you use Phantom for?')
NAV = [("privacy", "Privacy"), ("library", "Library"), ("buy", "Buy"), ("downloads", "Downloads")]
GREEN = [("#FFE55C", "#C6F58A"), ("#FFC83A", "#8FE85A"), ("#FF9A1F", "#4DBB2B"), ("#F2700F", "#2A7D18"), ("#F2540F", "#2F8F1B"),
         ("#E2B65A", "#7BDC4A"), ("#443B2A", "#2A4426"), ("#F2CE7B", "#A9EE7E"), ("#FFE9A8", "#D5F9B5"), ("#FFD25A", "#9BEA68"), ("#FFB347", "#6FD444"), ("#302B23", "#26332A"), ("#120F08", "#0C130E"), ("#2A1400", "#0B1F08"), ("#2A1600", "#0B1F08"), ("#1A1100", "#0A1A06"), ("rgba(226,182,90", "rgba(123,220,74"), ("rgba(255,154,31", "rgba(77,187,43"),
         ("rgba(255,200,58", "rgba(143,232,90"), ("rgba(255,229,92", "rgba(198,245,138")]

def theme(out):
    css = open(os.path.join(HERE, "assets", "hermit.css"), encoding="utf-8").read()
    for a, b in GREEN:
        css = css.replace(a, b).replace(a.lower(), b)
    css += open(os.path.join(HERE, "assets", "phantom-extra.css"), encoding="utf-8").read()
    open(os.path.join(out, "assets", "phantom.css"), "w", encoding="utf-8").write(css)

def layout(slug, title, desc, nav, body):
    links = "".join(f'<a class="l{" on" if nav == k else ""}" href="/phantom/{k}/">{t}</a>' for k, t in NAV)
    canon = "/phantom/" if slug == "home" else f"/phantom/{slug}/"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><meta name="description" content="{html.escape(desc, quote=True)}"><meta name="theme-color" content="#0f4a2e"><link rel="manifest" href="/assets/phantom.webmanifest"><link rel="apple-touch-icon" href="/assets/phantom-app-180.png">
<meta property="og:title" content="{html.escape(title, quote=True)}"><meta property="og:description" content="{html.escape(desc, quote=True)}"><meta property="og:type" content="website"><meta property="og:image" content="/assets/phantom-logo.png">
<link rel="canonical" href="{canon}"><meta name="hermit-master" content=""><link rel="icon" type="image/png" href="/assets/phantom-favicon.png?v={V}"><link rel="stylesheet" href="/assets/phantom.css?v={V}"></head>
<body class="phantom"><canvas id="bgfx" aria-hidden="true"></canvas><div class="progress" aria-hidden="true"></div>
<header class="nav"><div class="wrap"><a class="brand" href="/phantom/" aria-label="Felixa Phantom, home"><img class="bcr" src="/assets/phantom-frog.webp?v={V}" alt="" width="72" height="56"><img class="bwi" src="/assets/phantom-wordmark.webp?v={V}" alt="Felixa Phantom" width="220" height="56"></a>
<button class="burger" type="button" aria-label="Menu" aria-expanded="false">&#9776;</button>
<nav class="links" aria-label="Main"><a class="l hm" href="/phantom/" aria-label="Home" title="Home"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 11l9-8 9 8"/><path d="M5 10v10h5v-6h4v6h5V10"/></svg></a>{links}<a class="l open" href="/phantom/app/?start=1">Try for free</a></nav></div></header>
<main>
{body}
</main>
<footer class="foot"><div class="wrap"><div class="cols">
<div><h4>Product</h4><a href="/phantom/buy/">Pricing</a><a href="/phantom/downloads/">Downloads</a><a href="/phantom/app/?start=1">Try for free</a></div>
<div><h4>Learn</h4><a href="/phantom/library/">Library</a><a href="/phantom/privacy/">Privacy</a></div>
<div><h4>Felixa</h4><a href="#access" data-request>Request access</a><a href="/phantom/buy/">Talk to us</a><a href="https://www.drewabio.com/" target="_blank" rel="noopener">About the CEO</a><a href="mailto:connect@felixahealth.com">connect@felixahealth.com</a><a href="mailto:ewa@felixahealth.com">ewa@felixahealth.com</a></div>
</div><div class="fdl"><a class="fd" href="/hermit/downloads/"><img src="/assets/hermit-lockup.webp?v={V}" alt="Felixa Hermit" width="72" height="76" loading="lazy"><span><b>Hermit app</b><i>Free download for Mac and PC</i></span></a><a class="fd" href="/phantom/downloads/"><img src="/assets/phantom-logo.png?v={V}" alt="Felixa Phantom" width="72" height="62" loading="lazy"><span><b>Phantom app</b><i>Keep your community safe</i></span></a><a class="fd" href="/hermit/deciphier/"><img src="/assets/deciphier-art.png?v={V}" alt="Felixa Decipher" width="72" height="72" loading="lazy"><span><b>Decipher</b><i>Separate app. $19.99 USD one time, or free with Hermit</i></span></a><a class="fd" href="https://www.vibecheckbot.com/" target="_blank" rel="noopener"><img src="/assets/vibecheck-icon.webp?v={V}" alt="Felixa Vibe Check" width="72" height="43" loading="lazy"><span><b>Vibe Check</b><i>Discord bot for your community</i></span></a></div>
<div class="fb"><a class="pwr" href="https://www.felixagaming.com/" target="_blank" rel="noopener"><video class="fx" src="/assets/felixa-infinity.mp4" poster="/assets/felixa-infinity-poster.webp?v={V}" autoplay muted loop playsinline disablepictureinpicture preload="metadata" aria-label="Felixa" width="96" height="96"></video></a><a class="fph" href="/phantom/" aria-label="Felixa Phantom"><img src="/assets/phantom-logo.png?v={V}" alt="Felixa Phantom" width="104" height="104" loading="lazy"></a></div>
<p style="margin-top:30px;font-size:14px">&copy; Felixa Health. Phantom measures how people talk and leaves every judgement about people to you.</p></div></footer>
{GLOBE}
{MODAL}
<script src="/assets/globe3d.js?v={V}" defer></script><script src="/assets/hermit.js?v={V}" defer></script><script src="/assets/guide.js?v={V}" defer></script><script src="/assets/install-phantom.js?v={V}" defer></script></body></html>
"""

def library():
    import json
    items = [i for i in json.load(open(os.path.join(HERE, "content", "library.json"), encoding="utf-8")) if i.get("status") == "ready"]
    cards = []
    for i in items:
        cards.append(f'<article class="card item rv" data-k="research" data-t="{html.escape((i["title"]+" "+i["summary"]+" "+i.get("meta","")).lower(), quote=True)}"><span class="tag">Research</span><h3>{html.escape(i["title"])}</h3><p>{html.escape(i["summary"])}</p><a class="btn pri sm" href="{html.escape(i["file"], quote=True)}">Read</a></article>')
    return f'<div class="grid g3" id="libgrid">{"".join(cards)}</div>'


LAUNCHER = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Felixa Phantom</title><meta name="theme-color" content="#0f4a2e">
<link rel="manifest" href="/assets/phantom.webmanifest"><link rel="apple-touch-icon" href="/assets/phantom-app-180.png"><link rel="icon" type="image/png" href="/assets/phantom-favicon.png">
<style>html,body{height:100%;margin:0;background:#000;color:#fff;font:600 17px/1.5 system-ui,sans-serif}body{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;text-align:center;padding:24px}img{width:132px;height:132px;border-radius:28px}a{color:#9fe3b8}</style></head>
<body><img src="/assets/phantom-app-192.png" alt="Felixa Phantom" width="132" height="132"><p>Felixa Phantom opens here once it is switched on.</p><p>Please try again a little later, or write to the Felixa team.</p></body></html>
"""
LAUNCHER_SW = "/* Phantom launcher: lets the browser offer Install. It keeps nothing offline. */\nself.addEventListener('install',()=>self.skipWaiting());\nself.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));\nself.addEventListener('fetch',()=>{});\n"

def main(out):
    theme(out)
    d = os.path.join(HERE, "phantom_pages")
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".html"): continue
        t = open(os.path.join(d, fn), encoding="utf-8").read()
        slug, title, desc, nav = (bp.meta(t, k) for k in ("slug", "title", "desc", "nav"))
        body = bp.strip_meta(t)
        if "{{LIBRARY}}" in body:
            body = body.replace("{{LIBRARY}}", library())
        page = layout(slug, title, desc, nav, body)
        if slug == "downloads": page = page.replace("</head>", "<style>.foot .fdl{display:none}</style></head>", 1)   # the page lists the apps itself: no second list in the footer
        p = os.path.join(out, "phantom", "" if slug == "home" else slug, "index.html")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="utf-8").write(page)
    app_dir = os.path.join(out, "phantom", "app")
    os.makedirs(app_dir, exist_ok=True)
    open(os.path.join(app_dir, "index.html"), "w", encoding="utf-8").write(LAUNCHER)
    open(os.path.join(app_dir, "sw.js"), "w", encoding="utf-8").write(LAUNCHER_SW)

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "_www")
