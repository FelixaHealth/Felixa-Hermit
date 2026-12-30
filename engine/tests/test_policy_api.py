"""Community policies in the analysis (policy_match.py, the `policy` block of a result, the `policies` field of /api/analyse and /api/sources/{id}/analyse). The gaming demo chat has threats, pressure, insults and High Risk; every number is read from the
result itself and checked against the findings the block lists."""
import json
import pytest
from conftest import analyse_body, wait_job

from ptb_app import offence_policy as OP, patterns, policy_match as PM


@pytest.fixture(autouse=True)
def fem_stages(monkeypatch):
    """FEM's stages are the app's default (the test suite pins the Core's): the policy block reads FEM's events and timing marks."""
    monkeypatch.setenv("PTB_ESCALATION_ENGINE", "fem")


def gaming(client):
    r = client.post("/api/demo?chat=gaming"); assert r.status_code == 200, r.text; return r.json()


def run(client, up, policies=None, **over):
    body = analyse_body(up["upload_id"], sensitivity="very_sensitive", tracks=["escalation"], **over)
    if policies is not None: body["policies"] = policies
    r = client.post("/api/analyse", json=body); assert r.status_code == 200, r.text
    j = wait_job(client, r.json()["job_id"]); assert j["state"] == "done", j; return j["result"]


def pol(version, *items): return {"version": version, "items": list(items)}
def item(pid, cats, enabled=True): return {"id": pid, "categories": cats, "enabled": enabled}
def by_id(block): return {p["id"]: p for p in block["policies"]}


# ---- a bad list ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("bad", [
    pol("v 1"), pol(""), pol("v1", item("no threats", ["threats"])), pol("v1", item("a", ["swearing"])), pol("v1", item("a", [])), pol("v1", item("HR-SAFETY", ["threats"])), pol("v1", item("hr-safety", ["threats"])),
    pol("v1", item("a", ["hr_safety"])), pol("v1", item("a", ["threats", "hr_safety"])), pol("v1", item("a", ["threats"]), item("a", ["spam"])),
    {"version": "v1", "items": [{"id": "a", "categories": ["threats"], "enabled": "yes"}]}, {"version": "v1", "items": "nope"}, {"items": []}, {"version": "v1", "items": [], "extra": 1},
])
def test_a_bad_policy_list_is_refused_with_a_422_and_nothing_runs(client, bad):
    up = gaming(client)
    r = client.post("/api/analyse", json={**analyse_body(up["upload_id"]), "policies": bad})
    assert r.status_code == 422, r.text
    assert r.json()["code"] in ("invalid_policies", "invalid_request") and r.json()["message"]


def test_a_refused_list_gives_a_plain_message_for_a_wrong_category(client):
    up = gaming(client)
    r = client.post("/api/analyse", json={**analyse_body(up["upload_id"]), "policies": pol("v1", item("a", ["swearing"]))})
    assert r.status_code == 422 and r.json()["code"] == "invalid_policies" and "swearing" in r.json()["message"]
    r = client.post("/api/analyse", json={**analyse_body(up["upload_id"]), "policies": pol("v1", item("a", ["hr_safety"]))})
    assert r.status_code == 422 and r.json()["code"] == "invalid_policies"


# ---- the default list ---------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_with_no_list_only_the_built_in_policy_applies_and_other_findings_are_unmatched(client):
    res = run(client, gaming(client)); b = res["policy"]
    assert b["version"] == "default" and [p["id"] for p in b["policies"]] == [OP.BUILTIN_ID]
    hr = b["policies"][0]; assert hr["builtin"] and hr["enabled"] and hr["categories"] == ["hr_safety"]
    assert hr["count"] == len(hr["findings"]) and hr["count"] >= 1                                # the gaming chat holds High Risk wording
    assert all(f["category"] == "hr_safety" and f["hr"] for f in hr["findings"])
    assert b["findings"] == b["matched"] + b["unmatched"] and b["matched"] == hr["count"] and b["unmatched"] > 0 and b["confirmed"] == 0


def test_every_finding_is_an_unconfirmed_candidate_with_codes_and_numbers_only(client):
    res = run(client, gaming(client), pol("v1", item("all", ["threats", "harassment", "pressure", "provocation", "retaliation", "spam", "toxic_wording"])))
    allf = {f["id"]: f for p in res["policy"]["policies"] for f in p["findings"]}; assert allf
    texts = json.dumps(res["policy"])
    for f in allf.values():
        assert set(f) - {"pid", "day", "ref"} == {"id", "n", "person", "mark", "marks", "category", "strength", "source", "hr", "confirmed"} and f["confirmed"] is False and f["category"] in OP.CATEGORIES and f["mark"] in f["marks"]
        assert isinstance(f["n"], int) and 1 <= f["n"] <= 100000
    assert "I know, sorry" not in texts and "bank account" not in texts                         # no message text in the block


def test_the_old_result_keys_are_unchanged_and_policy_is_added(client):
    up = gaming(client); a = run(client, up); b = run(client, up, pol("v2", item("x", ["threats"])))
    assert "policy" in a and set(a) == set(b)
    for k in ("summary", "flags", "patterns", "fem", "safety", "levels", "families", "dem"): assert k in a


# ---- a list that switches categories on and off -------------------------------------------------------------------------------------------------------------------------------------

