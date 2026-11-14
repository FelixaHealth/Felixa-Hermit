"""The made-up reading that the fake backend of the page sends for the Empathy window (web/mock/empathy.json, web/js/mock_empathy.js): it must follow the contract of the Empathy rebuild (row["reading"]), so that the page tests
exercise the shape that the server builds. `check_reading` holds the invariants of the contract; the lead can call it on the output of the real server (with a fake AI) before merging the window. Made-up text only, no model, no network."""
import json, re, shutil, subprocess
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parent.parent
CARE = ["recognition", "perspective", "validation", "concern", "support"]
KINDS = ["dismiss", "mock", "minimize", "exploit"]
TAGS = CARE + ["distress"] + [f"failure:{k}" for k in KINDS]
LABEL = re.compile(r"P[1-9]\d*$")


def check_reading(r, row=None):
    """The invariants of a `reading` (empathy_contract.md): counts are messages, per100 is per 100 read, keys are P labels, examples are at most 4 each, the distress pairing adds up, the components and the series agree."""
    assert r["version"] == "ptb-empathy-1" and r["read"] <= r["of"] and r["windows_failed"] <= r["windows"] and r["left_out"] >= 0
    read = r["read"]
    near = lambda a, b: abs(a - b) <= 0.051                                      # the page does not round: only the size of the figure matters
    per = lambda c: c / read * 100 if read else 0
    assert set(r["indicators"]) == set(CARE)
    for tag, d in r["indicators"].items():
        assert d["count"] == sum(d["by"].values()) and all(LABEL.match(k) for k in d["by"]) and near(d["per100"], per(d["count"])), tag
        assert len(d["examples"]) <= min(4, d["count"]), tag
        for e in d["examples"]: assert set(e) == {"n", "who", "at", "text"} and LABEL.match(e["who"]) and len(e["text"]) <= config_evidence() , tag
    f = r["failures"]
    assert set(f["kinds"]) == set(KINDS) and f["count"] <= sum(k["count"] for k in f["kinds"].values()) and f["count"] == sum(f["by"].values()) and near(f["per100"], per(f["count"]))
    for k, d in f["kinds"].items():
        assert d["count"] == sum(d["by"].values()) and len(d["examples"]) <= 4 and all(LABEL.match(x) for x in d["by"]), k
    d = r["distress"]
    assert d["moments"] == d["care"] + d["failure"] + d["none"] + d["unclear"] and d["window"] == 4 and len(d["items"]) <= 8
    assert sum(v["moments"] for v in d["by"].values()) == d["moments"] and all(v["moments"] == v["care"] + v["failure"] + v["none"] + v["unclear"] for v in d["by"].values())
    assert sum(v["care"] for v in d["answered_by"].values()) == d["care"] and sum(v["failure"] for v in d["answered_by"].values()) == d["failure"]
    for it in d["items"]:
        assert it["outcome"] in ("care", "failure", "none", "unclear") and (it["reply"] is None) == (it["outcome"] in ("none", "unclear"))
        if it["reply"]: assert it["reply"]["n"] > it["n"] and it["reply"]["who"] != it["who"] and set(it["reply"]["tags"]) <= set(TAGS)
    c = r["components"]
    assert set(c) == {"cognitive", "affective", "behavioural"} and c["cognitive"]["from"] == ["recognition", "perspective"] and c["affective"]["from"] == ["concern"] and c["behavioural"]["from"] == ["validation", "support"]
    assert c["cognitive"]["count"] <= r["care_messages"] and c["affective"]["count"] <= r["care_messages"] and c["behavioural"]["count"] <= r["care_messages"]
    assert c["affective"]["count"] == r["indicators"]["concern"]["count"]
    assert c["cognitive"]["count"] <= r["indicators"]["recognition"]["count"] + r["indicators"]["perspective"]["count"]
    s = r["series"]
    assert sum(x["care"] for x in s) == r["care_messages"] and sum(x["failures"] for x in s) == f["count"] and sum(x["distress"] for x in s) == d["moments"] and sum(x["read"] for x in s) == read
    if row is not None:
        assert row["marked"] and row["hits"] == r["care_messages"] == len(row["marked"]) or r["care_messages"] == 0
        assert [x["bucket"] for x in s] == [x["bucket"] for x in row["series"]]
    a = r["agreement"]
    if a is not None:
        assert set(a) >= {"measured_on", "this_model", "models", "helpers", "note"}
        for m in a["models"]:
            assert {"id", "label", "care", "failure", "distress", "tags"} <= set(m)
            for g in ("care", "failure", "distress"): assert m[g] is None or set(m[g]) == {"found", "right"}
            for t, v in m["tags"].items(): assert t in TAGS and set(v) == {"found", "right", "of"}


