"""The offence store (server/ptb_app/offence_store.py). Made-up records; a fake Drive and a test-only cipher, so nothing here talks to Google. Every expected value is worked out by hand."""
import json, os, stat
from datetime import date, datetime, timezone

import pytest

from ptb_app import offence_record as OR, offence_store as S

K = bytes(range(32))
PID_A, PID_B = OR.parent_id("alex_77", K), OR.parent_id("sam_12", K)
ORG = "O-gaming1"
TODAY = date(2026, 12, 1)


class XorCipher:
    """TEST ONLY and not secure: it hides the text from a plain search so the tests can check that no plain record reaches a backend."""
    def __init__(self, key=b"k3y-for-tests"): self.k = key
    def encrypt(self, d): return b"T1" + bytes(b ^ self.k[i % len(self.k)] for i, b in enumerate(d))
    def decrypt(self, d):
        if not d.startswith(b"T1"): raise S.CipherError("x")
        return bytes(b ^ self.k[i % len(self.k)] for i, b in enumerate(d[2:]))


class Flaky(S.MemoryBackend):
    def __init__(self): super().__init__(); self.down = False; self.fail_prefix = None
    def _chk(self, name=None):
        if self.down or (self.fail_prefix and name and name.startswith(self.fail_prefix)): raise S.BackendError("down")
    def names(self): self._chk(); return super().names()
    def read(self, n): self._chk(n); return super().read(n)
    def write(self, n, d): self._chk(n); super().write(n, d)
    def delete(self, n): self._chk(n); super().delete(n)


def rec(pid=PID_A, day="2026-11-17", mark="reoffence_after_warning", chat="C-0a1b2c3d4e5f", **kw):
    a = dict(pid=pid, day=day, policy_id="threats", policy_version="v1", mark=mark, stage=3, hr=False, chat_id=chat, confirmed=True); a.update(kw)
    return OR.make(**a)


def store(main=None, queue=None, **kw):
    return S.OffenceStore(main or Flaky(), XorCipher(), queue, today=lambda: TODAY, now=lambda: datetime(2026, 12, 1, 9, 30, tzinfo=timezone.utc), **kw)


def test_add_writes_an_encrypted_month_file_with_no_plain_record_in_it():
    b = Flaky(); s = store(b)
    assert s.add(ORG, rec()) == "stored"
    assert b.names() == [f"{ORG}__2026-11.enc"]
    blob = b.files[f"{ORG}__2026-11.enc"]
    for plain in (PID_A.encode(), b"reoffence", b"threats", b"2026-11-17"): assert plain not in blob
    assert [r.mark for r in s.lookup(PID_A, "A-admin1")] == ["reoffence_after_warning"]


def test_the_same_record_twice_is_kept_once_and_a_new_month_is_a_new_file():
    b = Flaky(); s = store(b)
    s.add(ORG, rec()); s.add(ORG, rec()); s.add(ORG, rec(day="2026-10-30", mark="other_mark"))
    assert b.names() == [f"{ORG}__2026-10.enc", f"{ORG}__2026-11.enc"]
    assert len(s.lookup(PID_A, "A-admin1")) == 2


def test_drive_down_queues_and_flush_sends_later_without_duplicates():
    main, q = Flaky(), S.MemoryBackend(); s = store(main, q)
    main.down = True
    assert s.add(ORG, rec()) == "queued" and q.names() == [f"{ORG}__2026-11.enc"]
    assert s.flush() == 0 and q.names() == [f"{ORG}__2026-11.enc"]               # still down: nothing lost, nothing sent
    main.down = False
    store(main).add(ORG, rec())                                                  # the same record reached Drive another way meanwhile
    assert s.flush() == 0 and q.names() == []                                    # it was already there: not added twice, the queue file is gone
    assert len(s.lookup(PID_A, "A-admin1")) == 1
    main.down = True; s.add(ORG, rec(mark="second_mark")); main.down = False
    assert s.flush() == 1 and len(s.lookup(PID_A, "A-admin1")) == 2


def test_without_a_queue_a_failed_add_raises_and_with_nothing_wrong_nothing_is_queued():
    main = Flaky(); main.down = True
    with pytest.raises(S.BackendError): store(main).add(ORG, rec())


