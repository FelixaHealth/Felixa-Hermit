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
        tox_all = toxic_ai.matches(res.toxic); tox = list(tox_all)          # a message can be both Toxic and High Risk (owner decision, 2026-11-25)
        spk = {int(m["i"]): m["label"] for m in prepared}; times = {int(m["i"]): m.get("t") for m in prepared}
        stops = sorted({int(c["n"]) for c in res.escalation if "BND" in (c.get("codes") or ())})
        pr = toxic_promote.promote(tox, spk, stops, times); hr = hr + pr["promoted"]
        texts = {int(m["i"]): str(m.get("text") or "") for m in prepared}
        out = tem.read({"matches": hr, "toxic": {"matches": pr["keep"]}}, (), (), spk, stops, len(prepared), game_setting=game_setting, texts=texts, by_setting=True)
        needed = ("escalation", "toxic", "high_risk")
        return {"tem": out, "toxic": {"matches": pr["keep"], "promoted": pr["names"], "dropped": len(tox_all) - len(tox)}, "high_risk_matches": len(hr), "complete": all(l in res.status and not res.not_read.get(l) for l in needed)}
    except Exception:
        return {"tem": None, "toxic": {"matches": [], "promoted": [], "dropped": 0}, "high_risk_matches": 0, "complete": False}


def merge_into_safety(safety: Mapping | None, hr: Mapping, tem_pack: Mapping) -> dict | None:
    """The Hermit AI matches added to result["safety"] (the word-rule pack), so the Safety page and TEM see one list. `hr`: hermit_reader.high_risk_result; `tem_pack`: read() above. Nothing of the word-rule pack is removed: its matches stay, the AI's are added
    (their ids start with A or H, the word rules' with S, C or T, so none clashes; an id that does clash is skipped). The Toxic list gets the AI's Toxic matches. TEM is replaced by the AI-fed TEM when it could be read (the word-rule one stays as `tem_words`).
    High Risk says what it did not read: `hermit_not_read` and `hermit_notice`. A copy is returned; the pack given is not changed. None when there is no safety pack."""
    if not isinstance(safety, Mapping): return None
    out = {**safety}; have = {m.get("id") for m in out.get("matches") or []}
    add = [m for m in hr.get("matches") or [] if m.get("id") not in have]
    out["matches"] = [*(out.get("matches") or []), *add]
    out["held"] = [*(out.get("held") or []), *[h for h in hr.get("held") or [] if h.get("match") in {m["id"] for m in add}]]
    out["messages"] = {**(out.get("messages") or {}), **{k: v for k, v in (hr.get("messages") or {}).items() if k not in (out.get("messages") or {})}}
    tox = dict(out.get("toxic") or {}); known = {m.get("id") for m in tox.get("matches") or []}
    new_tox = [m for m in (tem_pack.get("toxic") or {}).get("matches") or [] if m.get("id") not in known]
    tox["matches"] = [*(tox.get("matches") or []), *new_tox]; tox["summary"] = {**(tox.get("summary") or {}), "matches": len(tox["matches"])}; out["toxic"] = tox
    s = dict(out.get("summary") or {}); risk = [m for m in out["matches"] if m.get("valence") == "risk"]
    s.update({"matches": len(out["matches"]), "held": len(risk), "incidents": len({m.get("incident") for m in out["matches"]})}); out["summary"] = s
    if tem_pack.get("tem") is not None:
        if out.get("tem") is not None: out["tem_words"] = out["tem"]
        out["tem"] = tem_pack["tem"]
    out["hermit_not_read"] = list(hr.get("not_read") or []); out["hermit_notice"] = hr.get("notice")
    if hr.get("notice"): out["limits"] = [*(out.get("limits") or []), hr["notice"]]
    return out
