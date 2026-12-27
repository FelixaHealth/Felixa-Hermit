"""The look of the e-mails: a light page and a white card, the floating Felixa globe on top, a serif heading, quiet field rows and one pill button, signed Felixa Health Inc. Hermit is gold, Phantom green.
Table layout and inline styles only, so it shows the same in Gmail, Outlook and Apple Mail. Every value is escaped. The plain-text part is always sent too."""
from __future__ import annotations
from html import escape
import re
import config

APPS = {"hermit": ("Felixa Hermit",), "phantom": ("Felixa Phantom",)}
# Each app keeps its own accent on a light, calm page: Hermit amber gold, Phantom green. Every mail, of both apps, has the same globe on top and no picture at the bottom.
# The globe has an address of its own: a mail program keeps its copy of a picture by address, so an old logo would still show under an address used before.
GLOBE = "mail-globe.gif"
THEMES = {
    "hermit": {"accent": "#B7791F", "rule": "#E9CF9A", "head": "#2B2116", "btn1": "#F4BE3A", "btn2": "#D9901A", "btn_text": "#2A1600", "btn_line": "#C98A12", "tint": "#FBF5E8"},
    "phantom": {"accent": "#15803D", "rule": "#A7DDBC", "head": "#14241B", "btn1": "#22A55A", "btn2": "#127A3A", "btn_text": "#FFFFFF", "btn_line": "#0F6B32", "tint": "#EEF8F1"},
}
PAGE, CARD, INK, SOFT, HAIR = "#F5F1EA", "#FFFFFF", "#2A2622", "#6F675E", "#ECE5DA"
SERIF = "Georgia,'Times New Roman',serif"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"


def app_of(v) -> str:
    v = str(v or "").strip().lower()
    return "phantom" if v in ("phantom", "community") else "hermit"


def _rich(text: str, color: str) -> str:
    """Escaped text that keeps its line breaks, with web addresses as links."""
    parts = re.split(r"(https?://[^\s<>\"']+[^\s<>\"'.,;:)])", str(text))
    return "".join(f'<a href="{escape(p)}" style="color:{color};word-break:break-all">{escape(p)}</a>' if i % 2 else escape(p) for i, p in enumerate(parts)).replace("\n", "<br>")


def from_text(subject: str, body: str, app: str = "hermit") -> str:
    """The same look for a mail that was written as plain text only, so that no mail leaves without it."""
    return render(app, subject, str(body).strip(), [], "", "")


