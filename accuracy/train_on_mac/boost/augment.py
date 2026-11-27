#!/usr/bin/env python3
"""Label-preserving augmentation for chats that already have marks. Pure python, seeded, no model.

Every function takes an item and returns a NEW item (or None when it would not be safe). The marks stay ordered (T < I <= E < B) and every
position is remapped when messages move. Held-out items raise HeldOutError. Augmented items carry source "aug:<kind>", the id of their parent
("parent") and a new id, so the train/valid split can follow the parent and never leak a variant into validation.

  rename_speakers   P1..Pn are shuffled (also inside message text), marks unchanged
  surface_noise     case, punctuation, emoji, typos; the number of messages and every mark stay unchanged
  crop_window       a window of messages that still holds every T, I, E and B; positions are shifted
  calm_negative     an escalated chat cut just before its first mark (calm start), all marks empty
  hard_negatives    owner-gold chats that look hostile but carry no marks (banter), picked and repeated under new speaker names
  translate_item    messages go through an injected translator (ES, PL, ...); marks unchanged; hostile wording may soften (see the docs)
Augmentation is for the TRAIN side only. Validation and held-out stay untouched."""
import copy, random, re

try:
    from ._common import refuse_held_out, text_hash, valid_marks, clean_marks, POS_KEYS, SET_KEYS
except ImportError:
    from _common import refuse_held_out, text_hash, valid_marks, clean_marks, POS_KEYS, SET_KEYS

EMOJI = ["😂", "😅", "🙄", "👍", "😐", "🤷", "😬", "🔥"]
HOSTILE_WORDS = ("idiot", "stupid", "shut up", "loser", "trash", "dumb", "hate", "kill", "die", "dead", "destroy", "noob", "garbage", "pathetic", "moron", "useless")
_SPK = re.compile(r"\bP(\d+)\b")


def _new(item: dict, kind: str, messages: list, marks: dict, tag: str = "") -> dict:
    out = {k: copy.deepcopy(v) for k, v in item.items() if k not in ("messages", "marks", "id", "source", "agreement", "agreement_parts")}
    out.update({"id": f"{item['id']}~{kind}{tag}", "parent": item.get("parent", item["id"]), "messages": messages, "marks": marks,
                "source": f"aug:{kind}", "origin_source": item.get("source", "gold"), "held_out": False})
    return out


def _shift(marks: dict, d: int, keep=None) -> dict:
    """Marks with every position moved by -d. `keep(pos)` says which message positions survive (default all)."""
    ok = keep or (lambda p: True)
    out = {}
    for k in POS_KEYS:
        if marks.get(k) is not None:
            out[k] = marks[k] - d
    for k in ("T_more", "I_more", "E_more", "B_more") + SET_KEYS:
        if marks.get(k):
            out[k] = [p - d for p in marks[k] if ok(p)]
    return clean_marks(out)


# ---- speakers ---------------------------------------------------------------------------------------------------------
def rename_speakers(item: dict, rng: random.Random) -> dict:
    refuse_held_out(item)
    who = list(dict.fromkeys(m["who"] for m in item["messages"]))
    pool = [f"P{i + 1}" for i in range(max(len(who), 1))]
    shuffled = pool[:]
    rng.shuffle(shuffled)
    mp = dict(zip(who, shuffled))
    ref = {w: s for w, s in mp.items()}
    def fix(text):
        return _SPK.sub(lambda m: ref.get(m.group(0), m.group(0)), text)
    msgs = [{**m, "who": mp[m["who"]], "text": fix(m.get("text", ""))} for m in item["messages"]]
    return _new(item, "spk", msgs, copy.deepcopy(item["marks"]), str(rng.randrange(10 ** 6)))


# ---- surface noise ----------------------------------------------------------------------------------------------------
def _typo(word: str, rng: random.Random) -> str:
    if len(word) < 4 or not word.isalpha():
        return word
    i = rng.randrange(1, len(word) - 2)
    return word[:i] + word[i + 1] + word[i] + word[i + 2:]               # swap two inner letters


def noisy_text(text: str, rng: random.Random, p: float = 0.3) -> str:
    """Light change to one message. Empty text stays empty. Never adds or removes a line break."""
    if not text.strip():
        return text
    r = rng.random()
    if r < p * 0.3:
        text = text.lower()
    elif r < p * 0.5:
        text = text.upper() if len(text) < 25 else text.capitalize()
    r = rng.random()
    if r < p * 0.4:
        text = re.sub(r"[.!?]+$", "", text)
    elif r < p * 0.6:
        text = text + rng.choice(["!", "..", "?"])
    if rng.random() < p * 0.4:
        text = " ".join(_typo(w, rng) if rng.random() < 0.3 else w for w in text.split(" "))
    if rng.random() < p * 0.3:
        text = text + " " + rng.choice(EMOJI)
    return text


def surface_noise(item: dict, rng: random.Random, p: float = 0.3) -> dict:
    refuse_held_out(item)
    msgs = [{**m, "text": noisy_text(m.get("text", ""), rng, p)} for m in item["messages"]]
    return _new(item, "noise", msgs, copy.deepcopy(item["marks"]), str(rng.randrange(10 ** 6)))


