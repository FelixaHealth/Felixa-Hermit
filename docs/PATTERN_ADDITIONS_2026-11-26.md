# Pattern Library additions, 2026-11-26

Owner decision (2026-11-26): add 12 patterns to the Pattern Library so Felixa can see how conflict builds and how a group behaves, not only one person pressing another. The library was frozen; this is the owner's explicit approval to unfreeze it for these 12 entries. Nothing else in the library changes, and no published result is recomputed.

A pattern needs several steps in order (owner rule: T, I and E show the steps, one message is a mark, not a pattern). Every entry below has 3 to 4 steps, so `min_steps` is 3 for all except where noted.

Status of every new entry: **new, not validated on real chats.** The wording, steps and detectors are written. No accuracy number exists. The research base is listed so a reviewer can check it. The ratings were checked on 2026-11-26 against sources found by web search (see "Research check" at the end). Only abstracts and search excerpts were read, not full papers. No study tests any of the 12 step sequences as a whole in chat text; the evidence is for their parts, so none of the 12 is validated.

All wording follows `tests/test_patterns.py`: plain words, sentences of at most 25 words, no motive, no label for a person, none of the banned words (cues, spec, tier, band, shadow, heuristic, dyad, gaslight, narciss...). Texts describe messages, never people.

Roles are parts in the exchange. Group patterns use a role that several people can play (the `group` or `joining` role).

| # | key | Name (plain) | Scope | Code | Hue family |
|---|---|---|---|---|---|
| 1 | `tit_for_tat` | Hitting back, round after round | pair | TFT | red |
| 2 | `criticism_cascade` | Criticism, defence, then contempt | pair | CDC | red |
| 3 | `failed_repair` | A calm-down attempt that fails | pair or group | FRP | red |
| 4 | `pile_on` | Many messages on one person | group | PLO | pink |
| 5 | `scapegoating` | Blame that lands on one member | group | SCG | pink |
| 6 | `ignored_in_group` | A member nobody answers | group | IGN | blue |
| 7 | `help_unanswered` | A request for help with no answer | group | HUN | blue |
| 8 | `dissent_shut_down` | A doubt that gets shut down | group | DSD | violet |
| 9 | `mood_spread` | A tone that spreads | group | MSP | orange |
| 10 | `us_vs_them` | Us against them | group | UVT | violet |
| 11 | `ultimatum_ladder` | Demand, threat, bigger threat | pair or group | UTL | red |
| 12 | `tilt_spiral` | Mistake, blame, blame back, quit | group (games) | TLT | orange |

Codes must not collide with any code already used in `hermit-app/index.html` (the badge data in `bpt-src`, `PCODE`) or in `engine/docs/PTB_LIBRARY.md`. If one collides, change the new code and record the change here.

## The 12 entries

Format: roles; steps as `key | role | label | text` (`{who}` and `{other}` as in `patterns.py`); categories are keys of the 12 Focus questions in `categories.py`; research base; what the text shows; harmless look-alikes.

### 1. tit_for_tat: Hitting back, round after round
- Definition: One side sends a hostile message, the other answers in kind or harder, and the first answers harder again.
- Roles: `starting` (the one who starts), `answering` (the one who answers).
- Steps: `hostile | starting | Hostile message | {who} sends a hostile message` ; `hit_back | answering | Hits back | {who} answers in kind or harder` ; `harder | starting | Harder again | {who} answers harder again`.
- min_steps 3. Categories: provocation, conflict.
- Research: negative reciprocity in couples' conflict (Margolin and Wampold 1981; Cordova et al. 1993) and in negotiation (Brett, Shapiro and Lytle 1998). **Moderate** (was Strong). Reciprocity is well supported in couples. The step "harder again" and chat text are not tested. Rapoport and Axelrod's tit-for-tat is dropped as a base: it mirrors, and starts cooperative.
- Shows in text: alternating speakers, each message at least as hostile as the one before.
- Look-alikes: friends trading jokes that both enjoy; a heated but fair argument that stays level.

