# FEM open steps

Every step I recommended and have not finished. When one is done or dropped, it moves to the bottom with a reason. (Updated 2026-11-14.)

## Open
| # | Step | Effort | Status |
|---|---|---|---|
| 1 | ~~AI-only evaluation~~ | high | **Done 2026-11-14** (40 chats, 3 AI labellers). See the log |
| 11 | ~~Quiet track: compare a person with the group, handle the end of a chat~~ | high | **Done 2026-11-14.** Quiet stage exact 37% to 71% on the AI benchmark; 3 of 5 freeze-outs reach Q2 |
| 14 | ~~Decide Q1: one or two messages~~ | low | **Done 2026-11-14.** Q1 stays at one but is only "Possibly ignored" (a hint); Q2 is the signal |
| 15 | The AI reader should also judge "did this message need an answer?" (a question or request vs "ok thanks"), to cut false Q1 hints | high | Part of the reader (step 12) |
| 12 | **Better reader for mild digs, sarcasm and pile-on lines** | high | **Partly done.** Reader built; loud stage 44% to 59% exact, but false "feeds itself" flags 27% to 36% (bar: 20%). See step 16 |
| 16 | **Cut the reader's false alarms** | high | **Partly done.** Two readers must agree: false R 27% to 20% on all 40 chats, but not on the held-out part (too few flags to tell). Left: the "did this need an answer?" question, prompt tuning. Needs more chats first (step 18) |
| 19 | ~~Escalation point (R) too low~~ | high | **Done 2026-11-14**: R within one message 69% (13 chats), false R 19%, when two readers agree. Tuned on the same 100 chats, so not a clean test |
| 20 | ~~A fresh, untouched set of chats~~ | medium | **Done 2026-11-14.** Loud stage within one 95.5% (aim met); escalation point 50% (aim 60%, missed); false alarms 33% (aim 20%, missed); FEM does not beat the Core on stage match. See the log |
| 21 | ~~Decide the direction~~ | low | **Decided 2026-11-14 by the owner: focus on FEM only.** The Core is left as it is (no AI reader, no changes). Old text: **Decide the direction.** The AI reader is the big gain and helps the Core as much as FEM. Options: (a) put the reader into the app for the Core and keep FEM's quiet track, early warning, gate and analytics as additions; (b) keep tuning FEM's stage rules (needs a much bigger and human-labelled set first) | low (decision) | **Recommended next**: owner decision, my pick is (a) |
| 18 | ~~Many more chats~~ (done: 100 chats). More are still worth having (hundreds) | medium | Partly done 2026-11-14. The false-alarm bar (20%) is now met on all 100 chats, on AI-written, AI-labelled chats only: Ollama and Claude writers, several settings, all three labellers, a tune part and a test part. Without it no rule or prompt change can be judged | medium | **Recommended next** |
| 17 | ~~Wire the reader into the FEM tab~~ | high | **Done 2026-11-14** (local Ollama only, model choice, button). Fine-tuning a reader on the AI-labelled chats is still open (step 23) |
| 23 | Fine-tune a reader on the 160 AI-labelled chats (outside LoRA tool, load in Ollama), test on a new fresh set | high | Later |
| 22 | ~~Error analysis of the fresh set~~ (done: reader prompt `fem2`, S3 needs two clear attacks; second look: loud within one 100%, escalation point 62.5%, false alarms 23%). Old text: Error analysis of the fresh set (now a tuning set): the false "feeds itself" flags (33%) and the missed escalation points (50%), fix what is found, then a NEW fresh set to test | high | After step 17 |
| 13 | Add a bigger Ollama labeller (`qwen2.5:32b`) and a non-Claude set of chat writers to cut the same-family bias in the consensus | medium | Later |
| 2 | Survey public datasets that have human labels (licence, label fit), small importer, separate human check | medium | After step 1 |
| 3 | Put the live reader on a page (real-time reading) | high | Code exists (`LiveReader`, `fem_adapter.Live`). No page uses it |
| 4 | Map the app's contexts to FEM profiles (Kids, General, Gaming and adults). Today the tab always uses General | medium | Not started |
| 5 | ~~Ollama reader call (phase 3)~~ | high | **Built 2026-11-14** (`fem_reader.py`). Not wired into the app's FEM tab yet (no model choice, no button). Fine-tuning still open (step 17) |
| 6 | Fix the FEM figure in `FEM_EXPLAINED` section 13 to the literal rule results (S3 at message 6, S4 at 8) | low | Offered, not done |
| 7 | Restart the live app on port 8795 so it shows the FEM tab | low | Owner action. I must not restart it |
| 8 | Decide: is a lone insult with nobody to aim at S2 (Core) or S0 (FEM)? | low | Open decision. Needs test chats |
| 9 | Tune the quiet-track "hub" size (3 people) for forums | medium | Needs labelled forum chats |
| 10 | Replace the Core only if FEM wins on labelled chats | high | Not now. Needs labels first |

| 16 | Intervention work: a `moderation_hint` for Q2 (check-in suggestion for the person left out, live card, "answered" state), Q2 into the outlook, who gets the suggestion | medium | **Deferred by the owner** (2026-11-14): the app is analytical for now. Build it when intervention is built |

| 24 | ~~A third fresh set~~ | medium | **Done 2026-11-14**, clean: loud within one 100%, escalation point 67% (6 chats), false alarms 27% (aim 20%, missed by 3 flags); no calm chat read as S3. Code frozen at `59ac8d5` |
| 26 | **The S2-to-S3 border and the last false alarms.** All remaining false alarms are chats the labellers call S2 and FEM calls S3. Needs human labels on the border (a few dozen chats) or accept it as a judgement call; more rule tweaks would fit AI labels only | medium | **Recommended next**: owner decision |
| 25 | Fix the quiet track further (61% exact, labellers disagree on it): needs better labels first, possibly human | high | Later |

## No longer needed (for now)
- Human raters and the 20-chat practice round: owner says raters are optional. The tool and guide stay built.
- Reduced reading from order and words (no times): owner chose analytics only.
- Pre-existing test failures (px fonts, Mac clock test): not FEM. Left alone.
