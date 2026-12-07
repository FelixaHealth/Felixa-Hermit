"""Plain time estimates, before a run starts: "about 2 minutes for your chat".

The AI reads EVERY message that has something to read (greetings, thanks and very short replies are skipped), up to config.MAX_AI_MESSAGES in one run. A run is a number of calls:
  Screening   one call per reading window (about 13 messages), two per window of about 60 messages (the second look and the pattern pass: together about `second_look_per_message` seconds for each message
              read), one check call for each flag and pattern that is checked against the messages around it, and one call to rewrite the big picture
  In-depth    everything in Screening, plus a second independent read (windows of about 9 messages, wider context), a second second look and pattern pass over other windows, and a check call for every flag,
              pattern and hint that tries to prove it wrong
They run side by side (up to `config.ai_parallel(engine)` at a time). So the time is about

    FIXED + PER_MESSAGE x messages in scope  +  (reading windows x a + messages read x s x passes + check calls x k)  /  calls at once  x  OVERHEAD  +  c

with `messages read = min(MAX_AI_MESSAGES, the messages in scope that have something to read)` and `check calls = min(cap, CHECK_BASE + CHECK_PER_READ x messages read)`. a, s, k and c are the seconds in
CALL_SECONDS. They were measured with the real `claude` command and its hidden thinking switched off, three calls at a time, on SYNTHETIC chats (README, "Speed": Screening 47 s and In-depth 85 s for 350 messages, 104 s and 217 s for 1,050, 188 s for the most the AI reads in Screening). For Ollama they were measured once, with the real local qwen2.5:7b on the owner's Mac (README, "Speed": Screening 172 s and In-depth 426 s for the same 350
messages, one call at a time); a slower computer or a larger model takes longer, and the page says "about".

`for_chat` gives the numbers for both modes at once. `mode_options` gives them per engine for GET /api/options. `options_block` gives the parameters, for a page that wants to work the estimate out itself.
Nothing here reads a message or keeps anything."""
from __future__ import annotations
import math

from . import config

# (seconds for one reading window, seconds of second look and pattern pass per message read, seconds for the big-picture rewrite, seconds for one check call)
CALL_SECONDS: dict[tuple[str, str], tuple[float, float, float, float]] = {
    ("claude_cli", "haiku"): (1.95, 0.116, 2.3, 1.4), ("claude_cli", "sonnet"): (2.8, 0.19, 3.0, 2.2),
    ("anthropic", "claude-haiku-5-5"): (1.95, 0.116, 2.3, 1.4), ("anthropic", "claude-sonnet-5-5"): (2.8, 0.19, 3.0, 2.2),
    ("openai", "gpt-5-mini"): (2.8, 0.19, 3.0, 2.2), ("openai", "gpt-5"): (4.0, 0.26, 4.0, 3.0),          # NOT measured: OpenAI was never run for this table; these are Sonnet-like guesses, and the page says "about"
    ("codex_cli", "default"): (6.0, 0.35, 6.0, 5.0),          # NOT measured: the Codex login was never run for this table; the command starts afresh for each call, so these are slow guesses
    ("ollama", "default"): (3.8, 0.18, 3.0, 1.1),          # measured with qwen2.5:7b on the owner's Mac: Screening 3.1 s a window, 0.19 s a message, check 0.9 s; In-depth 4.3 s, 0.17 s, check 1.3 s (a guess of 6, 1.5, 20 and 12 before)
}
MESSAGES_PER_WINDOW = {"screening": 13.9, "in_depth": 13.9}         # messages in one reading window of the first read (measured 13.8 to 14.0; the reader never uses more than a window and a half of turns, so sparse picks fill a window less)
SECOND_READ_PER_WINDOW = 10.0                                        # messages in one window of the second read of In-depth (measured 10.0)
PASSES = {"screening": 1.0, "in_depth": 2.2}                         # how many times the second look and the pattern pass read each message (In-depth: two passes over smaller windows, measured 2.2 times the time of one)
CHECK_BASE = {"screening": 12.0, "in_depth": 24.0}                   # check calls even for a short chat (the patterns and flags of a few messages)
CHECK_PER_READ = {"screening": 0.025, "in_depth": 0.03}              # more check calls for each message read (the real number depends on how many findings there are: 26 and 33 for 350 messages, 30 and 34 for 1,050 of the made-up chat)
CHECK_CAP = {"screening": config.CHECK_MAX_FLAGS_SCREENING + config.CHECK_MAX_PATTERNS, "in_depth": config.CHECK_MAX_FLAGS + config.CHECK_MAX_PATTERNS + config.CHECK_MAX_HINTS}
PLAYABLE = 0.95                      # the share of the messages in scope the AI can choose from (greetings, thanks and very short replies are skipped), when the page cannot say exactly
FIXED_S = 4.0                        # starting the run, the first look, the last call of each pass and of the checks (the shortest AI run is several seconds, however short the chat)
PER_MESSAGE_S = 0.001                # the word rules read every message (twice: the first look, then the final result)
OVERHEAD = 1.0                       # calls do not fill every slot all the time (the last ones wait for each other); measured: the three slots stay full, so 1.0. The estimate runs 5 to 15 percent high on long chats (their checks are fewer than the formula says)
THINKING_SECONDS = {"screening": 0.0, "in_depth": 0.0}                # extra seconds for each check call when a thinking budget is on (see config.CHECK_THINKING_TOKENS)

