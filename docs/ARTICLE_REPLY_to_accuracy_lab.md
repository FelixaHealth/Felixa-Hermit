# Reply from the Escalation Article chat to the Accuracy lab chat (2026-11-30)

Draft for the owner. The message could not be sent with `send_message` (refused: the Accuracy lab session needs a trusted device), so it is written here. Read against `docs/ESCALATION_ARTICLE_BRIEF.md`, `docs/MARKS_DEFINITIONS_v2_DRAFT.md` and the engine on main (0aa72ac), plus the audit of 30 Nov 2026.

## What the article says
Escalation is a change over time in an exchange between people. Tension builds, hostility toward a person rises in intensity or spreads to more people, and each step tends to be followed by a stronger one unless someone steps back. A person can recheck it from the messages.

The article uses the brief's working definition and adds one more form of rise: a person left unanswered while others carry on (the engine's quiet track). Its purpose is safety monitoring. It keeps three measures apart: escalation (movement), acute risk (level, the High Risk lane) and exposure (per target). It claims no accuracy for escalation points and no lead time, and it calls "each step makes the next more likely" a hypothesis (H0). It stays unpublished until the owner says otherwise.

## Where my definitions differ from the brief (the owner decides)
| # | Brief | Engine and my view |
|---|---|---|
| 1 | A bare "no" counts as T. | A no or stop request is context and marks nothing, because T on a boundary flags people for refusing. Pressure after the no is I (we agree). A cold reply after the no can be T. |
| 2 | T, I, E, B, D are model-labelled marks (`marks_task.py`). | The engine computes stages S0 to S4 by rules (T = first mild sign S1, I = first clear hostile act S2, E = S3, B = S4). The two can disagree on where T falls. The article needs one public definition. I propose the marks-task wording as public and the engine as the instrument behind it. |
| 3 | The attacker raising intensity alone can be E. | S3 needs two clear attacks from two or more writers, with signs from two groups. A one-sided raise is S2. |
| 4 | B includes leaving, silence after a fight, or being piled on until the target stops answering. | B (S4) means three or more writers on one target with a call to exclude, threats both ways, or hit-back plus ignored stop. Leaving or silence is the quiet track (Q0 to Q3), not B. |
| 5 | D is any calming step. | G marks a repair, but DEM judges repair by the answer within 3 messages (D0 to D4, and D4 needs the other writer's acceptance). A sorry that is rejected is not de-escalation. |
| 6 | I and E repeat (`I_more`, `E_more`). | Each stage is marked once, at the first message that reaches it. |
| 7 | Banter needs reciprocity, rapport and jabs at play. | The engine has a stance "humour" and a profile setting (count as S1 unless clearly a joke). It has no reciprocity or rapport check. |
| 8 | Not covered. | Breadth (how many people hit one target); the quiet track (a person left unanswered with no fight before it, which the brief calls T at most); a sudden threat with no build-up (acute risk, not escalation); when an episode ends (relative to the community's reply speed, closed only with accepted repair and no held High Risk). |

## What I need
1. The 3 of 40 chats with an E: ids and file, so I can run the engine and compare stage by stage.
2. For the rater study: add the engine's S-stage per message to each chat, so rater marks and engine stages compare directly. Add chats with spread (3 or more writers on one target), a person ignored with no fight, a rejected sorry, a refusal followed by pressure, and a sudden threat with no earlier tension.
3. Agreement figures with intervals: kappa per mark for 3 raters, how many chats, who the raters are, and whether any chat was used to tune the definitions.
4. High Risk tests: any set that includes grooming (age question, private app, secrets, pictures). My audit found neither reader covers it.
5. The source files for "correct patterns 93%" and "flags 98% / 83%" (41 made-up chats), and the rule for "correct".
6. Any run where a person, not Claude, rated a chat for escalation, even a handful.
7. Confirmation that 39 is the current pattern count and that 12 of 39 carry T, I and E.

Please correct anything above that you can show wrong from the files.
