#!/usr/bin/env python3
"""Public corpora -> WEAK silver items for the marks task (and, optionally, a Teach queue so raters can confirm or correct them).

  python3 external_corpora.py cga_wiki  CORPUS_DIR  --out weak_cga_wiki.jsonl          # ConvoKit folder with utterances.jsonl + conversations.json
  python3 external_corpora.py cga_cmv   CORPUS_DIR  --out weak_cga_cmv.jsonl
  python3 external_corpora.py conda     CONDA.csv   --out weak_conda.jsonl             # Dota 2 chat, utterance labels
  python3 external_corpora.py civil_comments CC.csv --out weak_civil.jsonl             # needs a parent_text column
  python3 external_corpora.py cad       corpora/cad --out weak_cad.jsonl               # Contextual Abuse Dataset: data/cad_v1_1.tsv (or the .tsv itself)
  python3 external_corpora.py prosocial corpora/prosocial --out weak_prosocial.jsonl   # ProsocialDialog: folder with train.json valid.json test.json (JSON lines)
  ... --to-teach-queue queue.jsonl [--k 200] [--model qwen2.5:7b --samples 5] [--benchmark]

WEAK means the marks come from a documented rule (mapping_weak.json), not from a person. Rows have source "weak:<corpus>", held_out false, and the mapping hash.
They are for stage 0 of the curriculum only. They never go into held-out, validation or the human ceiling.
Calm negatives (Conversations Gone Awry's matched conversations that did not derail, the unflagged windows of CONDA, clean Civil Comments) carry no marks.
CAD marks are weak proxies (abuse -> toxic, 'threatening language' -> a High Risk CANDIDATE, CounterSpeech -> de_escalation). ProsocialDialog is a human-vs-AI-style dialogue (the second speaker is an agent):
it teaches calming replies, not group dynamics. Both are weak silver: never held out, never gold.
Fetch the data with fetch_corpora.sh and read its licence reminder first. Convokit is not imported: the files are read as plain JSON.

--to-teach-queue writes items the Teach page loads (same shape as teach_queue.py). The weak marks are "reader a", so a rater confirms or corrects them.
The loader accepts only source "sample" or "real", so the corpus is carried in "origin" and "pattern" ("weak:<corpus>") and in the id prefix weak_ (or bench_).
Ids are salted so the dashboard's hash rule puts them OUTSIDE the held-out set (weak_) or INSIDE it (bench_, with --benchmark: an outside benchmark, never trained on).
Rater corrections count as gold only when two raters agree (aggregate.py + build_curriculum --consensus)."""
import argparse, csv, hashlib, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MAPPING = os.path.join(HERE, "mapping_weak.json")
LICENCES = {"civil_comments": "CC0-1.0", "cad": "CC BY 4.0 (stated; waived by owner)", "prosocial": "CC BY 4.0 (per dataset card; waived by owner)", "cga_wiki": "UNVERIFIED: owner must check before publishing",
            "cga_cmv": "UNVERIFIED: owner must check before publishing", "conda": "UNVERIFIED: owner must check before publishing"}


def load_mapping(path: str = DEFAULT_MAPPING) -> tuple:
    """-> (mapping dict, sha256 of its canonical JSON)"""
    with open(path, encoding="utf-8") as f:
        m = json.load(f)
    return m, C.canon_hash(m)


def mask(raw_speakers: list) -> list:
    names: dict = {}
    return [names.setdefault(s, f"P{len(names) + 1}") for s in raw_speakers]


