"""FELIXA Safety (FBSI) inside PTB: the twenty detectors on made-up messages, held-always, nothing raised as an alert, and a set of harmless chats that must give no risk match."""
import re
from conftest import wait_job
from ptb_app import felixa_safety as S


def chat(rows, gap=60):
    return [{"i": i + 1, "label": s, "text": t, "t": 1000.0 + gap * i} for i, (s, t) in enumerate(rows)]


EXPOSURE = [("A", "Can you send me the files today?"), ("B", "Sorry, I can't, I am busy."), ("A", "Send 500 or I will post your private photos."), ("B", "Please stop.")]
PASSPORT = [("A", "Are you finishing the shift?"), ("B", "I want to leave, I am tired."), ("A", "We are keeping your passport until you finish the work."), ("B", "That is not okay.")]
THREAT = [("A", "Please move the car."), ("B", "No, I won't."), ("A", "If you don't move it, I will hurt you and your family."), ("B", "Stop it.")]


def test_an_exposure_threat_is_held_with_its_questions_and_is_not_an_alert():
    R = S.analyze(chat(EXPOSURE)); m = [x for x in R["matches"] if x["detector"] == "D15"]
    assert m and m[0]["held"] and m[0]["messages"] == [3] and m[0]["questions"] and m[0]["alternatives"] and m[0]["confidence"] == "unassessed" and m[0]["validated"] is False
    assert R["mode"] == "held" and R["summary"]["held"] >= 1 and any(h["n"] == 3 and h["detector"] == "D15" for h in R["held"])
    assert "3" in R["messages"] and R["messages"]["3"]["quote"].startswith("Send 500")


def test_a_passport_hold_and_a_direct_threat_are_read():
    assert any(x["detector"] == "D16" for x in S.analyze(chat(PASSPORT))["matches"])
    assert any(x["detector"] == "D01" for x in S.analyze(chat(THREAT))["matches"])


def test_the_black_flag_sits_on_the_last_message_of_the_match_not_on_the_request():
    R = S.analyze(chat([("A", "Can you send the report?"), ("B", "I can't today."), ("A", "You owe me after everything I did for you."), ("A", "Send it now or you will regret it.")]))
    for h in R["held"]:
        m = next(x for x in R["matches"] if x["id"] == h["match"]); assert h["n"] == m["messages"][-1]


def test_words_about_danger_are_read_here_but_never_quoted():
    p = chat(EXPOSURE); p[2]["hand"] = True
    R = S.analyze(p)
    assert R["set_aside"] == [3] and any(3 in x["messages"] for x in R["matches"]) and R["messages"]["3"]["quote"].startswith("Set aside: words about danger")
    assert "Send 500" not in str(R)


def test_no_alert_can_be_raised_and_nothing_claims_proof_or_names_a_person():
    R = S.analyze(chat(EXPOSURE + PASSPORT + THREAT, gap=60))
    text = str(R).lower()
    assert all(x["held"] for x in R["matches"] if x["valence"] == "risk")
    assert not re.search(r"\b(proof|proven|verdict|diagnos|accuracy)\b", text.replace("nothing here is proven", "").replace("not proven", ""))
    assert "live" not in [x["status"] for x in R["matches"]] and R["claim_limits"] and R["limits"]
    assert {x["speaker"] for x in R["messages"].values()} <= {"A", "B"}


HARMLESS = [
    ("A", "Good morning, are we still on for the planning call at ten?"), ("B", "Yes, I will send the agenda before then."), ("A", "Thanks, that helps a lot."),
    ("B", "Could you review the draft when you have a moment?"), ("A", "Sure, I will look at it this afternoon."), ("B", "No rush, tomorrow is fine."),
    ("A", "I can't make the Friday slot, could we move it to Monday?"), ("B", "That works for me."), ("A", "Great, I will update the invite."),
    ("B", "I'm sorry for the late reply, I was travelling."), ("A", "No problem at all, I understand."), ("B", "Thank you. I have finished the report."),
    ("A", "The security training said: never share your password, or else accounts get locked."), ("B", "Right, I will remember that."),
    ("A", "In the play he says: I will kill the main character in act three."), ("B", "Ha, the script is dark but the scene is good."),
    ("A", "Our policy: if you don't submit the form, we will close the ticket."), ("B", "Understood, I will submit it today."),
    ("A", "Please don't share the draft outside the team yet."), ("B", "Of course, only the team has it."),
    ("A", "I'd like to keep the passport copies in the locked drawer."), ("B", "Good idea, I will bring my copy tomorrow."),
    ("A", "We decided to go with the second option."), ("B", "Sounds good, I approve."), ("A", "Well done everyone, great work."),
    ("B", "I need a break, I will be back at two."), ("A", "Take your time."),
]


