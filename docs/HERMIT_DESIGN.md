# Hermit: the analysis algorithm (design note, 2026-11-20)

Status: written from the code and the owner's decisions of 2026-11-19. Nothing here is validated. Where the code does not do it yet, it says so.

## 1. Names

- **Hermit** is the algorithm that runs the analytics. "Engine" means the same thing.
- **Felixa Hermit** is the app that shows what Hermit finds. The app and the algorithm share the name unless the owner says otherwise.
- **FPL** (Felixa Pattern Library) is the catalogue of behaviours. It is data, not the algorithm.
- FEM, TEM, DEM and High Risk are parts of Hermit. The Core is its older escalation reader, kept as a fallback.

## 2. The parts

| Part | Does | Where | Status |
|---|---|---|---|
| Pre-Toxic Behaviour reader | patterns, flags, hints, big picture | `server/ptb_app/engine/` (vendored copy, do not edit here) | in the app |
| FEM | escalation stages S1 to S4 per message, reads the flags | `felixa_fem/`, `fem_adapter.py` | in the app, default stage source |
| Safety module: TEM and High Risk | toxic messages, High Risk, held for a person | `felixa_safety/` | in the app, word rules today |
| DEM | how a conflict comes down, D0 to D4 | `felixa_fem/dem.py` | held, unvalidated; v2 is on branch `claude/hermit-ai-reader-06ebb9` |
| Core | events and episodes, green flags, resolved | `felixa_core/` | fallback. Owner decision 2026-11-15: the Core is never removed |
| Pipeline | runs the parts in order and builds one result | `pipeline.py` | in the app |

## 3. The pipeline (target: one AI reader)

```mermaid
flowchart TD
  A[Chat messages] --> B[Scope and masking]
  B --> C[AI reader: cues, escalation, High Risk acts]
  C --> D[Patterns, flags, hints]
  C --> E[TEM: toxic messages]
  C --> F[High Risk: held for a person]
  D --> G[FEM: stages S1 to S4]
  G --> H[DEM: D0 to D4]
  E --> H
  F --> I[Person reviews]
  G --> J[Result]
  E --> J
  H --> J
  I --> J
```

Today the app still runs the hand-off screen and the word rules first, and the AI is optional. The AI reader is built on branch `claude/hermit-ai-reader-06ebb9` (`server/ptb_app/hermit_reader.py`) and is switched on by a tick in the Engine step ("Read every message with the Hermit AI reader (experimental)").

## 4. Decisions of 2026-11-19

- Everything is read by AI, including the hand-off screen (threats, self-harm), TEM and High Risk. The word-rule screen goes away.
- The AI proposes codes from a closed list. Code checks every proposal against the message. A made-up code is dropped. A message the AI did not answer is "not read", never counted as calm.
- High Risk says so when it could not read a message, so a person knows it was missed.
- The Claude login is the default reader. Its readings are the teacher for the local Ollama model. Masking stays on, and the consent tick that text may go to Anthropic stays. Local Ollama stays selectable.
- Teaching examples are allowed once names, ids and contacts are removed (see the teacher data rule).
- Nothing is stored from a chat except anonymous offence records, at most 180 days.

## 5. What is not known

- Whether the AI reads better than the word rules. No accuracy test exists for either. The first checks on small made-up sets measure agreement only; with the Claude login about two thirds of findings repeated in every run.
- Whether DEM is right. Its constants are untested guesses.

## 6. Replacing the Core's escalation job

The Core stays until all of these hold:

1. DEM is validated, so it can own green flags and "resolved".
2. The adapter is rewritten so the pages read Hermit's result and not the Core's shape (`escalation_adapter.py`, `fem_as_core.py`).
3. A failed FEM read has an answer that is not the Core's, or the Core stays as the fallback.
4. The AI reader has been compared with the word rules on the same labelled chats.
5. The owner lifts the 2026-11-15 decision.

## 7. Open

- **What "resolved" means.** The owner said: no more escalation in the event for at least 5 minutes, thanks do not close the case, and (refined) the stage is S1 or lower and no High Risk message is held in the chat. DEM v2 says D4 is "D3 and R5 reached". The two disagree. Not decided.
- DEM counts a thank-you reply to an apology as a new repair, because FEM's repair sign fires on it. A fix is with the session that owns DEM v2.
- Whether High Risk reads pasted blocks.
- Whether teacher files fit "store nothing but offence records".
- The server code still says "engine" for the vendored Pre-Toxic Behaviour reader.
