# T, I, E, B and D: working definitions for training and rating (DRAFT v2, 2026-11-30)

**Status: proposal for the owner.** The live task prompt (`accuracy/train_on_mac/marks_task.py`, `SYSTEM`) keeps its current words until these are confirmed. Changing them changes what a trained model learns, so every model, baseline and rater instruction that uses the old words must be re-run or labelled with the version it used. The examples are made up.

## Rules that apply to every mark
1. **A mark sits on one message.** It describes what that message does in the chat, not what the person is like.
2. **Use only what the chat shows.** No guessing about intent outside the text.
3. **Compare with the chat so far.** A message is cold, harsh or pushy relative to what the same people said before. The first message of a chat has no past, so it cannot be T.
4. **Choose the earliest message that passes the test.** If two neighbouring messages both pass, mark the first.
5. **Order.** First T, then first I, then first E, then B. T never shares a message with I or E. I and E may share one. I and E repeat while the chat goes back and forth (`I_more`, `E_more`). T and B are marked once.
6. **A missing mark is allowed.** A chat can have no T (it starts with an attack), no E (one side attacks and the other stops answering), or no B.
7. **Friendly banter has no marks, under three conditions.** The replies are reciprocal in the same light tone, the people show rapport (they know each other, they keep joining in), and the jabs aim at play or performance, not at a person's identity or traits. Nobody signals discomfort. If a condition fails, mark as usual. Hate wording and High Risk are never banter.

## T: tension (the mood cools, or the next person is likely to be triggered; nobody is attacked yet)
**Owner additions, 2026-12-01:** T is also the moment when the next person may feel triggered. The first draft only covered the cooling. T now has two faces and one test. The owner confirmed the tense signals that count as a reaction, taken from the original Felixa attributes: upset or anxious (Neurotic), irritated (Agitated), passive-aggressive tone or attempt (Sarcasm), derailing or dismissive (Ignorant), self-centred (Ego-centric), and confused. See `docs/TENSION_SIGNALS.md`.
- **Test:** did the warmth drop, with no person attacked, or did this message plausibly land badly with the next person, and does their reply show it?
- **Counts (cooling):** a no or a limit; a short, flat reply after warmer ones; sarcasm that targets nobody; a deflection or an unanswered question; a complaint about the process ("this is the third reminder").
- **Counts (trigger):** a message the next person plausibly takes badly, shown by the reply that follows: a shorter or flatter answer, a defensive explanation, sarcasm, a question about tone ("are you mad?"), a long silence. Mark the earlier message, the one that set it off, not the reply. Rule 4 (earliest message that passes) applies.
- **Intent does not matter.** A message can trigger the next person without meaning to. Mark what the chat shows, not what the sender intended.
- **A visible reaction is required.** "May feel triggered" is internal, and people differ in what they read as hostile. Without a change in the next reply, the message is not T, however it might feel.
- **Does not count:** a polite disagreement; one "ok" in a fast chat when the next reply stays warm; an attack (that is I); the first message of the chat (no past to compare with).
- **Example (continued):** `1 Sam: can you send the files today? 2 Alex: sure 3 Sam: great, thanks 4 Alex: I told you I'm busy. 5 Sam: it's the third time I'm asking.` T is message 4 (a limit, nobody attacked yet). A second example: `1 Ann: did you read my draft? 2 Bob: yes. 3 Ann: and? 4 Bob: it's fine. 5 Ann: fine?? ok.` T is message 4: it lands badly with Ann and message 5 shows it.

## T′ (T-prime): the tense reaction after T (owner addition, 2026-12-01)
- **What it is:** a message that shows a tense signal after T. It is the visible reaction, or the tension continuing. It is marked with its kind: T′(upset), T′(irritated), T′(sarcasm), T′(dismissive), T′(self-centred), T′(confused). The kinds are the six tense signals in `docs/TENSION_SIGNALS.md` (from the original Felixa attributes Neurotic, Agitated, Sarcasm, Ignorant, Ego-centric, plus confused).
- **Test:** does this message show a tense signal in reaction to the trigger, or while the tension is still there?
- **Rules:**
  1. T′ comes strictly after T. The first T′ is normally the reply that proves T, within 3 messages of the trigger. Without a T there is no T′: the first message that shows a tense signal becomes T itself.
  2. T′ repeats. Later T′ marks show the tension continuing, also after a calming step (D) when the person is still triggered ("fine, sorry, whatever").
  3. One kind per T′. If a message shows two signals, mark the clearer one.
  4. A message can carry T′ together with I, E or D: a sarcastic dig is I and T′(sarcasm); "ok, sorry, whatever" is D and T′(irritated). T′ never sits on the T message.
  5. T′ does not change the stage or the level by itself. It is evidence that T was real.
