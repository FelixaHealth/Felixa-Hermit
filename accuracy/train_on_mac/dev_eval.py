#!/usr/bin/env python3
"""Score readers on the SILVER development set (data/dev_silver.jsonl), side by side. Development signal only: the gold here is Claude's own agreed label, not a human's.

  python3 dev_eval.py --model qwen2.5:7b --model hermit-marks-v1 --claude --rules --out reports/dev
      --model NAME   an Ollama model (repeat for several)           [--ollama-url http://127.0.0.1:11434]
      --claude       Haiku through the claude CLI, one sample per chat (it is the labeller's own family: expect it to look good, read it as a ceiling-ish line)
      --rules        the engine's word rules, through a running engine (accuracy/run_engine.py)   [--engine-url http://127.0.0.1:8795]
      [--dev FILE] [--manifest FILE] [--no-verify] [--n-boot 1000] [--seed 7] [--claude-model haiku] [--cache FILE]

Writes report.md and report.json, both headed 'SILVER: development signal only'. The DEV file must still match the sha256 in dev_manifest.json (it is frozen).
Metrics (bootstrap 95% intervals over chats, eval_report.py): T, I, E exact and within 1; Toxic and High Risk precision and recall; false alarms per 100 calm messages;
invalid JSON rate; mean seconds per chat. The rules reader answers T, I, E, B from FEM stages and Toxic and High Risk from the engine's matches; it never answers de-escalation.
Model clients are injectable (run(...)): a function (messages, temperature) -> answer text. Nothing prints chat text."""
import argparse, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import common as C, scoring as S, eval_report as ER, dev_set as D
from marks_task import SYSTEM, format_chat

NOTICE = D.NOTICE
MAIN = [("T_exact", "T exact"), ("T_within1", "T within 1"), ("I_exact", "I exact"), ("I_within1", "I within 1"), ("E_exact", "E exact"), ("E_within1", "E within 1"),
        ("tox_precision", "Toxic precision"), ("tox_recall", "Toxic recall"), ("hr_precision", "High Risk precision"), ("hr_recall", "High Risk recall"),
        ("false_alarms_per_100_calm", "False alarms /100 calm msgs"), ("invalid_json_rate", "Invalid JSON rate")]
STRATUM_SHOW = ["T_exact", "I_exact", "E_exact", "tox_recall", "hr_recall", "false_alarms_per_100_calm"]
DEV_STRATA = ["calm", "tie", "toxic", "high_risk", "group3+"]
DEV_STRATA_NAME = {"calm": "calm", "tie": "T/I/E chats", "toxic": "toxic chats", "high_risk": "High Risk chats", "group3+": "group chats (3+ speakers)"}


# ---- readers ---------------------------------------------------------------------------------------------------------
class Timed:
    """Wraps a client (messages, temperature) -> text and keeps the seconds of each call."""
    def __init__(self, client, clock=time.monotonic):
        self.client, self.clock, self.seconds = client, clock, []

    def __call__(self, messages, temperature):
        t = self.clock()
        try:
            return self.client(messages, temperature)
        finally:
            own = getattr(self.client, "last_seconds", None)          # a cached answer reports the seconds the real call took
            self.seconds.append(own if own is not None else self.clock() - t)


def claude_client(model: str = D.MODEL, cache_path: str | None = None, cli=None):
    """Claude through the claude CLI, one answer per chat, cached by chat text hash (cache holds the answer and the seconds it took).
    The cache key is separate from the labelling samples, so this is a fresh draw, not a replay of the labels."""
    from boost import teacher_labels as TL
    cli = cli or TL.claude_cli_client(model)
    if cache_path:
        os.makedirs(os.path.dirname(os.path.abspath(cache_path)), exist_ok=True)
    cache = TL.Cache(cache_path)

    def ask(messages, temperature):
        key = "dev_eval|" + model + "|" + C.text_hash(messages)
        hit = cache.get(key)
        if hit is not None:
            d = json.loads(hit)
            ask.last_seconds = d["s"]
            return d["a"]
        t = time.monotonic()
        a = cli(SYSTEM, format_chat(messages), 0)
        ask.last_seconds = time.monotonic() - t
        cache.put(key, json.dumps({"a": a, "s": ask.last_seconds}))
        return a
    ask.last_seconds = None
    return ask


