# T: evidence status (research and practice), 2026-12-01

**Rule (owner, 2026-12-01):** everything in the T specification must be confirmed in research and in practice. An indicator enters the prompt only when both are shown. This file is the register. It lists, for each indicator, what was verified and what was not. Nothing is fully confirmed yet.

**Research** means a published source that supports the indicator, read in this project (the URL and the supported claim are given). **Practice** means the engine was run on chats where the expected result is known by construction (made-up chats), and the hits and false alarms were counted, and then the indicator was looked at on a real chat. "Group test" means the indicator was only tested together with others.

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

## 2. Indicator register
Status codes: R = research verified (section 1), P = practice shown, none = not yet.
| Indicator | Research | Practice | In the prompt |
|---|---|---|---|
| T action-reaction pair (the core idea) | R (negative reciprocity; hostile attribution) | group test: 23 made-up chats, T exact 12 to 14 with the layer on against 7 or 8 off; first look on one real chat over-called | hold until per-indicator tests pass |
| T′ visible reaction required | R (hostile attribution; "K." ambiguity) | group test | hold |
| TA-1 less effort, curt word | R (text tone ambiguity) | group test; a curt "Kk" misread as sarcasm on a real chat | hold |
| TA-2 less warmth | partial R (greetings predict civil conversations) | none | hold |
| TA-3 more distance | none verified | group test | hold |
| TA-4 withheld engagement | partial R (stonewalling; direct questioning) | none | hold |
| TA-5 flat or negative evaluation | none verified | none | hold |
| TA-6 a limit or no | R (refusal as the start of pressure sequences: sexual-coercion persistence research read earlier) | group test; never fired on the made-up limit chat | hold |
| TA-7 late reply | partial R (withdrawal, silence) | group test; false T on a real chat across a night | hold; rule changed: the sleeping-hours exception does not apply when tension is already present |
| TA-8 tense attribute on the sender | none verified | group test | hold |
| TA-9 to TA-19, TA-21 to TA-24 (spam, repetition, pings, form shifts, channel shift, third-party pull, closing, trends) | none verified | none | not in the prompt |
| TA-20 withdrawal signs | R (demand/withdraw; withdrawal; silent treatment) | none | hold |
| Reaction kinds (12 families) | frameworks named from memory (GoEmotions, Plutchik, Ekman, Rusbult, fight-flight-freeze-fawn): not fetched or verified here | none | not in the prompt |
| Banter guard | R (esports and banter studies) | one made-up banter chat set: no new false T | hold |

**Owner decisions recorded against the research (2026-12-01).** Sarcasm stays a T indicator although Gottman files mocking sarcasm under contempt; the border is: covert sarcasm that names no one is T, sarcasm aimed at a named or addressed person is I. Research: partial and mixed. Practice: pending. It enters the prompt only when the practice test of this border passes.

## 3. What confirmation requires (the plan)
1. **Research.** For every indicator marked "none" or "partial", find sources that support or contradict it. A source counts only when its claim is quoted and the link is kept here. When nothing is found, say so and keep the indicator out of the prompt.
2. **Practice, per indicator.** Build chats whose expected result is known by construction: for each indicator, positive cases (the indicator present, with its reaction), negative cases (a look-alike that must not fire), and a baseline case (an always-terse sender, banter, a night gap). Run the engine, count hits and false alarms per indicator, and report them next to the research.
3. **A real chat.** Run the confirmed indicators on a real chat and look at where each fires.
4. **Gate.** An indicator moves to "in the prompt" only when research supports it and its practice test passes. Thresholds are tuned only on the made-up test chats, never on the real chat that is used to look at the result.
