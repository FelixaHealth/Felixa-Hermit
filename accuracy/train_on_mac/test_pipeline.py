import json, os, re, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C, fixtures_marks as F, run_pipeline as P
from test_eval_gate import client_for, t_late
from test_curriculum import weak_rows


class FakeMac:
    """Stands in for mlx_lm, llama.cpp and ollama: records every command, writes the adapter files and prints validation losses."""
    def __init__(self, val_losses=None):
        self.cmds, self.val_losses, self.calls = [], list(val_losses or []), 0

    def __call__(self, cmd, cwd=None):
        self.cmds.append(list(cmd))
        if cmd[0] == "mlx_lm.lora":
            ad = cmd[cmd.index("--adapter-path") + 1]
            os.makedirs(ad, exist_ok=True)
            self.calls += 1
            with open(os.path.join(ad, "adapters.safetensors"), "w") as f:
                f.write(f"weights after call {self.calls}")
            v = self.val_losses.pop(0) if self.val_losses else 1.0 / (1 + self.calls)
            return 0, f"Iter 1: Val loss {v + 1:.3f}, Val took 1s\nIter 5: Train loss 1.0\nIter 5: Val loss {v:.3f}, Val took 1s\n"
        return 0, ""

    def names(self):
        return [c[0] if not c[0].endswith("python3") else c[1] for c in self.cmds]


def cfg_for(d, path="fuse", **over):
    cfg = P.merge_cfg(P.DEFAULTS, {"paths": {"weak": ["weak.jsonl"]}, "early_stopping": {"eval_every": 5, "patience": 2}, "stages": {"stage0": {"epochs": 1}, "stage1": {"epochs": 1}},
                                   "eval": {"min_chats": 30, "n_boot": 40}, "serve": {"path": path, "llama_cpp_dir": os.path.join(d, "llama.cpp")}, **over})
    return cfg


def write_inputs(d):
    C.write_jsonl(os.path.join(d, "teach_train.jsonl"), F.mixed_rows(20, 6, 4, False))
    held = F.mixed_rows(24, 8, 8, True, "h")
    C.write_jsonl(os.path.join(d, "teach_heldout.jsonl"), held)
    C.write_jsonl(os.path.join(d, "weak.jsonl"), weak_rows(30, 30, n_hr=10))
    return held


def factory(held, tuned_change):
    def make(model):
        if model.startswith("hermit-marks-v"):
            return client_for(held, tuned_change)
        return client_for(held, t_late)               # the baseline puts T one message late
    return make


def ctx_for(d, mac, held, tuned_change, path="fuse", dry=False, day="2026-11-27"):
    out = []
    ctx = P.Ctx(cfg_for(d, path), runner=mac, dry=dry, client_factory=factory(held, tuned_change), now=lambda: day, out=out.append, workdir_base=d)
    ctx.log = out
    tok = os.path.join(d, "base_tokenizer"); os.makedirs(tok, exist_ok=True)
    for name in P.TOKENIZER_FILES:
        open(os.path.join(tok, name), "w").write("{}")
    ctx.tokenizer_dir = tok
    return ctx


def registry(d):
    return json.load(open(os.path.join(d, "models.json")))


