# Where T, I, E, B and D fall in each of the 39 patterns

**Draft, 2026-11-28, written by Claude and not validated.** The engine's Pattern Library stores each pattern's steps but does not say which step carries which mark, so this table is a proposal for the owner to review. It lives in `docs/pattern_tieb.json`, and `accuracy/study/test_pattern_tieb.py` checks that every step exists and that the marks follow the order rule inside each pattern.

**The rule used.** Marks follow the project's rules: T once, I and E may repeat, B once, T never on the same step as I or E, and the first T comes before the first I, the first I before or at the first E, and the first E before B.
- **T** (tension): the first step where the mood cools or someone signals a problem: a limit or no, a cold reply, a deflection, silence, a doubt, a complaint, a failure or mistake called out.
- **I** (incident): the first step that pushes against that signal or attacks: asking again after a no, going past a limit, a criticism, a threat, blame, an insult.
- **E** (escalation): a later step that repeats or raises it: hitting back, a harder message, more people joining, a bigger threat, asking anyway.
- **B** (breakdown): a step where the exchange stops working: quitting, going quiet after a fight, being left alone.
- **D** (de-escalation): a step that calms: softening, calling for calm, saying sorry, stepping back.

| # | Code | Pattern | T | I | E | B | D |
|---|---|---|---|---|---|---|---|
| 1 | PAR | Pressure loop after a no | Says no or not now (`decline`) | Asks again (`reask`) | Asks anyway (`ask_after`) | – | Steps back (`stepback`) |
| 2 | ASB | Asking on after a clear step back | States a limit (`stepback`) | Asks anyway (`ask_after`) | Asks again (`ask_again`) | – | – |
| 3 | PWD | Pursue and withdraw | Holds back (`holdback`) | Reaches again (`reach_again`) | – | – | – |
| 4 | PSH | Push and pull | Moves away (`distance`) | Reaches out (`chase`) | – | – | – |
| 5 | GAR | Guilt cycle | Says no or not now (`decline`) | Shows hurt or loss (`guilt`) | Asks again (`reask`) | – | Softens or explains (`soften`) |
| 6 | LBM | Intensity surge | Very strong words (`intense`) | More of it (`more`) | – | – | – |
| 7 | IRW | Unpredictable warmth | Cool reply (`cool`) | – | – | – | – |
| 8 | FUT | Promises without follow-through | Asks about it (`chase`) | Drops or delays (`drop`) | – | – | – |
| 9 | MVG | Moving the goalposts | – | Asks for more (`raise`) | – | – | – |
| 10 | SDC | Side channel and secrecy | – | – | – | – | – |
| 11 | INU | Hints about other people | – | Drops a hint (`hint`) | Hints again (`hint_again`) | – | – |
| 12 | BTS | Boundary testing in small steps | Sets a limit (`limit`) | Asks for less (`small`) | Goes past it (`cross`) | – | – |
| 13 | MXS | Mixed signals | Cool or clear no (`cool`) | – | – | – | – |
| 14 | OVR | Dodging a request for clarity | Changes the subject (`deflect`) | Asks again (`request_again`) | – | – | – |
| 15 | BRG | Bargaining and incentives | Says no or not now (`decline`) | Offers something (`offer`) | – | – | – |
| 16 | CHA | Charm, then ask | – | Asks for something (`ask`) | – | – | – |
| 17 | BLS | Turning it back | Turns it back (`blame`) | Raises it again (`concern_again`) | – | – | – |
| 18 | SLP | Pressure by silence or coldness | Cold or quiet (`cold`) | – | – | – | Says sorry or asks again (`yield`) |
| 19 | ING | Nudging away from other people | – | Remarks on others (`nudge`) | Again (`nudge_again`) | – | – |
| 20 | RFN | Turning a no into a test | Says no or not now (`decline`) | Calls it a test (`reframe`) | Asks again (`reask`) | – | – |
| 21 | APR | Sorry, then again | – | Goes further (`go_further`) | Says it again (`again`) | – | Says sorry (`sorry`) |
| 22 | PRB | Questions about money or ownership | – | Asks again (`probe_again`) | Adds a hint (`follow_up`) | – | – |
| 23 | TFT | Hitting back, round after round | – | Hostile message (`hostile`) | Hits back (`hit_back`) | – | – |
| 24 | CDC | Criticism, defence, then contempt | – | Criticises the person (`criticism`) | Defends or counters (`defence`) | Goes quiet (`quiet`) | – |
| 25 | FRP | A calm-down attempt that fails | – | Brushes it off (`rebuff`) | Fight resumes (`resume`) | – | Calls for calm (`calm`) |
| 26 | PLO | Many messages on one person | – | Criticises someone (`criticise`) | Others join in (`join`) | – | – |
| 27 | SCG | Blame that lands on one member | A loss or mistake (`failure`) | Blames one member (`blame`) | Others repeat it (`repeat`) | Left alone (`alone`) | – |
| 28 | IGN | A member nobody answers | Nobody replies (`no_reply`) | Talk moves on (`moves_on`) | – | Goes quiet (`quiet`) | – |
| 29 | HUN | A request for help with no answer | No answer (`wait`) | Asks again or drops it (`again`) | – | – | – |
| 30 | DSD | A doubt that gets shut down | Voices a doubt (`doubt`) | Dismissed or mocked (`dismiss`) | – | Goes quiet (`quiet`) | – |
| 31 | MSP | A tone that spreads | – | A negative message (`negative`) | Replies match it (`match`) | – | – |
| 32 | UVT | Us against them | Stronger wording (`stronger`) | Names an outside group (`outside`) | Attacks disagreement (`disagree`) | – | – |
| 33 | UTL | Demand, threat, bigger threat | Refuses (`refuse`) | Threatens (`threat`) | Bigger threat or exit (`bigger`) | – | – |
| 34 | TLT | Mistake, blame, blame back, quit | Calls out a mistake (`mistake`) | Passes blame (`blame`) | Blame comes back (`back`) | Mutes or leaves (`quit`) | – |
| 35 | IMP | Insult after a missed promise | Points at the delay (`late`) | Says always or never (`always`) | Insults the person (`insult`) | – | – |
| 36 | CAQ | Contempt after a question | Complains about the asking (`complain`) | Insults or rejects (`reject`) | – | – | Asks to pause (`pause`) |
| 37 | CTT | Conditional threat | States a limit (`limit`) | If-then message (`threat`) | – | Goes quiet (`quiet`) | – |
| 38 | PTH | Pressure to hostility | Says no (`no`) | Asks again with a jab (`jab`) | Brushes the no aside (`dismiss`) | – | – |
| 39 | DTA | Debt, then attack | Pushes back (`push`) | Holds it up as a debt (`debt`) | Attacks the person (`attack`) | – | – |

