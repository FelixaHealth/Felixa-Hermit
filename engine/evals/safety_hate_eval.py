"""Measures the violence and hate reading on the labelled set (evals/safety_hate_set.py) with a local Ollama model, through the same code the app uses (ptb_app.safety_ai.read, the hate pass with its second reading).
Run:  python evals/safety_hate_eval.py qwen2.5:14b [qwen2.5:32b ...]      (needs Ollama; the messages are made up). Prints precision and recall of black flags at message level, with a 95% bound, and what went wrong."""
import asyncio, math, random, sys
sys.path.insert(0, __file__.rsplit("/evals/", 1)[0] + "/server"); sys.path.insert(0, __file__.rsplit("/", 1)[0])
from ptb_app import callers, safety_ai
from safety_hate_set import B, N

def chats(seed=11, size=20):
    items = [(t, True) for t in B] + [(t, False) for t in N]; random.Random(seed).shuffle(items)
    return [items[i:i + size] for i in range(0, len(items), size)]

def upper95(k, n):                      # the highest rate the data cannot rule out when k of n went wrong (rule of three for 0; Wilson for the rest)
    if n == 0: return 1.0
    p = k / n; z = 1.96; d = 1 + z * z / n
    return min(1.0, (p + z * z / (2 * n) + z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / d)

async def run(model):
    tp = fp = fn = tn = 0; wrong = []
    for items in chats():
        prepared = [{"i": k + 1, "label": f"P{1 + k % 3}", "text": t, "t": 1000.0 + 60 * k, "hand": False, "contact": False, "pasted": False, "block": False} for k, (t, _) in enumerate(items)]
        res = await safety_ai.read(prepared, callers.OllamaCaller(num_ctx=8192, num_predict=900), model, None, ["hate"])
        flagged = {h["n"] for h in res["held"]}
        for k, (t, pos) in enumerate(items):
            f = (k + 1) in flagged
            if pos and f: tp += 1
            elif pos: fn += 1; wrong.append(("missed", t))
            elif f: fp += 1; wrong.append(("false black flag", t))
            else: tn += 1
    return tp, fp, fn, tn, wrong

if __name__ == "__main__":
    for model in sys.argv[1:] or ["qwen2.5:14b"]:
        tp, fp, fn, tn, wrong = asyncio.run(run(model))
        print(f"{model}: black flags found {tp} of {tp + fn} (recall {tp / max(1, tp + fn):.0%}); false black flags {fp} of {fp + tn} harmless (95% sure the false rate is below {upper95(fp, fp + tn):.0%}); precision {tp / max(1, tp + fp):.0%}")
        for kind, t in wrong: print(f"   {kind}: {t}")
