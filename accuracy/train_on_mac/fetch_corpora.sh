#!/usr/bin/env bash
# Downloads the public corpora for the weak (stage 0) data. Run on the Mac, with network.
#   bash fetch_corpora.sh [target_dir]        (default: corpora/)
#
# LICENCE REMINDER - read before you publish anything built on these:
#   Civil Comments        CC0 (public domain dedication).
#   CAD                   CC BY 4.0 (no adapter here; if you add one, credit the authors).
#   Conversations Gone Awry (CGA-WIKI, CGA-CMV)   licence UNVERIFIED. The owner must check it before publishing.
#   CONDA                 licence UNVERIFIED. The owner must check it before publishing.
# Weak data pretrains the model. It never enters held-out, validation or the human ceiling.
set -euo pipefail
DEST="${1:-corpora}"
mkdir -p "$DEST"

echo "== Conversations Gone Awry (ConvoKit) =="
python3 - "$DEST" <<'PY'
import sys
from convokit import download          # pip install convokit
for name in ("conversations-gone-awry-corpus", "conversations-gone-awry-cmv-corpus"):
    print(name, "->", download(name, data_dir=sys.argv[1]))
PY

echo "== CONDA (Dota 2 chat) =="
if [ ! -d "$DEST/CONDA" ]; then
  git clone --depth 1 https://github.com/usydnlp/CONDA "$DEST/CONDA"
fi

echo "== Civil Comments (Hugging Face google/civil_comments) =="
python3 - "$DEST" <<'PY'
import sys
from datasets import load_dataset      # pip install datasets
ds = load_dataset("google/civil_comments", split="train")
ds.to_csv(sys.argv[1] + "/civil_comments.csv")
print("wrote", sys.argv[1] + "/civil_comments.csv")
PY
echo "The Hugging Face file has no parent_text column. Join it with a parent-comment source before using it with external_corpora.py (the adapter skips rows without a parent)."
echo "Done. Licences: CC0 (Civil Comments); CGA and CONDA UNVERIFIED."
