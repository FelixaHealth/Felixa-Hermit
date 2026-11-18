"""Audit fixes for the life of a run and of the app around it. No real model: a pretend `claude` process (tests/test_claude_cli.py), a pretend model and a mocked HTTP layer. Made-up text only.
  1. Stop: after it, no new model call is started (not for the windows that were waiting, not for a child that was just being started, not by a call that waited for its turn), every running child is killed, and the
     analysis place is free at once.
  2. A request that another site caused may only read (Sec-Fetch-Site), on every route.
  3. The cloud tick says what really leaves.
  4. Only the page's own files are served (not the page tests, not the notes).
  5. The stores never drop a running job, or the upload it reads, before the finished ones."""
import asyncio, re, threading, time
from pathlib import Path

import httpx
import pytest

from aifakes import PretendModel
from conftest import analyse_body, engine, wait_job
from test_claude_cli import FakeProc, _try, fake                           # the pretend `claude` process and its fixture

from ptb_app import callers, config, main, pipeline, secrets_mem, verify
from ptb_app.store import Store

WEB = Path(__file__).resolve().parent.parent / "web"


# ---- helpers --------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def rows(n):
    return [("Sam Lee" if i % 2 else "Alex Rowe", f"Please can we meet about the project plan number {i}? It was due {i} days ago and the budget is {i}K.") for i in range(1, n + 1)]


def upload(client, n):
    return client.post("/api/upload", data={"text": "\n".join(f"{w}: {t}" for w, t in rows(n)) + "\n"}).json()["upload_id"]


def cli_body(up, mode="screening", **over):
    return analyse_body(up, sensitivity="sensitive", engine={"key": "claude_cli", "consent_cloud": True, "mode": mode}, **over)


def blocked():
    return FakeProc(block=threading.Event())                    # a child that waits (5 seconds at most) until it is killed


def wait_for(cond, seconds=8.0, step=0.01):
    t0 = time.monotonic()
    while time.monotonic() - t0 < seconds:
        if cond(): return True
        time.sleep(step)
    return False


def settled():
    """No worker thread of a run is left (a stopped run's thread must be gone, or it would still hold a place of the server for the next test)."""
    return wait_for(lambda: not any(t.name == "ptb-job" and t.is_alive() for t in threading.enumerate()), 6.0)


# ---- 1. Stop --------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_stop_starts_no_new_call_and_kills_every_child(client, fake):
    fake.make = staticmethod(blocked)
    jid = client.post("/api/analyse", json=cli_body(upload(client, 30), "screening")).json()["job_id"]            # 3 reading windows run; the second look and the patterns wait for a place
    assert wait_for(lambda: len(fake.calls) >= 3); time.sleep(0.1); n = len(fake.calls)                           # three children are running and the other windows are waiting
    assert client.delete(f"/api/jobs/{jid}").json() == {"ok": True}
    time.sleep(0.7)
    assert len(fake.calls) == n, "a call was started after Stop"
    assert all(c["proc"].killed for c in fake.calls) and callers.live_children() == 0
    assert settled(), "the thread of the stopped run is still there"


def test_after_two_stopped_runs_the_next_run_starts_at_once(client, fake, monkeypatch):
    monkeypatch.setattr(config, "STOP_LOOK_SECONDS", 0.02); monkeypatch.setattr(callers, "_CLI_SLOTS", threading.BoundedSemaphore(6))           # room for the children of both runs
    fake.make = staticmethod(blocked)
    ids = [client.post("/api/analyse", json=cli_body(upload(client, 30), "screening")).json()["job_id"] for _ in range(2)]
    assert wait_for(lambda: len(fake.calls) >= 6); time.sleep(0.2)
    for jid in ids: assert client.delete(f"/api/jobs/{jid}").json() == {"ok": True}
    t0 = time.monotonic()
    j = wait_job(client, client.post("/api/analyse", json=analyse_body(upload(client, 12))).json()["job_id"], timeout=30)
    took = time.monotonic() - t0
    assert j["state"] == "done" and took < 2.5, f"the word-rules run waited {took:.1f} s for a place"
    assert callers.live_children() == 0 and settled()


