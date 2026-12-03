#!/usr/bin/env python3
"""Run once to set up. Commands: create-owner EMAIL | add-org ID NAME REGION [PLAN] | add-workplace ORG_ID NAME | show-ingest-key | seed-demo | license-code ORG_ID [USES] | analyse ORG_ID WORKPLACE FILE [DAYS] | invite EMAIL ORG_ID [admin|viewer] | reset-user EMAIL | remind"""
import getpass, sys
import auth, config, store

def main(a):
    if not a: sys.exit(__doc__)
    cmd = a[0]
    if cmd == "create-owner" and len(a) == 2:
        pw = getpass.getpass("Password (12+ characters): ")
        if len(pw) < 12 or pw != getpass.getpass("Again: "): sys.exit("Not saved: too short or not the same.")
        secret = auth.new_totp_secret()
        store.put_owner(a[1], auth.hash_password(pw), secret)
        print(f"Owner saved. Add this to an authenticator app:\n  otpauth://totp/Felixa%20Hermit:{a[1]}?secret={secret}&issuer=Felixa%20Hermit")
    elif cmd == "add-org" and len(a) in (4, 5):
        store.add_org(a[1], a[2], a[3].upper(), *(a[4:5] or ["Team"])); print("Added.")
    elif cmd == "add-workplace" and len(a) == 3:
        store.add_workplace(a[1], a[2]); print("Added.")
    elif cmd == "license-code" and len(a) in (2, 3) and config.LICENSE:        # an activation code for an organisation (HERMIT_LICENSE=1)
        import licensing
        with licensing._db(immediate=True) as c:
            if not c.execute("SELECT 1 FROM orgs WHERE id=?", (a[1],)).fetchone(): sys.exit("No such organization.")
            licensing.ensure_license(a[1], c); code, exp = licensing._make_code(c, a[1], int(a[2]) if len(a) == 3 else 5)
        print(f"Code {code} (valid 14 days).")
    elif cmd == "show-ingest-key":
        print(config.INGEST_KEY)
    elif cmd in ("analyse",) and len(a) in (4, 5):
        import engine_connector
        with open(a[3], "rb") as f: data = f.read()
        r = engine_connector.analyse(a[1], a[2], a[3], data, int(a[4]) if len(a) == 5 else None)
        print("Recorded (numbers only):", r)
    elif cmd == "invite" and len(a) in (3, 4):
        tok = auth.new_token()
        res = store.create_invite(a[1], a[2], a[3] if len(a) == 4 else "viewer", auth.token_hash(tok))
        print("Already has an account: access added." if res == "existing" else f"Send this link (works once, 3 days): http://127.0.0.1:{config.PORT}/accept.html?token={tok}")
    elif cmd == "reset-user" and len(a) == 2:
        if not store.get_owner(a[1]): sys.exit("No such user.")
        tok = auth.new_token(); store.create_reset(a[1], auth.token_hash(tok)); store.audit("manage.py", "reset_link", None, a[1])
        print(f"Send this link (works once, 24 hours): http://127.0.0.1:{config.PORT}/reset.html?token={tok}")
    elif cmd == "remind":
        import onboarding, mailer
        if not mailer.enabled(): sys.exit("E-mail is not set up (HERMIT_SMTP_HOST, HERMIT_MAIL_FROM, HERMIT_PUBLIC_URL).")
        n = 0
        for oid in onboarding.stuck():
            r = onboarding.remind(oid, "manage.py"); n += r.get("sent", 0); print(oid, r)
        print(f"{n} reminder e-mails sent.")
    elif cmd == "seed-demo":
        import demo; demo.seed(); demo.seed_teach(); print("Demo data added." if True else "")
    else:
        sys.exit(__doc__)

if __name__ == "__main__":
    main(sys.argv[1:])
