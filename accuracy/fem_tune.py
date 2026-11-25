#!/usr/bin/env python3
"""Offline replay of FEM's loud-stage rules on the repo's made-up chat sets, with the saved qwen2.5:32b reader candidates (no AI calls).
Labels are AI consensus (3 AI labellers): silver, not human. Tune on TUNE sets, report only HELD sets. Variants change FEM's rules in memory only.
  python3 fem_tune.py ../engine [variant ...]   (run with the engine's Python)"""
import json, sys, importlib, types
root = sys.argv[1] if len(sys.argv) > 1 else "../engine"; sys.path.insert(0, f"{root}/server"); sys.path.insert(0, f"{root}/evals/fem_ai")
import ai_eval as A
from ptb_app.felixa_fem import loud
D = f"{root}/evals/fem_ai/"
SETS = {"tune": [("all(100)", "chats_all", "consensus_all", "reader_all_fem2_qwen32b"), ("fresh(60)", "chats_fresh", "consensus_fresh", "reader3_fem2_qwen32b")],
        "held": [("fresh3(60)", "chats_fresh3", "consensus_fresh3", "reader4_fem2_qwen32b"), ("fresh5(70)", "chats_fresh5", "consensus_fresh5", "reader5_fem2_qwen32b")]}
J = lambda n: json.load(open(f"{D}{n}.json"))
def texts(chats): return {tuple(m["text"] for m in e["messages"]) for e in chats["exchanges"]}
def metrics(chats, cons, rd):
    b = A.benchmark(chats, cons, None, rd); o = b["overall"]["fem_ai"]; c = b["loud_confusion"]["fem_ai"]
    over = under = n = 0
    for ai, row in c.items():
        for en, k in row.items():
            d = int(en.split()[1]) - int(ai.split()[1]); n += k; over += k * (d > 0); under += k * (d < 0)
    return {"n": n, "exact": o["loud_exact"], "within1": o["loud_within_one"], "over": over, "under": under, "R1": o["R_within_one"], "R_n": o["R_labelled"], "falseR": o["false_R_flags"], "Y1": o["Y_within_one"]}
def run(label):
    out = {}
    for split, items in SETS.items():
        agg = {"n": 0, "ex": 0, "w1": 0, "over": 0, "under": 0, "falseR": 0, "Rn": 0, "R1": 0}
        per = []
        tune_texts = set().union(*[texts(J(c)) for _, c, _, _ in SETS["tune"]])
        for nm, c, k, r in items:
            chats = J(c)
            if split == "held": chats = {**chats, "exchanges": [e for e in chats["exchanges"] if tuple(m["text"] for m in e["messages"]) not in tune_texts]}   # no chat seen while tuning
            m = metrics(chats, J(k), J(r)); per.append((nm, m))
            agg["n"] += m["n"]; agg["ex"] += round(m["exact"] * m["n"]); agg["w1"] += round(m["within1"] * m["n"]); agg["over"] += m["over"]; agg["under"] += m["under"]; agg["falseR"] += m["falseR"]
            agg["Rn"] += m["R_n"] or 0; agg["R1"] += round((m["R1"] or 0) * (m["R_n"] or 0))
        out[split] = (agg, per)
    return out
def show(label, out):
    for split in ("tune", "held"):
        a, per = out[split]
        print(f"{label:34s} {split:5s} n={a['n']:3d} exact {a['ex']/a['n']:.3f} within1 {a['w1']/a['n']:.3f} over {a['over']:2d} under {a['under']:2d} falseR {a['falseR']:2d} R-point hits {a['R1']}/{a['Rn']}   " + " | ".join(f"{nm} {m['exact']:.2f}/{m['within1']:.2f}" for nm, m in per))
