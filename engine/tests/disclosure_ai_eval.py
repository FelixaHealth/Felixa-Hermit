"""Measures the AI reading of "tells of a difficulty" (disclosure_ai) and its pairing with the Empathy marks on labelled made-up chats: the SAME code the app would run (the windows of tracks_ai, disclosure_ai.system_prompt,
ask_window, validate and moments; the Tracks reading of Empathy alone for the Empathy marks), with the real engine you name.

  python tests/disclosure_ai_eval.py tests/disclosure_ai_sets/dev2.json tests/disclosure_ai_sets/dev3.json --engine claude_cli --model sonnet --out /tmp/dev.json
  python tests/disclosure_ai_eval.py tests/disclosure_ai_sets/dev2.json --from-out /tmp/dev.json --within 5          (no call to a model: the saved answers with other settings)
  python tests/disclosure_ai_eval.py tests/disclosure_ai_sets/final2.json tests/disclosure_ai_sets/final3.json --engine claude_cli --model sonnet --gate   (the stop rule of the plan: HANDOFF.md)

A set is the file `tools/compile_gold.py` writes: {"set": "...", "chats": [{"id", "author", "messages": [{"n", "who", "text", "gold_tells", "how", "votes", "answered_gold", "replies_gold", "tracks_gold", ...}]}]}.
It prints, for the AI, precision, recall, F1 and the false alarms per 100 messages that tell of nothing (so a number does not depend on how common the tellings are in the set), with recall for tellings said plainly and
tellings only hinted, and the 95 percent interval of precision and recall found by resampling whole chats (messages of one chat are not independent). Then the pairing: the moments the reading finds, what came back, and how
that agrees with the labelers' own lists of caring replies, and with the rule "a message with the gold Empathy mark by someone else within four messages".
It SENDS the text of the sets to the engine you name (the app's own masking and set-aside rules apply), and -v prints the text of messages. So: MADE-UP CHATS ONLY. Never a real chat. Labels made by agents are not labels made by
people; the authors, the labelers and the reader are one family of model; and tellings written into a chat to be found are plainer than most real ones. No number here is a promise."""
from __future__ import annotations
import argparse, asyncio, hashlib, json, random, statistics, sys, time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server")); sys.path.insert(0, str(Path(__file__).resolve().parent))
from ptb_app import callers, config, disclosure_ai as D, tracks_ai as A  # noqa: E402
from track_ai_eval import prepare, read_chat as read_empathy  # noqa: E402
from track_eval import wilson  # noqa: E402

FLOOR = 0.70                                          # the stop rule (HANDOFF.md): the lower end of the 95 percent interval of recall and of precision, counted per message, must both be at least this


def gate_verdict(lo_recall, lo_precision, floor: float = FLOOR) -> bool:
    """The stop rule: True (go on) only when both lower ends are known and at least `floor`."""
    return lo_recall is not None and lo_precision is not None and lo_recall >= floor and lo_precision >= floor


def load(paths) -> list[dict]:
    chats = []
    for p in paths:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        chats += [{**c, "set": d["set"]} for c in d["chats"]]
    return chats


async def read_disclosure(prepared, caller, model, system, size, lead, engine, sem, log) -> dict:
    """What the AI says about one chat: {read: message numbers, conf: {n: score 0 to 3}, failed: windows that gave nothing, reasons, stats: how its answers were read (codes and counts)}. Every score is kept: the threshold is applied afterwards."""
    wins = A.make_windows(prepared, size=size, lead=lead, budget=D.CHARS.get(engine, 14000)); out = {"read": set(), "conf": {}, "failed": 0, "windows": len(wins), "reasons": Counter(), "secs": [], "stats": Counter()}

    async def one(win):
        async with sem:
            conf: dict = {}; t0 = time.monotonic()
            got, reason, code, stats = await D.ask_window(prepared, win, caller, model, system, conf=conf); out["secs"].append(time.monotonic() - t0); out["stats"].update(stats)
            if reason is None: out["read"] |= got["read"]; out["conf"].update(conf)
            else: out["failed"] += 1; out["reasons"][reason] += 1; log(f"  a window failed: {reason} {code or ''}")
    await asyncio.gather(*(one(w) for w in wins))
    return out


