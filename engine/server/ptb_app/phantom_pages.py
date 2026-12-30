"""Phantom's own result pages inside the Hermit app.

The Phantom engine (engine/phantom/, never edited) draws its result pages with its own templates and styles. The worker renders them once per run (phantom_bridge/worker.py `render_pages`); the job store keeps them beside the job
(store.set_pages); the routes in main.py serve them to the Hermit app, which shows them in a frame next to its own tabs and menu. The pages, their graphs, tables and styles are Phantom's, unchanged. Only these things are
changed on the way out, none of them a graph or a table:
  * Phantom's own sidebar, top bar, Help and Ask buttons and its first-run welcome screen are hidden (the Hermit app has its own tabs and menu);
  * links to another result page of the same run go to the Hermit route; every other link and form of Phantom's app (set-up, search, settings, export) is made inert;
  * `/static/` becomes `/phantom-static/` (Phantom's own styles, scripts and images, served read-only from engine/phantom/static);
  * Phantom's welcome screen, its vault and share scripts, its manifest and its icons are left out.
"""
from __future__ import annotations

import re
from pathlib import Path

STATIC_DIR = Path(__file__).resolve().parents[2] / "phantom" / "static"
SERVED = {".css": "text/css", ".js": "text/javascript", ".png": "image/png", ".svg": "image/svg+xml", ".webp": "image/webp", ".ico": "image/x-icon", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
          ".woff": "font/woff", ".woff2": "font/woff2", ".ttf": "font/ttf"}
NOT_SERVED = {"welcome.js", "vault.js", "share.js", "pwa.js", "job.js", "run.js", "file_check.js", "manifest.webmanifest"}      # the app's own first-run screen, vault, sharing, install and run-a-check scripts: not part of a result page
HEADERS = {"Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; connect-src 'self'; frame-ancestors 'self'",
           "X-Frame-Options": "SAMEORIGIN", "Cache-Control": "no-store"}
EMBED_CSS = ('<style id="hermit-embed">#side,.appbar,.help-fab,.ask-fab,.to-top,.menu-scrim,.skip,#welcome{display:none!important}body.app{display:block!important;padding:0!important;margin:0!important}'
             '.main-col{margin:0!important;width:100%!important;max-width:none!important;padding:0!important}#main.page{max-width:none!important;margin:0 auto!important;padding:18px 22px!important}</style>')
_SCRIPT = re.compile(r'<script\b[^>]*\bsrc="/static/(?:welcome|vault|share|pwa)\.js[^"]*"[^>]*>\s*</script>', re.I)
_HEAD_LINK = re.compile(r'<link\b[^>]*\brel="(?:icon|apple-touch-icon|manifest)"[^>]*>|<meta\b[^>]*\bname="(?:theme-color|phantom-master)"[^>]*>', re.I)
_LINK = re.compile(r'(href|action)="(/[^"]*)"')


def prepare(html: str, job_id: str, keys: set[str]) -> str:
    """One stored page, ready for the Hermit app. `keys` are the pages this run has (links to others are made inert)."""
    html = _SCRIPT.sub("", html); html = _HEAD_LINK.sub("", html)
    base = f"/api/jobs/{job_id}/phantom/"

    def link(m: re.Match) -> str:
        attr, url = m.group(1), m.group(2)
        if url.startswith("/static/"): return f'{attr}="/phantom-static/{url[len("/static/"):]}"'
        got = re.match(r"^/analysis/\d+/([^?#]*)([?#].*)?$", url)
        if attr == "href" and got and got.group(1) in keys: return f'href="{base}{got.group(1)}{got.group(2) or ""}"'
        return f'{attr}="#"'                                                    # set-up, search, settings, export, the pages this run does not have
    html = _LINK.sub(link, html)
    html = html.replace('src="/static/', 'src="/phantom-static/').replace("url(/static/", "url(/phantom-static/").replace("url('/static/", "url('/phantom-static/")
    return html.replace("</head>", EMBED_CSS + "</head>", 1) if "</head>" in html else EMBED_CSS + html


def static_file(path: str) -> tuple[Path, str] | None:
    """The file of Phantom's static folder for a request path, with its type, or None (not there, not a served kind, outside the folder)."""
    try: f = (STATIC_DIR / path).resolve()
    except (OSError, ValueError): return None
    if STATIC_DIR.resolve() not in f.parents or not f.is_file() or f.name in NOT_SERVED or f.suffix.lower() not in SERVED: return None
    return f, SERVED[f.suffix.lower()]
