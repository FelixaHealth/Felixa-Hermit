#!/usr/bin/env python3
"""Copies the engine's Pattern Library into the Hermit app, so the Behaviour Patterns > Escalation tab shows exactly what the algorithm uses.

Source: engine/server/ptb_app/patterns.py (LIBRARY, STEP_TYPES) and categories.py. Target: the block between <!-- PLIB:start --> and <!-- PLIB:end --> in hermit-app/index.html.
Run from anywhere:  python3 hermit-app/embed_pattern_library.py
Run it again whenever the library changes. It changes nothing else in the page."""
import json, re, sys, pathlib

here = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "engine" / "server"))
from ptb_app import patterns as P, categories as C   # noqa: E402

NEW = {"tit_for_tat", "criticism_cascade", "failed_repair", "pile_on", "scapegoating", "ignored_in_group", "help_unanswered", "dissent_shut_down", "mood_spread",
       "us_vs_them", "ultimatum_ladder", "tilt_spiral"}   # added 2026-11-26, not validated on real chats (docs/PATTERN_ADDITIONS_2026-11-26.md)
cat_no = {v: i for i, v in enumerate(C.IDS, 1)}

# Reading aid for the Escalation tab filter "What it does". It is NOT an engine field: each pattern is placed by hand under the effect its own `function` sentence describes.
# Written 2026-11-26 from the 34 `function` texts; change it here and re-run this script.
EFFECTS = [
    ("Makes saying no cost more", ["pressure_loop", "asking_after_stepback", "guilt_cycle", "boundary_testing", "bargaining", "charm_then_ask", "reframe_no", "ultimatum_ladder", "silence_pressure"]),
    ("Keeps someone hoping or chasing", ["pursue_withdraw", "push_pull", "intermittent_reward", "future_faking", "hot_cold", "love_bombing", "moving_goalposts"]),
    ("Steers the talk or keeps it unclear", ["deflect_clarity", "blame_shifting", "apology_repeat", "probing"]),
    ("Builds a fight and blocks calm", ["tit_for_tat", "criticism_cascade", "failed_repair", "tilt_spiral"]),
    ("Leaves one person alone or cuts them off", ["pile_on", "scapegoating", "ignored_in_group", "help_unanswered", "side_channel", "insinuation", "isolation_nudging"]),
    ("Moves the whole group one way", ["mood_spread", "us_vs_them", "dissent_shut_down"]),
]
# Three-letter codes for the tiles. The first six already existed in the app (PCODE); the other 28 were chosen on 2026-11-26 and checked against every code in the Behaviours table.
CODES = {"pressure_loop": "PAR", "guilt_cycle": "GAR", "push_pull": "PSH", "future_faking": "FUT", "hot_cold": "MXS", "deflect_clarity": "OVR",
         "asking_after_stepback": "ASB", "pursue_withdraw": "PWD", "love_bombing": "LBM", "intermittent_reward": "IRW", "moving_goalposts": "MVG", "side_channel": "SDC", "insinuation": "INU",
         "boundary_testing": "BTS", "bargaining": "BRG", "charm_then_ask": "CHA", "blame_shifting": "BLS", "silence_pressure": "SLP", "isolation_nudging": "ING", "reframe_no": "RFN",
         "apology_repeat": "APR", "probing": "PRB",
         "tit_for_tat": "TFT", "criticism_cascade": "CDC", "failed_repair": "FRP", "pile_on": "PLO", "scapegoating": "SCG", "ignored_in_group": "IGN", "help_unanswered": "HUN",
         "dissent_shut_down": "DSD", "mood_spread": "MSP", "us_vs_them": "UVT", "ultimatum_ladder": "UTL", "tilt_spiral": "TLT"}
assert set(CODES) == {p["key"] for p in P.LIBRARY} and len(set(CODES.values())) == len(CODES), "one unique code per pattern"
EFFECT_OF = {k: (i, name) for i, (name, keys) in enumerate(EFFECTS, 1) for k in keys}
assert set(EFFECT_OF) == {p["key"] for p in P.LIBRARY}, "every pattern needs an effect"


def entry(p):
    types = P.STEP_TYPES.get(p["key"], {})
    return {"key": p["key"], "code": CODES[p["key"]], "effect_no": EFFECT_OF[p["key"]][0], "effect": EFFECT_OF[p["key"]][1], "name": p["name"], "definition": p["definition"], "short": p.get("short", ""), "new": p["key"] in NEW,
            "roles": [{"key": r["key"], "label": r["label"]} for r in p["roles"]], "min_steps": p["min_steps"], "min_people": p.get("min_people", 2),
            "mechanism": list(p["mechanism"]), "function": p["function"], "why_confusing": p["why_confusing"],
            "alternatives": list(p["alternatives"]), "what_to_check": list(p["what_to_check"]),
            "categories": ["C%02d" % cat_no[c] for c in p["categories"]],
            "steps": [{"key": s["key"], "role": s["role"], "label": s["label"], "text": s["text"], "type": types.get(s["key"], "other")} for s in p["step_defs"]]}


data = [entry(p) for p in P.LIBRARY]
block = "<!-- PLIB:start -->\n<script type=\"application/json\" id=\"plib-src\">" + json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>\n<!-- PLIB:end -->"
page = here / "index.html"
html = page.read_text(encoding="utf-8")
if "<!-- PLIB:start -->" in html:
    html = re.sub(r"<!-- PLIB:start -->.*?<!-- PLIB:end -->", lambda m: block, html, flags=re.S)
else:
    anchor = '<script type="text/plain" id="bpt-src">'
    assert anchor in html, "anchor not found"
    html = html.replace(anchor, block + "\n" + anchor, 1)
page.write_text(html, encoding="utf-8")
print(f"{len(data)} patterns embedded ({sum(1 for d in data if d['new'])} new)")
