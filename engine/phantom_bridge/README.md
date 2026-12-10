# Phantom bridge

Runs the sealed Phantom engine (`engine/phantom/`, never edited) in its own process, and lets Hermit's readers answer its model calls.

- `host.py`: `run_phantom(units, call, ...)` starts the worker, answers each model call with `call`, returns Phantom's result (ratings, health, alerts, badges, flags, Vibe Check). `sync_call` turns one of Hermit's async callers (Ollama, Anthropic, OpenAI, later Codex) into the sync call Phantom expects.
- `worker.py`: runs Phantom's own `pipeline.run_full` unchanged inside a temporary data folder. The worker never talks to a model or the network itself.
- The worker gets an empty environment (no keys) and a fresh data folder that is deleted when the run ends, however it ends. Phantom keeps message text in its own database while it runs, so the folder is the only place that text lives.

Nothing in Hermit calls this yet. The wiring into `engine.family` comes in a later PR.
