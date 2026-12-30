"""The two model callers the engine's reader can be handed, plus the lists the options endpoint shows.

Interface (what ptb_reader.read_window expects of `call`): async (system, user, model, json_schema) -> (answer_text, {"done_reason", "prompt_tokens", "eval_tokens"}); an exception means one failed window.
  OllamaCaller      POST {OLLAMA_URL}/api/chat, format "json", temperature 0, fixed seed, bounded timeouts. Only the machine's own Ollama is accepted unless PTB_ALLOW_REMOTE_OLLAMA=1.
  AnthropicCaller   POST https://api.anthropic.com/v1/messages with the user's own key; the JSON shape is in the prompt. Needs consent and a key (checked by the caller of this module).
  ClaudeCliCaller   (testing only) the local `claude` command with the person's own login: no key. Same interface. Live child processes are tracked and killed on timeout, cancel and server stop.
Stop: `cancel()` (all three callers) is what the person's Stop does. From then on the caller starts no call (LlmError "cancelled", which is FATAL, so the rest of a run is not tried), and a `claude` child that is
running, or that is just being started, is killed. A call whose task is cancelled (its time ran out) stops itself only.
None of them logs or keeps a key or any text. Failures raise LlmError(code) with a short code only; `last_error` on the caller remembers the last code so the run can say what happened in plain words.
A model that only gives the question back (it repeats the instructions, or sends an example answer from the instructions word for word) has not answered. The three callers hand such an answer back as no text, with
done_reason "copy", so the reader and the checks see an answer that cannot be used (never an answer that says something); `ask_json` does the same for a caller that does not. The `claude` child runs in its own
process group: Stop, the time limit, a server stop and a too long answer end it AND everything it started (nothing keeps the output pipe open), and it is waited for, so no defunct child is left. Its answer is read
in pieces and is cut off at MAX_ANSWER_BYTES.
Reading an answer takes a bounded time whatever it holds: a code fence is cut off with string methods (the regular expressions that did it were cubic in a run of blank space after the fence), an answer is scanned
once, only as far as _SCAN_CHARS, and the JSON decoding spent on openings that fail is capped (_SCAN_WORK). No regular expression in this module can take longer than a pass or two over the text."""
from __future__ import annotations
import asyncio, functools, itertools, json, os, re, selectors, signal, subprocess, tempfile, threading, time
from typing import Callable
from urllib.parse import urlsplit

import httpx

from . import config, mask, secrets_mem

_TRANSPORT: httpx.AsyncBaseTransport | None = None            # tests put an httpx.MockTransport here; None is the real network
_SYNC_TRANSPORT: httpx.BaseTransport | None = None
_LOCAL = frozenset({"127.0.0.1", "::1", "localhost"})

PLAIN = {
    "anthropic_key_rejected": "Anthropic did not accept your API key. Check it and try again.",
    "anthropic_forbidden": "Anthropic said no for this key. Check that the key can use this model.",
    "anthropic_model_not_found": "Anthropic does not know that model.",
    "anthropic_rate_limited": "Anthropic is slowing requests down. Wait a minute and try again.",
    "anthropic_overloaded": "Anthropic is busy right now. Try again in a moment.",
    "anthropic_billing": "Anthropic did not run the request. Check the credit on your account.",
    "anthropic_unreachable": "Anthropic could not be reached. Check your internet connection.",
    "anthropic_timeout": "Anthropic took too long to answer.",
    "anthropic_error": "Anthropic could not read this text just now.",
    "anthropic_answer": "Anthropic gave an answer we could not use.",
    "openai_key_rejected": "OpenAI did not accept your API key. Check it and try again.",
    "openai_forbidden": "OpenAI said no for this key. Check that the key can use this model.",
    "openai_model_not_found": "OpenAI does not know that model.",
    "openai_rate_limited": "OpenAI is slowing requests down. Wait a minute and try again.",
    "openai_overloaded": "OpenAI is busy right now. Try again in a moment.",
    "openai_billing": "OpenAI did not run the request. Check the credit on your account.",
    "openai_unreachable": "OpenAI could not be reached. Check your internet connection.",
    "openai_timeout": "OpenAI took too long to answer.",
    "openai_error": "OpenAI could not read this text just now.",
    "openai_answer": "OpenAI gave an answer we could not use.",
    "claude_cli_missing": "The Claude command was not found on this computer.",
    "claude_cli_login": "Claude is not signed in on this computer. Open a terminal, type claude and sign in.",
    "claude_cli_limit": "Claude has reached its usage limit. Wait a while and try again.",
    "claude_cli_billing": "Claude did not run the request. Check the credit on your account.",
    "claude_cli_slow": "Claude is busy or slowing requests down. Wait a minute and try again.",
    "claude_cli_timeout": "Claude took too long to answer.",
    "claude_cli_error": "Claude could not read this text just now.",
    "claude_cli_answer": "Claude gave an answer we could not use.",
    "codex_cli_missing": "The Codex command was not found on this computer.",
    "codex_cli_login": "OpenAI is not signed in on this computer. Open a terminal, type codex login and sign in with ChatGPT.",
    "codex_cli_limit": "Your ChatGPT plan has reached its usage limit. Wait a while and try again.",
    "codex_cli_billing": "Codex did not run the request. Check the credit on your account.",
    "codex_cli_slow": "OpenAI is busy or slowing requests down. Wait a minute and try again.",
    "codex_cli_timeout": "Codex took too long to answer.",
    "codex_cli_error": "Codex could not read this text just now.",
    "codex_cli_answer": "Codex gave an answer we could not use.",
    "ollama_unreachable": "The local AI (Ollama) could not be reached.",
    "ollama_timeout": "The local AI took too long to answer. Try a smaller model, fewer messages or the word rules.",
    "ollama_remote": "Ollama is set to another computer. Only the Ollama on this computer is allowed.",
    "ollama_model_missing": "That model is not in Ollama.",
    "ollama_error": "The local AI could not read this text just now.",
    "ollama_answer": "The local AI gave an answer we could not use.",
    "cancelled": "The run was stopped.",
}
# FATAL: the same fault will meet every later call of the run (no login, no such model, no key, no credit, the plan's usage limit used up, Stop), so the rest of the run is not tried. NOT in it: a rate limit or a busy
# service ("claude_cli_slow", "anthropic_rate_limited", "anthropic_overloaded"): one call was turned away, the next one may not be, so that call fails alone and the other windows go on (a pass that fails three
# times in a row with none worked is still given up: ai_run.BREAKER).
FATAL = frozenset({"anthropic_key_rejected", "anthropic_forbidden", "anthropic_model_not_found", "anthropic_billing", "openai_key_rejected", "openai_forbidden", "openai_model_not_found", "openai_billing", "ollama_remote", "ollama_model_missing", "claude_cli_missing", "claude_cli_login", "claude_cli_limit", "claude_cli_billing", "codex_cli_missing", "codex_cli_login", "codex_cli_limit", "codex_cli_billing", "cancelled"})



def _outgoing(caller, text: str) -> str:
    """What may leave this computer: emails, phones, links and addresses are masked always; names inside the messages too (caller.incognito, made by incognito.build for every run and chat; the Incognito tick was removed 2026-11-18)."""
    text = mask.mask_text(text)
    hide = getattr(caller, "incognito", None)
    return hide(text) if hide else text

class LlmError(Exception):
    def __init__(self, code: str):
        super().__init__(code); self.code = code


def plain(code: str) -> str:
    return PLAIN.get(code, "The AI could not be used.")


def _refuse_if_stopped(caller) -> None:
    """A caller that was stopped (the person pressed Stop) starts nothing new."""
    if caller._cancelled.is_set(): caller.last_error = "cancelled"; raise LlmError("cancelled")


class _Answer:
    """What `_post` hands back: the status and the body (at most MAX_ANSWER_BYTES) of an answer, with the one method of `httpx.Response` the callers use."""
    __slots__ = ("status_code", "body")

    def __init__(self, status_code: int, body: bytes): self.status_code, self.body = status_code, body

    def json(self):
        return json.loads(self.body)                                                                  # ValueError (JSONDecodeError, UnicodeDecodeError) for a body that is no JSON, as `httpx.Response.json` raises