def render(app: str, heading: str, intro: str, fields: list, button_label: str, button_url: str, footer: str | None = None, small: tuple | None = None, links: list | None = None) -> str:
    """Signed Felixa Health Inc. with www.felixahealth.com. footer is kept for callers and no longer shown. small = (sentence, link text, address): one quiet line under the button, such as "Changed your mind? Unsubscribe"."""
    name = APPS[app_of(app)][0]
    t = THEMES[app_of(app)]
    base = escape(config.PUBLIC_URL, quote=True)
    rows = "".join(
        f'<tr><td style="padding:14px 0 13px;border-top:1px solid {HAIR}">'
        f'<div style="font:700 12px/1.4 {FONT};letter-spacing:2px;text-transform:uppercase;color:{t["accent"]}">{escape(str(k))}</div>'
        f'<div style="padding-top:4px;font:16px/1.45 {FONT};color:{INK};word-break:break-word">{escape(str(v)) if str(v).strip() else "&mdash;"}</div></td></tr>'
        for k, v in fields)
    table = f'<tr><td style="padding:22px 0 0"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-bottom:1px solid {HAIR}">{rows}</table></td></tr>' if fields else ""
    url = escape(button_url, quote=True)
    small_row = (f'<tr><td align="center" style="padding:18px 0 0;font:13px/1.5 {FONT};color:{SOFT}">{escape(small[0])} <a href="{escape(small[2], quote=True)}" style="color:{t["accent"]}">{escape(small[1])}</a></td></tr>' if small else "")
    if links:                                                          # a quiet row of named links under the button, no long addresses
        small_row += f'<tr><td align="center" style="padding:18px 0 0;font:14px/1.9 {FONT}">' + " &middot; ".join(
            f'<a href="{escape(u, quote=True)}" style="color:{t["accent"]};white-space:nowrap">{escape(n)}</a>' for n, u in links) + "</td></tr>"
    raw = "" if links else f'<tr><td align="center" style="padding:10px 0 0;font:12px/1.5 {FONT};color:{SOFT}">Or open <a href="{url}" style="color:{t["accent"]};word-break:break-all">{escape(button_url)}</a></td></tr>'      # the address in full, for a mail with a single link
    button = f"""<tr><td align="center" style="padding:30px 0 6px"><table role="presentation" cellpadding="0" cellspacing="0"><tr><td align="center" style="border-radius:999px;border:1px solid {t["btn_line"]};background:{t["btn2"]};background-image:linear-gradient(180deg,{t["btn1"]},{t["btn2"]})">
<a href="{url}" style="display:inline-block;padding:14px 22px;font:600 16px {FONT};color:{t["btn_text"]};text-decoration:none;border-radius:999px">{escape(button_label)}</a></td></tr></table></td></tr>
{raw}""" if button_url else ""
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light"><meta name="supported-color-schemes" content="light"><title>{escape(heading)}</title></head>
<body style="margin:0;padding:0;background:{PAGE}">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{PAGE}"><tr><td align="center" style="padding:36px 14px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:{CARD};border:1px solid {HAIR};border-top:3px solid {t["rule"]};border-radius:20px">
<tr><td style="padding:30px 28px 34px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0">
<tr><td align="center" style="padding-bottom:18px"><img src="{base}/{GLOBE}" width="140" height="140" alt="Felixa" style="display:block;width:140px;height:140px;border:0;border-radius:50%"></td></tr>
<tr><td align="center" style="padding-bottom:8px;font:600 11px/1.4 {FONT};letter-spacing:2.4px;text-transform:uppercase;color:{t["accent"]}">{escape(name)}</td></tr>
<tr><td align="center" style="font:400 28px/1.2 {SERIF};color:{t["head"]}">{escape(heading)}</td></tr>
<tr><td align="center" style="padding:14px 0 0"><table role="presentation" cellpadding="0" cellspacing="0"><tr><td style="width:48px;height:1px;line-height:1px;font-size:0;background:{t["rule"]}">&nbsp;</td></tr></table></td></tr>
<tr><td style="padding:18px 0 0;font:16px/1.6 {FONT};color:{INK}">{_rich(intro, t["accent"])}</td></tr>
{table}
{button}{small_row}</table></td></tr>
<tr><td style="padding:0 28px"><table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td style="border-top:1px solid {HAIR};height:1px;line-height:1px;font-size:0">&nbsp;</td></tr></table></td></tr>
<tr><td style="padding:18px 28px 24px"><div style="font:400 22px/1.1 {SERIF};color:{INK}">Felixa Health Inc.</div><div style="padding-top:4px;font:13px/1.4 {FONT}"><a href="https://www.felixahealth.com" style="color:{t["accent"]};text-decoration:none">www.felixahealth.com</a></div></td></tr>
</table>
</td></tr></table></body></html>"""


def text(heading: str, intro: str, fields: list, button_label: str, button_url: str, small: tuple | None = None) -> str:
    lines = [heading, "", intro, ""] + [f"{k}: {v if str(v).strip() else '-'}" for k, v in fields] + ["", f"{button_label}: {button_url}", ""] + ([f"{small[0]} {small[1]}: {small[2]}", ""] if small else [])
    return "\n".join(lines)


def to_customer(heading: str, intro: str, fields: list, button_label: str, button_url: str, app: str = "hermit", small: tuple | None = None) -> str:
    """The same look for a mail to a customer: the line under the signature names the app."""
    return render(app, heading, intro, fields, button_label, button_url, footer=f"The {APPS[app_of(app)][0]} team", small=small)
