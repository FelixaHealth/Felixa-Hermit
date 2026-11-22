"""FEM, the Felixa Escalation Model, phases 1 and 2 (docs/ESCALATION_MODEL_SPEC.md). Built beside FELIXA Core; imports nothing from the app and nothing from felixa_core. Pure standard library, no model calls."""
from .analyze import VERSION as VERSION_PHASE1, analyze_phase1
from .analyze2 import VERSION, analyze
from .live import LiveReader
from .model import Candidate, Event, Exchange, Message

__all__ = ["analyze", "analyze_phase1", "LiveReader", "VERSION", "VERSION_PHASE1", "Message", "Candidate", "Event", "Exchange"]
