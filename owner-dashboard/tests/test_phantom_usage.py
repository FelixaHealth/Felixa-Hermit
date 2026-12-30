"""Phantom reports what a paid read used (model and token numbers, never text) and it lands on the organization's bill once. A pretend engine, no provider is called."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_licence_signin import Licence
import licensing as L, store


class Usage(Licence):
    def report(self, auth, **over):
        body = {"ref": "7-abc", "model": "gpt-4o-mini", "calls": 3, "tokens_in": 1_000_000, "tokens_out": 100_000, **over}
        return self.call("POST", "/api/license/usage", body, headers=auth, host=f"127.0.0.1:{self.port}")

    def line(self, oid):
        return next(o for o in store.billing()["organizations"] if o["id"] == oid)

    def test_tokens_are_billed_once(self):
        oid, a = self.device("Phantom Co")
        self.assertEqual(self.report(a)[0], 200); self.assertEqual(self.report(a)[0], 200)
        self.assertEqual(self.line(oid)["tokens"], 1_100_000)
        self.assertEqual(self.line(oid)["ai_cost_cents"], 21)          # 0.15 + 0.06 USD
        with store.db() as c:
            row = c.execute("SELECT u.service, u.model, u.calls, u.app FROM usage u JOIN workplaces w ON w.id=u.workplace_id WHERE w.org_id=?", (oid,)).fetchall()
        self.assertEqual([tuple(r) for r in row], [("openai_api", "gpt-4o-mini", 3, "phantom")])

    def test_claude_is_counted_as_claude(self):
        oid, a = self.device("Claude Co")
        self.assertEqual(self.report(a, model="claude-haiku-5-5")[0], 200)
        with store.db() as c:
            self.assertEqual(c.execute("SELECT service FROM usage u JOIN workplaces w ON w.id=u.workplace_id WHERE w.org_id=?", (oid,)).fetchone()[0], "anthropic_api")

    def test_bad_reports_are_refused(self):
        oid, a = self.device("Bad Co")
        for over in ({"model": "made-up"}, {"tokens_in": -1}, {"tokens_out": 10**9}, {"calls": True}, {"ref": ""}, {"ref": "x" * 41}):
            self.assertEqual(self.report(a, **over)[0], 400, over)
        self.assertEqual(self.report({"Authorization": "Bearer " + "x" * 40})[0], 401)
        self.assertEqual(self.line(oid)["tokens"], 0)


for _n in [n for n in dir(Licence) if n.startswith("test_")]: setattr(Usage, _n, None)
del Licence

if __name__ == "__main__":
    unittest.main()
