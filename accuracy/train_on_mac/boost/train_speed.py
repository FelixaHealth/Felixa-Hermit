#!/usr/bin/env python3
"""Config generator and planner for faster, safer mlx-lm LoRA training on the Mac. Pure python (no mlx needed).

  python3 train_speed.py plan --items 600 --model 14b --memory 48 --mean-tokens 900 --max-tokens 1800 --data data --out config.yaml
  python3 train_speed.py plan --items 600 --model 7b --smoke        # the 20-item proof run first
  python3 train_speed.py check-log train.log --smoke                # did the smoke run pass?
  python3 train_speed.py best-checkpoint train.log                  # early stopping: which iteration had the lowest validation loss

Everything about time and memory is an ESTIMATE from the formulas below. The smoke run measures the real tokens per second; feed it back with --measured-tok-s
and the plan recomputes the time. mlx-lm option names change between versions: check `mlx_lm.lora --help` and edit the YAML if a key is rejected (UNVERIFIED here).

Memory estimate (GB) = weights + LoRA and Adam state + activations + logits
  weights      params * bytes per weight (bf16 2.0, 8-bit 1.0, 4-bit 0.5, plus 8% for scales)
  LoRA+Adam    about 1.5% of the weights' bf16 size (rank 16 on all layers; small)
  activations  micro_batch * seq * layers * hidden * k bytes, k = 34 without gradient checkpointing, k = 4 with it (one layer is recomputed)   [Korthikanti et al. 2022, rough]
  logits       micro_batch * seq * vocab * 4 bytes (fp32), vocab 152,000 for Qwen2.5
  The estimate, times 1.2 for allocator overhead, must fit in 75% of unified memory (macOS, and Ollama if still loaded, need the rest).
Time estimate = items * epochs * mean_tokens / tokens_per_second, where tokens_per_second is an ASSUMED default per model until measured."""
import argparse, json, math, re, random

try:
    from ._common import read_jsonl, write_jsonl, SYSTEM
except ImportError:
    from _common import read_jsonl, write_jsonl, SYSTEM

# params (billions), layers, hidden size, assumed training tokens/s on a 48 GB Apple-silicon Mac (ASSUMPTIONS, replace with the smoke-run number)
MODELS = {
    "3b": {"hf": "Qwen/Qwen2.5-3B-Instruct", "params": 3.1, "layers": 36, "hidden": 2048, "tok_s": 900},
    "7b": {"hf": "Qwen/Qwen2.5-7B-Instruct", "params": 7.6, "layers": 28, "hidden": 3584, "tok_s": 350},
    "14b": {"hf": "Qwen/Qwen2.5-14B-Instruct", "params": 14.7, "layers": 48, "hidden": 5120, "tok_s": 150},
}
HF_4BIT = {"3b": "mlx-community/Qwen2.5-3B-Instruct-4bit", "7b": "mlx-community/Qwen2.5-7B-Instruct-4bit", "14b": "mlx-community/Qwen2.5-14B-Instruct-4bit"}
VOCAB = 152_000


def weight_bytes_per_param(quant: str) -> float:
    return {"bf16": 2.0, "8bit": 1.08, "4bit": 0.54}[quant]


def default_quant(model: str, memory_gb: float) -> str:
    """4-bit QLoRA for the 14B (bf16 weights alone would be about 29 GB), bf16 LoRA otherwise when it fits."""
    return "4bit" if model == "14b" or memory_gb < 24 else "bf16"


def estimate_memory_gb(model: str, quant: str, micro_batch: int, seq: int, grad_checkpoint: bool) -> dict:
    m = MODELS[model]
    weights = m["params"] * 1e9 * weight_bytes_per_param(quant) / 1e9
    lora = 0.015 * m["params"] * 2.0
    act = micro_batch * seq * m["layers"] * m["hidden"] * (4 if grad_checkpoint else 34) / 1e9
    logits = micro_batch * seq * VOCAB * 4 / 1e9
    return {"weights": round(weights, 2), "lora_adam": round(lora, 2), "activations": round(act, 2), "logits": round(logits, 2), "total": round(weights + lora + act + logits, 2)}


