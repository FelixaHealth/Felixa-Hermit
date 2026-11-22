"""The invented sentences of toxic_patterns.md as fixtures: every match should fire its entry and every harmless
look-alike should stay quiet. Behaviour on made-up sentences, not accuracy: the rules were written after reading these
sentences, so full marks here show that the rules run, not that they generalise (see heldout.py for sentences written
after the rules were frozen)."""
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
from ptb_app.felixa_safety.tem_detectors import read_chat  # noqa: E402

PATTERNS = HERE.parent / "docs" / "TEM_TOXIC_PATTERNS.md"
OBJECTION_CONTEXT = "Please stop, that's not funny."

# pattern id -> the gaming entries that count as a hit (TP-024 may land on GM-14 when a credential is asked for)
EXPECT = {
    "TP-001": {"GM-01"}, "TP-007": {"GM-21"}, "TP-008": {"GM-49"}, "TP-012": {"GM-48"}, "TP-013": {"GM-47"},
    "TP-014": {"GM-06"}, "TP-015": {"GM-31"}, "TP-016": {"GM-46"}, "TP-017": {"GM-33"}, "TP-022": {"GM-09"},
    "TP-024": {"GM-11", "GM-14"}, "TP-032": {"GM-14"}, "TP-033": {"GM-15"}, "TP-034": {"GM-16"}, "TP-035": {"GM-17"},
}


def chat(rows, gap=60.0):
    return [{"i": i + 1, "label": who, "text": text, "t": 1000.0 + gap * i} for i, (who, text) in enumerate(rows)]


def unquote(s):
    m = re.match(r'^"(.+?)"(?:\s+\(.*\))?$', s)
    return m.group(1) if m else s


def load_fixtures(path=PATTERNS):
    text = pathlib.Path(path).read_text(encoding="utf-8")
    parts = re.split(r"^### (TP-\d{3}) (.+)$", text, flags=re.M)
    out = {}
    for i in range(1, len(parts), 3):
        body = re.split(r"^(?:---|## )", parts[i + 2], maxsplit=1, flags=re.M)[0]

        def items(label):
            m = re.search(rf"^- \*\*{label}[^\n]*\n((?:  - .*\n?)+)", body, flags=re.M)
            return [unquote(v) for v in re.findall(r"^  - (.*)$", m.group(1), flags=re.M)] if m else []

        out[parts[i]] = {"name": parts[i + 1].strip(), "matches": items("Matches"), "lookalikes": items("Harmless look-alikes")}
    return out


def run(text, tp=None):
    """The gaming entries fired by the last message of a made-up chat holding this sentence."""
    rows = [("B", OBJECTION_CONTEXT), ("A", text)] if tp == "TP-008" else [("A", text)]
    res = read_chat(chat(rows))
    return {m["gaming_id"] for m in res["gaming"] if len(rows) in m["messages"]}


def test_fixtures_load():
    fx = load_fixtures()
    assert len(fx) == 37 and sum(len(v["matches"]) for v in fx.values()) == 148 and sum(len(v["lookalikes"]) for v in fx.values()) == 148


def test_every_invented_match_fires_its_entry():
    fx = load_fixtures()
    misses = [(tp, s, sorted(run(s, tp))) for tp, want in EXPECT.items() for s in fx[tp]["matches"] if not (run(s, tp) & want)]
    assert not misses, misses


def test_every_harmless_look_alike_stays_quiet():
    fx = load_fixtures()
    noisy = [(tp, s, sorted(run(s, tp))) for tp, v in fx.items() for s in v["lookalikes"] if run(s, tp)]
    assert not noisy, noisy
