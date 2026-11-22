"""Self-test of the metric code on SYNTHETIC random data. These are not Felixa results."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import numpy as np, metrics as M, analyze, json

def synth(n=80, seed=1, noise=0.15):
    rng = np.random.default_rng(seed); G, P = {}, {}
    for i in range(n):
        L = int(rng.integers(8, 14)); pk = int(rng.integers(0, 5)); f = [min(pk, j // 2) for j in range(L)]
        t = [0 if s < 2 else (2, 3, 4)[min(s - 2, 2)] for s in f]
        mk = lambda x, vals: [v if rng.random() > noise else rng.choice(vals) for v in x]
        G[f"e{i}"] = {"stratum": ["calm", "hostile"][pk >= 2], "split": "heldout", "fem": f, "tem": t, "dem": int(rng.integers(0, 5)),
                      "resolved": bool(rng.random() < .4), "toxic_first": 5 if pk >= 3 else None, "red": [], "black": [3] if pk == 4 else [], "hr": [],
                      "patterns": {"2": ["GAR"] if pk >= 3 else []}}
        P[f"e{i}"] = {"fem": mk(f, M.FEM_LV), "tem": mk(t, M.TEM_LV), "dem": G[f"e{i}"]["dem"], "black": G[f"e{i}"]["black"], "red": [], "hr": []}
    return G, P

def test_perfect():
    G, _ = synth(); P = {k: {x: v[x] for x in ("fem", "tem", "dem", "black", "red", "hr")} for k, v in G.items()}
    r = M.model_report(G, P)
    assert r["fem"]["exact"] == 1 and r["fem"]["qwk"] > 0.999 and r["fem"]["over"] == 0 and r["false_alarms"]["per_100"] == 0
    assert r["flag_black"]["recall"] == 1 or r["flag_black"]["n_gold"] == 0

def test_noise_lowers():
    G, P = synth(noise=0.3); r = M.model_report(G, P)
    assert 0.3 < r["fem"]["exact"] < 0.95 and r["fem"]["mean_abs_dist"] > 0

def test_kappa_and_calib():
    assert abs(M.cohen_kappa([0, 1, 0, 1], [0, 1, 0, 1]) - 1) < 1e-9
    assert M.calibration([0, 1, 1, 0], [0.1, 0.9, 0.8, 0.2])["ece"] < 0.2

def test_report_runs():
    G, P = synth(); c = analyze.correlations(G, P); assert "fem_tem_xcorr" in c and c["fem_tem_xcorr"][0]["n"] > 5
    # small numbers must be flagged
    assert any(r["trust"] == "too small" for r in c["patterns_before_S3plus"]) or all(r["trust"] != "ok" or r["n"] >= 10 for r in c["patterns_before_S3plus"])

if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"): f(); print("ok", n)
