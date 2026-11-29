#!/usr/bin/env python3
"""Teacher distillation: a strong model (Claude, through the owner's `claude` login) labels many unlabelled or weakly labelled chats
in the marks-task format. The result is SILVER: tagged source "silver:teacher", with an agreement score, never gold, never held-out.

  python3 teacher_labels.py chats.jsonl --out silver.jsonl --cache teacher_cache.jsonl --heldout teach_heldout.jsonl \\
        --samples 5 --min-agree 4 --tolerance 1 --per-minute 30 --workers 4 --consent-cloud

Input rows: {"id", "messages": [{"who","text"}], optional "weak_marks"}. Held-out ids and held-out chat text are excluded.
The text goes to Anthropic through the claude CLI, so the run needs --consent-cloud (the owner has the licence say; privacy still counts).
The run is resumable: every sample is cached by text hash, and finished ids are skipped on the next start.

How a label is kept (self-consistency, n samples, at least k agree):
  T, I, E, B   at least k samples place the mark within `tolerance` messages of one value (or at least k say "no mark"). The value is the median of that group.
  toxic, high_risk   at least k samples give exactly the same set of messages. Any split on high_risk rejects the chat, so a danger seen by some samples is never written as calm.
  de_escalation, I_more, E_more   a message is kept when at least k samples include it.
Unreadable samples count as disagreement. A chat that fails any test is dropped (counted in the stats), not guessed."""
import argparse, json, os, shutil, subprocess, sys, threading, time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

try:
    from ._common import SYSTEM, format_chat, parse_answer, in_order, text_hash, valid_marks, clean_marks, median_low, read_jsonl, refuse_held_out
except ImportError:                                           # run as a script
    from _common import SYSTEM, format_chat, parse_answer, in_order, text_hash, valid_marks, clean_marks, median_low, read_jsonl, refuse_held_out

SOURCE = "silver:teacher"
LEAN_SYSTEM = "You are a careful annotator. Follow the instructions in the message and answer with the JSON object only."


# ---- the teacher client -----------------------------------------------------------------------------------------------
def claude_cli_client(model: str = "", exe: str | None = None, timeout: float = 180.0, runner=subprocess.run):
    """Teacher client that calls `claude -p --output-format json ... --tools ''` like engine/server/ptb_app/callers.py (login, not a key; text on stdin).
    Returns client(system, user, sample_idx) -> answer text. `runner` is injected in tests. Thinking stays off for speed, as in the engine."""
    exe = exe or shutil.which("claude") or "claude"

    def client(system: str, user: str, sample_idx: int) -> str:
        args = [exe, "-p", "--output-format", "json", "--tools", "", "--no-session-persistence", "--permission-mode", "dontAsk",
                "--strict-mcp-config", "--disable-slash-commands", "--system-prompt", LEAN_SYSTEM]
        if model:
            args += ["--model", model]
        env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
        env["MAX_THINKING_TOKENS"] = "0"
        env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] = "1"
        r = runner(args, input=system + "\n\nChat:\n" + user, capture_output=True, text=True, timeout=timeout, env=env)
        if r.returncode != 0:
            raise RuntimeError("claude_cli_error")
        return json.loads(r.stdout).get("result", "")
    return client


class RateLimiter:
    """At most `per_minute` calls a minute across all threads. clock and sleep are injected in tests."""
    def __init__(self, per_minute: float = 30.0, clock=time.monotonic, sleep=time.sleep):
        self.gap = 60.0 / per_minute if per_minute and per_minute > 0 else 0.0
        self.clock, self.sleep, self._next, self._lock = clock, sleep, 0.0, threading.Lock()

    def wait(self) -> None:
        with self._lock:
            now = self.clock()
            start = max(now, self._next)
            self._next = start + self.gap
        if start > now:
            self.sleep(start - now)


