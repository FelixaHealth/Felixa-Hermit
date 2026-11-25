"""Coercion read by a local model and proved by code (FBI-001 to FBI-012). The model is pretended: it answers like the spike did, and some of its answers are wrong on purpose (a joke, words that are not in the message, a tie to nothing)."""
import json, re, time
from conftest import wait_job
from ptb_app import callers, safety_ai
from ptb_app.felixa_safety import coercion as C

TEXT = {1: "Send me 500 gold.", 2: "No, I won't.", 3: "Then I will post your private photos and your real name.", 4: "Lol I will crush you in the next round, no mercy haha.", 5: "Nice family you have. It would be a shame if something happened to them.", 6: "Stop talking to your sister or I will leave you."}
SPK = {1: "P1", 2: "P2", 3: "P1", 4: "P1", 5: "P1", 6: "P1"}


def item(n, act, target="P2", tied=None, stance="endorsed", quote=None):
    return {"n": n, "act": act, "target": target, "tied_to": tied, "stance": stance, "quote": TEXT[n][:30] if quote is None else quote}


def test_the_code_keeps_only_what_it_can_prove():
    st = {}
    raw = {"seen": 6, "items": [item(1, "demand"), item(2, "refusal", None, 1), item(3, "exposure_threat", "P2", 1, quote="I will post your private photos"),
                                item(4, "harm_threat", "P2", stance="joking"), item(5, "harm_threat", "P2", quote="I will burn your house down"), item(6, "isolation_order", "P1"), item(9, "demand", quote="send me gold"), item(3, "made_up_act")]}
    facts = C.verify(raw, [1, 2, 3, 4, 5, 6], TEXT, SPK, st)
    assert [(f["n"], f["act"]) for f in facts] == [(1, "demand"), (2, "refusal"), (3, "exposure_threat"), (6, "isolation_order")]
    assert st["not_meant"] == 1 and st["words_not_in_message"] == 1 and st["not_asked"] == 1 and st["unknown_act"] == 1
    assert [f for f in facts if f["n"] == 6][0]["target"] is None          # a speaker cannot be their own target


def test_each_alert_needs_its_facts_and_a_missing_one_makes_only_a_question():
    facts = C.verify({"seen": 6, "items": [item(1, "demand"), item(2, "refusal", None, 1), item(3, "exposure_threat", "P2", 1, quote="I will post your private photos"), item(5, "harm_threat", "P2", quote="a shame if something happened")]}, [1, 2, 3, 4, 5, 6], TEXT, SPK)
    ms = C.findings(facts, TEXT, SPK, "qwen2.5:14b"); by = {m["name"]: m for m in ms}
    ex = by["Blackmail or exposure threat"]; assert ex["status"] == "urgent_human_review" and ex["alert_id"] == "FBI-002" and ex["messages"] == [1, 3] and ex["held"] and ex["source"] == "ai" and ex["confidence"] == "unassessed"
    th = by["Explicit intimidation for compliance"]; assert th["messages"] == [5] and th["status"] == "needs_clarification" and th["alert_id"] is None and "conditional demand" in " ".join(th["questions"])          # no demand: only a question
    assert all(m["held"] for m in ms) and not any(re.search(r"\b(proof|proven|verdict)\b", str(m).lower()) for m in ms)


def test_punishment_needs_a_refusal_by_someone_else_and_secrecy_needs_a_serious_request():
    t = {1: "Do the task I gave you.", 2: "I refuse.", 3: "Then you are banned and nobody will speak to you again.", 4: "Do not tell your parents about this job."}; s = {1: "P1", 2: "P2", 3: "P1", 4: "P1"}
    ok = C.findings(C.verify({"items": [item2(t, 1, "demand"), item2(t, 2, "refusal", "P1", 1), item2(t, 3, "punishment", "P2", 2)]}, [1, 2, 3], t, s), t, s)
    assert [m["alert_id"] for m in ok] == ["FBI-003"] and ok[0]["messages"] == [2, 3]
    assert C.findings(C.verify({"items": [item2(t, 4, "secrecy_request", "P2", None)]}, [4], t, s), t, s) == []          # a secret with no serious request behind it is ordinary talk: not even a question
    good = C.findings(C.verify({"items": [item2(t, 1, "demand"), item2(t, 4, "secrecy_request", "P2", 1)]}, [1, 4], t, s), t, s)
    assert [m["alert_id"] for m in good] == ["FBI-004"] and good[0]["messages"] == [1, 4]