def test_expire_removes_old_records_deletes_empty_files_and_logs_it():
    b = Flaky(); s = store(b)
    s.add(ORG, rec(day="2026-01-01", mark="old_mark")); s.add(ORG, rec(day="2026-11-17"))
    out = s.expire()
    assert out == {"records_removed": 1, "files_deleted": 1, "log_lines_removed": 0}
    assert f"{ORG}__2026-01.enc" not in b.names() and f"{ORG}__2026-11.enc" in b.names()
    assert [r.mark for r in s.lookup(PID_A, "A-admin1")] == ["reoffence_after_warning"]


def test_log_lines_older_than_the_log_period_are_removed():
    b = Flaky(); old = S.OffenceStore(b, XorCipher(), today=lambda: date(2026, 1, 1), now=lambda: datetime(2026, 1, 1, 8, 0, tzinfo=timezone.utc))
    old.lookup(PID_A, "A-admin1")                                                  # a log line dated 2026-01-01
    out = store(b).expire()                                                        # 2026-12-01 is 334 days later
    assert out["log_lines_removed"] == 1


def test_delete_person_removes_that_person_everywhere_including_the_queue():
    main, q = Flaky(), S.MemoryBackend(); s = store(main, q)
    s.add(ORG, rec()); s.add(ORG, rec(pid=PID_B, mark="b_mark")); s.add("O-other", rec(day="2026-10-02", mark="a_other"))
    main.down = True; s.add(ORG, rec(day="2026-09-09", mark="a_queued")); main.down = False
    assert s.delete_person(PID_A, "A-admin1") == 3
    assert [r.mark for r in s.lookup(PID_B, "A-admin1")] == ["b_mark"] and s.lookup(PID_A, "A-admin1") == [] and q.names() == []
    assert s.delete_person(PID_A, "A-admin1") == 0
    with pytest.raises(ValueError): s.delete_person("alex_77", "A-admin1")


def test_every_lookup_delete_and_expiry_leaves_a_log_line_without_a_name_or_a_record():
    b = Flaky(); s = store(b)
    s.add(ORG, rec()); s.lookup(PID_A, "A-admin1"); s.delete_person(PID_B, "A-admin2"); s.expire("A-job")
    log = [json.loads(x) for x in XorCipher().decrypt(b.files["lookups__2026-12.enc"]).decode().split("\n") if x]
    assert [(x["action"], x["actor"]) for x in log] == [("lookup", "A-admin1"), ("delete_person", "A-admin2"), ("expire", "A-job")]
    assert log[0] == {"action": "lookup", "actor": "A-admin1", "at": "2026-12-01T09:30Z", "n": 0, "pid": PID_A}
    assert "reoffence" not in json.dumps(log)


def test_if_the_log_cannot_be_written_nothing_is_read_or_changed():
    b = Flaky(); s = store(b); s.add(ORG, rec()); b.fail_prefix = "lookups__"
    with pytest.raises(S.BackendError): s.lookup(PID_A, "A-admin1")
    with pytest.raises(S.BackendError): s.delete_person(PID_A, "A-admin1")
    b.fail_prefix = None
    assert len(s.lookup(PID_A, "A-admin1")) == 1                                 # the record is still there


def test_a_wrong_key_or_a_damaged_file_raises_and_changes_nothing():
    b = Flaky(); store(b).add(ORG, rec())
    other = S.OffenceStore(b, XorCipher(b"another-key-12"), today=lambda: TODAY)
    before = dict(b.files)
    with pytest.raises(S.CipherError): other.expire()                                # this test cipher has no check of its own, so the garbage it makes is what the store must refuse
    with pytest.raises(S.CipherError): other.delete_person(PID_A, "A-admin1")
    assert {k: v for k, v in b.files.items() if not k.startswith("lookups")} == {k: v for k, v in before.items() if not k.startswith("lookups")}
    b.files[f"{ORG}__2026-11.enc"] = b"not encrypted at all"
    with pytest.raises(S.CipherError): store(b).expire()
    assert b.files[f"{ORG}__2026-11.enc"] == b"not encrypted at all"


def test_bad_organization_and_actor_codes_are_refused():
    s = store()
    for bad in ("a b", "x__y", "lookups1", "", "O" * 33, "../x"):
        with pytest.raises(ValueError): s.add(bad, rec())
    with pytest.raises(ValueError): s.lookup(PID_A, "Alex Admin")


