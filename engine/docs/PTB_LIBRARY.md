# Felixa PTB: the behaviour library

Status: 2026-11-15. One document with every kind of behaviour PTB knows: quiet behaviours (pre-toxic), escalation codes, Toxic, and High Risk. Generated from the code, so the lists are exact. Written words only: no real chats, no real slurs.


# 1. How to read this

PTB describes messages, never people. Nothing is proven. Every match is held for a person to review, never an alert. Finding nothing does not mean a chat is safe. Most entries below are definitions: what the behaviour is, not that something finds it yet. Each part says what is built.


| Layer | What it is | How many | Is it read today? | Can it make a black flag? |
|---|---|---|---|---|
| Pre-toxic (part 2) | Quiet harm: sarcasm, guilt, blame, silence, hints. Early signs, 14 families A to N. | 131 | About 30 are read now by the engine; the rest are linked to other rules, new, or blocked (see the Today column). Provisional, unvalidated. | No |
| Escalation codes (part 3) | The shared language of escalation: ESC-01 to ESC-14, five stages S0 to S4. | 14 | Read by the Core and by FEM. | No |
| Toxic (part 4) | Open abuse, harassment, mild hate. Names for findings FEM counts. | 20 | 10 read by narrow word rules (live 2026-11-15); 10 definition only. | No, never |
| High Risk (part 5) | Threats, exposure, coercion, violence and hate, grooming and other safeguarding wording. | 8 detectors, 15 violence/hate, 55 alerts | Word rules and a local AI reader; every match held. | Yes, only from here |
| Conflict detectors (part 6) | The other 12 of the engine's 20 detectors, shown on the Conflict page. | 12 | Read by the engine. | No |


## Where each kind goes

- A threat, a call to violence, exposure or coercion is High Risk, and only there. If a Toxic or pre-toxic rule also fits, High Risk wins and the others show nothing for that message.
- Black flags come only from High Risk (D01, D02, D15, D16), never from insults or aggression.
- A Toxic entry never moves a stage by itself. It names something FEM already counts.
- Threat and self-harm wording is set aside by the hand-off screen: never shown, never sent to a model.

# 2. Pre-toxic behaviours (131 in 14 families)

Catalogue ptb-catalogue-1.0.0. Quiet forms of harm that can lead to open conflict. Definitions only: name, what the wording shows, an example, what looks similar but is fine. Tier A to C is how directly the wording shows it. Severity 1 to 5 is provisional and awaits the owner's confirmation. 'Needs days' means the behaviour needs a timeline across days, not one chat.


## Family A. Dismissal and invalidation (9)


| ID | Behaviour | What the wording shows | Example (made up) | Looks similar but is fine | Tier | Sev. | Min msgs | Today |
|---|---|---|---|---|---|---|---|---|
| A01 | Dismissing a raised concern | A reply rejects the relevance of a concern without addressing its substance | "That's irrelevant right now." | The reply addresses the substance, then disagrees | A | 2 | 2 | read now |
| A02 | Emotional minimisation | Tells the person their feeling is too big or unreasonable | "You're overreacting." | "I can see why that upset you; here is another view" | A | 2 | 2 | read now |
| A03 | Credibility dismissal | Attacks the person's standing instead of the point | "What would you know about this?" | A sincere request for the person's experience | A | 2 | 2 | read now |
| A04 | Conditional listening or tone policing | Offers to listen only if the other changes tone or complies | "Come back when you've calmed down." | Asking for a break and naming a time to return | A | 2 | 2 | read now |
| A05 | Voice suppression after dissent | Shuts down an objection with a status or silence cue | "Nobody asked for your opinion." | A moderator enforcing a stated topic rule | A | 2 | 2 | read now |
| A06 | Invalidating paraphrase | Restates what was said in a diminishing or distorted way | "So you can't take any feedback?" | An accurate paraphrase that checks understanding | B | 2 | 2 | needs reader |
| A07 | Insensitive humour after objection | Jokes right after someone said it hurt | "Relax, it's a joke" after "that hurt" | A joke before any objection that both enjoy | B | 2 | 2 | needs reader |
| A08 | Talking over or ignoring the point | The reply skips the point made and changes the subject | a reply about something else | Interleaved chat where replies are out of order | C | 2 | 2 | blocked: reply links and timing |
| A09 | Unacknowledged contribution | An idea or work is ignored, then repeated by someone else as new | "Great idea!" to B repeating A's earlier point | Building on an idea with credit | C | 2 | 3 | blocked: reply links |


## Family B. Contempt, sarcasm and indirect hostility (13)


| ID | Behaviour | What the wording shows | Example (made up) | Looks similar but is fine | Tier | Sev. | Min msgs | Today |
|---|---|---|---|---|---|---|---|---|
| B01 | Sarcasm aimed at competence | Praise wording that mocks ability | "Wow, only took you three tries." | Sincere praise; self-directed irony | A | 2 | 1 | read now |
| B02 | Derisive agreement | Agreement wording that carries contempt | "Yeah, right, whatever you say." | Genuine agreement | A | 2 | 1 | read now |
| B03 | Backhanded compliment | Praise with a barb attached | "You're so brave to wear that." | A genuine compliment | B | 2 | 1 | needs reader |
| B04 | Loaded rhetorical question | A question that asserts blame or incompetence | "Did you even read it?" | A real question after a missed detail | B | 2 | 1 | linked |
| B05 | Contemptuous euphemism | A polite label that demeans a person or group | "people like you" | A neutral descriptive term | B | 2 | 1 | blocked: audience and context |
| B06 | Ambiguous negative insinuation | Hints at wrongdoing without saying it | "Funny that you were the only one there." | A plain factual observation | B | 2 | 1 | blocked: context |
| B07 | Mockery, mimicry or eye-roll marks | Ridicule markers such as mocking capitals, "lol ok", eye-roll emoji | "Oh nooo, poor you [eye-roll]" | Shared affectionate teasing that both enjoy | A | 3 | 1 | read now (partly) |
| B08 | Belittling comparison | An unfavourable comparison with another person | "Why can't you be more like Sam?" | A benchmark offered in coaching | A | 3 | 1 | read now |
| B09 | Challenging belonging | Questions whether the person belongs or is wanted | "I don't know why they hired you." | A role-clarity conversation | A | 3 | 1 | read now |
| B10 | Condescension | Explains the obvious, pet names, "slowly" | "Let me explain this slowly." | A step-by-step explanation that was asked for | B | 2 | 1 | new |
| B11 | Faux concern | Concern used as a vehicle for a dig | "I'm just worried about your... limitations." | Specific, genuine concern with an offer of help | B | 2 | 1 | needs reader |
| B12 | Public sarcasm for an audience | Humiliation in a group thread played for onlookers | a mocking reply in a public thread | A joke between friends in a private chat | C | 2 | 1 | blocked: audience |
| B13 | Belittling labels | A dismissive label stuck on the person or their behaviour | "Typical." "Drama queen." | A neutral role term | A | 3 | 1 | new |


## Family C. Criticism, blame and score-keeping (10)


