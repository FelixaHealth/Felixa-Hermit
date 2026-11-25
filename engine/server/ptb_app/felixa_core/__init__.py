"""FELIXA Core: the escalation capability that PTB, Community Health and FELIXA Analytics are meant to share (docs/ESCALATION_CORE.md).

This package imports nothing from the rest of the app (only the standard library), so it can move out and be pinned by every application as one release. It never calls a model and never touches the network or a file:
the application passes in the messages and the candidate findings (from word rules, from the engine's flags or from an AI) and gets verified events, episodes and findings back. The same input, version and configuration give the same output.
It describes observable messages. It does not diagnose, predict or label anyone, and nothing it says is proven."""
CORE_VERSION = "0.1.0"
POLICY_VERSION = "esc-policy-0.2 (provisional: windows, counts and thresholds still need calibration against annotated data; 0.2: reciprocal hostility needs one side of strength 2 or more, and the stance of a harm is read from the candidates that name harm)"

from .analyze import analyze  # noqa: E402,F401
from .definitions import ESC, STAGES, BOUNDARY, safe_codes  # noqa: E402,F401