async def _read_capped(client: httpx.AsyncClient, url: str, kw: dict) -> _Answer:
    """POST and read the answer in pieces, no more than MAX_ANSWER_BYTES of it (then `_TooBig`, and the connection is dropped): the `claude` path stops at the same size. `client.post` read the whole body into
    memory first, so a server (or anything that answers on the Ollama port) that sent 100 MB took the process to about 1 GB, which did not go back. The body is the decoded one (a gzip bomb is stopped at the same size)."""
    async with client.stream("POST", url, **kw) as r:
        body = bytearray()
        async for chunk in r.aiter_bytes():
            body += chunk
            if len(body) > MAX_ANSWER_BYTES: raise _TooBig()
        return _Answer(r.status_code, bytes(body))


async def _post(caller, client: httpx.AsyncClient, url: str, **kw) -> _Answer:
    """A POST whose answer is read up to MAX_ANSWER_BYTES (`_read_capped`; `_TooBig` past it), but a Stop (`caller.cancel()`, which comes from another thread) ends the wait within STOP_LOOK_SECONDS and drops the
    connection, so a long answer is not waited for. Any other failure is the one the request raised."""
    req = asyncio.ensure_future(_read_capped(client, url, kw))
    try:
        while True:
            done, _ = await asyncio.wait({req}, timeout=config.STOP_LOOK_SECONDS)
            if done: return req.result()
            if caller._cancelled.is_set(): caller.last_error = "cancelled"; raise LlmError("cancelled")
    finally:
        if not req.done(): req.cancel()


# ---- Ollama ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

def ollama_base() -> str:
    url = config.ollama_url()
    if os.getenv("PTB_ALLOW_REMOTE_OLLAMA", "").strip() == "1": return url
    try:
        p = urlsplit(url); ok = p.scheme in ("http", "https") and (p.hostname or "").lower() in _LOCAL
    except ValueError: ok = False
    if not ok: raise LlmError("ollama_remote")
    return url


def ollama_models() -> list[dict] | None:
    """Models installed in the local Ollama as [{id,label,size_gb}], or None when Ollama does not answer. Short timeout; never raises."""
    try:
        with httpx.Client(timeout=httpx.Timeout(1.5, connect=0.8), transport=_SYNC_TRANSPORT, trust_env=False) as c:
            with c.stream("GET", ollama_base() + "/api/tags") as r:                          # read in pieces, no more than MAX_ANSWER_BYTES (a list of models is a few kilobytes)
                status = r.status_code; body = bytearray()
                for chunk in r.iter_bytes():
                    body += chunk
                    if len(body) > MAX_ANSWER_BYTES: return None
        if status >= 400: return None
        out = []
        for m in json.loads(body).get("models") or []:
            if not isinstance(m, dict): continue
            name = str(m.get("name") or m.get("model") or "")
            if not name: continue
            size = m.get("size"); gb = round(size / 1e9, 1) if isinstance(size, (int, float)) and not isinstance(size, bool) else None
            e = {"id": name, "label": name}
            if gb is not None: e["size_gb"] = gb
            out.append(e)
        return out
    except Exception:
        return None


def default_ollama_model(models: list[dict]) -> str | None:
    """qwen2.5:7b when installed, else another qwen2.5 tag, else the first model."""
    ids = [m["id"] for m in models]
    if config.OLLAMA_DEFAULT_MODEL in ids: return config.OLLAMA_DEFAULT_MODEL
    for i in ids:
        if i.startswith("qwen2.5"): return i
    return ids[0] if ids else None


_TRACKS_FAMILY = re.compile(r"qwen2\.5:")                                          # the text models the Tracks were measured on (qwen2.5-coder and qwen2.5vl are other models)
_BILLIONS = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)b(?![a-z0-9])")                    # "32b" in "qwen2.5:32b-instruct-q4_K_M"


def _strength_of(m: dict) -> tuple[float, float]:
    """How strong a local model is taken to be: the number of parameters in its tag ("32b" is 32), then its size on disk. A tag without a number ("latest") and a missing size count as 0. The size alone is not strength
    (a 7b model in 16-bit is bigger on disk than a 14b model in 4-bit)."""
    found = _BILLIONS.search(str(m.get("id") or "").split(":", 1)[-1].lower()); gb = m.get("size_gb")
    return (float(found.group(1)) if found else 0.0, float(gb) if isinstance(gb, (int, float)) and not isinstance(gb, bool) else 0.0)


def strongest_ollama_model(models: list[dict], chosen: str | None = None) -> str | None:
    """The model that reads the Tracks on the local engine: the strongest qwen2.5 text model installed (the family the Tracks were measured on, README "Tracks"), and never a weaker one than `chosen`: the model the person
    chose stays when it is as strong as that (a tie keeps it). None when no qwen2.5 text model is installed; the caller then keeps the model the person chose (a model that was not measured is not put in its place)."""
    family = [m for m in models if isinstance(m, dict) and _TRACKS_FAMILY.match(str(m.get("id") or ""))]
    if not family: return None
    best = max(family, key=lambda m: (*_strength_of(m), str(m["id"])))
    mine = next((m for m in models if isinstance(m, dict) and m.get("id") == chosen), None)
    return chosen if (mine is not None and _strength_of(mine) >= _strength_of(best)) else best["id"]


def tracks_model(engine_key: str, chosen: str | None, installed: list[dict] | None = None) -> str | None:
    """The model the Tracks pass reads with: the stronger model of the engine (config.tracks_model). On the local engine it is the strongest installed one (`installed` is `ollama_models()`; it is asked for when not given).
    The model the person chose still reads everything else. It is never a weaker model than the one chosen, and it is the chosen model when the engine has no stronger one to offer."""
    if engine_key == "ollama":
        return strongest_ollama_model(installed if installed is not None else (ollama_models() or []), chosen) or chosen
    return config.tracks_model(engine_key, chosen)


PHANTOM_NUM_PREDICT = 2600                      # the reply room Phantom's own app gives (engine/phantom/model.py)