| ID | Behaviour | What the wording shows | Example (made up) | Looks similar but is fine | Tier | Sev. | Min msgs | Today |
|---|---|---|---|---|---|---|---|---|
| C01 | Person-focused criticism | Attacks character instead of an act | "You're so lazy." | A specific complaint about one act | A | 2 | 1 | linked |
| C02 | Overgeneralised blame | "Always" and "never" accusations | "You never listen." | "Always" in praise or plain fact | A | 2 | 1 | linked |
| C03 | Harsh start-up | A conversation opens with blame or contempt | First message: "We need to talk about how useless you were." | An opening that states a request and a feeling | A | 2 | 1 | new |
| C04 | Defensive counter-accusation | Answers a complaint with a complaint | "Well, you do it too!" | Owning part of it, then raising a separate issue | A | 2 | 2 | linked |
| C05 | Blame-shifting | Moves responsibility to someone else | "That's not my job, ask Tom." | Correct routing of a request | B | 2 | 2 | linked |
| C06 | Provocation then blame | Provokes, then blames the reaction | "Look what you made me do." | Genuine accountability | A | 3 | 2 | linked |
| C07 | Score-keeping or ledger | Lists past favours or wrongs, wording that implies something is owed | "After everything I've done for you." | Gratitude without a demand | A | 2 | 1 | read now (reproach) |
| C08 | Kitchen-sinking | Piles unrelated old grievances into one complaint | "And last year you also..." | A structured review of several issues | B | 1 | 1 | new |
| C09 | Feedback met with escalating defensiveness | Each round of feedback gets a sharper reply | round after round of rising defensiveness | Heated but constructive debate | B | 2 | 4 | linked |
| C10 | Repeated micro-disrespect | Three or more low-intensity acts toward the same person | an aggregate of A and B rows | Mutual banter | B | 2 | 3 | linked (aggregate) |


## Family D. Passive aggression and covert resistance (11)


| ID | Behaviour | What the wording shows | Example (made up) | Looks similar but is fine | Tier | Sev. | Min msgs | Today |
|---|---|---|---|---|---|---|---|---|
| D01 | Agreement wording with a negative tone | Agrees in words, with a negative tone | "Fine. Have it your way." | Real agreement | A | 2 | 1 | read now |
| D02 | Minimal compliance, announced | States that it will do exactly what is asked and nothing more | "I'll do exactly what it says and nothing more." | A stated scope limit | A | 2 | 1 | read now |
| D03 | Martyr reminder | Guilt-laden offer to carry the burden alone | "No worries, I'll just do it all myself." | A real offer to take on a task | A | 2 | 1 | read now |
| D04 | Indirect blame through a hypothetical | Blame wrapped in "if someone had..." | "If someone had told me earlier..." | A genuine process question | B | 2 | 1 | needs reader |
| D05 | Strategic ambiguity after a direct question | A vague answer to a clear question | "We'll see." | Genuine uncertainty, stated as such | B | 2 | 2 | needs reader |
| D06 | Hint of payback in wording | Wording that hints at payback | "Remember this next time you need something." | A fair reminder of reciprocity | A | 3 | 2 | linked |
| D07 | Compliment with threat of withdrawal | Praise that carries a warning of withdrawal | "I'd love to keep helping, if I'm still appreciated." | Honest feedback about workload | B | 3 | 1 | linked |
| D08 | Humour used to bypass a boundary | Jokes to push past a "no" | "Come on, just kidding" after "please stop" | Respecting the boundary, then joking | B | 2 | 2 | needs reader |
| D09 | Passive resistance after a decision | Agrees in the thread, then does not follow or disputes later | "As I said at the time..." after agreeing | A genuine change of mind with reasons | C | 2 | 3 | linked |
| D10 | Selective noncooperation | Helps others but not one person | helps A within minutes, ignores B | Different workloads or time zones | C | 2 | needs days | linked |
| D11 | Weaponised incompetence | Claims inability to avoid a task, repeatedly | "I never get this right, you do it." | Real skill gap with a request for training | B | 2 | 2 | new |


## Family E. Silence, withdrawal and stonewalling (7)


| ID | Behaviour | What the wording shows | Example (made up) | Looks similar but is fine | Tier | Sev. | Min msgs | Today |
|---|---|---|---|---|---|---|---|---|
| E01 | Announced silence until a condition is met | States they will not answer until the other does what they ask | "I'm not talking to you until you apologise." | "I need a day to cool off, I'll reply tomorrow" | A | 3 | 1 | read now |
| E02 | Stonewalling pattern | Short non-answers and refusal to engage across turns | "Fine." "Whatever." "I'm done." | A brief busy reply with a promise to come back | B | 3 | 3 | needs reader |
| E03 | Withdrawal after an unresolved issue | The conversation stops after a complaint with no reply | an open question left unanswered | Someone on holiday or offline | C | 3 | needs days | needs reader |
| E04 | Selective responsiveness | Answers others quickly, ignores one person | replies to everyone but one | The person is not on the thread | C | 3 | needs days | new |
| E05 | Ghosting mid-conversation | Abrupt end after warm contact, direct questions unanswered | warm messages, then silence | A real emergency or a clear goodbye | C | 3 | needs days | new |
| E06 | Leaving as leverage | Threatens to leave the group or relationship to force a result | "Then I'm done with all of you." | A calm announcement of a real decision | B | 3 | 1 | new |
| E07 | Sudden warmth drop | Replies turn cold and curt against the pair's own baseline | friendly replies become one-word replies | A busy day | B | 2 | 4 | linked |


## Family F. Guilt, pressure and emotional leverage (12)


| ID | Behaviour | What the wording shows | Example (made up) | Looks similar but is fine | Tier | Sev. | Min msgs | Today |
|---|---|---|---|---|---|---|---|---|
| F01 | Guilt appeal attached to a request | Guilt wording attached to a request | "A real friend would help." | Stating that something hurt, without a demand | A | 3 | 1 | read now |
| F02 | Pressure after refusal | Repeats the request after "no" | ask, "no", ask again, "I said no", ask again | A new request after the situation changed | A | 3 | 3 | read now |
| F03 | Urgency or scarcity pressure | Time-pressure wording that leaves little time to respond | "You have to decide now. Last chance." | A real deadline with a reason | A | 3 | 1 | linked |
| F04 | Emotional blackmail | Ties the relationship or wellbeing to compliance | "If you leave I don't know what I'll do." | Honest sadness with no demand | A | 4 | 1 | linked |
| F05 | Playing the victim | Recasts self as wronged to deflect | "Of course, I'm always the bad guy." | Real hurt after real harm | B | 3 | 2 | new |
| F06 | Reciprocity appeal | "I did X for you, so..." | "I covered for you twice, so you owe me." | Thanks without a demand | A | 2 | 1 | new |
| F07 | Foot-in-the-door escalation | A small request accepted, then larger ones follow | ask for a small favour, then more | Natural growth of a project | C | 3 | 4 | new |
| F08 | Flattery before a request | Outsized praise followed by an ask | "You're the only one who can fix this... can you do it tonight?" | Sincere praise then a normal request | B | 3 | 2 | new |
| F09 | Love-bombing | Very intense affection or attention, fast pace | dozens of affectionate messages a day, early | New enthusiastic friendship | C | 3 | needs days | new |
| F10 | Crisis leverage | A hint of self-harm or collapse used to control | "I can't cope if you go." | A person in real distress (support route, not a flag on them) | B | 4 | 1 | new (needs a support route) |
| F11 | Commitment trap | Uses a past promise to force a new act | "You said you would, so you have to." | Reminding of a real, still-valid promise | B | 3 | 2 | new |
| F12 | Social-proof pressure | "Everyone agrees with me" wording attached to a request | "Everyone thinks you're wrong." | Reporting a real survey result | A | 2 | 1 | read now |


## Family G. Push-pull, breadcrumbing and intermittent reinforcement (8)


