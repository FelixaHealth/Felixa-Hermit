# Pattern Library additions, 2026-11-26

Owner decision (2026-11-26): add 12 patterns to the Pattern Library so Felixa can see how conflict builds and how a group behaves, not only one person pressing another. The library was frozen; this is the owner's explicit approval to unfreeze it for these 12 entries. Nothing else in the library changes, and no published result is recomputed.

A pattern needs several steps in order (owner rule: T, I and E show the steps, one message is a mark, not a pattern). Every entry below has 3 to 4 steps, so `min_steps` is 3 for all except where noted.

Status of every new entry: **new, not validated on real chats.** The wording, steps and detectors are written. No accuracy number exists. The research base is listed so a reviewer can check it. The ratings come from memory of the literature and must be checked before they go in any document.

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
- Research: negative reciprocity in conflict (Rapoport tit-for-tat; Gottman). Strong.
- Shows in text: alternating speakers, each message at least as hostile as the one before.
- Look-alikes: friends trading jokes that both enjoy; a heated but fair argument that stays level.

### 2. criticism_cascade: Criticism, defence, then contempt
- Definition: One side criticises the other as a person, the reply defends or counters, then mockery or an eye-roll follows and one side goes quiet.
- Roles: `criticising`, `answering`.
- Steps: `criticism | criticising | Criticises the person | {who} criticises {other} as a person, not one act` ; `defence | answering | Defends or counters | {who} defends or counters` ; `contempt | criticising | Mocks or rolls eyes | {who} answers with mockery or an eye-roll` ; `quiet | answering | Goes quiet | {who} stops answering` (optional fourth step).
- min_steps 3. Categories: provocation, conflict.
- Research: Gottman's sequence of criticism, defensiveness, contempt and stonewalling. Strong.
- Look-alikes: criticism of one act with a request to change it; a joke about a shared habit.

### 3. failed_repair: A calm-down attempt that fails
- Definition: Someone tries to calm things down, the attempt is brushed off or turned back on them, and the fight picks up again.
- Roles: `calming`, `answering`.
- Steps: `calm | calming | Tries to calm things | {who} apologises, asks to stop or suggests a break` ; `rebuff | answering | Brushes it off | {who} brushes the attempt off or turns it back` ; `resume | answering | Fight resumes | {who} or {other} sends another hostile message`.
- min_steps 3. Categories: conflict, provocation.
- Research: Gottman, repair attempts and whether they are accepted. Strong.
- Look-alikes: a break that both sides accept; an apology that is accepted and followed by calm.
- Link: the opposite (the attempt is accepted) is a de-escalation. Do not report both for the same messages.

### 4. pile_on: Many messages on one person
- Definition: One member criticises a target, others join on the same target, the target defends, and more members join.
- Roles: `starting`, `joining` (two or more people), `target`.
- Steps: `criticise | starting | Criticises someone | {who} criticises {other}` ; `join | joining | Others join in | {who} adds to the criticism of {other}` ; `defend | target | Defends | {who} defends themselves` ; `more | joining | More join | {who} joins the criticism too`.
- min_steps 3. Needs three or more speakers. Categories: taking_sides, exclusion, reputation.
- Research: online harassment and pile-on research. Moderate.
- Look-alikes: several members giving the same fair feedback once; a team review everyone agreed to.

### 5. scapegoating: Blame that lands on one member
- Definition: After a loss or a mistake, blame settles on one member, others repeat it, and that member is left alone.
- Roles: `blaming`, `joining` (one or more), `target`.
- Steps: `failure | blaming | A loss or mistake | {who} points at a loss or a mistake` ; `blame | blaming | Blames one member | {who} puts it on {other}` ; `repeat | joining | Others repeat it | {who} repeats the blame` ; `alone | target | Left alone | {who} gets no support`.
- min_steps 3. Categories: reputation, taking_sides.
- Research: scapegoating research; common in game chats after a loss. Moderate.
- Look-alikes: naming a mistake kindly; a member owning their own mistake; a review everyone joined.

