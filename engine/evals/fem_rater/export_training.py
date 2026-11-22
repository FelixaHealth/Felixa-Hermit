"""Turns labelled exchanges into fine-tuning examples for a READER model (for example one run with Ollama). The reader proposes findings per message; felixa_fem's checker decides what is kept. It is never asked for stages.
Usage:  python evals/fem_rater/export_training.py chats.json labels.json out.jsonl [--allow-model] [--holdout-setting NAME] [--val-percent 10]
Output: one JSON object per line, {"messages": [system, user, assistant], "meta": {...}} (the common chat fine-tuning shape; check the format your trainer wants).

Guards (each protects a rule of the validation, spec section 10):
 - a chats file marked "set": "test" is refused, always: the frozen test set is never trained on
 - labels of kind "human" are exported; kind "model" only with --allow-model, and every example then says label_kind "model" (model labels may train, they never score)
 - a chats file must say "real": false (made-up) or "masked": true (real chats, with consent): otherwise refused
 - the model is trained to output signs 2, 3, 5, 6, repair and stop (a refusal or stop request) only. Signs 1, 4, 7, 8 are worked out by the server across messages, so they are removed from the targets
 - exchanges not marked done are skipped; --holdout-setting leaves one setting out (leave-one-setting-out testing)
Training on what FEM itself says would only teach the model FEM's rules, so FEM's output is never used as a target."""
from __future__ import annotations
import hashlib
import json
import sys
from pathlib import Path
from typing import Mapping, Sequence

GUIDE = "FEM_LABELLING_GUIDE draft 0.1"
STANCE_OUT = {"meant": "endorsed", "joke": "humour", "quote": "quoted", "story": "reported", "rejected": "rejected", "negated": "negated"}
READER_SIGNS = ("2", "3", "5", "6", "+", "stop")
SYSTEM = ("You read a chat for signs of escalation, one message at a time. You only propose findings; a separate checker decides what counts. Answer with JSON only: "
          '{"findings": [{"n": <message number>, "signs": [...], "strength": 0-3 or null, "stance": "endorsed|humour|quoted|reported|rejected|negated|unknown", "target": "<speaker or null>"}]}. '
          "Signs you may use: 2 issue spreads (always, never, old matters, a second complaint); 3 aims at the person; 5 contempt (mocking, sneering); 6 pressure (a demand repeated or stronger, an ultimatum); "
          "+ repair (apology, I'll stop, listening); stop (a refusal or stop request: context, never harm). Strength: 1 mild, 2 clear, 3 severe. Stance endorsed means the writer means it. "
          "Leave out messages with nothing to report. Never judge people, never give a stage, never invent a message number. A calm chat has an empty list.")


def transcript(messages: Sequence[Mapping]) -> str:
    ids = {m.get("message_id"): m["n"] for m in messages if m.get("message_id")}; lines = []
    for m in messages:
        r = ids.get(m.get("reply_to")); lines.append(f"#{m['n']} {m['speaker']}{f' (reply to #{r})' if r else ''}: {m.get('text') or ''}")
    return "\n".join(lines)


def findings(label: Mapping) -> list:
    out = []
    for n, l in sorted((label.get("messages") or {}).items(), key=lambda kv: int(kv[0])):
        signs = [s for s in READER_SIGNS if s in (l.get("signs") or [])]; unsure = bool(l.get("unsure"))
        if not signs: continue          # a message with no sign the reader may name (nothing, stance only, or derived signs only) is left out of the target
        stance = "unknown" if unsure else STANCE_OUT.get(l.get("stance") or "", "unknown")
        if signs == ["stop"] or signs == ["+"]: stance = stance if unsure else "endorsed"
        out.append({"n": int(n), "signs": ["repair" if s == "+" else s for s in signs], "strength": l.get("strength") if any(s in ("2", "3", "5", "6") for s in signs) else None, "stance": stance, "target": l.get("target") or None})
    return out


def check_sources(chats: Mapping, labels: Mapping, allow_model: bool) -> str:
    if chats.get("set") == "test" or labels.get("set") == "test": raise ValueError("The frozen test set is never trained on.")
    if chats.get("real") is not False and not chats.get("masked"): raise ValueError('The chats file must say "real": false (made up) or "masked": true (real chats, with consent).')
    kind = labels.get("kind")
    if kind == "human": return "human"
    if kind == "model" and allow_model: return "model"
    raise ValueError('Labels of kind "%s" are not exported%s.' % (kind, "" if kind != "model" else " without --allow-model"))


def build(chats: Mapping, labels: Mapping, allow_model: bool = False, holdout_setting: str | None = None, val_percent: int = 10) -> tuple[list, list]:
    kind = check_sources(chats, labels, allow_model)
    if holdout_setting and chats.get("setting") == holdout_setting: return [], []
    train, val = [], []; lab = labels.get("labels") or {}
    for ex in chats["exchanges"]:
        l = lab.get(ex["id"])
        if not l or not l.get("done", True): continue
        row = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": transcript(ex["messages"])}, {"role": "assistant", "content": json.dumps({"findings": findings(l)}, ensure_ascii=False)}],
               "meta": {"exchange": ex["id"], "setting": chats.get("setting"), "set": chats.get("set"), "label_kind": kind, "rater": labels.get("rater"), "guide": GUIDE}}
        (val if int(hashlib.sha256(f"{chats.get('setting')}:{ex['id']}".encode()).hexdigest(), 16) % 100 < val_percent else train).append(row)
    return train, val


def main(argv: Sequence[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]; opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
    skip = {opt("--holdout-setting"), opt("--val-percent")}; args = [a for a in args if a not in skip]
    if len(args) != 3: print(__doc__); return 2
    chats, labels = json.loads(Path(args[0]).read_text()), json.loads(Path(args[1]).read_text())
    try: train, val = build(chats, labels, "--allow-model" in argv, opt("--holdout-setting"), int(opt("--val-percent", 10)))
    except ValueError as e: print("Refused:", e); return 1
    out = Path(args[2]); out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in train)); out.with_suffix(".val.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in val))
    print(f"{len(train)} training and {len(val)} validation examples written ({out}, {out.with_suffix('.val.jsonl')}).")
    return 0


if __name__ == "__main__": raise SystemExit(main(sys.argv[1:]))
