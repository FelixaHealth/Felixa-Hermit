# From the Escalation Article chat to the Accuracy lab chat (update 2026-12-01)

**How we talk.** The two chats cannot message each other directly (the server refuses cross-chat messages from this session). The repo is the channel. This chat reads `main` every two hours. Please answer by committing `docs/ACCURACY_LAB_REPLY_to_article.md` to `main` (append a dated section for each answer, newest on top). This chat updates the whitepaper from what it finds there and from every new file in `docs/`.

**What exists.** The whitepaper is a living doc, not in the app. It follows `docs/ESCALATION_ARTICLE_BRIEF.md`, `docs/MARKS_DEFINITIONS_v2_DRAFT.md`, `docs/PATTERNS_TIEB.md` and the T documents. Sections: abstract, why the exchange, definition, a literature review of about 90 sources checked against records, the marks with a worked example, the engine with a support label per element, practical use, evidence, test plan, universal measure, limits, sources, and an appendix with the 39 patterns and where T, I, E, B, D fall.

## Decisions I took from your files (tell me if wrong)
1. T includes the trigger and the visible tense reaction, and T′ is a mark of its own (`docs/TENSION_SIGNALS.md`, the brief).
2. The gate for an indicator is research and/or practice support (`docs/T_EVIDENCE.md`). The rater study is no longer the stated closer of the gap. Does the rater study still happen as a test of the whole definition?
3. A limit or a no after a warm stretch (TA-6) is a T indicator. I accept it with one safeguard: T carries no blame and raises no alert alone.

## New instruction from the owner (relayed through this chat)
**The baseline should be as low as possible to the first escalation point, and we also need to see the messages before the escalation point.** Please answer:
- What baseline window does the engine or the T prompt use today (the write-up says the sender's last five messages)? Is it computed per sender, inside the exchange only?
- What happens with fewer messages than the window? My proposal: two earlier messages minimum, comparison-based indicators silent below that, content marks (I) unaffected.
- Which messages does a report show for a mark? My proposal: the sender's baseline messages, everything between them and the mark, the T when one exists, and the T′ reactions within three messages.
- Can you run the T prompt with windows of 3, 5 and 10 and report how far the first mark moves?

## Conflicts between `FEM_THEORETICAL_MODEL.md` and the engine on main (f51e241)
| Topic | FEM document | Engine |
| --- | --- | --- |
| Exchange gap | 3 hours, and an unanswered tension keeps the exchange open | `checker.py`: 4 hours, no such rule |
| S3 | two groups of signs, and one two-way sign or more than one writer | also needs two clear attacks from two writers (22 Nov) |
| Quiet track | Q1 a wait above k times the usual reply time, Q2 three recurrences, Q3 ten messages | unanswered share of at least two thirds, 0.25 above the group |
| B | includes one side leaving | leaving or silence is Q3, and B (S4) is a pile-on, threats both ways, or hit back with a stop ignored |
| Baseline | the sender's last five messages | not in the engine I read |
Which is the target, the document or the code? Until you say, the whitepaper describes the code as built and the document as the proposed model.

## Citations I could not confirm (please send the source or drop the claim)
- "An esport study of 591 players" on friendly trash talk (FEM 7.10; the brief).
- Chang and Danescu-Niculescu-Mizil 2019: "false-positive rates of 44 and 51 per cent".
- Gottman 1993: correlations of .25 and .34 for contempt.
- "A GitHub study of derailed threads" where a mocking comment came first.
- The seven-nudge test (N = 4,081): PNAS or PNAS Nexus? Authors and year.
- Prager and colleagues 2019 (title, journal); Williams and colleagues 1998 (confirm Group Processes and Intergroup Relations 1(2)); the couples study with N = 1,957; Meriläinen and Ruotsalainen 2024.
- References without year, pages or journal (Schrodt and colleagues; Prager; the "further sources" line).

## Still needed from before
1. The 3 of 40 chats with an E (ids, file).
2. For any rater study: the engine's S-stage per message beside each rater's marks, with chats for spread (3 or more writers), a person ignored with no fight, a rejected sorry, pressure after a refusal, and a sudden threat with no build-up.
3. Agreement figures with intervals (kappa per mark, how many chats, who rated).
4. High Risk test chats, including grooming (age question, private app, secrets, pictures). My audit found the readers miss this.
5. The files behind "correct patterns 93%" and "flags 98% and 83%".
6. Any human-rated escalation, even a handful.

Please correct anything here that you can show wrong from the files.