class OllamaCaller:
    follow_schema = False                        # True only while the Phantom engine is reading (phantom_family.read)

    def __init__(self, num_ctx: int = 8192, num_predict: int = 700, seed: int = 7, connect: float = 3.0, read: float = 120.0):
        self.num_ctx, self.num_predict, self.seed, self.connect, self.read = num_ctx, num_predict, seed, connect, read
        self.last_error: str | None = None; self.calls = 0; self._cancelled = threading.Event()

    def cancel(self) -> None:
        """Stop: from now on this caller sends nothing."""
        self._cancelled.set()

    async def __call__(self, system: str, user: str, model: str, schema: dict | None) -> tuple[str, dict]:
        _refuse_if_stopped(self)
        self.calls += 1; system, user = _outgoing(self, system), _outgoing(self, user)           # emails, phones, links and addresses never leave this computer
        strict = self.follow_schema and bool(schema)          # a Phantom reading asks as Phantom itself does: the answer must follow its template, with room for the whole of it
        payload = {"model": model, "stream": False, "format": schema if strict else "json", "keep_alive": "30m",
                   "options": {"temperature": 0, "seed": self.seed, "num_ctx": self.num_ctx, "num_predict": max(self.num_predict, PHANTOM_NUM_PREDICT) if strict else self.num_predict},
                   "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        try:
            url = ollama_base() + "/api/chat"
            async with httpx.AsyncClient(timeout=httpx.Timeout(connect=self.connect, read=self.read, write=30.0, pool=5.0), transport=_TRANSPORT, trust_env=False) as c:
                r = await _post(self, c, url, json=payload)
        except LlmError as e: self.last_error = e.code; raise
        except _TooBig: return "", {"done_reason": "length", "prompt_tokens": 0, "eval_tokens": 0}          # an answer past MAX_ANSWER_BYTES (the connection is dropped): no text, the same as any answer that cannot be used
        except httpx.TimeoutException: self.last_error = "ollama_timeout"; raise LlmError("ollama_timeout") from None
        except (httpx.HTTPError, OSError): self.last_error = "ollama_unreachable"; raise LlmError("ollama_unreachable") from None
        if r.status_code == 404: self.last_error = "ollama_model_missing"; raise LlmError("ollama_model_missing")
        if r.status_code >= 400: self.last_error = "ollama_error"; raise LlmError("ollama_error")
        try:
            d = r.json(); text = d["message"]["content"]
            if not isinstance(text, str): raise TypeError
        except (ValueError, KeyError, TypeError): self.last_error = "ollama_answer"; raise LlmError("ollama_answer") from None
        n = lambda v: v if isinstance(v, int) and not isinstance(v, bool) else 0
        copied = is_copy(text, system, user)                                        # the instructions given back, or an example of them: not an answer
        return ("" if copied else text), {"done_reason": "copy" if copied else str(d.get("done_reason") or ""), "prompt_tokens": n(d.get("prompt_eval_count")), "eval_tokens": n(d.get("eval_count"))}


# ---- Anthropic ------------------------------------------------------------------------------------------------------------------------------------------------------------------

# A model often wraps its JSON in a code fence (```json ... ```). The fence is cut off with plain string methods, in one pass. Two regular expressions did this before; both had a lazy "(.*?)" between two "\s*", so the
# time they took grew with the CUBE of a run of blank space after the fence: an answer of a fence and 2,000 spaces held the whole server (a regexp holds the lock) for 4 seconds, 4,000 for 35, 10,000 for minutes,
# and every answer was scanned 4 to 6 times. Nothing in this module that reads a model answer uses a regular expression that can take longer than a pass or two over the text.
_FENCE = "```"
_DECODER = json.JSONDecoder()
_TRAILING_COMMA = re.compile(r",\s*([}\]])")
_SCAN_CHARS = 250_000                  # an answer is read this far and no further: a reading, a check, a pattern list or a chat reply is a few hundred to a few thousand characters (MAX_ANSWER_BYTES, 2 MB, is only how much is read from the child)
_SCAN_WORK = 400_000                   # the most characters of JSON that one scan may decode in vain or only to skip: a text of many unfinished openings ("[[[[ ... 1,1,1,1") would be decoded again from each opening


def _first_start(s: str) -> int | None:
    m = re.search(r"[\{\[]", s)
    return m.start() if m else None


def _without_json_word(s: str) -> str:
    return s[4:] if s.startswith("json") else s


def _whole_fence(text: str) -> str | None:
    """What is inside a code fence that is the whole text (``` or ```json first, ``` last, only blank space outside it), without the blank space around it; None when the text is not one fence."""
    t = text.strip()
    if len(t) < 6 or not t.startswith(_FENCE) or not t.endswith(_FENCE): return None
    return _without_json_word(t[3:-3]).strip()


def _first_fence(text: str) -> str | None:
    """What is inside the first code fence anywhere in the text (from the first ``` to the next one), without the blank space around it; None when no fence is closed."""
    i = text.find(_FENCE)
    if i < 0: return None
    j = text.find(_FENCE, i + 3)
    return None if j < 0 else _without_json_word(text[i + 3:j]).strip()


# ---- an answer that is only the question given back ---------------------------------------------------------------------------------------------------------------------------------
# A model that repeats its instructions, or sends back the example answer that is written in them, has not read anything. Its "answer" must never be taken for one: a copy of the check's example says
# "weaker, a real deadline" about every finding, a copy of the reader's shape says "read 17 messages, found nothing".
# Two kinds of JSON are written in the instructions of a stage. A SHAPE with a place holder in it ("<cue id>", "<key>", "<one sentence>") can never be a real answer: any answer with the same value is a copy,
# however it is spaced. An EXAMPLE answer with real-looking values (the hints and pattern prompts have one, with message numbers) is a copy only when it is there letter for letter: a real answer can happen to
# hold the same values, and a model that copies the example copies its characters.
_PROBE_CHARS = 48                      # a piece of the instructions this long, word for word, is a probe
_PROBES = 6                            # probes taken at even steps through the instructions; three of them in an answer make it a copy (a reply that quotes one paragraph of them is not)
_MIN_INSTRUCTIONS = 240                # shorter instructions are not tested for a repeat
_MIN_SHAPE_CHARS = 24                  # a JSON value shorter than this in the instructions ({"observations":[]}) is also a real answer ("nothing found"), so it is never taken for a copy
_PLACE_HOLDER = re.compile(r"<[^<>\n]{1,60}>")


@functools.lru_cache(maxsize=48)
def _marks_of(system: str) -> tuple[tuple[str, ...], tuple]:
    """(probes, shapes) of the instructions of one stage: pieces of its text, and (value, text, has a place holder) of each JSON object and list written in it."""
    flat = re.sub(r"\s+", " ", system).strip(); probes: tuple[str, ...] = ()
    if len(flat) >= _MIN_INSTRUCTIONS:
        step = (len(flat) - _PROBE_CHARS) / (_PROBES - 1)
        probes = tuple(dict.fromkeys(flat[int(k * step):int(k * step) + _PROBE_CHARS] for k in range(_PROBES)))
    shapes = []; work = 0
    for m in itertools.islice(re.finditer(r"[\{\[]", system), 300):
        if work > _SCAN_WORK: break
        try: obj, end = _DECODER.raw_decode(system, m.start())
        except json.JSONDecodeError as e: work += max(1, e.pos - m.start()); continue
        except (ValueError, RecursionError): work += 5000; continue
        work += end - m.start(); text = system[m.start():end]
        if isinstance(obj, (dict, list)) and len(text) >= _MIN_SHAPE_CHARS: shapes.append((obj, text, bool(_PLACE_HOLDER.search(text))))
    return probes, tuple(shapes)


def _shapes_in(user: str) -> tuple:
    """(value, text, False) of each JSON object and list of 24 or more characters written in the part of a prompt that holds the chat. A message of the chat can hold a ready-made answer; a model that gives
    it back word for word has not answered either. (Not kept between calls: it differs on every call.) The work is capped like a scan (_SCAN_WORK): a chat full of unfinished brackets costs a bounded time."""
    out = []; work = 0
    for m in itertools.islice(re.finditer(r"[\{\[]", user), 200):
        if work > _SCAN_WORK: break
        try: obj, end = _DECODER.raw_decode(user, m.start())
        except json.JSONDecodeError as e: work += max(1, e.pos - m.start()); continue
        except (ValueError, RecursionError): work += 5000; continue
        work += end - m.start()
        if isinstance(obj, (dict, list)) and end - m.start() >= _MIN_SHAPE_CHARS: out.append((obj, user[m.start():end], False))
    return tuple(out)


def _echoes(text: str, system: str) -> bool:
    """The answer holds several pieces of the instructions word for word: the instructions given back."""
    probes = _marks_of(system)[0]
    if len(probes) < 3: return False
    flat = re.sub(r"\s+", " ", text[:_SCAN_CHARS])
    return sum(1 for p in probes if p in flat) >= 3


def _inside(obj, copies: list) -> bool:
    """`obj` is a part (an object or a list somewhere inside) of one of the copied examples."""
    stack = list(copies)
    while stack:
        x = stack.pop()
        for k in (x.values() if isinstance(x, dict) else x if isinstance(x, list) else ()):
            if isinstance(k, (dict, list)):
                if k == obj: return True
                stack.append(k)
    return False


def _scan(text: str, system: str = "", user: str = "") -> tuple[str | None, bool]:
    """(the first JSON object or list in a model answer, whether a copy of a shape or an example in `system` (or a JSON written in the chat part, `user`) was passed over on the way). A code fence is taken off, text before or after is ignored, a trailing
    comma (the commonest slip) is repaired. The first value that decodes is the answer, unless it is a copy (see above), and so is every part inside a copy; then the next value is tried."""
    text = text[:_SCAN_CHARS]; inner = _whole_fence(text)
    if inner is not None: text = inner
    t = text.strip(); fixed = _TRAILING_COMMA.sub(r"\1", t); shapes = (_marks_of(system)[1] if system else ()) + (_shapes_in(user) if user else ()); copies: list = []
    starts = [x.start() for x in itertools.islice(re.finditer(r"[\{\[]", t), 40)]; work = 0
    for src, i in [(t, _first_start(t)), (fixed, _first_start(fixed))] + [(t, s) for s in starts[1:40]]:
        if i is None: continue
        if work > _SCAN_WORK: break                                                                    # decoding from each of many unfinished openings must not cost more than a bounded time
        try: obj, end = _DECODER.raw_decode(src, i)
        except json.JSONDecodeError as e: work += max(1, e.pos - i); continue
        except (ValueError, RecursionError): work += 5000; continue
        work += end - i
        if not isinstance(obj, (dict, list)): continue
        if shapes and any(obj == value and (holder or src[i:end] == shown) for value, shown, holder in shapes): copies.append(obj); continue
        if copies and _inside(obj, copies): continue
        return src[i:end], bool(copies)
    return None, bool(copies)


def _guess(text: str) -> str:
    """When no JSON value decodes: the old best guess (from the first brace to the last, or what is inside the first fence), so that the caller's json.loads fails in the usual way."""
    text = text[:_SCAN_CHARS]; inner = _whole_fence(text)
    if inner is not None: text = inner
    t = text.strip()
    f = _first_fence(t)
    if f is not None and not t.lstrip().startswith("{"): t = f
    if not t.lstrip().startswith("{"):
        i, j = t.find("{"), t.rfind("}")
        if 0 <= i < j: t = t[i:j + 1]
    return t.strip()


def _clean_json_text(text: str, system: str = "", user: str = "") -> str:
    """The JSON value inside a model answer (see `_scan`). If nothing decodes, the old best guess (from the first brace to the last) is returned, so the caller's json.loads fails in the usual way. When the only
    values in the answer are copies of the examples in `system` (the instructions of the stage), the answer is empty: it is not an answer."""
    if not isinstance(text, str): return ""
    found, copied = _scan(text, system, user)
    if found is not None: return found
    if copied: return ""
    return _guess(text)


def is_copy(text: str, system: str, user: str = "") -> bool:
    """True when the "answer" only gives the question back: pieces of the instructions word for word, nothing but an example answer from the instructions, or nothing but a JSON that is written in the chat part
    of the prompt (`user`)."""
    if not isinstance(text, str) or not text.strip() or not system: return False
    if _echoes(text, system): return True
    found, copied = _scan(text, system, user)
    return copied and found is None


def _final_text(text: str, system: str, json_answer: bool = True, user: str = "") -> tuple[str, bool]:
    """(the text a caller hands back, whether the model only gave the question back). A copy comes back as no text at all. The answer is scanned ONCE here (it used to be scanned by `is_copy` and again by
    `_clean_json_text`)."""
    if not isinstance(text, str): return "", False
    if system and text.strip() and _echoes(text, system): return "", True
    found, copied = _scan(text, system, user)
    if found is None and copied: return "", bool(system)
    if not json_answer: return text.strip(), False
    return (found if found is not None else _guess(text)), False


def _load(text: str, system: str, user: str, refuse_echo: bool) -> tuple[object, str]:
    """(value, how) with how one of ok, empty, not_json. One scan of the text. With `refuse_echo` the instructions given back (pieces of them word for word) are not an answer either."""
    if not isinstance(text, str) or not text.strip(): return None, "empty"
    if refuse_echo and system and _echoes(text, system): return None, "not_json"
    found, copied = _scan(text, system, user)
    if found is None and copied: return None, "not_json"                                        # nothing but copies of the examples: not an answer
    t = found if found is not None else _guess(text)
    for cand in (t, _TRAILING_COMMA.sub(r"\1", t)):
        try: return json.loads(cand), "ok"
        except (ValueError, RecursionError): continue
    return None, "not_json"


def loads_loose(text: str, system: str = "", user: str = ""):
    """(value, how): the JSON in a model answer, or (None, reason). reason is "empty" (nothing came back), "not_json" (no JSON value could be read). Also repairs a trailing comma, the commonest slip.
    `system` (the instructions of the stage) and `user` (the chat part of the prompt) are given so that a copy of an example in them is not taken for the answer. Never raises."""
    return _load(text, system, user, False)


def anthropic_error_code(status: int, body: object) -> str:
    kind = ""
    if isinstance(body, dict) and isinstance(body.get("error"), dict): kind = str(body["error"].get("type") or "")
    if status == 401 or kind == "authentication_error": return "anthropic_key_rejected"
    if status == 403 or kind == "permission_error": return "anthropic_forbidden"
    if status == 404 or kind == "not_found_error": return "anthropic_model_not_found"
    if status == 402: return "anthropic_billing"
    if status == 429 or kind == "rate_limit_error": return "anthropic_rate_limited"
    if status in (500, 502, 503, 504, 529) or kind in ("overloaded_error", "api_error"): return "anthropic_overloaded"
    return "anthropic_error"


class AnthropicCaller:
    def __init__(self, max_tokens: int = config.ANTHROPIC_MAX_TOKENS, timeout: float = 60.0):
        self.max_tokens = max(64, min(int(max_tokens), 2048)); self.timeout = timeout
        self.last_error: str | None = None; self.calls = 0; self._cancelled = threading.Event()
        self.tokens_in = 0; self.tokens_out = 0                  # what the service says this run used, for billing

    def cancel(self) -> None:
        """Stop: from now on this caller sends nothing."""
        self._cancelled.set()

    async def __call__(self, system: str, user: str, model: str, schema: dict | None) -> tuple[str, dict]:
        _refuse_if_stopped(self)
        self.calls += 1; system, user = _outgoing(self, system), _outgoing(self, user)
        key = secrets_mem.get_key()
        if not key: self.last_error = "anthropic_key_rejected"; raise LlmError("anthropic_key_rejected")
        shape = "\n\nReply with one JSON object only, no other text, in exactly the shape described above." + (
            "\nJSON schema of the reply: " + json.dumps(schema, separators=(",", ":")) if schema else "")
        payload = {"model": model or config.ANTHROPIC_DEFAULT_MODEL, "max_tokens": self.max_tokens, "temperature": 0, "system": system + shape,
                   "messages": [{"role": "user", "content": user}]}
        headers = {"x-api-key": key, "anthropic-version": config.ANTHROPIC_VERSION, "content-type": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(connect=5.0, read=self.timeout, write=30.0, pool=5.0), transport=_TRANSPORT) as c:
                r = await _post(self, c, config.ANTHROPIC_URL, headers=headers, json=payload)
        except LlmError: raise                                                    # Stop (already noted in last_error)
        except _TooBig: return "", {"done_reason": "length", "prompt_tokens": 0, "eval_tokens": 0}          # an answer past MAX_ANSWER_BYTES (the connection is dropped): no text, the same as any answer that cannot be used
        except httpx.TimeoutException: self.last_error = "anthropic_timeout"; raise LlmError("anthropic_timeout") from None
        except (httpx.HTTPError, OSError): self.last_error = "anthropic_unreachable"; raise LlmError("anthropic_unreachable") from None
        try: body = r.json()
        except ValueError: body = None
        if r.status_code >= 400:
            code = anthropic_error_code(r.status_code, body)
            if code == "anthropic_error" and isinstance(body, dict) and "credit balance" in json.dumps(body.get("error", ""))[:300].lower(): code = "anthropic_billing"
            self.last_error = code; raise LlmError(code)
        try:
            blocks = body["content"]; text = "".join(b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") == "text")
            if not text: raise ValueError
        except (KeyError, TypeError, ValueError): self.last_error = "anthropic_answer"; raise LlmError("anthropic_answer") from None
        u = body.get("usage") if isinstance(body.get("usage"), dict) else {}
        n = lambda v: v if isinstance(v, int) and not isinstance(v, bool) else 0
        self.tokens_in += n(u.get("input_tokens")); self.tokens_out += n(u.get("output_tokens"))
        done = "length" if body.get("stop_reason") == "max_tokens" else str(body.get("stop_reason") or "")
        out, copied = _final_text(text, system, True, user)
        return out, {"done_reason": "copy" if copied else done, "prompt_tokens": n(u.get("input_tokens")), "eval_tokens": n(u.get("output_tokens"))}



def openai_error_code(status: int, body: object) -> str:
    err = body.get("error") if isinstance(body, dict) and isinstance(body.get("error"), dict) else {}
    code = str(err.get("code") or ""); kind = str(err.get("type") or "")
    if status == 401 or code == "invalid_api_key": return "openai_key_rejected"
    if status == 403: return "openai_forbidden"
    if status == 404 or code == "model_not_found": return "openai_model_not_found"
    if status == 402 or code == "insufficient_quota" or kind == "insufficient_quota": return "openai_billing"
    if status == 429 or code == "rate_limit_exceeded": return "openai_rate_limited"
    if status in (500, 502, 503, 504): return "openai_overloaded"
    return "openai_error"


class OpenAICaller:
    """POST https://api.openai.com/v1/chat/completions with the user's own key (JSON mode). Needs consent and a key (checked by the caller of this module). The same interface as AnthropicCaller."""
    def __init__(self, max_tokens: int = config.OPENAI_MAX_TOKENS, timeout: float = 60.0):
        self.max_tokens = max(64, min(int(max_tokens), 2048)); self.timeout = timeout
        self.last_error: str | None = None; self.calls = 0; self._cancelled = threading.Event()
        self.tokens_in = 0; self.tokens_out = 0                  # what the service says this run used, for billing

    def cancel(self) -> None:
        self._cancelled.set()

    async def __call__(self, system: str, user: str, model: str, schema: dict | None) -> tuple[str, dict]:
        _refuse_if_stopped(self)
        self.calls += 1; system, user = _outgoing(self, system), _outgoing(self, user)
        key = secrets_mem.get_key("openai")
        if not key: self.last_error = "openai_key_rejected"; raise LlmError("openai_key_rejected")
        shape = "\n\nReply with one JSON object only, no other text, in exactly the shape described above." + ("\nJSON schema of the reply: " + json.dumps(schema, separators=(",", ":")) if schema else "")
        payload = {"model": model or config.OPENAI_DEFAULT_MODEL, "max_completion_tokens": self.max_tokens, "reasoning_effort": "minimal", "response_format": {"type": "json_object"},
                   "messages": [{"role": "system", "content": system + shape}, {"role": "user", "content": user}]}
        headers = {"authorization": "Bearer " + key, "content-type": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(connect=5.0, read=self.timeout, write=30.0, pool=5.0), transport=_TRANSPORT) as c:
                r = await _post(self, c, config.OPENAI_URL, headers=headers, json=payload)
        except LlmError: raise
        except _TooBig: return "", {"done_reason": "length", "prompt_tokens": 0, "eval_tokens": 0}
        except httpx.TimeoutException: self.last_error = "openai_timeout"; raise LlmError("openai_timeout") from None
        except (httpx.HTTPError, OSError): self.last_error = "openai_unreachable"; raise LlmError("openai_unreachable") from None
        try: body = r.json()
        except ValueError: body = None
        if r.status_code >= 400:
            code = openai_error_code(r.status_code, body); self.last_error = code; raise LlmError(code)
        try:
            choice = body["choices"][0]; text = choice["message"]["content"]
            if not isinstance(text, str) or not text: raise ValueError
        except (KeyError, IndexError, TypeError, ValueError): self.last_error = "openai_answer"; raise LlmError("openai_answer") from None
        u = body.get("usage") if isinstance(body.get("usage"), dict) else {}
        n = lambda v: v if isinstance(v, int) and not isinstance(v, bool) else 0
        self.tokens_in += n(u.get("prompt_tokens")); self.tokens_out += n(u.get("completion_tokens"))
        done = "length" if choice.get("finish_reason") == "length" else str(choice.get("finish_reason") or "")
        out, copied = _final_text(text, system, True, user)
        return out, {"done_reason": "copy" if copied else done, "prompt_tokens": n(u.get("prompt_tokens")), "eval_tokens": n(u.get("completion_tokens"))}

# ---- Claude through the local command (testing only) ----------------------------------------------------------------------------------------------------------------------------

_LIVE: set = set()                                             # child processes that are running now
_LIVE_LOCK = threading.Lock()
_STOPPED = False
_CLI_SLOTS = threading.BoundedSemaphore(config.CLI_GLOBAL_SLOTS)          # the most `claude` children alive at once in the whole server, whatever the number of runs
_LEAN = {"on": True}                                           # the short-start flags; turned off once if the installed `claude` does not know them
LEAN_SYSTEM = "You are a careful reader. Follow the instructions in the message and answer with one JSON object only."
_UNKNOWN_OPTION = re.compile(r"unknown (?:option|argument)|unrecognized (?:option|argument)|invalid option|too many arguments", re.I)


class _Unsupported(Exception):
    """The installed `claude` does not know one of the optional flags."""


_POSIX = os.name == "posix" and hasattr(os, "killpg") and hasattr(os, "setsid")          # Windows is not a target: there the child is ended alone and the answer is read the plain way
MAX_ANSWER_BYTES = 2 * 1024 * 1024        # the most one `claude` call may print. A reading answer is a few hundred characters; past this the child is stopped and the call counts as an answer that cannot be used
MAX_NOISE_BYTES = 64 * 1024               # what is kept of its error output; the rest is read and thrown away, so the child never waits on a full pipe
GONE_GRACE_SECONDS = 0.5                  # the child has exited but a pipe is still open (a helper it started holds it): the answer it printed is used after this long, and the helpers are ended
_PIPE_CHUNK = 65536


class _TooBig(Exception):
    """The answer of a `claude` call passed MAX_ANSWER_BYTES. The child has been stopped."""


class _Child:
    """A started `claude`. It has its own process group (and session), so that ending it ends everything it started: a helper that is left behind, or one that keeps the output pipe open, would hold the
    call (and one of the server's places for `claude`) until the time limit. `communicate` has the shape of Popen's, so a test can stand in for it, but reads the answer in pieces up to MAX_ANSWER_BYTES."""
    def __init__(self, popen: "subprocess.Popen[bytes]"):
        self._p = popen; self.pid = popen.pid
        self.stop_when: Callable[[], bool] | None = None          # set by the caller: True once the person pressed Stop. Then the read ends as soon as the child itself is gone, even if a helper outside its group still holds the pipe

    returncode = property(lambda self: self._p.returncode)
    stdin = property(lambda self: self._p.stdin)
    stdout = property(lambda self: self._p.stdout)
    stderr = property(lambda self: self._p.stderr)

    def poll(self): return self._p.poll()

    def wait(self, timeout: float | None = None): return self._p.wait(timeout)

    def kill(self) -> None:
        """SIGKILL to the whole process group. Only while the child has not been collected (its number cannot belong to anyone else then); otherwise, or where there are no groups, the child alone."""
        p = self._p
        if _POSIX and p.returncode is None:
            try: os.killpg(p.pid, signal.SIGKILL); return
            except (ProcessLookupError, PermissionError, OSError): pass
        try: p.kill()
        except Exception: pass

    def end_helpers(self) -> None:
        """After the child itself has gone: SIGKILL to its process group, so that what it left behind is ended too, a helper that keeps the output pipe open and one that does not (15 were left after one run of
        a stand-in). Only while the group still has a member, so a number that is free again is never hit. Never raises; the child alone where there are no groups."""
        if not _POSIX: return
        try:
            os.killpg(self.pid, 0)                                                                    # does the group still have a member? (ProcessLookupError: no, nothing to end)
            os.killpg(self.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError, OSError): pass

    def communicate(self, text: str, timeout: float | None = None) -> tuple[str, str]:
        """Sends `text` on stdin, reads stdout and stderr to the end, waits for the child. Raises subprocess.TimeoutExpired when `timeout` runs out and _TooBig when stdout passes MAX_ANSWER_BYTES (the child is
        stopped then). Memory stays at about MAX_ANSWER_BYTES whatever the child prints. When the child has exited but a pipe is still open (a helper it started holds it), the read ends GONE_GRACE_SECONDS after the
        exit with what the child printed, and the helpers are ended: the answer is not thrown away and the call does not wait for its time limit. Whatever the child left behind is ended after every call (`end_helpers`)."""
        p = self._p; data = (text or "").encode("utf-8", "replace"); end = None if timeout is None else time.monotonic() + float(timeout)
        if not _POSIX:
            out, err = p.communicate(data, timeout=timeout)
            if len(out) > MAX_ANSWER_BYTES: raise _TooBig()
            return out.decode("utf-8", "replace"), err[:MAX_NOISE_BYTES].decode("utf-8", "replace")
        out, err = bytearray(), bytearray(); sent = 0; big = False; stopped = False; held = False; gone = None; sel = selectors.DefaultSelector()
        try:
            if p.stdin is not None:
                if data: os.set_blocking(p.stdin.fileno(), False); sel.register(p.stdin, selectors.EVENT_WRITE, "in")
                else: p.stdin.close()
            for f, tag in ((p.stdout, "out"), (p.stderr, "err")):
                if f is not None: os.set_blocking(f.fileno(), False); sel.register(f, selectors.EVENT_READ, tag)
            while sel.get_map() and not big:
                left = None if end is None else end - time.monotonic()
                if left is not None and left <= 0: raise subprocess.TimeoutExpired(p.args, timeout)
                exited = p.poll() is not None
                if exited and gone is None: gone = time.monotonic()                                  # when the child was first seen to be gone
                if self.stop_when is not None and self.stop_when() and exited: stopped = True; break          # Stop, and the child is gone: nothing more will come that anyone wants
                if gone is not None and time.monotonic() - gone >= GONE_GRACE_SECONDS: held = True; break      # gone, and still a pipe that does not close: a helper holds it. What the child printed is in the pipes already
                look = 1.0 if self.stop_when is None else 0.2                                       # how long to wait for the pipes before looking at the time and at Stop again
                if gone is not None: look = min(look, GONE_GRACE_SECONDS / 4)
                for key, _events in sel.select(look if left is None else min(left, look)):
                    f = key.fileobj
                    if key.data == "in":
                        try: sent += os.write(key.fd, data[sent:sent + _PIPE_CHUNK])
                        except BlockingIOError: continue
                        except OSError: sent = len(data)                              # the child closed its end: nothing more to send
                        if sent >= len(data): sel.unregister(f); f.close()
                        continue
                    try: chunk = os.read(key.fd, _PIPE_CHUNK)
                    except BlockingIOError: continue
                    except OSError: chunk = b""
                    if not chunk: sel.unregister(f); f.close()
                    elif key.data == "out":
                        out += chunk
                        if len(out) > MAX_ANSWER_BYTES: big = True; break
                    elif len(err) < MAX_NOISE_BYTES: err += chunk[:MAX_NOISE_BYTES - len(err)]
        finally:
            if held:                                                                                 # what is still in the pipes is read, then the pipes are let go
                for f, buf, cap in ((p.stdout, out, MAX_ANSWER_BYTES), (p.stderr, err, MAX_NOISE_BYTES)):
                    while f is not None and not f.closed and len(buf) <= cap:
                        try: chunk = os.read(f.fileno(), _PIPE_CHUNK)
                        except (BlockingIOError, OSError, ValueError): break
                        if not chunk: break
                        buf += chunk[:max(0, cap + 1 - len(buf))] if buf is err else chunk
                if len(out) > MAX_ANSWER_BYTES: big = True
            sel.close()
            if stopped or held:
                for f in (p.stdin, p.stdout, p.stderr):
                    try:
                        if f is not None: f.close()
                    except Exception: pass
        if big:
            self.kill(); raise _TooBig()
        p.wait(None if end is None else max(0.0, end - time.monotonic()))
        self.end_helpers()
        return out.decode("utf-8", "replace"), bytes(err[:MAX_NOISE_BYTES]).decode("utf-8", "replace")


def _spawn(args: list[str], cwd: str, env: dict):
    """The one place a process is started (tests replace it). stdin/stdout/stderr are pipes; the prompt goes in on stdin, never on the command line. The child gets its own session and process group (see _Child)."""
    extra = {"start_new_session": True} if _POSIX else {}
    return _Child(subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **extra))


def _kill(proc) -> None:
    """Ends a child (and, for a real one, everything it started). Never raises."""
    try: proc.kill()
    except Exception: pass


def _reap(proc) -> None:
    """After a kill: collect the child and close its pipes, so that nothing is left behind (no defunct child, no open pipe). Never raises."""
    try: proc.wait(timeout=2)
    except Exception: pass
    for pipe in (getattr(proc, "stdin", None), getattr(proc, "stdout", None), getattr(proc, "stderr", None)):
        try:
            if pipe is not None: pipe.close()
        except Exception: pass


class _Call:
    """One call to `claude`: its own stop flag and its child. A task that is cancelled (its time ran out, or the run ended) stops this call only; the other calls of the run go on."""
    __slots__ = ("flag", "proc")

    def __init__(self): self.flag = threading.Event(); self.proc = None

    def stop(self) -> None:
        self.flag.set()
        with _LIVE_LOCK: p = self.proc
        if p is not None: _kill(p)


def set_stopped(v: bool) -> None:
    global _STOPPED
    _STOPPED = v


def kill_live_children() -> int:
    """Stops every running `claude` child (server stop). Returns how many were killed."""
    with _LIVE_LOCK: kids = list(_LIVE); _LIVE.clear()
    for k in kids: _kill(k)
    return len(kids)


def live_children() -> int:
    with _LIVE_LOCK: return len(_LIVE)


def claude_cli_available() -> bool:
    return config.claude_cli_path() is not None


def codex_cli_available() -> bool:
    return config.codex_cli_path() is not None


# Why a `claude` call that printed an error failed, from what the COMMAND printed (its error text, its error output, the start of its JSON): never from the chat. The wordings were read in the installed command (2.1.78) and
# are the ones its older versions used: "You've hit your weekly limit / session limit / Opus limit / usage limit / limit · resets 4pm", "You're out of extra usage · resets 4pm", "Claude AI usage limit reached|1760000000",
# "5-hour limit reached ∙ resets 3pm", "API Error: Rate limit reached", "API Error: 429 ... rate_limit_error", "API Error: 529 ... overloaded_error", "Repeated 529 Overloaded errors", "Credit balance is too low",
# "Not logged in · Please run /login", "Invalid API key", "OAuth token revoked", "Prompt is too long". English only: the command has no other language. Four answers matter to a run:
#   claude_cli_limit    the plan's usage is used up (weekly, session, 5-hour, Opus, extra usage ...): every later call meets the same wall until it resets, so the run stops trying (FATAL)
#   claude_cli_billing  no credit on the login (FATAL)
#   claude_cli_slow     a rate limit or a busy service (429, 529, overloaded, too many requests ...): THIS call was turned away, the next one may not be, so only this call fails (not FATAL)
#   claude_cli_error    anything else, also a prompt that is too long for one call: this call fails alone
_CODE = r"(?:\b(?:status(?:\s+code)?|http|error(?:\s+code)?)\W{0,3})"          # a bare number is no sign of anything ("duration_ms": 402, "position 401"); a number counts only as a status ("status 402", "API Error: 429")
_LOGIN = re.compile(r"not logged in|please run /?login|\blog ?in\b|authenticat|unauthori[sz]ed|invalid api key|credentials|oauth token|access to claude code|" + _CODE + "401\\b|\\b401\\s+(?:unauthori[sz]ed|authentication)", re.I)
_NOT_A_LIMIT = re.compile(r"\bnot\s+(?:(?:your|a|an|the)\s+)?(?:(?:usage|plan|account|weekly|monthly|daily|session|hourly)\s+)?(?:limits?|quota|cap)\b", re.I)          # "(not your usage limit)" says what it is not
_USAGE_STRONG = re.compile(
    r"\bout of (?:extra )?usage\b|\busage[ _-]?(?:limits?|caps?)\b|\b(?:5|five)[- ]?hour (?:usage )?limit\b"
    r"|\b(?:weekly|daily|monthly|hourly|session|opus|sonnet|plan)(?: (?!rate\b|context\b)[\w-]+){0,2} limits?\b"
    r"|\b(?:monthly|weekly|daily|usage|plan|spend(?:ing)?) quota\b(?!\s+(?:check|report|setting|config))|\bquota (?:exceeded|reached|used up|exhausted)\b|\b(?:exceeded|exhausted|used up|used all) (?:your|the|its|this)(?: [\w-]+){0,3} quota\b", re.I)
_USAGE_YOUVE = re.compile(r"\byou(?:['’])?(?:ve| have) (?:hit|reached|used|exceeded) (?:your|the|all)(?: (?!rate\b|requests?\b|[\w-]*per-minute\b|concurren)[\w-]+){0,3} (?:limits?|usage|quota|caps?|allowance|messages|credits)\b", re.I)          # "You've hit your limit"; "You've hit the rate limit" is a busy service
_BILLING = re.compile(r"credit balance|insufficient (?:credit|funds|balance)|add funds|billing[_ ]error|payment required|out of credits?|no credits? (?:left|remaining)|" + _CODE + r"402\b|\b402\s+payment", re.I)
_TOO_LONG = re.compile(r"\bcontext (?:window |length )?(?:limit|exceeded)\b|\bprompt is too long\b|\bconversation too long\b|\b(?:input|prompt|request|message|file|image)s? (?:is |are )?too (?:long|large|big)\b|\bmaximum context\b", re.I)
_BUSY = re.compile(r"\brate[ _-]?limit(?:ed|s|ing)?\b|" + _CODE + r"(?:429|529)\b|\b(?:429\s+too|529\s+overloaded)|\btoo many requests\b|\boverloaded\b|\bat capacity\b|\bhigh (?:demand|load|traffic)\b|\bslow(?:ing)? down\b|\bthrottl\w+|\bper[- ]minute\b|\brequests?[- ]per[- ]minute\b|\bconcurren\w+ limit|\brequest limit\b|\b(?:requests|tokens) per (?:minute|second)\b"
                   r"|\btemporarily (?:limiting|unavailable|rejecting|disabled)\b", re.I)
_USAGE_WEAK = re.compile(r"\blimit (?:has been |was )?(?:reached|hit|exceeded)\b|\b(?:reached|hit|exceeded) (?:your|the|its|this)(?: [\w-]+){0,3} (?:limit|cap)\b|\bresets? (?:at|in|on) \d|\bresets \d|\bresets? (?:today|tomorrow)\b", re.I)


def cli_failure_code(blob: str) -> str:
    """The error code for a `claude` call that failed, from the text the command printed (see above): claude_cli_limit, claude_cli_login, claude_cli_billing, claude_cli_slow or claude_cli_error. Never raises; reads at most 3,000
    characters. A negated limit ("not your usage limit") counts as no limit; a limit that is a rate limit is a busy service, not the plan's usage; a prompt that is too long is neither."""
    t = _NOT_A_LIMIT.sub(" ", str(blob or "")[:3000].replace("_", " "))          # a code such as usage_limit_reached or rate_limit_error is read as words
    if _USAGE_STRONG.search(t): return "claude_cli_limit"
    if _USAGE_YOUVE.search(t): return "claude_cli_limit"
    if _LOGIN.search(t): return "claude_cli_login"
    if _BILLING.search(t): return "claude_cli_billing"
    if _TOO_LONG.search(t): return "claude_cli_error"
    if _BUSY.search(t): return "claude_cli_slow"
    if _USAGE_WEAK.search(t): return "claude_cli_limit"
    return "claude_cli_error"


def _cli_env(thinking: int = 0) -> dict:
    """The login is used, not a key. MAX_THINKING_TOKENS=0 switches the model's hidden thinking off: with it on, one reading call wrote about 5,000 to 10,000 thinking tokens for an answer of 300 and took
    one to two minutes; with it off the same call takes about three seconds. A small budget (`thinking` tokens) is used only where a measurement showed that it makes an answer more precise (config.CHECK_THINKING_TOKENS)."""
    env = dict(os.environ); env.pop("ANTHROPIC_API_KEY", None); env.pop("ANTHROPIC_AUTH_TOKEN", None)
    env["MAX_THINKING_TOKENS"] = str(max(0, int(thinking or 0)))
    env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] = "1"                 # every call runs in a new temporary folder; without this `claude` leaves an empty folder for it in ~/.claude/projects (624 after a few days of testing). No text is in them, but they pile up.
    return env


