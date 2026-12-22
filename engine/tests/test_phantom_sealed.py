"""The sealed Phantom copy (engine/phantom/) is exactly what was copied: no file changed, added or removed. See engine/PHANTOM_SOURCE.md."""
import hashlib
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent
SEALED = ENGINE / "phantom"
MANIFEST = ENGINE / "phantom.sha256"


def _manifest() -> dict[str, str]:
    out = {}
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        digest, _, rel = line.partition("  ")
        out[rel] = digest
    return out


def _present() -> dict[str, str]:
    return {p.relative_to(SEALED).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in SEALED.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"}


def test_no_file_added_or_removed():
    want, have = _manifest(), _present()
    assert sorted(set(want) - set(have)) == [] and sorted(set(have) - set(want)) == []


def test_no_file_changed():
    want, have = _manifest(), _present()
    assert [rel for rel in want if rel in have and have[rel] != want[rel]] == []


def test_manifest_covers_the_whole_copy():
    assert len(_manifest()) == 388
