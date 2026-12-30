"""Runs the sealed Phantom engine (engine/phantom/) in its own process and lets Hermit's readers answer its model calls. See README.md."""
from .host import BridgeError, ReaderUnavailable, run_phantom, sync_call  # noqa: F401