def cli_args(exe: str, model: str, lean: bool = True) -> list[str]:
    """The `claude` command line. All text goes in on stdin. `lean` swaps Claude Code's own long system prompt for a short fixed sentence and leaves out MCP servers and slash commands: less to read, a faster start."""
    args = [exe, "-p", "--output-format", "json", "--model", model or config.CLAUDE_CLI_DEFAULT_MODEL, "--tools", "", "--no-session-persistence", "--permission-mode", "dontAsk"]
    if lean: args += ["--strict-mcp-config", "--disable-slash-commands", "--system-prompt", LEAN_SYSTEM]
    return args


class ClaudeCliCaller:
    """`claude -p --output-format json --model M --tools '' --no-session-persistence --permission-mode dontAsk` (see cli_args), cwd a temp dir, prompt on stdin, answer in the JSON field `result`.
    Calls may run side by side (the run decides how many; _CLI_SLOTS caps the whole server). Exact failures: claude_cli_missing, claude_cli_login, claude_cli_timeout, claude_cli_error, claude_cli_answer, and
    cancelled (the person pressed Stop: see `cancel`).
    The text is only on stdin; nothing is logged or kept. `calls` and `seconds` count calls and the time they took (numbers only)."""
    def __init__(self, timeout: float = config.CLAUDE_CLI_TIMEOUT, json_answer: bool = True, thinking: int = 0):
        self.timeout = timeout; self.json_answer = json_answer; self.thinking = max(0, int(thinking or 0)); self.last_error: str | None = None; self.calls = 0; self.seconds = 0.0; self._mine: set = set()
        self._cancelled = threading.Event()                    # set by cancel(): shared with the copies made by with_thinking

    def with_thinking(self, tokens: int) -> "ClaudeCliCaller":
        """A caller for the same login with another hidden-thinking budget (the checks of In-depth may use a small one). It shares the global process slots and the Stop of this caller; its calls are counted on their own."""
        c = ClaudeCliCaller(self.timeout, self.json_answer, tokens); c._mine = self._mine; c._cancelled = self._cancelled; c.incognito = getattr(self, "incognito", None); return c          # the names stay hidden in its prompts too

    def _check_open(self, call: _Call) -> None:
        if self._cancelled.is_set() or call.flag.is_set(): raise LlmError("cancelled")
        if _STOPPED: raise LlmError("claude_cli_error")

    def _take_place(self, call: _Call) -> None:
        """One of the server's places for a `claude` child. The wait is cut into short steps, so that a call whose run was stopped leaves at once instead of waiting behind the calls of other runs."""
        while not _CLI_SLOTS.acquire(timeout=config.STOP_LOOK_SECONDS): self._check_open(call)
        try: self._check_open(call)
        except BaseException: _CLI_SLOTS.release(); raise

    def _run_once(self, exe: str, model: str, prompt: str, lean: bool, call: _Call) -> str:
        args = cli_args(exe, model, lean)
        with tempfile.TemporaryDirectory(prefix="ptb-claude-") as cwd:
            self._check_open(call)
            try: proc = _spawn(args, cwd, _cli_env(self.thinking))
            except FileNotFoundError: raise LlmError("claude_cli_missing") from None
            except OSError: raise LlmError("claude_cli_error") from None
            try: proc.stop_when = lambda: self._cancelled.is_set() or call.flag.is_set() or _STOPPED
            except AttributeError: pass                                                                 # a stand-in for the child in a test may not take it
            with _LIVE_LOCK:
                late = self._cancelled.is_set() or call.flag.is_set() or _STOPPED                       # Stop (or the end of the server) came while the child was being started: nobody has seen it yet
                if not late: _LIVE.add(proc); self._mine.add(proc); call.proc = proc
            if late:
                _kill(proc); _reap(proc)
                raise LlmError("cancelled" if (self._cancelled.is_set() or call.flag.is_set()) else "claude_cli_error")
            try:
                try: out, err = proc.communicate(prompt, timeout=self.timeout)
                except subprocess.TimeoutExpired: _kill(proc); _reap(proc); raise LlmError("claude_cli_timeout") from None
                except _TooBig: _kill(proc); _reap(proc); raise
                except (OSError, ValueError): _kill(proc); _reap(proc); raise LlmError("claude_cli_error") from None
            finally:
                with _LIVE_LOCK: _LIVE.discard(proc); self._mine.discard(proc); call.proc = None
                if proc.poll() is None: _kill(proc); _reap(proc)
        try: j = json.loads(out)
        except (ValueError, TypeError): j = {}
        res = j.get("result") if isinstance(j, dict) else None
        text = res if isinstance(res, str) else ""
        if (isinstance(j, dict) and j.get("is_error")) or not text.strip():
            if lean and not j and _UNKNOWN_OPTION.search((err or "")[:400]): raise _Unsupported()
            status = j.get("api_error_status") if isinstance(j, dict) else None                       # a number some versions print (429, 529 ...)
            blob = (text or "")[:2000] + " " + (err or "")[:400] + " " + ((out or "")[:400] if not isinstance(j, dict) else "") + (f" status {status} " if isinstance(status, int) and not isinstance(status, bool) else "")          # a sign-in or limit message is short: only its start is read
            raise LlmError(cli_failure_code(blob))
        return text

    def _run(self, model: str, prompt: str, call: _Call) -> str:
        exe = config.claude_cli_path()
        if not exe: raise LlmError("claude_cli_missing")
        self._take_place(call)
        try:
            try: return self._run_once(exe, model, prompt, _LEAN["on"], call)
            except _Unsupported:
                _LEAN["on"] = False                                # an older `claude`: the plain command line from now on
                return self._run_once(exe, model, prompt, False, call)
        finally: _CLI_SLOTS.release()

    def cancel(self) -> None:
        """Stop (the person pressed it, or the run is over): this caller starts no call from now on, and every child it has running is killed. A child that is just being started is killed as soon as it is known
        (see `_run_once`), and a call that waits for a place leaves at once (`_take_place`), so nothing is left running."""
        self._cancelled.set()
        with _LIVE_LOCK: mine = list(self._mine)
        for p in mine: _kill(p)

    async def __call__(self, system: str, user: str, model: str, schema: dict | None) -> tuple[str, dict]:
        _refuse_if_stopped(self)
        self.calls += 1; system, user = _outgoing(self, system), _outgoing(self, user)
        prompt = system.strip() + "\n\n" + user
        if self.json_answer: prompt += "\n\nReply with one JSON object only, no other text, in exactly the shape described above."          # the shape is in the prompt text; the long schema is not sent again
        t0 = time.monotonic(); call = _Call()
        try:
            text = await asyncio.to_thread(self._run, model, prompt, call)
        except asyncio.CancelledError:
            call.stop(); self.last_error = "claude_cli_error"; raise                  # this call only: the other calls of the run are not touched
        except LlmError as e: self.last_error = e.code; raise
        except _TooBig: return "", {"done_reason": "length", "prompt_tokens": 0, "eval_tokens": 0}          # an answer past MAX_ANSWER_BYTES (the child is stopped): no text, the same as any answer that cannot be used
        finally: self.seconds += time.monotonic() - t0
        out, copied = _final_text(text, system, self.json_answer, user)
        return out, {"done_reason": "copy" if copied else "stop", "prompt_tokens": 0, "eval_tokens": 0}


