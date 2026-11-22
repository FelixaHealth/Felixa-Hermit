"""An AI labeller that runs on this computer's own Ollama (http://127.0.0.1:11434, nothing leaves the machine). It labels each exchange of a chats file by the labelling guide and writes a labels file of kind "ai".
It sees only the chat and the guide. It never sees FEM's or the Core's answer, and it is never asked for anything but labels. An answer that is not valid JSON leaves the exchange out (a missing label, never "calm").
Use:  python evals/fem_ai/ai_label.py chats.json qwen2.5:14b labels_qwen14b.json [--limit N]
(Labels by Claude are made by independent Claude instances reading the same guide; see docs/FEM_BUILD_LOG.md.)"""
from __future__ import annotations
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OLLAMA = "http://127.0.0.1:11434"
SCHEMA_HELP = ('Answer with JSON only, in exactly this shape: {"loud": 0-4, "quiet": 0-3, "marks": {"Y": <message number or null>, "R": <message number or null>, "Q": <message number or null>, "G": [message numbers], "B": []}, '
               '"messages": {"<message number>": {"signs": ["2","3","5","6","1","4","7","8","+","stop"], "strength": 0-3 or null, "stance": "meant|joke|quote|story|rejected|negated", "target": "<speaker or null>", "unsure": false}}}. '
               'Include in "messages" only messages that have a sign, a refusal or stop request ("stop"), or a repair ("+"). loud and quiet are the HIGHEST stage reached (numbers: S0 is 0, S4 is 4; Q0 is 0, Q3 is 3). '
               'Use the message numbers shown. Do not explain.')


def guide() -> str:
    g = (ROOT / "docs" / "FEM_LABELLING_GUIDE.md").read_text()
    return g.split("## Part 4")[0]


def transcript(ex) -> str:
    ids = {m.get("message_id"): m["n"] for m in ex["messages"] if m.get("message_id")}; lines = []
    for m in ex["messages"]:
        r = ids.get(m.get("reply_to")); t = f" [t+{int(m['t'] - ex['messages'][0]['t'])}s]" if m.get("t") is not None and ex["messages"][0].get("t") is not None else ""
        lines.append(f"#{m['n']} {m['speaker']}{t}{f' (reply to #{r})' if r else ''}: {m.get('text') or ''}")
    return "\n".join(lines)


def ask(model: str, system: str, user: str, timeout: int = 900) -> dict | None:
    body = json.dumps({"model": model, "stream": False, "format": "json", "options": {"temperature": 0, "num_ctx": 8192}, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}).encode()
    req = urllib.request.Request(OLLAMA + "/api/chat", data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return json.loads(json.loads(r.read())["message"]["content"])
    except Exception: return None


def clean(d, n_max: int) -> dict | None:
    """Keeps only what fits the label format; a missing or impossible stage makes the exchange unusable (None)."""
    try:
        loud, quiet = int(d["loud"]), int(d["quiet"])
        if not (0 <= loud <= 4 and 0 <= quiet <= 3): return None
        mk = d.get("marks") or {}; num = lambda v: int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and 1 <= int(v) <= n_max else None
        msgs = {}
        for k, v in (d.get("messages") or {}).items():
            if not str(k).isdigit() or not 1 <= int(k) <= n_max or not isinstance(v, dict): continue
            msgs[str(int(k))] = {"signs": [str(s) for s in (v.get("signs") or []) if str(s) in ("1", "2", "3", "4", "5", "6", "7", "8", "+", "stop")], "strength": v.get("strength") if isinstance(v.get("strength"), int) else None,
                                 "stance": v.get("stance") if v.get("stance") in ("meant", "joke", "quote", "story", "rejected", "negated") else "", "target": v.get("target") if isinstance(v.get("target"), str) else "", "unsure": bool(v.get("unsure"))}
        return {"loud": loud, "quiet": quiet, "marks": {"Y": num(mk.get("Y")), "R": num(mk.get("R")), "Q": num(mk.get("Q")), "G": [x for x in (num(g) for g in (mk.get("G") or [])) if x], "B": []}, "messages": msgs, "done": True}
    except (KeyError, TypeError, ValueError): return None


def main(argv) -> int:
    args = [a for a in argv if not a.startswith("--")]
    if len(args) < 3: print(__doc__); return 2
    chats = json.loads(Path(args[0]).read_text()); model = args[1]; limit = int(argv[argv.index("--limit") + 1]) if "--limit" in argv else None
    system = guide() + "\n\n" + SCHEMA_HELP; labels = {}; skipped = []
    for k, ex in enumerate(chats["exchanges"][:limit]):
        got = clean(ask(model, system, "Label this exchange.\n\n" + transcript(ex)) or {}, len(ex["messages"]))
        if got is None: skipped.append(ex["id"]); print("left out:", ex["id"], file=sys.stderr)
        else: labels[ex["id"]] = got
        print(f"{k + 1}/{len(chats['exchanges'][:limit])}", file=sys.stderr)
    Path(args[2]).write_text(json.dumps({"labeller": f"ollama:{model}", "kind": "ai", "set": chats.get("set"), "guide": "FEM_LABELLING_GUIDE draft 0.1", "labels": labels, "left_out": skipped}, indent=1))
    return 0


if __name__ == "__main__": raise SystemExit(main(sys.argv[1:]))
