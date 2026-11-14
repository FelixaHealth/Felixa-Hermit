"""The local review file: consent, where it lives and who can read it, closed lists, one review per item, masking at the door, deleting."""
import os, sqlite3, stat
from pathlib import Path

import pytest
from reviewfixtures import db_text, record, seed

from ptb_app import review_store as RS, review_vocab as V


def mode(p) -> int:
    return stat.S_IMODE(os.stat(p).st_mode)


def save(rec=None, material=b"run-1", **kw):
    return RS.store.save(rec or record(), material, **kw)


# ---- where, when, who can read -------------------------------------------------------------------------------------------------------------------------------------------------------

def test_default_data_folder_is_the_data_folder_of_the_app(monkeypatch):
    monkeypatch.delenv("PTB_DATA_DIR", raising=False)
    assert RS.data_dir() == RS.APP_ROOT / "data" and RS.db_path() == RS.APP_ROOT / "data" / "ptb_reviews.db" and (RS.APP_ROOT / "server").is_dir() and (RS.APP_ROOT / "web").is_dir()
    assert RS.exports_dir() == RS.APP_ROOT / "data" / "exports"


def test_env_var_moves_the_folder(monkeypatch, tmp_path):
    monkeypatch.setenv("PTB_DATA_DIR", str(tmp_path / "elsewhere"))
    assert RS.data_dir() == tmp_path / "elsewhere" and RS.db_path() == tmp_path / "elsewhere" / "ptb_reviews.db"


def test_looking_never_makes_the_file_or_the_folder():
    s = RS.store
    assert not s.exists() and s.consent_given() is False and s.count() == 0 and s.rows() == [] and s.row(1) is None and s.session(b"x", "sig") == [] and s.page() == ([], 0)
    assert s.run_hash(b"x") is None and s.reviewer() == RS.DEFAULT_REVIEWER == "Me" and s.delete(1) is False
    assert RS.storage_info()["exists"] is False and not RS.data_dir().exists()


def test_nothing_is_saved_before_the_person_agrees():
    with pytest.raises(RS.NoConsent): save()
    assert not RS.data_dir().exists() and RS.store.count() == 0


def test_first_save_makes_a_private_folder_and_file():
    saved, created = save(consent=True)
    assert created is True and saved["id"] == 1 and RS.store.consent_given() is True and RS.store.count() == 1
    assert mode(RS.data_dir()) == 0o700 and mode(RS.db_path()) == 0o600
    assert (RS.data_dir() / ".gitignore").read_text() == "*\n"                    # the reviews cannot be committed by accident
    assert RS.storage_info()["exists"] is True and str(RS.db_path()) in RS.storage_info()["text"]
    assert RS.CONSENT_TEXT == "Keep my reviews on this computer so Felixa can learn from them. Only short masked quotes are kept. You can delete everything any time."


def test_consent_given_once_lets_later_saves_through():
    save(consent=True); saved, created = save(record(1), b"run-2")                # no tick this time: the earlier one holds
    assert created and RS.store.count() == 2


def test_a_folder_that_is_not_ours_keeps_its_rights(tmp_path, monkeypatch):
    other = tmp_path / "shared"; other.mkdir(); os.chmod(other, 0o755); (other / "notes.txt").write_text("mine")
    monkeypatch.setenv("PTB_DATA_DIR", str(other))
    save(consent=True)
    assert mode(other) == 0o755 and (other / "notes.txt").read_text() == "mine" and mode(RS.db_path()) == 0o600 and not (other / ".gitignore").exists()


def test_a_folder_that_holds_only_our_files_is_tightened(tmp_path, monkeypatch):
    mine = tmp_path / "data"; mine.mkdir(); os.chmod(mine, 0o755)
    monkeypatch.setenv("PTB_DATA_DIR", str(mine))
    save(consent=True)
    assert mode(mine) == 0o700


def test_the_file_is_made_private_again_if_it_was_opened_up():
    save(consent=True); os.chmod(RS.db_path(), 0o644)
    RS.store.count()
    assert mode(RS.db_path()) == 0o600


# ---- closed lists -------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("change", [
    {"item_type": "person"}, {"item_type": ""}, {"verdict": "agree"}, {"verdict": None}, {"reasons": ["not_a_reason"]}, {"reasons": ["friendly_or_joking"]},          # a reason of another verdict
    {"verdict": "wrong", "reasons": ["friendly_or_joking", "normal_request", "not_what_words_mean", "wrong_person"]}, {"reasons": "quote_shows_it"}, {"reasons": [1]}, {"reviewer": "bob@example.com"},
    {"reviewer": "x" * 25}, {"reviewer": "Call 0123456789"}, {"item_key": ""}, {"item_key": None}])