### 6. ignored_in_group: A member nobody answers
- Definition: A member posts, nobody replies, the talk moves on, and the member goes quiet or leaves.
- Roles: `speaking`, `others` (two or more people).
- Steps: `post | speaking | Posts | {who} posts in the group` ; `no_reply | others | Nobody replies | nobody answers {who}` ; `moves_on | others | Talk moves on | the group goes on with another topic` ; `quiet | speaking | Goes quiet | {who} stops posting or leaves`.
- min_steps 3. Needs reply links or timing. Categories: exclusion.
- Research: ostracism research (Williams). Strong.
- Look-alikes: a quiet hour; a message that was only a remark; members who are away.

### 7. help_unanswered: A request for help with no answer
- Definition: A member asks the group for help, nobody answers, and the member asks again or gives up.
- Roles: `asking`, `group` (two or more people).
- Steps: `ask | asking | Asks for help | {who} asks the group for help` ; `wait | group | No answer | no one answers {who}` ; `again | asking | Asks again or gives up | {who} asks again or drops it`.
- min_steps 3. Needs reply links or timing. Categories: exclusion.
- Research: diffusion of responsibility (Latané and Darley); found in chat rooms by Markey. Strong.
- Look-alikes: a question that was answered in another place; a question asked while others are away.

### 8. dissent_shut_down: A doubt that gets shut down
- Definition: A member voices a doubt, it is dismissed or mocked, the member goes quiet, and the group agrees.
- Roles: `doubting`, `group` (one or more).
- Steps: `doubt | doubting | Voices a doubt | {who} says they doubt the plan` ; `dismiss | group | Dismissed or mocked | {who} dismisses or mocks the doubt` ; `quiet | doubting | Goes quiet | {who} stops raising it` ; `agree | group | Group agrees | the rest agree without {who}`.
- min_steps 3. Categories: influence, taking_sides.
- Research: conformity (Asch); groupthink (Janis). Strong for conformity, moderate for chats.
- Look-alikes: a doubt that was answered and then dropped by choice; a joke about the plan.

### 9. mood_spread: A tone that spreads
- Definition: One member's negative tone is matched by the next replies, then more members take it up and the whole window shifts.
- Roles: `first`, `others` (two or more).
- Steps: `negative | first | A negative message | {who} sends a negative message` ; `match | others | Replies match it | {who} answers in the same tone` ; `spread | others | More take it up | {who} joins in the same tone`.
- min_steps 3. Categories: provocation, conflict.
- Research: emotional contagion, including large online studies. Moderate.
- Look-alikes: a shared reaction to bad news; shared joy.

### 10. us_vs_them: Us against them
- Definition: A shared view gets stronger, an outside group is named with labels, and anyone who disagrees is attacked.
- Roles: `speaker`, `group` (one or more), `outside` (a named outside group).
- Steps: `shared | speaker | Shared view | {who} states a view the group shares` ; `stronger | group | Stronger wording | {who} makes it sharper` ; `outside | speaker | Names an outside group | {who} labels an outside group` ; `disagree | group | Attacks disagreement | {who} attacks a member who disagrees`.
- min_steps 3. Categories: taking_sides.
- Research: group polarisation; in-group and out-group research. Moderate.
- Look-alikes: members naming a rival team in a match; criticism of a rule by many.

### 11. ultimatum_ladder: Demand, threat, bigger threat
- Definition: One side makes a demand, is refused, then threatens, then makes a bigger threat or leaves.
- Roles: `demanding`, `answering`.
- Steps: `demand | demanding | Makes a demand | {who} demands something` ; `refuse | answering | Refuses | {who} refuses or says not now` ; `threat | demanding | Threatens | {who} threatens a consequence` ; `bigger | demanding | Bigger threat or exit | {who} makes a bigger threat or leaves`.
- min_steps 3. Categories: pressure, power.
- Research: escalation models (Pruitt and Rubin; Glasl). Moderate.
- Link: a threat of physical harm is also High Risk; both can show on the same messages. This pattern describes the shape, High Risk describes the danger.
- Look-alikes: a firm but fair deadline; a stated consequence under a rule everyone agreed.

### 12. tilt_spiral: Mistake, blame, blame back, quit
- Definition: In a game, a mistake is called out, blame is passed around, blame comes back, and someone mutes or leaves.
- Roles: `blaming`, `answering`.
- Steps: `mistake | blaming | Calls out a mistake | {who} calls out a mistake` ; `blame | blaming | Passes blame | {who} puts it on others` ; `back | answering | Blame comes back | {who} blames {other} back` ; `quit | answering | Mutes or leaves | {who} mutes or leaves`.
- min_steps 3. Categories: provocation, conflict.
- Research: observation of game chats; little formal study. Weak.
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