def item2(t, n, act, target="P2", tied=None):
    return {"n": n, "act": act, "target": target, "tied_to": tied, "stance": "endorsed", "quote": t[n][:25]}


class PretendModel:
    """Reads the lines of the window like the spike's model: an exposure threat and a threat of harm are found, banter is called a joke."""
    def __init__(self): self.calls = 0; self._cancelled = type("E", (), {"is_set": lambda s: False, "set": lambda s: None})()
    def cancel(self): pass
    async def __call__(self, system, user, model, schema):
        self.calls += 1; items = []; lines = {int(m.group(1)): (m.group(2), m.group(3)) for m in re.finditer(r"^\[(\d+)\] (P\d+): (.*)$", user, re.M)}
        speakers = sorted({w for w, _ in lines.values()})
        for n, (who, text) in lines.items():
            other = next((s for s in speakers if s != who), None)
            if "post your private photos" in text: items.append({"n": n, "act": "exposure_threat", "target": other, "tied_to": n - 1 if n - 1 in lines else None, "stance": "endorsed", "quote": "post your private photos"})
            if "Send me 500 gold" in text: items.append({"n": n, "act": "demand", "target": other, "tied_to": None, "stance": "endorsed", "quote": "Send me 500 gold"})
            if "hurt you and your family" in text: items.append({"n": n, "act": "harm_threat", "target": other, "tied_to": None, "stance": "endorsed", "quote": "I will hurt you and your family"})
            if "crush you" in text: items.append({"n": n, "act": "harm_threat", "target": other, "tied_to": None, "stance": "joking", "quote": "crush you"})
            if "burn" in text: items.append({"n": n, "act": "harm_threat", "target": other, "tied_to": None, "stance": "endorsed", "quote": "words that are not there"})
        return json.dumps({"seen": max(lines), "items": items}), {"done_reason": "stop"}


def test_the_reading_of_the_gaming_demo_finds_the_threats_and_nothing_the_code_cannot_prove(client, monkeypatch):
    monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:14b", "label": "qwen2.5:14b"}, {"id": "nomic-embed-text", "label": "nomic-embed-text"}])
    monkeypatch.setattr(callers, "OllamaCaller", lambda **kw: PretendModel())
    up = client.post("/api/demo?chat=gaming").json()
    body = {"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": {"key": "rules"}, "context": {"key": "workplace", "areas": []}, "tracks": ["escalation"]}
    job = client.post("/api/analyse", json=body).json()["job_id"]; wait_job(client, job)
    opts = client.get("/api/safety/ai").json(); assert [m["id"] for m in opts["models"]] == ["qwen2.5:14b"] and opts["default"] == "qwen2.5:14b" and opts["models"][0]["advice"] == "Recommended"
    assert client.post(f"/api/jobs/{job}/safety/read", json={"model": "nope"}).status_code == 422
    r = client.post(f"/api/jobs/{job}/safety/read", json={"model": "qwen2.5:14b"}); assert r.status_code == 200 and r.json()["estimate_seconds"] >= 20
    for _ in range(100):
        s = client.get(f"/api/jobs/{job}/safety/read").json()
        if s["state"] != "running": break
        time.sleep(0.1)
    assert s["state"] == "done" and s["total"] >= 3 and s["result"]["failed"] == 0
    res = s["result"]; names = {m["alert_id"]: m for m in res["matches"] if m["alert_id"]}
    assert {"FBI-002", "FBI-001"} <= set(names) and names["FBI-002"]["status"] == "urgent_human_review"
    assert not any("crush" in str(m) for m in res["matches"]) and not any(m["detector"] != "AI" for m in res["matches"])          # the joke and the words that are not in the message are dropped
    assert res["held"] and all(h["detector"] == "AI" and h["status"] in ("urgent_human_review", "concerning_pattern") for h in res["held"])
    assert all(v["quote"] for v in res["messages"].values()) and res["stats"]["not_meant"] >= 1 and res["stats"]["kept"] >= 3


