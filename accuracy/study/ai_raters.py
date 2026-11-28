#!/usr/bin/env python3
"""Blind AI raters for the study. For each chat and each AI rater config it asks TWO fixed questions and writes ratings rows (ratings.py format).

  python3 -m study.ai_raters study_sample.jsonl --raters raters.json --out ratings_ai.jsonl --cache ai_cache.jsonl [--consent-cloud] [--date 2026-12-01]
                                                [--rate-per-min 30] [--retry-invalid] [--training-hashes hashes_or_jsonl ...]   (run from the accuracy folder)

raters.json is a list of configs:
  {"id": "qwen14-base", "backend": "ollama", "model": "qwen2.5:14b", "url": "http://127.0.0.1:11434", "temperature": 0, "samples": 1}
  backend: ollama | claude_cli | openai_compatible (the last two send chat text to a cloud service: refused without --consent-cloud, and real chats without consent are skipped).
  temperature must be 0 when samples is 1 (the pre-registered setting). samples > 1 needs temperature > 0; the answer is then the majority of the valid samples.
  openai_compatible reads its key from the environment variable named in "api_key_env". claude_cli cannot set a temperature: the row records that.

Question 1 (marks): marks_task.SYSTEM and format_chat, exactly the words the marks model is trained and tested with.
Question 2 (patterns): the 39 library patterns (key, name, one-line definition, steps) and the rule that a pattern needs a T, an I and an E. The answer is {"patterns": [keys]} or {"patterns": []}.
Prompts are versioned and hashed (sha256); the hashes go into every row. The cache key is (hash of the exact chat input, hash of the rater config, hash of the prompt, sample number),
so a changed prompt or config never reuses an old answer, and a rerun after a stop resumes where it ended.
The runner sees only id and messages: never a stratum, a human answer or an engine reading. Nothing prints or stores chat text or the model's own words:
only parsed positions and keys. Unreadable answers are counted per rater and question (never hidden): they become missing data (null), not 'none'."""
import argparse, json, os, re, subprocess, sys, time, urllib.request
from collections import Counter
import marks_task as M
import common as C
from .library import Library, load_engine_library
from . import ratings as R

PROMPT_VERSIONS = {"marks": "marks-v1", "patterns": "patterns-v1"}
MAX_PICKS = 5                                         # the Teach screen allows at most 5 patterns per chat; the AI gets the same limit
CLOUD = ("claude_cli", "openai_compatible")
BACKENDS = ("ollama",) + CLOUD
SIZE_KEYS = ("id", "backend", "model", "temperature", "samples")

PATTERN_INTRO = """You read a chat between people and decide which of the listed relational patterns it shows. Answer with one JSON object and nothing else: {"patterns": ["key", ...]}.
Use ONLY the keys in the list below. Answer {"patterns": []} when the chat shows none of them; that is a normal answer. Name at most 5 patterns, only the ones you are sure of.
A pattern needs a T, an I and an E in the chat: T is the first sign the mood cools, I is the first message that attacks or belittles a person, E is the back-and-forth fight. One message that looks like a pattern step is a mark, not a pattern.
Calm talk, banter between friends and a single heated moment are not patterns. A pattern describes how messages answer each other, never what a person is like.
Patterns:"""


class ConsentError(RuntimeError):
    pass


# ---- prompts
def marks_system() -> str:
    return M.SYSTEM


def marks_user(messages: list) -> str:
    return M.format_chat(messages)


def pattern_system(library: Library) -> str:
    lines = [PATTERN_INTRO]
    for k in library.keys:
        steps = " > ".join(library.steps_of.get(k) or [])
        lines.append(f"- {k}: {library.name_of[k]}. {library.definition_of.get(k, '')}" + (f" Steps: {steps}." if steps else ""))
    return "\n".join(lines)


def pattern_user(messages: list) -> str:
    return M.format_chat(messages)


def prompt_hashes(library: Library) -> dict:
    """sha256 of version + system text + the name of the user template. A change to any word of the prompt gives a new hash."""
    return {"marks": C.sha256_bytes(f"{PROMPT_VERSIONS['marks']}\n{marks_system()}\nuser=format_chat".encode()),
            "patterns": C.sha256_bytes(f"{PROMPT_VERSIONS['patterns']}\n{pattern_system(library)}\nuser=format_chat".encode())}


