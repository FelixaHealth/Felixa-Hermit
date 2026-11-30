#!/usr/bin/env bash
# Downloads the public corpora for the weak (stage 0) data. Run on the Mac, with network.
#   bash fetch_corpora.sh [target_dir]        (default: corpora/)
#
# LICENCE REMINDER - read before you publish anything built on these:
#   Civil Comments        CC0 (public domain dedication).
#   CAD                   CC BY 4.0 as stated on Zenodo (waived by owner; credit the authors anyway).
#   ProsocialDialog       CC BY 4.0 per its dataset card (waived by owner).
#   Conversations Gone Awry (CGA-WIKI, CGA-CMV)   licence UNVERIFIED. The owner must check it before publishing.
#   CONDA                 licence UNVERIFIED. The owner must check it before publishing.
# Weak data pretrains the model. It never enters held-out, validation or the human ceiling.
set -euo pipefail
DEST="${1:-corpora}"
mkdir -p "$DEST"

echo "== Conversations Gone Awry (ConvoKit) =="
# The ConvoKit host's TLS certificate expired on 2026-11-27. There is NO option here to skip certificate checks (and there never will be): when the download fails, this step is skipped.
if ! python3 - "$DEST" <<'PY'
import sys
from convokit import download          # pip install convokit
for name in ("conversations-gone-awry-corpus", "conversations-gone-awry-cmv-corpus"):
    print(name, "->", download(name, data_dir=sys.argv[1]))
PY
then
  echo "SKIPPED: the ConvoKit download failed (expired TLS certificate on the host, or convokit missing). Certificate checks stay ON. Retry later, or place the corpus folders in $DEST by hand."
fi

echo "== CAD (Contextual Abuse Dataset v1.1, Zenodo 4881008) =="
if [ ! -f "$DEST/cad/data/cad_v1_1.tsv" ]; then
  mkdir -p "$DEST/cad"
  curl -fL -o "$DEST/cad/data.zip" https://zenodo.org/records/4881008/files/data.zip
  unzip -o -q "$DEST/cad/data.zip" -d "$DEST/cad"
fi
echo "CAD file: $DEST/cad/data/cad_v1_1.tsv"

echo "== ProsocialDialog (Hugging Face allenai/prosocial-dialog) =="
python3 - "$DEST" <<'PY'
import sys
from huggingface_hub import hf_hub_download    # pip install huggingface_hub
for fn in ("train.json", "valid.json", "test.json"):
    print(hf_hub_download("allenai/prosocial-dialog", fn, repo_type="dataset", local_dir=sys.argv[1] + "/prosocial"))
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
echo "Done. Licences: CC0 (Civil Comments); CC BY 4.0 (CAD, ProsocialDialog; waived by owner); CGA and CONDA UNVERIFIED."