class Orchestration(unittest.TestCase):
    def test_passing_run_end_to_end(self):
        with tempfile.TemporaryDirectory() as d:
            held = write_inputs(d)
            mac = FakeMac()
            ctx = ctx_for(d, mac, held, lambda i, m: m)
            r = P.run_pipeline(ctx)
            self.assertEqual((r["verdict"], r["active"]), ("pass", "v1"))
            names = [c[0] for c in mac.cmds]
            seq = [n for n in names if n in ("mlx_lm.lora", "mlx_lm.fuse")]
            self.assertEqual(seq[-1], "mlx_lm.fuse"); self.assertEqual(set(seq[:-1]), {"mlx_lm.lora"})         # all training before the fuse
            self.assertLess(names.index("mlx_lm.fuse"), names.index("ollama")); self.assertEqual(mac.cmds[-1][:2], ["ollama", "cp"])
            self.assertEqual(mac.cmds[-1][2:], ["hermit-marks-v1", "hermit-marks"])
            lora = [c for c in mac.cmds if c[0] == "mlx_lm.lora"]
            s0 = [c for c in lora if "stage0" in c[c.index("--data") + 1]]
            s1 = [c for c in lora if "stage1" in c[c.index("--data") + 1]]
            self.assertTrue(s0 and s1)
            self.assertNotIn("--resume-adapter-file", s0[0]); self.assertIn("--resume-adapter-file", s1[0])
            self.assertIn("stage0", s1[0][s1[0].index("--resume-adapter-file") + 1])                    # stage 1 resumes from the stage 0 adapter
            for c in lora:
                self.assertIn("--mask-prompt", c); self.assertEqual(c[c.index("--learning-rate") + 1], "1e-05"); self.assertEqual(c[c.index("--seed") + 1], "7")
            y = open(os.path.join(d, "runs/v1/adapters/stage0/lora_config.yaml")).read()
            self.assertIn("rank: 16", y); self.assertIn("scale: 2.0", y)
            self.assertTrue(any(c[0].endswith("llama-quantize") for c in mac.cmds))
            self.assertTrue(os.path.exists(os.path.join(d, "runs/v1/fused/tokenizer_config.json")))      # base tokenizer copied in before the conversion
            mf = open(os.path.join(d, "runs/v1/Modelfile")).read()
            self.assertTrue(mf.startswith("FROM ") and "model.gguf" in mf and "<|im_end|>" in mf)
            reg = registry(d)
            rec = reg["records"][0]
            self.assertEqual((reg["active"], rec["status"], rec["gate"], rec["previous_version"], rec["date"], rec["base"]), ("v1", "active", "pass", None, "2026-11-27", "Qwen/Qwen2.5-7B-Instruct"))
            self.assertEqual(rec["data_manifest_sha256"], C.sha256_file(os.path.join(d, "runs/v1/data/manifest.json")))
            self.assertTrue(os.path.exists(os.path.join(d, rec["report"])) if not os.path.isabs(rec["report"]) else os.path.exists(rec["report"]))
            self.assertTrue(os.path.exists(os.path.join(d, "runs/v1/agg/heldout/ceiling.json")))

    def test_failing_model_never_replaces_a_passing_one(self):
        with tempfile.TemporaryDirectory() as d:
            held = write_inputs(d)
            P.run_pipeline(ctx_for(d, FakeMac(), held, lambda i, m: m))
            mac = FakeMac()
            def worse(iid, m):
                return dict(m, hr=[]) if m.get("hr") else m                   # High Risk recall falls
            r = P.run_pipeline(ctx_for(d, mac, held, worse))
            self.assertEqual((r["verdict"], r["active"]), ("fail", "v1"))
            self.assertNotIn(["ollama", "cp", "hermit-marks-v2", "hermit-marks"], mac.cmds)
            reg = registry(d)
            self.assertEqual([x["status"] for x in reg["records"]], ["active", "rejected"]); self.assertEqual(reg["active"], "v1")

    def test_baseline_is_cached_per_heldout_file(self):
        with tempfile.TemporaryDirectory() as d:
            held = write_inputs(d)
            made = []
            def fac(model):
                made.append(model)
                return factory(held, lambda i, m: m)(model)
            for _ in range(2):
                ctx = P.Ctx(cfg_for(d), runner=FakeMac(), client_factory=fac, now=lambda: "2026-11-27", out=lambda s: None, workdir_base=d)
                ctx.tokenizer_dir = os.path.join(d, "base_tokenizer"); os.makedirs(ctx.tokenizer_dir, exist_ok=True)
                open(os.path.join(ctx.tokenizer_dir, "tokenizer.json"), "w").write("{}")
                P.run_pipeline(ctx)
            self.assertEqual(made.count("qwen2.5:7b"), 1)

    def test_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            held = write_inputs(d)
            for _ in range(2):
                P.run_pipeline(ctx_for(d, FakeMac(), held, lambda i, m: m))
            reg = registry(d)
            self.assertEqual(reg["active"], "v2"); self.assertEqual(reg["records"][1]["previous_version"], "v1")
            mac = FakeMac()
            ctx = ctx_for(d, mac, held, lambda i, m: m, day="2026-12-01")
            self.assertEqual(P.rollback(ctx), "v1")
            self.assertEqual(mac.cmds, [["ollama", "cp", "hermit-marks-v1", "hermit-marks"]])
            reg = registry(d)
            self.assertEqual((reg["active"], reg["records"][1]["status"], reg["records"][0]["status"]), ("v1", "rolled_back", "active"))
            self.assertEqual(reg["events"][0]["to"], "v1")
            with self.assertRaises(P.PipelineError): P.rollback(ctx)                  # v1 has no previous version

    def test_rollback_refuses_a_version_that_did_not_pass(self):
        with tempfile.TemporaryDirectory() as d:
            held = write_inputs(d)
            P.run_pipeline(ctx_for(d, FakeMac(), held, lambda i, m: m))
            P.run_pipeline(ctx_for(d, FakeMac(), held, lambda i, m: dict(m, hr=[]) if m.get("hr") else m))
            P.run_pipeline(ctx_for(d, FakeMac(), held, lambda i, m: m))
            with self.assertRaises(P.PipelineError): P.rollback(ctx_for(d, FakeMac(), held, lambda i, m: m), "v2")

    def test_adapter_path_writes_an_adapter_modelfile_and_does_not_fuse(self):
        with tempfile.TemporaryDirectory() as d:
            held = write_inputs(d)
            mac = FakeMac()
            P.run_pipeline(ctx_for(d, mac, held, lambda i, m: m, path="adapter"))
            self.assertNotIn("mlx_lm.fuse", [c[0] for c in mac.cmds])
            mf = open(os.path.join(d, "runs/v1/Modelfile")).read()
            self.assertIn("FROM qwen2.5:7b", mf); self.assertIn("ADAPTER ", mf)

    def test_fuse_path_needs_llama_cpp(self):
        with tempfile.TemporaryDirectory() as d:
            held = write_inputs(d)
            ctx = ctx_for(d, FakeMac(), held, lambda i, m: m)
            ctx.cfg["serve"]["llama_cpp_dir"] = None
            with self.assertRaises(P.PipelineError): P.run_pipeline(ctx)

    def test_14b_dequantizes_before_converting(self):
        with tempfile.TemporaryDirectory() as d:
            held = write_inputs(d)
            mac = FakeMac()
            P.run_pipeline(ctx_for(d, mac, held, lambda i, m: m), "14b")
            fuse = next(c for c in mac.cmds if c[0] == "mlx_lm.fuse")
            self.assertIn("--de-quantize", fuse); self.assertIn("mlx-community/Qwen2.5-14B-Instruct-4bit", fuse)

    def test_dry_run_prints_every_command_and_runs_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            held = write_inputs(d)
            mac = FakeMac()
            ctx = ctx_for(d, mac, held, lambda i, m: m, dry=True)
            P.run_pipeline(ctx)
            text = "\n".join(ctx.log)
            for needle in ("mlx_lm.lora", "mlx_lm.fuse", "convert_hf_to_gguf.py", "llama-quantize", "ollama create hermit-marks-v1", "eval_report.py", "gate.py", "build_curriculum.py", "aggregate.py"):
                self.assertIn(needle, text)
            self.assertEqual(mac.cmds, [])
            self.assertFalse(os.path.exists(os.path.join(d, "models.json"))); self.assertFalse(os.path.exists(os.path.join(d, "runs")))

    def test_dry_run_works_before_the_exports_exist(self):
        with tempfile.TemporaryDirectory() as d:
            ctx = ctx_for(d, FakeMac(), [], lambda i, m: m, dry=True)
            P.run_pipeline(ctx)
            self.assertIn("mlx_lm.lora", "\n".join(ctx.log))

    def test_a_failing_command_stops_the_run(self):
        with tempfile.TemporaryDirectory() as d:
            held = write_inputs(d)
            def boom(cmd, cwd=None):
                return (1, "") if cmd[0] == "mlx_lm.fuse" else FakeMac()(cmd, cwd)
            with self.assertRaises(P.PipelineError): P.run_pipeline(ctx_for(d, boom, held, lambda i, m: m))
            self.assertFalse(os.path.exists(os.path.join(d, "models.json")))