def test_only_the_closed_shape_is_accepted(change):
    with pytest.raises(RS.BadReview): save(dict(record(), **change), consent=True)
    assert not RS.db_path().exists() or RS.store.count() == 0


def test_every_reason_of_every_verdict_is_accepted_and_up_to_three():
    for v in V.VERDICTS:
        codes = [c for c, _ in V.REASONS[v]]
        saved, _ = save(record(0, v, codes[:3], ref=f"r-{v}"), consent=True)
        assert saved["reasons"] == codes[:3] and saved["verdict"] == v
    assert RS.store.count() == 4


def test_the_reasons_are_the_codes_whatever_way_they_were_written():
    saved, _ = save(record(0, "right", ["The quote shows it", "pattern_repeats"]), consent=True)
    assert saved["reasons"] == ["quote_shows_it", "pattern_repeats"]
    assert V.norm_verdict("Partly right") == "partly" and V.norm_verdict("Not sure") == "not_sure" and V.norm_verdict("agree") is None and V.norm_reason("Cannot tell") == "cannot_tell"


def test_a_reason_given_twice_counts_once():
    saved, _ = save(record(0, "right", ["quote_shows_it", "quote_shows_it", "The quote shows it"]), consent=True); assert saved["reasons"] == ["quote_shows_it"]


def test_a_review_with_no_reason_is_allowed():
    saved, _ = save(record(0, "right", []), consent=True); assert saved["reasons"] == []


def test_the_reviewer_is_a_short_name():
    for ok in ("Me", "Sam Lee", "A. Rowe", "O'Neil", "Zoë", "team-2"): assert RS.clean_reviewer(ok) == ok
    assert RS.clean_reviewer("  Sam   Lee ") == "Sam Lee"
    for bad in ("", "   ", None, 5, "a@b.com", "http://x.y", "x" * 25, "12345 people", "Name\nwith newline?", "<b>x</b>"): assert RS.clean_reviewer(bad) is None
    saved, _ = save(dict(record(), reviewer="Sam"), consent=True); assert saved["reviewer"] == "Sam" and RS.store.reviewer() == "Sam"


def test_numbers_that_are_not_levels_or_confidences_are_dropped():
    saved, _ = save(dict(record(), engine_level=99, engine_confidence=5, engine_band="x" * 50), consent=True)
    assert saved["engine_level"] is None and saved["engine_confidence"] is None and len(saved["engine_band"]) == 20
    saved, _ = save(dict(record(1), engine_level=True, engine_confidence=True), b"run-2")
    assert saved["engine_level"] is None and saved["engine_confidence"] is None


# ---- one review per item; the last one counts -------------------------------------------------------------------------------------------------------------------------------------------

def test_changing_a_verdict_changes_the_review_and_the_last_one_counts():
    first, created = save(record(0, "right", ["quote_shows_it"]), consent=True)
    again, created2 = save(record(0, "wrong", ["friendly_or_joking", "normal_request"]))
    assert created and not created2 and again["id"] == first["id"] and RS.store.count() == 1
    assert again["verdict"] == "wrong" and again["reasons"] == ["friendly_or_joking", "normal_request"] and again["created_at"] == first["created_at"] and again["updated_at"] >= first["updated_at"]
    assert RS.store.row(first["id"])["verdict"] == "wrong"


def test_the_same_item_of_another_run_or_another_engine_is_another_review():
    save(consent=True); save(record(0), b"run-2")
    save(record(0, engine={"key": "ollama", "model": "qwen2.5:7b", "mode": "quick"}))
    assert RS.store.count() == 3
    save(record(0, versions={"app": "t", "engine": "e2", "cues": "c1", "risk": "r1"}))                      # another engine version is another engine
    assert RS.store.count() == 4


def test_the_session_lists_the_reviews_of_one_run_and_engine():
    save(record(0), b"run-1", consent=True); save(record(1), b"run-1"); save(record(2), b"run-2")
    sig = RS.engine_sig({"key": "rules", "model": None, "mode": None}, {"engine": "e1", "cues": "c1", "risk": "r1"})
    assert [r["item_ref"] for r in RS.store.session(b"run-1", sig)] == ["ref0", "ref1"] and [r["item_ref"] for r in RS.store.session(b"run-2", sig)] == ["ref2"]
    assert RS.store.session(b"run-3", sig) == [] and RS.store.session(b"run-1", "another|engine") == []


def test_reviews_saved_at_the_same_time_are_all_kept():
    import threading
    save(consent=True); errors = []

    def work(k):
        try:
            for j in range(10): RS.store.save(record(k * 100 + j), f"run-{k}".encode())
            RS.store.count(); RS.store.rows()
        except Exception as e: errors.append(type(e).__name__)
    ts = [threading.Thread(target=work, args=(k,)) for k in range(1, 9)]
    for t in ts: t.start()
    for t in ts: t.join()
    assert errors == [] and RS.store.count() == 81 and len({r["id"] for r in RS.store.rows()}) == 81


