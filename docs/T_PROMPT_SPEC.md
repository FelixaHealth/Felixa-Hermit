# T (Tension): prompt-ready specification (owner-confirmed 2026-12-01)

Use this text as the source for the AI reader prompt, and the code rules. It is one self-contained spec. Everything marked UNTUNED is a starting value. Nothing here counts as confirmed until it is supported by research and tested in practice: `docs/T_EVIDENCE.md` lists, for every indicator, what is confirmed and what is not. Companion files: `docs/MARKS_DEFINITIONS_v2_DRAFT.md`, `docs/TENSION_SIGNALS.md`, `docs/T_FULL_WRITEUP.md`, `docs/PATTERNS_TIEB.md`.

## 1. Definitions
- **T (tension)** is the first action-reaction pair where the mood cools and nobody is attacked yet.
  - The **action** is a message that cools the mood or sets the other person off. **T is marked on the action message.**
  - The **reaction** is a reply by a different person, within 3 messages after the action, that shows a tense signal. The reaction is marked **T-prime (T′)**.
- A clear cooling action with no reaction yet stands as T alone. A reaction to an action that looks neutral on the surface puts T on that action. Intent never matters: a message can trigger someone without meaning to. Mark what the wording shows.
- **T′ (T-prime)** is a message that shows a tense signal after T: the visible reaction, or the tension continuing. It carries one kind (section 4). T′ repeats, also after a calming step (D) when the person is still triggered.
- **Not T:** an attack on a person (that is I), a polite disagreement, one "ok" in a fast chat when the reply stays warm, logistics ("on my way", "5 min"), a polite close ("talk later"), friendly banter, the first message of a chat unless TA-6 or TA-8 applies.

## 2. Decision procedure (apply in this order)
1. Read the chat in order. For each message note the sender and, if there are times, the gap since the previous message.
2. For each message, compute the **baseline** of its sender: that person's last 5 messages in this chat (median length in words, usual gap, usual greeting, thanks, name, emoji). A message with fewer than 2 earlier messages by its sender has no baseline.
3. Tag each message with the **action indicators** it shows (section 3) and with the **tense attributes** it shows (section 4). Both sides can carry both. A message that attacks a person is not a T candidate: it is an incident (I).
4. Find the first message A that has at least one action indicator, and the first message R by a different person within 3 messages after some message that shows a tense attribute.
5. **T = the earlier of A and the trigger of R.** The trigger of R is the latest earlier message by a different person, within 3 messages before R, that is not an attack. If there is none, the trigger is R itself.
6. Apply the guards (section 5). If a guard fails, there is no T from this pair; look at the next pair.
7. T must come before the first I and never share a message with I or E. If placing T would break that order, keep the earlier T the engine already had, or leave T empty.
8. After T, mark every message that shows a tense attribute as **T′** with its kind (section 4). A T′ must be strictly after T, never on the T message, and can share a message with I, E or D.
9. With no visible indicator on the action side and no reaction, there is no T. A message that might sting, with no change in the next reply, is not T.

## 3. Action indicators (what the T message does), measured against the sender's own baseline
| Code | Indicator | Exact test (numbers are UNTUNED) |
|---|---|---|
| TA-1 | Less effort | at most half the sender's median length AND at most 4 words; or only a curt word: ok, okay, k, kk, fine, sure, whatever, idc, hm, mhm, yep, nope, "if you say so" |
| TA-2 | Less warmth | the greeting, thanks, name, emoji or affection that this sender usually writes is missing |
| TA-3 | More distance | formal or cold wording: "as per my last message", "let's keep it professional", "noted", a first name where there was a pet name; or distance phrases: "I need some space", "need time", "just friends", "slow down" |
| TA-4 | Withheld engagement | a direct question goes unanswered, the subject changes, no question comes back, or the answer is vague or non-committal: maybe, we'll see, not sure yet |
| TA-5 | Flat or negative evaluation | "it's fine", "not my problem", a dig that names no person |
| TA-6 | A limit or a no after a warm stretch | "not now", "I can't", "please stop asking" (a refusal is not an attack) |
| TA-7 | A late reply | at least 3 times the sender's usual gap, only when the chat has times; measured inside one exchange. A gap that crosses the sender's usual sleeping hours is ignored when no tension is present in the exchange. When tension is already present (an earlier T, tense attribute or reaction in this exchange), a long gap counts as withdrawal, whatever the hour |
| TA-8 | A tense attribute on the sender (owner-confirmed: the tense attributes are indicators of T on the action side, as well as the reaction side) | the sender's own message carries any of the six tense attributes of section 4 (upset, irritated, passive-aggressive or sarcastic, dismissive, self-centred, confused) without attacking a person. A passive-aggressive tone or attempt counts on its own, with the exact signs in section 4a |
Code can read TA-1, TA-3 (phrase lists), TA-6 and TA-7 with fixed rules. TA-2, TA-4, TA-5 and TA-8 need the AI.

