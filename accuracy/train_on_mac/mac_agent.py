#!/usr/bin/env python3
"""The Mac training agent: one job at a time, from Teach answers to a registered Ollama model. Built from the existing pipeline pieces
(build_dataset, run_pipeline.train_stage / serve / record_result, eval_report, rights, publish_model).

  python3 mac_agent.py check                                    # tools, memory, disk: what a run needs and what is missing
  python3 mac_agent.py smoke --db PATH/teach.db                 # the first real cycle: Teach answers in a local teach.db -> dataset -> LoRA -> GGUF -> Ollama -> registry
  python3 mac_agent.py smoke --master https://host --key-env HERMIT_WORKER_KEY     # the same, fetching the answers from Master with the worker key

Every job writes <workdir>/agent/<job>/status.json after each step (step, state, numbers, errors), so a dashboard can show real progress, and keeps a lock file
so two jobs never share the Mac's memory. A job stops cleanly with a plain reason when the data is too little, a tool is missing or memory is short.

The smoke job is an INTEGRATION test, not a quality claim: a small Apache-2.0 base (Qwen2.5-0.5B-Instruct), few steps, research_only data rights.
It proves that a human judgement from Teach Play changes model weights and ends as a registered Ollama model. It never makes anything live."""
import argparse, array, datetime, json, math, os, platform, shutil, struct, subprocess, sys, tempfile, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C, build_dataset as BD, research_tasks as R, rights as RT, run_pipeline as RP, publish_model as PM

SMOKE_MODEL = {"hf": "Qwen/Qwen2.5-0.5B-Instruct", "ollama": "qwen2.5:0.5b", "quantized": False, "licence": "Apache-2.0"}
NEED = {"smoke": {"mem_gb": 6, "disk_gb": 8}, "7b": {"mem_gb": 30, "disk_gb": 40}, "14b": {"mem_gb": 36, "disk_gb": 40}}


class AgentError(Exception):
    pass


# ---- resources ------------------------------------------------------------------------------------------------------------
def mac_memory(runner=subprocess.run) -> dict:
    """Total and available memory in GB on macOS (vm_stat: free + inactive + speculative pages). Other systems: total only."""
    out = {"total_gb": None, "available_gb": None}
    try:
        out["total_gb"] = round(int(runner(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True).stdout.strip()) / 2**30, 1)
        vm = runner(["vm_stat"], capture_output=True, text=True).stdout
        page = int(vm.split("page size of ")[1].split(" ")[0]) if "page size of " in vm else 16384
        pages = {l.split(":")[0].strip(): int(l.split(":")[1].strip().rstrip(".")) for l in vm.splitlines()[1:] if ":" in l and l.split(":")[1].strip().rstrip(".").isdigit()}
        free = sum(pages.get(k, 0) for k in ("Pages free", "Pages inactive", "Pages speculative"))
        out["available_gb"] = round(free * page / 2**30, 1)
    except Exception:
        pass
    return out


def check(workdir: str, kind: str = "smoke", which=shutil.which, mem=None, disk=None, plat=None) -> dict:
    mem = mem or mac_memory()
    du = disk or shutil.disk_usage(workdir if os.path.exists(workdir) else os.path.dirname(os.path.abspath(workdir)) or ".")
    free_disk = round(du.free / 2**30, 1)
    tools = {t: bool(which(t)) for t in ("mlx_lm.lora", "mlx_lm.fuse", "ollama")}
    need = NEED[kind]
    problems = [f"missing {t}" for t, ok in tools.items() if not ok]
    system, machine = plat or (platform.system(), platform.machine())
    if system != "Darwin" or machine != "arm64":
        problems.append(f"mlx needs an Apple-silicon Mac (this is {system} {machine})")
    if mem.get("available_gb") is not None and mem["available_gb"] < need["mem_gb"]:
        problems.append(f"only {mem['available_gb']} GB memory available, need {need['mem_gb']} GB: close large apps or stop other Ollama models")
    if free_disk < need["disk_gb"]:
        problems.append(f"only {free_disk} GB disk free, need {need['disk_gb']} GB")
    return {"tools": tools, "memory": mem, "disk_free_gb": free_disk, "need": need, "ok": not problems, "problems": problems}


