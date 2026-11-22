"""The offence record and the Parent ID (server/ptb_app/offence_record.py). Made-up handles only; every expected value is worked out by hand."""
import json, os, stat
from datetime import date

import pytest

from ptb_app import offence_record as O

K1 = bytes(range(32))
K2 = bytes(range(1, 33))


def rec(**kw):
    a = dict(pid=O.parent_id("alex_77", K1), day="2026-11-17", policy_id="threats", policy_version="v1", mark="reoffence_after_warning", stage=3, hr=False, chat_id="C-0a1b2c3d4e5f", confirmed=True)
    a.update(kw); return O.make(**a)


def test_parent_id_is_stable_and_shaped():
    a = O.parent_id("alex_77", K1)
    assert a == O.parent_id("alex_77", K1) and a.startswith("P-") and len(a) == 2 + O.ID_CHARS
    assert all(c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567" for c in a[2:])


def test_parent_id_folds_case_spacing_and_lookalike_forms():
    a = O.parent_id("alex_77", K1)
    assert O.parent_id("  ALEX_77 ", K1) == a
    assert O.parent_id("ＡＬＥＸ_77", K1) == a             # full-width letters fold to the same name


def test_parent_id_differs_by_key_platform_and_handle():
    a = O.parent_id("alex_77", K1)
    assert O.parent_id("alex_77", K2) != a
    assert O.parent_id("alex_77", K1, platform="discord") != a
    assert O.parent_id("alex_77", K1, platform="discord") != O.parent_id("alex_77", K1, platform="steam")
    assert O.parent_id("alex_78", K1) != a


def test_parent_id_does_not_contain_the_handle_and_refuses_empty_input():
    a = O.parent_id("alexander", K1)
    assert "alexander" not in a.lower() and "alex" not in a.lower()
    with pytest.raises(ValueError): O.parent_id("   ", K1)
    with pytest.raises(ValueError): O.parent_id("alex", b"short")


def test_key_file_is_made_once_private_and_reread(tmp_path):
    p = tmp_path / "keys" / "parent_id.key"
    k = O.load_key(p)
    assert len(k) == O.KEY_BYTES and O.load_key(p) == k
    assert stat.S_IMODE(os.stat(p).st_mode) == 0o600
    with pytest.raises(FileNotFoundError): O.load_key(tmp_path / "none.key", create=False)
    p.write_bytes(b"damaged")
    with pytest.raises(ValueError): O.load_key(p)


def test_a_record_has_no_field_for_text():
    assert O.FIELDS == ("parent_id", "day", "expires", "policy_id", "policy_version", "mark", "stage", "hr", "chat_id", "confirmed")


def test_expiry_day_is_the_day_plus_the_retention_period():
    r = rec()
    assert r.expires == "2027-05-16"                      # 2026-11-17 + 180 days: 13 days of Nov left, 31 Dec, 31 Jan, 28 Feb, 31 Mar, 30 Apr, 16 May = 180
    assert not O.expired(r, date(2027, 5, 15)) and O.expired(r, date(2027, 5, 16)) and O.expired(r, date(2028, 1, 1))


def test_a_record_refuses_anything_that_is_not_a_code_a_day_or_a_number():
    for bad in ({"mark": "he said hello to me"}, {"mark": ""}, {"mark": "x" * 41}, {"policy_id": "no spaces allowed"}, {"chat_id": "Alex"},
                {"stage": 5}, {"stage": -1}, {"stage": True}, {"stage": "3"}, {"day": "17/11/2026"}, {"day": "2026-13-40"}, {"pid": "alex_77"}, {"pid": "P-abc"}):
        with pytest.raises(ValueError): rec(**bad)
    assert rec(stage=None, hr=True, mark="coercion_hr").stage is None


def test_the_line_round_trips_and_carries_no_handle():
    r = rec(); ln = O.to_line(r)
    assert O.from_line(ln) == r and "alex" not in ln.lower() and "\n" not in ln
    assert list(json.loads(ln)) == sorted(O.FIELDS)


def test_a_line_with_an_extra_or_missing_field_or_bad_value_is_refused():
    obj = json.loads(O.to_line(rec()))
    with pytest.raises(ValueError): O.from_line(json.dumps({**obj, "text": "he said hello"}))
    with pytest.raises(ValueError): O.from_line(json.dumps({k: v for k, v in obj.items() if k != "mark"}))
    with pytest.raises(ValueError): O.from_line(json.dumps({**obj, "expires": "2099-01-01"}))
    with pytest.raises(ValueError): O.from_line("[1, 2]")


def test_expiry_job_drops_old_and_damaged_lines_and_keeps_the_rest():
    old = O.to_line(rec(day="2026-01-01"))                 # expires 2026-06-30
    new = O.to_line(rec(day="2026-11-17"))
    lines = [old, new, "not json at all", json.dumps({"x": 1})]
    assert O.keep_unexpired(lines, date(2026, 12, 1)) == [new]
    assert O.keep_unexpired(lines, date(2026, 6, 29)) == [old, new]       # the day before the old one's expiry day


def test_delete_by_parent_id_removes_only_that_person():
    a, b = O.parent_id("alex_77", K1), O.parent_id("sam_12", K1)
    la, lb = O.to_line(rec(pid=a)), O.to_line(rec(pid=b))
    assert O.without_person([la, lb, la], a) == [lb]
    assert O.without_person([la, lb], O.parent_id("nobody", K1)) == [la, lb]


def test_chat_ids_are_random_and_shaped():
    a, b = O.new_chat_id(), O.new_chat_id()
    assert a != b and a.startswith("C-") and len(a) == 14
