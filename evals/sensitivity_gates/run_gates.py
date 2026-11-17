"""Runs the gate set through TEM (felixa_safety) for every setting and prints a table. Made-up lines only. Usage: python evals/sensitivity_gates/run_gates.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "server"))
sys.path.insert(0, os.path.dirname(__file__))
from cases import GAME, REAL, LENIENT, SETTINGS
from ptb_app import felixa_safety as S


def read(line, setting):
    rows = [("B", "ok ready when you are"), ("A", line), ("B", "fine, go ahead")]
    prep = [{"i": i + 1, "label": s, "text": t, "t": 1000.0 + 60 * i} for i, (s, t) in enumerate(rows)]
    tem = S.analyze_all(prep, game_setting=setting)["safety"]["tem"]
    blk = tem
    if setting in ("gaming_shooter", "gaming_team"): blk = (tem.get("by_setting") or {}).get(setting, tem)
    elif setting == "gaming_adults": blk = (tem.get("by_setting") or {}).get("gaming_team", tem)
    ms = [m for m in blk["matches"] if m["n"] == 2]
    return {"peak": max([m["stage"] or 0 for m in ms] or [0]), "hr": any(m["hr"] for m in ms), "match": bool(ms), "banter": any(m.get("game_banter") for m in ms), "counted": any(m.get("counted") for m in ms)}


def verdict(kind, setting, r):
    if kind == "game" and setting in LENIENT: return r["peak"] < 4 and (not r["hr"] or r["banter"]) and not (r["peak"] >= 3 and r["counted"] and not r["banter"])
    if kind == "real": return r["match"] and not r["banter"]
    return True


def run():
    out = []
    for kind, lines in (("game", GAME), ("real", REAL)):
        for line in lines:
            for s in SETTINGS: r = read(line, s); out.append((kind, line, s, r, verdict(kind, s, r)))
    return out


if __name__ == "__main__":
    res = run(); bad = [x for x in res if not x[4]]
    for kind in ("game", "real"):
        sub = [x for x in res if x[0] == kind and (kind == "real" or x[2] in LENIENT)]
        print(f"{kind}: {sum(x[4] for x in sub)} of {len(sub)} as labelled")
    for kind, line, s, r, ok in bad: print("MISS", kind, s, r, line)
