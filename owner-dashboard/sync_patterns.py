#!/usr/bin/env python3
"""Copies the engine's pattern library (names and definitions) into pattern_library.json, which the Teach page serves.
The dashboard is built without the engine, so it keeps its own copy. Run this after the engine library changes: python3 sync_patterns.py
tests/test_teach_patterns.py fails when the copy is out of date."""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(HERE, "..", "engine", "server")
OUT = os.path.join(HERE, "pattern_library.json")


def from_engine() -> list[dict]:
    sys.path.insert(0, ENGINE)
    from ptb_app import patterns as P
    return [{"key": p["key"], "name": p["name"], "definition": p["definition"], "short": p["short"], "steps": [s["label"] for s in p["step_defs"]],
             "min_steps": p["min_steps"], "min_people": p["min_people"]} for p in P.LIBRARY]


if __name__ == "__main__":
    lib = from_engine()
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(lib, f, ensure_ascii=False, indent=1); f.write("\n")
    print(f"{len(lib)} patterns written to {OUT}")