def choose_batch(model: str, quant: str, memory_gb: float, seq: int, target_batch: int = 8, grad_checkpoint: bool = True) -> dict:
    """Largest micro batch (1, 2, 4, 8) that fits in 75% of memory; gradient accumulation fills up to the target effective batch."""
    budget = 0.75 * memory_gb
    best = None
    for mb in (1, 2, 4, 8):
        est = estimate_memory_gb(model, quant, mb, seq, grad_checkpoint)
        if est["total"] * 1.2 <= budget:                        # 20% for allocator and cache overhead
            best = (mb, est)
    if best is None:
        return {"fits": False, "micro_batch": 1, "grad_accum": target_batch, "memory": estimate_memory_gb(model, quant, 1, seq, True), "budget_gb": round(budget, 1)}
    mb, est = best
    return {"fits": True, "micro_batch": mb, "grad_accum": max(1, math.ceil(target_batch / mb)), "memory": est, "budget_gb": round(budget, 1)}


def iters_from_epochs(n_items: int, epochs: float, micro_batch: int) -> int:
    """mlx-lm counts micro-batches as iterations (UNVERIFIED for your version): one epoch = n_items / micro_batch iterations."""
    return max(1, math.ceil(n_items * epochs / micro_batch))


def estimate_time(n_items: int, epochs: float, mean_tokens: float, tok_s: float) -> dict:
    tokens = n_items * epochs * mean_tokens
    sec = tokens / tok_s
    return {"tokens": int(tokens), "seconds": int(sec), "minutes": round(sec / 60, 1), "assumed_tok_s": tok_s, "note": "ESTIMATE, not a measurement"}


# ---- length handling --------------------------------------------------------------------------------------------------
def pad_waste(lengths: list[int], batch: int, sort: bool) -> float:
    """Share of padded tokens when lengths are cut into batches of `batch` (sorted by length, or in the given order)."""
    ls = sorted(lengths) if sort else list(lengths)
    pad = tot = 0
    for i in range(0, len(ls), batch):
        grp = ls[i:i + batch]
        mx = max(grp)
        pad += sum(mx - x for x in grp)
        tot += mx * len(grp)
    return 0.0 if not tot else pad / tot


def length_plan(lengths: list[int], batch: int) -> dict:
    """max_seq_length at the 99th percentile (longer chats are cut by mlx-lm, so check how many), and the padding saved by length bucketing.
    mlx-lm already sorts by length inside each epoch (UNVERIFIED for your version), so the gain shows up as lower waste, not as a switch to set.
    True sequence packing (several chats in one sequence) is not offered by mlx-lm to our knowledge; the chat format needs separators and masks, so we do not fake it."""
    s = sorted(lengths)
    p99 = s[min(len(s) - 1, int(math.ceil(0.99 * len(s))) - 1)]
    max_seq = int(math.ceil(p99 / 64) * 64)
    return {"max_seq_length": max_seq, "truncated": sum(x > max_seq for x in lengths), "pad_waste_unsorted": round(pad_waste(lengths, batch, False), 3), "pad_waste_bucketed": round(pad_waste(lengths, batch, True), 3)}


def est_example_tokens(example: dict, chars_per_token: float = 3.2) -> int:
    return int(math.ceil(sum(len(m["content"]) for m in example["messages"]) / chars_per_token)) + 24


def rewrite_system(rows: list[dict], new_system: str) -> list[dict]:
    """OPTION: swap the long system prompt for a short one in the training rows. The prompt then has to be swapped in every call too (fast_infer.build_request(system=...)),
    and the base-model baseline is no longer comparable. Saves the prompt tokens in training and in every inference prefill. Needs the owner's approval of a new baseline."""
    out = []
    for r in rows:
        ms = [dict(m) for m in r["messages"]]
        if ms and ms[0]["role"] == "system":
            ms[0]["content"] = new_system
        out.append({"messages": ms})
    return out


