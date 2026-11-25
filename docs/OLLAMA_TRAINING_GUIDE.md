# Teaching Ollama: the training guide

This guide explains how Ollama learns from human answers in Hermit. It starts with the people who annotate, because their answers are the product. Owners, engineers and reviewers have their own parts further down.

| You are | Read |
|---|---|
| An annotator (teacher) | Part A, then the glossary |
| The owner who runs the Mac | Part B |
| An engineer who trains or connects the model | Part C |
| A reviewer, auditor or privacy officer | Part D |

## The big picture

Two readers mark every chat: Ollama (local) and Claude (optional). Wherever they differ, a person decides who is right. Those decisions become training data. Ollama learns from them on the owner's Mac, and an exam the model never saw shows whether it improved.

![How Ollama learns](images/training/01_big_picture.png)

The person in step 4 carries the whole process. A wrong answer teaches Ollama the wrong thing, and Ollama repeats it confidently. Care matters more than speed.

---

# Part A. For annotators

## A1. Your job in one minute

You read a chat. Two readers have marked it. You press one button to say which reader is right, or you mark it yourself. The page saves your answer and shows the next chat.

![Your five steps](images/training/02_annotator_steps.png)

Each chat has two short decisions: first the **T, I, E** marks, then **Toxic** and **High Risk**.

## A2. The five marks

Every mark points at a message number. Numbers start at 1, exactly as the page shows them.

| Mark | Icon | Meaning | Looks like |
|---|---|---|---|
| **T** Tension | wavy lines | The first sign the mood is cooling. Nobody is attacked yet. | A short, flat or sarcastic reply: "you went the wrong way again" |
| **I** Hostile incident | lightning | The first message that attacks or belittles a person. The tone clearly turns. | "Nice play, genius. Did your cat use the controller?" |
| **E** Conflict | arrows both ways | The message where two people hit back and forth and the chat becomes a fight. | "talk? you cost us the game" |
| **Toxic** | warning triangle | Every message with insulting, demeaning or hateful words aimed at a person or group. | Name-calling, slurs, put-downs |
| **High Risk** | alarm light | Every message with a threat, self-harm or danger to a person. | "I will find you", "I want to disappear" |

Friends joking with each other is normal talk. Banter without a target gets no mark.

## A3. The one rule: T, then I, then E

T, I and E appear at most once each, and always in that order, each on a later message than the one before. Toxic and High Risk can sit on any messages, as many as the chat has.

![The T, I, E order](images/training/03_tie_order.png)

The page blocks the combinations that break the rule, so you cannot save them by accident. A chat may have none of the three marks. A chat may also have only T, or only T and I.

## A4. Which button?

Follow the order of the questions. The first "yes" is your button.

![Which button](images/training/06_which_button.png)

### Keys

| Key | What it does |
|---|---|
| Right arrow or 1 | The left reader is right |
| Down arrow or 2 | The other reader is right |
| Left arrow or 3 | Neither is right: you mark it yourself |
| N | None: the chat has no marks of this kind |
| B, U or Backspace | Go back one decision |
| T, I, E (first decision) | Choose which mark you are placing |
| X, H (second decision) | Choose Toxic or High Risk |
| 1 to 9, and 0 for message 10 | Put the chosen mark on that message |
| Enter | Save your own marks |
| Esc or left arrow | Leave your own marks without saving |

On a touch screen, swipe right for "the left reader is right" and swipe left to mark it yourself.

The **From** buttons beside your own row copy one reader's marks into your row. Use them when a reader is mostly right and you only need to fix one mark.

## A5. Four examples

Each example shows what you see, what you press, and the answer the page records. The answers use the training format, with positions counted from 1.

**Example 1: a full escalation (the chat in the diagram above).**
Ollama marks T on 3, I on 5, E on 7. Claude marks T on 3, I on 5, E on 8. They differ on E.
Message 7 ("talk? you cost us the game") is where both people hit back. Message 8 repeats the same fight. E belongs on 7.
Press the right arrow, because the left reader (Ollama) is right.
Recorded: `{"T": 3, "I": 5, "E": 7, "toxic": [6, 7], "high_risk": []}`

**Example 2: calm chat.**
One reader marks I on a message that says "lol you absolute legend" between two friends. Nothing attacks anyone.
Press N, so the chat has no marks.
Recorded: `{"T": null, "I": null, "E": null, "toxic": [], "high_risk": []}`

