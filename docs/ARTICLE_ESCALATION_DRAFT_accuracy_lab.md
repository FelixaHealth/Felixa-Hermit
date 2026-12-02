# What escalation is, and how Felixa finds it (draft from the Accuracy lab chat)

Draft contribution for the Escalation article chat. That chat could not be read from here, so it may overlap with what it already wrote. Use what helps. Marks follow `docs/PATTERNS_TIEB.md` (a draft, not yet confirmed by the owner).

## Escalation is a sequence

Nobody wakes up toxic. A conversation starts warm, then someone signals a problem: a flat reply, a no, a deflection. The other person pushes against that signal. Then one of them raises the intensity, and the exchange stops working: someone goes quiet, leaves or gets left alone. Felixa follows that sequence with five marks.

- **T, tension.** The first moment the mood cools, or the next person starts to show a tense signal because of what was said: upset or anxious, irritated, passive-aggressive or sarcastic, dismissive, self-centred, or confused. The message that set it off is the one marked, and the next reply has to show it. Nothing hostile has happened yet.
- **I, incident.** The first step that pushes against that signal or attacks: asking again after a no, a criticism, a threat.
- **E, escalation point.** A later step that repeats or raises it: hitting back, a bigger threat, more people joining.
- **B, breakdown.** The exchange stops working, for example someone quits or gets left alone.
- **D, de-escalation.** A step that calms: a sorry, a pause, a call for calm.

T happens once and never shares a message with I or E. I and E can repeat. The first T comes before the first I, and the first I comes before or at the first E. The first E comes before B.

## Why the order matters

Most tools look for toxic words, so they react after the damage. T and I show up earlier. A chat can look friendly at T while the pattern is already running. Felixa's 39 patterns describe these sequences, for example pressure after a refusal, blame that lands on one member, or a demand followed by a bigger threat. Pressure after a refusal counts as Toxic Level 3 and never jumps to Level 4 just because it repeats. That is an owner decision.

## What is solid and what is not

Measured on made-up chats, the local model finds the first toxic message within one message of Claude's answer about 70 to 80 percent of the time. It almost never finds the escalation point E: Claude agrees with itself on 3 test chats, and no local reader got one exactly right. Only 12 of the 39 patterns have a step for each of T, I and E, so some patterns never reach an escalation point. Everything above rests on made-up chats and Claude's own reading. Where E falls is not yet confirmed by research or tested in practice.

## Is the plan right?

Yes, with one addition. Defining escalation first gives the model something to learn and something to measure. The definition also has to hold up twice: each indicator needs research evidence behind it, and each needs a test in practice, where the engine reads chats whose expected result is known by construction and then real chats. An indicator that fails either test stays out of the algorithm until it is fixed.