LABELS = {"screening": "Screening", "in_depth": "In-depth"}
DESCRIPTIONS = {"screening": "Reads every message. Checks each finding once.", "in_depth": "Reads everything twice. Tries to prove each finding wrong."}
USE_WHEN = {"screening": "A precise first look at the whole chat.", "in_depth": "A slower second look for decisions that matter."}
EXAMPLE_SIZES = (100, 350, 1000, 2000)


def normalise_mode(mode: str | None) -> str:
    """The mode the app uses: the old names (quick, thorough) become screening and in_depth; nothing, or a name nobody knows, is the default (Screening)."""
    m = (mode or "").strip().lower()
    m = config.MODE_ALIASES.get(m, m)
    return m if m in config.MODES else config.DEFAULT_MODE


def known_model(engine_key: str, model: str | None) -> str:
    if engine_key in ("ollama", "codex_cli"): return "default"
    if engine_key == "claude_cli": return model if model in ("haiku", "sonnet") else "haiku"
    if engine_key == "openai": return model if (engine_key, model) in CALL_SECONDS else "gpt-5-mini"
    return model if (engine_key, model) in CALL_SECONDS else "claude-haiku-5-5"


def call_seconds(engine_key: str, model: str | None) -> tuple[float, float, float, float]:
    return CALL_SECONDS.get((engine_key, known_model(engine_key, model)), CALL_SECONDS[("claude_cli", "haiku")])


def reads(n: int, engine_key: str, mode: str, substantive: int | None = None) -> int:
    """How many messages the AI is expected to read for a chat of n messages in scope. `substantive` is the number of messages that have something to read, when it is known."""
    if engine_key == "rules": return 0
    have = substantive if substantive is not None else math.ceil(PLAYABLE * max(0, n))
    return min(config.MAX_AI_MESSAGES, max(0, have))


def check_calls(r: int, mode: str) -> float:
    return min(float(CHECK_CAP.get(mode, CHECK_CAP["screening"])), CHECK_BASE.get(mode, 4.0) + CHECK_PER_READ.get(mode, 0.08) * r) if r else 0.0


