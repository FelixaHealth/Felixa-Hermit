"""Pull mode of the master: the three worker routes, their key, the lease, and the end to end path with the real pull worker. Fake engine, made-up chats, no network."""
import json, os, re, subprocess, sys, tempfile, threading, time, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_contribute import Base, chat, ORIGIN
import config, contribute as C, teach_store as TS, pull_worker as PW, teach_ingest as I

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WKEY = "w" * 40
PENDING, COMPLETE, FAIL = "/api/contribute/inbox/pending", "/api/contribute/inbox/complete", "/api/contribute/inbox/fail"
WH = {"X-Hermit-Worker-Key": WKEY}


class Pull(Base):
    def setUp(self):
        super().setUp()
        self.keep_w = {k: getattr(config, k) for k in ("WORKER_KEY", "CONTRIB_WORKER", "CLIENT_IP_HEADER")}
        self.keep_cc = {k: getattr(C, k) for k in ("RETRY_MAX", "RETRY_DELAY", "LEASE_SECONDS", "WORKER_PER_MINUTE", "WORKER_BAD_KEYS")}
        config.WORKER_KEY = WKEY; config.CONTRIB_WORKER = "pull"; config.CLIENT_IP_HEADER = ""
        C.RETRY_MAX = 3; C.RETRY_DELAY = 0
        C._WHITS.clear(); C._WBAD.clear()

    def tearDown(self):
        super().tearDown()
        for k, v in self.keep_w.items(): setattr(config, k, v)
        for k, v in self.keep_cc.items(): setattr(C, k, v)

    # helpers
    def pend(self, n=1, headers=WH):
        return self.call("GET", f"{PENDING}?limit={n}", headers=headers)

    def read(self, chat_row):
        """What the real pull worker's reader makes of a leased chat (the fake engine, local readers only)."""
        return PW.read_chat(chat_row["messages"], lambda: False)

    def done(self, cid, items, stats=None, headers=WH):
        return self.call("POST", COMPLETE, {"chat_id": cid, "items": items, "stats": stats or {"windows": len(items)}}, headers=headers)

    def shared(self, n=0, day=1):
        reg = self.register(); self.assertEqual(self.share(reg, chat(n, day))[0], 202); return reg

    def row(self, cid=None):
        rows = self.inbox(); return rows[0] if cid is None else next(r for r in rows if r["chat_id"] == cid)

    def stored(self):
        with TS.db() as c:
            return [{k: r[k] for k in ("id", "source", "consent", "messages", "reader_a", "reader_b", "a", "b", "blocks", "stages", "held_out", "lang", "pattern", "gold", "suggestions")}
                    for r in c.execute("SELECT * FROM items ORDER BY id")]


