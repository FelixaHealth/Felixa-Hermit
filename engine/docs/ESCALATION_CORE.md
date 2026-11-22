# FELIXA Core: escalation. Audit, decisions and plan (PTB, 2026-11-10)

Source of the requirements: `FELIXA_Escalation_Updated_PTB_Community_Health.docx` (Downloads, 2026-11-10). It is a specification. This file is the audit and the plan the specification asks for before any change.

## 1. Decisions of the owner (2026-11-10)

1. **Quotes.** PTB may show exact quotes of the messages that carry an escalation finding, behind a reviewer-only click (a button that opens the evidence). Nowhere else on a page.
2. **Roles.** Episodes name "first observed in this transcript", "intensified", "responded", "joined" and "de-escalated", with the pseudonym of the page (P1, P2 ...). Never "initiator" or any lasting label.
3. **Storage.** Audit logs and reviewer decisions are kept only where the person chooses to keep reviews (the existing review file). Nothing else is kept. Training data stays out of PTB for now.
4. **Order.** The Core is built inside PTB first, as its own package with no import from the rest of the app, so it can move out later. Findings come from the word rules and from AI (Claude or Ollama), never from the AI alone: the server verifies and decides.

## 2. Audit: what PTB has, and what it lacks

| Need of the specification | In PTB now | Gap |
|---|---|---|
| Versioned parsers, stable IDs, thread, reply_to, channel, timestamps (§1, §12) | `parsing.py` reads CSV, JSON, WhatsApp and more. A table row keeps only `who`, `text`, `t`. | **The ids, thread, reply_to and channel columns are dropped.** The Core needs them kept, with "unknown" when absent. |
| Messages with numbers and pseudonyms | `pipeline.prepare` gives each message `i` (number), `speaker`, `label` (P1, P2 ...), `t`, `ep` (a new episode after 4 hours of silence). | `ep` is time only. Needs reply and thread links. |
| Set-aside messages and safety routing | `ptb_boundary.screen` and `handoff_extra`: a message with words about danger is set aside (`hand`), never read, never sent, never shown. | Reuse as the "restricted safety route" (§1, §7). Nothing new to build, only to call. |
| Candidate indicators | (a) the vendored engine's flags (131 behaviours, e.g. A01 dismissal, C01 person-focused criticism, F02 pressure after refusal); (b) `tracks.intensity()` (strength 0 to 4 of one message, word rules); (c) `tracks_ai` (AI marks tracks per message). | None maps to the ESC-01 to ESC-14 codes yet. A mapping table is needed. The engine files stay byte-identical. |
| AI pass with the server deciding | `tracks_ai.py` (windows of 30 with 3 lead lines, JSON answer, `validate`, `put_together`, reason codes), `callers.make_caller`, masking, Incognito, `tests/aifakes.py` (`PretendModel`, dispatch by system prompt). | A new pass: AI proposes ESC candidates with message numbers and codes; the server checks them. Same shape as `tracks_ai`. |
| Evidence verification (§7 step 3 and 4, §16) | `verify.py` (checks a claim against messages), `hints.shown_line`. | Needs: stance (endorsed, quoted, reported, negated, unknown), target, link and counter-evidence checks. |
| Confidence fields (§15) | Flags have `confidence` (a number from the engine). | The Core must say `unassessed` until calibrated, with a basis and a sufficiency. No percentages. |
| Human review, adjudication (§17) | `review_*.py`, the Review area, the kept review file, teaching files. | Reuse for escalation findings (approve, reject, request context). Audit log only in the kept review file. |
| Stages S0 to S4, predicates (§2, §5) | Nothing. The Escalation track compares thirds of the chat. | **The Core.** |
| Ground truth and acceptance tests (§18) | `tests/eval_*`, `empathy_ai_sets`, made-up chats. | A labelled corpus and the spec's cases as tests. |
| Community Health | Not looked at (another repository, `Felixa-Community-Health`). | Out of scope for now. The Core must not import anything from PTB so Community Health can pin it later. |

## 3. Architecture

```
server/ptb_app/felixa_core/          # no import from ptb_app (only the standard library)
  __init__.py       CORE_VERSION, POLICY_VERSION
  schema.py         Message, Event, Episode, Finding, Confidence (plain dicts with documented keys)
  definitions.py    ESC-01..ESC-14 (id, name, minimum evidence), stages S0..S4, intensity 0..3
  episodes.py       reply graph, thread and time links -> episodes (never invents a link)
  predicates.py     intensity rise, pressure after refusal, reciprocal hostility, collective targeting, frequency rise, polarization
  stages.py         episode stage, turning points, de-escalation, roles (event-specific)
  verify.py         evidence, stance, target, counter-evidence, de-duplication
  confidence.py     confidence_status, basis, evidence_sufficiency, claim_scope
  analyze.py        analyze(messages, candidates, config) -> { events, episodes, findings, notes }
server/ptb_app/escalation_adapter.py  # PTB side: messages in, candidates from word rules / flags / AI, result["escalation"] out
```

