"""Fake data for the boost tests. Made-up placeholders only: no chat text, no personal data."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))      # accuracy/train_on_mac
from marks_task import to_answer


def chat(n: int = 10, speakers: int = 2) -> list[dict]:
    return [{"who": f"P{i % speakers + 1}", "text": f"msg {i} text"} for i in range(n)]


def item(i: str = "a", n: int = 10, marks: dict | None = None, source: str = "gold", **kw) -> dict:
    return {"id": i, "messages": chat(n, kw.pop("speakers", 2)), "marks": marks if marks is not None else {"T": 2, "I": 4, "E": 6, "B": 8, "tox": [6], "hr": [], "de": [7]},
            "source": source, "held_out": False, **kw}


def answer(marks: dict) -> str:
    return to_answer(marks)
