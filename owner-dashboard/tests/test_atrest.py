"""Storage encryption (atrest.py): off without a key; with one, nothing readable is left on disk, and without the right key nothing is read or written."""
import contextlib, json, os, shutil, sys, tempfile, unittest
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
os.environ.setdefault("HERMIT_DATA", tempfile.mkdtemp(prefix="atrest-"))
import atrest, config, contribute, recordings, teach_store

KEY, OTHER = "k" * 40, "o" * 40
SECRET = "meet me behind the gym on Friday"
SOUND = b"RIFF" + SECRET.encode() * 3


def upload(name, sound=SOUND):
    head = json.dumps({"name": name, "folder": "Work", "words": [{"w": SECRET, "s": 0.0, "e": 1.0, "p": 1}], "text": SECRET, "seconds": 3}).encode()
    return head + b"\n" + sound


class Sealed(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="atrest-home-")
        self.env = mock.patch.dict(os.environ, {"HERMIT_DATA": self.home}); self.env.start()
        os.environ.pop("HERMIT_DATA_KEY", None); os.environ.pop("HERMIT_DELETE_UNENCRYPTED_BACKUP", None)
        self.data = mock.patch.object(config, "DATA", self.home); self.data.start()

    def tearDown(self):
        self.data.stop(); self.env.stop(); shutil.rmtree(self.home, ignore_errors=True)

    def key(self, value=KEY):
        if value is None: os.environ.pop("HERMIT_DATA_KEY", None)
        else: os.environ["HERMIT_DATA_KEY"] = value

    def disk(self, but=("before-encryption",)):
        out = b""
        for folder, dirs, files in os.walk(self.home):
            dirs[:] = [d for d in dirs if d not in but]
            for f in files:
                with open(os.path.join(folder, f), "rb") as h: out += h.read()
        return out


class TheKey(Sealed):
    def test_both_copies_of_the_module_are_the_same(self):
        with open(os.path.join(ROOT, "atrest.py"), "rb") as a, open(os.path.join(ROOT, os.pardir, "engine", "server", "ptb_app", "atrest.py"), "rb") as b:
            self.assertEqual(a.read(), b.read())

    def test_without_a_key_everything_is_as_before(self):
        self.assertEqual(atrest.state(), "off")
        self.assertEqual(atrest.enc_text("hello"), "hello"); self.assertEqual(atrest.enc_bytes(b"x"), b"x")
        self.assertEqual(atrest.report(), {}); self.assertEqual(os.listdir(self.home), [])

    def test_with_a_key_text_and_bytes_come_back_and_are_not_readable(self):
        self.key()
        sealed = atrest.enc_text(SECRET)
        self.assertTrue(sealed.startswith(atrest.TEXT)); self.assertNotIn("gym", sealed)
        self.assertEqual(atrest.dec_text(sealed), SECRET)
        self.assertEqual(atrest.dec_bytes(atrest.enc_bytes(SOUND)), SOUND)
        self.assertEqual(atrest.dec_text("older plain text"), "older plain text")
        self.assertEqual(atrest.report(), {"storage": "encrypted"})

    def test_once_sealed_a_missing_or_wrong_key_reads_and_writes_nothing(self):
        self.key(); sealed = atrest.enc_text(SECRET)
        for bad in (None, OTHER, "short"):
            self.key(bad)
            self.assertEqual(atrest.state(), "locked", bad)
            with self.assertRaises(atrest.Locked): atrest.enc_text("new")
            with self.assertRaises(atrest.Locked): atrest.enc_bytes(b"new")
            with self.assertRaises(atrest.Locked): atrest.dec_text(sealed)
        self.key()
        self.assertEqual(atrest.dec_text(sealed), SECRET)

    def test_a_key_too_short_is_not_used(self):
        self.key("short")
        self.assertEqual(atrest.state(), "short"); self.assertEqual(atrest.enc_text("a"), "a")
        self.assertEqual(atrest.report(), {"storage": "key too short"})


