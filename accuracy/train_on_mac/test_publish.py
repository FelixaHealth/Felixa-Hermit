import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C, publish_model as PM, run_pipeline as P
from test_pipeline import FakeMac, write_inputs, factory, cfg_for, registry


def _tok(d):
    tok = os.path.join(d, "base_tokenizer"); os.makedirs(tok, exist_ok=True)
    for name in P.TOKENIZER_FILES:
        open(os.path.join(tok, name), "w").write("{}")
    return tok


class FakeHttp:
    def __init__(self, status=200):
        self.status, self.calls = status, []

    def __call__(self, method, url, headers, body):
        self.calls.append((method, url, headers, json.loads(body)))
        if isinstance(self.status, Exception):
            raise self.status
        return self.status, "ok"


def pub(d, http, enabled=True, key="secret-key"):
    return PM.Publisher({"enabled": enabled, "url": "https://dash.example/", "key_env": "HERMIT_KEY"}, os.path.join(d, "outbox"), http=http, env={"HERMIT_KEY": key} if key else {})


ENTRY = {"version": "v1", "date": "2026-11-27"}


class PublisherRules(unittest.TestCase):
    def test_sends_json_with_the_key_header_to_the_right_path(self):
        with tempfile.TemporaryDirectory() as d:
            h = FakeHttp()
            r = pub(d, h).publish_entry(ENTRY)
            self.assertTrue(r["sent"])
            m, url, headers, body = h.calls[0]
            self.assertEqual((m, url, headers["X-Hermit-Key"], body), ("POST", "https://dash.example/api/models", "secret-key", {"entry": ENTRY}))
            self.assertFalse(os.path.exists(os.path.join(d, "outbox")))

    def test_active_event(self):
        with tempfile.TemporaryDirectory() as d:
            h = FakeHttp()
            pub(d, h).publish_active("v2", "hermit-marks")
            self.assertEqual(h.calls[0][1], "https://dash.example/api/models/active")
            self.assertEqual((h.calls[0][3]["version"], h.calls[0][3]["ollama_model"]), ("v2", "hermit-marks"))

    def test_off_means_nothing_is_sent(self):
        with tempfile.TemporaryDirectory() as d:
            h = FakeHttp()
            self.assertFalse(pub(d, h, enabled=False).publish_entry(ENTRY)["sent"]); self.assertEqual(h.calls, [])

    def test_missing_key_sends_nothing_and_never_prints_a_key(self):
        with tempfile.TemporaryDirectory() as d:
            h = FakeHttp()
            r = pub(d, h, key="").publish_entry(ENTRY)
            self.assertFalse(r["sent"]); self.assertEqual(h.calls, []); self.assertTrue(os.listdir(os.path.join(d, "outbox")))

    def test_unreachable_server_queues_and_flush_retries(self):
        with tempfile.TemporaryDirectory() as d:
            r = pub(d, FakeHttp(OSError("down"))).publish_entry(ENTRY)
            self.assertFalse(r["sent"]); self.assertEqual(len(os.listdir(os.path.join(d, "outbox"))), 1)
            h = FakeHttp()
            self.assertEqual(pub(d, h).flush(), {"sent": 1, "left": 0}); self.assertEqual(os.listdir(os.path.join(d, "outbox")), [])

    def test_refusal_is_kept_not_raised(self):
        with tempfile.TemporaryDirectory() as d:
            r = pub(d, FakeHttp(401)).publish_entry(ENTRY)
            self.assertEqual((r["sent"], r["status"]), (False, 401)); self.assertEqual(len(os.listdir(os.path.join(d, "outbox"))), 1)

    def test_same_payload_queues_once(self):
        with tempfile.TemporaryDirectory() as d:
            p = pub(d, FakeHttp(500)); p.publish_entry(ENTRY); p.publish_entry(ENTRY)
            self.assertEqual(len(os.listdir(os.path.join(d, "outbox"))), 1)


