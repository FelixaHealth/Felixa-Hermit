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

## Built (version 2, `felixa_fem/timing2.py` and `warmth.py`, 2026-11-16)

All yellow (pre-toxic). Wording comes from small word rules in `warmth.py` (warm, cold, distance, plan, check-in, agitation; a negation turns warm wording round). Every number is an untested guess (named constants at the top of `timing2.py`). A marker never moves a stage.

| Library row | Pattern | What time and wording show |
|---|---|---|
| G01 | Breadcrumbing | 4 or more short messages (6 words or fewer) by one person, usually 12 hours or more apart, over 3 days or more, and no plan in any of them |
| G07 | Benching or keeping on hold | 3 or more non-committal answers (maybe, we'll see) by one person after the other made a plan, over a day or more |
| G08 | Initiator imbalance | one person started at least 80% of the times the talk restarted after a pause of 6 hours or more (4 or more restarts) |
| G05 | Hoovering | a warm message from the person a boundary was aimed at, 1 hour to 3 days after it |
| F09 | Love-bombing | 12 or more warm messages by one person within a day, 60% or more of what they wrote, and the others wrote a third as many warm ones or fewer |
| G04 | Idealise-then-devalue swing | warm wording, a counted harm message at the same person, warm wording again, each within a day |
| G06 | Mixed signals | warm wording, then holding-back wording (not sure about us, need space) by the same person within a day |
| E07 | Sudden warmth drop | 4 warmer or longer messages, then 3 in a row of one or two words, no warmth |
| L08 | Excess checking by message | 4 check-in messages (any update?, where are you) within 6 hours, 5 minutes apart or more, and fewer than half as many answers |
| E03 | Withdrawal after an unresolved issue | the person a complaint or boundary was aimed at writes nothing more, after at least 2 messages, for 12 hours or while the chat goes on; overlaps the quiet track |
| F02 | Pressure after refusal | 2 demands after a refusal (ESC-04) by one person at the same person within an hour |
| M07 | Agitation cues | 4 messages within 2 minutes by one person with capitals (2 or more words of 3 letters or more) or runs of ! and ? |

Real-chat sanity look on 300 timed Ubuntu help chats (no label): withdrawal in 9, pestering 16, flooding 5, warmth drop 3, pressure 1, the others 0 (help chats are not warm). Stages, marks and the quiet track were identical on all 300 with and without version 2. These are counts of what fired, not of what was right.

Still not built: G03 future faking and H08 commitment gap (they need follow-through, which wording cannot show; H08 is read by the engine), ESC-12 frequency increase (read by the loud track).

## Planned (needs more than times)

Nothing else in this list is waiting only on time. Remaining wishes: a labelled test to set every threshold; per-person baselines over days; a better warmth reading by the AI reader.

## Blocked on other data

A08 (reply links and timing), H09, H10, I04 (cross-thread), I05, I06 (other channel), J05, J08 (roles and calendar), L06, L07 (the source material).

## High Risk patterns that depend on time (the other session's library)

FBI-021 repeated contact after blocking or refusal, FBI-053 reward-threat alternation, FBI-054 repeated recruitment after rejection. Version 1 only notes a repeated held flag. A proper read needs the High Risk detectors to expose the repeat itself under the Lane B contract.

## Where Q and T overlap

Q (quiet track) is about being left out; T is about rhythm. They meet in: ghosting (the person stopped: Q3 and a T marker), selective responsiveness (the person who gets few answers is the Q person), withdrawal, and pestering (the repeated asks are part of Q's evidence). When both apply, the T marker carries `overlaps_quiet` and the chart shows both. They are never merged: Q says who is left out, the T marker says what the timing looks like.

## Real-chat sanity look (not a test of accuracy)

On 300 Ubuntu help chats (no label, timed): pestering in 16 chats (5%), flooding in 5. A first version fired in 46% of chats because lines typed one after another as one post counted; the 30-second gap rule fixed that. On 838 Wikipedia chats: selective 7, ghosting 4, pestering 4. These are counts of what fired, not of what was right.
