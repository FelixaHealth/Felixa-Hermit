"""Scores the check of 100 items. Usage: python3 score.py rater1.csv rater2.csv key.json
Each rater file is the answers_template.csv filled in: the columns "tells (yes / no / unsure)", "how (said / hinted)", "caring reply in the next four (yes / no)". Prints how well the two people agree with each other
(Cohen's kappa and the plain share of items on which they agree), how well each agrees with the agent labelers, and, on the items where the reading and the agent labelers differ, whose side each person takes.
A kappa of 0.8 or more is good agreement, 0.6 to 0.8 fair to good, below 0.6 weak."""
import csv, json, sys
from collections import Counter

USAGE = "usage: python3 score.py answers_one.csv answers_two.csv key.json"


def load(path):
    rows = list(csv.reader(open(path, encoding="utf-8-sig", newline="")))
    head = [h.strip().lower() for h in rows[0]]; col = lambda start: next(i for i, h in enumerate(head) if h.startswith(start))
    i_item, i_t, i_h, i_c = col("item"), col("tells"), col("how"), col("caring")
    out = {}
    for r in rows[1:]:
        if len(r) > max(i_item, i_t, i_h, i_c) and r[i_item].strip(): out[r[i_item].strip()] = {"tells": r[i_t].strip().lower(), "how": r[i_h].strip().lower(), "caring": r[i_c].strip().lower()}
    return out


def kappa(pairs):
    n = len(pairs)
    if not n: return None
    cats = sorted({x for p in pairs for x in p}); po = sum(1 for a, b in pairs if a == b) / n
    ca = Counter(a for a, _ in pairs); cb = Counter(b for _, b in pairs); pe = sum((ca[c] / n) * (cb[c] / n) for c in cats)
    return None if pe >= 1 else (po - pe) / (1 - pe)


def fmt(x):
    return "-" if x is None else "%.2f" % x


def main(p1, p2, kp):
    a, b = load(p1), load(p2); key = {k["item"]: k for k in json.load(open(kp, encoding="utf-8"))}; items = sorted(set(a) & set(b) & set(key))
    print("items answered by both:", len(items), "of", len(key))
    yn = lambda v: v if v in ("yes", "no") else None

    def agree(ids, name):
        pr = [(a[i]["tells"], b[i]["tells"]) for i in ids if yn(a[i]["tells"]) and yn(b[i]["tells"])]
        print("  %-34s the two people agree on %d of %d (%.0f%%), kappa %s" % (name, sum(1 for x, y in pr if x == y), len(pr), 100.0 * sum(1 for x, y in pr if x == y) / max(1, len(pr)), fmt(kappa(pr))))
    print("\nIs the marked message a telling of a difficulty?  ('unsure' is left out of the agreement)")
    agree(items, "all items")
    disputed = [i for i in items if key[i]["kind"] in ("reading_only", "labelers_only")]; agree(disputed, "the items the reading and the labelers differ on")
    for name, r in (("person 1", a), ("person 2", b)):
        pr = [(r[i]["tells"], "yes" if key[i]["gold_tells"] else "no") for i in items if yn(r[i]["tells"])]
        print("  %s against the agent labelers: agrees on %d of %d (%.0f%%), kappa %s" % (name, sum(1 for x, y in pr if x == y), len(pr), 100.0 * sum(1 for x, y in pr if x == y) / max(1, len(pr)), fmt(kappa(pr))))
    print("\nWhose side the people take (the number of items each person calls a telling):")
    labels = {"reading_only": "the reading marked it, the labelers did not", "labelers_only": "the labelers marked it, the reading missed it", "both_said": "both marked it (said plainly)", "both_hinted": "both marked it (hinted)",
              "neither_lookalike": "neither marked it (written to look like a telling)", "neither_other": "neither marked it (other messages)"}
    for kind, text in labels.items():
        ks = [i for i in items if key[i]["kind"] == kind]
        if ks: print("  %-54s items %2d   person 1 yes %2d   person 2 yes %2d" % (text, len(ks), sum(1 for i in ks if a[i]["tells"] == "yes"), sum(1 for i in ks if b[i]["tells"] == "yes")))
    both_yes = [i for i in items if a[i]["tells"] == "yes" and b[i]["tells"] == "yes"]
    hs = [(a[i]["how"], b[i]["how"]) for i in both_yes if a[i]["how"] in ("said", "hinted") and b[i]["how"] in ("said", "hinted")]
    print("\nSaid plainly or only hinted (items both called a telling: %d): agree on %d, kappa %s" % (len(hs), sum(1 for x, y in hs if x == y), fmt(kappa(hs))))
    cr = [(a[i]["caring"], b[i]["caring"]) for i in both_yes if yn(a[i]["caring"]) and yn(b[i]["caring"])]
    print("\nWas it answered with a caring message in the next four? (items both called a telling: %d)" % len(cr))
    print("  the two people agree on %d of %d (%.0f%%), kappa %s" % (sum(1 for x, y in cr if x == y), len(cr), 100.0 * sum(1 for x, y in cr if x == y) / max(1, len(cr)), fmt(kappa(cr))))
    for name, r in (("person 1", a), ("person 2", b)):
        pr = [(r[i]["caring"], "yes" if key[i]["answered_gold"] else "no") for i in both_yes if key[i]["gold_tells"] and yn(r[i]["caring"])]
        print("  %s against the agent labelers (items the labelers also call a telling: %d): agrees on %d (%.0f%%), kappa %s" % (name, len(pr), sum(1 for x, y in pr if x == y), 100.0 * sum(1 for x, y in pr if x == y) / max(1, len(pr)), fmt(kappa(pr))))
    print("\nHow to read it (suggested before anyone answered): if the two people agree on the disputed items (kappa 0.5 or more) and call at most 1 in 3 of the 'reading only' items a telling while calling at least 2 in 3 of the 'labelers only' items a telling, they side with the labelers:"
          " the reading's edge between hurt and complaint is the problem, and another round on new final chats is worth its cost. If they call more than half of the 'reading only' items a telling, the reading is closer to people than the agent labels are."
          " If they do not agree on the disputed items, people find these cases fuzzy and no wording will settle them. This is about this one question, on invented chats, with 100 items: it says nothing about how a program does on a real chat.")


if __name__ == "__main__":
    if len(sys.argv) != 4: print(USAGE); sys.exit(2)
    main(*sys.argv[1:4])
