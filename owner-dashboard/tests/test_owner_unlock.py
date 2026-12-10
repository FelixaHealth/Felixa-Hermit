"""The owner proof for the Hermit app (docs/OWNER_ENGINE_AND_DANGER_API.md): POST /api/owner/unlock, GET /api/owner/verify, the unlock page. Made-up people, no network."""
import base64, hmac, hashlib, json, logging, os, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_license import Base, ORIGIN, EVIL, PW
import auth, config, store, owner_unlock as OU, licensing as L

OTHER = "http://127.0.0.1:8795"          # another allowed address (HERMIT_APP_ORIGINS default)


class Unlock(Base):
    def setUp(self):
        super().setUp(); L._HITS.clear()

    def unlock(self, origin=ORIGIN, headers=None):
        return self.call("POST", "/api/owner/unlock", {"origin": origin}, headers=headers or self.owner())

    def verify(self, tok, origin=ORIGIN):
        h = {"Authorization": "Bearer " + tok}
        if origin: h["Origin"] = origin
        return self.call("GET", "/api/owner/verify", headers=h)

    def test_unlock_needs_the_owner_session(self):
        self.assertEqual(self.call("POST", "/api/owner/unlock", {"origin": ORIGIN})[0], 401)
        s, d, _ = self.unlock(headers=self.viewer()); self.assertEqual(s, 404)
        self.assertEqual(self.call("GET", "/api/owner/unlock")[0], 401); self.assertEqual(self.call("GET", "/api/owner/unlock", headers=self.viewer())[0], 404)

    def test_unlock_is_a_same_origin_post(self):
        h = {**self.owner(), "Origin": EVIL}
        s, d, _ = self.call("POST", "/api/owner/unlock", {"origin": ORIGIN}, headers=h); self.assertEqual(s, 403)

    def test_only_a_listed_app_address_can_be_allowed(self):
        for bad in (EVIL, "", None, 5, ["x"], ORIGIN + ".evil.example"):
            s, d, _ = self.call("POST", "/api/owner/unlock", {"origin": bad}, headers=self.owner()); self.assertEqual(s, 403, bad)
        s, d, _ = self.call("POST", "/api/owner/unlock", {}, headers=self.owner()); self.assertEqual(s, 403)

    def test_token_shape_lifetime_and_headers(self):
        s, d, r = self.unlock(); self.assertEqual(s, 200, d)
        self.assertEqual(set(d), {"token", "expires"}); self.assertAlmostEqual(d["expires"], time.time() + 1800, delta=5)
        self.assertEqual(r.getheader("Cache-Control"), "no-store")
        body, sig = d["token"].split("."); self.assertRegex(sig, r"^[0-9a-f]{64}$")
        claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        self.assertEqual((claims["s"], claims["o"], claims["e"]), ("engine", ORIGIN, d["expires"]))

    def test_verify_good_token(self):
        tok = self.unlock()[1]
        s, d, r = self.verify(tok["token"]); self.assertEqual(s, 200); self.assertEqual(d, {"owner": True, "expires": tok["expires"]})
        self.assertEqual(r.getheader("Access-Control-Allow-Origin"), ORIGIN); self.assertEqual(r.getheader("Vary"), "Origin"); self.assertEqual(r.getheader("Cache-Control"), "no-store")
        s, d, _ = self.verify(tok["token"], origin=None); self.assertEqual(s, 200)                # a client that sends no Origin (not a browser page) still works

    def test_every_refusal_is_the_same_401(self):
        good = self.unlock()[1]["token"]; body, sig = good.split(".")
        forged_scope = self._signed({"v": 1, "s": "other", "e": int(time.time()) + 600, "o": ORIGIN, "u": "owner-lic@example.com", "n": "x"})
        expired, _ = OU.make_token("owner-lic@example.com", ORIGIN, now=int(time.time()) - 4000)
        viewer_tok, _ = OU.make_token("viewer-lic@example.com", ORIGIN)
        ghost, _ = OU.make_token("nobody@example.com", ORIGIN)
        other_origin, _ = OU.make_token("owner-lic@example.com", OTHER)
        bad = {"tampered signature": body + "." + ("0" if sig[0] != "0" else "1") + sig[1:], "tampered body": base64.urlsafe_b64encode(b'{"v":1,"s":"engine","e":9999999999,"o":"x","u":"owner-lic@example.com","n":"y"}').decode().rstrip("=") + "." + sig,
               "wrong scope": forged_scope, "expired": expired, "not an owner": viewer_tok, "unknown person": ghost, "made for another address": other_origin, "no dot": "abcdefghijklmnopqrstuvwxyz", "empty": " "}
        answers = set()
        for why, t in bad.items():
            s, d, _ = self.verify(t); self.assertEqual(s, 401, why); answers.add(json.dumps(d))
        self.assertEqual(answers, {json.dumps({"error": "Not allowed"})})
        self.assertEqual(self.call("GET", "/api/owner/verify")[0], 401)
        self.assertEqual(self.call("GET", "/api/owner/verify", headers={"Authorization": "Basic abc"})[0], 401)

    def _signed(self, claims):
        body = base64.urlsafe_b64encode(json.dumps(claims, separators=(",", ":")).encode()).decode().rstrip("=")
        return body + "." + hmac.new(config.SECRET.encode(), b"hermit-owner-unlock|" + body.encode(), hashlib.sha256).hexdigest()

    def test_a_person_who_is_not_an_owner_any_more_is_refused(self):
        store.put_owner("temp-owner@example.com", auth.hash_password(PW), auth.new_totp_secret())
        tok, _ = OU.make_token("temp-owner@example.com", ORIGIN); self.assertEqual(self.verify(tok)[0], 200)
        store.put_owner("temp-owner@example.com", auth.hash_password(PW), auth.new_totp_secret(), is_owner=False)
        self.assertEqual(self.verify(tok)[0], 401)

    def test_the_token_is_signed_with_the_master_secret_only(self):
        tok, exp = OU.make_token("owner-lic@example.com", ORIGIN)
        old = config.SECRET
        try:
            config.SECRET = old + "x"; self.assertEqual(self.verify(tok)[0], 401)
        finally: config.SECRET = old
        self.assertEqual(self.verify(tok)[0], 200)

    def test_cors_only_for_the_app_addresses(self):
        s, d, r = self.call("GET", "/api/owner/verify", headers={"Authorization": "Bearer x" * 12, "Origin": EVIL}); self.assertEqual(s, 403); self.assertIsNone(r.getheader("Access-Control-Allow-Origin"))
        s, d, r = self.call("OPTIONS", "/api/owner/verify", headers={"Origin": ORIGIN}); self.assertEqual(s, 204)
        self.assertEqual(r.getheader("Access-Control-Allow-Origin"), ORIGIN); self.assertIn("Authorization", r.getheader("Access-Control-Allow-Headers"))
        s, d, r = self.call("OPTIONS", "/api/owner/verify", headers={"Origin": EVIL}); self.assertEqual(s, 403); self.assertIsNone(r.getheader("Access-Control-Allow-Origin"))

    def test_verify_is_rate_limited_per_address(self):
        old = OU.VERIFY_PER_HOUR; OU.VERIFY_PER_HOUR = 3
        try:
            codes = [self.verify("x" * 30)[0] for _ in range(5)]
        finally: OU.VERIFY_PER_HOUR = old
        self.assertEqual(codes, [401, 401, 401, 429, 429])

    def test_the_token_is_never_logged_or_stored(self):
        with self.assertLogs("hermit", level="DEBUG") as cm:
            logging.getLogger("hermit").info("start")
            tok = self.unlock()[1]["token"]; self.verify(tok)
        self.assertNotIn(tok, "\n".join(cm.output))
        with store.db() as c:
            rows = c.execute("SELECT actor, action, org_id, target FROM audit WHERE action='owner.unlock' ORDER BY id DESC LIMIT 1").fetchall()
            self.assertEqual([tuple(r) for r in rows], [("owner-lic@example.com", "owner.unlock", None, ORIGIN)])
            dump = json.dumps([tuple(r) for r in c.execute("SELECT * FROM audit").fetchall()])
        self.assertNotIn(tok.split(".")[1], dump); self.assertNotIn(tok.split(".")[0], dump)

    def test_works_with_the_licence_layer_off(self):
        config.LICENSE = False
        s, d, _ = self.unlock(); self.assertEqual(s, 200); self.assertEqual(self.verify(d["token"])[0], 200)
        s, d, _ = self.call("GET", "/api/owner/unlock", headers=self.owner()); self.assertEqual(s, 200); self.assertIn(ORIGIN, d["app_origins"]); self.assertEqual(d["lifetime_s"], 1800)

    def test_the_unlock_page_is_for_the_owner_only(self):
        s, d, r = self.call("GET", "/unlock.html"); self.assertEqual(s, 302); self.assertEqual(r.getheader("Location"), "/login.html")
        self.assertEqual(self.call("GET", "/unlock.html", headers=self.viewer())[0], 404)
        s, d, r = self.call("GET", "/unlock.html", headers=self.owner()); self.assertEqual(s, 200)
        page = d if isinstance(d, str) else d.decode() if isinstance(d, bytes) else ""
        self.assertIn("unlock.js", page); self.assertNotIn("<script>", page); self.assertNotIn("onclick", page); self.assertNotIn("style=", page)
        self.assertEqual(self.call("GET", "/unlock.js")[0], 200)
        config.LICENSE = False; self.assertEqual(self.call("GET", "/unlock.html", headers=self.owner())[0], 200)


if __name__ == "__main__": unittest.main()
