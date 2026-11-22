"""The in-memory job: a first result while it runs, a meter that never goes back, and the final result that replaces the first."""
from ptb_app import config
from ptb_app.store import Store


def test_the_first_result_the_meter_and_the_final_result():
    now = [0.0]; s = Store(clock=lambda: now[0]); jid = s.new_job("u")
    j = s.job(jid); assert j["state"] == "running" and j["partial"] is None and j["result"] is None and j["progress"] == {"stage": "Waiting to start", "done": 0, "total": 1, "percent": 0, "eta_seconds": None}
    s.meter(jid, 10, 50); s.meter(jid, 4, 40); p = s.job(jid)["progress"]; assert p["percent"] == 10 and p["eta_seconds"] == 40                         # the percent never goes back, the seconds left may
    s.meter(jid, 400, -5); p = s.job(jid)["progress"]; assert p["percent"] == 99 and p["eta_seconds"] == 0                                              # and it does not say 100 before the end
    s.progress(jid, "Reading with the AI", 3, 22); p = s.job(jid)["progress"]; assert p["stage"] == "Reading with the AI" and (p["done"], p["total"]) == (3, 22) and p["percent"] == 99
    s.set_partial(jid, {"stage": "rules"}); assert s.job(jid)["partial"] == {"stage": "rules"} and s.job(jid)["state"] == "running"
    s.finish(jid, {"stage": "final"}); j = s.job(jid)
    assert j["state"] == "done" and j["result"] == {"stage": "final"} and j["partial"] is None and j["progress"] == {"stage": "Done", "done": 1, "total": 1, "percent": 100, "eta_seconds": 0}
    s.set_partial(jid, {"stage": "rules"}); s.meter(jid, 5, 5); j = s.job(jid); assert j["partial"] is None and j["progress"]["percent"] == 100          # a finished job does not change


def test_a_failed_job_keeps_its_first_result_and_everything_expires():
    now = [0.0]; s = Store(clock=lambda: now[0]); jid = s.new_job("u"); s.set_partial(jid, {"stage": "rules"}); s.fail(jid, "claude_cli_login", "Claude is not signed in.")
    j = s.job(jid); assert j["state"] == "error" and j["error"] == {"code": "claude_cli_login", "message": "Claude is not signed in."} and j["partial"] == {"stage": "rules"} and j["result"] is None
    now[0] = config.EXPIRY_SECONDS + 1; assert s.job(jid) is None


def test_a_failed_job_may_settle_its_first_result():
    s = Store(); jid = s.new_job("u"); s.set_partial(jid, {"stage": "rules", "summary": {"notes": ["a", "still reading", "b"]}})
    s.fail(jid, "claude_cli_login", "Claude is not signed in.", settle=lambda r: {**r, "summary": {"notes": ["a", "did not finish", "b"]}})
    assert s.job(jid)["partial"]["summary"]["notes"] == ["a", "did not finish", "b"]
    other = s.new_job("u"); s.fail(other, "internal", "x", settle=lambda r: 1 / 0); assert s.job(other)["partial"] is None            # nothing to settle: the function is not called


def test_settle_partial_changes_only_the_still_reading_note():
    from ptb_app import pipeline
    first = {"stage": "rules", "flags": [1], "summary": {"notes": ["x", pipeline.STILL_READING, "y"], "messages_total": 3}}
    out = pipeline.settle_partial(first)
    assert out["summary"]["notes"] == ["x", pipeline.NOT_FINISHED, "y"] and out["flags"] == [1] and out["stage"] == "rules" and out["summary"]["messages_total"] == 3
    assert first["summary"]["notes"][1] == pipeline.STILL_READING                                                                       # the original is not changed
