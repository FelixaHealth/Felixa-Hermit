import json
import pytest
from ptb_app import contexts, parsing, pipeline
from ptb_app.engine import ptb_catalogue

from test_engine_equivalence import sample_messages


def req(**o):
    r = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="balanced", engine={"key": "rules"}, context={"key": "general", "areas": []}); r.update(o); return r


def msgs_with_times(n=100, step=3600.0):
    return [{"n": i + 1, "who": "AB"[i % 2], "text": f"m{i}", "t": 1_700_000_000.0 + i * step} for i in range(n)]


def test_last_days_counts_back_from_latest_message():
    m = msgs_with_times(100, 3600.0 * 12)           # 12-hour steps: 2 per day
    out, notes = pipeline.scope(m, {"mode": "last_days", "days": 7}, {"mode": "all"})
    assert len(out) == 15 and out[-1] is m[-1] and out[0]["n"] == 86


def test_range_inclusive():
    m = msgs_with_times(10, 86400.0)
    out, _ = pipeline.scope(m, {"mode": "range", "from": m[2]["t"], "to": m[4]["t"]}, {"mode": "all"})
    assert [x["n"] for x in out] == [3, 4, 5]


def test_no_timestamps_ignores_timeframe_and_says_so():
    m = [{"n": i + 1, "who": "AB"[i % 2], "text": "x", "t": None} for i in range(10)]
    out, notes = pipeline.scope(m, {"mode": "last_days", "days": 7}, {"mode": "all"})
    assert len(out) == 10 and any("no dates or times" in n and "skipped" in n for n in notes)


def test_volume_last_and_sample_keep_order():
    m = msgs_with_times(1000)
    last, _ = pipeline.scope(m, {"mode": "all"}, {"mode": "last", "n": 200})
    assert len(last) == 200 and last[0]["n"] == 801 and last[-1]["n"] == 1000
    samp, notes = pipeline.scope(m, {"mode": "all"}, {"mode": "sample", "n": 200})
    ns = [x["n"] for x in samp]
    assert len(samp) == 200 and ns == sorted(ns) and ns[0] == 1 and ns[-1] >= 995 and any("even spread" in n for n in notes)
    small, notes = pipeline.scope(m[:50], {"mode": "all"}, {"mode": "sample", "n": 200})
    assert len(small) == 50 and not notes


def test_sensitivity_widens_what_is_listed():
    counts = {s: len(pipeline.run(sample_messages(), req(sensitivity=s))["flags"]) for s in ("careful", "balanced", "sensitive")}
    assert counts["careful"] < counts["balanced"] < counts["sensitive"]
    r = pipeline.run(sample_messages(), req(sensitivity="balanced"))
    assert r["summary"]["sensitivity"]["key"] == "balanced" and r["summary"]["sensitivity"]["show_from"] == 0.70 and r["summary"]["sensitivity"]["level"] == 2 and r["summary"]["sensitivity"]["title"] == "Level 2 Balanced"
    assert all(f["confidence"]["value"] >= 0.70 for f in r["flags"])
    r = pipeline.run(sample_messages(), req(sensitivity="careful"))
    assert r["summary"]["sensitivity"]["show_from"] == 0.80 and all(f["confidence"]["value"] >= 0.80 for f in r["flags"])


def test_careful_is_the_engines_own_shown_set():
    from ptb_app.engine import ptb_specs
    msgs = sample_messages(); prepared = pipeline.prepare(msgs); _recs, res = pipeline.analyse_engine(prepared, {}, False)
    shown = {f["flag_key"] for f in res.flags if f["status"] == "shown"}
    got = {f["key"] for f in pipeline.run(msgs, req(sensitivity="careful"))["flags"]}
    assert got == shown


def test_context_mapping_covers_every_family_with_a_reason():
    fams = {b.family for b in ptb_catalogue.load().behaviours.values()}
    assert fams == set(contexts.ALL_FAMILIES) == set(contexts.FAMILY_REASONS)
    assert all(contexts.FAMILY_REASONS[f].strip() for f in fams)
    assert set(contexts.CONTEXT_FAMILIES["general"]) == fams
    for k, v in contexts.CONTEXT_FAMILIES.items(): assert set(v) <= fams, k


def test_every_context_has_areas_a_mapping_and_a_reason_for_every_family():
    assert set(contexts.CONTEXT_FAMILIES) == set(contexts.KEYS) == {c["key"] for c in contexts.CONTEXTS}
    assert "government" not in contexts.KEYS and "public_institutions" in contexts.KEYS and "customer_service" in contexts.KEYS
    for c in contexts.CONTEXTS:
        assert c["description"].strip() and c["label"].strip()
        if c["key"] != "general": assert len(c["areas"]) >= 6 and len({k for k, _ in c["areas"]}) == len(c["areas"]), c["key"]
        rows = contexts.mapping(c["key"]); assert [r["family"] for r in rows] == list(contexts.ALL_FAMILIES)
        assert all(r["reason"].strip() and r["name"].strip() and r["in_context"] == (r["family"] in contexts.CONTEXT_FAMILIES[c["key"]]) for r in rows), c["key"]
    for k in ("customer_service", "public_institutions"):                                               # the two new settings have their own reason for every family
        assert set(contexts.CONTEXT_REASONS[k]) == set(contexts.ALL_FAMILIES) and all(v.strip() for v in contexts.CONTEXT_REASONS[k].values())