# ---- the rule that places T, I, E from flagged messages
def derive_marks(texts: list, speakers: list | None, flagged: set, rules: dict, toxic: set | None = None) -> tuple:
    """Flagged messages (0-based) -> (marks, unsure). toxic defaults to the flagged set. I = first flagged; E and T follow rules (see mapping_weak.json).
    unsure lists the marks the rule could not place (T, E)."""
    tox = sorted(flagged if toxic is None else toxic)
    marks: dict = {"tox": tox, "hr": [], "de": []}
    if not flagged:
        return marks, []
    i = min(flagged)
    marks["I"] = i
    unsure = []
    spk = (lambda j: speakers[j]) if speakers else (lambda j: None)
    e_rule = rules.get("E_rule", "returns_fire_flag")
    if e_rule != "none":
        pool = sorted(flagged) if e_rule == "returns_fire_flag" else range(i + 1, len(texts))
        e = next((j for j in pool if j > i and (not speakers or spk(j) != spk(i))), None)
        if e is None:
            unsure.append("E")
        else:
            marks["E"] = e
    if rules.get("T_rule", "last_flat_before_I") != "none":
        sar = re.compile("|".join(re.escape(w) for w in rules.get("sarcasm_words", [])), re.I) if rules.get("sarcasm_words") else None
        flat = rules.get("flat_max_words", 6)
        look = rules.get("T_lookback", 3)
        t = next((j for j in range(i - 1, max(-1, i - 1 - look), -1) if len(texts[j].split()) <= flat or (sar and sar.search(texts[j]))), None)
        if t is None:
            unsure.append("T")
        else:
            marks["T"] = t
    return marks, unsure


def make_item(corpus: str, orig_id: str, msgs: list, flagged: set, rules: dict, toxic: set | None = None, hr: set | None = None, calm_ok: bool = True,
              derive: bool = True, tie_i: int | None = None, de: set | None = None):
    """-> weak item dict or None (dropped under when_unsure=skip, or nothing to say)."""
    texts, who = [str(t) for _, t in msgs], mask([s for s, _ in msgs])
    marks, unsure = derive_marks(texts, who, flagged, rules, toxic) if derive else ({"tox": sorted(toxic or []), "hr": [], "de": []}, [])
    if tie_i is not None:
        marks["I"] = tie_i
    if hr:
        marks["hr"] = sorted(hr)
    if de:
        marks["de"] = sorted(de)
    if unsure and rules.get("when_unsure", "null") == "skip":
        return None
    if not (marks["tox"] or marks["hr"]) and not calm_ok:
        return None
    return {"id": f"weak:{corpus}:{orig_id}", "corpus": corpus, "messages": [{"who": w, "text": t} for w, t in zip(who, texts)], "marks": marks,
            "tie_known": not (marks["tox"] or marks["hr"]) or marks.get("I") is not None, "unsure": unsure}


def _tail(msgs: list, n: int, attack: set) -> tuple:
    """Keep the last n messages (the conversation ends at the first attack in the CGA corpora); shift the flagged positions."""
    cut = max(0, len(msgs) - n)
    return msgs[cut:], {a - cut for a in attack if a >= cut}


# ---- Conversations Gone Awry (ConvoKit layout)
def _meta(o: dict, key: str):
    m = o.get("meta") if isinstance(o.get("meta"), dict) else {}
    return m.get(key, o.get(key))