def test_categories_switched_on_match_and_switched_off_do_not(client):
    up = gaming(client)
    base = run(client, up)["policy"]
    on = run(client, up, pol("v2", item("no-threats", ["threats"]), item("no-harass", ["harassment"])))["policy"]
    p = by_id(on)
    assert [x["id"] for x in on["policies"]] == ["no-threats", "no-harass", OP.BUILTIN_ID] and on["version"] == "v2"
    assert all(f["category"] == "threats" for f in p["no-threats"]["findings"]) and all(f["category"] == "harassment" for f in p["no-harass"]["findings"])
    assert p["no-harass"]["count"] > 0                                                           # the chat holds insults
    assert on["matched"] > base["matched"] and on["unmatched"] < base["unmatched"] and on["findings"] == base["findings"]       # the same findings, more of them matched
    off = run(client, up, pol("v3", item("no-threats", ["threats"], False), item("no-harass", ["harassment"], False)))["policy"]
    q = by_id(off)
    assert q["no-threats"]["count"] == q["no-harass"]["count"] == 0 and not q["no-threats"]["enabled"] and off["matched"] == base["matched"] and off["unmatched"] == base["unmatched"]


def test_two_policies_with_one_category_both_list_the_finding(client):
    up = gaming(client)
    b = run(client, up, pol("v1", item("a", ["harassment"]), item("b", ["harassment", "pressure"])))["policy"]; p = by_id(b)
    assert {f["id"] for f in p["a"]["findings"]} <= {f["id"] for f in p["b"]["findings"]} and p["a"]["count"] > 0
    assert b["matched"] == len({f["id"] for q in b["policies"] for f in q["findings"]})        # a finding counts once in `matched` however many policies hold it


def test_the_built_in_policy_cannot_be_switched_off_or_taken_out(client):
    up = gaming(client)
    for pl in (None, pol("v1"), pol("v1", item("a", ["threats"], False))):
        b = run(client, up, pl)["policy"]; hr = by_id(b)[OP.BUILTIN_ID]
        assert hr["enabled"] and hr["builtin"] and hr["count"] >= 1 and b["policies"][-1]["id"] == OP.BUILTIN_ID
    r = client.post("/api/analyse", json={**analyse_body(up["upload_id"]), "policies": pol("v1", {"id": OP.BUILTIN_ID, "categories": ["threats"], "enabled": False})})
    assert r.status_code == 422                                                                  # it cannot be sent, so it cannot be edited


def test_a_describing_mark_is_never_matched_even_with_every_category_on(client):
    up = gaming(client)
    b = run(client, up, pol("v1", item("all", ["threats", "harassment", "pressure", "provocation", "retaliation", "spam", "toxic_wording"])))["policy"]
    marks = {m for p in b["policies"] for f in p["findings"] for m in f["marks"]}
    assert not (marks & (OP.NO_CATEGORY | {"ESC-14", "BND"})) and b["describing"] > 0


# ---- determinism --------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_the_same_chat_and_list_give_the_same_block(client):
    up = gaming(client); pl = pol("v1", item("a", ["threats", "pressure"]), item("b", ["toxic_wording"]))
    assert run(client, up, pl)["policy"] == run(client, up, pl)["policy"]


def test_the_block_is_a_pure_function_of_the_result():
    res = {"safety": {"tem": {"matches": [{"n": 3, "hr": True, "id": "S001", "stage": None, "counted": True}, {"n": 4, "hr": False, "id": "T001", "stage": 3, "counted": True}]}}, "fem": {"behaviour": {"per_message": [{"n": 3, "speaker": "P1"}, {"n": 4, "speaker": "P2"}]}}}
    pl = OP.PolicyList.make("v1", [{"id": "words", "categories": ["toxic_wording"]}])
    a = PM.block(res, pl); assert a == PM.block(json.loads(json.dumps(res)), pl) and res == json.loads(json.dumps(res))
    assert by_id(a)["words"]["findings"][0]["person"] == "P2" and by_id(a)[OP.BUILTIN_ID]["findings"][0]["person"] == "P1" and a["unmatched"] == 0
    assert PM.block({}, pl)["findings"] == 0 and PM.block({"flags": "x", "patterns": [None], "fem": []})["findings"] == 0           # an odd result never raises


# ---- a source -----------------------------------------------------------------------------------------------------------------------------------------------------------------------

WA = "\n".join(f"12/03/2024, 10:{i:02d} - {'Ann Lindqvist' if i % 2 else 'Bo Strand'}: {t}" for i, t in enumerate(
    ["hello everyone", "you never listen", "that is not what I said", "whatever, nobody asked you", "stop twisting my words", "fine, I am done with this"]))


def test_a_source_analysis_takes_a_list_too_and_still_works_with_no_body(client):
    s = client.post("/api/sources/upload", files={"file": ("chat.txt", WA.encode())}).json()
    r = client.post(f"/api/sources/{s['id']}/analyse"); assert r.status_code == 200
    j = wait_job(client, r.json()["job_id"]); assert j["state"] == "done" and j["result"]["policy"]["version"] == "default"
    import ptb_app.main as M
    M._live_last.clear() if hasattr(M, "_live_last") else None
    bad = client.post(f"/api/sources/{s['id']}/analyse", json={"policies": pol("v1", item("a", ["swearing"]))}); assert bad.status_code == 422 and bad.json()["code"] == "invalid_policies"
