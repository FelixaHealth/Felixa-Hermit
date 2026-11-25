"""Measures the AI reading of Empathy on labelled chats: the SAME code the app runs (empathy_ai.make_windows, system_prompt, ask_window, validate, and empathy_read for the reading), with the real engine you name.

  python tests/empathy_ai_eval.py tests/empathy_ai_sets/dev.json --engine claude_cli --model sonnet
  python tests/empathy_ai_eval.py yourchats.json --engine ollama --model qwen2.5:32b -v --out result.json

A set is {"set": "dev", "codebook": "v1.1", "chats": [{"id": "...", "messages": [{"n": 1, "who": "Maya", "text": "...", "gold": ["distress"], "votes": {"distress": 3}, "by": [[...], [...], [...]], "unsure": 0}]}]}
(`gold` = the tags marked by at least two of the three labelers; none = an empty list; `by` = the tags each labeler gave, when the set has them).
It prints, per tag and for the groups care (the five care tags together), failure (the four kinds together) and distress: how many messages the labelers marked, how many the model marked, FOUND (of every 100 messages the labelers
marked, how many the model marked), RIGHT (of every 100 messages the model marked, how many the labelers marked too) and the F1 of the two. Then the derived "sensitivity to distress": for the moments of distress the labelers
marked, how often the pairing worked out from the MODEL's tags gives the same outcome as the pairing worked out from the labelers' tags. And how well the three labelers agreed with each other (the ceiling for one reader).

It SENDS the text of the set to the engine you name (the app's own masking and set-aside rules apply), and -v and --out print and write the text of the messages. So: MADE-UP CHATS ONLY. Never a real chat.
The labels were made by AI helpers, not by people; a number measured on chats the prompt was tuned on says nothing about other chats; chats written to contain failures say nothing about how common failures are.
The log it prints is what `tests/empathy_ai_sets/results/*.log` keep; `parse_log` reads it back (tests/test_empathy_models.py keeps empathy_models.MEASURED equal to the logs)."""
from __future__ import annotations
import argparse, asyncio, json, re, statistics, sys, time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server")); sys.path.insert(0, str(Path(__file__).resolve().parent))
from ptb_app import callers, config, pipeline, empathy_ai as E, empathy_read as R  # noqa: E402

GROUPS = ("care", "failure", "distress")
OUTCOMES = ("care", "failure", "none", "unclear")


def load(path: str) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))["chats"]


def set_name(path: str) -> str:
    """The name of the set for the log: the `set` of the file, else the name of the file (never the folder it is in)."""
    try: return str(json.loads(Path(path).read_text(encoding="utf-8")).get("set") or Path(path).stem)
    except Exception: return Path(path).stem


def prepare(chat: dict) -> list[dict]:
    return pipeline.prepare([{"n": m["n"], "who": m["who"], "text": m["text"], "t": None} for m in chat["messages"]])


def group_of(tags, group: str) -> bool:
    if group == "care": return R.is_care(tags)
    if group == "failure": return R.is_failure(tags)
    return R.DISTRESS in tags


async def read_chat(prepared, caller, model, system, size, lead, engine, sem, log) -> dict:
    """What the AI says about one chat: {read: message numbers, tags: {n: tags}, failed: windows that gave nothing, reasons}."""
    wins = E.make_windows(prepared, size=size, lead=lead, budget=E.CHARS.get(engine, 14000)); out = {"read": set(), "tags": {}, "failed": 0, "windows": len(wins), "reasons": Counter(), "secs": []}

    async def one(win):
        async with sem:
            t0 = time.monotonic()
            got, reason, code, _stats = await E.ask_window(prepared, win, caller, model, system); out["secs"].append(time.monotonic() - t0)
            if reason is None: out["read"] |= got["read"]; out["tags"].update(got["tags"])
            else: out["failed"] += 1; out["reasons"][reason] += 1; log(f"  a window failed: {reason} {code or ''}")
    await asyncio.gather(*(one(w) for w in wins))
    return out


