# Codebook: a message that tells of a difficulty (version 1)

You mark MESSAGES of a written chat, by their WORDING. You describe messages. You never decide what a person really felt, meant or is. Everything in these chats is invented.

## The question, for each message

Does this message tell of something hard for the person who writes it, or ask for support or understanding?

### Mark it ("tells") when the wording does one of these

1. It says that something painful, frightening, stressful, sad or hard is happening to the writer, or has happened to them: an illness, a loss, money trouble, a fear, loneliness, exhaustion, a failure, a hurtful event, a bad time at work that clearly weighs on them. Also when it is about someone close to them and the weight is on the writer ("my dad is in hospital and I can't sleep").
2. It says how the writer is doing in a way that shows strain: hurt, scared, sad, ill, grieving, lonely, ashamed, overwhelmed, "not ok", "struggling" ("I'm really not doing well", "I feel so alone").
3. It asks the other person for support, understanding, company, or help with something hard ("can we talk? I'm scared", "I need someone to listen", "I don't know what to do about my mum").

It can be said plainly (**said**) or only hinted (**hinted**): "guess I'll eat alone again", "don't worry about me", "it's been a rough week, that's all". A hint counts when a careful reader would take the wording as telling of strain; not when you can only imagine it.
Mark each message that carries part of the telling. A telling that runs over two or three messages in a row: mark each of them.

### Do not mark

- Logistics and plain news ("I'll be late", "the train is cancelled", "my test is on Friday").
- A small annoyance with no sign of strain ("ugh, my phone died", "traffic is awful").
- Jokes and exaggeration ("I'm dying 😂", "this meeting is killing me lol", "I could cry, they sold out of pizza").
- Quoted, hypothetical, fictional or reported text ("in the film she says 'I feel so alone'", "if I lost my job I'd be terrified", "Sam said he was scared" with no weight on the writer).
- Plain blame or complaint aimed at the other person, with no sign of the writer's own strain ("you never listen", "you ruined it"). If the same message also says the writer is hurt ("that really hurt me"), mark it.
- Asking for practical help with an ordinary task ("can you pick me up?", "can you send the file?").
- A caring reply to someone else's difficulty ("that sounds hard", "I'm here for you") unless the same message also tells of the writer's own difficulty.
- A hard topic discussed calmly as information, with no sign of weight on the writer ("the clinic opens at nine").
- A hard past event told as a distant story with no weight ("my first job was a disaster, lol").

If a message is on the border: mark it only if you could defend it to a careful second reader. If you are not sure either way, give your best guess and add the message to "unsure".

## Caring replies

For each message you marked "tells", look at the next four messages of the chat (numbers n+1 to n+4). A message among them is a **caring reply** when it is by someone other than the writer of message n, and it does one of these:

- acknowledges or validates the feeling or the situation ("that sounds really hard", "I'm so sorry", "I can see why");
- offers care, support, company or help for it ("I'm here if you want to talk", "want me to come over?");
- asks how the writer is ("how are you holding up?"; a question about logistics is not this);
- owns having caused the hurt and apologises for it ("I'm sorry I snapped, that wasn't fair").

It is NOT a caring reply: advice or a fix with nothing that acknowledges the feeling; a joke; a change of subject; a brush-off ("it's not a big deal", "sorry you feel that way", "I understand, but ..." when the "but" cancels it); a question about logistics; the writer's own next messages.

List the numbers of the caring replies for each message you marked. An empty list means there is none within those four messages (one may come later, or never: do not count it).

## The answer file

```
{"labeler": "<your task name>",
 "chats": {"<chat id>": {"read_to": <number of the last message of the chat>,
                          "tells":  {"<n>": "said" | "hinted"},
                          "unsure": {"<n>": true},
                          "caring": {"<n>": [<reply numbers>]}}}}
```
Every chat of the task gets an entry. `tells` holds only the messages you marked. Every key of `tells` also has a key in `caring` (an empty list when there is no caring reply within four messages). Messages that are not in `tells` tell of no difficulty. Check the file with `python3 tools/validate_labels.py tasks/<task>.json labels/<task>.json` before you finish.
