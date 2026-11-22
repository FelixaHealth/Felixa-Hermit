"""Teaching files from the Tracks: what the AI read, what a person checked, and the files a person can use on their own computer to fine-tune the local model. Nothing here trains a model, downloads anything or sends anything anywhere.

The teacher is Claude (the stronger model that reads the Tracks of a run). The labels are its marks, changed by the person's checks (Right keeps a mark, Wrong removes it, Add puts one at confidence 3, Not sure drops the whole window).
The examples are EXACTLY what the app sends to a model: the system and user parts come from tracks_ai.system_prompt and tracks_ai.user_prompt (this module never edits tracks_ai), and the assistant part is the compact JSON that
tracks_ai.validate reads back to the same marks (it is checked for every example).

Three steps, in memory until the person presses the export button:
  capture   at the end of a run, only when the person ticked the box: the masked messages the AI read (and the 3 lines before them), with the confidence of every mark. Held beside the job, never in `result`, never on disk.
  check     the person looks at some marks and answers (answers live in the same slot).
  build     the windows again for the local model's budget, every window through the hand-off screen, the chat split by a stable chat code, the files in memory; `write` puts them in a folder (mode 700, files 600).

Privacy: the text is masked with the review masker built from the messages of THIS run (names inside a message become [name]; a speaker's name is never written), a message the analysis sets aside is only "[message withheld]", a pasted
block is only "[pasted text]", and every window goes through review_item.hold_lines again (a held line becomes "[message withheld]" and any mark on it is dropped). The masker is a word list and rules: it can miss a name.
The split is by CHAT, never by window (windows overlap), with a chat code made from the chat and the random key of the review file (review_store.chat_code).

KINDS is a small registry of task kinds (register(kind, spec)). Two are built: "tracks" (here) and "empathy" (empathy_teach.py, registered when this module ends). The slot holds the Tracks part at its top level and the
Empathy part in slot["emp"]; one export holds both kinds in the same files, and every line of an example says which one in meta.task."""
from __future__ import annotations
import hashlib, json, logging, random, re, threading
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from . import config, hints, review_export as RX, review_item as RI, review_stats as RST, review_store as RS, tracks, tracks_ai as A

log = logging.getLogger("ptb")
FORMAT = "ptb-tracks-teach-1"
PROMPT_VERSION = "ptb-tracks-teach-1"
TRAIN_FILE, VALID_FILE, EVAL_FILE, EVAL_LANG_FILE, MANIFEST_FILE, README_FILE, MODELFILE = "train.jsonl", "valid.jsonl", "eval.jsonl", "eval_lang.jsonl", "manifest.json", "README.txt", "Modelfile.example"
VALID_PERCENT = 10                       # about 10 of every 100 training chats go to valid.jsonl (the loss curve only), decided by another part of the chat code than the held-back test
MAX_TOKENS = 4096                        # the how-to says --max-seq-length 4096: an example that would be longer is left out (a cut example would lose its answer)
CHARS_PER_TOKEN = 3.0                    # a cautious guess for English chat text with JSON
FEW_WINDOWS = 300                        # fewer windows than this: the page says plainly that it is little
CHECK_LIKELY, CHECK_CLEAR, CHECK_UNMARKED = 20, 3, 10          # the sample a person is asked to check, for each track
MIN_TO_SHOW = RST.MIN_TO_TRUST           # the least checked marks before the agreement is shown (the rule of the review stats)
TEACHERS = frozenset({"claude_cli", "anthropic"})              # engines that run Claude: their marks may be labels
ANSWERS = ("right", "wrong", "not_sure", "add")
SLOT_MINUTES = 60
LABEL_SOURCES = {"model": "the AI's own marks", "model+person": "the AI's marks, changed by your checks", "gold": "the labels of the AI helpers (made-up chats)", "file": "marks from a teacher run (made-up chats)"}
LEGAL = "Anthropic's terms may limit using Claude's answers to train another model. Read them before you train."
OTHERS = "Other people in the chat may not have agreed to this. Use only chats where everyone agreed."
MASK_NOTE = "Names are hidden where Felixa can see them. It misses some, most often a name at the start of a message or a name in lower case."

_LOCK = threading.RLock()


# ---- why a run cannot make teaching files, in plain words ----------------------------------------------------------------------------------------------------------------------------------

class Refused(Exception):
    def __init__(self, code: str, text: str):
        super().__init__(code); self.code, self.text = code, text


def refusal(slot: Mapping) -> Refused | None:
    """None when the labels of this run may teach, else why not (a code and plain words). Claude's marks only: the AI read the tracks (not the word rules), at the final stage, with a model that is not the local one;
    the local model's own marks teach it nothing, unless a person checked them (then only the windows with a checked answer are written)."""
    if slot.get("by") != "ai": return Refused("word_rules", "Only the word rules read the tracks of this run, so there is nothing from the AI to teach with.")
    if slot.get("stage") != "final": return Refused("first_look", "This is only the first look. Wait until the AI has finished reading, then try again.")
    eng = (slot.get("teacher") or {}).get("engine")
    if eng == "ollama":
        if not checked_count(slot): return Refused("local_teacher", "The local model read these tracks. Its own marks would teach it nothing new. Check some marks first, then try again.")
    elif eng not in TEACHERS: return Refused("not_claude", "Only the marks of Claude can make teaching files. Run again with Claude to make some.")
    return None


