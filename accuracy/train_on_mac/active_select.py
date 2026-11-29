#!/usr/bin/env python3
"""Ranks unlabelled chats by expected learning value and writes a Teach queue (the format accuracy/teach_queue.py and owner-dashboard/teach_ingest.py load).

  python3 active_select.py pool.json --model qwen2.5:7b --samples 5 --k 100 --out queue.jsonl [--other engine_preds.json] [--exclude teach_train.jsonl teach_heldout.jsonl]

pool.json is {id: {"messages": [{"who","text"}]}} (the harness sample format) or JSONL rows {"id","messages"}.
Score of a chat (0 to 1, weights in --weights "dis,other,rare"; default 0.5,0.2,0.3):
  dis    self-consistency disagreement: N sampled answers at temperature 0.7; mean normalised entropy of the T, I and E positions and of the Toxic SET
         (an unreadable answer is its own value). 0 = all samples agree, 1 = all different.
  other  share of marks (T, I, E, B, Toxic set, High Risk set) where the model's modal answer differs from the other reader's marks (engine or second reader), when given.
  rare   1 - share of the pool in the same stratum (worst stage reached, High Risk yes/no, group size), times --boost (default 1.5, capped at 1) for S3, S4 and High Risk candidates.
Diversity: picks go greedily; a chat's gain is score x (1 - its highest MinHash similarity to a chat already picked). Exact copies (normalised text hash) are dropped,
as are chats whose similarity is at or above --dup (default 0.8) and chats already in the --exclude files.
Each queue item carries "reason" (plain words, no chat text) and "score". Reader a = the model's majority answer, reader b = the other reader, else the most different sample, else blank."""
import argparse, hashlib, json, math, os, re, sys
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C, aggregate as A

TIE3 = ("T", "I", "E")
MAX_MSGS = 60          # a Teach item has 2 to 60 messages
N_HASH = 64