def test_a_run_stopped_while_it_waits_for_its_turn_reads_and_sends_nothing(client, fake):
    up = upload(client, 40); free = {"categories": [], "questions": [], "free_text": "Is there pressure in this chat?"}              # the question is the first thing a run would send
    assert main._slots.acquire(timeout=20) and main._slots.acquire(timeout=20)                                                         # both places of the server are taken: the new run has to wait
    try:
        jid = client.post("/api/analyse", json=cli_body(up, "screening", focus=free)).json()["job_id"]
        assert jid in main._cancellers                                                                                                 # it can be stopped from its first moment
        assert client.get(f"/api/jobs/{jid}").json()["progress"]["stage"] == "Waiting to start"
        assert client.delete(f"/api/jobs/{jid}").json() == {"ok": True}
    finally: main._slots.release(); main._slots.release()
    time.sleep(0.6)
    assert fake.calls == [] and settled()


def test_a_stopped_caller_starts_nothing_and_its_copies_too(fake):
    c = callers.ClaudeCliCaller(); copy = c.with_thinking(100); c.cancel()
    for who in (c, copy):
        with pytest.raises(callers.LlmError) as e: asyncio.run(who("s", "u", "haiku", None))
        assert e.value.code == "cancelled" and who.calls == 0
    assert fake.calls == [] and callers.live_children() == 0
    assert callers.plain("cancelled") and "cancelled" in callers.FATAL                           # nothing else is tried after it


def test_a_child_that_starts_after_the_stop_is_killed_at_once(fake, monkeypatch):
    caller = callers.ClaudeCliCaller(timeout=30); procs = []

    def spawn(args, cwd, env):
        caller.cancel()                                                                                  # Stop arrives while the child is being started, before it is known to anybody
        p = blocked(); procs.append(p); return p
    monkeypatch.setattr(callers, "_spawn", spawn)
    t0 = time.monotonic()
    with pytest.raises(callers.LlmError) as e: asyncio.run(caller("s", "u", "haiku", None))
    assert e.value.code == "cancelled" and procs[0].killed and callers.live_children() == 0 and time.monotonic() - t0 < 3


def test_a_call_that_waits_for_a_place_leaves_when_it_is_stopped(fake, monkeypatch):
    monkeypatch.setattr(config, "STOP_LOOK_SECONDS", 0.02)
    taken = [callers._CLI_SLOTS.acquire() for _ in range(config.CLI_GLOBAL_SLOTS)]                      # every place of the server is taken by other runs
    try:
        c = callers.ClaudeCliCaller(); out = {}
        th = threading.Thread(target=lambda: out.setdefault("r", _try(c)), daemon=True); th.start()
        time.sleep(0.15); assert th.is_alive()
        c.cancel(); th.join(3)
        assert not th.is_alive() and out["r"] == "cancelled" and fake.calls == []
    finally:
        for _ in taken: callers._CLI_SLOTS.release()


def test_one_call_that_is_cancelled_stops_only_itself(fake):
    c = callers.ClaudeCliCaller(timeout=30); a, b = blocked(), blocked(); queue = [a, b]; fake.make = staticmethod(lambda: queue.pop(0) if queue else FakeProc(answer="{}"))

    async def go():
        t1 = asyncio.create_task(c("s", "u1", "haiku", None))
        for _ in range(200):
            if len(fake.calls) >= 1: break
            await asyncio.sleep(0.01)
        t2 = asyncio.create_task(c("s", "u2", "haiku", None))
        for _ in range(200):
            if len(fake.calls) >= 2: break
            await asyncio.sleep(0.01)
        t1.cancel()
        with pytest.raises(asyncio.CancelledError): await t1
        await asyncio.sleep(0.05)
        assert a.killed and not b.killed                                                                  # the other call of the run was not touched
        b.block.set()
        text, _meta = await t2; assert text == "{}" or text
        again, _ = await c("s", "u3", "haiku", None); assert again                                          # and the caller is still open for new calls
    asyncio.run(go())
    assert callers.live_children() == 0


