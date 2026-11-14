# FEM open steps

Every step I recommended and have not finished. When one is done or dropped, it moves to the bottom with a reason. (Updated 2026-11-14.)

## Open
| # | Step | Effort | Status |
|---|---|---|---|
| 1 | **AI-only evaluation:** two or more AI labellers, consensus labels, score FEM and the Core against them. Report "agreement with AI consensus", never "accuracy" | high | **Recommended next.** Waiting for "go" |
| 2 | Survey public datasets that have human labels (licence, label fit), small importer, separate human check | medium | After step 1 |
| 3 | Put the live reader on a page (real-time reading) | high | Code exists (`LiveReader`, `fem_adapter.Live`). No page uses it |
| 4 | Map the app's contexts to FEM profiles (Kids, General, Gaming and adults). Today the tab always uses General | medium | Not started |
| 5 | Ollama reader call (phase 3): masking, local only, any failure = "not read" | high | Later. Needs training data (step 1 makes some) |
| 6 | Fix the FEM figure in `FEM_EXPLAINED` section 13 to the literal rule results (S3 at message 6, S4 at 8) | low | Offered, not done |
| 7 | Restart the live app on port 8795 so it shows the FEM tab | low | Owner action. I must not restart it |
| 8 | Decide: is a lone insult with nobody to aim at S2 (Core) or S0 (FEM)? | low | Open decision. Needs test chats |
| 9 | Tune the quiet-track "hub" size (3 people) for forums | medium | Needs labelled forum chats |
| 10 | Replace the Core only if FEM wins on labelled chats | high | Not now. Needs labels first |

## No longer needed (for now)
- Human raters and the 20-chat practice round: owner says raters are optional. The tool and guide stay built.
- Reduced reading from order and words (no times): owner chose analytics only.
- Pre-existing test failures (px fonts, Mac clock test): not FEM. Left alone.
