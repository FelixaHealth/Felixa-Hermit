# Handoff for other chats: the Felixa Escalation Model (state of 2026-12-01)

For any chat that works on the Hermit, the Teach lab, the engine, the article or the white paper. It holds no private chats and no names from real chats.

## Where things are (branch `t-final-v3` unless stated)
- `docs/FEM_THEORETICAL_MODEL.md`: the theory-only model (definitions of escalation, stages S0 to S4, quiet track Q0 to Q3 with four forms, marks T, T′, I, E, B, D, how each is measured and told apart, theory and practical basis, scope). The base for the white paper and the article. No engine measurements, no prompts.
- `docs/T_COMPLETE_WRITEUP.md`: the long internal version with the research register, practice results, case studies, the four prompts (14A to 14D) and the open decisions. Internal only.
- `docs/T_EVIDENCE.md`, `docs/I_AND_THEORY_EVIDENCE.md`, `docs/REACTION_TAXONOMY.md`, `docs/MARKS_DEFINITIONS_v2_DRAFT.md`, `docs/PATTERNS_TIEB.md`: on main.
- Engine work (all OFF by default): PR #35 tension layer; PR #52 per-indicator practice tests; PR #51 case studies; branch `engine-tension-fixes` (local, three fixes and a re-test on 24 unseen chats, running); branch `engine-model-v2` (Q forms, unanswered-tension rule, I kinds, calming pause; running); PR #53 name replacement inside message text.

## The model in short
1. Escalation is a change over time between people. One step can be followed by a stronger one. Write "can be followed by".
2. T: an action cools the mood or sets the next person off (S1). T′: the tense reaction, one of six kinds (S1, repeats). I: a person becomes the target (S2). E: hit back, raise, or others join (S3). B: the exchange stops working (S4). D: any calming step.
3. T′ carries exactly one kind per message (upset, irritated, sarcasm, dismissive, self-centred, confused). One T′ message with one kind is enough, and T′ is optional. T never shares a message with I or E. T does not always need T′. T′ comes strictly after T.
4. Sarcasm border: covert sarcasm naming no one is T′. Mockery aimed at a named or addressed person is I. Pressure after a refusal marks the one who asks again. A refusal is a boundary.
5. Silence: with no tension, a sleeping-hours gap means nothing. Once tension is present, an unanswered message keeps building the tension at any hour.
6. Quiet track forms: exclusion, withdrawal (stonewalling, punitive silence, fading), push and pull in close pairs, calming pause (D, not Q).
7. Threats do not raise the stage on their own. A threat of harm is a safety matter (High Risk) outside the stages.
8. The gate for the algorithm: an indicator enters when practice and/or research supports it, and contradicting evidence blocks it.

## Standing rules from the owner
- Keep private chats (Felixa_B, Brian chat) out of the repo, agent briefs and shared files.
- Do not change password length or the sign-in flags in test mode.
- No notion of human raters in any write-up.
- Pattern library changes need the owner's approval.
- The tension layer stays OFF until the fix re-test and a fresh-set check are done. No accuracy claim exists.
- Do not merge pull requests without the owner's go-ahead.

## For the article chat
Describe the model and its research and practical basis. Say nothing about engine test results. Do not invent citations: the reference list in the theory file is incomplete and needs checking against the originals.
