# Train Ollama on your Mac from the Teach answers

The owner's answers in the Teach page become training examples for the **marks task**: read a chat, answer with `T`, `I`, `E`, Toxic and High Risk. Everything here runs on the Mac. No chat text goes anywhere else.

What runs where
- **Dashboard (server):** collects answers and exports two files: `teach_train.jsonl` (training) and `teach_heldout.jsonl` (the check). The held-out items are fixed by a hash of their id, never appear in training and are the only fair test.
- **Mac:** builds the training files, runs the LoRA fine-tune, loads the result into Ollama and scores it on the held-out file.

## 1. Export (owner signed in, or with the dashboard's sign-in cookie)
In a browser while signed in as the owner, open `/api/teach/export/train` and `/api/teach/export/heldout` and save the two files as `teach_train.jsonl` and `teach_heldout.jsonl`. Real chats leave only with the consent flag, and people are masked as P1, P2.

## 2. Build the training files
```
cd accuracy/train_on_mac
python3 build_dataset.py teach_train.jsonl --out data/
```
An item counts when both blocks are answered. It stops if a held-out row is in the training file.

## 3. Score the base model first (the number to beat)
```
python3 eval_marks.py teach_heldout.jsonl --model qwen2.5:7b
```
Use any model you already run in Ollama. The script prints, for T, I and E, how often each is on the right message, and precision and recall for Toxic and High Risk. Answers that break the T, I, E order or are not JSON count as errors.

## 4. Fine-tune (LoRA, mlx-lm)
```
pip install mlx-lm
mlx_lm.lora --model Qwen/Qwen2.5-7B-Instruct --train --data data --iters 600 --batch-size 2 --adapter-path adapters
```
`--data data` reads `data/train.jsonl` and `data/valid.jsonl` (chat format, written by step 2). Watch the validation loss: if it rises while the training loss falls, stop earlier or use fewer iterations. Choose the base model that matches the one you scored in step 3 (the Hugging Face name of the same family).

## 5. Use the tuned model in Ollama
Ollama can load a LoRA adapter on top of a base model through a Modelfile. Check Ollama's current documentation for which model families accept adapters before you rely on it:
```
FROM qwen2.5:7b
ADAPTER ./adapters
```
```
ollama create hermit-marks -f Modelfile
python3 eval_marks.py teach_heldout.jsonl --model hermit-marks
```
If your Ollama version does not take the adapter for this model, fuse it first (`mlx_lm.fuse`) and convert to GGUF, then `FROM ./model.gguf`.

## 6. Decide
Keep the tuned model only if, on the held-out file, T, I and E are right more often, High Risk recall does not fall, and Toxic precision does not fall. Run step 3 on the same held-out file again each time you add answers and retrain, so the numbers stay comparable. Never add held-out items to the training file.

## How the tuned model reaches the engine
The marks task is a separate question from the per-message reading the engine's FEM and TEM use today. The tuned model answers it directly. Two ways to use it: (a) as a third reader in the Teach queue, so the next round of teaching starts from a better first guess; (b) as the engine's marks reader once the held-out numbers beat the current engine. Step (b) needs an adapter in the engine and the owner's decision.
