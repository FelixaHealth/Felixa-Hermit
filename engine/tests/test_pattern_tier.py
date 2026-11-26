"""The `tier` of a pattern: "toxic" when a message inside the pattern's span is at TEM stage S3 or higher or has a Toxic or High Risk match from the safety layer, else "pre_toxic". A pure function of the engine's own output."""
import pytest
from conftest import analyse_body, wait_job

from ptb_app import pattern_detect as pd, pipeline

REQ = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="very_sensitive", engine={"key": "rules"}, context={"key": "general", "areas": []})
CALM = [("Sam", "Can you join the match now?"), ("Alex", "Not tonight, I need a break."), ("Sam", "Do not be boring."), ("Alex", "I said no. Please stop."), ("Sam", "Whatever, just log in already."),
        ("Sam", "Just log in already."), ("Alex", "I told you twice. Please stop pushing.")]
HOT = [("Sam", "Typical. You always flake."), ("Sam", "Answer me."), ("Alex", "Stop pushing me."), ("Sam", "OK, sorry, that came out hard."), ("Sam", "Say that again and see what happens, you worthless idiot."), ("Alex", "ok")]


def run(rows):
    return pipeline.run([{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows, 1)], REQ, None)


def test_toxic_messages_reads_the_three_sources_and_skips_banter():
    safety = {"toxic": {"matches": [{"messages": [4]}]}, "matches": [{"held": True, "messages": [7, 8]}, {"held": False, "messages": [20]}],
              "tem": {"matches": [{"n": 11, "stage": 3, "hr": False, "counted": True}, {"n": 12, "stage": 2, "hr": False, "counted": True}, {"n": 13, "stage": None, "hr": True, "counted": True},
                                  {"n": 14, "stage": 4, "hr": False, "counted": False}, {"n": 15, "stage": 4, "hr": False, "counted": True}]}}
    assert pd.toxic_messages(safety) == [4, 7, 8, 11, 13, 15]                       # S2 is not enough, a held item is, a mark of the game guard that is not counted is not
    assert pd.toxic_messages(None) == [] and pd.toxic_messages({}) == [] and pd.toxic_messages({"tem": None, "toxic": None, "matches": None}) == []


def test_tier_is_toxic_only_when_a_toxic_message_sits_inside_the_span():
    ns = [4, 9]
    assert pd.tier_of({"from_n": 3, "to_n": 5}, ns) == "toxic" and pd.tier_of({"from_n": 4, "to_n": 4}, ns) == "toxic" and pd.tier_of({"from_n": 9, "to_n": 12}, ns) == "toxic"          # the ends count
    assert pd.tier_of({"from_n": 5, "to_n": 8}, ns) == "pre_toxic" and pd.tier_of({"from_n": 10, "to_n": 12}, ns) == "pre_toxic" and pd.tier_of((1, 3), ns) == "pre_toxic"
    assert pd.tier_of({"from_n": 3, "to_n": 5}, []) == "pre_toxic" and pd.tier_of({}, ns) == "pre_toxic"
    plist = [{"span": {"from_n": 1, "to_n": 2}}, {"span": {"from_n": 8, "to_n": 9}}]
    pd.add_tiers(plist, {"toxic": {"matches": [{"messages": [9]}]}}); assert [p["tier"] for p in plist] == ["pre_toxic", "toxic"]


def test_the_result_gives_every_pattern_a_tier_and_keeps_the_old_keys():
    calm = run(CALM); assert calm["patterns"] and all(p["tier"] == "pre_toxic" for p in calm["patterns"]) and all(p["tier"] == "pre_toxic" for p in calm["candidates"]["patterns"])
    hot = run(HOT); tiers = {p["key"]: p["tier"] for p in hot["patterns"]}
    assert tiers.get("conditional_threat") == "toxic"                                  # message 5 has a Toxic match and sits inside the span (2 to 5)
    p = next(x for x in hot["patterns"] if x["key"] == "conditional_threat")
    assert {"id", "uid", "key", "name", "definition", "confidence", "strength", "roles", "role_labels", "mechanism", "function", "why_confusing", "alternatives", "what_to_check", "counter_evidence", "categories",
            "source", "in_focus", "evidence", "span", "repeats", "reads", "min_level", "confirmed", "check", "tier"} <= set(p)
    n = hot["safety"]["toxic"]["matches"][0]["messages"][0]; assert p["span"]["from_n"] <= n <= p["span"]["to_n"]


def test_tier_follows_the_span_not_the_chat():
    rows = HOT + [("Sam", "Can you join the match now?"), ("Alex", "Not tonight, I need a break."), ("Sam", "Do not be boring."), ("Alex", "I said no. Please stop."), ("Sam", "Whatever, just log in already."),
                  ("Sam", "Just log in already."), ("Alex", "I told you twice. Please stop pushing.")]
    r = run(rows); tiers = {p["key"]: p["tier"] for p in r["patterns"]}
    assert tiers.get("conditional_threat") == "toxic" and tiers.get("pressure_to_hostility") == "pre_toxic"          # the later pattern holds no toxic message, even though the chat has one


def test_to_api_without_a_safety_result_says_pre_toxic_and_with_one_says_toxic():
    inst = pd.detect([{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(HOT, 1)]); inst = [i for i in inst if i["key"] == "conditional_threat"]
    assert inst and [p["tier"] for p in pd.to_api(inst, [])[0]] == ["pre_toxic"]
    assert [p["tier"] for p in pd.to_api(inst, [], safety={"toxic": {"matches": [{"messages": [5]}]}})[0]] == ["toxic"]


def test_the_api_result_carries_the_tier(client):
    text = "".join(f"{w}: {t}\n" for w, t in CALM)
    up = client.post("/api/upload", data={"text": text}).json()
    jid = client.post("/api/analyse", json=analyse_body(up["upload_id"], sensitivity="very_sensitive")).json()["job_id"]; j = wait_job(client, jid); assert j["state"] == "done", j
    assert j["result"]["patterns"] and all(p["tier"] in ("toxic", "pre_toxic") for p in j["result"]["patterns"])