def seconds(n: int, engine_key: str, model: str | None, mode: str, substantive: int | None = None, tracks: int = 0, categories: bool = True, tracks_model: str | None = None, empathy: bool = False, tension: bool = False) -> float:
    """About how many seconds a run takes. `categories` False: no category is taken under consideration, so the AI reads only the Tracks (no reading, no second look, no checks, no big picture)."""
    mode = normalise_mode(mode)
    if engine_key == "rules": return 0.5 + 0.0005 * n
    if not categories: return FIXED_S + PER_MESSAGE_S * n + (track_work(n, engine_key, tracks, empathy, model, tracks_model) + tension_work(n, engine_key, model, tension)) / max(1, config.ai_parallel(engine_key)) * OVERHEAD
    r = reads(n, engine_key, mode, substantive); a, s, c, k = call_seconds(engine_key, model)
    windows = r / MESSAGES_PER_WINDOW[mode] + (r / SECOND_READ_PER_WINDOW if mode == "in_depth" else 0.0)
    work = windows * a + r * s * PASSES[mode] + check_calls(r, mode) * (k + THINKING_SECONDS[mode]) + track_work(n, engine_key, tracks, empathy, model, tracks_model) + tension_work(n, engine_key, model, tension)
    return FIXED_S + PER_MESSAGE_S * n + work / max(1, config.ai_parallel(engine_key)) * OVERHEAD + (c if r else 0.0)


def words(sec: float) -> str:
    """"a few seconds", "less than a minute", "about 1 minute", "about 3 minutes", "about 2 hours": plain words with "about"."""
    if sec < 8: return "a few seconds"
    if sec < 50: return "less than a minute"
    if sec < 90: return "about 1 minute"
    if sec < 3600: return f"about {max(2, int(sec / 60 + 0.5))} minutes"
    h = sec / 3600.0
    return "more than 2 hours" if h > 2.5 else ("about 1 hour" if h < 1.5 else "about 2 hours")


# ---- the Tracks pass (tracks_ai) --------------------------------------------------------------------------------------------------------------------------------------------------------------
# One call reads TRACK_MESSAGES messages (tracks_ai.WINDOW) of the chat, with the lines before it, and answers with one short entry for each message. The AI reads up to config.MAX_AI_MESSAGES messages in one run, the Tracks
# pass included. Seconds for one call of 30 messages, measured with the real `claude` command, three calls at once, on made-up chats (README, "Tracks"): Sonnet 4.5 s and Haiku 4.2 s on 1,416 messages (the numbers here); and the number of tracks hardly matters (Haiku at 20 messages: 3.0 s with one track ticked, 3.4 s with five). The Anthropic API is taken as the same (not measured), OpenAI is a guess, and the local
# engine is what the 32B model of the owner's Mac took (30.8 s a call, one at a time; a 7B model is faster).
TRACK_MESSAGES = 30.0
TRACK_SECONDS: dict[tuple[str, str], float] = {("claude_cli", "haiku"): 4.2, ("claude_cli", "sonnet"): 4.5, ("anthropic", "claude-haiku-5-5"): 4.2, ("anthropic", "claude-sonnet-5-5"): 4.5,
                                               ("openai", "gpt-5-mini"): 5.5, ("openai", "gpt-5"): 7.0, ("ollama", "default"): 31.0, ("codex_cli", "default"): 10.0}          # codex_cli: a guess, not measured
TRACK_CHARS_BASE = 2700                 # the instructions of a call with no track (2,200) and the fixed words around the chat (480): measured on 26 windows of made-up chats
TRACK_CHARS_PER_TRACK = 500             # what each ticked track adds to them (382 to 705, 493 on average)
TRACK_CHARS_PER_MESSAGE = 90            # one message and the lines shown around it: "[12] P1: " and the text (55 on average in the made-up chats, so more for longer ones), and a message is shown about 1.1 times (LEAD lines of context for each window of 30)
TRACK_OUTPUT_SHARE = 0.03               # the answers are numbers and keys, about 3 percent of what is sent


def track_model(engine_key: str, model: str | None, chosen: str | None = None) -> str | None:
    """The model the Tracks pass reads with: the one the person chose for it (`chosen`), else the stronger model of the model of the run (config.tracks_model). The local engine has one number for every model (TRACK_SECONDS "default", the 32B model), so its model does not matter here."""
    return chosen or config.tracks_model(engine_key, model)


def track_call_seconds(engine_key: str, model: str | None, chosen: str | None = None) -> float:
    """Seconds for one call of the Tracks pass. `model` is the model of the run and `chosen` the model the person picked for the Tracks (or None: the stronger model of the engine reads, and this is the time of that one)."""
    return TRACK_SECONDS.get((engine_key, known_model(engine_key, track_model(engine_key, model, chosen))), TRACK_SECONDS[("claude_cli", "haiku")])


