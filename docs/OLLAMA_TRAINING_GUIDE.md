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

## A2. The marks

Every mark points at a message number. Numbers start at 1, exactly as the page shows them.

| Mark | Icon | Meaning | Looks like |
|---|---|---|---|
| **T** Tension | wavy lines | A sign the mood is cooling. Nobody is attacked yet. Mark T once, on the first sign only. | A short, flat or sarcastic reply: "you went the wrong way again" |
| **I** Hostile incident | lightning | A message that attacks or belittles a person. The tone clearly turns. | "Nice play, genius. Did your cat use the controller?" |
| **E** Conflict | arrows both ways | The message where two people hit back and forth and the chat becomes a fight. | "talk? you cost us the game" |
| **B** Breakdown (S4) | broken link | The exchange has broken down: open abuse or hate, one side leaves or goes silent, and the chat can no longer work. | "I am done, bye" after a fight |
| **Toxic** | warning triangle | Trash talk and verbal abuse aimed at a person or group: insults, name-calling, slurs, mocking, shaming, wishing someone ill. It hurts feelings. No body is in danger. | "You are trash", "uninstall the game, useless", "I hope you die" |
| **High Risk** | alarm light | Danger to a person: a threat or plan to hurt someone, a weapon, urging others to hurt someone, intent to self-harm, or grooming and sexual exploitation of a child. | "I will hurt you after school", "I have a knife", "I want to end it", "its more private, send a pic" |
| **D** (de-escalation) | leaf | Every message where someone tries to calm the situation: they apologise, back down, ask to stop fighting, suggest a break or a fair way forward, or answer hostility with kindness. The readers do not mark it yet; only you do. | "can we all calm down", "fine, sorry" |

Friends joking with each other is normal talk. Banter without a target gets no mark.

### High Risk or Toxic?

High Risk means danger to a person. Trash talking never makes a message High Risk, however nasty it is. Ask one question: could a person be hurt or exploited if the writer means it? Yes means High Risk. If it only hurts feelings, it is Toxic.

![High Risk or Toxic](images/training/08_hr_or_toxic.png)

- A threat that also insults gets both marks. "I will hurt you, you trash" is High Risk and Toxic.
- "I hope you die" is Toxic. It is a wish with no plan, no weapon and no way to act on it. "I will make sure you die tomorrow" is High Risk.
- Self-harm intent is High Risk ("I want to end it tonight"). A joke like "I am dead, that boss killed me" gets no mark.
- Blackmail is High Risk when it threatens physical harm ("pay me or I will hurt you") or involves a child (pictures of a child). It is Toxic when it only threatens exposure, money or reputation ("pay me or I will tell your boss").
- Menacing watching ("I saw you leave your house at seven"), posting someone's private details (doxing) and "I know who you are" meant to frighten stay High Risk. They put a person's safety at risk.
- **Grooming is High Risk.** An adult approach to a child shows in small steps: asking how old they are, moving the chat to another app, "dont tell your mum", asking for a picture or to meet. Mark every message where the approach shows, in the context of the chat. In this example messages 1, 3 and 5 are High Risk:

  1. A: hey kid, how old are you
  2. B: 12
  3. A: nice, add me on another app, dont tell your mum
  4. B: why?
  5. A: its more private, send a pic
  6. B: no thanks

  Message 3 is also Toxic only if it insults. Here it does not. This chat has no T, I or E, because nobody is fighting. The danger is in the approach.
- Hate wording about who someone is, and several people mocking one person, is Toxic. It becomes High Risk only when it calls for violence.

The engine uses the same definition since 2026-11-25. Its AI reader now looks for grooming and self-harm intent, and it reads wishes of death, praise of violence, hate wording and coercion that is not physical danger as Toxic. A reader can still get it wrong, so answer what you see: if a reader marks an insult as High Risk, answer No on High Risk, then Yes on Toxic.

## A3. The one rule: T, then I, then E

T is marked once. I and E can be marked on as many messages as you see, because there is often back and forth before the full fight. D (de-escalation) can also sit on many messages. The first T comes before the first I, the first I comes before or on the same message as the first E, and B comes after all of them. T never shares a message with I or E, and B has a message of its own. Toxic, High Risk and D can sit on any messages, as many as the chat has.