class Recordings(Sealed):
    def test_a_recording_is_saved_encrypted_and_read_back(self):
        self.key()
        rec, _ = recordings.add("org", "me", upload("Tuesday"))
        self.assertNotIn(b"gym", self.disk())
        self.assertEqual(recordings.sound("org", "me", rec["id"])[1], SOUND)
        self.assertEqual(recordings.listing("org", "me")[0]["name"], "Tuesday")
        self.assertEqual(recordings.change("org", "me", rec["id"], {"name": "Wednesday"})["name"], "Wednesday")
        self.assertNotIn(b"Wednesday", self.disk())

    def test_what_was_saved_before_the_key_is_encrypted_once_with_a_backup(self):
        rec, _ = recordings.add("org", "me", upload("Before"))
        self.assertIn(b"gym", self.disk())
        self.key()
        atrest.seal_all("master", recordings.seal_jobs())
        self.assertNotIn(b"gym", self.disk())                                              # also not in the database's free pages
        self.assertIn(b"gym", self.disk(but=()))                                           # the originals are kept until asked
        self.assertEqual(recordings.sound("org", "me", rec["id"])[1], SOUND)
        self.assertEqual(recordings.listing("org", "me")[0]["name"], "Before")
        self.assertEqual(atrest.report(), {"storage": "encrypted"})
        before = self.disk(but=())
        atrest.seal_all("master", recordings.seal_jobs())                                  # a second start changes nothing
        self.assertEqual(recordings.sound("org", "me", rec["id"])[1], SOUND)
        self.assertEqual(len(self.disk(but=())), len(before))
        atrest.drop_backup()
        self.assertTrue(os.path.isdir(atrest.backup_dir()))
        os.environ["HERMIT_DELETE_UNENCRYPTED_BACKUP"] = "1"
        atrest.drop_backup()
        self.assertNotIn(b"gym", self.disk(but=()))

    def test_locked_recordings_answer_that_they_are_locked(self):
        self.key(); recordings.add("org", "me", upload("One")); self.key(None)
        with self.assertRaises(atrest.Locked): recordings.listing("org", "me")
        with self.assertRaises(atrest.Locked): recordings.add("org", "me", upload("Two", b"other sound"))
        self.key()
        self.assertEqual([r["name"] for r in recordings.listing("org", "me")], ["One"])     # nothing was written while locked

    def test_an_item_with_no_room_for_its_backup_stays_as_it_was(self):
        rec, _ = recordings.add("org", "me", upload("Full disk"))
        self.key()
        with mock.patch.object(atrest, "SPARE", 10 ** 18): atrest.seal_all("master", recordings.seal_jobs())
        self.assertEqual(recordings.sound("org", "me", rec["id"])[1], SOUND)
        self.assertIn(b"gym", self.disk())
        self.assertGreater(atrest.report()["not_encrypted"], 0)


class SharedChats(Sealed):
    def setUp(self):
        super().setUp()
        self.paths = [mock.patch.object(teach_store, "PATH", os.path.join(self.home, "teach.db"))]
        for p in self.paths: p.start()

    def tearDown(self):
        for p in self.paths: p.stop()
        super().tearDown()

    def queue(self, text):
        with contribute._db(immediate=True) as c:
            c.execute("INSERT INTO contrib_inbox(chat_id, install_id, content_hash, messages, size, created) VALUES(?,?,?,?,?,?)",
                      ("c1", "i1", "h1", text, len(text), 1))

    def row(self):
        with contribute._db() as c: return dict(c.execute("SELECT * FROM contrib_inbox WHERE chat_id='c1'").fetchone())

    def test_a_locked_key_never_costs_a_waiting_chat(self):
        self.key()
        self.queue(atrest.enc_text(json.dumps([{"who": "P1", "text": SECRET}])))
        self.key(None)
        for _ in range(contribute.RETRY_MAX + 2):
            with contribute._db(immediate=True) as c: c.execute("UPDATE contrib_inbox SET state='pending', not_before=0")
            with self.assertRaises(atrest.Locked): contribute.lease(5)
            contribute._run_one(self.row())
        row = self.row()
        self.assertEqual((row["state"], row["attempts"]), ("pending", 0))
        self.key()
        with contribute._db(immediate=True) as c: c.execute("UPDATE contrib_inbox SET not_before=0")
        self.assertEqual(contribute.lease(5)[0]["messages"][0]["text"], SECRET)

    def test_waiting_chats_and_training_items_from_before_are_encrypted(self):
        self.queue(json.dumps([{"who": "P1", "text": SECRET}]))
        with teach_store.db() as c:
            c.execute("INSERT INTO items(id,source,consent,messages,reader_a,reader_b,a,b,pattern,blocks,held_out,rank,created,stages,lang,suggestions) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      ("app-1", "sample", 0, json.dumps([{"who": "P1", "text": SECRET}]), "x", "y", "{}", "{}", None, "[]", 0, 1, 1, "[]", "en", json.dumps([{"why": SECRET}])))
        self.key()
        import server
        server.seal_storage()
        self.assertNotIn(b"gym", self.disk())
        item = teach_store.get_item("app-1")
        self.assertEqual(item["messages"][0]["text"], SECRET); self.assertEqual(item["suggestions"][0]["why"], SECRET)
        self.assertEqual(contribute.lease(5)[0]["messages"][0]["text"], SECRET)


if __name__ == "__main__": unittest.main()