def checked_count(slot: Mapping) -> int:
    """How many answers of a person count (Right, Wrong, Add), in every kind the slot holds."""
    return sum(spec["checked_count"](slot) for spec in KINDS.values() if spec.get("present") and spec["present"](slot))


def tracks_checked_count(slot: Mapping) -> int:
    return sum(1 for per in (slot.get("answers") or {}).values() for a in per.values() if a in ("right", "wrong", "add"))


# ---- masking and the memory slot ------------------------------------------------------------------------------------------------------------------------------------------------------------

def make_masker(messages: Sequence[Mapping]) -> Callable[[str], str]:
    """The review masker for the people of THIS run (the scoped messages, not the whole upload: the labels of a run come from them). A name inside a message becomes [name], even a speaker's own name: no P label
    stands for a person in the files. Emails, phones, links, addresses, long numbers and handles are hidden by the same masker."""
    people: list[str] = []
    for m in messages:
        who = m.get("who") if isinstance(m, Mapping) else None
        if isinstance(who, str) and who.strip() and who not in people: people.append(who)
        if len(people) >= RI.MAX_NAMES: break
    labels = RI.Labels()
    for p in people: labels.of(p)
    names = RI.Names(people, labels)
    try: names.german = RI.german_chat([m.get("text") for m in messages])
    except Exception: names.german = False

    def mask(text: str) -> str:
        raw = str(text or ""); t = RI.mask_text(raw[:20000], names); had = set(re.findall(r"\bP\d+\b", raw))
        return re.sub(r"\bP\d+\b", lambda m: m.group(0) if m.group(0) in had else "[name]", t)
    return mask


def _line(m: Mapping, mask: Callable[[str], str]) -> tuple[str, str]:
    """(kind, text) of one message as the files may hold it. A message the analysis sets aside is only the marker, a pasted block only its marker, never the text."""
    if m.get("hand"): return "withheld", RI.WITHHELD
    if m.get("pasted"): return "pasted", RI.PASTED
    text = hints._clean_line(mask(m.get("text") or ""))
    if m.get("contact"): return "contact", text
    if m.get("block"): return "block", text
    return "text", text


def kept_messages(prepared: Sequence[Mapping], read: set, mask: Callable[[str], str], readable: Callable[[Mapping], bool] = A.readable) -> list[dict]:
    """The messages of a pass that are kept: every message it read and the A.LEAD lines before each, in order, masked. A line that was not read (context only) is kind "unread"."""
    need: set[int] = set(); msgs = []
    for k, m in enumerate(prepared):
        if m["i"] in read: need.update(range(max(0, k - A.LEAD), k + 1))
    for k in sorted(need):
        m = prepared[k]; kind, text = _line(m, mask)
        if kind == "text" and not (readable(m) and m["i"] in read): kind = "unread"
        msgs.append({"k": k, "i": m["i"], "label": m["label"], "kind": kind, "text": text, "read": kind == "text"})
    return msgs


def capture(prepared: Sequence[Mapping], scoped: Sequence[Mapping], ai, keys: Sequence[str], caller=None, engine_key: str | None = None, everyone: Sequence[Mapping] | None = None) -> dict:
    """The slot of a finished run: {} when the AI read nothing. Only the messages the AI read (and the 3 lines before each) are kept, masked. `ai` is the Outcome of ai_run (marks and confidences are numbers).
    The Tracks part is at the top of the slot. The Empathy part (the tags of the Empathy pass, with its own messages) is slot["emp"]. When the Empathy pass ran, "empathy" is not one of the Tracks keys:
    the Tracks pass is no longer asked about it (the system prompt of an example must be the one the app sent)."""
    ran = bool((getattr(ai, "empathy_info", None) or {}).get("ran"))
    tkeys = [k for k in keys if k != "empathy"] if ran else list(keys)
    got = A.put_together(ai.track_found, tkeys) if (ai.track_found and tkeys) else None
    if got is not None and not got["read"]: got = None
    mask = make_masker(everyone or scoped)                                   # every speaker of the whole chat: a person who only spoke before the time frame or volume cut is hidden too
    emp = KINDS["empathy"]["capture"](prepared, ai, mask) if ("empathy" in KINDS and getattr(ai, "empathy_found", None)) else None
    if got is None and emp is None: return {}
    msgs: list[dict] = []; conf: dict[str, dict[int, int]] = {k: {} for k in tkeys}
    if got is not None:
        msgs = kept_messages(prepared, set(got["read"]), mask); read = set(got["read"])
        for (k, n), c in dict(ai.track_conf).items():
            if k in conf and n in read: conf[k][n] = int(c)
    model = getattr(ai, "track_model", None)
    seed_from = msgs or (emp or {}).get("msgs") or []; seed_read = sorted(got["read"])[:50] if got is not None else sorted((emp or {}).get("tags", {}))[:50]
    slot = {"kind": "tracks" if got is not None else "empathy", "keys": [k for k in tracks.KEYS if k in set(tkeys)] if got is not None else [], "msgs": msgs, "conf": conf, "answers": {k: {} for k in conf},
            "by": "ai", "stage": "final", "teacher": {"engine": engine_key, "model": model, "label": config.model_label(engine_key or "", model)}, "masked_for_teacher": bool(getattr(caller, "incognito", None)),
            "seed": hashlib.sha256(repr((len(seed_from), seed_read, id(seed_from))).encode()).hexdigest()[:16], "windows_read": int(ai.track_info.get("windows", 0)), "source": "model"}
    if emp is not None: slot["emp"] = emp
    return slot


