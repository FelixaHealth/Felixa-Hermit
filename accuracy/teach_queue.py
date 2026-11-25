#!/usr/bin/env python3
"""Builds the Teach queue from two readings of the same chats and loads it into the owner dashboard.

  python3 teach_queue.py --chats data/sample_unlabelled.json \\
      --a pred_ollama.json --reader-a ollama --b pred_claude.json --reader-b claude \\
      --source sample --url http://127.0.0.1:8810 --key $HERMIT_INGEST_KEY

The readings are files that run_engine.py writes (python3 run_engine.py CHATS OUT --engine ollama|claude_cli|rules).
The queue holds every chat where the two readers differ (or one breaks the T, I, E order) plus a fixed 10% of the chats where they agree.
Without --url the items are written to --out as JSON. Real chats need --consent and are masked as P1, P2 by the dashboard.
Claude reads text through the Claude login, so use it on made-up chats or with the owner's consent tick."""
import argparse, json, os, sys, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "owner-dashboard"))
import teach_reading as R


def build(chats: dict, pa: dict, pb: dict, reader_a: str, reader_b: str, source: str, prefix: str, consent: bool, agree_share: float) -> list[dict]:
    items = []
    for k, ex in chats.items():
        if k not in pa or k not in pb:
            continue
        n = len(ex["messages"])
        a = R.marks_from_stages(pa[k]["fem"][:n], pa[k].get("tox", []), pa[k].get("hr", []))
        b = R.marks_from_stages(pb[k]["fem"][:n], pb[k].get("tox", []), pb[k].get("hr", []))
        items.append({"id": f"{prefix}{k}", "source": source, "consent": consent, "reader_a": reader_a, "reader_b": reader_b, "a": a, "b": b,
                      "stages": [min(4, max(0, int(s))) for s in (pb[k]["fem"] or pa[k]["fem"])[:n]],
                      "messages": [{"who": m["who"], "text": m["text"], "t": ""} for m in ex["messages"]]})
    return R.pick_queue(items, agree_share)


def post(url: str, key: str, items: list[dict]) -> dict:
    out = {"added": 0, "skipped": 0, "errors": []}
    for i in range(0, len(items), 50):
        req = urllib.request.Request(url.rstrip("/") + "/api/teach/items", json.dumps({"items": items[i:i + 50]}).encode(),
                                     {"Content-Type": "application/json", "X-Hermit-Key": key})
        d = json.loads(urllib.request.urlopen(req, timeout=60).read())
        out["added"] += d["added"]; out["skipped"] += d["skipped"]; out["errors"] += d["errors"]
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--chats", required=True); ap.add_argument("--a", required=True); ap.add_argument("--b", required=True)
    ap.add_argument("--reader-a", default="ollama"); ap.add_argument("--reader-b", default="claude")
    ap.add_argument("--source", default="sample", choices=["sample", "real"]); ap.add_argument("--prefix", default="")
    ap.add_argument("--consent", action="store_true"); ap.add_argument("--agree-share", type=float, default=0.10)
    ap.add_argument("--url"); ap.add_argument("--key", default=os.environ.get("HERMIT_INGEST_KEY", "")); ap.add_argument("--out", default="teach_items.json")
    o = ap.parse_args()
    items = build(json.load(open(o.chats)), json.load(open(o.a)), json.load(open(o.b)), o.reader_a, o.reader_b, o.source, o.prefix, o.consent, o.agree_share)
    dis = sum(1 for i in items if R.diffs(i["a"], i["b"]) or not R.in_order(i["a"]) or not R.in_order(i["b"]))
    print(f"{len(items)} items: {dis} where the readers differ, {len(items) - dis} agreed (the sample)")
    if o.url:
        print(post(o.url, o.key, items))
    else:
        json.dump(items, open(o.out, "w"), indent=1); print("wrote", o.out)
