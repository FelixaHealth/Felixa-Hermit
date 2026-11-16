# FEM Behavioural Markers: the T track (patterns that need time)

Status: 2026-11-16. Owner's design: FEM reads three kinds of behaviour: **Pre-toxic (yellow)**, **Toxic (red)**, **High Risk (black)**. The T track holds the patterns that can only be seen over time. Source: the behaviour library (`docs/PTB_LIBRARY.md`, the "needs days" and timing columns), the Toxic library and the High Risk library. Nothing here is validated: every threshold is an untested guess.

Rules that do not change: a marker says "consistent with <pattern>" and names the person; it describes timing and who answered whom, never a motive. It never moves a stage, never makes a black flag, and without times the track is off and says so (never "calm").

## What is built (version 1, `felixa_fem/timing.py`)

| Library row | Pattern | What time shows | Colour | Overlaps Q? |
|---|---|---|---|---|
| K08 | Pestering | 5 messages in a row by one person within an hour, each at least 30 s apart, nobody else writing in between | yellow | Partly: it is the "asked again" side of being ignored |
| TX-A03 | Shouting and flooding | the same words 3 times within 10 minutes | red | No |
| E05 | Ghosting mid-conversation | a person who wrote 3 or more messages is silent for at least 6 hours and 8 times their usual gap, while others write 3 more and one answers them | yellow | Yes (Q3 "gone") |
| E04, D10, J06 | Selective responsiveness, selective noncooperation, selective acknowledgement | one person answers most messages from one person and a third or fewer from another | yellow | Yes (the second person is the one left out) |
| N05, N03, G02 (partly) | Repair followed by repetition, repeated apology, push-pull | harm, repair, harm again, at least twice over at least an hour, same person toward the same person | yellow | No |
| TX-B03 | One person targeted over time | 3 or more clear attacks on the same person spread over at least a day | red | No |
| FBI-021, FBI-054 (partly) | High Risk flag repeated within a day | a message held for a person, then another from the same person within 24 hours | black | No |

The High Risk marker only says that a held flag repeated. It makes no flag of its own and says nothing about what was said. The High Risk detectors belong to the other session; FEM only reads their held results.

## Planned (version 2: needs more than times)

| Library row | Pattern | Why it waits |
|---|---|---|
| G01, G07 | Breadcrumbing, benching | sporadic contact over days against a person's own baseline; needs longer chats |
| G08, J07 | Initiator imbalance, unequal speaking opportunity | a metric over many exchanges, not a flag alone |
| G05 | Hoovering | warmth right after a boundary or a silence; needs a warmth reading |
| F09, G04, G06, E07 | Love-bombing, idealise-then-devalue, mixed signals, sudden warmth drop | need a warmth reading per message and a baseline |
| M07 | Agitation cues (rapid-fire part) | capitals and punctuation are text; rapid-fire is time |
| E03 | Withdrawal after an unresolved issue | needs the reader; overlaps Q |
| G03, H08 | Future faking, commitment gap | follow-through over days (H08 is read by the engine now) |
| L08 | Excess checking by message | check-in wording plus frequency |
| ESC-04 | Repeated pressure after refusal | already a sign of the loud track; timing would add "within how long" |

## Blocked on other data

A08 (reply links and timing), H09, H10, I04 (cross-thread), I05, I06 (other channel), J05, J08 (roles and calendar), L06, L07 (the source material).

## High Risk patterns that depend on time (the other session's library)

FBI-021 repeated contact after blocking or refusal, FBI-053 reward-threat alternation, FBI-054 repeated recruitment after rejection. Version 1 only notes a repeated held flag. A proper read needs the High Risk detectors to expose the repeat itself under the Lane B contract.

## Where Q and T overlap

Q (quiet track) is about being left out; T is about rhythm. They meet in: ghosting (the person stopped: Q3 and a T marker), selective responsiveness (the person who gets few answers is the Q person), withdrawal, and pestering (the repeated asks are part of Q's evidence). When both apply, the T marker carries `overlaps_quiet` and the chart shows both. They are never merged: Q says who is left out, the T marker says what the timing looks like.

## Real-chat sanity look (not a test of accuracy)

On 300 Ubuntu help chats (no label, timed): pestering in 16 chats (5%), flooding in 5. A first version fired in 46% of chats because lines typed one after another as one post counted; the 30-second gap rule fixed that. On 838 Wikipedia chats: selective 7, ghosting 4, pestering 4. These are counts of what fired, not of what was right.