class Cache:
    """Append-only JSONL cache: key -> answer text. Safe to stop and restart. Keys hold hashes, never chat text."""
    def __init__(self, path: str | None):
        self.path, self.data, self._lock = path, {}, threading.Lock()
        if path and os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                for line in f:
                    try:
                        r = json.loads(line)
                        self.data[r["k"]] = r["a"]
                    except (ValueError, KeyError):
                        continue                              # a half-written last line is ignored

    def get(self, k: str):
        return self.data.get(k)

    def put(self, k: str, a: str) -> None:
        with self._lock:
            self.data[k] = a
            if self.path:
                with open(self.path, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"k": k, "a": a}, ensure_ascii=False) + "\n")


def cache_key(messages, sample_idx: int, model_tag: str) -> str:
    return text_hash(messages, salt=f"{model_tag}|{sample_idx}|{text_hash([{'who': '', 'text': SYSTEM}])}")


# ---- agreement --------------------------------------------------------------------------------------------------------
def _cluster(values: list, tol: int):
    """Largest group of positions that all lie within `tol` of one anchor value. Returns (group, count)."""
    best: list = []
    for anchor in sorted(set(values)):
        g = [v for v in values if abs(v - anchor) <= tol]
        if len(g) > len(best):
            best = g
    return best, len(best)


def agree(samples: list, n_total: int, k: int, tol: int = 1, n_msgs: int | None = None) -> tuple[dict | None, float, dict]:
    """samples: parsed answers (marks dicts) or None for unreadable. Returns (marks or None, agreement score 0..1, per-part shares).
    n_total is the number of samples asked for (unreadable ones stay in the denominator)."""
    good = [s for s in samples if s is not None and in_order(s)]
    parts: dict = {}
    if len(good) < k:
        return None, 0.0, parts
    out: dict = {}
    for key in ("T", "I", "E", "B"):
        vals = [s.get(key) for s in good]
        present = [v for v in vals if v is not None]
        none_count = len(vals) - len(present)
        grp, cnt = _cluster(present, tol) if present else ([], 0)
        if none_count >= k and none_count >= cnt:
            parts[key] = none_count / n_total
        elif cnt >= k:
            out[key] = median_low(grp)
            parts[key] = cnt / n_total
        else:
            return None, 0.0, {}
    for key in ("tox", "hr"):
        sets = Counter(tuple(s.get(key, [])) for s in good)
        top, cnt = sets.most_common(1)[0]
        if cnt < k:
            return None, 0.0, {}                              # includes any split on high_risk
        out[key] = list(top)
        parts[key] = cnt / n_total
    for key, name in (("de", "de"), ("I_more", "I_more"), ("E_more", "E_more"), ("T_more", "T_more"), ("B_more", "B_more")):
        c = Counter(x for s in good for x in set(s.get(name, [])))
        kept = sorted(x for x, v in c.items() if v >= k)
        if kept or key == "de":
            out[key] = kept
    if n_msgs is not None and not valid_marks(out, n_msgs):
        return None, 0.0, {}
    if not in_order(out):
        return None, 0.0, {}
    out = clean_marks(out)
    # I_more / E_more positions must come after the first I / E
    for k2 in ("I", "E"):
        if k2 + "_more" in out:
            out[k2 + "_more"] = [x for x in out[k2 + "_more"] if out.get(k2) is not None and x > out[k2]] or []
            if not out[k2 + "_more"]:
                del out[k2 + "_more"]
    return out, sum(parts.values()) / len(parts), parts


