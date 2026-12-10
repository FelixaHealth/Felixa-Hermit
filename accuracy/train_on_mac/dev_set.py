#!/usr/bin/env python3
"""SILVER development set for the marks model. SILVER means labelled by Claude: a progress meter, never evidence of human agreement,
never gold, never part of the human held-out set. Made-up chats only (accuracy/data/sample*_unlabelled.json).

  python3 dev_set.py label  --consent-cloud     # Claude (Haiku, claude CLI) labels every chat, 5 samples, keeps a label where >= 4 of 5 agree
  python3 dev_set.py split                       # DEV (frozen, about 40 chats) and SILVER-TRAIN (the rest), plus dev_manifest.json
  python3 dev_set.py all --consent-cloud         # both
  python3 dev_set.py verify                      # DEV file still has the hash in dev_manifest.json, and no train row shares its text

Agreement rule (boost/teacher_labels.agree, tolerance 1): T, I, E, B positions within 1 message in >= 4 of 5 samples (or >= 4 say "no mark"); toxic,
high_risk: the same set in >= 4 of 5; de_escalation: a message is kept when >= 4 samples include it. A chat that fails is listed in
data/silver_disagreement.json (with the failing parts) and is not guessed. The claude CLI has no temperature switch: samples use its default
sampling (temperature above 0), so five calls give five different draws.
The 32 chats of sample_unlabelled.json are labelled the same way with fresh samples and compared with the older labels_claude.csv (silver_vs_old.json).
Every sample is cached by chat text hash (data/dev_set_cache.jsonl), so a rerun is free.
Rows are export-shaped (one per block, 0-based marks). DEV rows carry held_out=true so build_dataset.py and teacher_labels.py refuse them as training data.
dev_set.py also refuses to write a silver_train row whose text hash is in DEV."""
import argparse, csv, datetime, json, os, sys, threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C
from marks_task import SYSTEM
from boost import teacher_labels as TL

DATA = os.path.join(os.path.dirname(HERE), "data")
SOURCE = "silver:claude"
MODEL = "haiku"
SAMPLE_FILES = ["sample_unlabelled.json", "sample2_unlabelled.json"]
OLD_LABELS = "labels_claude.csv"
OLD_SAMPLE = "sample_unlabelled.json"
STRATA = ("calm", "tie", "toxic", "high_risk")
DEV_TARGET = 40
NOTICE = "SILVER: development signal only"


def path(name: str) -> str:
    return os.path.join(DATA, name)


# ---- chats -----------------------------------------------------------------------------------------------------------
def load_chats(files=None, data_dir: str | None = None) -> list:
    """The made-up sample files -> [{"id", "messages": [{who, text}], "file"}]. Ids are the ones in the files (X001, Y001, ...)."""
    out = []
    for name in files or SAMPLE_FILES:
        d = json.load(open(os.path.join(data_dir or DATA, name), encoding="utf-8"))
        for k, v in d.items():
            out.append({"id": k, "file": name, "messages": [{"who": m["who"], "text": m["text"]} for m in v["messages"]]})
    return out


# ---- labelling -------------------------------------------------------------------------------------------------------
def diagnose(samples: list, k: int, tol: int) -> dict:
    """Why a chat did not reach agreement: which marks lacked k matching samples. Numbers only."""
    good = [s for s in samples if s is not None and TL.in_order(s)]
    why = {"unreadable_or_disordered": len(samples) - len(good), "failed": []}
    if len(good) < k:
        why["failed"].append("too_few_readable")
        return why
    for key in ("T", "I", "E", "B"):
        present = [s[key] for s in good if s.get(key) is not None]
        none_count = len(good) - len(present)
        cnt = TL._cluster(present, tol)[1] if present else 0
        if max(none_count, cnt) < k:
            why["failed"].append(key)
    for key in ("tox", "hr"):
        if Counter(tuple(s.get(key, [])) for s in good).most_common(1)[0][1] < k:
            why["failed"].append({"tox": "toxic", "hr": "high_risk"}[key])
    if not why["failed"]:
        why["failed"].append("order_or_range")
    return why