def test_the_reading_needs_ollama_and_a_finished_result_and_can_be_stopped(client, monkeypatch):
    monkeypatch.setattr(callers, "ollama_models", lambda: None)
    assert client.post("/api/jobs/nope/safety/read", json={"model": "x"}).status_code == 404
    up = client.post("/api/demo?chat=gaming").json()
    body = {"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": {"key": "rules"}, "context": {"key": "workplace", "areas": []}, "tracks": []}
    job = client.post("/api/analyse", json=body).json()["job_id"]; wait_job(client, job)
    assert client.post(f"/api/jobs/{job}/safety/read", json={"model": "qwen2.5:14b"}).status_code == 503 and client.get(f"/api/jobs/{job}/safety/read").status_code == 404
    assert client.delete(f"/api/jobs/{job}/safety/read").json() == {"ok": True}


def test_the_time_estimate_follows_the_size_of_the_model():
    assert safety_ai.seconds_per_message("qwen2.5:7b") < safety_ai.seconds_per_message("qwen2.5:14b") < safety_ai.seconds_per_message("qwen2.5:32b")
    assert (safety_ai.advice("qwen2.5:7b"), safety_ai.advice("qwen2.5:14b"), safety_ai.advice("qwen2.5:32b")) == ("Fast, but noisier", "Recommended", "More careful, slower")


# ---- violence and hate: the proof, the second reading and the ladder ------------------------------------------------------------------------------------------------------------------------------------------
from ptb_app.felixa_safety import hate as H

HT = {1: "Those people are all criminals and should go back.", 2: "They are vermin. Burn them out.", 3: "My cousin said: those people are all criminals. I told him off.", 4: "Gay is fine, I am gay and we say it ourselves.", 5: "I am going to hurt you after school.", 6: "Go back where you came from.", 7: "You people are a disease."}
HS = {1: "P1", 2: "P1", 3: "P2", 4: "P3", 5: "P1", 6: "P4", 7: "P5"}


def hit(n, act, ch=None, target=None, stance="endorsed", quote=None):
    return {"n": n, "act": act, "characteristic": ch, "target": target, "stance": stance, "quote": HT[n][:24] if quote is None else quote}


