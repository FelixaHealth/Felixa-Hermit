"""Settings read from the environment on every call (so a .env loaded by run.sh or a test can change them). No secrets are stored here. The upload has no fixed size limit: see limits.py (the memory of this computer, and the optional PTB_MAX_UPLOAD_MB)."""
from __future__ import annotations
import os

MAX_JSON_BODY = 64 * 1024            # bytes allowed for the small JSON endpoints
MAX_MESSAGES = 20000                 # more than this: the latest 20,000 are kept; also the most the Volume step accepts
VOLUME_PRESETS = (10, 20, 50, 100, 200, 500)     # quick buttons next to the number box (the page adds "All")
MAX_TEXT_CHARS = 4000                # one message is cut to this many characters in memory
PREVIEW_N = 6
EVIDENCE_CHARS = 240
EXPIRY_SECONDS = 60 * 60             # an upload is kept this long; a finished result this long after it was finished
MAX_STORED_UPLOADS = 20
MAX_STORED_JOBS = 40
RUNNING_MAX_SECONDS = 6 * 60 * 60    # a run that is still going is never dropped for its age before this (a run that takes more than six hours is stuck)

# The AI is always thorough: it reads EVERY message that has something to read (greetings, thanks and very short replies are skipped), up to MAX_AI_MESSAGES in one run. Above that the Volume step and the
# estimate say so plainly and suggest the latest 2,000; a run that still gets more reads an even spread of the strongest 2,000 and the notes say exactly how many it read. Nothing is skipped silently.
MAX_AI_MESSAGES = 2000

# Two analysis depths. Both are precise. Screening: read every message, find flags, patterns and hints, then check each flag and pattern once against the messages around it. In-depth: everything in
# Screening, plus a second independent read of every window with wider context, a check that tries to REFUTE every flag, hint and pattern, and a final consistency pass.
# The old names "quick" and "thorough" are still accepted from old clients (MODE_ALIASES).
MODES = ("screening", "in_depth")
DEFAULT_MODE = "screening"           # what the page preselects, and what a request without engine.mode gets
API_DEFAULT_MODE = DEFAULT_MODE
MODE_ALIASES = {"quick": "screening", "thorough": "in_depth"}

OLLAMA_DEFAULT = "http://127.0.0.1:11434"
OLLAMA_DEFAULT_MODEL = "qwen2.5:7b"
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"
ANTHROPIC_DEFAULT_MODEL = "claude-haiku-5-5"
ANTHROPIC_MODELS = (("claude-haiku-5-5", "Haiku 5.5 (fast, cheap)"), ("claude-sonnet-5-5", "Sonnet 5.5"))
ANTHROPIC_MAX_TOKENS = 1024
OPENAI_URL = "https://api.openai.com/v1/chat/completions"
OPENAI_DEFAULT_MODEL = "gpt-5-mini"
OPENAI_MODELS = (("gpt-5-mini", "GPT-5 mini (fast, cheap)"), ("gpt-5", "GPT-5"))
OPENAI_MAX_TOKENS = 1024

# Claude (testing only): the local `claude` command, signed in with the person's own Claude login. No key. Aliases the command accepts as --model.
CLAUDE_CLI_MODELS = (("haiku", "Haiku (fast, default)"), ("sonnet", "Sonnet"))
CLAUDE_CLI_DEFAULT_MODEL = "haiku"
CLAUDE_CLI_TIMEOUT = 120.0           # seconds for one call

# OpenAI login (testing only): the local `codex` command (OpenAI Codex), signed in with the person's own ChatGPT account. No key. "default" leaves the model to Codex (PTB_CODEX_MODEL names one), so no model name can go out of date.
CODEX_CLI_MODELS = (("default", "ChatGPT default model"), ("gpt-4o", "GPT-4o"), ("gpt-4o-mini", "GPT-4o mini (cheaper, faster)"))
CODEX_CLI_DEFAULT_MODEL = "default"
CODEX_CLI_TIMEOUT = 150.0            # seconds for one call: the command starts afresh each time

