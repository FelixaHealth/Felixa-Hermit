#!/usr/bin/env python3
"""Data rights for training rows. One policy file (data_rights.json) gives every source and label kind a code:
commercial, research_only, unverified or restricted. A run whose purpose is "commercial" keeps only commercial rows; any other run is research_only.

  python3 rights.py summary teach_train.jsonl weak_cad.jsonl ...      # counts per code, per source

A row's code is the WORST of its text source and its label source (a commercial corpus labelled by Claude is restricted).
Rows carry: source ("sample", "real", "weak:<corpus>", "silver:...", "aug:<kind>" with origin_source) and optionally label_source ("human", "teacher:claude", ...)."""
import argparse, json, os, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
POLICY = os.path.join(HERE, "data_rights.json")
ORDER = ("commercial", "research_only", "unverified", "restricted")          # best to worst


def load(path: str | None = None) -> dict:
    with open(path or POLICY, encoding="utf-8") as f:
        return json.load(f)


def _worst(*codes) -> str:
    return max(codes, key=ORDER.index)


def text_code(row: dict, policy: dict) -> str:
    src = str(row.get("source") or "")
    if src.startswith("aug:"):
        src = str(row.get("origin_source") or "gold")
        if src == "gold":
            src = "sample"
    s = policy["sources"].get(src)
    if s is None and src.startswith("weak:"):
        return "unverified"
    return s["code"] if s else "unverified"


def label_code(row: dict, policy: dict) -> str:
    src = str(row.get("source") or "")
    lab = row.get("label_source")
    if lab is None:                                    # older rows: infer from the source
        lab = "teacher:claude" if src.startswith("silver:") else ("rules" if src.startswith("weak:") else "human")
    l = policy["labels"].get(lab)
    return l["code"] if l else "unverified"


def code(row: dict, policy: dict) -> str:
    return _worst(text_code(row, policy), label_code(row, policy))


def filter_rows(rows: list, purpose: str, policy: dict) -> tuple:
    """(kept, dropped_counts). purpose commercial: only commercial rows stay. purpose research: everything except nothing (all kept)."""
    if purpose not in ("commercial", "research"):
        raise ValueError("purpose must be commercial or research")
    if purpose == "research":
        return list(rows), Counter()
    kept, dropped = [], Counter()
    for r in rows:
        c = code(r, policy)
        if c == "commercial":
            kept.append(r)
        else:
            dropped[c] += 1
    return kept, dropped


def run_rights(rows: list, purpose: str, policy: dict) -> str:
    """The data_rights of a run built from these rows: commercial only when the purpose is commercial and every row is commercial."""
    if purpose == "commercial" and all(code(r, policy) == "commercial" for r in rows):
        return "commercial"
    return "research_only"


def summary(rows: list, policy: dict) -> dict:
    by = Counter((code(r, policy), str(r.get("source") or "")) for r in rows)
    return {"by_code": dict(Counter(code(r, policy) for r in rows)), "by_code_and_source": {f"{c} {s}": n for (c, s), n in sorted(by.items())}}


def quarantined(path: str, policy: dict) -> bool:
    p = path.replace("\\", "/")
    return any(p.endswith(q) for q in policy.get("quarantine", {}).get("files", []))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["summary"]); ap.add_argument("files", nargs="+"); ap.add_argument("--policy")
    o = ap.parse_args()
    pol = load(o.policy)
    rows = [json.loads(x) for f in o.files for x in open(f, encoding="utf-8") if x.strip()]
    print(json.dumps(summary(rows, pol), indent=1))
    sys.exit(0)