The Core never calls a model. The adapter asks the models for candidates and passes them in; `verify` checks each against the message text. Identical input, Core version and configuration give identical findings.

## 4. The contract (version 0.1)

**Message in:** `message_id` (the source id, or `M<number>` made on import), `n` (number in this analysis), `speaker` (pseudonym), `text`, `t` (seconds or None), `thread_id`, `reply_to` (a message_id), `channel`, `provenance`. Unknown stays None.

**Candidate in** (from any source): `n`, `codes` (ESC-xx), `intensity` (0 to 3), `target` (a speaker or None), `stance` (endorsed, quoted, reported, negated, fiction, unknown), `span` (start, end inside the text), `source` (rules, flag, ai), `source_ref`.

**Out, for each event:** `message_id`, `n`, `speaker`, `target`, `codes`, `intensity` (0 to 3), `stance`, `span`, `evidence_status` (supported, uncertain, insufficient), `urgency` (routine, review, priority_safety_review), `finding_status`, `review_status`, `confidence_status` (unassessed until calibrated), `confidence_basis`, `evidence_sufficiency`, `claim_scope` (message, linked_exchange, episode, cross_episode, community), `sources`.

**Out, for each episode:** `episode_id`, `message_ids`, `stage` (S0 to S4), `stage_basis`, `roles` (first observed, intensified, responded, joined, de-escalated, with pseudonyms), `predicates` (each with the events it rests on), `turning_points`, `de_escalation`, `resolution` (`unresolved` unless accepted or verified), `claim_scope`, `limitations`.

## 5. The mapping of what PTB already finds (draft, to be tested)

| Source | ESC code | Note |
|---|---|---|
| flag A01, A03 (dismissing a concern, dismissing credibility) | ESC-01 | needs a linked contribution to dismiss |
| flag B01, B04, B10 (sarcasm aimed at competence, loaded question, condescension) | ESC-01 or ESC-03 | by target and stance |
| flag C01 (person-focused criticism), word rules: an insult aimed at "you" | ESC-02 | intensity 2 when explicit |
| word rules: swearing at "you", shouting plus insult | ESC-02, ESC-05 | intensity 2 or 3 |
| flag F02, pattern "Pressure loop after a no" | ESC-04 | needs an earlier refusal from the same target |
| flag F03, F04 (urgency pressure, emotional blackmail) | ESC-04 or ESC-06 | by wording |
| word rules: "or else", "last chance", an explicit threat | ESC-06 | also the restricted safety route when the words are about danger |
| flag E06 (leaving as leverage) | ESC-07 | only with a punitive link to dissent |
| two speakers hostile to each other | ESC-08 | a predicate, not a word rule |
| a request to exclude a person | ESC-10 | AI proposes, server verifies |
| the target says stop, the speaker goes on | ESC-13 | a predicate on a boundary event |
| apology, "I will stop", accepted boundary | ESC-14 | a de-escalation event |

## 6. Phases and acceptance

1. **Parser.** Keep `message_id`, `thread_id`, `reply_to`, `channel` from tables (CSV, JSON, Excel) and carry them through `prepare`. Accept: the demo table keeps its columns; a WhatsApp export has them as unknown; nothing else changes (all existing tests pass).
2. **Core v0.1.** Episodes, predicates, stages, confidence fields, no model. Accept: the specification's six-message example (section 9) gives S0, S2, boundary, escalation supported, collective targeting candidate, repair without resolution; a single message gives a literal observation and no trajectory; two messages with refusal then pressure give the narrow predicate; a defensive refusal is not flagged; frequency windows do not double count; intensity is never urgency; no premature resolution; one incident per message after de-duplication.
3. **Candidates.** Rules and flags mapped by the table above; the AI pass `escalation_ai.py` (windows, JSON of `{n, codes, intensity, target, stance}`, validation like `tracks_ai.validate`, reason codes, nothing stored, masked, Incognito respected). Accept: with `PretendModel` every failure mode ends in "not read", never in "calm"; the AI cannot add a message that was not in the window or a code that does not exist.
4. **Result and page v2.** `result["escalation"]` next to `tracks`; the Escalation page shows Layer 2 (episodes, stage ribbon on the same time axis, turning points, repair in green, the reviewer-only evidence button) above Layer 1 (the wording strength chart that exists). Accept: browser checks like `escalation_ui.mjs`; every finding shows confidence status, basis, limits and review state; "No supported conclusion; additional context needed" when links are missing. (2026-11-10: the first card of Layer 2 reads "Messages 50 in 3 exchanges", from `summary.messages` and `summary.episodes`; an exchange is a run of messages linked by reply, thread or, with neither, by pauses of four hours or less. It used to read "Exchanges read 3 of 50 messages", which sounded as if only 3 messages had been read.)
5. **Review and safety.** Findings enter the Review area (approve, revise, reject, request context, merge duplicates, non-training); the audit log goes in the kept review file only. ESC-06 and any message with words about danger use the hand-off screen. Accept: nothing is written unless the person keeps reviews.
6. **Ground truth.** The demo chat gets hand-made labels (with two sets of eyes where possible); precision, recall and false positives are reported per indicator, never as a claim of accuracy.