### 2. criticism_cascade: Criticism, defence, then contempt
- Definition: One side criticises the other as a person, the reply defends or counters, then mockery or an eye-roll follows and one side goes quiet.
- Roles: `criticising`, `answering`.
- Steps: `criticism | criticising | Criticises the person | {who} criticises {other} as a person, not one act` ; `defence | answering | Defends or counters | {who} defends or counters` ; `contempt | criticising | Mocks or rolls eyes | {who} answers with mockery or an eye-roll` ; `quiet | answering | Goes quiet | {who} stops answering` (optional fourth step).
- min_steps 3. Categories: provocation, conflict.
- Research: Gottman and Levenson 1992, 2000 on criticism, defensiveness, contempt and stonewalling as predictors in couples. **Moderate** (was Strong). The behaviours are linked to later outcomes, but the fixed order is little tested, the data are mostly one lab's couples, and the prediction figures are disputed (Heyman and Slep 2001).
- Look-alikes: criticism of one act with a request to change it; a joke about a shared habit.

### 3. failed_repair: A calm-down attempt that fails
- Definition: Someone tries to calm things down, the attempt is brushed off or turned back on them, and the fight picks up again.
- Roles: `calming`, `answering`.
- Steps: `calm | calming | Tries to calm things | {who} apologises, asks to stop or suggests a break` ; `rebuff | answering | Brushes it off | {who} brushes the attempt off or turns it back` ; `resume | answering | Fight resumes | {who} or {other} sends another hostile message`.
- min_steps 3. Categories: conflict, provocation.
- Research: Gottman and Levenson 1999 on recovery from conflict; Carrère and Gottman 1999. **Moderate**, at the low end (was Strong). Almost all from one lab, no independent replication found, and "rebuffed, then the fight resumes" is not tested as a sequence.
- Look-alikes: a break that both sides accept; an apology that is accepted and followed by calm.
- Link: the opposite (the attempt is accepted) is a de-escalation. Do not report both for the same messages.

### 4. pile_on: Many messages on one person
- Definition: One member criticises a target, others join on the same target, the target defends, and more members join.
- Roles: `starting`, `joining` (two or more people), `target`.
- Steps: `criticise | starting | Criticises someone | {who} criticises {other}` ; `join | joining | Others join in | {who} adds to the criticism of {other}` ; `defend | target | Defends | {who} defends themselves` ; `more | joining | More join | {who} joins the criticism too`.
- min_steps 3. Needs three or more speakers. Categories: taking_sides, exclusion, reputation.
- Research: Kim et al. 2022 (CSCW) and Saveski et al. 2021 (WWW) on pile-ons and toxic reply trees. **Weak** (was Moderate). Interviews and reply-structure studies show harm and wide reply trees. No study tests criticise, join, defend, more join.
- Look-alikes: several members giving the same fair feedback once; a team review everyone agreed to.

### 5. scapegoating: Blame that lands on one member
- Definition: After a loss or a mistake, blame settles on one member, others repeat it, and that member is left alone.
- Roles: `blaming`, `joining` (one or more), `target`.
- Steps: `failure | blaming | A loss or mistake | {who} points at a loss or a mistake` ; `blame | blaming | Blames one member | {who} puts it on {other}` ; `repeat | joining | Others repeat it | {who} repeats the blame` ; `alone | target | Left alone | {who} gets no support`.
- min_steps 3. Categories: reputation, taking_sides.
- Research: displaced aggression (Marcus-Newhall et al. 2000, meta-analysis), blame for outcomes (Rothschild et al. 2012), losing teams in game reports (Kwak et al. 2015). **Weak** (was Moderate). Lab and report data support parts; the sequence loss, blame one member, repeat, left alone is untested.
- Look-alikes: naming a mistake kindly; a member owning their own mistake; a review everyone joined.

### 6. ignored_in_group: A member nobody answers
- Definition: A member posts, nobody replies, the talk moves on, and the member goes quiet or leaves.
- Roles: `speaking`, `others` (two or more people).
- Steps: `post | speaking | Posts | {who} posts in the group` ; `no_reply | others | Nobody replies | nobody answers {who}` ; `moves_on | others | Talk moves on | the group goes on with another topic` ; `quiet | speaking | Goes quiet | {who} stops posting or leaves`.
- min_steps 3. Needs reply links or timing. Categories: exclusion.
- Research: Hartgerink et al. 2015 (meta-analysis of 120 Cyberball studies); Williams et al. 2000; Joyce and Kraut 2006 (replies to newcomers in real groups). **Strong** for the effect of being ignored, with limits: the "talk moves on" step is untested, and people who are ostracised do not reliably go quiet.
- Look-alikes: a quiet hour; a message that was only a remark; members who are away.

