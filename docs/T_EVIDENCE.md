# T: evidence status (research and practice), 2026-12-01

**Gate (owner, 2026-12-01, revised):** an indicator enters the algorithm prompt when practice and/or research supports it. Research support alone is enough; a passed practice test alone is enough; having both is stronger and is the stated aim. Support is recorded per indicator in `docs/T_EVIDENCE.md`, with what kind of support it is. Contradicting evidence from either side is also recorded and blocks the indicator until it is resolved. This file is the register. It lists, for each indicator, what was verified and what was not. Nothing is fully confirmed yet.

**Research** means a published source that supports the indicator, read in this project (the URL and the supported claim are given). **Practice** means the engine was run on chats where the expected result is known by construction (made-up chats), and the hits and false alarms were counted, and then the indicator was looked at on a real chat. "Group test" means the indicator was only tested together with others.

**Research half, done 2026-12-01.** Sections 4 to 8 hold the research half: evidence per indicator (section 4), a check of the reaction frameworks (section 5), what the research changes in the specification (section 6), the source list (section 7) and the method and limits (section 8). The Practice column below is untouched. A research status of CONFIRMED does not mean the indicator is ready for the prompt. It means a source supports it as a sign of a mood cooling or of a reaction. The practice test is still needed.

## 1. Research verified so far (excerpts read, not full papers)
| Source | What it supports |
|---|---|
| Negative reciprocity in marital conflict, a literature review (ScienceDirect S1359178915000701; Gottman 1979 definition) | a negative behaviour raises the chance the other person returns it: the action-reaction pair behind T and T′ |
| Both partners' negative emotion drives aggression in couples' conflict (Communications Psychology 2024, s44271-024-00122-4) | perceiving a partner's negative emotion predicts retaliation; a short break reduced aggression |
| Hostile attribution bias and aggression in adults, a systematic review of 25 studies (ScienceDirect S1359178918302210) | reactions depend on how ambiguous behaviour is read: why a visible reaction is required |
| "I get u": people correctly interpret the tone of text messages (ScienceDirect S2451958825001046) | very short replies such as "K." are ambiguous and read as negative: TA-1 |
| Demand/withdraw pattern, a meta-analysis of 74 studies (Communication Monographs 2013, doi 10.1080/03637751.2013.813632) | demand and withdrawal patterns relate to worse outcomes: TA-20 |
| Withdrawal, attachment security and recovery from conflict (Prager et al. 2019, sagepub 0265407517737387) | withdrawal in conflict predicts lower satisfaction; punitive withdrawal slows recovery: TA-20 |
| The silent treatment: perceptions of its behaviours and feelings (Williams et al. 1998, sagepub 1368430298012002) | silence threatens belonging, self-esteem and control: TA-20 |
| Conversations Gone Awry (ACL P18-1125) | early signs in civil conversations: direct questioning and second-person language predict derailing, hedges and greetings predict staying civil: TA-2, TA-4 |
| Testing generalizability of couple communication typologies (PMC12834490) | brief negative exchanges can be adaptive: why one negative message is not enough for T |
| Gottman, the four horsemen (gottman.com) | stonewalling usually follows contempt; criticism escalates to contempt |
| Banter versus toxicity in games (esports study; Meriläinen and Ruotsalainen 2024) | banter is reciprocal, rapport-based and aimed at play: the banter guard |

**Re-read on 2026-12-01 (corrections to the table above).**
- "I get u" (Pollmann and Roos 2025): the paper does not show that "K." is read as negative. It gives "K." only as an example from earlier work. Its own finding is the opposite in part: receivers mostly read the tone of real texts correctly. The row is kept as written, but the research status for TA-1 now rests on the punctuation and message-length studies in section 4.3, not on this paper.
- Conversations Gone Awry: re-read. Direct questions and sentence-initial "you" were more common at the start of conversations that turned into attacks. Greetings (p < 0.001), gratitude (p < 0.05) and hedges (p < 0.01) were more common in conversations that stayed civil. The row holds.
- Prager 2019 (115 cohabiting partners, 21-day diaries), Schrodt 2013 (74 studies, N = 14,255, r = .360), Williams 1998, the typologies study (N = 1,957 couples) and the Gottman pages were re-read. The rows hold.
- Not re-opened in this pass: the esports banter study named in the last row (other banter sources were read instead, see section 4.7). The sexual-coercion persistence research cited for TA-6 in the register below was "read earlier" and is not re-verified here. Treat it as unverified.

