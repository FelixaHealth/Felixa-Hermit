"""Teaching files for the Tracks from the made-up labelled chats, offline: the SAME code and format as the app (server/ptb_app/tracks_teach.py), without a run.

  python tests/track_teach.py tests/track_ai_sets/dev2.json --eval tests/track_ai_sets/final2.json --labels gold --out DIR
  python tests/track_teach.py tests/track_ai_sets/dev2.json --eval tests/track_ai_sets/final2.json --eval-lang tests/track_ai_sets/lang.json --labels results.json --out DIR

dev2 gives train.jsonl and valid.jsonl (split by chat), the --eval set gives eval.jsonl (never trained on), the --eval-lang set gives eval_lang.jsonl.
--labels gold: the gold labels of the set (a mark is kept when at least 2 of the 3 AI helpers marked it; 3 votes is confidence 3, 2 votes is confidence 2).
--labels FILE: the --out file of tests/track_ai_eval.py run on the train set (the marks of the AI that was measured, with the confidence of each). The eval files always use the gold labels: the test must be the careful one.
--out is required and must not hold teaching files already. Nothing is written anywhere else, the real Claude is never called, and no network is used.

MADE-UP CHATS ONLY. The labels are the AI helpers' (they agreed very well with each other; see tests/track_ai_sets/README.md) or a tool output of track_ai_eval.py: they are not people's labels.
Which file may be used to measure a taught model: use the valid slice of dev2 to choose settings; final2 is "measured once" (README.md of the sets), so measure a taught model on it once per trained model and never use it to choose settings."""
from __future__ import annotations
import argparse, hashlib, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server")); sys.path.insert(0, str(Path(__file__).resolve().parent))
from ptb_app import pipeline, tracks as T, tracks_ai as A, tracks_teach as TT  # noqa: E402

NAMES = (TT.TRAIN_FILE, TT.VALID_FILE, TT.EVAL_FILE, TT.EVAL_LANG_FILE, TT.MANIFEST_FILE, TT.README_FILE, TT.MODELFILE)
LABEL_NOTE = ("These files were made offline from MADE-UP chats. The labels are {what}. They are not people's labels. Use the valid slice to choose settings; use eval.jsonl once for each trained model.")


def load(path: str) -> tuple[str, list[dict]]:
    d = json.loads(Path(path).read_text(encoding="utf-8")); return str(d.get("set") or Path(path).stem), d["chats"]


def gold_conf(chat: dict, keys) -> dict:
    """{track: {message number: 2 or 3}} from the votes: 3 votes is confidence 3, 2 votes is confidence 2 (the AI's own scale)."""
    out = {k: {} for k in keys}
    for m in chat["messages"]:
        for k in keys:
            v = (m.get("votes") or {}).get(k, 0) if m.get("votes") else (3 if k in (m.get("gold") or ()) else 0)
            if v >= 2: out[k][m["n"]] = 3 if v >= 3 else 2
    return out


def file_rows(path: str) -> dict:
    """{chat id: {message number: {track: confidence}}} from a track_ai_eval.py --out file (only messages the AI read have a row)."""
    rows: dict = {}
    for r in json.loads(Path(path).read_text(encoding="utf-8"))["rows"]: rows.setdefault(r["chat"], {})[r["n"]] = {k: int(c) for k, c in (r.get("conf") or {}).items()}
    return rows


def chat_record(setname: str, chat: dict, keys, side: str, rows: dict | None = None) -> dict:
    """One chat as the tracks_teach functions take it. With `rows` only the messages that have a row were read (and have a confidence); without, every readable message was read and the labels are the gold ones."""
    raw = [{"n": m["n"], "who": m["who"], "text": m["text"], "t": None} for m in chat["messages"]]
    prepared = pipeline.prepare(raw); mask = TT.make_masker(raw); msgs = []; conf = {k: {} for k in keys}
    mine = (rows or {}).get(chat["id"], {})
    for k, m in enumerate(prepared):
        kind, text = TT._line(m, mask)
        read = kind == "text" and A.readable(m) and (rows is None or m["i"] in mine)
        if kind == "text" and not read: kind = "unread"
        msgs.append({"k": k, "i": m["i"], "label": m["label"], "kind": kind, "text": text, "read": read})
    if rows is None: conf = gold_conf(chat, keys)
    else:
        for n, per in mine.items():
            for key in keys:
                if per.get(key, 0) >= 1: conf[key][n] = per[key]
    code = hashlib.sha256(f"offline-teach-1:{setname}:{chat['id']}".encode()).hexdigest()[:16]
    src = "gold" if rows is None else "file"
    return {"kind": "tracks", "keys": list(keys), "msgs": msgs, "conf": conf, "answers": {k: {} for k in keys}, "by": "ai", "stage": "final", "code": code, "side": side, "gate": False, "source": src,
            "teacher": {"engine": src, "model": None, "label": TT.LABEL_SOURCES[src]}, "masked_for_teacher": True, "seed": code}


