"""E-mail from Felixa Health: the invitation to a new admin and a reminder when an organization is stuck. Off until SMTP is set. Standard library only.
Settings (environment): HERMIT_SMTP_HOST, HERMIT_SMTP_PORT (587; 465 uses SSL), HERMIT_SMTP_USER, HERMIT_SMTP_PASSWORD, HERMIT_MAIL_FROM, HERMIT_PUBLIC_URL (the address customers open, for the links).
Mails hold the organization name, a link and a plain sentence. No chat text, no numbers about people."""
import logging, email.utils, os, re, smtplib, ssl
import config, resend_api, mail_html
from email.message import EmailMessage

def _cfg():
    return {"host": os.environ.get("HERMIT_SMTP_HOST", ""), "port": int(os.environ.get("HERMIT_SMTP_PORT", "587") or 587), "user": os.environ.get("HERMIT_SMTP_USER", ""),
            "password": os.environ.get("HERMIT_SMTP_PASSWORD", ""), "from": os.environ.get("HERMIT_MAIL_FROM", ""), "url": os.environ.get("HERMIT_PUBLIC_URL", "").rstrip("/")}

def enabled():
    c = _cfg(); return bool(c["host"] and c["from"] and c["url"].startswith("https://"))

def _send(msg):
    """The one place that talks to the mail server. Tests replace it."""
    c = _cfg(); ctx = ssl.create_default_context()
    if resend_api.applies(c["host"]):
        h = msg.get_body(("html",))
        resend_api.send(c["password"], str(msg["From"]), str(msg["To"]), str(msg["Subject"]), msg.get_body(("plain",)).get_content(), h.get_content() if h else None); return
    if c["port"] == 465:
        with smtplib.SMTP_SSL(c["host"], c["port"], context=ctx, timeout=15) as s:
            if c["user"]: s.login(c["user"], c["password"])
            s.send_message(msg)
    else:
        with smtplib.SMTP(c["host"], c["port"], timeout=15) as s:
            s.starttls(context=ctx)
            if c["user"]: s.login(c["user"], c["password"])
            s.send_message(msg)

def _clean(t): return re.sub(r"[\r\n]+", " ", str(t or "")).strip()[:120]

def _mail(to, subject, body, html=None):
    if not enabled(): return False
    if not re.fullmatch(r"[^@\s]{1,64}@[^@\s]{1,200}", to or ""): return False
    m = EmailMessage(); m["From"] = config.branded(_cfg()["from"]); m["To"] = to; m["Subject"] = _clean(subject); m.set_content(body)
    if html: m.add_alternative(html, subtype="html")
    m["Date"] = email.utils.formatdate(localtime=False)
    m["Message-ID"] = email.utils.make_msgid(domain=(email.utils.parseaddr(_cfg()["from"])[1].rsplit("@", 1)[-1] or "localhost"))
    try: _send(m); return True
    except Exception as e:
        logging.getLogger("hermit").warning("mail not sent (%s): %s", _clean(subject), (type(e).__name__ + " " + str(e))[:160].replace(to, "<address>"))      # the reason, never the address
        return False

def invite(to, org_name, link_path, role="admin"):
    """The invitation to a new person. The link works once and expires in 3 days."""
    url = _cfg()["url"] + link_path
    who = "an admin" if role == "admin" else "a viewer"
    return _mail(to, f"You are invited to {_clean(org_name)} on Felixa Hermit",
                 f"You have been invited to {_clean(org_name)} on Felixa Hermit as {who}.\n\nOpen this link to set your password. It works once and expires in 3 days:\n{url}\n\nIf you did not expect this, ignore this message.\n",
                 mail_html.to_customer("You are invited", f"You have been invited to {_clean(org_name)} on Felixa Hermit as {who}. Set your password to get started. The link works once and expires in 3 days. If you did not expect this, ignore this message.",
                                       [("Organisation", _clean(org_name)), ("Role", "Admin" if role == "admin" else "Viewer")], "Set your password", url))

