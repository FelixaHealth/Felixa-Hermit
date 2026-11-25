"""Runs the FEM AI reader (ptb_app/fem_reader.py, on this computer's own Ollama) over a chats file and saves what it proposed, so the benchmark can compare readings with and without it.
Use:  python evals/fem_ai/run_reader.py chats_dev.json qwen2.5:32b reader_qwen32b.json [--limit N]
      python evals/fem_ai/run_reader.py chats_dev.json qwen2.5:32b reader_fem2.json --prompt fem2     (the proposer plus the FEM strength and banter rules)
      python evals/fem_ai/run_reader.py chats_dev.json haiku reader_claude_haiku.json --engine claude_cli     (the logged-in `claude` command, for TESTING on made-up chats only: the chat leaves this computer; never use it on real chats)
The reader sees only the chat (masked as in the app). A chat where no window worked is saved with its reasons and no candidates; the benchmark then counts it as "not read by the AI reader", never as calm."""
from __future__ import annotations
import asyncio
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "server")); sys.path.insert(0, str(ROOT / "evals" / "fem_rater"))
import fem_eval as E


async def main(argv) -> int:
    args = [a for a in argv if not a.startswith("--")]
    if len(args) < 3: print(__doc__); return 2
    from ptb_app import callers, fem_reader
    engine = argv[argv.index("--engine") + 1] if "--engine" in argv else "ollama"
    if engine not in ("ollama", "claude_cli"): print("engine must be ollama or claude_cli"); return 2
    args = [a for a in args if a != engine]
    caller = callers.make_caller("claude_cli") if engine == "claude_cli" else None
    prompt = argv[argv.index("--prompt") + 1] if "--prompt" in argv else "fem2"
    args = [a for a in args if a != prompt]
    chats = json.loads(Path(args[0]).read_text()); model = args[1]; limit = int(argv[argv.index("--limit") + 1]) if "--limit" in argv else None
    out: dict = {"model": model, "engine": engine, "prompt": prompt, "chats": {}}; t0 = time.time()
    for k, ex in enumerate(chats["exchanges"][:limit], 1):
        try: r = await fem_reader.read(E.prepared_from(ex["messages"]), model, caller=caller, engine=engine, prompt=prompt)
        except Exception as e:                                                                               # noqa: BLE001
            r = {"model": model, "windows": 1, "failed_windows": 1, "reasons": [type(e).__name__], "messages_total": len(ex["messages"]), "messages_read": 0, "candidates": []}
        out["chats"][ex["id"]] = r; print(f"{k} {ex['id']} {round(time.time() - t0)}s read {r['messages_read']}/{r['messages_total']} candidates {len(r['candidates'])}", file=sys.stderr, flush=True)
    Path(args[2]).write_text(json.dumps(out, indent=1)); return 0


if __name__ == "__main__": raise SystemExit(asyncio.run(main(sys.argv[1:])))
