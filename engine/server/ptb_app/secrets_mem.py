"""The API keys given at runtime (Anthropic, OpenAI). Held in memory only: never written to disk, never logged, never returned."""
from __future__ import annotations
import threading

from . import config

_lock = threading.Lock()
_keys = {"anthropic": "", "openai": "", "youtube": "", "reddit_id": "", "reddit_secret": ""}
_ENV = {"youtube": "YOUTUBE_API_KEY", "reddit_id": "REDDIT_CLIENT_ID", "reddit_secret": "REDDIT_CLIENT_SECRET"}          # the Source page's scrapers (scrape.py): a key given at runtime, else the environment


def set_key(k: str, which: str = "anthropic") -> None:
    with _lock: _keys[which] = k.strip()


def clear_key(which: str = "anthropic") -> None:
    with _lock: _keys[which] = ""


def get_key(which: str = "anthropic") -> str:
    """The runtime key if one was given, else the one in the environment, else an empty string."""
    import os
    with _lock:
        if which in _ENV: return _keys.get(which) or os.getenv(_ENV[which], "").strip()
        return _keys.get(which) or (config.env_openai_key() if which == "openai" else config.env_key())


def has_key(which: str = "anthropic") -> bool:
    return bool(get_key(which))
