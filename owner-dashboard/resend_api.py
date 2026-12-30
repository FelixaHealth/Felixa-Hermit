"""Sending through Resend's HTTPS API when the SMTP host is smtp.resend.com. Railway blocks outbound SMTP ports below the Pro plan, and HTTPS always works.
Uses the same variables as SMTP: the password is the Resend API key. Standard library only. The key and the message body are never logged."""
from __future__ import annotations
import json, urllib.request

API = "https://api.resend.com/emails"
TIMEOUT = 15


def applies(host: str) -> bool:
    return (host or "").strip().lower() == "smtp.resend.com"


def send(key: str, sender: str, to: str, subject: str, text: str, html: str | None = None) -> None:
    """Raises on any failure (no key, a refused request, a network error), like smtplib does, so the callers' handling stays the same."""
    if not key: raise RuntimeError("no Resend API key")
    payload = {"from": sender, "to": [to], "subject": subject, "text": text}
    if html: payload["html"] = html
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(API, data=data, method="POST", headers={"Authorization": "Bearer " + key, "Content-Type": "application/json", "User-Agent": "felixa-hermit"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        if not 200 <= r.status < 300: raise RuntimeError(f"Resend answered {r.status}")