def reset_password(to, link_path, app=None):
    """The forgot-password mail: one link that works once and expires in 2 hours. For a Hermit or Phantom account (app given) the mail and the page it opens speak of that app."""
    url = _cfg()["url"] + link_path
    name = mail_html.APPS[mail_html.app_of(app)][0] if app else "Felixa"
    return _mail(to, f"Reset your {name} password",
                 f"Someone asked to reset the password for this address on {name}.\n\nOpen this link to choose a new password. It works once and expires in 2 hours:\n{url}\n\nIf it was not you, ignore this message: nothing changes.",
                 mail_html.to_customer("Reset your password", f"Someone asked to reset the password for this address on {name}. The link works once and expires in 2 hours. If it was not you, ignore this message: nothing changes.",
                                       [], "Choose a new password", url, **({"app": app} if app else {})))

def reminder(to, org_name, next_step, done, total):
    """A short nudge to an admin: what is done and the one next step."""
    return _mail(to, f"Next step for {_clean(org_name)} on Felixa Hermit",
                 f"{_clean(org_name)} is {done} of {total} steps into setting up Felixa Hermit.\n\nNext step: {_clean(next_step)}\n\nSign in at {_cfg()['url']}/ to continue. Reply to this message if you need help.\n",
                 mail_html.to_customer("Your next step", f"{_clean(org_name)} is part way through setting up Felixa Hermit. Reply to this message if you need help.",
                                       [("Done", f"{done} of {total} steps"), ("Next step", _clean(next_step))], "Continue setting up", _cfg()["url"] + "/"))

def activation_code(to, org_name, app, code):
    """The code that opens a new trial. It goes to the address that asked, which also shows the address is theirs."""
    name = mail_html.APPS[mail_html.app_of(app)][0]
    c = f"{code[:4]}-{code[4:8]}-{code[8:]}"
    return _mail(to, f"Your {name} code", f"Your free trial of {name} for {_clean(org_name)} is ready.\n\nYour code: {c}\n\nWrite it in the app and press Activate. The code works once.\n",
                 mail_html.to_customer("Your code", f"Your free trial of {name} for {_clean(org_name)} is ready. Write this code in the app and press Activate. It works once.",
                                       [("Code", c)], "Open the app", SITE_APP.get(mail_html.app_of(app), SITE_APP["hermit"]), app=app))

SITE_APP = {"hermit": "https://www.felixahealth.com/hermit/app/", "phantom": "https://www.felixahealth.com/phantom/app/"}

def trial_reminder(to, org_name, app, days_left, url):
    """The trial is about to end or has ended: one mail with the way to full access. days_left <= 0 means it has ended."""
    name = mail_html.APPS[mail_html.app_of(app)][0]
    ended = days_left <= 0
    head = "Your trial has ended" if ended else ("Your trial ends tomorrow" if days_left == 1 else f"Your trial ends in {days_left} days")
    line = (f"The free trial of {name} for {_clean(org_name)} has ended. Nothing was deleted. Ask for full access and your team carries on where it stopped."
            if ended else f"The free trial of {name} for {_clean(org_name)} ends soon. Ask for full access now and your team keeps working without a break.")
    return _mail(to, f"{head}: {_clean(org_name)} on {name}", f"{line}\n\nAsk for full access here:\n{url}\n\nReply to this message if you need help.\n",
                 mail_html.to_customer(head, line, [("Organisation", _clean(org_name))], "Ask for full access", url, app=app))

def test(to):
    """One short test mail from the Hermit sender, so the owner can see that sending works."""
    return _mail(to, "Test e-mail from Felixa Health", f"This is a test e-mail from Felixa Health, sent from {_cfg()['from']}.\n\nIf it reached you, invitations and reminders to customers can be sent.\n",
                 mail_html.to_customer("Test e-mail", "This is a test e-mail from Felixa Health. If it reached you, invitations and reminders to customers can be sent.",
                                       [("Sent from", _cfg()["from"])], "Open Master", _cfg()["url"] + "/"))
