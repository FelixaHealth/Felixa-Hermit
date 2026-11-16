# FEM open steps

Every step I recommended and have not finished. When one is done or dropped, it moves to the bottom with a reason. (Updated 2026-11-14, after the third fresh set. Steps were renumbered from the old list; old numbers are kept in brackets.)

## Waiting for the owner's OK (asked in chat, not yet answered)
| # | Step | Effort | Note |
|---|---|---|---|
| A | ~~Order-only fallback~~ | high | **Done 2026-11-14 and made the default by the owner: FEM always reads** (no checkbox). Reader failure reads with word rules and says so. "Not read" is left only for a chat with no text and for a FEM failure. Strip test: with the reader, loud within one 96.5% against 98%, escalation point 3 of 6 against 4 of 6. Still not tested on real chats (step D); the quiet track is off in this mode and the set cannot test what is lost |
| B | ~~Close-call label~~ | low | **Done 2026-11-14** (`close_call` on every exchange, shown in the FEM tab). The human-labels step (old 26) is dropped for AI-only |
| C | ~~Agreement numbers in the app~~ | low | **Done 2026-11-14** (FEM tab, from the third fresh set; they are typed into `web/js/fem_panel.js` as `AGREEMENT` and must be updated by hand after a new test) |

## Open (not started)
| # | Step | Effort | Note |
|---|---|---|---|
| D | **Test on real public chats.** Survey done 2026-11-14 (nothing downloaded yet). Shortlist: (1) Conversations Gone Awry, Wikipedia (CGA-WIKI): 4,188 conversations, 30,021 comments, crowd labels for personal attacks per comment (3 annotators, some verified), timestamps and reply links; licence not stated on the ConvoKit page, the Wikipedia text itself is CC BY-SA (to confirm). (2) CGA-CMV (Reddit): 6,842 conversations, 42,964 comments, label = last comment removed by moderators for Rule 2; licence not stated. (3) Ubuntu IRC disentanglement: 77,563 messages, reply links and dates, CC BY 4.0 per Hugging Face; no hostility labels (good for calm chats and the no-times test). Not usable: Instagram cyberbullying set (release form, no sharing). Next: owner OK to download CGA-WIKI with ConvoKit in a separate environment, then a small importer, then FEM plus local-Ollama AI labellers, compared with the crowd labels on one narrow question (does the chat reach a personal attack). First human-labelled check, no owner effort; still not an accuracy claim for stages | medium | **CGA-WIKI downloaded 2026-11-15 with the owner's OK** (45.2 MB zip, 384 MB unpacked) to `/Users/felixa/fem_public/cga_wiki/` (outside the repo, own ConvoKit environment in `/Users/felixa/fem_public/env_dir/venv`; ConvoKit also wrote `~/.convokit/config.yml`). 4,188 conversations, 30,021 comments, half with a personal attack (2,094 / 2,094; train/val/test 2,508 / 840 / 840). The download has no licence file; licence still to confirm before any sharing. Drive copy: the connector refuses files over 10 MB; **owner chose to skip Drive (2026-11-15)**. **First result 2026-11-15** (importer and scorer in `evals/fem_public/`; question: does the chat reach a personal attack; in all 420 attack chats the attack is the last comment). Test split, word rules only, 838 chats: stage 2 or higher in 41% of attack chats and 2.9% of the others. Balanced sample of 200 chats (100 and 100), AI reader qwen2.5:32b on local Ollama (no chat left this computer, 0 reader failures): stage 2 or higher in 65% of attack chats, 5% of the others, 93% of flagged chats were attack chats; stage 1 or higher: 92% and 29%. Agreement with crowd labels on one question only; not an accuracy claim, not stage accuracy. Misses: 35 of 100 attack chats stayed below stage 2; in 24 of them the reader gave the last comment strength 1 ("Go away, troll." read as a mild dig), in 8 it proposed nothing. This is a strength problem, not step N (see step T). Not done: the other two AI labellers on these chats, the 638 other test chats with the reader, the forecasting question (read without the last comment), the licence check |
| E | One more AI labeller from a different model family, if one is installed in Ollama (check first), to cut shared blind spots [old 13] | medium | Offered 2026-11-14 |
| F | Fine-tune a reader on the AI-labelled chats (outside LoRA tool, load in Ollama), test on a new fresh set [old 23] | high | Later |
| G | Quiet track: fix further (labellers disagree on it, kappa 0.33; 2 of 3 alerts on calm chats). Needs better labels first and real chats (step D). The AI reader should also judge "did this message need an answer?" [old 25, 15] | high | After D |
| H | Show FEM in the main results, charts, saved runs and print, not only in its own tab. Decide: read FEM automatically on every run [old roadmap 1] | high | Not started |
| I | Put the live reader on a page (real-time reading) [old 3] | high | Code exists (`LiveReader`, `fem_adapter.Live`). No page uses it |
| J | Map the app's contexts to FEM profiles (Kids, General, Gaming and adults). Today the tab always uses General [old 4] | medium | Not started |
| K | Flag mapping: 28 of 131 pre-toxic behaviours are mapped today. Use the owner's Excel/Drive file only when we reach this step; ask for the file name or link then. I have not opened Drive | medium | Owner said: only when ready for this step |
| L | Timeline module for the 28 behaviours the catalogue marks "needs timeline": 14 need timing or pace, 7 need a long record, 7 need other channels, roles or sources. Not built; the order-only fallback (A) will not cover the first group | high | Later. Written up in the chat 2026-11-14 |
| M | Fix the FEM figure in `FEM_EXPLAINED` section 13 to the literal rule results (S3 at message 6, S4 at 8) [old 6] | low | Offered, not done |
| O | Tune the quiet-track "hub" size (4 people today) for forums [old 9] | medium | Needs labelled forum chats |
| P | Outlook (forecast) | high | Not built |
| Q | Restart the live app on port 8795 so it shows the FEM tab [old 7] | low | Owner action. I must not restart it. Owner said: leave it |
| R | Replace the Core only if FEM wins on labelled chats [old 10] | high | Not now. Needs labels first. The owner decided to focus on FEM and leave the Core as it is |
| S | Intervention work: a `moderation_hint` for Q2 (check-in suggestion for the person left out, live card, "answered" state), Q2 into the outlook, who gets the suggestion | medium | **Deferred by the owner**: the app is analytical for now. Build it when intervention is built |

