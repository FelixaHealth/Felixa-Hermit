# Phantom: sealed copy

`engine/phantom/` is a byte-for-byte copy of the Felixa Phantom app. Do not edit anything inside it. To change Phantom, change it in its own repository and copy it again.

- Source repository: `FelixaHealth/Felixa-Phantom`, branch `main`
- Source commit: `f866a0f0611a10a2c3c3ad0beb1814425680632b` ("Database: the folders you make are cards beside the community folders, one slim line each (#118)")
- How it was copied: `git archive` of that commit, unpacked into `engine/phantom/` (378 files, file modes kept). `diff -r` against the source clone showed no difference.
- Fingerprint of every file: `engine/phantom.sha256` (SHA-256, one line per file, paths relative to `engine/phantom/`).
- Check: `engine/tests/test_phantom_sealed.py` fails when a file inside `engine/phantom/` is changed, added or removed.

## What this copy does today

Nothing. The engine image copies only `engine/server` and `hermit-app`, so `engine/phantom/` does not ship, and no Hermit code imports it. Hermit behaves exactly as before.

## How to take a newer Phantom

1. Pick the new Phantom commit.
2. Replace the folder with `git archive` of that commit.
3. Rebuild `engine/phantom.sha256` and update the commit above.
4. Run `engine/tests/test_phantom_sealed.py`.
