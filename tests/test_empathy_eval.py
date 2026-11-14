"""The measurement tool (tests/empathy_ai_eval.py): with a PERFECT pretend reader (one that answers with the labels of the set itself) every tag, every group and the derived pairing come out at 100, on the small fixture and
on dev.json; with a wrong reader they do not; and the log it prints can be read back. No real model. Made-up chats only."""
from __future__ import annotations
import argparse, asyncio, json, re
from pathlib import Path

import pytest

import empathy_ai_eval as EV
from aifakes import PretendModel
from ptb_app import empathy_ai as E, empathy_read as R
from ptb_app.callers import LlmError

SETS = Path(__file__).resolve().parent / "empathy_ai_sets"
LINE = re.compile(r"^\[(\d+)\] (P\d+): (.*)$", re.M)
ASKED = re.compile(r"Read the messages from \[(\d+)\] to \[(\d+)\]")


class GoldReader:
    """A pretend model that has the labels of a set: it finds which chat a prompt is about from the lines it shows, and answers with the gold tags of the messages to read (or, with `wrong`, with a tag nobody gave)."""
    def __init__(self, chats, wrong=False, blind=()):
        self.chats = chats; self.wrong = wrong; self.blind = set(blind); self.calls = 0
        self.index = {c["id"]: {m["n"]: " ".join(m["text"].split()) for m in c["messages"]} for c in chats}

    def chat_of(self, lines):
        votes = {cid: sum(1 for n, _w, t in lines if " ".join(t.split()) == txt.get(int(n))) for cid, txt in self.index.items()}
        return max(votes, key=votes.get)

    async def __call__(self, system, user, model, schema):
        self.calls += 1
        lo, hi = map(int, ASKED.search(user).groups()); lines = LINE.findall(user); cid = self.chat_of(lines); chat = next(c for c in self.chats if c["id"] == cid); gold = {m["n"]: m["gold"] for m in chat["messages"]}
        out = []
        for n, _w, _t in lines:
            n = int(n)
            if not lo <= n <= hi or n in self.blind: continue
            tags = gold.get(n, [])
            out.append({"n": n, "t": (["support"] if not tags else []) if self.wrong else tags})
        return json.dumps({"seen": hi, "r": out}), {"done_reason": "stop"}


def args(path, **kw):
    base = dict(set=str(path), engine="claude_cli", model="sonnet", window=30, lead=3, parallel=None, system_file=None, limit_chats=0, out=None, verbose=False)
    base.update(kw); return argparse.Namespace(**base)


def run_tool(path, reader, capsys, **kw):
    asyncio.run(EV.main_async(args(path, **kw), caller=reader)); return capsys.readouterr().out


def chats_of(path):
    return json.loads(Path(path).read_text())["chats"]


# ---- the numbers of one table -----------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_found_is_the_share_of_the_helpers_marks_the_model_marked_and_right_the_share_of_the_models_marks_the_helpers_marked():
    rows = [{"gold": ("support",), "model": ("support",)}] * 6 + [{"gold": ("support",), "model": ()}] * 2 + [{"gold": (), "model": ("support",)}] * 3 + [{"gold": (), "model": ()}] * 50
    m = EV.metrics(rows, lambda g: "support" in g, lambda x: "support" in x)
    assert (m["gold"], m["model"], m["tp"], m["fp"], m["fn"]) == (8, 9, 6, 3, 2) and m["found"] == 6 / 8 and m["right"] == 6 / 9 and m["f1"] == pytest.approx(2 * 6 / (2 * 6 + 3 + 2))
    none = EV.metrics([{"gold": (), "model": ()}], lambda g: "support" in g, lambda x: "support" in x)
    assert none["found"] is None and none["right"] is None and none["f1"] is None


def test_the_groups_are_the_five_care_tags_together_the_failures_together_and_distress():
    rows = [{"gold": ("concern",), "model": ("support",)}, {"gold": ("failure:mock",), "model": ("failure:minimize",)}, {"gold": ("distress", "recognition"), "model": ("distress",)}, {"gold": (), "model": ("failure:dismiss",)}]
    _tags, groups = EV.table(rows)
    assert (groups["care"]["tp"], groups["care"]["fn"], groups["care"]["fp"]) == (1, 1, 0) and (groups["failure"]["tp"], groups["failure"]["fp"], groups["failure"]["fn"]) == (1, 1, 0) and groups["distress"]["tp"] == 1 and groups["distress"]["fn"] == 0


# ---- a perfect reader ----------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["sample_fixture", "dev"])
def test_a_perfect_reader_has_found_and_right_at_100_for_every_tag_and_group_and_the_pairing_agrees(name, capsys):
    path = SETS / f"{name}.json"; chats = chats_of(path); reader = GoldReader(chats)
    out = run_tool(path, reader, capsys); log = EV.parse_log(out)
    assert reader.calls >= len(chats) and "0 windows failed" in out and f"prompt {E.prompt_sha()}" in out
    for g in EV.GROUPS: assert (log[g]["found"], log[g]["right"]) == (100, 100), g
    gold_marks = {t: sum(1 for c in chats for m in c["messages"] if t in m["gold"]) for t in R.TAGS}
    tags = EV.table([{"gold": R.clean_tags(m["gold"]), "model": R.clean_tags(m["gold"])} for c in chats for m in c["messages"]])[0]
    for t in R.TAGS:
        if gold_marks[t]: assert (tags[t]["found"], tags[t]["right"]) == (1.0, 1.0), t
        else: assert tags[t]["found"] is None and tags[t]["right"] is None, t
    moments = re.search(r"moments marked by the helpers: (\d+); the same outcome from the model's tags: (\d+)", out)
    assert moments and moments.group(1) == moments.group(2) and int(moments.group(1)) == sum(1 for c in chats for m in c["messages"] if "distress" in m["gold"]) > 0


