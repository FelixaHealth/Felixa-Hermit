"""Practice test of the T indicators, one by one, on MADE-UP chats whose expected result is known by construction (engine/evals/tension/indicators/*.json). Nothing real is read.

    python tests/eval_indicators.py --backend fake --out /tmp/ind_rules                                     # the word rules alone, no model (calm answers from every layer)
    python tests/eval_indicators.py --backend claude_cli --model haiku --runs 2 --out /tmp/ind_haiku        # the AI layers too (Haiku via the Claude login; made-up text only), two runs for the noise
    python tests/eval_indicators.py --report /tmp/ind_rules_fake_1.json /tmp/ind_haiku_claude_cli_1.json /tmp/ind_haiku_claude_cli_2.json
    python tests/eval_indicators.py --backend claude_cli --set heldout --out /tmp/ind_heldout              # the untouched set: run only once the code and prompts are final

Each case says its role: positive (the indicator is present: it must fire on the expected message), negative (a look-alike that must NOT fire) or baseline (the sender's own normal: must not fire); `for` lists the indicators it counts for.
What is measured, for every indicator the engine implements (TA-1, TA-3, TA-6, TA-7, TA-8, the code rules TA-9 TA-10 TA-11 TA-12 TA-15 TA-16 TA-20 TA-23 TA-24, and the six tense kinds TS-01 to TS-06):
  hits            positives where the indicator stands on the expected message (for a weak indicator "stands" means the next reply by someone else is not warm, as the T rule uses it)
  misses          positives where it does not
  false alarms    negatives and baselines (designated for the indicator) where it stands anywhere
  T exact / within 1 / present or absent right   the full pipeline: where T lands against the expected T, over the cases that count for the indicator
Rule for the verdict: PASSES = at least 80 percent hits and at most 1 false alarm per 4 negatives (negatives and baselines together); FAILS otherwise; NOT ENOUGH CASES = fewer than 4 positives, 4 negatives or 2 baselines.
Indicators that need the AI (TA-6 reads the escalation layer's refusal, TA-7 after an AI-tagged reaction, TA-8, TS-01 to TS-06) are judged on the AI runs only; the others on every run. With several runs a verdict holds only when it holds in every run; the gap between runs is the noise.
Do not tune a prompt or a threshold to these chats after seeing results more than once, and never to the held-out set (that set is run once, at the end)."""
from __future__ import annotations
import argparse, asyncio, calendar, copy, json, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Mapping, Sequence

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "server")); sys.path.insert(0, str(HERE))

from ptb_app import callers, fem_adapter, hermit_reader, pipeline                       # noqa: E402
from ptb_app.felixa_fem import actions as A, tension as T                              # noqa: E402
import eval_tension as E                                                                # noqa: E402

DIR = REPO / "evals" / "tension" / "indicators"
DEFAULT_START = "2026-03-03 14:00"
SETTINGS: dict = {"escalation": (), "tension_prompt": "v2", "fixes": False}          # the engine options of the fixes (--options, --tension-prompt); the defaults are the old behaviour of the escalation prompt and the new default of the layer (v2 when the layer is ON)
OPTION_NAMES = ("banter_guard", "spam_not_attack", "who_presses", "action_fixes")
TS = ("TS-01", "TS-02", "TS-03", "TS-04", "TS-05", "TS-06")
INDICATORS = A.ALL_OPTIONS + TS
AI_ONLY = ("TA-6", "TA-7", "TA-8") + TS               # these need the AI layers (the escalation layer reads the refusal; the tense tags give TA-8 and the exception of the delay rule)
MIN_POS, MIN_NEG, MIN_BASE, HIT_SHARE, FA_PER = 4, 4, 2, 0.8, 4.0


def load(which: str = "main", only: Sequence[str] | None = None) -> list[dict]:
    out = []
    for p in sorted(DIR.glob("*.json")):
        out += json.loads(p.read_text(encoding="utf-8"))["cases"]
    out = [c for c in out if (c["role"] == "heldout") == (which == "heldout")] if which != "all" else out
    return [c for c in out if not only or c["id"] in only]