def metrics(rows, test_gold, test_model) -> dict:
    """rows: [{"gold": tags, "model": tags}]. found = tp / (tp + fn), right = tp / (tp + fp), as shares (None when there is nothing to divide)."""
    tp = fp = fn = tn = 0
    for r in rows:
        want = test_gold(r["gold"]); got = test_model(r["model"])
        if got and want: tp += 1
        elif got: fp += 1
        elif want: fn += 1
        else: tn += 1
    found = tp / (tp + fn) if tp + fn else None; right = tp / (tp + fp) if tp + fp else None
    return {"gold": tp + fn, "model": tp + fp, "tp": tp, "fp": fp, "fn": fn, "tn": tn, "found": found, "right": right, "f1": (2 * tp / (2 * tp + fp + fn)) if (2 * tp + fp + fn) else None}


def pct(x) -> str:
    return "-" if x is None else str(int(round(100 * x)))


def table(rows) -> tuple[dict, dict]:
    """(per tag, per group) metrics of a list of rows."""
    tags = {t: metrics(rows, lambda g, t=t: t in g, lambda m, t=t: t in m) for t in R.TAGS}
    groups = {g: metrics(rows, lambda x, g=g: group_of(x, g), lambda x, g=g: group_of(x, g)) for g in GROUPS}
    return tags, groups


def show_table(tags: dict, groups: dict) -> None:
    head = f"  {'name':<17} {'marked by':>9} {'marked by':>9} {'found':>6} {'right':>6} {'f1':>5}"
    sub = f"  {'':<17} {'helpers':>9} {'model':>9} {'(of 100)':>6} {'(of 100)':>6}"
    print("\nThe tags (found: of every 100 messages the helpers marked, how many the model marked. right: of every 100 messages the model marked, how many the helpers marked too)")
    print(head); print(sub)
    for t in R.TAGS:
        v = tags[t]; print(f"  {t:<17} {v['gold']:>9} {v['model']:>9} {pct(v['found']):>6} {pct(v['right']):>6} {('-' if v['f1'] is None else format(v['f1'], '.2f')):>5}")
    print("\nThe groups")
    print(head); print(sub)
    for g in GROUPS:
        v = groups[g]; print(f"  {g:<17} {v['gold']:>9} {v['model']:>9} {pct(v['found']):>6} {pct(v['right']):>6} {('-' if v['f1'] is None else format(v['f1'], '.2f')):>5}")


def pairing(chat, prepared, tags_model, read_model) -> tuple[list[dict], list[dict]]:
    """(the pairing from the labelers' tags, the pairing from the model's tags) for one chat: lists of moments (empathy_read.pair_distress)."""
    gold = {m["n"]: R.clean_tags(m["gold"]) for m in chat["messages"] if R.clean_tags(m["gold"])}; everyone = {m["i"] for m in prepared if R.readable(m)}
    return R.pair_distress(prepared, gold, everyone), R.pair_distress(prepared, tags_model, read_model)


def show_pairing(chats, per_chat, prepared_of) -> dict:
    conf: Counter = Counter(); total = 0; same = 0; both = 0; both_same = 0
    for chat in chats:
        res = per_chat[chat["id"]]; g, m = pairing(chat, prepared_of[chat["id"]], res["tags"], res["read"]); mine = {x["n"]: x["outcome"] for x in m}
        for x in g:
            total += 1; o = mine.get(x["n"], "missed"); conf[(x["outcome"], o)] += 1; same += o == x["outcome"]
            if o != "missed": both += 1; both_same += o == x["outcome"]
    print("\nThe derived sensitivity to distress (the pairing worked out from the model's tags, against the pairing worked out from the helpers' tags, for the moments the helpers marked)")
    print(f"  moments marked by the helpers: {total}; the same outcome from the model's tags: {same}" + (f" ({pct(same / total)} of every 100)" if total else ""))
    print(f"  moments both marked: {both}; the same outcome: {both_same}" + (f" ({pct(both_same / both)} of every 100)" if both else ""))
    print(f"  {'helpers / model':<18}" + "".join(f"{o:>9}" for o in OUTCOMES + ("missed",)))
    for o in OUTCOMES: print(f"  {o:<18}" + "".join(f"{conf[(o, p)]:>9}" for p in OUTCOMES + ("missed",)))
    print("  (missed: the model did not mark that moment as distress; unclear: a reply could not be read)")
    return {"moments": total, "same": same}