# ---- pool
def load_pool(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        txt = f.read()
    try:
        d = json.loads(txt)
        if isinstance(d, dict):
            return {k: {"messages": v["messages"]} for k, v in d.items()}
        rows = d
    except ValueError:
        rows = [json.loads(x) for x in txt.splitlines() if x.strip()]
    return {r["id"]: {"messages": r["messages"]} for r in rows}


# ---- scores
def norm_entropy(values: list) -> float:
    n = len(values)
    if n < 2:
        return 0.0
    h = -sum(c / n * math.log(c / n) for c in Counter(values).values())
    return h / math.log(n)


def disagreement(samples: list) -> tuple:
    """-> (score, detail). samples are marks dicts or None (unreadable)."""
    if len(samples) < 2:
        return 0.0, {}
    det = {k: norm_entropy([("bad" if m is None else m.get(k)) for m in samples]) for k in TIE3}
    det["toxic"] = norm_entropy([("bad" if m is None else tuple(m.get("tox") or [])) for m in samples])
    return sum(det.values()) / len(det), det


def other_difference(a: dict, b: dict) -> float:
    fields = [a.get(k) != b.get(k) for k in ("T", "I", "E", "B")] + [sorted(a.get(k) or []) != sorted(b.get(k) or []) for k in ("tox", "hr")]
    return sum(fields) / len(fields)


def stage_of(m: dict) -> int:
    return 4 if m.get("B") is not None else 3 if m.get("E") is not None else 2 if m.get("I") is not None else 1 if m.get("T") is not None else 0


def stratum(m: dict, n_who: int) -> tuple:
    return (stage_of(m), bool(m.get("hr")), "2" if n_who <= 2 else "3" if n_who == 3 else "4+")


def minhash(messages: list) -> tuple:
    words = C.norm_text(messages).split()
    toks = set(words) | {a + " " + b for a, b in zip(words, words[1:])}
    if not toks:
        return (0,) * N_HASH
    return tuple(min(int(hashlib.sha256(f"{i}|{t}".encode()).hexdigest()[:8], 16) for t in toks) for i in range(N_HASH))


def similarity(a: tuple, b: tuple) -> float:
    return sum(x == y for x, y in zip(a, b)) / N_HASH


def stages_from_marks(m: dict, n: int) -> list:
    return [4 if m.get("B") is not None and i >= m["B"] else 3 if m.get("E") is not None and i >= m["E"] else 2 if m.get("I") is not None and i >= m["I"]
            else 1 if m.get("T") is not None and i >= m["T"] else 0 for i in range(n)]


def teach_marks(m: dict) -> dict:
    """Only what the Teach store keeps: T, I, E, B (0-based), tox, hr, de."""
    out = {k: m[k] for k in ("T", "I", "E", "B") if m.get(k) is not None}
    for k in ("tox", "hr", "de"):
        out[k] = sorted(set(m.get(k) or []))
    return out


# ---- ranking
def rank(pool: dict, samples: dict, other: dict | None = None, k: int = 100, weights=(0.5, 0.2, 0.3), boost: float = 1.5, dup: float = 0.8, exclude_hashes=frozenset(), exclude_ids=frozenset()) -> list:
    """pool {id: {messages}}, samples {id: [marks|None, ...]}, other {id: marks}. Returns picks [{id, score, reason, modal}] in pick order. Pure and deterministic."""
    seen, cand = set(exclude_hashes), []
    for iid in sorted(pool):
        msgs = pool[iid]["messages"]
        if iid in exclude_ids or not 2 <= len(msgs) <= MAX_MSGS or iid not in samples:
            continue
        h = C.text_hash(msgs)
        if h in seen:
            continue
        seen.add(h)
        ok = [s for s in samples[iid] if s is not None]
        modal = {**A.majority_consensus(ok, len(msgs), "tie")[0], **A.majority_consensus(ok, len(msgs), "th")[0]} if ok else {}
        any_hr = any(s.get("hr") for s in ok) or bool((other or {}).get(iid, {}).get("hr"))
        dis, det = disagreement(samples[iid])
        od = other_difference(modal, other[iid]) if other and iid in other else None
        cand.append({"id": iid, "messages": msgs, "modal": modal, "dis": dis, "det": det, "other": od, "any_hr": any_hr,
                     "stage": max(stage_of(modal), stage_of(other[iid]) if other and iid in other else 0, max((stage_of(s) for s in ok), default=0)),
                     "n_who": len({m.get("who") for m in msgs}), "sig": minhash(msgs)})
    strata = Counter((c["stage"], c["any_hr"] or bool(c["modal"].get("hr")), "2" if c["n_who"] <= 2 else "3" if c["n_who"] == 3 else "4+") for c in cand)
    for c in cand:
        key = (c["stage"], c["any_hr"] or bool(c["modal"].get("hr")), "2" if c["n_who"] <= 2 else "3" if c["n_who"] == 3 else "4+")
        c["rare"] = 1 - strata[key] / len(cand)
        c["rare_hit"] = c["stage"] >= 3 or key[1]
        r = min(1.0, c["rare"] * (boost if c["rare_hit"] else 1.0))
        wd, wo, wr = weights
        parts = [(wd, c["dis"])] + ([(wo, c["other"])] if c["other"] is not None else []) + [(wr, r)]
        c["score"] = sum(w * v for w, v in parts) / sum(w for w, _ in parts)
    picks, left = [], list(cand)
    while left and len(picks) < k:
        best, best_gain, best_sim = None, -1.0, 0.0
        for c in left:
            sim = max((similarity(c["sig"], p["sig"]) for p in picks), default=0.0)
            gain = c["score"] * (1 - sim)
            if sim < dup and (gain > best_gain or (gain == best_gain and best is not None and c["id"] < best["id"])):
                best, best_gain, best_sim = c, gain, sim
        if best is None:
            break
        left = [c for c in left if c is not best and similarity(c["sig"], best["sig"]) < dup]
        best["reason"] = reason(best, best_sim)
        best["gain"] = best_gain
        picks.append(best)
    return [{"id": c["id"], "score": round(c["score"], 4), "reason": c["reason"], "modal": c["modal"], "sig": c["sig"]} for c in picks]


def reason(c: dict, sim: float) -> str:
    bits = []
    hot = sorted(((v, k) for k, v in c["det"].items() if v > 0.3), reverse=True)
    if hot:
        bits.append("samples disagree on " + ", ".join(k for _, k in hot))
    if c["other"]:
        bits.append(f"the other reader differs on {c['other']:.0%} of marks")
    if c["rare_hit"]:
        bits.append("rare: " + ("High Risk candidate" if c["any_hr"] or c["modal"].get("hr") else f"reaches S{c['stage']}"))
    elif c["rare"] > 0.8:
        bits.append("rare stratum")
    bits.append(f"diversity: most similar pick {sim:.2f}")
    return "; ".join(bits)


# ---- model sampling and output
def sample_answers(pool: dict, client, n: int, temperature: float = 0.7) -> dict:
    from marks_task import parse_answer
    out = {}
    for iid in sorted(pool):
        msgs = pool[iid]["messages"]
        res = []
        for _ in range(n):
            try:
                res.append(parse_answer(client(msgs, temperature), len(msgs)))
            except Exception:
                res.append(None)
        out[iid] = res
    return out


def queue_item(iid: str, msgs: list, a: dict, b: dict, reader_a: str, reader_b: str, source: str, consent: bool, reason_text: str, score: float,
               pattern: str | None = None) -> dict:
    """One item in the exact shape teach_queue.build produces and /api/teach/items takes (plus reason and score, which the loader ignores)."""
    n = len(msgs)
    it = {"id": iid, "source": source, "consent": consent, "reader_a": reader_a, "reader_b": reader_b, "a": teach_marks(a), "b": teach_marks(b),
          "stages": stages_from_marks(a, n), "messages": [{"who": m.get("who", "?"), "text": m.get("text", ""), "t": m.get("t", "")} for m in msgs],
          "reason": reason_text, "score": score}
    if pattern:
        it["pattern"] = pattern
    return it


def build_queue(pool: dict, picks: list, samples: dict, other: dict | None, source: str, consent: bool, prefix: str, reader_a: str = "ollama-vote") -> list:
    out = []
    for p in picks:
        iid, a = p["id"], p["modal"]
        if other and iid in other:
            b, rb = other[iid], "other"
        else:
            ok = [s for s in samples[iid] if s is not None]
            far = max(ok, key=lambda s: (other_difference(a, s), json.dumps(s, sort_keys=True)), default=None)
            b, rb = (far, "ollama-alt") if far is not None and other_difference(a, far) > 0 else ({}, "blank")
        out.append(queue_item(f"{prefix}{iid}", pool[iid]["messages"], a, b, reader_a, rb, source, consent, p["reason"], p["score"]))
    return out


def run(pool: dict, client, n_samples: int = 5, k: int = 100, other: dict | None = None, source: str = "sample", consent: bool = False, prefix: str = "",
        weights=(0.5, 0.2, 0.3), exclude_rows=(), boost: float = 1.5, dup: float = 0.8) -> list:
    ex_ids = {r["id"] for r in exclude_rows}
    ex_hash = {C.text_hash(r["messages"]) for r in exclude_rows}
    samples = sample_answers(pool, client, n_samples)
    picks = rank(pool, samples, other, k, weights, boost, dup, ex_hash, ex_ids)
    return build_queue(pool, picks, samples, other, source, consent, prefix)


if __name__ == "__main__":
    import eval_report as ER
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pool"); ap.add_argument("--model", required=True); ap.add_argument("--url", default="http://127.0.0.1:11434")
    ap.add_argument("--samples", type=int, default=5); ap.add_argument("--k", type=int, default=100); ap.add_argument("--other")
    ap.add_argument("--exclude", nargs="*", default=[]); ap.add_argument("--weights", default="0.5,0.2,0.3"); ap.add_argument("--boost", type=float, default=1.5)
    ap.add_argument("--dup", type=float, default=0.8); ap.add_argument("--source", default="sample", choices=["sample", "real"]); ap.add_argument("--consent", action="store_true")
    ap.add_argument("--prefix", default=""); ap.add_argument("--out", default="queue.jsonl"); ap.add_argument("--as-json", action="store_true", help="write one JSON array (the shape teach_queue.py writes)")
    o = ap.parse_args()
    other = None
    if o.other:
        other = {k: C.marks_from_stages(v.get("fem") or [], v.get("tox") or [], v.get("hr") or []) for k, v in json.load(open(o.other)).items() if v}
    q = run(load_pool(o.pool), ER.ollama_client(o.url, o.model), o.samples, o.k, other, o.source, o.consent, o.prefix, tuple(float(x) for x in o.weights.split(",")),
            [r for p in o.exclude for r in C.read_jsonl(p)], o.boost, o.dup)
    if o.as_json:
        json.dump(q, open(o.out, "w"), indent=1)
    else:
        C.write_jsonl(o.out, q)
    print(f"{len(q)} chats picked, wrote {o.out}")
    for it in q[:10]:
        print(" ", it["id"], it["score"], it["reason"])
