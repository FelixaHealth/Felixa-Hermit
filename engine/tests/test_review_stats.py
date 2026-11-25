"""Counting reviews: agreement (Right 1, Partly right a half, Wrong 0, Not sure left out), cautions for small numbers, per behaviour and pattern, reasons, the weakest items, the filters."""
import pytest

from ptb_app import review_stats as RST, review_vocab as V


def row(verdict, key="F01", item_type="flag", reasons=(), engine="rules", model=None, version="e1", run="r1"):
    return {"verdict": verdict, "item_type": item_type, "item_key": key, "reasons": list(reasons), "engine": {"key": engine, "model": model, "mode": None},
            "versions": {"app": "a", "engine": version, "cues": "c", "risk": "k"}, "run_hash": run}


def many(spec, **kw):
    """spec: {verdict: how many}."""
    return [row(v, **kw) for v, n in spec.items() for _ in range(n)]


def test_counts_and_agreement_use_right_one_partly_a_half_wrong_zero_and_leave_not_sure_out():
    rows = many({"right": 4, "partly": 2, "wrong": 2, "not_sure": 2})
    c = RST.counts(rows); a = RST.rates(c)
    assert c == {"right": 4, "partly": 2, "wrong": 2, "not_sure": 2, "reviews": 10, "decided": 8}
    assert a == {"rate": 0.625, "strict_rate": 0.5, "decided": 8, "caution": "only 8 reviews: too few to trust"}


def test_nothing_decided_has_no_rate_and_says_so():
    a = RST.rates(RST.counts(many({"not_sure": 3}))); assert a["rate"] is None and a["strict_rate"] is None and a["decided"] == 0 and a["caution"] == "only Not sure answers so far: nothing to compare yet"       # reviews exist, they just say nothing about the engine
    assert RST.rates(RST.counts([]))["caution"] == "no reviews yet"
    assert RST.rates(RST.counts([]))["rate"] is None and RST.pct(None) == "no rate yet" and RST.pct(0.6) == "60 percent" and RST.pct(1.0) == "100 percent"


@pytest.mark.parametrize("n,text", [(0, "no reviews yet"), (1, "only 1 review: too few to trust"), (6, "only 6 reviews: too few to trust"), (9, "only 9 reviews: too few to trust"), (10, None), (50, None)])
def test_a_small_number_of_reviews_carries_a_plain_caution(n, text):
    assert RST.caution(n) == text and RST.MIN_TO_TRUST == 10


def test_per_item_numbers_names_and_order():
    rows = many({"right": 3, "wrong": 1}, key="F01") + many({"right": 1}, key="I01") + many({"partly": 2, "wrong": 6}, key="guilt_cycle", item_type="pattern") + many({"right": 1}, key="not-in-library", item_type="flag")
    by = RST.by_key(rows)
    assert [(e["item_type"], e["key"], e["reviews"]) for e in by] == [("pattern", "guilt_cycle", 8), ("flag", "F01", 4), ("flag", "I01", 1), ("flag", "not-in-library", 1)]
    p = by[0]; assert p["name"] == "Guilt cycle" and p["rate"] == pytest.approx(0.125) and p["partly"] == 2 and p["wrong"] == 6 and p["caution"] == "only 8 reviews: too few to trust"
    assert by[1]["name"] == "Guilt appeal attached to a request" and by[1]["rate"] == 0.75 and by[3]["name"] == "not-in-library"
    assert by[1]["text"] == "Guilt appeal attached to a request: 3 right, 0 partly right, 1 wrong, 0 not sure. You and the engine agree 75 percent of the time. (only 4 reviews: too few to trust)"


def test_a_bar_shows_every_answer_with_its_share_and_a_text_for_a_screen_reader():
    e = RST.by_key(many({"right": 6, "partly": 2, "wrong": 1, "not_sure": 1}))[0]
    assert [b["verdict"] for b in e["bar"]] == list(V.VERDICTS) and [b["label"] for b in e["bar"]] == ["Right", "Partly right", "Wrong", "Not sure"]
    assert [b["count"] for b in e["bar"]] == [6, 2, 1, 1] and sum(b["share"] for b in e["bar"]) == pytest.approx(1.0) and e["bar"][0]["share"] == 0.6
    assert e["text"].startswith("Guilt appeal attached to a request: 6 right, 2 partly right, 1 wrong, 1 not sure.") and "agree 78 percent of the time" in e["text"] and e["caution"] == "only 9 reviews: too few to trust"       # the Not sure one is not counted
    assert RST.by_key(many({"right": 8, "wrong": 2}))[0]["caution"] is None


def test_the_weakest_items_need_five_reviews_and_are_not_perfect():
    rows = (many({"right": 2, "wrong": 3}, key="F01") + many({"right": 9, "wrong": 1}, key="I01") + many({"right": 10}, key="M05") + many({"wrong": 4}, key="H06")            # H06: only 4, left out
            + many({"partly": 5}, key="guilt_cycle", item_type="pattern") + many({"wrong": 2, "not_sure": 9}, key="pressure_loop", item_type="pattern"))                        # 2 decided, left out
    w = RST.weakest(RST.by_key(rows))
    assert [(e["key"], e["decided"], e["rate"]) for e in w] == [("F01", 5, 0.4), ("guilt_cycle", 5, 0.5), ("I01", 10, 0.9)]
    assert w[0]["text"] == "Guilt appeal attached to a request: you agreed 40 percent of the time (5 reviews)." and w[0]["caution"] == "only 5 reviews: too few to trust" and w[2]["caution"] is None
    assert len(RST.weakest(RST.by_key(sum((many({"right": 5, "wrong": 5}, key=f"F{i:02d}") for i in range(1, 9)), [])))) == RST.WEAKEST_SHOWN == 5


