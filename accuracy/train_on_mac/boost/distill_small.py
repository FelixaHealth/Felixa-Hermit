#!/usr/bin/env python3
"""Distil a big teacher (the tuned 14B, or Claude) into a small student (Qwen2.5 3B, or 7B) for speed.

Plan
  1. Collect teacher answers on many chats: n sampled answers each (teacher_labels.py for Claude, or sample the tuned 14B through fast_infer.py with temperature > 0).
  2. `build`   turns the sampled answers into the student's training set. Where the owner has a gold label, gold wins. Held-out chats are refused.
               Soft targets: mlx-lm trains on one answer text, so "soft" means the vote shapes the data
                 consensus   one example per chat, the voted answer (hard target), chats below --min-conf dropped
                 replicate    the distinct teacher answers are each written in proportion to their vote share (up to --max-copies), so the student sees the teacher's uncertainty
                 High Risk is always the UNION of the samples in every copy (the student never learns to drop a danger).
  3. Train the student with train_speed.py (same recipe, smaller model). Gold stays last and repeated (see the strategy doc).
  4. `report`  compares student and teacher on the HELD-OUT file: exact T, I, E, High Risk recall, Toxic precision, false alarms, kappa against gold and against the human
               ceiling, latency. The gate from docs/FINETUNE_STRATEGY.md decides. Student below the gate stays a draft model (speculative decoding) or a triage model.

  python3 distill_small.py build teacher_samples.jsonl --gold teach_train_items.jsonl --out data_student/ --mode replicate --min-conf 0.6
  python3 distill_small.py report teach_heldout.jsonl --teacher teacher_answers.jsonl --student student_answers.jsonl --teacher-latency 6.1 --student-latency 1.9 --ceiling-kappa 0.8
  python3 distill_small.py plan

Nothing here has run on real models. A student can copy the teacher's blind spots and add its own."""
import argparse, hashlib, json, os, sys
from collections import Counter

try:
    from ._common import parse_answer, in_order, clean_marks, to_example, text_hash, write_jsonl, read_jsonl, refuse_held_out, cohen_kappa, message_codes, valid_marks
    from .ensemble import make_vote, vote
except ImportError:
    from _common import parse_answer, in_order, clean_marks, to_example, text_hash, write_jsonl, read_jsonl, refuse_held_out, cohen_kappa, message_codes, valid_marks
    from ensemble import make_vote, vote
from eval_marks import items_from, score                                   # existing scorer

SOURCE = "silver:distill"


def _samples_to_marks(samples: list, n: int) -> list:
    out = []
    for s in samples:
        m = s if isinstance(s, dict) or s is None else parse_answer(s, n)
        out.append(m if (m is not None and in_order(m)) else None)
    return out


def soft_targets(samples: list, n_msgs: int, mode: str = "replicate", max_copies: int = 3, min_conf: float = 0.0) -> list[tuple[dict, float]]:
    """Returns [(marks, confidence)] for one chat. Empty list when the chat is dropped (too few readable samples or confidence below min_conf)."""
    marks_list = _samples_to_marks(samples, n_msgs)
    votes = [make_vote("teacher", m, 1.0) for m in marks_list]
    res = vote(votes, n_msgs=n_msgs)
    conf = res["confidence"]["overall"]
    if not res["n_valid"] or conf < min_conf or "invalid_positions" in res["reasons"]:
        return []
    hr = res["marks"].get("hr", [])
    if mode == "consensus":
        return [(res["marks"], conf)]
    if mode != "replicate":
        raise ValueError("mode must be consensus or replicate")
    good = [m for m in marks_list if m is not None]
    key = lambda m: json.dumps(clean_marks({**m, "hr": hr}), sort_keys=True)
    counts = Counter(key(m) for m in good)
    total = sum(counts.values())
    out = []
    for k, c in counts.most_common():
        share = c / total
        copies = max(1, round(share * max_copies)) if share >= 0.2 or not out else 0
        out += [(json.loads(k), conf)] * copies
    return out[:max_copies] or [(res["marks"], conf)]