def test_ollama_and_anthropic_callers_send_nothing_after_stop(monkeypatch):
    sent = []

    def handler(req):
        sent.append(req); return httpx.Response(200, json={"message": {"content": "{}"}, "content": [{"type": "text", "text": "{}"}], "stop_reason": "end_turn"})
    monkeypatch.setattr(callers, "_TRANSPORT", httpx.MockTransport(handler)); secrets_mem.set_key("sk-ant-test-0000")
    try:
        for c in (callers.OllamaCaller(), callers.AnthropicCaller()):
            assert asyncio.run(c("s", "u", "m", None))[0] == "{}" and c.calls == 1                       # open: it works
            c.cancel(); n = len(sent)
            with pytest.raises(callers.LlmError) as e: asyncio.run(c("s", "u", "m", None))
            assert e.value.code == "cancelled" and c.calls == 1 and len(sent) == n and c.last_error == "cancelled"
    finally: secrets_mem.clear_key()


@pytest.mark.parametrize("which", ["ollama", "anthropic"])
def test_a_stop_ends_a_request_that_is_on_its_way_and_drops_the_connection(monkeypatch, which):
    monkeypatch.setattr(config, "STOP_LOOK_SECONDS", 0.02); started = threading.Event(); dropped = []; secrets_mem.set_key("sk-ant-test-0000")

    async def handler(req):
        started.set()
        try: await asyncio.sleep(30)
        except asyncio.CancelledError: dropped.append(1); raise
        return httpx.Response(200, json={})
    monkeypatch.setattr(callers, "_TRANSPORT", httpx.MockTransport(handler))
    c = callers.OllamaCaller() if which == "ollama" else callers.AnthropicCaller(); out = {}
    th = threading.Thread(target=lambda: out.setdefault("r", _try(c)), daemon=True); th.start()
    try:
        assert started.wait(5); t0 = time.monotonic(); c.cancel(); th.join(5)
        assert not th.is_alive() and out["r"] == "cancelled" and time.monotonic() - t0 < 2 and dropped == [1] and c.last_error == "cancelled"
    finally: secrets_mem.clear_key()


@pytest.mark.parametrize("which", ["ollama", "anthropic"])
def test_a_request_that_fails_or_answers_is_read_as_before(monkeypatch, which):
    secrets_mem.set_key("sk-ant-test-0000")
    try:
        c = callers.OllamaCaller() if which == "ollama" else callers.AnthropicCaller()
        monkeypatch.setattr(callers, "_TRANSPORT", httpx.MockTransport(lambda req: httpx.Response(200, json={"message": {"content": "{}"}, "content": [{"type": "text", "text": "{}"}], "stop_reason": "end_turn"})))
        assert asyncio.run(c("s", "u", "m", None))[0] == "{}"
        monkeypatch.setattr(callers, "_TRANSPORT", httpx.MockTransport(lambda req: (_ for _ in ()).throw(httpx.ConnectError("down"))))
        with pytest.raises(callers.LlmError) as e: asyncio.run(c("s", "u", "m", None))
        assert e.value.code == which + "_unreachable"
        monkeypatch.setattr(callers, "_TRANSPORT", httpx.MockTransport(lambda req: httpx.Response(401 if which == "anthropic" else 404, json={"error": {"type": "authentication_error"}})))
        with pytest.raises(callers.LlmError) as e: asyncio.run(c("s", "u", "m", None))
        assert e.value.code == ("anthropic_key_rejected" if which == "anthropic" else "ollama_model_missing")
    finally: secrets_mem.clear_key()


def test_no_window_starts_after_a_callback_ended_the_run():
    class Gone(BaseException): pass

    def say(stage, done, total):
        if stage == "Reading with the AI" and done >= 1: raise Gone()                                    # what main._progress does when the job was forgotten
    m = PretendModel(delay=0.05)
    req = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="sensitive", context={"key": "general", "areas": []}, engine={"key": "claude_cli", "model": "haiku", "mode": "in_depth"})
    msgs = [{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows(400), 1)]
    with pytest.raises(Gone): pipeline.run(msgs, req, m, progress=say)
    assert m.calls <= config.ai_parallel("claude_cli"), f"{m.calls} calls started; only the {config.ai_parallel('claude_cli')} that were running may have"


