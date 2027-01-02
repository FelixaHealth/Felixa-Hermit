"""Runs inside the child process: Phantom's own code, unchanged, with its model calls sent back to Hermit.

Usage: python -I -B worker.py <path to engine/phantom>
Messages are one JSON object per line. stdin: {"t": "run", ...}, then {"t": "answer" | "error" | "cancel"} after each call.
stdout (a private copy of it): {"t": "progress" | "call" | "result" | "cancelled" | "error"}. Phantom's own prints go to stderr.
Nothing is written outside FELIXA_DATA_DIR (a temporary folder made and removed by host.py).
"""
import datetime as _dt
import json
import os
import re
import sys


# The sealed Phantom copy is never edited: what Hermit asks of its guidance step is added here, as it runs.
FOR_THE_ORGANIZATION = """
Write for the leaders of the organization that ordered this report. Guide them in bringing out the best in their people and keeping them safe, so that productivity, retention and revenue can grow. Treat those as aims, never as measured results, and promise no figure. Say why each step matters for the organization's people, and never call anything a hypothesis.
"working" lists strengths seen in the messages that the organization can build on. Every recommendation is something its leaders can do with their people.
Never mention data fields, missing goals or context, metric names or definitions, sample size, coverage, raters, confidence, validation, software, or how any analysis or system could be improved. Write plain language with no abbreviations."""


def _plain(o):
    if isinstance(o, (_dt.datetime, _dt.date)):
        return o.isoformat()
    if isinstance(o, (set, frozenset)):
        return sorted(o, key=str)
    try:
        return dict(o)                                        # a sqlite3.Row
    except Exception:
        return str(o)


PAGE_OK = re.compile(r"^(results(/[a-z]+)?|track/[a-z_]+|safety|flagged|category/[A-Za-z]+|tone/[A-Za-z]+|incident/\d+|report)$")   # the result pages of an analysis; its set-up, edit and export pages are not part of what Hermit shows
MAX_PAGES, MAX_BYTES = 90, 8_000_000


def render_pages(aid) -> dict:
    """Phantom's own result pages, drawn by Phantom's own app (its templates and styles, unchanged) from the analysis in this worker's database: {path after /analysis/<id>/: html}. The hub is the start; every
    link to another result page is followed. The app is called in-process (no network, no server)."""
    from fastapi.testclient import TestClient
    import app as phantom_app
    client, pages, todo, size = TestClient(phantom_app.app), {}, ["results"], 0
    while todo and len(pages) < MAX_PAGES and size < MAX_BYTES:
        rel = todo.pop(0)
        if rel in pages:
            continue
        r = client.get(f"/analysis/{aid}/{rel}", follow_redirects=False)
        if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
            continue
        pages[rel] = r.text; size += len(r.text)
        for h in re.findall(r'href="/analysis/%s/([^"#?]*)' % aid, r.text):
            if PAGE_OK.match(h) and h not in pages and h not in todo:
                todo.append(h)
    return pages


def main(argv) -> int:
    phantom_dir = os.path.abspath(argv[1])
    sys.path.extend(d for d in os.environ.get("HERMIT_SITE", "").split(os.pathsep) if d and d not in sys.path)       # added at the end: Phantom's own modules (put first below) keep their names
    os.environ.setdefault("FELIXA_ALLOWED_HOSTS", "testserver")          # the host name Phantom's app answers to when it is called in-process
    os.environ.setdefault("FELIXA_NO_UPDATE", "1")                        # Phantom's own updater never runs here
    out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)
    sys.stdout = sys.stderr                                   # whatever Phantom prints can never be mistaken for a message
    inp = open(0, "r", encoding="utf-8", closefd=False)

    def send(obj) -> None:
        out.write(json.dumps(obj, ensure_ascii=False, default=_plain) + "\n")
        out.flush()

    def recv() -> dict:
        line = inp.readline()
        if not line:
            raise SystemExit(3)
        return json.loads(line)

    sys.dont_write_bytecode = True
    os.chdir(phantom_dir)
    sys.path.insert(0, phantom_dir)
    run = recv()
    try:
        import analysis, cloud, flags, measures, pipeline, rules, store                  # noqa: E401  Phantom's own modules, found by their flat names
    except Exception as e:
        send({"t": "error", "type": type(e).__name__, "message": "Phantom could not be loaded."})
        return 2

    opts, counter = run.get("options") or {}, [0]

    def call(instructions, text, **kw):
        counter[0] += 1
        send({"t": "call", "id": counter[0], "instructions": instructions, "text": text, "kw": {k: v for k, v in kw.items() if k in ("model", "schema")}})
        r = recv()
        if r["t"] == "answer":
            return r["text"], r.get("model") or "reader"
        if r["t"] == "cancel":
            raise pipeline.Cancelled
        raise (cloud.ClaudeUnavailable if r.get("unavailable") else RuntimeError)(r.get("message") or "The reader could not answer.")

    def progress(message) -> None:
        send({"t": "progress", "message": str(message)})

    try:
        store.init_db()
        analysis.GUIDANCE_INSTRUCTIONS = analysis.GUIDANCE_INSTRUCTIONS.split(FOR_THE_ORGANIZATION)[0] + FOR_THE_ORGANIZATION
        aid = store.create_analysis()
        fields = {"vibe_sensitivity": opts.get("sensitivity") or "medium"}
        if opts.get("volume") is not None:
            fields["check_volume"] = int(opts["volume"])
        fields["goal_text"] = "Bring out the best in people, keep them safe, and increase productivity, retention and revenue."
        store.update_analysis(aid, **fields)
        store.add_units(aid, run["units"], "PASTE")
        jid = store.create_job(aid, "full")
        status, message = pipeline.run_full(aid, jid, progress, rules.rules_call if opts.get("rules") else call)
        a = store.get_analysis(aid)
        metrics, vibe = analysis.metrics_for(aid), store.latest_vibe(aid)                  # the same pieces report.py puts into a report
        units_n = store.count_units(aid)
        period = store.period_coverage(a)
        scope_n = period["kept"] if period else units_n
        rated_n = metrics[0]["n"] if metrics else 0
        rated_total = (a["rated_units_total"] or scope_n) if metrics else scope_n
        cov = {"sampled": bool(metrics) and rated_n < rated_total, "total": rated_total, "scope": scope_n, "added_since": max(0, scope_n - rated_total) if metrics else 0,
               "left_out": max(0, rated_total - scope_n) if metrics else 0, "vibe_stale": False}
        reply = {"t": "result", "status": status, "message": message, "metrics": metrics, "guidance": analysis.stored_guidance(a), "vibe": vibe,
               "measures": measures.build(aid, a, vibe, cov) if metrics else None, "flags": flags.build(aid, vibe) if metrics else None, "coverage": cov}
        if opts.get("pages") and metrics:
            try:
                reply["pages"] = render_pages(aid)
            except Exception as e:                                                       # the numbers are worth keeping when the pages cannot be drawn
                reply["pages"] = {}; reply["pages_error"] = type(e).__name__
        send(reply)
    except pipeline.Cancelled:
        send({"t": "cancelled"})
    except Exception as e:
        send({"t": "error", "type": type(e).__name__, "message": "Phantom could not finish."})      # the class only: its text could hold a piece of the chat
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
