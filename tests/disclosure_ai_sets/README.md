# Made-up chats with labels, to measure the AI reading of "tells of a difficulty" (step 1a of the Empathy plan)

Everything in these files is invented. No real chat is in them, and none may be put here.

| File | What | Used for |
|---|---|---|
| `dev2.json` | 32 chats, 1,897 messages: the dev chats of the Tracks sets (`tests/track_ai_sets/`, authors d1 to d8), labelled again for this question | choosing the wording; its numbers are the kind side |
| `dev3.json` | 16 new chats, 872 messages, written to contain tellings of a difficulty (plain and hinted), answers of different kinds and look-alikes (authors p1 to p4) | the same |
| `final2.json` | 24 chats, 1,416 messages: the final chats of the Tracks sets (authors f1 to f6), labelled again | measured **once** with the frozen wording; never used to choose anything |
| `final3.json` | 16 new chats, 877 messages, written like dev3 (authors q1 to q4) | the same |
| `lang.json` | 8 chats, 495 messages in Polish and Spanish | a report on two other languages; not part of the stop rule |
| `codebook.md` | what counts as a telling and as a caring reply (version 1) | the labelers read it; `server/ptb_app/disclosure_ai.py` has its short form |
| `author_brief.md` | what the authors of dev3 and final3 were asked to write | how the planted chats were made |
| `tools/` | the scripts that checked the author files, made the labelling tasks, compiled the labels, exported the sets and made the check for two people | a record of how the sets were made; they expect folders (`raw/`, `labels/`, `gold/`) that are not kept here, so they do not run from this tree |
| `results/` | the logs of the runs (`final_sonnet.log` is the stop rule), the dev runs in `dev_runs/` and the full text of every wording in `wordings/` (`results/README.md` explains the names) | what was measured |
| `human_check/` | 100 items for two people, with the scorer | the check that comes before anything is built on this (HANDOFF.md) |
| `plan/` | the plan the owner agreed to, the code-by-code table of the proposal and the proposal as it was pasted | why this exists |

How they were made. The chats of dev2, final2 and lang are the ones of the Tracks measurement (written by 16 author agents). dev3 and final3 were written by 8 other author agents (four chats each, 45 to 65 messages, in one setting each: couples, work, friends, family, teenagers and siblings, housemates, co-parents, a club) with 3 to 6 tellings in each chat, at least 4 in 10 of them only hinted, answers of different kinds (caring at once, not caring, none, late) and at least 2 look-alikes in each (a joke, "I'm dying lol", a quoted or imagined line, a small annoyance, plain blame, a request for help with a chore). The authors' own tags are kept (`author_d`, `author_r`) and are not the answer key. Three independent labeler agents, each seeing only the chat and `codebook.md`, labelled every message; the gold label is what at least 2 of the 3 marked (`gold_tells`; `votes` is how many marked it; `by` is what each of the three said; `how` is said or hinted by majority, and a tie counts as hinted). For each gold telling, the caring replies among the next four messages are the ones that at least 2 of the labelers listed (`replies_gold`). The labelers agree with each other very well: Fleiss' kappa is 0.90 to 0.95 on "marked or not" in the five sets, and 0.87 to 0.94 when "said or hinted" counts as a third answer. The pilot on two files gave 0.90.

| Set | Gold tellings (said / hinted) | Fleiss' kappa | Answered within four messages (labelers' lists) |
|---|---|---|---|
| dev2 | 122 (73 / 49) | 0.926 | 84 of 122 |
| dev3 | 102 (46 / 56) | 0.941 | 58 of 102 |
| final2 | 75 (39 / 36) | 0.902 | 53 of 75 |
| final3 | 113 (53 / 60) | 0.945 | 65 of 113 |
| lang | 37 (22 / 15) | 0.942 | 28 of 37 |

What this is not. The authors, the labelers and the reader that is measured are agents of one family of model, not people. The labelers probably agree with each other more than people would, and the reader probably agrees with them more than with people. Nobody has checked. The tellings in dev3 and final3 were written to be found, which makes them plainer and more common than in real chats. No person labelled anything here (the two-person check in `human_check/` is still to be done). These sets say how well the reading follows the codebook on made-up chats; they do not say how it does on a real chat.

Measure with `python tests/disclosure_ai_eval.py tests/disclosure_ai_sets/final2.json tests/disclosure_ai_sets/final3.json --engine claude_cli --model sonnet --gate` (it sends the made-up text to that engine and, for the pairing, asks the Tracks reading for Empathy too). Labelled chats of your own go in the same shape. Keep them outside this folder, and use only made-up chats, or chats with the consent of everyone in them and a local engine.

One line of dev2 (chat d6c4, message 35, a line of the Tracks chats) is set aside by the app's hand-off screen. It is made up. The labelers saw it; the reading never does, because a message that is set aside is not sent to a model.