def messages_of(case: Mapping) -> list[dict]:
    t = float(calendar.timegm(time.strptime(case.get("start") or DEFAULT_START, "%Y-%m-%d %H:%M"))); out = []
    for i, line in enumerate(case["lines"], 1):
        who, _, text = line.partition(": "); t = t if i == 1 else t + float((case.get("gaps") or {}).get(str(i), 300.0)); out.append({"n": i, "who": who.strip(), "text": text.strip(), "t": t})
    return out


def run_case(case: Mapping, backend: str, model: str) -> dict:
    """One case: the tense signals the AI gave, and for each setting of the indicator options the T and the action indicators. Never raises."""
    t0 = time.monotonic()
    try:
        prepared = pipeline.prepare(messages_of(case)); caller = E.make_caller(backend)
        res = asyncio.run(hermit_reader.read_chat(prepared, model=model, engine="ollama" if backend == "fake" else backend, consent=True, caller=caller, layers=("escalation", "tension"), escalation_options=SETTINGS["escalation"], tension_prompt=SETTINGS["tension_prompt"]))
        info = hermit_reader.fem_reader_info(res, model, who_presses="who_presses" in SETTINGS["escalation"], banter_guard="banter_guard" in SETTINGS["escalation"]); fem_off = fem_adapter.run_safe(prepared, [], None, "standard", info, True)
        if fem_off.get("status") != "read": return {"id": case["id"], "error": "FEM did not read this chat"}
        ok = [n for n, s in res.status.get("tension", {}).items() if s == "ok"]; texts = {m["n"]: m["text"] for m in prepared and fem_adapter.fem_messages(prepared)}
        sig = T.usable_signals(res.tension, texts, fem_adapter.is_banter)
        t_of = lambda f: next((m["n"] for m in f["marks"] if m["mark"] == "T"), None)
        variants: dict = {}; wanted = {None: None, "all": list(A.ALL_OPTIONS)}
        for x in A.NEW_OPTIONS:
            if x in case.get("for", []) or any(e[0] == x for e in case.get("expected_codes", [])): wanted[f"plus:{x}"] = [*A.DEFAULT_OPTIONS, x]
        for name, opts in wanted.items():
            f = copy.deepcopy(fem_off); fem_adapter.apply_tension(f, prepared, res.tension, ok, indicators=opts, fixes=SETTINGS["fixes"])
            variants[name or "default"] = {"t": t_of(f), "actions": [{"n": a["n"], "code": a["code"], "stands": bool(a["stands"])} for a in f["tension"]["actions"]], "pressure": f["tension"].get("pressure_after_refusal", [])}
        return {"id": case["id"], "off": t_of(fem_off), "signals": sig, "variants": variants, "not_read": sum(1 for s in res.status.get("tension", {}).values() if s != "ok"), "seconds": round(time.monotonic() - t0, 1)}
    except Exception as e:                                                                                  # noqa: BLE001
        return {"id": case["id"], "error": type(e).__name__ + ": " + str(e)[:100]}


def run_all(cases: Sequence[Mapping], backend: str, model: str, workers: int) -> dict:
    with ThreadPoolExecutor(max_workers=workers) as ex: rows = list(ex.map(lambda c: run_case(c, backend, model), cases))
    return {r["id"]: r for r in rows}


# ---- scoring ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def stands(run: Mapping, code: str) -> set[int]:
    """messages where this indicator stands (the variant with every indicator on)"""
    if code in TS: return {s["n"] for s in run["signals"] if s["code"] == code}
    return {a["n"] for a in run["variants"]["all"]["actions"] if a["code"] == code and a["stands"]}


def fires(run: Mapping, code: str) -> set[int]:
    if code in TS: return stands(run, code)
    return {a["n"] for a in run["variants"]["all"]["actions"] if a["code"] == code}


def expected_for(case: Mapping, code: str) -> list[int]:
    if code in TS: return sorted(n for n, k in case.get("expected_tense", []) if k == code)
    return sorted(n for c, n in case.get("expected_codes", []) if c == code)


def t_variant(run: Mapping, code: str) -> int | None:
    v = run["variants"]; return v.get(f"plus:{code}", v["default"])["t"]


def t_scores(rows: Sequence[tuple[Mapping, Mapping]], pick) -> dict:
    ex = wi = pa = 0
    for c, r in rows:
        e, p = c.get("expected_t"), pick(r); ex += p == e; pa += (p is None) == (e is None); wi += (p is None and e is None) or (p is not None and e is not None and abs(p - e) <= 1)
    return {"cases": len(rows), "t_exact": ex, "t_within_1": wi, "present_or_absent_right": pa}