# The model that reads the Tracks: the stronger model of the engine, whatever model the person chose for the rest of the run. The owner said yes to this on 2026-11-02 (HANDOFF, section 8, item 12): Sonnet reads the tracks better
# than Haiku (F1 0.80 against 0.76 on the final set, 0.82 against 0.73 on the development chats; README, "Tracks"). The table maps the weaker model of an engine to its stronger one. A model that is not in it (the stronger one itself, or
# an id typed on the Anthropic route) stays as chosen: the Tracks never read with a weaker model than the run. The local engine has no fixed name: callers.tracks_model picks from what is installed.
TRACKS_MODEL = {"claude_cli": {"haiku": "sonnet"}, "anthropic": {"claude-haiku-5-5": "claude-sonnet-5-5"}, "openai": {"gpt-5-mini": "gpt-5"}}
DEFAULT_MODELS = {"codex_cli": CODEX_CLI_DEFAULT_MODEL, "claude_cli": CLAUDE_CLI_DEFAULT_MODEL, "anthropic": ANTHROPIC_DEFAULT_MODEL, "openai": OPENAI_DEFAULT_MODEL, "ollama": OLLAMA_DEFAULT_MODEL}


def tracks_model(engine_key: str, model: str | None) -> str | None:
    """The model the Tracks pass reads with on a cloud engine: the stronger one of the model chosen (no model chosen means the engine's default). The word rules and the local engine have no table (callers.tracks_model)."""
    table = TRACKS_MODEL.get(engine_key)
    if table is None: return model
    chosen = model or DEFAULT_MODELS.get(engine_key)
    return table.get(chosen, chosen)


def model_label(engine_key: str, model: str | None) -> str:
    """The short name of a model for a sentence: "Sonnet", "Haiku", "Sonnet 5.5", "GPT-5", and the id itself for a local model ("qwen2.5:32b")."""
    table = {"codex_cli": CODEX_CLI_MODELS, "claude_cli": CLAUDE_CLI_MODELS, "anthropic": ANTHROPIC_MODELS, "openai": OPENAI_MODELS}.get(engine_key, ())
    for key, label in table:
        if key == model: return label.split(" (")[0]
    return str(model or "")

CHAT_MAX_MESSAGE = 1000              # characters in one chat message
CHAT_MAX_HISTORY = 10                # earlier turns kept
CHAT_MAX_TURN = 1500                 # characters in one earlier turn
CHAT_MAX_EXCERPTS = 12               # evidence excerpts a model may be sent, at most
CHAT_EXCERPT_CHARS = 200
CHAT_PER_MINUTE = 20                 # chat requests per minute, all callers together (this is a one-person local app)


def ollama_url() -> str:
    return (os.getenv("OLLAMA_URL") or OLLAMA_DEFAULT).strip().rstrip("/")


def escalation_engine() -> str:
    """Which engine's stages the app shows (step H): "fem" (the default: FEM's stages in the Core's shape; the Core's own answer is kept beside it) or "core" (PTB_ESCALATION_ENGINE=core). Owner decision 2026-11-15: the Core is never removed. The default moved to FEM on 2026-11-16 after the tests of docs/FEM_VS_CORE_TEST_PLAN.md (criteria 1, 3, 4, 5 met; criterion 2 no clear winner)."""
    return "core" if (os.getenv("PTB_ESCALATION_ENGINE") or "fem").strip().lower() == "core" else "fem"


def tension_layer(chosen: bool | None = None) -> bool:
    """The tension layer (tension_ai.py and felixa_fem/tension.py: the owner's new definition of T, 2026-12-01). OFF by default. `chosen` is the setting of the request (engine.tension_layer): True or False wins; None asks the environment
    (PTB_TENSION_LAYER=1, true, yes or on). OFF changes nothing: no extra call, no extra note, no other T."""
    if isinstance(chosen, bool): return chosen
    return (os.getenv("PTB_TENSION_LAYER") or "").strip().lower() in ("1", "true", "yes", "on")


