"""The ready-made answers of Ask Felixa use the page's own words: "Level" is the meter (Level 1 Careful to Level 4 Very sensitive), "strength" is the 1 to 5 scale of a flag, and Screening and In-depth are the two depths.
No AI, no network: these are the answers the chat gives when no AI is used."""
import pytest
from conftest import analyse_body, wait_job

from ptb_app import chat, config, estimate


def ask(client, message, up=None, job=None, **kw):
    body = {"message": message, "ai": False, **kw}
    if up: body["upload_id"] = up
    if job: body["job_id"] = job
    return client.post("/api/chat", json=body).json()


@pytest.fixture()
def ids(client):
    up = client.post("/api/demo").json()["upload_id"]
    jid = client.post("/api/analyse", json=analyse_body(up, sensitivity="sensitive")).json()["job_id"]; wait_job(client, jid)
    return up, jid


def test_which_level_before_a_run_names_the_meter_and_suggests_level_3_when_something_feels_off(client):
    up = client.post("/api/demo").json()["upload_id"]
    a = ask(client, "Which level should I use?", up)
    assert "Level 1 Careful: a mistake would cost a lot" in a["reply"] and "Level 4 Very sensitive: you want to explore everything" in a["reply"] and "Level 1 shows: only clear patterns" in a["reply"] and a["settings"] == {"sensitivity": "balanced"}
    assert len(a["reply"].split()) <= 80 and a["reply"].count("\n- ") == 4                                                    # the limit of a ready-made answer
    off = ask(client, "Something feels off but nothing is clear. Which level should I use?", up)
    assert off["settings"] == {"sensitivity": "sensitive"} and "Level 3 Sensitive" in off["reply"]


def test_a_named_level_before_a_run_gets_that_level_in_two_short_lines(client):
    up = client.post("/api/demo").json()["upload_id"]
    a = ask(client, "What does level 3 mean?", up)
    assert a["reply"].startswith("Level 3 Sensitive is a step on the meter.") and "early signs" in a["reply"] and "something feels off" in a["reply"] and "Strength is a different thing" in a["reply"] and a["settings"] is None


@pytest.mark.parametrize("q", ["What is the difference between Screening and In-depth?", "Should I use in-depth?", "How deep does the AI look?"])
def test_depth_questions_get_screening_and_in_depth_in_plain_words(client, q):
    up = client.post("/api/demo").json()["upload_id"]
    a = ask(client, q, up)
    assert "Screening: A precise first look at the whole chat." in a["reply"] and "In-depth: A slower second look for decisions that matter." in a["reply"] and "2,000" in a["reply"]
    assert "tries to prove each finding wrong" in a["reply"] and len(a["reply"].split()) <= 120 and "quick" not in a["reply"].lower() and "thorough" not in a["reply"].lower()


def test_the_depth_answer_gives_the_time_for_this_file_only_when_an_ai_engine_is_there():
    text = chat.depth_text(350, ["rules", "claude_cli"])
    sec, deep = estimate.for_chat(350, "claude_cli", None)["modes"]["screening"], estimate.for_chat(350, "claude_cli", None)["modes"]["in_depth"]
    assert f"For your 350 messages: Screening takes {sec['text'].replace(' for your chat', '')}, In-depth {deep['text'].replace(' for your chat', '')}." in text
    assert "For your" not in chat.depth_text(350, ["rules"]) and "For your" not in chat.depth_text(None, ["claude_cli"])


def test_after_a_run_level_is_the_meter_and_strength_is_the_scale_of_a_flag(client, ids):
    up, jid = ids
    lv = ask(client, "What does level 2 mean?", up, jid)["reply"]; assert lv.startswith("Level 2 Balanced is a step on the meter.") and "clear and likely patterns" in lv
    st = ask(client, "What does strength 4 mean?", up, jid)["reply"]; assert st.startswith("Strength 4 is High.") and "1 Low" in st and "Level" not in st.split("different score")[0].replace("Strength", "")
    assert "Strength 5 is" in ask(client, "What does level 5 mean?", up, jid)["reply"]                                                  # the meter has four levels: a 5 can only be a strength
    assert "How strong" not in ask(client, "What does strength mean?", up, jid)["reply"] and "1 Low" in ask(client, "What does strength mean?", up, jid)["reply"]
    result = client.get(f"/api/jobs/{jid}").json()["result"]; text, follow = chat._why_top(result)                                          # the flag explained on its own (the chat explains a pattern first when there is one)
    assert "Strength " in text and "Level " not in text and "What does strength mean?" in follow
    assert "strength" in chat._flag_line(result["flags"][0]) and "level" not in chat._flag_line(result["flags"][0])


def test_a_depth_question_after_a_run_says_which_depth_the_run_used(client, ids):
    up, jid = ids
    a = ask(client, "What is Screening?", up, jid)["reply"]
    assert "Screening" in a and "In-depth" in a and "2,000" in a and "tries to prove each finding wrong" in a
    assert not a.startswith("This run used")                                                                                          # the run of this test used the word rules: no depth
    assert chat.LEVELS_TEXT.startswith("Strength says how strong a pattern is")


def test_one_question_about_the_context_and_the_level_gets_both_suggestions_in_one_button(client):
    up = client.post("/api/demo").json()["upload_id"]
    a = ask(client, "This is a customer support chat about a refund. Which level should I use if something feels off?", up)
    assert a["settings"]["context"] == {"key": "customer_service", "areas": []} and a["settings"]["sensitivity"] == "sensitive"
    assert "Context: Customer service." in a["reply"] and "Level 3 Sensitive" in a["reply"] and "something feels off" in a["reply"] and "Level 2 Balanced" not in a["reply"] and len(a["reply"].split()) <= 120
    b = ask(client, "Which context and which level fit a council permit dispute?", up)
    assert b["settings"]["context"] == {"key": "public_institutions", "areas": []} and b["settings"]["sensitivity"] == "balanced" and "Context: Public institutions." in b["reply"]


def test_a_general_settings_question_never_claims_that_something_feels_off(client):
    up = client.post("/api/demo").json()["upload_id"]
    a = ask(client, "I am not sure what to pick, help me choose my settings", up)
    assert a["settings"]["sensitivity"] == "balanced" and "feels off" not in a["reply"] and "Level 2 Balanced" in a["reply"]
