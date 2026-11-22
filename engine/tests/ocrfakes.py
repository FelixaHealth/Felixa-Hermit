"""Fakes for the picture reader, so that no test needs Vision. A FakeReader has the same methods as `ocr.ProgramReader` (`status`, `prepare`, `read`) and gives back boxes of text that are made up here or were recorded
from synthetic pictures (tests/ocr_fixtures). Nothing in this file is a real chat."""
from __future__ import annotations
import json, threading, time
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "ocr_fixtures"


def fixture(name: str) -> dict:
    """{"pages": [{page, width, height, lines: [...]}], "truth": [{side, who, text, time}]}: boxes recorded from a synthetic screenshot, and what a perfect reader would find."""
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def page(lines: list[tuple], width: int = 1170, height: int = 2532, number: int = 1) -> dict:
    """A page from lines given in pixels: (text, x0, y0, x1, y1) or (text, x0, y0, x1, y1, confidence)."""
    out = []
    for l in lines:
        text, x0, y0, x1, y1 = l[:5]; conf = l[5] if len(l) > 5 else 1.0
        out.append({"text": text, "confidence": conf, "x": x0 / width, "y": y0 / height, "w": (x1 - x0) / width, "h": (y1 - y0) / height})
    return {"page": number, "width": width, "height": height, "lines": out}


class FakeReader:
    """`script` is a list with one entry per file read: a list of pages, or an Exception to raise. When the script runs out, the last entry is used again. `calls` counts files read; `prepared` counts builds."""

    def __init__(self, script=None, *, available: bool = True, ready: bool = True, reason: str | None = None, delay: float = 0.0, languages=None):
        self.script = list(script or []); self.available = available; self.ready = ready; self.reason = reason; self.delay = delay; self.calls = 0; self.prepared = 0; self.seen: list[int] = []
        self.languages = languages or ["English", "Polish"]; self.gate: threading.Event | None = None

    def status(self) -> dict:
        return {"available": self.available, "reason": None if self.available else (self.reason or "Reading pictures works only on a Mac."), "ready": self.available and self.ready, "languages": list(self.languages)}

    def prepare(self, note=None) -> bool:
        self.prepared += 1
        if note: note("Getting the text reader ready, first time only.")
        self.ready = True; return True

    def read(self, raw: bytes, max_pages: int | None = None, on_start=None, on_page=None, cancel=None) -> list[dict]:
        self.seen.append(len(raw)); item = self.script[min(self.calls, len(self.script) - 1)] if self.script else []; self.calls += 1
        if isinstance(item, Exception): raise item
        if max_pages is not None and len(item) > max_pages:                                              # PTB asks for no most of pages; a test may
            from ptb_app import ocr
            raise ocr.TooManyPages()
        if on_start: on_start(len(item))
        if self.gate is not None: self.gate.wait(10)
        for i, p in enumerate(item, 1):
            if cancel is not None and cancel.is_set():
                from ptb_app import ocr
                raise ocr.Cancelled()
            if self.delay: time.sleep(self.delay)
            if on_page: on_page(i, len(item))
        return [dict(p, page=i) for i, p in enumerate(item, 1)]