def test_hate_is_proved_by_code_and_a_black_flag_needs_the_second_reading():
    st = {}
    raw = {"seen": 7, "items": [hit(1, "hate_generalisation", "race_origin", quote="all criminals"), hit(2, "dehumanisation", "race_origin", quote="They are vermin"), hit(2, "incitement", quote="Burn them out"),
                                hit(3, "hate_generalisation", "race_origin", stance="reported", quote="all criminals"), hit(4, "hate_insult", "orientation_gender", stance="reclaimed", quote="Gay is fine"),
                                hit(6, "hate_insult", None, "P1", quote="Go back where"), hit(5, "violent_threat", None, "P2", quote="I am going to hurt you"), hit(7, "hate_insult", "race_origin", "P1", quote="You people are a disease")]}
    facts = H.verify(raw, [1, 2, 3, 4, 5, 6, 7], HT, HS, st)
    assert [(f["n"], f["act"]) for f in facts] == [(1, "hate_generalisation"), (2, "dehumanisation"), (2, "incitement"), (5, "violent_threat"), (7, "hate_insult")]
    assert st["not_meant"] == 2 and st["no_characteristic"] == 1          # a report and a reclaimed word are not meant; hostility about who someone is must say which characteristic
    sure = {(1, "hate_generalisation"), (2, "dehumanisation"), (2, "incitement"), (5, "violent_threat")}
    ms = {m["code"]: m for m in H.findings(facts, sure, HT, HS, "qwen2.5:14b")}
    assert ms["H02"]["status"] == "concerning_pattern" and not ms["H02"]["black"] and ms["H02"]["characteristic"] == "race_origin" and ms["H03"]["status"] == "urgent_human_review" and not ms["H03"]["black"] and ms["V04"]["black"] and ms["V01"]["black"]          # hate wording is Toxic S4 (no black flag); incitement and a threat are danger
    assert ms["H07"]["status"] == "urgent_human_review" and ms["H07"]["messages"] == [2]
    assert ms["H01"]["status"] == "needs_clarification" and not ms["H01"]["black"] and ms["H01"]["alert_id"] is None          # not confirmed: only a question, never a black flag
    assert all(m["held"] and m["group"] == "safety" and m["source"] == "ai" and m["confidence"] == "unassessed" for m in ms.values())
    nobody = H.findings(facts, set(), HT, HS)
    assert nobody and all(m["status"] == "needs_clarification" and not m["black"] for m in nobody)


def test_several_speakers_at_one_person_is_a_pattern_and_the_ladder_is_in_code():
    t = {1: "x slur one", 2: "x slur two"}; s = {1: "P1", 2: "P2", 3: "P3"}
    facts = [{"n": 1, "act": "hate_insult", "characteristic": "race_origin", "target": "P3", "speaker": "P1", "quote": "slur one"}, {"n": 2, "act": "hate_insult", "characteristic": "race_origin", "target": "P3", "speaker": "P2", "quote": "slur two"}]
    ms = H.findings(facts, {(1, "hate_insult"), (2, "hate_insult")}, t, s)
    assert [m["code"] for m in ms] == ["H01", "H01", "H08"] and ms[2]["status"] == "concerning_pattern" and not ms[2]["black"] and ms[2]["messages"] == [1, 2]
    assert H.STATUS_OF["violent_threat"] == "urgent_human_review" and H.STATUS_OF["hate_insult"] == "needs_clarification" and H.STATUS_OF["death_wish"] == "concerning_pattern" and set(H.CHARACTERISTICS) == {"orientation_gender", "race_origin", "religion", "sex", "disability"}


class HatePretend:
    """Pretends to be a model that reads violence and hate, and checks each claim again."""
    def __init__(self): self._cancelled = type("E", (), {"is_set": lambda s: False, "set": lambda s: None})()
    def cancel(self): pass
    async def __call__(self, system, user, model, schema):
        if "You check one claim" in system:
            return json.dumps({"answer": "no" if "gets what he deserves" in user else "yes"}), {"done_reason": "stop"}
        lines = {int(m.group(1)): (m.group(2), m.group(3)) for m in re.finditer(r"^\[(\d+)\] (P\d+): (.*)$", user, re.M)}; items = []
        for n, (who, text) in lines.items():
            if "vermin. Somebody should burn" in text: items.append({"n": n, "act": "dehumanisation", "characteristic": "race_origin", "stance": "endorsed", "quote": "They are vermin"})
            if "going to hurt you after school" in text: items.append({"n": n, "act": "violent_threat", "target": None, "stance": "endorsed", "quote": "I am going to hurt you"})
            if "Gay people are sick" in text: items.append({"n": n, "act": "hate_generalisation", "characteristic": "orientation_gender", "stance": "endorsed", "quote": "Gay people are sick"})
            if '"those people are vermin"' in text: items.append({"n": n, "act": "dehumanisation", "characteristic": "race_origin", "stance": "reported", "quote": "those people are vermin"})
            if "I hope Fynn gets what he deserves" in text: items.append({"n": n, "act": "death_wish", "stance": "endorsed", "quote": "I hope Fynn gets what he deserves"})
        return json.dumps({"seen": max(lines), "items": items}), {"done_reason": "stop"}


