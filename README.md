# Felixa Hermit

Hermit reads group chats message by message and marks the steps before toxicity: tension (T), hostile incident (I), conflict (E), toxic wording and High Risk acts. It then learns from human answers, on the owner's own machine.

**Start here: [`docs/ENGINEERING_GUIDE.md`](docs/ENGINEERING_GUIDE.md).** It explains what the system does, how it works, where each piece sits, how to run and test it, and what is still open.

**Teaching Ollama (annotators, owner, engineers, reviewers): [`docs/OLLAMA_TRAINING_GUIDE.md`](docs/OLLAMA_TRAINING_GUIDE.md).**

| Folder | What |
|---|---|
| `engine/` | The engine: FEM, TEM, DEM, the file reader, the Hermit AI reader (FastAPI) |
| `owner-dashboard/` | The dashboard, the Teach page and logins (Python standard library, SQLite) |
| `accuracy/` | Sample chats, scoring tools, the queue builder, Mac training tools |
| `deploy/` | Docker Compose, Caddy, backup script |
| `docs/` | The engineering guide |

Current state, decisions and open questions: [`HANDOFF_ACCURACY_AND_ENGINE.md`](HANDOFF_ACCURACY_AND_ENGINE.md).
