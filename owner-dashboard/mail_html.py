"""The look of the e-mails: black page, the app's logo, its own heading colour, dark fields and one bordered button, like the Set up Hermit screen. Hermit is gold, Phantom green.
Table layout and inline styles only, so it shows the same in Gmail, Outlook and Apple Mail. Every value is escaped. The plain-text part is always sent too."""
from __future__ import annotations
from html import escape
import config

APPS = {"hermit": ("Felixa Hermit", "hermit-logo.png"), "phantom": ("Felixa Phantom", "phantom-logo.png")}
# Each app keeps its own look: Hermit the gold shell, Phantom the green frog (the same greens as Phantom's view in Master).
THEMES = {
    "hermit": {"accent": "#FFC83A", "head": "#FFE7A6", "intro": "#dddddd", "label": "#cfd5df", "field": "#111111", "line": "#3a3a3a",
               "btn": "#3a2410", "grad": "linear-gradient(180deg,#5a3a18,#2a1a0a)", "muted": "#8a8a8a", "foot": "#666666"},
    "phantom": {"accent": "#6ee7a0", "head": "#d4ffe6", "intro": "#d6e6dc", "label": "#b9d8c6", "field": "#0a1a12", "line": "#1f4a32",
                "btn": "#0f2e1d", "grad": "linear-gradient(180deg,#1a4d30,#0a2614)", "muted": "#7ba08b", "foot": "#5d7a69"},
}
TEXT = "#ffffff"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"


def app_of(v) -> str:
    v = str(v or "").strip().lower()
    return "phantom" if v in ("phantom", "community") else "hermit"


def render(app: str, heading: str, intro: str, fields: list, button_label: str, button_url: str, footer: str | None = None) -> str:
    name, logo = APPS[app_of(app)]
    t = THEMES[app_of(app)]
    footer = footer if footer is not None else f"{name} · sent by Hermit Master"
    rows = "".join(
        f'<tr><td style="padding:14px 0 6px;font:700 15px {FONT};color:{t["label"]}">{escape(str(k))}</td></tr>'
        f'<tr><td style="padding:12px 14px;background:{t["field"]};border:1px solid {t["line"]};border-radius:10px;font:16px {FONT};color:{TEXT};word-break:break-word">{escape(str(v)) if str(v).strip() else "&mdash;"}</td></tr>'
        for k, v in fields)
    url = escape(button_url, quote=True)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark"><title>{escape(heading)}</title></head>
<body style="margin:0;padding:0;background:#000000">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#000000"><tr><td align="center" style="padding:32px 16px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px">
<tr><td align="center" style="padding-bottom:6px"><img src="{escape(config.PUBLIC_URL, quote=True)}/galaxy-globe.png" width="84" alt="" style="display:block;width:84px;height:auto;border:0;margin:0 auto"></td></tr>
<tr><td align="center" style="padding-bottom:20px"><img src="{escape(config.PUBLIC_URL, quote=True)}/{logo}" width="240" alt="{escape(name)}" style="display:block;width:240px;max-width:70%;height:auto;border:0"></td></tr>
<tr><td style="font:800 24px {FONT};letter-spacing:.5px;text-transform:uppercase;color:{t["head"]}">{escape(heading)}</td></tr>
<tr><td style="padding:10px 0 4px;font:16px/1.5 {FONT};color:{t["intro"]}">{escape(intro)}</td></tr>
<tr><td><table role="presentation" width="100%" cellpadding="0" cellspacing="0">{rows}</table></td></tr>
<tr><td style="padding:28px 0 8px"><table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="border-radius:999px;border:1.5px solid {t["accent"]};background:{t["btn"]};background-image:{t["grad"]}">
<a href="{url}" style="display:block;padding:14px 24px;font:700 17px {FONT};color:#ffffff;text-decoration:none;border-radius:999px">{escape(button_label)}</a></td></tr></table></td></tr>
<tr><td style="padding:8px 0 0;font:13px/1.5 {FONT};color:{t["muted"]}">If the button does not open, copy this address: <a href="{url}" style="color:{t["accent"]}">{escape(button_url)}</a></td></tr>
<tr><td style="padding:24px 0 0;font:12px {FONT};color:{t["foot"]}">{escape(footer)}</td></tr>
</table></td></tr></table></body></html>"""


def text(heading: str, intro: str, fields: list, button_label: str, button_url: str) -> str:
    lines = [heading, "", intro, ""] + [f"{k}: {v if str(v).strip() else '-'}" for k, v in fields] + ["", f"{button_label}: {button_url}", ""]
    return "\n".join(lines)


def to_customer(heading: str, intro: str, fields: list, button_label: str, button_url: str, app: str = "hermit") -> str:
    """The same look for a mail to a customer: the footer names the app only."""
    return render(app, heading, intro, fields, button_label, button_url, footer=f"{APPS[app_of(app)][0]} · felixahealth.com")
