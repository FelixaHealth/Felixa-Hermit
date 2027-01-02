#!/usr/bin/env python3
"""Copies the High-Risk alert library's definitions, suggested responses and named sources into the Hermit app, so the report states only what the library holds.
Run from anywhere after the library changes:  python3 hermit-app/tools/embed_alerts.py"""
import json, pathlib, re, sys

root = pathlib.Path(__file__).resolve().parents[2]
lib = json.loads((root / "engine/server/ptb_app/felixa_safety/data/fbi_safety_55.json").read_text(encoding="utf-8"))
page = root / "hermit-app/index.html"
sys.path.insert(0, str(root / "engine/server"))
from ptb_app import categories as C   # noqa: E402
beh = json.loads((root / "engine/server/ptb_app/engine/data/ptb_behaviours.json").read_text(encoding="utf-8"))
beh = beh if isinstance(beh, list) else beh["behaviours"]
data = {"examples": {b["id"]: [b.get("example", ""), b.get("looks_fine", "")] for b in beh},
        "categories": [[c[1], c[4]] for c in C._CATS],
        "alerts": {a["id"]: [a["positive_condition"], a["suggested_response"]] for a in lib["alerts"]},
        "count": len(lib["alerts"]), "sources": [[s["label"], s["url"]] for s in lib["sources"]]}
block = "  /* ALERTS:start */\n  var ALERTS=" + json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("</", "<\\/") + ";\n  /* ALERTS:end */\n"
html = page.read_text(encoding="utf-8")
new, n = re.subn(r"  /\* ALERTS:start \*/\n.*?  /\* ALERTS:end \*/\n", lambda m: block, html, flags=re.S)
assert n == 1, "marker block not found"
page.write_text(new, encoding="utf-8")
print("alerts:", len(data["alerts"]), "sources:", len(data["sources"]))