def test_no_check_starts_after_a_callback_ended_the_run():
    class Gone(BaseException): pass

    def tick(done, total): raise Gone()
    prep = pipeline.prepare([{"n": i, "who": w, "text": t, "t": None} for i, (w, t) in enumerate(rows(60), 1)])
    cases = [verify.Case("flag", f"k{i}", "In messages from P1 to P2: Pestering. Asks again.", [], [i, i + 1]) for i in range(1, 31)]
    m = PretendModel(delay=0.05)
    with pytest.raises(Gone): asyncio.run(verify.run_checks(cases, prep, m, "haiku", "screening", 3, tick))
    assert m.calls <= 3


def test_stop_also_stops_a_cloud_engine_from_sending_more(client, monkeypatch):
    seen = []; gate = threading.Event()

    async def handler(req):
        seen.append(1)
        for _ in range(500):
            if gate.is_set(): break
            await asyncio.sleep(0.01)
        return httpx.Response(200, json={"content": [{"type": "text", "text": "{}"}], "stop_reason": "end_turn", "usage": {}})
    monkeypatch.setattr(callers, "_TRANSPORT", httpx.MockTransport(handler)); client.put("/api/anthropic-key", json={"key": "sk-ant-test-0123456789"})
    body = analyse_body(upload(client, 30), sensitivity="sensitive", engine={"key": "anthropic", "consent_cloud": True, "mode": "screening"})
    jid = client.post("/api/analyse", json=body).json()["job_id"]
    assert wait_for(lambda: len(seen) >= 3); time.sleep(0.1); n = len(seen)
    assert client.delete(f"/api/jobs/{jid}").json() == {"ok": True}
    gate.set(); time.sleep(0.9)
    assert len(seen) == n, "a request went to the cloud after Stop"
    assert settled()


def test_a_question_that_could_not_be_routed_does_not_stop_the_run(client, fake):
    procs = [FakeProc(stdout="garbage")]                                                                  # the optional call that places the free question fails
    fake.make = staticmethod(lambda: procs.pop(0) if procs else FakeProc())
    free = {"categories": [], "questions": [], "free_text": "Is there pressure in this chat?"}
    j = wait_job(client, client.post("/api/analyse", json=cli_body(upload(client, 30), "screening", focus=free)).json()["job_id"], timeout=60)
    assert j["state"] == "done" and len(fake.calls) > 1


def test_the_run_of_a_job_that_is_still_there_is_not_cancelled_by_a_finished_stop(client, fake):
    jid = client.post("/api/analyse", json=cli_body(upload(client, 30))).json()["job_id"]
    j = wait_job(client, jid, timeout=60); assert j["state"] == "done" and jid not in main._cancellers
    assert client.delete(f"/api/jobs/{jid}").json() == {"ok": True} and client.get(f"/api/jobs/{jid}").status_code == 404           # a finished job can be removed, nothing happens to the model


def test_a_stop_that_fails_still_forgets_the_job_and_says_ok(client, caplog):
    jid = main.store.new_job("u1"); main._cancellers[jid] = lambda: 1 / 0
    r = client.delete(f"/api/jobs/{jid}")
    assert r.status_code == 200 and r.json() == {"ok": True} and client.get(f"/api/jobs/{jid}").status_code == 404 and jid not in main._cancellers
    assert "stop failed: ZeroDivisionError" in caplog.text


# ---- 2. another site -----------------------------------------------------------------------------------------------------------------------------------------------------------

def _leaves(routes):
    for r in routes:
        sub = getattr(r, "original_router", None) or getattr(r, "router", None)                      # a router that was included (the review and the picture routes)
        if sub is not None and hasattr(sub, "routes"): yield from _leaves(sub.routes)
        else: yield r


def api_routes(client):
    out = []
    for r in _leaves(client.app.routes):
        for method in sorted(getattr(r, "methods", None) or ()):
            if method not in ("GET", "HEAD", "OPTIONS") and r.path.startswith("/api"): out.append((method, re.sub(r"\{[^}]*\}", "x", r.path)))
    return out