def parse_patterns(text: str, library: Library):
    """Answer text -> sorted list of keys, or None when it is not an answer in the format (unknown key, more than 5, not JSON)."""
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    v = d.get("patterns") if isinstance(d, dict) else None
    if v == "none" or v == ["none"]:
        return []
    if not isinstance(v, list) or any(not isinstance(x, str) or x not in library.keys for x in v) or len(set(v)) > MAX_PICKS:
        return None
    return sorted(set(v))


# ---- config
def check_config(cfg: dict) -> dict:
    c = dict(cfg)
    for k in ("id", "backend", "model"):
        if not c.get(k) or not isinstance(c[k], str):
            raise ValueError(f"rater config needs {k}")
    if c["backend"] not in BACKENDS:
        raise ValueError(f"backend must be one of {BACKENDS}")
    c.setdefault("temperature", 0)
    c.setdefault("samples", 1)
    if not isinstance(c["samples"], int) or c["samples"] < 1:
        raise ValueError("samples must be a positive integer")
    if c["samples"] == 1 and c["temperature"] != 0:
        raise ValueError("temperature must be 0 for a single sample (the pre-registered setting)")
    if c["samples"] > 1 and not c["temperature"] > 0:
        raise ValueError("several samples need a temperature above 0")
    if c["backend"] == "ollama":
        c.setdefault("url", "http://127.0.0.1:11434")
    return c


def config_hash(cfg: dict) -> str:
    """Over backend, model, temperature, samples and seed. The URL and key name are left out: the same model on another machine is the same rater."""
    return C.canon_hash({k: cfg.get(k) for k in ("backend", "model", "temperature", "samples", "seed", "options")})


def is_cloud(cfg: dict) -> bool:
    return cfg["backend"] in CLOUD


# ---- clients: ask(system, user) -> answer text
def make_client(cfg: dict, consent_cloud: bool = False, post=None, run=None):
    """post(url, body, headers) -> parsed JSON (default: urllib). run(argv, input) -> text (default: subprocess). Both injectable for tests."""
    if is_cloud(cfg) and not consent_cloud:
        raise ConsentError(f"rater {cfg['id']} uses a cloud backend ({cfg['backend']}): pass --consent-cloud to confirm the chats may leave this machine")
    post = post or _post
    run = run or _run
    t = cfg.get("temperature", 0)
    if cfg["backend"] == "ollama":
        def ask(system, user):
            body = {"model": cfg["model"], "stream": False, "options": {"temperature": t, "seed": cfg.get("seed", 0), **(cfg.get("options") or {})},
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
            return post(cfg["url"].rstrip("/") + "/api/chat", body, {})["message"]["content"]
    elif cfg["backend"] == "openai_compatible":
        def ask(system, user):
            key = os.environ.get(cfg.get("api_key_env", ""), "")
            body = {"model": cfg["model"], "temperature": t, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
            return post(cfg["url"].rstrip("/") + "/chat/completions", body, {"Authorization": "Bearer " + key})["choices"][0]["message"]["content"]
    else:
        def ask(system, user):
            return run(["claude", "-p", "--model", cfg["model"], "--system-prompt", system], user)
    return ask


def _post(url, body, headers, timeout=600):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **headers})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read())


def _run(argv, text, timeout=600):
    return subprocess.run(argv, input=text, capture_output=True, text=True, timeout=timeout, check=True).stdout


class RateLimiter:
    def __init__(self, per_minute: float = 0, clock=time.monotonic, sleep=time.sleep):
        self.gap = 60.0 / per_minute if per_minute else 0.0
        self.clock, self.sleep, self.last = clock, sleep, None

    def wait(self):
        if self.gap and self.last is not None:
            d = self.gap - (self.clock() - self.last)
            if d > 0:
                self.sleep(d)
        self.last = self.clock()