### 7. help_unanswered: A request for help with no answer
- Definition: A member asks the group for help, nobody answers, and the member asks again or gives up.
- Roles: `asking`, `group` (two or more people).
- Steps: `ask | asking | Asks for help | {who} asks the group for help` ; `wait | group | No answer | no one answers {who}` ; `again | asking | Asks again or gives up | {who} asks again or drops it`.
- min_steps 3. Needs reply links or timing. Categories: exclusion.
- Research: Fischer et al. 2011 (meta-analysis of the bystander effect); Markey 2000 (chat rooms). **Moderate** (was Strong). The offline meta-analysis is solid. The one chat study found help came slower in larger groups, not that it never came, and no replication was found.
- Look-alikes: a question that was answered in another place; a question asked while others are away.

### 8. dissent_shut_down: A doubt that gets shut down
- Definition: A member voices a doubt, it is dismissed or mocked, the member goes quiet, and the group agrees.
- Roles: `doubting`, `group` (one or more).
- Steps: `doubt | doubting | Voices a doubt | {who} says they doubt the plan` ; `dismiss | group | Dismissed or mocked | {who} dismisses or mocks the doubt` ; `quiet | doubting | Goes quiet | {who} stops raising it` ; `agree | group | Group agrees | the rest agree without {who}`.
- min_steps 3. Categories: influence, taking_sides.
- Research: Asch 1956; Bond and Smith 1996 (meta-analysis of conformity); Matthes et al. 2018 (spiral of silence). **Moderate** (was Strong for conformity). Conformity and silencing of dissent are well supported, but "doubt is mocked, the doubter goes quiet, the group agrees" is untested. Groupthink is dropped as a base: its evidence is mixed (Esser 1998; Aldag and Fuller 1993).
- Look-alikes: a doubt that was answered and then dropped by choice; a joke about the plan.

### 9. mood_spread: A tone that spreads
- Definition: One member's negative tone is matched by the next replies, then more members take it up and the whole window shifts.
- Roles: `first`, `others` (two or more).
- Steps: `negative | first | A negative message | {who} sends a negative message` ; `match | others | Replies match it | {who} answers in the same tone` ; `spread | others | More take it up | {who} joins in the same tone`.
- min_steps 3. Categories: provocation, conflict.
- Research: Kramer, Guillory and Hancock 2014 (PNAS); Kramer 2012; Ferrara and Yang 2015. **Moderate**, with small effects. The large Facebook experiment found very small effects and drew an Expression of Concern over consent. Matching tone can also be a shared reaction to the same news.
- Look-alikes: a shared reaction to bad news; shared joy.

### 10. us_vs_them: Us against them
- Definition: A shared view gets stronger, an outside group is named with labels, and anyone who disagrees is attacked.
- Roles: `speaker`, `group` (one or more), `outside` (a named outside group).
- Steps: `shared | speaker | Shared view | {who} states a view the group shares` ; `stronger | group | Stronger wording | {who} makes it sharper` ; `outside | speaker | Names an outside group | {who} labels an outside group` ; `disagree | group | Attacks disagreement | {who} attacks a member who disagrees`.
- min_steps 3. Categories: taking_sides.
- Research: Isenberg 1986 (meta-analysis of group polarisation); Rathje, Van Bavel and van der Linden 2021 (out-group wording and sharing). **Moderate** for the parts. No study of attacks on in-group dissenters was found.
- Look-alikes: members naming a rival team in a match; criticism of a rule by many.