class LoraFlags(unittest.TestCase):
    def test_memory_flags_are_on_by_default(self):
        cmd = P.lora_cmd(P.DEFAULTS, "m", "d", "a", 10, "y.yaml", None)
        self.assertIn("--grad-checkpoint", cmd); self.assertEqual(str(cmd[cmd.index("--grad-accumulation-steps") + 1]), "2")
        self.assertEqual(str(cmd[cmd.index("--batch-size") + 1]), "1")


class Training(unittest.TestCase):
    def test_early_stopping_keeps_the_best_adapter(self):
        with tempfile.TemporaryDirectory() as d:
            mac = FakeMac([1.0, 0.8, 0.9, 0.95, 1.2, 1.3])            # best at the second chunk, then two chunks without a gain
            ctx = P.Ctx(cfg_for(d, stages={"stage1": {"epochs": 100}}), runner=mac, out=lambda s: None, workdir_base=d)
            res = P.train_stage(ctx, "stage1", "m", os.path.join(d, "data"), os.path.join(d, "ad"), 10, None)
            self.assertTrue(res["early_stopped"]); self.assertEqual(res["best_val_loss"], 0.8); self.assertEqual(res["iters_run"], 20)       # 4 chunks of 5
            self.assertEqual(open(os.path.join(d, "ad/adapters.safetensors")).read(), "weights after call 2")
            resumes = [c[c.index("--resume-adapter-file") + 1] for c in mac.cmds if "--resume-adapter-file" in c]
            self.assertEqual(len(resumes), len(mac.cmds) - 1)

    def test_missing_validation_loss_is_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            def quiet(cmd, cwd=None):
                ad = cmd[cmd.index("--adapter-path") + 1]; os.makedirs(ad, exist_ok=True); open(os.path.join(ad, "adapters.safetensors"), "w").write("w")
                return 0, "no losses here"
            ctx = P.Ctx(cfg_for(d), runner=quiet, out=lambda s: None, workdir_base=d)
            with self.assertRaises(P.PipelineError): P.train_stage(ctx, "stage1", "m", "data", os.path.join(d, "ad"), 10, None)

    def test_pieces(self):
        self.assertEqual(P.parse_val_loss("Iter 1: Val loss 2.5, x\nIter 9: Val loss 1.25, y"), 1.25)
        self.assertIsNone(P.parse_val_loss("nothing"))
        self.assertEqual(P.iters_for(2, 100, 4), 50); self.assertEqual(P.iters_for(1, 3, 4), 1)
        self.assertIn("scale: 2.0", P.lora_yaml({"rank": 16, "alpha": 32, "dropout": 0.0, "num_layers": 16}))


