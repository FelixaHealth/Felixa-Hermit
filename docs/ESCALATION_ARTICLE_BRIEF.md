# Escalation article brief: everything the Accuracy lab chat has, in one page (2026-11-30)

For the Escalation Article chat. Drafts, not confirmed by the owner. Details: `docs/MARKS_DEFINITIONS_v2_DRAFT.md`, `docs/PATTERNS_TIEB.md`, `docs/STATUS_TEACH_AND_ACCURACY_2026-11-30.md`.

## Working definition
Escalation is a change over time in an exchange between people. Tension builds, pressure or hostility toward a person rises in intensity or spreads to more people, and each step tends to be followed by a stronger one unless someone steps back. It shows in the words people write and in how they answer each other, and a person can recheck it from the messages.
Two phrases from an earlier wording went too far: "each step makes the next more likely" is a hypothesis nobody has tested, and "harmful behaviour" leaves out the early steps (a cold reply, a no) that carry no harm yet.

## The five marks
- **T, tension:** the mood cools and nobody is attacked (a no, a flat reply, a deflection, an unanswered question). Owner addition: T is also the moment the next person may feel triggered, shown by a visible tense signal in their reply: upset or anxious, irritated, passive-aggressive or sarcastic, dismissive or off-topic, self-centred, or confused. Five of these come from the original Felixa attribute list (Neurotic, Agitated, Sarcasm, Ignorant, Ego-centric); confusion is new. The trigger message is the one marked, whatever the sender meant. Details: `docs/TENSION_SIGNALS.md`.
- **T′ (T-prime), the tense reaction:** a later message that shows a tense signal after T, marked with its kind (upset, irritated, sarcasm, dismissive, self-centred, confused). It repeats, also after a calming step when the person is still triggered, and it can share a message with I, E or D.
- **I, incident:** a person is blamed, belittled, threatened, or pressed against a clear no.
- **E, escalation point:** the other side hits back, the attacker raises it, or others join.
- **B, breakdown:** the exchange stops working (leaving, open abuse, going silent after a fight).
- **D, de-escalation:** a step that calms (a sorry, a pause, a fair offer).
Order: T once, I and E may repeat, B once. First T before first I, first I before or at first E, first E before B. T never shares a message with I or E. A chat may lack any mark.

## Why the trigger belongs in T (evidence, excerpts)
Negative behaviour raises the chance the other person returns it (negative reciprocity, Gottman 1979). In a lab study, perceiving a partner's negative emotion predicted retaliation, and short breaks reduced it (Communications Psychology 2024). Reactions depend on how a message is read: people who read ambiguous behaviour as hostile react more aggressively (hostile attribution bias, a review of 25 adult studies), and a bare "K." in a text is read as negative. So T needs a visible reaction in the reply, not only a guess about feelings.

## Evidence behind the choices (excerpts, not full papers; mostly couples and coercion research)
- Asking again after a clear no counts as pressure: post-refusal persistence research (Struckman-Johnson et al. 2003) and interview work on "neutral verbal pressure" (Livingston et al. 2004).
- Chats can start hostile: Conversations Gone Awry (Zhang et al. 2018) only studied chats that start civil, and its early warning signs were weak (model 65%). Toxic replies on Twitter come more often from users with no link to the poster.
- Silence counts as breakdown after hostility. Stonewalling follows contempt (Gottman) and withdrawal in conflict predicts falling satisfaction. Withdrawal can protect in disadvantaged couples, so silence alone is ambiguous.
- Friendly banter needs reciprocity, rapport, and jabs at play, not at a person's identity. Players who rationalise toxicity see less of it.

## The 39 patterns
A pattern is a typical route through the marks (pressure after a refusal, blame that lands on one member, demand then bigger threat). 12 of 39 have a step for each of T, I and E, and 5 carry no mark in their own steps. The marks belong to messages in a chat, so a pattern is a guide, not a rule that all five must appear.

## How well the system measures it today
- Patterns and early signs: usable as a signal with a person deciding (correct patterns shown: 93% for Claude and for the local 14B model on 41 made-up chats; flags 98% and 83%).
- Escalation marks are the weak part: the local model finds the first toxic message within one message of Claude's answer 79% of the time, and almost never finds E. Only 3 of 40 test chats contain an E.
- Claude's own scores come from Claude agreeing with its own reading, so quote them as consistency, never as accuracy.
- High Risk has no test chats. All data is made up or public chat. The escalation point E is not yet confirmed by research or tested in practice.

## What the article should not claim
- That the system finds the moment a chat turns toxic.
- That each step causes the next.
- Any accuracy figure for escalation points.

## What closes the gap
Each indicator enters the algorithm when either of two kinds of support exists (both is stronger): research evidence (a source that supports it, listed in `docs/T_EVIDENCE.md`) and a test in practice (the engine run on chats where the expected result is known by construction, then on real chats). An indicator that fails either stays out of the prompt.