### 11. ultimatum_ladder: Demand, threat, bigger threat
- Definition: One side makes a demand, is refused, then threatens, then makes a bigger threat or leaves.
- Roles: `demanding`, `answering`.
- Steps: `demand | demanding | Makes a demand | {who} demands something` ; `refuse | answering | Refuses | {who} refuses or says not now` ; `threat | demanding | Threatens | {who} threatens a consequence` ; `bigger | demanding | Bigger threat or exit | {who} makes a bigger threat or leaves`.
- min_steps 3. Categories: pressure, power.
- Research: Pruitt and Rubin 1986 (book); the 2023 Glasl questionnaire validation in Frontiers in Psychology; Brett et al. 1998. **Moderate**, borderline. A good model with few tests: a scale was validated and reciprocated contentious messages were shown to spiral, but the order demand, threat, bigger threat is not tested.
- Link: a threat of physical harm is also High Risk; both can show on the same messages. This pattern describes the shape, High Risk describes the danger.
- Look-alikes: a firm but fair deadline; a stated consequence under a rule everyone agreed.

### 12. tilt_spiral: Mistake, blame, blame back, quit
- Definition: In a game, a mistake is called out, blame is passed around, blame comes back, and someone mutes or leaves.
- Roles: `blaming`, `answering`.
- Steps: `mistake | blaming | Calls out a mistake | {who} calls out a mistake` ; `blame | blaming | Passes blame | {who} puts it on others` ; `back | answering | Blame comes back | {who} blames {other} back` ; `quit | answering | Mutes or leaves | {who} mutes or leaves`.
- min_steps 3. Categories: provocation, conflict.
- Research: Shores et al. 2014 (CSCW); Kwak et al. 2015 (CHI); Märtens et al. 2015; Shen et al. 2020 (Computers in Human Behavior). **Moderate** (was Weak). Game-chat studies support blame, toxic escalation, spread within a team and players leaving. The sequence is untested, and muting or leaving is a game action, not chat text.
- Look-alikes: a call-out that is taken well; a quick joke after a loss.

## What each part of the system must do

Engine (`engine/server/ptb_app/`):
- `patterns.py`: add the 12 entries to `LIBRARY`, add their step kinds to the diagram mapping, keep every existing entry unchanged.
- `pattern_detect.py`: add one detector per new pattern and add them to `DETECTORS`. Use structure the engine already has (speakers, order, reply links, timing, the existing lexicons). Be conservative: a missed pattern is better than a wrong one. A detector that cannot work without data the engine lacks must return nothing and say why in a comment. Group patterns count speakers.
- `patterns_ai.py`: the closed key list follows `LIBRARY`; set `ONE_SIDE_OK` correctly; check that group patterns (three or more speakers) are accepted by the AI pass rules.
- `big_picture.py`, `chat_topics.py`: add the headline and topic wording for each key.
- Tests: extend `tests/test_patterns.py` (REQUIRED and counts), `tests/test_pattern_detect.py` (a small positive and negative chat for each new detector), and anything else that counts patterns. Existing eval and precision tests must give the same results for the old 22 patterns.
- Docs: `engine/README.md`, `engine/docs/` pages that count the 22, and `docs/ENGINEERING_GUIDE.md` (22 becomes 34; record the 12 as new and not validated).

App (`hermit-app/index.html`):
- Pattern Map: the 12 appear in the legend and in the demo data as real rows with code, colour and name, so the map can show them.
- Stage charts and traction: wherever these pages list, count or colour patterns, the 12 are included the same way as the existing patterns.
- The manual text that counts or lists patterns is updated.
- Keep the page working: every menu page opens with no script errors.

## Code changes made in the app

None. All 12 codes in the table above (TFT, CDC, FRP, PLO, SCG, IGN, HUN, DSD, MSP, UVT, UTL, TLT) were checked against every code in `hermit-app/index.html` (the `bpt-src` badge table and `PCODE`) and against `engine/docs/PTB_LIBRARY.md`. None collides, so none was changed in the app.

Hues used in the app, one per hue family: red 2, pink 322, blue 214, violet 268, orange 28. The two reds and the two oranges sit close to the hues of the existing "Toxic wording" codes (NAM, ULT, HLO, ISO, PFC), so the app shows a small NEW mark next to the library number of every new code.

## Changes made in the engine