def rules_engine(url: str = "http://127.0.0.1:8795"):
    """(messages) -> engine reading {fem, tox, hr} through accuracy/run_engine.py, or None when the engine failed."""
    import run_engine as RE

    def read(messages):
        ex = {"messages": [{"n": i, "who": m["who"], "text": m["text"]} for i, m in enumerate(messages)]}
        return RE.one(url, ex, "rules", None)
    return read


def rules_results(items: dict, engine) -> tuple:
    """Rules reader -> ({id: {"greedy": marks|None, "samples": []}}, seconds per chat list). A failed engine call is an unreadable answer."""
    res, secs = {}, []
    for k in sorted(items):
        t = time.monotonic()
        try:
            p = engine(items[k]["messages"])
        except Exception:
            p = None
        secs.append(time.monotonic() - t)
        res[k] = {"greedy": C.marks_from_stages(p.get("fem") or [], p.get("tox") or [], p.get("hr") or []) if p else None, "samples": []}
    return res, secs


# ---- scoring ---------------------------------------------------------------------------------------------------------
def _gold_stratum_members(it: dict) -> list:
    g, s = it["gold"], D.stratum_of(it["gold"], it["messages"])
    out = []
    if s["kind"] == "calm":
        out.append("calm")
    if any(g.get(k) is not None for k in C.TIE):
        out.append("tie")
    if g.get("tox"):
        out.append("toxic")
    if g.get("hr"):
        out.append("high_risk")
    if s["group"]:
        out.append("group3+")
    return out


