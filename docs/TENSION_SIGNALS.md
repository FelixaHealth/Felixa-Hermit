# Tense signals: how T is read (owner-confirmed 2026-12-01)

**T, tension,** is the first message where the mood cools, or where the next person starts to show a tense signal because of what was said. The tense signals come from the original Felixa attribute list (13 attributes in `felixa_classifier_v41.py`, kept in the owner's Drive). The owner confirmed five of the 13, and one new signal.

| Tense signal | Original Felixa attribute | What it looks like in a reply |
|---|---|---|
| Upset or anxious | Neurotic | worry, hurt, spiralling negativity, "I always mess up", over-apologising |
| Irritated | Agitated | short sharp replies, capitals, runs of ! or ?, "whatever" |
| Passive-aggressive tone or attempt | Sarcasm | veiled dig, sulky agreement, "sure, if you say so", agreement wording with a negative tone |
| Derailing, dismissive | Ignorant | off-topic answer, ignores the question, shrugs it off |
| Self-centred | Ego-centric | turns it to oneself, "what about me", claims the spotlight |
| Confused | new (not in the original 13) | "what do you mean?", "why are you saying that?", "are you mad?" |

The other eight original attributes do not make T. Polite, Funny, Empathetic and Encouraging are positive. Aggressive, Judgmental, Disrespectful and Rude are attacks and belong to I and E.

## T′ (T-prime): the mark for the reaction
A message that shows one of the six tense signals after T is marked T′ with its kind: T′(upset), T′(irritated), T′(sarcasm), T′(dismissive), T′(self-centred), T′(confused). T′ repeats, comes strictly after T, can share a message with I, E or D, and never sits on the T message. Details and an example: `docs/MARKS_DEFINITIONS_v2_DRAFT.md`. In the engine, the tension layer's per-message tags are the machine side of T′.

## Both sides, action and reaction (2026-12-01)
The six tense attributes can show on the action message (the one marked T) and on the reaction message (marked T′). The action side also has seven cooling indicators measured against the sender's own baseline (TA-1 to TA-7). The exact indicator tables are in `docs/MARKS_DEFINITIONS_v2_DRAFT.md`, section T. The thresholds there are starting values, not tested.

## The rule
1. A message carries a tense signal when its wording shows one of the six above. The AI proposes the signal; a fixed rule decides T.
2. **T is the first message that carries a tense signal, or the message that set it off.** If the signal sits in a reply to another person, and that reply comes within 3 messages of the earlier message, T goes on the earlier message (the trigger), not on the reply.
3. **A visible reaction is required.** A message that might sting, with no change in the next reply, is not T.
4. **Intent does not matter.** A message can set someone off without meaning to.
5. T never shares a message with I or E, and the first T comes before the first I.
6. Sarcasm in friendly banter, where both sides keep joking and keep the same warm tone, is not a signal (see banter rule 7 in `docs/MARKS_DEFINITIONS_v2_DRAFT.md`).

## Where this lives
- Definitions: `docs/MARKS_DEFINITIONS_v2_DRAFT.md`, section T.
- Training Lab: the T question in Play mode and the help text on the rating screen.
- Engine (built, OFF by default; it stays OFF until it is measured on the 41 app chats and the 40 test chats):
  - The AI tension layer (`engine/server/ptb_app/tension_ai.py`): for every message, either side, a code TS-01 to TS-06 and a strength 1 to 3. Its tags are also the machine side of T-prime: `result["hermit"]["tension"]["T_react"]` is a list of `{n, kind}` (kind: upset, irritated, sarcasm, dismissive, self_centred, confused), only for messages after the T that was placed, empty when there is no T.
  - Word rules for the action indicators (`engine/server/ptb_app/felixa_fem/actions.py`, no model): TA-1 (less effort against the sender's own last 5 messages, or a curt word), TA-3 (distancing wording), TA-6 (a limit or a no, from FEM's refusal reading), TA-7 (a late reply, only with times), and TA-8 (a tense tag on a message that is not an attack). TA-2, TA-4 and TA-5 are not read. TA-1, TA-6 and TA-7 stand alone only when the next reply by someone else is not warm. All thresholds are untuned starting values. Result: `result["hermit"]["tension"]["actions"]`, a list of `{n, code, stands}`.
  - The rule (`engine/server/ptb_app/felixa_fem/tension.py`, no model): T is the earlier of the first action indicator that stands and the trigger of the first reaction (a tense tag in a message by person B puts T on the latest earlier message by a different person within 3 messages that is not an attack; with none, on B's own message). T never shares a message with I or E, stays before the first I, and the old T (first message at stage 1) stays when it is earlier or the order would break. No tag and no indicator, no new T. High Risk, Toxic, TEM and stages are not touched.
  - Setting: `engine.tension_layer` in the request, or `PTB_TENSION_LAYER=1` (`config.tension_layer`). Made-up test set and numbers: `engine/evals/tension/chats.json`, `engine/tests/eval_tension.py`.

## What is not proven
Everything here is the owner's definition plus supporting research (negative reciprocity, perception of ambiguous text, hostile attribution). No human has rated where T falls yet, and the six signals are not validated on game chat.