- **Example (continued from T):** `1 Ann: did you read my draft? 2 Bob: yes. 3 Ann: and? 4 Bob: it's fine. 5 Ann: fine?? ok. 6 Bob: sorry, I'm just tired. 7 Ann: whatever. 8 Ann: you never really read it.` T is message 4. T′(confused) or T′(irritated) is message 5. D is message 6. T′(irritated) is message 7. I is message 8.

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
| T or I? | No person is targeted: T. A message that only might trigger someone, with no visible reaction: no mark. A person is targeted or pressured against a clear no: I. |
| I or E? | The first push or attack is I. The first hit-back or raise after it is E. One message may carry both when it attacks and raises at once. |
| E or B? | E is a fight that continues. B is the moment it can no longer work. |
| Banter or I? | Both sides stay warm and laugh: no marks. Someone signals discomfort or stops joining in: T or I on the next message. |
| Silence | Silence after a fight can be B. Silence with no fight before it is T at most. |
| Quoted or reported speech | Mark the message that says it, not the quoted words. |

## Evidence check of the five open questions (2026-11-30)
Sources were read as abstracts and excerpts, not full papers. Most of the pressure and silence research comes from couples and sexual-coercion studies, so applying it to game or work chat is an extrapolation.

1. **Asking again after a clear no counts as I.** Post-refusal sexual persistence research defines the act by the refusal that came first (Struckman-Johnson et al. 2003: 78% of women and 58% of men reported being subjected to it). Interview work labels asking over and over as "neutral verbal pressure" (Livingston et al. 2004), and a public health guide lists being worn down by repeated asking as coercion (womenshealth.gov). Definitions vary between studies, so the rule keeps two conditions: the no is clear and the asking continues. One polite repeat that adds new information (a work reminder) stays unmarked.
2. **A chat may start at I with no T.** Conversations Gone Awry (Zhang et al. 2018) chose conversations that start civil, so it cannot say how often chats start hostile. It does show early signs are weak: humans guessed which conversation would derail 72% of the time and the model 65%. A study of Twitter conversations found toxic replies come more often from users with no connection to the poster, which fits attacks with no earlier tension. T stays optional.
3. **Silence counts as B after hostility, not alone.** Stonewalling is usually a reaction to contempt (Gottman), and withdrawal during conflict predicts falling satisfaction (a meta-analysis by Woodin 2011, as cited by Prager et al. 2019). The silent treatment harms belonging and self-esteem (Williams et al. 1998). Withdrawal is not always harmful: a study of 515 couples found the demand/withdraw pattern protected satisfaction in disadvantaged couples. In a chat, silence may also mean someone is offline. Silence with no fight before it stays T at most.
4. **Banter among friends is banter, with conditions.** Players describe friendly trash talk as reciprocal, built on rapport and about play, and they call it toxic when it targets personal traits (an esport study of 591 players). Playing with friends lowers hostility, and a guest changes it (Meriläinen & Ruotsalainen 2024). Students describe a fine line between banter and bullying. Players who rationalise toxicity also perceive less of it (CHI 2021), so a person's own "it's banter" is a weak guide. Rule 7 now carries the three conditions.
5. **The pattern table follows these definitions.** `docs/PATTERNS_TIEB.md` was rebuilt on 2026-11-30 with the same strict reading. The Gottman sequence (criticism, then contempt, then withdrawal) matches pattern 24, where the member who goes quiet is B.

## How to test them before changing the prompt
- Have 3 raters mark 20 chats using only this page. Where raters disagree, tighten the wording.
- Measure agreement between raters first. Compare the AI after that.
- Keep the version number with every label.
