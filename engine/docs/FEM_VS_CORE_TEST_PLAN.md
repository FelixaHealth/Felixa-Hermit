# FEM against the Core: the tests that decide (plan, 2026-11-15)

Owner decision: the Core is never removed and stays the default. FEM becomes the default only if tests show it does a better job. This plan fixes the criteria **before** the new tests are run. Every number is agreement with AI or crowd labels, never accuracy.

## What is already known
- Real Wikipedia chats (838, crowd labels), same AI reader for both: no clear winner. FEM is the stricter filter; at the same false-flag rate they catch about the same share (Core 83.6% / 16.5%, FEM 70.7% / 8.6% at stage 2 or higher).
- Early warning (837 cut chats): FEM's early-warning mark 11.4% of attack chats vs 3.8% of the others; stage 1 or higher FEM 54.3% / 24.7%, Core 56.4% / 27.6%. The Core has no early-warning mark.
- Made-up chats (AI labels): FEM with the reader had better exact stage match (68%) and fewer false escalation flags (27% against 58%) on the third fresh set; a tie on the second set. Those sets were tuned on earlier; one more clean set is needed.
- Disagreement alone does not separate attack chats from calm ones on the Wikipedia chats.

## Criteria (FEM is better only if all of 1 to 4 hold and 5 does not fail)
1. **A new clean made-up set (60 chats, AI-written, never seen, three AI labellers, frozen code):** FEM with the reader at least equal to the Core on loud stage within one and R within one message, **and** false "feeds itself" flags at least 10 points lower than the Core's, **and** exact stage match not lower.
2. **Real chats, same reader, matched false-flag rate:** FEM's share of attack chats caught within 3 points of the Core's or better, at the same share of other chats flagged (all 838 Wikipedia test chats; a second real set when one is available).
3. **Early warning:** FEM's early-warning mark keeps a lift of 2 or more with at least 5% of attack chats covered, on a second sample the rule was not tuned on (the Wikipedia validation split).
4. **Calm chats:** on a large set of calm real chats (needs a download, owner's yes), FEM's false stage 2 or higher rate not higher than the Core's.
5. **No loss:** FEM reads every chat, the app's tests pass with the switch on, and the pages show FEM's stages without errors in a browser check.
If 1 and 2 hold but 3 or 4 are not tested, FEM stays a setting. If any of 1 or 2 fails, FEM stays a setting and the reason is recorded.

## What can be run without the owner
- Criterion 3 on the Wikipedia validation split: DONE 2026-11-16 (838 chats). W in 10.5% of attack chats vs 2.9% of others; lift of about 3 times holds. See FEM_BUILD_LOG.md.
- Criterion 1 with a new made-up set (AI-written with the logged-in Claude command for made-up chats only; labellers local qwen2.5:32b and 14b plus Claude on made-up chats).
- Criterion 5 (browser check on a test copy).
## What needs the owner
- Criterion 4 DONE 2026-11-16 (Ubuntu IRC, 300 chats: stage 2+ Core 7.7%, FEM 2.0%). A second real set (Reddit CGA-CMV) would need another download.
- Human labels, if wanted, for the claim "better" beyond agreement with AI and crowd labels.