def track_reads(n: int) -> int:
    """How many messages the Tracks pass is expected to read for a chat of n messages in scope: the messages that are not set aside, a contact line or a pasted block (about 97 percent), up to what the AI reads in one run."""
    return min(config.MAX_AI_MESSAGES, max(0, int(math.ceil(0.97 * max(0, n)))))


def track_calls(n: int, engine_key: str, tracks: int) -> float:
    return math.ceil(track_reads(n) / TRACK_MESSAGES) if (tracks and engine_key != "rules" and n > 0) else 0.0


def track_chars(n: int, engine_key: str, tracks: int) -> float:
    """Characters the Tracks pass sends in one whole run."""
    calls = track_calls(n, engine_key, tracks)
    return calls * (TRACK_CHARS_BASE + TRACK_CHARS_PER_TRACK * tracks) + track_reads(n) * TRACK_CHARS_PER_MESSAGE if calls else 0.0


# ---- the Empathy pass (empathy_ai) ---------------------------------------------------------------------------------------------------------------------------------------------------------
# Empathy is read by a pass of its own, not by the Tracks pass: windows of 30 messages (empathy_ai.WINDOW) with the model chosen for the Tracks, so one call takes the time of a Tracks call (TRACK_SECONDS; NOT measured for
# this prompt: there was no real model to ask) and its calls come on top of the Tracks pass over the other ticked tracks. `tracks` in the functions above and below is the number of OTHER tracks ticked (Empathy not counted).
EMPATHY_CHARS_BASE = 5900               # the instructions of a call (about 5,400 characters: empathy_ai.system_prompt) and the fixed words around the chat (480); tests/test_empathy_pipeline.py keeps this near the real length
EMPATHY_CHARS_PER_MESSAGE = TRACK_CHARS_PER_MESSAGE


def empathy_calls(n: int, engine_key: str, empathy: bool) -> float:
    return math.ceil(track_reads(n) / TRACK_MESSAGES) if (empathy and engine_key != "rules" and n > 0) else 0.0


def empathy_chars(n: int, engine_key: str, empathy: bool) -> float:
    """Characters the Empathy pass sends in one whole run."""
    calls = empathy_calls(n, engine_key, empathy)
    return calls * EMPATHY_CHARS_BASE + track_reads(n) * EMPATHY_CHARS_PER_MESSAGE if calls else 0.0


def others(tracks: int, empathy: bool) -> int:
    """The tracks the Tracks pass reads, from the number of tracks ticked (`tracks`) and whether Empathy is one of them."""
    return max(0, int(tracks) - 1) if (empathy and tracks) else int(tracks)


def track_work(n: int, engine_key: str, tracks: int, empathy: bool, model: str | None, chosen: str | None) -> float:
    """Seconds of calls, one after the other, of the Tracks pass and the Empathy pass together. `tracks` is the number of tracks ticked, Empathy included when `empathy` is true."""
    calls = track_calls(n, engine_key, others(tracks, empathy)) + empathy_calls(n, engine_key, empathy)
    return calls * track_call_seconds(engine_key, model, chosen)


# ---- the tension layer (tension_ai, only with the Hermit reader and the setting ON) ----------------------------------------------------------------------------------------------------------------------
# One more reading pass: windows of TENSION_MESSAGES messages (tension_ai.WINDOW) with the same dense answer as the other Hermit layers, so a call takes the time of a Tracks call (TRACK_SECONDS; NOT measured for this prompt). OFF: nothing is added.
TENSION_MESSAGES = 30.0
TENSION_CHARS_BASE = 3900               # the instructions of a call (tension_ai.system_prompt('v2'), the default when the layer is ON, about 3,450 characters; version 1 is about 2,800) and the fixed words around the chat (480); tests/test_tension_layer.py keeps this near the real length
TENSION_CHARS_PER_MESSAGE = TRACK_CHARS_PER_MESSAGE


