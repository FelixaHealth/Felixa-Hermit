# The engine inside Hermit

`engine/` is the newest PTB engine from the owner's Mac, merged from two local branches that were not on GitHub (now pushed as `mac/dem-design` and `mac/hermit-ai-reader`):
FEM, TEM (v0.2 with the lexicon), safety and High Risk, conflict detectors, disagreement (talk flow), the **Hermit AI reader** (every message, layers for cues, escalation, High Risk and Toxic, DEM rungs) and **DEM v2**.
Left out to keep Hermit separate from other apps: the PTB web pages, the Vibecheck integration, mockups and the Mac scripts.
DEM: version 2 from `mac/hermit-ai-reader` is kept. `mac/dem-design` holds a second, different DEM build (v0.1 with a 40-exchange expected-answer set and its `test_dem_ai.py`); that one is not carried, and the owner decides which DEM stays.

Run: `cd engine && PTB_HOME=/data/ptb PTB_HOST=0.0.0.0 PTB_PORT=8795 ./run.sh` (Python 3.10 or newer, `pip install -r requirements.txt`). Hermit finds it at `HERMIT_ENGINE_URL`.

## Readers (set on the dashboard server)
| Setting | Effect |
|---|---|
| default | Ollama (Hermit AI reader) if the engine finds it, else the word rules |
| `HERMIT_CLAUDE_LOGIN=1` | Claude login is the fallback after Ollama, for testing with made-up chats; the text goes to Anthropic and the switch is the consent. Recorded as `claude_login` |
| `HERMIT_READER=ollama` / `claude_login` / `rules` | force one reader; unavailable means nothing is read |
| `HERMIT_OLLAMA_MODEL` | the Ollama model (else the engine's default) |
The AI readers are sent as `engine.reader = hermit`. The engine server needs `OLLAMA_URL` (default `http://127.0.0.1:11434`) and, for the Claude login, a logged-in `claude` command.

## What the dashboard records per chat (counts only)
low, medium, high, held; conflict incidents (`result.conflict`); disagreement messages (`talk_flow`, stance `disagree`); highest stage S0 to S4 and resolved episodes (`escalation.summary`).

## Tested (made-up demo chat of 47 messages)
| Reader | Where | Result |
|---|---|---|
| Word rules | cloud, through Hermit | 8 low, 2 medium, 5 held |
| Claude login, Hermit reader | cloud, through Hermit | 83 s; 12 low, 3 medium, 5 held; conflict 3, disagreement 15, stage S4 |
| Ollama qwen2.5:14b, Hermit reader | the owner's Mac, engine API | 221 s; levels 1: 2, 2: 9, 3: 5 messages; conflict 3, stage S4 |
The readers differ on the same chat, which is why accuracy against human labels (`accuracy/`) matters. These runs show the connections work, not which reader is right.
Engine tests: 450 passed in a subset (DEM, Hermit reader and route, TEM, safety, FEM). The full suite (about 22,000 tests) was not completed.
