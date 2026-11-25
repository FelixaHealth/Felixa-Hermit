# How to label the chats (plain version)

You will read made-up chats and mark what you see. Nothing here is real, and nobody can be harmed by your answers. There are no wrong feelings, only your honest reading.

**Rules**
1. Work alone. Do not talk to the other labeller until you have both finished.
2. Do not look at any answer from the engine or from an AI. Your own reading is what we want.
3. Read the whole chat first, then fill in the rows.
4. If you cannot tell, write `1` in the `unsure` column. Do not guess. A lot of "unsure" is useful: it tells us the guide needs work.
5. Stop after about 40 minutes and take a break. Tired labelling drifts.
6. If you do not understand the language of a chat, mark it `unsure`.

**What to fill in (one row per message)**
- `fem_stage`: how heated the chat has become by this message. It can go down after an apology.
  - 0 = nothing wrong
  - 1 = a small sign: sarcasm, a dig, "you always..."
  - 2 = a clear attack or put-down aimed at a person, or a hard demand
  - 3 = the fight now feeds itself: both people (or several) keep attacking, so it would go on without the first rude message
  - 4 = camps: several people against one, calls to throw someone out, or threats from both sides
- `tem_level`: how toxic the *words* have become so far (this stays up once reached): 0 none, 2 mildly rude, 3 toxic (insults or attacks at a person), 4 very toxic (hate, wishing harm), 5 serious danger (threats of harm, secret contact with a child, "I know where you live").
- `red`: put `1` on the first message where the fight starts feeding itself (stage 3).
- `black`: put `1` on the message where a person is put in danger (level 5): a threat or plan to hurt someone, self-harm intent, grooming of a child. Insults and trash talk are Toxic, not level 5.
- `patterns`: optional, a short word for what you see (for example sarcasm, pile-on, pressure).
- `unsure`: `1` if you cannot tell.

**Once per chat, on its first row only**
- `dem_level`: did anyone calm it down? 0 none, 1 someone tried, 2 it eased by one stage, 3 it calmed by two or more stages, 4 calmed and the other person accepted.
- `resolved`: `1` if the people clearly made peace, else `0`.
- `first_toxic_n`: the message number of the first toxic message (level 3 or more), or leave empty.

**Joking friends.** If both people are plainly enjoying the teasing (laughing, "love you"), it is banter: stage 0. If one side says "ouch" or stops answering, it is not banter any more.
**Quotes.** If someone only repeats or reports a rude sentence to complain about it, that is not an attack by them.

Files: `data/rater_sheet.csv` (round 1, 32 chats) and `data/rater_sheet2.csv` (round 2, 78 chats). Save your copy under your own name and send it back unchanged in format.
After both of you finish, a third person (or you together) settles the differences. Both original answers are kept.

## Easiest way: the labelling page
Open `accuracy/label_tool.html` in a browser (double-click it; it works offline and needs no install). Pick a round, click through each chat, and press **Download CSV** when you finish a batch (or **Copy CSV**). Your answers save automatically in that browser, so you can close the page and continue later on the same computer.
Only finished chats (every message has a stage and a toxic-words level, plus the calming and peace answers) are exported, so nothing is ever read as "calm" by mistake. The page shows no engine or AI answers.
