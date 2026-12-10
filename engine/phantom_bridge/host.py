"""Hermit's side of the bridge: starts the Phantom worker, answers its model calls with Hermit's readers, returns its result.

`run_phantom(units, call)`: `units` are Phantom-style messages ({"text", "timestamp", "source", "role", "external_id"}), `call(instructions, text, **kw) -> (text, model)`
is the reader (see sync_call to turn one of Hermit's async callers into it). The worker gets an empty environment of its own: no keys, no home folder, a fresh data folder
that is deleted when the run ends, however it ends.
"""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

PHANTOM_DIR = Path(__file__).resolve().parent.parent / "phantom"
WORKER = Path(__file__).resolve().parent / "worker.py"


class BridgeError(RuntimeError):
    """The worker could not run or stopped without an answer. The text is plain and holds nothing from the chat."""


class ReaderUnavailable(Exception):
    """Raise this from `call` when the reader cannot answer (not running, key refused, busy); its text is shown to the person."""


def sync_call(caller, default_model: str, loop_runner: Callable[[Any], Any] = asyncio.run) -> Callable[..., tuple[str, str]]:
    """Turns one of Hermit's async callers (system, user, model, schema) -> (text, meta) into the sync call Phantom expects. Call it from a worker thread."""
    def call(instructions: str, text: str, model: str | None = None, schema: Mapping | None = None, **_ignored) -> tuple[str, str]:
        answer, meta = loop_runner(caller(instructions, text, model or default_model, schema))
        return answer, (meta.get("model") if isinstance(meta, dict) and meta.get("model") else (model or default_model))
    return call


def run_phantom(units: Sequence[Mapping], call: Callable[..., tuple[str, str]] | None, *, sensitivity: str = "medium", rules: bool = False, volume: int | None = None, pages: bool = False,
                progress: Callable[[str], None] | None = None, cancelled: Callable[[], bool] | None = None, timeout: float = 6 * 3600,
                python: str | None = None, workdir_parent: str | os.PathLike | None = None, phantom_dir: str | os.PathLike | None = None) -> dict:
    """Runs one whole Phantom check over `units` and returns its result: {"status": "complete" | "failed" | "cancelled", "message", "metrics", "guidance", "vibe", "measures", "flags", "coverage"}.
    With `rules` true no model is asked (Phantom's own word rules read). Raises BridgeError when the worker cannot run."""
    if not rules and call is None:
        raise BridgeError("A reader is needed unless the word rules are used.")
    src = Path(phantom_dir) if phantom_dir else PHANTOM_DIR
    with tempfile.TemporaryDirectory(prefix="phantom-", dir=workdir_parent) as data:
        env = {"PATH": os.environ.get("PATH", ""), "FELIXA_DATA_DIR": data, "HOME": data, "TMPDIR": data, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1", "FELIXA_ALLOWED_HOSTS": "testserver", "FELIXA_NO_UPDATE": "1",
               "HERMIT_SITE": os.pathsep.join(d for d in sys.path if d and ("site-packages" in d or "dist-packages" in d)),          # the package folders this engine runs with: the worker is isolated and has its own home folder, so it cannot find them itself
               **({"SYSTEMROOT": os.environ["SYSTEMROOT"]} if "SYSTEMROOT" in os.environ else {})}      # nothing else: no API keys reach the worker
        log = open(Path(data) / "worker.log", "wb")
        p = subprocess.Popen([python or sys.executable, "-I", "-B", str(WORKER), str(src)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, env=env,
                             text=True, encoding="utf-8", bufsize=1, cwd=str(src))
        timer = threading.Timer(timeout, p.kill)
        timer.start()

        def send(obj: dict) -> None:
            p.stdin.write(json.dumps(obj, ensure_ascii=False) + "\n")
            p.stdin.flush()

        final: dict | None = None
        try:
            send({"t": "run", "units": [dict(u) for u in units], "options": {"sensitivity": sensitivity, "rules": bool(rules), "volume": volume, "pages": bool(pages)}})
            for line in p.stdout:
                msg = json.loads(line)
                kind = msg.get("t")
                if kind == "progress":
                    if progress:
                        progress(msg.get("message", ""))
                elif kind == "call":
                    if cancelled and cancelled():
                        send({"t": "cancel"})
                        continue
                    try:
                        text, model = call(msg["instructions"], msg["text"], **msg.get("kw", {}))
                        send({"t": "answer", "id": msg["id"], "text": text, "model": model})
                    except ReaderUnavailable as e:
                        send({"t": "error", "id": msg["id"], "unavailable": True, "message": str(e)})
                    except Exception as e:
                        send({"t": "error", "id": msg["id"], "message": f"The reader could not answer ({type(e).__name__})."})
                elif kind in ("result", "cancelled", "error"):
                    final = msg
                    break
        except (BrokenPipeError, ValueError):
            pass
        finally:
            timer.cancel()
            try:
                p.stdin.close()
            except Exception:
                pass
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
            log.close()
        if final is None:
            raise BridgeError(f"Phantom stopped without an answer (exit code {p.returncode}).")
        if final["t"] == "cancelled":
            return {"status": "cancelled", "message": "Cancelled."}
        if final["t"] == "error":
            raise BridgeError(f"{final.get('message', 'Phantom could not finish.')} ({final.get('type', 'error')})")
        final.pop("t")
        return final
