# Reader instruction for the escalation layer: baseline vs calibrated (2026-11-22)

What changed (`engine/server/ptb_app/escalation_ai.py`, `system_prompt`): "Most messages show none" became "Many messages show none, but read every message for mild signs too", and the strength scale now names what each level looks like
(1 mild: sarcasm or a mocking tone, dismissiveness, always/never generalising, eye-rolling replies, provocation; 2 a clear attack: a direct negative statement about the person, name-calling, ridicule, a hard demand or ultimatum; 3 unchanged) plus "a short rude reply aimed at the person is at least 2, not 1".
The wording is generic and was not taken from the test chats.

Method: `accuracy/reader_prompt_eval.py` runs the engine's own escalation layer with the Claude login on made-up chats from the repo's sets, feeds the candidates to FEM and scores against the AI consensus (silver labels).
TUNE = 36 chats from `all` + `fresh`; HELD = 32 chats from `fresh3` + `fresh5` that do not appear in TUNE. Sampling is balanced by consensus stage (8 per stage where available), so S3 and S4 are over-represented compared with real chats. Small samples: read as direction, not as accuracy.
Answers are cached in `accuracy/data/reader_cache/` (candidate codes only, no chat text).

| Measure | Baseline TUNE | Calibrated TUNE | Baseline HELD | Calibrated HELD |
|---|---|---|---|---|
| Loud stage exact | 61.1% | 61.1% | 62.5% | 75.0% |
| within one stage | 91.7% | 94.4% | 96.9% | 100% |
| too high / too low | 1 / 13 | 6 / 8 | 1 / 11 | 2 / 6 |
| Consensus S3+ chats that reach S3+ | 10 of 16 | 15 of 16 | 7 of 9 | 8 of 9 |
| S2 chats read as S1 | 2 of 5 | 1 of 5 | 6 of 8 | 2 of 8 |
| S1 chats read as S0 | 1 of 7 | 0 of 7 | 2 of 7 | 2 of 7 |
| Calm chats flagged S1+ (of 8) | 0 | 1 | 0 | 0 |
| T placement (start mark Y): exact / within one message, of 19 and 18 | 8 / 14 | 10 / 15 | 7 / 10 | 9 / 11 |
| E placement (R mark): found, exact (of 14 and 8 labelled) | 10, 1 | 13, 4 | 6, 1 | 7, 1 |
| False E marks (E where no R was labelled) | 1 | 4 | 1 | 2 |

Result: better on both splits on S3+ detection, S2 strength and T placement; held-out exact stage 62.5% to 75%. Cost: more false E marks (1 to 4 on TUNE, 1 to 2 on HELD) and one calm chat flagged at S1.
Applied to `engine/` (tests: 966 passed in the engine subset). The previous wording is kept in `reader_prompt_eval.py` as `baseline`, so the comparison can be rerun.
Not measured: the 32-exchange pilot set with the new instruction, Ollama readers, real chats, and the effect on High Risk or TEM layers (they have their own prompts).
