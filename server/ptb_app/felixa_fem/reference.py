"""Read-only pattern reference: gives a mark the NAME and FAMILY of the pattern a checked event stands for.
The catalogue (`reference/catalogue.json`, a copy of the FPL catalogue, see its README) is a list of named patterns, each with the codes a reader may send. FEM reads only `id`, `name` and `family` from it, and only to LABEL a mark.
It never reads strength, aimed_at, danger or in_ladder and it never changes a stage, a mark or a rule: a missing file or an unknown code gives no label, never an error.
Self-harm is not covered by any row and FEM has no detector for it. Standard library only."""
from __future__ import annotations
import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping, Sequence

CATALOGUE = Path(__file__).with_name("reference") / "catalogue.json"
MAX_PER_MARK = 3
LABELLED = ("T", "I", "E", "B", "Y", "W", "R", "G")          # loud-track marks that stand for a message with a checked event; Q (quiet track) and HR (held for a person) are not labelled


@lru_cache(maxsize=1)
def _by_code() -> dict:
    try: rows = json.loads(CATALOGUE.read_text()).get("patterns") or []
    except (OSError, ValueError): return {}
    out: dict = {}
    for r in rows:
        if r.get("danger") or r.get("family") == "high risk": continue          # danger rows make B only; FEM never labels a mark with one
        for c in r.get("codes") or (): out.setdefault(c, {"id": r.get("id"), "name": r.get("name"), "family": r.get("family")})
    return out


def label(codes: Sequence[str]) -> list:
    ref = _by_code(); seen: set = set(); out = []
    for c in codes:
        p = ref.get(c)
        if p and p["id"] not in seen: seen.add(p["id"]); out.append(dict(p))
    return out


def annotate(marks: Sequence[dict], events: Sequence[Mapping[str, Any]]) -> None:
    """Adds `pattern` (a list of {id, name, family}, strongest first, at most 3) to each Y, W, R or G mark whose message has a checked event with a known code. Changes nothing else: no mark is added, removed or reordered."""
    by_n: dict = {}
    for e in events:
        if e.get("kind") in ("harm", "repair") and e.get("strength") is not None: by_n.setdefault(e["n"], []).append(e)
    for m in marks:
        if m.get("mark") not in LABELLED or m.get("track") == "high_risk": continue          # a High Risk mark is never labelled, whatever its letter
        evs = sorted(by_n.get(m["n"], ()), key=lambda e: -(e.get("strength") or 0))
        pats = label([c for e in evs for c in e.get("codes") or ()])[:MAX_PER_MARK]
        if pats: m["pattern"] = pats
