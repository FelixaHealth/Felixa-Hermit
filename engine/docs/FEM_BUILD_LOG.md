# FEM build log

## Phase 1 (2026-11-14): data model, checker, signs, behaviour signals, gate

**Built.** Package `server/ptb_app/felixa_fem/` (standard library only; imports nothing from `ptb_app` or `felixa_core`; no model calls) and `server/ptb_app/fem_adapter.py` (the only part that imports the app). Tests: `tests/test_felixa_fem.py`, `tests/test_fem_adapter.py` (46 tests pass), `tests/test_felixa_core.py` still passes (36). The 15-minute full suite was not run. Tests use the Python of `/Users/felixa/VitoApp/.venv` because the system Pythons lack starlette; `.venv` in this folder does not exist.

**Not built in phase 1** (predicates, tracks and marks came in phase 2, below): outlook, AI reader, engine switch, rater tool. `analyze_phase1` gives events, behaviour signals, the gate and notes only.

**Entry point.** `felixa_fem.analyze_phase1(messages, candidates, profile=None, gate_threshold=None)`. App side: `fem_adapter.run(prepared, flags, profile, banter)`.

| File | What |
|---|---|
| `model.py` | Message, Candidate, Event, Exchange. Unknown stays None. |
| `signs.py` | Signs 1 to 8 and repair as data (group, risk points), codes with strength floors, code to sign table. |
| `profiles.py` | Kids, General, Gaming and adults (spec section 2) as data. |
| `checker.py` | Exchange grouping and the checker (the server decides). |
| `behaviour.py` | Gate, reply gaps, baseline, answered/unanswered, repeats, slow replies, presence. |
| `analyze.py` | The entry point. |

## Defaults used
Gate: half of the messages have a time or a reply link. Exchange gap 4 hours. Window 6 (Kids 8). Ignored after k times the group's normal (Kids 1, General 2, Gaming and adults 3). Baseline needs at least 3 measured gaps from other people, else it is unknown. Ignored needs at least 2 later messages from others that got answers. Slow replies: 2 or more replies slower than k times normal, the later one not faster. "Stopped writing": 10 group messages with nothing from the person. Repeat: same words (95 percent equal after cleaning, 4 characters or more). Profile settings for swearing, mild digs, S3 needs and outlook levels are stored but not used yet.

## Decisions I had to make (please check)
1. **Spec over Core: no target means not counted.** The Core keeps a harmful message with no known target as supported. The spec (section 3) says a sign needs a known target, so FEM marks it "insufficient", no strength. A writer is never their own target.
2. **Code to sign table** (the spec has none): ESC-02 gives sign 3; ESC-01, 03, 05 give sign 5 (contempt); ESC-04, 06, 07 give sign 6 (pressure); ESC-14 gives repair; ESC-10 (call to exclude) has no sign yet, phase 2 uses it for S4. Signs 1, 4, 7, 8 are worked out by the server across messages (phase 2); a reader that proposes them, or codes ESC-08, 09, 11, 12, 13, is ignored and a note says so.
3. **"Ignored" is stricter than spec 7.** A message that is answered late is `answered_late`, not ignored. Ignored means never answered, the answer was due, and at least 2 later messages from others got answers. Reason: the owner's test case, a busy person answering late once, must not read as ignored. Lateness goes to the slow-replies sign, which needs two. If the chat ended before the answer was due the state is `too_early`; with no baseline or no times it is `unknown`. Never "calm".
4. **Gate counts** a message if it has a time, or a reply link to a message that is in the chat. A thread id alone does not count. Presence messages are not counted.
5. **Without reply links in the chat**, "answered" falls back to the next message from someone else (basis `order`, weaker). With links, only a reply link answers.
6. **Not read returns no events**, even though candidates were given, so words alone never show a result. The count of candidates received is kept.
7. **Sign 2 rule** (adapter): a sweeping word, an old matter or a second complaint, plus "you", in a message answering someone, and an earlier endorsed harmful message between the same two people. Strength 1, 2 with a personal attack. The first message of a chat can never be sign 2. **Sign 5 rule**: a short list of sneers ("Wow, so helpful.", "Nice try, genius.", "Cry harder.", "Slow clap." and a few more), strength 1, excused by a laugh or thanks.
8. Adapter does not carry over the Core run's whole-chat strict softening or the relaxed level's extra leniency; the banter level only goes into the word rules and flags.
9. Messages set aside by the hand-off screen get no candidate; their numbers are in `held_for_review`.

## Known weaknesses seen while testing (existing word rules, not changed)
"I would never say you are clueless." is read as meant (the rule misses "never say"). "Nobody asked for coffee yet" and "Everyone should ignore the new rota" fire the dismissal and exclusion rules. FEM inherits these; the human labels will show how often.

## Left for phase 2
Predicates (section 5), loud and quiet tracks (6, 7) using the profile values, marks (8), the cool-down, then the labelling work before any tuning. Open owner decisions in spec section 14 are unchanged. One new one: whether "ignored" should follow spec 7 literally (decision 3).

---

## Phase 2 (2026-11-14): predicates, loud track, quiet track, marks, cool-down, profiles