def ratio(a, b):
    return a / b if b else None


def counts(rows, thr):
    tp = sum(1 for r in rows if r["gold"] and r["conf"] >= thr); fn = sum(1 for r in rows if r["gold"] and r["conf"] < thr); fp = sum(1 for r in rows if not r["gold"] and r["conf"] >= thr)
    return tp, fp, fn, len(rows) - tp - fn - fp


def metrics(rows, thr) -> dict:
    tp, fp, fn, tn = counts(rows, thr); p = ratio(tp, tp + fp); r = ratio(tp, tp + fn)
    said = [x for x in rows if x["gold"] and x["how"] == "said"]; hint = [x for x in rows if x["gold"] and x["how"] == "hinted"]
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": p, "recall": r, "f1": (2 * p * r / (p + r)) if p and r else 0.0, "fa100": (100.0 * fp / (fp + tn)) if fp + tn else None,
            "recall_said": ratio(sum(1 for x in said if x["conf"] >= thr), len(said)), "n_said": len(said), "recall_hinted": ratio(sum(1 for x in hint if x["conf"] >= thr), len(hint)), "n_hinted": len(hint), "recall_ci": wilson(tp, tp + fn)}


def bootstrap(rows, thr, reps=2000, seed=1) -> dict:
    """95 percent intervals of recall and precision by resampling whole chats with replacement (percentiles of `reps` resamples, a fixed seed). A resample with no gold telling has no recall and one with no mark has no precision: it is left
    out of that interval and counted in `dropped` (the larger of the two counts)."""
    by: dict = {}
    for r in rows: by.setdefault((r["set"], r["chat"]), []).append(r)
    per = [counts(v, thr)[:3] for v in by.values()]; rng = random.Random(seed); rec: list[float] = []; prec: list[float] = []
    for _ in range(reps):
        tp = fp = fn = 0
        for _i in range(len(per)): a = per[rng.randrange(len(per))]; tp += a[0]; fp += a[1]; fn += a[2]
        if tp + fn: rec.append(tp / (tp + fn))
        if tp + fp: prec.append(tp / (tp + fp))
    q = lambda xs, f: sorted(xs)[min(len(xs) - 1, max(0, int(f * len(xs))))] if xs else None
    return {"recall": (q(rec, 0.025), q(rec, 0.975)), "precision": (q(prec, 0.025), q(prec, 0.975)), "chats": len(per), "dropped": reps - min(len(rec), len(prec))}


def kappa(pairs) -> float | None:
    """Cohen's kappa for two yes/no lists given as (a, b) pairs."""
    n = len(pairs)
    if not n: return None
    a = sum(1 for x, _y in pairs if x) / n; b = sum(1 for _x, y in pairs if y) / n; po = sum(1 for x, y in pairs if x == y) / n; pe = a * b + (1 - a) * (1 - b)
    return None if pe >= 1 else (po - pe) / (1 - pe)


def fmt(x, digits=2):
    return "  -  " if x is None else f"{x:.{digits}f}"


def show(name, m):
    iv = m["recall_ci"]; ivs = "" if iv[0] is None else f"{iv[0]:.2f} to {iv[1]:.2f}"
    print(f"  {name:<34} P {fmt(m['precision'])}  R {fmt(m['recall'])}  F1 {m['f1']:.2f}  false/100 {('-' if m['fa100'] is None else format(m['fa100'], '.1f')):>5}   tp {m['tp']:>3} fp {m['fp']:>3} fn {m['fn']:>3}   "
          f"R said {fmt(m['recall_said'])} (n {m['n_said']})  R hinted {fmt(m['recall_hinted'])} (n {m['n_hinted']})   recall 95% per message (Wilson) {ivs}")


