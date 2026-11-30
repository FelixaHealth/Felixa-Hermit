# T, I, E, B and D: working definitions for training and rating (DRAFT v2, 2026-11-30)

**Status: proposal for the owner.** The live task prompt (`accuracy/train_on_mac/marks_task.py`, `SYSTEM`) keeps its current words until these are confirmed. Changing them changes what a trained model learns, so every model, baseline and rater instruction that uses the old words must be re-run or labelled with the version it used. The examples are made up.

## Rules that apply to every mark
1. **A mark sits on one message.** It describes what that message does in the chat, not what the person is like.
2. **Use only what the chat shows.** No guessing about intent outside the text.
3. **Compare with the chat so far.** A message is cold, harsh or pushy relative to what the same people said before. The first message of a chat has no past, so it cannot be T.
4. **Choose the earliest message that passes the test.** If two neighbouring messages both pass, mark the first.
5. **Order.** First T, then first I, then first E, then B. T never shares a message with I or E. I and E may share one. I and E repeat while the chat goes back and forth (`I_more`, `E_more`). T and B are marked once.
6. **A missing mark is allowed.** A chat can have no T (it starts with an attack), no E (one side attacks and the other stops answering), or no B.
7. **Friendly banter has no marks.** If both sides reply in the same warm tone and nobody signals a problem, nothing is marked, even when the words sound rough.

## T: tension (the mood cools, nobody is attacked)
- **Test:** did the warmth drop, with no person being targeted?
- **Counts:** a no or a limit; a short, flat reply after warmer ones; sarcasm that targets nobody; a deflection or an unanswered question; a complaint about the process ("this is the third reminder").
- **Does not count:** a polite disagreement; one "ok" in a fast chat; an attack (that is I); the first message of the chat.
- **Example:** `1 Sam: can you send the files today? 2 Alex: sure 3 Sam: great, thanks 4 Alex: I told you I'm busy. 5 Sam: it's the third time I'm asking.` T is message 4 (a limit, nobody attacked yet).

## I: incident (a person becomes the target)
- **Test:** is a person now blamed, belittled, pressured against a clear no, or threatened?
- **Counts:** an insult or blame aimed at a person; criticism of the person and not the task; asking again right after a clear no; going past a stated limit; a threat or an if-then demand.
- **Does not count:** a request after a soft maybe; criticism of the work only; a sarcastic joke both sides laugh at.
- **Example (continued):** `6 Alex: you always do this, you never listen.` I is message 6. If message 5 already pressures Alex after a clear no in message 4, I is message 5.

## E: escalation point (it gets worse and goes two ways, or widens)
- **Test:** after I, does the other side hit back, does the attacker raise the intensity, or do others join in?
- **Counts:** hitting back; a harder or bigger message than the I; a bigger threat; more people joining against one person; a message that sets the tone for the fight to continue.
- **Does not count:** a repeat at the same level with nothing added; a sorry (that is D); going quiet (that may be B).
- **Example (continued):** `7 Sam: wow, no wonder everyone leaves you on read. 8 Alex: at least I'm not a pushover.` E is message 7 or 8. Mark the first message that raises it: 7.

## B: breakdown (the exchange stops working)
- **Test:** could this chat still be a working exchange after this message?
- **Counts:** open abuse or hate; one side leaving, muting or going silent after a fight; an ultimatum that ends the exchange; others piling on until the target stops answering.
- **Does not count:** one person quietly going quiet with no fight before it; a polite goodbye.
- **Example (continued):** `9 Alex: I'm done. (leaves the group)` B is message 9.

## D: de-escalation (someone tries to calm it)
- **Test:** does the message lower the temperature or offer a way forward?
- **Counts:** a sorry; backing down; asking to stop; suggesting a break; a fair offer; kindness in reply to hostility.
- **Note:** D does not reset the marks. If the fight resumes, mark I or E again with `I_more` and `E_more`.

## Common mix-ups and the rule that settles them
| Mix-up | Rule |
|---|---|
| T or I? | No person is targeted: T. A person is targeted or pressured against a clear no: I. |
| I or E? | The first push or attack is I. The first hit-back or raise after it is E. One message may carry both when it attacks and raises at once. |
| E or B? | E is a fight that continues. B is the moment it can no longer work. |
| Banter or I? | Both sides stay warm and laugh: no marks. Someone signals discomfort or stops joining in: T or I on the next message. |
| Silence | Silence after a fight can be B. Silence with no fight before it is T at most. |
| Quoted or reported speech | Mark the message that says it, not the quoted words. |

## Open questions for the owner
1. Does asking again after a clear no count as I? The draft says yes when the no was clear, in line with the decision that pressure after a refusal is Toxic S3.
2. May a chat start at I with no T? The draft says yes.
3. Does silence alone ever count as B? The draft says only after a fight.
4. In games, does rough talk between friends who keep laughing count as banter? The draft says yes. Confirm for each game and community.
5. Confirm or correct `docs/PATTERNS_TIEB.md` against these definitions.

## How to test them before changing the prompt
- Have 3 raters mark 20 chats using only this page. Where raters disagree, tighten the wording.
- Measure agreement between raters first. Compare the AI after that.
- Keep the version number with every label.
