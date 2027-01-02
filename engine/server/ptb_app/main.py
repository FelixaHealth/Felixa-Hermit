"""The PTB web app: JSON API under /api and the static front end from /. No login, no cookies, no database. See README.md."""
from __future__ import annotations
import asyncio, contextlib, json, logging, os, re, signal, threading, time, unicodedata
from collections import Counter, deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal, Optional
from urllib.parse import unquote, urlsplit

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import APP_VERSION, alongside, atrest, callers, categories, chat, chat_names, ingest, config, contexts, estimate, speed, mood_ai, tracks_ai, file_messages as fm, filetypes, handoff_extra, incognito, levels, limits, mask, parsing, patterns, pipeline, reading, secrets_mem, tracks, tracks_models, transcribe
from .engine import ptb_config
from .store import Sweeper, store, SWEEP_SECONDS
from . import tracks as tracks_mod
from . import phantom_pages
from . import felixa_safety
from . import fem_as_core                                 # FEM's stages in the Core's shape (step H)
from . import hermit_reader, safety_ai
from . import predict_ai
from . import offence_policy, policy_match                 # community policies: the list in the request, the `policy` block of the result
from . import parents                                       # Parent IDs: one anonymous ID per writer; sealed records the device keeps
from . import review_store as RS                         # whether the review and teaching feature is on (teach_keep)
from . import linkfetch                                   # POST /api/sources/link: the messages of a public page
from . import ocr_routes                                  # reading pictures (README, "Pictures and OCR"); its router is included below

log = logging.getLogger("ptb")
ROOT = Path(__file__).resolve().parent
WEB_DIR = ROOT.parent.parent / "web"
APP_DIR = Path(os.environ.get("HERMIT_APP_DIR") or (ROOT.parent.parent.parent / "hermit-app"))          # the Hermit app (hermit-app/index.html), served at / when web/ has no page of its own, so the app and /api are one origin
SAMPLE = ROOT / "sample_chat.txt"
SAMPLE_GAMING = ROOT / "demo_gaming_chat.txt"          # a made-up toxic chat of a gaming guild (47 lines, six players, two days): insults, pressure after a refusal, an exposure threat and a threat of harm, then an apology. It makes the Safety page hold matches and shows the black flags
SAMPLE_HATE = ROOT / "demo_hate_chat.txt"          # a made-up chat of a gaming guild (35 lines, six players, two days) with threats, hateful claims about origin, orientation, faith, sex and disability, outing, a planned attack, and lookalikes that are not hate (a report, teaching, a reclaimed word, banter). It makes the violence and hate reading of Safety hold matches
SAMPLE_BLACK_FLAGS = ROOT / "demo_black_flags_chat.txt"          # a made-up chat of 50 lines (a date and time, a name and the words; six people over three days) of a closed group with pressure, isolation, secrecy and threats, for trying the black flags
SAMPLE_SENTINEL = ROOT / "demo_sentinel_chat.csv"          # a made-up table of 100 messages from 20 people at a made-up cybersecurity firm (ids, times, senders, teams, threads), for trying every part of the page
VOLUME_HINT = "Use a small number while testing. It is much faster."
# What the tick of a cloud engine says (the page shows it as `consent_text` of the engine). It must say what really leaves (README, "Privacy"), as measured: a person is P1 or P2 as the speaker of a message, but a name
# written INSIDE a message is replaced before the text goes where the masker can find it (incognito.py, always on since 2026-11-18; it can miss a name); the typed Focus question goes too (its people are P1 and P2); contact details are hidden by mask.py, which catches the common kinds and not every kind (tests/test_audit2_words.py).
# The page keeps the same words for the mock (web/js/steps.js): a test of each side pins them letter for letter.
TICK_CLAUDE = ("My chat text and any question I type go to Anthropic through my Claude login. People are shown as P1 and P2, and names written inside a message are replaced where they can be found, not every name. "
               "Common emails, phone numbers, links and addresses are hidden, not every kind.")
TICK_ANTHROPIC = ("My chat text and any question I type go to Anthropic. People are shown as P1 and P2, and names written inside a message are replaced where they can be found, not every name. "
                  "Common emails, phone numbers, links and addresses are hidden, not every kind.")
TICK_OPENAI = ("My chat text and any question I type go to OpenAI. People are shown as P1 and P2, and names written inside a message are replaced where they can be found, not every name. "
               "Common emails, phone numbers, links and addresses are hidden, not every kind.")
TICK_CODEX = ("My chat text and any question I type go to OpenAI through my ChatGPT login. People are shown as P1 and P2, and names written inside a message are replaced where they can be found, not every name. "
              "Common emails, phone numbers, links and addresses are hidden, not every kind.")
CLAUDE_SECONDS = 1.2          # a guess for the time of one message read through the Claude login (the local models were measured)
CONSENT_TEXT = {"codex_cli": TICK_CODEX, "claude_cli": TICK_CLAUDE, "anthropic": TICK_ANTHROPIC, "openai": TICK_OPENAI}
# What the tick of Ask Felixa says: what the chat prompt holds (chat.build_prompt). The server is the only place that writes it: the page gets it from /api/options (`chat_consent_text` of the engine) and POST /api/chat gives
# the same words as `consent_needed.text` when the tick is missing, so the two can never differ.
CHAT_TICK = ("My questions in this chat, and a summary of my file and results, are sent to {provider}{login}, with the people shown as P1 and P2 (a nickname or another spelling goes as I type it). "
             "Short quotes are sent only if I ask for them.")
CHAT_CONSENT_TEXT = {"codex_cli": CHAT_TICK.format(provider="OpenAI", login=" through my ChatGPT login"), "claude_cli": CHAT_TICK.format(provider="Anthropic", login=" through my Claude login"), "anthropic": CHAT_TICK.format(provider="Anthropic", login=""), "openai": CHAT_TICK.format(provider="OpenAI", login="")}
_hermit_reads: dict[str, dict] = {}                          # the Hermit AI readings that were started (state, progress, answer), in memory, dropped with the job
_safety_reads: dict[str, dict] = {}                          # the AI readings of Safety that were started (state, progress, answer), in memory, dropped with the job
_meters: dict[str, tuple] = {}                              # job -> (caller, model) for a run on a paid API key: how many tokens it used, for billing
_requests: dict[str, dict] = {}                              # the choices that made each job (the same time frame, volume and context), in memory, for "read it as well" (job_tracks); dropped with the job
_fem_last: dict[str, dict] = {}                              # step H: the last FEM reading of each job (the Core's own answer and FEM's), in memory, so the stages can be switched on and off without reading again; dropped with the job
_slots = threading.BoundedSemaphore(2)                      # at most two analyses read at the same time


def err(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"code": code, "message": message}, status_code=status)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


# ---- request bodies ----------------------------------------------------------------------------------------------------------------------------------------------------------------

def _when(v: str, end: bool) -> float:
    s = v.strip()
    try:
        if len(s) == 10: d = datetime.fromisoformat(s).replace(tzinfo=timezone.utc); return (d + timedelta(days=1) - timedelta(seconds=1) if end else d).timestamp()
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()
    except ValueError: raise ValueError("date") from None


class TimeframeIn(Strict):
    mode: Literal["all", "last_days", "range"]
    days: Optional[int] = Field(None, ge=1, le=3650)
    from_: Optional[str] = Field(None, alias="from", max_length=40)
    to: Optional[str] = Field(None, max_length=40)

    @model_validator(mode="after")
    def _check(self):
        if self.mode == "last_days" and self.days is None: raise ValueError("days")
        if self.mode == "range":
            if self.from_ is None and self.to is None: raise ValueError("range")
            lo = _when(self.from_, False) if self.from_ else None; hi = _when(self.to, True) if self.to else None
            if lo is not None and hi is not None and lo > hi: raise ValueError("range")
        return self

    def plain(self) -> dict:
        if self.mode == "last_days": return {"mode": "last_days", "days": self.days}
        if self.mode == "range": return {"mode": "range", "from": _when(self.from_, False) if self.from_ else None, "to": _when(self.to, True) if self.to else None}
        return {"mode": "all"}


class VolumeIn(Strict):
    mode: Literal["all", "last", "sample"]
    n: Optional[int] = Field(None, ge=1, le=config.MAX_MESSAGES)

    @model_validator(mode="after")
    def _check(self):
        if self.mode != "all" and self.n is None: raise ValueError("n")
        return self


class EngineIn(Strict):
    key: Literal["rules", "ollama", "anthropic", "openai", "claude_cli", "codex_cli"]
    model: Optional[str] = Field(None, max_length=120, pattern=r"^[A-Za-z0-9._:/\-]+$")
    consent_cloud: Optional[bool] = None
    incognito: Optional[bool] = None                       # accepted and IGNORED since 2026-11-18: names and other personal details inside the messages are always replaced before any text goes to an AI (incognito.py). Old pages may still send it
    mode: Optional[Literal["screening", "in_depth", "quick", "thorough"]] = None            # how deep an AI engine works: Screening (the default) or In-depth. The old names quick and thorough are accepted as screening and in_depth. Ignored by the word rules.
    reader: Optional[Literal["hermit"]] = None              # "hermit": the Hermit AI reader reads every message (hermit_reader.py) instead of the old AI reading. Only with the Claude login or the local Ollama. Left out: the old reading.
    tension_layer: Optional[bool] = None                    # the tension layer (tension_ai.py, felixa_fem/tension.py): the AI also reads six tense signals and a fixed rule places T by the owner's new definition. OFF by default (None and False are the same); needs reader "hermit". Left out: config.tension_layer() (PTB_TENSION_LAYER)
    tension_indicators: Optional[list[Literal["TA-1", "TA-3", "TA-6", "TA-7", "TA-8", "TA-9", "TA-10", "TA-11", "TA-12", "TA-15", "TA-16", "TA-20", "TA-23", "TA-24"]]] = Field(None, max_length=14)      # which action indicators of the tension layer are switched on. Left out: the five of the spec's section 3. Only used when the layer is ON
    banter_guard: Optional[bool] = None                     # the escalation prompt with the banter guard (friendly banter is not an act). OFF by default; needs reader "hermit". Left out: config.banter_guard() (PTB_BANTER_GUARD)
    spam_not_attack: Optional[bool] = None                  # the escalation prompt says repetition and pings with no insult, blame or threat are not an attack. OFF by default; needs reader "hermit" (PTB_SPAM_NOT_ATTACK)
    who_presses: Optional[bool] = None                      # pressure is by the person who asks again after a no; a refusal is a boundary (escalation prompt wording and a rule guard). OFF by default; needs reader "hermit" (PTB_WHO_PRESSES)
    action_fixes: Optional[bool] = None                     # fixes of the action indicators (TA-1 polite closers, TA-6 refusal reader, an apology does not cancel). OFF by default; only used with the tension layer ON (PTB_ACTION_FIXES)
    model_v2: Optional[bool] = None                         # the finalised model text (docs/FEM_THEORETICAL_MODEL.md): prompt wording, kind of I, threat alone, pursuit, delay rule and the four forms of the quiet track. OFF by default; needs reader "hermit" (PTB_MODEL_V2)
    model_v2_parts: Optional[list[Literal["prompt", "threat", "pursuit", "delay", "quiet"]]] = Field(None, max_length=5)      # which parts of model_v2 are on; left out, all five. Only used with model_v2 ON (PTB_MODEL_V2_PARTS)
    tension_prompt: Optional[Literal["v1", "v2"]] = None    # the tension layer's instructions: v1 (first prompt) or v2 (baseline guard, 14C). Left out: v2 when the layer is ON (PTB_TENSION_PROMPT). Only used with the layer ON
    family: Optional[Literal["hermit", "phantom", "both"]] = None            # which engine reads: Hermit (the default, escalation tracking), Phantom (community health, the 13 signals, badges, alerts, Vibe Check) or both. Phantom needs HERMIT_PHANTOM=1 (config.phantom_enabled)
    tracks_model: Optional[str] = Field(None, max_length=120, pattern=r"^[A-Za-z0-9._:/\-]+$")      # the model the person chose to read the Tracks (tracks_models.py). Left out, the suggested one reads them. Ignored by the word rules.


class ContextIn(Strict):
    key: Literal["general", "workplace", "customer_service", "online_community", "private", "public_institutions", "government"]            # "government" is the old name of public_institutions: accepted, never shown
    areas: list[str] = Field(default_factory=list, max_length=20)
    banter: Optional[Literal["strict", "standard", "relaxed"]] = None                    # how much friendly teasing the reading of exchanges lets pass. Left out, the context's own level is used (contexts.banter_default)

    @field_validator("areas")
    @classmethod
    def _short(cls, v):
        if any(len(a) > 60 for a in v): raise ValueError("area")
        return v


class FocusIn(Strict):
    categories: list[str] = Field(default_factory=list, max_length=12)
    questions: list[str] = Field(default_factory=list, max_length=60)
    free_text: Optional[str] = Field(None, max_length=300)
    none: bool = False                                                                           # no category is taken under consideration (an empty list still means all): only the tracks that were ticked are read

    @model_validator(mode="after")
    def _known(self):
        if any(c not in categories.KEY_OF for c in self.categories) or any(q not in categories.SUB_BY_ID for q in self.questions): raise ValueError("focus")
        if self.none and (self.categories or self.questions or (self.free_text or "").strip()): raise ValueError("focus")          # "none" and a pick contradict each other
        return self


class TracksMinIn(Strict):
    """The person's minimums for a direction of a track (tracks.minimums): messages with the wording, and messages read. Left out = the measured defaults (4 and 12)."""
    hits: Optional[int] = Field(None, ge=tracks.MIN_HITS_RANGE[0], le=tracks.MIN_HITS_RANGE[1])
    read: Optional[int] = Field(None, ge=tracks.MIN_READ_RANGE[0], le=tracks.MIN_READ_RANGE[1])


class SafetyReadIn(Strict):
    model: str
    passes: list[str] = ["coercion", "hate"]
    engine: Literal["ollama", "claude_cli"] = "ollama"      # claude_cli: the person's Claude login on this computer; the words go to Anthropic, so the tick (consent) is needed
    consent: bool = False

    @field_validator("passes")
    @classmethod
    def _passes(cls, v):
        if not v or any(p not in safety_ai.PASSES for p in v) or len(set(v)) != len(v): raise ValueError("passes")
        return v


class HermitReadIn(Strict):
    model: Optional[str] = None                             # None: the default of the engine
    engine: Literal["ollama", "claude_cli"] = "claude_cli"  # the Claude login is the default reader (owner, 2026-11-19); the tick (consent) is still needed
    consent: bool = False
    tension: Optional[bool] = None                          # also read the six tense signals (tension_ai.py). OFF by default (None = config.tension_layer())
    teach: bool = False                                     # keep the masked prompts and answers in memory so the person can save them as teaching examples (a separate step; nothing is written until then)


class PredictReasonsIn(Strict):
    engine: Literal["ollama", "claude_cli"] = "ollama"
    model: str
    consent: bool = False
    forecast: dict = Field(default_factory=dict)


class ExtraTracksIn(Strict):
    tracks: list[str] = Field(default_factory=list, max_length=5)


class FemStagesIn(Strict):
    apply: bool


