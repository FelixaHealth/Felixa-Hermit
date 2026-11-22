"""Pre-toxic behaviour (PTB) engine: versions, limits and the environment flags, in one place.

Every other ptb_* module reads its numbers from here, so a threshold is changed once. The flags are read on every call (never cached at import), so a test or an operator can change one
without restarting. Nothing here reads a database, a file or the network. The numbers are placeholders for the owner, like the ones in be_validation: they are not scientific standards."""
from __future__ import annotations
import os

ENGINE_VERSION = "ptb-engine-1.0.0"; CATALOGUE_VERSION = "ptb-catalogue-1.0.0"; CUE_VERSION = "ptb-cues-1"; SPEC_VERSION = "ptb-specs-1.0.0"
RISK_VERSION = "ptb-risk-1.0.0"; CONF_VERSION = "ptb-conf-1.0.0"; READER_VERSION = "ptb-reader-1.0.0"; PROMPT_VERSION = "ptb-prompt-1"
NOTICE_VERSION = "ptb-2026-1"      # the PTB consent options re-ask when this changes; the base CONSENT_VERSION is untouched (design 8.5)

READER_MODES = ("rules", "hybrid", "llm_all")

def _flag(name: str, default: str) -> str:
    return os.getenv(name, default).strip()

def ptb_on() -> bool:
    """FELIXA_PTB: anything but "0" turns PTB on (the default: flags for the owner). "0" means no reading at ingestion and no PTB route answers."""
    return _flag("FELIXA_PTB", "1") != "0"

def audit_on() -> bool:
    """FELIXA_PTB_AUDIT=1: human review by Auditors. Default OFF until the owner decides open question Q1 (the base privacy notice says nobody else can see anything)."""
    return _flag("FELIXA_PTB_AUDIT", "0") == "1"

def train_on() -> bool:
    """FELIXA_PTB_TRAIN=1: the training pipeline (admin-started). Default OFF."""
    return _flag("FELIXA_PTB_TRAIN", "0") == "1"

def shadow_on() -> bool:
    """FELIXA_PTB_SHADOW=1: analysis runs and is stored, but owners see counts only."""
    return _flag("FELIXA_PTB_SHADOW", "0") == "1"

def reader_mode() -> str:
    """FELIXA_PTB_READER: rules (word rules only), hybrid (rules plus the local model on the windows that need it) or llm_all (the model reads every window).
    Unset or unknown: rules when FELIXA_BI_ACTS is literal (tests and CI never call a model), otherwise hybrid."""
    m = _flag("FELIXA_PTB_READER", "").lower()
    if m in READER_MODES: return m
    return "rules" if _flag("FELIXA_BI_ACTS", "").lower() == "literal" else "hybrid"

def allow_cloud() -> bool:
    """FELIXA_PTB_ALLOW_CLOUD=1: the reader may use a cloud engine. Default off: the PTB reader is the local model only (design J13)."""
    return _flag("FELIXA_PTB_ALLOW_CLOUD", "0") == "1"

def allow_self_auditor() -> bool:
    """FELIXA_PTB_ALLOW_SELF_AUDITOR=1: an administrator may grant the Auditor role to their own account. Development only."""
    return _flag("FELIXA_PTB_ALLOW_SELF_AUDITOR", "0") == "1"

# Excerpts (the only readable text PTB keeps) and what an Auditor sees
AUDITABLE_PROFILES = ("company", "community")
EXCERPT_MAX_CHARS = 600; EXCERPT_MIN_P = 0.20; EXCERPT_CAP_HITS = 200; EXCERPT_CAP_CTX = 200
AUDITOR_CHARS = 300; MAX_CASE_MESSAGES = 12; LEASE_MINUTES = 30
CASES_PER_OWNER_PER_WEEK = 5; CASES_PER_RUN = 3
OPEN_CASES_PER_RUN = 30; OPEN_CASES_PER_OWNER = 100                 # the most cases one run, and one owner in all, may have waiting for review at once (the highest priority are kept)

# Retention housekeeping runs at most this often per process, from the routes that list things (and at start-up)
PURGE_EVERY_SECONDS = 3600

# Rate limits (per account)
READS_PER_HOUR = 120; READS_PER_DAY = 400; CONSENT_CHANGES_PER_HOUR = 10; ANALYSE_PER_HOUR = 20
# Owner writes that each add a permanent row to the append-only chain (per account and hour): showing wording, deleting excerpts or results, changing the sharing of a run
REVEALS_PER_HOUR = 120; DELETES_PER_HOUR = 60; SHARING_CHANGES_PER_HOUR = 60; UNDERTAKINGS_PER_HOUR = 10

# Engine caps
MAX_FLAGS = 500; MAX_REFS_PER_FLAG = 12; W_MAX_MESSAGES = 40; RUN_EVENT_CAP = 400

# Auditor queue
SECOND_REVIEW_SAMPLE_PCT = 15; FROZEN_BUCKET_PCT = 15
BLIND_UNTIL_SUBMIT = True; LANE_SCHEDULE = ("R", "U", "R", "S", "R", "U", "R", "S", "U", "R")

# Training
TRAIN_RETENTION_DAYS = 365; TAINT_GRACE_DAYS = 30; MIN_FINAL_FOR_TRAINING = 300; MIN_PER_BEHAVIOUR = 15; MIN_NEW_LABELS = 100