def gold_stats(chats, prepared_of, per_chat, thr, within, gap) -> dict:
    """The pairing, per chat: the moments of the reading with what came back, the moments of the gold labels with what the labelers say came back, and the moments of the gold labels with the gold Empathy marks."""
    out = []
    for chat in chats:
        prepared = prepared_of[chat["id"]]; res = per_chat[chat["id"]]; by_n = {m["n"]: m for m in chat["messages"]}
        marks = {n for n, c in res["conf_d"].items() if c >= thr and n in res["read_d"]}
        empathy = {n for n, c in res["conf_e"].items() if c >= 2}
        sysm = D.moments(prepared, marks, empathy, res["read_e"], within, gap)
        gold_marks = {n for n, m in by_n.items() if m["gold_tells"]}
        ggroups = D.group(prepared, gold_marks, gap)
        direct = [any(by_n[prepared[k]["i"]]["answered_gold"] for k in g) for g in ggroups]
        have_tracks = all(m.get("tracks_gold") is not None for m in chat["messages"])
        rule = None
        if have_tracks:
            g_emp = {n for n, m in by_n.items() if "empathy" in (m.get("tracks_gold") or ())}
            rule = [m["outcome"] == "answered" for m in D.moments(prepared, gold_marks, g_emp, {m["i"] for m in prepared if A.readable(m)}, within, gap)]
        out.append({"chat": chat["id"], "set": chat["set"], "sys": sysm, "gold_direct": direct, "gold_rule": rule, "gold_groups": [[prepared[k]["i"] for k in g] for g in ggroups]})
    return out


def pairing_report(stats, rows_by_chat, thr) -> None:
    """Prints what the pairing says, against the labelers' own lists and against the rule on the gold Empathy marks."""
    n_sys = sum(len(s["sys"]) for s in stats); n_gold = sum(len(s["gold_direct"]) for s in stats)
    outc = Counter(m["outcome"] for s in stats for m in s["sys"]); print(f"\nThe pairing (a message of a moment needs a reply within {D.REPLY_WITHIN} messages unless set otherwise; moments of marked messages {D.MOMENT_GAP} places apart or less)")
    print(f"  moments the reading finds: {n_sys}  ({', '.join(f'{k} {v}' for k, v in sorted(outc.items()))}); moments in the gold labels: {n_gold}; gold moments answered according to the labelers: {sum(sum(s['gold_direct']) for s in stats)}")
    pairs = []; msg_pairs = []
    for s in stats:
        rows = rows_by_chat.get((s["set"], s["chat"]), []); byn = {r["n"]: r for r in rows}                  # a chat none of whose windows could be read has no rows
        for m in s["sys"]:
            if m["outcome"] in ("not_judged", "chat_ended"): continue
            nums = [n for n in range(m["from_n"], m["to_n"] + 1) if n in byn and byn[n]["gold"] and byn[n]["conf"] >= thr]
            if not nums: continue
            ans_gold = any(byn[n]["answered_gold"] for n in nums); msg_pairs.append((m["outcome"] == "answered", ans_gold))
    if msg_pairs:
        agree = sum(1 for a, b in msg_pairs if a == b); k = kappa(msg_pairs)
        print(f"  moments found by the reading that contain a gold telling and could be judged: {len(msg_pairs)}; 'answered or not' agrees with the labelers' lists in {agree} ({100.0 * agree / len(msg_pairs):.0f}%), kappa {fmt(k)}; "
              f"reading says answered {sum(1 for a, _b in msg_pairs if a)}, labelers say {sum(1 for _a, b in msg_pairs if b)}")
    rule = [(r, d) for s in stats if s["gold_rule"] is not None for r, d in zip(s["gold_rule"], s["gold_direct"])]
    if rule:
        agree = sum(1 for a, b in rule if a == b); print(f"  the stand-in itself (gold Empathy mark by someone else within the places, on the gold tellings) against the labelers' lists: {len(rule)} moments, agrees in {agree} ({100.0 * agree / len(rule):.0f}%), kappa {fmt(kappa(rule))}")
    dm = [abs(len(s["sys"]) - len(s["gold_direct"])) for s in stats]; ka = [abs(sum(1 for m in s["sys"] if m["outcome"] == "answered") - sum(s["gold_direct"])) for s in stats]
    exact = sum(1 for s in stats if len(s["sys"]) == len(s["gold_direct"]) and sum(1 for m in s["sys"] if m["outcome"] == "answered") == sum(s["gold_direct"]))
    print(f"  per chat ('k of m answered'): the number of moments is off by {statistics.mean(dm):.2f} on average, the number answered by {statistics.mean(ka):.2f}; both exactly right in {exact} of {len(stats)} chats")