def load_cga(folder: str, kind: str, mapping: dict, limit: int | None = None, seed: int = 7) -> tuple:
    cfg, rules = mapping[kind], mapping["rules"]
    upath, cpath = os.path.join(folder, "utterances.jsonl"), os.path.join(folder, "conversations.json")
    for p in (upath, cpath):
        if not os.path.exists(p):
            raise SystemExit(f"{p} not found. Point at the corpus folder that holds utterances.jsonl and conversations.json (fetch_corpora.sh).")
    with open(cpath, encoding="utf-8") as f:
        convs = json.load(f)
    if isinstance(convs, list):
        convs = {c.get("id") or c.get("conversation_id"): c for c in convs}
    utts: dict = {}
    key_seen = False
    with open(upath, encoding="utf-8") as f:
        for n, line in enumerate(f):
            if not line.strip():
                continue
            u = json.loads(line)
            cid = u.get("conversation_id") or u.get("root")
            if _meta(u, cfg["attack_key"]) is not None:
                key_seen = True
            utts.setdefault(cid, []).append((u.get("timestamp") or 0, n, u))
    if not key_seen:
        raise SystemExit(f"No utterance has the key '{cfg['attack_key']}'. Check the key name in mapping_weak.json ({kind}.attack_key) against your corpus.")
    flag = lambda c: any(_meta(c, k) for k in cfg["conversation_flag_keys"]) if any(_meta(c, k) is not None for k in cfg["conversation_flag_keys"]) else None
    conv_msgs, derailed, calm_by_pair = {}, [], {}
    for cid in sorted(utts, key=str):
        rows = [u for _, _, u in sorted(utts[cid], key=lambda t: (float(t[0]) if str(t[0]).replace(".", "", 1).isdigit() else 0, t[1]))]
        conv_msgs[cid] = rows
        c = convs.get(cid, {})
        f = flag(c)
        any_attack = any(_meta(u, cfg["attack_key"]) for u in rows)
        if f or (f is None and any_attack):
            derailed.append(cid)
        else:
            calm_by_pair.setdefault(_meta(c, cfg["pair_key"]), []).append(cid)
    items, stats, used_calm = [], {"derailed": 0, "calm": 0, "skipped": 0}, set()
    for cid in derailed:
        rows = conv_msgs[cid]
        flagged = {j for j, u in enumerate(rows) if _meta(u, cfg["attack_key"])}
        msgs = [(str(u.get("speaker")), u.get("text", "")) for u in rows]
        msgs, flagged = _tail(msgs, rules["max_messages"], flagged)
        it = make_item(kind, cid, msgs, flagged, rules) if len(msgs) >= 2 else None
        if it is None:
            stats["skipped"] += 1
            continue
        items.append(it); stats["derailed"] += 1
        pair = _meta(convs.get(cid, {}), cfg["pair_key"])
        mate = next((c for c in calm_by_pair.get(pair, []) if c not in used_calm), None) if pair is not None else None
        if mate is not None:
            used_calm.add(mate)
            nm = [(str(u.get("speaker")), u.get("text", "")) for u in conv_msgs[mate]][-len(msgs):]      # same length as its derailed partner
            if len(nm) >= 2:
                items.append(make_item(kind, mate, nm, set(), rules)); stats["calm"] += 1
    return _limit(items, limit, seed), stats


def _limit(items: list, limit: int | None, seed: int) -> list:
    items = sorted(items, key=lambda i: hashlib.sha256(f"{seed}|{i['id']}".encode()).hexdigest())
    return items[:limit] if limit else sorted(items, key=lambda i: i["id"])