## 7. Not done on purpose

No probability of future violence or escalation, no calibrated percentage, no clinical or personality label, no claim of validated accuracy, no training of any model, no network call outside what the chosen engine already makes. Window length and thresholds are provisional.


## Change log
- **Flags that nothing friendly excuses (2026-11-12, owner: "Yes, fix it"; the adapter).** `escalation_adapter.NO_EXCUSE` now holds I07 (smear or reputation attack), J01 (exclusion after a complaint) and J03 (public invitation to exclude someone) besides B01, B02, B03 and B07. Before, a laugh, congratulations or a "get out of here" in the message excused them like a friendly "shut up": "Get out of here. Go. Leave the group, all of you are done with her." flagged J03 was a joke at Standard and Relaxed (found by reviewer E of the banter round; it was in the round-4 reading). Effect: only a chat where the engine flagged one of the three on a message with such words reads differently (4,000 random chats with random flags: no difference without such a flag; the 12 made-up chats and the 5 demos read the same at every level; the rule corpora have no flags). The id of the rules changed (Standard `fa8e0339` to `b4030730`, Strict `436b2586`, Relaxed `7db824b7`): labels made before count as "made with other word lists" on the count card and are still scored.
- **Banter level (2026-11-12, owner: "Yes, build it"; the adapter and the tab, plus one optional input of the Core).** `escalation_adapter.run(prepared, flags, banter=)` and `talk_flow.run(prepared, esc, banter)` take `strict`, `standard` (the default: the reading of before, byte for byte) or `relaxed`; the Context step sets it (`contexts.banter_default`, or the person's pick). **Strict**: what a laugh, fondness or thanks excuses at Standard is a mild provocation (strength 1, ESC-03) instead of nothing; a flagged message is excused completely only by real joy (`JOY_FLAG_STRICT`). A message that Standard marks is read by Strict exactly as Standard reads it (the adapter asks the Core's first steps, `_marked`, which messages Standard marks), and a message that only Strict marks counts for the first stage and for no trajectory: the adapter passes those messages as the new optional `config.mild_ns` of `felixa_core.analyze`, and `predicates.evaluate(events, ns, pos, mild)` leaves them out of every predicate (without `mild_ns` nothing changes, so `CORE_VERSION` and `POLICY_VERSION` stay and the Standard id stays `fa8e0339`). **Relaxed** leaves out a mild dig (strength-1 ESC-01 or ESC-03, or a "shut up" that an M05 or a dismissal flag lists, when no consequence is threatened: `CONSEQUENCE`) unless the other person objects (`OBJECTS`) or hits back with a real attack in the next two messages by someone else (`answers_fn`), the writer keeps it up (three within ten messages) or has made a real attack within ten messages (strength is the Core's, `_strength`), or the Core itself reads the digs as collective targeting or boundary disregard (`PATTERN_KEEP`; `_relax` runs the Core's episodes, events and predicates once more when something was left out and a stop request or three writers are in the chat). A mild flag that Relaxed leaves out does not move the target of the message that stays. Nothing else moves at any level. The strict and relaxed levels add their own lists, `PATTERN_KEEP`, `SHUT_UP_FLAGS` and `BANTER_VERSION` to the id of the rules. Measured on the 12 made-up chats and the 5 demos and on the two rule corpora, and what two independent reviewers found: HANDOFF.md, "Round 5".
- **esc-policy-0.2 (2026-11-12, after labelling made-up chats).** `reciprocal_hostility` needs at least one of the two incidents to be of strength 2 or more (`definitions.RECIPROCAL_MIN_INTENSITY`, provisional). Before, a taunt answered by a dismissal (both strength 1) made "escalating conflict" (S3); the adapter now sends sarcasm and guilt-trips as strength-1 provocations (ESC-03), which would have made that happen for every squabble with a dig on each side. Two mild messages going both ways stay at S1.
  Also in 0.2: `verify.events_of` reads the stance of a harmful message from the candidates that name harm. A limit or an apology the word rules find in the same message (a "stop it" that is a boundary) no longer decides it: before, "Stop it" with a hearts-face emoji, flagged by the engine as banter, was a supported strength-2 incident because the boundary candidate came first.
