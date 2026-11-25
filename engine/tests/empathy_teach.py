"""Teaching files for Empathy from the made-up labelled chats, offline: the SAME code and format as the app (server/ptb_app/tracks_teach.py with the Empathy kind of server/ptb_app/empathy_teach.py), without a run.

  python tests/empathy_teach.py tests/empathy_ai_sets/dev.json --also tests/empathy_ai_sets/dev_extra.json --eval tests/empathy_ai_sets/final.json [--eval-lang tests/empathy_ai_sets/lang.json] --out DIR

dev (and every --also set) gives train.jsonl and valid.jsonl, split by chat; the --eval set gives eval.jsonl (never trained on); the --eval-lang set gives eval_lang.jsonl.
The labels are the gold tags of the sets: a tag is kept on a message when at least two of the three AI helpers gave it.
--out is required and must not hold teaching files already. Nothing is written anywhere else, the real Claude is never called, and no network is used.

MADE-UP CHATS ONLY. The labels are the agreement of three AI helpers (see tests/empathy_ai_sets/README.md): no person marked any message. final.json is MEASURED ONCE with the frozen prompt: use the valid slice of dev to choose
settings, measure a taught model on final.json once per trained model with `python tests/empathy_ai_eval.py tests/empathy_ai_sets/final.json --engine ollama --model <name>`, and never tune on it."""
from __future__ import annotations
import argparse, hashlib, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server")); sys.path.insert(0, str(Path(__file__).resolve().parent))
from ptb_app import empathy_ai as E, empathy_read as R, pipeline, tracks_teach as TT  # noqa: E402

NAMES = (TT.TRAIN_FILE, TT.VALID_FILE, TT.EVAL_FILE, TT.EVAL_LANG_FILE, TT.MANIFEST_FILE, TT.README_FILE, TT.MODELFILE)
LABEL_NOTE = ("These files were made offline from MADE-UP chats. The labels are the agreement of three AI helpers: a tag is kept when at least two of them gave it. They are not people's labels. "
              "Use the valid slice to choose settings. The test set is measured once: use eval.jsonl once for each trained model, and never tune on it.")


def load(path: str) -> tuple[str, list[dict]]:
    d = json.loads(Path(path).read_text(encoding="utf-8")); return str(d.get("set") or Path(path).stem), d["chats"]


def code_of(setname: str, chat_id: str) -> str:
    return hashlib.sha256(f"offline-teach-1:{setname}:{chat_id}".encode()).hexdigest()[:16]


def chat_record(setname: str, chat: dict, side: str) -> dict:
    """One chat as the tracks_teach functions take it. The AI helpers read every message that may be read, so every such message is read, and its tags are the gold tags of the set."""
    raw = [{"n": m["n"], "who": m["who"], "text": m["text"], "t": None} for m in chat["messages"]]
    prepared = pipeline.prepare(raw); mask = TT.make_masker(raw); read = {m["i"] for m in prepared if E.readable(m)}
    found = {m["n"]: [t for t in (m.get("gold") or ())] for m in chat["messages"] if m.get("gold")}
    tags = {n: tuple(t) for n, t in R.tags_by_message(prepared, found, read).items()}
    moments = [{"n": x["n"], "reply": (x["reply"]["i"] if x["reply"] is not None else None), "outcome": x["outcome"]} for x in R.pair_distress(prepared, tags, read)]
    code = code_of(setname, chat["id"])
    emp = {"msgs": TT.kept_messages(prepared, read, mask, E.readable), "tags": tags, "answers": {}, "added": {}, "moments": moments, "seed": code, "windows_read": 0}
    return {"kind": "empathy", "keys": [], "msgs": [], "conf": {}, "answers": {}, "emp": emp, "by": "ai", "stage": "final", "code": code, "side": side, "gate": False, "source": "gold",
            "teacher": {"engine": "gold", "model": None, "label": TT.LABEL_SOURCES["gold"]}, "masked_for_teacher": True, "seed": code}


def make(train: str, also: list[str] | None = None, eval_: str | None = None, eval_lang: str | None = None) -> dict:
    """The build of the sets, in memory: {train, valid, eval, eval_lang, manifest}. The train sets are split by chat (`side_of` the chat code decides the held-back test, which these sets never use; the valid slice is the 10 percent
    of chats with the lowest second part of the code, at least one), the eval sets go whole to their file."""
    chats = []; pool = []
    for path in [train, *(also or [])]:
        name, cs = load(path); pool += [(name, c) for c in cs]
    codes = {(n, c["id"]): code_of(n, c["id"]) for n, c in pool}
    valid = set(sorted(codes, key=lambda k: int(codes[k][8:16], 16))[:max(1, round(len(pool) * TT.VALID_PERCENT / 100))])
    for n, c in pool: chats.append(chat_record(n, c, "valid" if (n, c["id"]) in valid else "train"))
    for path, side in ((eval_, "eval"), (eval_lang, "eval_lang")):
        if not path: continue
        n, cs = load(path); chats += [chat_record(n, c, side) for c in cs]
    sets = {"train": [load(p)[0] for p in [train, *(also or [])]], "eval": load(eval_)[0] if eval_ else None, "eval_lang": load(eval_lang)[0] if eval_lang else None}
    return TT.build(chats, label_source="gold", notes={"offline": True, "sets": sets, "eval_label_source": "gold", "label_note": LABEL_NOTE})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("train", help="a labelled set of made-up chats, split into train and valid by chat (dev.json)")
    ap.add_argument("--also", action="append", default=[], help="another set for training, split the same way (dev_extra.json); may be given more than once")
    ap.add_argument("--eval", default=None, help="a set that becomes eval.jsonl (final.json)"); ap.add_argument("--eval-lang", default=None, help="a set that becomes eval_lang.jsonl (lang.json)")
    ap.add_argument("--out", required=True, help="the folder to write (made if missing, mode 700)"); a = ap.parse_args(argv)
    out = Path(a.out)
    if out.exists() and not out.is_dir(): print(f"{out} is a file, not a folder. Choose a folder.", file=sys.stderr); return 2
    if any((out / n).exists() for n in NAMES): print(f"{out} already holds teaching files. Choose another folder.", file=sys.stderr); return 2
    try: built = make(a.train, a.also, a.eval, a.eval_lang)
    except TT.Refused as e: print(e.text, file=sys.stderr); return 1
    w = TT.write(built, folder=out, label_note=LABEL_NOTE); c = built["manifest"]["counts"]
    print(f"{w['folder']}: train {c['train']}, valid {c['valid']}, eval {c['eval']}" + (f", eval_lang {c['eval_lang']}" if "eval_lang" in c else "") + f"; dropped {c['dropped']}; labels: the gold tags of the AI helpers")
    return 0


if __name__ == "__main__":
    sys.exit(main())