def build_student_set(rows: list[dict], gold_by_id: dict | None = None, mode: str = "replicate", min_conf: float = 0.6, max_copies: int = 3,
                      heldout_ids: set | None = None, heldout_hashes: set | None = None) -> tuple[list[dict], dict]:
    """rows: {"id", "messages", "samples": [answer text or marks dict, ...]}. Returns (items, stats). Gold items replace teacher answers for the same id."""
    gold_by_id, heldout_ids, heldout_hashes = gold_by_id or {}, set(heldout_ids or ()), set(heldout_hashes or ())
    items, stats = [], Counter()
    for r in rows:
        refuse_held_out(r)
        if r["id"] in heldout_ids or text_hash(r["messages"]) in heldout_hashes:
            stats["skipped_held_out"] += 1
            continue
        if r["id"] in gold_by_id:
            g = gold_by_id[r["id"]]
            refuse_held_out(g)
            items.append({"id": g["id"], "messages": g["messages"], "marks": g["marks"], "source": "gold", "held_out": False})
            stats["gold"] += 1
            continue
        targets = soft_targets(r.get("samples", []), len(r["messages"]), mode, max_copies, min_conf)
        if not targets:
            stats["dropped_low_confidence"] += 1
            continue
        for j, (marks, conf) in enumerate(targets):
            items.append({"id": f"{r['id']}#{j}", "parent": r["id"], "messages": r["messages"], "marks": marks, "source": SOURCE, "teacher_conf": round(conf, 4), "held_out": False})
        stats["distilled"] += 1
    return items, dict(stats)


