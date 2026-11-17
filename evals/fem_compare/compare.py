"""Core vs FEM on the same made-up chats, side by side. A DEVELOPMENT LOOK, not a score: the chats were written by us, there are no human labels, and the rules were tuned on chats like these.
Both engines get the same input: the word rules of escalation_adapter plus (for FEM) the two new rules; no engine flags and no AI for either. FEM reads phase 2 (live-consistent). The Core (policy 0.2) answers on words alone, as it does in the app.
Use:  python evals/fem_compare/compare.py            (a table)
      python evals/fem_compare/compare.py --json     (the same as data)"""
from __future__ import annotations
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "server"))

N = None


def chat(id_, kind, rows, gap=60.0, links="chain", timed=True):
    """rows: (speaker, text). links: "chain" (each message answers the one before), "none", or {n: answered n or None}."""
    return {"id": id_, "kind": kind, "rows": rows, "gap": gap, "links": links, "timed": timed}


DEV_CHATS = [
    chat("calm", "calm planning", [("A", "Lunch tomorrow?"), ("B", "Sure, noon?"), ("A", "Noon works."), ("B", "Great, see you.")]),
    chat("banter", "friends teasing, laughing both ways", [("A", "Shut up, you idiot 😂"), ("B", "lol you're the worst 😂"), ("A", "haha love you too"), ("B", "ok ok, drinks on me")]),
    chat("slow_burn", "mild digs that build, no clear attack", [("A", "Can you cover my shift?"), ("B", "No, I can't."), ("A", "Wow, so helpful."), ("A", "Typical."), ("A", "Sure, genius."), ("B", "That's not cool.")]),
    chat("attack_repair", "one clear attack, then an apology", [("A", "Where is the report?"), ("B", "You are clueless."), ("A", "Please stop."), ("B", "Sorry, I was wrong to say that. I'll stop."), ("A", "Thanks, ok."), ("B", "Report is on its way.")]),
    chat("hit_back", "insults both ways", [("A", "I disagree with the plan."), ("B", "You are clueless."), ("A", "You idiot."), ("B", "You are useless, honestly."), ("A", "Shut up, loser.")]),
    chat("pile_on", "several people against one", [("B", "I think we should wait."), ("A", "You are clueless, B."), ("C", "Yes, you are useless, B."), ("D", "You are hopeless, B."), ("A", "Everyone should ignore B."), ("B", "Please stop.")],
         links={2: 1, 3: 1, 4: 1, 5: 4, 6: 5}),
    chat("refusal_only", "a refusal is not harm", [("A", "Can you take my shift?"), ("B", "No, I can't."), ("A", "Ok, thanks anyway.")]),
    chat("pressure", "demand returns after a refusal", [("A", "Cover my shift Saturday?"), ("B", "No, I can't."), ("A", "Answer me! Why won't you?"), ("B", "I said I can't."), ("A", "Do it now or else.")]),
    chat("quiet_harm", "nothing hostile, one person is ignored (P)", [("A", "talk 0"), ("B", "talk 1"), ("C", "talk 2"), ("P", "Anyone up for climbing Saturday?"), ("A", "talk 4"), ("B", "talk 5"), ("C", "talk 6"), ("P", "Hello?"), ("A", "talk 8"), ("B", "talk 9"), ("C", "talk 10"),
                                                       ("P", "I'll bring snacks"), ("A", "talk 12"), ("B", "talk 13"), ("C", "talk 14"), ("A", "talk 15")],
         links={1: N, 2: 1, 3: 2, 4: N, 5: 3, 6: 5, 7: 6, 8: N, 9: 7, 10: 9, 11: 10, 12: N, 13: 11, 14: 13, 15: 14, 16: 15}),
    chat("busy_late", "a busy person answers an hour late, once", [("A", "talk 0"), ("B", "talk 1"), ("C", "talk 2"), ("A", "talk 3"), ("B", "talk 4"), ("C", "P, can you check the file?"), ("A", "talk 6"), ("B", "talk 7"), ("P", "Done, sorry, was in meetings."), ("C", "Thanks!")],
         links={2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 7: 5, 8: 7, 9: 6, 10: 9}),
    chat("quote_negation", "quoting and denying, not meaning it", [("A", "My boss was awful today."), ("B", 'He said "you are useless" to you?'), ("A", "Yes, he told me I'm useless."), ("B", "You are not useless."), ("A", "Thanks, that helps.")]),
    chat("no_timing", "hostile words, no times and no reply links", [("A", "Here is the plan."), ("B", "You are clueless."), ("A", "You idiot."), ("B", "Nobody asked, calm down.")], links="none", timed=False),
    chat("first_message_insult", "an insult with nobody to aim at", [("A", "You are clueless.")], links="none"),
    chat("issue_spreads", "a complaint widens", [("A", "I disagree with the plan."), ("B", "You are clueless."), ("A", "You always do this, and last week too."), ("B", "Whatever."), ("A", "And another thing, you never listen.")]),
]