MATERIAL_MESSAGES = 40                   # the chat code is made from the first messages of the whole chat: a chat that grows, or is run with another time frame, keeps its code (and so its side)


def chat_material(everyone: Sequence[Mapping] | None) -> str | None:
    """What the chat code of a run is made of, taken at run time from the start of the whole chat (the upload may be gone at export time, and a longer export of the same chat must give the same code). None when there is no chat."""
    first = [m for m in (everyone or ())[:MATERIAL_MESSAGES] if isinstance(m, Mapping)]
    if not first: return None
    h = hashlib.sha256()
    for m in first: h.update(f"{m.get('who', '')}\x1f{m.get('text', '')}\x1f{m.get('t')}\x1e".encode("utf-8", "replace"))
    return "teach:" + h.hexdigest()


def keep(sink: dict, prepared, scoped, ai, keys, caller=None, engine_key: str | None = None, everyone: Sequence[Mapping] | None = None) -> None:
    """The hook of pipeline.run: puts the slot of the run into `sink`. It never raises: a problem here must never end a run (the log holds the type of the error, nothing else). `everyone` is the whole chat (the upload)."""
    try:
        slot = capture(prepared, scoped, ai, keys, caller, engine_key, everyone)
        if slot:
            material = chat_material(everyone)
            if material: slot["material"] = material
            sink.update(slot)
    except Exception as e:
        log.error("teaching slot could not be made: %s", type(e).__name__)


# ---- windows --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def _segments(msgs: Sequence[Mapping]) -> list[list[Mapping]]:
    """Runs of messages that follow each other in the chat (a gap in the captured messages ends a run: a window never reaches across messages that were not kept)."""
    out: list[list[Mapping]] = []
    for m in msgs:
        if out and m["k"] == out[-1][-1]["k"] + 1: out[-1].append(m)
        else: out.append([m])
    return out


def _pseudo(m: Mapping) -> dict:
    return {"i": m["i"], "label": m["label"], "text": m["text"], "hand": m["kind"] == "withheld", "pasted": m["kind"] == "pasted", "contact": m["kind"] == "contact", "block": m["kind"] in ("block", "unread")}


def windows(chat: Mapping, budget: int = A.CHARS["ollama"]) -> list[dict]:
    """The windows for the local model's budget: [{"msgs": the lines shown, "read": numbers to read}]. Every read message is in exactly one window. They may differ from the windows Claude read: marks are per message."""
    out = []
    for seg in _segments(chat["msgs"]):
        for w in A.make_windows([_pseudo(m) for m in seg], budget=budget):
            out.append({"msgs": [seg[x] for x in w["shown"]], "read": [seg[x]["i"] for x in w["read"]]})
    return out


def new_share() -> dict:
    return RX.new_share()


def screen(win: Mapping, share: dict | None = None) -> dict | None:
    """The window through the hand-off screen (review_item.hold_lines, the numbers given): {"lines": [{n, who, text, held, read}], "read": numbers still to read}. A held line is the marker of a withheld message and its mark is
    dropped; a read message that is held is no longer read. None when nothing is left to read."""
    share = share if share is not None else new_share()
    lines = [(m["label"], hints.shown_line(_pseudo(m)), m["i"]) for m in win["msgs"]]
    flags = RI.hold_lines(lines, lead_in=False, memo=share["memo"], check=share["check"])
    read = set(win["read"]); out = []
    for m, (who, text, n), f in zip(win["msgs"], lines, flags):
        held = bool(f) and text != RI.PASTED
        out.append({"n": n, "who": who, "text": RI.WITHHELD if held else text, "held": held, "read": m["i"] in read and not held})
    left = [x["n"] for x in out if x["read"]]
    if not left: return None
    hi = max(left)
    return {"lines": [x for x in out if x["n"] <= hi], "read": left}


def label_of(chat: Mapping, key: str, n: int) -> int:
    """The confidence of the mark of message n for a track after the person's check: 0 = no mark. Only 2 and 3 count (as in the app)."""
    c = (chat.get("conf") or {}).get(key, {}).get(n, 0); c = c if c >= A.MIN_CONFIDENCE else 0
    a = (chat.get("answers") or {}).get(key, {}).get(n)
    return 0 if a == "wrong" else 3 if a == "add" else c


def not_sure_numbers(chat: Mapping) -> set[int]:
    return {n for per in (chat.get("answers") or {}).values() for n, a in per.items() if a == "not_sure"}


def checked_numbers(chat: Mapping) -> set[int]:
    return {n for per in (chat.get("answers") or {}).values() for n, a in per.items() if a in ("right", "wrong", "add")}


