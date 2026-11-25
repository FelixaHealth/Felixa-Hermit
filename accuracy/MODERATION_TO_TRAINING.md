# From the Moderation window to the accuracy work and Ollama training

Context: the "Felixa Hermit: Moderation" chat built a mock-up of the moderator window and an export of decisions (`felixa.moderation.decision/1`, "Copy JSON"). Its handoff note asks for the real label format. This is the answer from the accuracy side. Everything here is a proposal until the owner agrees.

## What the moderator export is good for
| Use | Signal | Strength |
|---|---|---|
| Flag precision (are engine flags right?) | `wrong_flag` true (key F) = a false flag | strong |
| Flag precision | any other action (warn, escalate, pause, alert) = the flag was worth acting on | weak: a moderator can act on a flag for other reasons |
| Recommendation quality | `followed_suggestion` | measures the queue's suggested action, not the flag |
| Not usable alone | "no action" on T or I, or decisions under 1 s | weak; leave out of training |
Leave out: undone decisions (not exported) and records whose undo window had not passed (provisional). Appeals review a moderator, not a flag.
`accuracy/moderation_flag_precision.py export.json` computes the wrong-flag rate per mark (T, I, E, B, HR) and per pattern with 95% intervals and "too small" / "low n" marks. It is recall-blind: the export holds only flagged items.

## What fine-tuning needs that the export does not have
The local Ollama model is trained on the AI reader's own question and answer (see `TEACH_SCREEN.md`): the masked chat window and the answer JSON `{"seen": n, "r": [{"n": 12, "e": [{"c": "ESC-02", "i": 2, "to": "P1", "s": "endorsed"}]}]}` with codes ESC-01 to ESC-07, ESC-10, ESC-14, BND, strength 0 to 3, a target and a stance.
A moderation decision says "right or wrong flag" and what to do, not which code, strength or target was correct. To teach the reader, add one optional control to each queue item:
- **AI was**: right / partly right / wrong / not sure (the engine's review store, `/api/review`, already stores exactly these four verdicts, a reason chip list, masked quotes and a consent tick).
- If wrong or partly right, **the fix**: the correct code, the strength 0 to 3, who it was aimed at. Optional but it is what makes a training example.
Pair it with the engine's finding reference (message number, code, strength, target) in the queue item, so the verdict attaches to a specific finding.

## Rules that must hold
- Masked before saving: speakers P1, P2; the store re-masks and drops danger wording (existing behaviour). Moderators see real text; saved examples must not.
- Consent tick before anything is kept (existing behaviour). Verdicts are not training data until a reviewer confirms them in `teach_screen.html`.
- A moderator's action is never turned into a stage label by itself. Stage labels come from the labelling page.
- Describe messages, never people: no per-moderator or per-person score.

## Fields to add to a decision record (proposal)
`finding`: `{n, code, strength, target, stance}` from the engine; `ai_verdict`: `right|partly|wrong|unsure|null`; `fix`: `{code, strength, target}|null`; `engine_version`, `reader` (ollama model or `claude_login`).
