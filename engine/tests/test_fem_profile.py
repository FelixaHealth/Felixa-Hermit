"""The setting (profile) FEM reads with (step J): the context decides unless the person chose one; Kids is never guessed; a setting moves thresholds, never what a sign means."""
from test_job_tracks import finished

from ptb_app import fem_adapter

ROWS = [("A", "I think the plan works."), ("B", "Nice try, genius."), ("A", "Please send the draft."), ("B", "Sure, whatever."), ("A", "It was due last week."), ("B", "Okay then.")]


def prepared():
    return [{"i": i, "speaker": s, "label": f"P{1 if s == 'A' else 2}", "text": t, "src_id": f"M{i}", "t": 1000.0 + 60 * i, "hand": False, "contact": False, "pasted": False, "block": False, **({"reply_to": f"M{i - 1}"} if i > 1 else {})} for i, (s, t) in enumerate(ROWS, 1)]


CANDS = [{"n": 2, "codes": ["ESC-03"], "intensity": 1, "target": "P1", "stance": "endorsed", "source": "ai"}, {"n": 4, "codes": ["ESC-03"], "intensity": 1, "target": "P1", "stance": "endorsed", "source": "ai"}]


def test_the_context_chooses_the_setting_and_kids_is_never_guessed():
    c = fem_adapter.choose_profile
    assert c({"key": "online_community", "areas": ["Gaming"]}) == ("gaming_adults", "context")
    assert c({"key": "online_community", "areas": ["Forums and groups"]}) == ("general", "default")
    assert c({"key": "workplace", "areas": ["Meetings"]}) == ("general", "default")
    assert c({"key": "private", "areas": ["School and study"]}) == ("general", "default")          # no age is known: Kids only when chosen
    assert c({"key": "gaming", "areas": ["Gaming"]}) == ("general", "default") and c(None) == ("general", "default") and c({}) == ("general", "default")
    assert c({"key": "workplace"}, "kids") == ("kids", "chosen") and c({"key": "online_community", "areas": ["Gaming"]}, "general") == ("general", "chosen")
    assert c({"key": "workplace"}, "nonsense") == ("general", "default")


def test_the_answer_says_which_setting_was_used_and_why():
    out = fem_adapter.with_profile(fem_adapter.run_safe, prepared(), [], {"key": "online_community", "areas": ["Gaming"]}, None, "standard", None, True)
    assert out["profile"]["name"] == "gaming_adults" and out["profile_source"] == "context" and out["context_key"] == "online_community"
    out = fem_adapter.with_profile(fem_adapter.run_safe, prepared(), [], {"key": "workplace", "areas": []}, "kids", "standard", None, True)
    assert out["profile"]["name"] == "kids" and out["profile_source"] == "chosen"


def test_a_setting_moves_how_much_counts_but_not_what_a_sign_means():
    peak = lambda prof: max(x["loud"]["peak"] for x in fem_adapter.run(prepared(), [], prof, "standard", 2, CANDS)["exchange_results"])
    assert peak("kids") >= 1 and peak("general") >= 1                                     # a mild dig counts as S1 for Kids and General
    assert peak("gaming_adults") == 0                                                     # for Gaming and adults it counts only if the other objects or it repeats


def test_the_endpoint_takes_a_setting_and_refuses_an_unknown_one(client):
    jid = finished(client)
    j = client.post(f"/api/jobs/{jid}/fem", json={"profile": "kids"}).json()
    assert j["fem"]["profile"]["name"] == "kids" and j["fem"]["profile_source"] == "chosen"
    j = client.post(f"/api/jobs/{jid}/fem", json={}).json()
    assert j["fem"]["profile_source"] in ("context", "default")
    assert client.post(f"/api/jobs/{jid}/fem", json={"profile": "adults"}).status_code == 422