def marks_of(chat: Mapping, n: int) -> dict[str, int]:
    """{track: confidence} of message n after the person's check, at most three tracks (the most sure first, then the order of the tracks), as the prompt says."""
    keys = chat["keys"]; got = [(label_of(chat, k, n), -i, k) for i, k in enumerate(keys) if label_of(chat, k, n) >= A.MIN_CONFIDENCE]
    top = sorted(got, reverse=True)[:3]
    return {k: c for c, _i, k in sorted(top, key=lambda z: keys.index(z[2]))}


def answer_json(chat: Mapping, sw: Mapping) -> str:
    """The assistant part: compact JSON in the app's own order, one entry for every numbered line shown from the first to the last message to read, no mark for a line that is not read."""
    lo, hi = min(sw["read"]), max(sw["read"]); r = []
    for x in sw["lines"]:
        if x["n"] < lo or x["n"] > hi: continue
        r.append({"n": x["n"], "t": [{"k": k, "c": c} for k, c in marks_of(chat, x["n"]).items()] if x["read"] else []})
    return json.dumps({"seen": hi, "r": r}, separators=(",", ":"))


def source_sha() -> str:
    return hashlib.sha256((Path(A.__file__)).read_bytes()).hexdigest()[:16]


def example(chat: Mapping, sw: Mapping, idx: int, drops: Counter) -> dict | None:
    """One chat-format example from a screened window, or None (counted in `drops`): the answer must read back to the same marks through tracks_ai.validate, and the example must fit the sequence length of the how-to."""
    keys = chat["keys"]; lo, hi = min(sw["read"]), max(sw["read"])
    lines = [(x["n"], x["who"], x["text"]) for x in sw["lines"]]
    system = A.system_prompt(keys); user = A.user_prompt(lines, lo, hi); ans = answer_json(chat, sw)
    want = {k: {n for n in sw["read"] if k in marks_of(chat, n)} for k in keys}
    try:
        read, marks = A.validate(json.loads(ans), sw["read"], keys)
        if read != set(sw["read"]) or any(marks[k] != want[k] for k in keys):
            drops["round_trip"] += 1; return None
    except Exception:
        drops["round_trip"] += 1; return None
    if (len(system) + len(user) + len(ans)) / CHARS_PER_TOKEN > MAX_TOKENS: drops["too_long"] += 1; return None
    persons = sum(1 for n in sw["read"] for k in keys if (chat.get("answers") or {}).get(k, {}).get(n) in ("right", "wrong", "add"))
    return {"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}, {"role": "assistant", "content": ans}],
            "meta": {"id": f"{str(chat['code'])[:8]}-{idx}", "chat": str(chat["code"])[:8], "kind": "tracks", "task": "tracks", "keys": list(keys), "label": "model+person" if persons else chat.get("source", "model"),
                     "marks": {k: len(marks[k]) for k in keys}, "teacher": chat.get("teacher"), "prompt": source_sha(), "system": hashlib.sha256(system.encode()).hexdigest()[:16], "format": FORMAT},
            "_quotes": [x["text"] for x in sw["lines"]], "_marks": {k: len(marks[k]) for k in keys}, "_persons": persons}


# ---- the split and the build ----------------------------------------------------------------------------------------------------------------------------------------------------------------

def side_of(code: str) -> str:
    """"eval" (held back for testing), "valid" (the loss curve) or "train" for a whole chat, decided by its chat code alone. The two use different parts of the code, so a chat is always on the same side."""
    if RX.held_out(code): return "eval"
    try: return "valid" if int(str(code)[8:16], 16) % 100 < VALID_PERCENT else "train"
    except ValueError: return "eval"


def kinds_of(chat: Mapping) -> list[str]:
    """The task kinds a slot holds, in the order of the registry."""
    return [k for k, spec in KINDS.items() if spec.get("present") and spec["present"](chat)]


