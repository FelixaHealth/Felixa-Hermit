# First tuned 14B on Claude's agreed labels (silver), 2026-11-29

**SILVER: development signal only.** The development set is 40 made-up chats labelled by Claude. It says how the local model moves, not how it agrees with people. Every interval is very wide (under 30 chats per group; only 3 chats have an E mark, none has High Risk).

## Recipe
Teacher labels: 1,000 public windows (CONDA, Contextual Abuse, ProsocialDialog), Claude Haiku, 3 samples, 2 had to agree, 921 kept. Training set: 881 train + 76 valid (silver, 38 made-up chats included), DEV chats excluded. Base `mlx-community/Qwen2.5-14B-Instruct-4bit`, LoRA, 1,900 steps (about 2 epochs), learning rate 2e-5, answer-only loss, checkpoint with the lowest valid loss (step 1,750, 0.101). About 80 minutes of training on the 48 GB Mac. See `build_silver_training.py`.

## Results on DEV (40 chats)
| Reader | T within 1 | I exact | E exact | Toxic precision | Toxic recall | Invalid answers | Sec/chat |
|---|---|---|---|---|---|---|---|
| Word rules | 0.00 | 0.09 | 0.00 | 0.67 | 0.19 | 0% | 0.04 |
| qwen2.5 7B | 0.79 | 0.36 | 0.00 | 0.60 | 0.43 | 47% | 0.5 |
| qwen2.5 14B (base) | 0.79 | 0.55 | 0.00 | 0.50 | 0.76 | 0% | 1.7 |
| 7B tuned on weak public labels only (stage 0) | 0.00 | 0.18 | 0.00 | 0.50 | 0.38 | 0% | 0.9 |
| **14B tuned on Claude's labels (v1)** | 0.71 | 0.64 | 0.00 | 0.64 | 0.67 | 0% | 1.7 |
| Claude Haiku | 0.93 | 1.00 | n/a | n/a | 1.00 | 0% | 6.7 |

## What it shows
- **No clear gain over the base 14B.** Toxic precision rose (0.50 to 0.64) and the number of toxic messages it names (22) is close to the gold count (21), where the base names 32. T within 1 and toxic recall fell a little. With 40 chats these differences are inside the noise. By the gate rule (no mark may be worse) it does not pass, so it is not promoted.
- **It marks less.** It found E in 2 chats where the base found 6, and the gold has 3. It called High Risk once in a chat with none.
- **Weak public labels alone hurt** (stage 0 row): the format got clean but T collapsed. Rule-derived labels teach rule-shaped marks.
- **Prompt tricks did not help:** three worked examples in the prompt left E at 0.00.

## Likely causes and next steps
1. The training data is public chat (Reddit, Dota, AI dialogues) and the test is made-up chat with clear escalation. The domain differs, and only 38 made-up chats were in training.
2. E is rare in both the training labels (93 of 921) and the development set (3 of 40).
3. The real test is human gold on the owner's own chats. Silver numbers like these can only rule out disasters.

Bug found and fixed on the way: `mlx_lm.fuse` takes `--dequantize`, not `--de-quantize` (`run_pipeline.py`).