def codex_failure_code(blob: str) -> str:
    """The error code for a `codex` call that failed: the same reading of what the command printed as for `claude` (cli_failure_code), under the codex_cli_ names."""
    return cli_failure_code(blob).replace("claude_cli_", "codex_cli_", 1)


_CODEX_EPHEMERAL = {"on": True}                                # turned off once if the installed `codex` does not know --ephemeral
_UNKNOWN_CODEX_OPTION = re.compile(r"unexpected argument|unknown (?:option|argument)|unrecognized (?:option|argument)|invalid option", re.I)


class CodexCliCaller(ClaudeCliCaller):
    """`codex exec --skip-git-repo-check --sandbox read-only --output-last-message FILE -` with the prompt on stdin (system text and chat text in one prompt: the command has no separate system prompt), cwd an empty
    temp dir, answer read from FILE. Everything else (places, Stop, masking, counting) is the ClaudeCliCaller's. Errors: codex_cli_missing, codex_cli_login, codex_cli_limit, codex_cli_billing, codex_cli_slow,
    codex_cli_timeout, codex_cli_error. The API key variables are removed so that the login is used. Written from the command's documented options; not yet run against the real command."""
    def with_thinking(self, tokens: int) -> "CodexCliCaller":
        return self                                            # no hidden-thinking budget to set

    def _run_once(self, exe: str, model: str, prompt: str, lean: bool, call: _Call, ephemeral: bool = True) -> str:
        name = (model if model and model != "default" else (os.getenv("PTB_CODEX_MODEL") or "").strip())
        with tempfile.TemporaryDirectory(prefix="ptb-codex-") as cwd:
            out_file = os.path.join(cwd, "answer.txt")
            args = [exe, "exec", "--skip-git-repo-check", "--sandbox", "read-only", "--output-last-message", out_file] + (["--ephemeral"] if ephemeral else []) + (["-m", name] if name else []) + ["-"]
            self._check_open(call)
            env = dict(os.environ)
            for k in ("OPENAI_API_KEY", "CODEX_API_KEY", "PTB_OPENAI_API_KEY"): env.pop(k, None)
            try: proc = _spawn(args, cwd, env)
            except FileNotFoundError: raise LlmError("codex_cli_missing") from None
            except OSError: raise LlmError("codex_cli_error") from None
            try: proc.stop_when = lambda: self._cancelled.is_set() or call.flag.is_set() or _STOPPED
            except AttributeError: pass
            with _LIVE_LOCK:
                late = self._cancelled.is_set() or call.flag.is_set() or _STOPPED
                if not late: _LIVE.add(proc); self._mine.add(proc); call.proc = proc
            if late:
                _kill(proc); _reap(proc)
                raise LlmError("cancelled" if (self._cancelled.is_set() or call.flag.is_set()) else "codex_cli_error")
            try:
                try: out, err = proc.communicate(prompt, timeout=self.timeout)
                except subprocess.TimeoutExpired: _kill(proc); _reap(proc); raise LlmError("codex_cli_timeout") from None
                except _TooBig: _kill(proc); _reap(proc); raise
                except (OSError, ValueError): _kill(proc); _reap(proc); raise LlmError("codex_cli_error") from None
            finally:
                with _LIVE_LOCK: _LIVE.discard(proc); self._mine.discard(proc); call.proc = None
                if proc.poll() is None: _kill(proc); _reap(proc)
            try:
                with open(out_file, encoding="utf-8") as f: text = f.read()
            except OSError: text = ""
        if proc.returncode != 0 or not text.strip():
            if ephemeral and _UNKNOWN_CODEX_OPTION.search((err or "")[:400]): raise _Unsupported()
            raise LlmError(codex_failure_code((err or "")[:600] + " " + (out or "")[:400]))
        return text

    def _run(self, model: str, prompt: str, call: _Call) -> str:
        exe = config.codex_cli_path()
        if not exe: raise LlmError("codex_cli_missing")
        self._take_place(call)
        try:
            try: return self._run_once(exe, model, prompt, True, call, ephemeral=_CODEX_EPHEMERAL["on"])
            except _Unsupported:
                _CODEX_EPHEMERAL["on"] = False                 # an older `codex`: without --ephemeral from now on
                return self._run_once(exe, model, prompt, True, call, ephemeral=False)
        finally: _CLI_SLOTS.release()