def tension_indicators(chosen: list | tuple | None = None) -> list | None:
    """The action indicators of the tension layer that are switched on (engine.tension_indicators: a list of codes such as ["TA-1", "TA-9"]). None: the five of the spec's section 3 (felixa_fem/actions.DEFAULT_OPTIONS). A list wins; left out, PTB_TENSION_INDICATORS
    (comma separated codes) is asked. Only read when the tension layer is ON: with the layer OFF nothing here is used."""
    if isinstance(chosen, (list, tuple)): return [str(x) for x in chosen]
    env = (os.getenv("PTB_TENSION_INDICATORS") or "").strip()
    return [x.strip() for x in env.split(",") if x.strip()] if env else None


def _switch(chosen: bool | None, name: str) -> bool:
    if isinstance(chosen, bool): return chosen
    return (os.getenv(name) or "").strip().lower() in ("1", "true", "yes", "on")


def banter_guard(chosen: bool | None = None) -> bool:
    """The escalation prompt with the banter guard (escalation_ai.system_prompt(banter_guard=True)). OFF by default: the default prompt is not changed. `chosen` is engine.banter_guard; left out, PTB_BANTER_GUARD=1 asks. Needs the Hermit reader."""
    return _switch(chosen, "PTB_BANTER_GUARD")


def spam_not_attack(chosen: bool | None = None) -> bool:
    """The escalation prompt that says repetition and pings with no insult, blame or threat are not an attack. OFF by default (engine.spam_not_attack, PTB_SPAM_NOT_ATTACK). Needs the Hermit reader."""
    return _switch(chosen, "PTB_SPAM_NOT_ATTACK")


def who_presses(chosen: bool | None = None) -> bool:
    """Pressure is by the person who asks again after a no (the wording of ESC-04 and BND in the escalation prompt, and the guard felixa_fem/refusals.guard_pressure over the candidates). OFF by default (engine.who_presses, PTB_WHO_PRESSES). Needs the Hermit reader."""
    return _switch(chosen, "PTB_WHO_PRESSES")


MODEL_V2_PARTS = ("prompt", "threat", "pursuit", "delay", "quiet")          # the five parts of the option `model_v2` (docs/MODEL_V2_PRACTICE.md); each can be asked for alone with `model_v2_parts`


def model_v2(chosen: bool | None = None) -> bool:
    """The reading of the finalised Felixa Escalation Model (docs/FEM_THEORETICAL_MODEL.md, sections 2 to 5 and 10): the escalation prompt covers asking again after a request for space and an announced pause, the kind of I (image or freedom) is reported,
    a threat alone does not raise the stage, pursuit after a no or a request for space is I and check-ins in a pair can place T, the delay rule carries tension over any gap, and the quiet track has its four forms (exclusion, withdrawal, push and pull, calming pause).
    OFF by default: with it OFF the result is the old one exactly. `chosen` is engine.model_v2; left out, PTB_MODEL_V2=1 asks. Needs the Hermit reader."""
    return _switch(chosen, "PTB_MODEL_V2")


def first_look_enabled() -> bool:
    """The early word-rules result sent while the AI is still reading. Off: every result a person gets is the AI's."""
    return os.environ.get("PTB_FIRST_LOOK") == "1"


def phantom_enabled(chosen: bool | None = None) -> bool:
    """The Phantom engine (engine.family "phantom" or "both": the sealed copy of the Phantom app in engine/phantom/, run by engine/phantom_bridge/). OFF by default: a request for it is then refused and nothing else changes.
    `chosen` is a test's own choice; left out, HERMIT_PHANTOM=1 (true, yes or on) switches it on."""
    return _switch(chosen, "HERMIT_PHANTOM")


def model_v2_parts(chosen: list | tuple | None = None) -> tuple[str, ...]:
    """Which parts of `model_v2` are switched on (only read when model_v2 is ON). None or an empty list: all five. A list wins; left out, PTB_MODEL_V2_PARTS (comma separated names) is asked. A name that does not exist is dropped."""
    names = [str(x).strip().lower() for x in chosen] if isinstance(chosen, (list, tuple)) else [x.strip().lower() for x in (os.getenv("PTB_MODEL_V2_PARTS") or "").split(",") if x.strip()]
    keep = tuple(p for p in MODEL_V2_PARTS if p in names)
    return keep or MODEL_V2_PARTS