def build(chats: Sequence[Mapping], now: datetime | None = None, label_source: str | None = None, notes: Mapping | None = None) -> dict:
    """{"train", "valid", "eval", "eval_lang": [examples], "manifest"}. A chat is one unit: all its windows (of every kind it holds) go to one side (its `side`, or the side its chat code gives). Windows that share a long quote
    with a held-back window are left out of training. Raises Refused for a teacher that may not teach, and Refused("nothing_to_teach") when no example is left."""
    now = now or datetime.now(timezone.utc); out: dict[str, list] = {"train": [], "valid": [], "eval": [], "eval_lang": []}; drops_by: dict[str, Counter] = {}; share = new_share()
    marks: Counter = Counter(); persons: Counter = Counter(); windows_by: Counter = Counter(); chats_by: Counter = Counter(); sources: set[str] = set(); teachers: list = []; masked: set[bool] = set(); used: list[str] = []
    for chat in chats:
        bad = refusal(chat) if chat.get("gate", True) else None
        if bad: raise bad
        side = chat.get("side") or side_of(chat["code"]); local = (chat.get("teacher") or {}).get("engine") == "ollama"; chats_by[side] += 1
        teachers.append(chat.get("teacher")); masked.add(bool(chat.get("masked_for_teacher", True))); sources.add(chat.get("source", "model"))
        for kind in kinds_of(chat):
            spec = KINDS[kind]; drops = drops_by.setdefault(kind, Counter()); unsure = spec["unsure"](chat); checked = spec["checked"](chat); used.append(kind)
            for i, win in enumerate(spec["windows"](chat)):
                windows_by[kind] += 1
                sw = spec["screen"](win, share)
                if sw is None: drops["held"] += 1; continue
                if unsure & set(sw["read"]): drops["not_sure"] += 1; continue
                if local and not (checked & set(sw["read"])): drops["unchecked_local"] += 1; continue
                e = spec["example"](chat, sw, i, drops)
                if e is None: continue
                out[side].append(e)
                for k, v in e["_marks"].items(): marks[(kind, side, k)] += v
                persons[kind] += 1 if e["_persons"] else 0
    held_keys = {k for e in out["eval"] + out["eval_lang"] for q in e["_quotes"] for k in [RX.quote_key(q)] if k}
    shared: Counter = Counter()
    for side in ("train", "valid"):
        keep_ = [e for e in out[side] if not any(RX.quote_key(q) in held_keys for q in e["_quotes"] if RX.quote_key(q))]
        kept_ids = {id(e) for e in keep_}
        for e in out[side]:
            if id(e) not in kept_ids: shared[e["meta"].get("task", "tracks")] += 1
        out[side] = keep_
    for kind, n in shared.items(): drops_by.setdefault(kind, Counter())["shared_quote"] += n
    total = sum(len(v) for v in out.values())
    if not total: raise Refused("nothing_to_teach", "No window is left to teach with. The checks and the screens set them all aside. Read a longer chat, then try again.")
    tasks = [k for k in KINDS if k in set(used)]
    answers = Counter(a for c in chats for k in kinds_of(c) for a in KINDS[k]["answer_values"](c))
    source = label_source or ("model+person" if any(answers.get(a) for a in ("right", "wrong", "add")) else (sources.pop() if len(sources) == 1 else "model"))
    drops_all: Counter = Counter()
    for c in drops_by.values(): drops_all.update(c)
    by_task = {}
    for kind in tasks:
        mine = [e for side in ("train", "valid", "eval", "eval_lang") for e in out[side] if e["meta"].get("task", "tracks") == kind]
        mine_by = {side: sum(1 for e in out[side] if e["meta"].get("task", "tracks") == kind) for side in ("train", "valid", "eval", "eval_lang")}
        c_kind = Counter(a for c in chats if kind in kinds_of(c) for a in KINDS[kind]["answer_values"](c))
        by_task[kind] = {"train": mine_by["train"], "valid": mine_by["valid"], "eval": mine_by["eval"], **({"eval_lang": mine_by["eval_lang"]} if mine_by["eval_lang"] else {}), "windows_seen": windows_by[kind], "windows_with_checks": persons[kind],
                         "dropped": dict(sorted(drops_by.get(kind, Counter()).items())), "checked": {a: c_kind.get(a, 0) for a in ANSWERS}}
        if len(mine) < FEW_WINDOWS: by_task[kind]["few"] = few_text(len(mine), KINDS[kind].get("label"))
    prompt: dict[str, Any] = {}; system: dict[str, str] = {}
    for kind in tasks:
        p = KINDS[kind]["prompt"]([c for c in chats if kind in kinds_of(c)]); prompt.update(p["hash"]); system.update(p["system"])
    prompt["system"] = system
    limits = {"max_sequence_tokens": MAX_TOKENS, "window_chars": A.CHARS["ollama"], "window_messages": A.WINDOW, "context_lines": A.LEAD}
    one = chats[0] if chats else {}
    manifest = {"format": FORMAT, "kind": "+".join(tasks), "tasks": tasks, "prompt_version": PROMPT_VERSION, "created_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "prompt": prompt,
                "teacher": one.get("teacher"), "teacher_saw_masked_text": all(masked), "label_source": source, "label_source_words": LABEL_SOURCES.get(source, source),
                "files": {"train": TRAIN_FILE, "valid": VALID_FILE, "eval": EVAL_FILE, "manifest": MANIFEST_FILE, "guide": README_FILE, "modelfile": MODELFILE},
                "counts": {"train": len(out["train"]), "valid": len(out["valid"]), "eval": len(out["eval"]), **({"eval_lang": len(out["eval_lang"])} if out["eval_lang"] else {}), "windows_seen": sum(windows_by.values()),
                           "windows_with_checks": sum(persons.values()), "dropped": dict(sorted(drops_all.items())), "chats": dict(chats_by),
                           "checked": {a: answers.get(a, 0) for a in ANSWERS},
                           **({"marked_messages": {side: {k: marks[("tracks", side, k)] for k in tracks.KEYS if ("tracks", side, k) in marks} for side in ("train", "valid", "eval")}} if "tracks" in tasks else {}),
                           **({"marked_messages_empathy": {side: {k: marks[("empathy", side, k)] for k in KINDS["empathy"]["tags"] if ("empathy", side, k) in marks} for side in ("train", "valid", "eval")}} if "empathy" in tasks else {}),
                           "by_task": by_task},
                "split": {"rule": SPLIT_RULE, "held_out_percent": RX.HELD_OUT_PERCENT, "valid_percent": VALID_PERCENT, "decided_by": "chat_code", "by": "chat", "stable": True},
                "limits": limits,
                "contains": CONTAINS, "legal": LEGAL, "others": OTHERS, "statement": STATEMENT, **(dict(notes) if notes else {})}
    if total < FEW_WINDOWS: manifest["note"] = few_text(total)
    return {**out, "manifest": manifest}