def write_student_files(items: list[dict], out_dir: str, valid_share: float = 0.08) -> dict:
    """train.jsonl and valid.jsonl for mlx-lm. Validation holds GOLD chats only (split by id hash); silver never enters validation.
    Silver comes first and gold last, so the human labels have the final word (strategy decision 2)."""
    def is_valid(i):
        h = int(hashlib.sha256(("sv" + i.get("parent", i["id"])).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
        return h < valid_share
    valid = [i for i in items if i["source"] == "gold" and is_valid(i)]
    vids = {i["id"] for i in valid}
    silver = [i for i in items if i["source"] != "gold"]
    gold = [i for i in items if i["source"] == "gold" and i["id"] not in vids]
    if not valid and len(gold) > 1:
        valid.append(gold.pop())
    write_jsonl(os.path.join(out_dir, "train.jsonl"), [to_example(i) for i in silver + gold])
    write_jsonl(os.path.join(out_dir, "valid.jsonl"), [to_example(i) for i in valid])
    return {"train": len(silver) + len(gold), "valid": len(valid), "silver": len(silver), "gold": len(gold)}


# ---- comparison and the gate ------------------------------------------------------------------------------------------
def metrics(items: dict, answers: dict) -> dict:
    """The numbers the gate uses, from the existing scorer plus false alarms per 100 messages of gold-calm chats."""
    s = score(items, answers)
    pct = lambda a, b: None if not b else 100.0 * a / b
    calm_msgs, flagged = 0, 0
    for k, it in items.items():
        g = it["gold"]
        if g.get("_tie") and not any(g.get(x) is not None for x in "TIEB") and not g.get("tox") and not g.get("hr"):
            p = answers.get(k) or {}
            calm_msgs += len(it["messages"])
            flagged += len(set(p.get("tox", [])) | set(p.get("hr", [])))
    return {"chats": s["n"], "tie_exact": pct(s["tie_exact"], s["tie_n"]), **{x: pct(s[f"{x}_right"], s[f"{x}_n"]) for x in "TIE"},
            "hr_recall": pct(s["hr_tp"], s["hr_tp"] + s["hr_fn"]), "hr_gold": s["hr_tp"] + s["hr_fn"], "tox_precision": pct(s["tox_tp"], s["tox_tp"] + s["tox_fp"]),
            "false_alarms_per_100": None if not calm_msgs else 100.0 * flagged / calm_msgs, "bad_format": s["bad_format"], "bad_order": s["bad_order"]}


def kappa_vs_gold(items: dict, answers: dict) -> float | None:
    """Cohen's kappa over every message of every held-out chat; each message carries a code for the marks on it (T, I, E, B, tox, hr, de, or none)."""
    a, b = [], []
    for k, it in items.items():
        g = it["gold"]
        n = len(it["messages"])
        a += message_codes({**g, "T": g.get("T"), "I": g.get("I"), "E": g.get("E"), "B": g.get("B")}, n)
        b += message_codes(answers.get(k) or {}, n)
    return cohen_kappa(a, b)


def gate(cand: dict, ref: dict, min_chats: int = 30, slack: dict | None = None) -> dict:
    """The gate of docs/FINETUNE_STRATEGY.md section 7, candidate against reference (percent metrics).
    T, I and E exact do not fall; High Risk recall does not fall (NO slack, whatever `slack` says); Toxic precision does not fall; false alarms do not rise; chats >= min_chats.
    `slack` (points) loosens the non-High-Risk checks only, e.g. for a student against its teacher; a loosened gate needs the owner's say."""
    slack = slack or {}
    checks, verdict = [], "pass"
    if cand["chats"] < min_chats:
        return {"verdict": "inconclusive", "reason": f"fewer than {min_chats} held-out chats", "checks": []}
    if not ref.get("hr_gold"):
        return {"verdict": "inconclusive", "reason": "no High Risk chat in the held-out file, so recall cannot be judged", "checks": []}

    def check(name, c, r, higher_is_better=True, allow=0.0):
        if c is None or r is None:
            checks.append({"name": name, "ok": True, "note": "not measurable"}); return
        ok = (c >= r - allow) if higher_is_better else (c <= r + allow)
        checks.append({"name": name, "candidate": round(c, 2), "reference": round(r, 2), "ok": ok})
    for name in ("tie_exact", "T", "I", "E"):
        check(name, cand[name], ref[name], True, slack.get(name, 0.0))
    check("hr_recall", cand["hr_recall"], ref["hr_recall"], True, 0.0)
    check("tox_precision", cand["tox_precision"], ref["tox_precision"], True, slack.get("tox_precision", 0.0))
    check("false_alarms_per_100", cand["false_alarms_per_100"], ref["false_alarms_per_100"], False, slack.get("false_alarms_per_100", 0.0))
    if not all(c["ok"] for c in checks):
        verdict = "fail"
    return {"verdict": verdict, "checks": checks}


def compare_report(items: dict, teacher: dict, student: dict, teacher_latency_s: float | None = None, student_latency_s: float | None = None,
                   ceiling_kappa: float | None = None, slack: dict | None = None) -> dict:
    """items: eval_marks.items_from(held-out rows). teacher/student: {id: parsed marks or None}. Latencies: mean seconds per chat."""
    tm, sm = metrics(items, teacher), metrics(items, student)
    tk, sk = kappa_vs_gold(items, teacher), kappa_vs_gold(items, student)
    share = lambda k: None if (k is None or not ceiling_kappa) else round(k / ceiling_kappa, 3)
    return {"teacher": tm, "student": sm, "kappa": {"teacher": tk, "student": sk, "ceiling": ceiling_kappa, "teacher_share_of_ceiling": share(tk), "student_share_of_ceiling": share(sk)},
            "speedup": None if not (teacher_latency_s and student_latency_s) else round(teacher_latency_s / student_latency_s, 2),
            "gate_student_vs_teacher": gate(sm, tm, slack=slack)}


def format_report(r: dict) -> str:
    f = lambda v: "n/a" if v is None else (f"{v:.1f}" if isinstance(v, float) else str(v))
    rows = ["metric                  teacher   student", *(f"{k:<22}  {f(r['teacher'][k]):>7}   {f(r['student'][k]):>7}" for k in ("chats", "tie_exact", "T", "I", "E", "hr_recall", "tox_precision", "false_alarms_per_100", "bad_format", "bad_order"))]
    k = r["kappa"]
    rows.append(f"kappa vs gold           {f(k['teacher'] and round(k['teacher'], 3)):>7}   {f(k['student'] and round(k['student'], 3)):>7}   (human ceiling {f(k['ceiling'])}; share of ceiling: teacher {f(k['teacher_share_of_ceiling'])}, student {f(k['student_share_of_ceiling'])})")
    rows.append(f"speedup (teacher/student latency): {f(r['speedup'])}")
    g = r["gate_student_vs_teacher"]
    rows.append(f"gate: {g['verdict']}" + (f" ({g['reason']})" if g.get("reason") else ""))
    rows += [f"  {'ok  ' if c['ok'] else 'FAIL'} {c['name']}: {c.get('candidate', '-')} vs {c.get('reference', '-')}" for c in g["checks"]]
    return "\n".join(rows)


PLAN = """Student distillation plan (commands to run on the Mac; UNTESTED)
 1. Teacher answers: 5 samples per chat at temperature 0.7 from the tuned 14B (fast_infer.build_request with temperature=0.7, seed 1..5), or teacher_labels.py for Claude.
 2. python3 distill_small.py build teacher_samples.jsonl --gold train_items.jsonl --out data_student/ --mode replicate --min-conf 0.6
 3. python3 train_speed.py plan --items <N> --model 3b --memory 48 --out student.yaml ; run the printed mlx_lm.lora command. Try 7b if 3b misses the gate.
 4. Serve the student in Ollama, run eval_marks.py and a benchmark (fast_infer.py) for teacher and student on the SAME held-out file.
 5. python3 distill_small.py report ... : the student ships only if the gate passes. A student that fails still helps as the draft model for speculative decoding or as a cheap first pass whose low-confidence chats go to the 14B (ensemble.route)."""


def _answers(path: str, n_by_id: dict) -> dict:
    return {r["id"]: parse_answer(r["answer"], n_by_id[r["id"]]) for r in read_jsonl(path) if r["id"] in n_by_id}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build"); b.add_argument("samples_jsonl"); b.add_argument("--gold"); b.add_argument("--heldout"); b.add_argument("--out", default="data_student")
    b.add_argument("--mode", default="replicate"); b.add_argument("--min-conf", type=float, default=0.6); b.add_argument("--max-copies", type=int, default=3)
    r = sub.add_parser("report"); r.add_argument("heldout_jsonl"); r.add_argument("--teacher", required=True); r.add_argument("--student", required=True)
    r.add_argument("--teacher-latency", type=float); r.add_argument("--student-latency", type=float); r.add_argument("--ceiling-kappa", type=float)
    sub.add_parser("plan")
    o = ap.parse_args(argv)
    if o.cmd == "plan":
        print(PLAN); return
    if o.cmd == "build":
        ho = read_jsonl(o.heldout) if o.heldout else []
        gold = {g["id"]: g for g in read_jsonl(o.gold)} if o.gold else {}
        items, stats = build_student_set(read_jsonl(o.samples_jsonl), gold, o.mode, o.min_conf, o.max_copies, {h["id"] for h in ho}, {text_hash(h["messages"]) for h in ho})
        print(json.dumps(stats), json.dumps(write_student_files(items, o.out)))
        return
    items = items_from(read_jsonl(o.heldout_jsonl))
    n_by_id = {k: len(v["messages"]) for k, v in items.items()}
    print(format_report(compare_report(items, _answers(o.teacher, n_by_id), _answers(o.student, n_by_id), o.teacher_latency, o.student_latency, o.ceiling_kappa)))


if __name__ == "__main__":
    main()