def helper_agreement(chats) -> dict | None:
    """How well the three labelers agreed with each other: for each group, of every 100 messages one labeler marked, how many another labeler marked too (the average over the six ordered pairs of labelers), as a share. None for a set without `by`."""
    rows = [m["by"] for c in chats for m in c["messages"] if len(m.get("by") or ()) == 3]
    if not rows: return None
    out = {}
    for g in GROUPS:
        num = den = 0
        for by in rows:
            for i in range(3):
                if not group_of(R.clean_tags(by[i]), g): continue
                for j in range(3):
                    if i != j: den += 1; num += group_of(R.clean_tags(by[j]), g)
        out[g] = num / den if den else None
    return out


def show_helpers(h: dict | None) -> None:
    if h is None: return
    print("\nThe three helpers against each other (of every 100 messages one helper marked, how many another helper marked too)")
    for g in GROUPS: print(f"  {g:<17} {pct(h[g]):>6}")


async def main_async(a, caller=None) -> int:
    chats = load(a.set)
    if a.limit_chats: chats = chats[:a.limit_chats]
    model = a.model or {"claude_cli": config.CLAUDE_CLI_DEFAULT_MODEL, "anthropic": config.ANTHROPIC_DEFAULT_MODEL, "openai": config.OPENAI_DEFAULT_MODEL, "ollama": callers.default_ollama_model(callers.ollama_models() or [])}[a.engine]
    caller = caller if caller is not None else callers.make_caller(a.engine)
    system = Path(a.system_file).read_text(encoding="utf-8") if a.system_file else E.system_prompt()
    par = a.parallel or config.ai_parallel(a.engine); sem = asyncio.Semaphore(par); log = (lambda s: print(s, file=sys.stderr, flush=True)) if a.verbose else (lambda s: None)
    prepared_of = {c["id"]: prepare(c) for c in chats}; per_chat: dict[str, dict] = {}; t0 = time.monotonic(); n_msgs = sum(len(c["messages"]) for c in chats)
    print(f"{set_name(a.set)}: {len(chats)} chats, {n_msgs} messages; engine {a.engine} {model}; window {a.window}, lead {a.lead}, {par} calls at once; prompt {E.prompt_sha()}", flush=True)

    async def one(chat):
        per_chat[chat["id"]] = await read_chat(prepared_of[chat["id"]], caller, model, system, a.window, a.lead, a.engine, sem, log); log(f"{chat['id']} read ({len(per_chat)}/{len(chats)})")
    await asyncio.gather(*(one(c) for c in chats))
    secs = [s for r in per_chat.values() for s in r["secs"]]
    print(f"read in {time.monotonic() - t0:.0f} s; {len(secs)} calls, {(statistics.median(secs) if secs else 0.0):.1f} s each (median), {sum(r['failed'] for r in per_chat.values())} windows failed {dict(sum((r['reasons'] for r in per_chat.values()), Counter()))}", flush=True)
    rows = []
    for chat in chats:
        res = per_chat[chat["id"]]; by_n = {m["i"]: m for m in prepared_of[chat["id"]]}
        for m in chat["messages"]:
            p = by_n[m["n"]]
            if not R.readable(p) or m["n"] not in res["read"]: continue                                  # set aside, or the AI did not read it: not counted
            rows.append({"chat": chat["id"], "n": m["n"], "text": m["text"], "gold": R.clean_tags(m["gold"]), "model": res["tags"].get(m["n"], ()), "votes": m.get("votes") or {}, "unsure": m.get("unsure")})
    print(f"{len(rows)} messages counted ({n_msgs - len(rows)} not: set aside by the hand-off screen, or not read by the AI)")
    tags, groups = table(rows); show_table(tags, groups)
    pairs = show_pairing(chats, per_chat, prepared_of); show_helpers(helper_agreement(chats))
    if a.verbose:
        for t in R.TAGS:
            print(f"\n--- {t}: what the model got wrong; helpers vs model")
            for r in rows:
                got = t in r["model"]; want = t in r["gold"]
                if got != want: print(f"  {'MISSED ' if want else 'EXTRA  '} votes {r['votes'].get(t, '-')} [{r['chat']}#{r['n']}] {r['text'][:140]}")
    if a.out:
        Path(a.out).write_text(json.dumps({"args": vars(a), "model": model, "prompt": E.prompt_sha(), "rows": [{**r, "gold": list(r["gold"]), "model": list(r["model"])} for r in rows], "pairing": pairs, "calls": len(secs),
                                           "median_seconds": statistics.median(secs) if secs else None, "windows_failed": sum(r["failed"] for r in per_chat.values())}, ensure_ascii=False), encoding="utf-8")
    return 0