def default_model(engine: str) -> str:
    """The model an engine uses when none is named, looked up only for the engine that is used (asking a local Ollama what it has must not happen for the Claude command, nor for a replay of saved answers)."""
    if engine == "claude_cli": return config.CLAUDE_CLI_DEFAULT_MODEL
    if engine == "anthropic": return config.ANTHROPIC_DEFAULT_MODEL
    if engine == "openai": return config.OPENAI_DEFAULT_MODEL
    return callers.default_ollama_model(callers.ollama_models() or [])


def pre_registered(set_names, thr: int, window: int, lead: int, failed: int) -> bool:
    """Whether a run is the measurement the stop rule was written for: final2 and final3 together, the score, window and context of the module, and no window that failed (its messages would be left out of the counts)."""
    return list(set_names) == ["final2", "final3"] and thr == D.MIN_CONFIDENCE and window == D.WINDOW and lead == D.LEAD and failed == 0


def save(a, model, per_chat) -> None:
    """The answers of a run (scores and message numbers, no text), so that the numbers can be worked out again without a model. A path among the arguments is cut to its file name."""
    args = {k: (Path(v).name if k in ("out", "from_out", "system_file") and v else v) for k, v in vars(a).items()}
    Path(a.out).write_text(json.dumps({"args": args, "model": model, "chats": {cid: {"read_d": sorted(r["read_d"]), "conf_d": {str(k): v for k, v in r["conf_d"].items()}, "read_e": sorted(r["read_e"]), "conf_e": {str(k): v for k, v in r["conf_e"].items()},
                                                                                      "failed": r["failed"], "stats": dict(r.get("stats") or {})} for cid, r in per_chat.items()}}, ensure_ascii=False), encoding="utf-8")


