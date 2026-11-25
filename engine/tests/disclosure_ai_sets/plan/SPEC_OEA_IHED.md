# The proposal the owner pasted (OEA + IHED), kept faithfully. The owner's message was: "Lets improve the Empathy. First tell me if this is the best way to do that? If not propose the alternative. Also remember to use libraries that i uploaded in Felixa Analytics."

Two connected modules:
1. Online Empathy Analysis (OEA): measures observable expressions of empathy, responsiveness to others, and dismissive or callous communication.
2. Interpersonal Harm and Exploitation Detection (IHED): identifies evidence of coercion, manipulation, humiliation, exploitation, and other concerning interaction patterns.
Both operate at the message, conversation, and repeated-behaviour levels. Outputs describe documented actions, not clinical personality labels. Builds on EPITOME (emotional reactions, interpretations, explorations). Operational definitions proposed, "not validated diagnostic criteria".

## A. Empathic communication (genuine textual evidence, not generic politeness; a friendly greeting or compliment is not necessarily empathy)
EMP-01 Emotional recognition: recognizes and acknowledges another person's expressed emotional experience.
EMP-02 Perspective-taking: demonstrates an understanding of another person's circumstances, feelings, or point of view.
EMP-03 Emotional validation: communicates that another person's emotional response is understandable, even when disagreeing with their conclusions.
EMP-04 Compassionate response: expresses concern, care, reassurance, or appropriate practical support.
EMP-05 Empathic curiosity: asks relevant, respectful questions to understand another person's experience without pressuring them.
EMP-06 Empathic repair: acknowledges the impact of one's actions and attempts to address the harm or misunderstanding.

## B. Dismissive and callous communication (need evidence of an actual communicative act; absence of supportive language, a short response, disagreement, or a reserved tone does not by itself justify a flag)
CAL-01 Emotional minimization: explicitly trivializes, dismisses, or downplays another person's expressed distress.
CAL-02 Ridicule of vulnerability: mocks or humiliates someone because they have disclosed pain, fear, insecurity, or difficulty.
CAL-03 Victim blaming: unjustifiably assigns responsibility for a harmful experience to the person who experienced it, using the available context.
CAL-04 Pleasure in suffering: expresses satisfaction, amusement, or approval concerning another person's suffering.
CAL-05 Dehumanizing communication: describes an individual or group as less than human or undeserving of basic dignity.
CAL-06 Disregard after feedback: continues an identified harmful interaction after receiving clear feedback about its effects, when the sequence is available.