def test_reasons_when_the_engine_was_wrong_are_counted_in_order_with_their_share():
    rows = ([row("wrong", reasons=["friendly_or_joking", "normal_request"]) for _ in range(3)] + [row("wrong", reasons=["normal_request"]) for _ in range(2)] + [row("wrong", reasons=["wrong_person"])]
            + [row("right", reasons=["quote_shows_it"])] + [row("partly", reasons=["too_strong"])])
    got = RST.reason_counts([r for r in rows if r["verdict"] == "wrong"])
    assert [(g["code"], g["count"]) for g in got] == [("normal_request", 5), ("friendly_or_joking", 3), ("wrong_person", 1)] and got[0]["label"] == "Normal request" and got[0]["share"] == round(5 / 6, 3)
    assert [g["code"] for g in RST.reason_counts([row("wrong", reasons=["wrong_person"]), row("wrong", reasons=["friendly_or_joking"])])] == ["friendly_or_joking", "wrong_person"]       # a tie keeps the order of the lists
    assert RST.reason_counts([row("wrong", reasons=["bogus"])]) == [] and RST.reason_counts([]) == [] and len(RST.reason_counts(rows[:6], 1)) == 1
    c = RST.compute(rows); assert [x["code"] for x in c["wrong_reasons"]][:2] == ["normal_request", "friendly_or_joking"] and [x["code"] for x in c["partly_reasons"]] == ["too_strong"]


def test_compute_gives_the_totals_the_three_kinds_and_the_how():
    rows = many({"right": 5, "wrong": 5}, run="a") + many({"right": 5}, key="guilt_cycle", item_type="pattern", run="b") + many({"partly": 2}, key="pressure", item_type="hint", run="b")
    c = RST.compute(rows)
    assert c["totals"] == {"right": 10, "partly": 2, "wrong": 5, "not_sure": 0, "reviews": 17, "decided": 17, "runs": 2, "keys": 3}
    assert [t["item_type"] for t in c["by_type"]] == ["flag", "pattern", "hint"] and [t["label"] for t in c["by_type"]] == ["Flags", "Patterns", "Hints"] and [t["reviews"] for t in c["by_type"]] == [10, 5, 2]
    assert c["agreement"]["rate"] == pytest.approx((10 + 1) / 17, abs=0.001) and c["thresholds"] == {"trust": 10, "weakest": 5} and "Not sure is left out" in c["how"] and "does not show that you or the engine are right" in c["how"]
    assert c["filter"] == {"engine": None, "model": None, "version": None, "item_type": None}
    e = RST.compute([])
    assert e["totals"]["reviews"] == 0 and e["agreement"]["rate"] is None and e["by_key"] == [] and e["weakest"] == [] and e["wrong_reasons"] == [] and [t["reviews"] for t in e["by_type"]] == [0, 0, 0]


def test_filters_by_engine_model_version_and_kind_never_change_what_can_be_chosen():
    rows = (many({"right": 4}, engine="rules", version="e1") + many({"wrong": 3}, engine="ollama", model="qwen2.5:7b", version="e1", run="b")
            + many({"partly": 2}, engine="ollama", model="llama3:8b", version="e2", run="c") + many({"right": 1}, key="guilt_cycle", item_type="pattern", engine="rules", version="e2", run="d"))
    assert RST.compute(rows, engine="rules")["totals"]["reviews"] == 5 and RST.compute(rows, engine="ollama")["totals"]["reviews"] == 5
    assert RST.compute(rows, engine="ollama", model="qwen2.5:7b")["totals"]["reviews"] == 3 and RST.compute(rows, version="e2")["totals"]["reviews"] == 3
    assert RST.compute(rows, item_type="pattern")["totals"]["reviews"] == 1 and RST.compute(rows, engine="anthropic")["totals"]["reviews"] == 0
    f = RST.compute(rows, engine="rules", version="e2"); assert f["totals"]["reviews"] == 1 and f["filter"] == {"engine": "rules", "model": None, "version": "e2", "item_type": None}
    av = RST.compute(rows, engine="rules")["available"]                                       # every choice stays on offer
    assert av["engines"] == [{"key": "ollama", "count": 5}, {"key": "rules", "count": 5}] and av["models"] == [{"engine": "ollama", "model": "llama3:8b", "count": 2}, {"engine": "ollama", "model": "qwen2.5:7b", "count": 3}]
    assert [(v["engine"], v["count"]) for v in av["versions"]] == [("e1", 7), ("e2", 3)]


def test_names_of_things_in_the_library():
    assert RST.name_of("flag", "F01") == "Guilt appeal attached to a request" and RST.name_of("pattern", "guilt_cycle") == "Guilt cycle" and RST.name_of("hint", "pressure") == "Boundaries and Autonomy"
    assert RST.name_of("flag", "nope") == "nope" and RST.name_of("pattern", "nope") == "nope" and RST.name_of("hint", "nope") == "nope" and RST.name_of("other", "x") == "x"
