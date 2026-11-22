# Made-up chats with labels, to measure the AI reading of the Tracks

Everything in these files is invented. No real chat is in them, and none may be put here.

| File | What | Used for |
|---|---|---|
| `dev2.json` | 32 chats, 1,897 messages, written by 8 author agents (d1 to d8) | choosing the prompt, the window and the confidence; so its numbers are the kind side |
| `final2.json` | 24 chats, 1,416 messages, 6 other authors (f1 to f6) | measured once with the frozen prompt; never used to change anything |
| `lang.json` | 8 chats, 495 messages, Polish and Spanish | what the reading does in two other languages |
| `codebook.md` | what each track is, with what counts and what does not | the authors and the labelers read it; `tracks_ai.DEFS` is its short form |
| `tools/` | the scripts that checked the author files, made the labelling tasks and compiled the labels | how the sets were made |

How they were made: each author agent wrote four chats of 45 to 65 messages in one setting (couples, work, family, teenagers, housemates, friends, co-parents, a club, customer support, an older couple, a remote team, students, siblings, hard cases), with an arc (escalating, easing, steady and veiled, calm) and with look-alikes (wording that sounds like a track and is not). The author's own tags are kept (`author`). Three independent labeler agents, each seeing only the chat and the codebook, labelled every message; the gold labels are the tracks that at least 2 of the 3 marked (`gold`; `votes` is how many marked it; `by` is what each of the three said).

What this is not: the authors and the labelers are AI agents of the same family as the reader that is measured, not people. The labelers agree with each other far more (Fleiss' kappa 0.92 to 0.96) than people would on tone, and an AI reader will agree with them more than with people. These sets say how well the reading follows the codebook on made-up chats; they do not say how well it matches what people think of a real chat.

Measure with `python tests/track_ai_eval.py tests/track_ai_sets/final2.json --engine claude_cli --model sonnet` (it sends the messages to that engine). Your own labelled chats (made-up, or with the consent of everyone in them and a local engine) go in the same shape.