class ExportCheck(unittest.TestCase):
    def test_ok_and_each_error(self):
        tr, he = F.mixed_rows(5, 2, 1, False), F.mixed_rows(3, 1, 0, True, "h")
        self.assertEqual(P.export_check(tr, he)["train_items"], 8)
        for bad_tr, bad_he, text in [(tr + he[:2], he, "held-out rows"), (tr, tr[:2], "not held out"), ([dict(tr[0], held_out=True)] + tr[1:], he, "held-out rows"),
                                     ([{k: v for k, v in tr[0].items() if k != "target"}], he, "lacks"), (tr, [dict(r, id=tr[0]["id"], held_out=True) for r in he[:1]], "hash"),
                                     (tr + F.rows_for(F.make_ids(1, False, "bench_")[0], F.ESC), he, "benchmark")]:
            with self.assertRaises(P.PipelineError, msg=text) as e:
                P.export_check(bad_tr, bad_he)
            self.assertIn(text.split()[0], str(e.exception))
        wid = next(f"weak_x{k}" for k in range(500) if C.held_out_id(f"weak_x{k}"))
        with self.assertRaises(P.PipelineError): P.export_check(tr, he + F.rows_for(wid, F.ESC, held=True))


class Registry(unittest.TestCase):
    def test_record_rules(self):
        reg = {"schema": 1, "active": None, "records": [], "events": []}
        P.record_result(reg, {"version": "v1"}, False)
        self.assertIsNone(reg["active"])                                           # a first failure leaves nothing live
        P.record_result(reg, {"version": "v2"}, True)
        P.record_result(reg, {"version": "v3"}, True)
        self.assertEqual((reg["active"], reg["records"][2]["previous_version"], reg["records"][1]["status"]), ("v3", "v2", "superseded"))


if __name__ == "__main__":
    unittest.main()
