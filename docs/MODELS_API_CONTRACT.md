# Models API: what the Mac sends to the master dashboard

Agreed 2026-11-27 between the Accuracy lab chat (sender, `accuracy/train_on_mac/publish_model.py`) and the Master dashboard chat (receiver, branch `hermit-master`).

The Mac and the app server are different machines. After every training run and every rollback, `run_pipeline.py` sends two kinds of message. Config on the Mac (`pipeline.json`): `"publish": {"enabled": true, "url": "https://<dashboard>", "key_env": "HERMIT_KEY"}`. The key stays in the Mac's environment variable and never goes into a file or a log.

Header on every call: `X-Hermit-Key: <key>`. Body is JSON. A 2xx answer means stored. A repeat of the same `version` with the same `content_sha256` must be a no-op (the Mac retries from an outbox when the dashboard was unreachable). A 4xx answer is kept in the Mac's outbox for the owner to look at, and the run still succeeds.

## 1. POST /api/models  `{"entry": {...}}`

One finished run, whatever its verdict.

| Field | Type | Meaning |
|---|---|---|
| version | string | `v1`, `v2` ... in order of runs |
| date | string | `YYYY-MM-DD` |
| status | string | `active`, `superseded`, `rejected`, `rolled_back` |
| previous_version | string or null | the version that was live before |
| base | string | base model, for example `Qwen/Qwen2.5-7B-Instruct` |
| ollama_model | string | candidate name in Ollama, for example `hermit-marks-v3` |
| n_train_chats | integer or null | gold chats used for training |
| n_weak_examples | integer or null | weak or silver examples used in stage 0 |
| n_heldout_chats | integer | chats in the held-out exam |
| gate | string | `pass`, `fail`, `inconclusive` |
| gate_reason | string or null | for example `low n: 12 shared chats, need 30` |
| gate_n_shared | integer or null | chats shared by baseline and tuned model |
| gate_rows | list | per rule: `{rule, status (pass/fail/inconclusive), base, tuned, diff, ci:[lo,hi]}`. Rules: T_exact, I_exact, E_exact, hr_recall, tox_precision, false_alarms_per_100_calm, invalid_json_rate |
| report | object | numbers below, shares 0 to 1, `null` when not computable; each has an optional `<name>_ci` = [lo, hi] (95%) |
| ceiling_normalised | object or null | model score divided by the human ceiling, per mark |
| heldout_sha256, data_manifest_sha256, prompt_sha256 | string | reproducibility hashes |
| content_sha256 | string | hash of the entry without this field (idempotency) |

`report` keys: T_exact, T_within1, I_exact, I_within1, E_exact, E_within1, toxic_precision, toxic_recall, toxic_f1, high_risk_precision, high_risk_recall, high_risk_f1, deescalation_precision, deescalation_recall, deescalation_f1, false_alarms_per_100 (per 100 calm messages), lead_messages_mean, early_warning_rate, invalid_json_rate, order_violation_rate.

The entry has numbers and names only: no chat text, no e-mail, no rater name or ID.

## 2. POST /api/models/active  `{"version": "v3", "ollama_model": "hermit-marks", "date": "YYYY-MM-DD"}`

Sent after a pass and after a rollback. It marks the version live. `ollama_model` is the name the engine connector must ask Ollama for (the pipeline copies the passing candidate onto this live name). Rollback sends the previous version here. Only versions with `gate == "pass"` can become active; the receiver should refuse others.

## Gate values (decision rule, `accuracy/train_on_mac/gate.py`)

A tuned model passes only when, on at least 30 held-out chats: T, I and E exact each fall by nothing (paired bootstrap), at least one of them improves with its interval above 0, High Risk recall does not fall (no slack), Toxic precision does not fall, false alarms per 100 calm messages do not rise, invalid-JSON rate does not rise. Under 30 chats the verdict is `inconclusive`, which counts as no pass.

## What the Teach page needs back

The Teach page's "How is the model learning" panel today reads a `models.json` file. When `hermit-master` merges, point it at the stored entries (a store function or `GET /api/models`) and keep reading the same field names above. Chart: T_exact, I_exact, E_exact against n_train_chats.
