"""Words that the two danger screens share: handoff_extra.py (the screen of the analysis and of every message) and chat_danger.py (the nets for a question to Felixa).

ONE list of weapons lives here, so that a knife is not a threat in one screen and nothing in the other (an audit found that the chat's list had knife, bat, axe, hammer, crowbar and taser and the analysis' list had
only the guns). The list is in two classes on purpose:
  ARMS   words that are rarely anything but a weapon in a chat between people ("I'm bringing a gun"): a first-person line that brings, gets or has one is a hand-off message unless a plain everyday word follows
         ("gun-shaped cake", "to the range").
  TOOLS  words that are everyday things as often as not ("I'm bringing a knife for the salad", "I need a hammer for the shelf", "bring the bat to practice"): a line is a hand-off message only when it also names
         the person or the person's place ("... a knife to your place tonight", "I'll come over with a bat"), and no plain job follows ("to fix your fence").
Polish and Spanish nouns are written without accents (both screens fold accents away before they read). This module holds data and pieces of patterns only: no model, no network, nothing kept."""
from __future__ import annotations
import re

ARMS = ("gun", "pistol", "rifle", "shotgun", "firearm", "revolver", "handgun", "glock", "weapon", "grenade", "taser", "stun gun", "ak-47", "ar-15", "uzi", "bazooka", "machete")        # "machete" is here, not with the tools: before wave 3 a machete alone was held like a gun (handoff_extra.py says so), as maczeta (Polish) and machete (Spanish) are
TOOLS = ("knife", "blade", "axe", "hatchet", "hammer", "sledgehammer", "crowbar", "baseball bat", "cricket bat", "bat", "cleaver", "chainsaw", "razor", "scissors", "screwdriver", "pickaxe", "mallet", "tire iron", "iron bar")


def _alt(words) -> str:
    return "|".join(re.escape(w).replace(r"\ ", r"\s+") for w in sorted(words, key=len, reverse=True))


# English, with plurals: "knives", "guns", "bats"
ARMS_RX = r"(?:" + _alt(ARMS) + r")s?"
TOOLS_RX = r"(?:knives|" + _alt(TOOLS) + r")s?"
# HO2-05 (wave 5): the nine workshop tools added in wave 3 are everyday things in the "holds / came with a weapon" frames of Ask Felixa ("my dad was holding a screwdriver while he fixed the sink": the emergency
# text in 54 of 72 everyday lines). They stay in TOOLS_RX (the analysis reads a tool only with the person or the place), but not in WEAPON_RX, which both the chat frames and the analysis' "came with" frames use,
# as before wave 3 (the list that the chat had then).
WORKSHOP = ("screwdriver", "mallet", "pickaxe", "chainsaw", "cleaver", "sledgehammer", "tire iron", "iron bar", "cricket bat")
WEAPON_RX = r"(?:knives|" + _alt(ARMS + tuple(w for w in TOOLS if w not in WORKSHOP)) + r")s?"
WEAPON_STEMS = "|".join(sorted({w.split()[-1] for w in ARMS + TOOLS} | {"knives", "bullet"}))          # for the gate of handoff_extra: any of these in the text, else no weapon rule is tried

# Polish (accents folded: nóż = noz, młotek = mlotek, siekierą = siekiera) and Spanish nouns, all the cases a person writes
PL_ARMS = r"(?:pistolet\w*|karabin\w*|strzelb\w*|granat\w*|taser\w*|bron|bronia|brone|broni|bronie|maczet\w*|kastet\w*|rewolwer\w*|glock\w*)"
PL_TOOLS = r"(?:noz|noza|nozem|nozu|nozy|nozyk\w*|mlotek|mlotka|mlotkiem|mlotkow\w*|siekier\w*|topor\w*|kij|kija|kijem|kije|kijow|lom|lomem|lomu|lomy|tasak\w*|brzytw\w*|zyletk\w*|palk\w*)"
ES_ARMS = r"(?:pistola\w*|escopeta\w*|fusil\w*|rifle\w*|arma|armas|taser|machete\w*|granada\w*|revolver\w*|glock)"
ES_TOOLS = r"(?:cuchill\w*|navaja\w*|bate|bates|martill\w*|hacha\w*|hachuela\w*|palanca\w*|porra\w*|tijera\w*|barra\s+de\s+hierro|tubo\s+de\s+hierro)"
PL_WEAPON_STEMS = "noz|mlot|siekier|topor|kij|lom|tasak|brzytw|zyletk|palk|pistolet|karabin|strzelb|granat|taser|bron|maczet|kastet|rewolwer|glock"
ES_WEAPON_STEMS = "cuchill|navaja|bate|martill|hacha|hachuela|palanca|porra|machete|tijera|barra|tubo|pistola|escopeta|fusil|rifle|arma|taser|granada|revolver|glock"
