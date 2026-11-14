"""FEM, the Felixa Escalation Model, phase 1 (docs/ESCALATION_MODEL_SPEC.md). Built beside FELIXA Core; imports nothing from the app and nothing from felixa_core. Pure standard library, no model calls."""
from .analyze import VERSION, analyze_phase1
from .model import Candidate, Event, Exchange, Message

__all__ = ["analyze_phase1", "VERSION", "Message", "Candidate", "Event", "Exchange"]
