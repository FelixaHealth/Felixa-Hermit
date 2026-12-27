"""Voice recordings are kept on the person's own device: the server takes no new one. What was saved before stays readable and deletable, and with HERMIT_KEEP_RECORDINGS=1 the server keeps them again
(recordings.py): there on every device, private to the account, and within fixed room."""
import json, os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_hermit_gateway as G          # sets the data folder first; its server, fake engine and sign-in helpers are used here
import auth, gateway, recordings, store

SOUND = b"\x1aE\xdf\xa3 not really a sound\nwith a new line in it"
RAW = {"Content-Type": "application/octet-stream"}


def upload(meta, sound=SOUND):
    return json.dumps(meta).encode() + b"\n" + sound


def meta(name="Monday talk", **more):
    return {"name": name, "folder": "Recordings", "recorded": 1798200000000, "began": 1798199000000, "seconds": 12.5, "ext": "webm", "mime": "audio/webm;codecs=opus",
            "lines": [{"text": "Good morning.", "start": 0, "end": 1.2, "who": 1}], **more}


class T(unittest.TestCase):
    setUpClass = G.T.__dict__["setUpClass"]; tearDownClass = G.T.__dict__["tearDownClass"]
    call = G.T.call; org = G.T.org; signin = G.T.signin

    def setUp(self):
        G.T.setUp(self)
        keep = mock.patch.dict(os.environ, {"HERMIT_KEEP_RECORDINGS": "1"}); keep.start(); self.addCleanup(keep.stop)

    def save(self, cookie, m=None, sound=SOUND):
        return self.call("POST", "/api/gate/recordings", headers={**cookie, **RAW}, raw=upload(m or meta(), sound))[:2]

    def names(self, cookie):
        s, d, _ = self.call("GET", "/api/gate/recordings", headers=cookie); self.assertEqual(s, 200, d)
        return [r["name"] for r in d["recordings"]]

    def test_saved_on_one_device_is_there_on_another_and_can_be_changed_and_deleted(self):
        oid, code = self.org("Rec Co"); phone, computer = self.signin(code), self.signin(code)
        s, d = self.save(phone, meta(owner="someone else", extra="dropped")); self.assertEqual((s, d["again"]), (200, False), d)
        rec = d["recording"]; self.assertNotIn("owner", rec); self.assertNotIn("extra", rec); self.assertEqual(rec["size"], len(SOUND))
        self.assertEqual(self.names(computer), ["Monday talk"])
        s, data, h = self.call("GET", f"/api/gate/recordings/{rec['id']}/sound", headers=computer)
        self.assertEqual((s, data, h["content-type"], h["cache-control"]), (200, SOUND, "audio/webm;codecs=opus", "no-store"))
        s, d = self.save(computer, meta("Another name")); self.assertEqual((s, d["again"], d["recording"]["name"]), (200, True, "Monday talk"))      # the same sound is kept once
        s, d, _ = self.call("POST", f"/api/gate/recordings/{rec['id']}", {"name": "Renamed", "folder": "Team"}, computer); self.assertEqual(s, 200, d)
        s, d, _ = self.call("GET", "/api/gate/recordings", headers=phone)
        self.assertEqual([(r["name"], r["folder"], r["lines"][0]["text"]) for r in d["recordings"]], [("Renamed", "Team", "Good morning.")])
        self.assertTrue(os.path.exists(recordings._file(rec["id"])))
        s, d, _ = self.call("POST", f"/api/gate/recordings/{rec['id']}/delete", {}, phone); self.assertEqual(s, 200, d)
        self.assertEqual(self.names(computer), []); self.assertFalse(os.path.exists(recordings._file(rec["id"])))

    def test_by_default_the_server_takes_no_new_recording_but_an_old_one_can_be_read_and_deleted(self):
        oid, code = self.org("Own Device Co"); ck = self.signin(code)
        rid = self.save(ck)[1]["recording"]["id"]
        with mock.patch.dict(os.environ, {"HERMIT_KEEP_RECORDINGS": ""}):
            s, d = self.save(ck, meta("New one"), SOUND + b"2"); self.assertEqual((s, d["code"]), (410, "device_only"), d)
            self.assertEqual(self.names(ck), ["Monday talk"])
            self.assertEqual(self.call("GET", f"/api/gate/recordings/{rid}/sound", headers=ck)[1], SOUND)
            self.assertEqual(self.call("POST", f"/api/gate/recordings/{rid}/delete", {}, ck)[0], 200)
            self.assertEqual(self.names(ck), [])

    def test_nobody_else_sees_it(self):
        oid, code = self.org("Mine Co"); mine = self.signin(code)
        rid = self.save(mine)[1]["recording"]["id"]
        other = self.signin(self.org("Other Co")[1])
        store.add_member_account("rec@example.com", oid, "admin", auth.hash_password("correct horse battery")); store.app_member_put(oid, "rec@example.com", "Rec", "Admin", "all")
        member = {"Cookie": f"{gateway.MCOOKIE}={gateway.make_member_cookie('rec@example.com', oid, store.app_code_generation(oid))}"}
        for who in (other, member):                                      # another organization, and a person of this one with their own account
            self.assertEqual(self.names(who), [])
            self.assertEqual(self.call("GET", f"/api/gate/recordings/{rid}/sound", headers=who)[0], 404)
            self.assertEqual(self.call("POST", f"/api/gate/recordings/{rid}", {"name": "Taken"}, who)[0], 404)
            self.assertEqual(self.call("POST", f"/api/gate/recordings/{rid}/delete", {}, who)[0], 404)
        self.assertEqual(self.save(member)[1]["again"], False)          # their own copy of the same sound is their own
        self.assertEqual(self.names(mine), ["Monday talk"])

    def test_signed_out_paused_or_sent_by_a_form_is_refused(self):
        oid, code = self.org("Door Co"); ck = self.signin(code)
        self.assertEqual(self.call("GET", "/api/gate/recordings")[0], 401)
        self.assertEqual(self.call("POST", "/api/gate/recordings", headers=RAW, raw=upload(meta()))[0], 401)
        self.assertEqual(self.call("POST", "/api/gate/recordings", headers={**ck, "Content-Type": "text/plain"}, raw=upload(meta()))[0], 404)
        store.set_org_limits(oid, status="Paused")
        self.assertEqual(self.call("GET", "/api/gate/recordings", headers=ck)[0], 403)

    def test_room_is_limited_and_a_very_large_sound_keeps_its_text_only(self):
        ck = self.signin(self.org("Full Co")[1])
        with mock.patch.object(recordings, "MOST", 10):
            s, d = self.save(ck, meta("Long video", digest="a" * 64), b"")
            self.assertEqual((s, d["recording"]["size"]), (200, 0), d)
            self.assertEqual(self.call("GET", f"/api/gate/recordings/{d['recording']['id']}/sound", headers=ck)[0], 404)
        for limit in ({"ROOM_ORG": 100}, {"ROOM_ALL": 100}, {"KEEP_FREE": 10**18}):
            with mock.patch.multiple(recordings, **limit):
                s, d = self.save(ck, meta("No room"), b"other sound " * 20)
            self.assertEqual((s, d["code"]), (507, "no_room"), limit)
        self.assertEqual(self.names(ck), ["Long video"])
        for bad in (b"not json\nxx", upload({"folder": "F"}), upload(meta(), b"")):
            self.assertEqual(self.call("POST", "/api/gate/recordings", headers={**ck, **RAW}, raw=bad)[0], 400)


if __name__ == "__main__":
    unittest.main()