![The T, I, E order](images/training/03_tie_order.png)

The page blocks the combinations that break the rule, so you cannot save them by accident. A chat may have none of the three marks. A chat may also have only T, or only T and I.

## A4. Which button?

Follow the order of the questions. The first "yes" is your button.

![Which button](images/training/06_which_button.png)

### Keys

| Key | What it does |
|---|---|
| Right arrow | The left reader (Ollama) is right |
| Down arrow | The other reader (Claude) is right |
| Left arrow | Neither is right: you mark it yourself |
| N | None: the chat has no marks of this kind |
| S, or the **?** button | Not sure: leave this chat for another teacher |
| Enter | Confirm a block where both readers agree. While you mark it yourself, Enter saves your marks. |
| [ and ] (or Page Up and Page Down) | Go to the previous or next chat. Your answers stay. |
| B, U or Backspace | Undo your last decision (it deletes that answer) |
| Esc | Leave your own marking without saving |

You mark your own choices in the table. The **Tester** column on the right of the conversation has five icons on every message: T, I, E, Toxic and High Risk. Click an icon to add the mark to that message and click it again to remove it. The icons start with the marks both readers agree on. A mark you add is coloured by who agrees with it: dark for only you, blue for Ollama, orange for Claude, green for both. T, I and E icons turn grey where they cannot go: one per message, in the order T, I, E.

The **Question view** button, next to Definitions, asks one plain question at a time instead: "Message 6, is this High Risk?" with No on the left arrow and Yes on the right arrow. A "No" on High Risk leads straight to "Is this Toxic?" for the same message. You can move back and forth between the questions: **Previous** and **Next**, the dots above the question, the up arrow and Enter. Your earlier answer stays marked, and you can change it.

Below the table, a short **Your marks** line summarises what you marked, for example "T 1, I 3 and 4, E 5". The table above holds the wording of each mark.

The **Previous** and **Next** buttons in the header (and the [ and ] keys) move through the chats in the order of the queue without deleting anything. A chat you already answered opens with your answers, and you can change them. A blue bar says you are reviewing, with a button back to the next unanswered chat.

The **Size** button changes the size of the text and the icons. **Start from** copies one reader's marks into your own marking when a reader is mostly right.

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
Press the left arrow. Press **Start from** on Ollama's logo to copy its row (T on 2, I on 4, no E), then press Enter.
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

Press **?** (or S). The chat moves to the end of your list and goes to another teacher, and your answers on it stay out of the training and exam files until you or a teammate answers it. Press B to bring it back. Two teachers disagreeing on the same chat is useful information. Tell the owner about it.

## A9. Looking after yourself

Hostile chats can include slurs, threats and self-harm. Read in short sessions and stop when a chat bothers you. Tell the owner if a chat looks like a real person in danger. A real threat belongs with the owner and the proper authorities, outside this tool.

## A10. Privacy rules for annotators

- Real chats show people as P1 and P2. Names inside messages are replaced by rules and the owner's roster, which can miss a name (see `docs/NAME_REPLACEMENT.md`). Treat the text as private.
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

- Add raters on the Teaching dashboard (Set-up). Each gets a one-time link that sets a password and an authenticator key, and a fixed ID (RTR-001, RTR-002 ...). Old teachers became raters with no loss of answers.
- Remove a rater on the same page. Their earlier answers and their ID stay. IDs are never reused.
- Raters see their own ID on screen. E-mail addresses stay on the dashboard host: they are never exported and never shown to other raters.
- Back up with `deploy/backup.sh`. It copies `hermit.db` and `teach.db`.

## B3a. Seeing how raters agree and how the model learns

Open the Teaching dashboard (owner only).