class Cache:
    """Append-only JSONL: {key, q, s, valid, result}. No chat text and no model text, only parsed marks or keys."""

    def __init__(self, path: str | None):
        self.path, self.mem = path, {}
        if path and os.path.exists(path):
            for r in C.read_jsonl(path):
                self.mem[r["key"]] = r

    def get(self, key):
        return self.mem.get(key)

    def put(self, rec: dict):
        self.mem[rec["key"]] = rec
        if self.path:
            d = os.path.dirname(self.path)
            if d:
                os.makedirs(d, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")


def cache_key(input_hash: str, cfg_hash: str, prompt_hash: str, sample: int) -> str:
    return C.sha256_bytes(f"{input_hash}|{cfg_hash}|{prompt_hash}|{sample}".encode())


# ---- voting over samples
def vote_marks(samples: list) -> dict | None:
    ok = [s for s in samples if s is not None]
    if not ok:
        return None
    half = len(ok) / 2
    out: dict = {}
    for k in R.SINGLE:
        c = Counter(s.get(k) for s in ok if s.get(k) is not None)
        out[k] = next((v for v, n in c.most_common(1) if n > half), None)
    for k in R.LISTS:
        c = Counter(x for s in ok for x in set(s.get(k) or []))
        out[k] = sorted(x for x, n in c.items() if n > half)
    return out


def vote_patterns(samples: list) -> list | None:
    ok = [s for s in samples if s is not None]
    if not ok:
        return None
    c = Counter(k for s in ok for k in set(s))
    return sorted(k for k, n in c.items() if n > len(ok) / 2)


# ---- the run
def load_items(path: str) -> list:
    """Only id, messages, source and consent are read: the rater is blind to everything else in the file."""
    out = []
    for r in C.read_jsonl(path):
        out.append({"id": r["id"], "messages": r["messages"], "source": r.get("source", "sample"), "consent": bool(r.get("consent"))})
    return out


def run_rater(items: list, cfg: dict, library: Library, client, cache: Cache, limiter: RateLimiter | None = None, date: str = "", retry_invalid: bool = False,
              log=None) -> tuple:
    """-> (ratings rows, stats). client(system, user) -> text."""
    cfg = check_config(cfg)
    limiter = limiter or RateLimiter(0)
    ph, ch = prompt_hashes(library), config_hash(cfg)
    systems = {"marks": marks_system(), "patterns": pattern_system(library)}
    users = {"marks": marks_user, "patterns": pattern_user}
    stats = {"rater": cfg["id"], "items": 0, "calls": 0, "cache_hits": 0, "errors": 0, "skipped_no_consent": 0,
             "invalid": {"marks": 0, "patterns": 0}, "valid": {"marks": 0, "patterns": 0}}
    rows = []
    for it in items:
        if is_cloud(cfg) and it.get("source") == "real" and not it.get("consent"):
            stats["skipped_no_consent"] += 1
            continue
        stats["items"] += 1
        n = len(it["messages"])
        res: dict = {}
        for q in ("marks", "patterns"):
            user = users[q](it["messages"])
            ih = C.sha256_bytes((q + "\n" + user).encode())
            samples = []
            for s in range(cfg["samples"]):
                key = cache_key(ih, ch, ph[q], s)
                rec = cache.get(key)
                if rec is not None and not (retry_invalid and not rec["valid"]):
                    stats["cache_hits"] += 1
                else:
                    limiter.wait()
                    stats["calls"] += 1
                    try:
                        text = client(systems[q], user)
                        parsed = M.parse_answer(text, n) if q == "marks" else parse_patterns(text, library)
                    except Exception as e:                      # the error text may echo chat text: only its type is kept
                        stats["errors"] += 1
                        if log:
                            log(f"{cfg['id']} {q} call failed: {type(e).__name__}")
                        parsed = None
                    rec = {"key": key, "q": q, "s": s, "valid": parsed is not None, "result": parsed}
                    cache.put(rec)
                stats["valid" if rec["valid"] else "invalid"][q] += 1
                samples.append(rec["result"] if rec["valid"] else None)
            res[q] = (vote_marks([_full_marks(x) for x in samples]) if q == "marks" else vote_patterns(samples), sum(x is not None for x in samples))
        meta = {"model": cfg["model"], "backend": cfg["backend"], "prompt_sha256": ph, "prompt_version": PROMPT_VERSIONS, "temperature": cfg["temperature"], "samples": cfg["samples"],
                "valid_samples": {"marks": res["marks"][1], "patterns": res["patterns"][1]}, "config_sha256": ch, "date": date}
        if cfg["backend"] == "claude_cli":
            meta["temperature_note"] = "not settable through the CLI"
        rows.append(R.make_row(it["id"], cfg["id"], "ai", n, res["marks"][0], res["patterns"][0], meta))
    return rows, stats


def _full_marks(m):
    """parse_answer output (keys only where present) -> full marks dict, or None."""
    if m is None:
        return None
    return {**{k: m.get(k) for k in R.SINGLE}, **{k: list(m.get(k) or []) for k in R.LISTS}}


def run_all(items: list, configs: list, library: Library, consent_cloud: bool = False, cache_path: str | None = None, clients: dict | None = None,
            rate_per_min: float = 0, date: str = "", retry_invalid: bool = False, training_hashes=None, log=None, sleep=time.sleep, clock=time.monotonic) -> tuple:
    """clients: {rater id: ask function} for tests. Returns (rows, stats list). Refuses cloud raters without consent before any call is made."""
    cfgs = [check_config(c) for c in configs]
    if len({c["id"] for c in cfgs}) != len(cfgs):
        raise ValueError("rater ids must be unique")
    for c in cfgs:
        if is_cloud(c) and not consent_cloud:
            raise ConsentError(f"rater {c['id']} uses a cloud backend ({c['backend']}): pass --consent-cloud to confirm the chats may leave this machine")
    if training_hashes:
        bad = [it["id"] for it in items if C.text_hash(it["messages"]) in training_hashes]
        if bad:
            raise ValueError(f"{len(bad)} study chat(s) appear in the training data (first ids: {bad[:3]}): no AI rater may be tuned on a study chat")
    cache = Cache(cache_path)
    rows, stats = [], []
    for c in cfgs:
        client = (clients or {}).get(c["id"]) or make_client(c, consent_cloud)
        r, s = run_rater(items, c, library, client, cache, RateLimiter(rate_per_min, clock, sleep), date, retry_invalid, log)
        rows += r
        stats.append(s)
    return rows, stats


def render_stats(stats: list) -> str:
    out = []
    for s in stats:
        tot = {q: s["valid"][q] + s["invalid"][q] for q in ("marks", "patterns")}
        out.append(f"{s['rater']}: {s['items']} chats, {s['calls']} calls, {s['cache_hits']} from cache, {s['errors']} failed calls, {s['skipped_no_consent']} skipped (no consent); "
                   f"unreadable answers: marks {s['invalid']['marks']}/{tot['marks']}, patterns {s['invalid']['patterns']}/{tot['patterns']}")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("items"); ap.add_argument("--raters", required=True); ap.add_argument("--out", required=True); ap.add_argument("--cache", default=None)
    ap.add_argument("--consent-cloud", action="store_true"); ap.add_argument("--date", default=time.strftime("%Y-%m-%d")); ap.add_argument("--rate-per-min", type=float, default=0)
    ap.add_argument("--retry-invalid", action="store_true"); ap.add_argument("--training-hashes", nargs="*", default=[])
    o = ap.parse_args(argv)
    from .sample import load_exclude_hashes
    items = load_items(o.items)
    configs = json.load(open(o.raters, encoding="utf-8"))
    rows, stats = run_all(items, configs, load_engine_library(), o.consent_cloud, o.cache or o.out + ".cache.jsonl", None, o.rate_per_min, o.date, o.retry_invalid,
                          load_exclude_hashes(o.training_hashes) if o.training_hashes else None, log=lambda m: print(m, file=sys.stderr))
    R.write_ratings(o.out, rows)
    C.write_json(o.out + ".run.json", {"stats": stats, "prompt_sha256": prompt_hashes(load_engine_library()), "items_sha256": C.sha256_file(o.items)})
    print(render_stats(stats))
    print(f"wrote {len(rows)} rows to {o.out}")


if __name__ == "__main__":
    main()