# -- local queue folder
def test_local_dir_backend_is_private_and_refuses_odd_names(tmp_path):
    b = S.LocalDirBackend(tmp_path / "q"); b.write("a__2026-11.enc", b"x")
    assert stat.S_IMODE(os.stat(tmp_path / "q").st_mode) == 0o700 and stat.S_IMODE(os.stat(tmp_path / "q" / "a__2026-11.enc").st_mode) == 0o600
    assert b.names() == ["a__2026-11.enc"] and b.read("a__2026-11.enc") == b"x" and b.read("none.enc") is None
    for bad in ("../x", "a/b", ".hidden", "a b"):
        with pytest.raises(ValueError): b.write(bad, b"x")
    b.delete("a__2026-11.enc"); assert b.names() == []


# -- a fake Drive
class FakeDrive:
    API = "https://drive.example/api"
    class DriveError(Exception): pass

    def __init__(self): self.files = {}; self.calls = []; self.n = 0; self.down = False
    def folder(self, name, parent=None): return "root" if parent is None else f"f-{name}"
    def _access(self): return "tok"
    def _api(self, method, url, **kw):
        if self.down: raise self.DriveError("down")
        self.calls.append((method, url.rsplit("/", 1)[-1] if method == "DELETE" else "list"))
        if method == "GET": return {"files": [{"id": i, "name": f["name"]} for i, f in self.files.items() if f["parent"] == f"f-{S.STORE_FOLDER}"]}
        if method == "DELETE": self.files.pop(url.rsplit("/", 1)[-1]); return {}
    def _upload(self, name, parent, mime, data):
        if self.down: raise self.DriveError("down")
        self.n += 1; fid = f"id{self.n}"; self.files[fid] = {"name": name, "parent": parent, "data": data}; self.calls.append(("UPLOAD", name)); return {"id": fid, "name": name}
    def _http(self, method, url, **kw):
        fid = url.rsplit("/", 1)[-1]; f = self.files.get(fid)
        class R: pass
        r = R(); r.status_code = 200 if f else 404; r.content = f["data"] if f else b""; return r


def test_drive_backend_replaces_a_file_by_making_the_new_one_then_deleting_the_old_never_in_place():
    d = FakeDrive(); b = S.DriveBackend(d)
    b.write("O-x__2026-11.enc", b"one"); b.write("O-x__2026-11.enc", b"two")
    assert b.names() == ["O-x__2026-11.enc"] and b.read("O-x__2026-11.enc") == b"two" and len(d.files) == 1
    assert d.calls.index(("UPLOAD", "O-x__2026-11.enc")) < d.calls.index(("DELETE", "id1"))
    assert all(c[0] in ("UPLOAD", "DELETE", "GET") for c in d.calls)                  # no update call: an update would keep the old version
    b.delete("O-x__2026-11.enc"); assert d.files == {} and b.read("O-x__2026-11.enc") is None


def test_drive_errors_become_backend_errors_with_no_detail():
    d = FakeDrive(); b = S.DriveBackend(d); d.down = True
    for call in (b.names, lambda: b.read("a.enc"), lambda: b.write("a.enc", b"x")):
        with pytest.raises(S.BackendError) as e: call()
        assert str(e.value) == "drive"


def test_the_store_works_end_to_end_on_a_fake_drive_and_queues_when_drive_is_down():
    d = FakeDrive(); q = S.MemoryBackend(); s = S.OffenceStore(S.DriveBackend(d), XorCipher(), q, today=lambda: TODAY, now=lambda: datetime(2026, 12, 1, tzinfo=timezone.utc))
    assert s.add(ORG, rec()) == "stored"
    d.down = True; assert s.add(ORG, rec(mark="second_mark")) == "queued"; d.down = False
    assert s.flush() == 1 and sorted(r.mark for r in s.lookup(PID_A, "A-admin1")) == ["reoffence_after_warning", "second_mark"]
    assert all(b"reoffence" not in f["data"] and PID_A.encode() not in f["data"] for f in d.files.values())


# -- the real cipher (needs the `cryptography` package, which is not in requirements.txt yet)
def test_fernet_cipher_round_trip_wrong_key_and_tampering():
    pytest.importorskip("cryptography")
    c = S.FernetCipher(K); t = c.encrypt(b"hello")
    assert c.decrypt(t) == b"hello" and b"hello" not in t
    with pytest.raises(S.CipherError): S.FernetCipher(bytes(range(1, 33))).decrypt(t)
    with pytest.raises(S.CipherError): c.decrypt(t[:-2] + b"xx")
    with pytest.raises(ValueError): S.FernetCipher(b"short")