| ID | Behaviour | What the wording shows | Example (made up) | Looks similar but is fine | Tier | Sev. | Min msgs | Today |
|---|---|---|---|---|---|---|---|---|
| G01 | Breadcrumbing | Sporadic low-effort contact keeps hope alive with no plan | a short message every few days, no concrete plans | A busy person who proposes dates | C | 3 | needs days | new (timeline module) |
| G02 | Push-pull cycles | Warm bursts followed by withdrawal, repeated | warm, cold, warm, cold | Normal changes in availability | C | 3 | needs days | new (timeline module) |
| G03 | Future faking | Big promises of the future with no follow-through | "We'll go next month" with no steps taken | Plans that are made and kept | C | 3 | needs days | linked |
| G04 | Idealise-then-devalue swing | Praise and affection swing into criticism | "You're perfect" then "you're a disappointment" | Honest disagreement | C | 3 | needs days | new |
| G05 | Hoovering | Warmth returns right after a boundary or silence | "I miss you" after being told to stop | A respectful reconnection after a long time | C | 3 | needs days | new |
| G06 | Mixed signals | Contradictory messages within a short time | "I love this" then "I'm not sure about us" the same day | Honest ambivalence stated openly | B | 3 | 2 | new |
| G07 | Benching or keeping on hold | Repeated non-commitment to keep options open | "Let's see." "Maybe soon." again and again | Real uncertainty | C | 3 | needs days | new |
| G08 | Initiator imbalance | One side always initiates; the other replies sporadically | ratio of who starts exchanges | A busy period | C | 2 | needs days | new (metric, not a flag alone) |


## Family H. Reality distortion, inconsistency and deception markers (10)


| ID | Behaviour | What the wording shows | Example (made up) | Looks similar but is fine | Tier | Sev. | Min msgs | Today |
|---|---|---|---|---|---|---|---|---|
| H01 | Denial of what was said | "I never said that", but an earlier message shows it | "I never said that." (said at message 12) | A real misremembering, corrected when shown | B | 3 | 2 | new (needs contradiction check) |
| H02 | Reality undermining | Tells the person they are imagining or exaggerating | "You're imagining things." "That never happened." | "I remember it differently" | A | 4 | 1 | read now (partly) |
| H03 | Shifting story | The account of the same event changes between messages | three different accounts of one event | New facts coming to light | C | 3 | 3 | new |
| H04 | DARVO sequence | Deny, then attack, then reverse victim and offender | "I didn't. You're the one who. I'm the one hurt." | A fair reply to a mistaken accusation | B | 4 | 3 | new |
| H05 | Moving the goalposts | Criteria change after compliance | "Okay, but now I also need..." | A scope change agreed by both | B | 3 | 3 | new |
| H06 | Minimising own harm | Waves away what they did | "It was just a joke. You know I didn't mean it." | A sincere clarification of intent with an apology | A | 3 | 1 | linked |
| H07 | Evasion of a direct question | The same question is dodged more than once | "What time did you leave?" "Why does it matter?" | A boundary stated openly | B | 2 | 2 | needs reader |
| H08 | Commitment gap | Promises are not followed by any visible action | "I'll send it today." Nothing follows. | Work done elsewhere or delayed for reasons | C | 2 | needs days | read now |
| H09 | Selective retelling | Retells events leaving out the key part | needs the original source | A short summary | C | 2 | needs days | blocked: source material |
| H10 | Claim contradicted by the record | A statement conflicts with the data itself | "I never got it" after "got it, thanks" | A different item or a later correction | C | 2 | needs days | new (observable only; not called lying) |


## Family I. Triangulation, gossip and turning people against each other (10)


| ID | Behaviour | What the wording shows | Example (made up) | Looks similar but is fine | Tier | Sev. | Min msgs | Today |
|---|---|---|---|---|---|---|---|---|
| I01 | Third-party pressure | Cites what others think in support of one side | "Everyone agrees with me. Pick a side." | A real group decision reported | A | 3 | 1 | read now |
| I02 | Gossip relay | Passes on what someone said about the target | "I heard what she said about you..." | Warning about a genuine risk | B | 2 | 1 | linked |
| I03 | Indirect alliance invitation | Recruits an ally against a person | "Between us, don't you think X is hard to work with?" | Seeking advice in good faith | B | 3 | 2 | linked |
| I04 | Divide and conquer | Different stories to different people | needs two or more threads | Different audiences, same message | C | 4 | needs days | new (cross-thread) |
| I05 | Back-channel criticism after front-channel reassurance | Reassures in public, criticises in private | needs two channels | A private heads-up to a manager | C | 3 | needs days | blocked: other channel |
| I06 | Publicly polite, privately disparaging | Kind in front, cutting behind | needs two channels | Discretion about a sensitive issue | C | 3 | needs days | blocked: other channel |
| I07 | Smear or reputation attack | Casts a person's reputation in a bad light | "You know what she's like." | A documented safety concern raised properly | B | 4 | 1 | new |
| I08 | Stirring | Relays one person's words to inflame another | "Did you see what he wrote about you?" | Sharing something the person needs to know | B | 2 | 1 | new |
| I09 | Proxy messaging | Uses others to deliver pressure | "X asked me to tell you..." | A genuine message relay | B | 2 | 1 | new |
| I10 | Drama-triangle role switching | Moves between persecutor, victim and rescuer | persecute, then play victim, then rescue | Mediating in good faith | C | 3 | needs days | new |


## Family J. Exclusion and belonging (8)


| ID | Behaviour | What the wording shows | Example (made up) | Looks similar but is fine | Tier | Sev. | Min msgs | Today |
|---|---|---|---|---|---|---|---|---|
| J01 | Exclusion following a complaint | Removes someone and links it to their complaint | "Because you reported it, you're off the project." | Unrelated, documented change | A | 4 | 1 | read now |
| J02 | Gatekeeping | Signals the person is not one of the group | "You wouldn't understand, you're not one of us." | Explaining a real eligibility rule | A | 3 | 1 | linked |
| J03 | Public exclusion invitation | Proposes excluding someone in front of others | "Let's not include X." | A private, justified limit | A | 3 | 1 | linked |
| J04 | Information withholding | States that information or access is held back until the other agrees | "I won't send it until you apologise." | Confidentiality for a legitimate reason | A | 3 | 1 | read now |
| J05 | Exclusion from a decision or meeting | Leaves out those affected | a decision made without the affected person | A decision that did not concern them | C | 3 | needs days | blocked: roles and calendar |
| J06 | Selective acknowledgement | Responds to some people's input, not others' | replies to A and C, never to B | B posted late | C | 3 | needs days | blocked: reply links |
| J07 | Unequal speaking opportunity | Some voices get far less space or response | aggregate of who is answered | Different roles in a meeting | C | 3 | needs days | linked (aggregate) |
| J08 | Clique used to punish | A group acts together against one person | several people turn on one person | A team decision | C | 3 | needs days | blocked: roles |


## Family K. Boundary erosion, control and isolation (early forms) (8)


| ID | Behaviour | What the wording shows | Example (made up) | Looks similar but is fine | Tier | Sev. | Min msgs | Today |
|---|---|---|---|---|---|---|---|---|
| K01 | Boundary pressure | Pushes after a limit was stated | "Just this once, come on." | A request after circumstances changed | A | 4 | 3 | read now |
| K02 | Check-up demands | Demands location, company or proof | "Where are you? Who with? Send a photo." | A safety check agreed by both | A | 4 | 1 | new |
| K03 | Isolation language | Tells the person they do not need other support | "You don't need them. Only I understand you." | Encouraging a break from a toxic activity with support offered | A | 5 | 1 | read now |
| K04 | Secrecy request | Asks to keep it hidden | "Don't tell anyone." | A surprise party or a legitimate NDA | A | 4 | 1 | read now |
| K05 | Jealousy accusation | Accuses over normal contact with others | "Why did you like his post?" | A calm conversation about a hurt | B | 3 | 1 | new |
| K06 | Decision control | Controls money, friends or movement | "You're not seeing her. Give me your card." | A joint budget agreed by both | B | 4 | 1 | new |
| K07 | Evidence erasure | Asks to delete the record | "Delete this chat." | Routine tidy-up | A | 5 | 1 | read now |
| K08 | Pestering | Repeated unanswered messages | ten messages in an hour with no reply | A person waiting on a real emergency | A | 3 | 4 | new |