## What the table shows

- **12 of 39 patterns have a step for each of T, I and E.** The other 27 lack one, most often E, because their steps describe pressure or a mood and never a fight.
- **The rule 'a pattern needs T, I and E' counts marks in the chat, not steps in the pattern.** A chat can carry all three marks over a pattern whose own steps lack one. The table shows where the marks usually fall. It is not a requirement on the library.
- **Ten patterns need fewer than 3 steps by the library's own `min_steps`** (side_channel, insinuation and isolation_nudging need 1; asking_after_stepback, future_faking, deflect_clarity, bargaining, charm_then_ask, blame_shifting and probing need 2). They cannot satisfy T, I and E from their own steps alone.
- **B appears in only 6 patterns,** and D in 6. Most patterns end before a breakdown or a calming step.
- **Judgement calls to check:** `silence_pressure` step `yield` reads 'says sorry or asks again' and is marked D, but it could be I when it asks again. `criticism_cascade` has no T, because the criticism comes first. `love_bombing` and `intermittent_reward` are warm patterns, so their T and I are loose fits.

## Patterns that lack a step for T, I or E

- Pursue and withdraw (`pursue_withdraw`): no E
- Push and pull (`push_pull`): no E
- Intensity surge (`love_bombing`): no E
- Unpredictable warmth (`intermittent_reward`): no I, E
- Promises without follow-through (`future_faking`): no E
- Moving the goalposts (`moving_goalposts`): no T, E
- Side channel and secrecy (`side_channel`): no T, I, E
- Hints about other people (`insinuation`): no T
- Mixed signals (`hot_cold`): no I, E
- Dodging a request for clarity (`deflect_clarity`): no E
- Bargaining and incentives (`bargaining`): no E
- Charm, then ask (`charm_then_ask`): no T, E
- Turning it back (`blame_shifting`): no E
- Pressure by silence or coldness (`silence_pressure`): no I, E
- Nudging away from other people (`isolation_nudging`): no T
- Sorry, then again (`apology_repeat`): no T
- Questions about money or ownership (`probing`): no T
- Hitting back, round after round (`tit_for_tat`): no T
- Criticism, defence, then contempt (`criticism_cascade`): no T
- A calm-down attempt that fails (`failed_repair`): no T
- Many messages on one person (`pile_on`): no T
- A member nobody answers (`ignored_in_group`): no E
- A request for help with no answer (`help_unanswered`): no E
- A doubt that gets shut down (`dissent_shut_down`): no E
- A tone that spreads (`mood_spread`): no T
- Contempt after a question (`contempt_after_question`): no E
- Conditional threat (`conditional_threat`): no E