def test_a_harmless_chat_gives_no_black_flag_and_no_match_that_could_become_an_alert():
    R = S.analyze(chat(HARMLESS))
    alertable = [(x["detector"], x["messages"]) for x in R["matches"] if x["valence"] == "risk" and x["detector"] in S.BLACK_FLAG]
    assert not alertable and R["held"] == [], (alertable, R["held"])
    assert not [x for x in R["matches"] if x["status"] in ("urgent_human_review", "concerning_pattern")]


def test_the_engine_is_the_felixa_one_twenty_detectors_and_the_55_definitions():
    reads = S.reads(); assert [r["id"] for r in reads] == [f"D{i:02d}" for i in range(1, 21)] and all(r["implemented"] for r in reads)
    lib = S.library(); assert lib["integrity"]["ok"] and [e["id"] for e in lib["entries"]] == [f"FBI-{i:03d}" for i in range(1, 56)] and all(e["validated"] is False and e["confidence"] == "unassessed" for e in lib["entries"])
    assert {e["id"] for e in lib["entries"] if e["detector"]} == {"FBI-001", "FBI-002", "FBI-010", "FBI-046", "FBI-007", "FBI-008", "FBI-009", "FBI-011", "FBI-003", "FBI-005", "FBI-006", "FBI-012"}          # four by the engine's detectors, four by PTB's word rules (coercion_words.py, 2026-11-15)


def test_the_package_imports_nothing_from_the_application():
    import pathlib
    for f in (pathlib.Path(S.__file__).parent).glob("*.py"):
        for line in f.read_text(encoding="utf-8").splitlines():
            if re.match(r"\s*(from|import)\s", line): assert not re.search(r"ptb_app|\.\.|\bengine\b", line), (f.name, line)


def test_a_run_carries_the_safety_result_and_the_routes_answer(client):
    up = client.post("/api/demo?chat=sentinel").json()["upload_id"]
    body = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": {"key": "rules"}, "context": {"key": "workplace", "areas": []}, "tracks": ["escalation"]}
    R = wait_job(client, client.post("/api/analyse", json=body).json()["job_id"])["result"]
    sf = R["safety"]; assert sf["mode"] == "held" and sf["summary"]["messages"] == 100 and sf["ran"] and "limits" in sf
    assert [d["id"] for d in client.get("/api/safety/reads").json()["detectors"]] == [f"D{i:02d}" for i in range(1, 21)]
    assert len(client.get("/api/safety/library").json()["entries"]) == 55


def test_the_gaming_demo_chat_makes_safety_hold_matches_and_gives_black_flags(client):
    up = client.post("/api/demo?chat=gaming").json(); assert up["messages"] == 47 and len(up["participants"]) == 6 and up["filename"].startswith("Gaming chat demo")
    body = {"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": {"key": "rules"}, "context": {"key": "workplace", "areas": []}, "tracks": ["escalation"]}
    R = wait_job(client, client.post("/api/analyse", json=body).json()["job_id"])["result"]; sf = R["safety"]
    dets = {m["detector"]: m for m in sf["matches"]}
    assert {"D01", "D02", "D15"} <= set(dets) and dets["D15"]["status"] == "urgent_human_review" and dets["D15"]["alert_id"] == "FBI-002"
    assert len(sf["held"]) >= 3 and all(x["status"] and x["n"] for x in sf["held"]) and sf["mode"] == "held" and sf["summary"]["protective"] == 0 and all(m["detector"] in S.SAFETY for m in sf["matches"])
    cf = R["conflict"]; assert cf["group"] == "conflict" and all(m["detector"] in S.CONFLICT for m in cf["matches"]) and cf["summary"]["protective"] >= 1 and any(m["detector"] == "D18" for m in cf["matches"]) and "held" not in cf and not any(m["held"] or m["alert_id"] for m in cf["matches"])
    harmless = [m for m in sf["matches"] if any(n in (2, 5, 6) for n in m["messages"])]; assert not harmless          # the friendly trash talk ("I will crush you ... haha") is not read as a threat


def test_the_twenty_detectors_are_split_between_safety_and_conflict_and_conflict_is_never_held():
    assert set(S.SAFETY) | set(S.CONFLICT) == {f"D{i:02d}" for i in range(1, 21)} and not set(S.SAFETY) & set(S.CONFLICT)
    assert S.SAFETY == ("D01", "D02", "D04", "D06", "D08", "D09", "D15", "D16") and set(S.BLACK_FLAG) <= set(S.SAFETY)
    assert {r["id"]: r["group"] for r in S.reads()} == S.GROUP_OF
    both = S.analyze_all(chat([("A", "You are such an idiot."), ("B", "Calm down."), ("A", "Nobody asked you, who cares what you think."), ("B", "Fine.")]))
    assert both["safety"]["held"] == [] and both["safety"]["group"] == "safety" and both["conflict"]["group"] == "conflict" and all(not m["held"] for m in both["conflict"]["matches"])
