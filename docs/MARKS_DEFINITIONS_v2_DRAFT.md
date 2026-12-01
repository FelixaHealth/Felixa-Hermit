# T, I, E, B and D: working definitions for training and the engine (DRAFT v2, 2026-11-30)

**Status: proposal for the owner.** The live task prompt (`accuracy/train_on_mac/marks_task.py`, `SYSTEM`) keeps its current words until these are confirmed. Changing them changes what a trained model learns, so every model, baseline and rater instruction that uses the old words must be re-run or labelled with the version it used. The examples are made up.

## Rules that apply to every mark
1. **A mark sits on one message.** It describes what that message does in the chat, not what the person is like.
2. **Use only what the chat shows.** No guessing about intent outside the text.
3. **Compare with the chat so far.** A message is cold, harsh or pushy relative to what the same people said before. The first message of a chat has no past, so it cannot be T.
4. **Choose the earliest message that passes the test.** If two neighbouring messages both pass, mark the first.
5. **Order.** First T, then first I, then first E, then B. T never shares a message with I or E. I and E may share one. I and E repeat while the chat goes back and forth (`I_more`, `E_more`). T and B are marked once.
6. **A missing mark is allowed.** A chat can have no T (it starts with an attack), no E (one side attacks and the other stops answering), or no B.
7. **Friendly banter has no marks, under three conditions.** The replies are reciprocal in the same light tone, the people show rapport (they know each other, they keep joining in), and the jabs aim at play or performance, not at a person's identity or traits. Nobody signals discomfort. If a condition fails, mark as usual. Hate wording and High Risk are never banter.

## T: tension (an action and a reaction; the mood cools, nobody is attacked yet)
**Owner additions, 2026-12-01:** T is also the moment when the next person may feel triggered, and it is read from both sides, the action and the reaction. The tense signals come from the original Felixa attributes (see `docs/TENSION_SIGNALS.md`).

**T is the first action-reaction pair where the mood cools.** The action is a message that cools the mood or sets the other person off. The reaction is a reply, within 3 messages by a different person, that shows a tense signal. **T is marked on the action message.** The reaction is marked T′ (see below). If there is a clear cooling action and no reaction yet, T stands on the action alone. If there is a reaction and the action looks neutral on the surface, T still goes on the action.

**Test:** did the warmth drop (action indicators), or does the next reply show a tense signal (reaction indicators), with no person attacked?

### Action indicators (what the T message does, measured against the sender's own baseline)
Baseline = that person's last 5 messages in this chat. The numbers below are starting values. They enter the algorithm when research and/or a practice test supports them (`docs/T_EVIDENCE.md`).
| Code | Indicator | Exact signs |
|---|---|---|
| TA-1 | Less effort | at most half the length of their usual message and at most 4 words, or only a curt word: ok, k, fine, sure, whatever, idc, hm, "if you say so" |
| TA-2 | Less warmth | greeting, thanks, name, emoji or affection that this person usually writes is missing |
| TA-3 | More distance | formal or cold wording: "as per my last message", "let's keep it professional", first name where there was a pet name, "I need some space", "just friends" |
| TA-4 | Withheld engagement | a direct question is not answered, the subject changes, no question comes back, or the answer is vague or non-committal (maybe, we'll see) |
| TA-5 | Flat or negative evaluation, no person attacked | "it's fine", "not my problem", a dig that names no one |
| TA-6 | A limit or a no after a warm stretch | "not now", "I can't", "please stop asking" (a refusal is not an attack) |
| TA-7 | A late reply | at least 3 times their usual gap, when the chat has times |
| TA-8 | A tense attribute on the sender | the sender's own message carries Sarcasm, Agitated, Ignorant (dismissive, off-topic), Ego-centric or Neurotic wording, but is not an attack on a person |

### Reaction indicators (what the reply shows, by a different person, within 3 messages after the action)
Each reaction carries one kind (the T′ kind) and can also show the behaviour signs below.
| Kind | Original attribute | Exact signs |
|---|---|---|
| upset | Neurotic | hurt, worry, spiralling or self-blaming wording, over-apologising, "I always mess up" |
| irritated | Agitated | sharp short reply, capitals, runs of ! or ?, "whatever", "seriously?" |
| sarcasm | Sarcasm | veiled dig, sulky agreement, "sure, if you say so", agreement with a negative tone |
| dismissive | Ignorant | off-topic answer, ignores the question, shrugs it off |
| self_centred | Ego-centric | turns it to oneself, "what about me", claims the spotlight |
| confused | (new) | "what do you mean?", "why are you saying that?", "are you mad?" |
Behaviour signs that support any kind: a shorter or flatter reply than their baseline, a defensive explanation, a question about tone, a long silence.

### Attributes present on both sides
The same six tense attributes (Neurotic, Agitated, Sarcasm, Ignorant, Ego-centric, confused) can appear on the action side (TA-8) and on the reaction side (the T′ kind). Mark what each message shows. A pair can show a different attribute on each side: a sarcastic action met by a confused reaction.

### Rules
1. The first action-reaction pair that passes the test sets T. Rule 4 (the earliest message that passes) applies.
2. A visible indicator is required. A message that might sting, with no action indicator and no reaction, is not T.
3. Intent does not matter. A message can set someone off without meaning to.
4. A person who is always terse does not trigger TA-1 by being terse. The drop is measured against their own baseline.
5. Friendly banter, with both sides in the same warm tone, has no indicators.
6. The first message of the chat has no baseline, so it can carry only TA-6 or TA-8, not TA-1 to TA-5 or TA-7.
7. Not T: a polite disagreement, one "ok" in a fast chat when the reply stays warm, logistics ("on my way"), a polite close ("talk later"), or an attack (that is I).

### Examples
- `1 Ann: did you read my draft? 2 Bob: yes. 3 Ann: and? 4 Bob: it's fine. 5 Ann: fine?? ok.` T is message 4 (TA-1 and TA-5). T′(confused) and T′(irritated) are on message 5.
- `1 Sam: can you send the files today? 2 Alex: sure 3 Sam: great, thanks 4 Alex: I told you I'm busy. 5 Sam: it's the third time I'm asking.` T is message 4 (TA-6, a limit). T′(irritated) is message 5.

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

## How to confirm them before changing the prompt
- **Research:** every indicator needs a source that supports it. `docs/T_EVIDENCE.md` lists what is confirmed and what is not.
- **Practice:** run the engine on chats whose expected result is known by construction (made-up chats with a known T or none), measure hits and false alarms for each indicator, then look at a real chat.
- Keep the version number with every definition and every result.