VARIANTS = {}
def make(clear_needed=2, groups_needed=2, threat_clear=False, mild_repeat=0, sev3_alone=False, writers_alt=False, clear_needed_two_way=None, objection_free=False, min_attackers=0):
    """A copy of loud._stage_of with switches. The defaults reproduce the engine exactly (checked first)."""
    CAMP = loud.CAMP_WRITERS
    def factory(base):
        def stage_of(evs, items, profile, objection_or_repeat):
            if not evs: return 0
            st = 1
            clear = lambda e: e["strength"] >= 2 and (set(e["signs"]) & {3, 5, 6} or (threat_clear and ("ESC-06" in e["codes"] or "threat" in e["tags"])))
            if any(clear(e) for e in evs): st = 2
            if mild_repeat and st < 2:
                cnt = {}
                for e in evs: cnt[(e["speaker"], e["target"])] = cnt.get((e["speaker"], e["target"]), 0) + 1
                if any(v >= mild_repeat for v in cnt.values()): st = 2
            if st < 2: return st
            n_clear = sum(1 for e in evs if e["strength"] >= 2) + (1 if sev3_alone and any(e["strength"] >= 3 for e in evs) else 0)
            gset0 = {it["group"] for it in items}
            need = clear_needed_two_way if (clear_needed_two_way is not None and "two-way" in gset0) else clear_needed
            if n_clear < need: return st
            gset = {it["group"] for it in items}; writers = {}
            for it in items: writers.setdefault(it["key"], set()).update(it["writers"])
            multi = any(len(w) >= 2 for w in writers.values())
            if len(gset) < groups_needed or not ("two-way" in gset or multi or (writers_alt and len({e["speaker"] for e in evs}) >= 2)): return st
            if min_attackers and len({e["speaker"] for e in evs if e["strength"] >= 2}) < min_attackers: return st
            if "objection or a repeat" in profile.s3_needs and not objection_or_repeat and not objection_free: return st
            st = 3
            by_target = {}
            for e in evs: by_target.setdefault(e["target"], set()).add(e["speaker"])
            camps = any(len(w) >= CAMP for w in by_target.values()) and any("ESC-10" in e["codes"] for e in evs)
            threats = {(e["speaker"], e["target"]) for e in evs if "ESC-06" in e["codes"] or "threat" in e["tags"]}
            both = any((b, a) in threats for a, b in threats)
            p7 = {it["pair"] for it in items if it["key"] == 7}; p8 = {it["pair"] for it in items if it["key"] == 8}
            if camps or both or (p7 & p8): st = 4
            return st
        return stage_of
    return factory
VARIANTS.update({
 "same_as_engine": make(),
 "threat_counts_as_clear": make(threat_clear=True),
 "one_clear_attack_is_enough_if_severe": make(clear_needed=2, sev3_alone=True),
 "one_group_is_enough": make(groups_needed=1),
 "two_writers_count_as_growth": make(writers_alt=True),
    "three_mild_digs_make_s2": make(mild_repeat=3),
 "one_clear_attack_reaches_s3": make(clear_needed=1),
 "two_way_needs_one_clear_attack": make(clear_needed_two_way=1),
 "s3_needs_two_attackers": make(min_attackers=2),
 "s3_needs_two_attackers_one_group_ok": make(min_attackers=2, groups_needed=1),
 "s3_without_objection_rule": make(objection_free=True),
 "two_way_one_clear_and_two_attackers": make(clear_needed_two_way=1, min_attackers=2),
})
def candidate_variant(fn):
    """Changes the reader's candidates before FEM reads them (the saved qwen32b output), e.g. a minimum strength for a code."""
    def factory(base):
        orig = A.E.fem_read
        def fem_read(msgs, profile=None, cands=(), *a, **k):
            return orig(msgs, profile, [fn(dict(c)) for c in cands] if cands else cands, *a, **k)
        A.E.fem_read = fem_read
        return base
    return factory
def _esc02_min2(c):
    if "ESC-02" in c.get("codes", []):
        for key in ("strength", "intensity"):
            if c.get(key) == 1: c[key] = 2
    return c
VARIANTS["personal_attack_is_at_least_strength_2"] = candidate_variant(_esc02_min2)
if __name__ == "__main__":
    base = loud._stage_of; ORIG_READ = A.E.fem_read; names = sys.argv[2:] or ["baseline"]
    for nm in names:
        loud._stage_of = base; A.E.fem_read = ORIG_READ
        if nm != "baseline": loud._stage_of = VARIANTS[nm](base) if nm in VARIANTS else base
        show(nm, run(nm))