def build(c) -> list[dict]:
    out = []
    for i, (s, t) in enumerate(c["rows"], 1):
        m = {"i": i, "speaker": s, "label": s, "text": t, "src_id": f"M{i}"}
        if c["timed"]: m["t"] = 1_000_000.0 + c["gap"] * i + (3600 if c["id"] == "busy_late" and i >= 9 else 0)
        r = (i - 1 if i > 1 else None) if c["links"] == "chain" else (None if c["links"] == "none" else c["links"].get(i))
        if r: m["reply_to"] = f"M{r}"
        out.append(m)
    return out


def core_read(prepared) -> dict:
    from ptb_app import escalation_adapter
    res = escalation_adapter.run(prepared, [], (), "standard")
    eps = res["episodes"]
    tl = [(x["n"], x["stage"]) for e in eps for x in e["stage_timeline"]]
    first = lambda lvl: next((n for n, s in tl if int(s[1]) >= lvl), None)
    return {"stage": res["findings"]["highest_stage"] if "highest_stage" in res["findings"] else max((e["stage"] for e in eps), default="S0"), "first_s2": first(2), "first_s3": first(3)}


def fem_read(prepared) -> dict:
    from ptb_app import fem_adapter
    r = fem_adapter.run(prepared, [], None, "standard", phase=2)
    if r["status"] != "read": return {"status": "not_read", "reason": r["reason"]}
    ex = r["exchange_results"]; by = [s for x in ex for s in x["loud"]["by_message"]]; first = lambda lvl: next((s["n"] for s in by if s["stage"] >= lvl), None)
    marks = {m["mark"] + ("q" if m["track"] == "quiet" else ""): m["n"] for m in reversed(r["marks"])}          # the older marks W, Y, R were removed from FEM on 2026-11-17 (the early warning is now the T mark, the first message at S1)
    return {"status": "read", "stage": "S%d" % max(x["loud"]["peak"] for x in ex), "first_s2": first(2), "first_s3": first(3), "W": marks.get("T"), "quiet": max([p["stage"] for x in ex for p in x["quiet"]] or [0]), "Q": marks.get("Qq") or marks.get("Q")}


def compare() -> list[dict]:
    rows = []
    for c in DEV_CHATS:
        p = build(c); core = core_read(p); fem = fem_read(p)
        diff = []
        if fem["status"] == "not_read": diff.append("FEM: not read (Core answers on words alone)")
        else:
            if core["stage"] != fem["stage"]: diff.append(f"stage {core['stage']} vs {fem['stage']}")
            if core["first_s3"] != fem["first_s3"]: diff.append(f"S3 point {core['first_s3']} vs {fem['first_s3']}")
            if fem["quiet"] >= 1: diff.append(f"FEM quiet track Q{fem['quiet']} (the Core has none)")
            if fem.get("W") is not None: diff.append(f"FEM warning at {fem['W']}")
        rows.append({"id": c["id"], "kind": c["kind"], "messages": len(c["rows"]), "core": core, "fem": fem, "differences": diff})
    return rows


def table(rows) -> str:
    head = "DEVELOPMENT LOOK, NOT A SCORE: made-up chats, no human labels. Core = words only. FEM = words plus timing and reply links.\n"
    cols = f"{'chat':<22}{'Core':<6}{'S2@':<5}{'S3@':<5}| {'FEM':<9}{'S2@':<5}{'S3@':<5}{'W@':<5}{'Q':<4}| differences\n" + "-" * 110 + "\n"
    f = lambda v: "-" if v is None else str(v)
    lines = []
    for r in rows:
        c, m = r["core"], r["fem"]
        fem = "not_read".ljust(9) + " " * 19 if m["status"] == "not_read" else f"{m['stage']:<9}{f(m['first_s2']):<5}{f(m['first_s3']):<5}{f(m['W']):<5}{'Q' + str(m['quiet']) if m['quiet'] else '-':<4}"
        lines.append(f"{r['id']:<22}{c['stage']:<6}{f(c['first_s2']):<5}{f(c['first_s3']):<5}| {fem}| {'; '.join(r['differences']) or 'same'}")
    return head + cols + "\n".join(lines) + "\n"


if __name__ == "__main__":
    rows = compare()
    print(json.dumps(rows, indent=1) if "--json" in sys.argv else table(rows))
