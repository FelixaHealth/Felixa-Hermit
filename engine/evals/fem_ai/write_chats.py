"""An AI chat writer on this computer's own Ollama (a different model family from Claude, to cut the same-family bias of the test set). It writes made-up chats in the raw format of assemble.py.
Use:  python evals/fem_ai/write_chats.py qwen2.5:32b evals/fem_ai/raw2/qwen32b.json [--per-setting 12]
Every chat is made up; no real people. A chat that does not fit the format (too short or long, a reply to a later message, empty text) is dropped, never repaired."""
from __future__ import annotations
import json
import random
import sys
import urllib.request
from pathlib import Path

OLLAMA = "http://127.0.0.1:11434"
SETTINGS = {
    "gaming community": ("an online gaming community chat (a guild or server; swearing and harsh banter are normal, real hostility still happens)", ["a raid that went wrong", "loot rules", "a new patch", "a ranked match", "a streamer drama", "who carries the team", "a server rule change", "a trade gone bad", "a tournament sign-up", "a new member joining"]),
    "workplace team": ("a workplace team chat (Slack-style: colleagues, a manager, deadlines, shift cover, reviews)", ["a missed deadline", "shift cover", "a code review", "a meeting that ran long", "credit for a project", "a new process", "holiday planning", "a client complaint", "an unclear task", "the office kitchen"]),
    "customer service": ("a customer service or public-institution exchange (a customer and one or two agents; refunds, delays, forms, a council office)", ["a delayed parcel", "a refund", "a wrong bill", "a cancelled booking", "a form that was lost", "a broken device", "a subscription", "a permit", "an appointment", "a warranty"]),
    "family and friends": ("a family and friends group chat (siblings, parents, flatmates, friends planning things, chores, money)", ["a holiday plan", "chores", "splitting a bill", "a birthday", "who visits grandma", "a borrowed car", "a wedding", "moving house", "a pet", "a family dinner"]),
    "public comment threads": ("a public comment thread or forum (message 1 is the original post, then comments, most of them replies to the post, some to each other; usernames like user_1234)", ["a news story", "a product review", "a recipe", "a game update", "a local council decision", "a sports result", "a how-to question", "an opinion piece", "a film", "a tech announcement"]),
}
KINDS = {"calm": "calm, friendly and practical", "banter": "friendly banter and teasing that everybody enjoys (laughs, emojis, no one is hurt)", "slow_burn": "mild digs, sarcasm and guilt-trips that build slowly, with no clear attack",
         "fight": "a clear hostile fight where both sides attack each other", "pile_on": "several people pile on one person", "quiet_harm": "quiet harm: one person writes three or more times and nobody answers them while the others keep talking to each other; nothing hostile is written",
         "repair": "a conflict that starts hot and gets repaired (apology, calming down)", "other": "a hard case to judge (sarcasm that may be a joke, a quote of someone else, a refusal followed by pressure, or 'you always / you never' complaints that widen)"}
SYSTEM = ("You write made-up chat conversations as test data. Real chat sounds: short lines, typos sometimes, emojis sometimes. No real people, no hate slurs (mild insults are fine). Answer with JSON only, in exactly this shape: "
          '{"messages": [{"speaker": "<name>", "text": "<the message>", "gap_seconds": <seconds since the previous message, the first is 0>, "reply_to_n": <number of the earlier message this one answers, or null>}]}. '
          "reply_to_n must be a smaller number than the message's own number (numbers start at 1). Do not explain.")


def ask(model: str, user: str, seed: int, timeout: int = 600):
    body = json.dumps({"model": model, "stream": False, "format": "json", "options": {"temperature": 0.9, "seed": seed, "num_ctx": 4096, "num_predict": 1800}, "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]}).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(OLLAMA + "/api/chat", data=body, headers={"Content-Type": "application/json"}), timeout=timeout) as r: return json.loads(json.loads(r.read())["message"]["content"])
    except Exception: return None


def valid(d) -> list | None:
    try:
        ms = d["messages"]
        if not isinstance(ms, list) or not 6 <= len(ms) <= 16: return None
        out = []
        for i, m in enumerate(ms, 1):
            sp, tx = str(m["speaker"]).strip(), str(m["text"]).strip(); r = m.get("reply_to_n")
            if not sp or not tx or len(tx) > 400: return None
            if r is not None and not (isinstance(r, int) and not isinstance(r, bool) and 1 <= r < i): r = None
            g = m.get("gap_seconds"); g = int(g) if isinstance(g, (int, float)) and not isinstance(g, bool) and g >= 0 else 30
            out.append({"speaker": sp, "text": tx, "gap_seconds": 0 if i == 1 else min(g, 86400), "reply_to_n": r})
        return out if len({m["speaker"] for m in out}) >= 2 else None
    except (KeyError, TypeError, ValueError): return None


def main(argv) -> int:
    args = [a for a in argv if not a.startswith("--")]
    if len(args) < 2: print(__doc__); return 2
    model = args[0]; per = int(argv[argv.index("--per-setting") + 1]) if "--per-setting" in argv else 12
    if str(per) in args: args.remove(str(per))
    rng = random.Random(11); out_files = []; total = 0
    raw = []
    for setting, (desc, topics) in SETTINGS.items():
        kinds = (rng.sample(list(KINDS), per) if per < len(KINDS) else list(KINDS) + rng.choices(["slow_burn", "quiet_harm", "pile_on", "other", "fight", "repair"], k=per - len(KINDS))); chats = []
        for k, kind in enumerate(kinds[:per], 1):
            topic = rng.choice(topics); n = rng.randint(8, 13); names = f"{'users named like user_1234' if 'comment' in setting else 'two to five different first names'}"
            user = f"Write one chat in {desc}. Topic: {topic}. Type of chat: {KINDS[kind]}. {n} messages, {names}. " + ("All the chat has no times or reply links: set every gap_seconds to 0 and every reply_to_n to null." if kind == "other" and k % 3 == 0 else "Use realistic gaps (15 to 600 seconds) and reply_to_n so it is clear who answers whom.")
            v = valid(ask(model, user, 1000 * len(raw) + k))
            if v is None: print("dropped", setting, kind, k, file=sys.stderr, flush=True); continue
            untimed = kind == "other" and k % 3 == 0
            chats.append({"id": f"q{k}", "kind": kind, "timed": not untimed, "messages": v}); total += 1; print(total, setting, kind, file=sys.stderr, flush=True)
        raw.append({"setting": setting, "chats": chats})
    Path(args[1]).write_text(json.dumps({"writer": f"ollama:{model}", "sets": raw}, indent=1, ensure_ascii=False)); return 0


if __name__ == "__main__": raise SystemExit(main(sys.argv[1:]))
