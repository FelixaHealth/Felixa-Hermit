#!/usr/bin/env python3
"""One command for the whole fine-tune on the Mac. NOT YET RUN ON A MAC: every external command below is built from the mlx-lm and Ollama docs and
checked only against fakes. Run with --dry-run first and read the commands.

  python3 run_pipeline.py init                          # writes pipeline.json with the defaults
  python3 run_pipeline.py run --config pipeline.json --dry-run
  python3 run_pipeline.py run --config pipeline.json [--base 7b|14b] [--path fuse|adapter]
  python3 run_pipeline.py rollback [--to v3]            # point the live model name at the previous passing version
  python3 run_pipeline.py doctor                        # which tools are installed

Steps: export check -> aggregate (consensus, agreement, human ceiling) -> build_curriculum -> baseline eval (cached per held-out file) ->
mlx_lm.lora stage 0 (weak) then stage 1 (gold, resumed from the stage 0 adapter) -> mlx_lm.fuse -> GGUF -> ollama create -> eval_report on held-out -> gate -> models.json.
A model that fails or is inconclusive is recorded as rejected and NEVER replaces the live model name. Only a PASS moves it.

Training settings (pipeline.json): LoRA rank 16, alpha 32 (mlx-lm's `scale` = alpha / rank = 2.0), learning rate 1e-5, loss on the answer only (--mask-prompt),
iterations from epochs, early stopping on GOLD validation loss, seed. mlx_lm.lora has no early stopping of its own: this script trains in chunks of
early_stopping.eval_every iterations, reads the last "Val loss" line of each chunk, keeps the best adapter and stops after `patience` chunks without a gain."""
import argparse, copy, datetime, json, math, os, re, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import research_tasks as RS
import common as C, aggregate as A, build_curriculum as BC, eval_report as ER, gate as G, publish_model as PM, rights as RT

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULTS = {
    "base": "7b",
    "purpose": "research",            # research: any data, the model is research_only. commercial: only rows whose rights code is commercial (data_rights.json)
    "models": {"7b": {"hf": "Qwen/Qwen2.5-7B-Instruct", "ollama": "qwen2.5:7b", "quantized": False},
               "14b": {"hf": "mlx-community/Qwen2.5-14B-Instruct-4bit", "ollama": "qwen2.5:14b", "quantized": True}},
    "paths": {"workdir": "runs", "train_export": "teach_train.jsonl", "heldout_export": "teach_heldout.jsonl", "weak": [], "models_json": "models.json"},
    "curriculum": {"weak_max_share": 0.6, "gold_repeat": 3, "valid_share": 0.10, "calm_share": 0.4, "use_consensus": False, "consensus_only": False},
    "aggregate": {"method": "majority", "gate": 0.75},
    "lora": {"rank": 16, "alpha": 32, "dropout": 0.0, "num_layers": 16, "lr": 1e-5, "batch_size": 1, "grad_accumulation_steps": 2, "grad_checkpoint": True, "max_seq_length": 4096, "mask_prompt": True, "seed": 7},
    "stages": {"stage0": {"epochs": 1}, "stage1": {"epochs": 2}},
    "early_stopping": {"eval_every": 100, "patience": 3, "min_delta": 0.001},
    "eval": {"url": "http://127.0.0.1:11434", "samples": 0, "n_boot": 1000, "min_chats": 30, "engine_preds": None, "seed": 7},
    "publish": {"enabled": False, "url": "", "key_env": "HERMIT_KEY"},
    "serve": {"path": "fuse", "ollama_name": "hermit-marks", "llama_cpp_dir": None, "convert_python": None, "quant": "Q4_K_M", "adapter_convert_cmd": None},
}
TEMPLATE = ('TEMPLATE """{{- if .System }}<|im_start|>system\n{{ .System }}<|im_end|>\n{{ end }}{{- range .Messages }}<|im_start|>{{ .Role }}\n{{ .Content }}<|im_end|>\n{{ end }}<|im_start|>assistant\n"""\n'
            'PARAMETER stop "<|im_end|>"\nPARAMETER temperature 0\n')


class PipelineError(Exception):
    pass


