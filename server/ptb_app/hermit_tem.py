"""TEM fed by the Hermit AI reader. TEM (felixa_safety/tem.py) only reads matches; here they come from the AI instead of the word rules:
  - High Risk matches: the coercion, violence and hate acts of hermit_reader (hermit_reader.high_risk_result)
  - Toxic matches: the Toxic layer (toxic_ai.matches). High Risk wins: a Toxic match on a message High Risk holds is dropped; the severity 3 entries (TX-B04, C01, C03) are moved to High Risk by felixa_safety.toxic_promote exactly as the word-rule path does
  - stop requests: the BND candidates of the escalation layer
Not fed: the owner's word lists (tem_lexicon) and the gaming definitions, which are word rules; so TEM's S3, S4 and HR come from the AI and nothing else gives TEM a stage. TEM's own rules for moving up and down are unchanged.
It never raises (TEM is None when it cannot be read) and changes nothing else. Held, unvalidated; names only, never a quoted word."""
from __future__ import annotations
from typing import Mapping, Sequence

from . import hermit_reader as R, toxic_ai
from .felixa_safety import tem, toxic_promote


def read(res: R.HermitRead, prepared: Sequence[Mapping], model: str, game_setting: str | None = None) -> dict:
    """{"tem": TEM's answer or None, "toxic": {"matches", "promoted", "dropped"}, "high_risk_matches": the High Risk matches TEM was given, "complete": whether the layers TEM needs were read}. Never raises."""
    try:
        hr = R.high_risk_result(res, prepared, model)["matches"]; hr_ns = {n for x in hr for n in x["messages"]}
        tox_all = toxic_ai.matches(res.toxic); tox = [x for x in tox_all if x["messages"][0] not in hr_ns]
        spk = {int(m["i"]): m["label"] for m in prepared}; times = {int(m["i"]): m.get("t") for m in prepared}
        stops = sorted({int(c["n"]) for c in res.escalation if "BND" in (c.get("codes") or ())})
        pr = toxic_promote.promote(tox, spk, stops, times); hr = hr + pr["promoted"]
        texts = {int(m["i"]): str(m.get("text") or "") for m in prepared}
        out = tem.read({"matches": hr, "toxic": {"matches": pr["keep"]}}, (), (), spk, stops, len(prepared), game_setting=game_setting, texts=texts, by_setting=True)
        needed = ("escalation", "toxic", "high_risk")
        return {"tem": out, "toxic": {"matches": pr["keep"], "promoted": pr["names"], "dropped": len(tox_all) - len(tox)}, "high_risk_matches": len(hr), "complete": all(l in res.status and not res.not_read.get(l) for l in needed)}
    except Exception:
        return {"tem": None, "toxic": {"matches": [], "promoted": [], "dropped": 0}, "high_risk_matches": 0, "complete": False}