def dev_strata(items: dict, per_chat: dict, n_boot: int, seed: int) -> dict:
    """Per-stratum metrics from one reader's per-chat counts. A stratum under 30 chats is flagged (all of them are, here: this is a sketch)."""
    groups: dict = {n: [] for n in DEV_STRATA}
    for k, st in per_chat.items():
        for n in _gold_stratum_members(items[k]):
            groups[n].append(st)
    out = {}
    for n, st in groups.items():
        if st:
            m = ER._with_ci(st, max(100, n_boot // 5), seed, STRATUM_SHOW)
            m["low_n"] = len(st) < ER.LOW_N
            out[n] = m
    return out


def score_reader(items: dict, results: dict, seconds: list, n_boot: int, seed: int) -> dict:
    col = ER.score_column(items, {k: r["greedy"] for k, r in results.items()}, n_boot, seed)
    col["dev_strata"] = dev_strata(items, col["per_chat"], n_boot, seed)
    col["mean_seconds_per_chat"] = (sum(seconds) / len(seconds)) if seconds else None
    return col


def run(dev_rows: list, readers: list, out_dir: str, n_boot: int = 1000, seed: int = 7, dev_sha: str = "", date: str = "") -> dict:
    """readers: [(name, kind, fn)]: kind 'client' with fn = client(messages, temperature) -> text (wrapped in Timed here), or kind 'rules' with fn = engine(messages) -> reading."""
    items = C.items_from_rows(dev_rows)
    if not items:
        raise SystemExit("No chats in the DEV file.")
    cols, kinds = {}, {}
    for name, kind, fn in readers:
        if kind == "rules":
            res, secs = rules_results(items, fn)
        else:
            t = Timed(fn)
            res, secs = ER.run_model(items, t, 0), t.seconds
        cols[name] = score_reader(items, res, secs, n_boot, seed)
        kinds[name] = kind
    rep = {"label": NOTICE, "meta": {"dev_sha256": dev_sha, "n_chats": len(items), "n_boot": n_boot, "seed": seed, "date": date, "label_source": D.SOURCE,
                                      "prompt_sha256": C.sha256_bytes(SYSTEM.encode()), "readers": kinds},
           "readers": cols}
    C.write_json(os.path.join(out_dir, "report.json"), rep)
    with open(os.path.join(out_dir, "report.md"), "w", encoding="utf-8") as f:
        f.write(render_md(rep))
    return rep


# ---- output ----------------------------------------------------------------------------------------------------------
def _v(m, k, ci=True):
    x = (m or {}).get(k)
    if not x or x["value"] is None:
        return "n/a"
    s = f"{x['value']:.1f}" if k.startswith("false_alarms") else f"{x['value']:.2f}"
    if ci and x.get("lo") is not None:
        s += f" ({x['lo']:.2f}-{x['hi']:.2f})" if not k.startswith("false_alarms") else f" ({x['lo']:.1f}-{x['hi']:.1f})"
    return s


def render_md(rep: dict) -> str:
    cols, meta = rep["readers"], rep["meta"]
    names = list(cols)
    L = [f"# {NOTICE}", "",
         f"Gold is Claude's agreed label ({meta['label_source']}), not a human's. It is a progress meter and says nothing about agreement with people. DEV file sha256 `{meta['dev_sha256'][:16]}`, {meta['n_chats']} chats, "
         f"{meta['n_boot']} bootstrap draws over chats (95% intervals in brackets), seed {meta['seed']}. With about 40 chats every interval is wide: only large gaps mean anything.", ""]
    if any(k == "client" and n.lower().startswith("claude") for n, k in meta["readers"].items()):
        L += ["The `claude` column is the labeller's own family answering once: read it as a ceiling-ish line, not as a rival.", ""]
    L += ["| Metric | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    for k, label in MAIN:
        L.append(f"| {label} | " + " | ".join(_v(cols[c]["metrics"], k) for c in names) + " |")
    L.append("| Mean seconds per chat | " + " | ".join("n/a" if cols[c]["mean_seconds_per_chat"] is None else f"{cols[c]['mean_seconds_per_chat']:.2f}" for c in names) + " |")
    L.append("| Chats scored | " + " | ".join(str(cols[c]["n_chats"]) for c in names) + " |")
    L += ["", "## By stratum (point values; every stratum is under 30 chats)", "", "| Reader | Stratum | chats | " + " | ".join(STRATUM_SHOW) + " |", "|---|---|---|" + "---|" * len(STRATUM_SHOW)]
    for c in names:
        for s, m in cols[c]["dev_strata"].items():
            L.append(f"| {c} | {DEV_STRATA_NAME[s]} | {int(m['n_chats']['value'])} | " + " | ".join(_v(m, k, False) for k in STRATUM_SHOW) + " |")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", action="append", default=[]); ap.add_argument("--claude", action="store_true"); ap.add_argument("--rules", action="store_true")
    ap.add_argument("--dev", default=os.path.join(D.DATA, "dev_silver.jsonl")); ap.add_argument("--manifest", default=os.path.join(D.DATA, "dev_manifest.json"))
    ap.add_argument("--no-verify", action="store_true"); ap.add_argument("--out", default="dev_report")
    ap.add_argument("--ollama-url", default="http://127.0.0.1:11434"); ap.add_argument("--engine-url", default="http://127.0.0.1:8795")
    ap.add_argument("--claude-model", default=D.MODEL); ap.add_argument("--cache", default=None, help="cache of the claude reader (default: in --out)")
    ap.add_argument("--n-boot", type=int, default=1000); ap.add_argument("--seed", type=int, default=7)
    o = ap.parse_args(argv)
    if not (o.model or o.claude or o.rules):
        ap.error("pick at least one reader: --model NAME, --claude or --rules")
    sha = C.sha256_file(o.dev)
    if not o.no_verify:
        if not os.path.exists(o.manifest) or json.load(open(o.manifest))["dev_sha256"] != sha:
            raise SystemExit("The DEV file does not match dev_manifest.json (it is frozen). Restore it, or pass --no-verify for a scratch file.")
    readers = [(m, "client", ER.ollama_client(o.ollama_url, m)) for m in o.model]
    if o.claude:
        readers.append(("claude-" + o.claude_model, "client", claude_client(o.claude_model, o.cache or os.path.join(o.out, "claude_reader_cache.jsonl"))))
    if o.rules:
        readers.append(("rules", "rules", rules_engine(o.engine_url)))
    rep = run(C.read_jsonl(o.dev), readers, o.out, o.n_boot, o.seed, sha, time.strftime("%Y-%m-%d"))
    print(render_md(rep))


if __name__ == "__main__":
    main()
