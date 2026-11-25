"""Do the engine's flags go together with the stages? For the timed chats of the AI set: the flags the PTB engine raises (rules engine, the widest list, as the Core gets it) against the AI consensus (loud and quiet stage) and against FEM's own stages. A development look on made-up chats, not accuracy.
Use:  python evals/fem_ai/flags_vs_fem.py chats_dev.json consensus_dev.json"""
from __future__ import annotations
import datetime
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "server")); sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_eval as A


def whatsapp(ex) -> str:
    return "\n".join(f"[{datetime.datetime.fromtimestamp(m['t'], datetime.timezone.utc).strftime('%d/%m/%Y, %H:%M:%S')}] {m['speaker']}: {m['text']}" for m in ex["messages"])


def flags_of(client, ex) -> list:
    up = client.post("/api/upload", data={"text": whatsapp(ex)}).json()["upload_id"]
    body = {"upload_id": up, "timeframe": {"mode": "all"}, "volume": {"mode": "all"}, "sensitivity": "balanced", "engine": {"key": "rules"}, "context": {"key": "workplace", "areas": []}, "tracks": ["escalation"]}
    jid = client.post("/api/analyse", json=body).json()["job_id"]
    for _ in range(600):
        j = client.get(f"/api/jobs/{jid}").json()
        if j["state"] != "running": break
        time.sleep(0.1)
    res = j["result"]; wide = (res.get("candidates") or {}).get("flags") or []
    return [{"level": int((f.get("risk") or {}).get("level") or 1), "ns": [int(e["n"]) for e in (f.get("evidence") or []) if isinstance(e, dict) and e.get("n") is not None], "id": (f.get("behaviour") or {}).get("id")} for f in wide]


def rank(v):
    order = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v); i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]: j += 1
        for k in range(i, j + 1): r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(a, b):
    if len(a) < 3: return None
    ra, rb = rank(a), rank(b); ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb)); den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return None if den == 0 else round(num / den, 3)


def main(chats, cons) -> dict:
    from fastapi.testclient import TestClient
    from ptb_app.main import create_app
    client = TestClient(create_app()); lab = cons["labels"]; rows = []
    for ex in chats["exchanges"]:
        if ex["messages"][0].get("t") is None: continue
        fl = flags_of(client, ex); f = A.E.fem_read(ex["messages"]); L = lab[ex["id"]]
        signs = {int(n) for n, m in L["messages"].items() if m.get("signs") and set(m["signs"]) - {"stop", "+"}}; flagged = {n for x in fl for n in x["ns"]}
        rows.append({"id": ex["id"], "kind": ex.get("kind"), "flags": len(fl), "flags_level2plus": sum(1 for x in fl if x["level"] >= 2), "max_level": max([x["level"] for x in fl] or [0]), "ai_loud": L["loud"], "ai_quiet": L["quiet"], "fem_loud": f.get("loud") if f["read"] else None, "fem_quiet": f.get("quiet") if f["read"] else None,
                     "flagged": sorted(flagged), "ai_sign_msgs": sorted(signs)})
    def corr(x, y): p = [(a, b) for a, b in zip(x, y) if a is not None and b is not None]; return spearman([a for a, _ in p], [b for _, b in p]), len(p)
    out = {"basis": "development look on made-up chats; not accuracy", "chats": len(rows)}
    for k in ("flags", "flags_level2plus", "max_level"):
        out[k] = {"vs_ai_loud": corr([r[k] for r in rows], [r["ai_loud"] for r in rows]), "vs_ai_quiet": corr([r[k] for r in rows], [r["ai_quiet"] for r in rows]), "vs_fem_loud": corr([r[k] for r in rows], [r["fem_loud"] for r in rows]), "vs_fem_quiet": corr([r[k] for r in rows], [r["fem_quiet"] for r in rows])}
    by: dict = {}
    for r in rows: by.setdefault(r["kind"], []).append(r["flags"])
    out["mean_flags_by_kind"] = {k: round(sum(v) / len(v), 2) for k, v in sorted(by.items())}
    fl_msgs = sum(len(r["flagged"]) for r in rows); sg = sum(len(r["ai_sign_msgs"]) for r in rows); both = sum(len(set(r["flagged"]) & set(r["ai_sign_msgs"])) for r in rows)
    out["messages"] = {"flagged": fl_msgs, "ai_sign_messages": sg, "both": both, "share_of_flagged_with_ai_sign": round(both / fl_msgs, 3) if fl_msgs else None, "share_of_ai_sign_messages_flagged": round(both / sg, 3) if sg else None}
    out["quiet_harm_chats"] = [{k: r[k] for k in ("id", "flags", "ai_quiet", "fem_quiet")} for r in rows if r["kind"] == "quiet_harm"]
    return out


if __name__ == "__main__":
    print(json.dumps(main(json.loads(Path(sys.argv[1]).read_text()), json.loads(Path(sys.argv[2]).read_text())), indent=1))