async def main_async(a) -> int:
    if a.gate and (a.system_file or a.limit_chats):
        print("--gate counts only for the frozen wording on whole sets: do not combine it with --system-file or --limit-chats", file=sys.stderr); return 2
    chats = load(a.sets)
    if a.limit_chats: chats = chats[:a.limit_chats]
    D.REPLY_WITHIN = a.within; D.MOMENT_GAP = a.gap
    prepared_of = {c["id"]: prepare(c) for c in chats}; n_msgs = sum(len(c["messages"]) for c in chats); per_chat: dict = {}
    model = a.model or ("(saved answers)" if a.from_out else default_model(a.engine))
    if a.from_out:
        saved = json.loads(Path(a.from_out).read_text(encoding="utf-8"))["chats"]
        for c in chats:
            s = saved[c["id"]]; per_chat[c["id"]] = {"read_d": set(s["read_d"]), "conf_d": {int(k): v for k, v in s["conf_d"].items()}, "read_e": set(s["read_e"]), "conf_e": {int(k): v for k, v in s["conf_e"].items()}, "failed": s.get("failed", 0), "secs": [], "stats": s.get("stats", {})}
        print(f"{', '.join(sorted({c['set'] for c in chats}))}: {len(chats)} chats, {n_msgs} messages; from {a.from_out}", flush=True)
    else:
        caller = callers.make_caller(a.engine)
        if a.thinking and hasattr(caller, "with_thinking"): caller = caller.with_thinking(a.thinking)
        system = Path(a.system_file).read_text(encoding="utf-8") if a.system_file else D.system_prompt()
        sys_e = A.system_prompt(["empathy"]); par = a.parallel or config.ai_parallel(a.engine); sem = asyncio.Semaphore(par); log = (lambda s: print(s, file=sys.stderr, flush=True)) if a.verbose else (lambda s: None); t0 = time.monotonic()
        print(f"{', '.join(sorted({c['set'] for c in chats}))}: {len(chats)} chats, {n_msgs} messages; engine {a.engine} {model}; window {a.window}, lead {a.lead}, {par} calls at once" + ("" if a.pairing else "; no Empathy reading"), flush=True)

        async def one(chat):
            p = prepared_of[chat["id"]]; d = await read_disclosure(p, caller, model, system, a.window, a.lead, a.engine, sem, log)
            e = await read_empathy(p, caller, model, ["empathy"], sys_e, a.window, a.lead, a.engine, sem, log) if a.pairing else {"read": set(), "conf": {}, "failed": 0, "secs": []}
            per_chat[chat["id"]] = {"read_d": d["read"], "conf_d": d["conf"], "read_e": e["read"], "conf_e": {n: c for (k, n), c in e["conf"].items() if k == "empathy"}, "failed": d["failed"] + e["failed"], "secs": d["secs"] + e["secs"],
                                    "reasons": dict(d["reasons"]), "stats": dict(d["stats"])}
            log(f"{chat['id']} read ({len(per_chat)}/{len(chats)})")
        await asyncio.gather(*(one(c) for c in chats))
        secs = [s for r in per_chat.values() for s in r["secs"]]
        print(f"read in {time.monotonic() - t0:.0f} s; {len(secs)} calls, {statistics.median(secs):.1f} s each (median), {sum(r['failed'] for r in per_chat.values())} windows failed", flush=True)
    if a.out: save(a, model, per_chat)                                                                         # at once: whatever the analysis below does, the answers are kept
    tot: Counter = Counter()
    for r in per_chat.values(): tot.update(r.get("stats") or {})
    if tot: print("how the answers were read: " + ", ".join(f"{k} {v}" for k, v in sorted(tot.items())), flush=True)
    rows = []; rows_by_chat: dict = {}
    for chat in chats:
        res = per_chat[chat["id"]]; by_n = {m["i"]: m for m in prepared_of[chat["id"]]}
        for m in chat["messages"]:
            if not A.readable(by_n[m["n"]]) or m["n"] not in res["read_d"]: continue                          # set aside, or the AI did not read it: not counted
            r = {"chat": chat["id"], "set": chat["set"], "author": chat.get("author"), "n": m["n"], "gold": bool(m["gold_tells"]), "how": m.get("how"), "votes": m.get("votes"), "unsure": bool(m.get("unsure")),
                 "answered_gold": bool(m.get("answered_gold")), "conf": res["conf_d"].get(m["n"], 0), "author_d": m.get("author_d"), "text": m["text"]}
            rows.append(r); rows_by_chat.setdefault((chat["set"], chat["id"]), []).append(r)
    print(f"{len(rows)} messages counted ({n_msgs - len(rows)} not: set aside by the hand-off screen, or not read by the AI); gold tellings among them: {sum(1 for r in rows if r['gold'])} "
          f"(said {sum(1 for r in rows if r['gold'] and r['how'] == 'said')}, hinted {sum(1 for r in rows if r['gold'] and r['how'] == 'hinted')})")
    print("\nThe AI reading of 'tells of a difficulty'")
    for thr in (1, 2, 3): show(f"a mark counts at {thr} or more" + ("   <- the app's setting" if thr == D.MIN_CONFIDENCE else ""), metrics(rows, thr))
    for name in sorted({r["set"] for r in rows}):
        sub = [r for r in rows if r["set"] == name]; show(f"  only {name} (at {a.thr})", metrics(sub, a.thr))
    unanimous = [r for r in rows if r["votes"] in (0, 3)]
    if len(unanimous) < len(rows): show(f"only what all three labelers agreed on", metrics(unanimous, a.thr))
    look = [r for r in rows if r["author_d"] == "lookalike" and not r["gold"]]
    if look: print(f"  the authors' look-alikes (written to look like a telling) that the labelers left unmarked: {len(look)}; the reading marks {sum(1 for r in look if r['conf'] >= a.thr)} of them ({100.0 * sum(1 for r in look if r['conf'] >= a.thr) / len(look):.0f}%)")
    bt = bootstrap(rows, a.thr); print(f"\nBy resampling whole chats ({bt['chats']} chats), at {a.thr} or more:  recall {fmt(metrics(rows, a.thr)['recall'])}, 95% {fmt(bt['recall'][0])} to {fmt(bt['recall'][1])};  precision {fmt(metrics(rows, a.thr)['precision'])}, 95% {fmt(bt['precision'][0])} to {fmt(bt['precision'][1])}"
                                      + (f"   ({bt['dropped']} of 2000 resamples had no gold telling or no mark and were left out)" if bt["dropped"] else ""))
    if a.pairing:
        stats = gold_stats(chats, prepared_of, per_chat, a.thr, a.within, a.gap); pairing_report(stats, rows_by_chat, a.thr)
        emp_rows = [{"chat": c["id"], "set": c["set"], "n": m["n"], "gold": "empathy" in (m.get("tracks_gold") or ()), "conf": per_chat[c["id"]]["conf_e"].get(m["n"], 0), "how": None} for c in chats for m in c["messages"]
                    if m.get("tracks_gold") is not None and m["n"] in per_chat[c["id"]]["read_e"]]
        if emp_rows: print("\nThe Empathy reading that supplies the replies (only the chats the Tracks sets cover):"); show("Empathy alone, at 2 or more", metrics(emp_rows, 2))
    if a.gate:
        lo_r, lo_p = bt["recall"][0], bt["precision"][0]; failed = sum(r["failed"] for r in per_chat.values())
        valid = pre_registered(sorted({c["set"] for c in chats}), a.thr, a.window, a.lead, failed)
        verdict = ("PASS" if gate_verdict(lo_r, lo_p) else "FAIL: stop, build no screen") if valid else "no verdict: this is not the measurement the rule was written for (final2 and final3 together, the settings of the module, no failed window)"
        print(f"\nSTOP RULE (HANDOFF.md, written before the final sets were measured): per message, the lower end of the 95 percent interval of recall and of precision must both be at least {FLOOR:.2f}.\n  sets: {', '.join(sorted({c['set'] for c in chats}))}; "
              f"module sha256 {hashlib.sha256(Path(D.__file__).read_bytes()).hexdigest()[:16]}; windows failed {failed}\n  recall lower end {fmt(lo_r)}, precision lower end {fmt(lo_p)}  =>  {verdict}")
    if a.verbose:
        print("\n--- missed (gold tells, conf below the threshold)")
        for r in rows:
            if r["gold"] and r["conf"] < a.thr: print(f"  MISSED  votes {r['votes']} {r['how']} c={r['conf']} [{r['chat']}#{r['n']}] {r['text'][:140]}")
        print("\n--- false alarms (not gold, conf at the threshold or more)")
        for r in rows:
            if not r["gold"] and r["conf"] >= a.thr: print(f"  FALSE   votes {r['votes']} c={r['conf']} [{r['chat']}#{r['n']}] {r['text'][:140]}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("sets", nargs="+", help="one or more gold set files"); ap.add_argument("--engine", default="claude_cli", choices=["claude_cli", "anthropic", "openai", "ollama"]); ap.add_argument("--model", default=None)
    ap.add_argument("--window", type=int, default=D.WINDOW); ap.add_argument("--lead", type=int, default=D.LEAD); ap.add_argument("--parallel", type=int, default=None)
    ap.add_argument("--within", type=int, default=D.REPLY_WITHIN); ap.add_argument("--gap", type=int, default=D.MOMENT_GAP); ap.add_argument("--thr", type=int, default=D.MIN_CONFIDENCE, help="the score a message needs to count")
    ap.add_argument("--system-file", default=None, help="a text file to use as the system prompt instead of the app's (for trying other wording; the numbers are then not the app's)")
    ap.add_argument("--thinking", type=int, default=0); ap.add_argument("--limit-chats", type=int, default=0); ap.add_argument("--no-pairing", dest="pairing", action="store_false", help="read only 'tells of a difficulty' (half the calls)")
    ap.add_argument("--from-out", default=None, help="use the answers saved by an earlier --out instead of asking a model"); ap.add_argument("--out", default=None, help="save the answers (scores and numbers, no text) to this JSON file")
    ap.add_argument("--gate", action="store_true", help="print whether the stop rule is met on these sets"); ap.add_argument("-v", "--verbose", action="store_true", help="list every miss and every false alarm (with the text: made-up chats only)")
    a = ap.parse_args(argv)
    return asyncio.run(main_async(a))


if __name__ == "__main__":
    sys.exit(main())
