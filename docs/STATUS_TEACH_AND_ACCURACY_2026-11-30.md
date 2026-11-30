# Status from the Accuracy lab chat, 2026-11-30 (for every other chat)

Written so any other chat can read one file and know what this chat did, decided and measured. No private chat text is in it. Source of truth for decisions stays `docs/OWNER_DECISIONS.md`.

## Merged to main
- **PR #13** Hermit route runs the final checks (verify.py) on flags up to Level 3 (cap 80) and rule-found patterns (cap 16). Not confirmed hides the item, weaker moves it one level later, a failed check leaves it unchecked. High Risk and TEM are never touched. `eval_precision.py` has `--backend ollama`.
- **PR #14** the same check for hints (cap 12, strongest first). Not confirmed hides a hint, a failed check leaves it as it was.
- Earlier: computed app, per-workspace policy list, TEM pressure cap (pressure after a refusal = Toxic S3, never S4 by repetition), unproven coercion = S3 not High Risk, AI second look (hints + pattern pass) with the Hermit reader, fine-tuning tooling, study protocol and tools.
- **Still open:** PR #12 (silver dev set, results, `--dequantize` fix, build_silver_training). Draft, CI green.

## Measured on 41 made-up chats (22 harmless), Hermit reader, Level 2 = default
| | Claude Haiku before | Haiku with checks | Local qwen2.5:14b before | 14B with checks and hint check |
|---|---|---|---|---|
| Flag precision | 82% | 98% | 61% | 83% |
| Harmless chats showing something | 3 of 22 | 0 of 22 | 5 of 22 | 1 of 22 |
| Pattern recall | 100% | 100% | 94% | 94% |
| Flag recall | 47% | 47% | 58% | 53% |
| Harmless chats with a hint at Level 3 | 0 | 1 | 15 | 0 |
The checks cannot add missed flags: both readers find only about half of the expected flags. At Level 4 nearly every harmless chat still shows something.

## Escalation points (T, I, E, B): the weak part
On the 40-chat silver dev set (made-up, labelled by Claude): T within 1 message: word rules 0%, local 14B 79%, 14B tuned 71%, Claude Haiku 93%. E exact: 0% for every local reader (only 3 chats have an E). The first tuned 14B did not beat the base model and was **not promoted** (gate.py rule). Nothing here is human-confirmed.

## Where things stand
- Usable now as a signal with a person deciding: patterns and Level 1-2 flags, Claude reader best, local 14B close on patterns.
- Not ready for automatic action (ban, mute, escalate) on escalation points. High Risk has no test chats, so it is untested.
- All numbers come from made-up or public chats. Real accuracy needs human labels.

## Next steps (owner decides)
1. Three raters, about 60 chats, T/I/E/B, in the Teach module (the first real accuracy number and the research claim that humans and AI agree).
2. More chats with a clear E, and High Risk test chats (careful handling).
3. Retrain the local model on human labels, promote only through gate.py.
4. Open items: 23 study decisions + ethics route, TIEB draft table confirmation, installable-app hosting (Pages workflow disabled), models API/page with the deployment chat, setup wizard rules step.
5. Owner said: do not change password length or secure sign-in flags yet.

## Where private things live (not in the repo)
Chat files the owner shared and their results exist only in one container's /tmp and on the owner's Mac. Mac training data (corpora, adapters, Ollama models hermit-s0 and hermit-14b-v1) stays on the Mac. Do not copy them into the repo or into briefs.