def tension_calls(n: int, engine_key: str, tension: bool) -> float:
    """The calls of the tension layer: one for each window of TENSION_MESSAGES messages read. 0 when the layer is OFF or the engine is the word rules."""
    return math.ceil(track_reads(n) / TENSION_MESSAGES) if (tension and engine_key != "rules" and n > 0) else 0.0


def tension_chars(n: int, engine_key: str, tension: bool) -> float:
    calls = tension_calls(n, engine_key, tension)
    return calls * TENSION_CHARS_BASE + track_reads(n) * TENSION_CHARS_PER_MESSAGE if calls else 0.0


def tension_work(n: int, engine_key: str, model: str | None, tension: bool) -> float:
    """Seconds of calls, one after the other, of the tension layer (the model of the run reads it)."""
    return tension_calls(n, engine_key, tension) * TRACK_SECONDS.get((engine_key, known_model(engine_key, model)), TRACK_SECONDS[("claude_cli", "haiku")])


# ---- the price of one evaluation ----------------------------------------------------------------------------------------------------------------------------------------------------------
# US dollars per million tokens (input, output), from the price pages of the two companies (checked 2026-11-01; prices change). The Claude command uses the person's Claude login: its row is the same
# as the API price of the same model, which is what the run would cost, and the person's plan may cover it. The local Felixa PTB engine and the word rules are free.
PRICE_PER_MTOK: dict[tuple[str, str], tuple[float, float]] = {
    ("claude_cli", "haiku"): (0.10, 0.50), ("claude_cli", "sonnet"): (2.00, 10.00),
    ("anthropic", "claude-haiku-5-5"): (0.10, 0.50), ("anthropic", "claude-sonnet-5-5"): (2.00, 10.00),
    ("openai", "gpt-5-mini"): (0.25, 2.00), ("openai", "gpt-5"): (1.25, 10.00),
}
# Characters sent to the model in one whole run, measured with a stand-in model that logs every prompt, on made-up chats of 100, 350 and 1,000 messages (messages read, characters sent): the lines between are straight.
INPUT_CHARS = {"screening": ((0, 0), (100, 174_856), (350, 495_213), (1000, 1_124_224), (2000, 2_240_000)),
               "in_depth": ((0, 0), (100, 349_839), (350, 1_059_502), (1000, 2_550_573), (2000, 5_100_000))}
OUTPUT_SHARE = 0.05                     # the answers are about 5 percent of what is sent (JSON of a few lines for each window and each check)
CHARS_PER_TOKEN = 3.8
OPENAI_REASONING_EXTRA = 1.0            # reasoning is switched to "minimal" in the request, so no hidden extra output is counted


def input_chars(r: int, mode: str) -> float:
    pts = INPUT_CHARS.get(mode, INPUT_CHARS["screening"])
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if r <= x1: return y0 + (y1 - y0) * (max(0, r) - x0) / (x1 - x0)
    return pts[-1][1]


def cost(n: int, engine_key: str, model: str | None, mode: str, substantive: int | None = None, tracks: int = 0, tracks_model: str | None = None, empathy: bool = False, tension: bool = False) -> dict | None:
    """{usd, text}: about what one run costs for n messages in scope, or None for the word rules. Free for the local engine. `tracks`: how many tracks are ticked (the Tracks pass adds its own calls)."""
    if engine_key == "rules": return None
    if engine_key == "ollama": return {"usd": 0.0, "text": "free, on this computer"}
    mode = normalise_mode(mode); m = known_model(engine_key, model); price = PRICE_PER_MTOK.get((engine_key, m))
    if not price: return None
    chars = input_chars(reads(n, engine_key, mode, substantive), mode)
    tin = chars / CHARS_PER_TOKEN; tout = tin * OUTPUT_SHARE * OPENAI_REASONING_EXTRA
    usd = (tin * price[0] + tout * price[1]) / 1e6
    if tension:                                                                 # the tension layer is read by the model of the run
        tin_n = tension_chars(n, engine_key, tension) / CHARS_PER_TOKEN; usd += (tin_n * price[0] + tin_n * OUTPUT_SHARE * OPENAI_REASONING_EXTRA * price[1]) / 1e6
    tchars = track_chars(n, engine_key, others(tracks, empathy)) + empathy_chars(n, engine_key, empathy)
    if tchars:                                                                  # the Tracks pass is priced at the model that reads it (the stronger model of the engine), not at the model of the run
        tp = PRICE_PER_MTOK.get((engine_key, known_model(engine_key, track_model(engine_key, model, tracks_model)))) or price
        tin_t = tchars / CHARS_PER_TOKEN; tout_t = tin_t * TRACK_OUTPUT_SHARE * OPENAI_REASONING_EXTRA
        usd += (tin_t * tp[0] + tout_t * tp[1]) / 1e6
    text = "less than $0.01" if usd < 0.01 else (f"about ${usd:.2f}" if usd < 10 else f"about ${usd:.0f}")
    return {"usd": round(usd, 4), "text": text + (" at the price of the model; your Claude plan may cover it" if engine_key == "claude_cli" else "")}


