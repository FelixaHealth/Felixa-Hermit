#!/usr/bin/env python3
"""Examples written from the FEM definitions, with the answer the model expects, and how the word rules read them today. Made-up chats only; none comes from a demo.
  python3 accuracy/model_examples.py            score per group, and every example read differently from the model
  python3 accuracy/model_examples.py --list     the examples and expected answers as a list to approve
The expected answers are proposals until the owner approves them. The marked message of an example is the one that starts with ">". A message answer is "attack", "calming" or "neither"; a chat answer is "two-way" (stage 3 or higher) or "one-way"."""
import os, sys

# (group, what the example shows, expected answer, [(writer, text)])
def m(group, shows, want, *lines):
    return (group, shows, want, [tuple(x.split(": ", 1)) for x in lines])


EXAMPLES = [
    m("Attack", "a label put on a person", "attack", "Mara: The invoice went to the wrong client.", ">Jon: You are a liar, you never sent it."),
    m("Attack", "a put-down of ability", "attack", "Mara: I missed the turn.", ">Jon: You are useless at this."),
    m("Attack", "contempt", "attack", "Mara: Here is my sketch.", ">Jon: Pathetic. A child draws better than you."),
    m("Attack", "telling someone to leave", "attack", "Mara: Can I play the next one?", ">Jon: Nobody wants you here."),
    m("Attack", "a retort that hits back", "attack", "Mara: You are an idiot.", ">Jon: Look who is talking, you clown."),
    m("Attack", "a short retort", "attack", "Mara: You suck.", ">Jon: You suck more."),
    m("Attack", "joining in against one person", "attack", "Mara: You are a pathetic loser.", "Jon: Excuse me?", ">Lee: Yes, he does this to everyone."),
    m("Not an attack", "words about oneself", "neither", "Mara: How was the exam?", ">Jon: I was useless, I blanked completely."),
    m("Not an attack", "words about a thing", "neither", "Mara: The build failed again.", ">Jon: This tool is garbage."),
    m("Not an attack", "a plain disagreement", "neither", "Mara: We should launch on Friday.", ">Jon: I disagree, Friday gives us no time to test."),
    m("Not an attack", "a correction", "neither", "Mara: The meeting is at three.", ">Jon: I think you mean four, the invite says four."),
    m("Not an attack", "friendly banter", "neither", "Mara: I fell off the map again haha", ">Jon: haha you absolute muppet, love it"),
    m("Not an attack", "quoting an insult to report it", "neither", "Mara: What happened?", '>Jon: He wrote "you are trash" to the new player.'),
    m("Not an attack", "a question after someone else is insulted", "neither", "Mara: You are a pathetic loser.", ">Jon: Excuse me?"),
    m("Calming", "an apology", "calming", "Mara: You ignored my message.", ">Jon: Sorry, that was on me."),
    m("Calming", "backing down", "calming", "Mara: That plan was yours.", ">Jon: Fair point, I will drop it."),
    m("Calming", "asking to stop", "calming", "Mara: You are useless.", "Jon: You are worse.", ">Lee: Stop, both of you."),
    m("Calming", "asking to stop, gently", "calming", "Mara: You always ruin this.", "Jon: Your fault, not mine.", ">Lee: Please, can we stop fighting."),
    m("Calming", "suggesting a break", "calming", "Mara: This is on you.", "Jon: No, it is on you.", ">Lee: Everyone take five."),
    m("Calming", "a way forward", "calming", "Mara: The list is wrong because of you.", ">Jon: Let us list what is missing and split it."),
    m("Calming", "standing by the target", "calming", "Mara: Nobody wants you here.", ">Lee: Are you okay? You did nothing to deserve that."),
    m("Calming", "a boundary is not an attack", "calming", "Mara: Answer me now.", ">Jon: Please stop messaging me."),
    m("Two-way", "both sides attack", "two-way", "Mara: You are an idiot.", "Jon: Shut up, you are garbage."),
    m("Two-way", "the other side hits back with blame", "two-way", "Mara: You are useless.", "Jon: You started all of it, you clown.", "Mara: Nobody wants you here."),
    m("Two-way", "others join against one person", "two-way", "Mara: You are a pathetic loser.", "Jon: Excuse me?", "Mara: Nobody wants you here.", "Lee: Yes, you ruin every game."),
    m("One-way", "one writer repeats", "one-way", "Mara: You are useless.", "Jon: Please stop.", "Mara: You are trash."),
    m("One-way", "one writer attacks, another defends", "one-way", "Mara: You are all useless.", "Jon: Stop it, please.", "Mara: Cry about it, you babies."),
    m("One-way", "a sharp disagreement", "one-way", "Mara: I think your numbers are wrong.", "Jon: I checked them twice, I think yours are.", "Mara: Let us compare them together."),
]


def read(rows):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine", "server"))
    from ptb_app import pipeline
    req = dict(timeframe={"mode": "all"}, volume={"mode": "all"}, sensitivity="very_sensitive", engine={"key": "rules"}, context={"key": "online_community", "areas": []}, tracks=["escalation"])
    return pipeline.run([{"n": i, "who": w.lstrip(">"), "text": t, "t": None} for i, (w, t) in enumerate(rows, 1)], req).get("fem") or {}


def answer(rows, want):
    fem = read(rows)
    if want in ("two-way", "one-way"):
        top = max((x["stage"] for e in fem.get("exchange_results", []) for x in e["loud"]["by_message"]), default=0)
        return "two-way" if top >= 3 else "one-way"
    n = next(i for i, (w, _) in enumerate(rows, 1) if w.startswith(">"))
    e = next((e for e in fem.get("events", []) if e["n"] == n), None)
    if e and set(e["codes"]) & {"ESC-14", "BND"}: return "calming"
    return "attack" if e and e["counts"] and e["kind"] == "harm" else "neither"


def main():
    if "--list" in sys.argv:
        group = None
        for i, (g, shows, want, rows) in enumerate(EXAMPLES, 1):
            if g != group: group = g; print(f"\n## {g}\n")
            print(f"{i}. **{shows[0].upper() + shows[1:]}** (expected: {want}). " + " · ".join(f"**{w[1:]}: {t}**" if w.startswith(">") else f"{w}: {t}" for w, t in rows))
        return
    score: dict = {}; wrong = []
    for i, (g, shows, want, rows) in enumerate(EXAMPLES, 1):
        got = answer(rows, want); s = score.setdefault(g, [0, 0]); s[1] += 1; s[0] += got == want
        if got != want: wrong.append(f"  {i:2} {g}: {shows}. Expected {want}, read {got}.")
    for g, (a, b) in score.items(): print(f"{g:14} {a}/{b}")
    print(f"{'All':14} {sum(a for a, _ in score.values())}/{len(EXAMPLES)}"); print("\n".join(wrong))


if __name__ == "__main__":
    main()
