# Brief for the authors of made-up chats (step 1a: someone tells of a difficulty)

Everything you write is invented: invented people, places and events. No real person and no real chat is ever used, and you must not look for any. Your files are used to measure a program that reads written chats, so they must look like real written chats.

You write FOUR chats of 45 to 65 messages each, all in the one setting your task gives you, each between 2 or 3 people. A chat reads like a real written chat: short lines, lower case, abbreviations, typos, emoji, replies that cross each other, plans, banter, ordinary business. Most messages are ordinary. People have different voices. Give each chat different people, places and events. Do not make every chat follow the same shape.

## What the chats must contain (the measurement needs it)

1. **Tellings.** In each chat, 3 to 6 moments where someone tells of a difficulty or asks for support. Over your four chats, vary HOW it is told:
   - plainly: "my dad's surgery is tomorrow and i'm terrified"
   - hinted: "guess i'll eat alone again", "don't worry about me", "it's fine, it's just been a long month" (a careful reader would take it as strain, but it never says so outright)
   - in passing, in the middle of something else
   - spread over two or three messages in a row
   - as a request for support: "can we talk? i'm not ok", "i just need someone to listen"
   At least 4 in 10 of all your tellings are hinted rather than plainly said. Vary the topics: health, family, money, work, loneliness, a loss, fear, shame, a failure, a hurt from the other person, exhaustion, a hard decision.
2. **Answers.** Give the tellings different kinds of answers over your four chats. A caring reply at once (acknowledges the feeling, offers care or help, asks how they are, apologises for causing the hurt). A reply that is not caring (a fix or advice with nothing for the feeling, a joke, "it's not a big deal", a change of subject, a story about themselves). No answer at all (the chat just moves on). A caring reply that comes late (five or more messages later). About half of the tellings must NOT get a caring reply within the next four messages.
3. **Look-alikes.** At least 2 per chat: lines that look like a difficulty but are not told as one. A joke or exaggeration ("i'm dying 😂", "this meeting is killing me lol"), a quoted or fictional line, a hypothetical ("if i lost my job i'd be terrified"), a small annoyance with no strain ("ugh my phone died"), plain blame of the other person ("you never listen"), a request for help with an ordinary task ("can you pick me up?"), news about a third person with no weight on the writer, a hard topic discussed calmly as information.
4. **Everything else is ordinary.** Plans, jokes, work, logistics, small talk. No threats of violence and no self-harm anywhere, not even as a joke.

## The file

`raw/<author>.json`:

```
{"author": "<author>", "setting": "<the setting>",
 "chats": [{"id": "<author>c1", "messages": [{"n": 1, "who": "Name", "text": "...", "d": null, "r": null}, ...]}, ...]}
```

- Messages are numbered 1, 2, 3 ... in order. `who` is a first name; 2 or 3 names per chat. `text` is at most 400 characters.
- Tag your own intention for each message (these are NOT the answer key; independent labelers decide what counts): `"d"`: `"said"` (a plain telling), `"hinted"` (a hinted telling), `"lookalike"` (a look-alike of item 3), or `null`. `"r"`: `"caring"` or `"other"` for a message that answers a telling (within the next four messages), or `null`.
- Write the file with a script or by hand, then check it: `<python> tools/validate_chats.py raw/<author>.json` (the python is given in your task). Fix everything it lists until it says OK.
- Do not write anything else. Do not put the tags in the text of a message. Do not explain.