def config_evidence():
    return 240


MOCK = json.loads((APP / "web" / "mock" / "empathy.json").read_text())


def test_the_made_up_lines_use_only_the_tags_of_the_contract_and_say_that_they_are_made_up():
    assert "Made-up" in MOCK["note"] and "Nothing here is from a real chat" in MOCK["note"]
    assert len(MOCK["speakers"]) == 40 and all(LABEL.match(x) for x in MOCK["speakers"]) and set(MOCK["speakers"]) == {"P1", "P2", "P3"}
    ns = [m["n"] for m in MOCK["messages"]]
    assert ns == sorted(set(ns)) and ns[0] >= 1 and ns[-1] <= 40
    for m in MOCK["messages"]:
        assert m["tags"] and set(m["tags"]) <= set(TAGS) and len(m["tags"]) <= 4 and 3 < len(m["text"]) <= 240 and not re.search(r"@|https?:|\d{5}", m["text"]), m
    text = json.dumps(MOCK)
    assert not re.search(r"accura|verdict|diagnos|toxic|kappa|precision|recall", text, re.I)


def test_the_agreement_of_the_mock_follows_the_contract_and_says_not_measured_yet_where_it_has_nothing():
    a = MOCK["agreement"]
    assert set(a) == {"measured_on", "note", "helpers", "models"} and set(a["helpers"]) == {"care", "failure", "distress"}
    ids = [m["id"] for m in a["models"]]; assert len(ids) == len(set(ids)) >= 3
    assert any(m["failure"] is None for m in a["models"]) and any(m["distress"] is None for m in a["models"]) and any(m["failure"] and m["failure"]["found"] is None for m in a["models"])
    assert "No person marked them" in a["note"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
@pytest.mark.parametrize("emp", ["", "empty", "one", "gaps", "unmeasured", "noagree", "tracknone"])
def test_the_reading_that_the_fake_backend_builds_follows_the_contract(emp):
    script = """
    import { readFileSync } from 'node:fs';
    import { applyEmpathy } from %s;
    const data = JSON.parse(readFileSync(%s, 'utf8'));
    const q = new URLSearchParams(%s);
    const series = Array.from({ length: 10 }, (_, b) => ({ bucket: b, from_n: b * 4 + 1, to_n: b * 4 + 4, read: 4, hits: [3, 3, 2, 2, 1, 1, 1, 0, 0, 0][b] }));
    const marked = series.flatMap((x) => Array.from({ length: x.hits }, (_, j) => x.from_n + j));
    if (q.get('tracknone')) series.forEach((x) => { x.hits = 0; });
    const row = { hits: q.get('tracknone') ? 0 : 13, read: 40, series, marked: q.get('tracknone') ? [] : marked, trend: { k: 3 }, examples: [], clear: [] };
    applyEmpathy(row, { q, data, byAi: true, total: 40, atOf: (n) => '2026-10-12T09:' + String(10 + (n %% 50)).padStart(2, '0') + ':00', model: 'sonnet', modelLabel: 'Sonnet' });
    console.log(JSON.stringify(row));
    """ % (json.dumps((APP / "web" / "js" / "mock_empathy.js").as_uri()), json.dumps(str(APP / "web" / "mock" / "empathy.json")), json.dumps(("emp=" + emp) if emp and emp != "tracknone" else ("tracknone=empathy" if emp else "")))
    out = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    row = json.loads(out.stdout)
    check_reading(row["reading"], row)
    r = row["reading"]
    if emp == "empty": assert r["care_messages"] == 0 and r["distress"]["moments"] == 0 and r["failures"]["count"] == 0
    if emp == "gaps": assert row["unread"] == [[29, 36]] and r["windows_failed"] == 1 and r["read"] == 32 and r["distress"]["unclear"] >= 1
    if emp == "one": assert {k for d in r["indicators"].values() for k in d["by"]} <= {"P1"} and r["distress"]["answered_by"] == {}
    if emp == "unmeasured": assert r["agreement"]["this_model"] is None and all(m["care"] == {"found": None, "right": None} for m in r["agreement"]["models"])
    if emp == "noagree": assert r["agreement"] is None
    if emp == "": assert r["agreement"]["this_model"]["id"] == "sonnet" and r["care_messages"] == 13 and r["distress"]["moments"] == 6 and (r["distress"]["care"], r["distress"]["failure"], r["distress"]["none"]) == (3, 1, 2)