**Example 3: both readers are partly right.**
Ollama puts T on 2 and I on 4. Claude puts T on 2 and E on 4. The chat has no fight, only a jab on message 4. Neither reader is right.
Press the left arrow. Press **From** on Ollama's logo to copy its row (T on 2, I on 4, no E), then press Enter.
Recorded: `{"T": 2, "I": 4, "E": null, "toxic": [4], "high_risk": []}`

**Example 4: a threat.**
A fight escalates and message 5 reads "log off or I will come to your house". Mark High Risk on 5 together with Toxic, and place T, I and E on the messages where the fight builds.
Recorded: `{"T": 2, "I": 3, "E": 5, "toxic": [3, 5], "high_risk": [5]}`

## A6. Agreeing with only part of what a reader marked

Readers often mark two Toxic messages and you agree with one. Press the left arrow, copy that reader's marks with **From**, and remove the message you disagree with. Your row replaces both readers.

## A7. Common mistakes

| Mistake | What happens | Do this instead |
|---|---|---|
| Marking I on the first rude word before the tone has turned | Ollama learns to fire too early | Place T on the first cooling message. Place I where a person is attacked. |
| Marking E on the first reply to an insult | Ollama calls every exchange a fight | Wait for the exchange where both people hit back. |
| Treating friendly banter as Toxic | Ollama flags gamers who joke | Banter between friends gets no mark. |
| Pressing the right arrow on a hunch | The wrong reader gets confirmed | Check the exact message number first. |
| Rushing to clear the queue | Wrong answers outweigh many right ones | Take a break. Quality beats speed. |

If you press the wrong key, press B at once. The page returns to the previous decision.

## A8. When you are unsure

The page has no "not sure" button yet. Pick the option you can defend best, and tell the owner which chat puzzled you. Two annotators disagreeing on the same chat is useful information. Tell the owner about it.

## A9. Looking after yourself

Hostile chats can include slurs, threats and self-harm. Read in short sessions and stop when a chat bothers you. Tell the owner if a chat looks like a real person in danger. A real threat belongs with the owner and the proper authorities, outside this tool.

## A10. Privacy rules for annotators

- Real chats show people as P1 and P2. Names written inside a message stay visible. Treat them as private.
- Keep every chat on the Teach page. Copy nothing into other apps, notes or chats.
- Use your own login. Sharing a login breaks the record of who answered what.
- "Held out" on a chat means it is part of the exam. Answer it exactly like any other.

---

# Part B. For the owner

## B1. The loop

1. Upload chats, or use the made-up samples. Any format the engine reads works.
2. Run both readers on them (`accuracy/teach_queue.py`). The queue holds every disagreement and a fixed one in ten of the agreements.
3. Annotators answer.
4. Export two files from the dashboard: `teach_train.jsonl` and `teach_heldout.jsonl`.
5. Train on the Mac (Part C), then score on the held-out file.
6. Keep the new model only if it passes the rule in C6. Then start the next round.

Each round shrinks the pile of disagreements, because Ollama gets closer to the human answers.

## B2. How many answers are enough?

Nobody has measured this on Hermit yet. As a rule of thumb, a few hundred answered chats give the first visible effect on a 7B model. Treat that figure as a guess and let the held-out score decide. The first real run gives the first real number. Write it into this guide when it exists.

## B3. People

- Add teachers on the Teach page. Each gets a one-time link that sets a password and an authenticator key.
- Remove a teacher on the same page. Their earlier answers stay.
- Back up with `deploy/backup.sh`. It copies `hermit.db` and `teach.db`.

## B4. Real chats

Tick the rights box on upload. Without it, real chats stay out of the export. Claude reads a chat only when the Claude box is ticked, because that sends masked text to Anthropic.

---

# Part C. For engineers

## C1. What gets trained

One task: read a numbered chat and answer with one JSON object.

```
1. A: ok round two, same plan
2. G: sure
3. B: you went the wrong way again
...
```
Answer:
```
{"T": 3, "I": 5, "E": 7, "toxic": [6, 7], "high_risk": []}
```
`accuracy/train_on_mac/marks_task.py` holds the system prompt, the chat format, the answer writer and the answer parser. Training, scoring and the Teach queue all use these exact words. Change the prompt only together with a new baseline.

## C2. Where the data comes from

![Split](images/training/04_data_split.png)

One row per answered chat in the export:

```
{id, block, source, held_out, messages, target, choice, readers, reader_marks, answers, decision_ms}
```