Open for the owner: give `ignored_in_group` and `help_unanswered` timing or reply links; decide whether new patterns may displace old ones when a result is trimmed to the page limit; check the research ratings above before they go in any document.

## Second batch, 2026-11-26

Owner decision (2026-11-26, later the same day): add 5 more patterns, which brings the Pattern Library to 39. They already existed as demo rows on the app's Pattern Map Toxic tab. The wording of the demo rows was reused and changed only where the wording tests failed.

The 5 are Toxic-level patterns: open hostility with no physical danger. **They are new and not validated on real chats. No accuracy number exists. Their research base has NOT been checked: this document gives no rating and no citation for them.** A reviewer has to find and check the research before any rating goes in a document.

| # | key | Name (plain) | Scope | Code | Categories |
|---|---|---|---|---|---|
| 13 | `insult_after_missed_promise` | Insult after a missed promise | pair | IMP | reputation, provocation |
| 14 | `contempt_after_question` | Contempt after a question | pair | CAQ | exclusion, provocation |
| 15 | `conditional_threat` | Conditional threat | pair | CTT | pressure, provocation |
| 16 | `pressure_to_hostility` | Pressure to hostility | pair | PTH | pressure, provocation |
| 17 | `debt_then_attack` | Debt, then attack | pair | DTA | dependency, provocation |

- Steps (each has `min_steps` 3): `insult_after_missed_promise` promise, late, always, insult; `contempt_after_question` question, complain, reject, pause; `conditional_threat` demand, limit, threat (an if-then message), quiet; `pressure_to_hostility` ask, no, jab, no again, dismiss; `debt_then_attack` favour, push, debt, attack.
- `conditional_threat` describes the shape: an if-then demand with a harsh consequence. A threat of physical harm is also High Risk and is read by the High Risk detectors. The library text says so, and the detector never reads wording of physical harm as its if-then message. The pattern never replaces High Risk; both can show on the same messages.
- Codes: IMP, CAQ, CTT, PTH, DTA. They collide with no code in the `bpt-src` table of `hermit-app/index.html`, in `PCODE` or in `CODES` of `hermit-app/embed_pattern_library.py`. The demo rows on the Toxic tab use other codes for the same five keys (PCODE: NAM, ISO, ULT, HLO, PFC, family "Toxic wording"). The owner has to decide which code each key keeps.
- Engine: entries in `patterns.py` (the older 34 are unchanged, the 5 come last), five detectors in `pattern_detect.py` (`NEW_DETECTORS_2`), new word lists in `pattern_lexicon.py` outside `tag()`, headlines and lines in `big_picture.py`, names in `chat_topics.py`. `ONE_SIDE_OK` is unchanged: each needs a step from both sides.
- Weakest detectors, because they lean on word lists: `conditional_threat`, `contempt_after_question`, `insult_after_missed_promise`. `pressure_to_hostility` leaves out mild jabs such as "come on" on purpose, because the first version fired on five polite pressure-loop chats of the eval sets. `debt_then_attack` is the most structural of the five.
- Checks: none of the 5 fires on the 53 made-up chats of `eval_set`, `eval_heldout` and `eval_third`, and `detect()` and `pipeline.run` give identical results for the 34 older patterns before and after. A short positive and a negative made-up chat for each detector are in `tests/test_pattern_detect.py`.
- App: only `hermit-app/embed_pattern_library.py` knows the 5 (codes, the "What it does" groups and the NEW mark). The script has not been run for this batch, because it rewrites `hermit-app/index.html`.

### The `tier` field

Every pattern in the engine result now has `tier`: `"toxic"` or `"pre_toxic"`. It is `"toxic"` when at least one message inside the pattern's span (first to last step, both ends included) is at TEM stage S3 or higher, or has a Toxic or High Risk match from the safety layer. Otherwise it is `"pre_toxic"`. It is a pure function of the engine's own output (`pattern_detect.tier_of`, set in `pipeline.assemble`), it adds a key and changes none. Details are in `engine/README.md`. It follows the safety layer's word rules, not the wording of the pattern, so a pattern made of insults the Toxic word list does not know stays `"pre_toxic"`.
