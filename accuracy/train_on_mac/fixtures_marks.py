"""Made-up fixtures for the tests. No real chat text: every message is 'item <id> line <n>' and people are P1, P2."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

_next = {"n": 0}


def make_ids(n: int, held: bool, prefix: str = "i") -> list:
    """n ids whose hash puts them in (held=True) or out of (held=False) the held-out set."""
    out, k = [], 0
    while len(out) < n:
        cand = f"{prefix}{k}"
        k += 1
        if C.held_out_id(cand) == held:
            out.append(cand)
    return out


def chat(item_id: str, n: int = 8) -> list:
    return [{"who": f"P{1 + j % 2}", "text": f"item {item_id} line {j}"} for j in range(n)]


ESC = {"tie": {"T": 1, "I": 3, "E": 5, "B": None}, "th": {"tox": [3, 5], "hr": [], "de": []}}
CALM = {"tie": {"T": None, "I": None, "E": None, "B": None}, "th": {"tox": [], "hr": [], "de": []}}
HR = {"tie": {"T": 1, "I": 3, "E": 5, "B": None}, "th": {"tox": [3], "hr": [5], "de": []}}


def rows_for(item_id: str, marks: dict, held: bool = False, source: str = "sample", n: int = 8, teacher_answers: dict | None = None) -> list:
    out = []
    for block in ("tie", "th"):
        r = {"id": item_id, "block": block, "source": source, "held_out": held, "messages": chat(item_id, n), "target": marks[block], "choice": "n",
             "readers": ["a", "b"], "reader_marks": [{}, {}], "answers": 1, "decision_ms": 1000}
        if teacher_answers:
            r["teacher_answers"] = [{"rater": k, "target": v[block]} for k, v in teacher_answers.items()]
            r["answers"] = len(teacher_answers)
        out.append(r)
    return out


def mixed_rows(n_esc: int, n_calm: int, n_hr: int, held: bool, prefix: str = "i") -> list:
    ids = make_ids(n_esc + n_calm + n_hr, held, prefix)
    rows = []
    for k, iid in enumerate(ids):
        m = ESC if k < n_esc else CALM if k < n_esc + n_calm else HR
        rows += rows_for(iid, m, held)
    return rows
