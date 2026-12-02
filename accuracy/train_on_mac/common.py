"""Small shared helpers for the research pipeline: hashes, JSONL, rows -> items, engine readings -> marks. No model, no network."""
import hashlib, json, os, re

TIE = ("T", "I", "E", "B")
LISTS = ("tox", "hr", "de")
HELD_OUT_SHARE = 0.2          # the same share the dashboard uses (owner-dashboard/teach_reading.held_out)
STAGE_OF = {"T": 1, "I": 2, "E": 3, "B": 4}
WEAK_PREFIX = "weak_"         # Teach-queue ids of public-corpus items the raters confirm or correct
BENCH_PREFIX = "bench_"       # the same, but the owner flagged the corpus as an outside benchmark


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def canon_hash(obj) -> str:
    return sha256_bytes(json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode())


def held_out_id(item_id: str, share: float = HELD_OUT_SHARE) -> bool:
    """Same rule as the dashboard: SHA-256 of the item id."""
    return int(hashlib.sha256(item_id.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF < share


def norm_text(messages: list) -> str:
    """Lower case, letters and digits only, one space between words, one line per message. Speaker names are left out."""
    return "\n".join(re.sub(r"\s+", " ", re.sub(r"[^\w\s]|_", " ", str(m.get("text", "")).casefold())).strip() for m in messages)


def text_hash(messages: list) -> str:
    return sha256_bytes(norm_text(messages).encode())


def est_tokens(messages: list, system: str = "") -> int:
    """Rough, deliberately high token count of one marks-task example (system prompt + numbered chat + a long answer). Qwen text averages 3.5 to 4 characters per token; 3 is used so the estimate errs high."""
    chars = len(system) + sum(len(str(m.get("who", ""))) + len(str(m.get("text", ""))) + 6 for m in messages)
    return int(chars / 3.0) + 150


def clip(s, n: int = 80) -> str:
    s = re.sub(r"\s+", " ", str(s))
    return s if len(s) <= n else s[: n - 1] + "..."


def read_jsonl(path: str) -> list:
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def write_jsonl(path: str, rows) -> None:
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


def write_json(path: str, obj) -> None:
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False, sort_keys=True)
        f.write("\n")


def marks_from_stages(fem: list, tox=(), hr=()) -> dict:
    """Engine reading (stage per message) -> marks, 0-based. Same rule as owner-dashboard/teach_reading.marks_from_stages."""
    out: dict = {}
    for k in ("T", "I", "E", "B"):
        i = next((j for j, s in enumerate(fem) if s >= STAGE_OF[k]), None)
        if i is not None:
            out[k] = i
    out["tox"], out["hr"] = sorted(set(tox)), sorted(set(hr))
    return out


def clean_marks(m: dict) -> dict:
    """A marks dict with every list present and sorted; None marks dropped."""
    out = {k: m[k] for k in TIE if m.get(k) is not None}
    for k in ("I_more", "E_more"):
        if m.get(k):
            out[k] = sorted(set(m[k]))
    for k in LISTS:
        out[k] = sorted(set(m.get(k) or []))
    return out


def items_from_rows(rows: list) -> dict:
    """Export rows (one per item and block) -> {id: {messages, gold, has_tie, has_th, source, held_out, lang}}. Marks are 0-based.
    gold holds T, I, E, B, I_more, E_more (tie block) and tox, hr, de (th block); a block that was not answered leaves its keys out."""
    items: dict = {}
    for r in rows:
        it = items.setdefault(r["id"], {"messages": r["messages"], "gold": {}, "has_tie": False, "has_th": False, "source": r.get("source", ""),
                                        "held_out": bool(r.get("held_out")), "lang": r.get("lang")})
        t = r.get("target") or {}
        if r["block"] == "tie":
            it["has_tie"] = True
            for k in TIE:
                if t.get(k) is not None:
                    it["gold"][k] = t[k]
            for k in ("I_more", "E_more"):
                if t.get(k):
                    it["gold"][k] = sorted(t[k])
            if t.get("T_react"):
                it["gold"]["T_react"] = sorted(({"n": r["n"], "kind": r["kind"]} for r in t["T_react"]), key=lambda r: r["n"])
        else:
            it["has_th"] = True
            for k in LISTS:
                it["gold"][k] = sorted(t.get(k) or [])
    return items
