"""Tests run with the agreement switched off, as if the policies were not there: they sign in without ticking anything.
test_terms.py switches it on itself, with its own folder or the one that ships with the app."""
import os, tempfile

os.environ.setdefault("HERMIT_LEGAL_DIR", tempfile.mkdtemp(prefix="no-legal-"))