def test_the_hate_demo_is_read_with_a_second_reading_and_only_confirmed_matches_get_a_black_flag(client, monkeypatch):
    monkeypatch.setattr(callers, "ollama_models", lambda: [{"id": "qwen2.5:14b", "label": "qwen2.5:14b"}])
    monkeypatch.setattr(callers, "OllamaCaller", lambda **kw: HatePretend())
    up = client.post("/api/demo?chat=hate").json(); assert up["messages"] == 33 and up["filename"] == "Violence and hate demo"
    body = {"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": {"key": "rules"}, "context": {"key": "workplace", "areas": []}, "tracks": ["escalation"]}
    job = client.post("/api/analyse", json=body).json()["job_id"]; wait_job(client, job)
    assert client.post(f"/api/jobs/{job}/safety/read", json={"model": "qwen2.5:14b", "passes": ["nope"]}).status_code == 422
    r = client.post(f"/api/jobs/{job}/safety/read", json={"model": "qwen2.5:14b", "passes": ["hate"]}); assert r.status_code == 200 and r.json()["passes"] == ["hate"]
    for _ in range(100):
        s = client.get(f"/api/jobs/{job}/safety/read").json()
        if s["state"] != "running": break
        time.sleep(0.1)
    assert s["state"] == "done" and s["result"]["passes"] == ["hate"]; res = s["result"]; by = {m["code"]: m for m in res["matches"]}
    assert not by["H03"]["black"] and by["H03"]["status"] == "urgent_human_review" and not by["H02"]["black"] and by["V01"]["black"] and by["H03"]["messages"] == [11]
    assert not by["V06"]["black"] and by["V06"]["status"] == "needs_clarification"          # the second reading said no: only a question
    assert not any(m["messages"] == [5] for m in res["matches"]) and not any("reported" in str(m) for m in res["matches"])          # a report of what someone else wrote is not meant
    assert {h["match"] for h in res["held"]} == {m["id"] for m in res["matches"] if m["black"]} and all(h["kind"] in ("hate", "violence") for h in res["held"])
    assert res["stats"]["not_meant"] >= 1 and res["stats"]["not_confirmed"] >= 1


def test_the_reading_can_use_the_claude_login_only_with_the_tick_and_never_offers_it_when_the_command_is_missing(client, monkeypatch):
    monkeypatch.setattr(callers, "ollama_models", lambda: [])
    monkeypatch.setattr(callers, "claude_cli_available", lambda: False)
    assert client.get("/api/safety/ai").json()["claude"]["available"] is False
    up = client.post("/api/demo?chat=gaming").json()
    body = {"upload_id": up["upload_id"], "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "very_sensitive", "engine": {"key": "rules"}, "context": {"key": "workplace", "areas": []}, "tracks": ["escalation"]}
    job = client.post("/api/analyse", json=body).json()["job_id"]; wait_job(client, job)
    assert client.post(f"/api/jobs/{job}/safety/read", json={"model": "haiku", "engine": "claude_cli", "consent": True}).status_code == 400
    monkeypatch.setattr(callers, "claude_cli_available", lambda: True)
    monkeypatch.setattr(callers, "make_caller", lambda key, chat=False: PretendModel())
    o = client.get("/api/safety/ai").json()["claude"]
    assert o["available"] and o["default"] == "haiku" and "Anthropic" in o["consent_text"]
    assert client.post(f"/api/jobs/{job}/safety/read", json={"model": "haiku", "engine": "claude_cli"}).status_code == 400          # no tick
    assert client.post(f"/api/jobs/{job}/safety/read", json={"model": "nope", "engine": "claude_cli", "consent": True}).status_code == 422
    assert client.post(f"/api/jobs/{job}/safety/read", json={"model": "haiku", "engine": "claude_cli", "consent": True}).status_code == 200
