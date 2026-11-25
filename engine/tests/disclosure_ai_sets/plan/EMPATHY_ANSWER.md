# Empathy: is the OEA + IHED proposal the best way?

2026-11-02. Read-only: no model was run, no real chat was used, nothing in any app was changed.
14 agents read your Analytics libraries (1,064 entries and the 55 High Risk alerts), the PTB engine (131 behaviours), the Felixa app files and the research. Three designed alternatives, one judged them, two checked the result (90 claims checked; 4 were wrong and about a dozen overstated; all fixed below).
The text you pasted lists **23 codes** (6 empathy, 6 callous, 7 manipulation, 4 accountability).

## 1. Verdict

**Not as written. The idea is right. The size, and four parts, are not.**

Keep: look at the moment someone tells of a difficulty and at what came back; show the chat's own words as evidence; describe messages, not people; a human check before any claim; no clinical labels.

Change: do not build two modules with 23 new codes. Add one small reading to the PTB app and point everything else at entries that already exist in your libraries and the engine. Your own text says the same: "reuse existing behavioural identifiers ... instead of creating duplicate alerts".

## 2. Why not as written

1. **Most of it exists.** 15 of the 17 harm codes (callous, manipulation, accountability) have an exact or close entry in your libraries or the PTB engine: 5 exact, 10 close. CAL-03 is only partial and CAL-04 has none (section 5). This is my reading of names and stage text. Most library entries describe a repeated pattern, so one message can only be shown as "wording of the kind named in X", never as X. Building them again risks double alerts (D-01: one incident, one alert).
2. **Four parts clash with your rules.**
   - Per-speaker rates and "5 opportunities across 3 conversations": PTB describes messages, never people. In the Felixa app, PS-01 needs 5 people and 100 messages before any one-person view.
   - The 0-3 score: Felixa has no 0-3 scale for how strong a behaviour is. Its only 0-3 are the urgency levels (D-02); attribute weights run -3 to +3. D-02 and D-05 keep severity, confidence, status and urgency apart.
   - A model reading threats: PTB sets threat and self-harm wording aside before any model. The screen is tuned to catch, but it can miss a message, so say "set aside by the screen", not "never read".
   - A "priority review" route: safety routes wait for D-11.
3. **It does not improve today's Empathy. It asks a different question.** Today's Empathy is one yes/no per message (made-up chats: F1 0.81; 128 marked messages among 1,416, in 24 chats; direction right in 11 of 16 chats). The new idea asks "when someone told of a difficulty, what came back?". By my hand reading of 54 marked messages (one reader, indicative), about 4 in 10 answer a difficulty, 3 in 10 are apologies or repair, 2 in 10 are care offered unasked. So it has to be named as a new question, and the Empathy Track stays as it is.
4. **Its key step is not proven for chats like yours.** Finding the moment (someone tells of a difficulty, often by hint): in other settings models find hinted help-seeking at F1 about 0.4-0.6, and made-up chats make disclosures too plain. Experts agreed weakly on one subtle part of empathy (weighted kappa 0.29 in a 2025 study; EPITOME's own pairwise figure is 0.69). So it is measured first, not trusted.

## 3. The alternative, in steps (each step can stop)

**Step 0 - hours, no AI**
- PTB-app is not under version control, so nothing can be compared or undone. Take a dated copy (or put it under git) before any change.
- Link the Empathy Track to library entry **F01-P01 Prosocial Collapse** ("Supportive replies begin to fall."; attributes include Empathetic). It is the library's name for what the "went down" line shows. The link goes in the Tracks code and README. The vendored engine stays byte-identical.
- Add one line under the Empathy row: "This counts caring wording. It does not say whether anyone answered."

**Step 1a - offline test, no screen**
- One new, small AI question per message, in its own pass beside the Tracks pass: "tells of a difficulty or asks for support". The frozen Tracks prompt is not touched.
- The server pairs it with the Empathy marks that already exist: a message by someone else, within the next 4 messages, carrying an Empathy mark. The library's own evidence rule says the same (E09-P05 and E09-P06: a related asking turn and responding turn; record missing reply links as missing; one turn alone is a candidate cue). PTB has no reply links, so "within 4 messages" is a stand-in (A02 also uses 4; Felixa's D13 uses 2; tune on the dev set).
- Pair on the server, because the reading windows only look back 3 lines and never forward. Test a disclosure at message 29 and 30 of a window.
- Measure on made-up chats with the existing harness. Count first what the 56 chats already hold (by eye about 100 answered moments may exist; not verified). Three labeler agents label the new question on dev2 (32 chats) and on final2. Tune on dev2 only; final2 is measured once, frozen. Add hinted and look-alike disclosures ("I'm dying lol", quoted text, a joke, a story about someone else). Intervals by chat, not by message.
- Gate: how many real moments it finds (recall) and how many of its finds are real (precision), each with its own lower bound. Proposed floor 0.70 at the lower end; you set it before anything is built. If it fails, stop. No screen is built.
- Also a 100-pair check by two people on made-up chats: "is this a message that tells of a difficulty, and was it answered?" If two people do not agree on that, no later design survives.