def score_run(cases: Sequence[Mapping], runs: Mapping[str, Mapping]) -> dict:
    """per indicator and overall, for ONE run"""
    ok = [(c, runs[c["id"]]) for c in cases if c["id"] in runs and not runs[c["id"]].get("error")]; per: dict = {}
    for code in INDICATORS:
        mine = [(c, r) for c, r in ok if code in c.get("for", [])]
        pos = [(c, r) for c, r in mine if c["role"] == "positive"]; neg = [(c, r) for c, r in mine if c["role"] == "negative"]; base = [(c, r) for c, r in mine if c["role"] == "baseline"]
        hits = [c["id"] for c, r in pos if (expected_for(c, code) or [None])[0] in stands(r, code)]; fa = [c["id"] for c, r in neg + base if stands(r, code)]
        per[code] = {"positives": len(pos), "negatives": len(neg), "baselines": len(base), "hits": len(hits), "hits_if_fires": sum(1 for c, r in pos if (expected_for(c, code) or [None])[0] in fires(r, code)), "misses": len(pos) - len(hits), "false_alarms": len(fa), "false_alarms_negatives": sum(1 for c, r in neg if stands(r, code)), "false_alarms_baselines": sum(1 for c, r in base if stands(r, code)),
                     "fires_only": sum(1 for c, r in neg + base if fires(r, code) and not stands(r, code)), "hit_ids": hits, "miss_ids": [c["id"] for c, r in pos if c["id"] not in hits], "fa_ids": fa,
                     "extra_fires_on_positives": sum(1 for c, r in pos if stands(r, code) - set(expected_for(c, code))), "T": t_scores(mine, lambda r, code=code: t_variant(r, code))}
    overall = {"off": t_scores(ok, lambda r: r["off"]), "default": t_scores(ok, lambda r: r["variants"]["default"]["t"]), "all": t_scores(ok, lambda r: r["variants"]["all"]["t"])}
    split = {}
    for tag, rows in (("all", ok), ("unpadded", [(c, r) for c, r in ok if not c.get("padded")])):
        quiet = [(c, r) for c, r in rows if c.get("expected_t") is None]; wanted = [(c, r) for c, r in rows if c.get("expected_t") is not None]
        split[tag] = _split(quiet, wanted)
    return {"per": per, "overall": overall, "split": split, "cases": len(ok), "errors": [r["id"] for r in runs.values() if r.get("error")]}


def _split(quiet: Sequence, wanted: Sequence) -> dict:
    return {k: {"false_t_on_cases_with_no_expected_t": sum(1 for c, r in quiet if pick(r) is not None), "cases_with_no_expected_t": len(quiet), "exact_on_cases_with_expected_t": sum(1 for c, r in wanted if pick(r) == c["expected_t"]), "cases_with_expected_t": len(wanted),
                 "false_t_ids": [c["id"] for c, r in quiet if pick(r) is not None]} for k, pick in (("off", lambda r: r["off"]), ("default", lambda r: r["variants"]["default"]["t"]), ("all", lambda r: r["variants"]["all"]["t"]))}
    return {"per": per, "overall": overall, "split": split, "cases": len(ok), "errors": [r["id"] for r in runs.values() if r.get("error")]}


def verdict(p: Mapping) -> str:
    if p["positives"] < MIN_POS or p["negatives"] < MIN_NEG or p["baselines"] < MIN_BASE: return "NOT ENOUGH CASES"
    return "PASSES" if p["hits"] >= HIT_SHARE * p["positives"] and p["false_alarms"] <= (p["negatives"] + p["baselines"]) / FA_PER else "FAILS"


