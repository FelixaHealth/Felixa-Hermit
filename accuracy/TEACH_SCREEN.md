# The teach screen: review the AI's answers and make training data for the local Ollama model

`accuracy/teach_screen.html` is a separate screen, one file, offline, nothing sent anywhere. Open it in a browser on the Mac that runs Ollama.

## Steps
1. **Get a teaching file from the engine.** Run an analysis with the Hermit reader and the teaching tick on (`teach: true` on `/api/analyse`, then `POST /api/jobs/{job_id}/hermit/teach`). The engine writes `hermit_teacher.jsonl` into a private folder on that computer. Each line is one AI call: the layer, the system instruction, the masked chat window the AI saw, and its answer. Names are replaced by P1, P2. Use a strong reader (the Claude login on made-up or consented, masked chats) to get good first answers.
2. **Open the screen** and load that file (or press *Try the sample*: 6 examples from made-up chats).
3. **Review.** For each message press Right, Wrong or Not sure. Fix a sign on the spot (code, strength 0 to 3, who it is aimed at, stance), remove it, or add one the AI missed. Save each finished example. Examples with any Not sure stay out of the training file.
4. **Download.**
   - *Training file* (`teach_training.jsonl`, chat format: system, user, assistant). Accepted by common LoRA fine-tuning tools for Ollama models.
   - *Corrected file* (`teach_corrected.jsonl`, the engine's own layer/system/user/answer format).
   - *Review log* (`teach_review_log.jsonl`, numbers and codes only, no text): how often the AI was right, wrong or changed.
5. **Check the format.** The exported answers pass the engine's own validator (`escalation_ai.validate`), tested on the sample.

## Layers
The escalation layer has a structured editor (messages, codes, strength, target, stance). Other layers (cues, toxic, DEM rungs, High Risk) open as raw JSON with a Right/Wrong/Not sure mark: edit the JSON by hand.

## What this does not do yet
- It does not fine-tune anything. Fine-tuning needs a few hundred to a few thousand reviewed examples, a train and a held-out split by chat (never windows of the same chat on both sides), and a before/after score on the held-out labels from `accuracy/` before the new model replaces the old one.
- Your reviews are your judgement of the AI's findings. They are not stage labels for the accuracy set; use `label_tool.html` for those.
- Never load unmasked chats. The page warns when it sees something that looks like an email or a phone number, but it cannot catch a name.
