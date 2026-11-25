#!/usr/bin/env python3
"""Does a different instruction to the AI reader (escalation layer) give better FEM stages? Runs the engine's own escalation layer
(escalation_ai.ask_window) with the Claude login on a fixed sample of the repo's made-up chats, feeds the candidates to FEM, and scores the loud stage
against the AI consensus (silver labels). Answers are cached on disk, so a variant is paid for once. Made-up chats only: the text goes to Anthropic.
  python3 reader_prompt_eval.py ../engine  VARIANT [VARIANT ...]   (the engine's Python; variants: baseline, calibrated)"""
import asyncio, hashlib, json, os, sys, collections
root = sys.argv[1]; sys.path.insert(0, f"{root}/server"); sys.path.insert(0, f"{root}/evals/fem_ai"); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ai_eval as A
from ptb_app import callers, escalation_ai as EA, config
import fem_tune as T
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "reader_cache"); os.makedirs(CACHE, exist_ok=True)
N_TUNE, N_HELD, CONC = int(os.environ.get("N_TUNE", 40)), int(os.environ.get("N_HELD", 40)), 3
OLD_A = "Most messages show none."; NEW_A = "Many messages show none, but read every message for mild signs too."
OLD_S = "i is how strong the harm is: 0 none (a refusal or an apology), 1 clear dismissiveness, disrespect, provocation or belittling, 2 an explicit personal attack, humiliation, ridicule or coercive pressure, 3 explicit intimidation or severe targeted hostility."
NEW_S = ("i is how strong the harm is: 0 none (a refusal or an apology); 1 mild: sarcasm or a mocking tone (\"wow, so helpful\"), dismissiveness, \"you always / you never\" generalising, eye-rolling replies, provocation; "
         "2 a clear attack: a direct negative statement about the person (\"you are useless\", \"go away, troll\", \"shut up\"), name-calling, ridicule, humiliation, a hard demand or an ultimatum; 3 explicit intimidation or severe targeted hostility. "
         "A short rude reply aimed at the person is at least 2, not 1.")
def system_for(v):
    """baseline = the instruction before 2026-11-22, calibrated = the one now in escalation_ai.py (works whichever of the two the engine holds)."""
    s = EA.system_prompt().replace(OLD_A, NEW_A).replace(OLD_S, NEW_S)
    if v == "calibrated": return s
    if v == "baseline": return s.replace(NEW_A, OLD_A).replace(NEW_S, OLD_S)
    raise SystemExit("unknown variant " + v)
def pick(items, n, key):
    return sorted(items, key=lambda x: hashlib.sha256((key + x).encode()).hexdigest())[:n]
def sample():
    tune_texts = set().union(*[T.texts(T.J(c)) for _, c, _, _ in T.SETS["tune"]]); out = {"tune": [], "held": []}
    for split in ("tune", "held"):
        pool = []
        for nm, c, k, r in T.SETS[split]:
            chats = T.J(c); cons = T.J(k)["labels"]
            for e in chats["exchanges"]:
                if split == "held" and tuple(m["text"] for m in e["messages"]) in tune_texts: continue
                lab = cons.get(e["id"], {})
                if lab.get("loud") is not None and "loud" not in (lab.get("contested") or []): pool.append((nm + ":" + e["id"], e, lab["loud"]))
        # stratify by consensus stage: equal share of each stage as far as the pool allows
        by = collections.defaultdict(list)
        for p in pool: by[p[2]].append(p)
        n = N_TUNE if split == "tune" else N_HELD; per = max(1, n // max(1, len(by)))
        chosen = []
        for st in sorted(by): chosen += [by[st][i] for i in range(len(by[st]))][:0] or [x for x in pick([p[0] for p in by[st]], per, split)]
        ids = set(chosen); out[split] = [p for p in pool if p[0] in ids]
    return out
async def read_chat(variant, key, e, sem):
    f = os.path.join(CACHE, f"{variant}_{hashlib.sha256(key.encode()).hexdigest()[:16]}.json")
    if os.path.exists(f): return json.load(open(f))
    prepared = A.E.prepared_from(e["messages"]); caller = callers.make_caller("claude_cli"); model = config.CLAUDE_CLI_DEFAULT_MODEL; system = system_for(variant)
    wins = EA.make_windows(prepared, size=EA.WINDOW, lead=EA.LEAD)
    res = []; fails = 0
    async with sem:
        for w in wins:
            got, reason, code, st = await EA.ask_window(prepared, w, caller, model, system)
            if got is None: fails += 1
            else: res.append(got)
    out = {"candidates": EA.put_together(res)["candidates"] if res else [], "failed": fails, "windows": len(wins)}
    json.dump(out, open(f, "w")); return out
def score(rows):
    n = ex = w1 = over = under = fr = 0
    for loud_ai, e, out, has_R in rows:
        r = A.E.fem_read(e["messages"], None, out["candidates"]) if not out["failed"] else None
        if not r or not r["read"]: continue
        d = r["loud"] - loud_ai; n += 1; ex += d == 0; w1 += abs(d) <= 1; over += d > 0; under += d < 0
    return {"n": n, "exact": round(ex / n, 3), "within1": round(w1 / n, 3), "over": over, "under": under}
async def main(variants):
    S = sample(); print("sample:", {k: len(v) for k, v in S.items()}, "stages:", {k: dict(collections.Counter(p[2] for p in v)) for k, v in S.items()}, flush=True)
    sem = asyncio.Semaphore(CONC)
    for v in variants:
        tasks = {(sp, p[0]): asyncio.create_task(read_chat(v, v + p[0], p[1], sem)) for sp in S for p in S[sp]}
        await asyncio.gather(*tasks.values())
        for sp in ("tune", "held"):
            rows = [(p[2], p[1], tasks[(sp, p[0])].result(), None) for p in S[sp]]
            fails = sum(1 for r in rows if r[2]["failed"]); print(f"{v:12s} {sp:5s} {score(rows)}  failed chats {fails}", flush=True)
if __name__ == "__main__": asyncio.run(main(sys.argv[2:]))
