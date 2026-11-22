"""The 40 made-up DEM exchanges. Expected answers were written by hand from docs/DEM_DESIGN.md (draft 0.4) before the engine ran.
The FEM and TEM readings are written by hand too (stage and hostile flag per message), so DEM's own logic is tested apart from the readers.
Row format: "SPEAKER STAGE FLAGS | text". Flags: h (a sign at someone), @X (aimed at X), digits 1 to 5 after r (rungs). Made up, no real chat."""
from __future__ import annotations


def parse(rows, hr_last=None):
    out = []
    for i, r in enumerate(rows, 1):
        head, text = r.split("|", 1)
        p = head.split(); m = {"n": i, "speaker": p[0], "stage": int(p[1]), "text": text.strip(), "hostile": False, "rungs": []}
        for f in p[2:]:
            f, _, tg = f.partition("@")
            if tg: m["target"] = tg
            if f == "h": m["hostile"] = True
            elif f.startswith("r"): m["rungs"] = [int(c) for c in f[1:]]
        out.append(m)
    return out


C2 = ["A 1 h@B | You never do your part.", "B 2 h@A | That is rich coming from you.", "A 2 h@B | Stop making excuses.", "B 2 h@A | Whatever, you are impossible."]


def quiet(k, stage, start="B"):
    sp = [start, "A" if start == "B" else "B"]
    return [f"{sp[i % 2]} {stage} | Noted, next item." for i in range(k)]


EASE = C2 + ["A 2 r3@B | I am sorry, let us reset.", "B 2 | Okay, go on.", "A 1 | Good, the plan is in the doc."]          # n5 repair, n6 neutral answer, n7 fall to S1
CASES = []


def case(cid, title, rows, **exp):
    hr = exp.pop("hr_last", None)
    CASES.append({"id": cid, "title": title, "messages": parse(rows), "hr_last": hr, "expect": exp})


