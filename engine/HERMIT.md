# This engine inside Hermit

`engine/` holds the PTB engine (FEM, TEM, conflict and disagreement readers, safety rules, Core) restored from commit `9538d37`,
the last commit before "Remove the old PTB app and its Core". Hermit's owner dashboard (`owner-dashboard/`) calls it over HTTP.

Run: `cd engine && PTB_HOME=/data/ptb PTB_HOST=0.0.0.0 PTB_PORT=8795 ./run.sh` (Python 3.10 or newer; `pip install -r requirements.txt`; no Mac needed).
Hermit reads it at `HERMIT_ENGINE_URL` (default `http://127.0.0.1:8795`).

What the dashboard records per chat (counts only, no text), from `engine_connector.analyse`:
| Dashboard number | Engine source |
|---|---|
| low, medium, high, held | `levels` of `POST /api/analyse` |
| conflict incidents | `result.conflict.summary.incidents` (conflict detectors D03 to D20) |
| disagreements | messages with `stance == "disagree"` in `talk_flow` (`POST /api/jobs/{id}/tracks`) |
| highest stage S0 to S4 | `escalation.summary.highest_stage` |
| episodes resolved | `escalation.summary.resolved` |

Readers: Ollama (`hermit_engine`) when available, otherwise word rules. The Claude login (`claude_cli`, consent flag required) exists in the engine for testing and is not used by Hermit.
Not built in this engine: DEM (design note only). Mac-only: OCR (Apple Vision) and the sandbox helper.
Patch applied: `felixa_safety/tem_lexicon.py` maps "Sexual / strong profanity" to S3 (see `accuracy/results_tem_lexicon.md`).

## Readers in Hermit (set on the dashboard server)
| Setting | Effect |
|---|---|
| (default) | Ollama if the engine finds it, otherwise the word rules |
| `HERMIT_CLAUDE_LOGIN=1` | Claude login becomes the fallback after Ollama, for testing with made-up chats. The chat text goes to Anthropic; the owner's switch is the consent the engine requires. Recorded as `claude_login` |
| `HERMIT_READER=ollama` / `claude_login` / `rules` | Force one reader; if it is not available nothing is read (no silent fallback) |
The engine server needs `OLLAMA_URL` (default `http://127.0.0.1:11434`) and, for the Claude login, a `claude` command logged in on the same machine.
Tested here: word rules and Claude login end to end through Hermit on made-up chats; the Ollama path against a stand-in server (wiring only, not reading quality).
Removed from this copy to keep Hermit separate from other apps: the PTB web pages, the Vibecheck integration, the mockups and the Mac ops scripts.
