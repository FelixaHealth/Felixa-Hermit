# Hand-off: escalation model work (30 November 2026)

Written in the chat "Felixa Hermit: Environment Profile" (session `session_015w7CVW6xCKPrXaWzLPd6ee`) so other chats can pick up the same context. Anything below marked **decision** came from the owner. The rest is findings.

## Purpose (decision)
The escalation model is for **safety monitoring**. That sets the outcome, the metrics and how cautious the thresholds must be: missing real danger costs more than a false alarm, and lead time matters most.

## Scope rules the owner set in this chat (decisions)
- Work only on the Felixa Hermit app (artifact `https://claude.ai/artifact/4fvqE9ZeEFRRaXTCyWjQ7N`). Other apps are out of scope.
- The escalation **article is a draft and is not to be published**. It is not in the repo.
- Language: short, plain, active voice. Behaviours, never verdicts on people. Never call a cost "free".

## Working definition of escalation (draft, for the owner to confirm)
Escalation is a change over time in an exchange between people, in which harmful behaviour toward a person increases in intensity or spreads in breadth, and in which each step makes the next more likely. It shows in the words people write and in how they answer each other, and a person can recheck it from the messages.
- It is a change, not a level. One hostile message is an incident.
- It is about harm to a person. A disagreement or a firm "no" is not escalation.
- It includes silence (being ignored or frozen out).
- It is about behaviour, never intent.
- It is separate from danger to a person (High Risk lane: threats, self-harm, grooming). That lane does not move a stage.
Open choices: level or rate; one pair or a group; whether a sudden threat with no build-up counts as escalation or only as acute risk; when an exchange ends; whether high-intensity harm from the first message counts.

## Theory (sources checked 30 November 2026 against publisher, journal or library records)
Pruitt and Rubin (1986) five shifts of escalation; Glasl (1982) nine stages; Gottman and Levenson (1992) four horsemen; Pondy (1967) conflict episode; Leas (1984) five levels; Zhang et al. (2018) Conversations Gone Awry (cue-based prediction 61.6%, with toxicity 64.9%, humans 72.0%, chance 50%). Patterson (1982), Thomas and Kilmann (1974), Anderson and Bushman (2002) feed the Behaviour Patterns library. Corrections made: Glasl's stages are not "inner steps left to a mediator"; contempt as "strongest" is the Gottman Institute's claim and not the 1992 data; Pondy's first three stages are hidden. Details and twelve testable hypotheses: `hermit-app/research/escalation-source-check-and-hypotheses.md`.

## The model as built (engine on `main`, 29 November 2026)
Danger screen, then the Hermit AI reader (five layers, closed code lists), then a checker (meant, known target, real code) and a behaviour channel with a gate. Four readings: FEM loud track S0 to S4, FEM quiet track Q0 to Q3, TEM wording line (S2 to S4, High Risk), DEM calming D0 to D4. High Risk is a held lane, never lowered. The outlook is report-only and untested.

## Audit findings (30 November 2026)
- **Spec drift.** S3 needs two clear attacks from two different writers (since 22 Nov). Marks are T, I, E, B, G, Q, HR. The early-warning mark W was removed on 17 Nov. The spec still says "nothing is built".
- **Outlook bugs.** Repair never lowers points; the window follows the profile; a benign chat with one late reply scored "high"; an earlier test showed no separation between low, medium and high (22%, 14%, 18%).
- **Unknown counted as calm** after a repair for quoted, humour or unknown-stance messages.
- **Reply links.** A freeze-out reads Q0 with times only and Q2 with reply links. Unnamed targets read a pile-on as S2 where named targets read S4.
- **Two stale tests** expect the old S3 rule. Two test files could not run (missing `fastapi`).
- **No number is accuracy.** All labels are AI-written or crowd-written, several sets were used to tune the rules, and the samples are small. The best-powered result (838 Wikipedia chats) shows no clear winner against the older engine, and only at a matched false-flag rate read by interpolation. Claims "I mark right 12 of 12" and "T exact 15 of 20" appear in no results file.
- **Biggest safety gap:** grooming and secrecy-plus-image requests with a child are not read by either reader. Lead time (early warning) is currently the weakest part.

## Open questions for the owner
1. Unit: an exchange, a rolling window in a live chat, or a community over time.
2. Outcome: a moderator action, a documented report, a later personal attack, or a human-rated stage.
3. Environments first (five or more for a cross-setting claim) and the language scope.
4. Who labels: at least two trained people per exchange and a third for disagreements.

## Where things are
- Live app: version `1796007459-fed3` of the artifact above (Appendix has an "Escalation model" page with a status note).
- Repo: `FelixaHealth/Felixa-Hermit`, branch `hermit-app-single-file`; engine and accuracy work on `main`.
- Questions about this hand-off: ask in session `session_015w7CVW6xCKPrXaWzLPd6ee`.