def test_every_writing_route_refuses_a_request_that_another_site_caused(client):
    routes = api_routes(client); assert len(routes) >= 14 and ("POST", "/api/upload") in routes and ("POST", "/api/demo") in routes and ("POST", "/api/ocr") in routes and ("DELETE", "/api/jobs/x") in routes
    before = main.store.counts()
    for site in ("cross-site", "same-site", "Cross-Site", "weird"):
        for method, path in routes:
            r = client.request(method, path, headers={"Sec-Fetch-Site": site})
            assert r.status_code == 403 and r.json() == {"code": "forbidden", "message": "That is not allowed from another site."}, (method, path, site, r.status_code)
    assert main.store.counts() == before and not secrets_mem.has_key()                                  # nothing was stored, nothing was set


def test_the_refusal_has_the_same_headers_as_every_answer(client):
    r = client.post("/api/demo", headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403 and r.headers["cache-control"] == "no-store" and r.headers["x-content-type-options"] == "nosniff" and "default-src 'self'" in r.headers["content-security-policy"]
    assert "sample" not in r.text and set(r.json()) == {"code", "message"}


def test_the_page_curl_and_the_tests_still_work(client):
    for headers in ({}, {"Sec-Fetch-Site": "same-origin"}, {"Sec-Fetch-Site": "none"}, {"sec-fetch-site": "same-origin"}):
        r = client.post("/api/demo", headers=headers); assert r.status_code == 200 and r.json()["upload_id"], headers
    up = client.post("/api/demo", headers={"Sec-Fetch-Site": "same-origin"}).json()["upload_id"]
    assert client.post("/api/analyse", json=analyse_body(up), headers={"Sec-Fetch-Site": "same-origin"}).status_code == 200
    assert client.put("/api/anthropic-key", json={"key": "sk-ant-test-0123456789"}, headers={"Sec-Fetch-Site": "same-origin"}).status_code == 200
    assert client.delete(f"/api/uploads/{up}", headers={"Sec-Fetch-Site": "none"}).json() == {"ok": True}


def test_every_copy_of_the_header_counts_and_an_empty_one_is_none(client):
    assert client.post("/api/demo", headers=[("Sec-Fetch-Site", "same-origin"), ("Sec-Fetch-Site", "cross-site")]).status_code == 403
    assert client.post("/api/demo", headers=[("Sec-Fetch-Site", "same-origin"), ("Sec-Fetch-Site", "none")]).status_code == 200
    assert client.post("/api/demo", headers={"Sec-Fetch-Site": ""}).status_code == 200                      # like a request without the header (curl, the tests)


def test_another_site_may_still_ask_but_cannot_read_what_it_asks(client):
    assert client.get("/api/options", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 200
    assert client.head("/api/options", headers={"Sec-Fetch-Site": "cross-site"}).status_code != 403              # reading is never refused here (HEAD is answered like it always was)
    r = client.options("/api/upload", headers={"Sec-Fetch-Site": "cross-site", "Origin": "http://evil.example", "Access-Control-Request-Method": "POST"})
    assert r.status_code == 405 and "access-control-allow-origin" not in r.headers                    # no CORS headers: the browser will not give the answer to the other site
    assert client.get("/api/options", headers={"Sec-Fetch-Site": "cross-site", "Origin": "http://evil.example"}).headers.get("access-control-allow-origin") is None


def test_a_picture_or_a_page_of_another_site_cannot_fill_the_store(client):
    up = client.post("/api/demo").json()["upload_id"]
    for _ in range(config.MAX_STORED_UPLOADS + 5):
        assert client.post("/api/upload", files={"file": ("a.txt", b"Sam: hello there\nAlex: hi\n")}, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
        assert client.post("/api/demo", headers={"Sec-Fetch-Site": "same-site"}).status_code == 403
    assert client.post("/api/estimate", json={"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "engine": {"key": "rules"}}).status_code == 200      # the owner's upload is still there


# ---- 3. what the tick says ------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("key", ["claude_cli", "anthropic"])
def test_the_cloud_tick_says_what_really_leaves(client, key):
    t = engine(client.get("/api/options").json(), key)["consent_text"]
    assert t.startswith("My chat text and any question I type go to Anthropic") and t.endswith("not every kind.")              # the exact words are pinned in tests/test_audit2_words.py
    assert "P1 and P2" in t and "and names written inside a message are replaced where they can be found, not every name." in t and "hidden, not every kind" in t
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", t) if s]
    assert len(sentences) == 3 and all(len(s.split()) <= 26 for s in sentences)                           # three short sentences
    assert ("Claude login" in t) == (key == "claude_cli")


# ---- 4. the page's own files ----------------------------------------------------------------------------------------------------------------------------------------------------

def private(rel):
    parts = rel.lower().split("/")
    return parts[0] == "tests" or parts[-1].endswith(".md") or any(p.startswith(".") for p in parts)


def test_only_the_files_the_page_needs_are_served(client):
    files = sorted(p.relative_to(WEB).as_posix() for p in WEB.rglob("*") if p.is_file())
    assert "index.html" in files and "js/app.js" in files and "tests/check.mjs" in files and "README-front.md" in files
    for rel in files:
        r = client.get("/" + rel)
        if private(rel): assert r.status_code == 404 and r.json() == {"code": "not_found", "message": "Not found."}, rel
        else: assert r.status_code == 200 and len(r.content) == (WEB / rel).stat().st_size, rel


@pytest.mark.parametrize("path", ["/tests/check.mjs", "/tests/", "/tests", "/Tests/check.mjs", "/TESTS/language.mjs", "/README-front.md", "/readme-FRONT.MD", "/README.md", "/js/../tests/check.mjs", "/%74ests/check.mjs", "/.hidden", "/js/.x", "/mock/notes.md"])
def test_the_page_tests_and_the_notes_are_not_served(client, path):
    r = client.get(path); assert r.status_code == 404 and "check" not in r.text.lower() and "export" not in r.text.lower()
    assert client.head(path).status_code == 404


def test_every_file_the_page_loads_is_served(client):
    page = client.get("/").text
    refs = {m for m in re.findall(r'(?:href|src)="([^"#:]+)"', page) if not m.startswith(("http", "//", "#", "./")) or m.startswith("./") and len(m) > 2}
    assert {"css/base.css", "js/app.js", "assets/favicon.png"} <= refs
    for ref in refs:
        if ref in ("./",): continue
        assert client.get("/" + ref.lstrip("./")).status_code == 200, ref
    for rel in ("favicon.ico", "mock/options.json", "mock/result.json", "mock/upload.json", "mock/ocr.json", "js/mock.js", "js/ocr_mock.js", "js/review_mock.js", "assets/felixa-mark.png", "assets/felixa-logo.png"):
        assert client.get("/" + rel).status_code == 200, rel                                              # the page's ?mock=1 mode and its logo are still served


def test_the_page_never_names_a_file_that_is_not_served():
    import posixpath
    named = set()
    pattern = re.compile(r"""['"`]((?:\.{1,2}/)?(?:js|css|assets|mock)/[\w./-]+|\./[\w./-]+\.(?:js|json|css|png|svg))['"`]""")
    for f in [WEB / "index.html", *sorted((WEB / "js").glob("*.js"))]:
        base = f.parent.relative_to(WEB).as_posix()
        for m in pattern.finditer(f.read_text(encoding="utf-8")):
            ref = m.group(1)
            named.add(posixpath.normpath(posixpath.join(base, ref)) if ref.startswith(".") else ref)
    assert len(named) > 20 and "css/base.css" in named and "js/app.js" in named
    assert not [n for n in named if private(n)], [n for n in named if private(n)]


# ---- 5. the stores ----------------------------------------------------------------------------------------------------------------------------------------------------------------

def store_at(start=0.0):
    now = [start]; return Store(clock=lambda: now[0]), now


def test_a_running_job_is_never_dropped_before_the_finished_ones():
    s, now = store_at(); u = s.add_upload("a.txt", "plain", []); running = s.new_job(u); finished = []
    for _ in range(config.MAX_STORED_JOBS + 5):
        now[0] += 1; j = s.new_job("x"); s.finish(j, {"stage": "final"}); finished.append(j)
    assert s.job(running) is not None and s.job(running)["state"] == "running" and s.counts()[1] == config.MAX_STORED_JOBS
    assert s.job(finished[0]) is None and s.job(finished[5]) is None and s.job(finished[-1]) is not None          # the oldest finished ones went, in order


def test_a_failed_job_is_finished_too_and_goes_before_a_running_one():
    s, now = store_at(); running = s.new_job("x"); now[0] += 1; bad = s.new_job("x"); s.fail(bad, "internal", "x")
    for _ in range(config.MAX_STORED_JOBS - 1): now[0] += 1; s.new_job("x")                                   # one over the limit: one must go
    assert s.job(bad) is None and s.job(running) is not None and s.counts()[1] == config.MAX_STORED_JOBS


def test_the_oldest_running_job_goes_only_when_every_job_is_running():
    s, now = store_at(); ids = []
    for _ in range(config.MAX_STORED_JOBS + 1): now[0] += 1; ids.append(s.new_job("x"))
    assert s.counts()[1] == config.MAX_STORED_JOBS and s.job(ids[0]) is None and s.job(ids[1]) is not None and s.job(ids[-1]) is not None


def test_an_upload_that_a_running_job_reads_is_not_dropped():
    s, now = store_at(); u = s.add_upload("a.txt", "plain", [{"n": 1}]); j = s.new_job(u); others = []
    for i in range(config.MAX_STORED_UPLOADS + 5): now[0] += 1; others.append(s.add_upload(f"f{i}.txt", "plain", []))
    assert s.upload(u) is not None and s.counts()[0] == config.MAX_STORED_UPLOADS and s.upload(others[0]) is None and s.upload(others[-1]) is not None
    s.finish(j, {"stage": "final"}); now[0] += 1; s.add_upload("last.txt", "plain", [])                              # the job is over: the upload is only an old upload now
    assert s.upload(u) is None and s.counts()[0] == config.MAX_STORED_UPLOADS


def test_a_finished_job_still_outlives_its_upload():
    s, now = store_at(); u = s.add_upload("a.txt", "plain", []); j = s.new_job(u); s.finish(j, {"stage": "final"})
    for i in range(config.MAX_STORED_UPLOADS): now[0] += 1; s.add_upload(f"f{i}.txt", "plain", [])
    assert s.upload(u) is None and s.job(j)["state"] == "done" and s.job_upload(j) is None                       # as the review feature expects


def test_a_run_that_takes_hours_is_kept_and_its_result_is_readable_after_it():
    s, now = store_at(); u = s.add_upload("a.txt", "plain", [{"n": 1}]); j = s.new_job(u); now[0] += config.EXPIRY_SECONDS + 600
    assert s.job(j) is not None and s.upload(u) is not None                                                    # still running: neither is dropped for its age
    s.finish(j, {"stage": "final"}); assert s.job(j)["state"] == "done" and s.job(j)["result"] == {"stage": "final"}
    now[0] += config.EXPIRY_SECONDS - 5; assert s.job(j) is not None                                           # kept for the usual time after it ended ...
    now[0] += 10; assert s.job(j) is None                                                                      # ... and not longer


def test_a_run_that_failed_after_hours_is_kept_for_the_usual_time_too():
    s, now = store_at(); j = s.new_job("x"); s.set_partial(j, {"stage": "rules"}); now[0] += config.EXPIRY_SECONDS * 2; s.fail(j, "internal", "x")
    assert s.job(j)["state"] == "error" and s.job(j)["partial"] == {"stage": "rules"}
    now[0] += config.EXPIRY_SECONDS + 1; assert s.job(j) is None


def test_a_run_that_is_stuck_for_six_hours_is_dropped_with_its_upload_kept_only_by_age():
    s, now = store_at(); u = s.add_upload("a.txt", "plain", []); j = s.new_job(u)
    now[0] += config.RUNNING_MAX_SECONDS - 5; assert s.job(j) is not None and s.upload(u) is not None
    now[0] += 10; assert s.job(j) is None and s.upload(u) is None


def test_a_forgotten_running_job_frees_its_upload():
    s, now = store_at(); u = s.add_upload("a.txt", "plain", []); j = s.new_job(u); s.forget_job(j)
    for i in range(config.MAX_STORED_UPLOADS): now[0] += 1; s.add_upload(f"f{i}.txt", "plain", [])
    assert s.upload(u) is None and s.counts()[0] == config.MAX_STORED_UPLOADS
