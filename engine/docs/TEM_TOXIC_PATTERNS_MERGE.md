# Toxic patterns merged into TEM (2026-11-17)

Source: the "Toxic patterns" session's list (`docs/TEM_TOXIC_PATTERNS.md`, TP-001 to TP-037, copied unchanged) and its first detectors (now `server/ptb_app/felixa_safety/tem_detectors/`). Built in the repo only: not deployed, not pushed.

## What changed
- **Library.** 4 new gaming entries: GM-46 proof demands (TP-016), GM-47 ultimatum to sabotage (TP-013), GM-48 insults about family or health (TP-012), GM-49 brushing off an objection (TP-008). The patterns proposed GM-20 to GM-26 for these; those ids were already in use, so the readers emit the library's ids: gloating GM-21, mass or false reports GM-31, language policing GM-33. One match per message, never two.
- **Readers.** 15 library entries are now read by phrase-shape rules (`tem_detectors.READS`): flooding, doxing, swatting, scam and credential offers, demand-and-consequence, announced sabotage, pile-on, gloating, report calls, proof demands, language policing, family or health insults, brush-offs after an objection. Wired in `analyze_all` behind `TEM_DETECTORS_ON` (needs `TEM_ON`): two passes, TEM's own matches switch on the group readers, then TEM reads again with the new gaming matches and stop requests. A failure never stops a run (tested).
- **Output.** `result["safety"]["tem"]` keeps its shape (timeline, matches, by_setting). New optional key `detectors`: version, signals (hostility loops, blame on one person, withdrawal, warmth drain: message numbers and counts only, for FEM), suppressed banter (advisory, not applied), limits.

## Mapping
| Pattern | Entry | Read by |
|---|---|---|
| TP-001 | GM-01 | flood |
| TP-007 | GM-21 | phrases (gloating) |
| TP-008 | GM-49 | phrases (only after an objection or stop) |
| TP-012 | GM-48 | phrases |
| TP-013, TP-035 | GM-47, GM-17 | coercion (the consequence sets the entry) |
| TP-014 | GM-06 | coercion |
| TP-015 | GM-31 | phrases |
| TP-016 | GM-46 | phrases |
| TP-017 | GM-33 | phrases |
| TP-022 | GM-09 | social |
| TP-024, TP-032, TP-033, TP-034 | GM-11, GM-14, GM-15, GM-16 | private_data |
| the other patterns | their existing TX, GM, V or FBI entry | nothing new (definitions and example sentences only) |

## Honest limits
- Behaviour on made-up sentences, never accuracy. The rules fire on 60 of 60 of the sentences they were written from; the Toxic patterns session reports 38 of 60 matches and 53 of 60 look-alikes on 120 fresh sentences (63% and 88%) and that is the number to plan around. Not validated on real chat.
- **High Risk from phrase rules is new:** GM-14, GM-15, GM-16 and GM-17 are stage 5, so a doxing, swatting, credential or leak-threat phrase now shows as `hr` in `R.safety.tem` even when no safety detector fired. Still held for a person, never an alert, never a black flag (black flags come only from Safety). FEM asked for a marker: every match in `R.safety.tem.matches` now has `phrase_only` (true only for those High Risk matches that came from a phrase reader alone), so the chart can say "Phrase only, a person decides".
- Not built: game-event and account-data detectors, the escalation forecast, directed-contempt word lists (the word layer), sarcasm, banter against bullying and grooming trajectories.
- Warmth drain and withdrawal are FEM signals; nothing in TEM uses them to set a stage.
