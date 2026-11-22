"""Deterministic stratified train/tune vs held-out split by exchange id hash. Run once, then freeze."""
import hashlib, json, sys
def assign(ex_id, frac_heldout=0.5):
    return "heldout" if int(hashlib.sha256(ex_id.encode()).hexdigest(), 16) % 1000 < frac_heldout * 1000 else "tune"
if __name__ == "__main__":
    d = json.load(open(sys.argv[1]))
    for k, v in d.items(): v["split"] = assign(k)
    json.dump(d, open(sys.argv[2], "w"), indent=1)