# ---- the run hash: the same chat is recognised, the chat cannot be read back ---------------------------------------------------------------------------------------------------------------

def test_the_run_hash_is_short_stable_and_not_the_chat():
    a, _ = save(record(0), b"the whole chat is here", consent=True); b, _ = save(record(1), b"the whole chat is here"); c, _ = save(record(2), b"another chat")
    assert a["run_hash"] == b["run_hash"] != c["run_hash"] and len(a["run_hash"]) == RS.RUN_HASH_CHARS == 16 and int(a["run_hash"], 16) >= 0
    assert "whole chat" not in db_text()


def test_the_hash_has_a_key_that_stays_in_the_file(tmp_path, monkeypatch):
    a, _ = save(consent=True, material=b"same chat")
    monkeypatch.setenv("PTB_DATA_DIR", str(tmp_path / "second"))
    b, _ = save(consent=True, material=b"same chat")
    assert a["run_hash"] != b["run_hash"]                                           # no one can work out a chat's code without the file


# ---- masking at the door -----------------------------------------------------------------------------------------------------------------------------------------------------------

def test_quotes_are_masked_again_and_cut_whatever_the_caller_passed():
    long = "word " * 100
    rec = record(0, quotes=[{"who": "P1", "text": "Mail me at jo.smith@example.com or ring +44 7911 123456 now"}, {"who": "P2", "text": long}, {"who": "Marcus", "text": "a name as a label"},
                            {"who": "P3", "text": "   "}, {"who": "P1", "text": "third"}, {"who": "P1", "text": "fourth is cut"}, "not a quote", {"who": "P1"}],
                 context=[{"who": "P1", "text": "see https://secret.example.org/x"}, {"who": "P2", "text": "b"}, {"who": "P2", "text": "c is cut"}])
    saved, _ = save(rec, consent=True)
    ex = saved["excerpts"]
    assert len(ex) == 3 and [q["who"] for q in ex] == ["P1", "P2", "P1"] and ex[0]["text"] == "Mail me at [email] or ring [phone] now" and len(ex[1]["text"]) <= RS.EXCERPT_CHARS
    assert [q["text"] for q in saved["context_before"]] == ["see [link]", "b"]
    assert "jo.smith" not in db_text() and "secret.example" not in db_text() and "Marcus" not in db_text()


def test_the_roles_keep_p_labels_only():
    saved, _ = save(dict(record(), roles={"actor": "P1", "target": "Marcus", "Bad Key": "P2", "other": "P12"}), consent=True)
    assert saved["roles"] == {"actor": "P1", "target": None, "other": "P12"}
    saved, _ = save(dict(record(1), roles="Marcus"), b"run-2"); assert saved["roles"] is None


def test_public_view_has_only_the_start_of_the_run_code():
    saved, _ = save(consent=True); pub = RS.public(saved)
    assert pub["run"] == saved["run_hash"][:8] and "run_hash" not in pub and "engine_sig" not in pub and pub["excerpts"] == saved["excerpts"]


# ---- deleting -----------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_delete_one():
    a, _ = save(consent=True); b, _ = save(record(1), b"run-2")
    assert RS.store.delete(a["id"]) is True and RS.store.delete(a["id"]) is False and RS.store.count() == 1 and RS.store.row(b["id"]) is not None


def test_delete_all_removes_the_file_and_the_consent_and_the_teaching_files():
    seed(3)
    ex = RS.exports_dir() / "20261030-134501"; RS.private_dir(RS.exports_dir()); ex.mkdir(mode=0o700)
    for n in RS.EXPORT_FILES: (ex / n).write_text("x")
    gone = RS.store.delete_all()
    assert gone == {"reviews": 3, "exports": 1} and not RS.db_path().exists() and not (RS.exports_dir()).exists()
    assert RS.store.consent_given() is False and RS.store.count() == 0
    with pytest.raises(RS.NoConsent): save()                                          # after deleting everything the person has to agree again


def test_delete_all_never_removes_a_file_that_is_not_ours():
    seed(1)
    ex = RS.exports_dir() / "20261030-134501"; RS.private_dir(RS.exports_dir()); ex.mkdir(mode=0o700)
    (ex / "train.jsonl").write_text("x"); (ex / "my-adapter.bin").write_text("mine"); other = RS.exports_dir() / "my own notes"; other.mkdir(); (other / "a.txt").write_text("mine")
    RS.store.delete_all()
    assert not (ex / "train.jsonl").exists() and (ex / "my-adapter.bin").read_text() == "mine" and (other / "a.txt").read_text() == "mine"