# ---- the second look of the Hermit reader (hermit_look.py) ---------------------------------------------------------------------------------------------------------------------------------
# The hints and the AI pattern pass over the windows the Hermit reader marked: two calls for each window (the hints and the patterns, each with its instructions) plus a check call for each AI pattern. The seconds per message
# are those of the same two passes in CALL_SECONDS (`s`: seconds of second look and pattern pass per message shown); the instructions are 3,665 and 5,685 characters (hints.system_prompt, patterns_ai.system_prompt).
LOOK_SYSTEM_CHARS = 3665 + 5685
CHECK_CHARS = 2500                      # one check call: its instructions and the messages around the finding (about 2.5 thousand characters)


def look_seconds(shown: int, checks: int, engine_key: str, model: str | None) -> float:
    """About how many seconds the second look of the Hermit reader takes: `shown` messages in its windows and `checks` check calls, `config.ai_parallel` calls at a time."""
    _a, s, _c, k = call_seconds(engine_key, model)
    return (max(0, shown) * s + max(0, checks) * k) / max(1, config.ai_parallel(engine_key)) * OVERHEAD


def look_cost(chars: int, windows: int, checks: int, engine_key: str, model: str | None) -> dict | None:
    """{usd, text} for the second look of the Hermit reader, in the way `cost` prices a run: the chat of each window goes out twice (hints, patterns) with the instructions of each, and each check sends CHECK_CHARS.
    Free for the local engine, None for the word rules or a model with no price."""
    if engine_key == "rules": return None
    if engine_key == "ollama": return {"usd": 0.0, "text": "free, on this computer"}
    price = PRICE_PER_MTOK.get((engine_key, known_model(engine_key, model)))
    if not price: return None
    sent = 2 * max(0, chars) + max(0, windows) * LOOK_SYSTEM_CHARS + max(0, checks) * CHECK_CHARS
    tin = sent / CHARS_PER_TOKEN; tout = tin * OUTPUT_SHARE * OPENAI_REASONING_EXTRA
    usd = (tin * price[0] + tout * price[1]) / 1e6
    return {"usd": round(usd, 4), "text": "less than $0.01" if usd < 0.01 else f"about ${usd:.2f}"}


def one(n: int, engine_key: str, model: str | None, mode: str, substantive: int | None = None, tracks: int = 0, tracks_model: str | None = None, empathy: bool = False, tension: bool = False) -> dict:
    s = seconds(n, engine_key, model, mode, substantive, tracks, tracks_model=tracks_model, empathy=empathy, tension=tension); r = reads(n, engine_key, mode, substantive)
    return {"cost": cost(n, engine_key, model, mode, substantive, tracks, tracks_model, empathy, tension), "mode": mode, "ai_reads": r, "seconds": int(round(s)), "minutes": max(1, math.ceil(s / 60.0)), "text": words(s) + " for your chat", "first_results_seconds": max(1, int(math.ceil(0.5 + 2 * PER_MESSAGE_S * n)))}