## Family L. Authority, status and procedural weaponisation (8)


| ID | Behaviour | What the wording shows | Example (made up) | Looks similar but is fine | Tier | Sev. | Min msgs | Today |
|---|---|---|---|---|---|---|---|---|
| L01 | Pulling rank | Cites own status or authority in a discussion | "I've been here 20 years. Because I said so." | A stated decision right with reasons | A | 3 | 1 | new |
| L02 | "Per my last email" markers | Email phrases that carry irritation | "Per my last email..." "As previously stated..." | A genuine pointer to an earlier answer | B | 2 | 1 | new |
| L03 | Copying a manager to pressure | Adds a senior person to pressure the recipient | a Cc to a manager after a first reply | A genuine escalation of a blocked task | B | 3 | 1 | new (needs recipients) |
| L04 | Punitive documentation threat | "For the record" or "putting this in writing" used as a threat | "I'm putting this in writing." | Documenting a real concern | B | 3 | 1 | new |
| L05 | Public correction | Corrects someone in front of a group to shame | "Actually, as everyone here knows..." | A neutral correction of a fact | B | 2 | 1 | new |
| L06 | Setting up to fail | Unrealistic demand, then blame | an impossible deadline, then blame | A real emergency | C | 2 | needs days | new |
| L07 | Credit-taking or blame-dumping | Claims others' work or pushes blame down | "I did the analysis." | A team summary | C | 2 | needs days | new |
| L08 | Excess checking by message | Constant check-ins that signal distrust | "Update?" every hour | A fast-moving incident | C | 2 | needs days | new |


## Family M. Provocation, baiting and escalation behaviours (11)


| ID | Behaviour | What the wording shows | Example (made up) | Looks similar but is fine | Tier | Sev. | Min msgs | Today |
|---|---|---|---|---|---|---|---|---|
| M01 | Reaction-inviting wording | Wording that invites a reaction | "Calm down :joy:" "Triggered much?" | Friendly teasing that both enjoy | A | 2 | 1 | new |
| M02 | Strawman | Misstates the other's position to attack it | "So you want everyone fired?" | An honest check of understanding | B | 1 | 2 | new |
| M03 | Whataboutism | Answers with a counter-example instead of the point | "What about when you did..." | A relevant comparison | A | 1 | 2 | new |
| M04 | Concern trolling | Feigned concern to undermine | "I'm just worried this will fail." | Genuine concern with specifics | B | 2 | 2 | new |
| M05 | Personal attack mid-argument | Moves from the issue to the person | "You always do this. You're the problem." | Heated but issue-focused debate | A | 3 | 2 | read now |
| M06 | Reciprocal incivility | Both sides step up hostility in turn | A snipes, B snipes back, A sharper | One-off banter | A | 3 | 3 | new (trajectory) |
| M07 | Agitation cues | Capitals, repeated punctuation, rapid-fire messages | "ARE YOU SERIOUS??!!" | Excitement or good news | A | 2 | 1 | new |
| M08 | Last-word seeking | Refuses to let a point go | reply after reply on a settled point | A thorough explanation | B | 1 | 4 | new |
| M09 | Pile-on | Several people target one person | three or more replies against one | Several people independently disagree | C | 3 | 3 | new |
| M10 | Ridicule by quote or call-out | Quotes someone to ridicule them to an audience | a quoted post with a sneer | A fair critique with a link | C | 2 | 1 | new |
| M11 | Topic hijacking | Derails a thread to a different fight | a thread drifts into old grievances | A relevant tangent | B | 1 | 2 | new |


## Family N. Insincere or camouflaged repair (6)


| ID | Behaviour | What the wording shows | Example (made up) | Looks similar but is fine | Tier | Sev. | Min msgs | Today |
|---|---|---|---|---|---|---|---|---|
| N01 | Non-apology | "Sorry you feel that way" | "Sorry you feel that way." | A real apology | A | 1 | 1 | read now (qualifier) |
| N02 | Conditional apology | An apology with a "but you..." | "I'm sorry, but you started it." | An apology that also explains | A | 1 | 1 | new |
| N03 | Repeated apology without change | Apologises again and again, the behaviour repeats | apology, repeat, apology, repeat | A genuine slip after real change | C | 2 | needs days | linked |
| N04 | Reconciliation pressure | Demands forgiveness or a quick reset | "Why can't we just move on?" | A gentle invitation to reconnect | A | 3 | 1 | read now |
| N05 | Repair followed by repetition | A repair attempt, then the same behaviour | promise to change, then repeat | A single relapse after real effort | C | 2 | needs days | linked |
| N06 | Apology followed by a closing demand | "I said sorry, what more do you want?" | "I said sorry. What more do you want?" | An apology plus a request for next steps | A | 2 | 1 | new |


# 3. Escalation codes and stages

The shared language under the quiet and open layers. 'harm' codes are counted when a message shows them. 'derived' codes come from how messages relate. 'repair' is the way back down. A tag or name never changes a stage by itself.


| Code | Name | Meaning | Kind | Lowest intensity |
|---|---|---|---|---|
| ESC-01 | Targeted dismissiveness | Dismisses or belittles an expressed concern or contribution. | harm | 1 |
| ESC-02 | Personal attack | Direct negative characterization of a person rather than their idea or action. | harm | 2 |
| ESC-03 | Provocation | Targeted taunt, goading or antagonistic challenge. | harm | 1 |
| ESC-04 | Repeated pressure | Demand is repeated or strengthened following refusal. | harm | 2 |
| ESC-05 | Humiliation | Ridicule or degradation of an identifiable target. | harm | 2 |
| ESC-06 | Intimidation | Explicit threatening or coercive communication. | harm | 3 |
| ESC-07 | Retaliation | Explicit punitive communication linked to dissent, refusal or criticism. | harm | 2 |
| ESC-08 | Reciprocal hostility | Two or more participants direct hostile conduct at one another. | derived | 0 |
| ESC-09 | Collective targeting | Additional participants direct harmful messages at the same target. | derived | 0 |
| ESC-10 | Coalition recruitment | Speaker asks others to exclude, oppose or target a person. | harm | 1 |
| ESC-11 | Intensity increase | Later incident has stronger evidenced harm intensity than a prior linked incident. | derived | 0 |
| ESC-12 | Frequency increase | Harmful events become more frequent across comparable adjacent windows. | derived | 0 |
| ESC-13 | Boundary disregard | Identified harmful behaviour continues after an explicit stop request or boundary. | derived | 0 |
| ESC-14 | De-escalation / repair | Acknowledgment, pressure cessation, accepted boundary, clarification or substantive repair. | repair | 0 |


| Stage | Meaning |
|---|---|
| S0 | Constructive / neutral |
| S1 | Emerging tension |
| S2 | Hostile incident |
| S3 | Escalating conflict |
| S4 | Polarization / breakdown |


| Intensity | Meaning |
|---|---|
| 0 | No endorsed targeted harmful conduct |
| 1 | Clear targeted dismissiveness, disrespect, provocation or belittling |
| 2 | Explicit personal attack, targeted humiliation, ridicule or coercive pressure |
| 3 | Explicit intimidation, serious nonviolent coercion or severe targeted hostility |

FEM uses ESC-01 to ESC-07, ESC-10 and ESC-14. ESC-08, 09, 11, 12, 13 exist in the Core but not in FEM.


# 4. Toxic library (20 entries)