## Done or dropped
- T, name-calling strength: **closed 2026-11-15, the app stays on `fem2`.** All 838 CGA-WIKI test chats read with qwen2.5:32b, stage 2 or higher (agreement with crowd labels; not accuracy): `fem2` 70.7% of attack chats, 8.6% of the others (89% of flagged chats were attack chats); `fem4` 75.5% and 11.2% (87%). Paired difference: `fem4` catches 4.8 points more attack chats (+/-2.9) and flags 2.6 points more of the others (+/-2.3). This sample is half attacks. In real chats attacks are rare, so the extra false flags would outweigh the extra catches, which is why `fem2` stays. `fem3` and `fem4` remain selectable with `--prompt`.
- N, lone insult with nobody to aim at: **decided 2026-11-15, keep the spec rule (no target, not counted; it is still shown as "insufficient").** On CGA-WIKI only 5 of 100 attack chats had a last comment with no target, all about someone outside the chat. Counting them would add 5% at most and bring false alarms. Revisit only if real chats show more.
- AI-only evaluation (40 chats, 3 AI labellers): done 2026-11-14.
- Quiet track compares a person with the group, handles the end of a chat: done.
- Q1 is one message but only "Possibly ignored" (a hint): done.
- Better reader for mild digs, sarcasm and pile-on lines; escalation point too low; cut the reader's false alarms: done as far as AI labels allow (reader prompt `fem2`, S3 needs two clear attacks).
- Many more chats (160 AI-labelled, four sets): done. A third clean fresh set: done 2026-11-14 (loud within one 100%, escalation point 67% on 6 chats, false alarms 27% against an aim of 20%, no calm chat read as S3+; code frozen at `59ac8d5`).
- Ollama reader built and wired into the FEM tab (local model choice, button): done.
- Error analysis of the fresh set: done.
- Decide the direction: owner decided to focus on FEM only.
- Human-labelled border chats (old 26): **not needed for AI-only** if B is approved. The rater tool and guide stay built.
- Human raters and the 20-chat practice round: owner says raters are optional.
- Pre-existing test failures (px fonts, Mac clock test): not FEM. Left alone.