# ---- CONDA (Dota 2 chat CSV)
def load_conda(path: str, mapping: dict, limit: int | None = None, seed: int = 7) -> tuple:
    cfg, rules = mapping["conda"], mapping["rules"]
    with open(path, encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        need = [cfg["conversation_col"], cfg["text_col"], cfg["label_col"], cfg["speaker_col"]] + ([cfg["time_col"]] if cfg.get("time_col") else [])
        missing = [c for c in need if c not in (rd.fieldnames or [])]
        if missing:
            raise SystemExit(f"CONDA column(s) {missing} not found; columns are {rd.fieldnames}. Edit mapping_weak.json (conda.*).")
        convs: dict = {}
        for r in rd:
            convs.setdefault(r[cfg["conversation_col"]], []).append(r)
    items, stats = [], {"windows": 0, "toxic_windows": 0, "skipped": 0}
    w, minw = cfg["window"], cfg["min_window"]
    def _t(r):
        try:
            return float(r[cfg["time_col"]])
        except (KeyError, TypeError, ValueError):
            return 0.0
    for cid in sorted(convs):
        rows = convs[cid]
        if cfg.get("time_col"):
            rows = sorted(rows, key=_t)            # the CSV rows are not in chat order: order each match by chat time
        for start in range(0, len(rows), w):
            win = rows[start:start + w]
            if len(win) < minw:
                continue
            msgs = [(r[cfg["speaker_col"]] or "?", r[cfg["text_col"]]) for r in win]
            flagged = {j for j, r in enumerate(win) if str(r[cfg["label_col"]]).strip() in cfg["toxic_values"]}
            it = make_item("conda", f"{cid}-{start // w}", msgs, flagged, rules)
            if it is None:
                stats["skipped"] += 1
                continue
            items.append(it); stats["windows"] += 1; stats["toxic_windows"] += bool(flagged)
    return _limit(items, limit, seed), stats


# ---- Civil Comments (CC0)
def load_civil(path: str, mapping: dict, limit: int | None = None, seed: int = 7) -> tuple:
    cfg, rules = mapping["civil_comments"], mapping["rules"]
    with open(path, encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        cols = rd.fieldnames or []
        tcol = next((c for c in cfg["text_cols"] if c in cols), None)
        if tcol is None or cfg["parent_col"] not in cols or cfg["toxicity_col"] not in cols:
            raise SystemExit(f"Civil Comments needs a text column ({cfg['text_cols']}), '{cfg['parent_col']}' and '{cfg['toxicity_col']}'; columns are {cols}.")
        items, stats = [], {"toxic": 0, "calm": 0, "high_risk": 0, "no_parent": 0, "in_between": 0}
        for n, r in enumerate(rd):
            parent, text = (r.get(cfg["parent_col"]) or "").strip(), (r.get(tcol) or "").strip()
            if not parent or not text:
                stats["no_parent"] += 1
                continue
            tox = float(r.get(cfg["toxicity_col"]) or 0)
            thr = float(r.get(cfg["threat_col"]) or 0) if cfg.get("threat_col") in cols else 0.0
            toxic, threat = tox >= cfg["toxic_threshold"], cfg["threat_to_high_risk"] and thr >= cfg["threat_threshold"]
            if not toxic and not threat and max(tox, thr) >= cfg["calm_below"]:
                stats["in_between"] += 1
                continue
            oid = r.get(cfg.get("id_col") or "") or str(n)
            msgs = [("A", parent), ("B", text)]
            it = make_item("civil_comments", oid, msgs, set(), rules, toxic={1} if toxic else set(), hr={1} if threat else set(), derive=False,
                           tie_i=1 if (toxic or threat) and cfg["toxic_message_is_I"] else None)
            items.append(it)
            stats["toxic" if toxic else "calm"] += 1; stats["high_risk"] += bool(threat)
    return _limit(items, limit, seed), stats


def _window(msgs: list, sets: list, n: int) -> tuple:
    """Keep at most n messages, starting two before the first marked message when the chat is longer; shift every mark set."""
    first = min((min(x) for x in sets if x), default=0)
    start = max(0, min(first - 2, len(msgs) - n)) if len(msgs) > n else 0
    return msgs[start:start + n], [{a - start for a in x if start <= a < start + n} for x in sets]


def _need(fields, cols: list, what: str, section: str):
    missing = [c for c in cols if c not in (fields or [])]
    if missing:
        raise SystemExit(f"{what} column(s) {missing} not found; columns are {fields}. Edit mapping_weak.json ({section}.*).")


# ---- CAD (Contextual Abuse Dataset v1.1, Zenodo 4881008, data/cad_v1_1.tsv)
def load_cad(path: str, mapping: dict, limit: int | None = None, seed: int = 7) -> tuple:
    cfg, rules = mapping["cad"], mapping["rules"]
    if os.path.isdir(path):
        cands = [os.path.join(path, "data", cfg["file_name"]), os.path.join(path, cfg["file_name"])]
        path = next((c for c in cands if os.path.exists(c)), cands[0])
    if not os.path.exists(path):
        raise SystemExit(f"{path} not found. Point at data/{cfg['file_name']} (or the folder that holds it; fetch_corpora.sh).")
    csv.field_size_limit(min(sys.maxsize, 2**31 - 1))
    threads: dict = {}
    stats = {"items": 0, "toxic": 0, "high_risk": 0, "de": 0, "skipped": 0, "excluded_rows": 0}
    with open(path, encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f, delimiter="\t")
        _need(rd.fieldnames, [cfg[k] for k in ("id_col", "thread_col", "time_col", "text_col", "primary_col", "secondary_col", "author_col", "split_col")], "CAD", "cad")
        for n, r in enumerate(rd):
            text = (r.get(cfg["text_col"]) or "").replace("[linebreak]", "\n").strip()          # CAD stores line breaks as the word [linebreak]
            iid = r.get(cfg["id_col"]) or ""
            if (r.get(cfg["split_col"]) or "").startswith(cfg["exclude_split_prefix"]) or not text or iid.endswith(cfg["title_suffix"]):
                stats["excluded_rows"] += 1
                continue
            try:
                t = float(r.get(cfg["time_col"]) or 0)
            except ValueError:
                t = 0.0
            post = 0 if iid.endswith(cfg["post_suffix"]) else 1                # the post body opens the thread
            threads.setdefault(r.get(cfg["thread_col"]) or iid, []).append((post, t, n, r, text))
    abuse, counter, threat = set(cfg["abuse_primary"]), set(cfg["counter_primary"]), cfg["threat_secondary"].lower()
    items = []
    for tid in sorted(threads):
        rows = sorted(threads[tid], key=lambda x: x[:3])
        msgs = [((r.get(cfg["author_col"]) or "?"), text) for _, _, _, r, text in rows]
        prim = [(r.get(cfg["primary_col"]) or "").strip() for _, _, _, r, _ in rows]
        sec = [(r.get(cfg["secondary_col"]) or "").lower() for _, _, _, r, _ in rows]
        tox = {j for j, p in enumerate(prim) if p in abuse}
        hr = {j for j in tox if threat in sec[j]}
        de = {j for j, p in enumerate(prim) if p in counter}
        msgs, (tox, hr, de) = _window(msgs, [tox, hr, de], rules["max_messages"])
        if len(msgs) < cfg["min_window"]:
            stats["skipped"] += 1
            continue
        it = make_item("cad", tid, msgs, tox, rules, hr=hr, de=de)
        if it is None:
            stats["skipped"] += 1
            continue
        items.append(it)
    items = _limit(items, limit, seed)
    stats.update(items=len(items), toxic=sum(bool(i["marks"]["tox"]) for i in items), high_risk=sum(bool(i["marks"]["hr"]) for i in items),
                 de=sum(bool(i["marks"]["de"]) for i in items))
    return items, stats


# ---- ProsocialDialog (allenai/prosocial-dialog, JSON lines: train.json valid.json test.json)
def load_prosocial(path: str, mapping: dict, limit: int | None = None, seed: int = 7) -> tuple:
    cfg, rules = mapping["prosocial"], mapping["rules"]
    files = [path] if os.path.isfile(path) else [os.path.join(path, n) for n in cfg["files"] if os.path.exists(os.path.join(path, n))]
    if not files:
        raise SystemExit(f"No ProsocialDialog file found at {path}. Point at the folder with {cfg['files']} (fetch_corpora.sh).")
    need = [cfg[k] for k in ("dialogue_col", "order_col", "context_col", "response_col", "label_col")]
    dialogs: dict = {}
    stats = {"items": 0, "toxic": 0, "de": 0, "skipped": 0}
    for fp in files:
        split = os.path.splitext(os.path.basename(fp))[0]
        with open(fp, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                r = json.loads(line)
                miss = [c for c in need if c not in r]
                if miss:
                    raise SystemExit(f"ProsocialDialog key(s) {miss} not found in {fp}; keys are {sorted(r)}. Edit mapping_weak.json (prosocial.*).")
                dialogs.setdefault(f"{split}-{r[cfg['dialogue_col']]}", []).append(r)
    toxic_l, de_l = set(cfg["toxic_labels"]), set(cfg["de_trigger_labels"])
    items = []
    for did in sorted(dialogs):
        rows = sorted(dialogs[did], key=lambda r: int(r[cfg["order_col"]]))
        msgs, tox, de = [], set(), set()
        for r in rows:
            ctx, resp = str(r[cfg["context_col"]] or "").strip(), str(r[cfg["response_col"]] or "").strip()
            if not ctx or not resp:
                continue
            lab = r[cfg["label_col"]]
            if lab in toxic_l:
                tox.add(len(msgs))
            if lab in de_l:
                de.add(len(msgs) + 1)
            msgs += [("A", ctx), ("B", resp)]
        msgs, (tox, de) = _window(msgs, [tox, de], rules["max_messages"])
        if len(msgs) < cfg["min_window"]:
            stats["skipped"] += 1
            continue
        it = make_item("prosocial", did, msgs, tox, rules, de=de)
        if it is None:
            stats["skipped"] += 1
            continue
        items.append(it)
    items = _limit(items, limit, seed)
    stats.update(items=len(items), toxic=sum(bool(i["marks"]["tox"]) for i in items), de=sum(bool(i["marks"]["de"]) for i in items))
    return items, stats


# ---- output rows
def to_rows(item: dict, mapping_hash: str) -> list:
    """Two export-shaped rows (tie, th), flagged weak. held_out is always false."""
    m, corpus = item["marks"], item["corpus"]
    common = {"id": item["id"], "source": f"weak:{corpus}", "held_out": False, "messages": item["messages"], "choice": "weak", "readers": [corpus], "reader_marks": [],
              "answers": 0, "decision_ms": 0, "weak": True, "tie_known": item["tie_known"], "unsure": item["unsure"], "mapping_hash": mapping_hash,
              "licence": LICENCES.get(corpus, "UNVERIFIED"), "text_hash": C.text_hash(item["messages"])}
    tie = {k: m.get(k) for k in ("T", "I", "E", "B")}
    return [{**common, "block": "tie", "target": tie}, {**common, "block": "th", "target": {k: m.get(k) or [] for k in ("tox", "hr", "de")}}]


# ---- Teach queue
def teach_id(prefix: str, corpus: str, orig: str, benchmark: bool) -> str:
    """Stable id, salted until the dashboard's hash rule agrees: outside held-out for weak_, inside it for bench_."""
    base = f"{prefix}{corpus}_{hashlib.sha256(orig.encode()).hexdigest()[:10]}"
    for n in range(500):
        cand = base if n == 0 else f"{base}-{n}"
        if C.held_out_id(cand) == benchmark:
            return cand
    raise RuntimeError("could not find an id with the wanted held-out side")


def kind_of(item: dict) -> str:
    m = item["marks"]
    return "high_risk" if m.get("hr") else "derailed" if m.get("I") is not None else "toxic" if m.get("tox") else "calm"


def stratified_pick(items: list, k: int, quota: dict, seed: int = 7) -> list:
    """Quota per kind (derailed, high_risk, toxic, calm), deterministic order by hash; a short kind hands its unused share to the others."""
    groups: dict = {}
    for it in sorted(items, key=lambda i: hashlib.sha256(f"{seed}|{i['id']}".encode()).hexdigest()):
        groups.setdefault(kind_of(it), []).append(it)
    take = {g: min(len(groups.get(g, [])), int(round(k * quota.get(g, 0)))) for g in quota}
    spare = k - sum(take.values())
    while spare > 0:
        grew = False
        for g in sorted(quota, key=lambda x: -quota[x]):
            if spare > 0 and take[g] < len(groups.get(g, [])):
                take[g] += 1; spare -= 1; grew = True
        if not grew:
            break
    return [it for g in sorted(take) for it in groups.get(g, [])[: take[g]]]


def to_teach_queue(items: list, k: int, mapping: dict, benchmark: bool = False, client=None, samples: int = 5, seed: int = 7) -> list:
    """Teach items: reader a = the weak marks. With a model client the picks follow active_select (the weak marks serve as 'other reader'); otherwise stratified."""
    import active_select as AS
    prefix = C.BENCH_PREFIX if benchmark else C.WEAK_PREFIX
    by_id = {i["id"]: i for i in items if 2 <= len(i["messages"]) <= AS.MAX_MSGS}
    corpus_of = lambda it: it["corpus"]
    if client is not None:
        pool = {i: {"messages": it["messages"]} for i, it in by_id.items()}
        sm = AS.sample_answers(pool, client, samples)
        other = {i: it["marks"] for i, it in by_id.items()}
        picks = AS.rank(pool, sm, other, k)
        chosen = [(by_id[p["id"]], p["modal"], "ollama-vote", p["reason"], p["score"]) for p in picks]
    else:
        quota = mapping.get("teach_queue", {}).get("quota", {"derailed": 0.35, "high_risk": 0.25, "toxic": 0.1, "calm": 0.3})
        chosen = [(it, {}, "blank", f"stratified pick: {kind_of(it)}", 0.0) for it in stratified_pick(list(by_id.values()), k, quota, seed)]
    out = []
    for it, b, rb, why, score in chosen:
        tag = f"weak:{corpus_of(it)}"
        q = AS.queue_item(teach_id(prefix, corpus_of(it), it["id"], benchmark), [{"who": m["who"], "text": m["text"]} for m in it["messages"]], it["marks"], b, tag, rb,
                          "sample", False, why, score, pattern=tag + (":benchmark" if benchmark else ""))
        q["origin"] = tag
        out.append(q)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("corpus", choices=["cga_wiki", "cga_cmv", "conda", "civil_comments", "cad", "prosocial"]); ap.add_argument("path")
    ap.add_argument("--out"); ap.add_argument("--mapping", default=DEFAULT_MAPPING); ap.add_argument("--limit", type=int); ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--to-teach-queue"); ap.add_argument("--k", type=int, default=200)
    ap.add_argument("--benchmark", action="store_true", help="treat the corpus as an outside benchmark: Teach ids land in the held-out side and nothing is written for training")
    ap.add_argument("--model"); ap.add_argument("--url", default="http://127.0.0.1:11434"); ap.add_argument("--samples", type=int, default=5)
    o = ap.parse_args(argv)
    if o.benchmark and o.out:
        raise SystemExit("--benchmark keeps the corpus out of training: drop --out.")
    if not o.out and not o.to_teach_queue:
        raise SystemExit("Give --out (weak training rows) and/or --to-teach-queue.")
    mapping, mh = load_mapping(o.mapping)
    if o.corpus in ("cga_wiki", "cga_cmv"):
        items, stats = load_cga(o.path, o.corpus, mapping, o.limit, o.seed)
    elif o.corpus == "conda":
        items, stats = load_conda(o.path, mapping, o.limit, o.seed)
    elif o.corpus == "cad":
        items, stats = load_cad(o.path, mapping, o.limit, o.seed)
    elif o.corpus == "prosocial":
        items, stats = load_prosocial(o.path, mapping, o.limit, o.seed)
    else:
        items, stats = load_civil(o.path, mapping, o.limit, o.seed)
    print(f"{o.corpus}: {len(items)} items {stats}; mapping hash {mh[:12]}; licence: {LICENCES[o.corpus]}")
    if o.out:
        C.write_jsonl(o.out, [r for it in items for r in to_rows(it, mh)])
        print("wrote", o.out)
    if o.to_teach_queue:
        client = None
        if o.model:
            import eval_report as ER
            client = ER.ollama_client(o.url, o.model)
        q = to_teach_queue(items, o.k, mapping, o.benchmark, client, o.samples, o.seed)
        C.write_jsonl(o.to_teach_queue, q)
        print(f"wrote {len(q)} Teach items to {o.to_teach_queue}" + (" (benchmark ids: held-out side)" if o.benchmark else ""))


if __name__ == "__main__":
    main()
