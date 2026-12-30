"""Mac agent: unit tests and one SIMULATED integration run (fake mlx, fake llama.cpp, fake Ollama). These prove the wiring only; the real run happens on the Mac."""
import array, json, os, struct, sys, tempfile, types, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mac_agent as MA, common as C

MSGS = [{"who": "P1", "text": "ok round two"}, {"who": "P2", "text": "sure"}, {"who": "P1", "text": "you went the wrong way again"}, {"who": "P2", "text": "whatever"}]


def rows(n, mode="play_blind"):
    out = []
    for i in range(n):
        for block, target in (("tie", {"T": 1, "I": 2, "E": None, "B": None}), ("th", {"tox": [2], "hr": [], "de": []})):
            out.append({"id": f"c{i}", "block": block, "source": "sample", "held_out": False, "messages": MSGS, "target": target, "label_source": "human",
                        "teacher_answers": [{"rater": "RTR-001", "target": target, "mode": mode, "taxonomy_version": "2026.12.08-import"}]})
    return out


def write_adapter(path, value):
    vals = array.array("f", [value] * 8).tobytes()
    head = json.dumps({"model.layers.0.self_attn.q_proj.lora_b": {"dtype": "F32", "shape": [2, 4], "data_offsets": [0, len(vals)]}}).encode()
    with open(path, "wb") as f:
        f.write(struct.pack("<Q", len(head))); f.write(head); f.write(vals)


class Units(unittest.TestCase):
    def test_too_little_data_stops_with_a_plain_reason(self):
        with self.assertRaises(MA.AgentError) as cm: MA.build_examples(rows(1), tempfile.mkdtemp())
        self.assertIn("Answer more chats", str(cm.exception))

    def test_blind_only_keeps_answers_given_before_any_reveal(self):
        mixed = rows(3) + [dict(r, id="d" + r["id"], teacher_answers=[dict(r["teacher_answers"][0], mode="desk_ai_shown")]) for r in rows(3)]
        self.assertEqual(MA.build_examples(mixed, tempfile.mkdtemp())["items"], 6)
        self.assertEqual(MA.build_examples(mixed, tempfile.mkdtemp(), blind_only=True)["items"], 3)

    def test_provenance_counts_modes_and_taxonomy_versions(self):
        p = MA.provenance(rows(2) + rows(1, mode="play_after_reveal"))
        self.assertEqual(p["answer_modes"], {"play_blind": 4, "play_after_reveal": 2}); self.assertEqual(p["taxonomy_versions"], {"2026.12.08-import": 6})

    def test_lora_b_norm_is_zero_before_training_and_positive_after(self):
        d = tempfile.mkdtemp(); a, b = os.path.join(d, "a.safetensors"), os.path.join(d, "b.safetensors")
        write_adapter(a, 0.0); write_adapter(b, 0.5)
        self.assertEqual(MA.lora_b_norms(a)[0]["l2"], 0.0); self.assertGreater(MA.lora_b_norms(b)[0]["l2"], 0)

    def test_one_job_at_a_time(self):
        d = tempfile.mkdtemp()
        with MA.Job(d, "smoke"):
            with self.assertRaises(MA.AgentError): MA.Job(d, "smoke", now=lambda: "second").__enter__()
        with MA.Job(d, "smoke", now=lambda: "third") as j:                       # the lock is gone after the first job
            self.assertEqual(j.status["state"], "starting")

    def test_check_names_what_is_missing(self):
        r = MA.check(tempfile.mkdtemp(), "14b", which=lambda t: None, mem={"total_gb": 48, "available_gb": 20}, disk=types.SimpleNamespace(free=5 * 2**30), plat=("Linux", "x86_64"))
        self.assertFalse(r["ok"]); txt = " ".join(r["problems"])
        for word in ("mlx_lm.lora", "ollama", "20 GB memory", "5.0 GB disk", "Apple-silicon"): self.assertIn(word, txt)


