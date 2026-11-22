"""The 131 pre-toxic behaviours in 14 families, with their severity classes: reference data, definition only.

This is a library, not an engine: it holds what each behaviour IS (name, what the wording shows, an example, what looks similar but is fine, its tier, the fewest messages it needs) and a provisional
severity class 1 to 5. It decides nothing and reads no conversation. The data lives in backend/data/ptb_behaviours.json and ptb_severity.json, generated from docs/ptb/behaviour-catalogue-v0.1.csv by
scripts/ptb_build_catalogue.py, and pinned by backend/data/ptb_manifest.json: load() recomputes the hashes and refuses a file that no longer matches the pin, so an edit is always a regeneration.

Severity classes are provisional (design 6.5, open question Q6): the owner confirms them. min_messages is None for the 28 timeline behaviours, where the CSV holds the letter "C" instead of a number;
those need days of timestamps (needs_timeline). Nothing here is validated."""
from __future__ import annotations
import hashlib, json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from . import ptb_config
from .ptb_types import PtbError

DATA_DIR = Path(__file__).parent / "data"
BEHAVIOURS_FILE = "ptb_behaviours.json"; SEVERITY_FILE = "ptb_severity.json"; MANIFEST_FILE = "ptb_manifest.json"
TIERS = ("A", "B", "C")


@dataclass(frozen=True, slots=True)
class Behaviour:
    id: str; family: str; family_name: str; name: str; shows: str; example: str; looks_fine: str
    tier: str; min_messages: int | None; needs_timeline: bool     # min_messages is None exactly when the CSV says "C" (28 rows)
    mvp_1: bool; library_link: str; state_today: str
    severity_class: int; severity_provisional: bool                 # always True in v1


@dataclass(frozen=True, slots=True, eq=False)
class Catalogue:
    version: str; sha256: str
    behaviours: Mapping[str, Behaviour]          # "A01".."N06", 131 entries, in id order
    families: Mapping[str, str]                  # "A" -> "Dismissal and invalidation" (14 entries)

    def get(self, bid: str) -> Behaviour:
        """The behaviour with this id. KeyError if there is none."""
        return self.behaviours[bid]

    def by_family(self, fam: str) -> tuple[Behaviour, ...]:
        """The behaviours of one family letter, in id order. An unknown letter gives an empty tuple."""
        return tuple(b for b in self.behaviours.values() if b.family == fam)


def combine(version: str, behaviours_sha256: str, severity_sha256: str) -> str:
    """The one pin over the catalogue: the version and the hashes of the two data files. The build script and load() both call this, so the writer and the checker cannot drift apart."""
    return hashlib.sha256(f"{version}\n{behaviours_sha256}\n{severity_sha256}\n".encode("utf-8")).hexdigest()


def _bad(): raise PtbError("catalogue_invalid")


def _read(directory: Path, name: str) -> bytes:
    try: return (directory / name).read_bytes()
    except OSError: raise PtbError("catalogue_invalid") from None


def _json(raw: bytes):
    try: return json.loads(raw.decode("utf-8"))
    except ValueError: raise PtbError("catalogue_invalid") from None      # JSONDecodeError and UnicodeDecodeError are both ValueErrors


def _is_str(x) -> bool: return isinstance(x, str) and x != ""
def _is_int(x) -> bool: return isinstance(x, int) and not isinstance(x, bool)


def load_from(directory: Path) -> Catalogue:
    """Reads the three files in `directory`, checks every hash against the manifest, then builds the catalogue. Not cached; load() is.
    PtbError codes: catalogue_hash (a file or the pin differs from the manifest), catalogue_version (the manifest is for another CATALOGUE_VERSION), catalogue_invalid (a file is missing or malformed)."""
    manifest = _json(_read(directory, MANIFEST_FILE))
    b_raw, s_raw = _read(directory, BEHAVIOURS_FILE), _read(directory, SEVERITY_FILE)
    if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), dict) or not _is_str(manifest.get("version")) or not _is_str(manifest.get("sha256")): _bad()
    b_sha, s_sha = hashlib.sha256(b_raw).hexdigest(), hashlib.sha256(s_raw).hexdigest()
    pin = combine(manifest["version"], b_sha, s_sha)
    if manifest["files"].get(BEHAVIOURS_FILE) != b_sha or manifest["files"].get(SEVERITY_FILE) != s_sha or manifest["sha256"] != pin: raise PtbError("catalogue_hash")
    if manifest["version"] != ptb_config.CATALOGUE_VERSION: raise PtbError("catalogue_version")
    try: return _build(manifest["version"], pin, _json(b_raw), _json(s_raw))
    except (AttributeError, KeyError, TypeError, ValueError): raise PtbError("catalogue_invalid") from None      # a file of the wrong shape is invalid, never a crash


def _build(version: str, pin: str, beh: dict, sev: dict) -> Catalogue:
    if beh.get("version") != version or sev.get("version") != version: _bad()
    families = {f["id"]: f["name"] for f in beh["families"]}
    if len(families) != len(beh["families"]) or not all(_is_str(k) and len(k) == 1 and _is_str(v) for k, v in families.items()): _bad()
    classes = {}
    for r in sev["rows"]:
        if not _is_str(r["id"]) or r["id"] in classes or not _is_int(r["severity_class"]) or not 1 <= r["severity_class"] <= 5 or not isinstance(r["severity_provisional"], bool): _bad()
        classes[r["id"]] = (r["severity_class"], r["severity_provisional"])
    out: dict[str, Behaviour] = {}
    for r in beh["behaviours"]:
        bid = r["id"]
        mm = r["min_messages"]
        ok = (_is_str(bid) and bid not in out and bid in classes and bid[0] == r["family"] and r["family"] in families and r["family_name"] == families[r["family"]] and r["tier"] in TIERS
              and (mm is None or (_is_int(mm) and mm >= 1)) and r["needs_timeline"] is (mm is None) and isinstance(r["mvp_1"], bool)
              and all(_is_str(r[k]) for k in ("name", "shows", "example", "looks_fine", "library_link", "state_today")))
        if not ok: _bad()
        out[bid] = Behaviour(id=bid, family=r["family"], family_name=r["family_name"], name=r["name"], shows=r["shows"], example=r["example"], looks_fine=r["looks_fine"], tier=r["tier"],
                             min_messages=mm, needs_timeline=r["needs_timeline"], mvp_1=r["mvp_1"], library_link=r["library_link"], state_today=r["state_today"],
                             severity_class=classes[bid][0], severity_provisional=classes[bid][1])
    if set(out) != set(classes): _bad()      # every behaviour has a severity row and every severity row a behaviour
    return Catalogue(version=version, sha256=pin, behaviours=MappingProxyType(out), families=MappingProxyType(families))


@lru_cache(maxsize=1)
def load() -> Catalogue:
    """The catalogue, read once per process. Raises PtbError("catalogue_hash") if a data file differs from the hash pinned in ptb_manifest.json."""
    return load_from(DATA_DIR)


def severity_class(bid: str) -> int:
    """Provisional severity class 1..5 of a behaviour (design 6.5). KeyError if the id is unknown."""
    return load().get(bid).severity_class
