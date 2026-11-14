# The Empathy sets: made-up chats marked by three AI helpers

Everything here is invented. No real person, chat or contact detail is in any file of this folder. **No person marked any message.** The marks were made by AI helpers (agents of the same family as the reader that is measured), on 2026-11-03.

## What is here

| file | what it is |
| --- | --- |
| `codebook.md` | The words the helpers marked with (version 1.1): the definition (the owner's, 2026-11-03), the ten tags with what counts and what does not, the seven rulings added after a pilot, and how the sensitivity to distress is worked out afterwards. The prompt of the app (`server/ptb_app/empathy_ai.py`) is the short form of it. |
| `tasks/` | The made-up chats as the helpers got them (number, speaker, text only; no author, no plan). |
| `labels/` | The answer file of each helper for each task (`dev01__L1.json` is the first helper on task `dev01`). Three helpers read every task on their own, in separate runs, and could not see each other's answers. |
| `dev.json` | 16 chats, 872 messages, from the made-up chat sets of the disclosure and Tracks work. **For tuning the prompt.** |
| `dev_extra.json` | 4 chats, 241 messages, written to contain empathic failures (two authors). For tuning too. |
| `final.json` | 48 chats, 2,800 messages: 40 ordinary made-up chats (2,293 messages) and 8 chats written to contain failures (507 messages, four authors). **Measured once with the frozen prompt** (`empathy_ai.PROMPT_SHA`). Never tune on it. |
| `lang.json` | 4 chats, 253 messages, in Polish and Spanish, written to contain failures. Measured on its own, once. |
| `sample_fixture.json` | Two short chats, 16 messages, written for the tests of the measuring tool. **A fixture: it measures nothing about any model.** |
| `tools/compile_gold.py`, `tools/validate_labels.py` | Put the helpers' files together into the sets (`python3 tests/empathy_ai_sets/tools/compile_gold.py --sets final`), and check the files. |
| `results/` | The logs of the measurement, made by `tests/empathy_ai_eval.py`: `final_<engine>_<model>.log` (pinned by `tests/test_empathy_models.py` to `server/ptb_app/empathy_models.py`), `lang_...`, and the tuning runs `dev_*`. |

## How they were made

1. The 40 ordinary chats of `final.json` and the 16 of `dev.json` are made-up conversations written earlier by AI helpers for other measurements (the Tracks and disclosure sets). The 12 chats written to contain failures were written on 2026-11-03 by eight AI authors, who were asked to plant at least 8 messages of each failure kind (exploit, mock, dismiss, minimize), look-alikes that are NOT failures (friendly teasing, blunt caring honesty, a kind refusal), moments of distress answered in different ways, and care in many forms, in different settings (work, couples, friends, family, an online community, customer support, students, housemates; one author wrote in Polish, one in Spanish). The authors did not mark anything.
2. A pilot of three helpers marked one task with codebook version 1.0 and agreed on 96 to 98 of every 100 messages (any tag or none). Their questions became the seven rulings of version 1.1. Then three helpers marked every task with version 1.1, each in a separate run and with no sight of the others. A message counts as marked ("gold") for a tag when **at least two of the three** gave it.

## How well the three helpers agreed (Fleiss' kappa for each tag, three helpers, yes or no)

Kappa says how far they agree beyond chance; 0.8 or more is good.

| tag | dev: gold marks | dev kappa | final: gold marks | final kappa | lang: gold marks | lang kappa |
| --- | --- | --- | --- | --- | --- | --- |
| recognition | 26 | 0.90 | 114 | 0.94 | 14 | 0.93 |
| perspective | 3 | 0.88 | 23 | 0.74 | 3 | 0.82 |
| validation | 14 | 0.84 | 63 | 0.88 | 8 | 0.96 |
| concern | 49 | 0.94 | 119 | 0.88 | 10 | 0.94 |
| support | 68 | 0.95 | 178 | 0.94 | 24 | 0.90 |
| distress | 98 | 0.95 | 258 | 0.93 | 47 | 0.97 |
| failure:dismiss | 4 | 1.00 | 53 | 0.90 | 20 | 0.98 |
| failure:mock | 2 | 0.80 | 42 | 0.97 | 21 | 0.97 |
| failure:minimize | 5 | 0.87 | 79 | 0.93 | 20 | 0.91 |
| failure:exploit | 0 | none | 34 | 0.99 | 17 | 0.98 |
| any care tag | 95 | 0.95 | 328 | 0.96 | 41 | 0.95 |
| any failure | 11 | 0.91 | 180 | 0.97 | 72 | 0.99 |

Of every 100 messages one helper marked, another helper marked too (the average of the six ordered pairs, final): any care tag 96, any failure 98, distress 94. This is the most one reader can be expected to agree with them; `empathy_models.LABELERS` holds these three numbers and `tests/test_empathy_models.py` checks them against `final.json`.

**Borders the helpers named** (they marked these differently from each other; the prompt of the app has the same words as the codebook and no more, so the figures below include this noise): a bystander who defends someone ("that's not funny"): concern, validation or only conflict; "you owe me" after someone shared a hurt: `failure:exploit`, `failure:dismiss` or none; kind reassurance by comparison ("my grandfather had it much worse"): `support` or `failure:minimize`; routine help from a customer-support agent: `support` or not; how much strain a wry or resigned line must show to be `distress`; whether a third person's feelings (someone not in the chat) can carry a care tag.

## What was measured (2026-11-03, prompt `915833b9612cb681`, frozen after tuning on `dev` and `dev_extra`)

**Found**: of every 100 messages the helpers marked, how many the model marked. **Right**: of every 100 messages the model marked, how many the helpers marked too. Figures are for `final.json` (2,800 messages), the model reading each chat in windows of 30 messages with 3 lines of context.

| group | Sonnet (found / right) | Haiku | qwen2.5:32b (local) |
| --- | --- | --- | --- |
| any care tag | 97 / 93 | 86 / 89 | 73 / 74 |
| any failure | 96 / 95 | 95 / 85 | 43 / 89 |
| distress | 90 / 77 | 94 / 64 | 37 / 81 |

| tag | helpers marked | Sonnet | Haiku | qwen2.5:32b |
| --- | --- | --- | --- | --- |
| recognition | 114 | 84 / 91 | 90 / 73 | 55 / 51 |
| perspective | 23 | 91 / 45 | 35 / 38 | 39 / 25 |
| validation | 63 | 79 / 85 | 71 / 75 | 30 / 48 |
| concern | 119 | 85 / 86 | 69 / 85 | 50 / 61 |
| support | 178 | 94 / 94 | 75 / 94 | 54 / 78 |
| distress | 258 | 90 / 77 | 94 / 64 | 37 / 81 |
| failure:dismiss | 53 | 92 / 75 | 94 / 68 | 15 / 89 |
| failure:mock | 42 | 86 / 97 | 83 / 71 | 50 / 54 |
| failure:minimize | 79 | 90 / 88 | 90 / 75 | 35 / 88 |
| failure:exploit | 34 | 88 / 100 | 82 / 100 | 29 / 100 |

The derived "sensitivity to distress" (for the moments the helpers marked, the pairing worked out from the model's tags against the pairing worked out from the helpers' tags): of the 258 moments, Sonnet marked 233 and gave the same outcome for 228 of them (98 of every 100); Haiku marked 243 and gave the same for 228 (94 of every 100); qwen2.5:32b marked 96 and gave the same for 80 (83 of every 100). Where the model did not mark the moment as distress, there is no outcome to compare ("missed").

Polish and Spanish (`lang.json`, 253 messages, 12 calls each): any care tag Sonnet 95 / 93, Haiku 88 / 95, qwen2.5:32b 85 / 76; any failure Sonnet 99 / 100, Haiku 99 / 97, qwen2.5:32b 55 / 98; distress Sonnet 98 / 85, Haiku 98 / 78, qwen2.5:32b 68 / 84. Four chats say little.

On the tuning sets (`dev`, `dev_extra`) Sonnet had any care tag 91 / 92 and 100 / 95, any failure 64 / 100 (only 11 gold marks) and 97 / 100, distress 87 / 90 and 92 / 86; the prompt was not changed after those runs.

## What the measurement is, and what it is not

`tests/empathy_ai_eval.py` runs the same code as the app (windows, prompt, validation, the reading) on a set with the engine and the model you name, and prints per tag and per group how many messages the helpers marked, how many the model marked, found, right and the F1 of the two, then the derived distress pairing, then how well the three helpers agreed. It SENDS the text of the set to the engine you name: made-up chats only. Run it on a model you taught (a local one) to see what the teaching did: `final.json` is the test set; use `dev.json` and `dev_extra.json` for settings.

**The limits, please read them.**

- **No person labelled these chats.** The helpers are AI agents of the same family as the reader. They agree with each other more than people would, and a reader of the same family agrees with them more than it would with people. The figures are *agreement with those helpers*, never an accuracy.
- **The chats are made up.** Real chats have fewer messages that carry a tag, other wording, other topics and other languages. Polish and Spanish were tried on four short chats only; nothing here says how the pass reads other languages.
- **The chats written to contain failures say nothing about how common failures are.** The authors were asked to plant them, and planted failures are usually plainer than real ones. A set like that shows whether the reader notices a failure when it is there. The share of failures in it must never be quoted as how often failures happen, and the "right" figure of a failure kind is higher here than it would be in an ordinary chat (there are more real failures to be right about).
- **Few marks for some tags.** `perspective` has 23 gold marks in `final.json`, so its figures (Sonnet found 91, right 45: it marks perspective about twice as often as the helpers) move by many points with a few messages.
- **dev was used to tune the prompt**; final is measured once. The prompt hash is in every log; if the prompt changes, the logs are no longer the figures of the app and `tests/test_empathy_models.py` fails until the measurement is run again.
- **A number on this set is not "99 percent" of anything.** To claim a figure like that, messages would have to be marked by at least two people who agree with each other, several hundred per tag, from the kind of chat the app will read.