class PipelineHook(unittest.TestCase):
    def run_it(self, d, tuned_change, http):
        held = write_inputs(d)
        cfg = cfg_for(d, publish={"enabled": True, "url": "https://dash.example", "key_env": "HERMIT_KEY"})
        out = []
        ctx = P.Ctx(cfg, runner=FakeMac(), client_factory=factory(held, tuned_change), now=lambda: "2026-11-27", out=out.append, workdir_base=d)
        ctx.http, ctx.env = http, {"HERMIT_KEY": "secret-key"}
        ctx.tokenizer_dir = _tok(d)
        return P.run_pipeline(ctx), out

    def test_a_passing_run_publishes_the_entry_then_the_active_model(self):
        with tempfile.TemporaryDirectory() as d:
            h = FakeHttp()
            r, out = self.run_it(d, lambda i, m: m, h)
            self.assertEqual(r["verdict"], "pass")
            self.assertEqual([c[1].split("dash.example")[1] for c in h.calls], ["/api/models", "/api/models/active"])
            e = h.calls[0][3]["entry"]
            self.assertEqual((e["version"], e["gate"], e["status"], e["ollama_model"]), ("v1", "pass", "active", "hermit-marks-v1"))
            for k in ("T_exact", "I_exact", "E_exact", "toxic_precision", "toxic_recall", "high_risk_recall", "false_alarms_per_100"):
                self.assertIn(k, e["report"])
            self.assertTrue(e["n_train_chats"] and e["n_heldout_chats"])
            self.assertTrue(e["gate_rows"]); self.assertEqual(len(e["content_sha256"]), 64)
            self.assertNotIn("secret-key", "\n".join(out))

    def test_a_failing_run_publishes_the_entry_but_no_active_change(self):
        with tempfile.TemporaryDirectory() as d:
            h = FakeHttp()
            r, _ = self.run_it(d, lambda i, m: {**m, "I": None}, h)
            self.assertNotEqual(r["verdict"], "pass")
            self.assertEqual([c[1].split("dash.example")[1] for c in h.calls], ["/api/models"])
            self.assertEqual(h.calls[0][3]["entry"]["status"], "rejected")

    def test_dashboard_down_never_fails_the_run(self):
        with tempfile.TemporaryDirectory() as d:
            r, _ = self.run_it(d, lambda i, m: m, FakeHttp(OSError("down")))
            self.assertEqual(r["verdict"], "pass"); self.assertTrue(os.listdir(os.path.join(d, "runs", "publish_outbox")))

    def test_payload_holds_numbers_and_names_only(self):
        with tempfile.TemporaryDirectory() as d:
            h = FakeHttp()
            self.run_it(d, lambda i, m: m, h)
            text = json.dumps(h.calls[0][3])
            self.assertNotIn("@", text)
            for bad in ("messages", "text", "email", "teacher", "RTR-"):
                self.assertNotIn(f'"{bad}"', text)

    def test_rollback_tells_the_dashboard(self):
        with tempfile.TemporaryDirectory() as d:
            h = FakeHttp()
            self.run_it(d, lambda i, m: m, h)
            held = C.read_jsonl(os.path.join(d, "teach_heldout.jsonl"))
            cfg = cfg_for(d, publish={"enabled": True, "url": "https://dash.example", "key_env": "HERMIT_KEY"})
            # a second passing version, then roll back to v1
            ctx = P.Ctx(cfg, runner=FakeMac(), client_factory=factory(held, lambda i, m: m), now=lambda: "2026-11-28", out=lambda s: None, workdir_base=d)
            ctx.http, ctx.env = h, {"HERMIT_KEY": "secret-key"}
            ctx.tokenizer_dir = _tok(d)
            P.run_pipeline(ctx)
            reg = registry(d)
            self.assertEqual(reg["active"], "v2")
            h.calls.clear()
            P.rollback(ctx, "v1")
            self.assertEqual(h.calls[0][1], "https://dash.example/api/models/active")
            self.assertEqual(h.calls[0][3]["version"], "v1")


if __name__ == "__main__":
    unittest.main()
