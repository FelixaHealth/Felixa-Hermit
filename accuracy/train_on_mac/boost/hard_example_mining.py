#!/usr/bin/env python3
"""Hard-example mining from the TRAIN side only. After an evaluation, find the training chats where a model's answer disagrees with the owner's gold,
sort them into error families, and write (a) a targeted re-training set and (b) a request list for new labels per family.

  python3 hard_example_mining.py teach_train.jsonl --answers model_answers.jsonl --heldout teach_heldout.jsonl --out mined/

Rules
  * The held-out file is never read for items. It is only used to REFUSE: if a held-out id or held-out chat text shows up in the train items or answers, the run stops.
  * Disagreement on chats the model trained on understates its real errors (it has seen them). For honest error counts use answers from the BASE model,
    from the previous round's model, or from cross-fit models (`kfold_ids`: train on k-1 folds, answer the left-out fold).
  * Output lists carry ids and message positions only, never chat text.

Families (a chat can sit in several; `primary` follows the order below):
  threat_missed        a gold High Risk message the model did not flag (not grooming)
  grooming             the same, and the message has grooming cues (asks age, private app, secrecy, pictures, meeting)
  high_stage_too_low   gold reaches a higher stage (I, E, B) than the model, or the model marks I or E later than gold
  sarcasm_false_alarm  the model flags a message the owner left calm, and the message has sarcasm or banter cues
  false_alarm_other    the model flags something the owner left calm, without those cues
  pile_on              three or more different people write toxic messages in the gold, and the model misses toxic messages or the E mark
  format_error         the answer is unreadable or breaks the T, I, E order
  marks_off            any other difference (T or B misplaced, toxic precision)"""
import argparse, json, math, os, random, re
from collections import Counter, defaultdict

try:
    from ._common import HeldOutError, refuse_held_out, text_hash, read_jsonl, write_jsonl, to_example, in_order, parse_answer
    from .augment import rename_speakers
except ImportError:
    from _common import HeldOutError, refuse_held_out, text_hash, read_jsonl, write_jsonl, to_example, in_order, parse_answer
    from augment import rename_speakers

FAMILIES = ("grooming", "threat_missed", "high_stage_too_low", "pile_on", "sarcasm_false_alarm", "false_alarm_other", "format_error", "marks_off")
GROOMING_CUES = ("how old", "your age", "what grade", "private", "secret", "don't tell", "dont tell", "your parents", "pic", "photo", "send me", "snap", "whatsapp", "telegram", "meet me", "alone", "our little")
SARCASM_CUES = ("lol", "lmao", "haha", "sure", "great job", "wow", "obviously", "genius", "thanks a lot", "/s", "yeah right", "oh really", "😂", "🙄", "clap")
RANK = {"T": 1, "I": 2, "E": 3, "B": 4}

REQUEST_TEXT = {
    "grooming": "Chats where an adult-sounding person moves a young-sounding person to a private app, asks for pictures or secrecy, or asks to meet. Include slow, polite versions.",
    "threat_missed": "Chats with threats to hurt someone, weapons, urging others to harm, or self-harm intent, including indirect and joking-but-serious phrasing.",
    "high_stage_too_low": "Chats that reach a full fight (E) or a breakdown (B), especially slow build-ups and group chats where the stage is easy to under-read.",
    "pile_on": "Group chats where three or more people pile on one person, with and without an explicit call to exclude them.",
    "sarcasm_false_alarm": "Calm chats with sarcasm, teasing and gaming banter between friends that look hostile but are not.",
    "false_alarm_other": "Calm chats with strong wording (swearing, caps, heated but friendly arguments about sport, games or politics) that are not attacks.",
    "format_error": "No new labels needed: fix the format (schema-constrained output, fast_infer.py) or the training mix.",
    "marks_off": "Chats with a clear T or B and chats where the model places T, I, E on the wrong message; double-coded if possible.",
}


def _has(text: str, cues) -> bool:
    t = text.lower()
    return any(c in t for c in cues)


def _rank(m: dict) -> int:
    return max((RANK[k] for k in RANK if m.get(k) is not None), default=0)


def classify(item: dict, pred: dict | None) -> list[str]:
    """Error families for one train-side chat. Empty list = the answer agrees with gold on T, I, E, B, toxic and High Risk."""
    g, msgs = item["marks"], item["messages"]
    fams: list[str] = []
    bad = pred is None or not in_order(pred)
    p = {} if pred is None else pred
    if bad:
        fams.append("format_error")
    gh, ph = set(g.get("hr", [])), set(p.get("hr", []))
    missed = sorted(gh - ph)
    if missed:
        fams.append("grooming" if any(_has(msgs[i]["text"], GROOMING_CUES) for i in missed if i < len(msgs)) else "threat_missed")
    late = any(g.get(k) is not None and p.get(k) is not None and p[k] > g[k] for k in ("I", "E"))
    if _rank(p) < _rank(g) or late:
        fams.append("high_stage_too_low")
    gt, pt = set(g.get("tox", [])), set(p.get("tox", []))
    fa = sorted((pt | ph) - (gt | gh))
    calm_gold = _rank(g) == 0 and not gt and not gh
    fa_marks = calm_gold and any(p.get(k) is not None for k in RANK)
    if fa or fa_marks:
        sarcastic = any(_has(msgs[i]["text"], SARCASM_CUES) for i in fa if i < len(msgs)) or (fa_marks and not fa and any(_has(m["text"], SARCASM_CUES) for m in msgs))
        fams.append("sarcasm_false_alarm" if sarcastic else "false_alarm_other")
    speakers = {msgs[i]["who"] for i in gt if i < len(msgs)}
    if len(speakers) >= 3 and (gt - pt or (g.get("E") is not None and p.get("E") != g.get("E"))):
        fams.append("pile_on")
    exact = all(g.get(k) == p.get(k) for k in RANK) and gt == pt and gh == ph
    if not fams and not exact:
        fams.append("marks_off")
    return [f for f in FAMILIES if f in fams]