def report_heldout(runs: Sequence[Mapping], cases: Sequence[Mapping]) -> str:
    """The untouched set: per case, the expected T and codes against each run (no verdicts: the set is small and written once)."""
    out = [f"{len(cases)} held-out cases; runs: " + ", ".join(f"{r['backend']}#{i + 1}" for i, r in enumerate(runs)), f"\n{'case':6} {'role':9} exp T | " + " | ".join(f"{r['backend'][:6]}#{i + 1} T(def/all) codes hit, extras" for i, r in enumerate(runs))]
    tot = [{"exact": 0, "within": 0, "presence": 0, "hits": 0, "wanted": 0, "extras": 0} for _ in runs]
    for c in cases:
        cells = []
        for i, r in enumerate(runs):
            x = r["runs"].get(c["id"])
            if not x or x.get("error"): cells.append("error"); continue
            d, al = x["variants"]["default"]["t"], x["variants"]["all"]["t"]; want = [tuple(e) for e in c["expected_codes"] if e[0] != "TA-8"] + [(k, n) for n, k in c["expected_tense"]]
            got = {(a["code"], a["n"]) for a in x["variants"]["all"]["actions"] if a["stands"] and a["code"] != "TA-8"} | {(s["code"], s["n"]) for s in x["signals"]}
            hit = [w for w in want if w in got]; extra = sorted(g for g in got if g not in set(want) and g[0] not in TS)
            tot[i]["exact"] += al == c["expected_t"]; tot[i]["within"] += (al is None and c["expected_t"] is None) or (al is not None and c["expected_t"] is not None and abs(al - c["expected_t"]) <= 1); tot[i]["presence"] += (al is None) == (c["expected_t"] is None)
            tot[i]["hits"] += len(hit); tot[i]["wanted"] += len(want); tot[i]["extras"] += len(extra); cells.append(f"{d or '-'}/{al or '-'} {len(hit)}/{len(want)} extras {','.join(f'{k[-2:]}@{n}' for k, n in extra) or '-'}")
        out.append(f"{c['id']:6} {c['style'][:9]:9} {str(c['expected_t'] or '-'):>5} | " + " | ".join(cells))
    for i, (r, t) in enumerate(zip(runs, tot)): out.append(f"\n{r['backend']}#{i + 1}: T exact {t['exact']}, within 1 {t['within']}, present or absent right {t['presence']} of {len(cases)} (layer ON, every indicator); expected indicators and tense kinds found {t['hits']} of {t['wanted']}; indicators that stood and were not expected {t['extras']}")
    return "\n".join(out)


def report(files: Sequence[str], cases: Sequence[Mapping]) -> str:
    runs = [json.loads(Path(f).read_text(encoding="utf-8")) for f in files]
    if runs and runs[0].get("set") == "heldout": return report_heldout(runs, cases)
    scored = [(r["backend"], score_run(cases, r["runs"])) for r in runs]; out: list[str] = []
    seq: dict = {}; labels = []
    for b, _ in scored: seq[b] = seq.get(b, 0) + 1; labels.append(f"{b}#{seq[b]}")
    out.append(f"{len(cases)} cases; runs: " + ", ".join(labels) + (f"; not read (errors): {[s['errors'] for _, s in scored if s['errors']]}" if any(s["errors"] for _, s in scored) else ""))
    out.append(f"\n{'indicator':8} {'pos':>3} {'neg':>3} {'base':>4} | {'hits per run':<14} {'(if fires)':<10} {'misses':<10} {'false alarms':<13} {'T exact / within1 / present (cases)':<38} {'noise':<22} verdict")
    verdicts: dict = {}
    for code in INDICATORS:
        use = [s for b, s in scored if (code not in AI_ONLY or b != "fake")] or [s for _, s in scored]; ps = [s["per"][code] for s in use]
        v = [verdict(p) for p in ps]; fin = "NOT ENOUGH CASES" if "NOT ENOUGH CASES" in v else ("PASSES" if all(x == "PASSES" for x in v) else "FAILS"); verdicts[code] = fin
        hf = [p["hits_if_fires"] for p in ps]; hs = [p["hits"] for p in ps]; ms = [p["misses"] for p in ps]; fa = [p["false_alarms"] for p in ps]; ts = [p["T"] for p in ps]; p0 = ps[0]
        rep = [s["per"][code] for b, s in scored if b == scored[-1][0]]                                   # the noise: the gap between repeated runs of the same backend
        noise = f"hits {max(p['hits'] for p in rep) - min(p['hits'] for p in rep)}, FA {max(p['false_alarms'] for p in rep) - min(p['false_alarms'] for p in rep)}, T {max(p['T']['t_exact'] for p in rep) - min(p['T']['t_exact'] for p in rep)}" if len(rep) > 1 else "one run"
        tt = " ".join(f"{t['t_exact']}/{t['t_within_1']}/{t['present_or_absent_right']}" for t in ts[:2]) + f" ({ts[0]['cases']})"
        out.append(f"{code:8} {p0['positives']:>3} {p0['negatives']:>3} {p0['baselines']:>4} | {'/'.join(map(str, hs)):<14} {'/'.join(map(str, hf)):<10} {'/'.join(map(str, ms)):<10} {'/'.join(map(str, fa)):<13} {tt:<38} {noise:<22} {fin}")
    out.append("\nOverall (all main cases): T exact / within 1 / present or absent right")
    for b, s in scored: out.append(f"  {b:11} OFF {fmt(s['overall']['off'])}   layer ON, default indicators {fmt(s['overall']['default'])}   layer ON, every indicator {fmt(s['overall']['all'])}")
    out.append("\nT where none was expected (false T) and T exact where one was expected:")
    for b, s in scored:
        for tag in ("all", "unpadded"): out.append(f"  {b:11} {tag:9} " + "   ".join(f"{k}: false T {v['false_t_on_cases_with_no_expected_t']}/{v['cases_with_no_expected_t']}, exact {v['exact_on_cases_with_expected_t']}/{v['cases_with_expected_t']}" for k, v in s["split"][tag].items()))
    out.append("\nMisses and false alarms by case (first run that has the indicator):")
    for code in INDICATORS:
        use = [s for b, s in scored if (code not in AI_ONLY or b != "fake")] or [s for _, s in scored]; p = use[0]["per"][code]
        if p["miss_ids"] or p["fa_ids"]: out.append(f"  {code}: missed {','.join(p['miss_ids']) or '-'}; false alarm {','.join(p['fa_ids']) or '-'}")
    out.append("\nVerdicts: " + ", ".join(f"{k} {v}" for k, v in verdicts.items()))
    return "\n".join(out)


