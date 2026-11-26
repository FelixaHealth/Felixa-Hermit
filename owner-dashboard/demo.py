"""Demo data for showing the dashboard. Used only when HERMIT_DEMO=1 or `manage.py seed-demo`."""
import random, time
import store

DEMO = [
    ("northwind", "Northwind School District", "EU", "Pro", "Active", [("Northwind High", 412, 1280), ("Riverside Middle", 268, 740), ("Hillcrest Primary", 190, 310)]),
    ("harbor", "Harbor Games", "US", "Team", "Active", [("Community Discord", 5200, 41000), ("Support Desk", 24, 530)]),
    ("lakeview", "City of Lakeview", "EU", "Pro", "Trial", [("Citizen Help Line", 58, 920)]),
    ("brightkids", "Brightkids Club", "US", "Team", "Paused", [("Parents Group", 140, 0)]),
]

def seed():
    if store.has_orgs(): return
    rnd = random.Random(7); now = int(time.time())
    for oid, name, region, plan, status, wps in DEMO:
        store.add_org(oid, name, region, plan, status)
        for wname, people, chats in wps:
            store.add_workplace(oid, wname, people, status)
            weeks = 8 if status != "Paused" else 3
            for d in range(weeks * 7):
                k = 1.0 + 0.08 * rnd.uniform(-1, 1) if status != "Paused" else 0.5
                ch = round(chats / 7 * k * (0.9 + d * 0.003)); fl = max(0, round(ch * 0.012 * rnd.uniform(0.6, 1.4)))
                lv = [0, 0, 0, 0]
                for _ in range(fl): lv[rnd.choices(range(4), (50, 30, 15, 5))[0]] += 1
                lo, me, hi, he = lv
                ts = now - d * 86400 - 3600 - (30 * 86400 if status == "Paused" else 0) * 0
                if status == "Paused": ts -= 12 * 86400
                md = "live" if (oid == "harbor" and wname == "Community Discord") else "report"      # one workplace is read live, the others in reports
                store.record_stats(oid, wname, ch, lo, me, hi, he, ts=ts, mode=md)
                store.record_usage(oid, wname, "hermit_engine", ch, 0, 0, ts=ts, mode=md)
                store.record_usage(oid, wname, "word_rules", round(ch * 0.02), 0, 0, ts=ts)
                store.record_usage(oid, wname, "transcription", round(ch * 0.01), 0, 0, ts=ts)
                store.record_usage(oid, wname, "file_uploads", round(ch * 0.005), 0, 0, ts=ts)
                if oid == "harbor":
                    c = round(ch * 0.05); store.record_usage(oid, wname, "anthropic_api", c, round(c * 2000), round(c * 500), "claude-haiku-5-5", ts=ts, mode=md)
                if oid == "lakeview":
                    c = round(ch * 0.03); store.record_usage(oid, wname, "openai_api", c, round(c * 1800), round(c * 400), "gpt-5-mini", ts=ts)

    # installs, downloads, versions and readers for the Hermit Master screens
    day = 86400; r2 = random.Random(11); chans = ("web", "desktop", "phone", "mac")
    reader = {"northwind": "hermit_engine", "harbor": "claude_login", "lakeview": "hermit_engine", "brightkids": "word_rules"}
    ver = {"northwind": "0.1.0", "harbor": "0.1.0", "lakeview": "0.0.9", "brightkids": "0.0.9"}
    for oid, name, region, plan, status, wps in DEMO:
        for wname, people, chats in wps:
            store.touch_fleet(oid, wname, ver[oid], "0.1.0", reader[oid], ts=now - r2.randint(0, 3) * day - 600)
            for i in range(2 if status != "Paused" else 1):
                iid = f"demo-{oid}-{wname[:4]}-{i}".replace(" ", "")
                store.record_event("install", iid, r2.choice(chans), ver[oid], oid, wname, ts=now - r2.randint(1, 25) * day)
                store.record_event("first_open", iid, "web", ver[oid], oid, wname, ts=now - r2.randint(0, 24) * day)
            if oid != "brightkids": store.record_event("deciphier_download", "", "mac", ver[oid], oid, wname, ts=now - r2.randint(0, 20) * day)
        store.audit("owner@example.com", "login", None, None)
    store.record_purchase("harbor", "deciphier", 2, None, "demo")