def few_text(n: int, label: str | None = None) -> str:
    """The plain warning for a small number of windows, for all of them or (with a label) for one kind."""
    return (f"{label}: " if label else "") + f"{n} {'window' if n == 1 else 'windows'}. Teaching a model usually needs many hundreds. Keep these files and add the ones from other runs."


STATEMENT = ("Not proven. Small data. A few windows can teach a model very little, and they can make it worse. Test any new model on eval.jsonl only, and compare it with the stock model before you use it.")
SPLIT_RULE = ("The split is by chat, never by window. A chat has a short one-way code made from its first messages. The code decides which file all its windows go to, so one chat is never on both sides. "
              "The key of the code is kept with the review file. If you use Delete all my reviews, the key is lost, and a chat you already trained on can land in the test file next time. "
              "About 15 of every 100 chats are held back in eval.jsonl for testing, and about 10 of every 100 of the others go to valid.jsonl. "
              "A training window that shares a long quote with a held-back window is left out. To combine files from several runs, join their train.jsonl files, their valid.jsonl files and their eval.jsonl files, one after the other. "
              "One run is one chat, so valid.jsonl can be empty. The training tool may refuse an empty file: join the files of several runs first, or copy a few lines of train.jsonl into valid.jsonl.")
CONTAINS = ("Whole windows of masked messages: up to 30 messages and 3 earlier lines each. The speakers are P1, P2 and so on. " + MASK_NOTE + " Felixa sets aside messages that use clear words about threats or self-harm; they show as [message withheld]. "
            "Pasted text is left out. Look at the files before you share anything. Do not share them.")


# ---- the files ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def line(e: Mapping) -> str:
    return json.dumps({k: v for k, v in e.items() if not k.startswith("_")}, ensure_ascii=False, separators=(",", ":")) + "\n"


MODELFILE_TEXT = (
    "# An example only. Felixa does not run it, and it was not run on the computer that made these files.\n"
    "# 1. Train an adapter on train.jsonl (see README.txt).\n"
    "# 2. Put the adapter folder next to this file. If Ollama does not accept it for qwen2.5:32b, fuse it into the base and import the fused model (README.txt, step 5).\n"
    "# 3. Save this file as Modelfile and run:  ollama create ptb-tracks -f Modelfile\n"
    "# There is no SYSTEM line: the app sends its own instructions with every window.\n"
    "FROM qwen2.5:32b\n"
    "ADAPTER ./adapter\n"
    "PARAMETER temperature 0\n")


def guide(label_note: str = "", offline: bool = False) -> dict:
    """The plain steps of "How to teach the local AI from the Tracks and Empathy". The page shows it as it is, and a copy is written next to the files."""
    return {
        "title": "How to teach the local AI from the Tracks and Empathy",
        "intro": "These files can teach the local model (qwen2.5:32b in Ollama) two tasks: to read the Tracks, and to read Empathy, as Claude did. Your checks correct the marks. Felixa only prepares the files. It does not train anything, and it does not download anything.",
        "not_run": "Nothing in this how-to was run on the computer that made the files. Whether Ollama accepts the adapter for the 4-bit 32B model is not known. If it does not, use the fuse step.",
        "steps": [
            {"title": "Collect enough", "text": "One run gives a few dozen windows for each task. Teaching a model usually needs many hundreds. Keep each folder, and make more from other runs. To combine them, join the train.jsonl files, then the valid.jsonl files, then the eval.jsonl files. "
                                             "One file can hold both tasks: every line says which one in meta.task, either tracks or empathy."},
            {"title": "Keep the test apart", "text": "eval.jsonl is for testing only. Never train on it. Use valid.jsonl to watch the training. Use eval.jsonl once for each new model."},
            {"title": "Train an adapter", "text": "An adapter is a small add-on file. Put train.jsonl and valid.jsonl in one folder, and use a tool such as MLX LM on a Mac. Use a sequence length of 4096 and train on the answers only (prompt masking). Both tasks train together in one adapter.",
             "command": "python -m mlx_lm lora --model Qwen/Qwen2.5-32B-Instruct --train --data ./folder --max-seq-length 4096 --mask-prompt --adapter-path ./adapter"},
            {"title": "Give it to Ollama", "text": "Copy Modelfile.example to a file called Modelfile, next to the adapter folder, and run the command. Ollama may not accept an adapter for this model. Then do the next step.", "command": "ollama create ptb-tracks -f Modelfile"},
            {"title": "If Ollama says no: fuse", "text": "Fuse the adapter into the base model, then make the Modelfile start from the fused folder (FROM ./fused) instead of qwen2.5:32b, and run the same command.", "command": "python -m mlx_lm fuse --model Qwen/Qwen2.5-32B-Instruct --adapter-path ./adapter --save-path ./fused"},
            {"title": "Test before you trust", "text": "Ask the new model each window of eval.jsonl, and compare its answers with the ones in the file. Compare it with the stock model. If it is not better, do not use it. "
                                                    "For Empathy you can also measure the new model on the made-up test chats in tests/empathy_ai_sets/final.json. Measure each trained model on it once, and never tune on it.",
             "command": "python tests/empathy_ai_eval.py tests/empathy_ai_sets/final.json --engine ollama --model <name>"},
            {"title": "Use it, or not", "text": "To use it, choose your new model under 'Which AI reads the tracks' on the Focus step. One model reads the Tracks and Empathy. Nothing changes until you do. Names are always hidden before an AI reads a chat, as they were in the files."},
        ],
        "words": [
            {"term": "Window", "text": "A stretch of up to 30 messages with 3 earlier lines. One window is one example."},
            {"term": "Task", "text": "What the model is asked to do. Tracks: mark the messages that show a track. Empathy: tag the messages whose wording shows care, distress or a failure of care."},
            {"term": "Adapter", "text": "A small file made by a training tool. It adds what was learned to a base model."},
            {"term": "Held back", "text": "eval.jsonl. Chats the model never learns from. They show if it really got better."},
            {"term": "Chat code", "text": "A short one-way code of a chat. It decides the file, so a chat is never on both sides. It uses a key kept in the review file, which Felixa makes if it is not there."},
        ],
        "limits": [STATEMENT, LEGAL, OTHERS, MASK_NOTE + " Never share these files or the adapter: a trained model can repeat what it learned.",
                   ("No person checked these marks." if offline else "The marks are Claude's, changed by the checks you made. Claude and you can be wrong.") + (" " + label_note if label_note else "")],
    }