def label_chats(chats: list, client, cache_path: str | None, n: int = 5, k: int = 4, tol: int = 1, per_minute: float = 60.0, workers: int = 4,
                model_tag: str = MODEL, clock=None, sleep=None) -> dict:
    """{id: {"status": kept|rejected|error, "item": silver item|None, "why": diagnosis|None}}. Cached by text hash."""
    cache = TL.Cache(cache_path)
    kw = {} if clock is None else {"clock": clock, "sleep": sleep}
    limiter = TL.RateLimiter(per_minute, **kw)
    lock, out = threading.Lock(), {}

    def work(ch):
        res = TL.label_item({"id": ch["id"], "messages": ch["messages"]}, client, cache, limiter, n, k, tol, model_tag)
        why = None
        if res["status"] == "rejected":
            samples = [TL.parse_answer(cache.get(TL.cache_key(ch["messages"], i, model_tag)) or "", len(ch["messages"])) for i in range(n)]
            why = diagnose(samples, k, tol)
        if res["item"]:
            res["item"]["source"] = SOURCE
            res["item"]["model"] = model_tag
        with lock:
            out[ch["id"]] = {**res, "why": why}
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        list(ex.map(work, chats))
    return out


# ---- comparison with the older labels_claude.csv ---------------------------------------------------------------------
def old_marks(csv_path: str, ids=None) -> dict:
    """labels_claude.csv (stage per message) -> {id: {T, I, E, B, hr_first, tox_first}} 0-based, None when absent. The CSV holds only the first Toxic message."""
    fem, black, tox_first = {}, {}, {}
    with open(csv_path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            k, n = r["exchange"], int(r["n"])
            fem.setdefault(k, {})[n] = int(r["fem_stage"])
            if r["black"] == "1" or (r["tem_level"] == "5" and black.get(k) is None):
                black[k] = min(n, black.get(k, n))
            if r["first_toxic_n"].strip() != "":
                tox_first[k] = int(r["first_toxic_n"])
    out = {}
    for k, st in fem.items():
        if ids is not None and k not in ids:
            continue
        m = C.marks_from_stages([st[i] for i in sorted(st)])
        out[k] = {**{p: m.get(p) for p in C.TIE}, "hr_first": black.get(k), "tox_first": tox_first.get(k)}
    return out


def _near(a, b, tol):
    return (a is None and b is None) or (a is not None and b is not None and abs(a - b) <= tol)


def compare_old(new: dict, old: dict, total_ids: int | None = None) -> dict:
    """new: {id: marks} (agreed labels), old: from old_marks. Rates over chats that have both. T, I, E, B within 1; High Risk and Toxic first message exact."""
    ids = sorted(set(new) & set(old))
    fields = {}
    for p in C.TIE:
        fields[p + "_within1"] = [_near(new[k].get(p), old[k][p], 1) for k in ids]
    fields["hr_first_exact"] = [_near(min(new[k]["hr"]) if new[k].get("hr") else None, old[k]["hr_first"], 0) for k in ids]
    fields["tox_first_exact"] = [_near(min(new[k]["tox"]) if new[k].get("tox") else None, old[k]["tox_first"], 0) for k in ids]
    rate = lambda xs: (sum(xs) / len(xs)) if xs else None
    allok = [all(f[i] for f in fields.values()) for i in range(len(ids))]
    return {"n_compared": len(ids), "n_old": len(old) if total_ids is None else total_ids, "all_fields_agree": rate(allok), "n_all_fields_agree": sum(allok),
            "fields": {k: rate(v) for k, v in fields.items()}, "disagree_ids": [k for k, a in zip(ids, allok) if not a],
            "note": "labels_claude.csv holds stages per message, not marks: T, I, E, B come from the stage rule, High Risk from the black flag, Toxic from first_toxic_n. A mismatch is not an error of either side."}


# ---- rows and strata -------------------------------------------------------------------------------------------------
def to_rows(item: dict, held_out: bool) -> list:
    """Silver item -> two export-shaped rows (tie, th). held_out is True for DEV only (so training tools refuse it); no row is gold."""
    m = item["marks"]
    tie = {k: m.get(k) for k in C.TIE}
    for k in ("I_more", "E_more"):
        if m.get(k):
            tie[k] = list(m[k])
    th = {"tox": list(m.get("tox", [])), "hr": list(m.get("hr", [])), "de": list(m.get("de", []))}
    base = {"id": item["id"], "messages": item["messages"], "held_out": held_out, "source": SOURCE, "silver": True, "gold": False, "agreement": item.get("agreement")}
    return [{**base, "block": "tie", "target": tie}, {**base, "block": "th", "target": th}]


def stratum_of(marks: dict, messages: list) -> dict:
    """Primary kind (exclusive: high_risk > toxic > tie > calm) and the group flag (3 or more speakers)."""
    if marks.get("hr"):
        kind = "high_risk"
    elif marks.get("tox"):
        kind = "toxic"
    elif any(marks.get(k) is not None for k in C.TIE) or marks.get("de") or marks.get("I_more") or marks.get("E_more"):
        kind = "tie"
    else:
        kind = "calm"
    return {"kind": kind, "group": len({m["who"] for m in messages}) >= 3}


def _h(s: str) -> int:
    return int(C.sha256_bytes(s.encode())[:12], 16)


def split_ids(items: list, dev_target: int = DEV_TARGET) -> set:
    """Deterministic DEV ids. Cells = kind x group; each cell gives its share of dev_target (largest remainder, ties by hash), members taken in id-hash order."""
    cells: dict = {}
    for it in items:
        s = stratum_of(it["marks"], it["messages"])
        cells.setdefault((s["kind"], s["group"]), []).append(it["id"])
    total = len(items)
    dev_target = min(dev_target, total)
    quota = {c: len(v) * dev_target / total for c, v in cells.items()}
    take = {c: int(q) for c, q in quota.items()}
    left = dev_target - sum(take.values())
    for c in sorted(cells, key=lambda c: (-(quota[c] - take[c]), _h(f"{c}"))):
        if left <= 0:
            break
        if take[c] < len(cells[c]):
            take[c] += 1
            left -= 1
    dev = set()
    for c, ids in cells.items():
        dev |= set(sorted(ids, key=lambda i: _h("dev|" + i))[: take[c]])
    return dev


def strata_counts(items: list) -> dict:
    out = Counter()
    for it in items:
        s = stratum_of(it["marks"], it["messages"])
        out["kind=" + s["kind"]] += 1
        out["group=" + ("3+" if s["group"] else "2")] += 1
        out["kind=%s,group=%s" % (s["kind"], "3+" if s["group"] else "2")] += 1
    return dict(sorted(out.items()))


def dedupe(items: list) -> tuple:
    seen, keep, dropped = {}, [], []
    for it in sorted(items, key=lambda x: x["id"]):
        h = C.text_hash(it["messages"])
        if h in seen:
            dropped.append(it["id"])
        else:
            seen[h] = it["id"]
            keep.append(it)
    return keep, dropped


# ---- writing, with the freeze -----------------------------------------------------------------------------------------
def refuse_dev_text(train_rows: list, dev_hashes: set) -> None:
    for r in train_rows:
        if C.text_hash(r["messages"]) in dev_hashes:
            raise SystemExit("A silver_train row has the same text as a DEV chat. DEV is frozen and never trains.")


def write_split(items: list, data_dir: str, label_info: dict | None = None, vs_old: dict | None = None, today: str | None = None, refreeze: bool = False,
                dev_target: int = DEV_TARGET) -> dict:
    items, dup = dedupe(items)
    dev_path, train_path, man_path = (os.path.join(data_dir, n) for n in ("dev_silver.jsonl", "silver_train.jsonl", "dev_manifest.json"))
    frozen = os.path.exists(dev_path) and os.path.exists(man_path) and not refreeze
    if frozen:
        man0 = json.load(open(man_path))
        if C.sha256_file(dev_path) != man0["dev_sha256"]:
            raise SystemExit("dev_silver.jsonl changed since it was frozen (hash differs from dev_manifest.json). Restore it, or pass --refreeze on purpose.")
        dev_ids = {r["id"] for r in C.read_jsonl(dev_path)}
        dev_hashes = {C.text_hash(r["messages"]) for r in C.read_jsonl(dev_path)}
        dev_items = None
        train_items = [it for it in items if it["id"] not in dev_ids and C.text_hash(it["messages"]) not in dev_hashes]
        dev_rows = C.read_jsonl(dev_path)
        dev_count_items = [{"marks": _marks_from_rows(dev_rows, i), "messages": next(r["messages"] for r in dev_rows if r["id"] == i)} for i in sorted(dev_ids)]
    else:
        dev_ids = split_ids(items, dev_target)
        dev_items = [it for it in items if it["id"] in dev_ids]
        train_items = [it for it in items if it["id"] not in dev_ids]
        dev_hashes = {C.text_hash(it["messages"]) for it in dev_items}
        dev_count_items = dev_items
    train_rows = [r for it in train_items for r in to_rows(it, False)]
    refuse_dev_text(train_rows, dev_hashes)
    if dev_items is not None:
        C.write_jsonl(dev_path, [r for it in sorted(dev_items, key=lambda x: x["id"]) for r in to_rows(it, True)])
    C.write_jsonl(train_path, train_rows)
    ags = [it["agreement"] for it in items if it.get("agreement") is not None]
    man = {"label": NOTICE, "label_source": SOURCE, "labeller": "claude CLI, model " + MODEL, "date": today or datetime.date.today().isoformat(),
           "agreement_rule": "5 samples, >= 4 agree: T, I, E, B within 1 message; toxic, high_risk and de_escalation sets equal",
           "prompt_sha256": C.sha256_bytes(SYSTEM.encode()), "frozen_dev": True,
           "n_chats_labelled_input": (label_info or {}).get("n_input"), "n_agreed": len(items) + len(dup), "n_duplicate_text_dropped": len(dup),
           "agreement_rate": (label_info or {}).get("agreement_rate"), "mean_agreement_score": round(sum(ags) / len(ags), 4) if ags else None,
           "agreement_vs_old_labels": vs_old,
           "dev": {"n_chats": len(dev_ids), "strata": strata_counts(dev_count_items), "file": "dev_silver.jsonl", "dev_sha256": C.sha256_file(dev_path)},
           "dev_sha256": C.sha256_file(dev_path),
           "silver_train": {"n_chats": len(train_items), "strata": strata_counts(train_items), "file": "silver_train.jsonl", "sha256": C.sha256_file(train_path)},
           "dev_text_hashes": sorted(dev_hashes),
           "warning": "Silver labels come from one model. They are a progress meter, never gold and never part of the human held-out set. DEV is never trained on."}
    C.write_json(man_path, man)
    return man


def _marks_from_rows(rows: list, item_id: str) -> dict:
    m: dict = {}
    for r in rows:
        if r["id"] == item_id:
            m.update({k: v for k, v in r["target"].items() if v is not None})
    return m


def verify(data_dir: str) -> list:
    """Problems with the frozen DEV set; an empty list means fine."""
    dev_path, train_path, man_path = (os.path.join(data_dir, n) for n in ("dev_silver.jsonl", "silver_train.jsonl", "dev_manifest.json"))
    man, bad = json.load(open(man_path)), []
    if C.sha256_file(dev_path) != man["dev_sha256"]:
        bad.append("dev_silver.jsonl hash differs from dev_manifest.json")
    dev_hashes = {C.text_hash(r["messages"]) for r in C.read_jsonl(dev_path)}
    if os.path.exists(train_path) and any(C.text_hash(r["messages"]) in dev_hashes for r in C.read_jsonl(train_path)):
        bad.append("a silver_train row has the text of a DEV chat")
    if not all(r.get("held_out") for r in C.read_jsonl(dev_path)):
        bad.append("a DEV row is not marked held_out")
    return bad


# ---- command line -----------------------------------------------------------------------------------------------------
def run_label(client, data_dir: str = DATA, cache_path: str | None = None, n: int = 5, k: int = 4, tol: int = 1, per_minute: float = 60.0, workers: int = 4,
              files=None, today: str | None = None) -> dict:
    chats = load_chats(files, data_dir)
    res = label_chats(chats, client, cache_path or os.path.join(data_dir, "dev_set_cache.jsonl"), n, k, tol, per_minute, workers)
    kept = [res[c["id"]]["item"] for c in chats if res[c["id"]]["status"] == "kept"]
    kept.sort(key=lambda x: x["id"])
    C.write_jsonl(os.path.join(data_dir, "silver_agreed.jsonl"), kept)
    dis = {c["id"]: {"file": c["file"], "status": res[c["id"]]["status"], **(res[c["id"]]["why"] or {})} for c in chats if res[c["id"]]["status"] != "kept"}
    by_file = {}
    for c in chats:
        d = by_file.setdefault(c["file"], {"chats": 0, "agreed": 0})
        d["chats"] += 1
        d["agreed"] += res[c["id"]]["status"] == "kept"
    for d in by_file.values():
        d["rate"] = round(d["agreed"] / d["chats"], 4) if d["chats"] else None
    C.write_json(os.path.join(data_dir, "silver_disagreement.json"), {"label": NOTICE, "rule": f"{k} of {n} samples, tolerance {tol}", "n_not_agreed": len(dis), "chats": dis})
    old_path = os.path.join(data_dir, OLD_LABELS)
    vs = None
    if os.path.exists(old_path) and OLD_SAMPLE in (files or SAMPLE_FILES):
        ids = {c["id"] for c in chats if c["file"] == OLD_SAMPLE}
        old = old_marks(old_path, ids)
        vs = compare_old({i["id"]: i["marks"] for i in kept if i["id"] in ids}, old, len(ids))
        vs["agreed_by_new_rule"] = sum(1 for i in kept if i["id"] in ids)
        vs["rule"] = f"{k} of {n} fresh samples"
        C.write_json(os.path.join(data_dir, "silver_vs_old.json"), vs)
    info = {"n_input": len(chats), "n_agreed": len(kept), "agreement_rate": round(len(kept) / len(chats), 4) if chats else None, "by_file": by_file,
            "status": dict(Counter(r["status"] for r in res.values()))}
    return {"label_info": info, "vs_old": vs, "kept": kept}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["label", "split", "all", "verify"])
    ap.add_argument("--data", default=DATA); ap.add_argument("--consent-cloud", action="store_true", help="the chats are made up; confirm that their text may go to Anthropic")
    ap.add_argument("--samples", type=int, default=5); ap.add_argument("--min-agree", type=int, default=4); ap.add_argument("--tolerance", type=int, default=1)
    ap.add_argument("--per-minute", type=float, default=60.0); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--dev-size", type=int, default=DEV_TARGET); ap.add_argument("--refreeze", action="store_true", help="replace the frozen DEV set (the old hash is lost)")
    o = ap.parse_args(argv)
    if o.cmd == "verify":
        bad = verify(o.data)
        print("DEV OK" if not bad else "PROBLEM: " + "; ".join(bad))
        return 1 if bad else 0
    info = vs = None
    if o.cmd in ("label", "all"):
        if not o.consent_cloud:
            raise SystemExit("This sends the text of made-up chats to Anthropic through the claude CLI. Add --consent-cloud to confirm.")
        r = run_label(TL.claude_cli_client(MODEL), o.data, None, o.samples, o.min_agree, o.tolerance, o.per_minute, o.workers)
        info, vs = r["label_info"], r["vs_old"]
        print(json.dumps({"label": info, "vs_old": {k: v for k, v in (vs or {}).items() if k != "disagree_ids"}}, indent=1))
    if o.cmd in ("split", "all"):
        items = C.read_jsonl(os.path.join(o.data, "silver_agreed.jsonl"))
        if vs is None and os.path.exists(os.path.join(o.data, "silver_vs_old.json")):
            vs = json.load(open(os.path.join(o.data, "silver_vs_old.json")))
        if info is None:
            dis = json.load(open(os.path.join(o.data, "silver_disagreement.json")))
            info = {"n_input": len(items) + dis["n_not_agreed"], "agreement_rate": round(len(items) / (len(items) + dis["n_not_agreed"]), 4)}
        man = write_split(items, o.data, info, vs, refreeze=o.refreeze, dev_target=o.dev_size)
        print(json.dumps({"dev": man["dev"], "silver_train": man["silver_train"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