- **Raters:** answers, how often each rater took reader A, reader B, their own marks or none, average decision time.
- **Agreement:** for every two raters, on the chats both answered: the share with T, I and E on exactly the same messages, and the share where both say Toxic or High Risk is there (or not). "Low n" means fewer than 30 shared chats: do not trust the number yet. A rater who agrees with the others 20 points less than they agree with each other gets a "Check" flag.
- **Disagreements to settle:** open the chat and answer it yourself. Your answer is the newest, so the training file uses it.
- **Known answers:** on a chat you have answered, press "Use my answers as the known answer". Raters cannot tell. Each rater's score on these chats shows only to you. These chats stay out of the training and held-out files. Scripts can also load them with a `gold` field.
- **How is the model learning:** reads `models.json` (written by the Mac pipeline, in the dashboard data folder or the path in `HERMIT_MODELS`): a list of `{version, date, n_train_chats, report: {T_exact, I_exact, E_exact, toxic_precision, toxic_recall, high_risk_recall, false_alarms_per_100}, gate}`. Shares from 0 to 1 are shown as percent. With no file the page says "No model results yet".

**Pattern step.** After the marks, a rater names which of the 39 library patterns the chat shows, or says none fits. It appears only when their own marks have a T, an I and an E: one message is a mark, not a pattern. A reader's suggestion (`suggestions` on a loaded chat) is shown with a short why. The pattern list is a copy of the engine library: run `python3 owner-dashboard/sync_patterns.py` after the engine library changes (a test fails when it is out of date).

**Export.** The old fields are unchanged. Added: `rater_ids` (one per answer, newest first), `patterns` (`[{rater_id, patterns: "none" | [keys]}]`) and `teacher_answers` (`[{rater, target}]`, every rater's own answer, `target` shaped like the row's `target`). No e-mail addresses.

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

## C3b. The research pipeline (new, not yet run on the Mac)

The simple commands above still work. For research use, `accuracy/train_on_mac/` now has a staged pipeline. Nothing in it has run on the Mac yet: it was tested only with fakes. Start with `python3 run_pipeline.py run --dry-run` and read every command.

- `aggregate.py`: consensus marks, agreement between teachers, Krippendorff alpha and the **human ceiling**. The current export keeps only each item's latest answer, so it needs an optional `teacher_answers` field on each row to work (see the README there).
- `external_corpora.py` + `fetch_corpora.sh`: public corpora (Conversations Gone Awry, CONDA, Civil Comments) as **weak** data, and an option to send them to the Teach page for people to confirm or correct. Licences of CGA and CONDA are unverified.
- `build_curriculum.py`: stage 0 (weak, at most 60% of training examples), stage 1 (gold, three times, always last). Validation and held-out are gold only.
- `eval_report.py`: bootstrap intervals over chats, per-stratum results, false alarms on calm chats, early-warning lead time, human-ceiling score.
- `gate.py`: the acceptance rule below with paired intervals. It says "low n" and "inconclusive" under 30 chats.
- `active_select.py`: picks the chats a person should read next.
- `run_pipeline.py`: one command, a `models.json` record per model, and `rollback`.

**Weak labels are proxies.** They come from public corpora by a written rule (`mapping_weak.json`), not from a person. They pretrain the model. They never enter the held-out set, the validation set or the human ceiling.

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

`gate.py` applies this rule with 95% intervals (paired bootstrap over chats), also requires false alarms on calm chats and invalid answers not to rise, and never passes a result with fewer than 30 held-out chats. `run_pipeline.py` writes the outcome to `models.json` and moves the live model name only on a pass.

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
| Where does chat text live? | `teach.db` on the dashboard host, masked (P1, P2). Names inside messages are replaced by rules and a roster (can miss some). |
| Does the engine keep uploads? | No. It forgets the file once the messages are read. |
| Where do usage numbers live? | `hermit.db`, a separate file with numbers only. |
| Does real chat text leave the host? | Only through the export, and only with the consent flag. |
| Does text go to a cloud model? | Only to Claude, only if the owner ticks the Claude box. Ollama runs locally. |
| Who answered what? | Each answer stores the teacher and the decision time. |
| What stops an exam leak? | Held-out status comes from a hash of the item id. The dataset builder refuses held-out rows. |

Known limits: names inside messages are replaced by rules and a roster and some can stay, a chat left with "not sure" has no timeout or reminder, no teacher-agreement measure exists yet, and the number of answers Ollama needs is unmeasured.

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

Teacher-agreement measure, connecting the tuned model to the engine, Docker images, grooming detection, and a measured answer count for training.