## C. Manipulative and exploitative communication
MAN-01 Vulnerability exploitation: uses information about another person's disclosed vulnerabilities to obtain compliance, access, or another advantage.
MAN-02 Emotional leverage: uses guilt, fear, shame, or an expressed emotional dependency to pressure another person into a specific action.
MAN-03 Conditional care: makes affection, acceptance, protection, or support contingent on satisfying an unreasonable demand.
MAN-04 Coercive pressure: uses threats, intimidation, or other coercive consequences to influence someone's choices.
MAN-05 Manipulative triangulation: uses communications involving third parties to create distrust, isolation, or interpersonal pressure, where the sequence supports this interpretation.
MAN-06 Contradictory representation: makes materially inconsistent claims across available communications. Deliberate deception must not be assumed from inconsistency alone.
MAN-07 Concern used as leverage: expresses apparent concern while explicitly using that concern to justify pressure, control, or exploitation.
(Example: a person acknowledges someone's anxiety while demanding sensitive information in exchange for continued support: detect both the empathetic wording and the coercive behaviour.)

## D. Accountability and interpersonal harm
ACC-01 Responsibility deflection: redirects responsibility for a documented action toward another person without addressing their own role.
ACC-02 Blame shifting: attributes a problem to someone else in a way contradicted by the available conversation evidence.
ACC-03 Repeated disregard of boundaries: continues pressure after a boundary has been clearly communicated.
ACC-04 Retaliation after disclosure: responds to criticism, disclosure of harm, or refusal with identifiable punitive or threatening communication.
(Do not equate a missing apology with lack of remorse, or a statement of confidence with pathological grandiosity; impulsivity, shallow affect, chronic irresponsibility and antisocial lifestyle patterns cannot be established from isolated online comments.)

## Scoring: "use FELIXA's existing 0-3 scoring framework", separate definitions
Empathy expression score: 0 not observed, 1 weak or generic, 2 clear expression, 3 strong and context-specific.
Harmful behaviour score: 0 not observed, 1 possible/ambiguous, 2 clear evidence, 3 explicit/severe evidence.
Scores are annotation ratings, not psychometric scores. Each applicable behaviour gets an independent score. A message can hold strong emotional recognition and strong coercion at once. Use not_applicable when a behaviour cannot reasonably be evaluated. A 0 means no observable evidence in an applicable assessment, not that the person lacks the capacity.

## Algorithm (stages)
1 Upload comments or conversations (CSV, JSON, chat exports, forum threads). 2 Reconstruct context (speakers, targets, replies, chronology, emotional disclosures; quoted/forwarded content, language, slang, sarcasm, humour, role-play; differentiate what an author says from material quoted or criticised). 3 Identify empathy opportunities (a person responds directly to disclosed distress, vulnerability, hardship, or a request for understanding, or the surrounding discussion makes an empathic response relevant; discussing a game update is not an opportunity; assess relevance BEFORE evaluating expression). 4A Empathy analysis EMP-01..06. 4B Harm analysis CAL, MAN, ACC. 5 Evidence verification (exact quotes, context checks, ambiguity, confidence). 6 Longitudinal pattern detection (frequency, repetition, escalation, recovery, variation). 7 Results (observed behaviours, evidence, alerts, uncertainty, review).
Per message: evaluate each applicable code independently; identify the exact evidence span; consider surrounding messages and competing interpretations; apply the 0-3 rating; record evidence confidence separately from score; return insufficient_context when unsupported. A score of 1 normally stays an uncertain observation, not a confirmed flag. Status values: insufficient_evidence / uncertain / observed. Pseudocode: parse, reconstruct threads, per message detect_empathy_opportunity, classify_evidence for EMP (applicable=opportunity) and for CAL/MAN/ACC, verify_evidence_span, check_alternative_explanations, severity 0-3, confidence, route_safety_incidents independently of empathy scores, aggregate_by_speaker_thread_and_time, assess repetition/escalation/repair, build report with no clinical personality labels and human review required for concerning flags.
Record per finding: message_id, speaker_id, reply_to, empathy_opportunity, behavior_code, behavior_name, score, evidence_quote, context_message_ids, evidence_confidence, alternative_explanations, status, review_status, clinical_inference=null. The AI must never generate a supporting quote absent from the upload; store the source message id and character offsets of the evidence span.

## Pattern measures (by speaker, conversation, time period)
Empathic response rate = direct empathy opportunities with at least one clear empathic expression / evaluable empathy opportunities.
Dismissive response rate = empathy opportunities with clear minimization or ridicule / evaluable empathy opportunities.
Harmful behaviour frequency = distinct evidenced harmful incidents, by category. Vulnerability exploitation = documented interactions where vulnerability was used as leverage. Boundary disregard = repeated pressure after clear boundaries. Empathic repair = documented acknowledgment and corrective responses after harm. Escalation = changes in frequency or severity over time. Selective responsiveness = differences in responses across comparable contexts or recipients.
Count independent events not sentences; report raw counts and denominators. Provisional engineering rule: at least five evaluable empathy opportunities across three independent conversations before a tentative repeated-response pattern is shown (needs validation). A single explicit exploitation incident can warrant review but must not establish a personality profile.

## Review priority (independent of the 0-3 score)
Routine: supported positive/neutral communication, no concerning event. Review: ambiguous concerning behaviour or repeated clear dismissiveness; show quotations, context, uncertainty. Priority review: explicit coercion, exploitation, serious intimidation, or repeated harmful behaviour; route to the appropriate FELIXA safety or behavioural review workflow. Priority reflects the nature and consequences of the incident, not a judgment about character. Individual-level access restricted to authorised reviewers, with privacy and fairness safeguards. Group reports: trends (disclosures increasingly met with ridicule, coercive exchanges recurring, constructive responses to harm).

## Validation required before deployment (the proposal's own words)
Independent human annotation of a representative sample, adjudication, precision, recall, macro-F1, calibration, false-positive rates per category; test across platforms, languages, communities, sarcasm, humour, neurodivergent communication styles, short messages; separate test sets for straightforward empathy, subtle exploitation, ambiguous examples; message-level detection evaluated independently of speaker-level aggregation; corrections must not auto-trigger fine-tuning. NIST-style construct validity, representativeness, explainability, human oversight.
Integration: connect OEA and IHED with the existing Pre-Toxic Behaviour, manipulation, escalation and safety modules; reuse existing behavioural identifiers where definitions genuinely match instead of creating duplicate alerts.
Four questions the system should answer: how do people respond when others express distress or vulnerability; which comments contain clear evidence of dismissiveness, cruelty, exploitation or manipulative pressure; do these behaviours recur, intensify, change across relationships or improve over time; what exact evidence supports each finding and what remains uncertain.