class Lease(Pull):
    def test_a_pending_call_leases_a_chat_with_masked_text_only(self):
        reg = self.shared()
        s, d, r = self.pend(); self.assertEqual(s, 200)
        (c,) = d["chats"]; self.assertEqual(set(c), {"chat_id", "messages"}); self.assertEqual(len(c["messages"]), 8)
        self.assertTrue(all(set(m) == {"who", "text", "at"} for m in c["messages"]))
        raw = json.dumps(d)
        for gone in ("INS-", reg["install_id"], "Zelda", "Barnaby", "barn.finch", "555 0134", "example.com"): self.assertNotIn(gone, raw)
        self.assertEqual({m["who"] for m in c["messages"]}, {"P1", "P2"})
        row = self.row(); self.assertEqual(row["state"], "leased"); self.assertAlmostEqual(row["lease_until"], time.time() + 1800, delta=5)

    def test_no_double_lease(self):
        self.shared()
        self.assertEqual(len(self.pend()[1]["chats"]), 1)
        self.assertEqual(self.pend()[1], {"chats": []})
        self.assertEqual(self.row()["state"], "leased")

    def test_many_callers_at_once_never_get_the_same_chat(self):
        reg = self.register()
        for i in range(4): self.share(reg, chat(i + 1, day=i + 1))
        got, lock = [], threading.Lock()
        def go():
            for c in C.lease(1):
                with lock: got.append(c["chat_id"])
        ts = [threading.Thread(target=go) for _ in range(8)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(len(got), 4); self.assertEqual(len(set(got)), 4)

    def test_limit_is_1_to_5_and_oldest_first(self):
        reg = self.register()
        for i in range(7): self.share(reg, chat(i + 1, day=i + 1)); time.sleep(0.01)
        for bad in ("0", "6", "x", "-1"): self.assertEqual(self.call("GET", f"{PENDING}?limit={bad}", headers=WH)[0], 400, bad)
        oldest = sorted(self.inbox(), key=lambda r: (r["created"], r["chat_id"]))[0]["chat_id"]
        first = self.call("GET", PENDING, headers=WH)[1]["chats"]; self.assertEqual([c["chat_id"] for c in first], [oldest])      # no limit means 1
        self.assertEqual(len(self.pend(5)[1]["chats"]), 5); self.assertEqual(len(self.pend(5)[1]["chats"]), 1); self.assertEqual(self.pend(5)[1]["chats"], [])

    def test_an_expired_lease_is_offered_again_and_counts_a_try(self):
        self.shared(); cid = self.pend()[1]["chats"][0]["chat_id"]
        with C._db() as c: c.execute("UPDATE contrib_inbox SET lease_until=? WHERE chat_id=?", (int(time.time()) - 1, cid))
        d = self.pend()[1]; self.assertEqual([c["chat_id"] for c in d["chats"]], [cid])
        self.assertEqual(self.row()["attempts"], 1); self.assertEqual(self.row()["state"], "leased")

    def test_three_failed_tries_mark_the_chat_failed_and_drop_its_text(self):
        self.shared(); cid = self.pend()[1]["chats"][0]["chat_id"]
        for k in range(3):
            with C._db() as c: c.execute("UPDATE contrib_inbox SET lease_until=? WHERE chat_id=?", (int(time.time()) - 1, cid))
            self.assertEqual(len(self.pend()[1]["chats"]), 1 if k < 2 else 0)
        row = self.row(); self.assertEqual((row["state"], row["attempts"], row["messages"]), ("failed", 3, "[]"))
        self.assertEqual(self.pend()[1], {"chats": []})
        self.assertEqual(self.done(cid, [])[0], 409)

    def test_a_lease_that_has_not_run_out_is_kept(self):
        self.shared(); self.pend(); self.assertEqual(self.pend()[1], {"chats": []}); self.assertEqual(self.row()["attempts"], 0)

    def test_fail_counts_a_try_and_gives_the_chat_back(self):
        self.shared(); cid = self.pend()[1]["chats"][0]["chat_id"]
        s, d, _ = self.call("POST", FAIL, {"chat_id": cid, "reason": "engine_unreachable"}, headers=WH); self.assertEqual((s, d["released"], d["state"]), (200, True, "pending"))
        row = self.row(); self.assertEqual((row["state"], row["attempts"]), ("pending", 1)); self.assertNotEqual(row["messages"], "[]")
        self.assertEqual(len(self.pend()[1]["chats"]), 1)                          # RETRY_DELAY is 0 in this test
        self.assertEqual(self.call("POST", FAIL, {"chat_id": cid, "reason": "error"}, headers=WH)[1]["state"], "pending")
        self.assertEqual(len(self.pend()[1]["chats"]), 1)
        self.assertEqual(self.call("POST", FAIL, {"chat_id": cid, "reason": "error"}, headers=WH)[1]["state"], "failed")
        self.assertEqual((self.row()["state"], self.row()["messages"]), ("failed", "[]"))

    def test_fail_waits_before_the_chat_is_offered_again(self):
        C.RETRY_DELAY = 600
        self.shared(); cid = self.pend()[1]["chats"][0]["chat_id"]
        self.call("POST", FAIL, {"chat_id": cid, "reason": "engine_failed"}, headers=WH)
        self.assertEqual(self.pend()[1], {"chats": []})

    def test_a_repeated_fail_counts_once_and_an_unknown_chat_is_410(self):
        self.shared(); cid = self.pend()[1]["chats"][0]["chat_id"]
        self.call("POST", FAIL, {"chat_id": cid, "reason": "error"}, headers=WH)
        s, d, _ = self.call("POST", FAIL, {"chat_id": cid, "reason": "error"}, headers=WH); self.assertEqual((s, d["released"]), (200, False))
        self.assertEqual(self.row()["attempts"], 1)
        self.assertEqual(self.call("POST", FAIL, {"chat_id": "0" * 16, "reason": "error"}, headers=WH)[0], 410)

    def test_the_fail_reason_is_a_short_code_never_text(self):
        self.shared(); cid = self.pend()[1]["chats"][0]["chat_id"]
        for bad in ("morning Barnaby, lunch today?", "", "A" * 5, "x" * 41, None, 5, "a b"):
            self.assertEqual(self.call("POST", FAIL, {"chat_id": cid, "reason": bad}, headers=WH)[0], 400, bad)
        self.assertEqual(self.row()["attempts"], 0)

    def test_a_chat_with_no_window_fails_for_good(self):
        self.shared(); cid = self.pend()[1]["chats"][0]["chat_id"]
        self.assertEqual(self.call("POST", FAIL, {"chat_id": cid, "reason": "no_windows"}, headers=WH)[1]["state"], "failed")


class Complete(Pull):
    def test_items_are_stored_exactly_like_the_in_process_worker_stores_them(self):
        # 1. the master's own thread, local mode
        config.CONTRIB_WORKER = "local"
        reg = self.register(); self.share(reg); self.wait_state()
        local, local_links = self.stored(), self.links()
        self.assertGreaterEqual(len(local), 1)
        # 2. the same chat through the pull routes, in a fresh database
        TS.PATH = os.path.join(tempfile.mkdtemp(), "t2.db"); config.CONTRIB_WORKER = "pull"
        reg2 = self.register(); self.share(reg2)
        c = self.pend()[1]["chats"][0]; items, stats = self.read(c)
        s, d, _ = self.done(c["chat_id"], items, stats); self.assertEqual((s, d["added"], d["skipped"]), (200, len(items), 0))
        self.assertEqual(self.stored(), local)
        self.assertEqual([i for _, i in self.links()], [i for _, i in local_links]); self.assertEqual({x for x, _ in self.links()}, {reg2["install_id"]})
        its = self.stored()
        self.assertEqual({(i["source"], i["consent"], i["reader_a"], i["reader_b"], i["pattern"], i["gold"]) for i in its}, {("real", 1, "ollama", "rules", None, None)})
        self.assertTrue(all(re.fullmatch(r"app-[0-9a-f]{24}", i["id"]) for i in its)); self.assertEqual({TS.pool_of(i["id"], i["source"]) for i in its}, {"real:app"})
        row = self.row(); self.assertEqual((row["state"], row["messages"], row["attempts"]), ("done", "[]", 1))

    def links(self):
        with C._db() as c: return sorted((r[0], r[1]) for r in c.execute("SELECT install_id, item_id FROM contrib_items"))

    def test_a_repeated_complete_changes_nothing(self):
        self.shared(); c = self.pend()[1]["chats"][0]; items, stats = self.read(c)
        self.assertEqual(self.done(c["chat_id"], items, stats)[0], 200)
        before, links = self.stored(), self.links()
        s, d, _ = self.done(c["chat_id"], items, stats); self.assertEqual((s, d["already_done"], d["added"]), (200, True, 0))
        self.assertEqual(self.stored(), before); self.assertEqual(self.links(), links); self.assertEqual(self.row()["attempts"], 1)

    def test_revoke_while_leased_gives_410_and_stores_nothing(self):
        reg = self.shared(); c = self.pend()[1]["chats"][0]; items, stats = self.read(c)
        self.assertEqual(self.call("POST", "/api/contribute/revoke", {}, headers=self.bearer(reg))[0], 200)
        s, d, _ = self.done(c["chat_id"], items, stats); self.assertEqual(s, 410)
        self.assertEqual(self.stored(), []); self.assertEqual(self.links(), []); self.assertEqual(self.inbox(), [])
        self.assertEqual(self.call("POST", FAIL, {"chat_id": c["chat_id"], "reason": "error"}, headers=WH)[0], 410)

    def test_a_revoke_after_complete_removes_what_was_stored(self):
        reg = self.shared(); c = self.pend()[1]["chats"][0]; items, stats = self.read(c); self.done(c["chat_id"], items, stats)
        self.assertGreaterEqual(len(self.stored()), 1)
        s, d, _ = self.call("POST", "/api/contribute/revoke", {}, headers=self.bearer(reg)); self.assertEqual(d["items_deleted"], len(items))
        self.assertEqual(self.stored(), []); self.assertEqual(self.done(c["chat_id"], items, stats)[0], 410)

    def test_a_revoke_during_the_store_removes_the_window_again(self):
        reg = self.shared(); c = self.pend()[1]["chats"][0]; items, stats = self.read(c)
        real = TS.add_item
        def add_then_revoke(*a, **k):
            r = real(*a, **k)
            if not getattr(add_then_revoke, "done", False):
                add_then_revoke.done = True; self.call("POST", "/api/contribute/revoke", {}, headers=self.bearer(reg))
            return r
        TS.add_item = add_then_revoke
        try: s, d, _ = self.done(c["chat_id"], items, stats)
        finally: TS.add_item = real
        self.assertEqual(s, 410); self.assertEqual(self.stored(), []); self.assertEqual(self.links(), [])

    def test_a_bad_item_refuses_the_whole_call_and_stores_nothing(self):
        self.shared(); c = self.pend()[1]["chats"][0]; items, stats = self.read(c); good = items[0]
        def broken(**kw): return {**good, **kw}
        bad = [broken(id="w" + "a" * 24), broken(id="app-xyz"), broken(id="app-" + "A" * 24), broken(source="sample"), broken(source="real:imports"), broken(reader_a="claude"), broken(reader_b="claude_cli"),
               broken(pattern="no-such-pattern"), broken(pattern=5), broken(messages=good["messages"][:1]), broken(messages="x"), broken(a={"T": 99}), broken(b={"T": -1}),
               broken(stages=[9] * len(good["messages"])), broken(stages=[1]), broken(messages=[{"who": "P1", "text": "x" * 5000}] * 4), "nope"]
        for b in bad:
            s, d, _ = self.done(c["chat_id"], [good, b]); self.assertEqual(s, 400, b)
            self.assertEqual(self.stored(), [])                                  # not even the good one that came first
        self.assertEqual(self.row()["state"], "leased")
        self.assertEqual(self.done(c["chat_id"], [good] * (C.COMPLETE_MAX_ITEMS + 1))[0], 400)
        for body in ({"chat_id": c["chat_id"]}, {"items": []}, {"chat_id": 5, "items": []}, {"chat_id": c["chat_id"], "items": [], "stats": 3}):
            self.assertEqual(self.call("POST", COMPLETE, body, headers=WH)[0], 400, body)
        self.assertEqual(self.call("POST", COMPLETE, raw="{no", headers=WH)[0], 400)
        self.assertEqual(self.call("POST", COMPLETE, raw=b"{}", headers={**WH, "Content-Type": "text/plain"})[0], 400)

    def test_an_item_cannot_bring_its_own_consent_or_known_answer_and_the_names_are_masked_again(self):
        self.shared(); c = self.pend()[1]["chats"][0]; items, stats = self.read(c)
        it = {**items[0], "consent": False, "gold": {"tie": {"T": 0}}, "messages": [{"who": "Zelda Quill", "text": "Zelda said hi to Barnaby Finch", "t": ""}, {"who": "Barnaby Finch", "text": "hi Zelda", "t": ""}] * 2, "a": {}, "b": {}, "stages": []}
        it["id"] = "app-" + "c" * 24
        self.assertEqual(self.done(c["chat_id"], [it], stats)[0], 200)
        (row,) = [r for r in self.stored() if r["id"] == it["id"]]
        self.assertEqual((row["consent"], row["gold"]), (1, None))
        for gone in ("Zelda", "Barnaby", "Quill", "Finch"): self.assertNotIn(gone, row["messages"])
        self.assertEqual({m["who"] for m in json.loads(row["messages"])}, {"P1", "P2"})

    def test_a_chat_that_is_not_waiting_is_refused(self):
        self.assertEqual(self.done("0" * 16, [])[0], 410)
        self.shared(); cid = self.row()["chat_id"]
        self.assertEqual(self.done(cid, [])[0], 200)                                # never leased but waiting: a result is taken
        reg = self.register(); self.share(reg, chat(3, 3)); cid2 = [r for r in self.inbox() if r["state"] == "pending"][0]["chat_id"]
        with C._db() as c: c.execute("UPDATE contrib_inbox SET state='working' WHERE chat_id=?", (cid2,))
        self.assertEqual(self.done(cid2, [])[0], 409)

    def test_two_installs_sending_the_same_window_keep_it_until_both_revoke(self):
        a = self.shared(); b = self.register(); self.assertEqual(self.share(b, chat(0))[0], 202)
        got = self.pend(2)[1]["chats"]; self.assertEqual(len(got), 2)
        items, stats = self.read(got[0])
        for c in got: self.assertEqual(self.done(c["chat_id"], items, stats)[0], 200)
        n = len(self.stored()); self.assertEqual(n, len(items))
        self.call("POST", "/api/contribute/revoke", {}, headers=self.bearer(a)); self.assertEqual(len(self.stored()), n)
        self.call("POST", "/api/contribute/revoke", {}, headers=self.bearer(b)); self.assertEqual(self.stored(), [])


class Keys(Pull):
    def test_the_ingest_key_does_not_open_the_worker_routes(self):
        C.WORKER_BAD_KEYS = 10000
        for h in ({"X-Hermit-Worker-Key": config.INGEST_KEY}, {"X-Hermit-Key": config.INGEST_KEY}, {"X-Hermit-Key": WKEY}, {}, {"X-Hermit-Worker-Key": ""}, {"X-Hermit-Worker-Key": WKEY + "x"}, {"X-Hermit-Worker-Key": WKEY[:-1]}):
            self.assertEqual(self.pend(headers=h)[0], 401, h)
            self.assertEqual(self.call("POST", COMPLETE, {"chat_id": "x", "items": []}, headers=h)[0], 401, h)
            self.assertEqual(self.call("POST", FAIL, {"chat_id": "x", "reason": "error"}, headers=h)[0], 401, h)

    def test_the_ingest_key_is_refused_even_if_it_was_set_as_the_worker_key(self):
        config.WORKER_KEY = config.INGEST_KEY
        self.assertEqual(self.pend(headers={"X-Hermit-Worker-Key": config.INGEST_KEY})[0], 401)

    def test_a_contributor_token_does_not_open_the_worker_routes(self):
        reg = self.shared()
        self.assertEqual(self.pend(headers=self.bearer(reg))[0], 401)
        self.assertEqual(self.pend(headers={"X-Hermit-Worker-Key": reg["token"]})[0], 401)

    def test_the_worker_key_works_on_no_other_route(self):
        reg = self.register(); both = {**WH, "X-Hermit-Key": WKEY, "Authorization": "Bearer " + WKEY}
        for method, path, body in (("POST", "/api/usage", {"org_id": "x", "workplace": "y", "service": "hermit_engine"}), ("POST", "/api/stats", {"org_id": "x"}), ("POST", "/api/keycheck", {}), ("POST", "/api/keyreg", {}),
                                   ("POST", "/api/teach/items", {"items": []}), ("GET", "/api/contribute/status", None), ("POST", "/api/contribute/chat", {"messages": chat(), "rights": True}),
                                   ("POST", "/api/contribute/revoke", {}), ("GET", "/api/teach/stats", None), ("GET", "/api/teach/contributors", None), ("GET", "/api/teach/outbox", None),
                                   ("GET", "/api/teach/export/train", None), ("GET", "/api/teach/next", None), ("GET", "/api/me", None), ("GET", "/api/keys", None), ("GET", "/api/overview", None),
                                   ("POST", "/api/teach/outbox/clear", {}), ("POST", "/api/teach/answer", {}), ("POST", "/api/keys/add", {})):
            s, d, _ = self.call(method, path, body, headers=both); self.assertIn(s, (401, 403, 404), (path, s)); self.assertNotEqual(s, 200)
        with C._db() as c: self.assertEqual(c.execute("SELECT COUNT(*), SUM(revoked_at IS NULL) FROM contrib_installs").fetchone()[:], (1, 1))
        self.assertEqual(self.items(), [])

    def test_the_contribution_routes_for_the_app_still_work_with_a_worker_key_set(self):
        reg = self.register(); self.assertEqual(self.share(reg)[0], 202)
        self.assertEqual(self.call("GET", "/api/contribute/status", headers=self.bearer(reg))[0], 200)

    def test_without_a_worker_key_the_routes_answer_404(self):
        config.WORKER_KEY = ""
        self.shared()
        for h in (WH, {}, {"X-Hermit-Worker-Key": config.INGEST_KEY}):
            self.assertEqual(self.pend(headers=h)[0], 404)
            self.assertEqual(self.call("POST", COMPLETE, {"chat_id": "x", "items": []}, headers=h)[0], 404)
            self.assertEqual(self.call("POST", FAIL, {"chat_id": "x", "reason": "error"}, headers=h)[0], 404)
        self.assertEqual(self.row()["state"], "pending")

    def test_with_contributions_off_the_routes_answer_404(self):
        config.CONTRIBUTE = False
        self.assertEqual(self.pend()[0], 404); self.assertEqual(self.call("POST", COMPLETE, {"chat_id": "x", "items": []}, headers=WH)[0], 404)

    def test_other_methods_and_paths_under_inbox_are_404(self):
        self.assertEqual(self.call("POST", PENDING, {}, headers=WH)[0], 404); self.assertEqual(self.call("GET", COMPLETE, headers=WH)[0], 404)
        self.assertEqual(self.call("GET", FAIL, headers=WH)[0], 404); self.assertEqual(self.call("GET", "/api/contribute/inbox/other", headers=WH)[0], 404)
        self.assertEqual(self.call("POST", "/api/contribute/inbox/other", {}, headers=WH)[0], 404)
        self.assertEqual(self.call("OPTIONS", PENDING, headers={**WH, "Origin": ORIGIN})[0], 404)

    def test_a_browser_origin_is_refused_on_the_worker_routes(self):
        self.shared()
        for o in (ORIGIN, "https://evil.example.org"): self.assertEqual(self.pend(headers={**WH, "Origin": o})[0], 403)
        self.assertEqual(self.row()["state"], "pending")

    def test_wrong_keys_are_counted_per_address_and_then_everything_from_it_waits(self):
        C.WORKER_BAD_KEYS = 3
        for _ in range(3): self.assertEqual(self.pend(headers={"X-Hermit-Worker-Key": "no"})[0], 401)
        self.assertEqual(self.pend(headers={"X-Hermit-Worker-Key": "no"})[0], 429)
        self.assertEqual(self.pend()[0], 429)                                          # the right key from that address waits too

    def test_calls_per_minute_are_limited_per_address(self):
        C.WORKER_PER_MINUTE = 4
        for _ in range(4): self.assertEqual(self.pend()[0], 200)
        self.assertEqual(self.pend()[0], 429)

    def test_the_address_header_gives_each_visitor_its_own_count(self):
        config.CLIENT_IP_HEADER = "X-Real-IP"; C.WORKER_BAD_KEYS = 2
        for _ in range(2): self.assertEqual(self.pend(headers={"X-Hermit-Worker-Key": "no", "X-Real-IP": "203.0.113.5"})[0], 401)
        self.assertEqual(self.pend(headers={**WH, "X-Real-IP": "203.0.113.5"})[0], 429)
        self.assertEqual(self.pend(headers={**WH, "X-Real-IP": "203.0.113.6"})[0], 200)
        self.assertEqual(self.pend(headers={**WH, "X-Real-IP": "198.51.100.1, 203.0.113.6"})[0], 200)       # a list: the last entry, which the proxy added


class Modes(Pull):
    def test_pull_mode_starts_no_thread_and_the_chat_waits(self):
        reg = self.register(); self.assertEqual(self.share(reg)[0], 202)
        C.resume(); C.start_worker(); time.sleep(0.4)
        self.assertIsNone(C._WORKER)
        self.assertFalse([t for t in threading.enumerate() if t.name == "contribute-worker"])
        self.assertEqual(self.row()["state"], "pending"); self.assertEqual(self.items(), [])
        self.assertEqual(FakeEngine_uploads(), {})                                      # the engine was not called

    def test_local_mode_is_as_before_even_with_a_worker_key_set(self):
        config.CONTRIB_WORKER = "local"
        reg = self.register(); self.share(reg); self.wait_state(); self.assertGreaterEqual(len(self.items()), 1)
        self.assertNotIn("leased", {r["state"] for r in self.inbox()})

    def test_in_local_mode_resume_gives_a_leased_chat_back(self):
        config.CONTRIB_WORKER = "local"; keep, C.start_worker = C.start_worker, (lambda: None)
        try:
            self.shared()
            with C._db() as c: c.execute("UPDATE contrib_inbox SET state='leased', lease_until=?", (int(time.time()) + 999,))
            C.resume(); self.assertEqual(self.row()["state"], "pending")
        finally: C.start_worker = keep

    def test_in_pull_mode_resume_leaves_a_lease_alone(self):
        self.shared(); self.pend(); C.resume(); self.assertEqual(self.row()["state"], "leased")

    def test_the_contributors_view_counts_a_leased_chat_as_waiting(self):
        reg = self.shared(); self.pend()
        d = C.contributors(); self.assertEqual(d["installs"][0]["pending"], 1)
        self.assertEqual(d["inbox"], {"waiting": 0, "reading": 1, "failed": 0, "done": 0, "mode": "pull"})
        self.assertEqual(self.call("GET", f"/api/contribute/status", headers=self.bearer(reg))[1]["shared_chats"], 1)

    def test_an_inbox_made_before_pull_mode_is_upgraded_with_its_rows(self):
        path = os.path.join(tempfile.mkdtemp(), "old.db"); TS.PATH = path
        with TS.db() as c:
            c.executescript("""CREATE TABLE contrib_inbox(chat_id TEXT PRIMARY KEY, install_id TEXT NOT NULL, content_hash TEXT NOT NULL, messages TEXT NOT NULL, size INTEGER NOT NULL, created INTEGER NOT NULL,
                state TEXT NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','working','done','failed')), attempts INTEGER NOT NULL DEFAULT 0, not_before INTEGER NOT NULL DEFAULT 0, UNIQUE(install_id, content_hash));
                INSERT INTO contrib_inbox VALUES('c1','INS-AAAAAA','h1','[]',2,5,'done',1,0),('c2','INS-AAAAAA','h2','[{"who":"P1","text":"x","at":null}]',9,6,'pending',0,0);""")
        C._READY.discard(path)
        with C._db() as c:
            rows = [tuple(r) for r in c.execute("SELECT chat_id, state, attempts, lease_until FROM contrib_inbox ORDER BY chat_id")]
            self.assertEqual(rows, [("c1", "done", 1, 0), ("c2", "pending", 0, 0)])
            c.execute("UPDATE contrib_inbox SET state='leased', lease_until=9 WHERE chat_id='c2'")
        C._READY.discard(path)
        with C._db() as c: self.assertEqual(c.execute("SELECT state FROM contrib_inbox WHERE chat_id='c2'").fetchone()[0], "leased")      # a second start does not rebuild again


def FakeEngine_uploads():
    from test_teach_upload import FakeEngine
    return FakeEngine.state["uploads"]


class EndToEnd(Pull):
    """The real pull worker against the real master routes (the fake engine reads)."""
    def worker(self):
        out = []
        w = PW.Worker(PW.Master(f"http://127.0.0.1:{self.port}", WKEY), wait=lambda s: None, out=out.append, jitter=False)
        return w, out

    def test_the_worker_reads_a_shared_chat_and_the_master_stores_it(self):
        reg = self.register(); self.share(reg)
        w, out = self.worker()
        self.assertEqual(w.step(), "worked"); self.assertEqual(w.step(), "idle")
        its = self.items(); self.assertGreaterEqual(len(its), 1)
        self.assertEqual({TS.pool_of(i["id"], i["source"]) for i in its}, {"real:app"})
        with C._db() as c: self.assertEqual({r[0] for r in c.execute("SELECT item_id FROM contrib_items WHERE install_id=?", (reg["install_id"],))}, {i["id"] for i in its})
        self.assertEqual(self.row()["state"], "done")
        text = "\n".join(out)
        for gone in ("Zelda", "Barnaby", "wrong way", "idiot", reg["install_id"], reg["token"], WKEY): self.assertNotIn(gone, text)
        self.assertEqual(self.call("POST", "/api/contribute/revoke", {}, headers=self.bearer(reg))[1]["items_deleted"], len(its))
        self.assertEqual(self.items(), [])

    def test_a_chat_revoked_while_the_worker_reads_never_lands(self):
        reg = self.register(); self.share(reg)
        w, out = self.worker(); real = w.reader
        def revoking_reader(msgs, cancel):
            r = real(msgs, cancel); self.call("POST", "/api/contribute/revoke", {}, headers=self.bearer(reg)); return r
        w.reader = revoking_reader
        self.assertEqual(w.step(), "gone"); self.assertEqual(self.items(), []); self.assertEqual(self.inbox(), [])
        self.assertIn("stopped sharing", out[-1])

    def test_an_engine_without_ollama_is_not_asked_for_a_chat(self):
        from test_teach_upload import FakeEngine
        FakeEngine.state["ollama"] = False
        self.shared(); w, out = self.worker()
        self.assertEqual(w.step(), "notready"); self.assertEqual(self.row()["state"], "pending"); self.assertEqual(self.row()["attempts"], 0)
        FakeEngine.state["ollama"] = True; self.assertEqual(w.step(), "worked")


class Config(unittest.TestCase):
    def run_py(self, code, **env):
        e = {**os.environ, "HERMIT_DATA": tempfile.mkdtemp(), **env}
        for k in ("HERMIT_PORT", "HERMIT_CONTRIB_WORKER", "HERMIT_WORKER_KEY", "HERMIT_CONTRIBUTE"):
            if k not in env: e.pop(k, None)
        return subprocess.run([sys.executable, "-c", code], cwd=HERE, env=e, capture_output=True, text=True, timeout=60)

    def test_the_defaults(self):
        r = self.run_py("import config;print(config.CONTRIB_WORKER, repr(config.WORKER_KEY), config.CONTRIBUTE)"); self.assertEqual(r.stdout.split(), ["local", "''", "False"])

    def test_pull_and_a_key(self):
        r = self.run_py("import config;print(config.CONTRIB_WORKER, config.WORKER_KEY)", HERMIT_CONTRIB_WORKER=" Pull ", HERMIT_WORKER_KEY="k" * 30); self.assertEqual(r.stdout.split(), ["pull", "k" * 30])

    def test_a_typo_in_the_mode_stops_the_start(self):
        r = self.run_py("import config", HERMIT_CONTRIB_WORKER="pulll"); self.assertNotEqual(r.returncode, 0); self.assertIn("HERMIT_CONTRIB_WORKER", r.stderr)

    def test_a_short_worker_key_stops_the_server(self):
        r = self.run_py("import server;server.main()", HERMIT_CONTRIBUTE="1", HERMIT_WORKER_KEY="short", HERMIT_PORT="0", HERMIT_HOST="127.0.0.1")
        self.assertNotEqual(r.returncode, 0); self.assertIn("at least 24", r.stderr)

    def test_the_server_starts_in_pull_mode_with_no_reader_thread(self):
        code = ("import threading, server, contribute, config\n"
                "contribute.startup()\n"
                "print(sorted(t.name for t in threading.enumerate() if t.name == 'contribute-worker'))")
        r = self.run_py(code, HERMIT_CONTRIBUTE="1", HERMIT_CONTRIB_WORKER="pull", HERMIT_WORKER_KEY="k" * 30); self.assertEqual(r.stdout.strip(), "[]", r.stderr)


if __name__ == "__main__":
    unittest.main()


class WorkerKeyScreen(Pull):
    def test_only_the_owner_reads_the_key(self):
        s, d, _ = self.call("GET", "/api/teach/worker-key", headers=self.owner()); self.assertEqual((s, d["key"]), (200, WKEY))
        self.assertEqual(self.call("GET", "/api/teach/worker-key", headers=self.rater())[0], 404)
        self.assertEqual(self.call("GET", "/api/teach/worker-key")[0], 401)

    def test_no_key_screen_in_local_mode_or_with_no_key(self):
        config.CONTRIB_WORKER = "local"; self.assertEqual(self.call("GET", "/api/teach/worker-key", headers=self.owner())[0], 404)
        config.CONTRIB_WORKER = "pull"; config.WORKER_KEY = ""; self.assertEqual(self.call("GET", "/api/teach/worker-key", headers=self.owner())[0], 404)



class TrainingExport(Pull):
    """The Mac training agent fetches the Teach exports with the worker key: same rows as the owner's export, nothing for a wrong key or a browser."""

    def test_the_agent_gets_the_train_and_heldout_rows_with_the_worker_key_only(self):
        TS.add_item("tx1", "sample", [{"who": "P1", "text": "hi"}, {"who": "P2", "text": "fine"}, {"who": "P1", "text": "you are useless"}, {"who": "P2", "text": "stop"}],
                    {"T": 1, "I": 2, "E": None, "tox": [2], "hr": []}, {"T": 1, "I": 2, "E": 3, "tox": [2], "hr": []})
        TS.save_answer("tx1", "tie", "rater@x.y", "a", None, 400, mode="play_blind")
        held = TS.R.held_out("tx1")
        mine, other = ("/api/contribute/worker/export/" + ("heldout" if held else "train"), "/api/contribute/worker/export/" + ("train" if held else "heldout"))
        s, d, r = self.call("GET", mine, headers=WH); self.assertEqual(s, 200)
        rows = [json.loads(x) for x in (d if isinstance(d, str) else json.dumps(d)).splitlines() if x.strip()] if not isinstance(d, dict) else [d]
        self.assertTrue(any(x["id"] == "tx1" and x["teacher_answers"][0]["mode"] == "play_blind" for x in rows))
        s, d, _ = self.call("GET", other, headers=WH); self.assertEqual(s, 200)
        for bad in ({}, {"X-Hermit-Worker-Key": "wrong" * 8}, {**WH, "Origin": ORIGIN}):
            s, _, _ = self.call("GET", mine, headers=bad); self.assertIn(s, (401, 403))
        s, _, _ = self.call("POST", mine, {}, headers=WH); self.assertEqual(s, 404)                        # nothing to post there


class TrainerStatus(Pull):
    """The Mac agent reports its steps with the worker key; only the owner reads them; unknown fields and bad states are refused."""

    def test_the_agent_reports_and_only_the_owner_reads(self):
        path = "/api/contribute/worker/status"
        self.assertEqual(self.call("GET", "/api/teach/trainer", headers=self.owner())[1]["status"], None)
        ok = {"job": "smoke-1", "kind": "smoke", "state": "running", "step": "dataset", "steps": [{"name": "check", "at": 1}], "dataset": {"items": 20, "train": 18, "valid": 2}, "chat_text": "must not be kept"}
        self.assertEqual(self.call("POST", path, ok, headers=WH)[0], 200)
        s, d, _ = self.call("GET", "/api/teach/trainer", headers=self.owner())
        self.assertEqual((s, d["status"]["state"], d["status"]["step"], d["status"]["dataset"]["train"]), (200, "running", "dataset", 18))
        self.assertNotIn("chat_text", d["status"])
        self.assertEqual(self.call("POST", path, {**ok, "state": "hacked"}, headers=WH)[0], 400)
        self.assertEqual(self.call("POST", path, ok, headers={"X-Hermit-Worker-Key": "wrong" * 8})[0], 401)
        self.assertEqual(self.call("POST", path, ok)[0], 401)
        self.assertEqual(self.call("GET", "/api/teach/trainer", headers=self.rater())[0], 404)
        self.assertEqual(self.call("GET", "/api/teach/trainer")[0], 401)


class TrainerRoutesWithContributionsOff(Pull):
    """The Mac agent's routes must work with the worker key even when HERMIT_CONTRIBUTE is off (Master's contributions are a separate switch)."""

    def test_export_and_status_need_the_key_and_not_the_contribute_switch(self):
        config.CONTRIBUTE = False
        try:
            self.assertEqual(self.call("GET", "/api/contribute/worker/export/train", headers=WH)[0], 200)
            self.assertEqual(self.call("GET", "/api/contribute/worker/export/train")[0], 401)
            self.assertEqual(self.call("POST", "/api/contribute/worker/status", {"state": "running"}, headers=WH)[0], 200)
            self.assertEqual(self.call("GET", "/api/contribute/inbox/pending", headers=WH)[0], 404)             # the chat routes stay off with contributions off
        finally:
            config.CONTRIBUTE = True; __import__("store").set_setting("trainer_status", "")
