# T, Tension: the full write-up (owner-confirmed 2026-12-01)

For the Escalation article and for the Hermit app and engine. Drafts until the owner finishes validating them. Companion files: `docs/MARKS_DEFINITIONS_v2_DRAFT.md` (all marks), `docs/TENSION_SIGNALS.md`, `docs/PATTERNS_TIEB.md`.

## 1. What T is
Tension is the first moment a conversation turns cold, or turns tense for the next person, before anyone is attacked. Felixa reads it as an action and a reaction. **T is the first action-reaction pair where the mood cools.** The action is a message that cools the mood or sets the other person off. The reaction is a reply, within 3 messages by a different person, that shows a tense signal. **T is marked on the action message.** The reaction is marked T′.

Two cases follow. A clear cooling action with no reaction yet stands as T on its own. A reply that shows a reaction to a message that looks neutral on the surface puts T on that earlier message, because that message set it off. The sender's intent does not matter: a message can trigger someone without meaning to.

## 2. What the mood cools means (the action side)
A message is colder than the exchange before it, in a way a reader can point to, measured against the sender's own last 5 messages in this chat. The numbers are starting values. They are not confirmed: each needs research support and a test in practice (`docs/T_EVIDENCE.md`).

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

### More indicators of a cooling mood (proposed, 2026-12-01)
Beyond TA-1 to TA-8, the owner asked for more, spam included. They are in `docs/T_PROMPT_SPEC.md` section 3b with exact tests, who reads them (code or AI), and cautions. In short:
- **Volume and rhythm:** flooding (3 or more messages in a row by one sender within 10 minutes), repetition or spam (the same text twice or more), check-in pings ("??", "hello?", "you there?"), mass mentions (@everyone, ping spam).
- **Deflection forms:** a link or forward with no comment, a boilerplate or auto-reply, an emoji or sticker in place of words, laughter after a complaint.
- **Form shifts:** added full stops or ellipses ("Fine.", "ok..."), lower case turning formal, "we" turning into "you" or "I", the name or pet name dropping.
- **Withdrawal:** read without reply, leaving or muting, deleting a message, a long silence inside the same exchange.
- **Other:** a channel shift to avoid ("let's talk by phone"), pulling in a third party, a unilateral close ("do what you want"), and two trends: fewer questions over 3 exchanges, and fewer conversations started.
Spam that follows a clear no is pressure after a refusal (I), not T. Delays are measured inside one exchange and skip sleeping hours only while no tension is present.

**The tense attributes are indicators of T on both sides.** Owner-confirmed: upset, irritated, passive-aggressive or sarcastic, dismissive, self-centred and confused count as an action indicator when the sender writes them without attacking a person, and as a T′ when a reply shows them. A passive-aggressive tone or attempt has 11 exact signs from the engine's family D, listed in the spec section 4a (agreement with a negative tone, announced minimal compliance, a martyr reminder, indirect blame through "if someone had...", strategic ambiguity, a hint of payback, praise that warns of withdrawal, humour used to push past a no, passive resistance after a decision, selective non-cooperation, weaponised incompetence).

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
- **Built in draft, OFF until measured:** a tension layer in the Hermit reader that tags each message with the six tense attributes, code rules for the cooling indicators that code can read (TA-1, TA-3, TA-7 and the limit TA-6), and a rule that places T on the action message. The Teach module marks T and T′ by hand, and the same marks feed training.

## 8. Evidence behind it (excerpts, mostly couples and online-conversation research)
- Negative behaviour raises the chance the other person returns it (negative reciprocity, Gottman 1979), and perceiving a partner's negative emotion predicted retaliation in a lab study (Communications Psychology 2024).
- Reactions depend on how a message is read. People who read ambiguous behaviour as hostile react more aggressively (hostile attribution bias, a review of 25 adult studies), and a bare "K." in a text is read as negative.
- Early signs of a conversation going wrong are real but weak: in Conversations Gone Awry, a model forecast the derailing conversation 65% of the time from the first two comments.
- Withdrawal during conflict predicts falling satisfaction, and stonewalling usually follows contempt.

## 8b. What a first real chat showed
The unfinished tension layer was read on a real 800-message chat spanning four years. It placed a T in 75 of 145 exchanges and tagged 146 reactions, which looks like over-calling. The first T was a false one: a reply 7.5 hours later, across a night, fired the late-reply rule. So delays must be measured inside one exchange and skip sleeping hours only while no tension is present (a long silence after tension is withdrawal and counts), and T must rest on the strength of an indicator, not on its mere presence. The strongest patterns in that chat were pressure after a refusal and asking on after a clear step back, and a final check dropped three weaker ones. This is a first look, not a measurement.

## 9. What is not proven
- Nothing here is fully confirmed yet. Every figure so far comes from made-up chats or from Claude's own reading, so Claude's scores show consistency, not accuracy. Each indicator still needs support from research and a test in practice (`docs/T_EVIDENCE.md`).
- The thresholds in section 2 and the extra indicators are untuned starting values and proposals.
- The six tense kinds are not validated on game chat.
- The claim that each step makes the next more likely is a hypothesis, not a finding. Say "tends to be followed by".
