"""Study mode (ptb_app/study_mode.py). Every message here is invented. The model is a fake that answers from the words of the newest line it was shown."""
import asyncio, csv, json, socket

import pytest

from ptb_app import callers, study_mode as S

CHAT = [("Ana", "Can you log the water sample today?"),
        ("Ben", "Fine. If you say so."),
        ("Ana", "You are useless at this."),
        ("Ben", "You are the useless one."),
        ("Ana", "Sorry, that came out hard."),
        ("Ben", "Thanks, I appreciate that."),
        ("Ana", "Sample is logged.")]


def answer(system, user):
    """A fake model: one complete entry for the message it was asked about, judged by that message's words."""
    lines = [l for l in user.splitlines() if l.startswith("[")]
    n = int(lines[-1][1:lines[-1].index("]")]); text = lines[-1].lower()
    if system == S.passes()["escalation"][0]:
        e = [{"c": "ESC-02", "i": 2, "s": "endorsed"}] if "useless" in text else []
        return {"seen": n, "r": [{"n": n, "e": e}]}
    if system == S.passes()["tension"][0]:
        return {"seen": n, "r": [{"n": n, "t": [{"c": "TS-03", "k": 2}] if "if you say so" in text else []}]}
    d = [{"c": "R3", "s": "endorsed"}] if "sorry" in text or "thanks" in text else []
    return {"seen": n, "r": [{"n": n, "d": d}]}


class Fake:
    def __init__(self, broken=None):
        self.seen, self.broken = [], broken

    async def __call__(self, system, user, model, schema):
        self.seen.append((system, user))
        if self.broken:
            got = self.broken(system, user)
            if got is not None: return got, {}
        return json.dumps(answer(system, user)), {}


def write(tmp_path, chat, name="chat.csv"):
    path = tmp_path / name
    with open(path, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["time", "speaker", "text"])
        for i, (who, text) in enumerate(chat): w.writerow([f"2030-01-01T10:{i:02d}:00Z", who, text])
    return path


def rows_of(tmp_path, chat, fake=None):
    return asyncio.run(S.classify(S.load(write(tmp_path, chat)), fake or Fake(), "fake"))


FIXED = ("status", "reason", "tension", "de_escalation", "escalation_stage", "unclassified_before")


def test_labels_stage_and_repair(tmp_path):
    rows = rows_of(tmp_path, CHAT)
    assert [r["status"] for r in rows] == ["classified"] * 7
    assert [r["tension"] for r in rows] == ["no", "yes", "no", "no", "no", "no", "no"]
    assert [r["de_escalation"] for r in rows] == ["no", "no", "no", "no", "yes", "yes", "no"]
    assert rows[0]["escalation_stage"] == "S0" and rows[3]["escalation_stage"] > "S0"
    repair = rows[4]
    assert (repair["repair_result"], repair["repair_available_at_message"], repair["repair_settled_by"]) == ("accepted", 6, "reply")
    assert repair["repair_available_at_time"] == rows[5]["time"]
    assert rows[5]["repair_result"] == "answer to the repair at message 5"


@pytest.mark.parametrize("later", [[("Ben", "You are useless, truly.")], [("Ben", "Sorry."), ("Cam", "Thanks all.")], CHAT[4:]])
def test_later_messages_cannot_change_an_earlier_result(tmp_path, later):
    for cut in range(1, len(CHAT) + 1):
        a, b = Fake(), Fake()
        short = rows_of(tmp_path, CHAT[:cut], a); long = rows_of(tmp_path, CHAT[:cut] + later, b)
        assert b.seen[:len(a.seen)] == a.seen          # the model was given exactly the same input, message by message
        for x, y in zip(short, long):
            assert [x[c] for c in FIXED] == [y[c] for c in FIXED]
            if x["repair_settled_by"] in ("reply", "no reply in the answer window"):          # fixed by replies already in the short record: final
                assert [x[c] for c in S.COLUMNS] == [y[c] for c in S.COLUMNS]


def test_no_prompt_holds_a_later_message(tmp_path):
    chat = [("Ana" if i % 2 else "Ben", f"marker{i:03d}") for i in range(30)]
    fake = Fake(); rows_of(tmp_path, chat, fake)
    assert len(fake.seen) == 90
    for k, (_, user) in enumerate(fake.seen):
        i = k // 3
        shown = [j for j in range(30) if f"marker{j:03d}" in user]
        assert shown == list(range(max(0, i - S.CONTEXT), i + 1))


def test_repair_without_a_reply_says_when_it_was_known(tmp_path):
    waiting = rows_of(tmp_path, CHAT[:5])[4]
    assert (waiting["repair_result"], waiting["repair_available_at_message"], waiting["repair_settled_by"]) == ("unanswered", 5, "the record ended")


def fails(error):
    def broken(system, user):
        if "you are useless at this" in user.splitlines()[-3].lower() and system == S.passes()["escalation"][0]:
            if isinstance(error, BaseException): raise error
            return error
    return broken


GOOD = {"n": 3, "e": []}