# ---- reading a log back ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

_ROW = re.compile(r"^\s{2}(\S+)\s+(\d+)\s+(\d+)\s+(-|\d+)\s+(-|\d+)\s+(-|\d+\.\d\d)\s*$")


def parse_log(text: str) -> dict:
    """The figures of a log this tool printed, as empathy_models.MEASURED holds them: {"care": {"found", "right"}, "failure": {...}, "distress": {...}, "tags": {tag: {"found", "right", "of"}}, "helpers": {...} or None, "set", "model", "prompt"}.
    `found` and `right` are whole numbers (of every 100), None where the log has "-". `tags` lists only the tags the helpers marked at least R.MIN_PER_TAG times. Raises ValueError for a text that is no log of this tool."""
    head = re.search(r"^(\S+): (\d+) chats, (\d+) messages; engine (\S+) (\S+);.*prompt (\w+)$", text, re.M)
    if not head: raise ValueError("not a log of empathy_ai_eval")
    section = None; tags: dict = {}; groups: dict = {}; helpers: dict | None = None
    for line in text.splitlines():
        if line.startswith("The tags"): section = "tags"; continue
        if line.startswith("The groups"): section = "groups"; continue
        if line.startswith("The three helpers"): section = "helpers"; helpers = {}; continue
        if line.startswith("The derived"): section = None; continue
        m = _ROW.match(line) if section in ("tags", "groups") else None
        num = lambda s: None if s == "-" else int(s)
        if m and section == "tags": tags[m.group(1)] = {"found": num(m.group(4)), "right": num(m.group(5)), "of": int(m.group(2))}
        elif m and section == "groups": groups[m.group(1)] = {"found": num(m.group(4)), "right": num(m.group(5))}
        elif section == "helpers":
            h = re.match(r"^\s{2}(\S+)\s+(-|\d+)\s*$", line)
            if h and helpers is not None: helpers[h.group(1)] = None if h.group(2) == "-" else int(h.group(2))
    if set(groups) != set(GROUPS) or set(tags) != set(R.TAGS): raise ValueError("the tables of the log are incomplete")
    return {"set": head.group(1), "engine": head.group(4), "model": head.group(5), "prompt": head.group(6), **groups, "tags": {t: v for t, v in tags.items() if v["of"] >= R.MIN_PER_TAG}, "helpers": helpers or None}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("set", help="a JSON file of labelled chats"); ap.add_argument("--engine", default="claude_cli", choices=["claude_cli", "anthropic", "openai", "ollama"]); ap.add_argument("--model", default=None)
    ap.add_argument("--window", "--windows", dest="window", type=int, default=E.WINDOW); ap.add_argument("--lead", type=int, default=E.LEAD); ap.add_argument("--parallel", type=int, default=None)
    ap.add_argument("--system-file", default=None, help="a text file to use as the system prompt instead of the app's (for trying other wording; the numbers are then not the app's)")
    ap.add_argument("--limit-chats", type=int, default=0); ap.add_argument("--out", default=None, help="write every message with its tags to this JSON file")
    ap.add_argument("-v", "--verbose", action="store_true", help="list every miss and every extra mark"); a = ap.parse_args(argv)
    return asyncio.run(main_async(a))


if __name__ == "__main__":
    sys.exit(main())
