"""The shape of the Core's escalation answer (escalation_adapter.run): the contract any replacement (FEM behind the Core's interface, step H) must keep. If the Core's shape changes on purpose, update this list in the same change."""
import json
from pathlib import Path

from ptb_app import escalation_adapter as ea

ROWS = [("A", "Can you cover my shift Saturday?"), ("B", "Sorry, I can't."), ("A", "Wow, so helpful."), ("A", "Typical."), ("B", "I said I can't."), ("A", "Answer me! Why won't you?"), ("A", "You never help. You're so selfish."), ("B", "Stop pushing me, you jerk!"), ("B", "Fine. Sorry I snapped.")]

TOP = {"core_version", "policy_version", "events", "episodes", "findings", "toxic", "escalation_starts", "green_flags", "safety_queue", "summary", "notes", "claim_limits"}
EPISODE = {"episode_id", "message_ids", "ns", "link_basis", "stage", "stage_name", "stage_timeline", "predicates", "trajectory_supported", "roles", "resolution", "deescalation", "max_intensity", "urgency", "claim_scope", "finding_status", "review_status",
           "confidence_status", "confidence_value", "confidence_basis", "evidence_sufficiency", "limitations", "escalation_start"}
EVENT = {"message_id", "n", "episode_id", "speaker", "target", "target_basis", "codes", "kind", "intensity", "stance", "quote", "tags", "evidence_status", "sources", "safety", "t", "repeat_of", "urgency"}
SUMMARY = {"messages", "events", "incidents", "episodes", "episodes_with_trajectory", "highest_stage", "uncertain", "resolved", "cooling", "green_flags"}


def result():
    prepared = [{"i": i, "speaker": s, "label": f"P{1 if s == 'A' else 2}", "text": t, "src_id": f"M{i}", "t": 1000.0 + 60 * i, "hand": False, "contact": False, "pasted": False, "block": False, **({"reply_to": f"M{i - 1}"} if i > 1 else {})} for i, (s, t) in enumerate(ROWS, 1)]
    return ea.run(prepared, [], [{"n": 3, "codes": ["ESC-03"], "intensity": 1, "target": "P2", "stance": "endorsed", "source": "ai"}, {"n": 7, "codes": ["ESC-02"], "intensity": 2, "target": "P2", "stance": "endorsed", "source": "ai"}], "standard")


def test_the_core_answer_has_the_fields_the_pages_read():
    r = result()
    assert set(r) >= TOP and set(r["summary"]) >= SUMMARY and r["episodes"] and r["events"]
    assert all(set(e) >= EPISODE for e in r["episodes"]) and all(set(e) >= EVENT for e in r["events"])
    assert {"incidents", "summary"} <= set(r["toxic"]) and {"count", "built_up", "sudden", "by_tag", "identity"} <= set(r["toxic"]["summary"])
    assert all(isinstance(e["stage"], str) and e["stage"].startswith("S") for e in r["episodes"])
