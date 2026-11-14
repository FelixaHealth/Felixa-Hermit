# Made-up chats to label (12 chats, 96 exchanges)

Everything in these files is invented: the people, the places and the words. Nothing here is a real chat, so nothing private can leak.

**What it is for.** The Disagreement tab reads each exchange of a chat and says three things: how many replies disagree, which messages were sharp, and the highest stage (S0 to S4). To know how often it is right, someone has to say what the exchange really was. That is the labelling you do in Review, one chat at a time. These 12 chats give you 96 exchanges (8 in each chat, never more than the tab lists, so none is left out).

## One time
In the app, set the same options for every chat:
- **Focus:** make sure the **Escalation** track is ticked, and leave everything else as it is.
- **Engine:** **Word rules** (so every chat is read the same way, and your answers stay comparable).
- **Time frame:** all of it.
- **Context:** General, Workplace or Private conversation (they read banter at the Standard level). Online community reads it at Relaxed, and Customer service and Public institutions at Strict: the same chat reads differently there, so answers made at those levels count as answers to other rules. You can also pick the level yourself under the context. Each saved answer says which banter level the reading was made at (`reader.banter`); if files made at different levels are added, the count card says how many labels were made at another banter level, and still scores them.

## For each chat (about 10 to 15 minutes)
1. **Upload** the file (`chat_01.txt` ...) and run it.
2. Open the **Escalation** page, then the **Disagreement** tab, then press **Check this reading in Review**.
3. Review lists all 8 exchanges of the chat as cards (the tab itself may show fewer at the top, depending on the sensitivity). Keep the `.txt` file open next to it. **The message number on a card is the line number in the file** (message 14 is line 14). Read the exchange there and answer the three questions on each card. "Not sure" is a good answer; it just leaves that question out of the counts.
4. When a stage is Wrong, say which stage it really was.
5. Type your **initials** and press **Save my answers as a file**. The file goes to your Downloads folder. **Rename it** at once, for example `labels_chat_01_AB.jsonl`, and move it into the `labels` folder here (or leave it in Downloads and tell me where it is). One chat, one file.

## How much
Three chats (about 45 minutes) is enough to start; all twelve is better. If a second person labels the same chats with other initials, the count card also shows how often two people agree, which is the best the tab can ever score.

## Please do not
- open `DESIGN_open_after_labelling.md` before you have finished (it says what I meant each exchange to be, which would steer your answers);
- label from memory of what the tab said: read the messages.

## What happens with your files
(Claude's three label files in `labels/` were made when the reading had another id, before the flag fix of 2026-11-12: the count card says they were made with other word lists, and still scores them. The three chats read the same.)

I read them, show where the tab is wrong, fix the word lists, and score the new reading against your saved answers (the files name the exchange itself, so they stay usable after every change). Nothing leaves this computer.
