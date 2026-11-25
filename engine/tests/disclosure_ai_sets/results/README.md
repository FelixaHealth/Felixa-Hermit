# The logs of the runs

- `final_sonnet.log` and `final_sonnet.json`: the one final measurement (the stop rule; README, "Disclosure"). The `.json` holds the saved answers (numbers only, no text) so that the numbers can be worked out again without a model: `python tests/disclosure_ai_eval.py tests/disclosure_ai_sets/final2.json tests/disclosure_ai_sets/final3.json --from-out tests/disclosure_ai_sets/results/final_sonnet.json --gate` (it says STOP; its `args` hold the folder the run was started from, which may be gone).
- `lang_sonnet.log` and `.json`: the Polish and Spanish chats (a report; not part of the stop rule).
- `dev_runs/`: the runs the wording was chosen on. All with Sonnet on the Claude command, a mark counts at 2 or more. The name says the chats and the wording: `pilot8` is the 8 chats (authors d2 and d6) that were labelled first, to try the codebook and the tool; `dev2_first24` is the first 24 chats of dev2 (authors d1 to d6; the labels of d7 and d8 were not finished when these runs were made); `dev2_all32` is all of dev2; `dev3_all16` is all of dev3.
- `wordings/`: the full text of each wording (the system prompt), in the order they were tried.
  - `V0`: the description and the rules (the first wording).
  - `A`: V0 and what a reply, an irritation, an apology and a joke are not.
  - `C`: A and "read each message in its place in the chat".
  - `D`: C and ten invented examples (one score for every message).
  - `G`: D with the kind of each message (tells, reply, complaint, annoyance, apology, other) instead of a plain score.
  - `G2`: G with a "hint" kind (tried only on the first 24 chats of dev2; it found more and was less sure).
  - `G3`: G with sharper edges between hurt and complaint. **The chosen wording**: it is the text of `disclosure_ai.system_prompt()` and a test pins it.
  - `G4`: G3 with the examples written as kind and score.

The ten or twelve examples at the end of the wordings were written by the lead, partly modelled on lines of dev2; two of them are close to lines of dev2 and final2 (README, "Disclosure", limits). The wordings G to G4 were run on dev2 with a work copy of the module that reads the answer the same way for these kinds; the module itself ran on dev3 and on the final chats.
