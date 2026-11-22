"""The vendored engine gives the same answers as the source engine in the Felixa PTB worktree (when it is there), and a pinned set of flags either way."""
import importlib, importlib.util, json, sys, types
from pathlib import Path

import pytest

from ptb_app import parsing, pipeline
from ptb_app.engine import ptb_catalogue, ptb_specs

SRC = Path("/Users/felixa/Documents/GitHub/Felixa-ptb/backend")
SAMPLE = Path(pipeline.__file__).parent / "sample_chat.txt"


def sample_messages():
    p = parsing.parse(SAMPLE.read_bytes(), "s.txt")
    return [dict(m, n=i) for i, m in enumerate(p.messages, 1)]


def test_sample_has_forty_ish_messages_three_people_and_a_handoff():
    msgs = sample_messages()
    assert 36 <= len(msgs) <= 44 and len({m["who"] for m in msgs}) == 3
    assert sum(1 for m in pipeline.prepare(msgs) if m["hand"]) == 1


def test_pinned_careful_flags_on_sample():
    r = pipeline.run(sample_messages(), dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="careful", engine={"key": "rules"}, context={"key": "general", "areas": []}))
    got = sorted((f["behaviour"]["id"], f["actor"], f["target"], f["risk"]["level"]) for f in r["flags"])
    assert got == [("C02", "Marcus", "Dana", 2), ("C07", "Marcus", "Priya", 3), ("F01", "Marcus", "Priya", 3), ("F06", "Marcus", "Priya", 3), ("F12", "Marcus", "Priya", 3),
                   ("I01", "Marcus", "Priya", 3), ("N01", "Marcus", "Priya", 2)]


def test_vendored_data_hashes_match_manifest():
    assert ptb_catalogue.load().behaviours and len(ptb_specs.load()) == 131 and ptb_specs.load().complete


def _load_source():
    """The source engine imported by path as a package of its own, without running backend/__init__.py and without writing bytecode into that folder."""
    sys.dont_write_bytecode = True
    pkg = types.ModuleType("felixa_src"); pkg.__path__ = [str(SRC)]; sys.modules["felixa_src"] = pkg
    mods = {}
    for n in ("be_acts", "be_stance", "org_signals", "ptb_boundary", "ptb_catalogue", "ptb_config", "ptb_cues", "ptb_engine", "ptb_specs", "ptb_types"):
        mods[n] = importlib.import_module(f"felixa_src.{n}")
    return mods


@pytest.mark.skipif(not SRC.is_dir(), reason="source worktree not present")
def test_same_input_hash_and_same_flags_as_source_engine():
    src = _load_source(); msgs = sample_messages()
    mine_prepared = pipeline.prepare(msgs)
    recs, res = pipeline.analyse_engine(mine_prepared, {}, False)

    # the same reading steps, written against the source modules
    labels = {}; ep, n, prev = 1, 0, None; prepared = []
    for m in msgs:
        t = m["t"]
        if prev is not None and t is not None and t - prev > pipeline.EPISODE_GAP_S: ep += 1; n = 0
        if t is not None: prev = t
        n += 1
        feat = dict(src["be_acts"].features_of(m["text"])); feat["sig"] = src["org_signals"].signals_in(m["text"])
        scr = src["ptb_boundary"].screen(m["text"], feat)
        prepared.append(dict(i=m["n"], label=labels.setdefault(m["who"], f"P{len(labels) + 1}"), ep=ep, n=n, t=t, feat=feat, hand=scr.handoff, rules=() if scr.handoff else src["ptb_cues"].read_rules(m["text"]),
                             xacts=() if scr.handoff else src["ptb_cues"].read_acts(m["text"], feat)))
    people = {}
    for m in prepared: people.setdefault(m["ep"], set()).add(m["label"])
    T = src["ptb_types"]; srecs = []
    for k, m in enumerate(prepared):
        base = dict(seq=k, ep=m["ep"], n=m["n"], sp=m["label"], ev=m["i"], t=m["t"], group=len(people[m["ep"]]) >= 3, minor=m["feat"].get("ag") == "stated_minor")
        if m["hand"]: srecs.append(T.MsgRecord(status="handoff", **base)); continue
        kept, gate_ids = src["ptb_cues"].gate(src["ptb_cues"].merge(m["rules"], ()), m["feat"])
        a, sg, _ = src["be_stance"].gate(dict(m["feat"]), set(m["feat"].get("acts") or ()), set(m["feat"].get("sig") or ()))
        a = src["be_acts"].sanitize(a, m["feat"].get("actq") or (), sg)
        a = frozenset(x for x in a if x not in src["ptb_engine"].HANDOFF_ACTS)
        srecs.append(T.MsgRecord(status="ok", cues=tuple(kept), acts=src["ptb_cues"].join_acts(a, m["xacts"]), sigs=frozenset(sg), gates=frozenset(gate_ids), **base))
    sres = src["ptb_engine"].analyse_batch(srecs, src["ptb_specs"].load(), src["ptb_catalogue"].load())

    assert res.input_hash == sres.input_hash
    assert json.dumps(res.flags, sort_keys=True, default=str) == json.dumps(sres.flags, sort_keys=True, default=str)
    assert res.versions == sres.versions and res.versions_hash == sres.versions_hash
    assert len(res.flags) > 0