**Step 1b - the screen, only if 1a passes**
- Plain counts for one chat, message numbers only. No speaker labels, not even P1/P2: in a two-person chat they point at a person. Example: "5 messages tell of a difficulty. 1 was set aside (words about danger; not counted). Of the other 4, 3 have a caring message within 4 messages and 1 does not. Disclosures it may have missed: unknown. This says nothing about the people."
- A fixed "cannot see" line: phone calls, in person, gaps in time, whether a reply was wanted.
- Add, do not replace: its own heading beside the Empathy bar. A second AI pass changes the cost estimate and its test.
- Not in any export or kept review (with a test). English first; test the 8 Polish and Spanish chats before it runs in those languages.

**Step 2 - typed replies, only if they beat the step-1 pairing on the two-person check**
- Warm: acknowledges the feeling; offers care or help; asks how they are. Other: advice; turns to their own story; no clear reply. Harm: A02's own words, "tells the person the feeling is too big" (engine behaviours A02, B07; library entries in section 4).
- Warm and harm go in two lists, never netted. No words like "dismissive", "brush-off" or "callous" (wording guard).

**Step 3 - repair and boundaries** (F24-P08, M26-P09, V29, V30; F21-P02, K01, V31, V32).

**Step 4 - people and the Felixa app**
- Three consented human raters and an adjudicator, agreement per code. A bar of 0.67 is only tentative; 0.8 is the usual firm bar. Felixa's be_validation.py already has criteria (kappa 0.6, 2 raters): use them or say why not.
- Felixa app only after D-10 and D-19 (legal), with MOD-01 (a standing rule). D-10 covers the 20 FBI alert candidates; where new warm IDs get approved is not stated, so ask.
- A cheaper app step, for you to approve: copy the tested Track definition into the weak A03 "Shows care" prompt (0/1, no criteria, weight 3, drives the Level-1 "Supportive" badge) and measure it with the PTB harness. Not tested.

**Your four questions, by step**

| Question | Answered by |
|---|---|
| 1. How do people respond when someone shows distress? | Step 1 (counts in one chat), step 2 (types) |
| 2. Which comments show dismissiveness, cruelty, exploitation, pressure? | Already there: engine and libraries by ID (section 5) |
| 3. Do these recur, intensify, change, improve over time? | Not answered. Needs history across chats; PTB keeps nothing between runs, so a storage decision first |
| 4. What exact evidence, and what stays uncertain? | Step 1b: message numbers, "may have missed: unknown", the "cannot see" line |

## 4. How your libraries are used

