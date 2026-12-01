# Felixa Hermit owner dashboard

Owner-only dashboard: organizations, workplaces, results, usage (calls, tokens, model, price). Numbers only; no chat text is stored or served.

## Setup
```
python3 manage.py create-owner you@company.com     # password + authenticator code
python3 manage.py add-org acme "Acme Ltd" EU Pro
python3 manage.py add-workplace acme "Main office"
python3 manage.py show-ingest-key                  # key the Felixa apps send
python3 server.py
```
Production: serve behind HTTPS, set `HERMIT_SECURE=1`, `HERMIT_HOST`, `HERMIT_PORT`, `HERMIT_DATA` (database + keys, mode 0600), optional `HERMIT_SECRET`, `HERMIT_INGEST_KEY`. `GET /healthz` for monitoring. Demo data: `HERMIT_DEMO=1`.

## Felixa apps send numbers (header `X-Hermit-Key`)
- `POST /api/usage` `{org_id, workplace, service, calls, tokens_in, tokens_out, model}`; services: hermit_engine (primary), claude_login (testing), word_rules (backup), anthropic_api, openai_api, transcription, file_uploads. `claude_login` is the testing-only Claude login reader (switch `HERMIT_CLAUDE_LOGIN=1`; made-up chats only).
- `POST /api/stats` `{org_id, workplace, chats, low, medium, high, held, people}`

Prices: `pricing.json` (USD per 1M tokens, set `confirmed` to true once checked).

## Tests
`python3 -m unittest tests.test_hermit`

## Teach (train Ollama from your answers)
`/teach.html` shows one chat at a time with the marks of two readers (for example Ollama and Claude). A teacher answers two blocks: T, I, E, then Toxic and High Risk. Each answer is saved at once.

- **Who may teach:** the owner and the teachers the owner invites (Teach page, Owner tools, Invite). A teacher gets a one-time link that sets a password and an authenticator key, the same sign-in as every account. A teacher sees nothing else in the dashboard.
- **Where the data lives:** `teach.db` next to `hermit.db`. It holds chat text, so it is a separate file and `hermit.db` keeps its promise of numbers only. Real chats are stored only with the consent flag and with people masked as P1, P2.
- **Adding chats in the page (owner):** Teach, Owner tools, Add chats. Choose any file the engine's file reader takes (WhatsApp, Slack, Teams, Discord, Telegram, Instagram, Messenger, CSV, JSON, text, PDF, Word, Excel, web pages, mail, message databases, archives), tick the rights box, and leave the Claude box on or off. The dashboard sends the file to the engine, masks the people, cuts long chats into windows (60 messages, and at every pause of 3 hours), lets reader A (Ollama, else the word rules) and reader B (Claude when the box is on, else the word rules) mark each window, and queues every difference plus 10% of the agreed windows. The original file is not kept.
- **Adding a chat from the Hermit app (owner, own chats only):** after "Analyse a chat" the Pattern Map shows "Add to Teach queue" with a consent tick (Claude off by default). The app opens `teach.html#from-app` and hands the chat over with `postMessage`; that page, signed in as the owner, calls `/api/teach/from-app`, which runs the same import as a file (`teach_ingest.process`). The ingest key never reaches the browser. Windows get a stable id from their masked content, so sending a chat twice (or as a file and from the app) adds nothing twice and held-out stays fixed. `HERMIT_APP_ORIGINS` lists the app origins the page accepts (default 127.0.0.1 and localhost, ports 8795 and 8796).
- **Loading chats from the command line:** `python3 ../accuracy/teach_queue.py --chats CHATS.json --a READING_A.json --b READING_B.json --url http://127.0.0.1:8810 --key $HERMIT_INGEST_KEY` (see the top of that file). The queue holds every chat where the two readers differ plus a fixed 10% of the chats where they agree. About one in five items is held out of training and is used only to check the result.
- **Training:** on the Mac. Owner tools has two download links (training file, held-out file). `../accuracy/train_on_mac/README.md` has the steps.


## Teach, Play mode (phone)
`/teach.html#play` is the phone-first way to rate. Raters on a screen under 700px land on it; the owner has a Play button on the Training Lab home. The desktop rating screen (`#rate`) is unchanged.
- One chat is one round: readable bubbles, one plain question at a time (T, I, E, B, D, Toxic, High risk), tap the message or None here. Order rules grey out impossible messages and say why. Undo and Not sure, skip are always there.
- **Blind first:** Ollama's and Claude's marks are drawn only in the reveal after the last question. Answers go through `POST /api/teach/answer` with the same `blockChoice()` / `answerBody()` the desktop screen uses (choice a, b or n), so the stored row is identical (`tests/test_teach_play.py`, `SameRow`).
- Fun that cannot bias labels: XP per finished chat, a daily goal (`PLAY_GOAL`, a plain constant), day streak, levels, a short celebration (none for real chats or High Risk, none with reduced motion). No reward or timer for speed, none for agreeing with a reader, no leaderboard, no sign of known-answer chats. The "Spot on" bonus for matching a known answer was dropped: it would show over time which chats are known-answer chats.
- `GET /api/teach/play` (read only) returns the rater's own finish times (streak and XP are worked out in the browser) and real counts for the Teaching Ollama panel; "not measured yet" where nothing exists. The owner also gets the training file link and the last `models.json` result. There is no button that starts training.