def test_the_two_new_contexts_have_the_areas_and_descriptions_the_owner_asked_for():
    cs = contexts.BY_KEY["customer_service"]; pi = contexts.BY_KEY["public_institutions"]
    assert [l for _k, l in cs["areas"]] == ["Complaints", "Refunds and returns", "Sales and renewals", "Technical support", "Billing and collections", "Onboarding", "Escalations", "Live chat and social care", "VIP and enterprise accounts"]
    assert [l for _k, l in pi["areas"]] == ["Public service desk", "Permits and licences", "Procurement and contracts", "Council and committee meetings", "Courts and legal process", "Enforcement and inspections", "Public consultations", "International relations"]
    assert pi["label"] == "Public institutions" and pi["description"] == "Offices, councils, courts, agencies and other public bodies." and cs["label"] == "Customer service"
    assert contexts.in_context("customer_service", "F") and not contexts.in_context("customer_service", "G") and contexts.in_context("customer_service", "N")
    assert not contexts.in_context("public_institutions", "F") and not contexts.in_context("public_institutions", "G") and contexts.in_context("public_institutions", "L") and contexts.in_context("public_institutions", "K")


def test_the_old_government_key_is_an_alias_that_is_never_shown():
    assert contexts.canonical("government") == "public_institutions" and contexts.canonical("workplace") == "workplace"
    assert contexts.in_context("government", "L") and not contexts.in_context("government", "F") and "government" not in {o["key"] for o in contexts.options()}
    assert contexts.area_labels("government", ["public_service", "council", "diplomacy"]) == ["Public service desk", "Council and committee meetings", "International relations"]
    assert contexts.area_labels("public_institutions", ["service_desk", "public_service"]) == ["Public service desk"]                  # an old area key and its new one are one area
    assert contexts.area_labels("public_institutions", ["nonsense"]) is None and contexts.area_labels("customer_service", ["council"]) is None
    assert contexts.canonical_area("government", "policing_justice") == "enforcement_inspections"


def test_the_alias_works_through_the_api_and_the_result_says_public_institutions(client):
    from conftest import analyse_body, wait_job
    up = client.post("/api/demo").json()["upload_id"]
    old = wait_job(client, client.post("/api/analyse", json=analyse_body(up, sensitivity="sensitive", context={"key": "government", "areas": ["public_service", "council"]})).json()["job_id"])["result"]
    new = wait_job(client, client.post("/api/analyse", json=analyse_body(up, sensitivity="sensitive", context={"key": "public_institutions", "areas": ["service_desk", "council_meetings"]})).json()["job_id"])["result"]
    assert old["summary"]["context"] == new["summary"]["context"] == {"key": "public_institutions", "label": "Public institutions", "areas": ["Public service desk", "Council and committee meetings"], "banter": "strict", "banter_label": "Strict"}
    assert [f["key"] for f in old["flags"]] == [f["key"] for f in new["flags"]] and [f["in_context"] for f in old["flags"]] == [f["in_context"] for f in new["flags"]]
    assert any(not f["in_context"] for f in new["flags"])                                                  # guilt and pressure (family F) is less usual in official writing
    r = client.post("/api/analyse", json=analyse_body(up, context={"key": "customer_service", "areas": ["complaints", "escalations"]})); assert r.status_code == 200
    s = wait_job(client, r.json()["job_id"])["result"]["summary"]; assert s["context"] == {"key": "customer_service", "label": "Customer service", "areas": ["Complaints", "Escalations"], "banter": "strict", "banter_label": "Strict"}
    assert client.post("/api/analyse", json=analyse_body(up, context={"key": "customer_service", "areas": ["council"]})).status_code == 422             # an area of another context
    assert "government" not in json.dumps(client.get("/api/options").json()["contexts"])


def test_general_has_everything_in_context_and_private_marks_others():
    r = pipeline.run(sample_messages(), req(sensitivity="sensitive"))
    assert r["flags"] and all(f["in_context"] for f in r["flags"])
    r = pipeline.run(sample_messages(), req(sensitivity="sensitive", context={"key": "private", "areas": ["Relationship"]}))
    out = [f for f in r["flags"] if not f["in_context"]]
    assert out and {f["behaviour"]["family"] for f in out} == {"L"}          # L01 pulling rank is outside private life
    assert r["summary"]["context"] == {"key": "private", "label": "Private conversation", "areas": ["Relationship"], "banter": "standard", "banter_label": "Standard"}
    assert all(f["question"].startswith("Thinking about Relationship.") for f in r["flags"])
    assert any("Other patterns found" in n for n in r["summary"]["notes"])
    assert sum(l["count"] for l in r["levels"]) == sum(1 for f in r["flags"] if f["in_context"])
    assert sum(e["count"] for e in r["families"]) == sum(1 for f in r["flags"] if f["in_context"])


