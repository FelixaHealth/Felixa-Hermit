"""How well the AI's rung labels agree with a person's, on the made-up set (tests/dem_rung_set.py). Agreement on a SMALL set, never accuracy. Run it with a real caller yourself (made-up text only):
    python tests/dem_rung_eval.py ollama MODEL            or      python tests/dem_rung_eval.py claude_cli MODEL --consent
Nothing is stored. Per rung: agreed, missed, extra (the AI gave a rung the person did not); `trap_false_alarms`: rungs on messages the person labelled with none; `not_read`: messages the AI did not read."""
import asyncio, sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
from ptb_app import callers, dem_ai, escalation_ai  # noqa: E402
from dem_rung_set import CHATS  # noqa: E402


def prepared_of(chat):
    return [{"i": i + 1, "speaker": s, "label": s, "text": t, "hand": False, "pasted": False, "contact": False, "block": False} for i, (s, t, _) in enumerate(chat)]


async def run(caller, model: str = "m", chats=CHATS) -> dict:
    agreed, missed, extra = Counter(), Counter(), Counter(); traps = 0; not_read = 0; total = 0; guard = lambda *a: caller(*a)
    for name, chat in chats.items():
        prep = prepared_of(chat); wins = escalation_ai.make_windows(prep, size=30, lead=3, budget=14000); got: dict[int, set] = {}; read: set = set()
        for w in wins:
            res, reason, code, _ = await dem_ai.ask_window(prep, w, caller, model, dem_ai.system_prompt())
            if res is None: continue
            read |= res["read"]
            for c in res["candidates"]: got.setdefault(c["n"], set()).add(c["rung"])
        for i, (_, _, want) in enumerate(chat, 1):
            total += 1
            if i not in read: not_read += 1; continue
            want, have = set(want), got.get(i, set())
            for r in want & have: agreed[r] += 1
            for r in want - have: missed[r] += 1
            for r in have - want: extra[r] += 1
            if not want and have: traps += 1
    rungs = {r: {"agreed": agreed[r], "missed": missed[r], "extra": extra[r]} for r in dem_ai.RUNGS}
    return {"messages": total, "not_read": not_read, "rungs": rungs, "trap_false_alarms": traps, "note": "agreement on a small made-up set, not accuracy"}


if __name__ == "__main__":
    engine, model = sys.argv[1], sys.argv[2]
    if engine == "claude_cli" and "--consent" not in sys.argv: sys.exit("The Claude login sends the text to Anthropic. These are made-up texts; add --consent to say that is fine.")
    print(asyncio.run(run(callers.make_caller(engine), model)))