The engine work kept the spec's keys, steps and codes. These differences came out of the tests and the engine's rules:
- `us_vs_them`: the `outside` role is dropped. It is not a speaker and has no step, so the entry has two roles.
- `failed_repair`: the resume step belongs to the answering side only, so the role matches one person.
- `ignored_in_group` and `help_unanswered`: the "nobody replies" step is a real message by one of the others, so every step cites a message.
- Wording: "Tries to calm things" became "Calls for calm", because the wording check rejects "tries to". Some function and big-picture sentences were reworded to pass the same check.
- Group roles: an entry can list roles that several people play, and a minimum number of speakers. A found group pattern names the first person in `roles` and lists everyone in `members`.
- Detectors: all 12 return results. The engine has no reply links, so "nobody answered" is judged from the messages that follow. When unsure, the message counts as answered and nothing is reported.
- Weakest detectors, because they lean on word lists: `tilt_spiral`, `mood_spread`, `us_vs_them`, `dissent_shut_down`, `scapegoating`; then `ignored_in_group` and `help_unanswered`.
- Checks: the old 22 patterns give identical results on `eval_set` and `eval_heldout`; none of the 12 fires on those 41 chats. 637 tests pass in the pattern test files.

Open for the owner: give `ignored_in_group` and `help_unanswered` timing or reply links; decide whether new patterns may displace old ones when a result is trimmed to the page limit.

## Research check, 2026-11-26

Method: three reviewers searched the web for the research behind each pattern. They read abstracts and search excerpts, not full papers, so effect sizes are as the abstracts state them. Items seen only in another paper's citation list or a secondary source are marked "unverified" and must not be cited.

Rating scale: **Strong** (replicated support for the pattern or its core sequence); **Moderate** (support for parts, or one good study, or a good model with some tests); **Weak** (observations only); **Theory only** (a model with little testing). A rating describes the literature, not the accuracy of Felixa's detectors.

| # | Pattern | Claimed | Checked |
|---|---|---|---|
| 1 | tit_for_tat | Strong | Moderate |
| 2 | criticism_cascade | Strong | Moderate |
| 3 | failed_repair | Strong | Moderate (low end) |
| 4 | pile_on | Moderate | Weak |
| 5 | scapegoating | Moderate | Weak |
| 6 | ignored_in_group | Strong | Strong, with limits |
| 7 | help_unanswered | Strong | Moderate |
| 8 | dissent_shut_down | Strong (conformity) | Moderate |
| 9 | mood_spread | Moderate | Moderate (small effects) |
| 10 | us_vs_them | Moderate | Moderate (parts) |
| 11 | ultimatum_ladder | Moderate | Moderate (borderline) |
| 12 | tilt_spiral | Weak | Moderate |
| | | | |

What the check found overall:
- Only reciprocity of hostility in couples and the effect of being ignored have replicated support. Most of the couples research comes from one lab and has not been tested on chat text.
- No study found tests any of the 12 step sequences as a whole. The ratings rest on the parts.
- No study found shows a detector for these sequences working on chat text. Single toxic or blaming messages in game chat have been detected (Märtens et al. 2015; Kwak et al. 2015), and silence can be coded from who answered whom (Joyce and Kraut 2006; Markey 2000).