def action_fixes(chosen: bool | None = None) -> bool:
    """The fixes of the action indicators: TA-1 leaves out polite closers and thanks and needs a bid for a curt word, TA-6 has a fixed refusal reader, an apology does not cancel a weak indicator. OFF by default (engine.action_fixes, PTB_ACTION_FIXES). Only used when the tension layer is ON."""
    return _switch(chosen, "PTB_ACTION_FIXES")


def tension_prompt(chosen: str | None = None) -> str:
    """Which instructions the tension layer reads with: "v1" (the first prompt, docs/T_COMPLETE_WRITEUP.md 14B) or "v2" (14C: the baseline guard and exact signs). When the layer is ON and nothing is chosen the answer is "v2"; the layer OFF never reads it.
    `chosen` is engine.tension_prompt; left out, PTB_TENSION_PROMPT is asked."""
    for v in (chosen, (os.getenv("PTB_TENSION_PROMPT") or "").strip().lower()):
        if v in ("v1", "v2"): return v
    return "v2"


def env_key() -> str:
    return (os.getenv("ANTHROPIC_API_KEY") or "").strip()


def env_openai_key() -> str:
    return (os.getenv("OPENAI_API_KEY") or "").strip()


def ai_parallel(engine_key: str) -> int:
    """Calls at the same time for one run. Ollama: 1, or 2 when PTB_OLLAMA_PARALLEL=2 (its server must be set up for that, or the second call only waits)."""
    if engine_key == "ollama": return 2 if (os.getenv("PTB_OLLAMA_PARALLEL") or "").strip() == "2" else 1
    return AI_PARALLEL.get(engine_key, 1)


def codex_cli_path() -> str | None:
    """The `codex` command on PATH (PTB_CODEX_BIN may name another), or None."""
    import shutil
    return shutil.which((os.getenv("PTB_CODEX_BIN") or "codex").strip() or "codex")


def claude_cli_path() -> str | None:
    """The `claude` command on PATH (PTB_CLAUDE_BIN may name another), or None."""
    import shutil
    return shutil.which((os.getenv("PTB_CLAUDE_BIN") or "claude").strip() or "claude")


# The AI reads the chat window by window. All windows of a run (reading, second look, patterns) are queued together and run side by side, up to this many calls at once for one run. The local Ollama is
# asked one call at a time unless PTB_OLLAMA_PARALLEL=2 says its server can take two. CLI_GLOBAL_SLOTS is the most `claude` processes alive at once in the whole server, whatever the number of runs.
AI_PARALLEL = {"codex_cli": 3, "claude_cli": 3, "anthropic": 3, "openai": 3, "ollama": 1}
CLI_GLOBAL_SLOTS = 3
STOP_LOOK_SECONDS = 0.2              # a call that waits (for one of those places, or for an answer over the network) looks up this often to see whether its run was stopped
AI_BATCH_TURNS = 14                  # messages in one reading window: one call each (they used to be 4 windows per batch, one after the other)
CONTEXT_BEFORE = 2                   # messages shown before each chosen one, as context only
SECOND_LOOK_CHARS = {"codex_cli": 14000, "claude_cli": 14000, "anthropic": 14000, "openai": 14000, "ollama": 9000}      # most characters of chat in one window of the second look and the pattern pass

# Hints (the AI second look)
HINT_WINDOW = 60                     # messages in one window of the second look
HINT_MAX_RUN = 12                    # observations kept per run
HINT_MAX_PER_CATEGORY = 2            # per category and window
HINT_SHOWN = 8                       # shown on the page
HINT_SENTENCE_CHARS = 240
HINT_COUNTER_CHARS = 200
HINT_MAX_EVIDENCE = 6                # message numbers in one observation

# The second look of the Hermit AI reader (hermit_look.py): the hints and the AI pattern pass run only over the messages the reader marked (tension, escalation, a Toxic or High Risk match, a message inside a pattern the word rules found).
# Every window is two calls (hints and patterns), so these two numbers are the cost cap of the pass: the windows with the most marked messages are kept, the rest are not read and the result says so.
HERMIT_LOOK_MAX_WINDOWS = 6          # windows of the second look in one Hermit run (up to 12 calls, plus the checks of the patterns the AI named)
HERMIT_LOOK_MAX_MESSAGES = 360       # marked messages given to the second look in one run (six windows of HINT_WINDOW)