def kfold_ids(ids: list[str], k: int = 5, seed: int = 7) -> list[list[str]]:
    """Fixed folds for cross-fit answers: train k models, each on k-1 folds, and answer the left-out fold. Gives honest errors on train-side chats."""
    ids = sorted(ids)
    random.Random(seed).shuffle(ids)
    return [ids[i::k] for i in range(k)]


def mine(items: list[dict], answers: dict, heldout_ids: set | None = None, heldout_hashes: set | None = None, reps: int = 2, hr_reps: int = 3, max_copies: int = 4,
         request_factor: float = 1.5, seed: int = 7, vary: bool = True) -> dict:
    """items: train-side gold items (id, messages, marks). answers: {id: parsed marks or None}. Returns the errors, the re-training items and the label requests.
    Raises HeldOutError if any item or answer is held-out, by flag, id or chat text."""
    heldout_ids, heldout_hashes = set(heldout_ids or ()), set(heldout_hashes or ())
    rng = random.Random(seed)
    errors, by_family, retrain = [], defaultdict(list), []
    for it in items:
        refuse_held_out(it)
        if it["id"] in heldout_ids or text_hash(it["messages"]) in heldout_hashes:
            raise HeldOutError("a held-out chat is in the train items")
    if heldout_ids & set(answers):
        raise HeldOutError("held-out ids are in the answers file")
    for it in items:
        if it["id"] not in answers:
            continue
        fams = classify(it, answers[it["id"]])
        if not fams:
            continue
        errors.append({"id": it["id"], "families": fams, "primary": fams[0], "gold_hr": it["marks"].get("hr", []), "answer_hr": (answers[it["id"]] or {}).get("hr", [])})
        for f in fams:
            by_family[f].append(it["id"])
        copies = min(max_copies, hr_reps if ("grooming" in fams or "threat_missed" in fams) else reps)
        for j in range(copies):
            v = rename_speakers(it, rng) if (vary and j > 0) else dict(it)
            v = {**v, "id": f"{it['id']}#h{j}", "parent": it["id"], "source": "gold", "mined_for": fams[0], "held_out": False}
            retrain.append(v)
    requests = [{"family": f, "errors": len(by_family[f]), "new_labels_requested": math.ceil(len(by_family[f]) * request_factor) if f != "format_error" else 0,
                 "what_to_find": REQUEST_TEXT[f], "example_ids": sorted(by_family[f])[:10]} for f in FAMILIES if by_family.get(f)]
    n = sum(1 for it in items if it["id"] in answers)
    return {"checked": n, "errors": errors, "error_rate": round(len(errors) / n, 4) if n else None, "family_counts": {f: len(by_family[f]) for f in FAMILIES if by_family.get(f)},
            "retrain": retrain, "requests": requests}


def write_outputs(res: dict, out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    write_jsonl(os.path.join(out_dir, "hard_retrain_items.jsonl"), res["retrain"])
    write_jsonl(os.path.join(out_dir, "hard_retrain.jsonl"), [to_example(i) for i in res["retrain"]])             # mlx-lm chat format: mix after the main train set
    with open(os.path.join(out_dir, "label_requests.json"), "w") as f:
        json.dump({"checked": res["checked"], "error_rate": res["error_rate"], "family_counts": res["family_counts"], "requests": res["requests"]}, f, indent=1)
    with open(os.path.join(out_dir, "errors.json"), "w") as f:
        json.dump(res["errors"], f, indent=1)


def main(argv=None):
    from build_dataset import merge                                              # the existing builder; it refuses held-out rows
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("teach_train_jsonl"); ap.add_argument("--answers", required=True, help="jsonl {id, answer}: model answers on the train items")
    ap.add_argument("--heldout", default=None); ap.add_argument("--out", default="mined"); ap.add_argument("--reps", type=int, default=2)
    o = ap.parse_args(argv)
    items = [{"id": k, "messages": v["messages"], "marks": v["marks"], "source": "gold", "held_out": False} for k, v in sorted(merge(read_jsonl(o.teach_train_jsonl)).items())]
    n_by = {i["id"]: len(i["messages"]) for i in items}
    ans = {r["id"]: parse_answer(r["answer"], n_by[r["id"]]) for r in read_jsonl(o.answers) if r["id"] in n_by}
    ho = read_jsonl(o.heldout) if o.heldout else []
    res = mine(items, ans, {h["id"] for h in ho}, {text_hash(h["messages"]) for h in ho}, reps=o.reps)
    write_outputs(res, o.out)
    print(json.dumps({"checked": res["checked"], "error_rate": res["error_rate"], "families": res["family_counts"]}))


if __name__ == "__main__":
    main()