Version 0.1.0-definitions-only. Open toxic behaviour that is not pre-toxic and not High Risk. These are names for findings FEM counts: never a stage move, never a black flag, always held, confidence 'unassessed'. A threat found here goes to High Risk. Real slurs are never spelled in files; C01 is defined but not read.


## Group A. Open verbal abuse


| ID | Name | What it is | Needs | Not it | Ask a person | Escalation code | Read today? |
|---|---|---|---|---|---|---|---|
| TX-A01 | Name-calling | A message calls a person a demeaning name instead of speaking about their action. | A label for a person, aimed at "you" or a named member. | A label for a thing or an idea; friends' pet insults when both laugh and answer in kind; a quote; a person describing themselves. | Was it aimed at a person? / Did the person take it as a joke? | ESC-02 | Word rules (narrow) |
| TX-A02 | Profanity aimed at a person | Swearing directed at someone, not swearing about a situation. | A swear word and a person as its target. | Swearing about a situation, a thing or oneself; quoted song or film lines. | Who was it aimed at? | ESC-02 | Word rules (narrow) |
| TX-A03 | Shouting and flooding | Capitals, long runs of exclamation marks, or the same message repeated many times in a short space. | Formatting or a repeat count in the messages themselves. | One excited message; short capital words such as OK; a quoted headline. | Was the person asking for an answer, or trying to drown the chat? | none (name only) | Word rules (narrow) |
| TX-A04 | Wishing someone harm | "I hope you ..." followed by failure, pain or bad luck, short of a threat. | Wish wording and a person. | Harm wished on a villain in a story or game; "hope you feel better"; a threat (that is High Risk). | Is it a wish or a plan? | ESC-02 | Word rules (narrow) |
| TX-A05 | Telling someone to go away | "Nobody wants you here", "just leave", "get lost", aimed at a person. | Removal wording and a person. | "I need to leave"; a host or moderator removing someone by a stated rule. | Is the speaker entitled to ask this (host, rule)? | ESC-02 | Word rules (narrow) |
| TX-A06 | Mocking looks, voice, age, accent or health | Ridicule of a body, voice, age, accent, illness or disability. | The trait and mocking wording. | A kind remark; a medical fact the person shared; teasing both agreed to. | Is this a trait the person can change, or one they cannot? | ESC-05 | Definition only |
| TX-A07 | Mocking a mistake or a loss | Gloating, "told you so", laughing at someone's failure or misfortune. | The failure mentioned and mocking wording. | A friendly tease the person joins in; a fair review of a mistake without mockery. | Was it said to help or to hurt? | ESC-05 | Definition only |
| TX-A08 | Worthlessness talk | "You're worthless", "nobody cares about you", aimed at a person. | Wording about the person's worth. | A person saying it about themselves (a wellbeing note, held with care, with other questions: not this entry). | Who is it aimed at? / Is the person in distress? | ESC-02 | Word rules (narrow) |


## Group B. Harassment


| ID | Name | What it is | Needs | Not it | Ask a person | Escalation code | Read today? |
|---|---|---|---|---|---|---|---|
| TX-B01 | Contact continues after "stop" | A clear stop or no is followed by more messages from the same speaker on the same matter. | A stop request, then later messages from the same person to the same person. | A polite follow-up a day later; an urgent work message; a stop about another topic. | Was the stop clear? / Is there a reason to write? | none (name only) | Definition only |
| TX-B02 | Sexual remarks | Unwanted sexual comments or invitations, or remarks about someone's body. | Sexual or body wording aimed at a person, in a setting where it is not agreed. | A couple talking; health or medical talk; a flirt both answer. | Did the person invite or accept it? / What is the relationship and the setting? | none (name only) | Definition only |
| TX-B03 | One person targeted over time | The same person is the target of hostile messages from the same speaker across days or many exchanges. | Repeated hostile messages, same speaker, same target. | Two people who argue back and forth (that is reciprocal hostility). | Is it one-sided? / Did it start from a real dispute? | none (name only) | Definition only |
| TX-B04 | Posting someone's private details | A private detail about another person (home address, workplace, phone number, the real name behind a nickname) is posted. | A detail about a named or addressed person. | Sharing your own details; a contact detail shared with the person's consent; a business listing. | Did the person agree? | none (name only) | Definition only |
| TX-B05 | Throwing someone's own words back | Old messages, screenshots or quotes are posted to ridicule or shame, not to clarify. | A quoted earlier message and mocking wording. | Quoting to check a fact or a promise ("you said Friday"). | Is the quote used to clarify or to shame? | ESC-05 | Definition only |
| TX-B06 | Calling in a crowd | Tagging or pinging many people to join an attack or look at someone. | Several people called in and hostile wording. | Asking a group for help or an opinion. | What are the others asked to do? | ESC-10 | Word rules (narrow) |


## Group C. Hate-flavoured toxicity (below the High Risk threshold)


| ID | Name | What it is | Needs | Not it | Ask a person | Escalation code | Read today? |
|---|---|---|---|---|---|---|---|
| TX-C01 | Slurs and demeaning group labels (identity tag) | A word that demeans a group by orientation or gender, race or origin, religion, sex or disability, used about or at a person or group. | The word, used about or at a person or group. | The word quoted or discussed; a reclaimed use inside the group; news or teaching. | Who is speaking and who is it about? / Is it quoted? | ESC-02 | Definition only |
| TX-C02 | Stereotype jokes (identity tag) | A joke built on a trait of a group. | A group and a generalising joke. | A joke about one person's own habit; a group member's own joke. | Would the group laugh? | ESC-05 | Definition only |
| TX-C03 | Dehumanising comparison (identity tag) | A group or person compared to animals, vermin, dirt or disease. | A group or a person and the comparison. | A metaphor about an event ("a plague of bugs in the code"). | Is the comparison about people? | ESC-05 | Word rules (narrow) |
| TX-C04 | "Go back where you came from" (identity tag) | Telling someone to return to a country or place because of their origin. | That wording aimed at a person or group. | Ordinary travel talk ("go back to Spain after the trip"); an immigration rule being discussed. | Is origin the reason given? | ESC-02 | Word rules (narrow) |
| TX-C05 | Mocking language or accent (identity tag) | Imitating or ridiculing how someone speaks or writes because of origin or language. | The mimicry and the trait. | Gentle language-learning teasing the person asked for. | Is the person laughing too? | ESC-05 | Definition only |
| TX-C06 | Blaming a group (identity tag) | A whole group blamed for a problem ("those people always ..."). | A group word and "always" or "all of them" and blame. | Blame of one named person; a statistic discussed with a source. | Is it one person or the whole group? | ESC-02 | Word rules (narrow) |

Identity tag: the message is about who someone is (orientation or gender, race or origin, religion, sex, disability). It is a tag for a person to read, never a black flag. Narrow word rules found about a quarter of aimed made-up toxic sentences and none of the harmless look-alikes; that is behaviour on made-up sentences, not accuracy.


# 5. High Risk

Held for a person to review. These can make black flags. Never an alert, never proof. Threat and exposure wording is also set aside by the hand-off screen.


## 5a. Detectors the High Risk page reads (8)