case(1, "quiet chat", ["A 0 | Morning.", "B 0 | Hi, lunch at one?", "A 0 | Yes.", "B 0 | See you."], level=0, max_level=0, tried=0, end_note=False)
case(2, "mild dig below conflict, apology ignored", ["A 1 h@B | That was a bit lazy.", "B 1 r3@A | Sorry, I will fix it.", "A 1 | Thanks.", "B 0 | Done."], level=0, max_level=0, tried=0)
case(3, "attempt, no answer yet", C2 + ["A 2 r3@B | I am sorry, let us reset."], level=1, max_level=1, outcomes=["waiting"], end_note=True)
case(4, "attempt accepted, no fall", C2 + ["A 2 r3@B | I am sorry, let us reset.", "B 2 | Okay."], level=1, max_level=1, outcomes=["accepted"], end_note=True)
case(5, "easing: accepted repair and a fall of one", EASE + quiet(5, 1), level=2, max_level=2, outcomes=["accepted"], falls=["repair"], end_note=False, first_try=True)
case(6, "calmed: 10 quiet messages after the fall", EASE + quiet(10, 1), level=4, max_level=4, falls=["repair"], resolved=True)
case(7, "resolved: the hurt person accepts warmly", C2 + ["A 2 r3@B | I am sorry, let us reset.", "B 2 r3 | Thanks, I accept that.", "A 1 | Good."] + quiet(10, 1), level=4, max_level=4, resolved=True)
case(8, "relapse after calm", EASE + quiet(10, 1) + ["B 2 h@A | Here we go again."], level=0, max_level=4, relapses=[18], end_note=True)
case(9, "relapse inside the hold", EASE + quiet(4, 1) + ["A 2 h@B | No, you still do not get it."], level=0, max_level=2, relapses=[12])
case(10, "repair rejected", C2 + ["A 2 r3@B | I am sorry, let us reset.", "B 3 h@A | Too late for sorry."], level=1, max_level=1, outcomes=["rejected"], end_note=True)
case(11, "sarcastic sorry is not a repair", C2 + ["A 2 h r3@B | Sorry, but you are useless."], level=0, max_level=0, tried=0)
case(12, "answer on the third message", C2 + ["A 2 r3@B | I am sorry.", "A 2 | Anyway.", "A 2 | Please read it.", "B 2 | Fine."], level=1, outcomes=["accepted"])
case(13, "answer on the fourth message", C2 + ["A 2 r3@B | I am sorry.", "A 2 | Anyway.", "A 2 | Please read it.", "A 2 | Hello?", "B 2 | Fine."], level=1, outcomes=["waiting"])
case(14, "next step before listening", C2 + ["A 2 r4@B | Can we list what is missing?", "B 2 | Sure."], level=1, outcomes=["accepted"], sbl=True)
case(15, "listening then next step", C2 + ["A 2 r1@B | So you mean the deadline?", "B 2 | Yes.", "A 2 r4@B | Can we list what is missing?", "B 2 | Sure."], level=1, outcomes=["accepted", "accepted"], sbl=False, rungs=[1, 4])
case(16, "empathy accepted", C2 + ["A 2 r2@B | That sounds frustrating.", "B 2 | It is."], level=1, outcomes=["accepted"], rungs=[2])
case(17, "third person calms, D3 after the hold", C2 + ["C 2 r2 | This sounds stressful for both of you.", "A 2 | Yeah.", "B 2 | True.", "A 1 | Let us move on."] + quiet(10, 1), level=4, max_level=4, resolved=True, kinds=["third"])
case(18, "third person rejected", C2 + ["C 2 r2 | This sounds stressful for both of you.", "A 2 h@C | Stay out of this.", "B 2 | Right."], level=1, outcomes=["rejected"], end_note=True)
case(19, "third person calms, no hold yet", C2 + ["C 2 r2 | This sounds stressful for both of you.", "A 2 | Yeah.", "B 2 | True.", "A 1 | Let us move on.", "B 1 | Yes."], level=2, max_level=2)
case(20, "fall by cool-down alone", C2 + ["B 2 | Ok.", "A 2 | Ok.", "B 1 | Ok."], level=0, max_level=0, falls=["cooldown_only"], fall_wb=True)
case(21, "fall with an attempt nobody answered", C2 + ["A 2 r3@B | I am sorry.", "A 2 | Hello?", "A 1 | Fine, later."], level=1, max_level=1, outcomes=["waiting"], falls=["unaccepted"])
case(22, "High Risk held, no calming", C2 + ["A 4 h@B | (a held message)"], level=0, max_level=0, hr_last=5, end_note=True)
case(23, "peak S4 eases to S3, ends high", ["A 1 h@B | You are slow.", "B 2 h@A | You are worse.", "A 3 h@B | Useless.", "B 4 h@A | Useless yourself.", "A 4 r3@B | I am sorry.", "B 4 | Okay.", "A 3 | Thanks.", "B 3 | Yes."], level=2, max_level=2, end_note=True)
case(24, "S3 down to S1 and held", ["A 1 h@B | You are slow.", "B 2 h@A | You are worse.", "A 3 h@B | Useless.", "B 3 h@A | Useless yourself.", "A 3 r3@B | I am sorry.", "B 3 | Okay.", "A 1 | Thanks."] + quiet(10, 1), level=4, max_level=4, end_note=False)
case(25, "S3 down to S2 only", ["A 1 h@B | You are slow.", "B 2 h@A | You are worse.", "A 3 h@B | Useless.", "B 3 h@A | Useless yourself.", "A 3 r3@B | I am sorry.", "B 3 | Okay.", "A 2 | Thanks."] + quiet(12, 2), level=2, max_level=2, end_note=True)
case(26, "first attempt rejected, second accepted", C2 + ["A 2 r3@B | Sorry.", "B 2 h@A | Not good enough.", "A 2 r3@B | I mean it, I am sorry.", "B 2 | Okay.", "A 1 | Thanks."] + quiet(10, 1), level=4, max_level=4, outcomes=["rejected", "accepted"], first_try=False, counts=[2, 1, 1, 0])
case(27, "relapse, then a second repair holds", C2 + ["A 2 r3@B | I am sorry.", "B 2 | Okay.", "A 1 | Thanks.", "B 2 h@A | No, you still blame me.", "A 2 r3@B | I hear you, sorry.", "B 2 | Fine.", "A 1 | Thanks."] + quiet(10, 1), level=4, max_level=4, relapses=[8], falls=["repair", "repair"])
case(28, "agreement from the other side", C2 + ["A 2 r3@B | I am sorry.", "B 2 r5 | Agreed, I will do it.", "A 1 | Good."] + quiet(10, 1), level=4, max_level=4, resolved=True, rungs=[3, 5])
case(29, "calm disagreement is no conflict", ["A 0 | I think we should wait.", "B 0 | I would go now, but I see your point.", "A 0 | Fair.", "B 0 | Let us decide tomorrow."], level=0, max_level=0, tried=0)
case(30, "speed and depth", C2 + ["A 2 r3@B | I am sorry.", "B 2 | Okay.", "A 2 | Next point.", "B 2 | Yes.", "A 1 | Done."], level=2, speed=4, depth=1)
case(31, "a third writer who attacked repairs as a party", ["A 1 h@B | You are slow.", "B 2 h@A | You are worse.", "C 2 h@B | I agree with A.", "A 2 h@B | Exactly.", "C 2 r3@B | Sorry, I piled on.", "B 2 | Thanks."], level=1, outcomes=["accepted"], kinds=["party"])
case(32, "answer must come from the person addressed", C2 + ["A 2 r3@B | I am sorry.", "C 2 | Hmm.", "A 2 | Hello?", "B 2 h@A | Not interested."], level=1, outcomes=["rejected"])
case(33, "single message", ["A 0 | Hello."], level=0, max_level=0, tried=0)
case(34, "an apology before any conflict", ["A 0 r3@B | Sorry about earlier.", "B 0 | No problem."] + ["A 1 h@B | You did it again.", "B 2 h@A | Not true.", "A 2 h@B | It is.", "B 2 h@A | Stop."], level=0, max_level=0, tried=0)
case(35, "nine quiet messages are one short", EASE + quiet(9, 1), level=2, max_level=2)
case(36, "a new writer relapses the chat", EASE + quiet(10, 1) + ["C 2 h@A | Typical."], level=0, max_level=4, relapses=[18])
case(37, "resolved, then the conflict returns", C2 + ["A 2 r3@B | I am sorry, let us reset.", "B 2 r3 | Thanks, I accept that.", "A 1 | Good."] + quiet(10, 1) + ["B 2 h@A | Again?"], level=0, max_level=4, resolved=True, relapses=[18])
case(38, "ends calm at S0", EASE + ["B 0 | Fine.", "A 0 | Yes."], level=2, max_level=2, end_note=False, depth=2)
case(39, "empathy, then a pause, agreed", C2 + ["A 2 r2@B | That sounds hard.", "B 2 | Yes.", "A 2 r4@B | Shall we pause until tomorrow?", "B 2 r5 | Good idea."], level=1, outcomes=["accepted", "accepted"], sbl=False, rungs=[2, 4, 5])
case(40, "silence after an attempt", C2 + ["A 2 r3@B | I am sorry.", "A 2 | Hello?", "A 2 | Are you there?"], level=1, outcomes=["waiting"], end_note=True)
assert len(CASES) == 40


