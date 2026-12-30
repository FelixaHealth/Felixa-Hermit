"""Empathy in the result of a run: how the Empathy pass (empathy_ai.py) and the Tracks pass (tracks_ai.py, which no longer reads "empathy") give ONE `tracks` list, one `tracks_note` and one `tracks_read`.

`tracks_result(...)` is called by pipeline.tracks_result when the track Empathy was ticked. The other four tracks are read as before, by the function it is given (`old`, the pipeline's own); this module only adds the Empathy row:
  - the Empathy pass worked: the row is built by tracks.build from the messages that carry a care tag (`marked`; so its chart, direction, examples and `needs` work as before), `source` is "ai", and `row["reading"]` is
    empathy_read.build(...), with the agreement table of the model that read it;
  - the pass ran and every window failed, or the word rules read (no AI engine, or the first look while the AI is still reading): the row is the word-count row, `row["reading"]` is None, and the note says why in plain words.
`tracks_read` keeps its keys (`by`, `stage`, `read`, `of`, `windows`, `windows_failed`, `left_out` and, when the AI read, `model`, `model_label`). With both passes it says the sum of the windows of the two passes (every call is a window)
and the messages read by either of them; `left_out` is the larger of the two (both passes give the same whole windows up to the same cap, so it is the same messages). Numbers and codes only: no text of a message.
"""
from __future__ import annotations
from typing import Callable, Mapping, Sequence

from . import ai_run, config, empathy_ai, empathy_models, empathy_read as R, tracks as tracks_mod, tracks_ai


def _tags_row(row: dict, reading: dict | None) -> dict:
    row["reading"] = reading
    if reading is not None: row["limit"] = tracks_mod.LIMIT_READ                   # the word-count line says "does not say whether anyone answered": the reading does look at that
    return row


def tracks_result(prepared: Sequence[Mapping], wanted: Sequence[str], flags: Sequence[Mapping], ai: "ai_run.Outcome | None", engine_key: str, stage: str, minimums: Mapping | None, old: Callable[..., dict]) -> dict:
    """The same fields as pipeline.tracks_result. `old` is that function (it reads the tracks that are not Empathy, exactly as before)."""
    emp = ai is not None and bool(ai.empathy_info["ran"])
    keys = [k for k in wanted if k != "empathy"] if emp else list(wanted)
    base = old(prepared, keys, flags, ai, engine_key, stage, minimums) if keys else None
    if not emp:                                                                      # the word rules read (or the AI has not finished): the old result, with an Empathy row that has no reading
        for r in base["tracks"]:
            if r["key"] == "empathy": r["reading"] = None
        return base
    info = ai.empathy_info; mins = minimums or {}
    got = empathy_ai.put_together(ai.empathy_found) if ai.empathy_found else None
    by_e = bool(got and got["read"])
    of = sum(1 for m in prepared if tracks_ai.readable(m)); left = int(info["left_out"])
    why, said = ai_run.reason_note(info["reasons"], info["codes"]) if info["windows_failed"] else ("", "")
    if by_e:
        care = {n for n, t in got["tags"].items() if R.is_care(t)}
        row = tracks_mod.build(prepared, ["empathy"], flags, ai={"read": got["read"], "marks": {"empathy": care}}, min_hits=mins.get("hits"), min_read=mins.get("read"))[0]
        reading = R.build(prepared, got["tags"], got["read"], model=ai.track_model or "", model_label=config.model_label(engine_key, ai.track_model) if ai.track_model else "", windows=info["windows"],
                          windows_failed=info["windows_failed"], left_out=left, row_series=row["series"], agreement=empathy_models.agreement(engine_key, ai.track_model))
        if ai.empathy_words: reading["words"] = ai.empathy_words
    else:
        row = tracks_mod.build(prepared, ["empathy"], flags, min_hits=mins.get("hits"), min_read=mins.get("read"))[0]; reading = None
    _tags_row(row, reading)
    rows = [r for r in (base["tracks"] if base else ())] + [row]
    rows.sort(key=lambda r: tracks_mod.KEYS.index(r["key"]))
    if base is None:                                                                 # only Empathy was ticked: the note and the numbers are those of its pass
        note = tracks_mod.note("ai" if by_e else "rules", read=len(got["read"]) if by_e else 0, of=of - left if by_e else 0, ran=not by_e, skipped=left, local=engine_key == "ollama", why=why, said=said)
        read = {"by": "ai" if by_e else "rules", "stage": "final", "read": len(got["read"]) if by_e else of, "of": of, "windows": info["windows"], "windows_failed": info["windows_failed"], "left_out": left}
        if by_e and ai.track_model: read.update(model=ai.track_model, model_label=config.model_label(engine_key, ai.track_model))
        return {"tracks": rows, "tracks_note": note, "tracks_read": read}
    br = dict(base["tracks_read"]); note = base["tracks_note"]; old_ai = br["by"] == "ai"
    if not by_e: note += " The AI could not read the messages for Empathy" + (f" ({why})" if why else "") + ", so that row uses word rules only." + (f" {said}" if said else "")
    elif not old_ai: note += " The AI read Empathy. The other rows use word rules only."
    old_read = tracks_ai.put_together(ai.track_found, keys)["read"] if (old_ai and ai.track_found) else set()
    br.update(by="ai" if (old_ai or by_e) else "rules", windows=br["windows"] + info["windows"], windows_failed=br["windows_failed"] + info["windows_failed"], left_out=max(int(br["left_out"]), left))
    if by_e and not old_ai: br["read"] = len(got["read"])
    elif by_e: br["read"] = len(old_read | got["read"])
    if by_e and ai.track_model: br.update(model=ai.track_model, model_label=config.model_label(engine_key, ai.track_model))
    return {"tracks": rows, "tracks_note": note, "tracks_read": br}
