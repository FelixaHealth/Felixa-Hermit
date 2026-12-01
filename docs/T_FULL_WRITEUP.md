# T, Tension: the full write-up (owner-confirmed 2026-12-01)

For the Escalation article and for the Hermit app and engine. Drafts until the owner finishes validating them. Companion files: `docs/MARKS_DEFINITIONS_v2_DRAFT.md` (all marks), `docs/TENSION_SIGNALS.md`, `docs/PATTERNS_TIEB.md`.

## 1. What T is
Tension is the first moment a conversation turns cold, or turns tense for the next person, before anyone is attacked. Felixa reads it as an action and a reaction. **T is the first action-reaction pair where the mood cools.** The action is a message that cools the mood or sets the other person off. The reaction is a reply, within 3 messages by a different person, that shows a tense signal. **T is marked on the action message.** The reaction is marked T′.

Two cases follow. A clear cooling action with no reaction yet stands as T on its own. A reply that shows a reaction to a message that looks neutral on the surface puts T on that earlier message, because that message set it off. The sender's intent does not matter: a message can trigger someone without meaning to.

## 2. What the mood cools means (the action side)
A message is colder than the exchange before it, in a way a reader can point to, measured against the sender's own last 5 messages in this chat. The numbers are starting values to tune on human labels. They are not tested.

| Code | Indicator | Exact signs |
|---|---|---|
| TA-1 | Less effort | at most half their usual length and at most 4 words, or only a curt word: ok, k, fine, sure, whatever, idc, hm, "if you say so" |
| TA-2 | Less warmth | the greeting, thanks, name, emoji or affection they usually write is missing |
| TA-3 | More distance | formal or cold wording: "as per my last message", "let's keep it professional", a first name where there was a pet name, "I need some space", "just friends" |
| TA-4 | Withheld engagement | a direct question goes unanswered, the subject changes, no question comes back, or the answer is vague or non-committal (maybe, we'll see) |
| TA-5 | Flat or negative evaluation | "it's fine", "not my problem", a dig that names no person |
| TA-6 | A limit or a no after a warm stretch | "not now", "I can't", "please stop asking" (a refusal is not an attack) |
| TA-7 | A late reply | at least 3 times their usual gap, when the chat has times |
| TA-8 | A tense attribute on the sender | their own message carries Sarcasm, Agitated, Ignorant, Ego-centric or Neurotic wording, without attacking a person |

## 3. What the reaction looks like (the reaction side, marked T′)
Each reaction carries one kind. The kinds come from the original Felixa attributes, plus one new kind.

| Kind | Original attribute | Exact signs |
|---|---|---|
| upset | Neurotic | hurt, worry, spiralling or self-blaming wording, over-apologising, "I always mess up" |
| irritated | Agitated | sharp short reply, capitals, runs of ! or ?, "whatever", "seriously?" |
| sarcasm | Sarcasm | veiled dig, sulky agreement, "sure, if you say so", agreement with a negative tone |
| dismissive | Ignorant | off-topic answer, ignores the question, shrugs it off |
| self_centred | Ego-centric | turns it to oneself, "what about me", claims the spotlight |
| confused | new | "what do you mean?", "why are you saying that?", "are you mad?" |

Behaviour that supports any kind: a shorter or flatter reply than their baseline, a defensive explanation, a question about tone, a long silence.

**Both sides can carry the same attributes.** A sarcastic action can meet a confused reaction. Each message is marked for what it shows. T′ repeats, also after someone tries to calm things and is still triggered. It can share a message with I, E or D, never with T, and it never appears without a T before it.

## 4. Rules
1. The first action-reaction pair that passes the test sets T. T happens once and comes before the first I. T never shares a message with I or E.
2. A visible indicator is required, either on the action side or in the reaction. A message that might sting, with no indicator and no reaction, is not T.
3. A person who is always terse is not cooling by being terse. The drop is measured against their own baseline.
4. Friendly banter, where both sides keep the same warm tone and keep joining in, has no indicators.
5. The first message of a chat has no baseline. Only TA-6 and TA-8 can apply to it.
6. Not T: a polite disagreement, one "ok" in a fast chat when the reply stays warm, logistics ("on my way"), a polite close ("talk later"), or an attack. An attack is I.

## 5. Examples
- `1 Ann: did you read my draft? 2 Bob: yes. 3 Ann: and? 4 Bob: it's fine. 5 Ann: fine?? ok. 6 Bob: sorry, I'm just tired. 7 Ann: whatever. 8 Ann: you never really read it.` T is message 4 (TA-1 and TA-5). T′(confused) and T′(irritated) are on message 5. D is message 6. T′(irritated) is message 7. I is message 8.
- `1 Sam: can you send the files today? 2 Alex: sure 3 Sam: great, thanks 4 Alex: I told you I'm busy. 5 Sam: it's the third time I'm asking.` T is message 4 (TA-6). T′(irritated) is message 5.

## 6. How T relates to the patterns
A pattern is a named route through the chat, and T is often where that route begins. In pressure after a refusal, the no is T. In ultimatum, the refusal of the demand is T. T does not cause the pattern. A pattern is named when its steps show up in order, whether or not a T was marked. Some patterns start at I (hitting back round after round, many messages on one person, criticism then contempt), so a chat can have no T. Some stay at T (pursue and withdraw, push and pull, mixed signals, an ignored member). 12 of the 39 patterns have a step for each of T, I and E, and 5 carry no mark in their own steps.

## 7. How Hermit reads T today, and what is planned
- **Today:** the engine gives each message a stage S0 to S4 from fixed rules over the AI's per-message tags. T is the first message at stage 1. The word rules read one message at a time: a curt reply of two words or fewer, distance phrases, non-committal words, and agitation. There is no comparison with the sender's own baseline, and nothing reads the next person's reaction.
- **Planned (built behind a switch that stays OFF until measured):** a tension layer in the Hermit reader that tags each message with the six tense attributes, code rules for the cooling indicators that code can read (TA-1, TA-3, TA-7 and the limit TA-6), and a rule that places T on the action message. The Teach module marks T and T′ by hand, and the same marks feed training.

## 8. Evidence behind it (excerpts, mostly couples and online-conversation research)
- Negative behaviour raises the chance the other person returns it (negative reciprocity, Gottman 1979), and perceiving a partner's negative emotion predicted retaliation in a lab study (Communications Psychology 2024).
- Reactions depend on how a message is read. People who read ambiguous behaviour as hostile react more aggressively (hostile attribution bias, a review of 25 adult studies), and a bare "K." in a text is read as negative.
- Early signs of a conversation going wrong are real but weak: in Conversations Gone Awry, humans guessed the derailing conversation 72% of the time and the model 65%.
- Withdrawal during conflict predicts falling satisfaction, and stonewalling usually follows contempt.

## 9. What is not proven
- No human has rated where T falls. Every accuracy number so far comes from made-up chats or Claude's own labels, so Claude's scores are consistency, not accuracy.
- The thresholds in section 2 are untuned starting values.
- The six tense kinds are not validated on game chat.
- The claim that each step makes the next more likely is a hypothesis, not a finding. Say "tends to be followed by".