Sources found, by pattern (author, year, venue; DOI or URL where it was seen):
1. Margolin and Wampold 1981, J Consulting and Clinical Psychology (PubMed 7264037); Cordova et al. 1993 (Clark University repository, journal not seen); Brett, Shapiro and Lytle 1998, Academy of Management Journal 41(4):410-424; Axelrod and Hamilton 1981, Science (PubMed 7466396). Unverified: Frey et al. 2018 (Behavior Research Methods), Osborne et al., Rapoport and Chammah 1965.
2. Gottman and Levenson 1992, J Personality and Social Psychology 63(2):221-233; Gottman and Levenson 2000, J Marriage and Family 62:737-745; Heyman and Slep 2001, J Marriage and Family 63(2):473-479 (doi 10.1111/j.1741-3737.2001.00473.x); Gottman and Levenson 1999, Family Process 38(3):287-292. The "four horsemen" label comes from a 1994 book that was not seen.
3. Gottman and Levenson 1999, Family Process 38(3):287-292; Carrère and Gottman 1999, Family Process 38(3):293-301 (PubMed 10526767). Unverified: the journal and year of the newlywed repair-coding paper by Gottman, Driver and Tabares (doi 10.1080/08975353.2015.1038962).
4. Ultimatum ladder: Pruitt and Rubin 1986, Social Conflict (Random House); "Are you threatening me? Development and validation of the Conflict Escalation Questionnaire", Frontiers in Psychology 2023 (doi 10.3389/fpsyg.2023.1164990; authors not seen); Brett et al. 1998; Stoop et al. 2019, ACL workshop on abusive language (aclanthology W19-3503).
5. Pile-on: Kim, Kim, Kim and Jang 2022, Proc. ACM HCI (CSCW1) 111; Saveski, Roy and Roy 2021, WWW '21 (doi 10.1145/3442381.3449861); a 2018 J Computer-Mediated Communication study of the number of offenders (23(3):146; authors not seen); Menini et al. 2019, ACL abusive language workshop (W19-3511).
6. Scapegoating: Marcus-Newhall, Pedersen, Carlson and Miller 2000, JPSP 78(4):670-689; Rothschild, Landau, Sullivan and Keefer 2012, JPSP 102(6):1148-1163; Kwak, Blackburn and Han 2015, CHI '15; Eagle and Newton 1981, Human Relations 34(4).
7. Ignored in group: Hartgerink, van Beest, Wicherts and Williams 2015, PLoS ONE 10(5):e0127002; Williams, Cheung and Choi 2000, JPSP 79:748-762; Joyce and Kraut 2006, J Computer-Mediated Communication 11(3):723-747; Schneider et al. 2017, Computers in Human Behavior 73:385-393.
8. Help unanswered: Fischer et al. 2011, Psychological Bulletin 137(4):517-537; Markey 2000, Computers in Human Behavior 16(2):183-188; Brody and Vangelisti 2016, Communication Monographs 83(1).
9. Dissent shut down: Asch 1956, Psychological Monographs 70(9); Bond and Smith 1996, Psychological Bulletin 119(1):111-137; Esser 1998, Organizational Behavior and Human Decision Processes 73:116-141; Aldag and Fuller 1993, Psychological Bulletin 113:533; Matthes, Knoll and von Sikorski 2018, Communication Research.
10. Mood spread: Kramer, Guillory and Hancock 2014, PNAS 111:8788; Kramer 2012, CHI '12; Ferrara and Yang 2015, PLoS ONE 10(11):e0142390; Hatfield, Cacioppo and Rapson 1993, Current Directions in Psychological Science (seen only in a citation).
11. Us versus them: Isenberg 1986, JPSP 50:1141-1151; Rathje, Van Bavel and van der Linden 2021, PNAS 118(26); Bail et al. 2018, PNAS 115:9216; Myers and Lamm 1976, Psychological Bulletin 83:602-627 (seen only in a citation).
12. Tilt spiral: Shores et al. 2014, CSCW '14:1356; Kwak, Blackburn and Han 2015, CHI '15:3739; Märtens, Shen, Iosup and Kuipers 2015, NetGames; Shen et al. 2020, Computers in Human Behavior 108:106343. Unverified: the 63% figure for chats with toxic wording, which was seen only in a secondary source.

Safe sentences for the app (they describe messages, never people, and nothing is proof):
1. These messages answer hostility with hostility, round after round.
2. This exchange has criticism, a defensive reply, then mockery, which some relationship research links to harder conflicts.
3. A message tried to calm things and the hostile exchange then continued.
4. These messages move from a demand to a threat and then a bigger threat.
5. Several messages in a row criticise the same member.
6. After a loss, blame for it is aimed at one member and repeated; the blame may be fair or unfair.
7. This message got no reply from the group, and the member then posted less; research links being ignored to feeling bad, but silence alone shows nothing about why.
8. A request for help in this group got no reply in this window; it may have been answered elsewhere.
9. Here a doubt was met with dismissal, then the doubter wrote less, then others agreed.
10. The tone of these replies moves in the same direction as the first message; this can have many causes.
11. These messages sharpen one view and label an outside group.
12. In this game chat, a mistake is called out and blame goes back and forth before someone leaves.
