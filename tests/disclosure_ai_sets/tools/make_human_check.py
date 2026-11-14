"""Makes the check of 100 items for two people (step 1a of the Empathy plan): short pieces of MADE-UP chats, one marked message in each, and three questions about it.
Usage: python3 tests/disclosure_ai_sets/tools/make_human_check.py <out folder> <gold set file>=<saved answers of a run> [<gold set file>=<saved answers> ...]
For example: ... human_check tests/disclosure_ai_sets/dev2.json=<dev2 answers>.json tests/disclosure_ai_sets/dev3.json=<dev3 answers>.json  (the saved answers are what `tests/disclosure_ai_eval.py --out` writes).
The items come from the DEV sets only, never the final sets, and are the places where the reading and the agent labelers differ and where they agree, so that the two people can say whose side they take:
25 messages the reading marked and the labelers did not, 25 messages the labelers marked and the reading missed, 25 messages both marked (half said plainly, half hinted), 25 messages neither marked (15 of them look-alikes written to look like a telling).
Writes in the folder: items.html (to read), answers_template.csv (to fill in; one copy for each person), key.json (what the labelers and the reading said; NOT for the two people) and score.py."""
import csv, html, json, os, random, shutil, sys

SEED = "disclosure-human-check-2"; BEFORE = 3; AFTER = 4; THR = 2


def pick(rows, k, rng):
    rows = list(rows); rng.shuffle(rows); return rows[:k]


def main(out, pairs):
    os.makedirs(out, exist_ok=True); rng = random.Random(SEED); allm = []
    for spec in pairs:
        gold_path, cache_path = spec.split("=", 1); d = json.load(open(gold_path, encoding="utf-8")); cache = json.load(open(cache_path, encoding="utf-8"))["chats"]
        for c in d["chats"]:
            ch = cache[c["id"]]; read = set(ch["read_d"]); conf = {int(k): v for k, v in ch["conf_d"].items()}
            for m in c["messages"]:
                if m["n"] in read: allm.append((c, d["set"], m, conf.get(m["n"], 0)))
    both = [x for x in allm if x[2]["gold_tells"] and x[3] >= THR]; false_alarm = [x for x in allm if not x[2]["gold_tells"] and x[3] >= THR]; missed = [x for x in allm if x[2]["gold_tells"] and x[3] < THR]
    neither = [x for x in allm if not x[2]["gold_tells"] and x[3] < THR and len(x[2]["text"]) >= 12]; look = [x for x in neither if x[2].get("author_d") == "lookalike"]; other = [x for x in neither if x[2].get("author_d") != "lookalike"]
    said = [x for x in both if x[2]["how"] == "said"]; hint = [x for x in both if x[2]["how"] == "hinted"]
    sel = [("reading_only", x) for x in pick(false_alarm, 25, rng)] + [("labelers_only", x) for x in pick(missed, 25, rng)] + [("both_said", x) for x in pick(said, 13, rng)] + [("both_hinted", x) for x in pick(hint, 12, rng)]
    sel += [("neither_lookalike", x) for x in pick(look, 15, rng)] + [("neither_other", x) for x in pick(other, 10, rng)]
    rng.shuffle(sel); key = []; rows = []; cards = []
    for i, (kind, (c, setname, m, conf)) in enumerate(sel, 1):
        iid = "I%03d" % i; ms = c["messages"]; k = m["n"] - 1
        before = ms[max(0, k - BEFORE):k]; after = ms[k + 1:k + 1 + AFTER]; line = lambda x: "%s: %s" % (x["who"], x["text"])
        key.append({"item": iid, "kind": kind, "chat": c["id"], "n": m["n"], "set": setname, "gold_tells": m["gold_tells"], "how": m["how"], "answered_gold": m["answered_gold"], "votes": m["votes"], "reading_score": conf})
        rows.append([iid, "\n".join(line(x) for x in before), ">>> " + line(m), "\n".join(line(x) for x in after), "", "", ""])
        cards.append("<section><h3>%s</h3><pre>%s</pre><pre class=target>&gt;&gt;&gt; %s</pre><pre>%s</pre></section>" % (iid, html.escape("\n".join(line(x) for x in before)), html.escape(line(m)), html.escape("\n".join(line(x) for x in after))))
    with open(os.path.join(out, "answers_template.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(["item", "before", "marked message", "next four messages", "tells (yes / no / unsure)", "how (said / hinted)", "caring reply in the next four (yes / no)"]); w.writerows(rows)
    open(os.path.join(out, "items.html"), "w", encoding="utf-8").write("<!doctype html><meta charset=utf-8><title>100 items</title><style>body{font:16px/1.4 system-ui;max-width:46rem;margin:2rem auto;padding:0 1rem}section{border:1px solid #bbb;border-radius:8px;padding:.5rem 1rem;margin:1rem 0;break-inside:avoid}pre{white-space:pre-wrap;margin:.4rem 0;font:inherit}.target{background:#fff3c4;padding:.3rem .5rem;border-radius:4px;font-weight:600}h3{margin:.2rem 0}</style><h1>100 items</h1><p>Everything here is invented. Read the instructions first. Answer in the spreadsheet, one row for each item.</p>" + "".join(cards))
    json.dump(key, open(os.path.join(out, "key.json"), "w", encoding="utf-8"), indent=1)
    here = os.path.dirname(os.path.abspath(__file__)); shutil.copy(os.path.join(here, "score_human_check.py"), os.path.join(out, "score.py"))
    print("items:", len(rows), {k: sum(1 for x in key if x["kind"] == k) for k in ("reading_only", "labelers_only", "both_said", "both_hinted", "neither_lookalike", "neither_other")})


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
