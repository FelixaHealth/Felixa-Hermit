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

# ---- demo data for the Teach page: invented sample chats, three invented raters, two known-answer chats. No model results (those come from the Mac pipeline).
OPEN = ["ok round two", "ready when you are", "lets run it back", "who is picking the map", "back online"]
FLAT = ["sure", "fine by me", "ok whatever", "if you say so", "k"]
JAB = ["you went the wrong way again", "nice play, genius", "that was the worst call yet", "do you even read the chat", "wow, so helpful"]
HIT = ["it was lag, not me", "at least I try", "you are the one who keeps dying", "say that again", "talk to the hand"]
ENDS = ["I am done with you", "whatever, I am muting", "you cost us the game", "go play with someone else", "bye"]


def seed_teach():
    """Adds a small Teach queue and some answers, only when the queue is empty."""
    import teach_store as T
    with T.db() as c:
        if c.execute("SELECT COUNT(*) FROM items").fetchone()[0]:
            return
    rnd = random.Random(11)
    names = [("Ann", "Bob"), ("Kai", "Lou"), ("Mia", "Noa")]
    items = []
    for i in range(42):
        p, q = names[i % 3]
        msgs = [OPEN[i % 5], FLAT[(i + 1) % 5], JAB[i % 5], HIT[(i + 2) % 5], JAB[(i + 3) % 5], HIT[(i + 4) % 5], JAB[(i + 1) % 5], ENDS[i % 5]]
        msgs = [{"who": p if k % 2 == 0 else q, "text": t, "t": f"20:{10 + k:02d}"} for k, t in enumerate(msgs)]
        a = {"T": 2, "I": 3 + i % 2, "E": 5 + i % 2, "tox": [4 + i % 3], "hr": []}
        if i % 9 == 4:
            a = {"T": 2, "I": 4, "tox": [4], "hr": []}                                   # no E: no pattern step
        b = dict(a)
        if i % 3 == 0 and "E" in b:
            b["E"] = min(7, a["E"] + 1)
        if i % 5 == 0:
            b["tox"] = sorted(set(a["tox"]) | {6})
        if i % 11 == 7:
            b["hr"] = [7]
        sug = [{"reader": "ollama", "pattern": "blame_shifting", "why": "Message 4 turns the blame back on the other player."}] if i % 4 == 0 else []
        items.append((f"demo{i:03d}", msgs, a, b, sug))
    gold = {"tie": {"T": 2, "I": 3, "E": 5}, "th": {"tox": [4], "hr": []}, "pattern": ["tit_for_tat"]}
    for k, (iid, msgs, a, b, sug) in enumerate(items):
        T.add_item(iid, "sample", msgs, a, b, suggestions=sug, gold=gold if iid in ("demo000", "demo001") else None, rank=k + 1)
    raters = [("demo.rater1@example.com", 0.0), ("demo.rater2@example.com", 0.25), ("demo.rater3@example.com", 0.55)]
    for email, noise in raters:
        for iid, msgs, a, b, _ in items[:36]:
            if rnd.random() < 0.1:
                continue
            ms = int(rnd.uniform(1500, 9000))
            if iid in ("demo000", "demo001"):
                T.save_answer(iid, "tie", email, "n" if noise > 0.5 else "a", {"T": 2, "I": 4, "E": 6} if noise > 0.5 else None, ms)
            elif rnd.random() < noise:
                T.save_answer(iid, "tie", email, "b" if rnd.random() < 0.6 else "z", None, ms)
            else:
                T.save_answer(iid, "tie", email, "a", None, ms)
            T.save_answer(iid, "th", email, rnd.choice("aab") if noise < 0.5 else rnd.choice("abz"), None, ms // 2)
            if T.pattern_ok(iid, email) and rnd.random() < 0.7:
                T.save_pattern(iid, email, rnd.choice([["blame_shifting"], ["tit_for_tat"], "none", ["tit_for_tat", "failed_repair"]]), ms)