class FemIn(Strict):
    reader_model: Optional[str] = Field(None, max_length=120, pattern=r"^[A-Za-z0-9._:/\-]+$")          # an Ollama model of this computer that reads the chat first (the AI reader); left out = word rules only. The same chat, time frame, volume and context as the run
    apply: Optional[bool] = None          # step H: put FEM's stages into the Core's answer (the "escalation" part of the reply), so the pages show FEM's reading; default off, the Core's answer is returned as it is
    profile: Optional[Literal["general", "gaming_adults", "gaming_shooter", "gaming_team", "gaming_casual", "kids"]] = None          # the setting FEM reads with; left out = the context decides (Gaming and adults for the gaming area of an Online community, General otherwise; Kids only when chosen)
    order_fallback: bool = True          # a chat with too few times and reply links is read from words and message order only (loud track; quiet track off) and says so. FEM always reads; False restores the strict gate


class PolicyItemIn(Strict):
    id: str = Field(max_length=64)
    categories: list[str] = Field(max_length=16)
    enabled: bool = True


class LinkIn(Strict):
    url: str = Field(min_length=8, max_length=2000)


class PoliciesIn(Strict):
    """The community's policy list: a version and policies (id, categories, on or off). Checked again by offence_policy.PolicyList.make; HR-SAFETY is added there and cannot be sent."""
    version: str = Field(max_length=64)
    items: list[PolicyItemIn] = Field(default_factory=list, max_length=50)


class LiveLineIn(Strict):
    who: str = Field(min_length=1, max_length=80)
    text: str = Field(min_length=1, max_length=500)
    t: float = Field(ge=0, le=4102444800)


class LiveReadIn(Strict):
    """What the live Radar has heard so far, to be read by one engine (POST /api/live/read): by its word rules, or, when `ai` names an AI engine, by the Hermit AI reader. Behind the gateway only the gateway sets `ai`."""
    engine: Literal["hermit", "phantom"]
    messages: list[LiveLineIn] = Field(min_length=1, max_length=120)
    sensitivity: Literal["careful", "balanced", "sensitive", "very_sensitive"] = "balanced"
    context: Literal["private", "workplace", "customer_service", "online_community"] = "online_community"      # the situation picked on the Radar
    ai: Optional[EngineIn] = None
    newest: Optional[int] = Field(None, ge=1, le=30)       # with `ai`: only the newest this-many lines are read for marks; the earlier lines are shown to the AI as what was said before


class SourceAnalyseIn(Strict):
    policies: Optional[PoliciesIn] = None
    engine: Optional[EngineIn] = None                      # the chosen reader; none = the word rules, as before
    light: Optional[bool] = None                           # Wizard: the High Risk layer is left out of the AI reading, so the other layers get the AI slots sooner
    mood: Optional[bool] = None                            # Wizard: one more light AI pass marks each message positive or negative (mood_ai.py); the result gets `mood`
    alongside: Optional[Literal["ollama"]] = None          # Ollama reads too, beside an AI reader (alongside.py): it never changes the result
    timeframe: Optional[TimeframeIn] = None                # the choices of the Analytics steps, as for an uploaded file; left out = everything, Balanced
    volume: Optional[VolumeIn] = None
    sensitivity: Optional[Literal["careful", "balanced", "sensitive", "very_sensitive"]] = None
    tracks: list[str] = Field(default_factory=lambda: ["escalation"], max_length=5)          # as for an uploaded file; left out = escalation, which the stage pages (FEM, TEM, DEM), Traction, the profiles and the forecast are drawn from

    @field_validator("tracks")
    @classmethod
    def _tracks(cls, v):
        if any(t not in tracks.KEYS for t in v) or len(set(v)) != len(v): raise ValueError("tracks")
        return v


def policy_list_of(p: Optional[PoliciesIn]):
    """(the PolicyList, None) or (None, the 422 answer). No list sent = only the built-in HR-SAFETY policy."""
    try: return offence_policy.PolicyList.make(p.version if p else "default", [i.model_dump() for i in p.items] if p else []), None
    except ValueError as e: return None, err(422, "invalid_policies", str(e))


class AnalyseIn(Strict):
    upload_id: str = Field(max_length=64)
    light: Optional[bool] = None                           # Wizard: the High Risk layer is left out of the AI reading
    mood: Optional[bool] = None                            # Wizard: the mood pass (mood_ai.py)
    timeframe: TimeframeIn
    volume: VolumeIn
    sensitivity: Literal["careful", "balanced", "sensitive", "very_sensitive"]
    engine: EngineIn
    context: ContextIn
    focus: Optional[FocusIn] = None
    tracks: list[str] = Field(default_factory=list, max_length=5)                          # the tracks ticked on the Focus step (tracks.KEYS); none = nothing is added to the result
    tracks_min: Optional[TracksMinIn] = None                                               # the person's minimums for a direction (messages with the wording, messages read)
    policies: Optional[PoliciesIn] = None                                                  # the community's policy list; none = only HR-SAFETY. The result gets a `policy` block (policy_match.py)
    alongside: Optional[Literal["ollama"]] = None                                          # Ollama reads too, beside an AI reader (alongside.py): it never changes the result
    teach_keep: Optional[bool] = None                                                      # the tick "Keep what the AI read ...": the masked messages are held in memory beside the job for the check and the teaching files (tracks_teach). Ignored by the word rules.

    @field_validator("tracks")
    @classmethod
    def _tracks(cls, v):
        if any(t not in tracks.KEYS for t in v) or len(set(v)) != len(v): raise ValueError("tracks")
        return v


class EstimateIn(Strict):
    upload_id: str = Field(max_length=64)
    timeframe: TimeframeIn
    volume: VolumeIn
    engine: EngineIn
    tracks: list[str] = Field(default_factory=list, max_length=5)                          # the tracks ticked on the Focus step: with an AI engine the Tracks pass adds calls to the time and the price

    @field_validator("tracks")
    @classmethod
    def _tracks(cls, v):
        if any(t not in tracks.KEYS for t in v) or len(set(v)) != len(v): raise ValueError("tracks")
        return v


class TurnIn(Strict):
    role: Literal["user", "assistant"]
    text: str = Field(max_length=config.CHAT_MAX_TURN)


