"""Fine-tuning data: search a public dataset library, check the licence, and prepare a connected set the way research chats are prepared
(people become P1, P2 ..., names inside messages are masked, one message a line). Only the two fixed library addresses are ever called."""
from __future__ import annotations
import json, os, re, urllib.error, urllib.parse, urllib.request
import asclepios_store as A, teach_store as T

HUB, ROWS = "https://huggingface.co/api/datasets", "https://datasets-server.huggingface.co"
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}(/[A-Za-z0-9][A-Za-z0-9_.-]{0,95})?")
OPEN = re.compile(r"cc0-1\.0|cc-by-[234]\.0|cc-by-sa-[34]\.0|mit|apache-2\.0|bsd(-[23]-clause(-clear)?)?|odc-by|pddl|cdla-permissive-[12]\.0|openrail\+*")   # training a product model is allowed
CHATS, PAGES, MIN_MSG, MAX_MSG = 40, 10, 2, 60
GROUPS = ("dialogue_id", "dialog_id", "conversation_id", "conv_id", "chat_id", "matchid", "match_id", "thread_id", "session_id")
TURNS = ("messages", "conversation", "conversations", "dialog", "dialogue", "utterances", "turns")
TEXTS = ("text", "utterance", "message", "content", "value")
SPEAKERS = ("speaker", "role", "from", "author", "user", "playerslot", "name")


def fetch(url: str):
    """One JSON answer from the library. A token in HF_TOKEN raises the library's rate limit."""
    head = {"User-Agent": "felixa-lab"}
    if os.environ.get("HF_TOKEN") and url.startswith((HUB, ROWS)):
        head["Authorization"] = "Bearer " + os.environ["HF_TOKEN"]
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=head), timeout=25) as r:
            return json.loads(r.read(8_000_000))
    except urllib.error.HTTPError as e:
        raise ValueError("The library is busy. Try again in a minute." if e.code == 429 else "The library cannot show this dataset") from None
    except (OSError, ValueError):
        raise ValueError("The library did not answer. Try again.") from None


def licence_of(tags) -> str:
    return next((t.split(":", 1)[1] for t in tags or [] if t.startswith("license:")), "")


def search(q: str) -> list:
    q = " ".join(str(q or "").split())[:80]
    if not q:
        raise ValueError("Write what to look for")
    hits = fetch(HUB + "?" + urllib.parse.urlencode({"search": q, "limit": 20, "full": "true", "sort": "downloads"}))
    out = [{"id": d["id"], "licence": licence_of(d.get("tags")), "downloads": int(d.get("downloads") or 0),
            "open": bool(OPEN.fullmatch(licence_of(d.get("tags")))) and not d.get("gated")}
           for d in hits if isinstance(d, dict) and ID.fullmatch(str(d.get("id", ""))) and "modality:audio" not in (d.get("tags") or [])]
    return sorted(out, key=lambda x: not x["open"])


def _pick(row: dict, names) -> str | None:
    low = {k.lower(): k for k in row}
    return next((low[n] for n in names if n in low), None)


def _turn(x, i: int) -> tuple:
    if isinstance(x, str):
        return ("a", "b")[i % 2], x
    if isinstance(x, dict):
        t, s = _pick(x, TEXTS), _pick(x, SPEAKERS)
        if t:
            return str(x[s]) if s else ("a", "b")[i % 2], str(x[t] or "")
    return "", ""


def chats_of(rows: list) -> list:
    """[[(speaker, text), ...], ...] from the three shapes chat datasets come in: a list of turns in each row, one message a row grouped by a
    conversation column, or a context and its response a row. A dataset of any other shape gives nothing."""
    if not rows:
        return []
    first = rows[0]
    turns = _pick(first, TURNS)
    if turns and isinstance(first[turns], list):
        out = [[_turn(x, i) for i, x in enumerate(r.get(turns) or [])] for r in rows]
    else:
        group, text = _pick(first, GROUPS), _pick(first, TEXTS)
        pair = _pick(first, ("context",)), _pick(first, ("response",))
        if not group or not (text or all(pair)):
            return []
        who, found = _pick(first, SPEAKERS), {}
        for r in rows:
            chat = found.setdefault(str(r.get(group)), [])
            if all(pair):
                chat += [("a", str(r.get(pair[0]) or "")), ("b", str(r.get(pair[1]) or ""))]
            else:
                chat.append((str(r.get(who)) if who else ("a", "b")[len(chat) % 2], str(r.get(text) or "")))
        out = list(found.values())
    out = [[(s, " ".join(t.split())) for s, t in c if s and t.strip()][:MAX_MSG] for c in out]
    return [c for c in out if len(c) >= MIN_MSG]


def prepare(chat: list) -> list:
    """The same preparation as any research chat: codes for people, names masked inside the text."""
    masked = T.mask_who([{"who": s, "text": t, "t": ""} for s, t in chat])
    return [{"who": m["who"], "text": m["text"], "at": None, "conv": 1, "reply": None} for m in masked]


def read(dataset: str) -> list:
    """Up to CHATS prepared chats from the start of the dataset's first split."""
    if not ID.fullmatch(str(dataset)):
        raise ValueError("That is not a dataset name")
    splits = fetch(ROWS + "/splits?" + urllib.parse.urlencode({"dataset": dataset})).get("splits") or []
    if not splits:
        raise ValueError("The library cannot show this dataset")
    s = next((x for x in splits if x.get("split") == "train"), splits[0])
    rows, chats = [], []
    for page in range(PAGES):
        got = fetch(ROWS + "/rows?" + urllib.parse.urlencode({"dataset": dataset, "config": s["config"], "split": s["split"], "offset": page * 100, "length": 100}))
        rows += [x.get("row") or {} for x in got.get("rows") or []]
        chats = chats_of(rows)
        if len(chats) > CHATS or len(got.get("rows") or []) < 100 or (page and not chats):
            break
    if not chats:
        raise ValueError("No chats found: this dataset has another shape")
    return [prepare(c) for c in chats[:CHATS]]


def connect(dataset: str) -> int:
    """Brings a dataset in as a fine-tuning project. The licence is read again from the library here, never taken from the browser."""
    if not ID.fullmatch(str(dataset)):
        raise ValueError("That is not a dataset name")
    if any(p["source"] == dataset for p in A.projects()):
        raise ValueError("Already connected")
    info = fetch(HUB + "/" + urllib.parse.quote(dataset, safe="/"))
    licence = licence_of(info.get("tags"))
    if info.get("gated") or not OPEN.fullmatch(licence):
        raise ValueError("The licence does not allow training a product model")
    chats = read(dataset)
    return A.add_dataset(dataset, licence, chats)
