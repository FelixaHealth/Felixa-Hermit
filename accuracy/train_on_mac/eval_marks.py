#!/usr/bin/env python3
"""Asks an Ollama model for the marks of every held-out chat and scores it against the owner's answers.

  python3 eval_marks.py teach_heldout.jsonl --model qwen2.5:7b                 # the base model
  python3 eval_marks.py teach_heldout.jsonl --model hermit-marks               # the tuned model, same file, same prompt
Prints per block the share of chats where the answer matches exactly, for each mark how often it is placed on the right message,
and for Toxic and High Risk precision and recall per message. Answers that break the T, I, E order or the format are counted as errors."""
import argparse, json, sys, urllib.request
from marks_task import SYSTEM, format_chat, parse_answer, in_order, system_prompt


def ask(url, model, messages, tprime=False):
    body = {"model": model, "stream": False, "options": {"temperature": 0}, "messages": [{"role": "system", "content": system_prompt(tprime)}, {"role": "user", "content": format_chat(messages)}]}
    req = urllib.request.Request(url.rstrip("/") + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=300).read())["message"]["content"]


def items_from(rows):
    items = {}
    for r in rows:
        it = items.setdefault(r["id"], {"messages": r["messages"], "gold": {}})
        if r["block"] == "tie":
            for k in ("T", "I", "E", "B"):
                if r["target"].get(k) is not None:
                    it["gold"][k] = r["target"][k]
            if r["target"].get("T_react"):
                it["gold"]["T_react"] = r["target"]["T_react"]
            it["gold"]["_tie"] = True
        else:
            it["gold"]["tox"], it["gold"]["hr"], it["gold"]["de"] = r["target"].get("tox") or [], r["target"].get("hr") or [], r["target"].get("de") or []
    return items


def score(items, answers):
    s = {"n": 0, "bad_format": 0, "bad_order": 0, "tie_exact": 0, "tie_n": 0, "th_exact": 0, "th_n": 0, **{f"{k}_right": 0 for k in "TIEB"}, **{f"{k}_n": 0 for k in "TIEB"},
         "tox_tp": 0, "tox_fp": 0, "tox_fn": 0, "hr_tp": 0, "hr_fp": 0, "hr_fn": 0, "de_tp": 0, "de_fp": 0, "de_fn": 0}
    for k, it in items.items():
        g, p = it["gold"], answers.get(k)
        s["n"] += 1
        if p is None:
            s["bad_format"] += 1; p = {}
        elif not in_order(p):
            s["bad_order"] += 1
        if g.get("_tie"):
            s["tie_n"] += 1
            s["tie_exact"] += all(g.get(x) == p.get(x) for x in "TIEB")
            for x in "TIEB":
                if g.get(x) is not None:
                    s[f"{x}_n"] += 1; s[f"{x}_right"] += g.get(x) == p.get(x)
        gr, pr_ = {r["n"]: r["kind"] for r in g.get("T_react") or []}, {r["n"]: r["kind"] for r in p.get("T_react") or []}
        if gr or pr_:                                   # T-prime: only counted when either side has it, so the old counts do not move
            s["react_n"] = s.get("react_n", 0) + len(gr); s["react_msg_right"] = s.get("react_msg_right", 0) + len(set(gr) & set(pr_))
            s["react_kind_right"] = s.get("react_kind_right", 0) + sum(pr_.get(n) == k for n, k in gr.items()); s["react_extra"] = s.get("react_extra", 0) + len(set(pr_) - set(gr))
        if "tox" in g:
            s["th_n"] += 1
            s["th_exact"] += sorted(g["tox"]) == sorted(p.get("tox", [])) and sorted(g["hr"]) == sorted(p.get("hr", []))
            for x in ("tox", "hr", "de"):
                gs, ps = set(g.get(x, [])), set(p.get(x, []))
                s[f"{x}_tp"] += len(gs & ps); s[f"{x}_fp"] += len(ps - gs); s[f"{x}_fn"] += len(gs - ps)
    return s


def report(s):
    pct = lambda a, b: "n/a" if not b else f"{100 * a / b:.0f}% ({a}/{b})"
    pr = lambda tp, fp, fn: f"precision {pct(tp, tp + fp)}, recall {pct(tp, tp + fn)}"
    react = [f"T-prime (T_react): gold messages {s['react_n']}, on the right message {pct(s['react_msg_right'], s['react_n'])}, right kind {pct(s['react_kind_right'], s['react_n'])}, extra messages {s['react_extra']}"] if s.get("react_n") or s.get("react_extra") else []
    return "\n".join([f"chats scored: {s['n']}   unreadable answers: {s['bad_format']}   answers that break the T, I, E order: {s['bad_order']}",
                      f"T, I, E, B all exact: {pct(s['tie_exact'], s['tie_n'])}",
                      *(f"  {x} on the right message: {pct(s[x + '_right'], s[x + '_n'])}" for x in "TIEB"),
                      f"Toxic and High Risk both exact: {pct(s['th_exact'], s['th_n'])}",
                      f"  Toxic: {pr(s['tox_tp'], s['tox_fp'], s['tox_fn'])}", f"  High Risk: {pr(s['hr_tp'], s['hr_fp'], s['hr_fn'])}", f"  D (de-escalation): {pr(s['de_tp'], s['de_fp'], s['de_fn'])}", *react])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("heldout_jsonl"); ap.add_argument("--model", required=True); ap.add_argument("--url", default="http://127.0.0.1:11434"); ap.add_argument("--tprime", action="store_true", help="ask with SYSTEM_V2 (T-prime paragraph)")
    o = ap.parse_args()
    items = items_from([json.loads(x) for x in open(o.heldout_jsonl) if x.strip()])
    ans = {}
    for k, it in items.items():
        try: ans[k] = parse_answer(ask(o.url, o.model, it["messages"], o.tprime), len(it["messages"]))
        except Exception as e: print(k, "ERR", str(e)[:60], file=sys.stderr); ans[k] = None
    print(report(score(items, ans)))
