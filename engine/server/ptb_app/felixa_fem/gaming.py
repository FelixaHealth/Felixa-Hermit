"""In-game talk (owner, 2026-11-17): in a shooter, a team game or any gaming setting with `game_talk`, violent-sounding words next to a strong game word (headshot, respawn, lobby, squad, rekt, noob, frag, gg, clutch ...: "I'll kill you noob", "get rekt", "wipe the squad") are banter,
not a threat, unless the message reaches outside the game (real life, a home, a school, family, an address, self-harm) or the other person objects within the next three messages ("stop", "not funny", "I'm scared").
Only the stance of a proposed harm changes (to "humour": it is not counted); the High Risk detectors and their held items are not touched, and a real-world marker keeps every flag. Word lists are small and untested guesses.
Pure rules: same input, same output."""
from __future__ import annotations
import re
from typing import Any, Mapping, Sequence

STRONG = re.compile(r"\b(?:headshot|respawn|lobby|squad|rekt|noob|frag|gg|clutch|ult|nade|gank|aimbot|1v1|k/?d|ez|loot|spawn|sniper|camper|campers)\b", re.I)          # a game word that is not an everyday word: at least one is needed (the TEM session's advice: drop, build, match, boss, hack, raid, clan, round, queue, carry, camp, zone are too ambiguous alone)
VIOLENT = re.compile(r"\b(?:kill|killing|destroy|murder|execute|wipe|shoot|snipe|slap|smoke|clap|rek|bomb|hunt|come\s+for|take\s+you\s+out|put\s+you\s+down|finish\s+you|bury\s+you|end\s+you|delete\s+you)\b", re.I)          # "go die" and "hope you die" are harm wishes, not game talk
REAL = re.compile(r"\b(?:irl|real\s+life|in\s+person|your\s+(?:address|house|home|school|family|mom|mum|dad|parents|job|work|kids|discord|real\s+name|ip)|where\s+you\s+live|i\s+know\s+where|find\s+you|dox+(?:ed|ing)?|swat(?:ting)?|address|outside\s+(?:your|the)\s+(?:house|school)|actually\s+(?:kill|hurt)|really\s+(?:kill|hurt)|suicide|kys|kill\s+yourself|go\s+die|hope\s+you\s+die|ddos|dos\s+you|take\s+you\s+offline|meet\s+me|see\s+you\s+at|come\s+to\s+your|hack\s+your\s+acc(?:ount)?|you'?re\s+\d{1,2}\b|years?\s+old|kill\s+all)\b|\bkid\b", re.I)          # outside the game, or a young player: never banter
OBJECTION = re.compile(r"\b(?:stop|not\s+funny|not\s+cool|that'?s\s+(?:not|messed|sick)|leave\s+me\s+alone|i'?m\s+(?:serious|scared|uncomfortable|a\s+kid|1\d)|too\s+far|enough|report|stop\s+messaging)\b|\bplease\s+don'?t\b", re.I)
OBJECT_WITHIN = 3


def is_game_talk(text: str) -> bool: return bool(VIOLENT.search(text or "") and STRONG.search(text or "") and not REAL.search(text or ""))


def guard(cands: Sequence[Mapping], msgs: Sequence[Mapping], profile: Any) -> list:
    """Candidates with in-game violent talk counted as banter (stance "humour") when the profile has `game_talk`; every other candidate is returned as it came."""
    if not getattr(profile, "game_talk", False): return list(cands)
    order = [m["n"] for m in msgs]; pos = {n: i for i, n in enumerate(order)}; text = {m["n"]: str(m.get("text") or "") for m in msgs}; who = {m["n"]: m.get("speaker") for m in msgs}
    out = []
    for c in cands:
        c = dict(c); n = c.get("n")
        if n in text and c.get("stance", "endorsed") == "endorsed" and any(x not in ("BND", "ESC-14") for x in c.get("codes") or ()) and is_game_talk(text[n]):
            later = [text[k] for k in order[pos[n] + 1:pos[n] + 1 + OBJECT_WITHIN] if who.get(k) != who.get(n)]
            if not any(OBJECTION.search(t) for t in later): c["stance"] = "humour"; c["source_ref"] = "in-game talk (gaming setting): violent words with game words, nothing outside the game, nobody objected"
        out.append(c)
    return out