def test_delete_all_with_nothing_there_is_fine():
    assert RS.store.delete_all() == {"reviews": 0, "exports": 0}


def test_a_deleted_review_is_wiped_from_the_bytes_of_the_file():
    marker = "Alpha bravo charlie delta echo foxtrot golf hotel india"
    a, _ = save(record(0, quotes=[{"who": "P1", "text": marker}], context=[]), consent=True); save(record(1), b"run-2")
    assert marker in db_text()
    assert RS.store.delete(a["id"]) is True
    assert marker not in db_text() and RS.store.count() == 1                                  # not left behind in a free page of the file


def test_delete_all_leaves_no_file_behind():
    seed(2); p = RS.db_path(); assert p.exists()
    RS.store.delete_all()
    assert not p.exists() and not [f for f in RS.data_dir().iterdir() if f.name.startswith("ptb_reviews")]


# ---- a damaged file, the switch -----------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_damaged_file_is_a_clear_error_and_can_still_be_deleted():
    RS.private_dir(RS.data_dir()); RS.db_path().write_bytes(b"this is not a database at all" * 50)
    for call in (RS.store.count, RS.store.rows, RS.store.consent_given, lambda: save(consent=True)):
        with pytest.raises(RS.StoreError): call()
    assert RS.store.delete_all()["reviews"] == 0 and not RS.db_path().exists()
    save(consent=True); assert RS.store.count() == 1                                  # and a new file can be made


def test_a_folder_that_cannot_be_written_is_a_clear_error(tmp_path, monkeypatch):
    f = tmp_path / "afile"; f.write_text("x")
    monkeypatch.setenv("PTB_DATA_DIR", str(f / "data"))                                # the parent is a file: no folder can be made
    with pytest.raises(RS.StoreError): save(consent=True)


def test_the_four_answers_and_their_reasons_are_the_closed_lists_of_the_spec():
    assert V.VERDICTS == ("right", "partly", "wrong", "not_sure") and [V.VERDICT_LABEL[v] for v in V.VERDICTS] == ["Right", "Partly right", "Wrong", "Not sure"] and [V.VERDICT_KEY[v] for v in V.VERDICTS] == ["1", "2", "3", "4"]
    assert [l for _, l in V.REASONS["right"]] == ["The quote shows it", "The pattern repeats", "The mechanism fits"]
    assert [l for _, l in V.REASONS["partly"]] == ["Real but too strong", "Real but too weak", "Right idea, wrong person", "Needs more context"]
    assert [l for _, l in V.REASONS["wrong"]] == ["Friendly or joking", "Normal request", "Not what the words mean", "Wrong person", "Quote taken out of context", "Just a media or system line"]
    assert [l for _, l in V.REASONS["not_sure"]] == ["Need earlier messages", "Need to know the people", "Cannot tell"] and V.MAX_REASONS == 3 and V.ITEM_TYPES == ("flag", "hint", "pattern")
    assert len(V.REASON_LABEL) == 16 and set(V.REASON_VERDICT.values()) == set(V.VERDICTS) and V.DECIDED == ("right", "partly", "wrong")


@pytest.mark.parametrize("verdict,reasons,agrees", [("right", [], True), ("right", ["quote_shows_it"], True), ("wrong", [], False), ("wrong", ["friendly_or_joking"], False), ("partly", ["too_strong"], False), ("partly", [], False),
                                                    ("partly", ["needs_more_context"], None), ("partly", ["too_weak", "needs_more_context"], None), ("not_sure", ["cannot_tell"], None), ("nonsense", [], None)])
def test_who_agrees_with_the_engine(verdict, reasons, agrees):
    assert V.agrees(verdict, reasons) is agrees
    assert V.AGREE_WORDS == {True: "You and the engine agree.", False: "You see it differently."}


def test_the_feature_can_be_switched_off(monkeypatch):
    assert RS.enabled() is True
    for off in ("0", " 0 "): monkeypatch.setenv("PTB_REVIEW", off); assert RS.enabled() is False
    for on in ("1", "", "yes"): monkeypatch.setenv("PTB_REVIEW", on); assert RS.enabled() is True


def test_the_file_is_a_sqlite_file_with_the_table_of_reviews():
    save(consent=True)
    con = sqlite3.connect(str(RS.db_path()))
    try: cols = [r[1] for r in con.execute("PRAGMA table_info(reviews)")]
    finally: con.close()
    for c in ("id", "created_at", "updated_at", "reviewer", "item_type", "item_key", "engine", "versions", "engine_level", "engine_confidence", "verdict", "reasons", "excerpts", "context_before", "run_hash"):
        assert c in cols