BURST_COLLAPSE_SECONDS = 120.0       # messages from one speaker within this many seconds of each other are one turn for the pattern engine (typing in pieces)

# The second independent read of In-depth: other windows (the first one is short, so its boundaries fall in other places than the first read's) and wider context (the first read shows 3 earlier messages).
SECOND_READ_FIRST = 5                # labelled messages in the first window of the second read
SECOND_READ_WINDOW = 10              # labelled messages in one window of the second read
SECOND_READ_CONTEXT = 6              # earlier messages shown as context in the second read
SECOND_LOOK_WINDOW_2 = 40            # chosen messages in one window of the second pass of the second look and the pattern pass (In-depth)
SECOND_LOOK_FIRST_2 = 20             # chosen messages in the first window of that second pass (so the boundaries move)
SECOND_LOOK_CONTEXT_2 = 6            # earlier messages shown before each window of that second pass

# The check of each finding against the messages around it (verify.py). Screening checks each flag and pattern once. In-depth tries to prove every flag, hint and pattern wrong, with more of the
# neighbouring messages. At most this many are checked in one run; an item that is not checked says so (nothing is skipped silently).
CHECK_NEIGHBOURS = {"screening": 3, "in_depth": 6}         # messages shown before and after the messages a finding is about
CHECK_MAX_FLAGS_SCREENING = 80
CHECK_MAX_FLAGS = 120
CHECK_MAX_PATTERNS = 16
CHECK_MAX_HINTS = 12
CHECK_EVIDENCE = 6                   # messages a finding is about that are shown, at most
CHECK_CHARS = {"screening": 3000, "in_depth": 5000}        # most characters of chat in one check call
CHECK_MESSAGE_CHARS = 280            # one message is cut to this many characters in a check call
CHECK_THINKING_TOKENS = {"screening": 0, "in_depth": 0}    # the model's hidden thinking budget for a check call (0 = off; MAX_THINKING_TOKENS=0 made a reading call 30 times faster, see README "Speed")


# Two Apple programs that come with every Mac can read what Python cannot: /usr/bin/bsdtar (RAR archives) and /usr/bin/textutil (old Word .doc files). Each is started with the file on its standard input, with an empty
# environment, in a folder that holds nothing, inside a sandbox that may not write a file or reach the network (helpers.py). The owner asked for "all kinds of files", so this is ON. PTB_HELPER_PROGRAMS=0 switches both
# off (RAR and .doc get the plain refusal they had before). A test sets HELPER_PROGRAMS to True or False; None means "ask the environment".
HELPER_PROGRAMS: bool | None = None


def helper_programs() -> bool:
    """May the server start the two system programs above? Default yes; PTB_HELPER_PROGRAMS=0 (or false, no, off) says no."""
    if HELPER_PROGRAMS is not None: return HELPER_PROGRAMS
    return (os.getenv("PTB_HELPER_PROGRAMS") or "1").strip().lower() not in ("0", "false", "no", "off")


def master_url() -> str | None:
    """The one address of the Hermit master (PTB_MASTER_URL) that the app may send chats to when the person has agreed, as an origin (scheme and host, no path). Only https, or http for this computer (127.0.0.1 or localhost), is accepted; anything else counts as not set. Unset: None, and nothing about contributing changes."""
    from urllib.parse import urlsplit
    raw = (os.getenv("PTB_MASTER_URL") or "").strip()
    if not raw: return None
    try: u = urlsplit(raw); host = u.hostname or ""; port = u.port
    except ValueError: return None
    local = host in ("127.0.0.1", "localhost")
    if u.scheme != "https" and not (u.scheme == "http" and local): return None
    if not host or u.username or u.password: return None
    return f"{u.scheme}://{'[' + host + ']' if ':' in host else host}" + (f":{port}" if port else "")
