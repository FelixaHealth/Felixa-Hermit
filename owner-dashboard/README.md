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