# ---- cropping ---------------------------------------------------------------------------------------------------------
def crop_window(item: dict, start: int, end: int) -> dict | None:
    """Messages start..end (inclusive). Returns None unless the window holds every present T, I, E and B."""
    refuse_held_out(item)
    n, mk = len(item["messages"]), item["marks"]
    start, end = max(0, start), min(n - 1, end)
    present = [mk[k] for k in POS_KEYS if mk.get(k) is not None]
    if start > end or (present and (start > min(present) or end < max(present))):
        return None
    marks = _shift(mk, start, keep=lambda p: start <= p <= end)
    # I_more / E_more must come after their first mark; positions that fell outside the window were dropped above
    for k in ("I", "E"):
        marks[k + "_more"] = [p for p in marks.get(k + "_more", []) if marks.get(k) is not None and p > marks[k]]
        if not marks[k + "_more"]:
            marks.pop(k + "_more")
    out_msgs = copy.deepcopy(item["messages"][start:end + 1])
    if not valid_marks(marks, len(out_msgs)):
        return None
    return _new(item, "crop", out_msgs, marks, f"{start}_{end}")


def random_crop(item: dict, rng: random.Random, min_len: int = 4) -> dict | None:
    n, mk = len(item["messages"]), item["marks"]
    present = [mk[k] for k in POS_KEYS if mk.get(k) is not None]
    lo, hi = (min(present), max(present)) if present else (0, n - 1)
    if n < min_len:
        return None
    start = rng.randint(0, lo)
    end_min = max(hi, start + min_len - 1)
    if end_min > n - 1:
        return None
    end = rng.randint(end_min, n - 1)
    if start == 0 and end == n - 1:
        return None                                                # the whole chat: nothing new
    return crop_window(item, start, end)


# ---- calm negatives and hard negatives --------------------------------------------------------------------------------
def calm_negative(item: dict, min_len: int = 3) -> dict | None:
    """Cut an escalated chat just before its first mark. None when too short, not escalated, or a flagged message sits before the cut."""
    refuse_held_out(item)
    mk = item["marks"]
    present = [mk[k] for k in POS_KEYS if mk.get(k) is not None]
    if not present:
        return None
    cut = min(present)
    if cut < min_len or any(p < cut for k in SET_KEYS for p in mk.get(k, [])):
        return None
    return _new(item, "calm", copy.deepcopy(item["messages"][:cut]), {"tox": [], "hr": [], "de": []}, str(cut))


def is_calm(marks: dict) -> bool:
    return not any(marks.get(k) is not None for k in POS_KEYS) and not any(marks.get(k) for k in SET_KEYS + ("I_more", "E_more", "T_more", "B_more"))


def looks_hostile(messages: list[dict], words=HOSTILE_WORDS) -> bool:
    for m in messages:
        t = m.get("text", "")
        low = t.lower()
        if any(re.search(r"\b" + re.escape(w), low) for w in words) or (len(t) > 6 and t.isupper()):
            return True
    return False


def select_hard_negatives(gold_items: list[dict]) -> list[dict]:
    """Owner-gold chats labelled calm that still look hostile (banter). Only items marked gold are accepted; anything else raises."""
    out = []
    for it in gold_items:
        refuse_held_out(it)
        if it.get("source") != "gold":
            raise ValueError("hard negatives come from the owner's gold only")
        if is_calm(it["marks"]) and looks_hostile(it["messages"]):
            out.append(it)
    return out


def hard_negative_copies(gold_items: list[dict], rng: random.Random, copies: int = 2) -> list[dict]:
    return [rename_speakers(it, rng) for it in select_hard_negatives(gold_items) for _ in range(copies)]


# ---- translation ------------------------------------------------------------------------------------------------------
def translate_item(item: dict, translator, lang: str) -> dict | None:
    """translator(text, lang) -> text. Speaker names stay. None when the translator breaks a message (empty or not text)."""
    refuse_held_out(item)
    msgs = []
    for m in item["messages"]:
        t = translator(m.get("text", ""), lang)
        if not isinstance(t, str) or (m.get("text", "").strip() and not t.strip()):
            return None
        msgs.append({**m, "text": t})
    out = _new(item, "tr", msgs, copy.deepcopy(item["marks"]), lang)
    out["source"] = f"aug:translate:{lang}"
    return out


# ---- orchestrator -----------------------------------------------------------------------------------------------------
def augment_dataset(items: list[dict], seed: int = 7, speakers: int = 1, noise: int = 1, crops: int = 1, calm: bool = True,
                    hard_copies: int = 2, translator=None, langs: tuple = ()) -> list[dict]:
    """Variants of the TRAIN items only (the caller passes train-side gold). Held-out items raise. Duplicates (same chat text) are dropped.
    The originals are not in the result."""
    rng = random.Random(seed)
    seen = {text_hash(it["messages"]) for it in items}
    out: list[dict] = []

    def add(v):
        if v is None:
            return
        h = text_hash(v["messages"])
        if h not in seen:
            seen.add(h)
            out.append(v)
    for it in items:
        refuse_held_out(it)
        for _ in range(speakers):
            add(rename_speakers(it, rng))
        for _ in range(noise):
            add(surface_noise(it, rng))
        for _ in range(crops):
            add(random_crop(it, rng))
        if calm:
            add(calm_negative(it))
        if translator is not None:
            for lang in langs:
                add(translate_item(it, translator, lang))
    gold = [it for it in items if it.get("source") == "gold"]
    for v in hard_negative_copies(gold, rng, hard_copies):
        out.append(v)                                              # repeats of hard negatives are wanted, so no de-duplication here
    return out