def ai_limit(substantive: int) -> dict:
    """What to tell the person about the most messages the AI reads in one run. `over` is how many messages with something to read the run would NOT give to the AI. Nothing is skipped silently:
    the text says it, and the page can offer the latest 2,000 (`suggest`)."""
    cap = config.MAX_AI_MESSAGES; over = max(0, int(substantive) - cap)
    text = ""
    if over:
        text = (f"The AI reads up to {cap:,} messages in one run. This chat has about {substantive:,} that have something to read. "
                f"Choose the latest {cap:,} messages and the AI reads all of them. Otherwise it reads an even spread of the strongest {cap:,}, and the other {over:,} use the word rules only.")
    return {"max_messages": cap, "substantive": int(substantive), "over": over, "text": text, "suggest": {"volume": {"mode": "last", "n": cap}} if over else None}


def for_chat(n: int, engine_key: str, model: str | None = None, substantive: int | None = None, tracks: int = 0, tracks_model: str | None = None, empathy: bool = False, tension: bool = False) -> dict:
    """{messages_in_scope, engine, modes: {screening: {...}, in_depth: {...}}, ai_limit} for a chat of n messages in scope. The word rules have no modes: one entry under `rules`. `tracks`: how many tracks are ticked; with an AI
    engine they add the calls of the Tracks pass to the time and the price (the answer has `tracks` with the extra seconds and what the pass reads)."""
    sub = substantive if substantive is not None else math.ceil(PLAYABLE * max(0, n))
    if engine_key == "rules":
        s = seconds(n, "rules", None, config.DEFAULT_MODE)
        return {"messages_in_scope": n, "engine": engine_key, "modes": {}, "rules": {"seconds": int(round(s)), "text": words(s) + " for your chat"}, "ai_limit": ai_limit(sub)}
    out = {"messages_in_scope": n, "engine": engine_key, "modes": {m: one(n, engine_key, model, m, substantive, tracks, tracks_model, empathy, tension) for m in config.MODES}, "ai_limit": ai_limit(sub)}
    if tension: out["tension"] = {"calls": int(tension_calls(n, engine_key, tension)), "extra_seconds": int(round(tension_work(n, engine_key, model, tension) / max(1, config.ai_parallel(engine_key))))}
    if tracks: out["tracks"] = {"ticked": tracks, "model": track_model(engine_key, model, tracks_model), "reads": track_reads(n), "calls": int(math.ceil(track_calls(n, engine_key, others(tracks, empathy)) + empathy_calls(n, engine_key, empathy))), "extra_seconds": int(round(track_work(n, engine_key, tracks, empathy, model, tracks_model) / max(1, config.ai_parallel(engine_key))))}
    return out


def mode_options(engine_key: str, model: str | None = None) -> list[dict]:
    """The Screening and In-depth choices of one engine, for `GET /api/options` `engines[].modes`: {key, label, description, use_when, reads_up_to, max_messages, estimate_per_100_messages_seconds, by_model, examples}.
    `reads_up_to` is the most messages the AI reads in one run; `max_messages` is the number of messages in scope from which a longer chat takes no longer (the straight line seconds = per_100 x
    min(messages, max_messages) / 100 gives the same number as the estimate there); `examples` has the estimate for a chat of 100, 350, 1,000 and 2,000 messages. It is the estimate of the engine's default model;
    `by_model` has the others."""
    if engine_key == "rules": return []
    models = [m for k, m in CALL_SECONDS if k == engine_key]; out = []
    default = known_model(engine_key, model); cap = config.MAX_AI_MESSAGES; top = math.ceil(cap / PLAYABLE)
    for key in config.MODES:
        per = {m: round(100.0 * seconds(top, engine_key, m, key) / top, 1) for m in models}
        ex = [{"messages": size, "seconds": int(round(seconds(size, engine_key, default, key))), "text": words(seconds(size, engine_key, default, key)), "cost": cost(size, engine_key, default, key)} for size in EXAMPLE_SIZES]
        out.append({"key": key, "label": LABELS[key], "description": DESCRIPTIONS[key], "use_when": USE_WHEN[key], "reads_up_to": cap, "max_messages": top,
                    "estimate_per_100_messages_seconds": per.get(default, next(iter(per.values()))), "by_model": per, "examples": ex,
                    "free": engine_key == "ollama", "cost_points": {m: [[size, (cost(size, engine_key, m, key) or {}).get("usd")] for size in (0, 100, 350, 1000, 2000)] for m in models} if engine_key != "ollama" else {}})
    return out