**Built.** `felixa_fem/loud.py` (predicates Rising, Widening, Faster, Mutual, Boundary, Pressure loop; stages S0 to S4; cool-down; marks Y, W, R, G), `quiet.py` (Q0 to Q3 per person and exchange; marks W and Q), `analyze2.py` (entry point `felixa_fem.analyze(messages, candidates, profile)`; `fem_adapter.run(..., phase=2)` feeds it). Per exchange it returns the stage after every message, signs per message (direct and derived), predicates with the messages they rest on, quiet stage per person, and marks. `tests/test_felixa_fem_phase2.py`: 34 tests; with the phase 1 tests and `test_felixa_core.py` 115 pass. Phase 1's `analyze_phase1` is unchanged.
**Not built.** Outlook (needs labels first), B lane (a B mark is only passed through from a candidate's safety flag), "resolved" (needs the other side to accept), AI reader, the labelling tool, the Core comparison rule (S3 by any one predicate).

**How derived signs work (all hand-checkable).** Sign 1: same writer and target, later message strictly stronger. Sign 4: a second or later writer attacks the same target. Sign 7: both people attack each other and one at strength 2 or more (at the message that completes it). Sign 8: harm at someone after that person asked to stop (or refused) when the writer had already been hostile to them. Faster: 3 or more harmful messages in the last 6 and at least 2 more than the 6 before. Stages: S1 any counted harm; S2 an act sign (3, 5, 6) at strength 2 or more; S3 two groups plus (a two-way sign or one sign with more than one writer); S4 S3 plus camps (3 writers at one person and a call to exclude), or threats both ways, or sign 8 and sign 7 between the same two people.

## Phase 2 decisions (please check)
1. **The worked example in FEM_EXPLAINED (section 13) does not match the spec rules.** Run literally: S3 and R come at message 6, not 7, and S4 at message 8, not 10. Reasons: (a) message 5 "I said I can't" after two digs counts as a stop request, so message 6 is "stop ignored" (two-way) next to an act sign; (b) the figure puts sign 1 and S3 on message 7 with one writer and nothing two-way, which the S3 rule in spec section 6 does not allow. I followed the rules, not the figure. The test `test_the_worked_example...` pins the literal result. **Owner decision:** should a refusal after earlier hostility count as a stop request? If not, the BND code needs a split (refusal vs stop request).
2. **Cool-down (spec silent on how far the stage drops).** After a repair, 3 messages with no sign drop the stage one step; the evidence before that point stops counting for the stage, so a later dig starts again from a low stage; each further 3 clean messages drop one more step. New hostility stops the clock and needs a new repair. The spec's "stage never goes down" holds otherwise.
3. **Sign 4 starts at the second writer** (the figure does), the Core calls one extra writer only a candidate.
4. **Faster uses a sliding window** ending at each message and needs two full windows (12 messages in the exchange), so a burst at the start of a chat is not "faster".
5. **ESC-10 (call to exclude)** is an incident (S1) but not a sign; it only feeds S4.
6. **Reading the spec's W "or":** the loud W is two signs within the window while the loud stage is S0 or S1; the quiet W is two quiet signs (unanswered messages, or the same ask again after silence or refusal) within the window before Q2. W is marked once per exchange (per person for the quiet one).
7. **Burst rule (behaviour):** one reply to the last of a run of messages by the same person answers the whole run. Without it a person who sends three lines and gets one reply showed as ignored.
8. **Profiles in use:** Gaming and adults drops swearing alone and mild digs that nobody objects to or repeats, and adds "an objection or a repeat" to S3. Kids and General use the same stage rules; the time they wait before Q1 differs. "General: sarcasm unless clearly a joke" is handled by the stance the reader gives.
9. **Q3 uses the "stopped writing" signal** (10 group messages after the person's last message, or a leave event after Q2).
10. **Behaviour never changes the loud stage.** It only adds W marks and the quiet track, as in spec section 9.

## Left
Outlook; labelling guide and rater tool (should start before any tuning); AI reader (phase 3); engine switch in the app (phase 4); comparison against the Core's S3 rule (metric 9).

---

## Live reading (2026-11-14)

Owner requirement: the app must read in real time and find the point of escalation.

**Built.** `felixa_fem/live.py` `LiveReader.add(message, candidates)` returns a snapshot after every message: stage of its exchange now, quiet state, marks that are new (each with `known_at`), and the points of the exchange so far: `first_sign_n`, `warning_n` (W), `hostile_n` (first S2), `escalation_n` (first S3, the R mark, the point FEM reports as the point of escalation) and `breakdown_n` (first S4). App side: `fem_adapter.Live.add(prepared_message, flags=None)`; the word rules read each new message once, engine flags (if given) replace the old ones as a whole. `tests/test_felixa_fem_live.py` (10 tests; 125 pass with the others).
**What the tests show.** No look-ahead: the stage after message N is identical whether or not later messages exist, for every N. The escalation point is known at the message where it happens (not later), the warning comes before the first hostile incident in the test chat, live and batch agree, a late candidate for an earlier message changes the snapshot, quiet findings arrive late with `known_at` greater than their message. Speed: a full re-read of 3,000 messages takes about 0.15 s, so re-reading after each message is fine for now; an incremental version is only needed for very long chats.
**Not shown.** How accurate the point is. That needs labelled chats (spec section 10); the first target is "R within one message, 60 percent or more". Until then it is a reported point, not a verified one. Engine flags are batch output and may use later messages; live mode should either not pass them or accept that they arrive late.
**Also changed.** The checker now falls back to the previous other speaker when a reply link points at the writer's own earlier message (before, such a message had no target and was never counted).
**Decision pending.** The live gate needs a time or reply link on at least half of the messages so far; the first messages of a chat can therefore say "not read".

---

## Labelling guide, rater tool, validation helpers (2026-11-14)

**Built (spec section 12, phase 5 start).** `docs/FEM_LABELLING_GUIDE.md` (draft 0.1: rules of the work, stance, signs, strength, target, loud and quiet stage, marks, hard cases, agreement and disagreement procedure, file format); `evals/fem_rater/rater.html` (one offline file: shows only the chat, never runs a model, never sends anything, escapes all chat text, saves one JSON file per rater, autosaves in the browser; checked in the in-app browser on a made-up chat); `evals/fem_rater/fem_eval.py` (metric 1: weighted kappa and Krippendorff's alpha, exact and within-one agreement, the 0.60 gate; scoring FEM against adjudicated labels: loud and quiet stage exact and within one, Y/R/Q exact and within one message, false R and false Q rates, early-warning report, per-sign precision and recall, stance accuracy). `tests/test_fem_rater.py` (8 tests; 133 pass with the rest). `evals/labelling_set/` was not touched.
**Rules the code enforces.** Labels whose kind is not "human" are refused. A set marked "dev" prints numbers but is never called a score and is not compared with the frozen targets. Exchanges FEM cannot read are counted as "not read", never as hits or calm.
**Limits.** The labels do not mark the first S2 message, so the early-warning report uses FEM's own first S2. Stance accuracy only has a FEM answer where a reader proposed a finding. The tool is not yet used by anyone: no human labels exist, so no number can be reported. The guide has not been tried by two raters; the practice round (20 exchanges) decides whether it needs rewriting. The scoring uses the word rules and the two new rules only (no engine flags, no AI reader).
**Open for the owner.** Who the two raters and the third decider are; where chats come from (consent, masking); safety-trained raters for B; the first setting to validate (spec section 14, decision 2).

---

## Reader training export (2026-11-14)

Owner decision: human raters are optional for now; the labels are mainly to train an Ollama model. Chosen use: **a fine-tuned reader** that proposes findings per message; the checker still decides; the model is never asked for stages.

**Built.** `evals/fem_rater/export_training.py`: labelled exchanges to chat-format JSONL (system prompt, transcript, JSON findings) plus a stable validation file; `fem_adapter.parse_reader_output(text)`: the reader's JSON to FEM candidates (source "ai"), `None` on any failure (never "calm"). The labelling guide and the rater tool gained a "stop" tick (refusal or stop request), because FEM needs it for "stop ignored" and pressure after a refusal; the guide now says to tick signs even when the stance is joke, quote, story or denial, so the reader learns both. 137 tests pass.
**Guards in the export.** The frozen test set is never exported. Human labels export; model labels (for example Claude's) only with `--allow-model`, and every example carries `label_kind`; model labels may train, never score. A chats file must say "real": false or "masked": true. Targets hold signs 2, 3, 5, 6, repair and stop only; signs 1, 4, 7, 8 are worked out by the server. FEM's own output is never a target (that would teach the model FEM's rules and prove nothing). Leave-one-setting-out is supported.
**Honest limits.** There is no training data yet: the three made-up chats and the 20-exchange practice set are far too few; fine-tuning a reader needs hundreds of labelled exchanges, from several settings, and some of them human-checked. Labels made by a model carry that model's mistakes. Ollama runs models and loads adapters but does not train them: the JSONL goes to a separate tool (for example a LoRA trainer on the Mac) and the result is loaded in Ollama; check the trainer's current format and the Ollama docs before running. Without a human-checked held-out set there is no way to say the reader works; one small human-labelled test set is still needed before any claim. No AI reader is wired into the app yet (phase 3).
**Next for phase 3.** The reader call (masking, Incognito, local Ollama only), a loop that sends the chat and runs `parse_reader_output`, and the rule that any failure ends in "not read".

---

## Core vs FEM comparison (2026-11-14)

`evals/fem_compare/compare.py` runs both engines on 14 made-up chats (`--json` for data), `tests/test_fem_compare.py` checks it runs. **A development look, not a score:** we wrote the chats, there are no human labels, and neither engine gets engine flags or an AI reader. Nothing in the app changed.

What the table showed (read it as questions for the labelled test, not as results):
- **Same** on calm, banter, refusal only, quote and negation, busy-late, attack then repair, and a two-sided insult fight.
- **FEM warns earlier.** On a build-up of mild digs (slow burn) the Core says S0 and FEM says S1 with an early warning at message 5.
- **FEM sees quiet harm.** The ignored-person chat is Q2 in FEM and S0 in both loud tracks; the Core has no such track.
- **FEM does not read without timing or links;** the Core still answers (S3) on words alone. This is the design, and also the biggest visible cost: in a pasted chat without times FEM says nothing.
- **A message with no target.** The Core calls a lone insult S2, FEM counts nothing (S0). Open question: is a one-message chat "someone is being insulted" or "nobody to aim at"? The labelled test should include such cases.
- **FEM is stricter on one ultimatum chat** (Core S3 from one predicate, FEM S2), as the spec expects (spec section 6), and **FEM goes higher on two** (a pile-on S3 one message earlier, then S4; and "you always do this" after an insult is S3 through "both sides attack", where the Core stays S2). These are the S3 rule differences metric 9 is meant to settle on labels.
- **Risk found:** the quiet track fires on star-shaped reply links (everyone replies to the first post: pile-on chat gets Q1). Forum and comment-thread settings will have this; the replies there are not ignoring. Needs a fix or a profile rule before that setting is validated (an answer should not be required where replies go to a root post).

---

## Analytics without times (2026-11-14)

Owner request: FEM should still give analytics when a chat has no times. Chosen as the most reliable option: **descriptive analytics only**, no reading. Spec decision 1 stands: no stage, no risk and no warning from words alone, and the gate is unchanged.

**Built.** `felixa_fem/descriptive.py`; every result (phase 1, phase 2, live snapshots, `fem_adapter.run`) now carries `analytics`, for read and not-read chats alike. It uses order and speakers only and never the candidates (a test shows loud candidates change nothing): messages and share per speaker, longest run per speaker, changes of speaker, repeated messages, how often a speaker's message is followed by someone else's, who has been quiet at the end (messages after their last), presence events, what data is present (messages with a time or reply link, time span if at least two times). It says in its own note that it gives no stage, risk or warning and does not say whether anything is hostile. A not-read result tells the user that adding times or reply links unlocks a reading. 144 tests pass.
**Left out on purpose.** Counts of flagged or hostile messages, and anything called a warning: from words alone that would be a result by the back door. Option 2 (a reduced reading from order and words, marked lower confidence) is not built; it reverses decision 1 and would have to be measured on labelled chats first.
**Next.** The quiet track on star-shaped reply links (owner asked for it after this).

---

## Quiet track: star-shaped reply links (2026-11-14)

**Fixed.** A post that replies from three or more different people point at is a *hub* (an original post, a thread starter). A reply to a hub is a comment on the post, so nobody answering it is normal: its state is `comment_on_post` and it is never "ignored". `behaviour.signals` lists the hubs. One person replying again and again to the same message does not make it a hub, so a person who is really unanswered in a back-and-forth under a post still reaches Q2 (test). The pile-on chat of the comparison no longer shows Q1. 146 tests pass.
**Cost, said plainly.** Someone who is truly ignored while commenting directly under the original post cannot be told from a normal comment. The track reports that as nothing; it never says "ignored" there. The threshold (3 different people) is a guess: forums may need a different value or a profile rule, to be settled on labelled forum chats.

---

## Phase 4: FEM beside the Core in the app (2026-11-14), experimental, off by default

**What the person sees.** A new tab "FEM (experimental)" on the Escalation page. It starts with a button "Read this chat with FEM"; nothing is read until it is pressed. Then a table shows the Core and FEM side by side: highest stage, first hostile incident (S2), first escalating message (S3), early warning, quiet track; a plain list of the differences; the chat in numbers (analytics). When FEM cannot read (too little timing or reply-link data) it says why and that this is not "calm", and still shows the Core's stage and the analytics. A failure ends the same way ("FEM could not read this chat", never calm). The tab says in words that FEM is experimental and untested against human labels.
**What was changed (small, shared files).** `main.py`: new endpoint `POST /api/jobs/{id}/fem` (copy of the tracks endpoint: same upload, word rules only, nothing sent to a model, nothing kept; returns the Core's answer, FEM's answer and the times). `pipeline.py`: one line that adds `out["fem"]` only when the request says `fem` (only that endpoint does). `fem_adapter.run_safe` (never raises). `web/js/fem_panel.js` (new), a tab entry and one branch in `escalation.js`, `jobFem` in `api.js`, 6 lines of CSS. Not touched: `felixa_core/`, `escalation_adapter.py`, `talk_flow.py`, `HANDOFF.md`, `evals/labelling_set/`. The live app on port 8795 was not restarted: it still runs the old code until the owner restarts it. A test copy on another port (8899, temporary data folder) was used to try the page and was stopped.
**Checked.** `tests/test_job_fem.py` (5 tests: FEM beside the Core, the run and the Core's answer unchanged with or without FEM, `/tracks` never returns FEM, bad input refused, a failure is "failed" not calm); `web/tests/fem_panel.mjs` (10 checks of the numbers); the page tried in the in-app browser on the demo chat (Core S3 at message 30, FEM S3 at 30, early warning at message 23, quiet track Q1, the table and the chat in numbers shown).
**Known, not mine.** `tests/test_audit3_css.py::test_the_text_of_the_page_is_in_rem...` fails on existing rules (`.cf-ts`, `.cf-num`, `.pr-now`, `.wk-v`, `.wk-lbl` use px). The new FEM CSS uses rem and is not in that list.
**Audit run (about 9 minutes, 18,320 tests passed).** Three failures: the rem test above (existing rules), `test_audit3_flow` (a Mac clock-after-sleep test, nothing to do with FEM) and `test_audit_css` (my `.fem-card` grid had no shrinkable column; fixed, passes now).
**Not done.** The FEM tab is not part of the saved or printed results; the Core stays the engine of every other page; the FEM profile is always General (the app's contexts are not mapped to Kids / Gaming and adults yet); there is no automatic reading while a chat is live in the app (the live reader exists in `felixa_fem.LiveReader` and `fem_adapter.Live` but no page calls it).

---

## AI-only evaluation (2026-11-14)

Owner decision: no human review for now; AI only; it may become a moderation option later.

**Built (`evals/fem_ai/`).** `assemble.py` (raw AI-written chats to one chats file), `ai_label.py` (an AI labeller on this computer's own Ollama; it sees only the chat and the guide), `ai_eval.py` (consensus of at least two labellers; labeller agreement; benchmark of FEM and the Core against the consensus). 9 tests (`tests/test_fem_ai.py`). Guards: only labels of kind "ai"; one labeller is refused; fields the labellers disagree on are "contested" and left out; every output says "agreement with AI consensus, not human labels, not accuracy" and `is_a_score` is false.
**Data.** 40 made-up chats (440 messages), written by five independent AI writers, one per setting (gaming, workplace, customer service, family and friends, comment threads), 8 chats each: calm, banter, slow burn, fight, pile-on, quiet harm, repair, one hard case; 5 chats have no times or links. Labelled by three labellers: two independent Claude instances and `qwen2.5:14b` on Ollama. Files: `chats_dev.json`, `labels_*.json`, `consensus_dev.json`, `benchmark_dev.json`.
**Labeller agreement (weighted kappa, loud stage).** Claude A vs B 0.97; Claude vs Qwen 0.72 and 0.76. Quiet stage: Claude A vs B 1.00, Claude vs Qwen 0.21. So the loud-stage consensus clears the 0.60 bar; the quiet-stage consensus is **not trusted** (Qwen disagrees). The two Claude instances are the same family and the chats were also written by Claude writers, so their agreement is probably inflated. Only 1 of 40 loud stages was contested.
**Benchmark against the AI consensus (a development look).**
| | Core | FEM |
|---|---|---|
| Chats read | 40 | 35 (5 "not read": no times or links) |
| Loud stage exact | 44% | 47% |
| Loud stage within one | 69% | 74% |
| Worst setting, within one | 50% | 57% |
| "Feeds itself" message within one | 25% | 29% (7 to 8 labelled) |
| False R flags | 3 flags, none on low chats | same |
FEM and the Core never gave a different loud stage on a chat both read. Neither engine is good by this measure. Neither number is accuracy, and the sample is small.
**What it showed (these are findings to act on).**
1. **Both engines under-call.** The AI labellers marked 8 chats S1 and the engines said S0 on all 8; pile-ons the labellers call S3 or S4 get S0 or S1. The word rules miss mild digs, sarcasm and "yes, same" pile-on lines. This is the biggest gap and it is the same for both engines: it is in the readers, not in FEM's rules.
2. **The quiet track fires on the wrong people.** On all 5 quiet-harm chats the AI labellers say Q2 and FEM says Q1 or nothing. Cause seen in one chat: the ignored person's 3rd unanswered message is the last or near the last message, so it cannot be confirmed (fewer than 2 later answered messages), so only 2 count; and an ordinary person (answered less often by chance because replies point at other messages) also gets Q1. The spec says the track must compare a person with what the group does for others; that comparison is not built. FEM quiet stage matches the consensus exactly on 37% of chats (within one on 100%), with no Q2 flags at all.
3. The gap for the loud stage is a reader problem, so the trained AI reader (phase 3) matters more than any rule change to FEM.
**Honest limits.** AI-written chats, AI labels, one family of labellers dominating the consensus, 40 chats. The consensus is whatever two Claude instances and one Qwen agree on. It shows where the engines and the AIs disagree; it does not show who is right.

---

## Quiet track fix (2026-11-14)

Found by the AI benchmark: the track missed real freeze-outs and flagged ordinary people. Three changes in `behaviour.py` and `quiet.py`:
1. **Compare with the group (spec 7).** Each person now has an unanswered share (their messages that were old enough to be answered and were not comments on a post, that got no answer) and the median share of the others. A person is reported only if their share is at least two thirds and at least 0.25 above the group's median. The values are guesses. A person who is left unanswered as often as everybody else is not reported (this also covers star-shaped threads where everybody replies to the first post).
2. **End of a chat.** A message with no answer counts as "ignored" with only one later answered message from others, if every other later message that was old enough to be answered has an answer (a third unanswered message near the end of a chat cannot have two answered ones after it). Before it needed two.
3. **Hub size 4, not 3.** Replies to a post that four or more different people reply to are comments (never "ignored"). With three the ignored person in a small group chat who replied to the first message was hidden (seen in a family chat). The group comparison now covers the forum case better than the hub rule did.
**Result on the AI benchmark (development look, not accuracy).** FEM's quiet stage matches the AI consensus exactly on 71% of chats (was 37%), within one on 100%. Real freeze-outs: 3 of 5 now reach Q2 (was 0), 2 stop at Q1. 8 chats the AIs call Q0 get Q1 (a single unanswered message): the spec's Q1 is "one message goes unanswered", the AI labellers treat a closing line that needs no answer as nothing. 163 tests pass, including 4 new for the group comparison and the end of a chat.
**Open.** Should Q1 need two unanswered messages, or stay at one as the spec says? (Owner decision, step 14 of `FEM_OPEN_STEPS.md`.) The 2 freeze-outs that stay at Q1 and the thresholds need more chats, not more rules.

**Q1 is a hint, Q2 is the signal (2026-11-14).** Q1 stays at one unanswered message (spec) but is now named "Q1 Possibly ignored", carries `confidence: "possible"` and says in its text that it is only a hint: no warning, no alarm. Q2 and Q3 carry `confidence: "pattern"`. A quiet early warning (W) now needs a person who stands out from the group. The FEM tab uses the new name. 128 tests pass (one new).

---

## Do the engine's flags go with the stages? (2026-11-14)

`evals/fem_ai/flags_vs_fem.py` runs the PTB rules engine on the 35 timed chats of the AI set (the widest flag list, as the Core gets it) and compares with the AI consensus and FEM (`flags_vs_fem_dev.json`). Development look, not accuracy.
- **Loud stage: yes, fairly.** Rank correlation of the flag count with the AI loud stage 0.57; flags of level 2 or higher 0.64; with FEM's loud stage 0.62 to 0.64. Fights average 4.4 flags, calm chats 0, pile-ons 0.75, slow burns 0.2.
- **Quiet stage: no.** Correlation is slightly negative (-0.20 to -0.41). All 5 quiet-harm chats have 0 flags: the engine flags words, and quiet harm has none. FEM's quiet track is the only thing that sees it.
- **Per message.** 89% of the flagged messages carry a sign the AI labellers marked (the flags are mostly right), but only 22% of the messages with an AI-marked sign are flagged (the flags miss most). Same weakness as the under-calling found before: the engine's words miss mild digs and sarcasm.

---

## The AI reader for FEM (2026-11-14)

**Built.** `ptb_app/fem_reader.py`: a model reads the chat in windows and proposes findings; it reuses the proposer of `escalation_ai` (prompt, windows, strict check of the answer, masking through `callers._outgoing`). Default engine: this computer's own Ollama. `claude_cli` (the logged-in `claude` command) is allowed for TESTING on made-up chats only, because the chat leaves the computer. `fem_adapter.run(..., extra, reader)` adds the proposals to the word rules; the checker decides. Any failure is "not read" (if no window worked the whole reading says so), a message the model gave no entry for is left out, never calm. A message set aside by the hand-off screen never gets a proposal. Two checker guards on what a reader proposes (`fem_adapter.guard_ai`): a harm marked "endorsed" in a message with laughter or a fond word is banter (the word rules' own rule), and a mild (strength 1) personal attack or ridicule is softened to a provocation (the Core's strict-level step). `evals/fem_ai/run_reader.py` saves what a reader proposed; `ai_eval.py benchmark --reader FILE` adds the readings core_ai and fem_ai. 9 tests (`tests/test_fem_reader.py`); 161 pass with the others.
**Result with `qwen2.5:32b` (local) against the AI consensus, 40 chats (development look, not accuracy).**
| FEM | words only | + AI reader |
|---|---|---|
| Loud stage exact | 44% | 59% |
| Loud stage within one | 71% | 88% |
| "Feeds itself" message within one | 29% | 57% |
| Quiet stage exact | 71% | 71% (the reader does not change it yet) |
| False R flags | 3 (0% on low chats) | 11 (27% on low chats) |
The reader finds far more (better stage match, better escalation point), and it also raises more false alarms: 27% of its "feeds itself" flags are on chats the AI labellers call S2 or lower, above the 20% bar we froze for the real test. Without the two guards it was 44%, so the guards matter; they are not enough yet. The Core with the same reader behaves the same way (it also gains recall and loses on false flags).
**Honest limits.** AI-written chats and AI labels, 40 chats, one local model, the reader's prompt is the Core's existing one (not tuned for FEM, no "did it need an answer" question yet, no sign 2). Agreement with AI judgement, not accuracy.
**Next.** Cut the false alarms (a second reader or a stricter rule for "feeds itself"), add the "needs an answer" question, tune the prompt on a dev part of the chats and test on the rest.

**Same test with the Claude login (`haiku`, `claude_cli`, made-up chats only).** FEM with the reader: loud stage exact 59%, within one 82%, "feeds itself" message within one 86% (7 labelled chats), false R flags 14, 36% of them on low chats. The Core with the same reader: 56%, 87%, 88%, 17 flags, 41%. So the picture is the same with a very different reader: far better recall, and false alarms above the 20% bar. The Claude reader is also the family that wrote the chats and two of the three labellers, so its numbers are probably flattering. Files: `reader_claude_haiku.json`, `benchmark_dev_claude_haiku.json`.

---

## Two readers must agree (2026-11-14)

`fem_adapter.agree_readers`: a harm counts for a message only if every reader proposed a harm for it, kept at the milder strength; refusals and repairs (they raise no stage) need one reader; one reader on its own is unchanged. `ai_eval.py benchmark --reader A --reader B [--only "setting,setting"]` adds `fem_agree` and `core_agree`. 10 tests in `tests/test_fem_reader.py`.
**All 40 chats (Qwen 32b + Claude haiku agree):** FEM loud stage exact 59%, within one 85%, "feeds itself" within one 57%, false R flags 10, 20% of them on low chats (one reader alone: 11 flags, 27%; words only: 3 flags, 0%). The Core with the same two readers: 51%, 82%, 18 flags, 44% wrong. So FEM's own two-kinds-of-signs rule for S3 already holds back false alarms the Core lets through, and agreement helps a little more.
**Tuned on part, tested on the rest (gaming, workplace, service = 24 chats; family, forum = 16 chats).** On the first part agreement cut false R flags from 33% to 0%. On the held-out part it did not help: 33% (2 of 6 flags wrong) against 20% (1 of 5) for one reader. With 5 or 6 flags a part, one flag moves the rate by 17 to 20 points, so this shows nothing either way.
**Honest reading.** Agreement may cut false alarms; 40 AI-written chats cannot show it. The reader results are agreement with AI judgement, not accuracy. To settle this the set needs hundreds of chats, written by more than one family of writers, and the same three labellers (or more) on all of them.

---

## 60 more chats, a held-out test (2026-11-14)

**Data.** 60 new made-up chats (12 per setting): 40 written by Claude writers (new topics), 20 by `qwen2.5:14b` on Ollama (`write_chats.py`, a different family; a 32b writer was far too slow, so 14b; 20 of 20 chats valid). Labelled by three labellers: Claude A (two agents, 30 chats each, merged), `qwen2.5:14b` and `qwen2.5:32b`. Consensus: loud-stage kappa lowest pair 0.73 (trusted), quiet-stage 0.33 (not trusted); 2 of 60 loud stages contested. Files in `evals/fem_ai/`: `raw2/`, `chats_dev2.json`, `labels2_*.json`, `consensus_dev2.json`, `reader2_*.json`, `chats_all.json` and `consensus_all.json` (all 100), `benchmark_all.json`, `benchmark_heldout.json`. The set has 100 chats; the first 40 were used to choose the guards and the agreement rule, so **the 60 new chats are a held-out test of those choices.**
**Held-out result (60 chats; agreement with AI consensus, not accuracy).**
| | Core, words | Core + reader | FEM, words | FEM + reader |
|---|---|---|---|---|
| Loud stage exact | 43% | 64% | 44% | 67% |
| Loud stage within one | 85% | 93% | 87% | 92% |
| "Feeds itself" message within one (6 labelled) | 0% | 67% | 0% | 67% |
| False R flags (share on low chats) | 1 (0%) | 18 (44%) | 2 (50%) | 17 (47%) |
All 100 chats: FEM + reader 64% exact, 91% within one, false R 28 flags (39%); two readers agreeing 63%, 88%, 25 flags (36%); Core + reader 60%, 88%, 37 flags (46%). FEM's quiet stage: 74% exact, 7 false Q flags (43%).
**What held and what did not.**
- **Held:** an AI reader lifts the stage match and finds the escalation point (the stage within one is about 92% on chats it had not been tuned on). FEM does a little better than the Core with the same reader and has fewer false alarms.
- **Did not hold:** the false alarms. On the held-out chats they are 47%, far above the 20% bar, and the two guards and the agreement rule (tuned on the first 40) did not carry over: agreement gives 47% too. Most false flags are chats the labellers call S2 where FEM says S3 (5 chats), so the question is the S2 to S3 border: FEM's S3 may be too eager, or the labellers too strict.
- **Quiet track:** 43% of its Q2 flags are on chats the labellers call Q0 or Q1; the labellers themselves disagree on the quiet stage (kappa 0.33), so this number means little.
**Next.** Read the S2-vs-S3 chats and decide whether FEM's S3 rule or the guide is off (step 16, continued).

---

## S3 needs a clear attack (2026-11-14)

**Found by reading the five false alarms of the held-out chats.** All five went to S3 the same way: sign 4 ("more join in") plus sign 5 (contempt), with every message mild (strength 1): a second person adds a dig ("Mum come on", "calm down") and the rules said "two kinds of signs, more than one writer". The labelling guide says S3 needs a clear attack on at least one side, the Core reads two mild taunts both ways as friction, and the spec's S1 is "only mild signs". The spec's S3 line does not say it, so this is a decision: **S3 now needs a clear attack (strength 2 or more), i.e. S3 builds on S2.** Mild digs from many people stay S1 and are still counted as signs (so the early warning still sees them). One change in `loud.py`, one new test. 175 tests pass.
**Effect (agreement with AI consensus; the held-out 60 chats are no longer clean for this rule, because the rule was found on them; the first 40 are the check).**
| | before | after |
|---|---|---|
| False R rate, 60 newer chats, FEM + reader | 47% (17 flags) | 20% (10 flags) |
| False R rate, first 40 chats (not used to find the rule) | 27% | 20% |
| Loud exact, newer 60 / first 40 | 67% / 59% | 73% / 59% |
| Loud within one, newer 60 / first 40 | 92% / 88% | 98% / 82% |
| "Feeds itself" within one, newer 60 / first 40 | 67% / 57% | 50% / 43% |
All 100 chats: FEM + reader 67% exact, 92% within one, false R 15 flags (20%, the 20% bar); two readers agreeing 67%, 90%, 13 flags (15%); Core + reader 60%, 88%, 37 flags (46%). Quiet stage 74% exact, 43% of the Q flags on low chats (labellers disagree on this stage, so it is not trusted).
**The price.** The escalation point (R) is found within one message on 46% of the labelled chats (13 chats), under the 60% aim, because a chat with only mild digs no longer reaches S3 at all. Whether those chats are S3 is a question for the guide, not the code.

---

## The escalation point (R) and the readers' strength numbers (2026-11-14)

**Why R was missed.** On the chats where the labellers mark a "feeds itself" message but FEM's R is late or missing, the readers had proposed the right thing and given it the wrong number: both readers label "you're careless and everyone knows it", "Pathetic", "Useless for this kind of thing" as ESC-02 (an explicit personal attack) with strength 1 (a mild dig). FEM's softening guard turned those into provocations, so the chat never reached a clear attack and never reached S3. Switching the softening off gives R within one message 62% but false alarms 44%.
**Change.** `agree_readers`: when every reader proposed ESC-02 for the same message, it is a clear personal attack (strength 2): two readers seeing the same attack is the evidence for the strength that one reader's number does not give. A single reader still gets the softening. One test added.
**Result (two readers agreeing, FEM; agreement with AI consensus, not accuracy).**
| | first 40 | newer 60 | all 100 |
|---|---|---|---|
| Loud stage exact | 68% | 75% | 72% |
| Loud stage within one | 91% | 96% | 94% |
| R within one message (labelled chats) | 71% (7) | 67% (6) | **69% (13)**, aim 60% |
| False R flags (share on low chats) | 9 flags (0%) | 12 flags (33%) | 21 flags (**19%**, bar 20%) |
Core with the same two readers: 58% exact, 86% within one, R 64%, 34 flags with 47% wrong. The rule was chosen on all 100 chats, so these numbers are not a clean test; the split shows the false-alarm rate is not stable (0% on one part, 33% on the other, 21 flags in all). A new, untouched set of chats is needed before any of this is believed.
Quiet stage unchanged (74% exact, labellers disagree on it).

---

## Fresh test set: the plan, written BEFORE any result (2026-11-14)

Code under test is frozen at commit `a798068` (nothing in `felixa_fem/`, `fem_adapter.py` or `fem_reader.py` may change before the result is written down). New chats in `evals/fem_ai/raw3/`, 60 of them (12 per setting), new topics, longer (10 to 20 messages), several writing styles; none used for any earlier rule. Labelled by Claude A (two agents), `qwen2.5:14b`, `qwen2.5:32b`; read by `qwen2.5:32b` and Claude haiku. One run, reported whatever it shows. Numbers to report: loud stage exact and within one; escalation point (R) within one message; false R share on low chats; quiet stage exact and false Q share (quiet labels are not trusted if their kappa is below 0.60, as before); per setting and the worst setting. Aims (the frozen targets of spec section 10, applied to AI consensus): loud within one at least 85% with no setting below 75%; R within one at least 60%; false R at most 20%. A miss is a miss. After the result, any change to the rules makes this set a tuning set and a new fresh set is needed.

---

## Fresh test set: the result (2026-11-14), one run, code frozen at `a798068`

60 new chats (846 messages, 5 settings, 11 without times), labelled by Claude A, `qwen2.5:14b`, `qwen2.5:32b` (loud-stage kappa, lowest pair 0.72, trusted; quiet-stage 0.28, not trusted; 7 of 60 loud stages contested and left out); read by `qwen2.5:32b` and Claude haiku. Files: `chats_fresh.json`, `labels3_*`, `consensus_fresh.json`, `reader3_*`, `benchmark_fresh.json`. Agreement with AI consensus, not accuracy.
| | Core + 2 readers | FEM + 2 readers agreeing | FEM + 1 reader | FEM, words only |
|---|---|---|---|---|
| Chats read | 60 | 49 (11 have no times: "not read") | 49 | 49 |
| Loud stage exact | 60% | 55% | 59% | 41% |
| Loud stage within one | 94% | 95.5% | 95.5% | 70% |
| Worst setting, within one | 89% | 90% | 83% | 50% |
| "Feeds itself" message within one (8 chats) | 50% | 50% | 38% | 12% |
| False "feeds itself" flags | 18 (39% wrong) | 15 (33% wrong) | 10 (30% wrong) | 2 |
| Quiet stage exact | none | 61% (labellers do not agree on it) | | |
**Against the aims written before the run.**
- Loud stage within one at least 85%, no setting below 75%: **met** (95.5%, worst setting 90%).
- "Feeds itself" message within one at least 60%: **missed** (50% of 8 chats).
- False "feeds itself" flags at most 20%: **missed** (33%).
- FEM must beat the Core on stage match and false R flags: **not shown.** Within one they tie (95.5% against 94%); exact match the Core is better (60% against 55%); false R 33% against 39% (15 against 18 flags, a small difference). And the Core reads all 60 chats while FEM does not read the 11 chats without times.
**What this says.**
- The 20% false-alarm result on the first 100 chats **did not hold** on fresh chats: it was partly tuned to them (as the split had hinted: 0% on one part, 33% on the other).
- The big gain comes from the AI reader, and the Core gains almost as much from it. What FEM adds is the quiet track, the early warning, the gate and the analytics, not a better stage on these chats.
- Words only, FEM is no better than the Core.
- The sample is small (8 chats with a labelled R, 15 flags): a difference of two or three chats moves a number by 20 points.
**What was not done after the result.** No rule was changed. This set is now a tuning set if anything is changed from here.

---

## The AI reader in the FEM tab (2026-11-14)

**What the person sees.** In the FEM tab a "Read with" list: word rules only, or the AI reader with any model installed in Ollama on this computer (the app's default model is preselected when Ollama is there). The chat does not leave the computer (only Ollama on this machine is accepted; cloud engines are not offered). The result says which model read it and how many messages were read, and how many parts failed (those messages are then read by word rules only, said in words). If no part works, the answer is "not read" with the reason, never calm. Word rules only stays one choice; the whole list is missing when Ollama is not found.
**What was changed.** `main.py`: `POST /api/jobs/{id}/fem` takes an optional `reader_model` (checked against the installed models; 409 if Ollama is missing, 400 if the model is not installed, 422 for a bad name). `pipeline.py`: passes it on. `fem_adapter.run_safe` runs `fem_reader.read` and hands the findings to the checker. `web/js/fem_panel.js`, `api.js`, 2 CSS lines. Tests: 3 new in `tests/test_job_fem.py` (a fake model; its findings pass through the checker, a finding for a message that does not exist is dropped, a reader that fails gives "not read", the model must be installed); 5 new checks in `web/tests/fem_panel.mjs`. Tried in the in-app browser on a test copy of the app (port 8899, stopped afterwards): demo chat, `qwen2.5:14b`, 99 of 99 messages read; the stage went from S3 (word rules) to S4, with the first hostile incident at message 10 (word rules: 30). The live app on port 8795 was not restarted and still runs the old code.
**One reader, not two.** The app uses one model. The "two readers must agree" rule is built (`agree_readers`) but not offered in the app yet: it doubles the time, and on the fresh set it did not clearly help.

---

## Second look at the fresh set: the plan, written BEFORE the result (2026-11-14)

Two changes since the first fresh result (commit `a798068`), both found on the 100 tuning chats: (1) the reader prompt `fem2` (strength calibration, joining-in lines, banter, apology; now the default of `fem_reader.read`); (2) S3 needs two clear attacks (strength 2 or more), not one. On the tuning chats (reader `qwen2.5:32b` alone): loud exact 73%, within one 96.5%, escalation point within one 77% (13 chats), false R 23% (22 flags); before: 67%, 92%, 46%, 20%. Both changes together are frozen at the commit that holds this note.
**This is a second look, not a clean test:** the fresh 60 chats were already used once, and I read 6 of their errors (not the labels' details of the others). Treat the result as weaker evidence than the first fresh run, and note it as such. Reader: `qwen2.5:32b` with `fem2`, alone (the setting the app offers), and with the earlier Claude haiku reader agreeing (`reader3_claude_haiku.json`, old prompt). One run, whatever it shows. Aims as before: loud within one at least 85% (no setting below 75%), escalation point within one at least 60%, false R at most 20%.

**Second look at the fresh set: the result (2026-11-14).** One run, code frozen at `d43ce18`, reader `qwen2.5:32b` with the `fem2` prompt (`reader3_fem2_qwen32b.json`; `benchmark_fresh2.json`). Agreement with AI consensus; a second look, so weaker evidence than a clean test.
| | Core + same reader | FEM + one reader | FEM + that reader and haiku agreeing | FEM, words only |
|---|---|---|---|---|
| Chats read | 59 | 49 | 49 | 49 |
| Loud stage exact | 49% | 61% | 64% | 39% |
| Loud stage within one | 92.5% | **100%** | 98% | 70% |
| Worst setting, within one | 88% | 100% | 83% | 50% |
| Escalation point (R) within one (8 chats) | 50% | **62.5%** | 37.5% | 12.5% |
| False "feeds itself" flags | 30 (53% wrong) | 13 (**23%** wrong) | 10 (20% wrong) | 1 |
**Against the aims.** Loud stage within one at least 85%, no setting below 75%: met (100%, worst 100%). Escalation point at least 60%: met with the one reader (62.5%, 5 of 8 chats), missed with agreement (37.5%). False alarms at most 20%: just missed with one reader (23%, 3 of 13 flags wrong), met with agreement (20%). Better than the Core on all three (false alarms 23% against 53%). Compared with the first fresh run (FEM + one reader: 59%, 95.5%, 37.5%, 30%) every number moved the right way.
**Caution.** Second look at the same chats; 8 chats with an escalation point and 13 flags (one chat moves a number by 8 to 12 points); AI-written chats, AI labels, labellers agree on the loud stage at kappa 0.72 and barely on the quiet stage (0.28). The changes were chosen on other chats first, which is why this is still useful evidence, but it is not proof.

---

## Third fresh set: the plan, written BEFORE any result (2026-11-14)

Code under test is frozen at commit `59ac8d5` (nothing in `felixa_fem/`, `fem_adapter.py`, `fem_reader.py` changes until the result is written down; the reader is `qwen2.5:32b` with the `fem2` prompt, one reader, as the app offers it). 60 new chats in `evals/fem_ai/raw4/` (12 per setting): new topics, longer (12 to 26 messages), and a more realistic mix: more calm and neutral chats than before (5 calm or friendly, 2 slow-building digs, 1 clear fight, 1 pile-on, 1 quiet harm, 1 repair, 1 hard case per setting) so that false alarms are measured on the chats that matter most. Labelled by Claude A (two agents), `qwen2.5:14b`, `qwen2.5:32b`. Numbers to report: loud stage exact and within one; escalation point (R) within one message; false R share on low chats; false alarm share on calm chats (chats the consensus calls S0 or S1 where FEM says S3 or higher); quiet stage exact (labels not trusted below kappa 0.60); per setting and worst setting. Aims: loud within one at least 85% with no setting below 75%; R within one at least 60%; false R at most 20%. One run, a miss is a miss. If the result is bad it is reported as bad; no rule is changed after it without a fourth set.

**Third fresh set: the result (2026-11-14).** A clean test: 60 chats nobody had seen (1,020 messages, 12 to 26 messages each, 21 calm or friendly), code frozen at `59ac8d5` (checked: no change since), one run, reader `qwen2.5:32b` with the `fem2` prompt, alone. Labelled by Claude A, `qwen2.5:14b`, `qwen2.5:32b`: loud-stage kappa lowest pair 0.80 (trusted), quiet-stage 0.33 (not trusted); 3 of 60 loud stages contested and left out. Files: `chats_fresh3.json`, `labels4_*`, `consensus_fresh3.json`, `reader4_fem2_qwen32b.json`, `benchmark_fresh3.json`. Agreement with AI consensus, not accuracy.
| | Core + same reader | FEM + reader | FEM, words only |
|---|---|---|---|
| Chats read | 60 | 50 (10 have no times or links: "not read") | 50 |
| Loud stage exact | 60% | 68% | 47% |
| Loud stage within one | 95% | **100%** (every setting 100%) | 79% |
| Escalation point (R) within one (6 labelled chats) | 50% | **67%** (4 of 6) | 33% |
| False "feeds itself" flags | 19 (58% wrong) | 11 (**27%** wrong, 3 flags) | 3 |
| Quiet stage exact | none | 68% (labels not trusted) | 68% |
**Against the aims written before the run.** Loud within one at least 85%, no setting below 75%: **met** (100%, worst 100%). Escalation point within one at least 60%: **met** (67%, but 6 chats). False alarms at most 20%: **missed** (27%: 3 wrong flags out of 11). Better than the Core on all three. **No calm or friendly chat (consensus S0 or S1) was read as S3 or higher**: all 3 wrong flags are chats the labellers call S2 that FEM calls S3, the same border as before. The quiet stage: 2 of 3 Q flags were on chats the labellers call Q0 or Q1.
**Trend across the three fresh sets** (FEM + one reader, loud within one / escalation point / false alarms): first 95.5% / 38% / 30%; second look 100% / 62.5% / 23%; third, clean 100% / 67% / 27%. The two aims the changes were meant for hold on a clean set; the false-alarm aim is still missed by a few chats (3 flags). With 6 and 11 chats the margin is thin: one chat moves a number by 9 to 17 points.
**Still true.** AI chats, AI labels, one family dominates the writers and one labeller; no human has labelled anything; the S2-to-S3 border is a judgement call the labellers share only partly. No accuracy is claimed.

## Order-only fallback and the strip test (2026-11-14)
**Built (off by default).** `analyze(..., order_fallback=True)` (and `fem_adapter.run/run_safe`, the endpoint field `order_fallback`, a checkbox in the FEM tab): a chat that fails the gate (too few times and reply links) is read from words and message order only. The result has `mode: "order_only"` and `read_basis` saying so; the gate result is kept as it was; the quiet track is off (no stage, no Q mark). A chat that passes the gate is read in full mode as before. The loud-track code (`loud.py`) uses no times; the checker uses reply links only to find a target and falls back to the previous other speaker.
**Also built.** `loud.close_call` on every exchange: S3 on exactly two clear attacks, or S2 although two clear attacks were found, is called a close call (a hint, no stage or mark changes). On the third fresh set it marks 3 chats; 2 of the 3 are chats the labellers rate lower than FEM (it covers half of the wrong escalation flags: the other two had four clear attacks). The FEM tab shows it, and shows the agreement numbers of the third fresh set as "agreement with AI labels, not accuracy".
**Strip test** (`evals/fem_ai/strip_test.py`, result `strip_fresh3.json`; the same 60 chats and AI consensus as the third fresh set; reader `qwen2.5:32b`, prompt `fem2`; the reader was run again on the stripped chats because it sees reply links). Agreement with AI consensus, not accuracy:
| Reading | Loud within one | Loud exact | R within one (6 chats) | R flags wrong |
|---|---|---|---|---|
| Full (times and links; the 10 untimed chats via the fallback), reader | 98% | 68% | 67% | 4 of 12 |
| No times, links kept, reader | 98% | 68% | 67% | 4 of 12 |
| Both removed, fallback, reader run again | 96.5% | 63% | 50% | 5 of 13 |
| Both removed, fallback, word rules only | 82.5% | 51% | 33% | 0 of 3 |
Word rules alone give the same result with and without times and links (82.5%, 33%). With the same reader findings no chat changed its loud stage, Y or R when times and links were removed (60 of 60 identical); the whole difference of the reader row comes from the reader reading the chat again without reply hints, which moves about one chat (R 4 of 6 to 3 of 6; one more wrong flag). The 10 chats that had no times or links from the start: loud within one 90%, exact 70%, one R flag and it was rated lower by the labellers.
**What it cannot say.** Quiet track: this set has 59 chats the labellers rate Q0 and one Q3, so it says nothing about what is lost without times (the quiet track is off in this mode and no longer raises its 3 false flags: that is why "quiet exact" rises from 73% to 98%; it is not a gain). Earlier sets had more freeze-outs. A made-up chat mostly answers the message before it, so reply links matter less here than in real group chats. One run per variant; run-to-run noise of the reader was not measured. Small samples throughout.
**Decision left with the owner.** The fallback stays a choice (checkbox in the FEM tab and an API field, off by default). Switching it on by default would show a weaker stage for chats that today say "not read".

## FEM always reads (owner decision, 2026-11-14)
The owner decided: "Make it default. Never allow not to read. Always read." This overrides spec section 4 (the gate) in the app, and the spec now says so.
- **Order-only is the default** in `fem_adapter.run`, `run_safe`, `Live` (the live reader), the endpoint (`order_fallback`, true unless false is sent) and the pipeline. The checkbox in the FEM tab is gone. The package function `felixa_fem.analyze` keeps the strict gate unless `order_fallback=True` is passed, so the spec tests and the old evaluations still run; `fem_adapter.run(..., order_fallback=False)` restores "not read".
- **Reader failure no longer means "not read".** If no window of the AI reader works, FEM reads with the word rules and says so (`reader_failed`, a note, and a line in the tab). That reading is weaker: the AI reader finds much more.
- **Still "not read" or "failed":** a chat with no text messages (nothing to read) and an internal failure of FEM. Both are said plainly and never shown as calm.
- **The honest cost.** A chat without times now gets a stage that rests on words and order only. In the strip test (above) this lost little on the made-up chats, but real chats were not tested, and a calm result there only means no sign was found in the words. The note says so.
- Old evaluation numbers are unchanged: `fem_eval.fem_read` passes the switch explicitly (false unless the strip test sets it).


## First test on public chats (CGA-WIKI), 2026-11-15
- Data: Wikipedia Conversations Gone Awry (ConvoKit, 4,188 conversations, 30,021 comments), downloaded to `/Users/felixa/fem_public/` outside the repo with the owner's OK (45.2 MB zip). No licence file came with it; do not share it. Not in Google Drive (owner chose to skip; the connector limit is 10 MB).
- Code: `evals/fem_public/import_cga_wiki.py` (conversations to FEM chats; section headers dropped) and `evals/fem_public/score_cga.py` (FEM against the crowd label "the conversation reaches a personal attack").
- Result (agreement with crowd labels on this one question; not accuracy; not stage accuracy): see step D in `FEM_OPEN_STEPS.md`. Word rules alone flag stage 2+ in 41% of attack chats and 2.9% of others (838 test chats); with the reader, 65% and 5% on a balanced 200-chat sample. Every attack conversation ends on the attack comment, so this is detection at the end, not early warning.
- Limits: talk-page chats are short (median 6 comments) and two-to-few people, not group chats; "no attack" chats are not guaranteed calm; one reader model; one sample.

## Step T: name-calling prompt `fem3`, 2026-11-15
- Change: `FEM_RULES3` in `server/ptb_app/fem_reader.py` (fem2 plus one rule: a name or label put on a person is a personal attack, strength 2). Selected with `prompt="fem3"`; the default stays `fem2`. Test: `tests/test_fem_reader.py`.
- Why: on CGA-WIKI 23 of 100 attack chats ended on a comment the reader gave strength 1 ("Go away, troll.").
- Results (agreement with crowd labels on one question; not accuracy), stage 2 or higher, attack chats / other chats: train sample fem2 77% / 8%, fem3 87% / 11%; untouched test sample fem2 65% / 5%, fem3 74% / 11%. Made-up third fresh set: exact 68% to 75%, within one 100% to 98%, false R flags unchanged (11). The test sample was looked at once for fem2 and once for fem3; a further change should be tested on a different sample.
- Over-reads seen in the false flags: a grammar correction, "excuse the dumb question", "WP:OWN issues". Next: T2.
- **T2 (same day):** `fem4` (`FEM_RULES4`): a label on the other person is strength 2; not when it is about the writer, a third person, an idea, an edit, a source or a policy, or only a correction. Train sample 83% / 9%. On a new test sample 2 (200 chats, none used before; `--seed 7 --skip`): fem2 75% / 10%, fem4 76% / 10%. Sample 1 gave fem2 65% / 5%, so differences under about 10 points between 200-chat samples are not reliable. No prompt was made the default. Third fresh set with fem4: exact 72%, within one 98%, false R flags 11 (27%).
- **T closed (all 838 test chats, 2026-11-15):** `fem2` 70.7% / 8.6% (attack chats / others, stage 2 or higher), `fem4` 75.5% / 11.2%; paired difference +4.8 (+/-2.9) and +2.6 (+/-2.3) points. Not made the default: with rare attacks in real chats the extra false flags would outweigh the extra catches. The prompt `fem2` stays.

## Pattern names on marks, 2026-11-15
- Request from the spec session after the owner decided the Pattern Engine is no longer a second engine: FEM marks carry the pattern name and family from the catalogue, with no change to any stage or W/R rule.
- Built: `felixa_fem/reference/catalogue.json` (a copy of the FPL catalogue, source commit `0528466`, SHA-256 `25129b00c8f8...d3606ae`, README inside), `felixa_fem/reference.py` (`annotate`, `label`), one line in `analyze2.py`, the pattern name in two cells of the FEM tab.
- What it reads: only `id`, `name`, `family`, and the row's codes. Danger rows are never used as a label; Q and B marks are not labelled; an event with no strength (not counted) or an unknown code gives no label.
- Check (`evals/fem_public/dump_results.py`): the full result of every chat saved before and after, compared with the `pattern` key removed. 60 made-up chats and 838 CGA-WIKI chats: 0 differences. Marks with a name: 69 of 80 and 493 of 529 (most common: Personal attack, Targeted dismissiveness, Provocation, De-escalation / repair). Tests: `tests/test_fem_reference.py` (4), `web/tests/fem_panel.mjs` (23), 925 FEM-related tests pass.
- Limit: the reader and word rules emit only nine ESC codes, so a name is one of nine patterns (Y, W, R, G) and never one of the 131 finer behaviours unless engine flags supply PTB ids. A name is a label, not evidence that the finer pattern happened.

## Core vs FEM on real chats (CGA-WIKI, 838 test chats), 2026-11-15
- Same chats, same AI reader proposals (`fem2`, qwen2.5:32b), Core given no engine flags. Question: does the conversation reach a personal attack (crowd label; agreement, not accuracy).
- Stage 2 or higher, attack chats / other chats: Core 83.6% / 16.5%, FEM 70.7% / 8.6%. Stage 3 or higher: Core 21% / 3.1%, FEM 8.8% / 1.0%. Stage 1 or higher: Core 94.5% / 30.1%, FEM 93.1% / 27.5%. Word rules alone: Core 47.9% / 4.1%, FEM 41% / 2.9%.
- Reading: FEM flags fewer chats (fewer false flags and fewer catches). Matching the false-flag rate, the two catch about the same share, so this question does not show FEM to be better. It does not test FEM's early warning, S3 rule or quiet track.
- Limit: the Core ran without the app's engine flags, which the real app adds. Script: `evals/fem_public/score_core.py`.

## High Risk lane in the FEM tab, 2026-11-15
- `web/js/fem_panel.js`: `heldFacts(R.safety, shown)` and a "Held for a person" block (alert name and message numbers; the Sensitivity filter is passed in by `escalation.js`: `statusShown(status, levelNow())`). Shown also when FEM did not read the chat. A notice says how many messages were set aside because of words about danger and that FEM did not read them. Server and FEM code unchanged, so every stage is unchanged.
- Tests: `web/tests/fem_panel.mjs` (27), `web/tests/language.mjs` passes (two sentences reworded earlier so the page text has no "accuracy"). `web/tests/escalation_ui.mjs` expected five subtabs; the FEM tab (added earlier) made six, so three checks had been failing since then; updated to six, 71 checks pass.
- Not done: a look at the lane in a live browser (the mock has no FEM result to show it).
- **Live check (2026-11-15):** test copy of the app on port 8899 with a temp data folder (stopped afterwards; 8795 untouched). A made-up 14-message chat pasted without times, read with the local engine and then FEM with the local qwen2.5:14b reader. The FEM tab showed: Core S3 against FEM S4, first escalating message 6 with the pattern name "Personal attack", the quiet track off ("no times") with the order-only note, "Held for a person: Blackmail or exposure threat: message 12", and the notice that 1 message was set aside and not read by FEM. Layout looked right at 1024 px. Seen, not fixed: nothing needed fixing. Not seen: a chat with times (full reading), the lane with several matches.

## Step J: contexts to FEM profiles, 2026-11-15
- `fem_adapter.choose_profile(context, chosen)` returns (profile, why): the person's choice, else Gaming and adults for the gaming area of an Online community, else General. `with_profile` runs FEM with it and adds `profile_source` ("chosen", "context", "default") and `context_key` to the answer. `POST /api/jobs/{id}/fem` takes `profile` ("general", "gaming_adults", "kids"; anything else is refused with 422). The FEM tab has a Setting menu (Automatic, General, Gaming and adults, Kids) and says which setting was used and why.
- Kids is never chosen for the person: the app has no age. The High Risk lane and the meaning of a sign never move with a setting.
- Check: 60 made-up chats, General against the earlier results: stages, marks and every other field identical, except the profile `known` flag (now true) and the note "No profile was given; General was used." (gone). 929 FEM-related tests, 31 panel checks, 71 escalation UI checks pass.
- Not done: other contexts (workplace, customer service, public institutions) have no setting of their own; a look at the new menu in a live browser.

## Toxic names on marks (step W), 2026-11-15
- `web/js/fem_panel.js`: `toxicNameFor(mark, R.safety.toxic)`; `femFacts(F, T)` puts `Personal attack: Name-calling` style text on the early-warning and first-escalating-message cells. Joined by message number; shown only if the Toxic match has an ESC code equal to the code of the mark's Pattern Library row (P02 to ESC-02, P05 to ESC-05, P08 to ESC-10). No server or FEM-rule change.
- The other session wrote the rules (`felixa_safety/toxic_words.py`, 10 entries read; its own numbers on made-up sentences: 0 of 140 harmless matched, 32 of 140 toxic found; not accuracy). My checks: FEM result identical with `TOXIC_ON` true or false; High Risk lists identical; match fields as agreed.
- Not measured: how often a Toxic name lands on a counted message in real chats; not looked at in a live browser.

## Early-warning question on CGA-WIKI (chat read without its last comment), 2026-11-15
- Script `evals/fem_public/score_early.py`. In every attack chat the last comment is the attack, so the chat was cut before it and read as is. Agreement with crowd labels on one forecasting question; not accuracy.
- 837 test chats, reader proposals of the full chat reused with the cut message's own proposal dropped (a shortcut): FEM early-warning mark (W) in 7.9% of attack chats and 3.6% of the others; FEM stage 1 or higher 48.6% and 23.5%; stage 2 or higher 16.0% and 7.0%; Core stage 1 or higher 50.7% and 26.1%, stage 2 or higher 30.7% and 13.9%. Both engines lift the share of flagged attack chats about two-fold; FEM's W is rare but selective; the Core has no W.
- Check of the shortcut on 100 chats (50 and 50) with the reader re-run on the cut chats: W 14% and 4%; FEM stage 1 or higher 62% and 26% (shortcut 54% and 24%); stage 2 or higher 18% and 4% (shortcut 12% and 6%); 14 of 100 chats had a different FEM peak. So the shortcut numbers are probably too low. A full re-run on all 837 cut chats was started (reader qwen2.5:32b, `fem2`); result to follow.

## FEM_EXPLAINED version 4, 2026-11-15
- Source edited: `docs/FEM_EXPLAINED.html`; `.docx` rebuilt with the design chat's `build_docx.py` (copied to my scratchpad; figures re-rendered with headless Chrome for Figure 6) and `.pdf` printed from the html with headless Chrome. Checked: the docx and pdf contain the new text and no longer say "design only" or "FEM is the escalation engine"; 7 figures; 32 pdf pages.
- Not re-checked: the literature table (14.3) and the source list (17), which the document itself marks as from memory.
- **Full early-warning run (2026-11-15, 745 cut chats, reader re-run on the cut chats, qwen2.5:32b `fem2`):** FEM W 6.6% of attack chats vs 3.1% of the others; FEM stage 1+ 41.3% / 22.9%, stage 2+ 11.2% / 6.2%; Core stage 1+ 42.9% / 25.5%, stage 2+ 21.7% / 11.6%. The earlier shortcut over-estimated stage 1+ here (48.6% / 23.5%), so the 100-chat check that suggested the opposite was within sample noise. Conclusion: a lift of about two-fold for both engines, FEM's W is rare and selective, early detection on this data is weak. Not accuracy.
- The FEM tab lane is now headed "Black Flags: held for a person" (owner's wording).

## Correction: the full early-warning run was scored on chats cut twice (2026-11-15)
- The 745-chat numbers above (W 6.6% / 3.1%, stage 1+ 41.3% / 22.9%, Core 42.9% / 25.5%) were wrong: `score_early.py` removed the last comment from a file that was already cut, so those chats were read without their last TWO comments. Fixed with `--already-cut`. The 100-chat check was done without the double cut and was right.
- **Corrected (837 chats, reader re-run on the once-cut chats, qwen2.5:32b `fem2`):** FEM early-warning mark 11.4% of attack chats vs 3.8% of the others (about 3 times); FEM stage 1+ 54.3% / 24.7%, stage 2+ 16.4% / 7.0%; Core stage 1+ 56.4% / 27.6%, stage 2+ 32.4% / 14.1%. About half of the attack chats show nothing before the attack. Both engines lift stage 1+ about 2 times.
- Disagreement engine (`talk_flow`, word rules on top of the Core's episodes), same 837 chats: a disagreeing reply is common in both groups (64.8% of attack chats, 58.0% of the others, lift 1.1; 2+ disagreeing replies 43.8% / 33.8%, lift 1.3), so on Wikipedia talk pages disagreement alone does not separate them. Its forecast "rising or high" anywhere: 18.3% / 8.2% (lift 2.2); added to FEM stage 1+ it adds nothing (54.5% / 24.7%) because both come from the same Core events. FEM W or the forecast: 24.3% / 9.1%. Not an improvement in lift. Not accuracy; matched controls from the same pages share their disagreement.

## Error analysis of the early-warning misses (corrected 837 cut chats), 2026-11-15
- 420 attack chats: FEM showed something (stage 1+) in 228, nothing in 192. By comments before the attack: 2 comments 32%, 3 comments 41%, 4 to 6 comments 56%, 7 or more 62%. The chats are short (median 4), and more context means more to read.
- Crude text cues (second person, capitals, exclamation marks, edit-war words) in the 192 missed attack chats: 83%, 40%, 20%, 47%; in the other (non-attack) chats: 82%, 39%, 19%, 40%. The missed attack chats look like the other chats on these cues, so the ceiling for these chats may be near. Not accuracy; word-level cues only.
- Levers that remain: more context (longer chats, the Reddit set needs the owner's yes to download), an AI cue pass for early tone tuned on the Wikipedia train split, a looser early-warning rule judged on the trade-off curve. Disagreement alone does not separate the groups (see the previous section).

## Step H, second version: FEM's stages as a setting (2026-11-15; the Core stays the default)
- See `FEM_STEP_H_PLAN.md`, "Second version". Code: `config.escalation_engine`, `pipeline.py` (one block), `fem_as_core.py` (overlay incl. toxic steps, green flags, de-escalation levels), `main.py` (`/fem` follows the setting; `/fem/stages`; `/tracks` also returns `escalation_core` and `fem`), `web/js/fem_panel.js` (switch), `web/js/extras.js` (keeps the new keys), `tests/conftest.py` (Core-only tests run with the Core), `tests/test_fem_as_core.py`.
- Decision recorded: the owner wants the Core kept and FEM made the default only after tests show it is better. The evidence so far does not show FEM better on the one real question tested, only stricter.

## Fresh set 5: the clean made-up test of FEM against the Core (2026-11-16, criterion 1 of `FEM_VS_CORE_TEST_PLAN.md`)
- 70 made-up chats written by the local qwen2.5:32b (14 in each of five settings, median 10 messages, all timed), labelled by three AI labellers (two Claude instances reading the guide, local qwen2.5:32b and 14b); loud-stage kappa between labellers 0.71 to 0.76, alpha 0.75. Consensus: S0 22, S1 29, S2 14, S3 2, undecided 3. Code frozen; one run; the same reader proposals (`fem2`, qwen2.5:32b) for both engines. Agreement with the AI consensus; not accuracy.
- Core with reader: stage exact 58.2%, within one 97.0%, R within one 1 of 2 labelled, false R flags 14 (78.6% of its flags). FEM with reader: exact 67.2%, within one 100%, R within one 2 of 2, false R flags 5 (60%). Worst setting within one: Core 91.7%, FEM 100%. Words only: both 82.1% within one.
- Reading: criterion 1 holds (FEM at least equal on within one and R, 18.6 points fewer wrong flags, exact not lower). Limits: only 2 chats have an escalation point, so R says little; FEM's wrong-flag rate (60%) is still far above the aim of 20%; one writer model, three labellers of two model families.
- Criterion 2 (real Wikipedia chats): no clear winner. Criterion 3: the early-warning mark lifts about 3 times on the test split; a second sample (the validation split, 837 cut chats) is being read. Criterion 4 (calm real chats) needs a download and the owner's yes. So FEM stays a setting and the Core stays the default.

## Criterion 3 on the validation split (2026-11-16)
- 838 Wikipedia chats (420 with an attack on the last comment, 418 without), read without the last comment, reader `fem2` on qwen2.5:32b. Agreement with crowd labels; not accuracy. Script `evals/fem_public/score_early.py --already-cut`; result `/Users/felixa/fem_public/score_early_valcut.json`.
- Early warning (W): in 10.5% of attack chats and 2.9% of other chats (rate ratio about 3.6); 78.6% of W flags were attack chats against a base of 50.1%. Start mark (Y): 20.7% against 7.4%. Stage 1 or higher: 56.2% against 26.6%. Core stage 2 or higher: 36.0% against 14.4%.
- Reading: the lift of about 3 times holds on a second sample, so criterion 3 holds for W. W is rare (about 1 in 10 attack chats), so it is a flag with low reach, not a predictor. Criterion 4 (calm chats) still needs the owner's yes for a download. Core stays the default.

## Criterion 4: Ubuntu IRC help chats (2026-11-16)
- Data: Ubuntu Dialogue Corpus v1.0, `ubuntu_dialogs.tgz` (552,499,372 bytes) from cs.mcgill.ca/~jpineau/datasets/ubuntu-corpus-1.0/, downloaded with the owner's yes; kept outside the repo in `/Users/felixa/fem_public/`. Sample: 300 chats of 6 to 40 messages from three folders (`evals/fem_public/import_ubuntu.py`). No label says they are calm; they are help chats, so any stage 2 or higher is only a rough "wrong flag" count.
- Reader `fem2` on qwen2.5:32b read all 300 (no failed windows). Core and FEM got the same proposals. Share of chats at stage 2 or higher: Core with reader 7.7% (about 23 chats), FEM with reader 2.0% (about 6). Stage 3 or higher: Core 1.3%, FEM 0.0%. Stage 1 or higher: Core 18.0%, FEM 14.7%. Words alone: both 0%.
- Reading: criterion 4 holds (FEM's rate is not higher; it is lower). Limits: one sample of 300, no human check that the chats are calm, one reader model. Agreement-style numbers only; not accuracy.
- Status of the five criteria: 1 met, 2 no clear winner, 3 met, 4 met, 5 not yet re-checked in a browser. Core stays the default until the owner decides.

## Criterion 5: no loss with FEM stages on (2026-11-16)
- Test copy on port 8899 (temp data folder, `PTB_ESCALATION_ENGINE=fem`, stopped afterwards; 8795 untouched). The demo chat run end to end through `/api/analyse`: state done, `stage_source` "felixa_fem" with 5 of 5 exchanges from FEM, highest stage S4 (Core's own answer kept beside it as `escalation_core`: S3), FEM read status "read". The Escalation page loaded with six subtabs including FEM and showed the Core's exchanges without a script error (the only console errors were my own two malformed test calls, 422).
- Tests: 39 FEM panel checks, 74 escalation page checks, the language check, and 20 backend tests (overlay, Core contract, job FEM, profile) pass. Not done: a click-through of every page with a FEM-engine run in the browser; the overlay keeps the Core's shape, which the contract test pins.
- All five criteria: 1 met, 2 no clear winner, 3 met, 4 met, 5 met (as above). The Core stays the default; FEM is a setting. The decision to switch the default is the owner's.

## The default moved to FEM (2026-11-16)
- After the five tests (1, 3, 4, 5 met; 2 no clear winner) and the owner's "ok" to the recommendation, `config.escalation_engine()` returns "fem" unless `PTB_ESCALATION_ENGINE=core`. The Core is not removed: its answer is kept as `escalation_core`, the FEM tab switch shows it, and the tests are still pinned to the Core by the conftest. One new test checks the default. Not deployed: the live app on 8795 still runs old code until the owner says to restart it. Honest size of the gain: fewer wrong flags and an early-warning mark; no clear difference on catching real attacks; with word rules alone the two tie (FEM's lead needs the AI reader, which the main run path does not yet use: next step is the one-button re-read).

## Marks renamed: one mark per stage (2026-11-16, owner's wording)
- Owner decision: marks T (Tension, S1), I (Incident, S2), E (Escalation, S3), B (Breakdown, S4), each on the first message that reaches that stage; an amber triangle for Toxic; an icon for disagreement when present; HR on black for High Risk. Diagram agreed in chat (stage line, marks coloured pale to red by intensity, HR square black with white letters).
- Built in the engine (`felixa_fem/loud.py`): the four stage marks are added to the marks list (track loud, with `stage`). The High Risk mark is now `HR` (it was `B`; `B` is now Breakdown). Pattern names are put on T, I, E and B as on Y, W, R and G; never on a High Risk mark. The older marks Y, W and R stay in the data unchanged (the frozen evaluation code and the measured early-warning lift use them; E is the same message as R). Sort order of the old marks kept.
- Before/after on the 838 Wikipedia chats (same reader proposals): 0 chats differ once the new marks are left out and `HR` is read as the old `B`; stages identical. 183 FEM tests pass (3 new in `tests/test_fem_stage_marks.py`).
- Not built yet: the stage chart with these marks in the FEM tab (T I E B, the Toxic triangle, the disagreement icon, the black HR square, intensity colours), and the legend in plain words. Next step.

## The stage chart in the FEM tab and the Q description (2026-11-16)
- Old marks W, Y, R are no longer in the marks list. They are kept as `legacy_marks` (same rules, same messages) so the evaluation code and the measured early-warning lift can still be reproduced; on the 838 chats the old marks and stages are identical to before. The Core-shaped pages take the exchange's escalation start from the I mark (the first hostile message), not from the old Y.
- FEM tab: new `web/js/fem_chart.js` draws the stage after each message with the marks T, I, E, B (colours from pale to red), G (repair), the amber skull triangle for a Toxic match, the black HR square for a message held for a person, and one quiet-track row per person who reached Q1 with the Q mark. Plain-words legend lists only the marks on the chart. The table rows are now T, I, E, B and Q. Seen in the in-app browser on a test copy (port 8899, stopped afterwards; 8795 untouched): demo chat, T at message 4, I at 9, E and B at 10.
- The Q mark carries a description of what the data showed ("Not answered while others keep talking", "Asked again, still not answered", "Not answered, then left"), never a reason: names such as stonewalling or ghosting say someone did it on purpose and are not used on Q. Specific Pattern Library names for Q wait for timing rules.
- Not drawn yet: Resolved (R, green), Empathy (green triangle with E) and Disagreement (icon): their per-message data from the Core is not wired. HR squares come from the held flags and held items of the High Risk lane.

## The T track, Behavioural Markers, version 1 (2026-11-16)
- Owner's design: FEM covers three kinds of behaviour, pre-toxic (yellow), toxic (red) and High Risk (black); the T track holds the patterns that only show over time. The full list (what is built, planned, blocked, and where it overlaps the quiet track) is `docs/FEM_BEHAVIOURAL_MARKERS.md`. The track is called the T track by the owner; its markers use the letter M, because T is the Tension mark (S1).
- Built (`felixa_fem/timing.py`, wired in `analyze2.py`; result in `fem.timing`, per exchange in `exchange_results[].timing`): pestering (K08), flooding (TX-A03, red), ghosting (E05), selective responsiveness (E04, D10, J06), repair followed by repetition (N05, N03), one person targeted over time (TX-B03, red), and a black marker when a held flag repeats within a day (it makes no flag of its own). Each marker says "consistent with", names the person, carries `overlaps_quiet`, and never moves a stage or a stage mark (stage marks are unchanged: markers live in `timing`, not in `marks`). Off without times, with the reason.
- Real-chat look (counts of what fired, not accuracy): 300 Ubuntu help chats: pestering 16, flooding 5; 838 Wikipedia chats: selective 7, ghosting 4, pestering 4. A first draft of pestering fired in 46% of the Ubuntu chats because lines typed one after another as one post counted; a 30-second gap rule between the messages fixed it.
- 11 tests in `tests/test_fem_timing.py`; 55 FEM panel checks. FEM tab: a row of M markers on the chart (yellow, red or black by kind) and a plain list of each marker. In the in-app browser on a test copy (8899, stopped; 8795 untouched) the chart was drawn with made-up data: this showed that the page forbids inline style attributes (the HR letters came out black on black), so the chart now uses plain attributes.
- Not built: version 2 (see the list), the High Risk repeat patterns beyond "a held flag repeated", and any test against labelled chats: thresholds are untested guesses.

## Chart: Resolved and Empathy (2026-11-16)
- Green R: drawn where the loud stage came back to S0 after a repair (from the exchange's `cool_downs`, no engine change).
- Green E triangle: drawn on messages the Tracks Empathy row marked (`R.tracks` empathy `marked`); only when the Empathy track was ticked for the run.
- Disagreement icon: still not drawn. No per-message disagreement signal exists outside the word lists inside Conflict; needs a decision on what counts.
- Timeline: a time-of-day line under the message numbers (from `R.times`; none without times). The behavioural-markers row is removed from the chart (it repeated the Q and stage marks); the list below the chart stays.
- Behavioural markers list: each item starts with a coloured label holding the pattern name (yellow pre-toxic, red toxic, black High Risk), not "M". T and I (or any marks on one message) are stacked on the chart instead of drawn on top of each other.
- Disagreement: a cross on every message the Disagreement tab (`talk_flow`, the owner's algorithm) reads as disagreeing with the message it answers at argument level (band 0 or 1; hostile answers are already loud-track marks). Blue when that tab's forecast stays low, amber when it is rising or high: a disagreement that may lead to escalation. Needs `R.talk_flow`; none without it.

## The FEM chart, final design (2026-11-16)
Built from the owner's approved mockup. `web/js/fem_chart.js`:
- Y axis "Escalation Stage" (S0 to S4); X axis "Time" (minutes since the first message), directly under the stage chart and above the people lines. No time line without times.
- Every mark on the stage chart: T I E B (stage marks), G (repairs in groups), R, Q, named timing patterns (name only, the reason is the tooltip), Toxic skulls and High Risk squares (below the line, in groups, no counts), Empathy triangles. No Disagreement mark (it needs at least two people: the page points to the Disagreement and Conflict tabs).
- One line for each person in the conflict (at least two harm, Toxic or held messages; at most six), pseudonyms only, one colour each. Click a person on the chart or on a line: their line is highlighted and the marks of other people fade (stage marks and shared groups stay).
- T, E and B boxes pulse slowly (gentle, more, most); no pulse with reduced motion.
- Legend: the letter inside a box as on the chart; only the marks that are drawn.
- Checked in a browser on a harness page with a 43-message chat (real engine output with the AI reader): layout matches the mockup; click highlight and dimming checked in the DOM. The harness page was removed. Not deployed.

## Deployed to the live app on 8795 (2026-11-16, owner said yes)
Copied (my files only): config.py, main.py, pipeline.py, fem_adapter.py, fem_as_core.py, fem_reader.py, felixa_fem/, web/js (api, escalation, extras, fem_chart, fem_panel), escalation.css. Not copied (other sessions): felixa_safety/__init__.py, tem*.py, coercion_words2.py, safety_library.json, mock.js, demo_showcase_chat.csv. Backup of the old folders: ~/Library/Application Support/PTB/app_backup_20261116_234312. Restarted with launchctl kickstart (com.felixa.ptb.server). Checked: imports with the app Python, / and /js/fem_chart.js and /api/options answer 200, no errors in server.log.

## Deployed again: the Toxic module (TEM) and the coercion rules (2026-11-16, owner said yes and to keep updating)
Copied: felixa_safety/__init__.py, tem.py, tem_gaming.py, coercion_words2.py, web/demo/safety_library.json (other sessions files, copied whole after the safety tests passed: 4870 passed, safety_ui 16 checks). Backup: app_backup_20261116_234924. R.safety.tem is now produced in the live app; the chart combines the two stage lines (higher wins, labelled). Owner: keep updating TEM here as it is built (each update: related tests green, backup, copy, restart, check).

## T track version 2: twelve more timing patterns (2026-11-16)
`felixa_fem/timing2.py` (called at the end of `timing.run_exchange`) and `felixa_fem/warmth.py` (word rules). Breadcrumbing, benching, initiator imbalance, hoovering, love-bombing, idealise-then-devalue swing, mixed signals, sudden warmth drop, excess checking, withdrawal after an unresolved issue, pressure after refusal, agitation cues. All yellow (pre-toxic), Pattern Library ids and names. Details and thresholds: docs/FEM_BEHAVIOURAL_MARKERS.md. Tests: tests/test_fem_timing2.py (13: each pattern fires on a made-up chat and stays quiet on a twin; a marker never moves a stage). On 300 Ubuntu chats, stages, marks and the quiet track are identical with and without version 2. All thresholds are untested guesses; the chart already draws the new patterns as named pills (no chart change).

## Deployed: T track version 2 (2026-11-17, owner said yes)
Copied timing.py, timing2.py, warmth.py after the full suite (22515 passed; the only 2 failures are not mine: the font-size page test and the store clock test). Backup: app_backup_20261117_001300. Restarted; / and /api/options answer 200, no errors in server.log.

## The older marks W, Y and R removed (2026-11-17, owner decision)
The engine no longer makes the older marks: no `legacy_marks` in the result, no W (quiet or loud), Y or R. Marks are T I E B (stages), G, Q, HR. `live.py`: `warning_n` became `tension_n` (the first message at S1). The evaluation scripts read Y as the first I mark and R as the first E mark (compare.py: the early warning W is the T mark): their numbers are NOT comparable with the earlier figures in these docs; the last commit that still made the old marks is 6c0182e. Core pages (Yellow/Red/Black/Green flag badges) are untouched: the Core is going to be replaced. Tests updated; 412 FEM-related tests pass.

## Step P: the outlook (2026-11-17)
`felixa_fem/outlook.py`: after each message, low, medium, high (or "top stage") from the risk points of the last `profile.window` messages (signs.py points; ignored, frozen out, same ask again and slow replies from the behaviour data; repair takes 2 away), with the profile levels; a rising trend (last half window against the one before, 2 points or more) moves it up one. The spec rule "W sets at least medium" is gone with W. Result: `exchange_results[i].outlook` {report_only, window, levels, by_message[{n, points, recent, before, level, trend}], last, says}. It changes no stage and no mark (test). Nothing in the app shows it.
First test, `evals/fem_public/score_outlook.py` (spec metric 7, report only, counts): share of messages after which a higher stage followed within 10 messages. 837 Wikipedia chats: low 719 of 3256 (22 percent), medium 80 of 564 (14), high 81 of 454 (18); inside each stage the levels do not rise either (S0: 24, 13, 25; S1: 10, 15, 13; S2: 17, 16, 17). 300 Ubuntu chats: 9, 5, 10 percent. So the outlook does not separate yet and stays off: it is a reading of the last few messages, not a forecast. Tests: tests/test_fem_outlook.py (5).

## FEM chart: colour-coded "Show from" filter tied to the audience (2026-11-17, owner design)
The sensitivity meter is not used on the FEM chart. A small colour-coded filter (S0 Calm, S1 Tension, S2 Incident, S3 Escalation, S4 Breakdown) fades everything below the chosen stage: the stage line, the marks, the people lines. It starts where the audience of the reading starts: Kids S0 (everything), General S1, Gaming and adults S2 (`AUDIENCE_FROM` in `fem_chart.js`; first guess, the owner may change it); a person can pick another stage, remembered for that reading. It applies to FEM, and to TEM through the combined line. It changes no stage and no mark; it only fades.

## Game categories and in-game talk (2026-11-17, owner request)
Three game settings added next to Gaming and adults: Shooters and battle royale, Team strategy games, Casual and family games (profiles.py; fields show_from, label, game_talk). In-game talk guard (`felixa_fem/gaming.py`, called in `fem_adapter.run`): violent words with game words are banter in the gaming settings unless the message reaches outside the game or the other person objects. The FEM tab's Setting list has the new choices; `PROFILE_CHOICES` and the API literal accept them; the chart filter starts at each setting's stage (shooters S3, team S2, casual S1). Tests: tests/test_fem_gaming.py (8); the rest of the FEM tests pass. See docs/FEM_GAMING.md. All values are guesses; no gaming labels yet.

## Chart reads the TEM game blocks (2026-11-17)
`temFor(tem, audience)` in fem_chart.js picks tem.by_setting.gaming_shooter for shooters, gaming_team for team games and Gaming and adults, the default block for every other audience. Soft Toxic rows TEM read as game banter (counted false) leave the skull list and are drawn faded (tooltip: not counted, no stage); a held match on game talk keeps its HR mark (never faded) with a tooltip "May be game banter, a person decides". Checked in a browser on a harness page (no console errors); the harness was removed. Not deployed.

## Deployed: old marks removed, outlook (hidden), Show from filter, game settings and in-game guard, chart reads the TEM blocks (2026-11-17, owner said yes)
Full suite: 22539 passed; 3 failed, none mine (the font-size page test, the store clock test, and a stop-timing test that depends on machine load and passes when run alone). Copied: felixa_fem/ (whole folder), fem_adapter.py, main.py, web/js/fem_chart.js, fem_panel.js, escalation.css. NOT copied (other sessions, owner has not said yes in the TEM chat): felixa_safety/ files, mock.js, demo_showcase_chat.csv. Backup: app_backup_20261117_005458. Restarted; / /api/options and fem_chart.js answer 200, no errors in server.log.

## Privacy and offence plan, steps 1 to 7 (2026-11-17 and 2026-11-18, owner: "we don't want to store anything", only offences kept)
- Rule: the app keeps nothing from a chat; only an offence record is kept, for at most 180 days (the period is an assumption to confirm). Plan note: the hub session's notes folder, `privacy_and_offence_plan_2026-11-17.md`. Built on branch `privacy-offence-record`, merged into `main` by fast-forward (5db86f4). Not deployed; the offence modules are not called by the app yet.
- Step 1, storage audit (read-only): chats and results live in memory for an hour (`store.py`); the only chat-derived text on disk is the review database (short masked quotes); the server log holds request lines only; the Claude command runs with `--no-session-persistence`.
- Step 2: `offence_record.py` (Parent ID: HMAC-SHA256 of the handle with a local key; a record has no field for text; 180-day expiry helpers). Step 3: `anonymise.py` (aliases P1, P2; message IDs, threads and reply links renumbered; text masked; unknown keys dropped). Step 4: `offence_store.py` (encrypted month files on Drive, local queue, expiry, delete by Parent ID, lookup log; Fernet from `cryptography`, now in requirements.txt; tested on a fake Drive only, never against Google). Step 5: `offence_policy.py` (policy list with a built-in always-on HR-SAFETY policy; a record only for a confirmed offence that breaks a policy; pressure after refusal is a breach by the owner's decision).
- Step 6: the full-chat Save to Drive is removed (routes, button, saved list); the Drive sign-in and the helpers `folder` and `_upload` stay. Files earlier saves put in Drive are not touched. Step 7: the Incognito tick is removed; names inside messages are always replaced before any text goes to an AI (`main.py`; the request field is ignored); the cloud tick wording changed.
- Tests: 53 offence tests (`tests/test_offence_*.py`, `test_anonymise.py`), full Python suite 22,028 passed with the known failures (font-size, store clock, stop timing) and 5 files that need Pillow; two layout checks of `pwa_ui.mjs` fail the same way before these changes.
- Also: `docs/FEM_v5.docx`, the owner's FEM document brought up to date (tracked changes by "Claude"; Figures 1, 5 and 6 still show the old marks and are flagged by comments; counts from the PTB engine and the High Risk module were not re-checked).
- Open: wiring steps 2 to 5 into the upload and the review flow, the admin screen for confirming offences, a live test of the Drive store with a test folder, the `cryptography` package in the live venv, and the policies step of the onboarding design.

## Sensitivity rules, backend slice (2026-11-18, owner said yes to the backend slice; no deploy until the whole design is done)
- `felixa_fem/sensitivity.py` (pure, not called by the app yet): `decide(match, setup)` gives the stage to show, whether it was lowered, the note that must stay on the chart, the blockers and the policy overrides that were used. Levels: Strict lowers nothing, Normal one stage with a note, Relaxed to S0 with a note. High Risk is returned unchanged whatever the setup says. Lowering needs all of: not Strict, adults only (unknown or skipped means not), no minors read, a known lowerable frame (play and rivalry, fiction and quoting, figurative and technical), everyone playing along, no doubt, sarcasm or AI and cue-check disagreement, a trained language, no open attention notice, the culture card rating the behaviour "allowed", and none of the default cues (real-world cue, objection, repeat after stop, pile-on) unless the confirmed policy checklist names that cue (decision A; an override that was used is listed). Note-only frames add a note and never lower. `Setup` is frozen so the AI cannot change it; `normalise_level` and `Setup.safe()` fall back to Strict; `recommend_level` follows the design note; `attention_notices` lists why the admin should be asked (a different frame, minors seen, an untrained language).
- No stage value is fixed (open decision H); roles and privileges (F8) are not in this slice. 35 tests in `tests/test_fem_sensitivity.py` carry the failure definitions F1 to F7 and F9; breaking each of four key rules on purpose made them fail.
- Not done: the AI reading of frame, cues and minors for a match (TEM and the AI reader own that), wiring `decide` into the FEM output and the chart header, the setup and onboarding screens, shadow mode against the old six settings, and the larger per-frame test sets.