| Role | Entries |
|---|---|
| Someone tells of a difficulty (the opportunity) | S1 of F13-P07 ("A person discloses sensitive experience."), F25-P07 ("An affected participant reports impact."), M07-P07 ("A concern is described."), M01-P08 ("Someone expresses uncertainty."), M16-P06 ("A member raises harm."). E09-P05 / E09-P06 (a concern, the next relevant turn, who responded). Felixa app: BP215, be_stance "disclosure" and "help_seeking", D13 (development cases only) |
| Warm reply | F24-P04 (acknowledges the emotion), F24-P01 (clarifying question), F24-P03 (restates the other view), M01-P08 (specific reassurance), T05-P03 (support offered), E09-P06 (acknowledges the issue without punishing), F24-P08 + M26-P09 (apology, then follow-through); attribute A03 Empathetic; variables V28 acknowledgment_event, V27 clarification_response |
| Harm reply | A02 and B07 (engine); F25-P07 (impact minimised), M07-P07 (judgement disparaged), E09-P05 (reassurance without substance), T05-P04 (emotional support without practical help), F08-P03 (polite dismissal, repeated), L09-P04 (support inequality), L09-P05 (capacity concerns as weakness) |
| The "went down" line (today's Empathy) | F01-P01 Prosocial Collapse |
| Repetition, later | V53 recurrence_count; F08-P01, M16-P06, V33 (selective responsiveness; needs reply links) |
| Vulnerability used as leverage (MAN-01, pointers only) | FBI-009 (close; Critical per the check), F21-P04 (close), M24-P05 and M02-P10 (partial), FBI-035 (gambling only) |

- What step 1 takes from the libraries: IDs and names, shown beside the result (the engine already has a `library_link` field). The libraries do not do the detecting. The Analytics tab is reached at step 4.
- Library rules adopted as the reading's rules: a match is navigation, not a verdict; one turn alone is a candidate cue; missing reply links are recorded as missing; never subtract threat evidence for a warm tone.
- Never copy S5 text (coaching; DIAG-01). Trust, Leadership and Effectiveness stage text is templated; use names, classes and signatures only. E09-P05 and E09-P01 even share one example.
- **Library defect to report, not edit:** the Trust file labels T03-P04 "Deflecting responsibility to others", T07-P04 "Undisclosed conflict of interest", T09-P05 "Withdrawal of informal cooperation", T09-P12 "Mutual mistrust cycle" (clear), and T06-P11, T08-P02 (doubtful), as protective_or_constructive, with S5 "Maintain the constructive practice".

## 5. The 23 codes (full detail in MAPPING_v2.csv)

| Code | Decision | Where it already lives |
|---|---|---|
| EMP-01 Emotional recognition | Keep as reply type "acknowledges the feeling" (EMP-03 merged in) | F24-P04 (close), V28, A03 |
| EMP-02 Perspective-taking | Hold; pilot at step 2 | F24-P03 (close) |
| EMP-03 Emotional validation | Merge into EMP-01 | F24-P04 (partial) |
| EMP-04 Compassionate response | Keep as reply type "care or help" | T05-P03 (close), M01-P08 |
| EMP-05 Empathic curiosity | Keep as reply type "asks how they are" | F24-P01 (partial) |
| EMP-06 Empathic repair | Reuse; step 3 | F24-P08 (close), T11-P01, M26-P09, V29, V30 |
| CAL-01 Emotional minimization | Reuse | A02 (close; narrower: "feeling too big") |
| CAL-02 Ridicule of vulnerability | Reuse; hold the label | B07 (close); F13-P07 (partial; group stream) |
| CAL-03 Victim blaming | Reuse; hold the label | F07-P11, M08-P02 (partial) |
| CAL-04 Pleasure in suffering | Drop | F05-P05 (related only); laughing at a disclosure falls under CAL-02 |
| CAL-05 Dehumanizing | Reuse; read nothing new | F06-P12 (exact); human agreement only about 0.5 |
| CAL-06 Disregard after feedback | Merge into ACC-03 | F21-P02, M11-P01 |
| MAN-01 Vulnerability exploitation | Drop as a code; pointers | see section 4. A request after a disclosure is common and often authentic (M24-P05) |
| MAN-02 Emotional leverage | Reuse | M04-P01 (close); F01, F04 |
| MAN-03 Conditional care | Reuse | F08-P06, M16-P01 (close) |
| MAN-04 Coercive pressure | Pointer only; count only | M05-P01 (exact), FBI-001; set aside, never read |
| MAN-05 Triangulation | Reuse; defer (needs reply links) | F08-P08, M12-P01 (close) |
| MAN-06 Contradictory representation | Reuse; defer | PTB H03, H10 (exact); never infer deception from inconsistency |
| MAN-07 Concern used as leverage | Reuse | F08-P05, M02-P07 (close). Warm wording and pressure: two flags, side by side |
| ACC-01 Responsibility deflection | Merge with ACC-02 | F07-P01, M08-P01 (exact), PTB C05 |
| ACC-02 Blame shifting | Merge into ACC-01 | F07-P02, M08-P03 (close). "Contradicted by the conversation" is a check |
| ACC-03 Repeated disregard of boundaries | Reuse. Best supported | F21-P02, M11-P01, L12-P01, FBI-010 (exact); PTB K01, F02 |
| ACC-04 Retaliation after disclosure | Reuse (non-threat form only) | F13-P08, M11-P10 (close) |

The six non-code parts: opportunity step = keep, the core. 0-3 score = drop (pilot EPITOME's 0/1/2 for warm replies later; licence not checked). Evidence quotes = change (the AI returns message numbers, the server cuts the text from the held upload). Status and priority = replace by the Analytics axes, D-02 urgency and the High Risk tiers. Pattern measures = change (counts and denominators in one chat). Validation and integration = keep, made numeric, PTB-app first.

## 6. Conflicts and how they resolve

| Proposal | Conflict | Resolution |
|---|---|---|
| "Existing 0-3 framework" | None exists for behaviour strength; D-02, D-05 keep fields apart | Drop. Keep PTB's "how sure" 1-3 (the AI's own; counted at 2+) |
| Per-speaker rates | Messages, never people; PS-01 | Counts in one chat; no speaker labels; no rates, no ranks |
| 5 opportunities in 3 chats | No source; PTB keeps nothing between runs | Drop |
| Quotes with character offsets | PS-02: the Felixa app keeps a scrubbed, encrypted 30-day excerpt, only for heated or risk-matched messages; reports show counts, act names, message numbers | PTB: message numbers; the server cuts the text; nothing is kept |
| New EMP/CAL/MAN/ACC IDs | D-01 (one incident, one alert); D-10 open | Reference existing IDs. Any EMP stays a local candidate until you say where new warm IDs are approved |
| Model reads threats; priority route | Hand-off set-aside; D-11 | Set aside, counted, never shown as evidence; D-02 urgency words; no route |
| Disclosure is protected (D-07) and also the opportunity | | Judge the reply only; never flag the one who told |
| Warmth netted against harm | PTB: counter-evidence lowers a flag's confidence; High Risk: never subtract threat evidence | Two lists, never netted |
| Status "detected" | Analytics allows it only after validation | Say "moment"; you pick one status vocabulary |
| A separate app | START_HERE: "Do not create a separate app" | PTB-app is the test bench you chose; the Felixa app is the later home |

## 7. What can be said

| Stage | Can say | Cannot say |
|---|---|---|
| Today | Empathy Track: F1 0.81 on made-up chats (one AI family wrote, labelled and read them); direction right in 11 of 16 chats (about 44-86%, my arithmetic) | That it finds unresponsive people; any real-chat figure |
| Step 1 | Counts in this chat; agreement with agent labelers on made-up chats, with intervals (labeler agreement 0.96 is an upper bound) | Accuracy on real chats; a percent; "responsive" or "unresponsive" about anyone |
| Step 4 | "Agreement of N people on M consented messages", per code | Anything for a code below the bar |
| Never | | A person's empathy; "callous"; coaching (DIAG-01); 99 percent; a library match as a verdict |

## 8. What the two checks changed in my first draft

- The Trust label defect is six entries, not one.
- The Felixa app keeps a scrubbed 30-day excerpt for heated messages (PS-02); the "never wording" rule is for reports.
- D-01 is approved; only D-10 is open. MOD-01 is a standing rule, not a gate.
- The libraries do hold disclosure-then-reply skeletons (E09-P05/P06, M07-P07, M01-P08, F25-P07, M16-P06). Only the distress kind and a counted warm-reply type are missing. My first draft said "none exists".
- Match grades lowered: CAL-01 close (A02 is narrower), CAL-02 F13-P07 partial, ACC-04 J01 partial.
- Measure plan: count in 56 chats, relabel 32, write new ones only if the count is short.
- The new reading is a new question, not an improvement of the Track; recall is gated; the pairing is done on the server; no speaker labels; add, not replace; English first.

## 9. Decisions

Needed now (recommended answer first):
1. **Scope:** treat it as a new question, "what came back when someone told of a difficulty", and leave the Empathy Track unchanged? Yes.
2. **Unit:** one moment in one chat; counts with message numbers; no speaker labels? Yes.
3. **Who labels:** agents on made-up chats first, then a 100-pair check by two people; real chats only with the consent of everyone in them? Yes.

Parked, with my answer: cross-chat history (no, until a storage decision); propose EMP candidates to the library after the pilot (yes; ask where they are approved); drop 0-3 (yes); hold EMP-02, drop CAL-04, MAN-01 as pointers only (yes); EPITOME definitions only until its licence is checked (yes); languages (English first); the A03 port in the Felixa app (offer later).

## 10. Not verified

The 2025 study behind 0.29 and the other research figures (taken from my reading notes); EPITOME per-part F1; whether Felixa's D13 is validated (its own evidence says development cases only); what D-10 covers (the source document is not in the repo); the .docx and .pdf copies of the libraries; legal points (questions only). The hand-read counts (54 messages, one reader), the intervals and the 100-answered-moments guess are mine and indicative. I did not test the server-side pairing or the A03 port. Match grades are my reading of names and stage text.
