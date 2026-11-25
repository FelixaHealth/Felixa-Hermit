"""Wave 4, owner "page4": the sentences the page says about itself that must equal a sentence of the server, letter for letter. The page is in web/ (plain scripts), so the words are read from the files. Made-up text only.

  MC-02       the glossary ("Masked quote"), the stand-in for the teaching files' CONTAINS, the Evaluate message and the Evaluate tick say that names and contact details are hidden where Felixa can see them and that it can miss one
  R3A-CLK-01  "forgotten after an hour" is true now that the server has a timer (store.Sweeper): the sweep is at most a minute, and the page's toast says "within about an hour", not "within an hour"
  PG-07       the page has no sentence "You ticked the box" that is said without a tick
The page's own checks are in web/tests/wave4_checks.mjs (without a browser) and web/tests/wave4_ui.mjs (a real Chrome).
"""
import re
from pathlib import Path

from ptb_app import config, review_export as RX, store

WEB = Path(__file__).resolve().parents[1] / "web"


def page(name):
    return (WEB / name).read_text(encoding="utf-8")


def code(src):
    """The script without its comments (a line that is a comment, and a comment at the end of a line)."""
    lines = [l for l in src.splitlines() if not l.lstrip().startswith("//")]
    return "\n".join(re.sub(r"\s//\s.*$", "", l) for l in lines)


def const(src, name):
    """The text of `export const NAME = '...';` in a page script."""
    m = re.search(r"const %s = '((?:[^'\\]|\\.)*)'" % re.escape(name), src)
    assert m, name
    return m.group(1).replace("\\'", "'")


def test_the_glossary_of_the_page_is_the_servers_guide_word_for_word():
    server = {w["term"]: w["text"] for w in RX.guide()["words"]}["Masked quote"]
    core = page("js/review_core.js")
    m = re.search(r"\{ term: 'Masked quote', text: '((?:[^'\\]|\\.)*)' \}", core)
    assert m and m.group(1) == server, (m.group(1) if m else None, server)
    assert "taken out" not in m.group(1) and "can miss one" in m.group(1)


def test_the_stand_in_for_the_teaching_files_says_what_the_server_says():
    mock = page("js/review_mock.js")
    danger = const(page("js/wording.js"), "DANGER_NOTE")
    m = re.search(r"contains: `([^`]*)`", mock)
    assert m, "the stand-in has no contains text"
    assert m.group(1).replace("${DANGER_NOTE}", danger) == RX.CONTAINS
    assert "No names" not in mock and "No names" not in RX.CONTAINS


def test_the_stand_in_message_for_evaluate_is_the_servers_message(client):
    mock = page("js/review_mock.js")
    m = re.search(r"'consent_required', `([^`]*)`\)", mock)
    assert m, "the stand-in has no consent message"
    tmpl = m.group(1)
    claude = tmpl.replace("${ai.key === 'ollama' ? 'With the local AI they stay on this computer.' : 'With Claude the quotes are sent to Anthropic.'}", "With Claude the quotes are sent to Anthropic.")
    local = tmpl.replace("${ai.key === 'ollama' ? 'With the local AI they stay on this computer.' : 'With Claude the quotes are sent to Anthropic.'}", "With the local AI they stay on this computer.")
    assert "${" not in claude and "${" not in local
    a = client.post("/api/review/evaluate", json={"engine": {"key": "claude_cli", "model": "haiku"}}).json()
    b = client.post("/api/review/evaluate", json={"engine": {"key": "ollama", "model": "qwen2.5:7b"}}).json()
    assert a["code"] == "consent_required" and a["message"] == claude, (a, claude)
    assert b["code"] == "consent_required" and b["message"] == local, (b, local)


def test_the_tick_under_evaluate_says_that_a_name_can_stay():
    admin = code(page("js/review_admin.js"))
    assert "Names and contact details are hidden where Felixa can see them. It can miss one." in admin
    assert "held-back masked quotes" not in admin
    # the same two sentences as the server's consent message
    assert "Names and contact details are hidden where Felixa can see them. It can miss one." in client_message_part()


def client_message_part():
    from ptb_app import review_routes
    return Path(review_routes.__file__).read_text(encoding="utf-8")


def test_an_hour_is_an_hour_and_a_minute_at_most_and_the_page_says_about():
    assert config.EXPIRY_SECONDS == 3600 and 0 < store.SWEEP_SECONDS <= 60
    toast = const(page("js/wording.js"), "DELETE_FAILED_TOAST")
    assert toast == "PTB could not delete it. It forgets the chat within about an hour."
    # the sentences that give the time say an hour or 60 minutes, which is the server's number
    assert "forgets a chat after 60 minutes" in page("js/errors.js") and "forgotten after 60 minutes" in page("js/ui.js")


def test_the_page_says_you_ticked_the_box_in_one_place_that_checks_the_tick():
    hits = []
    for f in sorted((WEB / "js").glob("*.js")):
        for i, line in enumerate(code(f.read_text(encoding="utf-8")).splitlines(), 1):
            if "ticked the box" in line: hits.append(f"{f.name}:{i}")
    assert len(hits) == 1 and hits[0].startswith("wording.js:"), hits
    w = page("js/wording.js")
    assert re.search(r"ticked\s*\?\s*\{ title: `Your text will be sent to \$\{who\}`, text: `You ticked the box for this run\.", w)