def test_the_fixture_is_flagged_as_a_fixture_and_is_small():
    d = json.loads((SETS / "sample_fixture.json").read_text())
    assert "fixture" in d["set"] and "FIXTURE" in d["note"] and len(d["chats"]) == 2 and sum(len(c["messages"]) for c in d["chats"]) == 16
    for c in d["chats"]:
        for m in c["messages"]:
            assert set(m["votes"]) == set(R.TAGS) and all(t in R.TAGS for t in m["gold"]) and set(m["gold"]) == {t for t, v in m["votes"].items() if v >= 2} and len(m["by"]) == 3


def test_a_reader_that_is_wrong_does_not_get_100(capsys):
    path = SETS / "sample_fixture.json"; log = EV.parse_log(run_tool(path, GoldReader(chats_of(path), wrong=True), capsys))
    assert log["care"]["found"] < 100 and log["distress"]["found"] == 0 and (log["care"]["right"] or 0) < 100


def test_a_message_the_ai_did_not_read_is_not_counted_and_a_failed_window_is_said(capsys):
    path = SETS / "sample_fixture.json"; chats = chats_of(path)
    out = run_tool(path, GoldReader(chats, blind={4}), capsys)
    assert "14 messages counted (2 not" in out                          # message 4 of both chats
    out = run_tool(path, PretendModel(fail={"empathy": LlmError("claude_cli_timeout")}), capsys)
    assert "0 messages counted" in out and "2 windows failed {'timeout': 2}" in out


def test_the_pairing_of_the_model_is_unclear_where_it_could_not_read(capsys):
    path = SETS / "sample_fixture.json"; chats = chats_of(path)
    out = run_tool(path, GoldReader(chats, blind={4, 6, 8}), capsys)                       # every reply to the second moment of each chat was not read: the pairing says "unclear", the helpers' says care or failure
    m = re.search(r"moments marked by the helpers: (\d+); the same outcome from the model's tags: (\d+)", out); assert m and int(m.group(2)) < int(m.group(1))


def test_the_flags_of_the_tool_are_those_of_the_tracks_tool_and_the_windows_flag_is_the_window(monkeypatch, capsys):
    chats = chats_of(SETS / "sample_fixture.json"); reader = GoldReader(chats)
    monkeypatch.setattr(EV.callers, "make_caller", lambda key: reader)
    assert EV.main([str(SETS / "sample_fixture.json"), "--engine", "claude_cli", "--model", "sonnet", "--windows", "5", "--lead", "1", "--parallel", "1", "-v"]) == 0
    out = capsys.readouterr().out
    assert "window 5, lead 1, 1 calls at once" in out and reader.calls == 4                 # 8 messages a chat in windows of 5: 2 each


def test_out_writes_every_message_with_its_tags_and_the_pairing(tmp_path, capsys):
    path = SETS / "sample_fixture.json"; dest = tmp_path / "r.json"
    run_tool(path, GoldReader(chats_of(path)), capsys, out=str(dest)); d = json.loads(dest.read_text())
    assert d["prompt"] == E.prompt_sha() and len(d["rows"]) == 16 and d["pairing"]["moments"] == d["pairing"]["same"] and all(set(r) >= {"chat", "n", "text", "gold", "model"} for r in d["rows"])


def test_the_helpers_agreement_is_worked_out_from_the_three_labelers(capsys):
    h = EV.helper_agreement(chats_of(SETS / "sample_fixture.json"))
    assert set(h) == set(EV.GROUPS) and all(0 <= v <= 1 for v in h.values()) and h["care"] < 1                      # message 6 of the first chat was marked by one helper in three
    assert EV.helper_agreement([{"messages": [{"gold": [], "by": []}]}]) is None


# ---- the log ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_log_is_read_back_into_the_figures_the_table_holds(capsys):
    path = SETS / "dev.json"; chats = chats_of(path)
    log = EV.parse_log(run_tool(path, GoldReader(chats), capsys))
    assert log["set"] == "dev" and (log["engine"], log["model"]) == ("claude_cli", "sonnet") and log["prompt"] == E.prompt_sha() and set(log) >= set(EV.GROUPS) | {"tags", "helpers"}
    assert all(v["of"] >= R.MIN_PER_TAG for v in log["tags"].values()) and set(log["helpers"]) == set(EV.GROUPS)


def test_a_text_that_is_no_log_is_refused():
    for bad in ("", "nothing here", "dev: 16 chats, 872 messages; engine claude_cli sonnet; window 30, lead 3, 3 calls at once; prompt abc\n"):
        with pytest.raises(ValueError): EV.parse_log(bad)


def test_the_tool_never_reads_a_file_but_the_set_and_the_prompt_it_is_given():
    src = (Path(__file__).resolve().parent / "empathy_ai_eval.py").read_text()
    assert src.count("read_text(") == 3 and src.count("write_text(") == 1 and "open(" not in src