## 2. Indicator register
Status codes for Research: CONFIRMED (at least one source directly supports it and none contradicts it), PARTIAL (related or mixed sources), NOT FOUND (no supporting source found), CONTRADICTED. Details and quotes are in section 4. "Practice" and "In the prompt" are unchanged and belong to the practice work.
| Indicator | Research | Practice | In the prompt |
|---|---|---|---|
| T action-reaction pair (the core idea) | CONFIRMED. Negative reciprocity is a documented pattern. The step from "mood cools, nobody attacked" to a reaction is not tested. | group test: 23 made-up chats, T exact 12 to 14 with the layer on against 7 or 8 off; first look on one real chat over-called | hold until per-indicator tests pass |
| T′ visible reaction required | PARTIAL. Reactions depend on how ambiguous text is read, but no source tests "require a visible reaction". | group test | hold |
| TA-1 less effort, curt word | CONFIRMED. Short replies, especially with a full stop, are read as more negative. Effects are small. | group test; a curt "Kk" misread as sarcasm on a real chat | hold |
| TA-2 less warmth | PARTIAL. Greetings, thanks and emoji carry warmth. No source tests dropping them against a baseline. | none | hold |
| TA-3 more distance | CONFIRMED. Formal wording marks social distance. The listed phrases are not tested. | group test | hold |
| TA-4 withheld engagement | CONFIRMED. Non-answers, hedges and delays mark a dispreferred (declining) reply in conversation research. | none | hold |
| TA-5 flat or negative evaluation | PARTIAL. Only related findings ("fine" with a full stop reads as abrupt). | none | hold |
| TA-6 a limit or no | CONFIRMED. A refusal is a face-threatening, dispreferred act. "After a warm stretch" is not tested. Earlier coercion source unverified. | group test; never fired on the made-up limit chat | hold |
| TA-7 late reply | PARTIAL. Delays lower liking and involvement in several studies. One study found no main effect. The 3 times threshold is not tested. | group test; false T on a real chat across a night | hold; rule changed: the sleeping-hours exception does not apply when tension is already present |
| TA-8 tense attribute on the sender | PARTIAL. The emotion categories exist in published taxonomies. No source tests them as signs of T. | group test | hold |
| TA-9 flooding | NOT FOUND. Nothing on 3 or more messages in a row as a sign of cooling. | none | not in the prompt |
| TA-10 repetition (spam) | PARTIAL. Spam is a named disruptive behaviour in game chat. Not tested as a sign of cooling. | none | not in the prompt |
| TA-11 check-in pings | CONFIRMED. After silence, people send follow-up messages, some friendly, some confrontational. Specific words ("hello?") not tested. | none | not in the prompt |
| TA-12 mass mention | NOT FOUND | none | not in the prompt |
| TA-13 link or forward dump | NOT FOUND | none | not in the prompt |
| TA-14 template reply | NOT FOUND. Only a note that webchat agents use templates (supports the caution). | none | not in the prompt |
| TA-15 punctuation or capitalisation shift | CONFIRMED for full stop and ellipsis. Capitals shift not tested. | none | not in the prompt |
| TA-16 emoji or sticker substitution | PARTIAL (mixed). Reading depends on age group and emoji. Quick reactions can close a sequence in a neutral way. | none | not in the prompt |
| TA-17 laughter mismatch | PARTIAL. Spoken-conversation research says recipient laughter at a complaint can be distancing. Laughter can also ease conflict. Text "lol" not tested. | none | not in the prompt |
| TA-18 address shift | PARTIAL. "You" talk goes with negative interaction, "we" talk with better outcomes. The "I" half is not supported. | none | not in the prompt |
| TA-19 channel shift | PARTIAL. Channel switching in conflict is common with mixed motives, often constructive. | none | not in the prompt |
| TA-20 withdrawal signs | CONFIRMED. Withdrawal, silence, ghosting and read-without-reply all have support. Leaving, muting and deleting are not tested. | none | hold |
| TA-21 third-party pull | PARTIAL (related only). Triangulation is a known family pattern. Not tested in chats. | none | not in the prompt |
| TA-22 unilateral closing | PARTIAL (related only). Conversation research says closings are joint work. Not tested as a sign of cooling. | none | not in the prompt |
| TA-23 reduced reciprocity | NOT FOUND. Only partner-similarity and frequency studies. | none | not in the prompt |
| TA-24 initiative drop | NOT FOUND. Same. | none | not in the prompt |
| Reaction kinds (12 families) | PARTIAL. 22 of the 57 fine reactions have an exact or near counterpart in a published framework. 35 are the project's own. See section 5. | none | not in the prompt |
| Six original kinds | confused CONFIRMED, irritated CONFIRMED, upset PARTIAL, sarcasm PARTIAL, dismissive PARTIAL, self-centred NOT FOUND. See section 4.9. | group test | hold |
| Banter guard | CONFIRMED. Banter is reciprocal and rapport-based. It is also ambiguous to outsiders. | one made-up banter chat set: no new false T | hold |
| Baseline rule (compare with the sender's own usual behaviour) | PARTIAL. Expectation-violation research supports it. No study tests "own last 5 messages". | not separated | hold |
| Delay rule: a long gap counts as withdrawal when tension is present | PARTIAL (mixed). Withdrawal after conflict is harmful. A pause can also calm. | not separated | hold |
| Delay rule: sleeping-hours gaps are ignored when no tension is present | NOT FOUND. Time of day is a known cue, but no source tests the exception. | not separated | hold |

Counts for TA-1 to TA-24 (24 indicators): CONFIRMED 7 (TA-1, 3, 4, 6, 11, 15, 20), PARTIAL 11 (TA-2, 5, 7, 8, 10, 16, 17, 18, 19, 21, 22), NOT FOUND 6 (TA-9, 12, 13, 14, 23, 24), CONTRADICTED 0.

**Owner decisions recorded against the research (2026-12-01).** Sarcasm stays a T indicator although Gottman files mocking sarcasm under contempt; the border is: covert sarcasm that names no one is T, sarcasm aimed at a named or addressed person is I. Research: partial and mixed. Practice: pending. It enters the prompt only when the practice test of this border passes.

## 3. What confirmation requires (the plan)
1. **Research.** For every indicator marked "none" or "partial", find sources that support or contradict it. A source counts only when its claim is quoted and the link is kept here. When nothing is found, say so and keep the indicator out of the prompt.
2. **Practice, per indicator.** Build chats whose expected result is known by construction: for each indicator, positive cases (the indicator present, with its reaction), negative cases (a look-alike that must not fire), and a baseline case (an always-terse sender, banter, a night gap). Run the engine, count hits and false alarms per indicator, and report them next to the research.
3. **A real chat.** Run the confirmed indicators on a real chat and look at where each fires.
4. **Gate.** An indicator moves to "in the prompt" only when research supports it and its practice test passes. Thresholds are tuned only on the made-up test chats, never on the real chat that is used to look at the result.

## 4. Evidence by indicator
**How to read the tables.** "Key" is the short name of a source in the list in section 7, where the full title, authors, year and URL are given. Quotes are copied from the page text I read, at most 25 words. Verdicts: SUPPORTS, MIXED, CONTRADICTS, RELATED-ONLY (relevant, but does not test this indicator). Sample sizes and effect sizes appear only where the text states them. Most sources test how a reader perceives a message, not whether the sender's mood has cooled. That gap applies to almost every row and is not repeated each time.

### 4.1 The core idea: an action, then a visible reaction (T and T′)
| Key | Quote | Verdict |
|---|---|---|
| Sal15 | "Negative reciprocity involves the interchange of destructive marital behaviors such as complaints, criticisms, and nonverbal expressions of negative affect" | SUPPORTS (action-reaction pair) |
| ComPsy24 | "both intra- and inter-personal experiences of negative emotion predict reactive aggression within couples, revealing retaliation but not escalation" (n = 104; replication n = 58) | MIXED: supports retaliation, finds no escalation over time |
| Cou25 | "a lack of positive and negative behavior may not be fully synonymous with emotional disengagement" (N = 1,957 couples) | MIXED: a flat exchange is not always cooling, so one flat message is not enough |
| Tue19 | "These studies reported small to medium associations between HAB and aggression in adults." (25 studies) | RELATED-ONLY (ambiguity is read as hostile by some people) |
| Zha18 | "tend to start awry-turning conversations significantly more often than ones that stay on track" (about direct questions and sentence-initial "you") | RELATED-ONLY (early signs exist, but for attacks, not for cooling) |

**T pair: CONFIRMED.** Negative reciprocity directly supports "an action is followed by a returned reaction". The earlier stage, a cooling with no attack, is not tested.
**T′ visible reaction required: PARTIAL.** Sources show that reading of ambiguous text varies by person (Tue19, Sci16 in 4.8). No source tests the rule "no visible reaction, no T".

### 4.2 Action indicators TA-1 to TA-8
#### TA-1 Less effort, curt word: CONFIRMED
One sentence: one-word and three to four word replies, especially with a full stop, were read as more negative, with small effects.
| Key | Quote | Verdict |
|---|---|---|
| Hou18 | "One-word texts with periods were understood as more negative than responses without." | SUPPORTS |
| Hou18 | "negative responses (e.g., nope) and ambiguous responses (e.g., maybe) were also perceived as more negative, or less enthusiastic, with a period" | SUPPORTS |
| Kem25 | "The negative effects of periods extended to 3–4-word, but not 6–8-word messages." (N = 200 students) | SUPPORTS. Fits the "4 words or fewer" threshold |
| Kem25 | "the negative effect of period presence observed for short and for medium messages, although significant, was numerically relatively small" (0.11 to 0.37 on a 7-point scale) | MIXED: real but small |
| Kem25 | "recipients feel more negatively about senders whom they perceive to have put less effort in their messages" (this is Kemp reporting Fang et al. 2024; Fang not opened) | SUPPORTS (second hand) |
| Pol25 | "K./are you mad??/no why?/you just sent K." (an example of text miscommunication cited from earlier work) and "online communication may function better than its reputation." | MIXED: receivers read the tone of real texts mostly correctly (N = 347 receivers, 171 senders in the text study) |
Not found: a test of the exact word list (ok, k, kk, fine, whatever). The "Kk" problem has no study. Gunraj et al. 2016 is the original full-stop study. I did not open it. Its finding is described in Hou18.

#### TA-2 Less warmth: PARTIAL
One sentence: greetings, thanks and emoji carry warmth, but no source tests their absence against the sender's own usual.
| Key | Quote | Verdict |
|---|---|---|
| Zha18 | "gratitude (p < 0.05) and greetings (p < 0.001), both positive politeness strategies" (the excerpt cut the subject; the passage is about conversations that stayed civil) | SUPPORTS (presence predicts staying civil) |
| Wal07 | "Greetings and closings enable the writer to express warmth or distance" | SUPPORTS |
| EmW21 | "Adding a positive emoji to a message increased the perceived warmth of the sender." | SUPPORTS |
| PL25 | "messages containing emojis were perceived as more responsive than text-only messages" (N = 260) | SUPPORTS |
| Sko14 | "when following directives (such as requests, corrections, etc.) they function as softeners" | RELATED-ONLY |
Gap: all four test presence against absence between messages, not a drop from the sender's own usual.

#### TA-3 More distance: CONFIRMED
One sentence: formal wording marks distance. The listed phrases and the pet-name shift are not tested.
| Key | Quote | Verdict |
|---|---|---|
| McK15 | "Greater formality of both opening salutation and closing valediction was driven by external communication, and the social distance between parties." (387 work emails) | SUPPORTS |
| Sch25 | "the level of formality reflects the sender’s perceived closeness and relational status towards the recipient" | SUPPORTS |
| Wal07 | "Greetings and closings enable the writer to express warmth or distance" | SUPPORTS |
Not found: "as per my last message", "noted", "let's keep it professional", "I need some space", "just friends". A sudden formal shift toward someone close was mentioned only on a practitioner web page (not peer reviewed, not counted).

#### TA-4 Withheld engagement: CONFIRMED
One sentence: conversation research shows that non-answers, hedges and delay mark a declining (dispreferred) reply.
| Key | Quote | Verdict |
|---|---|---|
| MAs21 | "a non-answer response, and hence a dispreferred response" | SUPPORTS (for non-committal replies) |
| Ren15 | "delayed by more than 1 minute, it was much more likely be a ‘no’ rather than a ‘yes’" (329 texting interactions, p < 0.001) | SUPPORTS |
| Gott | "Stonewalling occurs when the listener withdraws from the interaction, shuts down, and simply stops responding to their partner." | SUPPORTS (unanswered question) |
Not found: "no question comes back" as a sign (see TA-23).

#### TA-5 Flat or negative evaluation: PARTIAL
One sentence: only related findings; "fine" with a full stop reads as abrupt, but no source tests flat evaluations as cooling.
| Key | Quote | Verdict |
|---|---|---|
| Hou18 | "One-word texts with periods were understood as more negative than responses without." (Experiment 3 used "fine" as a neutral word) | RELATED-ONLY |
| GoEm | "disapproval Having or expressing an unfavorable opinion." | RELATED-ONLY (category exists) |
Not found: "not my problem", a dig that names no person.

#### TA-6 A limit or a no after a warm stretch: CONFIRMED
One sentence: a refusal is a face-threatening, dispreferred act, and complaints differ from attacks.
| Key | Quote | Verdict |
|---|---|---|
| Alg18 | "refusals are commonly disaffiliative and threaten social solidarity" | SUPPORTS |
| Bog15 | "negative responses to invitations, requests, offers, and the like are more likely to occur with a delay" | SUPPORTS |
| Gott | "Complaints center on specific issues, but criticism is an ad hominem attack on your partner’s character." | SUPPORTS ("a refusal is not an attack") |
Not tested: the "after a warm stretch" condition.

#### TA-7 A late reply: PARTIAL
One sentence: delays lower involvement and liking in several studies, but one chat study found no main effect, and the 3 times threshold is untested.
| Key | Quote | Verdict |
|---|---|---|
| Hwa19 | "were more frustrated, and liked their partners less during a delay whether or not they saw a typing indicator" (lab study of instant messaging) | SUPPORTS |
| Del25 | "Urgent messages and chat partner's previous fast replies shorten delay tolerance." (N = 339 adults, 8,136 judgements) | SUPPORTS, and supports measuring against the partner's usual pace |
| Ren15 | "delayed by more than 1 minute, it was much more likely be a ‘no’ rather than a ‘yes’" | SUPPORTS (delay carries meaning even at one minute) |
| Tu18 | "When users send messages, they carry an expectation about when responses should arrive and may draw negative conclusions if they are delayed" (a review statement) | SUPPORTS (expectation violation) |
| Int18 | "the lack of interpretable main effects for response latency, and the moderation of latency by contingency" (N = 131, customer-chat setting) | MIXED |
| Tem22 | "faster response times in conversations between close friends significantly predicted greater feelings of social connection" (format not stated in the excerpt) | RELATED-ONLY |
| HY24 | Title only: "No response? Chronemic expectancy violation and relational turbulence in technologically-mediated romantic relational conflict". Abstract not read. | RELATED-ONLY, unverified. Worth reading next. |

#### TA-8 A tense attribute on the sender: PARTIAL
One sentence: the emotion categories behind the six kinds exist in published taxonomies, but no source tests them as signs of T on the action side.
See sections 4.9 and 5. Related: Pol25 reports that 18 percent of 295 texted miscommunications (Kelly and Miller-Ott 2018, second hand) were misread humour or sarcasm: "Eighteen percent of these were classified as a misinterpretation of humor or sarcasm."
**Passive-aggressive signs D01 to D11 (section 4a of the spec): NOT FOUND.** I searched for empirical work on passive-aggressive text and found no peer-reviewed study that tests these signs. The nearest findings are on sarcasm (4.4) and on emoji read as passive-aggressive (4.5).

### 4.3 Additional action indicators (spec section 3b)
#### TA-9 Flooding: NOT FOUND
One sentence: no source on three or more messages in a row as a sign of cooling in personal chat.
| Key | Quote | Verdict |
|---|---|---|
| Zsi25 | "flooding the chat with repetitive or irrelevant messages, or using the same commands in a short period of time to annoy and distract other players" | RELATED-ONLY (defines flooding as a form of game spam) |

#### TA-10 Repetition (spam): PARTIAL
One sentence: spam is a named, disruptive behaviour in game chat research, but no study tests it as a sign of cooling.
| Key | Quote | Verdict |
|---|---|---|
| Zsi25 | "flooding the chat with repetitive or irrelevant messages, or using the same commands in a short period of time to annoy and distract other players" | RELATED-ONLY (defines spam as toxic, intent to annoy) |
| ACL23 | "Spam: Excessive sharing of the same or similar words, phrases, emojis" (a class in game-chat toxicity data) | RELATED-ONLY |
Not found: spam after a clear "no" as pressure. That is the project's own classification.

#### TA-11 Check-in pings: CONFIRMED
One sentence: after silence, people send follow-up messages, and ostracised people wrote more provoking messages.
| Key | Quote | Verdict |
|---|---|---|
| SW04 | "Ostracized participants reported worse mood; reported lower state levels of belonging, control, self-esteem, and meaningful existence; and wrote more provoking messages." | SUPPORTS |
| Del25 | "Individuals with shorter delay tolerance are more likely to send friendly and confrontational follow-up messages" | SUPPORTS (and shows a ping can be friendly, which fits "one polite nudge is not T") |
Not tested: the exact wording list ("hello?", "??", "answer me"). Del25 measures intentions in scenarios, not sent messages.

#### TA-12 Mass mention: NOT FOUND
I searched for studies of @everyone and ping spam as a sign of conflict. The only result was a study of a chat agent that uses @everyone versus @username messages. It does not test this indicator.

#### TA-13 Link or forward dump: NOT FOUND
No source found. I did not find a study of a link or meme sent in place of a personal answer.

#### TA-14 Template or boilerplate reply: NOT FOUND
| Key | Quote | Verdict |
|---|---|---|
| Dar23 | "The quality assurance specialists report that the agents often select, adapt and store the templates they find useful" | RELATED-ONLY (supports the caution that office chat uses templates) |
No study tests a template reply as a sign of cooling.

#### TA-15 Punctuation or capitalisation shift: CONFIRMED (for the full stop and the ellipsis)
One sentence: a final full stop makes short replies read as more abrupt, and an ellipsis goes with criticism. The capitalisation shift is not tested.
| Key | Quote | Verdict |
|---|---|---|
| Hou18 | "One-word texts with periods were understood as more negative than responses without." | SUPPORTS |
| Kem25 | "However, the message sender must have included it for a reason" (why a rare mark carries meaning) | SUPPORTS (the mark matters because it is unusual) |
| TF16 | "tongue and wink emoticons are the principal indicators of sarcastic intent, and that ellipsis is associated more with criticism, rather than with sarcasm" | SUPPORTS (ellipsis) |
| Kem25 | effect "numerically relatively small (0.11 to 0.37 of a point on a 7-point scale)" | MIXED: a full stop alone is a weak sign |

#### TA-16 Emoji or sticker substitution: PARTIAL (mixed)
One sentence: how an emoji reads depends on age group and the emoji, and a quick reaction can close a sequence without any chill.
| Key | Quote | Verdict |
|---|---|---|
| Zhu24 | "Notably, non-binary individuals and Gen Z respondents perceived the emoji-containing messages as more sarcastic, passive-aggressive, and threatening." (the abstract also names the thumbs-up and the smile as read as more passive-aggressive by younger groups) | MIXED: supports the idea for some groups only |
| Tap25 | "Unlike textual responses that may provide further elaboration, the tapback ensures that no additional clarification or scheduling discussion is necessary" | MIXED: a reaction used in place of words can be a neutral close |
| Inc24 | "incongruent messages are sent relatively infrequently, in instances in which the text alone may threaten interpersonal relationships" (N = 723, 309, 296 in three studies) | RELATED-ONLY |
| Hol20 | "emoji can sometimes facilitate the comprehension of meaning" (includes emoji-only replies; findings not seen) | RELATED-ONLY |
Not found: a test of an emoji replacing words in reply to a long or personal message.

#### TA-17 Laughter mismatch: PARTIAL
One sentence: in spoken conversation, a recipient's laugh at a complaint can pull away from it, but laughter can also ease a conflict, and text "lol" is untested.
| Key | Quote | Verdict |
|---|---|---|
| Tan25 | "Non-invited first laughs may thus be considered a resource for producing disaffiliating responses" | SUPPORTS (spoken) |
| Tan25 | "Jefferson further notes that recipients typically do not reciprocate such laughter" (this reports Jefferson 1984; not opened) | SUPPORTS (second hand: the listener to a trouble stays serious) |
| NS08 | "how humor can successfully end conflict" | MIXED: laughter can help |
| WG14 | "coping laughter is an efficient and effective strategy for dealing with the interactional trouble caused by a disagreement without dealing with its content" | MIXED |
Not found: any study of "lol" or "haha" after a complaint in text.

#### TA-18 Address shift: PARTIAL
One sentence: "you" talk goes with negative interaction and "we" talk with better outcomes, but the "I" half is not supported, and the studies compare couples, not one person over time.
| Key | Quote | Verdict |
|---|---|---|
| Sim05 | "spouses who used more second-person pronouns were more negative during interactions" (59 couples) | SUPPORTS ("you") |
| Sim05 | "use of first-person singular pronouns was positively associated with marital satisfaction" | CONTRADICTS the "we becomes I" half |
| Kar19 | "A meta-analysis of 30 studies supported a positive association overall between one’s own and partners’ we-talk and relationship and personal functioning" | SUPPORTS ("we") |
| OC23 | "whereby low actor we-talk was associated with a reduction in marital satisfaction" (77 couples, one year) | SUPPORTS (closest to a change over time) |
Not found: name or pet name stopping; impersonal wording.

#### TA-19 Channel shift to avoid: PARTIAL
One sentence: switching channels in conflict is common and often has constructive motives, so it is not a reliable sign of avoidance.
| Key | Quote | Verdict |
|---|---|---|
| SG13 | "motivations for initiating a channel switch, including avoiding conflict escalation, managing one's emotions, and attempting to reach a resolution" (24 interviews) | MIXED |
| Pol20 | "Levels of distress, anger, and conflict resolution did not differ between face-to-face and CMC discussions." (100 couples) | RELATED-ONLY |

#### TA-20 Withdrawal signs: CONFIRMED
One sentence: withdrawal, silence, ghosting and read-without-reply all have direct support. Leaving, muting and deleting a message are not tested.
| Key | Quote | Verdict |
|---|---|---|
| Pra19 | "individuals who withdrew following conflicts, or whose partners withdrew, experienced worse post-conflict affective recoveries" (115 partners, 21-day diaries) | SUPPORTS |
| Sch14 | "a moderate, meaningful relationship between demand/withdraw and overall outcomes (r=.360)" (74 studies, N = 14,255) | SUPPORTS |
| Wil98 | "when receiving the silent treatment, the feelings were coded to indicate threatened needs of belonging, self-esteem, control, and meaningful existence" | SUPPORTS |
| Le23 | "is a type of ostracism that threatens a person’s basic psychological needs for belonging, self-esteem, meaningful existence, and control" (study 3: N = 545) | SUPPORTS (ghosting) |
| Sz25 | "characterized by emotional pain without closure and disengagement" (two experiments on being ghosted) | SUPPORTS |
| Kat18 | "negative emotions arise in significantly less time when waiting for a reply to a read status message than one with an unread status" (N = 213 students in Japan) | SUPPORTS (read without reply) |
| LINE26 | "Read-receipt visibility accelerated anticipated emotional onset." (N = 2,367, anticipated feelings in scenarios) | SUPPORTS |
Not found: leaving or muting a chat, deleting or unsending a message.

#### TA-21 Third-party pull: PARTIAL (related only)
| Key | Quote | Verdict |
|---|---|---|
| Tri21 | "Triangulation generally refers to the involvement of a third party to defuse dyadic conflict" (174 adolescents; about children pulled into parents' conflict) | RELATED-ONLY |
| Ser14 | "Motivated chains blamed outgroup, exonerated ingroup, and desired revenge." | RELATED-ONLY (third parties escalate conflict) |
No study tests tagging a manager or moderator in a chat as a sign of cooling.

#### TA-22 Unilateral closing: PARTIAL (related only)
| Key | Quote | Verdict |
|---|---|---|
| Emca | "closings cannot be achieved unilaterally" (a conversation-analysis wiki, not a journal; it summarises Schegloff and Sacks 1973) | RELATED-ONLY |
| Rac08 | Instant-message closings follow a structure similar to spoken closings (a 2008 working paper in a university journal). | RELATED-ONLY |
Not found: "anyway", "moving on", "do what you want" as a sign of cooling.

#### TA-23 Reduced reciprocity: NOT FOUND
| Key | Quote | Verdict |
|---|---|---|
| Oha18 | "Perceived similarity in initiating texts predicted relationship satisfaction." (205 young adults) | RELATED-ONLY (partner similarity, not a change) |
| Hol21 | "more frequent and responsive texting was associated with significantly greater relationship satisfaction among participants in LDRs, but not GCRs" | MIXED (only long-distance couples) |
I searched for studies that show fewer questions or fewer updates as a sign of disengagement. Results were practitioner web pages only (not peer reviewed, not counted).

#### TA-24 Initiative drop: NOT FOUND
Same sources and same result as TA-23. No peer-reviewed study of "stops starting conversations" as a sign of cooling.

### 4.4 Sarcasm, passive aggression and ambiguous text
| Key | Quote | Verdict |
|---|---|---|
| Kru05 | "participants expected 97% of their topics to be correctly decoded, compared with the 84% that actually were" (emailed sarcasm) | MIXED: senders overestimate, but readers decoded most |
| Fil16 | "suggesting that sarcasm serves to mute the positive or negative nature of the message" | MIXED: sarcasm may soften, not sharpen, the sting |
| Gott | "mock them with sarcasm, ridicule, call them names, and mimic or use body language such as eye-rolling or scoffing" | CONTRADICTS the project's placing of sarcasm as T′ when it mocks a person: Gottman calls that contempt |
| Lie13 | "sarcasm is often signalled by hyperbole, using intensifiers and exclamations" | SUPPORTS (a sarcasm sign: exclamations) |
| Pol25 | "online communication may function better than its reputation." | MIXED |
| Tue19 | "These studies reported small to medium associations between HAB and aggression in adults." | RELATED-ONLY |
Status of "reactions to ambiguous text": PARTIAL. Reading varies by person (4.8).

### 4.5 Emoji, punctuation and tone: see TA-15 and TA-16.

### 4.6 Response latency, silence and delay (TA-7, TA-20 and the delay rule)
**Delay rule, part 1: a long gap after tension counts as withdrawal. PARTIAL (mixed).**
| Key | Quote | Verdict |
|---|---|---|
| Pra19 | "individuals who withdrew following conflicts, or whose partners withdrew, experienced worse post-conflict affective recoveries" | SUPPORTS (punitive withdrawal was worse) |
| SW04 | "wrote more provoking messages" (ostracised people, after messages stopped) | SUPPORTS |
| ComPsy24 | "the introduction of a short delay (a forced break) between provocation and the opportunity for aggression led to a decrease in aggression" (breaks were 5, 10 and 15 seconds) | CONTRADICTS "silence after tension is always withdrawal": a pause can calm |
| Gott | "Stonewalling is when someone completely withdraws from a conflict discussion and no longer responds to their partner." The same page says a time-out lets partners calm down. | MIXED |
**Delay rule, part 2: sleeping-hours gaps are ignored when no tension is present. NOT FOUND.**
| Key | Quote | Verdict |
|---|---|---|
| KR11 | "the mere delay of a response by 24 hours, significantly influence the relational communication expressed in a message" (this reports Walther and Tidwell 1995, who also studied day versus night sending; not opened) | RELATED-ONLY (time of day is a known cue) |
I searched for studies that exclude night hours when judging a delay. I found none. The exception is a sensible design choice, not a tested one.

### 4.7 Banter guard: CONFIRMED
One sentence: banter is reciprocal, playful and rapport-based, but outsiders read it differently, so the guard must rest on both sides staying warm.
| Key | Quote | Verdict |
|---|---|---|
| Ber21 | "‘banter’: an acceptable form of trash talk considered to be jovial or humorous in nature, benign, and largely absent of malicious intent" | SUPPORTS |
| Esp25 | "Trash talk and banter were viewed as exchanges that could be reciprocated" (591 responses) | SUPPORTS (both sides join in) |
| Lim24 | "Banter is a friendly style of trash talk where players perceive the insults as playful or simply ‘teasing’ one another." | SUPPORTS |
| Ban24 | "the digital cues were likely to be ambiguous as misinterpretations still occur despite the common use of them in banter-type exchanges" | MIXED: banter is misread |

### 4.8 Baseline rule: PARTIAL
One sentence: expectation-violation research supports reading a message against what is usual, but no study tests the sender's own last five messages.
| Key | Quote | Verdict |
|---|---|---|
| Tu18 | "When users send messages, they carry an expectation about when responses should arrive and may draw negative conclusions if they are delayed" | SUPPORTS |
| Del25 | "Urgent messages and chat partner's previous fast replies shorten delay tolerance." | SUPPORTS (the partner's usual pace sets the expectation) |
| Kem25 | "However, the message sender must have included it for a reason" | SUPPORTS (an unusual mark is read as meaningful) |
| Sci16 | "for people with lower levels of self-esteem, their negative biases were triggered when they communicated with their partners via IM" | RELATED-ONLY (readers differ, so a baseline for the reader also matters) |
| Cou25 | "a lack of positive and negative behavior may not be fully synonymous with emotional disengagement" | RELATED-ONLY (a quiet style is not cooling) |
Not found: a study of change from a person's own recent messages, and a test of the window of five. I also searched for within-person change detection in chats and found nothing usable. The window of five and the "fewer than two earlier messages" rule are design choices.

**Linguistic style matching and accommodation (drops in matching as a sign of disengagement).** Not in the spec. Result: MIXED, do not add.
| Key | Quote | Verdict |
|---|---|---|
| Ire11 | "In Study 2, LSM in 86 couples’ instant messages positively predicted relationship stability at a 3-month follow-up (odds ratio = 1.95)." | SUPPORTS (matching goes with stability) |
| Bie20 | "The predicted associations between LSM and commitment/satisfaction, measured concurrently and longitudinally, were not observed in Studies 3–5." | CONTRADICTS (no replication in three studies, N = 198, 190, 138) |
| IH14 | "matching reflects social engagement, appears to occur equally in hostile and friendly interactions" (the CMU text, summarising Niederhoffer and Pennebaker 2002) | CONTRADICTS (matching is not a sign of warmth) |
| IH14 | "they were also less focused on the task and more likely to reach an impasse" (64 dyads, high matching) | CONTRADICTS |
| Tay08 | "successful negotiations were associated with higher aggregate levels of LSM than unsuccessful negotiations" (nine hostage negotiations) | SUPPORTS |

### 4.9 The six original kinds and the 12 families
These checks ask only whether a framework names the emotion. They do not test it as a sign of tension. See section 5 for the lists.
| Kind | Status | Why |
|---|---|---|
| confused | CONFIRMED | GoEmotions has "confusion Lack of understanding, uncertainty." Ghosting studies report confusion in the person ghosted (Fr24: "hurt feelings and confusion"). |
| irritated | CONFIRMED | GoEmotions has "annoyance Mild anger, irritation." Plutchik's wheel puts annoyance as the mild form of anger. |
| upset | PARTIAL | Spread over GoEmotions sadness, nervousness, remorse and embarrassment. The GoEmotions paper says its model confuses related emotions such as grief and sadness, nervousness and fear. |
| sarcasm | PARTIAL | Not one of the 27 GoEmotions categories. Sarcasm research exists (4.4). Gottman places mocking sarcasm under contempt. |
| dismissive | PARTIAL | No framework names it. Rusbult's neglect includes "Ignoring the partner or spending less time together, avoiding discussing problems". |
| self-centred | NOT FOUND | No framework names it. Simmons 2005 found "I" pronouns went with higher satisfaction, so self-focus in wording is not a sign. |
Families: F1 CONFIRMED, F2 CONFIRMED, F3 PARTIAL, F4 CONFIRMED, F5 CONFIRMED, F6 CONFIRMED, F7 CONFIRMED, F8 PARTIAL, F9 PARTIAL, F10 CONFIRMED, F11 PARTIAL, F12 PARTIAL. CONFIRMED here means a framework names the family's emotion or behaviour. It does not mean the family grouping is supported. No framework has these 12 groups.

## 5. Check of the reaction frameworks (docs/REACTION_TAXONOMY.md)
### 5.1 The lists, verified from the sources
- **GoEmotions** (Key GoEm). Number of examples 58,009; "Number of emotions 27 + neutral". The 27, from the paper's sentiment figure and definitions: admiration, amusement, anger, annoyance, approval, caring, confusion, curiosity, desire, disappointment, disapproval, disgust, embarrassment, excitement, fear, gratitude, grief, joy, love, nervousness, optimism, pride, realization, relief, remorse, sadness, surprise. The paper groups them into positive, negative and ambiguous, and maps them to Ekman's six: anger (anger, annoyance, disapproval), disgust, fear (fear, nervousness), joy (all positive), sadness (sadness, disappointment, embarrassment, grief, remorse), surprise (all ambiguous).
- **Plutchik** (Keys Plut01, OpenStax). Eight primary emotions: joy, trust, fear, surprise, sadness, disgust, anger, anticipation. Opposite pairs: joy and sadness, trust and disgust, fear and anger, surprise and anticipation. Three intensities each, for example annoyance, anger, rage; apprehension, fear, terror; pensiveness, sadness, grief. Plutchik's own 2001 text names the 1958 pairs as "joy versus sorrow, anger versus fear, acceptance versus disgust and surprise versus expectancy". Mixed emotions are blends of neighbours (for example, a secondary source gives sadness plus disgust as remorse and disgust plus anger as contempt; not checked in Plutchik's own text).
- **Ekman** (Keys EkmGrp, Ekm93). Six basic emotions: anger, surprise, disgust, enjoyment, fear, sadness. The Ekman Group page adds contempt as a seventh. A 1993 paper lists universal facial expressions for anger, fear, disgust, sadness and enjoyment, with contempt, surprise and interest less certain. A secondary page (BarrEk) says Ekman sees evidence as close for guilt, shame, embarrassment, envy, compassion, jealousy, love, hate and interest.
- **Gottman four horsemen** (Key Gott). Criticism, contempt, defensiveness, stonewalling.
- **Rusbult** (Keys Rus82, Rus83, Rus91). Exit, voice, loyalty, neglect. Two dimensions: constructive versus destructive, active versus passive.
- **Fight, flight, freeze, fawn** (Keys Conv23, Mal21, Fron26, Heal26). Fight and flight come from Cannon 1932 (as cited by Mal21; not opened). Freeze came later. Fawn is credited to Pete Walker. Sources disagree on the date: Conv23 says "his 2013 book", Mal21 says "Walker (2003)", Heal26 says a 2003 practitioner article. I did not find the original. Fron26 says fawn "is derived primarily from clinical and trauma-informed literature and currently has a less developed empirical evidence base". Heal26, a clinic web page (not peer reviewed), says fawn appears in no diagnostic manual and has no validated measure. Treat that claim as unverified.

### 5.2 Statements in docs/REACTION_TAXONOMY.md that are wrong or need care
1. **Ekman list.** The document gives Ekman's basic emotions as "anger, fear, sadness, disgust, surprise, joy". Ekman's own word is enjoyment (the Ekman Group page and the 1993 paper). "Joy" is the Plutchik and GoEmotions word. Ekman's group also adds contempt as a seventh emotion. Correct list: anger, surprise, disgust, enjoyment, fear, sadness, plus contempt.
2. **GoEmotions examples.** The eight examples named (annoyance, confusion, disappointment, embarrassment, nervousness, remorse, sadness, surprise) are all among the 27. No error. The full list is above.
3. **Gottman and sarcasm.** Section 4 of the taxonomy treats Gottman's contempt as "blame of a person, mockery" (I and E), and family F8 treats sarcasm and eye-roll as a lighter, deniable form (T′). Gottman's own definition of contempt includes sarcasm and eye-rolling: "mock them with sarcasm, ridicule, call them names, and mimic or use body language such as eye-rolling or scoffing". So the line between F8 and contempt is the project's own, not Gottman's.
4. **Rusbult, voice.** The taxonomy says voice is "usually the action, not a reaction". In Rusbult all four are responses to dissatisfaction, and voice is "actively attempting to improve conditions". Voice can be a reaction.
5. **Rusbult, exit.** The taxonomy maps exit to "leaving, ending". Rusbult's exit also includes "actively abusing one's partner" and "screaming at one's partner", which would be I, not B.
6. **Rusbult, neglect and loyalty.** Neglect includes "treating the partner poorly" and "ignoring the partner", so it is not only quiet decay. Loyalty is hard to see: "when an individual behaves loyally, this response frequently remains unnoticed (or is misinterpreted)" (Dri95), and "loyal intimates are often left feeling ignored and unappreciated" (Ove10). Mapping loyalty to a visible T′ is weak.
7. **"Flood (burst)".** The taxonomy lists flood next to fight, flight, freeze and fawn, tied to many messages in a row. Flood is not part of the four F responses. In Gottman's use, flooding is being "physiologically flooded", which leads to stonewalling, not a burst of messages. The label is the project's own.
8. **Fawn.** Listed as an established response. It is a clinical label with a thin evidence base (above). Keep it, but do not cite it as validated.
9. **"How it was built" says the frameworks were written from memory.** This is now partly checked. The lists in 5.1 replace the memory version.

### 5.3 Which fine reactions appear in a framework, and which are the project's own
"Exact" means the name and meaning match. "Near" means a close counterpart. "Own" means no counterpart found in the sources I read. This is my judgement from the definitions I read.
| Family | In a framework | The project's own |
|---|---|---|
| F1 Confusion and surprise (4) | confused (GoEmotions confusion, exact); surprised (GoEmotions, Ekman, Plutchik, exact) | doubtful, tone-seeking |
| F2 Annoyance and anger (6) | annoyed (GoEmotions annoyance, Plutchik, exact); angry (GoEmotions, Ekman, Plutchik, exact) | frustrated, exasperated, resentful, indignant |
| F3 Hurt and rejection (7) | disappointed (GoEmotions, exact) | hurt, betrayed, rejected, excluded, unappreciated, humiliated (nearest: GoEmotions embarrassment) |
| F4 Fear and anxiety (5) | anxious (GoEmotions nervousness, Plutchik apprehension, near); alarmed (fear in all three, near) | insecure, pressured, overwhelmed |
| F5 Sadness and resignation (5) | sad (all three, exact); grieving (GoEmotions and Plutchik "grief", but the meaning differs: GoEmotions defines grief as "Intense sorrow, especially caused by someone’s death", the taxonomy as "misses what was") | discouraged, resigned (OpenStax says "In sadness, there is resignation", a description, not a category), lonely |
| F6 Guilt and shame (3) | remorseful (GoEmotions remorse, exact); ashamed (GoEmotions embarrassment; Ekman's "close" list, near) | self-blaming |
| F7 Defensiveness (5) | defensive (Gottman, exact); justifying (Gottman: "fish for excuses", near); counter-blaming (Gottman: a counterattack, near) | minimising, denying |
| F8 Indirect hostility (5) | sarcastic and eye-roll (Gottman places both under contempt, near) | passive-aggressive, sulking, guilt-tripping (sulking appears in an earlier study cited by Pra19, not in a framework) |
| F9 Dismissal and derailing (4) | none exact. Near: deflecting (Gottman's "evasive maneuvers"), disengaged (Prager: "bored, indifferent, and disengaged communication"), dismissive (Rusbult neglect) | dismissive, deflecting, self-centred, disengaged as named kinds |
| F10 Withdrawal and shutdown (5) | stonewalling (Gottman, exact); leaving (Rusbult exit, near); silent (Gottman, silent treatment, near) | curt, numb |
| F11 Appeasing and pleading (4) | placating (fawn, near; Plutchik "trust plus fear = submission" in a secondary source) | pleading, bargaining, over-explaining |
| F12 Distrust, jealousy and suspicion (4) | jealous and envious (Ekman's "close" list, near, secondary source) | suspicious, guarded |
Count: 22 of the 57 have an exact or near counterpart. 35 are the project's own additions. The 12-family grouping, the strength scale and all text signs are the project's own. That is allowed, but they need practice tests, not research confirmation.

## 6. What the research changes in the specification
Plain list. Nothing here edits the spec. The owner decides.

**Contradicted or weakly supported, and a wording change is suggested**
1. **Sarcasm as T′ (TS-03).** Gottman calls mocking sarcasm and eye-rolling contempt. Contempt is an attack and belongs to I. The spec already separates a "veiled dig that names no person" (T) from an attack on a person (I). Keep that line. Say it in the sarcasm sign: sarcasm aimed at a person with mockery is I, not T′. Filik et al. add that sarcasm can soften the sting, so strength 1 is the right default.
2. **Address shift TA-18, "we becomes I".** Simmons 2005 found that "I" wording went with higher satisfaction. Only "you" wording went with negative interaction. Suggest: keep "we becomes you", drop "we becomes I".
3. **Delay rule, "a long gap counts as withdrawal".** Withdrawal after conflict is harmful (Prager, Schrodt), but a short pause lowered aggression (Communications Psychology 2024) and Gottman recommends a time-out. Suggest wording: a long gap after tension is a possible withdrawal. Count it as TA-20 only when the next reply is cooler, or the other side then pings. A gap alone is not T′.
4. **Self-centred (TS-05).** No source supports it as a kind. First-person singular wording is not a negative sign. Suggest: merge it into dismissive, or keep it as a project-only label with no research claim.
5. **Flood label in the taxonomy.** Rename or drop "Flood (burst)" next to the four F responses. It is not one of them.
6. **Rusbult mapping.** Voice can be a reaction; exit includes abuse (I); loyalty is hard to see in text. Change the mapping in section 4 of the taxonomy.
7. **Ekman list in the taxonomy.** Replace "joy" with "enjoyment" and add contempt.

**Weakly supported (keep out of the prompt until practice supports them)**
8. TA-2, TA-5, TA-8, TA-10, TA-16, TA-17, TA-19, TA-21, TA-22: only related or mixed sources. TA-16: the thumbs-up is read as passive-aggressive by some younger groups only, and quick reactions can be a neutral close. Keep TA-16 weak and never alone.
9. TA-15, the full stop: the effect is real but small (0.11 to 0.37 points on a 7-point scale). A full stop alone should not lift a message to T. It should add strength only next to another indicator.
10. TA-7: one study of customer chat found no main effect of delay. The factor of 3 has no source. Keep it UNTUNED and test it in practice. For requests and invitations, even a delay of over a minute went with a "no" (Rendle-Short), so the factor may need to depend on the message type.

**No supporting source found (do not use)**
11. TA-9 flooding, TA-12 mass mention, TA-13 link dump, TA-14 template reply, TA-23 reduced reciprocity, TA-24 initiative drop. They stay out of the prompt. TA-12, TA-13 and TA-14 may be dropped from the spec unless practice shows value. TA-23 and TA-24 may be better handled as chat-level trend notes outside T.
12. The sleeping-hours exception. No source tests it. Time of day is a known cue, so the exception is reasonable, but it is a design choice. Mark it as such.
13. The window of five messages, the "fewer than two earlier messages" rule, the reaction window of three messages, the three-times and four-word thresholds: no source for the numbers. One partial exception: Kemp 2025 shows the full-stop effect fades by six to eight words, which fits the four-word cap on TA-1.

**Supported, with limits to state in the spec**
14. TA-1: say the effect is on how a reader perceives the reply. Pollmann and Roos 2025 found receivers mostly read tone correctly. This supports the baseline rule and the "visible reaction" guard, and argues against a strong T on a curt reply alone.
15. Linguistic style matching: do not add a "drop in matching" indicator. Evidence is mixed (Ireland 2011 supports; Bierstetel 2020 did not replicate; Ireland and Henderson 2014 found matching in hostile talk too).
16. Banter guard: the research supports "both sides stay warm". It also shows outsiders misread banter. Keep the guard tied to both sides joining in.
17. Section 10 of the spec says the six kinds are not tested on game chat. Research adds that game-chat spam is a recognised class, but the kinds themselves have no game-chat source here.

## 7. Source list
Authors are given as shown in the page text I read. "not shown" means the excerpt did not give them, and I did not fill them in from memory. "Opened" means the URL returned the text I quote, through the search and fetch tools. Where only the abstract or part of a page was available, it says so.
| Key | Full title | Authors, year | URL opened |
|---|---|---|---|
| GoEm | GoEmotions: A Dataset of Fine-Grained Emotions | authors not shown in excerpt; ACL 2020 | https://aclanthology.org/2020.acl-main.372.pdf |
| Plut01 | The Nature of Emotions (American Scientist 89(4): 344-350) | Robert Plutchik, 2001 (a copy of the full text) | https://www.emotionalcompetency.com/papers/plutchiknatureofemotions%202001.pdf |
| OpenStax | 13.2 What Category of Feelings Are Considered as the "Basic Emotions"? (Introduction to Behavioral Neuroscience) | OpenStax textbook, 2024 | https://openstax.org/books/introduction-behavioral-neuroscience/pages/13-2-what-category-of-feelings-are-considered-as-the-basic-emotions |
| EkmGrp | Universal Emotions (Paul Ekman Group) | Paul Ekman Group web page | https://www.paulekman.com/universal-emotions |
| Ekm93 | Facial Expression and Emotion (American Psychologist, April 1993) | Paul Ekman, 1993 | http://gruberpeplab.com/3131/Ekman_1993_Faicalexpressionemotion.pdf |
| BarrEk | Basic emotions (endnote from How Emotions Are Made); secondary | notes page, summarising Ekman | https://how-emotions-are-made.com/notes/Basic-1 |
| Rus82 | Exit, voice, loyalty, and neglect: Responses to dissatisfaction in romantic involvements (JPSP 43(6): 1230-1242). Abstract only | Rusbult, Zembrodt, Gunn, 1982 | https://psycnet.apa.org/record/1983-21063-001 |
| Rus83 | Responses to dissatisfaction in romantic involvements: A multidimensional scaling analysis (JESP 19: 274-293). Abstract only | Rusbult, Zembrodt, 1983 | https://www.sciencedirect.com/science/article/pii/0022103183900422 |
| Rus91 | Accommodation Processes in Close Relationships: Theory and Preliminary Empirical Evidence (JPSP) | Rusbult, Verette, Whitney, Slovik, Lipkus, 1991 | https://faculty.wcas.northwestern.edu/eli-finkel/documents/32_RusbultVeretteWhitneySlovikLipkus1991_JournalOfPersonalityAndSocialPsychology.pdf |
| Dri95 | On the Peculiarities of Loyalty: A Diary Study of Responses to Dissatisfaction in Everyday Life (PSPB 21(6)). Abstract only | Drigotas, Whitney, Rusbult, 1995 | https://journals.sagepub.com/doi/10.1177/0146167295216006 |
| Ove10 | Loyal but ignored: The benefits and costs of constructive communication behavior (Personal Relationships). Abstract only | Overall and others (full list not shown), 2010 | https://onlinelibrary.wiley.com/doi/10.1111/j.1475-6811.2010.01257.x |
| Gott | The Four Horsemen pages and Research FAQ (Gottman Institute; web pages, not peer reviewed) | Gottman Institute | https://www.gottman.com/blog/the-four-horsemen-recognizing-criticism-contempt-defensiveness-and-stonewalling ; https://www.gottman.com/about/research/faq ; https://www.gottman.com/blog/what-is-criticism-the-four-horsemen ; https://www.gottman.com/blog/the-four-horsemen-antidotes/ |
| Conv23 | What is "fawning"? How is it related to trauma and the "fight or flight" response? (The Conversation; not peer reviewed) | author not shown, 2023 | https://theconversation.com/what-is-fawning-how-is-it-related-to-trauma-and-the-fight-or-flight-response-205024 |
| Mal21 | Understanding Fight, Flight, Freeze, and the Feign Response (Psychology Today; not peer reviewed) | Cathy Malchiodi, 2021 | https://www.psychologytoday.com/ca/blog/arts-and-health/202106/understanding-fight-flight-freeze-and-the-feign-response |
| Fron26 | Fight, flight, freeze, fawn: mapping emergency department staff stress responses to workplace violence (Frontiers in Psychiatry) | authors not shown, 2026 | https://www.frontiersin.org/journals/psychiatry/articles/10.3389/fpsyt.2026.1952758/full |
| Heal26 | The Fawn Response: People-Pleasing After Trauma (clinic web page; not peer reviewed, claims unverified) | The Healing Effect, 2026 | https://thehealingeffect.co/journal/the-fawn-response-when-people-pleasing-is-a-trauma-response |
| Sal15 | The negative reciprocity process in marital relationships: A literature review (Aggression and Violent Behavior) | Leslie Ramos Salazar, 2015 | https://www.sciencedirect.com/science/article/pii/S1359178915000701 |
| ComPsy24 | Both partners' negative emotion drives aggression during couples' conflict (Communications Psychology 2, 73) | authors not shown, 2024 | https://www.nature.com/articles/s44271-024-00122-4 |
| Tue19 | Hostile attribution bias and aggression in adults - a systematic review (Aggression and Violent Behavior) | Klein Tuente, Bogaerts, Veling, 2019 | https://www.sciencedirect.com/science/article/pii/S1359178918302210 |
| Pol25 | "I get u". People correctly interpret the tone of text messages and emails | Pollmann, Roos, 2025 | https://www.sciencedirect.com/science/article/pii/S2451958825001046 |
| Zha18 | Conversations Gone Awry: Detecting Early Signs of Conversational Failure (ACL 2018) | Zhang, Chang, Danescu-Niculescu-Mizil, Dixon, Hua, Taraborelli, Thain, 2018 | https://aclanthology.org/P18-1125.pdf |
| Cou25 | Testing the Generalizability of Couple Communication Typologies: A Multi-Site Replication and Extension Study | authors partly shown, 2025 | https://pmc.ncbi.nlm.nih.gov/articles/PMC12834490/ |
| Pra19 | Withdrawal, attachment security, and recovery from conflict in couple relationships (JSPR) | Prager, Poucher, Shirvani, Parsons, Allam and others, 2019 | https://journals.sagepub.com/doi/10.1177/0265407517737387 |
| Sch14 | A Meta-Analytical Review of the Demand/Withdraw Pattern of Interaction (Communication Monographs 81(1): 28-58). Abstract only | Schrodt, Witt, Shimkowski, 2013/2014 | https://www.tandfonline.com/doi/full/10.1080/03637751.2013.813632 |
| Wil98 | The Silent Treatment: Perceptions of its Behaviors and Associated Feelings (Group Processes and Intergroup Relations 1(2): 117-141). Abstract only | Williams, Shore, Grahe, 1998 | https://journals.sagepub.com/doi/10.1177/1368430298012002 |
| SW04 | R U There? Ostracism by Cell Phone Text Messages (Group Dynamics 8(4): 291-301) | Smith, Williams, 2004 | http://www.psychology.stonybrook.edu/sbrennan-/psy384/papers/ostracis.pdf |
| Le23 | From Close to Ghost: Examining the Relationship Between the Need for Closure, Intentions to Ghost, and Reactions to Being Ghosted (JSPR). Abstract only | Leckfor, Wood, Slatcher, Hales, 2023 | https://journals.sagepub.com/doi/10.1177/02654075221149955 |
| Sz25 | Give Up the Ghost: Emotional and Behavioral Responses to Ambiguous Rejection (Personal Relationships 32(3)). Abstract only | Szczesniak, Pierce, Spielmann, 2025 | https://onlinelibrary.wiley.com/doi/10.1111/pere.70018 |
| Fr24 | Ghosting: A Common but Unpopular Rejection Strategy (Social and Personality Psychology Compass). Abstract only | Freedman and others (full list not shown), 2024 | https://compass.onlinelibrary.wiley.com/doi/full/10.1111/spc3.70026 |
| Hou18 | Punctuation in text messages may convey abruptness. Period (Comput. Hum. Behav.). Abstract only | Houghton, Upadhyay, Klin, 2018 | https://www.sciencedirect.com/science/article/abs/pii/S0747563217306192 |
| Kem25 | Is the period really "pissed"? The effect of punctuation and message length on perceptions in digital communication (Telematics and Informatics) | Kemp, Kovacic, Beyersmann, 2025 | https://www.sciencedirect.com/science/article/pii/S0736585325000036 (full text: https://research-management.mq.edu.au/ws/portalfiles/portal/408978007/408975486.pdf) |
| Hwa19 | When Delayed in a Hurry: Interpretations of Response Delays in Time-Sensitive Instant Messaging (PACM HCI 3, GROUP, 234) | Hwang, Khojasteh, Fussell, 2019 | https://dl.acm.org/doi/10.1145/3361115 |
| Ren15 | Dispreferred responses when texting: Delaying that 'no' response | Rendle-Short, 2015 | https://journals.sagepub.com/doi/10.1177/1750481315600309 |
| Bog15 | Never Say No ... How the Brain Interprets the Pregnant Pause in Conversation (PLOS ONE) | Bögels, Kendrick, Levinson, 2015 | https://journals.plos.org/plosone/article?id=10.1371%2Fjournal.pone.0145474 |
| KR11 | Online Pauses and Silence: Chronemic Expectancy Violations in Written Computer-Mediated Communication (Communication Research 38(1)); author copy | Kalman, Rafaeli, 2011 | https://www.openu.ac.il/personal_sites/download/yoram-kalman/online-pauses-and-silence.pdf |
| Del25 | When does waiting for a reply turn into ghosting? Individual, relational, and situational predictors of feeling ignored in online messaging (Comput. Hum. Behav.) | authors not shown, 2025 | https://www.sciencedirect.com/science/article/pii/S0747563225002213 |
| Int18 | Interactivity in Online Chat: Conversational Contingency and Response Latency in Computer-mediated Communication (JCMC 23(4)). Part of the text | authors not shown, 2018 | https://academic.oup.com/jcmc/article/23/4/201/5033037 |
| Kat18 | Time Before Negative Emotions Occur While Waiting for a Reply in Text Messaging with Read Receipt Functionality (ACHI 2018) | Kato, Ozawa, Kato, 2018 | https://personales.upv.es/thinkmind/dl/conferences/achi/achi_2018/achi_2018_9_10_20029.pdf |
| LINE26 | Emotional reactivity to delayed replies: Temporal dynamics, context, and age differences. Highlights and abstract | authors not shown, 2026 | https://www.sciencedirect.com/science/article/pii/S2451958826003350 |
| Tu18 | Do You Think What I Think: Perceptions of Delayed Instant Messages in Computer-Mediated Communication of Romantic Relations (CHI 2018) | Tu, Yuan, Wang, 2018 | https://dl.acm.org/doi/epdf/10.1145/3173574.3173675 |
| Tem22 | Fast response times signal social connection in conversation (PNAS) | authors not shown, 2022 | https://pmc.ncbi.nlm.nih.gov/articles/PMC8794835 |
| HY24 | No response? Chronemic expectancy violation and relational turbulence in technologically-mediated romantic relational conflict (JSPR). Only the methods section was seen | Huang, Yao, 2024 | https://journals.sagepub.com/doi/full/10.1177/02654075231213824 |
| Ire11 | Language Style Matching Predicts Relationship Initiation and Stability (Psychological Science 22(1): 39-44) | Ireland, Slatcher, Eastwick, Scissors, Finkel, Pennebaker, 2011 | https://faculty.wcas.northwestern.edu/eli-finkel/documents/2011_IrelandSlatcherEastwickScissorsFinkelPennebaker_PSci.pdf |
| Bie20 | Associations between language style matching and relationship commitment and satisfaction: An integrative data analysis (JSPR). Abstract only | Bierstetel, Farrell, Briskin, Harvey, Gable, Ha, Ickes, Lin, Orina, Saxbe, Simpson, Ta, Slatcher, 2020 | https://journals.sagepub.com/doi/10.1177/0265407520923754 |
| IH14 | Language Style Matching, Engagement, and Impasse in Negotiations (Negotiation and Conflict Management Research 7(1): 1-16) | Ireland, Henderson, 2014 | https://onlinelibrary.wiley.com/doi/10.1111/ncmr.12025 ; full text: https://ncmr.lps.library.cmu.edu/article/215/galley/218/download/ |
| Tay08 | Linguistic Style Matching and Negotiation Outcome (Negotiation and Conflict Management Research 1(3)). Abstract only | Taylor and others (full list not shown), 2008 | https://onlinelibrary.wiley.com/doi/10.1111/j.1750-4716.2008.00016.x |
| Sim05 | Pronouns in Marital Interaction (Psychological Science 16) | Simmons, Gordon, Chambless, 2005 | https://journals.sagepub.com/doi/10.1111/j.1467-9280.2005.01639.x |
| Kar19 | Meta-analytic evidence that we-talk predicts relationship and personal functioning in romantic couples (JSPR). Abstract only | Karan, Rosenthal, Robbins, 2019 | https://journals.sagepub.com/doi/10.1177/0265407518795336 |
| OC23 | A longitudinal study of "we-talk" as a predictor of marital satisfaction (Personal Relationships). Abstract only | Ouellet-Courtois, Gouin and others, 2023 | https://onlinelibrary.wiley.com/doi/full/10.1111/pere.12463 |
| Fil16 | Sarcasm and emoticons: Comprehension and emotional impact (QJEP) | Filik, Turcan, Thompson, Harvey, Davies, Turner, 2016 | https://journals.sagepub.com/doi/full/10.1080/17470218.2015.1106566 |
| TF16 | Sarcasm in Written Communication: Emoticons are Efficient Markers of Intention (JCMC 21(2)) | Thompson, Filik, 2016 | https://academic.oup.com/jcmc/article/21/2/105/4065362 |
| Kru05 | Egocentrism Over E-Mail: Can We Communicate as Well as We Think? | Kruger and others (full list not shown), 2005 | https://web-docs.stern.nyu.edu/pa/kruger_email_ego.pdf |
| Lie13 | The perfect solution for detecting sarcasm in tweets #not (WASSA 2013) | Liebrecht, Kunneman, van den Bosch, 2013 | https://aclanthology.org/W13-1605.pdf |
| Zhu24 | Benign or Toxic? Differences in Emoji Interpretation by Gender, Generation, and Emoji Type (Language@Internet 22). Abstract only | Zhukova, Herring, 2024 | https://scholarworks.iu.edu/journals/index.php/li/article/view/40800 |
| Hol20 | Emoji can facilitate recognition of conveyed indirect meaning (PLOS ONE) | Holtgraves, Robinson, 2020 | https://journals.plos.org/plosone/article?id=10.1371%2Fjournal.pone.0232361 |
| Inc24 | Using Emojis That Alter the Meaning of Written Messages to Communicate Interpersonal Relations (Media Psychology). Abstract only | authors not shown, 2024 | https://www.tandfonline.com/doi/full/10.1080/15213269.2024.2374778 |
| EmW21 | Emojis influence emotional communication, social attributions, and information processing (Comput. Hum. Behav.). Abstract only | authors not shown, 2021 | https://www.sciencedirect.com/science/article/abs/pii/S0747563221000443 |
| PL25 | The impact of emojis on perceived responsiveness and relationship satisfaction in text messaging (PLOS ONE). Abstract only | authors not shown, 2025 | https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0326189 |
| Tap25 | The Use of iMessage Tapbacks as Sequence-Closing Seconds (small conversation-analysis study, 9 chats) | author not shown | http://files.eric.ed.gov/fulltext/EJ1478728.pdf |
| Sko14 | The Communicative Functions of Emoticons in Workplace E-Mails (JCMC). Abstract only | Skovholt and others (full list not shown), 2014 | https://onlinelibrary.wiley.com/doi/10.1111/jcc4.12063/full |
| Tan25 | Laughter, failure talk, and the sensitive nature of negative feedback | authors not shown, 2025 | https://www.tandfonline.com/doi/full/10.1080/19463014.2025.2464564 |
| NS08 | Humor as a resource for mitigating conflict in interaction (Journal of Pragmatics 40(10)). Abstract only | Norrick, Spitz, 2008 | https://www.sciencedirect.com/science/article/pii/S0378216607002172 |
| WG14 | Laughing when nothing's funny: The pragmatic use of coping laughter in the negotiation of conversational disagreement (Pragmatics 24(1)). Abstract only | Warner-Garcia, 2014 | https://www.jbe-platform.com/content/journals/10.1075/prag.24.1.07war |
| Edw05 | Moaning, whinging and laughing: the subjective side of complaints (Discourse Studies). Abstract only | Edwards, 2005 | https://journals.sagepub.com/doi/10.1177/1461445605048765 |
| SG13 | "Back and forth, back and forth": channel switching in romantic couple conflict (CSCW 2013) | Scissors, Gergle and others, 2013 | https://dgergle.soc.northwestern.edu/resources/p237-scissors.pdf |
| Pol20 | Does attachment style moderate the effect of computer-mediated versus face-to-face conflict discussions? (Personal Relationships). Abstract only | Pollmann and others (full list not shown), 2020 | https://onlinelibrary.wiley.com/doi/full/10.1111/pere.12345 |
| Sci16 | On the bias: Self-esteem biases across communication channels during romantic couple conflict (CSCW 2016) | Scissors, Gergle, 2016 | https://dgergle.soc.northwestern.edu//resources/2016CSCW-ScissorsGergle-OnTheBias-SelfEsteemBiasesCMC.pdf |
| McK15 | Socio-pragmatic influence on opening salutation and closing valediction of British workplace email (Journal of Pragmatics 85: 92-107). Abstract only | McKeown, Zhang, 2015 | https://www.sciencedirect.com/science/article/abs/pii/S0378216615001940 |
| Sch25 | The double-edged sword of informality: How informal communication shapes closeness and trustworthiness in personal and professional relationships (JSPR) | Schwabe, Altenmüller, Gollwitzer, 2025 | https://journals.sagepub.com/doi/full/10.1177/02654075251314810 |
| Wal07 | Greetings and Closings in Workplace Email (JCMC 12(2): 456) | author not shown in excerpt, 2007 | https://academic.oup.com/jcmc/article/12/2/456/4583009 |
| Oha18 | I just text to say I love you: Partner similarity in texting and relationship satisfaction (Comput. Hum. Behav. 78) | Ohadi, Brown, Trub, Rosenthal, 2018 | https://www.sciencedirect.com/science/article/abs/pii/S0747563217305125 |
| Hol21 | Long-distance texting: Text messaging is linked with higher relationship satisfaction in long-distance relationships (JSPR 38(12)) | Holtzman, Kushlev, Wozny, Godard, 2021 | https://journals.sagepub.com/doi/full/10.1177/02654075211043296 |
| Zsi25 | Taxonomy of toxic behaviors in multiplayer gaming environments: An extension of the context of peer aggression (Journal of Behavioral Addictions) | Zsila, Demetrovics, 2025 | https://www.akjournals.com/view/journals/2006/aop/article-10.1556-2006.2025.00034/article-10.1556-2006.2025.00034.xml |
| ACL23 | Towards Detecting Contextual Real-Time Toxicity for In-Game Chat (Findings of EMNLP 2023) | authors not shown, 2023 | https://aclanthology.org/2023.findings-emnlp.663.pdf |
| Ber21 | Don't You Know That You're Toxic: Normalization of Toxicity in Online Gaming (CHI 2021) | Beres, Frommel, Reid, Mandryk, Klarkowski, 2021 | https://dl.acm.org/doi/fullHtml/10.1145/3411764.3445157 |
| Esp25 | The boundaries of competitive discourse: An esport perspective between banter, trash talk and toxicity | authors not shown, 2025 | https://digraa.org/wp-content/uploads/2025/10/The-boundaries-of-competitive-discourse-An-esport-perspective-between-banter-trash-talk-and-toxicity.pdf |
| Lim24 | Trash-talking versus Toxicity: An Analysis of /All Chat Exchanges between Southeast Asian Players of an Online Competitive Game (LEARN Journal 17(1): 816-856) | Lim, Vungthong, Trakulkasemsuk, 2024 | https://files.eric.ed.gov/fulltext/EJ1415538.pdf |
| Ban24 | The role of digital cues in online banter: a systematic review of adolescents' and emerging adults' views, uses and interpretations (Current Psychology) | authors not shown, 2024 | https://link.springer.com/article/10.1007/s12144-024-06698-8 |
| Tri21 | Family and Individual Risk Factors for Triangulation: Evaluating Evidence for Emotion Coaching Buffering Effects | authors not shown, 2021 | https://pmc.ncbi.nlm.nih.gov/articles/PMC8816974 |
| Ser14 | The serial reproduction of conflict: Third parties escalate conflict through communication biases (Journal of Experimental Social Psychology). Highlights only | authors not shown, 2014 | https://www.sciencedirect.com/science/article/abs/pii/S0022103114000481 |
| Emca | Closing (EMCA wiki; a reference wiki, not a journal) | wiki, undated | https://emcawiki.net/Closing |
| Rac08 | Two Patterns for Conversational Closings in Instant Message Discourse (Colorado Research in Linguistics 21) | Raclaw, 2008 | https://journals.colorado.edu/index.php/cril/article/download/293/437 |
| Alg18 | Proficiency and preference organization in second language refusals (Journal of Pragmatics 129: 140-153). Part of the text | Al-Gahtani, Roever, 2018 | https://www.sciencedirect.com/science/article/abs/pii/S0378216617305945 |
| MAs21 | Multimodal Assemblies for Prefacing a Dispreferred Response: A Cross-Linguistic Analysis | authors not shown, 2021 | https://pmc.ncbi.nlm.nih.gov/articles/PMC8504554 |
| Dar23 | "I'm actually shocked of how rude you are!" Communication challenges in webchat-based customer service. Short excerpt only | Darics, Lockwood, 2023 | https://journals.sagepub.com/doi/full/10.1177/17504813221123843 |

## 8. Method, limits and searches
**Method.** I searched the public web with the search and fetch tools available to me and copied quotes from the page text that came back. I opened no chat and used no personal data. I did not write any citation from memory. Where a source cites another study, I say so and do not count the cited study as read.

**Limits.**
- Many papers sit behind paywalls. For those I read the abstract or a partial page. The tools return extracts, not always the full article. A quote from an extract may miss a qualification in the full text.
- Most sources measure how a reader perceives a message, often with students and made-up scenarios. Few test whether a drop in a sender's behaviour marks a mood cooling in a real chat. No source tests the project's own thresholds.
- The sources are mostly in English, mostly with young adults, mostly in Western or Japanese samples.
- CONFIRMED is a low bar by design: one directly supporting source and no contradicting source. It is not a claim of strong evidence.

**Second-hand only (not opened):** Gunraj et al. 2016 (full-stop study, seen through Houghton and Kemp); Fang et al. 2024 (seen through Kemp); Walther and Tidwell 1995 (seen through Kalman and Rafaeli); Kelly and Miller-Ott 2018 (seen through Pollmann and Roos); Jefferson 1984 and Stivers 2010 (seen through other pages); Cannon 1932 (seen through Malchiodi); Finn et al. 2013 (seen through Pollmann and Roos).

**Searches that gave no usable result or only weak results.**
- Passive-aggressive communication in text messages: no peer-reviewed study of the D01 to D11 signs.
- Question asking, initiation and reciprocity as signs of disengagement in texts: only practitioner web pages, which I did not count. I did not find the "It doesn't hurt to ask" question-asking study.
- Within-person change from a sender's own baseline, and language change before a breakup: the searches returned nothing usable.
- @everyone and ping spam; link or meme dumps; template replies; unilateral closing as a cooling sign: nothing that tests the indicator.
- Night or sleeping-hours exclusion in reply-time studies: nothing found.
- The original source for the fawn response: not found. Dates disagree across the pages I read.
- Original full texts of Plutchik's 1958 and 1980 works, and Ekman's 1992 "An argument for basic emotions": not opened. The lists were checked in later and secondary texts and in Plutchik's 2001 article.
- No search was blocked by the network proxy. Paywalls limited depth only.

**Leads to follow in a second pass:** Huang and Yao 2024 (chronemic expectancy violation in romantic conflict by text); the original Gunraj 2016 study; Walther and Tidwell 1995; Kalman et al. 2006 on response-latency norms; Kelly and Miller-Ott 2018 on texted miscommunication.