# ---- the config -------------------------------------------------------------------------------------------------------
def make_config(n_items: int, model: str = "7b", memory_gb: float = 48, mean_tokens: int = 900, max_tokens: int = 1800, epochs: float = 3.0, data: str = "data",
                adapter_path: str = "adapters", rank: int = 16, lr: float = 1e-5, seed: int = 7, quant: str | None = None, target_batch: int = 8,
                eval_every: int | None = None, measured_tok_s: float | None = None, num_layers: int = 16) -> dict:
    quant = quant or default_quant(model, memory_gb)
    seq = int(math.ceil(max_tokens / 64) * 64)
    cb = choose_batch(model, quant, memory_gb, seq, target_batch, True)
    iters = iters_from_epochs(n_items, epochs, cb["micro_batch"])
    ev = eval_every or max(10, iters // 10)
    warm = max(5, iters // 20)
    base = HF_4BIT[model] if quant == "4bit" else MODELS[model]["hf"]
    cfg = {"model": base, "train": True, "fine_tune_type": "lora", "data": data, "seed": seed, "num_layers": num_layers,
           "batch_size": cb["micro_batch"], "grad_accumulation_steps": cb["grad_accum"], "iters": iters, "learning_rate": lr,
           "max_seq_length": seq, "grad_checkpoint": True, "mask_prompt": True,
           "val_batches": 25, "steps_per_report": 10, "steps_per_eval": ev, "save_every": ev, "adapter_path": adapter_path,
           "lora_parameters": {"rank": rank, "scale": 20.0, "dropout": 0.05},
           "lr_schedule": {"name": "cosine_decay", "warmup": warm, "warmup_init": lr / 10, "arguments": [lr, iters, lr / 10]}}
    plan = {"quant": quant, "memory": cb, "iters": iters, "effective_batch": cb["micro_batch"] * cb["grad_accum"], "epochs": epochs,
            "time": estimate_time(n_items, epochs, mean_tokens, measured_tok_s or MODELS[model]["tok_s"])}
    if measured_tok_s:
        plan["time"]["note"] = "from the measured smoke-run speed; still an extrapolation"
    return {"config": cfg, "plan": plan}


def to_yaml(obj, indent: int = 0) -> str:
    """Small YAML writer for the config (no PyYAML needed)."""
    pad, lines = "  " * indent, []
    for k, v in obj.items():
        if isinstance(v, dict):
            lines.append(f"{pad}{k}:"); lines.append(to_yaml(v, indent + 1))
        elif isinstance(v, list):
            lines.append(f"{pad}{k}: [{', '.join(_scalar(x) for x in v)}]")
        else:
            lines.append(f"{pad}{k}: {_scalar(v)}")
    return "\n".join(lines)


def _scalar(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return f"{v:.2e}" if 0 < abs(v) < 1e-3 else repr(v)          # '1.00e-05': PyYAML reads '1e-5' (no dot) as a string
    return str(v) if isinstance(v, int) else json.dumps(v) if not re.fullmatch(r"[\w./-]+", str(v)) else str(v)


# ---- early stopping and logs ------------------------------------------------------------------------------------------
VAL_RE = re.compile(r"Iter\s+(\d+):\s*Val loss\s+([0-9.eE+-]+)")
TRAIN_RE = re.compile(r"Iter\s+(\d+):\s*Train loss\s+([0-9.eE+-]+).*?Tokens/sec\s+([0-9.]+).*?Peak mem\s+([0-9.]+)\s*GB", re.S)


def parse_val_losses(log: str) -> list[tuple[int, float]]:
    return [(int(i), float(v)) for i, v in VAL_RE.findall(log)]


def best_iteration(val: list[tuple[int, float]], patience: int = 3) -> dict:
    """Early stopping on gold validation loss. Returns the iteration with the lowest loss, and where training could have stopped (`patience` evaluations without a new best).
    mlx-lm has no early stop of its own: it saves a checkpoint every `save_every` iterations, so copy the best checkpoint (adapters/000XXXX_adapters.safetensors) over adapters.safetensors."""
    if not val:
        return {"best_iter": None, "stop_iter": None, "stopped_early": False}
    best_i, best_v, bad, stop = val[0][0], val[0][1], 0, None
    for i, v in val[1:]:
        if v < best_v - 1e-9:
            best_i, best_v, bad = i, v, 0
        else:
            bad += 1
            if bad >= patience:
                stop = i                                           # training would have stopped here; later iterations do not count
                break
    return {"best_iter": best_i, "best_val_loss": best_v, "stop_iter": stop, "stopped_early": stop is not None, "checkpoint": f"adapters/{best_i:07d}_adapters.safetensors"}


def measured_speed(log: str) -> dict:
    rows = TRAIN_RE.findall(log)
    if not rows:
        return {"tok_s": None, "peak_mem_gb": None}
    return {"tok_s": sum(float(r[2]) for r in rows) / len(rows), "peak_mem_gb": max(float(r[3]) for r in rows)}


# ---- smoke run --------------------------------------------------------------------------------------------------------
def smoke_plan(model: str = "7b", data: str = "data", n: int = 20) -> list[str]:
    """Prove the whole pipeline on a handful of items before the real run (about 5 to 15 minutes, UNMEASURED)."""
    return [f"1. head -n {n} {data}/train.jsonl > smoke/train.jsonl ; head -n 4 {data}/valid.jsonl > smoke/valid.jsonl",
            "2. python3 train_speed.py plan --items 20 --model " + model + " --smoke --data smoke --out smoke.yaml   (writes the config with iters=30)",
            "3. mlx_lm.lora --config smoke.yaml 2>&1 | tee smoke.log",
            "4. python3 train_speed.py check-log smoke.log --smoke   (loss fell, memory fits, speed measured, adapter written)",
            "5. Serve the smoke adapter (Ollama or mlx_lm.generate) and ask 5 chats: every answer must parse (eval_marks.py on a 5-chat file).",
            "6. Rerun `plan --measured-tok-s <value from step 4>` for the real time estimate, then start the full run."]


def check_smoke(log: str, budget_gb: float | None = None, adapter_exists: bool | None = None) -> dict:
    """Pass when: at least two training-loss readings and the last is lower than the first; peak memory under budget; tokens per second measured; adapter written (if known)."""
    tl = [(int(i), float(v)) for i, v in re.findall(r"Iter\s+(\d+):\s*Train loss\s+([0-9.eE+-]+)", log)]
    sp = measured_speed(log)
    checks = {"loss_fell": len(tl) >= 2 and tl[-1][1] < tl[0][1], "speed_measured": sp["tok_s"] is not None,
              "memory_fits": True if (budget_gb is None or sp["peak_mem_gb"] is None) else sp["peak_mem_gb"] <= budget_gb}
    if adapter_exists is not None:
        checks["adapter_written"] = adapter_exists
    return {"pass": all(checks.values()), "checks": checks, **sp}


def smoke_config(model: str, data: str, **kw) -> dict:
    out = make_config(20, model=model, data=data, epochs=3.0, **kw)
    cfg = out["config"]
    cfg["iters"] = 30; cfg["steps_per_eval"] = 10; cfg["save_every"] = 10; cfg["val_batches"] = 2; cfg["steps_per_report"] = 2
    cfg["lr_schedule"]["arguments"][1] = 30; cfg["lr_schedule"]["warmup"] = 3
    cfg["adapter_path"] = "smoke_adapters"
    out["plan"]["iters"] = 30
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan"); p.add_argument("--items", type=int, required=True); p.add_argument("--model", choices=list(MODELS), default="7b"); p.add_argument("--memory", type=float, default=48)
    p.add_argument("--mean-tokens", type=int, default=900); p.add_argument("--max-tokens", type=int, default=1800); p.add_argument("--epochs", type=float, default=3.0)
    p.add_argument("--data", default="data"); p.add_argument("--out"); p.add_argument("--smoke", action="store_true"); p.add_argument("--measured-tok-s", type=float)
    p.add_argument("--lengths-from", help="a train.jsonl: use its real token lengths for mean, max and the padding report")
    c = sub.add_parser("check-log"); c.add_argument("log"); c.add_argument("--smoke", action="store_true"); c.add_argument("--budget-gb", type=float)
    b = sub.add_parser("best-checkpoint"); b.add_argument("log"); b.add_argument("--patience", type=int, default=3)
    o = ap.parse_args(argv)
    if o.cmd == "check-log":
        with open(o.log) as f:
            print(json.dumps(check_smoke(f.read(), o.budget_gb), indent=1))
        return
    if o.cmd == "best-checkpoint":
        with open(o.log) as f:
            print(json.dumps(best_iteration(parse_val_losses(f.read()), o.patience), indent=1))
        return
    mean_t, max_t, extra = o.mean_tokens, o.max_tokens, {}
    if o.lengths_from:
        lens = [est_example_tokens(r) for r in read_jsonl(o.lengths_from)]
        mean_t = int(sum(lens) / len(lens))
        extra = length_plan(lens, 4)
        max_t = extra["max_seq_length"]
    if o.smoke:
        res = smoke_config(o.model, o.data, memory_gb=o.memory, mean_tokens=mean_t, max_tokens=max_t, measured_tok_s=o.measured_tok_s)
    else:
        res = make_config(o.items, o.model, o.memory, mean_t, max_t, o.epochs, o.data, measured_tok_s=o.measured_tok_s)
    if o.out:
        with open(o.out, "w") as f:
            f.write(to_yaml(res["config"]) + "\n")
    print(json.dumps({**res["plan"], "length": extra}, indent=1))
    if o.out:
        print(f"\nRun: mlx_lm.lora --config {o.out}")
    if o.smoke:
        print("\n".join(["", *smoke_plan(o.model, o.data)]))


if __name__ == "__main__":
    main()
