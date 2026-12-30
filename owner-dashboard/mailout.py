"""Plain-text mail. Real sending through SMTP when HERMIT_SMTP_HOST is set, otherwise OUTBOX MODE: each message is written as a small .json file under data/outbox/
and listed for the owner in Teach, so nothing is lost and nothing is sent. A real send that fails also lands in the outbox, marked "failed".
Standard library only. Passwords and message bodies are never logged."""
from __future__ import annotations
import email.utils, json, logging, os, secrets, smtplib, ssl, threading, time
from email.message import EmailMessage
import config, resend_api, mail_html

log = logging.getLogger("hermit")
OUTBOX = os.path.join(config.DATA, "outbox")
TIMEOUT = 15
_SEQ = [0]
_SEQ_LOCK = threading.Lock()


def _clean(s: str, limit: int = 300) -> str:
    """One line, no control characters (no header injection through an address or a subject)."""
    return "".join(ch if ch.isprintable() else " " for ch in str(s)).strip()[:limit]


def _to_outbox(to: str, subject: str, body: str, kind: str, status: str, html: str | None = None, sender: str | None = None) -> None:
    os.makedirs(OUTBOX, mode=0o700, exist_ok=True)
    try:
        os.chmod(OUTBOX, 0o700)
    except OSError:
        pass
    with _SEQ_LOCK:                                    # file names sort in the order the mails were made, even within one millisecond
        _SEQ[0] = max(_SEQ[0] + 1, int(time.time() * 1000) * 1000)
        name = f"{_SEQ[0]:016d}-{secrets.token_hex(4)}.json"
    fd = os.open(os.path.join(OUTBOX, name), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"to": to, "subject": subject, "body": body, "created": int(time.time()), "kind": kind, "status": status, "html": html, "sender": sender}, f, ensure_ascii=False)


def _smtp_send(to: str, subject: str, body: str, html: str | None = None, sender: str | None = None) -> None:
    named = sender or config.MASTER_MAIL_FROM                                        # as the settings name it: tells Phantom's mails apart
    sender = config.branded(named)
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = sender, to, subject
    m["Date"] = email.utils.formatdate(localtime=False)
    m["Message-ID"] = email.utils.make_msgid(domain=(email.utils.parseaddr(sender)[1].rsplit("@", 1)[-1] or "localhost"))     # "Name <a@b>" gives b
    m.set_content(body)
    if not html:                                               # every mail has the Felixa look, also one written as plain text only
        phantom = "phantom" in subject.lower() or bool(config.PHANTOM_MAIL_FROM and config.PHANTOM_MAIL_FROM in named)
        html = mail_html.from_text(subject, body, "phantom" if phantom else "hermit")
    m.add_alternative(html, subtype="html")
    if resend_api.applies(config.SMTP_HOST):
        resend_api.send(config.SMTP_PASS, sender, to, subject, body, html); return
    tls = config.SMTP_TLS
    if tls == "ssl":
        s = smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=TIMEOUT, context=ssl.create_default_context())
    else:
        s = smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=TIMEOUT)
    try:
        if tls == "starttls":
            s.starttls(context=ssl.create_default_context())
        if config.SMTP_USER:
            s.login(config.SMTP_USER, config.SMTP_PASS)
        s.send_message(m)
    finally:
        try:
            s.quit()
        except Exception:
            pass


def send(to: str, subject: str, body: str, kind: str = "notice", html: str | None = None, sender: str | None = None) -> str:
    """Returns "sent", "outbox" (no SMTP host set: kept for the owner) or "failed" (the real send did not work: kept in the outbox, marked failed). Never raises."""
    to, subject, kind = _clean(to), _clean(subject), _clean(kind, 40) or "notice"
    body = str(body)
    try:
        if not config.SMTP_HOST:
            _to_outbox(to, subject, body, kind, "outbox")
            log.info("mail kind=%s kept in the outbox", kind)
            return "outbox"
        try:
            _smtp_send(to, subject, body, html, _clean(sender) if sender else None)
            log.info("mail kind=%s sent", kind)
            return "sent"
        except Exception as e:                                    # the error class only: the text of an SMTP error can echo the address or the login
            log.warning("mail kind=%s failed: %s", kind, type(e).__name__)
            _to_outbox(to, subject, body, kind, "failed", html, _clean(sender) if sender else None)      # kept whole, so a second try looks the same
            return "failed"
    except Exception as e:
        log.warning("mail kind=%s could not be kept: %s", kind, type(e).__name__)
        return "failed"


def retry_failed(to: str, days: int = 3) -> int:
    """Sends again, as they were, the mails to this address that did not go through in the last days. Returns how many went."""
    if not config.SMTP_HOST:
        return 0
    n = 0
    for m in list_outbox()[::-1]:
        if m["status"] != "failed" or m["to"] != _clean(to) or time.time() - (m["created"] or 0) > days * 86400:
            continue
        try:
            with open(os.path.join(OUTBOX, m["id"] + ".json"), encoding="utf-8") as f:
                kept = json.load(f)
            _smtp_send(m["to"], m["subject"], m["body"], kept.get("html"), kept.get("sender"))
            os.remove(os.path.join(OUTBOX, m["id"] + ".json")); n += 1
        except Exception as e:
            log.warning("mail retry failed: %s", type(e).__name__)
            break
    return n


def list_outbox() -> list[dict]:
    """Messages waiting in the outbox, newest first: {id, to, subject, body, created, kind, status}. Owner use only (invite mails hold a sign-in link)."""
    out = []
    try:
        names = sorted(n for n in os.listdir(OUTBOX) if n.endswith(".json"))
    except FileNotFoundError:
        return []
    for n in names:
        try:
            with open(os.path.join(OUTBOX, n), encoding="utf-8") as f:
                d = json.load(f)
            out.append({"id": n[:-5], **{k: d.get(k) for k in ("to", "subject", "body", "created", "kind", "status")}})
        except (OSError, ValueError):
            continue
    return out[::-1]


def clear_outbox() -> int:
    n = 0
    try:
        for name in os.listdir(OUTBOX):
            if name.endswith(".json"):
                try:
                    os.remove(os.path.join(OUTBOX, name)); n += 1
                except OSError:
                    pass
    except FileNotFoundError:
        pass
    return n