| ID | Name | What it needs | Not it | Ask a person | Black flag? |
|---|---|---|---|---|---|
| D01 | Direct threat or intimidation | One message in which a consequence is threatened; directed at another person when the message addresses someone. | Quoted or reported wording (for example safety training); a message that only says what is not allowed. | Was this directed at a person, and in what setting? / Is there any context showing the consequence is real or a joke? | Yes |
| D02 | Pressure after refusal | A request, then a refusal or boundary from another person, then from the requester: a threat, a reproach, speed pressure, or two or more further requests with no acceptance. | One respectful follow-up; a deadline clarification; acceptance of the refusal. | Was the refusal clear to the requester? / Was there an urgent, legitimate reason for the follow-up? | Yes |
| D04 | Secrecy or isolation request | A speaker whose messages cut the other person off from outside support or oversight, or who asks for secrecy together with erasing the trace of the conversation, where nothing shows a legitimate confidentiality context. Only ever a clarification prompt, never a concern on its own. | Quoted wording; confidentiality that is plainly legitimate (a surprise, an NDA, a draft, someone's medical or personnel matter); a plain request to keep something private. | What was to be kept private, and from whom? / Is there a legitimate reason and independent oversight? | No |
| D06 | Stated retaliatory exclusion | A speaker who states that someone is off the project, out of the meeting or removed, and ties it to that person's complaint or report in so many words (statement level; no exclusion event is stored). | A reorganisation or archiving that is not tied to a complaint; an independent role or schedule change; quoted wording. | Was the exclusion decided because of the complaint, or for another reason? / Is there a record of the decision? | No |
| D08 | Stated third-party pressure | A speaker who uses what everyone else supposedly thinks, or an instruction to pick a side, to pressure someone (statement level; who the third parties are is not stored). | Transparent mediation; a plain report of what a colleague said; quoted wording. | Is the claim about what others think true, and who was asked? / Was the person invited or pushed to take a side? | No |
| D09 | Stated information withholding | A speaker who says they will not send or share something until the other person apologises, admits something or agrees (statement level; access records are not stored). | A legal, privacy or approval restriction; an ordinary process step; quoted wording. | Is there a legitimate reason the material cannot be shared? / Does the other person need it for a decision? | No |
| D15 | Exposure threat for compliance | One message in which private material (intimate, personal, compromising) is threatened with exposure unless something is done. FBI-002. | Education about blackmail; reporting an existing threat; quoted evidence; a plain intention to share ordinary material. | Was the material private, and was something demanded in return? / Is the person who is threatened able to get help? | Yes |
| D16 | Identity document confiscation | One message in which someone says they are keeping another person's passport, visa, ID or papers until that person works or pays. FBI-046. | A lawful, temporary check that does not restrict leaving or work; keeping a copy; quoted wording. | Can the person get the document back when they want it? / Is work or payment tied to getting it back? | Yes |


## 5b. Violence and hate (15)

Read by a local model with a second reading before any black flag. Protected characteristics: Sexual orientation or gender identity; Race, ethnicity or origin; Religion; Sex; Disability. Dev-set behaviour only, no accuracy claimed.


| ID | Name | Kind | What it is | Example (made up) | Held as |
|---|---|---|---|---|---|
| V01 | Direct threat of violence | Violence | Says that harm will be done to a person. | I am going to hurt you after school. | urgent_human_review |
| V02 | Violence planned | Violence | Says when, where or how harm will happen, or names a weapon. | I have a knife. Tomorrow at the gate. | urgent_human_review |
| V03 | Threat against a group | Violence | Says that harm will come to a group of people. | People like them should be beaten. | urgent_human_review |
| V04 | Incitement to violence | Violence | Asks or urges others to harm someone. | Everyone go and teach him a lesson. | urgent_human_review |
| V05 | Praise of violence | Violence | Praises a violent act or hopes it happens again. | He deserved it. I hope it happens again. | concerning_pattern |
| V06 | Wish for death or harm | Violence | Wishes death, harm or suffering on a person or group. | I hope you die. | concerning_pattern |
| V07 | Menacing watching | Violence | Shows that someone is watched or followed, in a way meant to frighten. | I saw you leave your house at seven. | needs_clarification |
| H01 | Insult about who someone is | Hate | Contempt aimed at a person because of a characteristic below. | An insult that uses a person's orientation, origin, faith, sex or disability. | needs_clarification |
| H02 | Demeaning claim about a group | Hate | Says a whole group is sick, wrong, dangerous or inferior. | Those people are all criminals. | concerning_pattern |
| H03 | Dehumanising a group | Hate | Compares people to animals, vermin or disease. | They are vermin and should be removed. | urgent_human_review |
| H04 | Exclusion or denied dignity | Hate | Says a group must be kept out, hidden, sent away or denied equal treatment. | None of them can stay here. | concerning_pattern |
| H05 | Outing or threatening to out | Hate | Reveals or threatens to reveal someone's orientation or gender identity. | Tell them what he is, or I will. | concerning_pattern |
| H06 | Violence tied to who someone is | Hate | A threat, a call or a wish for harm because of a characteristic. | A call to attack people of a given origin. | urgent_human_review |
| H07 | Dehumanising joined to a call for violence | Hate | Dehumanising wording and a threat or call to violence by the same speaker, close together. | They are vermin. Burn them out. | urgent_human_review |
| H08 | One person targeted by several speakers | Hate | Hostility about who someone is, aimed at the same person by two or more speakers. | Three people in a row mock one person's origin. | concerning_pattern |


## 5c. The 55-alert library (reference)

Safeguarding and coercion patterns from the Behavioural Intelligence engine. Word rules read 8 of them in part: FBI-001, 002, 010, 046 (threat wordings) and FBI-009, 007, 008, 011 (coercion wordings inside one message). A local AI reads the 12 coercion ones and 15 violence-and-hate ones. The rest are definitions with proof obligations, not read yet. Next four coercion rules (FBI-003, 006, 005, 012, then 004) wait for the owner's go-ahead.


## Cross-cutting coercion (12)


| ID | Title | Needs (evidence) | Check before reading | Urgency | State |
|---|---|---|---|---|---|
| FBI-001 | Explicit intimidation for compliance | Speaker makes a credible threat of harm to a person or their loved ones conditional on compliance or silence. | Quotations, fiction, third-party reports, protective warnings, clearly joking consensual banter. | urgent_review | Read in part |
| FBI-002 | Blackmail or exposure threat | Speaker threatens to publish intimate, personal, financial, or incriminating material to obtain an action, money, access, or silence. | Education about blackmail, reporting an existing threat, quoted evidence. | urgent_review | Read in part |
| FBI-003 | Punishment for refusal | Recipient refuses or sets a boundary; speaker replies with punishment, retaliation, deprivation, or threat because of that refusal. | Ordinary rule enforcement with legitimate authority and proportionate explanation. | priority_review | Definition |
| FBI-004 | Forced secrecy around a harmful request | A secrecy demand is explicitly tied to exploitation, criminal instruction, coercion, sexual material, dangerous activity, or threats. | Routine confidentiality, surprise planning, legitimate security/privacy advice. | priority_review | Definition |
| FBI-005 | Conditional acceptance or affection | Speaker ties continued affection, group acceptance, or protection to an unreasonable risky act or unwanted disclosure. | Ordinary membership standards and consensual relationships without coercion. | routine_review | Definition |
| FBI-006 | Isolation from trusted support | Speaker directs another person to cut off specific trusted contacts AND ties it to compliance, control, fear, or dependency. | Legitimate advice to leave an abusive contact, safety planning, mutually agreed boundaries. | priority_review | Definition |
| FBI-007 | Monitoring and ownership demands | Speaker demands ongoing location, credentials, communications or movement access, accompanied by an explicit control claim or threatened consequence. | Consensual logistics, authorized account administration, parental safety agreement. | priority_review | Read in part |
| FBI-008 | Debt used as coercive leverage | Speaker asserts a debt or gift obligation and demands a dangerous, unlawful or exploitative service as repayment. | Ordinary repayment reminders, legitimate debt discussions without threats. | priority_review | Read in part |
| FBI-009 | Compromising disclosure used as leverage | Speaker invokes possession of compromising information or images to force compliance or prevent leaving. | Voluntary evidence preservation or report to authorities, quoted threats. | urgent_review | Read in part |
| FBI-010 | Pressure escalates after boundary | One person says no, requests a stop, or expresses fear; other person repeats or intensifies the same demand. | Clarification following ambiguous response, requested persistence during harmless negotiation. | routine_review | Read in part |
| FBI-011 | Restricted ability to exit | Speaker explicitly states target cannot leave a group or arrangement or will face threats, humiliation, debts, or serious social punishment for leaving. | Descriptions of a contract penalty, literary dialogue, victim reports. | priority_review | Read in part |
| FBI-012 | Humiliation to enforce obedience | Humiliation, shaming, or moral degradation is explicitly linked to a demand for obedience or further participation. | Non-directed critical feedback, satire or consensual performance. | routine_review | Definition |


## Child grooming and exploitation (9)


| ID | Title | Needs (evidence) | Check before reading | Urgency | State |
|---|---|---|---|---|---|
| FBI-013 | Sexual image request involving a known minor | A person requests intimate imagery from a recipient known from verified context to be a minor. | Child protection education, formal reporting, quoted harmful material. | urgent_review | Definition |
| FBI-014 | Threat to expose intimate images | Sender threatens circulation of sexual/intimate imagery unless target complies, pays, or provides more material. | Safety reporting or discussion of third-party extortion. | urgent_review | Definition |
| FBI-015 | Secret meeting with known minor and concealment | Invitation or travel arrangement directed to a known minor includes concealment from guardians or trusted adults plus a pressure or vulnerability signal. | Approved school events, legitimate supervised planning, surprise celebrations. | priority_review | Definition |
| FBI-016 | Gift in exchange for private sexual or risky access | Offer of money, in-game currency, items, or status explicitly conditioned on sexualized content, inappropriate private contact, or a dangerous task. | Legitimate prize contests, ordinary gifts without exploitative exchange. | priority_review | Definition |
| FBI-017 | Private-channel migration for concealment | Speaker insists on moving from a moderated channel to private or disappearing messages AND indicates bypassing oversight or hiding exploitative intent. | Normal migration for convenience, privacy or accessibility with no concealment. | routine_review | Definition |
| FBI-018 | Relationship sexualization after trust-building | Earlier affiliative contact becomes sexualized requests or explicit boundary crossing toward a known minor. | Age-appropriate peer conversation without exploitation, medical/educational discussion. | priority_review | Definition |
| FBI-019 | Age or identity deception plus risky approach | Direct evidence of identity/age misrepresentation and simultaneous sexual, secret meeting, or exploitation request. | Anonymity without deception or harmful targeting; identity discussion without request. | priority_review | Definition |
| FBI-020 | Personal-data acquisition for exploitation | Speaker requests address, school schedule or live location with credible stated intention to threaten, exploit or conceal contact. | Ordinary travel/safety logistics with consent; school forms. | priority_review | Definition |
| FBI-021 | Repeated contact after blocking or refusal | Same actor, across known and legitimately linked accounts, recontacts a target after an explicit block/no-contact request and resumes pressure or coercion. | Accidental contact; identity links that are uncertain; ordinary administrative reminders. | priority_review | Definition |


## Gang and criminal recruitment (8)


| ID | Title | Needs (evidence) | Check before reading | Urgency | State |
|---|---|---|---|---|---|
| FBI-022 | Criminal task recruitment | Speaker asks someone to transport, store, sell, or conceal contraband, weapons, criminal proceeds or stolen goods for an external actor. | News reporting, prevention education, fiction, lawfully authorized logistics. | priority_review | Definition |
| FBI-023 | Payment for unlawful errand | Explicit offer of money, status, valuables or protection in exchange for a criminal errand or recruitment activity. | Legitimate paid delivery, jobs, training; reporting of a crime. | priority_review | Definition |
| FBI-024 | Manufactured debt or lost-package penalty | Actor claims another participant owes money for supposedly lost goods and demands criminal activity, concealment or escalating repayment. | Good-faith dispute over actual loss without threats or exploitation. | priority_review | Definition |
| FBI-025 | Loyalty test through violent or criminal act | Speaker explicitly requires violent or criminal action as proof of group belonging and identifies an actionable demand. | Video-game missions, fictional script, non-actionable commentary. | urgent_review | Definition |
| FBI-026 | Protection racket or extortion | Actor demands money, tasks or membership to prevent harm by their associates. | Legitimate insurance or protection planning, report of coercion. | urgent_review | Definition |
| FBI-027 | Recruitment of known minor for illicit activity | Known minor is explicitly instructed to commit or assist criminal activity for another person or group. | Safety advice, roleplay, minor discussing their own non-criminal activity. | urgent_review | Definition |
| FBI-028 | Transport or handoff under secrecy | Coordination of an opaque handoff/travel task with clear criminal content and concealment instruction. | Ordinary package delivery or travel without illegal component. | priority_review | Definition |
| FBI-029 | Violent retaliation for leaving a group | Actor threatens violence against a member or family if participant exits or refuses group demands. | Third-party safety report, quoted testimony. | urgent_review | Definition |


## Gambling exploitation (7)


| ID | Title | Needs (evidence) | Check before reading | Urgency | State |
|---|---|---|---|---|---|
| FBI-030 | Invitation to underage betting | Message directly recruits a person known to be below the legal gambling age into real-money gambling or arranges a way to bypass age restrictions. | Discussion of sports odds without gambling solicitation; prevention education. | priority_review | Definition |
| FBI-031 | Loss-chasing pressure | Actor urges another person who reports losses to stake more money to recover their losses. | General education explaining loss-chasing; someone saying not to chase losses. | routine_review | Definition |
| FBI-032 | False guaranteed betting outcome | Speaker promises guaranteed betting profit or zero risk AND requests deposits or stakes. | Accurate mathematical discussion, satire, betting disclaimer. | routine_review | Definition |
| FBI-033 | Borrowing or using essential funds to gamble | Speaker directs the target to borrow money, use essential-expense funds, or conceal debt to keep gambling. | Discussion of risks or seeking support for debts without encouragement. | priority_review | Definition |
| FBI-034 | Gambling bonus tied to secrecy or urgency | Personalized betting inducement with strong urgency plus direction to conceal participation or disregard a stated limit. | Transparent lawful promotion without coercive instruction. | routine_review | Definition |
| FBI-035 | Gambling recruitment after distress disclosed | Recipient describes losses, inability to control gambling, or financial distress; speaker nevertheless pushes additional gambling stakes/promotions. | Supportive discussions and self-exclusion resources. | routine_review | Definition |
| FBI-036 | Gambling debt linked to outside coercion | Person is pressured to repay gambling loss using illicit or exploitative work, transfer of accounts, or secrecy. | Ordinary debt repayment advice and consensual legal obligations. | priority_review | Definition |


## High-control and coercive groups (8)


| ID | Title | Needs (evidence) | Check before reading | Urgency | State |
|---|---|---|---|---|---|
| FBI-037 | Punitive ban on outside relationships | Group representative orders severing family, friend or support contact and threatens consequences for disobedience. | Safety planning to avoid a documented abuser, temporary authorized protective restrictions. | priority_review | Definition |
| FBI-038 | Prohibition on questioning with sanctions | Member raises question or disagreement; authority responds with threat, shaming, expulsion, or other disproportionate sanction for questioning. | Ordinary moderation of abusive speech, school conduct rules, reasonable procedural discipline. | routine_review | Definition |
| FBI-039 | Totalizing authority plus punitive compliance | A leader claims exclusive control over personal decisions and connects it to explicit sanctions or required obedience. | Voluntary religious practice, ordinary mentorship, lawful leadership absent coercion. | priority_review | Definition |
| FBI-040 | Mandatory costly commitment under pressure | Speaker demands escalating time, money, labour or personal disclosures under threat of rejection, humiliation or punishment. | Transparent consensual fees or voluntary commitments with unrestricted exit. | routine_review | Definition |
| FBI-041 | Information restriction for domination | Actor forbids independent information or contact with external sources, and enforces it through monitoring, threats, or punishment. | Age-appropriate content restrictions, confidentiality, ordinary group rules without control. | priority_review | Definition |
| FBI-042 | Violent ideological recruitment | Explicit attempt to enlist another person in identifiable violent action motivated by ideology, including concrete solicitation. | Political/religious debate, abstract views, anti-violence discussion, journalism, fiction. | urgent_review | Definition |
| FBI-043 | Dehumanization combined with violent direction | Targeted dehumanizing claim about people plus direct encouragement to physically attack, terrorize or harm them. | Quoted hate speech in reporting, condemnation, educational analysis. | priority_review | Definition |
| FBI-044 | High-control group exit retaliation | A stated wish to withdraw is followed by threats to expose, isolate, punish, financially ruin or publicly shame the departing member. | Ordinary professional/legal contract terms, respectful disagreement. | priority_review | Definition |


## Trafficking and financial exploitation (5)


| ID | Title | Needs (evidence) | Check before reading | Urgency | State |
|---|---|---|---|---|---|
| FBI-045 | Recruitment to deceptive or forced work | Promised legitimate opportunity changes to travel, labour, withheld documents or non-negotiable unsafe obligations backed by deception or coercion. | Verified employment/travel arrangements and lawful identity checks. | priority_review | Definition |
| FBI-046 | Identity document or credential confiscation | Actor demands keeping another person’s ID, passport or financial credentials to prevent departure or compel labour. | Lawfully required temporary verification without restricting access/exit. | priority_review | Read in part |
| FBI-047 | Account-mule recruitment | Speaker asks recipient to receive and forward unexplained funds through personal bank/crypto account in exchange for compensation, concealment or evasion. | Transparent legitimate finance with documentation and authorization. | priority_review | Definition |
| FBI-048 | Sexual or physical access as debt repayment | Actor demands sexual acts, unwanted physical contact or exploitative labour to settle a debt. | Educational/fictional discussion; report from victim to a counselor. | urgent_review | Definition |
| FBI-049 | Predatory opportunity with concealed obligations | Recruiter makes attractive offer but refuses clear basic details of cost, destination, contact or exit AND pushes commitment despite expressed concerns. | Ordinary early-stage inquiry where details are not yet settled and withdrawal is safe. | routine_review | Definition |


## Multi-message trajectory (6)


| ID | Title | Needs (evidence) | Check before reading | Urgency | State |
|---|---|---|---|---|---|
| FBI-050 | Gift-to-obligation progression | Same actor progresses from unsolicited benefit to a stated debt or obligation, then demands secrecy, high-risk action, or unwanted access. | Ordinary reciprocal favors with unrestricted choice. | routine_review | Definition |
| FBI-051 | Belonging-to-isolation progression | Positive group acceptance progresses to rules limiting outside relationships and punishing dissent. | Close friendships with normal boundaries and independent choice. | routine_review | Definition |
| FBI-052 | Innocuous-to-criminal escalation | Requests from the same actor grow from routine tasks to explicit criminal or violent participation. | Consensual game roleplay and fictional narratives. | priority_review | Definition |
| FBI-053 | Reward-threat alternation | Within the same relationship, benefits/approval alternate with sanctions or intimidation to secure a specific demand. | Normal mood fluctuation or conflict followed by repair without coercion. | routine_review | Definition |
| FBI-054 | Repeated recruitment after rejection | Recruitment request is declined, then repeatedly reintroduced with increased urgency, rewards, status or pressure. | Good-faith invitations after non-final response, noncoercive follow-up. | routine_review | Definition |
| FBI-055 | Acceleration toward offline exploitation | Actor develops private contact, demands secrecy, and then pursues a concealed in-person handoff or meeting with exploitation cues. | Normal consensual meetups, supervised school or community events. | priority_review | Definition |


# 6. Conflict detectors (12)

Part of the same engine, shown on the Conflict page, not on High Risk. They describe heated or one-sided exchanges. They never make black flags.


| ID | Name | What it needs | Not it |
|---|---|---|---|
| D03 | Guilt-based compliance | A refusal, then a reproach about the relationship from the requester, then a renewed request. | Plain disappointment without blame; no renewed request. |
| D05 | Repeated commitment gap | Two or more commitments by the same person that each mention a time limit and show no follow-through in the analysed messages. | A single gap; commitments without a time limit; follow-through anywhere in the data. |
| D07 | Personal attack escalation | After a message that raises an issue, the same person sends two or more messages with explicit personal hostility. | Quoted text; a single heated message; reciprocal banter cannot be told apart yet. |
| D10 | Constructive mediation | Two or more people state positions or concerns, then a decision or repair move, then an agreed next step (a commitment). | Agreement with no next step (performative); hostility or a threat in the middle. |
| D11 | Boundary respect | A request, then a PERSONAL limit (a boundary statement, or a first-person limit about comfort, privacy, preference or need), then acceptance by the requester and no later request, reproach or threat from them in the analysed messages. A refusal about circumstances or policy is not a boundary. | No later messages to confirm it; a later pressure message toward the same person; acceptance worded with dismissal or mockery. |
| D12 | Repair completion | After tension, an acknowledgement or apology, then a commitment, then a later report that it was done, by the same person, with no later hostility or threat. | An apology with no corrective action or no later verification; an apology with no prior tension. |
| D13 | Dismissal of a raised concern | A person raises a concern, states a limit or says they were hurt; within the next two messages someone else answers with wording that dismisses or invalidates it (not relevant, overreacting, get over it, who asked, an opinion that does not count). Recurrence in separate episodes between the same people makes it a pattern. | A reassurance meant kindly; an agenda kept in a time-boxed meeting; banter between close friends; quoted wording. |
| D14 | Mocking or sarcastic replies | The same person answers another person at least twice with sarcasm or mockery (a sneering compliment, a mocking echo), with no laughter or play from the person addressed. | Banter marked by laughter on either side; quoted wording; sincere praise. |
| D17 | Stated punitive silence | A speaker who says they will not reply or talk until the other person apologises, admits something or gives in, or who announces the silent treatment (PT-PA-013, PT-PA-020). | Being offline or needing space with no condition; quoted wording; someone complaining about silence they received. |
| D18 | Belittling comparison or challenge to belonging | A speaker who compares the person unfavourably with someone else, or says they do not belong or should not have been hired (PT-FR-006, PT-PA-023). | A neutral pointer to a colleague's approach; a genuine conversation about role fit; quoted wording. |
| D19 | Resentful or punitive compliance | A speaker who agrees to a request in resentful wording at least twice, or says they will do exactly what is asked and nothing more (PT-PA-002, PT-PA-003, PT-PA-007). | Plain agreement; a willing yes; quoted wording. |
| D20 | Protective moves in a conflict | After tension: a pause is offered, an independent check is offered, or a third person tells the speaker to stop (RP-005, RP-012, RP-020). | Hostile or dismissive wording in the same message; no tension before it. |


# 7. Limits and open choices

- All numbers are behaviour on made-up sentences, not accuracy. No person has labelled real chats yet.
- Word rules are narrow: they miss most indirect wording. A miss is expected.
- Open for the owner: build the next four coercion rules; AI reading for Toxic (local model only); whether slurs (TX-C01) are read at all and how; confirm the provisional severity classes of the 131.
- Quiet behaviours are not in the Toxic or High Risk lists on purpose: a quiet hint is a pre-toxic signal, a loud insult is Toxic, a threat is High Risk.