# Phantom: sealed copy

`engine/phantom/` is a byte-for-byte copy of the Felixa Phantom app. Do not edit anything inside it. To change Phantom, change it in its own repository and copy it again.

- Source repository: `FelixaHealth/Felixa-Phantom`, branch `main`
- Source commit: `875543893ad8e2b8551242a5149419bddd1c26e0` ("Readers: every reader is an AI. Word rules is no longer offered or accepted as a reader (#240)")
- How it was copied: `git archive` of that commit, unpacked into `engine/phantom/` (437 files, file modes kept). `diff -r` against the source archive showed no difference.
- Fingerprint of every file: `engine/phantom.sha256` (SHA-256, one line per file, paths relative to `engine/phantom/`).
- Check: `engine/tests/test_phantom_sealed.py` fails when a file inside `engine/phantom/` is changed, added or removed.

## What this copy does today

It ships: the image copies `engine/phantom/`, and the Record button of the full Hermit app gets its speech program from `engine/phantom/static/whisper`, through `engine/server/ptb_app/voice_assets.py`. A newer copy can therefore change Hermit. That file serves only the names it lists, so a new file in that folder must be added there (a test in `engine/tests/test_upload_messages.py` checks it).

## How to take a newer Phantom

1. Pick the new Phantom commit.
2. Replace the folder with `git archive` of that commit.
3. Rebuild `engine/phantom.sha256` and update the commit above.
4. Run `engine/tests/test_phantom_sealed.py`.