class SimulatedRun(unittest.TestCase):
    """SIMULATED: every external tool is a fake. It checks the order of steps, the lock, the status file and the registry record, not real training."""

    def test_the_whole_smoke_job_with_fake_tools(self):
        d = tempfile.mkdtemp(); exports = os.path.join(d, "exp"); os.makedirs(exports)
        calls = []

        def runner(cmd, cwd=None):
            calls.append(cmd)
            if cmd[0] == "mlx_lm.lora":
                ad = cmd[cmd.index("--adapter-path") + 1]; os.makedirs(ad, exist_ok=True); write_adapter(os.path.join(ad, "adapters.safetensors"), 0.25)
                return 0, "Iter 10: Val loss 1.234\n"
            if cmd[0].endswith("llama-quantize"):
                open(cmd[2], "wb").write(b"GGUF-fake")
            return 0, ""

        cfgp = os.path.join(d, "pipeline.json"); json.dump({"serve": {"llama_cpp_dir": "/fake/llama.cpp"}}, open(cfgp, "w"))
        orig_pull, orig_tok = MA.pull_from_db, MA.RP.copy_base_tokenizer
        MA.pull_from_db = lambda db, out: (rows(4), [])
        MA.RP.copy_base_tokenizer = lambda ctx, hf, fused: None
        try:
            args = types.SimpleNamespace(workdir=d, db="x.db", master=None, key_env=None, config=cfgp, iters=10, blind_only=False, dry_run=False)
            st = MA.smoke(args, runner=runner, which=lambda t: "/bin/" + t, client_factory=lambda name: (lambda msgs, t: '{"T": 1, "I": 2, "E": null, "B": null, "toxic": [2], "high_risk": [], "de_escalation": []}'),
                          mem={"total_gb": 48, "available_gb": 40}, disk=types.SimpleNamespace(free=500 * 2**30), plat=("Darwin", "arm64"))
        finally:
            MA.pull_from_db, MA.RP.copy_base_tokenizer = orig_pull, orig_tok
        self.assertEqual([s["name"] for s in st["steps"]], ["check", "pull", "rights", "dataset", "train", "export", "format_check", "register", "done"])
        self.assertTrue(st["weight_check"]["changed"]); self.assertEqual(st["format_check"]["valid_answers"], 1)
        reg = json.load(open(os.path.join(d, "models.json")))
        rec = reg["records"][-1]
        self.assertEqual((rec["status"], rec["data_rights"], rec["compat"], rec["task"], rec["gate"]), ("rejected", "research_only", "pass", "marks", "inconclusive"))
        self.assertIsNone(reg["active"])                                                   # an integration test never goes live
        self.assertEqual(rec["provenance"]["answer_modes"], {"play_blind": 8})
        names = [c[0].rsplit("/", 1)[-1] for c in calls]
        self.assertEqual(names[:2], ["mlx_lm.lora", "mlx_lm.lora"])                              # 10 steps in chunks of 5, resumed from the first chunk's adapter
        self.assertEqual([n for n in names[2:] if not n.startswith("python")], ["mlx_lm.fuse", "llama-quantize", "ollama"])
        self.assertFalse(os.path.exists(os.path.join(d, "agent", "agent.lock")))


if __name__ == "__main__":
    unittest.main()


class ReportToMaster(unittest.TestCase):
    def test_report_sends_numbers_only_and_never_raises(self):
        import mac_agent as A
        seen = []
        class R:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *a): return False
        def opener(req, timeout=0): seen.append((req.full_url, req.headers.get("X-hermit-worker-key"), json.loads(req.data))); return R()
        os.environ.pop("HERMIT_MASTER_URL", None); os.environ.pop("HERMIT_WORKER_KEY", None)
        self.assertFalse(A.report({"state": "running"}, opener))                                    # not set: nothing is sent
        os.environ["HERMIT_MASTER_URL"] = "https://m.example/"; os.environ["HERMIT_WORKER_KEY"] = "k" * 30
        try:
            self.assertTrue(A.report({"job": "j", "state": "running", "step": "pull", "secret_field": "x"}, opener))
            self.assertEqual(seen[0][0], "https://m.example/api/contribute/worker/status"); self.assertNotIn("secret_field", seen[0][2])
            def boom(req, timeout=0): raise OSError("down")
            self.assertFalse(A.report({"state": "running"}, boom))                                  # a failure never stops the job
        finally:
            os.environ.pop("HERMIT_MASTER_URL", None); os.environ.pop("HERMIT_WORKER_KEY", None)