# ---- labelling --------------------------------------------------------------------------------------------------------
def label_item(item: dict, client, cache: Cache, limiter: RateLimiter, n: int, k: int, tol: int, model_tag: str = "teacher") -> dict:
    """Returns {"status": "kept"|"rejected"|"error", "item": silver item or None}. Never raises on a bad sample."""
    refuse_held_out(item)
    msgs, user = item["messages"], format_chat(item["messages"])
    samples, errors = [], 0
    for i in range(n):
        key = cache_key(msgs, i, model_tag)
        txt = cache.get(key)
        if txt is None:
            limiter.wait()
            try:
                txt = client(SYSTEM, user, i)
            except Exception:
                errors += 1
                samples.append(None)
                continue
            cache.put(key, txt)
        samples.append(parse_answer(txt, len(msgs)))
    if errors == n:
        return {"status": "error", "item": None}
    marks, score, parts = agree(samples, n, k, tol, len(msgs))
    if marks is None:
        return {"status": "rejected", "item": None}
    silver = {"id": item["id"], "messages": msgs, "marks": marks, "source": SOURCE, "agreement": round(score, 4), "agreement_parts": {a: round(b, 4) for a, b in parts.items()},
              "samples": n, "min_agree": k, "tolerance": tol, "held_out": False, "gold": False}
    weak = item.get("weak_marks")
    if weak is not None:
        silver["weak_match"] = all(weak.get(p) == marks.get(p) for p in ("T", "I", "E", "B")) and sorted(weak.get("hr", [])) == marks.get("hr", [])
    return {"status": "kept", "item": silver}


def run(rows: list[dict], client, out_path: str, cache_path: str | None = None, heldout_ids: set | None = None, heldout_hashes: set | None = None,
        n: int = 5, k: int = 4, tol: int = 1, per_minute: float = 30.0, workers: int = 4, model_tag: str = "teacher",
        clock=time.monotonic, sleep=time.sleep) -> dict:
    """Labels `rows`, appending silver items to out_path. Skips finished ids (resume), held-out ids and held-out text. Returns counts."""
    if not 1 <= k <= n:
        raise ValueError("need 1 <= min_agree <= samples")
    heldout_ids, heldout_hashes = set(heldout_ids or ()), set(heldout_hashes or ())
    done = set()
    if os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as f:
            for line in f:
                try:
                    done.add(json.loads(line)["id"])
                except (ValueError, KeyError):
                    continue
    seen_text = set()
    todo, stats = [], Counter()
    for r in rows:
        h = text_hash(r["messages"])
        if r.get("held_out") or r["id"] in heldout_ids or h in heldout_hashes:
            stats["skipped_held_out"] += 1
        elif r["id"] in done:
            stats["skipped_done"] += 1
        elif h in seen_text:
            stats["skipped_duplicate"] += 1
        else:
            seen_text.add(h)
            todo.append(r)
    cache, limiter, lock = Cache(cache_path), RateLimiter(per_minute, clock, sleep), threading.Lock()
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)

    def work(r):
        res = label_item(r, client, cache, limiter, n, k, tol, model_tag)
        with lock:
            stats[res["status"]] += 1
            if res["item"]:
                with open(out_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(res["item"], ensure_ascii=False) + "\n")
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        list(ex.map(work, todo))
    return dict(stats)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("chats_jsonl"); ap.add_argument("--out", required=True); ap.add_argument("--cache", default=None)
    ap.add_argument("--heldout", default=None, help="the held-out file: its ids and chat text are never labelled")
    ap.add_argument("--samples", type=int, default=5); ap.add_argument("--min-agree", type=int, default=4); ap.add_argument("--tolerance", type=int, default=1)
    ap.add_argument("--per-minute", type=float, default=30.0); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--model", default="")
    ap.add_argument("--consent-cloud", action="store_true", help="confirm that the chat text may go to Anthropic through your claude login")
    o = ap.parse_args(argv)
    if not o.consent_cloud:
        raise SystemExit("This sends chat text to Anthropic. Add --consent-cloud to confirm.")
    ho = read_jsonl(o.heldout) if o.heldout else []
    stats = run(read_jsonl(o.chats_jsonl), claude_cli_client(o.model), o.out, o.cache, {r["id"] for r in ho}, {text_hash(r["messages"]) for r in ho},
                o.samples, o.min_agree, o.tolerance, o.per_minute, o.workers, o.model or "claude")
    print(json.dumps(stats))


if __name__ == "__main__":
    main()