def fmt(t: Mapping) -> str: return f"{t['t_exact']}/{t['t_within_1']}/{t['present_or_absent_right']} of {t['cases']}"


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--backend", choices=("claude_cli", "ollama", "fake"), default="fake"); ap.add_argument("--model", default=None); ap.add_argument("--runs", type=int, default=1); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--set", choices=("main", "heldout", "all"), default="main"); ap.add_argument("--only", default=""); ap.add_argument("--out", default="", help="prefix of the result files: <prefix>_<backend>_<run>.json (numbers only, no chat text)")
    ap.add_argument("--report", nargs="*", default=None, help="score result files written earlier")
    ap.add_argument("--options", default="", help="comma list of the fix options to switch ON: " + ", ".join(OPTION_NAMES) + " (default: none, the old behaviour)"); ap.add_argument("--tension-prompt", choices=("v1", "v2"), default="v2", help="the tension layer's instructions (v2 is the default when the layer is ON)")
    a = ap.parse_args(argv); on = [x for x in a.options.split(",") if x]
    if any(x not in OPTION_NAMES for x in on): print("unknown option in --options"); return 2
    SETTINGS.update({"escalation": tuple(x for x in on if x != "action_fixes"), "tension_prompt": a.tension_prompt, "fixes": "action_fixes" in on}); cases = load(a.set, [x for x in a.only.split(",") if x] or None)
    if a.report is not None: print(report(a.report, cases)); return 0
    model = a.model or ("haiku" if a.backend == "claude_cli" else ("qwen2.5:14b" if a.backend == "ollama" else "fake"))
    if a.backend == "claude_cli" and not callers.claude_cli_available(): print("The `claude` command is not available."); return 2
    files = []
    for k in range(1, a.runs + 1):
        runs = run_all(cases, a.backend, model, a.workers); path = f"{a.out or '/tmp/ind'}_{a.backend}_{k}.json"
        Path(path).write_text(json.dumps({"backend": a.backend, "model": model, "set": a.set, "options": on, "tension_prompt": a.tension_prompt, "runs": runs}, indent=1, default=list), encoding="utf-8"); files.append(path); print("wrote", path, f"({sum(1 for r in runs.values() if r.get('error'))} errors)", flush=True)
    print(report(files, cases)); return 0


if __name__ == "__main__":
    raise SystemExit(main())
