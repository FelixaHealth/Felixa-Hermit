# Source: Live from the Vibecheck bot (push), design v1 (2026-11-19)

Owner decision: the Vibecheck bot pushes each message to Felixa Hermit as it is written.

## Flow
Discord channel -> Vibecheck bot (`messageCreate`) -> Felixa Hermit `POST /api/ingest` -> rolling window in memory -> analysis -> Radar view.

## What the bot sends (one message, or a batch)
```json
{ "source_id": "<Felixa Hermit source key>", "channel": "channel-2", "person": "p_3f9a…", "text": "…", "sent_at": "2026-11-19T14:02:11Z", "reply_to": null }
```
- `person` is a keyed hash of the Discord user id, made in the bot with a secret that Felixa Hermit never sees. Felixa Hermit maps each hash to Person A, B, C. No Discord id, name or avatar leaves the bot.
- `channel` is a label the owner picked in Source (Channel 1, 2...), not the Discord name.
- Mentions, links and long strings are already cleaned by the bot's `sanitize()`; keep it.
- Bots' own messages are skipped (already so).

## Changes in the bot (a "Felixa Hermit mode", off by default)
1. Add a `messageCreate` handler for the chosen channels only; send to Felixa Hermit with the source key. Retry with backoff; no local queue of text on disk.
2. Return author hash and time (today `fetchChannelMessages` returns text only).
3. In Felixa Hermit mode switch OFF: OpenAI call, Supabase `reports` and `research_logs` rows, email of flagged message texts, "most reacted messages" text. Keep Supabase only for billing/usage if needed, never chat text.
4. Owner picks channels in Source; the bot reads only those (`/radar-connect`, `/radar-disconnect`).
5. A notice in each connected channel that Felixa Hermit reads it (the bot posts it on connect).

## What Felixa Hermit needs (new)
- `POST /api/ingest` with a source key (shown once in Source), size limits, rate limit, key revoke.
- A rolling window per source in memory only (last N messages or 24 h/7 days, chosen in Source). Nothing written to disk. Restart loses the window by design.
- Re-run the rules engine every few messages (fast mode, no AI). `pipeline.run` takes whole chats, so a small wrapper keeps the window and calls it.
- Offence records only after a person confirms (existing rule, 180 days).

## Open
- Notice wording and who may connect a server (Discord admin only?).
- Window length default.
- Does Felixa Hermit need the Discord channel name anywhere, or only Channel 1, 2?
