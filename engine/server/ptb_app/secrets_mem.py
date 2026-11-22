"""The API keys given at runtime (Anthropic, OpenAI). Held in memory only: never written to disk, never logged, never returned."""
from __future__ import annotations
import threading

from . import config

_lock = threading.Lock()
_keys = {"anthropic": "", "openai": ""}


def set_key(k: str, which: str = "anthropic") -> None:
    with _lock: _keys[which] = k.strip()


def clear_key(which: str = "anthropic") -> None:
    with _lock: _keys[which] = ""


def get_key(which: str = "anthropic") -> str:
    """The runtime key if one was given, else the one in the environment, else an empty string."""
    with _lock:
        return _keys.get(which) or (config.env_openai_key() if which == "openai" else config.env_key())


def has_key(which: str = "anthropic") -> bool:
    return bool(get_key(which))