LOGIN_HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#080b10"><title>Felixa Hermit: sign in</title>
<style>*{box-sizing:border-box}body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:24px;background:radial-gradient(ellipse 80% 55% at 50% 36%,#2a1a08 0,#10100f 38%,#06080c 100%);color:#f3f6fb;font:16px/1.45 -apple-system,system-ui,sans-serif}
main{width:min(380px,100%);text-align:center}h1{font-size:24px;margin:0 0 6px}p{margin:0 0 18px;color:#b3a995}
input{width:100%;height:48px;border-radius:12px;border:1px solid rgba(236,198,128,.5);background:#100e0b;color:#f5efe4;padding:0 14px;font:inherit;font-size:17px;text-align:center;letter-spacing:.06em}
button{margin-top:12px;width:100%;height:48px;border:0;border-radius:12px;background:linear-gradient(180deg,#ffb347,#e08a1e);color:#1a1203;font:inherit;font-weight:700;font-size:17px}
#m{min-height:24px;margin-top:12px;color:#f0a09a}</style></head><body><main><h1>Felixa Hermit</h1><p>Type the access code from the Terminal on the computer that runs Hermit.</p>
<form id="f" autocomplete="off"><input id="c" type="password" inputmode="text" autocapitalize="off" autocorrect="off" spellcheck="false" aria-label="Access code" placeholder="Access code"><button type="submit">Open Hermit</button></form><div id="m" role="status"></div></main>
<script>(function(){var f=document.getElementById('f'),c=document.getElementById('c'),m=document.getElementById('m');
function go(code){m.textContent='';return fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code:code})}).then(function(r){return r.json().then(function(j){return{r:r,j:j}})}).then(function(o){if(o.r.ok){location.replace('/');return true}m.textContent=o.j&&o.j.message||'That did not work.';return false}).catch(function(){m.textContent='Hermit could not be reached.';return false})}
f.addEventListener('submit',function(e){e.preventDefault();if(c.value)go(c.value)});
var h=decodeURIComponent((location.hash||'').replace(/^#/,''));if(h){history.replaceState(null,'','/login.html');go(h).then(function(ok){if(!ok)c.focus()})}else c.focus()})();</script></body></html>"""


class AiReadIn(Strict):
    prompt: str = Field(min_length=1, max_length=60000)          # the instructions and the pasted text of an Environment research step (hermit-app); never a chat
    engine: Optional[EngineIn] = None                            # none = the default AI: Claude (testing only), else Ollama

    @field_validator("prompt")
    @classmethod
    def _text(cls, v):
        if not v.strip(): raise ValueError("prompt")
        return v


class ChatIn(Strict):
    upload_id: Optional[str] = Field(None, max_length=64)
    job_id: Optional[str] = Field(None, max_length=64)
    message: str = Field(min_length=1, max_length=config.CHAT_MAX_MESSAGE)
    history: list[TurnIn] = Field(default_factory=list, max_length=40)       # only the last 10 are used
    engine: Optional[EngineIn] = None            # the engine of the Engine step; none or "rules" = pick the default AI
    ai: bool = True                              # false = ready-made answers only (the person said no to the cloud tick)
    pattern_id: Optional[str] = Field(None, max_length=120)      # "Explain this pattern": the `uid` (or `id`) of a pattern of the result; the answer is about that pattern only

    @field_validator("message")
    @classmethod
    def _text(cls, v):
        if not v.strip(): raise ValueError("message")
        return v


class RouteIn(Strict):
    text: str = Field(min_length=1, max_length=300)


class KeyIn(Strict):
    key: str = Field(min_length=8, max_length=400, pattern=r"^\S+$")


# ---- application -------------------------------------------------------------------------------------------------------------------------------------------------------------------

def too_big_text(path: str, container: bool = True) -> str:
    """The plain words for a request that is over its cap. A chat file that is over the cap that was set on purpose (PTB_MAX_UPLOAD_MB) names that figure; everything else is about the memory of this computer, and no figure is
    invented (limits.py). The small JSON routes just say it is too big."""
    if path == "/api/upload":
        return fm.over_set_limit(limits.explicit_mb()) if limits.too_big_message_is_the_set_cap(container) else fm.TOO_BIG_MEMORY
    return fm.TOO_BIG_MEMORY if path in ("/api/ocr", "/api/transcribe") or (path.startswith("/api/ocr/") and path.endswith("/confirm")) else "That is too big."


class SizeLimit:
    """Pure ASGI guard: refuses a request whose body is over the cap, by header and by counting bytes as they arrive. The cap of a file route is what the memory of this computer holds (limits.body_cap), or the one the
    owner set; the JSON routes have a small cap of their own. The body that is refused is read to its end and thrown away (never kept) before the 413 is sent: a browser that is still sending gets the answer, and not a
    broken connection that it would show as "the server did not answer"."""
    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http": return await self.app(scope, receive, send)
        cap = limits.body_cap(scope["path"])
        if cap is None: cap = config.MAX_JSON_BODY
        cl = dict(scope["headers"]).get(b"content-length")
        if cl is not None and cl.isdigit() and int(cl) > cap: return await self._refuse(scope, receive, send, False)
        seen = 0; refused = False; complete = False

        async def counted():
            nonlocal seen, refused, complete
            msg = await receive()
            if msg["type"] == "http.request":
                complete = not msg.get("more_body", False)
                seen += len(msg.get("body", b""))
                if seen > cap: refused = True; return {"type": "http.disconnect"}
            return msg
        started = False

        async def guarded_send(m):
            nonlocal started
            if refused and not started: return
            started = started or m["type"] == "http.response.start"
            await send(m)
        await self.app(scope, counted, guarded_send)
        if refused and not started: await self._refuse(scope, receive, send, complete)

    async def _refuse(self, scope, receive, send, complete: bool):
        while not complete:                                               # the rest of the body is read and dropped
            msg = await receive()
            if msg["type"] != "http.request": break                       # the client went away
            complete = not msg.get("more_body", False)
        r = err(413, "too_large", too_big_text(scope["path"]))
        await r(scope, receive, send)


class CrossSite:
    """Pure ASGI guard: a request that another site caused may only read. A browser says where a request comes from (Sec-Fetch-Site: same-origin, same-site, cross-site or none). Anything other than GET, HEAD or
    OPTIONS to /api with a value that is not same-origin or none (that is, from another site, or from another port of this computer) is refused with 403 before it is read: another page cannot fill the store, start
    the picture reader, set a key or stop a run. A request without the header (curl, the tests, an old browser) counts as the page's own, like the review routes always did, unless it carries an Origin that is not this server's own host (an old browser that posts for another site)."""
    SAFE = frozenset({"GET", "HEAD", "OPTIONS"})

    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope.get("method", "GET").upper() not in self.SAFE and scope["path"].startswith("/api"):
            sites = {v.decode("latin-1").strip().lower() for k, v in scope["headers"] if k == b"sec-fetch-site"}                 # every copy of the header counts
            if sites - {"", "same-origin", "none"}: return await err(403, "forbidden", "That is not allowed from another site.")(scope, receive, send)
            if not (sites - {""}):                                                                                              # no Sec-Fetch-Site (an old browser): the Origin of a page that posts must be this server's own host
                h = {k: v.decode("latin-1").strip().lower() for k, v in scope["headers"] if k in (b"origin", b"host")}
                if h.get(b"origin") and urlsplit(h[b"origin"]).netloc != h.get(b"host", ""): return await err(403, "forbidden", "That is not allowed from another site.")(scope, receive, send)
        await self.app(scope, receive, send)


class PageFiles(StaticFiles):
    """The page's own files, and nothing else: the page tests (web/tests) and the notes for developers (*.md) are not served, nor is any file or folder whose name starts with a dot. The check is on the name,
    in lower case (the Mac's disk does not tell README.MD from readme.md), so it holds however the address is written."""
    @staticmethod
    def private(path: str) -> bool:
        parts = [p for p in path.replace("\\", "/").lower().split("/") if p and p != "."]
        return bool(parts) and (parts[0] == "tests" or parts[-1].endswith(".md") or any(p.startswith(".") for p in parts))

    async def get_response(self, path, scope):
        if self.private(path): raise StarletteHTTPException(404)
        return await super().get_response(path, scope)


class AppFiles(PageFiles):
    """The Hermit app's files (index.html, manifest, sw.js, icons, demo/): as PageFiles, and the Python scripts and the figures' sources of the folder are not served either."""
    @staticmethod
    def private(path: str) -> bool:
        return PageFiles.private(path) or path.lower().endswith((".py", ".pyc"))


def hangup_ends_like_term():
    """Closing the terminal sends SIGHUP to the server's process group. With no handler the server dies at once and runs no clean-up, and the `claude` children (each is in a group of its own, callers._spawn, so that a Stop
    reaches everything they started) go on until their time limit. So SIGHUP is given to the handler that SIGTERM has (uvicorn's: it stops the server in order, and the end of the lifespan below ends every child). Only in the
    main thread, only when SIGHUP still does the default (a program started with `nohup` ignores it on purpose) and only when SIGTERM has a handler of Python's (under uvicorn it has). Returns the handler to put back, or None."""
    try:
        if threading.current_thread() is not threading.main_thread(): return None
        term = signal.getsignal(signal.SIGTERM); hup = signal.getsignal(signal.SIGHUP)
        if hup is not signal.SIG_DFL or not callable(term): return None
        signal.signal(signal.SIGHUP, term); return hup
    except (AttributeError, ValueError, OSError):                              # no SIGHUP on this system, or not the main thread of the main interpreter
        return None


def _sweep_pictures() -> None:
    """Drops the picture sessions that have expired (the text read from pictures is held in memory for EXPIRY_SECONDS)."""
    s = ocr_routes.sessions; fn = getattr(s, "sweep", None)
    if fn is not None: fn(); return
    with s._lock: s._purge()


def _sweep_review_runs() -> None:
    """Drops the runs of "Evaluate against my reviews" that have expired (numbers and names of behaviours; never a quote)."""
    from . import review_eval
    with review_eval._LOCK: review_eval._purge()


def _sweep_caches() -> None:
    """When nothing is held (no upload, no job, no picture session), the caches that have words and sentences of a chat as keys are emptied (the hand-off screen's word readers and the wording guard's `forms`): the page
    says that nothing of the chat is kept after an hour. Only plain `functools` caches are touched, and only these: the others hold no chat (and are expensive to build again)."""
    if store.counts() != (0, 0) or ocr_routes.sessions.counts(): return
    from . import wording, hints
    for mod, names in ((handoff_extra, ("_segment", "_decode", "_tight_text")), (wording, ("forms",))):
        for name in names:
            clear = getattr(getattr(mod, name, None), "cache_clear", None)
            if callable(clear): clear()
    cache = getattr(hints, "_NAME_LABEL_CACHE", None)                          # the names of the speakers (up to 512) are keys of this dict
    if isinstance(cache, dict): cache.clear()
    re.purge()                                                                  # and `re` keeps the patterns it compiled for them


def housekeeping() -> Sweeper:
    """The timer that drops what has expired every SWEEP_SECONDS, so that "your upload and results are forgotten after an hour" is true also when nobody asks the server anything."""
    return Sweeper([store.sweep, ingest.sweep_held, _sweep_pictures, _sweep_review_runs, _sweep_caches], SWEEP_SECONDS)


def seal_storage() -> None:
    """Shared files and saved reviews on the server's disk: see atrest.py."""
    atrest.seal_all("engine", ingest.seal_jobs() + [lambda: atrest.seal_rows(str(RS.db_path()), "reviews", "id", ("excerpts", "context_before"))])


@contextlib.asynccontextmanager
async def _lifespan(app):
    callers.set_stopped(False); undo = hangup_ends_like_term(); sweeper = housekeeping().start()
    seal_storage()                                                            # does nothing until a storage key is set (atrest.py)
    yield
    sweeper.stop()
    callers.set_stopped(True); callers.kill_live_children()                  # server stop: no `claude` child is left running
    if undo is not None:
        with contextlib.suppress(Exception): signal.signal(signal.SIGHUP, undo)      # as before: uvicorn then passes the signal on, and the process ends by it, as it does for SIGTERM


class RateLimit:
    """At most `n` chat requests per minute, all callers together (a one-person local app). In memory."""
    def __init__(self, n: int, per: float = 60.0): self.n, self.per, self.t = n, per, deque()

    def hit(self) -> bool:
        now = time.monotonic()
        while self.t and now - self.t[0] > self.per: self.t.popleft()
        if len(self.t) >= self.n: return False
        self.t.append(now); return True


async def watch_disconnect(request, r: reading.Reading, pause: float = 0.05) -> None:
    """A page that is closed (or a Stop that closes the request) stops the reading it started: nobody is left to ask for the answer. The body of the request has been received by now, so the server's `receive` waits
    for the one thing that can still come: the end of the connection. (It does not poll `request.is_disconnected()`: behind the middleware that sets the headers that call is cancelled before the server has looked at the
    connection again, and a closed connection is never noticed; measured on a real server, see tests/test_upload_no_limits.py.) Ends when the reading ends or is stopped."""
    try:
        while not r.cancel.is_set():
            message = await request.receive()
            if message.get("type") == "http.disconnect": r.cancel.set(); return
            await asyncio.sleep(pause)                                       # (anything else that arrives is not a reason to stop, and not a reason to spin)
    except asyncio.CancelledError: pass


def _upload_mb():
    """The cap that was set on purpose with PTB_MAX_UPLOAD_MB, in megabytes (a whole number when it is one), or None: no fixed limit."""
    mb = limits.explicit_mb()
    return None if mb is None else (int(mb) if mb == int(mb) else mb)


def create_app() -> FastAPI:
    app = FastAPI(title="Pre-Toxic Behaviour (PTB)", version=APP_VERSION, docs_url=None, redoc_url=None, openapi_url=None, lifespan=_lifespan)
    limiter = RateLimit(config.CHAT_PER_MINUTE); app.state.chat_limiter = limiter
    app.add_middleware(SizeLimit)
    serve_hermit_app = not (WEB_DIR / "index.html").is_file() and (APP_DIR / "index.html").is_file()      # web/ has no page of its own: the Hermit app is served at / (see the mount at the end of create_app)
    app.add_middleware(CrossSite)
    hosts = ["localhost", "127.0.0.1", "[::1]", "testserver"] + [h for h in (__import__("os").getenv("PTB_ALLOWED_HOSTS") or "").split(",") if h.strip()]
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)
    from . import access
    access.code()                                                             # a code that is too short stops the start here, in plain words
    app.add_middleware(access.Gate)                                           # outermost: with PTB_ACCESS_CODE set, anything from outside this computer needs the code first (access.py)
    app.include_router(access.router)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        parents.ORG.set(unquote(request.headers.get("x-hermit-org", ""))[:200])          # the gateway names the organization of the session; a copy without a gateway has none
        resp = await call_next(request)
        if request.url.path.startswith("/api"): resp.headers["Cache-Control"] = "no-store"
        else: resp.headers.setdefault("Cache-Control", "no-cache")           # the page files are checked again each time, so an update shows at once
        resp.headers.setdefault("X-Content-Type-Options", "nosniff"); resp.headers.setdefault("Referrer-Policy", "no-referrer"); resp.headers.setdefault("X-Frame-Options", "DENY")
        master = config.master_url()                                          # PTB_MASTER_URL unset: connect-src stays 'self' and the headers are exactly as before; set: that one origin is added (contributing chats, docs/CONTRIBUTE_API.md)
        connect = "connect-src 'self'" + (" " + master if master else "")
        if serve_hermit_app and not request.url.path.startswith("/api"):                              # the Hermit app is one file with its own inline scripts and styles (hermit-app/index.html); it talks to /api only
            resp.headers.setdefault("Content-Security-Policy", "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; " + connect + "; frame-src 'self' data: blob:; frame-ancestors 'none'")
        resp.headers.setdefault("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; " + connect + "; frame-ancestors 'none'")
        return resp

    @app.exception_handler(RequestValidationError)
    async def _bad(request, exc): return err(422, "invalid_request", "That did not work. Check your choices and try again.")

    @app.exception_handler(StarletteHTTPException)
    async def _http(request, exc):
        if exc.status_code == 404: return err(404, "not_found", "Not found.")
        if exc.status_code == 405: return err(405, "method_not_allowed", "That is not allowed here.")
        return err(exc.status_code, "error", "That could not be done.")

    @app.exception_handler(Exception)
    async def _boom(request, exc):
        log.error("unhandled %s", type(exc).__name__)
        return err(500, "internal", "Something went wrong. Nothing was saved.")

    def resolve_engine(e: EngineIn):
        """(engine dict with the model filled in, None) or (None, an error response). The same checks for an analysis and for the chat."""
        eng = {"key": e.key, "model": e.model, "mode": estimate.normalise_mode(e.mode) if e.key != "rules" else None}
        if e.family and e.family != "hermit":
            if not config.phantom_enabled(): return None, err(400, "phantom_off", "The Phantom engine is not switched on here.")
            eng["family"] = e.family
        if e.reader == "hermit":
            if e.key not in hermit_reader.ENGINES: return None, err(400, "reader_not_allowed", "The Hermit reader needs an AI engine.")
            eng["reader"] = "hermit"
            if e.tension_layer is not None: eng["tension_layer"] = e.tension_layer
            if e.tension_indicators is not None: eng["tension_indicators"] = list(e.tension_indicators)
            for opt in ("banter_guard", "spam_not_attack", "who_presses", "action_fixes", "model_v2", "tension_prompt"):
                if getattr(e, opt) is not None: eng[opt] = getattr(e, opt)
            if e.model_v2_parts is not None: eng["model_v2_parts"] = list(e.model_v2_parts)
        elif e.tension_layer: return None, err(400, "tension_needs_hermit", "The tension layer works with the Hermit reader only.")
        elif any(getattr(e, opt) for opt in ("banter_guard", "spam_not_attack", "who_presses", "action_fixes", "model_v2")) or e.tension_prompt: return None, err(400, "options_need_hermit", "These options work with the Hermit reader only.")
        if e.key == "ollama":
            models = callers.ollama_models()
            if models is None: return None, err(400, "ollama_unavailable", callers.plain("ollama_unreachable") + " Start Ollama, or choose another engine.")
            if not eng["model"]: eng["model"] = callers.default_ollama_model(models)
            if not eng["model"] or eng["model"] not in [m["id"] for m in models]: return None, err(400, "model_not_found", callers.plain("ollama_model_missing"))
        elif e.key == "anthropic":
            if e.consent_cloud is not True: return None, err(400, "consent_required", "To use Anthropic, tick the box that says your text is sent to Anthropic.")
            if not secrets_mem.has_key(): return None, err(400, "no_key", "Add your Anthropic API key first.")
            eng["model"] = eng["model"] or config.ANTHROPIC_DEFAULT_MODEL; eng["consent"] = True             # the tick was checked just above; the Hermit reader asks for it again
        elif e.key == "openai":
            if e.consent_cloud is not True: return None, err(400, "consent_required", "To use OpenAI, tick the box that says your text is sent to OpenAI.")
            if not secrets_mem.has_key("openai"): return None, err(400, "no_key", "Add your OpenAI API key first.")
            eng["model"] = eng["model"] or config.OPENAI_DEFAULT_MODEL; eng["consent"] = True
            if eng["model"] not in [m for m, _ in config.OPENAI_MODELS]: return None, err(400, "model_not_found", "That model is not on the list for OpenAI.")
        elif e.key == "claude_cli":
            if e.consent_cloud is not True: return None, err(400, "consent_required", "To use Claude, tick the box that says your text is sent to Anthropic through your Claude login.")
            if not callers.claude_cli_available(): return None, err(400, "claude_cli_unavailable", callers.plain("claude_cli_missing"))
            eng["model"] = eng["model"] or config.CLAUDE_CLI_DEFAULT_MODEL; eng["consent"] = True                  # the tick was checked just above; the Hermit reader asks for it again
            if eng["model"] not in [m for m, _ in config.CLAUDE_CLI_MODELS]: return None, err(400, "model_not_found", "That model is not on the list for Claude.")
        elif e.key == "codex_cli":
            if e.consent_cloud is not True: return None, err(400, "consent_required", "To use OpenAI through your login, tick the box that says your text is sent to OpenAI.")
            if not callers.codex_cli_available(): return None, err(400, "codex_cli_unavailable", callers.plain("codex_cli_missing"))
            eng["model"] = eng["model"] or config.CODEX_CLI_DEFAULT_MODEL; eng["consent"] = True
            if eng["model"] not in [m for m, _ in config.CODEX_CLI_MODELS]: return None, err(400, "model_not_found", "That model is not on the list for OpenAI.")
        else: eng["model"] = None
        if e.tracks_model and eng["key"] != "rules":                                                       # the person chose the model that reads the Tracks: one the engine offers for them
            if not tracks_models.allowed(eng["key"], e.tracks_model, models if eng["key"] == "ollama" else None): return None, err(400, "model_not_found", "That model is not on the list for the Tracks.")
            eng["tracks_model"] = e.tracks_model
        return eng, None

    def read_alongside(jid: str, ask: Optional[str], messages: list[dict], req: dict) -> None:
        """Starts Ollama beside the chosen AI reader, when it was asked for. The word rules and Ollama itself have nothing to add to."""
        if ask != "ollama" or req["engine"]["key"] in ("rules", "ollama"): return
        eng, bad = resolve_engine(EngineIn(key="ollama", reader=req["engine"].get("reader")))
        if bad is not None: alongside.unavailable(jid); return
        caller = callers.make_caller("ollama")
        caller.incognito = incognito.build(pipeline.scope(messages, req["timeframe"], req["volume"])[0])          # the same masking as the main reading
        other = {**req, "engine": eng, "tracks": [], "tracks_min": None, "policy_list": None}

        def read() -> dict:
            other["focus_plan"] = _focus_plan(other, caller, messages)
            return pipeline.run(messages, other, caller)
        alongside.start(jid, store.job, read, cancel=getattr(caller, "cancel", None))

    # ---- Safety (FBSI): what the twenty detectors read, and the 55 alert definitions (reference data)
    @app.get("/api/safety/reads")
    def safety_reads():
        return {"version": felixa_safety.VERSION, "detectors": felixa_safety.reads(), "ai": felixa_safety.ai_reads()}

    @app.get("/api/safety/library")
    def safety_library():
        return felixa_safety.library()

    # ---- options
    @app.get("/api/contribute/config")
    def contribute_config():
        """Where the Hermit master is (PTB_MASTER_URL), for the app's "share a chat to improve Hermit" feature. Not set: 404, as if the route did not exist."""
        master = config.master_url()
        if not master: return err(404, "not_found", "Not found.")
        return {"master_url": master}

    @app.get("/api/options")
    def options():
        models = callers.ollama_models()
        anth = [{"id": i, "label": l} for i, l in config.ANTHROPIC_MODELS]
        cli = callers.claude_cli_available(); codex = callers.codex_cli_available()
        engines = [
            {"key": "rules", "label": "Word rules (no AI)", "available": True, "models": [], "note": "Runs on this computer. No AI. It finds words that say it directly. It can miss hints."},
            {"key": "claude_cli", "label": "Claude", "available": cli, "models": [{"id": i, "label": l} for i, l in config.CLAUDE_CLI_MODELS], "default_model": config.CLAUDE_CLI_DEFAULT_MODEL,
             "cloud": True, "testing_only": True, "requires_consent": True, "consent_text": CONSENT_TEXT["claude_cli"], "chat_consent_text": CHAT_CONSENT_TEXT["claude_cli"],
             "note": ("Uses the Claude command on this computer and your own Claude login. No key needed. Your chat text is sent to Anthropic." if cli else
                      "The Claude command was not found on this computer.")},
            {"key": "ollama", "label": "Felixa PTB engine", "available": models is not None, "models": models or [], "default_model": callers.default_ollama_model(models or []),
             "note": "Runs on this computer. Free. It also reads hints, but it is slower. Your text stays on this computer." if models is not None else
                     "Ollama was not found on this computer. Start Ollama to use a local AI."},
            {"key": "anthropic", "label": "Anthropic API", "available": secrets_mem.has_key(), "hidden": False, "models": anth, "default_model": config.ANTHROPIC_DEFAULT_MODEL,
             "cloud": True, "testing_only": False, "requires_consent": True, "consent_text": CONSENT_TEXT["anthropic"], "chat_consent_text": CHAT_CONSENT_TEXT["anthropic"],
             "note": "Sends your text to Anthropic. Needs your own API key. It is not free."},
            {"key": "openai", "label": "OpenAI API", "available": secrets_mem.has_key("openai"), "hidden": False, "models": [{"id": i, "label": l} for i, l in config.OPENAI_MODELS], "default_model": config.OPENAI_DEFAULT_MODEL,
             "cloud": True, "testing_only": False, "requires_consent": True, "consent_text": CONSENT_TEXT["openai"], "chat_consent_text": CHAT_CONSENT_TEXT["openai"],
             "note": "Sends your text to OpenAI. Needs your own API key. It is not free."},
            {"key": "codex_cli", "label": "OpenAI login", "available": codex, "models": [{"id": i, "label": l} for i, l in config.CODEX_CLI_MODELS], "default_model": config.CODEX_CLI_DEFAULT_MODEL,
             "cloud": True, "testing_only": True, "requires_consent": True, "consent_text": CONSENT_TEXT["codex_cli"], "chat_consent_text": CHAT_CONSENT_TEXT["codex_cli"],
             "note": ("Uses the Codex command on this computer and your own ChatGPT login. No key needed. Your chat text is sent to OpenAI." if codex else
                      "The Codex command was not found on this computer.")},
        ]
        default = "claude_cli" if cli else "rules"
        for e in engines:
            e["default"] = e["key"] == default; e["modes"] = estimate.mode_options("claude_cli" if e["key"] == "codex_cli" else e["key"], e.get("default_model"))          # codex_cli: no timing was measured; the Claude login figures are shown as the guess
            if e["key"] != "rules": e["tracks_model"] = callers.tracks_model(e["key"], e.get("default_model"), models or [])          # the model that reads the Tracks on this engine: the stronger one (the local engine: the strongest installed)
            if e["key"] == "ollama": e["tracks_models"] = {m["id"]: callers.tracks_model("ollama", m["id"], models or []) for m in (models or [])}          # the same for each model the person may choose (a bigger model than the strongest qwen2.5 stays)
            if e["key"] != "rules": e["tracks_options"] = tracks_models.options(e["key"], models or [])          # the models the person may pick for the Tracks, the suggested one first, with what was measured (tracks_models.py)
        return {
            "families": ["hermit", *(["phantom"] if __import__("ptb_app.phantom_family", fromlist=["available"]).available() else [])],          # which engines this computer can run: Master sends Phantom only where it can run
            "engines": engines, "default_engine": default,
            "categories": categories.options(),
            "tracks": tracks.options(),
            "contexts": contexts.options(), "banter_levels": contexts.banter_options(),
            "sensitivities": levels.options(), "sensitivity_step": {"title": levels.HEADING, "lead": levels.LEAD, "default": levels.DEFAULT_KEY},
            "patterns": patterns.options(), "engine_modes": estimate.options_block(),
            "timeframes": [{"key": "all", "label": "Whole chat"}, {"key": "last_days", "label": "Last number of days", "options": [7, 30, 90, 365]}, {"key": "range", "label": "Choose dates"}],
            "volumes": [{"key": "all", "label": "All messages"}, {"key": "last", "label": "The latest messages", "min": 1, "max": config.MAX_MESSAGES, "options": list(config.VOLUME_PRESETS), "default": 100, "hint": VOLUME_HINT},
                        {"key": "sample", "label": "An even spread of messages", "min": 1, "max": config.MAX_MESSAGES, "options": list(config.VOLUME_PRESETS), "default": 100, "hint": VOLUME_HINT}],
            "limits": {"max_upload_mb": _upload_mb(), "max_messages": config.MAX_MESSAGES, "min_messages": 1, "max_ai_messages": config.MAX_AI_MESSAGES},          # max_upload_mb is null: there is no fixed size limit (the memory of this computer is the only one); a number only when PTB_MAX_UPLOAD_MB is set
            "version": {"app": APP_VERSION, "engine": ptb_config.ENGINE_VERSION, "cues": ptb_config.CUE_VERSION, "risk": ptb_config.RISK_VERSION},
            "ocr": ocr_routes.options_block(),
            "transcribe": transcribe.status(),
        }

    @app.get("/api/speed")
    def speed_report():
        """The last timed runs and the middle speed, for Master. Seconds and counts only."""
        return speed.report()

    @app.post("/api/estimate")
    def estimate_run(body: EstimateIn):
        """About how long the analysis would take for this chat, in plain words, for Screening and In-depth (the word rules have no choice), and what to do when the chat has more messages than the AI reads in one run
        (`ai_limit`). It reads no message and keeps nothing."""
        up = store.upload(body.upload_id)
        if up is None: return err(404, "upload_not_found", "That file is gone. Please upload your chat again.")
        scoped, _notes = pipeline.scope(up["messages"], body.timeframe.plain(), body.volume.model_dump())
        model = body.engine.model if body.engine.key in ("claude_cli", "codex_cli", "anthropic", "openai") else None
        if body.engine.tracks_model and body.engine.key != "rules":                                   # a model that is not on the list for the tracks is not priced as another one
            installed = callers.ollama_models() if body.engine.key == "ollama" else None
            if (body.engine.key != "ollama" or installed is not None) and not tracks_models.allowed(body.engine.key, body.engine.tracks_model, installed): return err(400, "model_not_found", "That model is not on the list for the Tracks.")
        return estimate.for_chat(len(scoped), body.engine.key, model, pipeline.substantive_estimate(scoped), len(body.tracks), body.engine.tracks_model if body.engine.key != "rules" else None, "empathy" in body.tracks, tension=body.engine.reader == "hermit" and config.tension_layer(body.engine.tension_layer))

    @app.post("/api/route")
    def route(body: RouteIn):
        """Which categories a free-text question is closest to, by local keyword matching (no model, nothing stored)."""
        return {"categories": categories.route_keywords(body.text)}

    @app.put("/api/openai-key")
    def put_openai_key(body: KeyIn):
        secrets_mem.set_key(body.key, "openai"); return {"ok": True}

    @app.delete("/api/openai-key")
    def delete_openai_key():
        secrets_mem.clear_key("openai"); return {"ok": True}

    @app.put("/api/anthropic-key")
    def put_key(body: KeyIn):
        secrets_mem.set_key(body.key); return {"ok": True}

    @app.delete("/api/anthropic-key")
    def delete_key():
        secrets_mem.clear_key(); return {"ok": True}

    # ---- uploads
    def register(filename: str, raw: bytes, pasted: bool = False, shown: str | None = None):
        """Read an upload. What the file is comes from its content (`filetypes`), never from its name: a file that is not a chat gives 422 `no_text_in_file`, `not_a_text_file` or `unreadable`, with a plain
        message and none of the file in it. The log gets the kind and the code, never a byte. `shown` is the name a person gave a pasted chat: it is only shown (it never reaches the reading, which keeps the name it always had)."""
        try: parsed = parsing.parse(raw, filename, pasted=pasted)
        except parsing.TooBig as e:
            log.info("upload refused code=%s", e.code)
            return err(413, "too_large", str(e))                            # more than the memory of this computer holds (limits.py), as sent or once unpacked
        except MemoryError:
            log.info("upload refused code=too_large memory")
            return err(413, "too_large", fm.OUT_OF_MEMORY)
        except parsing.Unreadable as e:
            log.info("upload refused code=%s kind=%s", e.code, filetypes.sniff(raw, pasted))
            return ocr_routes.refusal(e, raw, pasted)                       # 422 {code, message} and, for a picture or a PDF of pictures that this computer can read, offer: "ocr"
        msgs = [{"n": i, "who": m["who"], "text": m["text"], "t": m["t"], **({"contact_only": True} if m.get("contact_only") else {}), **({"pasted": True} if m.get("pasted") else {}), **{k: m[k] for k in parsing.ID_KEYS if m.get(k)}} for i, m in enumerate(parsed.messages, 1)]
        reading.check()                                                      # a Stop that came while the last lines were read: nothing is kept
        shown = shown or filename
        uid = store.add_upload(shown, parsed.format, msgs, parsed.ignored, parsed.repeated)
        counts: dict[str, int] = {}
        for m in msgs: counts[m["who"]] = counts.get(m["who"], 0) + 1
        timed = [m["t"] for m in msgs if m["t"] is not None]
        log.info("upload kind=%s format=%s messages=%d", parsed.kind, parsed.format, len(msgs))
        return {"upload_id": uid, "filename": shown[:120], "format": parsed.format, "messages": len(msgs), "participants": [{"name": k, "messages": v} for k, v in counts.items()],
                "ignored_lines": parsed.ignored, "contact_only": parsed.contact_only, "pasted_blocks": parsed.pasted_blocks, "repeated_messages": parsed.repeated, "first_at": parsing.iso(min(timed)) if timed else None, "last_at": parsing.iso(max(timed)) if timed else None, "has_times": bool(timed),
                "preview": _preview(msgs), "warnings": parsed.warnings}

    @contextlib.asynccontextmanager
    async def watched(request: Request, rid):
        """The reading of one request: it can be asked how far it is and stopped (GET and DELETE /api/reading/{id}), and it stops when the request is closed."""
        r = reading.begin(rid) or reading.begin(None)
        token = reading.bind(r); watcher = asyncio.create_task(watch_disconnect(request, r))
        try: yield r
        finally:
            watcher.cancel(); reading.unbind(token); reading.end(r)
            await asyncio.wait({watcher}, timeout=1)                         # (the watcher is gone before the request is)

    def chosen_name(v) -> str | None:
        """The name a person gave a pasted chat: one line of at most 80 characters with no control characters, or None. It is only shown (the File tile, "Your setup", the name of a saved file); nothing is read from it."""
        if not isinstance(v, str): return None
        n = " ".join(re.sub(r"[\x00-\x1f\x7f\u2028\u2029]+", " ", v).split())
        return n[:80].strip() or None

    @app.post("/api/upload")
    async def upload(request: Request):
        try:
            form = await request.form(max_files=2, max_fields=6, max_part_size=limits.upload_cap() + limits.OVERHEAD)          # (a pasted text a little over the cap gets the answer below, not "could not read")
        except Exception:
            return err(422, "unreadable", "We could not read that. Send a file or paste your chat.")
        try:
            f = form.get("file"); text = form.get("text"); rid = form.get("read_id"); pasted = False; shown = None
            if f is not None and hasattr(f, "read"): raw = await f.read(); name = (getattr(f, "filename", "") or "conversation").replace("\\", "/").split("/")[-1]
            elif isinstance(text, str) and text.strip(): raw = text.encode("utf-8", "replace"); name = "pasted-text.txt"; shown = chosen_name(form.get("name")); pasted = True          # a pasted chat is read as always and shown under the name the person gave it (the name never changes the reading)
            else: return err(422, "unreadable", "Nothing arrived. Choose a file or paste your chat.")
        finally:
            await form.close()                                                    # the copy the form reader kept goes now: the bytes are held once
        box = not pasted and filetypes.is_container(raw)                       # an archive, a Word or Excel file or a PDF may be as big as a picture; a text file only as big as a chat file
        if len(raw) > limits.upload_cap(box): return err(413, "too_large", too_big_text("/api/upload", box))
        async with watched(request, rid if isinstance(rid, str) else None) as r:
            try: res = await run_in_threadpool(register, name, raw, pasted, shown)        # reading a PDF, an archive or a big Word file can take a while: the server keeps answering meanwhile, and the page can ask how far it is
            except reading.Cancelled: return err(409, "cancelled", fm.READING_STOPPED)
            if isinstance(res, dict) and r.cancel.is_set():                        # the Stop (or the closed page) came in the moment the chat was being kept: it is not kept, and the answer is "stopped"
                store.forget_upload(res["upload_id"]); return err(409, "cancelled", fm.READING_STOPPED)
            return res

    @app.get("/api/reading/{rid}")
    def reading_state(rid: str):
        """How far the reading of a file is (a chat file or a voice file), for the page to show while its request is open."""
        r = reading.get(rid)
        if r is None: return err(404, "reading_not_found", "That reading is not going on.")
        return {"state": "running", "progress": dict(r.progress)}

    @app.delete("/api/reading/{rid}")
    def reading_stop(rid: str):
        """Stop: the reading ends at its next step, and nothing is kept."""
        reading.stop(rid); return {"ok": True}

    @app.post("/api/transcribe")
    async def transcribe_voice(request: Request):
        """A voice file in, its text out, on this computer (transcribe.py). The sound is never written to disk. There is no limit on its size or its length: the page shows how far it is and can stop it."""
        st = transcribe.status()
        if not st["available"]: return err(503, "transcribe_unavailable", st["reason"])
        try:
            form = await request.form(max_files=1, max_fields=4, max_part_size=4096)
        except Exception:
            return err(422, "unreadable", "We could not read that. Choose a voice file.")
        try:
            f = form.get("file"); rid = form.get("read_id")
            if f is None or not hasattr(f, "read"): return err(422, "unreadable", "Nothing arrived. Choose a voice file.")
            raw = await f.read()
        finally:
            await form.close()
        if len(raw) > limits.media_budget(): return err(413, "too_large", fm.TOO_BIG_MEMORY)
        async with watched(request, rid if isinstance(rid, str) else None):
            try: return await run_in_threadpool(transcribe.transcribe, raw)
            except reading.Cancelled: return err(409, "cancelled", fm.READING_STOPPED)
            except transcribe.Unavailable as e: return err(503, "transcribe_unavailable", str(e))
            except MemoryError: return err(413, "too_large", fm.OUT_OF_MEMORY)
            except ValueError: return err(422, "not_sound", "That is not a voice file Felixa can read. Try mp3, m4a, wav or ogg.")

    @app.post("/api/demo")
    def demo(chat: str = ""):
        if chat == "sentinel": return register("sentinel-cyber-group-demo-chat.csv", SAMPLE_SENTINEL.read_bytes())
        if chat == "hate": return register("hateful-guild-demo-chat.txt", SAMPLE_HATE.read_bytes(), shown="Violence and hate demo")
        if chat == "gaming": return register("gaming-guild-demo-chat.txt", SAMPLE_GAMING.read_bytes(), shown="Gaming chat demo (toxic)")
        if chat == "black_flags": return register("black-flags-demo.txt", SAMPLE_BLACK_FLAGS.read_bytes(), shown="Black flags demo")          # read like any text file; shown under its own name
        return register("sample-workplace-chat.txt", SAMPLE.read_bytes())

    @app.delete("/api/uploads/{upload_id}")
    def forget(upload_id: str):
        store.forget_upload(upload_id); return {"ok": True}

    @app.get("/api/uploads/{upload_id}/messages")
    def upload_messages(upload_id: str):
        """The messages of an upload exactly as the file reader found them (who, text, when). For Hermit Teach: the owner's own upload, read back by the dashboard on the same computer, so the one file reader
        (every kind of file in `filetypes`) serves the Teach page too. Nothing is added or kept: the upload still expires like any other, and the caller deletes it when done."""
        up = store.upload(upload_id)
        if up is None: return err(404, "upload_not_found", "That file is gone. Please upload your chat again.")
        return {"format": up["format"], "ignored": up.get("ignored", 0), "messages": [{"n": m["n"], "who": m["who"], "text": m["text"], "at": parsing.iso(m["t"])} for m in up["messages"]]}

    # ---- analysis
    @app.post("/api/analyse")
    def analyse(body: AnalyseIn):
        up = store.upload(body.upload_id)
        if up is None: return err(404, "upload_not_found", "That file is gone. Please upload your chat again.")
        ctx_key = contexts.canonical(body.context.key)                                            # the old key "government" is public_institutions
        areas = contexts.area_labels(ctx_key, body.context.areas)
        if areas is None: return err(422, "invalid_request", "One of the areas you picked does not fit that context.")
        eng, bad = resolve_engine(body.engine)
        if bad is not None: return bad
        plist, bad_pol = policy_list_of(body.policies)
        if bad_pol is not None: return bad_pol
        if body.focus is not None and body.focus.none and not body.tracks: return err(422, "nothing_to_read", "No category and no track were picked, so there is nothing to read. Pick at least one.")
        req = {"timeframe": body.timeframe.plain(), "volume": body.volume.model_dump(), "sensitivity": body.sensitivity, "engine": eng, "context": {"key": ctx_key, "areas": areas, "banter": contexts.banter_of(ctx_key, body.context.banter)},
               "focus": body.focus.model_dump() if body.focus else None, "ignored_lines": up.get("ignored", 0), "repeated_messages": up.get("repeated", 0), "tracks": list(body.tracks),
               "tracks_min": body.tracks_min.model_dump(exclude_none=True) if body.tracks_min else None, "policy_list": plist}
        if body.light: req["light"] = True
        if body.mood: req["mood"] = True
        jid = store.new_job(body.upload_id); store.set_reader(jid, eng["key"], eng.get("model"))
        for k in [k for k in _requests if store.job(k) is None]: del _requests[k]
        for k in [k for k in _fem_last if store.job(k) is None]: del _fem_last[k]
        _requests[jid] = {k: req[k] for k in ("timeframe", "volume", "sensitivity", "context", "focus", "ignored_lines", "repeated_messages")}
        caller = callers.make_caller(eng["key"])                                                  # made now, not when the run gets its turn: Stop reaches it from the first moment (None for the word rules)
        if hasattr(caller, "cancel"): _cancellers[jid] = caller.cancel
        for k in [k for k in _meters if store.job(k) is None]: del _meters[k]
        if hasattr(caller, "tokens_in"): _meters[jid] = (caller, eng["model"])
        if caller is not None:                                                                    # names are always replaced (the Incognito tick was removed 2026-11-18; a request field `incognito` is accepted and ignored). Built from the messages the run will read: the labels P1, P2 of the prompts come from their order, so the names must get the same labels
            caller.incognito = incognito.build(pipeline.scope(up["messages"], req["timeframe"], req["volume"])[0])
        if body.teach_keep and caller is not None and req["tracks"] and eng["key"] != "rules" and RS.enabled(): caller.teach = {}              # the slot is filled by pipeline.run and moved beside the job when it is done (_work)
        if eng["key"] != "rules":                                                                 # about how many seconds the run will take (the page shows it before the AI has timed any call)
            scoped = pipeline.scope(up["messages"], req["timeframe"], req["volume"])[0]
            raw = estimate.seconds(len(scoped), eng["key"], eng["model"], eng["mode"], pipeline.substantive_estimate(scoped), len(req["tracks"]), categories=not (req["focus"] or {}).get("none"), tracks_model=eng.get("tracks_model"), empathy="empathy" in req["tracks"], tension=eng.get("reader") == "hermit" and config.tension_layer(eng.get("tension_layer")))
            light = bool(req.get("light")); fac = speed.factor(eng["key"], light)                     # the promise follows the real speed of this reader on this computer
            _promise[jid] = (eng["key"], light, raw, fac, time.monotonic())
            store.set_estimate(jid, int(round(raw * fac)))
        read_alongside(jid, body.alongside, up["messages"], dict(req))
        threading.Thread(target=_work, args=(jid, up["messages"], req, caller, parents.of_messages(up["messages"])), daemon=True, name="ptb-job").start()
        return {"job_id": jid}

    def make_upload_source(name: str, raw: bytes, label: str = ""):
        """Reads a chat file or a voice file into a source (ingest.py keeps its messages, on the hosted server until removed). A Felixa Decipher Lab export is told by what it says about itself (its schema), not by its name."""
        try: parsed = parsing.parse(raw, name)
        except parsing.TooBig as e: return err(413, "too_large", str(e))
        except MemoryError: return err(413, "too_large", fm.OUT_OF_MEMORY)
        except parsing.Unreadable as e:
            if getattr(e, "offer", None) != "transcribe": return ocr_routes.refusal(e, raw, False)
            st = transcribe.status()
            if not st["available"]: return err(503, "transcribe_unavailable", st["reason"])
            try: t = transcribe.transcribe(raw)
            except transcribe.Unavailable as u: return err(503, "transcribe_unavailable", str(u))
            except ValueError: return err(422, "unreadable", "That is not a sound file we can read.")
            lines = [ln for ln in t["text"].split("\n") if ln.strip()]
            if not lines: return err(422, "no_text_in_file", "We could not hear any speech in that file.")
            res = ingest.add_upload("Voice", "voice", "Voice recording", [{"who": "", "text": ln, "t": None} for ln in lines], needs_speakers=True)
            return res or err(409, "too_many", "That is as many sources as Radar keeps. Remove one first.")
        real = [m for m in parsed.messages if m.get("text") and not m.get("system") and not m.get("left_out")]
        if not real: return err(422, "no_text_in_file", "We found no messages in that file.")
        deci = incomplete = 0; partial = False
        try:
            head = json.loads(raw.decode("utf-8", "replace")) if raw[:1].lstrip() in (b"{", b"[") or raw.lstrip()[:1] == b"{" else None
            if isinstance(head, dict) and str(head.get("schema_version", "")).startswith("felixa.messages.privacy"):
                deci = 1; incomplete = int(head.get("incomplete_message_count") or 0); partial = bool(head.get("record_limit_reached"))
        except (ValueError, TypeError): pass
        if not deci and name.lower().endswith(".csv") and raw[:60].lstrip().startswith(b"sequence,sender_alias"): deci = 1          # its CSV has a fixed first line
        msgs = [{"who": m["who"], "text": m["text"], "t": m["t"], **({"channel": m["channel"]} if m.get("channel") else {})} for m in real]
        res = ingest.add_upload("Decipher Lab" if deci else label or "Text file", "dl" if deci else "text", parsed.format, msgs, relative=fm.RELATIVE_NOTE in parsed.warnings, incomplete=incomplete, partial=partial or parsed.total > len(real))
        return res or err(409, "too_many", "That is as many sources as Radar keeps. Remove one first.")

    @app.post("/api/sources/upload")
    async def upload_source(request: Request):
        """A chat file or a voice file into a source: read with the same readers as the Upload tab and the Transcribe tab, kept in memory only, people shown as Person A, B, C."""
        try: form = await request.form(max_files=1, max_fields=3, max_part_size=limits.upload_cap() + limits.OVERHEAD)
        except Exception: return err(422, "unreadable", "We could not read that. Choose a file.")
        try:
            f = form.get("file"); rid = form.get("read_id"); given = form.get("label")
            if f is None or not hasattr(f, "read"): return err(422, "unreadable", "Nothing arrived. Choose a file.")
            raw = await f.read(); name = (getattr(f, "filename", "") or "chat").replace("\\", "/").split("/")[-1]
        finally: await form.close()
        sound = filetypes.sniff(raw, False) in ("audio", "video")
        if len(raw) > (limits.media_budget() if sound else limits.upload_cap(filetypes.is_container(raw))): return err(413, "too_large", fm.TOO_BIG_MEMORY if sound else too_big_text("/api/upload", True))
        async with watched(request, rid if isinstance(rid, str) else None):
            label = " ".join(given.split())[:60] if isinstance(given, str) else ""          # the name the person gave a recording (the app's Record window)
            try: return await run_in_threadpool(make_upload_source, name, raw, label)
            except reading.Cancelled: return err(409, "cancelled", fm.READING_STOPPED)
            except MemoryError: return err(413, "too_large", fm.OUT_OF_MEMORY)

    link_slots = threading.Semaphore(4)          # pages being fetched at once: a slow site must not take every worker

    @app.post("/api/sources/link")
    def link_source(body: LinkIn):
        """The messages of a public web page into a source (linkfetch.py): only pages that say who wrote each message; names are replaced as for a file, and the text is kept the same way (ingest.py)."""
        if not link_slots.acquire(blocking=False): return err(429, "slow_down", "Other links are being read. Try again in a moment.")
        try: host, msgs = linkfetch.read_link(body.url)
        except linkfetch.LinkError as e: return err(422, "unreadable_link", str(e))
        except Exception as e:
            log.error("reading a link failed: %s", type(e).__name__)
            return err(422, "unreadable_link", "That page could not be read.")
        finally: link_slots.release()
        res = ingest.add_upload(host[:60], "text", "link", msgs)
        return res or err(409, "too_many", "That is as many sources as Radar keeps. Remove one first.")

    from . import phantom_family
    _live_busy = {"hermit": threading.Semaphore(2), "phantom": threading.Semaphore(1), "ai": threading.Semaphore(2)}

    @app.post("/api/live/read")
    def live_read(body: LiveReadIn):
        """The live Radar: every reading of one engine over the lines heard so far. "hermit": FEM, TEM, DEM, patterns, flags, Safety and Conflict. "phantom": its tone, flag, measure and Vibe
        readings. Word rules, unless `ai` asks for the Hermit AI reader (names are replaced before the text goes to a model). No job, no upload: nothing is added to the store and no text is kept
        (Phantom reads in a temporary folder that is deleted with it)."""
        msgs = [{"n": i, "who": m.who, "text": m.text, "t": m.t} for i, m in enumerate(body.messages, 1)]
        req = {"timeframe": TimeframeIn(mode="all").plain(), "volume": VolumeIn(mode="all").model_dump(), "sensitivity": body.sensitivity, "engine": {"key": "rules", "model": None, "mode": None},
               "context": {"key": body.context, "areas": contexts.area_labels(body.context, []) or [], "banter": contexts.banter_of(body.context, None)},
               "focus": None, "ignored_lines": 0, "repeated_messages": 0, "tracks": ["escalation"], "fem": True}
        if body.ai and body.newest: req["live_newest"] = body.newest
        if body.engine == "phantom" and not phantom_family.available(): return err(404, "not_found", "Phantom is not switched on here.")
        eng = None
        if body.ai and body.engine == "hermit":
            if body.ai.reader != "hermit": return err(400, "reader_not_allowed", "The live AI reading uses the Hermit reader.")
            eng, bad = resolve_engine(body.ai)
            if bad is not None: return bad
            req["engine"] = eng
        lock = _live_busy["ai" if eng else body.engine]
        if not lock.acquire(blocking=False): return err(429, "slow_down", "Still reading the last lines.")
        try:
            if body.engine == "phantom":
                got = phantom_family.read(req, msgs, None, lambda *a: None, pages=False)
                return {"phantom": {k: got.get(k) for k in ("status", "message", "flags", "vibe", "measures", "metrics", "guidance", "coverage")}}
            if eng is None: return {"result": pipeline.run(msgs, req, None)}
            caller = callers.make_caller(eng["key"])
            caller.incognito = incognito.build(msgs)
            return {"result": pipeline.run(msgs, req, caller), "ai": eng["key"]}
        except pipeline.AnalysisError as e:
            return err(422, e.code, e.message)
        finally:
            lock.release()

    _live_last: dict[str, float] = {}

    @app.post("/api/sources/{sid}/analyse")
    def analyse_live(sid: str, body: Optional[SourceAnalyseIn] = None):
        """Reads what a source holds right now (ingest.py: the messages of its window, in memory) with the reader named in `engine`, or with the WORD RULES when none is named: then no AI, nothing leaves this computer. The answer is a job to ask about at GET /api/jobs/{id}, like
        any analysis; the Radar page shows its result. At least 5 messages, and not twice within 5 seconds for one source. Nothing is added to what the window already holds: the copy that the job reads goes away with the other uploads."""
        if not ingest.exists(sid): return err(404, "not_found", "There is no such source.")
        plist, bad_pol = policy_list_of(body.policies if body else None)
        if bad_pol is not None: return bad_pol
        eng = {"key": "rules", "model": None, "mode": None}
        if body and body.engine:
            eng, bad = resolve_engine(body.engine)
            if bad is not None: return bad
        now = time.time()
        if now - _live_last.get(sid, 0) < 5: return err(429, "slow_down", "Wait a few seconds before reading this source again.")
        snap = ingest.snapshot(sid)
        if len(snap) < 5: return err(409, "not_enough_messages", "Radar needs at least 5 messages from this source first.")
        timeframe = body.timeframe.plain() if body and body.timeframe else TimeframeIn(mode="all").plain()
        volume = (body.volume if body and body.volume else VolumeIn(mode="all")).model_dump()
        if len(pipeline.scope([{"t": m["t"]} for m in snap], timeframe, volume)[0]) < 5:
            return err(409, "not_enough_messages", "Fewer than 5 messages fall in the period and number you chose. Pick a longer period or more messages.")
        _live_last[sid] = now
        msgs = [{"n": i, "who": m["who"], "text": m["text"], "t": m["t"], **({"channel": m["channel"]} if m.get("channel") else {})} for i, m in enumerate(snap, 1)]
        ctx_key = "online_community"
        req = {"timeframe": timeframe, "volume": volume, "sensitivity": (body.sensitivity if body else None) or "balanced", "engine": eng,
               "context": {"key": ctx_key, "areas": contexts.area_labels(ctx_key, []) or [], "banter": contexts.banter_of(ctx_key, None)}, "focus": None, "ignored_lines": 0, "repeated_messages": 0, "tracks": body.tracks if body else ["escalation"], "tracks_min": None, "policy_list": plist}
        uid = store.add_upload("Live source", "live", msgs, 0, 0)
        jid = store.new_job(uid)
        if body and body.light: req["light"] = True
        if body and body.mood: req["mood"] = True
        _arm(jid, eng, req, msgs)
        _requests[jid] = {k: req[k] for k in ("timeframe", "volume", "sensitivity", "context", "focus", "ignored_lines", "repeated_messages")}
        caller = callers.make_caller(eng["key"])                                 # None for the word rules
        if hasattr(caller, "cancel"): _cancellers[jid] = caller.cancel
        if hasattr(caller, "tokens_in"): _meters[jid] = (caller, eng["model"])
        if caller is not None: caller.incognito = incognito.build(pipeline.scope(msgs, timeframe, volume)[0])          # names are replaced before any text goes to a model
        read_alongside(jid, body.alongside if body else None, msgs, dict(req))
        threading.Thread(target=_work, args=(jid, msgs, req, caller, parents.of_messages([{**m, "n": i} for i, m in enumerate(snap, 1)])), daemon=True, name="ptb-job").start()
        return {"job_id": jid, "upload_id": uid, "messages": len(msgs), "people": len({m["who"] for m in msgs})}

    @app.get("/api/jobs/{job_id}/phantom/{page:path}")
    def phantom_page(job_id: str, page: str):
        """One of Phantom's own result pages of this run (phantom_pages.py), for the frame in the Hermit app."""
        pages = store.pages(job_id); html = (pages or {}).get(page.strip("/") or "results")
        if html is None: return err(404, "not_found", "That Phantom page is not there. Run the analysis again.")
        return HTMLResponse(phantom_pages.prepare(html, job_id, set(pages)), headers=phantom_pages.HEADERS)

    @app.get("/phantom-static/{path:path}")
    def phantom_static(path: str):
        """Phantom's own styles, scripts and images (engine/phantom/static, read only)."""
        got = phantom_pages.static_file(path)
        if got is None: return err(404, "not_found", "Not found.")
        return FileResponse(got[0], media_type=got[1], headers={"Cache-Control": "public, max-age=3600"})

    @app.get("/api/jobs/{job_id}")
    def job(job_id: str):
        j = store.job(job_id)
        if j is None: return err(404, "job_not_found", "That result is gone. Please run the analysis again.")
        out = {"state": j["state"], "progress": j["progress"]}
        if j["estimate"] is not None: out["estimate_seconds"] = j["estimate"]
        if j.get("reader"): out["reader"] = j["reader"]
        if j["state"] == "error": out["error"] = j["error"]
        if j["state"] == "done": out["result"] = j["result"]
        elif j["partial"] is not None: out["result_partial"] = j["partial"]            # the first look (stage "rules") while the AI is still reading; also kept when the run ended with an error
        if job_id in _meters:
            c, model = _meters[job_id]; out["usage"] = {"model": model, "calls": getattr(c, "calls", 0), "tokens_in": c.tokens_in, "tokens_out": c.tokens_out}
        return out

    @app.post("/api/jobs/{job_id}/tracks")
    async def job_tracks(job_id: str, body: ExtraTracksIn):
        """The tracks (and what the Escalation and Empathy pages need: the finds of FELIXA Core and the time of each message) for a run that is done and had not been asked for them, read with the WORD RULES from the same upload with the same
        time frame, volume and context. Nothing is sent to a model, nothing is kept, and the run's own results are not changed: the page adds what comes back to the ones it has."""
        j = store.job(job_id); r = _requests.get(job_id)
        if j is None or r is None: return err(404, "job_not_found", "That result is gone. Please run the analysis again.")
        if j["state"] != "done": return err(409, "result_not_ready", "There is no result to read yet. Try again in a moment.")
        up = store.job_upload(job_id)
        if up is None: return err(404, "upload_not_found", "That file is gone. Please upload your chat again.")
        wanted = [k for k in tracks_mod.KEYS if k in set(body.tracks)]
        if not wanted: return err(422, "nothing_to_read", "No track was named.")
        req = {**r, "engine": {"key": "rules", "model": None, "mode": None}, "tracks": wanted, "tracks_min": None}

        def work():
            with _slots:
                req["focus_plan"] = _focus_plan(req, None, up["messages"])
                return pipeline.run(up["messages"], req, None)
        try: res = await run_in_threadpool(work)
        except pipeline.AnalysisError as e: return err(422, e.code, e.message)
        except Exception as e:
            log.error("reading tracks failed: %s", type(e).__name__)
            return err(500, "internal", "Something went wrong while reading your chat. Nothing was saved.")
        return {k: res.get(k) for k in ("tracks", "escalation", "escalation_core", "fem", "talk_flow", "times", "tracks_note", "tracks_read") if res.get(k) is not None}

    @app.post("/api/jobs/{job_id}/fem")
    async def job_fem(job_id: str, body: FemIn):
        """FEM (the Felixa Escalation Model, experimental) beside the Core for a run that is done: the same upload, time frame, volume and context, word rules only, nothing sent to a model, nothing kept. The Core's answer is returned as well so the page can show them side by side.
        FEM says "not read" when the chat has too few times or reply links. It is not the engine of the app: nothing else uses it."""
        j = store.job(job_id); r = _requests.get(job_id)
        if j is None or r is None: return err(404, "job_not_found", "That result is gone. Please run the analysis again.")
        if j["state"] != "done": return err(409, "result_not_ready", "There is no result to read yet. Try again in a moment.")
        up = store.job_upload(job_id)
        if up is None: return err(404, "upload_not_found", "That file is gone. Please upload your chat again.")
        req = {**r, "engine": {"key": "rules", "model": None, "mode": None}, "tracks": ["escalation"], "tracks_min": None, "fem": True}
        if body.reader_model:
            installed = callers.ollama_models()
            if installed is None: return err(409, "ollama_missing", "Ollama was not found on this computer. Start Ollama to use the AI reader, or read with word rules only.")
            if body.reader_model not in [m["id"] for m in installed]: return err(400, "model_not_found", "That model is not installed in Ollama on this computer.")
            req["fem_reader"] = {"model": body.reader_model}          # only this computer's own Ollama: the chat does not leave it
        req["fem_order_fallback"] = body.order_fallback
        req["fem_profile"] = body.profile

        def work():
            with _slots:
                req["focus_plan"] = _focus_plan(req, None, up["messages"])
                return pipeline.run(up["messages"], req, None)
        try: res = await run_in_threadpool(work)
        except pipeline.AnalysisError as e: return err(422, e.code, e.message)
        except Exception as e:
            log.error("reading FEM failed: %s", type(e).__name__)
            return err(500, "internal", "Something went wrong while reading your chat. Nothing was saved.")
        if res.get("escalation") and isinstance(res.get("fem"), dict): _fem_last[job_id] = {"escalation": res["escalation"], "fem": res["fem"]}
        core_answer = res.get("escalation"); do_apply = body.apply if body.apply is not None else config.escalation_engine() == "fem"          # default: the app's engine setting (FEM's stages)
        if do_apply and core_answer and isinstance(res.get("fem"), dict): res["escalation"] = fem_as_core.overlay(core_answer, res["fem"]) or core_answer; res["escalation_core"] = core_answer
        return {k: res.get(k) for k in ("escalation", "escalation_core", "fem", "times") if res.get(k) is not None}

    @app.post("/api/jobs/{job_id}/fem/stages")
    async def job_fem_stages(job_id: str, body: FemStagesIn):
        """Step H: show FEM's stages in the Core's answer (apply true) or the Core's own answer (apply false), from the last FEM reading of this job. Nothing is read again, nothing is sent to a model, nothing is kept beyond the job."""
        if store.job(job_id) is None: return err(404, "job_not_found", "That result is gone. Please run the analysis again.")
        last = _fem_last.get(job_id)
        if last is None: return err(409, "fem_not_read", "Read the chat with FEM first.")
        return {"escalation": (fem_as_core.overlay(last["escalation"], last["fem"]) or last["escalation"]) if body.apply else last["escalation"]}

    # ---- Safety, read by a local model on demand (coercion). Only the machine's own Ollama; the person starts it, sees the time and can stop it.
    @app.get("/api/safety/ai")
    def safety_ai_options():
        models = callers.ollama_models() or []
        return {"models": [{"id": m["id"], "label": m["label"], "seconds_per_message": safety_ai.seconds_per_message(m["id"]), "advice": safety_ai.advice(m["id"])} for m in models if not m["id"].startswith(("nomic", "mxbai", "bge"))],
                "default": next((m["id"] for m in models if m["id"].startswith("qwen2.5:14b")), (models[0]["id"] if models else None)),
                "claude": {"available": callers.claude_cli_available(), "models": [{"id": i, "label": l} for i, l in config.CLAUDE_CLI_MODELS], "default": config.CLAUDE_CLI_DEFAULT_MODEL, "consent_text": CONSENT_TEXT["claude_cli"], "seconds_per_message": CLAUDE_SECONDS}}

    @app.post("/api/jobs/{job_id}/safety/read")
    async def safety_read_start(job_id: str, body: SafetyReadIn):
        j = store.job(job_id); r = _requests.get(job_id)
        if j is None or r is None: return err(404, "job_not_found", "That result is gone. Please run the analysis again.")
        if j["state"] != "done": return err(409, "result_not_ready", "There is no result to read yet. Try again in a moment.")
        up = store.job_upload(job_id)
        if up is None: return err(404, "upload_not_found", "That file is gone. Please upload your chat again.")
        cloud = body.engine == "claude_cli"
        if cloud:
            if not callers.claude_cli_available(): return err(400, "claude_cli_unavailable", callers.plain("claude_cli_missing"))
            if body.consent is not True: return err(400, "consent_required", "Tick the box to say the text may go to Anthropic first.")
            if body.model not in [i for i, _ in config.CLAUDE_CLI_MODELS]: return err(422, "model_not_installed", "That Claude model is not offered.")
        else:
            models = callers.ollama_models()
            if not models: return err(503, "ollama_unavailable", "The local Ollama is not running, so the AI reading cannot start.")
            if body.model not in [m["id"] for m in models]: return err(422, "model_not_installed", "That model is not installed in Ollama.")
        cur = _safety_reads.get(job_id)
        if cur and cur["state"] == "running": return err(409, "already_reading", "The AI is already reading this chat.")
        state = {"state": "running", "model": body.model, "done": 0, "total": 0, "started": time.monotonic(), "result": None, "error": None, "caller": None}
        _safety_reads[job_id] = state
        for k in [k for k in _safety_reads if store.job(k) is None]: del _safety_reads[k]
        req = {**r, "engine": {"key": "rules", "model": None, "mode": None}, "tracks": [], "tracks_min": None}

        def go():
            try:
                with _slots:
                    req["focus_plan"] = _focus_plan(req, None, up["messages"])
                    prepared = pipeline.start(up["messages"], req, lambda *a: None)["prepared"]
                caller = callers.make_caller("claude_cli") if cloud else callers.OllamaCaller(num_ctx=8192, num_predict=900); state["caller"] = caller
                def tick(done, total): state["done"], state["total"] = done, total
                res = asyncio.run(safety_ai.read(prepared, caller, body.model, tick, body.passes))
                if state["state"] == "running": state["state"] = "done"
                state["result"] = res
            except callers.LlmError as e:
                if state["state"] == "running": state["state"] = "error"; state["error"] = e.code
            except Exception as e:
                log.error("safety reading failed: %s", type(e).__name__)
                if state["state"] == "running": state["state"] = "error"; state["error"] = "internal"
            finally: state["caller"] = None
        threading.Thread(target=go, daemon=True).start()
        n = int(((j.get("result") or {}).get("safety") or {}).get("summary", {}).get("read") or 0)
        return {"state": "running", "model": body.model, "passes": body.passes, "estimate_seconds": int(round(n * (CLAUDE_SECONDS if cloud else safety_ai.seconds_per_message(body.model)) * len(body.passes) * (1.1 if "hate" in body.passes else 1)))}

    # ---- Hermit AI reader: every message read by the AI (cues, escalation, High Risk) in one run. The Claude login is the default and needs the tick; the local Ollama is selectable. Nothing is stored.
    @app.post("/api/jobs/{job_id}/hermit/read")
    async def hermit_read_start(job_id: str, body: HermitReadIn):
        j = store.job(job_id); r = _requests.get(job_id)
        if j is None or r is None: return err(404, "job_not_found", "That result is gone. Please run the analysis again.")
        if j["state"] != "done": return err(409, "result_not_ready", "There is no result to read yet. Try again in a moment.")
        up = store.job_upload(job_id)
        if up is None: return err(404, "upload_not_found", "That file is gone. Please upload your chat again.")
        cloud = body.engine == "claude_cli"; model = body.model or (config.CLAUDE_CLI_DEFAULT_MODEL if cloud else None)
        if cloud:
            if not callers.claude_cli_available(): return err(400, "claude_cli_unavailable", callers.plain("claude_cli_missing"))
            if body.consent is not True: return err(400, "consent_required", "Tick the box to say the text may go to Anthropic first.")
            if model not in [i for i, _ in config.CLAUDE_CLI_MODELS]: return err(422, "model_not_installed", "That Claude model is not offered.")
        else:
            models = callers.ollama_models()
            if not models: return err(503, "ollama_unavailable", "The local Ollama is not running, so the AI reading cannot start.")
            model = model or next((m["id"] for m in models if m["id"].startswith("qwen2.5:14b")), models[0]["id"])
            if model not in [m["id"] for m in models]: return err(422, "model_not_installed", "That model is not installed in Ollama.")
        cur = _hermit_reads.get(job_id)
        if cur and cur["state"] == "running": return err(409, "already_reading", "The AI is already reading this chat.")
        state = {"state": "running", "model": model, "done": 0, "total": 0, "started": time.monotonic(), "result": None, "error": None, "caller": None, "teach": [] if body.teach else None}
        _hermit_reads[job_id] = state
        for k in [k for k in _hermit_reads if store.job(k) is None]: del _hermit_reads[k]
        req = {**r, "engine": {"key": "rules", "model": None, "mode": None}, "tracks": [], "tracks_min": None}

        def go():
            try:
                with _slots:
                    req["focus_plan"] = _focus_plan(req, None, up["messages"])
                    prepared = pipeline.start(up["messages"], req, lambda *a: None)["prepared"]
                caller = callers.make_caller(body.engine) if cloud else callers.OllamaCaller(num_ctx=8192, num_predict=900); state["caller"] = caller
                def tick(done, total): state["done"], state["total"] = done, total
                res = asyncio.run(hermit_reader.read_chat(prepared, model=model, engine=body.engine, consent=body.consent, caller=caller, progress=tick, teacher=state["teach"], **({"layers": (*hermit_reader.LAYERS, "tension")} if config.tension_layer(body.tension) else {})))
                if state["state"] == "running":
                    state["state"] = "done"; state["result"] = hermit_reader.to_json(res, prepared, model)
            except Exception as e:
                log.error("hermit reading failed: %s", type(e).__name__)
                if state["state"] == "running": state["state"] = "error"; state["error"] = "internal"
            finally: state["caller"] = None
        threading.Thread(target=go, daemon=True).start()
        n = int(((j.get("result") or {}).get("safety") or {}).get("summary", {}).get("read") or 0)
        return {"state": "running", "model": model, "engine": body.engine, "estimate_seconds": int(round(n * (CLAUDE_SECONDS if cloud else safety_ai.seconds_per_message(model)) * 3))}

    @app.get("/api/jobs/{job_id}/hermit/read")
    def hermit_read_status(job_id: str):
        s = _hermit_reads.get(job_id)
        if s is None: return err(404, "not_started", "No AI reading was started for this result.")
        out = {"state": s["state"], "model": s["model"], "done": s["done"], "total": s["total"], "seconds": int(time.monotonic() - s["started"]), "error": s["error"]}
        if s["state"] == "done" and s["result"] is not None: out["result"] = s["result"]
        if s.get("teach") is not None: out["teach_count"] = len(s["teach"])
        return out

    @app.post("/api/jobs/{job_id}/hermit/teach")
    def hermit_teach_save(job_id: str):
        """Saves the held teaching examples (masked text only) to one private file on THIS computer, then forgets them. Only after a reading that was started with teach on."""
        s = _hermit_reads.get(job_id)
        if s is None or s.get("teach") is None: return err(404, "nothing_to_save", "No teaching examples were kept for this reading.")
        if s["state"] != "done": return err(409, "result_not_ready", "The reading is not finished yet.")
        if not s["teach"]: return err(404, "nothing_to_save", "No teaching examples were kept for this reading.")
        try: out = hermit_reader.write_teacher(s["teach"])
        except Exception as e:
            log.error("teaching file failed: %s", type(e).__name__); return err(500, "write_failed", "The teaching file could not be saved.")
        s["teach"] = []
        return {"ok": True, "name": out["name"], "count": out["count"]}

    @app.delete("/api/jobs/{job_id}/hermit/read")
    def hermit_read_stop(job_id: str):
        s = _hermit_reads.get(job_id)
        if s is not None and s["state"] == "running":
            c = s.get("caller")
            try:
                if c is not None: c.cancel()
            except Exception as e: log.error("stop failed: %s", type(e).__name__)
            s["state"] = "stopped"
        return {"ok": True}

    # ---- Predictive analytics: the AI adds reasons to a forecast (the numbers are made in the page by a fixed model). Same engines and the same tick as the High Risk reading.
    @app.post("/api/jobs/{job_id}/predict/reasons")
    async def predict_reasons(job_id: str, body: PredictReasonsIn):
        j = store.job(job_id); r = _requests.get(job_id)
        if j is None or r is None: return err(404, "job_not_found", "That result is gone. Please run the analysis again.")
        if j["state"] != "done": return err(409, "result_not_ready", "There is no result to read yet. Try again in a moment.")
        up = store.job_upload(job_id)
        if up is None: return err(404, "upload_not_found", "That file is gone. Please upload your chat again.")
        cloud = body.engine == "claude_cli"
        if cloud:
            if not callers.claude_cli_available(): return err(400, "claude_cli_unavailable", callers.plain("claude_cli_missing"))
            if body.consent is not True: return err(400, "consent_required", "Tick the box to say the text may go to Anthropic first.")
            if body.model not in [i for i, _ in config.CLAUDE_CLI_MODELS]: return err(422, "model_not_installed", "That Claude model is not offered.")
        else:
            models = callers.ollama_models()
            if not models: return err(503, "ollama_unavailable", "The local Ollama is not running, so the AI cannot read.")
            if body.model not in [m["id"] for m in models]: return err(422, "model_not_installed", "That model is not installed in Ollama.")
        forecast = {k: v for k, v in body.forecast.items() if k in predict_ai.CARDS and isinstance(v, dict) and isinstance(v.get("label"), str)}
        req = {**r, "engine": {"key": "rules", "model": None, "mode": None}, "tracks": [], "tracks_min": None}

        def prep():
            with _slots:
                req["focus_plan"] = _focus_plan(req, None, up["messages"])
                return pipeline.start(up["messages"], req, lambda *a: None)["prepared"]
        try:
            prepared = await run_in_threadpool(prep)
            caller = callers.make_caller("claude_cli") if cloud else callers.OllamaCaller(num_ctx=8192, num_predict=900)
            found = await predict_ai.reasons(prepared, caller, body.model, forecast)
        except callers.LlmError as e: return err(502, e.code, callers.plain(e.code))
        except Exception as e:
            log.error("prediction reasons failed: %s", type(e).__name__)
            return err(500, "internal", "Something went wrong while reading your chat. Nothing was saved.")
        return {"reasons": found, "engine": body.engine, "model": body.model}

    @app.get("/api/jobs/{job_id}/safety/read")
    def safety_read_status(job_id: str):
        s = _safety_reads.get(job_id)
        if s is None: return err(404, "not_started", "No AI reading was started for this result.")
        out = {"state": s["state"], "model": s["model"], "done": s["done"], "total": s["total"], "seconds": int(time.monotonic() - s["started"]), "error": s["error"]}
        if s["state"] in ("done", "stopped") and s["result"] is not None: out["result"] = s["result"]
        return out

    @app.delete("/api/jobs/{job_id}/safety/read")
    def safety_read_stop(job_id: str):
        s = _safety_reads.get(job_id)
        if s is not None and s["state"] == "running":
            c = s.get("caller")
            try:
                if c is not None: c.cancel()
            except Exception as e: log.error("stop failed: %s", type(e).__name__)
            s["state"] = "stopped"
        return {"ok": True}

    @app.get("/api/jobs/{job_id}/alongside")
    def second_reading(job_id: str):
        """What only Ollama marked, when it read beside the chosen reader: state off, reading, done (with items), failed or unavailable."""
        if store.job(job_id) is None: return err(404, "job_not_found", "That result is gone. Please run the analysis again.")
        return alongside.get(job_id)

    @app.delete("/api/jobs/{job_id}")
    def forget_job(job_id: str):
        alongside.stop(job_id)
        fn = _cancellers.pop(job_id, None)
        try:
            if fn: fn()                                            # Stop: nothing new goes to a model from now on, and no `claude` is left running (callers.py, `cancel`)
        except Exception as e: log.error("stop failed: %s", type(e).__name__)        # the type only; the run still ends at its next step, because its record is gone
        finally: store.forget_job(job_id)                          # the record goes in any case
        return {"ok": True}

    # ---- chat
    def available_engines() -> list[str]:
        out = ["rules"]
        if callers.claude_cli_available(): out.append("claude_cli")
        if callers.codex_cli_available(): out.append("codex_cli")
        if callers.ollama_models(): out.append("ollama")
        if secrets_mem.has_key(): out.append("anthropic")
        if secrets_mem.has_key("openai"): out.append("openai")
        return out

    def chat_reply(reply, suggestions, stage, *, settings=None, used=None, limited=False, note=None, consent=None):
        return {"reply": reply.strip(), "suggestions": (suggestions or [])[:chat.MAX_SUGGESTIONS], "settings": settings, "used": used or {"engine": "rules", "model": None},
                "limited": limited, "note": note, "consent_needed": consent, "stage": stage}

    def pick_chat_engine(e: Optional[EngineIn]):
        """(engine dict | None, consent_needed | None, error response | None, why). The engine of the Engine step first, else the default AI: Claude (testing only), else Ollama; none = None (ready-made answers).
        A cloud engine without the tick is not an error here: the reply asks for the tick (consent_needed) and the page asks once."""
        if e is not None and e.key != "rules":
            if e.key == "anthropic" and not secrets_mem.has_key(): return None, None, err(400, "no_key", "Add your Anthropic API key first."), None
            if e.key == "openai" and not secrets_mem.has_key("openai"): return None, None, err(400, "no_key", "Add your OpenAI API key first."), None
            if e.key in ("claude_cli", "codex_cli", "anthropic", "openai") and e.consent_cloud is not True:
                if e.key == "claude_cli" and not callers.claude_cli_available(): return None, None, None, callers.plain("claude_cli_missing")
                if e.key == "codex_cli" and not callers.codex_cli_available(): return None, None, None, callers.plain("codex_cli_missing")
                return None, _consent(e.key, e.model), None, None
            eng, bad = resolve_engine(e)
            if bad is None: return eng, None, None, None
            body = json.loads(bad.body)
            if body["code"] not in ("ollama_unavailable", "claude_cli_unavailable", "codex_cli_unavailable", "model_not_found"): return None, None, bad, None
            return None, None, None, body["message"]
        if callers.claude_cli_available(): return None, _consent("claude_cli", None), None, None
        models = callers.ollama_models()
        if models:
            m = callers.default_ollama_model(models)
            if m: return {"key": "ollama", "model": m}, None, None, None
        return None, None, None, None

    def _consent(key: str, model):
        model = model or (config.CODEX_CLI_DEFAULT_MODEL if key == "codex_cli" else config.CLAUDE_CLI_DEFAULT_MODEL if key == "claude_cli" else (config.OPENAI_DEFAULT_MODEL if key == "openai" else config.ANTHROPIC_DEFAULT_MODEL))
        models = callers.ollama_models(); alt = callers.default_ollama_model(models) if models else None
        text = CHAT_CONSENT_TEXT.get(key) or CHAT_CONSENT_TEXT["anthropic"]                       # what the chat prompt holds (chat.build_prompt); the page shows this same text (options -> chat_consent_text)
        return {"engine": key, "model": model, "text": text, "alternative": {"engine": "ollama", "model": alt} if alt else None}

    @app.post("/api/chat")
    async def chat_endpoint(body: ChatIn):
        if not limiter.hit(): return err(429, "rate_limited", "That is a lot of messages at once. Please wait a moment and try again.")
        up = store.upload(body.upload_id) if body.upload_id else None
        if body.upload_id and up is None: return err(404, "upload_not_found", "That file is gone. Please upload your chat again.")
        result = None
        if body.job_id:
            j = store.job(body.job_id)
            if j is None: return err(404, "job_not_found", "That result is gone. Please run the analysis again.")
            result = j["result"] if j["state"] == "done" else j["partial"]
        stage = "results" if result is not None else ("setup" if up is not None else "start")
        msg = body.message.strip(); avail = available_engines()
        if chat.needs_handoff(msg): return chat_reply(chat.HANDOFF_REPLY, [], stage)
        judged = chat.wants_judgement(msg)
        if stage == "start" or judged:                                       # nothing to talk about yet, or a question about a person: fixed wording on purpose
            reply, sugg, sett = chat.template_reply(msg, result, up, judged, avail, pattern_id=body.pattern_id)
            return chat_reply(reply, sugg, stage, settings=chat.clean_settings(sett, up, avail))
        eng, consent, bad, why = (None, None, None, None) if not body.ai else pick_chat_engine(body.engine)
        if bad is not None: return bad
        history = chat.clean_history([t.model_dump() for t in body.history])
        reply = sugg = sett = None; used = {"engine": "rules", "model": None}
        if consent is not None:
            return chat_reply("To use the AI, I need your OK to send text to Anthropic. Please tick the box below.", [], stage, consent=consent)
        if eng is not None:
            system, user, _n = chat.build_prompt(msg, history, result, up, avail, pattern_id=body.pattern_id)
            caller = callers.make_caller(eng["key"], chat=True)
            if caller is not None and up and up.get("messages"): caller.incognito = incognito.build(up["messages"])
            try:
                text, _meta = await asyncio.wait_for(caller(system, user, eng["model"] or "", chat.REPLY_SCHEMA), 100.0)
                parsed = chat.parse_model_reply(text)
                if parsed: reply, sugg, raw = parsed; sett = chat.clean_settings(raw, up, avail); used = {"engine": eng["key"], "model": eng["model"]}
                else: why = "The AI gave an answer I could not use."
            except callers.LlmError as e: why = callers.plain(e.code)
            except (asyncio.TimeoutError, Exception) as e:
                if isinstance(e, asyncio.CancelledError): raise
                why = "The AI could not be used just now."
                if hasattr(caller, "cancel"): caller.cancel()
        if reply is not None: return chat_reply(reply, sugg, stage, settings=sett, used=used)
        reply, sugg, sett = chat.template_reply(msg, result, up, False, avail, pattern_id=body.pattern_id)
        note = (why + " I am using ready-made answers." if why else chat.NO_AI_NOTE) if body.ai else "Ready-made answers are on."
        return chat_reply(reply, sugg, stage, settings=chat.clean_settings(sett, up, avail), limited=True, note=note)

    AI_READ_SYSTEM = ("You help build a short profile of an online place (a game, a channel, a community or a team) for a chat-safety tool. Follow the instructions in the message. "
                      "Use only the text you are given. Never describe or judge an individual person.")
    AI_READ_TICK = "I agree that the text I pasted (pages, reviews, comments or policies) is sent to {provider}{login} to be read. No chat is sent."

    @app.post("/api/ai/read")
    async def ai_read(body: AiReadIn):
        """One AI answer for the Environment research of the Hermit app (the app asks claude.use('sample') in claude.ai; served by this engine it asks here). Same engine choice and the same cloud tick as the chat.
        Nothing is stored and the text is not logged. The word rules cannot answer: the reply says that no AI is set up."""
        if not limiter.hit(): return err(429, "rate_limited", "That is a lot of requests at once. Please wait a moment and try again.")
        eng, consent, bad, why = pick_chat_engine(body.engine)
        if bad is not None: return bad
        if consent is not None:
            consent = dict(consent); consent["text"] = AI_READ_TICK.format(provider="Anthropic", login=" through my Claude login" if consent.get("engine") == "claude_cli" else "")
            return {"text": None, "consent_needed": consent, "used": None}
        if eng is None: return err(409, "no_ai", why or "No AI is set up on this computer. Sign in to Claude (type claude in a terminal) or install Ollama.")
        caller = callers.make_caller(eng["key"], chat=True)
        try: text, _meta = await asyncio.wait_for(caller(AI_READ_SYSTEM, body.prompt, eng["model"] or "", None), 100.0)
        except callers.LlmError as e: return err(502, "ai_failed", callers.plain(e.code))
        except (asyncio.TimeoutError, Exception) as e:
            if isinstance(e, asyncio.CancelledError): raise
            if hasattr(caller, "cancel"): caller.cancel()
            return err(504, "ai_timeout", "The AI could not answer just now. Try again.")
        return {"text": text, "consent_needed": None, "used": {"engine": eng["key"], "model": eng["model"]}}

    from . import review_routes
    app.include_router(parents.router)
    app.include_router(ingest.router)                                         # Live Source: a chat program pushes messages (ingest.py); the text stays in memory
    app.include_router(review_routes.router)                                  # Review and teaching: its own module and routes (README, "Review and teaching"); before the static mount
    from . import teach_routes
    app.include_router(teach_routes.router)                                   # Teaching files from the Tracks: its own module and routes (README, "Teaching files from the Tracks")
    app.include_router(teach_routes.empathy_router)                           # ... and the Empathy check of the same export (README, "Teaching files from the Tracks", the Empathy part)
    app.include_router(ocr_routes.make_router(register))                      # Pictures and OCR: its own module and routes (README, "Pictures and OCR"); a chat read from pictures goes through `register`; before the static mount
    from . import drive
    app.include_router(drive.make_router(store))                              # Google Drive for the Workplace (drive.py): local use only

    from . import voice_assets
    app.include_router(voice_assets.router)                                   # the speech program and models of the app's Record button; before the static mount

    if (WEB_DIR / "assets" / "favicon.png").is_file():
        @app.get("/favicon.ico", include_in_schema=False)
        def favicon(): return FileResponse(str(WEB_DIR / "assets" / "favicon.png"), media_type="image/png")
    if serve_hermit_app:
        @app.get("/login.html")
        def login_page():
            """The sign-in page of the access code (access.py), for a phone or another computer that opens the Hermit app from outside this computer (`run.sh --phone`). The link of the Terminal carries the code after a #,
            which a browser never sends to the server: the page reads it, signs in and goes on. Without it, the person types the code."""
            return HTMLResponse(LOGIN_HTML, headers={"Cache-Control": "no-store"})
    if not serve_hermit_app:
        if WEB_DIR.is_dir(): app.mount("/", PageFiles(directory=str(WEB_DIR), html=True), name="web")
        else:
            @app.get("/")
            def placeholder(): return JSONResponse({"app": "Pre-Toxic Behaviour (PTB)", "note": "The front end folder web/ was not found."})
    else: app.mount("/", AppFiles(directory=str(APP_DIR), html=True), name="hermit-app")          # no page in web/: the Hermit app is the front end (HERMIT_APP_DIR names another folder)
    return app


# ---- the first messages of an upload, as the Upload step shows them -----------------------------------------------------------------------------------------------------------------------

def _preview_reach() -> int:
    """How many messages after the shown ones the upload preview reads. handoff_extra joins one speaker's pieces of a threat when they are at most JOIN_NEAR places apart, whatever the other person wrote in between
    (so a reply between the pieces does not hide the threat), and a window has up to JOIN_MAX_MESSAGES pieces: the last piece of a window that starts at the last shown message can be (JOIN_MAX_MESSAGES - 1) * JOIN_NEAR
    places after it. pipeline.SCREEN_REACH is the number the cut of the volume and of the time frame reads on each side for the same reason, so the preview reads at least that many. (Reading only JOIN_MAX_MESSAGES
    messages, as before, showed a lead-in such as "I am going to" that the whole analysis withholds when 3 or more replies came between it and the rest.)"""
    near, most = int(getattr(handoff_extra, "JOIN_NEAR", 6)), int(getattr(handoff_extra, "JOIN_MAX_MESSAGES", 3))
    return max(1, near * (most - 1), int(getattr(pipeline, "SCREEN_REACH", 0)))


def _held_back(msgs, upto: int) -> set[int]:
    """Which of the first `upto` messages (0-based) the hand-off screens hold back, by the rules of the analysis: pipeline.start leaves out a link, email or phone number that follows the same speaker's message (it is part
    of that turn), and pipeline.prepare screens each message (the engine's screen and the app's extra screen) and one speaker's next 2 or 3 messages joined, also across a reply (up to JOIN_NEAR places apart), so a threat
    typed in pieces holds back every piece, also when the last piece comes after the shown ones: the messages after them are screened too (see `_preview_reach`). A message left out of the turns is screened alone. If
    the screen cannot run, every message is held back."""
    shown = min(upto, len(msgs)); reach = _preview_reach()
    try:
        turns: list[tuple[int, dict]] = []; after = 0
        for k, m in enumerate(msgs):
            if k >= shown and after >= reach: break
            if m.get("contact_only") and turns and turns[-1][1]["who"] == m["who"]: continue
            turns.append((k, m)); after += k >= shown
        held = {k for (k, _m), p in zip(turns, pipeline.prepare([m for _k, m in turns])) if p["hand"] and k < shown}
        kept = {k for k, _m in turns}
        return held | {k for k in range(shown) if k not in kept and pipeline.is_handoff(msgs[k]["text"])}
    except Exception as e:                                          # the type only: an exception message could hold text
        log.error("upload screen failed: %s", type(e).__name__)
        return set(range(shown))


def _preview(msgs) -> list[dict]:
    """The first PREVIEW_N messages, each cut to EVIDENCE_CHARS characters, as many as before. A message the hand-off screens hold back (a threat, self-harm) shows the same placeholder as everywhere else
    ('[message withheld]'); the wording is not shown here either. Who and when stay."""
    shown = msgs[:config.PREVIEW_N]; held = _held_back(msgs, len(shown))
    return [{"n": m["n"], "who": m["who"], "text": pipeline.WITHHELD if k in held else m["text"][:config.EVIDENCE_CHARS], "at": parsing.iso(m["t"])} for k, m in enumerate(shown)]


# ---- the typed question, as a model may see it -------------------------------------------------------------------------------------------------------------------------------------
# The answer to the model is only category ids, so nothing needs to be turned back. Contact details are hidden first (mask.py; the caller hides them once more), then every name of the chat's people in the question
# becomes P1, P2 ... (the same labels the Ask Felixa chat uses, chat_names.py), in any case and with or without accents ("marla", "MARLA", "Zoe" for "Zoë"; "Marla's" too). A name part that two people share
# ("John" for John Smith and John Doe), and the people past the 30 who wrote most, become "someone". A different spelling or a nickname is not found: that is the limit (README, "Privacy").

_STROKED = str.maketrans("łŁøØđĐ", "lLoOdD")                 # letters with a stroke have no accent to strip: they are compared as the plain letter
_PLACEHOLDER = r"\[(?:email|phone|link|address|handle)\]"                                    # what mask.py leaves: never turned into a name
_HIDDEN_MARKS = re.compile(r"[\u00ad\u200b\u200e\u200f\u202a-\u202e\u2060\ufeff]")           # marks that show nothing (a soft hyphen or a zero-width space inside a pasted name): a name is found without them
_NOT_NAMES = frozenset("you me him her them unknown system admin bot user group everyone someone nobody felixa yes none the and not all".split())       # words that are not names (as chat_names.py)
MORE_PEOPLE = 200                                           # people past the first 30 that are looked for in a question (the most active first)


def _plain(text: str) -> str:
    """The text letter for letter without accents (é is e, ł is l), so it is exactly as long as before: a name is found whether or not the person typed its accents."""
    out = []
    for c in text:
        d = unicodedata.normalize("NFD", c)
        out.append(d[0] if len(d) > 1 and unicodedata.combining(d[1]) else c)
    return "".join(out).translate(_STROKED)


def _key(name: str) -> str:
    return " ".join(_plain(unicodedata.normalize("NFC", _HIDDEN_MARKS.sub("", name))).lower().split())


def _name_parts(name: str) -> list[str]:
    """The words of a name that can stand for the person: three letters or more, also the pieces of "Anne-Marie", "D'Angelo" and "anna_k", and "Dad" for "Dad2". A tag in square brackets such as "[Work] Ben" is not a part of the name."""
    words = re.findall(r"[^\W\d_][\w'’-]*", re.sub(r"\[[^\]]*\]", " ", name))
    return [t for t in dict.fromkeys([*words, *(re.sub(r"\d+$", "", p) for w in words for p in (w, *re.split(r"[_'’-]+", w)))]) if len(t) >= 3 and t.lower() not in _NOT_NAMES]


def _names(messages) -> tuple[dict[str, str], dict[str, str]]:
    """(long, short): {name or part of a name (plain, lower case): what the model sees instead} for the people of the chat, and the same for a name of one or two letters ("Jo", "Al"), kept exactly as it is written
    (capital letters count): such a name is found only as a whole word, as in Ask Felixa (chat_names.label_map(short=True)), so that "al" in a Spanish question or "bo" in a Polish one is not taken for a person.
    The labels are the Ask Felixa ones for the 30 who wrote most; "someone" for the people after them, and for a part of a name that two people have."""
    first = chat_names.speakers({"messages": messages}, None); firstset = set(first)
    count = Counter(m["who"].strip() for m in messages if isinstance(m.get("who"), str) and m["who"].strip())
    rest = [n for n, _k in count.most_common(len(first) + MORE_PEOPLE) if n not in firstset]
    to, _back = chat_names.label_map(first, short=True, rest=rest)
    table: dict[str, str] = {}; shorts: dict[str, str] = {}
    for n, lab in to.items():
        plain_name = _plain(unicodedata.normalize("NFC", _HIDDEN_MARKS.sub("", n))).strip()
        if len(plain_name) < 3:
            if plain_name: shorts[plain_name] = lab
        elif _key(n): table[_key(n)] = lab
    parts = {n: {_key(t) for t in _name_parts(n)} for n in [*first, *rest]}
    shared = Counter(p for ps in parts.values() for p in ps)
    for n in first:
        for p in parts[n]: table.setdefault(p, to[n] if n in to and shared[p] == 1 else "someone")
    for n in rest:
        if len(n) >= 3 and n.lower() not in _NOT_NAMES and not n.isdigit(): table.setdefault(_key(n), "someone")
        for p in parts[n]: table.setdefault(p, "someone")
    return {k: v for k, v in table.items() if k and len(k) <= 120}, shorts                  # a name of more than 120 characters (an id in a table column) is not typed in a question


def _name_table(messages) -> dict[str, str]:
    """The names of three letters or more: {name or part of a name (plain, lower case): what the model sees instead}. (The names of one or two letters are in `_names`.)"""
    return _names(messages)[0]


def _odd_short_names(messages) -> dict[str, str]:
    """{name: label} for a speaker whose name has one or two letters and is also an ordinary English word, written with a capital ("A", "Hi", "Ok"): chat_names leaves such a name alone (it would hit every "a"), and
    so does the main pass of `_question_for_model`. "I" and the words that are never names ("Me", "You") are not in it. The label is the one Ask Felixa gives the person."""
    first = chat_names.speakers({"messages": messages}, None); to, _back = chat_names.label_map(first, short=True)
    return {n: f"P{i}" for i, n in enumerate(first, 1) if 0 < len(n) < 3 and n not in to and n.isalpha() and n[:1].isupper() and n != "I" and n.lower() not in _NOT_NAMES}


def _relabel_odd(text: str, odd: dict[str, str]) -> str:
    """The text with such a name replaced by its label, as written (capital letters count), only in the middle of a sentence (after a lower case letter, a digit or a comma and a space: "Does A pressure B?"), as a whole word,
    and not inside a hyphenated word or a contraction. At the start of a sentence "A" is the word "A" ("A lot of pressure?") and stays: that is the limit."""
    rx = re.compile(r"(?<=[a-z0-9,] )(?<!\w[-'\u2019] )(?:" + "|".join(re.escape(n) for n in sorted(odd, key=len, reverse=True)) + r")(?!\w)(?!-\w)(?!['\u2019](?!s\b)\w)")
    return rx.sub(lambda m: odd[m.group(0)], text)


def _question_for_model(text: str, messages) -> str:
    """The typed question with contact details hidden and the chat's people as P1, P2 ... (see above). Never raises more than a model call may: a failure here stops the optional call, and nothing is sent."""
    s = unicodedata.normalize("NFC", mask.mask_text(_HIDDEN_MARKS.sub("", text or "")))
    table, shorts = _names(messages or []); odd = _odd_short_names(messages or [])
    if not table and not shorts and not odd: return s
    if not table and not shorts: return _relabel_odd(s, odd)
    pieces = [rf"(?i:(?P<ph>{_PLACEHOLDER}))"]
    if table: pieces.append(r"(?<!\w)(?i:(?P<long>" + "|".join(re.escape(k).replace(r"\ ", r"\s+") for k in sorted(table, key=len, reverse=True)) + r"))(?!\w)")
    if shorts: pieces.append(r"(?<!\w)(?<!\w[-'\u2019])(?P<short>" + "|".join(re.escape(k) for k in sorted(shorts, key=len, reverse=True)) + r")(?!\w)(?!-\w)(?!['\u2019](?!s\b)\w)")      # a name of one or two letters: on its own, as written ("Al-Qaeda" and "Jo'burg" are not Al and Jo)
    rx = re.compile("|".join(pieces))
    out = []; last = 0
    for m in rx.finditer(_plain(s)):
        if m.group("ph"): continue
        g = m.groupdict(); out.append(s[last:m.start()]); out.append(shorts[g["short"]] if g.get("short") is not None else table.get(_key(g["long"]), "someone")); last = m.end()
    out.append(s[last:])
    return _relabel_odd("".join(out), odd) if odd else "".join(out)


def _focus_plan(req: dict, caller, messages=()) -> dict:
    """The questions to answer. A free-text question is routed by local keywords; when a model engine was chosen it may refine that (it sees only the question, with the people as P1, P2 and contact details hidden,
    and the category list), and a failure changes nothing. A question with words about danger or self-harm is never sent."""
    focus = req.get("focus"); free = ((focus or {}).get("free_text") or "").strip(); routed = None
    if free:
        routed = categories.route_keywords(free)
        if caller is not None and not chat.blocks_ai(free):
            try:
                system, user = categories.route_prompt(_question_for_model(free, messages))
                text, _ = asyncio.run(asyncio.wait_for(caller(system, user, req["engine"].get("model") or "", categories.ROUTE_SCHEMA), 60.0))
                better = categories.parse_route(text)
                if better: routed = better
            except Exception:
                pass                                              # the refinement is optional: the keyword route stands and the run goes on. (A call that ran out of time was cancelled and its child killed by the caller itself; `cancel()` would stop the whole run.)
    return categories.plan_focus(focus, routed)


class _JobGone(BaseException):
    """Raised inside a run whose job was forgotten (the user pressed cancel)."""


_cancellers: dict = {}


def _progress(jid: str):
    def cb(stage, d, t):
        if store.job(jid) is None: raise _JobGone()
        store.progress(jid, stage, d, t)
    return cb


def _mood(messages, req, caller, tick=None) -> dict:
    """Wizard's mood pass: each message positive, negative or neither. A failure leaves the rest of the result as it is and says so."""
    try:
        scoped = pipeline.scope(messages, req["timeframe"], req["volume"])[0]
        got = asyncio.run(mood_ai.read(pipeline.prepare(scoped), caller, req["engine"].get("model") or "", config.ai_parallel(req["engine"]["key"]), tick))
        return got if got["read"] else {**got, "status": "unavailable"}
    except Exception as e:
        if isinstance(e, (asyncio.CancelledError, _JobGone)): raise
        return {"status": "unavailable", "read": 0, "positive": [], "negative": []}


def _arm(jid: str, eng: dict, req: dict, messages: list) -> None:
    """The reader a run uses and about how many seconds it will take (the page shows both before the AI has timed any call); the promise follows the real speed of this reader on this computer."""
    store.set_reader(jid, eng["key"], eng.get("model"))
    if eng["key"] == "rules": return
    scoped = pipeline.scope(messages, req["timeframe"], req["volume"])[0]
    raw = estimate.seconds(len(scoped), eng["key"], eng["model"], eng["mode"], pipeline.substantive_estimate(scoped), len(req["tracks"]), categories=not (req["focus"] or {}).get("none"), tracks_model=eng.get("tracks_model"), empathy="empathy" in req["tracks"], tension=eng.get("reader") == "hermit" and config.tension_layer(eng.get("tension_layer")))
    light = bool(req.get("light")); fac = speed.factor(eng["key"], light)
    if req.get("mood"):                                              # the mood pass follows the reading: one call for each window of messages
        a = estimate.call_seconds(eng["key"], eng.get("model"))[0]; raw += len(tracks_ai.make_windows(pipeline.prepare(scoped))) * a / max(1, config.ai_parallel(eng["key"])) * estimate.OVERHEAD
    _promise[jid] = (eng["key"], light, raw, fac, time.monotonic())
    store.set_estimate(jid, int(round(raw * fac)))


def _mood_tick(jid: str):
    def cb(done, total):
        if store.job(jid) is None: raise _JobGone()
        store.meter(jid, 85 + int(14 * done / max(1, total)), None)
    return cb


_mood_jobs: set = set()                                # jobs with a mood pass after the reading: the reading fills the first 85 percent
_promise: dict = {}                                     # job id -> (engine key, light, the engine's own promise in seconds, the speed factor used, start time)


def _meter(jid: str):
    def cb(percent, left):
        if store.job(jid) is None: raise _JobGone()
        p = _promise.get(jid); pct = int(percent * 0.85) if jid in _mood_jobs else percent
        if left is not None: eta = left * p[3] if p else None
        elif p and pct >= 10: eta = max(1.0, (time.monotonic() - p[4]) * (100 - pct) / max(1, pct - 5))          # the Hermit reader gives no forecast: the time left follows the speed of this run so far (the run starts at 5 percent)
        else: eta = None
        store.meter(jid, pct, eta)
    return cb


def _partial(jid: str):
    def cb(result):
        if store.job(jid) is None: raise _JobGone()
        store.set_partial(jid, result)
    return cb


def _work(jid: str, messages: list[dict], req: dict, caller=None, people: dict | None = None) -> None:
    with _slots:
        try:
            if store.job(jid) is None: return                       # stopped while it waited for its turn: nothing is read and nothing is sent, and the place is free again at once
            if jid in _promise: _promise[jid] = (*_promise[jid][:4], time.monotonic())          # the time of a run starts when it has its turn, not while it waited
            if caller is None:
                caller = callers.make_caller(req["engine"]["key"])
                if hasattr(caller, "cancel"): _cancellers.setdefault(jid, caller.cancel)
            req["focus_plan"] = _focus_plan(req, caller, messages)
            with_mood = bool(req.get("mood")) and caller is not None and req["engine"]["key"] != "rules"
            if with_mood: _mood_jobs.add(jid)
            result = pipeline.run(messages, req, caller, _progress(jid), partial=_partial(jid) if config.first_look_enabled() else None, meter=_meter(jid))
            if with_mood: result["mood"] = _mood(messages, req, caller, _mood_tick(jid))
            ph = result.get("phantom")
            if isinstance(ph, dict) and "pages" in ph:                                       # Phantom's own result pages stay beside the job, not in the result the app downloads
                pages = ph.pop("pages")
                if pages: store.set_pages(jid, pages); ph["pages_base"] = f"/api/jobs/{jid}/phantom/"; ph["page_keys"] = sorted(pages)
            result["policy"] = policy_match.block(result, req.get("policy_list"))          # which findings break which policy (candidates only, nothing is stored)
            parents.mark(result, people or {})                                             # each writer's Parent ID, for a finding a person may confirm
            result["writers"] = parents.writers(messages, pipeline.scope(messages, req["timeframe"], req["volume"])[0], people or {})          # the pages that count by person
            if isinstance(getattr(caller, "teach", None), dict): store.set_teach(jid, caller.teach)          # before `finish`: a page that sees "done" finds the slot
            store.finish(jid, result)
            p = _promise.pop(jid, None)
            if p: speed.record(p[0], p[1], p[2], time.monotonic() - p[4], len(messages), p[2] * p[3])
        except _JobGone:
            pass
        except pipeline.AnalysisError as e:
            store.fail(jid, e.code, e.message, settle=pipeline.settle_partial)
        except Exception as e:                                      # the type only: an exception message could hold text
            log.error("analysis failed: %s", type(e).__name__)
            store.fail(jid, "internal", "Something went wrong while reading your chat. Nothing was saved.", settle=pipeline.settle_partial)
        finally:
            _cancellers.pop(jid, None); _promise.pop(jid, None); _mood_jobs.discard(jid)


app = create_app()