def options_block() -> dict:
    """What GET /api/options says about depth and speed: the modes, the old names they replace, the most messages the AI reads, and the numbers of the estimate (see the module text for the formula). `tracks`, `empathy` and `price` hold what a page needs to work the Tracks pass, the Empathy pass and the price out the way `seconds` and `cost` do (web/js/live_estimate.js; tests/test_estimate_grid.py keeps the two the same)."""
    per_engine: dict[str, dict] = {}
    for key in ("claude_cli", "anthropic", "openai", "ollama"):
        per_engine[key] = {"calls_at_once": config.ai_parallel(key), "reads_up_to": config.MAX_AI_MESSAGES,
                           "seconds": {m: {"reading_window": a, "second_look_per_message": s, "big_picture": c, "check_call": k} for (kk, m), (a, s, c, k) in CALL_SECONDS.items() if kk == key}}
    tracks_block = {"messages_per_call": TRACK_MESSAGES, "seconds_per_call": {k: {m: v for (kk, m), v in TRACK_SECONDS.items() if kk == k} for k in ("claude_cli", "anthropic", "openai", "ollama")},
                    "chars": {"base": TRACK_CHARS_BASE, "per_track": TRACK_CHARS_PER_TRACK, "per_message": TRACK_CHARS_PER_MESSAGE}, "output_share": TRACK_OUTPUT_SHARE, "share_read": 0.97, "model": {k: dict(v) for k, v in config.TRACKS_MODEL.items()}}
    empathy_block = {"messages_per_call": TRACK_MESSAGES, "chars": {"base": EMPATHY_CHARS_BASE, "per_message": EMPATHY_CHARS_PER_MESSAGE}}       # Empathy has a pass of its own: one call reads TRACK_MESSAGES messages, with the model of the Tracks pass
    price_block = {"usd_per_million_tokens": {k: {m: list(v) for (kk, m), v in PRICE_PER_MTOK.items() if kk == k} for k in ("claude_cli", "anthropic", "openai")}, "chars_per_token": CHARS_PER_TOKEN,
                   "first_read_chars": {m: [list(p) for p in pts] for m, pts in INPUT_CHARS.items()}, "output_share": {"first_read": OUTPUT_SHARE * OPENAI_REASONING_EXTRA, "tracks": TRACK_OUTPUT_SHARE * OPENAI_REASONING_EXTRA}}          # what cost() uses, for a page that works the price out itself
    return {"default": config.DEFAULT_MODE, "api_default": config.API_DEFAULT_MODE, "aliases": dict(config.MODE_ALIASES), "max_ai_messages": config.MAX_AI_MESSAGES, "tracks": tracks_block, "empathy": empathy_block, "price": price_block,
            "options": [{"key": k, "label": LABELS[k], "description": DESCRIPTIONS[k], "use_when": USE_WHEN[k]} for k in config.MODES],
            "estimate": {"formula": "fixed + per_message x messages_in_scope + (reading_windows x reading_window + messages_read x second_look_per_message x passes + check_calls x check_call) / calls_at_once x overhead + big_picture",
                         "fixed_seconds": FIXED_S, "per_message_seconds": PER_MESSAGE_S, "overhead": OVERHEAD, "share_ai_can_read": PLAYABLE, "messages_per_reading_window": dict(MESSAGES_PER_WINDOW),
                         "messages_per_second_read_window": SECOND_READ_PER_WINDOW, "passes": dict(PASSES), "check_calls": {"base": dict(CHECK_BASE), "per_message_read": dict(CHECK_PER_READ), "cap": dict(CHECK_CAP)},
                         "engines": per_engine}}