def guide_text(label_note: str = "", offline: bool = False) -> str:
    g = guide(label_note, offline); out = [g["title"], "=" * len(g["title"]), "", g["intro"], "", g["not_run"], ""]
    for i, s in enumerate(g["steps"], 1):
        out += [f"{i}. {s['title']}", "   " + s["text"]] + ([f"   Command: {s['command']}"] if s.get("command") else []) + [""]
    out += ["Words", "-----"] + [f"- {w['term']}: {w['text']}" for w in g["words"]] + ["", "Keep in mind", "------------"] + [f"- {x}" for x in g["limits"]]
    return "\n".join(out) + "\n"


def write(built: Mapping, folder: Path | None = None, now: datetime | None = None, label_note: str = "") -> dict:
    """Writes the files into a new folder under the exports folder (or into `folder`, for the offline tool). Returns {folder, name, files, sizes}. Files are mode 600, the folder 700."""
    if folder is None: folder = RX.new_folder(RS.exports_dir(), now)
    else: RS.private_dir(folder)
    files = {TRAIN_FILE: "".join(line(e) for e in built["train"]), VALID_FILE: "".join(line(e) for e in built["valid"]), EVAL_FILE: "".join(line(e) for e in built["eval"])}
    if built.get("eval_lang"): files[EVAL_LANG_FILE] = "".join(line(e) for e in built["eval_lang"])
    files[MANIFEST_FILE] = json.dumps(built["manifest"], ensure_ascii=False, indent=2) + "\n"; files[README_FILE] = guide_text(label_note or ("Label source: " + str(built["manifest"].get("label_source_words")) + "."), bool(built["manifest"].get("offline"))); files[MODELFILE] = MODELFILE_TEXT
    for name, data in files.items(): RS.write_private(folder / name, data.encode("utf-8"))
    return {"folder": str(folder), "name": folder.name, "files": list(files), "sizes": {n: len(d.encode("utf-8")) for n, d in files.items()}}


# ---- the check ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def rows_for(chat: Mapping, key: str) -> list[tuple[int, str]]:
    """Which messages a person is asked about for a track: the 'likely' marks first, a few 'clear' ones, then a sample of unmarked ones to find misses. The sample is the same every time for one run (its seed)."""
    conf = (chat.get("conf") or {}).get(key, {}); read = {m["i"] for m in chat["msgs"] if m["read"]}; rng = random.Random(f"{chat.get('seed')}:{key}")
    likely = sorted(n for n, c in conf.items() if c == 2 and n in read); clear = sorted(n for n, c in conf.items() if c >= 3 and n in read)
    marked = {n for n, c in conf.items() if c >= A.MIN_CONFIDENCE}; open_ = sorted(read - marked)
    pick = lambda xs, k: sorted(rng.sample(xs, min(k, len(xs))))
    return [(n, "likely") for n in pick(likely, CHECK_LIKELY)] + [(n, "clear") for n in pick(clear, CHECK_CLEAR)] + [(n, "unmarked") for n in pick(open_, CHECK_UNMARKED)]


def marked(chat: Mapping, key: str, n: int) -> bool:
    return (chat.get("conf") or {}).get(key, {}).get(n, 0) >= A.MIN_CONFIDENCE


def allowed(chat: Mapping, key: str, n: int, answer: str) -> bool:
    """A mark can be Right, Wrong or Not sure; a message the AI did not mark can be Add or Not sure. Only a message the AI read."""
    if key not in chat["keys"] or n not in {m["i"] for m in chat["msgs"] if m["read"]}: return False
    return answer in (("right", "wrong", "not_sure") if marked(chat, key, n) else ("add", "not_sure"))