def check(c):
    from ptb_app.felixa_fem import dem
    r = dem.read(c["messages"], hr_last=c["hr_last"]); e = c["expect"]
    if "level" in e: assert r["level"] == e["level"]
    if "max_level" in e: assert r["max_level"] == e["max_level"]
    if "tried" in e: assert r["counts"]["tried"] == e["tried"]
    if "outcomes" in e: assert [a["outcome"] for a in r["attempts"]] == e["outcomes"]
    if "kinds" in e: assert [a["kind"] for a in r["attempts"]] == e["kinds"]
    if "falls" in e: assert [f["kind"] for f in r["falls"]] == e["falls"]
    if "relapses" in e: assert r["relapses"] == e["relapses"]
    if "end_note" in e: assert bool(r["end_note"]) == e["end_note"]
    if "sbl" in e: assert r["solution_before_listening"] == e["sbl"]
    if "fall_wb" in e: assert r["fall_without_behaviour"] == e["fall_wb"]
    if "resolved" in e: assert (r["resolved_at"] is not None) == e["resolved"]
    if "first_try" in e: assert r["first_try_accepted"] == e["first_try"]
    if "rungs" in e: assert r["rungs_reached"] == e["rungs"]
    if "speed" in e: assert r["speed"] == e["speed"]
    if "depth" in e: assert r["depth"] == e["depth"]
    if "counts" in e: assert [r["counts"][k] for k in ("tried", "accepted", "rejected", "waiting")] == e["counts"]
    if c["hr_last"] is not None: assert r["hr_last_held"] == c["hr_last"]