@pytest.mark.parametrize("error,reason", [
    (callers.LlmError("ollama_timeout"), "ollama_timeout"), (callers.LlmError("ollama_unreachable"), "ollama_unreachable"), (RuntimeError("boom"), "call_failed"),
    ("", "empty"), ("I cannot help with that.", "not_json"), ('{"ok": true}', "wrong_shape"),
    (json.dumps({"seen": 3, "r": []}), "no_entry_for_message"), (json.dumps({"seen": 2, "r": [GOOD]}), "wrong_shape"),
    (json.dumps({"seen": 3, "r": [{"n": 3}]}), "no_entry_for_message"),
    (json.dumps({"seen": 3, "r": [{"n": 3, "e": [{"c": "ESC-99", "i": 1, "s": "endorsed"}]}]}), "invalid_mark"),
    (json.dumps({"seen": 3, "r": [{"n": 3, "e": [{"c": "ESC-02"}]}]}), "incomplete_mark")])
def test_a_failed_model_call_is_not_classified(tmp_path, error, reason):
    rows = rows_of(tmp_path, CHAT, Fake(fails(error)))
    bad = rows[2]          # "You are useless at this.": word rules would mark it, study mode must not
    assert bad["status"] == S.NOT_CLASSIFIED and bad["reason"] == f"escalation: {reason}"
    assert [bad[c] for c in ("tension", "de_escalation", "escalation_stage", "repair_result")] == [S.NOT_CLASSIFIED] * 4
    assert [r["unclassified_before"] for r in rows] == [0, 0, 0, 1, 1, 1, 1]
    c = S.summary(rows)
    assert (c["messages"], c["classified"], c["not_classified"], c["reasons"]) == (7, 6, 1, {f"escalation: {reason}": 1})


def test_model_down_means_nothing_is_classified(tmp_path):
    def down(system, user): raise callers.LlmError("ollama_unreachable")
    rows = rows_of(tmp_path, CHAT, Fake(down))
    assert S.summary(rows)["classified"] == 0 and {r["escalation_stage"] for r in rows} == {S.NOT_CLASSIFIED}


def test_a_reply_that_is_not_classified_leaves_the_repair_not_classified(tmp_path):
    def broken(system, user):
        if "thanks, i appreciate" in user.splitlines()[-3].lower(): raise callers.LlmError("ollama_timeout")
    rows = rows_of(tmp_path, CHAT, Fake(broken))
    assert rows[4]["repair_result"] == S.NOT_CLASSIFIED and rows[4]["repair_available_at_message"] == 6


def test_rows_must_be_in_time_order(tmp_path):
    path = tmp_path / "c.csv"; path.write_text("time,speaker,text\n2030-01-01T10:05:00Z,Ana,hi\n2030-01-01T10:00:00Z,Ben,hello\n")
    with pytest.raises(S.StudyError, match="time order"): S.load(path)


def test_it_waits_for_approved_definitions(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "DEFINITIONS_APPROVED", False)
    with pytest.raises(S.StudyError, match="not approved"): S.run(write(tmp_path, CHAT), "qwen2.5:14b", tmp_path / "out")


def test_a_run_writes_labels_and_log_without_text_or_names(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "DEFINITIONS_APPROVED", True)
    monkeypatch.setattr(S, "local_model", lambda m: {"name": m, "digest": "abc", "ollama_version": "x"})
    class Local(Fake):
        seed, num_ctx, num_predict, read = 7, 8192, 700, 120.0
    monkeypatch.setattr(callers, "OllamaCaller", Local)
    counts = S.run(write(tmp_path, CHAT), "qwen2.5:14b", tmp_path / "out")
    assert counts["classified"] == 7
    labels = (tmp_path / "out" / "labels.csv").read_text(); log = json.loads((tmp_path / "out" / "run.json").read_text())
    assert "useless" not in labels and "Ana" not in labels
    first = next(csv.DictReader(labels.splitlines()))
    assert first["reason"] == "" and first["repair_available_at_time"] == ""          # an empty cell is empty
    assert log["model"]["digest"] == "abc" and log["cloud_reader"] == "off" and log["settings"]["temperature"] == 0 and log["counts"] == counts


@pytest.mark.parametrize("env,model", [({"OLLAMA_URL": "http://example.com:11434"}, "qwen2.5:14b"), ({"OLLAMA_URL": "http://10.0.0.5:11434", "PTB_ALLOW_REMOTE_OLLAMA": "1"}, "qwen2.5:14b"),
                                        ({}, "gpt-oss:120b-cloud"), ({"CF_OLLAMA_HOST": "mac.example.com"}, "qwen2.5:14b")])
def test_only_a_model_on_this_computer(monkeypatch, env, model):
    for k, v in env.items(): monkeypatch.setenv(k, v)
    with pytest.raises(S.StudyError): S.local_model(model)


def test_outside_connections_are_blocked():
    with S.offline():
        with pytest.raises(OSError, match="offline"), socket.socket() as s: s.connect(("203.0.113.1", 80))
    assert "offline" not in socket.socket.connect.__qualname__          # undone after the run
