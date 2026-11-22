#!/usr/bin/env python3
"""One read-only registry of every pattern the Hermit engine defines (about 300) and how each is read today.
Built from the engine's own sources: engine/docs/PTB_LIBRARY.md (generated from the code), ptb_behaviours.json, toxic_library, tem_gaming.
It changes nothing in the frozen library. Output: pattern_registry.csv. Run with the engine's Python (needs httpx for imports):
  python3 pattern_registry.py ../engine  pattern_registry.csv"""
import csv, json, re, sys, collections
root = sys.argv[1] if len(sys.argv) > 1 else "../engine"; out = sys.argv[2] if len(sys.argv) > 2 else "pattern_registry.csv"
sys.path.insert(0, f"{root}/server")
from ptb_app.felixa_safety import toxic_library as TL, tem_gaming as TG
from ptb_app import toxic_ai
doc = open(f"{root}/docs/PTB_LIBRARY.md", encoding="utf-8").read().split("\n")
sec = ""; rows = collections.defaultdict(list)
for l in doc:
    if l.startswith("# "): sec = l[2:3]
    elif l.startswith("| ") and not l.startswith("| ID") and not l.startswith("|---"):
        c = [x.strip() for x in l.strip().strip("|").split("|")]
        if c and re.match(r"^[A-Z]{1,5}-?[A-Z]?\d{1,3}[a-z]?$", c[0]): rows[sec].append(c)
beh = {b["id"]: b for b in json.load(open(f"{root}/server/ptb_app/engine/data/ptb_behaviours.json"))["behaviours"]}
spec_ids = set()
import glob
for f in glob.glob(f"{root}/server/ptb_app/engine/data/ptb_specs/*.json"):
    spec_ids |= {s["id"] for s in json.load(open(f))["specs"]}
R = []
def add(layer, id_, name, family, reader, note=""): R.append((layer, id_, name, family, reader, note))
# 2. pre-toxic: the Hermit reader reads 90 cues and the engine's 131 specs combine them into behaviours
for c in rows["2"]:
    t = c[-1].lower(); b = beh.get(c[0], {})
    if t.startswith("read now"): r = "word_rule+ai_reader"
    elif t.startswith("blocked") or "needs days" in t: r = "needs_timeline_or_other_channel"
    elif t.startswith("needs reader"): r = "ai_reader (needs reader)"
    elif t.startswith("linked"): r = "ai_reader+linked_rule"
    else: r = "ai_reader (spec, new)"
    add("pre-toxic", c[0], c[1], b.get("family", ""), r if c[0] in spec_ids else "definition_only", c[-1][:60])
for c in rows["3"]:
    if c[0].startswith("ESC-"): add("escalation code", c[0], c[1], "", "core+fem_rules; ai_reader" if c[0] not in ("ESC-11", "ESC-12", "ESC-13") else "core+fem_rules")
read_words = {c[0]: c[-1] for c in rows["4"]}
for e in TL.ENTRIES:
    w = read_words.get(e["id"], ""); ai = e["id"] not in toxic_ai.NOT_BY_MODEL
    add("toxic", e["id"], e.get("title") or e.get("name") or "", "", (("word_rule+ai_reader" if ai else "word_rule only") if w.lower().startswith("word rules") else ("ai_reader" if ai else "definition_only")), w[:40])
AI_HR = re.compile(r"^(FBI-0(0[1-9]|1[0-2])|V0[1-7]|H0[1-8])$")
for c in rows["5"]:
    t = " ".join(c[1:]).lower()
    rd = "ai_reader" if AI_HR.match(c[0]) else ("word_rule (part)" if "read in part" in t else "word_rule+ai_reader" if c[0].startswith("D") else "definition_only")
    add("high risk", c[0], c[1][:60], "", rd)
for c in rows["6"]: add("conflict detector", c[0], c[1][:60], "", "word_rule (Conflict page)")
for e in TG.ENTRIES:
    if str(e["id"]).startswith("GM-"): add("gaming (TEM)", e["id"], e.get("title", ""), "", "definition_only", "nothing reads these yet")
w = csv.writer(open(out, "w", newline="", encoding="utf-8")); w.writerow(["layer", "id", "name", "family", "reader_today", "note"]); w.writerows(R)
c = collections.Counter(r[0] for r in R); print("total", len(R), dict(c)); print(collections.Counter((r[0], r[4]) for r in R).most_common(30))