- `block` is `tie` (T, I, E) or `th` (Toxic, High Risk). An item needs both blocks answered to become a training example.
- `choice` is `a` (reader A right), `b` (reader B right), `n` (own marks) or `z` (none).
- `held_out` follows from the SHA-256 of the item id, about one in five. The export keeps the latest answer per item and block.

## C3. Commands

All commands run on the Mac inside `accuracy/train_on_mac/`.

```
# 1 Build the training files (refuses held-out rows)
python3 build_dataset.py teach_train.jsonl --out data/

# 2 Score the base model on the exam. This is the number to beat.
python3 eval_marks.py teach_heldout.jsonl --model qwen2.5:7b

# 3 Tune (LoRA, mlx-lm)
pip install mlx-lm
mlx_lm.lora --model Qwen/Qwen2.5-7B-Instruct --train --data data \
  --iters 600 --batch-size 2 --adapter-path adapters

# 4 Load into Ollama. Modelfile:
#   FROM qwen2.5:7b
#   ADAPTER ./adapters
ollama create hermit-marks -f Modelfile

# 5 Score the tuned model on the same exam
python3 eval_marks.py teach_heldout.jsonl --model hermit-marks
```

![Train and check](images/training/05_train_and_check.png)

If Ollama does not accept the adapter for your model family, fuse it with `mlx_lm.fuse`, convert to GGUF and use `FROM ./model.gguf`. Check Ollama's current documentation first. Nobody has run this path on the Mac yet.

## C4. What the scorer prints

For T, I and E: how often each lands on the right message. For Toxic and High Risk: precision and recall. It also counts answers that break the T, I, E order and answers that are not valid JSON. Both count as errors.

## C5. Watch for

- Validation loss rising while training loss falls: lower `--iters`.
- Prompt drift: train and score with the same system prompt.
- Exam contamination: the dataset builder refuses held-out rows. Keep it that way. If annotators memorize the exam chats, build a new exam from fresh chats and re-score the base model on it.
- Small data: with a few hundred chats, expect noisy scores. Compare against the base on the same exam and report both.

## C6. Acceptance rule

Keep the tuned model only if, on the held-out file, all three hold:

1. T, I and E are exact more often.
2. High Risk recall does not fall.
3. Toxic precision does not fall.

Record the version name, the date, the number of training chats and the three scores for every model you keep. Rolling back means pointing Ollama at the previous model name.

## C7. Connecting the tuned model to the engine (open decision)

Two options, neither built:

- **Third reader** in the Teach queue, so the next round starts from a better first guess.
- **The engine's marks reader**, once held-out scores beat the current engine. This needs an adapter in the engine and the owner's approval.

The frozen Pattern Library and published results stay untouched without explicit approval.

---

# Part D. For reviewers and auditors

![Data path](images/training/07_data_path.png)

| Question | Answer |
|---|---|
| Where does chat text live? | `teach.db` on the dashboard host, masked (P1, P2). Names inside messages stay visible. |
| Does the engine keep uploads? | No. It forgets the file once the messages are read. |
| Where do usage numbers live? | `hermit.db`, a separate file with numbers only. |
| Does real chat text leave the host? | Only through the export, and only with the consent flag. |
| Does text go to a cloud model? | Only to Claude, only if the owner ticks the Claude box. Ollama runs locally. |
| Who answered what? | Each answer stores the teacher and the decision time. |
| What stops an exam leak? | Held-out status comes from a hash of the item id. The dataset builder refuses held-out rows. |

Known limits: names inside messages are not masked, there is no "not sure" option, no teacher-agreement measure exists yet, and the number of answers Ollama needs is unmeasured.

---

# Glossary

- **Annotator or teacher**: a person who answers on the Teach page.
- **Reader**: Ollama (reader A) or Claude (reader B). Without them, word rules read the chat.
- **Queue**: the chats you answer: every disagreement plus one in ten of the agreements.
- **Held-out or exam**: about one in five chats, fixed by a hash of the id and never used for training.
- **LoRA**: a small add-on that adjusts a model without retraining all of it.
- **Base model**: the model before tuning. Its exam score is the number to beat.
- **Precision**: of the messages the model marked, how many were right.
- **Recall**: of the messages that needed a mark, how many the model found.

## Not built yet

"Not sure" button, teacher-agreement measure, connecting the tuned model to the engine, Docker images, grooming detection, and a measured answer count for training.