# ---- asking for JSON, with a reason when it does not work ------------------------------------------------------------------------------------------------------------------

REASON_OF_CODE = {"codex_cli_timeout": "timeout", "codex_cli_answer": "wrong_shape", "claude_cli_timeout": "timeout", "ollama_timeout": "timeout", "anthropic_timeout": "timeout", "openai_timeout": "timeout", "timeout": "timeout",
                  "claude_cli_answer": "wrong_shape", "ollama_answer": "wrong_shape", "anthropic_answer": "wrong_shape", "openai_answer": "wrong_shape"}          # an answer that came back but cannot be used


def reason_of(code: str | None) -> str:
    """A short reason code for a failed call: timeout, unavailable (no login, no model, no key: nothing will work), or call_failed. Codes only, never text."""
    if code in REASON_OF_CODE: return REASON_OF_CODE[code]
    return "unavailable" if code in FATAL else "call_failed"


class Asked:
    """The result of one question to a model: `value` (the decoded JSON) or `reason` (why there is none) and the call's error `code`."""
    __slots__ = ("value", "reason", "code")

    def __init__(self, value=None, reason: str | None = None, code: str | None = None): self.value, self.reason, self.code = value, reason, code

    @property
    def ok(self) -> bool: return self.reason is None


async def ask_json(caller, model: str, system: str, user: str, schema: dict | None, guard: float) -> Asked:
    """One call; never raises (except cancellation). reason is one of: timeout, unavailable, call_failed (the call did not work), empty (nothing came back) or not_json (no JSON could be read, or the model only
    gave the instructions or an example of them back: see `is_copy`)."""
    try: text, meta = await asyncio.wait_for(caller(system, user, model, schema), guard)
    except asyncio.CancelledError: raise
    except asyncio.TimeoutError: return Asked(reason="timeout", code="timeout")
    except LlmError as e: return Asked(reason=reason_of(e.code), code=e.code)
    except Exception: return Asked(reason="call_failed", code="call_failed")
    done = str(meta.get("done_reason") or "") if isinstance(meta, dict) else ""
    if not isinstance(text, str) or not text.strip(): return Asked(reason="not_json") if done in ("copy", "length") else Asked(reason="empty")          # a caller (the three real ones) that took a copy or a too long answer out
    val, how = _load(text, system, user, True)                                                  # one scan: the instructions or an example given back are "not_json", so is anything that is not JSON
    return Asked(value=val) if how == "ok" else Asked(reason=how)


def make_caller(key: str, chat: bool = False):
    """The caller for an engine key (None for the word rules). Chat answers use shorter limits. Tests replace this function with a fake."""
    if key == "ollama": return OllamaCaller(num_predict=500, read=90.0) if chat else OllamaCaller()
    if key == "anthropic": return AnthropicCaller(timeout=60.0) if chat else AnthropicCaller(max_tokens=2048, timeout=60.0)
    if key == "openai": return OpenAICaller(timeout=60.0) if chat else OpenAICaller(max_tokens=2048, timeout=60.0)
    if key == "codex_cli": return CodexCliCaller(timeout=120.0 if chat else config.CODEX_CLI_TIMEOUT)
    if key == "claude_cli": return ClaudeCliCaller(timeout=90.0 if chat else config.CLAUDE_CLI_TIMEOUT)
    return None
