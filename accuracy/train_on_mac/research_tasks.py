#!/usr/bin/env python3
"""Training and checking from Research Lab rows. Each group of signals is a part of its own, and the model is asked only what the raters were asked:
the escalation part learns the turning points and calming, every other part learns which messages show each of its signals. Nothing is said about
anything the raters did not judge.

  python3 research_tasks.py teach_heldout.jsonl --model felixa-marks      # checks a model on the held-out research chats, part by part"""
import argparse, json, re, urllib.request
import common as C
from marks_task import SYSTEM, format_chat, parse_answer, with_definitions

MARK_KEYS = ("T", "I", "E", "B")
_line = {k: next(x for x in SYSTEM.split("\n") if x.startswith(k)) for k in ("T:", "I:", "E:", "B:", "de_escalation:", "Positions")}
MARKS_SYSTEM = "\n".join([SYSTEM.split("\n")[0], *_line.values(),
                          'Example: {"T": 3, "I": 5, "E": 7, "B": null, "de_escalation": []}'])
SIGNALS_SYSTEM = ("You read a chat between people and say which messages show each signal. Answer with one JSON object and nothing else: every signal name "
                  "with the numbers of the messages that show it, counted from 1, and [] when none does.\nSignals:")


def split(rows: list) -> tuple:
    """(the Training Lab's rows, the Research Lab's rows)."""
    return [r for r in rows if not r.get("research")], [r for r in rows if r.get("research")]


def chat_of(row: dict) -> str:
    """All exchanges of one chat fall on the same side of a split."""
    return row["id"].rsplit("-", 1)[0]


def parts_of(row: dict) -> list:
    return row["research"].get("parts") or [{"part": "Escalation", "marks": True, "signals": []}]


def marks_answer(row: dict) -> dict:
    t = row.get("target") or {}
    one = lambda v: None if v is None else v + 1
    return {**{k: one(t.get(k)) for k in MARK_KEYS}, "de_escalation": [n + 1 for n in row["research"].get("de") or []]}


def _names(signals: list) -> list:
    """[(name as the model sees it, signal)], each name once."""
    out, seen = [], {}
    for s in signals:
        name = s.get("name") or s.get("question") or s["key"]
        seen[name] = seen.get(name, 0) + 1
        out.append((name if seen[name] == 1 else f"{name} {seen[name]}", s))
    return out


def tasks(row: dict) -> list:
    """[(part, kind, system prompt, answer)] for one row."""
    out = []
    for p in parts_of(row):
        if p.get("marks"):
            out.append((p["part"], "marks", with_definitions(MARKS_SYSTEM, row.get("definitions")), marks_answer(row)))
        if p.get("signals"):
            named = _names(p["signals"])
            system = SIGNALS_SYSTEM + "".join(f"\n- {n}: {s.get('definition') or s.get('question') or n}" for n, s in named)
            answers = row["research"]["answers"]
            out.append((p["part"], "signals", system, {n: [i + 1 for i, a in enumerate(answers) if a.get(s["key"]) == "y"] for n, s in named}))
    return out


def examples(rows: list, max_tokens: int | None = None) -> list:
    """[(chat, mlx chat example)] for every part of every row. An example too long to fit is left out."""
    out = []
    for r in sorted(rows, key=lambda r: r["id"]):
        if r.get("held_out"):
            raise SystemExit("A held-out row is in the training file. Export the training set only (/api/teach/export/train).")
        for _, _, system, answer in tasks(r):
            if max_tokens and C.est_tokens(r["messages"], system) > max_tokens:
                continue
            out.append((chat_of(r), {"messages": [{"role": "system", "content": system}, {"role": "user", "content": format_chat(r["messages"])},
                                                  {"role": "assistant", "content": json.dumps(answer, ensure_ascii=False)}]}))
    return out


def score(rows: list, ask) -> dict:
    """ask(system, user) -> the model's text. Per part: how many answers were unreadable, and hits, false alarms and misses."""
    out: dict = {}
    for r in rows:
        for part, kind, system, want in tasks(r):
            s = out.setdefault(part, {"asked": 0, "unreadable": 0, "hit": 0, "false_alarm": 0, "missed": 0})
            s["asked"] += 1
            text = ask(system, format_chat(r["messages"]))
            if kind == "marks":
                got = parse_answer(text, len(r["messages"]))
                gold = {(k, want[k]) for k in MARK_KEYS if want[k] is not None} | {("D", n) for n in want["de_escalation"]}
                have = set() if got is None else {(k, got[k] + 1) for k in MARK_KEYS if got.get(k) is not None} | {("D", n + 1) for n in got.get("de", [])}
            else:
                m = re.search(r"\{.*\}", text or "", re.S)
                try:
                    got = json.loads(m.group(0)) if m else None
                except ValueError:
                    got = None
                got = got if isinstance(got, dict) else None
                gold = {(k, n) for k, ns in want.items() for n in ns}
                have = set() if got is None else {(k, n) for k, ns in got.items() if k in want and isinstance(ns, list) for n in ns if isinstance(n, int)}
            s["unreadable"] += got is None
            s["hit"] += len(gold & have); s["false_alarm"] += len(have - gold); s["missed"] += len(gold - have)
    return out


def ollama(url: str, model: str):
    def ask(system: str, user: str) -> str:
        body = {"model": model, "stream": False, "options": {"temperature": 0}, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        req = urllib.request.Request(url.rstrip("/") + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as r:
            return json.load(r)["message"]["content"]
    return ask


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("heldout_jsonl"); ap.add_argument("--model", required=True); ap.add_argument("--url", default="http://127.0.0.1:11434")
    o = ap.parse_args()
    _, research = split(C.read_jsonl(o.heldout_jsonl))
    print(json.dumps(score(research, ollama(o.url, o.model)), indent=1) if research else "No research rows in this file.")