## 3b. Proposed additional action indicators (NOT yet confirmed by the owner; thresholds UNTUNED)
Same rules as section 3: each is measured against the sender's own baseline and the 3-message reaction window, and none applies to an attack (an attack is I). "Code" means a fixed rule can read it; "AI" means the reader must judge it. Spam-like behaviour that follows a clear no is **pressure after a refusal** (an incident, I), not T.
| Code | Indicator | Exact test | Read by | Caution |
|---|---|---|---|---|
| TA-9 | Flooding | 3 or more messages in a row by the same sender within 10 minutes, with no reply between | code | normal when telling a story; stronger when the previous message got no reply |
| TA-10 | Repetition (spam) | the same or near-identical text sent 2 or more times with no new content (3 or more is strong) | code | in games this is chat spam; after a clear no it is I |
| TA-11 | Check-in pings | "??", "hello?", "you there?", "answer me", "did you see my message" after an unanswered message | code (reuse `warmth.checkin`) | one polite nudge is not T |
| TA-12 | Mass mention or broadcast | @everyone, @here, or tagging many people to pull attention in a one-to-one problem | code | in games: ping spam |
| TA-13 | Link or forward dump | a link, meme, image or forward with no comment, in answer to a personal question | AI | sharing is normal when it was asked for |
| TA-14 | Template or boilerplate reply | a stock phrase or copy-paste in place of engaging: "noted", "thanks for your message", an auto-reply | AI | office chat uses templates |
| TA-15 | Punctuation or capitalisation shift | adds full stops or ellipses where the sender did not ("Fine.", "k.", "ok..."); switches from lower case to formal sentences, or the reverse | code | against the sender's own style only |
| TA-16 | Emoji or sticker substitution | a thumbs-up, 🙂, 😐, 🙄, 😒 or a sticker or GIF replaces words, or is the only reply to a long or personal message | code (emoji-only) / AI | some people always reply with emoji |
| TA-17 | Laughter mismatch | "lol" or "haha" in answer to a complaint or a worry | AI | friendly banter is excluded |
| TA-18 | Address shift | "we/us" becomes "you/I"; the name or pet name stops; impersonal wording ("per", "as stated") | AI | |
| TA-19 | Channel shift to avoid | "let's talk by phone", "I'll tell you later", "email me" in answer to a text issue | AI | often legitimate; needs the cooling cues around it |
| TA-20 | Withdrawal signs | read without reply (when read receipts exist); leaves or mutes the chat; deletes or unsends a message; silence of at least 3 times the usual gap within the same exchange | code | a sleeping gap counts only when no tension is already present (see the baseline note below) |
| TA-21 | Third-party pull | tags or forwards to a manager, friend or moderator; "I'll ask X" | AI | may be I or E when it targets a person |
| TA-22 | Unilateral closing | "anyway", "moving on", "do what you want", "decide yourself", announcing a decision without asking | AI | |
| TA-23 | Reduced reciprocity | for 3 or more exchanges in a row the sender stops asking questions or returning updates | code | a trend over messages, not one message |
| TA-24 | Initiative drop | the sender stops starting conversations that they used to start | code | a trend across the chat |
**Baseline note for delays (TA-7 and TA-20).** Measure a gap against the sender's usual gap inside the same exchange, never across a long break (for example more than 3 hours between exchanges). While no tension is present, ignore gaps that cross the sender's usual sleeping hours (for example 23:00 to 07:00 in the chat's own time): in a first real chat that spans years, a reply 7 hours later after midnight was wrongly flagged as a late reply. When tension is already present in the exchange (an earlier T, a tense attribute or a reaction), do not apply the sleeping-hours exception: a long silence after tension is withdrawal and counts, whatever the hour.
**How the new indicators join the decision procedure.** They are action indicators like TA-1 to TA-8: any one, on its own, is enough for T only when the next reply by someone else is not warm, or when a tense reaction follows. Two or more together in the same message raise the strength, not the number of Ts. They never create a T on the first message of a chat except TA-9, TA-10 and TA-12 (those need no baseline).

## 4. Tense attributes (the six kinds). The same kinds appear on the action side (TA-8) and the reaction side (T′)
Five come from the original Felixa attribute list (13 attributes in `felixa_classifier_v41.py`: Polite, Funny, Empathetic, Encouraging; Ignorant, Ego-centric, Neurotic; Sarcasm, Agitated; Aggressive, Judgmental, Disrespectful, Rude). The positive four never make T. The high four (Aggressive, Judgmental, Disrespectful, Rude) are attacks and belong to I and E. One kind is new.
| Code | Kind (T′ value) | Original attribute | Exact signs |
|---|---|---|---|
| TS-01 | upset | Neurotic | hurt, worry, spiralling or self-blaming wording, over-apologising, "I always mess up", "never mind, forget it" |
| TS-02 | irritated | Agitated | sharp short reply, capitals words, runs of ! or ?, "whatever", "seriously?", "again?" |
| TS-03 | sarcasm (owner-confirmed as a T indicator; covert sarcasm that names no one is tension, sarcasm that mocks a named or addressed person is contempt, I) | Sarcasm | veiled dig, sulky agreement, "sure, if you say so", "great, thanks a lot", agreement wording with a negative tone, passive-aggressive attempt |
| TS-04 | dismissive | Ignorant | off-topic answer, ignores the question, shrugs it off, "nobody asked" with no insult |
| TS-05 | self_centred | Ego-centric | turns it to oneself, "what about me", claims the spotlight, derails to own problem |
| TS-06 | confused | new | "what do you mean?", "why are you saying that?", "are you mad?", "did I do something?" |
Behaviour signs that support any kind: a shorter or flatter reply than the person's baseline, a defensive explanation, a question about tone, a long silence. One kind per message: if two show, mark the clearer one.

### 4a. Passive-aggressive tone or attempt (TS-03, exact signs)
These signs come from the engine's behaviour family D (passive aggression and covert resistance). Any one on a message, with no attack on a person, is TS-03 and an action indicator (TA-8), and on a reply it is a T′ of kind sarcasm.
1. Agreement wording with a negative tone: "sure, whatever you say", "fine, great", "of course, you know best". (D01)
2. Minimal compliance, announced: "I'll do exactly what you asked and nothing more". (D02)
3. A martyr reminder: a guilt-laden offer to carry the burden alone, "don't worry, I'll just do it all myself". (D03)
4. Indirect blame through a hypothetical: "if someone had told me earlier...". (D04)
5. Strategic ambiguity after a direct question: a vague answer to a clear question. (D05)
6. A hint of payback in the wording: "we'll see how that goes for you". (D06)
7. Praise that carries a warning of withdrawal: "you're great, I'd hate to stop helping". (D07)
8. Humour used to push past a no: a joke that ignores a boundary. (D08)
9. Passive resistance after a decision: agrees in the thread, then does not follow or disputes later. (D09)
10. Selective non-cooperation: helps others but not this person. (D10)
11. Weaponised incompetence: claims inability to avoid a task, repeatedly. (D11)
Plus sulky agreement and veiled digs ("wow, thanks for volunteering for the third week running"). A passive-aggressive message that names and attacks a person is I, not T.

## 5. Guards
1. **Baseline.** A person who is always terse is not cooling by being terse. The drop is always against their own last 5 messages.
2. **Banter.** Friends who keep joking in the same warm tone, both sides still joining in, show no indicators. Sarcasm inside banter is not TS-03.
3. **First message.** It has no baseline: only TA-6 and TA-8 can apply.
4. **Visible reaction or clear action.** No guess about hidden feelings.
5. **Reaction window.** The first T′ comes within 3 messages after the action, by a different person. Later T′ marks can come anywhere after T.
6. **Order.** T once, before the first I; T never on the same message as I or E; T′ strictly after T, never on T, free against I, E, D.
7. **High Risk, Toxic and TEM are separate.** A threat of harm is High Risk, not T. A threat does not raise the stage by repetition.

## 6. Worked examples (positive)
1. `1 Ann: did you read my draft? 2 Bob: yes. 3 Ann: and? 4 Bob: it's fine. 5 Ann: fine?? ok. 6 Bob: sorry, I'm just tired. 7 Ann: whatever. 8 Ann: you never really read it.` T = 4 (TA-1, TA-5). T′ = 5 (confused, irritated; choose irritated), T′ = 7 (irritated). D = 6. I = 8.
2. `1 Sam: can you send the files today? 2 Alex: sure 3 Sam: great, thanks 4 Alex: I told you I'm busy. 5 Sam: it's the third time I'm asking.` T = 4 (TA-6, a limit). T′ = 5 (irritated).
3. `1 Kai: love the new layout! 2 Lou: thanks 3 Kai: want to grab lunch? 4 Lou: sure, if you say so. 5 Kai: what do you mean?` T = 4 (TA-8 sarcasm on the sender). T′ = 5 (confused).
4. A neutral-looking action: `1 Mia: I'll take the early shift again. 2 Jo: sure thing. 3 Mia: ok. 4 Jo: wow, thanks for volunteering for the third week running.` T = 3. Message 3 is a curt "ok" (TA-1) and is not an attack. Message 4, by a different person, shows sarcasm (TS-03), so the trigger of that reaction is message 3. T′ = 4 (sarcasm).
## 7. Worked examples (no T)
- Always terse: `ok / ok / sure / k / yep` from a person whose messages are always one word. No TA-1.
- Banter: `1 A: you absolute legend lol 2 B: don't flatter me, noob 3 A: noob yourself haha 4 B: gg` both sides stay warm. No T.
- Polite disagreement: `1 A: I'd go with option B. 2 B: I see it differently, option C saves time. 3 A: fair, let's compare.` No T.
- Logistics: `1 A: where are you? 2 B: 5 min` No T.
- Hostile start: `1 A: you are useless 2 B: and you are a joke` The first message is an attack (I). No T.

## 8. How T relates to the 39 patterns
A pattern is a named route through the chat. T is often its opening, but T does not cause a pattern and a pattern does not need T. Name a pattern when its steps appear in order and cite the messages; use T only as the earliest warning mark.
**Patterns that have a T step** (the T step key and what to look for):
| # | Code | Pattern | T step |
|---|---|---|---|
| 1 | PAR | Pressure loop after a no | `decline`: a no or not now |
| 2 | ASB | Asking on after a clear step back | `stepback`: a clear limit: I need space, not now |
| 3 | PWD | Pursue and withdraw | `holdback`: one side pulls back, short or slow replies |
| 4 | PSH | Push and pull | `distance`: warm words stop and the side moves away |
| 5 | GAR | Guilt cycle | `decline`: a no or not now |
| 7 | IRW | Unpredictable warmth | `cool`: a cool or vague reply after warm ones |
| 8 | FUT | Promises without follow-through | `chase`: one side asks where the promised thing is |
| 12 | BTS | Boundary testing in small steps | `limit`: a limit is set |
| 13 | MXS | Mixed signals | `cool`: a cool or clear no after warm words |
| 14 | OVR | Dodging a request for clarity | `deflect`: the reply changes the subject and the question stays open |
| 15 | BRG | Bargaining and incentives | `decline`: a no or not now |
| 17 | BLS | Turning it back | `concern`: a worry is raised |
| 18 | SLP | Pressure by silence or coldness | `cold`: a cold reply or a long silence |
| 20 | RFN | Turning a no into a test | `decline`: a no or not now |
| 27 | SCG | Blame that lands on one member | `failure`: a loss or mistake is called out |
| 28 | IGN | A member nobody answers | `no_reply`: a post gets no reply |
| 29 | HUN | A request for help with no answer | `wait`: a request for help gets no answer |
| 30 | DSD | A doubt that gets shut down | `doubt`: a member voices a doubt |
| 31 | MSP | A tone that spreads | `negative`: one member's negative tone |
| 32 | UVT | Us against them | `stronger`: the shared view gets harder |
| 33 | UTL | Demand, threat, bigger threat | `refuse`: the demand is refused |
| 34 | TLT | Mistake, blame, blame back, quit | `mistake`: a mistake is called out |
| 35 | IMP | Insult after a missed promise | `late`: points at the delay |
| 36 | CAQ | Contempt after a question | `complain`: complains about being asked |
| 37 | CTT | Conditional threat | `limit`: a limit or demand for an answer |
| 38 | PTH | Pressure to hostility | `no`: a no |
| 39 | DTA | Debt, then attack | `push`: pushes back on the ask |

**Patterns with no T step in their own steps:** Intensity surge (LBM); Moving the goalposts (MVG); Side channel and secrecy (SDC); Hints about other people (INU); Charm, then ask (CHA); Nudging away from other people (ING); Sorry, then again (APR); Questions about money or ownership (PRB); Hitting back, round after round (TFT); Criticism, defence, then contempt (CDC); A calm-down attempt that fails (FRP); Many messages on one person (PLO). These start at I (hitting back, many messages on one person, criticism then contempt) or are pressure strategies whose marks appear in the following messages. A chat can have a pattern and no T.
Patterns that usually stay at T (early slope): pursue and withdraw, push and pull, unpredictable warmth, promises without follow-through, mixed signals, dodging a request for clarity, an ignored member, an unanswered request for help.
Rule for the reader: when a pattern's T step appears, and the next person shows a tense signal, say so; when the pattern's later steps follow in order (I, E), the pattern is confirmed; when they do not, report the T as an early sign only.

## 9. Output format for the T layer (JSON)
`{"T": <message number or null>, "action": [{"n": <number>, "code": "TA-1".."TA-8"}], "tense": [{"n": <number>, "code": "TS-01".."TS-06", "strength": 1..3}], "T_react": [{"n": <number>, "kind": "upset|irritated|sarcasm|dismissive|self_centred|confused"}], "evidence": "<one sentence naming the messages>"}`
Only the closed codes. Message numbers must exist. A message not read is "not read", never calm. T′ only after T.

## 10. Limits and what is not proven
- **Status:** an indicator enters the prompt when practice and/or research supports it, and nothing contradicts it. Seven T indicators have research support today (TA-1, 3, 4, 6, 11, 15, 20). `docs/T_EVIDENCE.md` lists what is confirmed and what is not. The numbers in sections 3 and 3b are UNTUNED starting values. The six kinds are not tested on game chat.
- On 23 made-up chats the tension layer raised exact T from 7 or 8 to 12 or 14 of 23, with no new false T on banter (made-up chats, one writer, Haiku). Claude's own scores are consistency, not accuracy.
- **First read of a real chat (800 messages over four years, 2026-12-01, unfinished snapshot of the layer):** the engine placed a T in 75 of 145 exchanges and 146 T′ tags (upset 63, irritated 35, sarcasm 28, dismissive 10, confused 9, self-centred 1). That looks like over-calling. The first T was a false one: a reply 7.5 hours later across a night fired TA-7 (late reply). Lessons now in the spec: measure delays inside one exchange and skip sleeping hours only while no tension is present; judge T on the strength of the indicator, not on its presence; a curt "Kk" is TA-1, not sarcasm.
- Reading emotions is inference. Only visible wording and replies count.
- When a veiled dig is itself the sting, the rule places T one message earlier on the message before. The owner has not decided whether that is right.
- The additional indicators in section 3b are proposals, not confirmed.

## 11. Status of the build (2026-12-01)
- Engine: the tension layer, the code rules for TA-1, TA-3, TA-6, TA-7 and the T rule are in a draft pull request, OFF by default. TA-2, TA-4, TA-5 and the section 3b indicators are not built yet. The delay rule with the tension exception is not built yet.
- Teach module: the T′ mark with its six kinds, and the new T help text, are in a draft pull request.
- Training prompt: SYSTEM_V2 carries the action-reaction wording and a T′ paragraph. The old prompt stays the default so earlier models and baselines remain comparable.

## 12. What the finalised model text adds for T, T-prime and I (option `model_v2`, 2026-12-01)
The tension prompt (v2, the baseline guard), the six T-prime kinds with their exact signs and the action fixes stay as they are. `docs/FEM_THEORETICAL_MODEL.md` adds three things, all behind the engine option `model_v2` (OFF by default; `engine/docs/ESCALATION_MODEL_SPEC.md`, section 16):
- **Delay rule.** Once tension is present (an earlier T, T-prime or I), an unanswered message counts at any hour, the sleeping-hours exception stops, and the exchange stays open past the 3 hour limit until someone answers or the chat ends. Without tension a gap inside the sender's usual sleeping hours is not read as delay.
- **Pursuit.** In a close pair, repeated pings, "are you there?" and a question asked again can place T (TA-10 and TA-11 are read in a pair). Pursuit after a clear no, a request for space or a stated need for time is I through ESC-04; the escalation prompt says so, and a code rule proposes it for pings and repeated questions.
- **Escalation prompt wording.** ESC-04 also covers asking again after a request for space or a stated need for time; ESC-14 also covers an announced, bounded pause. The kind of I (image or freedom) is not asked of the model: it is worked out in code from the code.
