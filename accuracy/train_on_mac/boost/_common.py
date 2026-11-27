"""Shared helpers for the boost package. Pure python, no network, no model.

Item shape used everywhere (marks are 0-based, like build_dataset.py and eval_marks.py):
  {"id": str, "messages": [{"who": "P1", "text": "..."}], "marks": {T, I, E, B, I_more, E_more, tox, hr, de},
   "source": "gold" | "silver:teacher" | "aug:...", "held_out": False}
People are masked P1, P2 in the data. Nothing in this package logs chat text."""
import hashlib, json, math, os, sys

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # accuracy/train_on_mac
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)
from marks_task import SYSTEM, format_chat, to_answer, parse_answer, in_order     # noqa: E402,F401

POS_KEYS = ("T", "I", "E", "B")
SET_KEYS = ("tox", "hr", "de")


class HeldOutError(ValueError):
    """A held-out item reached a tool that must never see one."""


def refuse_held_out(item: dict) -> None:
    if item.get("held_out"):
        raise HeldOutError("a held-out item is never labelled, augmented, mined or trained on")


def text_hash(messages: list[dict], salt: str = "") -> str:
    """Stable hash of the chat text (speaker and text), so the same chat is found again under another id."""
    h = hashlib.sha256(salt.encode())
    for m in messages:
        h.update(b"\x1f" + str(m.get("who", "")).encode() + b"\x1e" + str(m.get("text", "")).encode())
    return h.hexdigest()


def clean_marks(marks: dict) -> dict:
    """Copy of the marks with sorted, de-duplicated lists and no empty *_more."""
    out = {k: marks[k] for k in POS_KEYS if marks.get(k) is not None}
    for k in ("T", "I", "E", "B"):
        if marks.get(k + "_more"):
            out[k + "_more"] = sorted(set(marks[k + "_more"]))
    for k in SET_KEYS:
        out[k] = sorted(set(marks.get(k) or []))
    return out


def valid_marks(marks: dict, n: int) -> bool:
    """Every position inside the chat and the T, I, E, B order kept."""
    pos = [marks[k] for k in POS_KEYS if marks.get(k) is not None]
    pos += [x for k in ("T", "I", "E", "B") for x in marks.get(k + "_more", [])] + [x for k in SET_KEYS for x in marks.get(k, [])]
    if any((not isinstance(x, int)) or isinstance(x, bool) or not 0 <= x < n for x in pos):
        return False
    return in_order(marks)


def to_example(item: dict) -> dict:
    """One mlx-lm chat-format training row, built exactly like build_dataset.example."""
    return {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": format_chat(item["messages"])},
                         {"role": "assistant", "content": to_answer(item["marks"])}]}


def read_jsonl(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def write_jsonl(path: str, rows: list[dict]) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


def median_low(xs: list) -> int:
    s = sorted(xs)
    return s[(len(s) - 1) // 2]


def cohen_kappa(a: list, b: list) -> float | None:
    """Cohen's kappa for two equally long label lists. None when it is undefined (no items, or both always say one thing)."""
    n = len(a)
    if n == 0 or n != len(b):
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    labels = set(a) | set(b)
    pe = sum((a.count(l) / n) * (b.count(l) / n) for l in labels)
    if math.isclose(pe, 1.0):
        return None
    return (po - pe) / (1 - pe)


def message_codes(marks: dict, n: int) -> list[str]:
    """One label per message, so two answers can be compared with kappa: which marks sit on it."""
    codes = []
    for i in range(n):
        c = [k for k in POS_KEYS if marks.get(k) == i]
        c += [k for k in ("I", "E") if i in marks.get(k + "_more", [])]
        c += [k for k in SET_KEYS if i in marks.get(k, [])]
        codes.append("+".join(sorted(set(c))) or "-")
    return codes