def make(train: str, eval_: str | None = None, eval_lang: str | None = None, labels: str = "gold", keys=tuple(k for k in T.KEYS if k != "empathy")) -> dict:
    """The build of the sets, in memory: {train, valid, eval, eval_lang, manifest}. dev2 is split by chat (`side_of` of each chat code), the others go whole to their file."""
    rows = None if labels == "gold" else file_rows(labels); chats = []
    name, cs = load(train)
    codes = {c["id"]: hashlib.sha256(f"offline-teach-1:{name}:{c['id']}".encode()).hexdigest()[:16] for c in cs}
    valid = set(sorted(codes, key=lambda i: int(codes[i][8:16], 16))[:max(1, round(len(cs) * TT.VALID_PERCENT / 100))])           # a small set: the 10 percent of chats with the lowest second part of the chat code (at least one), so valid.jsonl is never empty; still by chat and stable
    for c in cs: chats.append(chat_record(name, c, keys, "valid" if c["id"] in valid else "train", rows))                           # the train set never gives the held-back side: held-back chats are the --eval sets
    for path, side in ((eval_, "eval"), (eval_lang, "eval_lang")):
        if not path: continue
        n, cs = load(path); chats += [chat_record(n, c, keys, side) for c in cs]
    what = "the gold labels of the AI helpers" if labels == "gold" else f"the marks in the teacher file {Path(labels).name}, and the gold labels in the eval files"
    return TT.build(chats, label_source="gold" if labels == "gold" else "file", notes={"offline": True, "sets": {"train": load(train)[0], "eval": load(eval_)[0] if eval_ else None, "eval_lang": load(eval_lang)[0] if eval_lang else None},
                                                                                       "eval_label_source": "gold", "label_note": LABEL_NOTE.format(what=what)}), what


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("train", help="a labelled set of made-up chats, split into train and valid by chat (dev2.json)")
    ap.add_argument("--eval", default=None, help="a set that becomes eval.jsonl (final2.json)"); ap.add_argument("--eval-lang", default=None, help="a set that becomes eval_lang.jsonl (lang.json)")
    ap.add_argument("--labels", required=True, help="gold, or a track_ai_eval.py --out file for the train set"); ap.add_argument("--out", required=True, help="the folder to write (made if missing, mode 700)")
    ap.add_argument("--keys", default=None, help="comma list of tracks; default the four the Tracks pass reads (Empathy has its own pass: tests/empathy_teach.py)"); a = ap.parse_args(argv)
    out = Path(a.out)
    if out.exists() and not out.is_dir(): print(f"{out} is a file, not a folder. Choose a folder.", file=sys.stderr); return 2
    if any((out / n).exists() for n in NAMES): print(f"{out} already holds teaching files. Choose another folder.", file=sys.stderr); return 2
    keys = [k for k in T.KEYS if k in (a.keys.split(",") if a.keys else [x for x in T.KEYS if x != "empathy"])]
    try: built, what = make(a.train, a.eval, a.eval_lang, a.labels, keys)
    except TT.Refused as e: print(e.text, file=sys.stderr); return 1
    w = TT.write(built, folder=out, label_note=LABEL_NOTE.format(what=what)); c = built["manifest"]["counts"]
    print(f"{w['folder']}: train {c['train']}, valid {c['valid']}, eval {c['eval']}" + (f", eval_lang {c['eval_lang']}" if "eval_lang" in c else "") + f"; dropped {c['dropped']}; labels: {what}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
