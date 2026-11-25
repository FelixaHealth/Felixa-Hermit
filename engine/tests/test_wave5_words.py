"""The words of wave 5 (2026-11-03): no new sentence a person can read says "accuracy", "verdict", "diagnosis" or "proves", and none is longer than 30 words. (The page sentences are held to 26 words by web/tests/language.mjs.)
Also two numbers that no test noticed when a reviewer changed them: the share in every 100 is rounded to one decimal, and the row's line says what is true for a reading."""
from __future__ import annotations
import re

import pytest

from ptb_app import config, empathy_models, empathy_read as R, file_messages as M, tracks, tracks_models, tracks_teach as TT, teach_routes

BANNED = re.compile(r"accura|verdict|diagnos|\bproves?\b|\bproof of\b|\bsafe\b", re.I)


def texts() -> list[tuple[str, str]]:
    out = [("empathy_models.NOTE", empathy_models.NOTE), ("empathy_models.NOT_MEASURED", empathy_models.NOT_MEASURED), ("empathy_models.MEASURED_ON", empathy_models.MEASURED_ON),
           ("tracks.LIMIT_READ", tracks.LIMIT_READ), ("tracks.LIMITS", tracks.LIMITS["empathy"]),
           ("teach_routes.EXPORT_CONSENT_TEXT", teach_routes.EXPORT_CONSENT_TEXT), ("TT.LEGAL", TT.LEGAL), ("TT.OTHERS", TT.OTHERS), ("TT.MASK_NOTE", TT.MASK_NOTE), ("TT.STATEMENT", TT.STATEMENT),
           ("TT.SPLIT_RULE", TT.SPLIT_RULE), ("TT.CONTAINS", TT.CONTAINS), ("TT.few_text", TT.few_text(10))]
    for engine in ("claude_cli", "anthropic", "openai", "ollama"):
        for o in tracks_models.options(engine, [{"id": "qwen2.5:32b", "size_gb": 19.9}, {"id": "qwen2.5:7b", "size_gb": 4.7}] if engine == "ollama" else None): out.append((f"tracks_models {engine} {o['id']}", o["why"]))
    for name in dir(M):
        v = getattr(M, name)
        if name.isupper() and isinstance(v, str) and len(v) > 20 and name in ("IS_DATABASE", "DB_CUT_OFF", "DB_WAL_NOTE", "DB_TIME_NOTE", "ARCHIVE_UNSUPPORTED", "LOOKS_LOCKED", "IS_FOLDER", "IS_SUBTITLES", "ODF_BROKEN", "ODF_LOCKED", "NO_TEXT_OPEN_DOC", "OFFICE_LOCKED", "OLD_EXCEL", "OLD_POWERPOINT", "IS_OUTLOOK", "HAS_DTD"):
            out.append((f"file_messages.{name}", v))
    return out


@pytest.mark.parametrize("name, text", texts())
def test_a_new_sentence_is_plain_and_not_too_long(name, text):
    assert not BANNED.search(text), (name, BANNED.search(text).group(0))
    for sentence in re.split(r"(?<=[.!?])\s+", text.strip()): assert len(sentence.split()) <= 30, (name, sentence)


def test_the_share_in_every_hundred_is_rounded_to_one_decimal_and_the_row_says_what_is_true():
    prepared = [{"i": i, "text": f"message {i}", "t": 1_760_000_000.0 + 60 * i, "speaker": "Ann" if i % 2 else "Bob", "label": "P1" if i % 2 else "P2", "hand": False, "contact": False, "pasted": False, "block": False} for i in range(1, 4)]
    reading = R.build(prepared, {2: ["support"]}, {1, 2, 3})
    assert reading["indicators"]["support"]["count"] == 1 and reading["indicators"]["support"]["per100"] == 33.3          # 1 of 3 read: 33.3, not 33 or 33.333
    from ptb_app import empathy_result
    row = empathy_result._tags_row({"key": "empathy", "limit": tracks.LIMITS["empathy"]}, reading); assert row["limit"] == tracks.LIMIT_READ and "also shows how the AI saw distress being answered" in row["limit"]
    row = empathy_result._tags_row({"key": "empathy", "limit": tracks.LIMITS["empathy"]}, None); assert row["limit"] == tracks.LIMITS["empathy"]