def merge_cfg(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        out[k] = merge_cfg(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def load_cfg(path: str | None) -> dict:
    over = json.load(open(path)) if path and os.path.exists(path) else {}
    return merge_cfg(DEFAULTS, over)


# ---- execution context (everything outside this process goes through ctx.runner)
class Ctx:
    def __init__(self, cfg, runner=None, dry=False, client_factory=None, now=None, which=None, out=print, workdir_base="."):
        self.cfg, self.dry, self.out = cfg, dry, out
        self.runner = runner or self._real_runner
        self.client_factory = client_factory or (lambda model: ER.ollama_client(cfg["eval"]["url"], model))
        self.now = now or (lambda: datetime.date.today().isoformat())
        self.which = which or shutil.which
        self.base = workdir_base

    def p(self, *parts) -> str:
        return os.path.join(self.base, *parts)

    @staticmethod
    def _real_runner(cmd: list, cwd: str | None = None) -> tuple:
        proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        lines = []
        for line in proc.stdout:
            sys.stdout.write(line); lines.append(line)
        return proc.wait(), "".join(lines)

    def run(self, cmd: list, cwd: str | None = None) -> tuple:
        cmd = [str(c) for c in cmd]
        if self.dry:
            self.out("  $ " + " ".join(cmd) + (f"   (in {cwd})" if cwd else ""))
            return 0, ""
        self.out("  $ " + " ".join(cmd))
        rc, text = self.runner(cmd, cwd)
        if rc != 0:
            raise PipelineError(f"command failed with exit code {rc}: {cmd[0]}")
        return rc, text

    def say(self, s: str):
        self.out(s)


TOKENIZER_FILES = ("tokenizer.json", "tokenizer_config.json", "vocab.json", "merges.txt", "generation_config.json")


def copy_base_tokenizer(ctx, hf: str, fused: str):
    """mlx-lm writes a tokenizer_config.json that the llama.cpp converter's older transformers cannot read (found on the Mac, 2026-11-27: 'list' object has no attribute 'keys').
    The tokenizer does not change in LoRA training, so the base model's own files replace the written ones before conversion."""
    if ctx.dry:
        ctx.say(f"  (copy the base tokenizer files of {hf} into {fused} before converting)")
        return
    src = getattr(ctx, "tokenizer_dir", None)
    if src is None:
        from huggingface_hub import snapshot_download
        src = snapshot_download(hf, allow_patterns=list(TOKENIZER_FILES), local_files_only=True)
    os.makedirs(fused, exist_ok=True)
    n = 0
    for name in TOKENIZER_FILES:
        f = os.path.join(src, name)
        if os.path.exists(f):
            shutil.copyfile(f, os.path.join(fused, name)); n += 1
    if not n:
        raise PipelineError(f"No tokenizer files found for {hf} in {src}. Download the base model first.")
    ctx.say(f"  base tokenizer files copied ({n})")


def _publisher(ctx) -> "PM.Publisher":
    return PM.Publisher(ctx.cfg.get("publish"), ctx.p(ctx.cfg["paths"]["workdir"], "publish_outbox"), http=getattr(ctx, "http", None), env=getattr(ctx, "env", None))


def taxonomy_version() -> str | None:
    """The version of the behavioural taxonomy this repository holds (owner-dashboard/taxonomy/felixa_taxonomy.json), recorded on every run."""
    p = os.path.join(HERE, "..", "..", "owner-dashboard", "taxonomy", "felixa_taxonomy.json")
    try:
        return json.load(open(p, encoding="utf-8")).get("version")
    except (OSError, ValueError):
        return None


# ---- registry (models.json)
def load_registry(path: str) -> dict:
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return {"schema": 1, "active": None, "records": [], "events": []}


def save_registry(path: str, reg: dict):
    C.write_json(path, reg)


def next_version(reg: dict) -> str:
    return f"v{len(reg['records']) + 1}"


def find(reg: dict, version: str):
    return next((r for r in reg["records"] if r["version"] == version), None)


def record_result(reg: dict, rec: dict, passed: bool) -> dict:
    """A pass becomes the active model (the old one is kept for rollback). Anything else is stored as rejected and changes nothing live."""
    rec = dict(rec)
    rec["previous_version"] = reg["active"]
    if passed:
        prev = find(reg, reg["active"]) if reg["active"] else None
        if prev:
            prev["status"] = "superseded"
        rec["status"] = "active"
        reg["active"] = rec["version"]
    else:
        rec["status"] = "rejected"
    reg["records"].append(rec)
    return reg


def rollback(ctx: Ctx, to: str | None = None) -> str:
    path = ctx.p(ctx.cfg["paths"]["models_json"])
    reg = load_registry(path)
    if not reg["active"]:
        raise PipelineError("No active model to roll back from.")
    cur = find(reg, reg["active"])
    target = to or cur.get("previous_version")
    if not target:
        raise PipelineError("The active version has no previous version.")
    rec = find(reg, target)
    if not rec or rec.get("gate") != "pass":
        raise PipelineError(f"{target} is not a version that passed the gate. Only passing versions can be restored.")
    live, name = ctx.cfg["serve"]["ollama_name"], rec["ollama_model"]
    ctx.run(["ollama", "cp", name, live])
    if not ctx.dry:
        cur["status"] = "rolled_back"
        rec["status"] = "active"
        reg["active"] = target
        reg["events"].append({"date": ctx.now(), "event": "rollback", "from": cur["version"], "to": target})
        save_registry(path, reg)
        ctx.say("  dashboard: " + str(_publisher(ctx).publish_active(target, name)))
    ctx.say(f"live model '{live}' now points at {target} ({name}).")
    return target


# ---- step 1: export check
def export_check(train_rows: list, held_rows: list, share: float = C.HELD_OUT_SHARE, min_items: int = 1) -> dict:
    need = ("id", "block", "source", "held_out", "messages", "target")
    for name, rows in (("train", train_rows), ("heldout", held_rows)):
        for r in rows:
            miss = [k for k in need if k not in r]
            if miss:
                raise PipelineError(f"{name} export row {str(r.get('id'))[:30]} lacks {miss}. This is not the current export format.")
            if r["block"] not in ("tie", "th"):
                raise PipelineError(f"{name} export row {str(r['id'])[:30]} has block {r['block']!r}.")
    if any(r["held_out"] for r in train_rows):
        raise PipelineError("The training export has held-out rows. Export /api/teach/export/train.")
    if any(not r["held_out"] for r in held_rows):
        raise PipelineError("The held-out export has rows that are not held out. Export /api/teach/export/heldout.")
    for r in train_rows + held_rows:
        if C.held_out_id(r["id"], share) != bool(r["held_out"]):
            raise PipelineError(f"Item {str(r['id'])[:30]}: the held_out flag does not match the id hash (share {share}).")
    ti, hi = {r["id"] for r in train_rows}, {r["id"] for r in held_rows}
    if ti & hi:
        raise PipelineError(f"{len(ti & hi)} item(s) are in both exports.")
    if any(i.startswith(C.WEAK_PREFIX) for i in hi):
        raise PipelineError("A public-corpus Teach item (weak_) is in the held-out export. Weak items never enter held-out.")
    if any(i.startswith(C.BENCH_PREFIX) for i in ti):
        raise PipelineError("A benchmark item (bench_) is in the training export. Benchmarks never train.")
    if len(ti) < min_items:
        raise PipelineError(f"Only {len(ti)} training items; need {min_items}.")
    return {"train_items": len(ti), "heldout_items": len(hi), "rows_with_teacher_answers": sum(1 for r in train_rows + held_rows if r.get("teacher_answers"))}


# ---- training
def lora_yaml(lora: dict) -> str:
    return ("lora_parameters:\n"
            f"  rank: {lora['rank']}\n  scale: {lora['alpha'] / lora['rank']}\n  dropout: {lora['dropout']}\n"
            f"num_layers: {lora['num_layers']}\n")


def lora_cmd(cfg: dict, hf: str, data_dir: str, adapter_dir: str, iters: int, yaml_path: str, resume: str | None) -> list:
    lo, es = cfg["lora"], cfg["early_stopping"]
    cmd = ["mlx_lm.lora", "--model", hf, "--train", "--data", data_dir, "--adapter-path", adapter_dir, "-c", yaml_path, "--iters", iters,
           "--batch-size", lo["batch_size"], "--learning-rate", lo["lr"], "--seed", lo["seed"], "--max-seq-length", lo["max_seq_length"],
           "--steps-per-eval", es["eval_every"], "--save-every", es["eval_every"]]
    if lo.get("grad_accumulation_steps", 1) > 1:
        cmd += ["--grad-accumulation-steps", lo["grad_accumulation_steps"]]
    if lo.get("grad_checkpoint"):
        cmd.append("--grad-checkpoint")                 # trades speed for memory: a long chat at batch 2 ran out of Metal memory on the 48 GB Mac without it
    if lo["mask_prompt"]:
        cmd.append("--mask-prompt")
    if resume:
        cmd += ["--resume-adapter-file", resume]
    return cmd


def parse_val_loss(text: str):
    v = re.findall(r"Val loss\s+([0-9]*\.?[0-9]+)", text or "")
    return float(v[-1]) if v else None


def iters_for(epochs: float, n_examples: int, batch: int) -> int:
    return max(1, math.ceil(epochs * n_examples / batch))


def train_stage(ctx: Ctx, name: str, hf: str, data_dir: str, adapter_dir: str, n_examples: int, resume: str | None) -> dict:
    cfg = ctx.cfg
    es, lo = cfg["early_stopping"], cfg["lora"]
    total = iters_for(cfg["stages"][name]["epochs"], n_examples, lo["batch_size"])
    chunk = max(1, es["eval_every"])
    os.makedirs(adapter_dir, exist_ok=True) if not ctx.dry else None
    yaml_path = os.path.join(adapter_dir, "lora_config.yaml")
    if not ctx.dry:
        with open(yaml_path, "w") as f:
            f.write(lora_yaml(lo))
    cur, best_path = os.path.join(adapter_dir, "adapters.safetensors"), os.path.join(adapter_dir, "best_adapters.safetensors")
    ctx.say(f"{name}: {n_examples} examples{' (placeholder: data not built in a dry run)' if ctx.dry else ''}, {total} iterations in chunks of {chunk}")
    best, bad, done, hist = math.inf, 0, 0, []
    while done < total:
        n = min(chunk, total - done)
        _, out = ctx.run(lora_cmd(cfg, hf, data_dir, adapter_dir, n, yaml_path, resume))
        if ctx.dry:
            ctx.say(f"  (dry run: the real run repeats this in chunks until {total} iterations or early stopping)")
            return {"dry": True}
        val = parse_val_loss(out)
        hist.append(val)
        if not os.path.exists(cur):
            raise PipelineError(f"{name}: mlx_lm.lora did not write {cur}")
        if val is not None and val < best - es["min_delta"]:
            best, bad = val, 0
            shutil.copyfile(cur, best_path)
        else:
            bad += 1
        resume, done = cur, done + n
        if bad >= es["patience"]:
            ctx.say(f"{name}: validation loss stopped improving, early stop at iteration {done}")
            break
    if best == math.inf:
        raise PipelineError(f"{name}: no validation loss in the mlx_lm.lora output, so early stopping and the best adapter cannot be chosen.")
    shutil.copyfile(best_path, cur)
    return {"iters_run": done, "iters_planned": total, "best_val_loss": best, "val_history": hist, "early_stopped": done < total}


# ---- serving
def modelfile_text(path: str, base_ollama: str, gguf: str, adapter_dir: str) -> str:
    if path == "adapter":
        return f"FROM {base_ollama}\nADAPTER {adapter_dir}\n"
    return f"FROM {gguf}\n" + TEMPLATE


def serve(ctx: Ctx, run_dir: str, model_key: str, adapter_dir: str, ollama_name: str) -> dict:
    cfg = ctx.cfg
    sv, m = cfg["serve"], cfg["models"][model_key]
    mf = os.path.join(run_dir, "Modelfile")
    if sv["path"] == "fuse":
        if not sv.get("llama_cpp_dir") and ctx.dry:
            ctx.say("  (serve.llama_cpp_dir is not set: set it before a real run)")
            sv = dict(sv, llama_cpp_dir="<LLAMA_CPP_DIR>")
        if not sv.get("llama_cpp_dir"):
            raise PipelineError("serve.llama_cpp_dir is not set. The fuse path needs a llama.cpp checkout (convert_hf_to_gguf.py and llama-quantize).")
        lc = sv["llama_cpp_dir"]
        fused, f16, q = os.path.join(run_dir, "fused"), os.path.join(run_dir, "model-f16.gguf"), os.path.join(run_dir, "model.gguf")
        fuse = ["mlx_lm.fuse", "--model", m["hf"], "--adapter-path", adapter_dir, "--save-path", fused]
        if m.get("quantized"):
            fuse.append("--dequantize")          # (mlx-lm 0.32 spells it --dequantize; --de-quantize is refused, found on the Mac 2026-11-29) a 4-bit QLoRA base is merged in 16-bit, then re-quantised for Ollama
        ctx.run(fuse)
        copy_base_tokenizer(ctx, m["hf"], fused)
        ctx.run([sv.get("convert_python") or sys.executable, os.path.join(lc, "convert_hf_to_gguf.py"), fused, "--outfile", f16, "--outtype", "f16"])
        ctx.run([os.path.join(lc, "build", "bin", "llama-quantize"), f16, q, sv["quant"]])
        text = modelfile_text("fuse", m["ollama"], os.path.abspath(q), adapter_dir)
    else:
        if sv.get("adapter_convert_cmd"):
            ctx.run(list(sv["adapter_convert_cmd"]))
        text = modelfile_text("adapter", m["ollama"], "", os.path.abspath(adapter_dir))
    if not ctx.dry:
        with open(mf, "w") as f:
            f.write(text)
    else:
        ctx.say(f"  Modelfile ({mf}):\n" + "\n".join("    " + x for x in text.splitlines()))
    ctx.run(["ollama", "create", ollama_name, "-f", mf])
    return {"path": sv["path"], "modelfile": mf}


# ---- baseline cache
def baseline_report(ctx: Ctx, held_rows: list, held_sha: str, model_key: str, ceiling) -> str:
    cfg = ctx.cfg
    name = cfg["models"][model_key]["ollama"]
    prompt = C.sha256_bytes(ER.SYSTEM.encode())[:8]
    d = ctx.p(cfg["paths"]["workdir"], "baseline", f"{re.sub(r'[^A-Za-z0-9._-]', '_', name)}_{held_sha[:8]}_{prompt}")
    if os.path.exists(os.path.join(d, "report.json")):
        ctx.say(f"baseline report found (same model, held-out file and prompt): {d}")
        return d
    ctx.say(f"baseline eval of {name} on {len(held_rows)} held-out rows")
    if ctx.dry:
        ctx.say(f"  $ python3 eval_report.py {cfg['paths']['heldout_export']} --model {name} --out {d}")
        return d
    ev = cfg["eval"]
    ER.run(held_rows, ctx.client_factory(name), d, name, ev["samples"], _engine(ctx), ceiling, ev["n_boot"], ev["seed"], held_sha)
    return d


def _engine(ctx: Ctx):
    p = ctx.cfg["eval"].get("engine_preds")
    return json.load(open(ctx.p(p))) if p else None


# ---- the whole run
def run_pipeline(ctx: Ctx, model_key: str | None = None) -> dict:
    cfg = ctx.cfg
    model_key = model_key or cfg["base"]
    m = cfg["models"][model_key]
    pa = cfg["paths"]
    reg_path = ctx.p(pa["models_json"])
    reg = load_registry(reg_path)
    version = next_version(reg)
    run_dir = ctx.p(pa["workdir"], version)
    data_dir, agg_dir = os.path.join(run_dir, "data"), os.path.join(run_dir, "agg")
    ctx.say(f"== run {version}, base {model_key} ({m['hf']}){' [dry run]' if ctx.dry else ''}")

    ctx.say("== 1. export check")
    tr_path, he_path = ctx.p(pa["train_export"]), ctx.p(pa["heldout_export"])
    have = os.path.exists(tr_path) and os.path.exists(he_path)
    if not have and not ctx.dry:
        raise PipelineError(f"Export files not found: {tr_path}, {he_path}")
    if not have:
        ctx.say("  (dry run: export files are not here yet, so the check and the python steps are only described)")
        train_rows = held_rows = []
    else:
        train_rows, held_rows = C.read_jsonl(tr_path), C.read_jsonl(he_path)
    # Research rows have their own tasks and their own held-out rule (whole chats), so they are set apart before the Training Lab checks
    train_rows, research_train = RS.split(train_rows)
    held_rows, research_held = RS.split(held_rows)
    if {RS.chat_of(r) for r in research_train} & {RS.chat_of(r) for r in research_held}:
        raise PipelineError("A research chat is in both exports.")
    if have:
        ctx.say(f"  research rows: {len(research_train)} for training, {len(research_held)} held out")
        ctx.say("  " + json.dumps(export_check(train_rows, held_rows, cfg["curriculum"].get("heldout_share", C.HELD_OUT_SHARE), 0 if ctx.dry or research_train else 1)))
    held_sha = C.sha256_file(he_path) if have else "0" * 64

    ctx.say("== 2. aggregate (consensus, agreement, human ceiling)")
    ceiling = None
    if have and not ctx.dry and train_rows and held_rows:
        ag = cfg["aggregate"]
        A.run(train_rows, os.path.join(agg_dir, "train"), ag["method"], ag["gate"])
        A.run(held_rows, os.path.join(agg_dir, "heldout"), ag["method"], ag["gate"])
        ceiling = json.load(open(os.path.join(agg_dir, "heldout", "ceiling.json")))
        if ceiling.get("n_items", 0) == 0:
            ceiling = None
    else:
        ctx.say(f"  $ python3 aggregate.py {pa['train_export']} --out {agg_dir}/train ; python3 aggregate.py {pa['heldout_export']} --out {agg_dir}/heldout")

    ctx.say("== 3. build_curriculum")
    cu = cfg["curriculum"]
    cons_path = os.path.join(agg_dir, "train", "consensus_gold.jsonl")
    if have and not ctx.dry:
        policy, purpose = RT.load(), cfg.get("purpose", "research")
        if purpose == "commercial" and any(RT.quarantined(w, policy) for w in pa["weak"]):
            raise PipelineError("A quarantined file (Claude-derived data) is listed for a commercial run: " + ", ".join(w for w in pa["weak"] if RT.quarantined(w, policy)))
        weak_rows = [r for w in pa["weak"] for r in C.read_jsonl(ctx.p(w))]
        train_rows, drop_gold = RT.filter_rows(train_rows, purpose, policy)
        weak_rows, drop_weak = RT.filter_rows(weak_rows, purpose, policy)
        research_train, drop_research = RT.filter_rows(research_train, purpose, policy)
        every = train_rows + research_train + weak_rows
        rights_info = {"purpose": purpose, "data_rights": RT.run_rights(every, purpose, policy), "dropped": dict(drop_gold + drop_weak + drop_research),
                       "summary": RT.summary(every, policy)["by_code"]}
        ctx.say(f"  rights: purpose {purpose}, run data_rights {rights_info['data_rights']}, dropped {rights_info['dropped'] or 'none'}")
        if not train_rows and not research_train:
            raise PipelineError("No training rows are left after the rights filter. Check data_rights.json or run with purpose research.")
        man = BC.build(train_rows, weak_rows, held_rows, data_dir, cu["weak_max_share"], cu["gold_repeat"], cfg["lora"]["seed"], cu["valid_share"],
                       cu.get("heldout_share", C.HELD_OUT_SHARE), cu["calm_share"], consensus_rows=C.read_jsonl(cons_path) if cu["use_consensus"] and train_rows and os.path.exists(cons_path) else None,
                       consensus_only=cu["consensus_only"], inputs={tr_path: C.sha256_file(tr_path), he_path: held_sha}, max_seq_tokens=cfg["lora"]["max_seq_length"] - 396, research_rows=research_train)
        ctx.say(f"  stage0 {man['counts']['stage0_train']} weak, stage1 {man['counts']['stage1_train']} gold, valid {man['counts']['valid']}; weak share {man['shares']['weak_of_all_training_examples']:.0%}")
        n0, n1 = man["counts"]["stage0_train"], man["counts"]["stage1_train"]
        manifest_sha = C.sha256_file(os.path.join(data_dir, "manifest.json"))
    else:
        ctx.say(f"  $ python3 build_curriculum.py {pa['train_export']} --heldout {pa['heldout_export']} --weak {' '.join(pa['weak'])} --out {data_dir}")
        n0, n1, manifest_sha = 100, 100, "0" * 64
        rights_info = {"purpose": cfg.get("purpose", "research"), "data_rights": "research_only", "dropped": {}, "summary": {}}

    ctx.say("== 4. baseline eval")
    base_dir = baseline_report(ctx, held_rows, held_sha, model_key, ceiling) if held_rows or ctx.dry else ""

    ctx.say("== 5. train: stage 0 (weak), then stage 1 (gold, resumed from stage 0)")
    ad0, ad1 = os.path.join(run_dir, "adapters", "stage0"), os.path.join(run_dir, "adapters", "stage1")
    s0 = train_stage(ctx, "stage0", m["hf"], os.path.join(data_dir, "stage0"), ad0, n0, None) if n0 else {"skipped": "no weak data"}
    resume = os.path.join(ad0, "adapters.safetensors") if n0 else None
    s1 = train_stage(ctx, "stage1", m["hf"], os.path.join(data_dir, "stage1"), ad1, n1, resume)

    ctx.say("== 6. fuse, convert, ollama create")
    cand = f"{cfg['serve']['ollama_name']}-{version}"
    sv = serve(ctx, run_dir, model_key, ad1, cand)

    ctx.say("== 7. eval on held-out, then the gate")
    rep_dir = os.path.join(run_dir, "report")
    parts = None
    verdict = {"verdict": "dry-run"}
    if research_held and not ctx.dry:                          # part by part, on research chats the model never saw
        parts = RS.score(research_held, RS.ollama(cfg["eval"]["url"], cand))
        before = RS.score(research_held, RS.ollama(cfg["eval"]["url"], m["ollama"]))      # the same chats, the model before training
        for name, p in parts.items():
            p.update({"before_" + k: before[name][k] for k in ("hit", "false_alarm", "missed")})
        C.write_json(os.path.join(run_dir, "research_report.json"), parts)
        ctx.say("  research parts: " + json.dumps(parts))
    if not ctx.dry and not held_rows:
        verdict = {"verdict": "inconclusive"}                  # no human benchmark yet: research parts are reported, nothing goes live
    elif not ctx.dry:
        ev = cfg["eval"]
        ER.run(held_rows, ctx.client_factory(cand), rep_dir, cand, ev["samples"], _engine(ctx), ceiling, ev["n_boot"], ev["seed"], held_sha)
        verdict = G.evaluate(json.load(open(os.path.join(base_dir, "report.json"))), json.load(open(os.path.join(rep_dir, "report.json"))), ev["min_chats"], ev["n_boot"], ev["seed"])
        ctx.say(G.table(verdict))
        C.write_json(os.path.join(run_dir, "gate.json"), verdict)
    else:
        ctx.say(f"  $ python3 eval_report.py {pa['heldout_export']} --model {cand} --out {rep_dir}\n  $ python3 gate.py {base_dir}/report.json {rep_dir}/report.json")

    ctx.say("== 8. record")
    passed = verdict["verdict"] == "pass"
    compat = "untested"
    if not ctx.dry and os.path.exists(os.path.join(rep_dir, "report.json")):
        mets = (json.load(open(os.path.join(rep_dir, "report.json"))).get("columns") or {}).get("model", {}).get("metrics", {})
        inv, order = (mets.get("invalid_json_rate") or {}).get("value"), (mets.get("order_violation_rate") or {}).get("value")
        compat = "pass" if inv == 0 and order == 0 else ("fail" if inv is not None else "untested")      # structured output: valid JSON in the marks format, T, I, E order kept
    gguf = os.path.join(run_dir, "model.gguf")
    rec_extra = {"task": "marks", "purpose": rights_info["purpose"], "data_rights": rights_info["data_rights"], "rights_dropped": rights_info["dropped"],
                 "rights_summary": rights_info["summary"], "compat": compat, "taxonomy_version": taxonomy_version(),
                 "artifact_sha256": C.sha256_file(gguf) if (not ctx.dry and os.path.exists(gguf)) else None,
                 "parts": parts,
                 "train_config": {k: cfg["lora"][k] for k in ("rank", "alpha", "lr", "batch_size", "max_seq_length", "num_layers") if k in cfg["lora"]}}
    rec = {**rec_extra, "version": version, "date": ctx.now(), "base": m["hf"], "base_key": model_key, "ollama_model": cand, "path": sv["path"], "data_manifest_sha256": manifest_sha,
           "report": os.path.join(rep_dir, "report.json"), "baseline_report": os.path.join(base_dir, "report.json"), "gate": verdict["verdict"],
           "training": {"stage0": s0, "stage1": s1}, "lora": cfg["lora"]}
    if ctx.dry:
        ctx.say(f"  would append {version} to {reg_path}; a PASS would run: ollama cp {cand} {cfg['serve']['ollama_name']}")
        return {"version": version, "dry_run": True}
    reg = record_result(reg, rec, passed)
    if passed:
        ctx.run(["ollama", "cp", cand, cfg["serve"]["ollama_name"]])
        ctx.say(f"PASS: {version} is live as '{cfg['serve']['ollama_name']}'. Previous: {reg['records'][-1]['previous_version']}.")
    else:
        ctx.say(f"{verdict['verdict'].upper()}: {version} is recorded as rejected. The live model '{cfg['serve']['ollama_name']}' is unchanged.")
    save_registry(reg_path, reg)
    pub = _publisher(ctx)
    has_report = os.path.exists(os.path.join(rep_dir, "report.json"))
    if pub.enabled and (has_report or parts):
        gate_doc = verdict if isinstance(verdict, dict) else None
        counts = json.load(open(os.path.join(data_dir, "manifest.json")))["counts"] if os.path.exists(os.path.join(data_dir, "manifest.json")) else None
        entry = PM.build_entry(reg["records"][-1], json.load(open(os.path.join(rep_dir, "report.json"))) if has_report else None, gate_doc, counts)
        ctx.say("  dashboard: " + str(pub.publish_entry(entry)))
        if passed:
            ctx.say("  dashboard: " + str(pub.publish_active(version, cfg["serve"]["ollama_name"])))
        pub.flush()
    return {"version": version, "verdict": verdict["verdict"], "active": reg["active"]}


def doctor(ctx: Ctx) -> dict:
    tools = {t: bool(ctx.which(t)) for t in ("ollama", "mlx_lm.lora", "mlx_lm.fuse")}
    lc = ctx.cfg["serve"].get("llama_cpp_dir")
    tools["llama.cpp convert_hf_to_gguf.py"] = bool(lc and os.path.exists(os.path.join(lc, "convert_hf_to_gguf.py")))
    for k, v in tools.items():
        ctx.say(f"  {'ok     ' if v else 'MISSING'} {k}")
    if tools["ollama"] and not ctx.dry:
        try:
            ctx.say("  " + ctx.runner(["ollama", "--version"], None)[1].strip())
        except Exception:
            pass
    ctx.say("  The adapter path needs an Ollama and model family that load LoRA adapters AND an adapter in a format Ollama reads (mlx adapters are not PEFT format: set serve.adapter_convert_cmd). "
            "The fuse path (default) needs llama.cpp. Check the Ollama docs for your version.")
    return tools


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    r = sub.add_parser("run"); r.add_argument("--config", default="pipeline.json"); r.add_argument("--dry-run", action="store_true")
    r.add_argument("--base", choices=["7b", "14b"]); r.add_argument("--path", choices=["fuse", "adapter"])
    b = sub.add_parser("rollback"); b.add_argument("--config", default="pipeline.json"); b.add_argument("--to"); b.add_argument("--dry-run", action="store_true")
    d = sub.add_parser("doctor"); d.add_argument("--config", default="pipeline.json")
    i = sub.add_parser("init"); i.add_argument("--config", default="pipeline.json")
    o = ap.parse_args(argv)
    if o.cmd == "init":
        if os.path.exists(o.config):
            sys.exit(f"{o.config} exists.")
        C.write_json(o.config, DEFAULTS); print("wrote", o.config); return
    if o.cmd is None:
        ap.print_help(); return
    cfg = load_cfg(o.config)
    if getattr(o, "path", None):
        cfg["serve"]["path"] = o.path
    ctx = Ctx(cfg, dry=getattr(o, "dry_run", False))
    try:
        if o.cmd == "run":
            run_pipeline(ctx, o.base)
        elif o.cmd == "rollback":
            rollback(ctx, o.to)
        else:
            doctor(ctx)
    except PipelineError as e:
        sys.exit(f"STOPPED: {e}")


if __name__ == "__main__":
    main()