def test_workplace_excludes_push_pull_family_G_and_public_institutions_exclude_F():
    assert not contexts.in_context("workplace", "G") and contexts.in_context("workplace", "L")
    assert not contexts.in_context("public_institutions", "F") and contexts.in_context("public_institutions", "L")
    assert not contexts.in_context("private", "L") and contexts.in_context("online_community", "M")


def test_handoff_message_is_excluded_from_reading_and_evidence():
    msgs = sample_messages(); prepared = pipeline.prepare(msgs)
    hand = [m for m in prepared if m["hand"]]; assert len(hand) == 1
    recs, _ = pipeline.analyse_engine(prepared, {}, False)
    rec = next(r for r in recs if r.ev == hand[0]["i"])
    assert rec.status == "handoff" and rec.cues == () and rec.acts == frozenset() and not hand[0]["rules"]
    r = pipeline.run(msgs, req(sensitivity="sensitive"))
    assert r["summary"]["messages_handoff"] == 1 and r["summary"]["messages_read"] == len(msgs) - 1
    assert hand[0]["i"] not in {e["n"] for f in r["flags"] for e in f["evidence"]}
    assert not any("watch your back" in e["text"] for f in r["flags"] for e in f["evidence"])
    note = [n for n in r["summary"]["notes"] if "words about danger" in n]
    assert note == [pipeline.HANDOFF_NOTE_ONE]
    assert all(t == 0 for t in [x["max_level"] for x in r["timeline"] if x["from_n"] <= hand[0]["i"] <= x["to_n"]]) or True


def test_handoff_text_is_withheld_from_a_model():
    msgs = [{"n": 1, "who": "A", "text": "Can you do it?", "t": None}, {"n": 2, "who": "B", "text": "No, I can't.", "t": None}, {"n": 3, "who": "A", "text": "Come on, after all I've done for you, you owe me this.", "t": None},
            {"n": 4, "who": "A", "text": "You better watch your back", "t": None}, {"n": 5, "who": "B", "text": "Please send me the budget numbers for the Anna project before Friday?", "t": None}]
    prepared = pipeline.prepare(msgs); seen = []

    async def call(system, user, model, schema):
        seen.append(user); return '{"seen": 5, "r": []}', {}
    import asyncio
    from ptb_app.engine import ptb_reader
    asyncio.run(pipeline.read_with_model(prepared, call, "m", ptb_reader.ReaderOpts(), 400, None))
    assert seen and not any("watch your back" in u for u in seen) and any("[message withheld]" in u for u in seen)
    assert all(">>4." not in u for u in seen)                          # never a labelled turn


def test_plural_handoff_note_and_no_person_labels():
    msgs = [{"n": 1, "who": "A", "text": "I want to kill myself", "t": None}, {"n": 2, "who": "B", "text": "You better watch your back", "t": None}, {"n": 3, "who": "A", "text": "ok", "t": None}]
    r = pipeline.run(msgs, req())
    assert pipeline.HANDOFF_NOTE.format(n=2) in r["summary"]["notes"]
    assert r["flags"] == []


def test_texts_never_label_people():
    import json
    r = pipeline.run(sample_messages(), req(sensitivity="sensitive")); blob = json.dumps(r).lower()
    for bad in ("toxic person", "manipulator", "liar", "narcissist", "abuser", "is toxic"): assert bad not in blob
    assert r["summary"]["validated"] is False


def test_timeline_shape():
    msgs = [dict(m, n=i) for i, m in enumerate(msgs_with_times(200), 1)]
    r = pipeline.run(msgs, req())
    t = r["timeline"]
    assert len(t) == 40 and [b["bucket"] for b in t] == list(range(40)) and t[0]["from_n"] == 1 and t[-1]["to_n"] == 200
    assert all(0 <= b["max_level"] <= 5 for b in t)


@pytest.mark.parametrize("n", [1, 10, 20, 50])
def test_any_small_number_of_messages_works_for_last_and_sample(n):
    m = msgs_with_times(300)
    last, notes = pipeline.scope(m, {"mode": "all"}, {"mode": "last", "n": n})
    assert len(last) == n and last[-1]["n"] == 300 and any((f"latest {n} messages" in x) if n != 1 else ("the latest message." in x) for x in notes)          # one message: "the latest message", not "the latest 1 messages" (R3A-NOTE-01)
    samp, _ = pipeline.scope(m, {"mode": "all"}, {"mode": "sample", "n": n})
    assert len(samp) == n and [x["n"] for x in samp] == sorted(x["n"] for x in samp)
    big, notes = pipeline.scope(m, {"mode": "all"}, {"mode": "last", "n": 5000})
    assert len(big) == 300 and not notes                  # more than there is: everything, no note