def window_of(chat: Mapping, n: int, cache: dict) -> dict | None:
    """The screened window that has message n to read (cached in `cache`, which holds the windows and what is screened of them)."""
    if "wins" not in cache:
        cache["wins"] = windows(chat); cache["at"] = {i: w for w, win in enumerate(cache["wins"]) for i in win["read"]}; cache["done"] = {}; cache["share"] = new_share()
    w = cache["at"].get(n)
    if w is None: return None
    if w not in cache["done"]: cache["done"][w] = screen(cache["wins"][w], cache["share"])
    return cache["done"][w]


def row_view(chat: Mapping, key: str, n: int, kind: str, cache: dict) -> dict | None:
    """One row for the page: the masked lines as they would be written (up to 3 before, then the message). None when the screen holds the message back (it would not be written, so it is not asked about)."""
    sw = window_of(chat, n, cache)
    if sw is None: return None
    lines = sw["lines"]; at = next((i for i, x in enumerate(lines) if x["n"] == n), None)
    if at is None or lines[at]["held"] or not lines[at]["read"]: return None
    before = lines[max(0, at - A.LEAD):at]; a = (chat.get("answers") or {}).get(key, {}).get(n)
    out = {"n": n, "marked": kind != "unmarked", "before": [{"n": x["n"], "who": x["who"], "text": x["text"]} for x in before], "who": lines[at]["who"], "text": lines[at]["text"], "answer": a}
    if a is not None: out["strength"] = {"likely": "likely", "clear": "clear", "unmarked": None}[kind]
    return out


def status_of(chat: Mapping) -> dict:
    """What the page shows before anything is checked: the marks by track and what was checked, in numbers; the agreement only from MIN_TO_SHOW checked marks."""
    out = []
    for k in chat["keys"]:
        conf = (chat.get("conf") or {}).get(k, {}); per = (chat.get("answers") or {}).get(k, {}); c = Counter(per.values())
        marked_n = sum(1 for n, v in conf.items() if v >= A.MIN_CONFIDENCE)
        row = {"key": k, "name": tracks.INFO[k]["name"], "marks_clear": sum(1 for v in conf.values() if v >= 3), "marks_likely": sum(1 for v in conf.values() if v == 2), "marks": marked_n,
               "checked": {a: c.get(a, 0) for a in ANSWERS}, "agreement": None, "asked": len(rows_for(chat, k))}
        of = c.get("right", 0) + c.get("wrong", 0)
        if of >= MIN_TO_SHOW: row["agreement"] = {"agreed": c.get("right", 0), "of": of, "text": f"You agreed with {c.get('right', 0)} of {of} marks you checked."}
        out.append(row)
    return {"tracks": out}


def set_answer(chat: dict, key: str, n: int, answer: str | None) -> None:
    with _LOCK:
        per = chat["answers"].setdefault(key, {})
        if answer is None: per.pop(n, None)
        else: per[n] = answer


def sample_text(chat: Mapping, count: int = 3) -> list[dict]:
    """Up to `count` windows, as they would be written (the lines and the answer), for the person to look at before the export. Chosen with the seed of the run."""
    cache: dict = {}; wins = windows(chat); rng = random.Random(f"{chat.get('seed')}:sample"); out = []
    for i in rng.sample(range(len(wins)), min(len(wins), count * 3)):
        sw = screen(wins[i], cache.setdefault("share", new_share()))
        if sw is None: continue
        out.append({"lines": [{"n": x["n"], "who": x["who"], "text": x["text"]} for x in sw["lines"]], "answer": answer_json(chat, sw)})
        if len(out) >= count: break
    return out


# ---- the registry of task kinds -------------------------------------------------------------------------------------------------------------------------------------------------------------

def _tracks_prompt(chats: Sequence[Mapping]) -> dict:
    keysets = {tuple(c["keys"]) for c in chats}
    return {"hash": {"tracks_ai": source_sha()}, "system": {",".join(ks): hashlib.sha256(A.system_prompt(ks).encode()).hexdigest()[:16] for ks in sorted(keysets)}}


KINDS: dict[str, dict] = {"tracks": {"label": "Tracks", "present": lambda chat: bool(chat.get("keys")), "windows": windows, "screen": screen, "example": example, "answer": answer_json, "guide": guide,
                                      "unsure": not_sure_numbers, "checked": checked_numbers, "checked_count": tracks_checked_count, "prompt": _tracks_prompt,
                                      "answer_values": lambda chat: [a for per in (chat.get("answers") or {}).values() for a in per.values()]}}


def register(kind: str, spec: Mapping) -> None:
    """Another reading pass adds its kind here: a dict with the same functions as the Tracks kind (Empathy does, in empathy_teach.py)."""
    KINDS[kind] = dict(spec)


def window_counts(chat: Mapping) -> dict[str, int]:
    """{kind: how many windows the local model's budget makes} for every kind the slot holds."""
    return {k: len(KINDS[k]["windows"](chat)) for k in kinds_of(chat)}


def read_numbers(chat: Mapping) -> set[int]:
    """The message numbers any pass read in this slot."""
    out = {m["i"] for m in chat.get("msgs") or () if m["read"]}
    for k in kinds_of(chat):
        if "read_numbers" in KINDS[k]: out |= KINDS[k]["read_numbers"](chat)
    return out


from . import empathy_teach  # noqa: E402,F401  (registers the "empathy" kind)