# ---- lock and status -----------------------------------------------------------------------------------------------------
class Job:
    def __init__(self, workdir: str, kind: str, now=None):
        self.now = now or (lambda: datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
        self.workdir = os.path.abspath(workdir)
        self.id = f"{kind}-{self.now()}"
        self.dir = os.path.join(self.workdir, "agent", self.id)
        self.lock = os.path.join(self.workdir, "agent", "agent.lock")
        self.status = {"job": self.id, "kind": kind, "state": "starting", "step": None, "steps": [], "started": time.time(), "error": None}

    def __enter__(self):
        os.makedirs(self.dir, exist_ok=True)
        if os.path.exists(self.lock):
            try:
                other = json.load(open(self.lock))
                os.kill(int(other["pid"]), 0)                      # still running: refuse
                raise AgentError(f"Another training job is running ({other.get('job')}). One job at a time keeps the Mac's memory safe.")
            except (ProcessLookupError, ValueError, KeyError, OSError):
                pass                                               # a stale lock from a job that died: take it over
        json.dump({"pid": os.getpid(), "job": self.id, "since": time.time()}, open(self.lock, "w"))
        self.save(); return self

    def __exit__(self, et, ev, tb):
        if ev is not None:
            self.status.update(state="failed", error=str(ev)[:500])
        elif self.status["state"] not in ("failed", "stopped"):
            self.status["state"] = "completed"
        self.status["finished"] = time.time(); self.save()
        try:
            os.remove(self.lock)
        except OSError:
            pass
        return False

    def step(self, name: str, **info):
        self.status["step"] = name; self.status["state"] = "running"
        self.status["steps"].append({"name": name, "at": time.time(), **info}); self.save()
        print(f"[{self.id}] {name} {json.dumps(info) if info else ''}", flush=True)

    def save(self):
        C.write_json(os.path.join(self.dir, "status.json"), self.status)
        report(self.status)


def report(status: dict, opener=urllib.request.urlopen) -> bool:
    """Tells Master where the job is, when HERMIT_MASTER_URL and HERMIT_WORKER_KEY are set. Numbers and step names only. A failure never stops the job."""
    url, key = os.environ.get("HERMIT_MASTER_URL", "").strip().rstrip("/"), os.environ.get("HERMIT_WORKER_KEY", "").strip()
    if not url or not key:
        return False
    try:
        body = json.dumps({k: status.get(k) for k in ("job", "kind", "state", "step", "started", "finished", "error", "steps", "dataset")}).encode()
        req = urllib.request.Request(url + "/api/contribute/worker/status", body, {"Content-Type": "application/json", "X-Hermit-Worker-Key": key}, method="POST")
        with opener(req, timeout=10) as r:
            return r.status == 200
    except Exception:
        return False


# ---- data ---------------------------------------------------------------------------------------------------------------
def pull_from_db(db_path: str, out_dir: str) -> tuple:
    """Exports from a COPY of a local teach.db with the dashboard's own export code (same rows as /api/teach/export/*). The original file is never opened for writing."""
    tmp = tempfile.mkdtemp()
    copy = os.path.join(tmp, "teach.db"); shutil.copyfile(db_path, copy)
    os.environ["HERMIT_DATA"] = tmp; os.environ["HERMIT_TEACH_DB"] = copy
    sys.path.insert(0, os.path.join(HERE, "..", "..", "owner-dashboard"))
    import importlib, teach_store as TS
    TS = importlib.reload(TS); TS.PATH = copy
    train, held = TS.export_rows(False), TS.export_rows(True)
    C.write_jsonl(os.path.join(out_dir, "teach_train.jsonl"), train); C.write_jsonl(os.path.join(out_dir, "teach_heldout.jsonl"), held)
    return train, held


def pull_from_master(url: str, key: str, out_dir: str, opener=urllib.request.urlopen) -> tuple:
    rows = {}
    for name in ("train", "heldout"):
        req = urllib.request.Request(url.rstrip("/") + f"/api/contribute/worker/export/{name}", headers={"X-Hermit-Worker-Key": key})
        with opener(req, timeout=60) as r:
            rows[name] = [json.loads(x) for x in r.read().decode("utf-8").splitlines() if x.strip()]
    C.write_jsonl(os.path.join(out_dir, "teach_train.jsonl"), rows["train"]); C.write_jsonl(os.path.join(out_dir, "teach_heldout.jsonl"), rows["heldout"])
    return rows["train"], rows["heldout"]


def provenance(rows: list) -> dict:
    """How the human labels were given: counts of answer modes and taxonomy versions over every rater answer in the rows."""
    modes, tax = {}, {}
    for r in rows:
        for a in r.get("teacher_answers") or []:
            modes[a.get("mode", "unknown")] = modes.get(a.get("mode", "unknown"), 0) + 1
            tv = a.get("taxonomy_version") or "none"; tax[tv] = tax.get(tv, 0) + 1
    return {"answer_modes": modes, "taxonomy_versions": tax}


def build_examples(train_rows: list, data_dir: str, blind_only: bool = False) -> dict:
    """Complete items (both blocks answered) -> mlx chat examples. blind_only keeps only rows whose latest answer was given blind in Play."""
    if blind_only:
        train_rows = [r for r in train_rows if (r.get("teacher_answers") or [{}])[0].get("mode") == "play_blind"]
    plain, research = R.split(train_rows)
    items = BD.merge(plain)
    out = {"train": [], "valid": []}
    for k, it in sorted(items.items()):
        out[BD.split(k)].append(BD.example(it))
    for chat, ex in R.examples(research):
        out[BD.split(chat)].append(ex)
    ids = sorted(set(items) | {R.chat_of(r) for r in research})
    if not out["valid"] and len(out["train"]) > 1:
        out["valid"].append(out["train"].pop())
    if len(ids) < 2 or not out["train"]:
        raise AgentError(f"Not enough data: {len(ids)} finished chats; training needs at least 2. Answer more chats in the Research Lab or the Training Lab.")
    os.makedirs(data_dir, exist_ok=True)
    for name, ex in out.items():
        C.write_jsonl(os.path.join(data_dir, name + ".jsonl"), ex)
    return {"items": len(ids), "train": len(out["train"]), "valid": len(out["valid"]), "item_ids": ids}


# ---- weight check -------------------------------------------------------------------------------------------------------
def lora_b_norms(path: str, limit: int = 3) -> list:
    """L2 norms of the first lora_b tensors in an mlx adapter file. LoRA starts every lora_b at zero, so a norm above 0 proves training moved the weights."""
    with open(path, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]; head = json.loads(f.read(n)); head.pop("__metadata__", None)
        out = []
        for k in sorted(k for k in head if k.endswith("lora_b"))[:limit]:
            o, dt = head[k]["data_offsets"], head[k]["dtype"]
            f.seek(8 + n + o[0]); b = f.read(o[1] - o[0])
            if dt == "F32":
                a = array.array("f"); a.frombytes(b); vals = list(a)
            elif dt in ("BF16", "F16"):
                a = array.array("H"); a.frombytes(b)
                vals = [struct.unpack("<f", struct.pack("<I", x << 16))[0] for x in a] if dt == "BF16" else [struct.unpack("<e", struct.pack("<H", x))[0] for x in a]
            else:
                continue
            out.append({"tensor": k, "l2": round(math.sqrt(sum(v * v for v in vals)), 6)})
    return out


# ---- the smoke job ------------------------------------------------------------------------------------------------------
def smoke_cfg(workdir: str, base_cfg: dict | None = None, iters: int = 30) -> dict:
    cfg = RP.merge_cfg(RP.DEFAULTS, base_cfg or {})
    cfg["models"]["0.5b"] = {k: SMOKE_MODEL[k] for k in ("hf", "ollama", "quantized")}
    cfg["lora"].update(rank=8, alpha=16, num_layers=8, lr=1e-4, batch_size=1, grad_accumulation_steps=1, max_seq_length=2048)
    cfg["early_stopping"].update(eval_every=max(5, iters // 3), patience=10)
    cfg["serve"]["quant"] = "Q8_0"
    cfg["purpose"] = "research"
    cfg["paths"]["workdir"] = workdir
    return cfg


def smoke(args, runner=None, which=shutil.which, client_factory=None, mem=None, disk=None, plat=None) -> dict:
    workdir = os.path.abspath(args.workdir)
    os.makedirs(workdir, exist_ok=True)
    base_cfg = json.load(open(args.config)) if args.config and os.path.exists(args.config) else {}
    cfg = smoke_cfg(workdir, base_cfg, args.iters)
    with Job(workdir, "smoke") as job:
        job.step("check")
        chk = check(workdir, "smoke", which, mem, disk, plat)
        job.status["check"] = chk
        if not chk["ok"] and not args.dry_run:
            raise AgentError("The Mac is not ready: " + "; ".join(chk["problems"]))

        job.step("pull")
        if args.db:
            train, held = pull_from_db(args.db, job.dir)
        elif args.master:
            key = os.environ.get(args.key_env or "HERMIT_WORKER_KEY", "")
            if not key:
                raise AgentError(f"Set the environment variable {args.key_env or 'HERMIT_WORKER_KEY'} to the worker key shown in the Training Lab.")
            train, held = pull_from_master(args.master, key, job.dir)
        else:
            raise AgentError("Give --db (a local teach.db) or --master (the Master address).")
        prov = provenance(train)
        job.step("rights", **{"rows": len(train), "heldout_rows": len(held), **RT.summary(train, RT.load())})
        data_rights = RT.run_rights(train, "research", RT.load())

        job.step("dataset")
        data_dir = os.path.join(job.dir, "data")
        ds = build_examples(train, data_dir, blind_only=args.blind_only)
        job.status["dataset"] = {k: ds[k] for k in ("items", "train", "valid")}; job.status["provenance"] = prov

        ctx = RP.Ctx(cfg, runner=runner, dry=args.dry_run, client_factory=client_factory, workdir_base=workdir)
        adapter = os.path.join(job.dir, "adapters")
        job.step("train", base=SMOKE_MODEL["hf"], iters=args.iters)
        cfg["stages"]["stage1"]["epochs"] = max(1, args.iters * cfg["lora"]["batch_size"]) / max(1, ds["train"])
        tr = RP.train_stage(ctx, "stage1", SMOKE_MODEL["hf"], data_dir, adapter, ds["train"], None)
        job.status["training"] = tr

        norms = []
        if not args.dry_run:
            norms = lora_b_norms(os.path.join(adapter, "adapters.safetensors"))
            job.status["weight_check"] = {"lora_b_norms": norms, "changed": any(x["l2"] > 0 for x in norms)}
            if not any(x["l2"] > 0 for x in norms):
                raise AgentError("The adapter weights did not move (every lora_b norm is 0): training did not update the model.")

        name = f"felixa-marks-{job.id}"
        job.step("export", ollama_model=name)
        sv = RP.serve(ctx, job.dir, "0.5b", adapter, name)
        gguf = os.path.join(job.dir, "model.gguf")

        job.step("format_check")
        compat, fmt = "untested", None
        if not args.dry_run:
            ask = (client_factory or (lambda m: __import__("eval_report").ollama_client(cfg["eval"]["url"], m)))(name)
            probe = list(C.items_from_rows(R.split(held)[0]).values())[:3] or list(C.items_from_rows(train).values())[:1]
            ok = 0
            from marks_task import parse_answer
            for it in probe:
                msgs = it["messages"]
                try:
                    ok += parse_answer(ask(msgs, 0.0), len(msgs)) is not None
                except Exception:
                    pass
            fmt = {"probed": len(probe), "valid_answers": ok, "on": "held-out chats" if held else "a training chat (not an evaluation)"}
            compat = "pass" if ok == len(probe) else "fail"
        job.status["format_check"] = fmt

        job.step("register")
        reg_path = os.path.join(workdir, "models.json")
        reg = RP.load_registry(reg_path)
        rec = {"version": RP.next_version(reg), "date": datetime.date.today().isoformat(), "base": SMOKE_MODEL["hf"], "base_key": "0.5b", "ollama_model": name,
               "path": sv["path"], "task": "marks", "purpose": "research", "data_rights": data_rights, "compat": compat,
               "gate": "inconclusive", "gate_reason": "integration test: no human benchmark, no comparison", "taxonomy_version": RP.taxonomy_version(),
               "artifact_sha256": C.sha256_file(gguf) if os.path.exists(gguf) else None, "data_manifest_sha256": C.sha256_file(os.path.join(data_dir, "train.jsonl")),
               "train_config": {k: cfg["lora"][k] for k in ("rank", "alpha", "lr", "batch_size", "max_seq_length", "num_layers")},
               "training": {"stage1": tr}, "weight_check": norms, "provenance": prov, "items": ds["item_ids"], "job": job.id}
        if not args.dry_run:
            reg = RP.record_result(reg, rec, passed=False)                 # an integration test is never live
            RP.save_registry(reg_path, reg)
        job.status["registered"] = {"version": rec["version"], "registry": reg_path, "status": "rejected (integration test, never live)"}
        pub = RP._publisher(ctx)
        if pub.enabled and not args.dry_run:
            job.status["published"] = pub.publish_entry(PM.build_entry(reg["records"][-1], None, {"verdict": "inconclusive", "rows": []}, {"gold_train_items": ds["items"]}))
        job.step("done", version=rec["version"], ollama_model=name)
        return job.status


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    c = sub.add_parser("check"); c.add_argument("--workdir", default="runs-agent"); c.add_argument("--kind", default="smoke", choices=list(NEED))
    s = sub.add_parser("smoke"); s.add_argument("--workdir", default="runs-agent"); s.add_argument("--db"); s.add_argument("--master"); s.add_argument("--key-env")
    s.add_argument("--config", default="pipeline.json"); s.add_argument("--iters", type=int, default=30); s.add_argument("--blind-only", action="store_true"); s.add_argument("--dry-run", action="store_true")
    o = ap.parse_args(argv)
    try:
        if o.cmd == "check":
            r = check(o.workdir, o.kind); print(json.dumps(r, indent=1)); sys.exit(0 if r["ok"] else 1)
        elif o.cmd == "smoke":
            r = smoke(o); print(json.dumps({k: r.get(k) for k in ("job", "state", "dataset", "weight_check", "format_check", "registered")}, indent=1))
        else:
            ap.print_help()
    except (AgentError, RP.PipelineError) as e:
        sys.exit(f"STOPPED: {e}")


if __name__ == "__main__":
    main()
